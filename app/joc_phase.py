# -*- coding: utf-8 -*-


import io, zlib

JOC_PHASE = True
JOC_PHI = ((0, 0), (9, 17), (12, 26), (15, 28), (18, 37), (21, 42), (23.4, 43.5), (26, 48), (29, 54), (32, 58.5), (35, 61),
           (38, 67), (41, 69.5), (44, 72.5), (47, 76), (50, 78.5), (53, 81), (56, 84), (59, 86), (65, 88.5), (70, 90),
           (22500, 90), (24000, 0))
JOC_QMF = (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 14, 16, 18, 20, 23, 26, 30, 35, 41, 48, 64)
JOC_N, JOC_H, JOC_FIR = 2048, 1024, 4096
JOC_CH = 480 * JOC_H
JOC_PAD = 4 * JOC_H
JOC_DME = "film_ru_dme.atmos"
JOC_DME_PATH = "film_ru_dme.path"
JOC_JOURNAL = "film_ru.atmos.audio.phase"


def _joc_fir():
    n = 65536
    ph = np.radians(np.interp(np.fft.rfftfreq(n, 1 / 48000), *zip(*JOC_PHI)))
    h = np.roll(np.fft.irfft(np.exp(-1j * ph), n), JOC_FIR)[:2 * JOC_FIR + 1]
    return h * np.hanning(2 * JOC_FIR + 3)[1:-1]


def _joc_shares(X, D, full=False):
    dc = D.conj()
    Cd = (D.transpose(0, 2, 1) @ dc).real.astype(np.float64)
    Cx = (X.transpose(0, 2, 1) @ dc).real.astype(np.float64)
    ex = (X.real.astype(np.float64) ** 2 + X.imag.astype(np.float64) ** 2).sum(1)
    for C in (Cd, Cx, ex):
        C[1:-1] = (C[:-2] + 2 * C[1:-1] + C[2:]) / 4
    q = 1 / np.sqrt(np.diagonal(Cd, axis1=1, axis2=2) + 1e-9)
    M = np.linalg.solve(Cd * q[:, :, None] * q[:, None, :] + 1e-4 * np.eye(5), (Cx * q[:, None, :]).transpose(0, 2, 1))
    M = (M * q[:, :, None]).transpose(0, 2, 1)
    if full:
        M *= np.clip(np.sqrt(ex / (np.einsum("toc,tcd,tod->to", M, Cd, M) + 1e-9)), 0.25, 4)[:, :, None]
    return M, ex


def _joc_phase_chunk(x, G, Hf, nfft, w):
    i, f, gg = G
    d = np.zeros((len(x), 5), np.float32)
    for k in range(x.shape[1]):
        d += x[:, k:k + 1] * (gg[i, k] * (1 - f) + gg[i + 1, k] * f)
    s = d[:, 3:]
    r = np.fft.irfft(np.fft.rfft(s, nfft, axis=0) * Hf[:, None], nfft, axis=0)[2 * JOC_FIR:len(x)].astype(np.float32)
    x, d = x[JOC_FIR:len(x) - JOC_FIR], d[JOC_FIR:len(d) - JOC_FIR]
    r -= d[:, 3:]

    def spec(y):
        v = np.lib.stride_tricks.sliding_window_view(y, JOC_N, axis=0)[::JOC_H]
        return np.stack([np.fft.rfft(v[:, k] * w, axis=1).astype(np.complex64) for k in range(y.shape[1])], 2)
    X, Dd, Rr = spec(x), spec(d), spec(r)
    c_ = i[JOC_FIR + JOC_N // 2:][np.arange(len(X)) * JOC_H]
    Gt = gg[c_]
    turn = np.exp(1j * np.radians(np.interp(np.arange(JOC_N // 2 + 1) * 48000 / JOC_N, *zip(*JOC_PHI)))).astype(np.complex64)
    Y = np.zeros_like(X)
    for a, b in zip(JOC_QMF[:-1], JOC_QMF[1:]):
        a, b = a * JOC_N // 128, (b * JOC_N // 128 if b < 64 else JOC_N // 2 + 1)
        M, ex = _joc_shares(X[:, a:b], Dd[:, a:b])
        Y[:, a:b] = Rr[:, a:b] @ M[:, :, 3:].transpose(0, 2, 1).astype(np.float32)
        V = X[:, a:b] + Y[:, a:b]
        Dv = V @ Gt
        Dv[:, :, 3:] *= 0.7071
        Mv, ev = _joc_shares(V, Dv, True)
        Dv[:, :, 3:] *= turn[a:b, None]
        u = Dv @ Mv.transpose(0, 2, 1).astype(np.float32)
        eu = (u.real ** 2 + u.imag ** 2).sum(1).astype(np.float64)
        eu[1:-1] = (eu[:-2] + 2 * eu[1:-1] + eu[2:]) / 4
        g = np.sqrt(np.clip(np.minimum(0.9 * ex / (eu + 1e-9), ex / (ev + 1e-9)), 1, 4))
        Y[:, a:b] += V * (g - 1)[:, None, :].astype(np.float32)
    n_ = len(x) - 2 * JOC_PAD
    out = np.zeros((n_, x.shape[1]), np.float32)
    for k in range(x.shape[1]):
        y = np.fft.irfft(Y[:, :, k], JOC_N, axis=1).astype(np.float32) * w
        for o_ in (0, JOC_H):
            a = (JOC_PAD - o_) // JOC_H
            out[:, k] += y[a:a + n_ // JOC_H, o_:o_ + JOC_H].reshape(-1)
    return out


class JocPhaseBroken(RuntimeError):
    pass


class _JocCalc:

    def __init__(self, master, ch=JOC_CH):
        self.base = os.path.dirname(os.path.abspath(master))
        self.text, an, mn, ids, beds = parse_atmos(master)
        self.audio = os.path.join(self.base, os.path.basename(an))
        self.meta = os.path.join(self.base, os.path.basename(mn))
        self.off, size, self.nch = caf_data(self.audio)
        self.total = min(size, os.path.getsize(self.audio) - self.off) // (self.nch * 3)
        bed = re.search(r"bedInstances:(.*?)(?:^\s*objects:|\Z)", self.text, re.M | re.S)
        self.names = re.findall(r"channel:\s*(\w+)", bed.group(1)) if bed else []
        self.ids, self.beds = ids, beds
        self.use = [k for k in range(self.nch) if k >= beds or
                    (k < len(self.names) and AO_BED_TO.get(self.names[k], "LFE") != "LFE")]
        self.pos = parse_meta_pos(self.meta)
        self.ch, self.pad, self.clip = ch, JOC_FIR + JOC_PAD, 0
        self.w = np.sqrt(np.hanning(JOC_N + 1)[:-1]).astype(np.float32)
        self.nfft = 2 * JOC_H
        while self.nfft < ch + 2 * self.pad + 2 * JOC_FIR:
            self.nfft *= 2
        self.Hf = np.fft.rfft(_joc_fir(), self.nfft).astype(np.complex64)

    def gains(self, p0, m):
        to5 = lambda g: np.stack([g[:, 0], g[:, 1], g[:, 2], g[:, 4] + g[:, 6], g[:, 5] + g[:, 7]], 1).astype(np.float32)
        t = np.arange(p0, p0 + m)
        i = t // 480
        u = np.arange(i[0], i[-1] + 2)
        g = np.zeros((len(u), len(self.use), 5), np.float32)
        for c, k in enumerate(self.use):
            if k < self.beds:
                g[:, c] = to5(np.eye(8)[[AO_71.index(AO_BED_TO[self.names[k]])]])
            elif k < len(self.ids) and self.ids[k] in self.pos:
                sp, pp = self.pos[self.ids[k]]
                g[:, c] = to5(ao_pan71(np.asarray(pp)[np.clip(np.searchsorted(sp, u * 480, "right") - 1, 0, None)]))
        return i - i[0], ((t % 480) / 480).astype(np.float32)[:, None], g

    def span(self, a):
        m = min(self.ch, self.total - a)
        return m, min(self.total, a - (-m // JOC_H) * JOC_H + self.pad)

    def calc(self, a, m, p0, buf):
        pad, nch = self.pad, self.nch
        L = -(-m // JOC_H) * JOC_H
        raw = np.frombuffer(buf, np.uint8, m * nch * 3, (a - p0) * nch * 3).reshape(m, nch, 3).copy()
        y = av_read_caf32(io.BytesIO(buf), 0, nch, 0, len(buf) // (nch * 3))
        x = np.zeros((L + 2 * pad, len(self.use)), np.float32)
        q0 = p0 - (a - pad)
        x[q0:q0 + len(y)] = y[:, self.use]
        del y
        if x.any():
            v = x[pad:pad + m] + _joc_phase_chunk(x, self.gains(a - pad, len(x)), self.Hf, self.nfft, self.w)[:m]
            v = np.round(v.astype(np.float64) * 8388608.0)
            if not np.isfinite(v).all():
                raise RuntimeError(f"расчёт поправки дал неверные числа около {fmt_time(a / 48000)}")
            self.clip += int(((v > 8388607) | (v < -8388608)).sum())
            raw[:, self.use] = np.clip(v, -8388608, 8388607).astype(">i4").view(np.uint8).reshape(
                m, len(self.use), 4)[:, :, 1:]
        return raw.tobytes()

    def said(self, log):
        log("  DD+ Atmos: поворот фазы, который DME вносит в бока, тыл и верх, снят заранее — фаза выйдет как в "
            "оригинале" + (f" (перегрузка — {self.clip} отсчётов)" if self.clip else ""))


def joc_phase_master(master, out_master, runner, log=lambda t: None, prog=lambda *a: None):
    C = _JocCalc(master)
    f_au, f_mt = out_master + ".audio", out_master + ".metadata"
    other = os.path.dirname(os.path.abspath(out_master)) != C.base
    if os.path.abspath(f_au) == os.path.abspath(C.audio) or os.path.abspath(out_master) == os.path.abspath(master):
        raise RuntimeError("мастер с поправкой фазы пишется под другим именем")
    fb = C.nch * 3
    ok = False
    try:
        with open(C.audio, "rb") as fi, open(f_au, "wb") as fo:
            fo.write(fi.read(C.off))
            for a in range(0, C.total, C.ch):
                runner.check()
                prog(a / C.total, "фаза боков для DD+ (до DME)")
                m, p1 = C.span(a)
                p0 = max(0, a - C.pad)
                fi.seek(C.off + p0 * fb)
                fo.write(C.calc(a, m, p0, fi.read((p1 - p0) * fb)))
            fi.seek(C.off + C.total * fb)
            shutil.copyfileobj(fi, fo)
            fo.flush(); os.fsync(fo.fileno())
        t_ = re.sub(r"(^\s*audio:\s*)\S+", lambda q: q.group(1) + os.path.basename(f_au), C.text, count=1, flags=re.M)
        if other:
            shutil.copyfile(C.meta, f_mt)
            t_ = re.sub(r"(^\s*metadata:\s*)\S+", lambda q: q.group(1) + os.path.basename(f_mt), t_, count=1, flags=re.M)
        with open(out_master, "w", encoding="utf-8") as f:
            f.write(t_)
        ok = True
    finally:
        if not ok:
            for f in (out_master, f_au) + ((f_mt,) if other else ()):
                try: os.remove(f)
                except Exception: pass
    C.said(log)
    return out_master


JOC_JR = b"ADJOCPH1"
JOC_JR_HEAD = struct.Struct("<8s32sqqqq")
JOC_JR_DONE = struct.Struct("<8sq")
JOC_JR_CELL = struct.Struct("<qqqqI")


def joc_journal_size(nch):
    return 4096 + 2 * (4096 + (JOC_CH + JOC_FIR + JOC_PAD) * nch * 3)


def joc_journal_new(path, jid, master):
    _, an, _, _, _ = parse_atmos(master)
    audio = os.path.join(os.path.dirname(os.path.abspath(master)), os.path.basename(an))
    off, size, nch = caf_data(audio)
    total = min(size, os.path.getsize(audio) - off) // (nch * 3)
    cell = 4096 + (JOC_CH + JOC_FIR + JOC_PAD) * nch * 3
    with open(path, "wb") as f:
        f.write(JOC_JR_HEAD.pack(JOC_JR, jid.encode("ascii"), cell, JOC_CH, nch, total).ljust(4096, b"\0"))
        z = bytes(1 << 20)
        left = 2 * cell
        while left:
            n = min(left, len(z)); f.write(z[:n]); left -= n
        f.flush(); os.fsync(f.fileno())


def joc_journal_done(path, n):
    with open(path, "r+b") as f:
        f.seek(512)
        f.write(JOC_JR_DONE.pack(JOC_JR, n))
        f.flush(); os.fsync(f.fileno())
        f.truncate(4096)


def joc_journal_state(path):
    try:
        with open(path, "rb") as f:
            h = f.read(4096)
            sg, jid, cell, ch, nch, total = JOC_JR_HEAD.unpack(h[:JOC_JR_HEAD.size])
            if len(h) < 4096 or sg != JOC_JR:
                return None
            dn, n = JOC_JR_DONE.unpack(h[512:512 + JOC_JR_DONE.size])
            if dn == JOC_JR:
                return {"id": jid.decode("ascii"), "begun": True, "done": True, "upto": n / 48000 if n < total else None}
            begun = False
            for k in (0, 1):
                f.seek(4096 + k * cell)
                begun = begun or any(f.read(JOC_JR_CELL.size))
            return {"id": jid.decode("ascii"), "begun": begun, "done": False, "upto": None}
    except (OSError, struct.error, ValueError):
        return None


def joc_turned(work):
    h = joc_journal_state(os.path.join(work, JOC_JOURNAL))
    if h and h["begun"]:
        return "done" if h["done"] else "run"
    try:
        with open(os.path.join(work, "atmosdub_state.json"), encoding="utf-8") as f:
            ip = json.load(f).get("joc_inplace")
    except Exception:
        return None
    return None if not ip else "done" if ip.get("done") else "run"


def _joc_journal_open(path, jid, nch, total):
    why = ("Поправка фазы в мастере была прервана, а её журнал отката не найден или повреждён — этот мастер "
           "использовать нельзя. Нажмите «Поправить план ИИ» или «Начать заново»: мастер соберётся снова, разметка речи "
           "сохранится.")
    try:
        f = open(path, "r+b")
    except FileNotFoundError:
        raise JocPhaseBroken(why)
    try:
        h = f.read(4096)
        if len(h) < 4096:
            raise JocPhaseBroken(why)
        sg, id_, cell, ch, nch_, total_ = JOC_JR_HEAD.unpack(h[:JOC_JR_HEAD.size])
        if sg != JOC_JR or id_ != jid.encode("ascii") or nch_ != nch or total_ != total:
            raise JocPhaseBroken(why)
        best, dirty = None, 0
        for k in (0, 1):
            f.seek(4096 + k * cell)
            c = f.read(JOC_JR_CELL.size)
            a, p0, m, clip, crc = JOC_JR_CELL.unpack(c)
            if any(c):
                dirty |= 1 << k
            if not (0 <= p0 <= a < total and 0 < m <= ch) or (a - p0 + m) * nch * 3 > cell - 4096:
                continue
            f.seek(4096 + k * cell + 4096)
            b = f.read((a - p0 + m) * nch * 3)
            if len(b) == (a - p0 + m) * nch * 3 and zlib.crc32(b, zlib.crc32(c[:32])) == crc and \
                    (best is None or a > best[0]):
                best = (a, p0, m, clip, b, k)
        if best is None and dirty & 2:
            raise JocPhaseBroken(why)
        return f, cell, ch, best
    except BaseException:
        f.close()
        raise


def joc_phase_inplace(master, jpath, jid, runner, log=lambda t: None, prog=lambda *a: None, plain_rest=False):
    C = _JocCalc(master)
    fb = C.nch * 3
    jf, cell, ch, last = _joc_journal_open(jpath, jid, C.nch, C.total)
    if ch != C.ch:
        C = _JocCalc(master, ch)
    try:
        os.chmod(C.audio, 0o644)
    except Exception:
        pass
    with jf, open(C.audio, "r+b") as fh:
        def put(a, b):
            fh.seek(C.off + a * fb); fh.write(b)
            fh.flush(); os.fsync(fh.fileno())
        a, k, tail, tail0 = 0, 1, b"", 0
        if last:
            a, tail0, _, C.clip, b, k = last
            tail = b[:(a - tail0) * fb]
            put(a, b[len(tail):])
            k ^= 1
            log(f"  Поправка фазы в мастере: продолжение с {fmt_time(a / 48000)}")
        while a < C.total:
            runner.check()
            prog(a / C.total, "фаза боков для DD+ (до DME)")
            m, p1 = C.span(a)
            fh.seek(C.off + a * fb)
            buf = tail + fh.read((p1 - a) * fb)
            clip0 = C.clip
            try:
                new = C.calc(a, m, tail0, buf)
            except (OSError, Cancelled):
                raise
            except Exception as ex:
                if not plain_rest:
                    raise
                log(f"  ! Поправка фазы около {fmt_time(a / 48000)} не рассчитана ({ex}) — дальше звук без поправки")
                n = min(4800, len(tail) // fb)
                if n:
                    old = av_read_caf32(io.BytesIO(tail[-n * fb:]), 0, C.nch, 0, n).astype(np.float64)
                    cur = av_read_caf32(fh, C.off, C.nch, a - n, n).astype(np.float64)
                    q = np.linspace(0, 1, n)[:, None]
                    v = np.round((cur * (1 - q) + old * q) * 8388608.0)
                    put(a - n, np.clip(v, -8388608, 8388607).astype(">i4").view(np.uint8).reshape(
                        n, C.nch, 4)[:, :, 1:].tobytes())
                return a, C.total
            k ^= 1
            b = buf[:(a - tail0 + m) * fb]
            h = JOC_JR_CELL.pack(a, tail0, m, clip0, 0)[:32]
            jf.seek(4096 + k * cell)
            jf.write((h + struct.pack("<I", zlib.crc32(b, zlib.crc32(h)))).ljust(4096, b"\0"))
            jf.write(b)
            jf.flush(); os.fsync(jf.fileno())
            put(a, new)
            n = min(C.pad, a + m)
            tail0_ = max(tail0, a + m - n)
            tail = buf[(tail0_ - tail0) * fb:(a + m - tail0) * fb]
            tail0, a = tail0_, a + m
    C.said(log)
    return C.total, C.total


def joc_dme_master(work):
    try:
        f = open(os.path.join(work, JOC_DME_PATH), encoding="utf-8").read().strip()
        if f and os.path.isfile(f):
            return f
    except Exception:
        pass
    f = os.path.join(work, JOC_DME)
    if not os.path.isfile(f) and joc_turned(work) == "run":
        return ""
    return f if os.path.isfile(f) else os.path.join(work, "film_ru.atmos")


def joc_master_note(atmos):
    if os.path.basename(atmos) != "film_ru.atmos":
        return ""
    t_ = joc_turned(os.path.dirname(os.path.abspath(atmos)))
    if not t_:
        return ""
    if t_ == "run":
        return ("Этот мастер сейчас готовится для Dolby Media Encoder: звук переписан не весь. Дождитесь готового файла, а "
                "если работа остановлена — нажмите «Продолжить».")
    return ("Этот мастер уже подготовлен для Dolby Media Encoder: положение и громкость объектов верные, но бока, тыл и верх "
            "в сведении звучат иначе, чем в готовом DD+. Чтобы послушать, как будет, откройте готовый файл.")
