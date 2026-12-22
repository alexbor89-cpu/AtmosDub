





import os
import re
import json
import shutil
import subprocess

try:
    import numpy as np
except Exception:
    np = None

WM_TAG = "AtmosDub"
WM_LEN = 48000
WM_BAND = (17000.0, 20000.0)
WM_DB = -80.0
WM_SEED = 0xA7D0B
WM_Z = 12.0
TI_BLK = 24000
TI_FR = 2400
TI_QUIET_DB = -50.0
TI_SEG = 30 * 48000
TI_WN, TI_WH = 2000, 1000
TI_ORG, TI_REP = 0.55, 0.35


def wm_tags_xml(folder):
    os.makedirs(folder, exist_ok=True)
    p = os.path.join(folder, "atmosdub_tags.xml")
    with open(p, "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<Tags>\n  <Tag>\n'
                f'    <Simple><Name>ENCODED_BY</Name><String>{WM_TAG}</String></Simple>\n'
                '  </Tag>\n</Tags>\n')
    return p


def wm_strip_tags(cmd):
    out, skip = [], False
    for x in cmd:
        if skip:
            skip = False
            continue
        if x == "--tags":
            skip = True
            continue
        out.append(x)
    return out


def wm_pn(j):
    rng = np.random.default_rng(WM_SEED + 7919 * int(j))
    sp = np.zeros(WM_LEN // 2 + 1, np.complex128)
    fr = np.fft.rfftfreq(WM_LEN, 1 / 48000)
    m = (fr >= WM_BAND[0]) & (fr <= WM_BAND[1])
    sp[m] = np.exp(2j * np.pi * rng.random(int(m.sum())))
    x = np.fft.irfft(sp, WM_LEN)
    return x / (np.sqrt(np.mean(x ** 2)) + 1e-30)


def _caf_ints(fh, off, nch, f0, n):
    fh.seek(off + f0 * nch * 3)
    u = np.frombuffer(fh.read(n * nch * 3), dtype=np.uint8)
    u = u[: (len(u) // (nch * 3)) * nch * 3].reshape(-1, nch, 3).astype(np.int32)
    v = (u[..., 0] << 16) | (u[..., 1] << 8) | u[..., 2]
    return v - ((v & 0x800000) << 1)


def wm_embed(atmos_path, log=lambda t: None):
    if np is None:
        raise RuntimeError("нужен numpy")
    text, an, mn, ids, beds = parse_atmos(atmos_path)
    audio = os.path.join(os.path.dirname(os.path.abspath(atmos_path)), os.path.basename(an))
    side = audio + ".wm"
    st_ = os.stat(audio)
    try:
        if open(side, encoding="utf-8").read().strip() == f"{st_.st_size} {int(st_.st_mtime)}":
            log("  Метка AtmosDub в звуке уже стоит")
            return False
    except Exception:
        pass
    off, size, nch = caf_data(audio)
    total = size // (nch * 3)
    objs = list(range(beds, nch))
    if not objs:
        log("  Метка AtmosDub: в мастере нет объектов — не ставится")
        return False
    amp = 10 ** (WM_DB / 20) / np.sqrt(len(objs)) * 8388608.0
    pns = {k: np.round(wm_pn(k - beds + 1) * amp).astype(np.int32) for k in objs}
    step = 10 * 48000
    with open(audio, "r+b") as fh:
        for f0 in range(0, total, step):
            n = min(step, total - f0)
            v = _caf_ints(fh, off, nch, f0, n)
            idx = (np.arange(f0, f0 + len(v)) % WM_LEN)
            for k in objs:
                v[:, k] += pns[k][idx]
            np.clip(v, -8388608, 8388607, out=v)
            q = v.astype(">i4").view(np.uint8).reshape(len(v), nch, 4)[:, :, 1:]
            fh.seek(off + f0 * nch * 3)
            fh.write(q.tobytes())
    st_ = os.stat(audio)
    with open(side, "w", encoding="utf-8") as f:
        f.write(f"{st_.st_size} {int(st_.st_mtime)}")
    log(f"  Метка AtmosDub поставлена в звук ({len(objs)} объектов, неслышно: 17–20 кГц, {WM_DB:.0f} дБ)")
    return True


class WmFold:

    def __init__(self, nobj):
        self.acc = np.zeros((nobj, WM_LEN))
        self.cnt = np.zeros(WM_LEN)

    def add(self, x, f0):
        n = len(x)
        pos = 0
        while pos < n:
            p0 = (f0 + pos) % WM_LEN
            m = min(n - pos, WM_LEN - p0)
            self.acc[:, p0:p0 + m] += x[pos:pos + m].T
            self.cnt[p0:p0 + m] += 1
            pos += m

    def detect(self, check=lambda: None):
        fr = np.fft.rfftfreq(WM_LEN, 1 / 48000)
        band = (fr >= WM_BAND[0]) & (fr <= WM_BAND[1])
        F = np.fft.rfft(self.acc, axis=1)
        best, hits = 0.0, 0
        P = {j: np.fft.rfft(wm_pn(j)) for j in range(1, max(17, len(self.acc) + 1))}
        for i in range(len(self.acc)):
            check()
            zi = 0.0
            for j, Pj in P.items():
                c = np.fft.irfft(np.where(band, F[i] * np.conj(Pj), 0), WM_LEN)
                a = np.abs(c)
                k = int(np.argmax(a))
                rest = np.delete(a, np.arange(k - 50, k + 51) % WM_LEN)
                z = float(a[k] / (np.sqrt(np.mean(rest ** 2)) + 1e-30))
                zi = max(zi, z)
            best = max(best, zi)
            hits += zi >= WM_Z
        return best, hits



class TiNeed(RuntimeError):

    def __init__(self, text, soft=False):
        super().__init__(text)
        self.soft = soft


def ti_need(t, tools):
    if t is None:
        return None
    if t.get("joc"):
        return None if find_cavernize() else "Cavernize"
    if t.get("dtsx"):
        return None if find_dtsx() else AV_DTSX_TOOL
    return None if tools.get("truehdd") else "truehdd"


TI_CAV_GAIN = -3.0116117


def ti_gains(meta, base=0.0):
    ev, cur, pos = {}, None, 0
    with open(meta, encoding="utf-8") as f:
        for line in f:
            m = re.match(r"\s*-\s*ID:\s*(\d+)", line)
            if m:
                cur = int(m.group(1))
                continue
            m = re.match(r"\s*samplePos:\s*(\d+)", line)
            if m:
                pos = int(m.group(1))
                continue
            m = re.match(r"\s*gain:\s*(\S+)", line)
            if m and cur is not None:
                try:
                    g = float(m.group(1).replace(".inf", "inf")) - base
                except ValueError:
                    continue
                ev.setdefault(cur, []).append((pos, g))
    return {i: (np.array([p for p, _ in v]), np.array([g for _, g in v])) for i, v in ev.items()}


def ti_gain_at(gains, oid, smp):
    if oid not in gains:
        return np.ones(len(smp))
    p, g = gains[oid]
    return 10 ** (np.maximum(g[np.clip(np.searchsorted(p, smp, "right") - 1, 0, len(p) - 1)], -200.0) / 10)


def ti_pick_tracks(trs):
    def unk_(t):
        return (t["lang"] or "und") in ("und", "mis", "mul", "zxx", "unk")
    def ru_(t):
        return t["lang"] in ("rus", "ru") or re.search(r"рус|rus", t.get("title") or "", re.I)
    def en_(t):
        return t["lang"] in ("eng", "en") or re.search(r"eng|ориг|orig", t.get("title") or "", re.I)
    atm = [t for t in trs if t.get("atmos") or (t["codec"] == "truehd" and t["channels"] >= 8)]
    atm += [t for t in trs if t.get("joc")]
    atm += [t for t in trs if t.get("dtsx")]
    ru = next((t for t in atm if ru_(t)), None)
    ens = [t for t in atm if t is not ru and not (t.get("joc") and ru_(t))]
    if ru is not None and ru.get("joc"):
        ens.sort(key=lambda t: not t.get("joc"))
    en = next((t for t in ens if en_(t)), None)
    if ru is None:
        ru = next((t for t in atm if t is not en and unk_(t)), None)
    if en is None:
        en = next((t for t in ens if t is not ru), None)
    dub = next((t for t in trs if t is not ru and t is not en and (t not in atm or t.get("joc") or t.get("dtsx")) and ru_(t)
                and t["channels"] >= 6), None)
    return ru, en, dub


def _ti_xcorr(a, b, maxlag=48000):
    n = 1 << int(np.ceil(np.log2(len(a) + len(b))))
    c = np.fft.irfft(np.fft.rfft(b, n) * np.conj(np.fft.rfft(a, n)), n)
    cc = np.concatenate([c[-maxlag:], c[:maxlag + 1]])
    k = int(np.argmax(np.abs(cc)))
    return k - maxlag, float(np.abs(cc[k]) / (np.sqrt(np.sum(a ** 2) * np.sum(b ** 2)) + 1e-30))


def _ti_xcorr_env(a, b, maxlag=48000):
    n = 1 << int(np.ceil(np.log2(len(a) + len(b))))
    X = np.zeros(n, np.complex128)
    X[:n // 2 + 1] = np.fft.rfft(b, n) * np.conj(np.fft.rfft(a, n))
    X[1:n // 2] *= 2
    c = np.abs(np.fft.ifft(X))
    cc = np.concatenate([c[-maxlag:], c[:maxlag + 1]])
    k = int(np.argmax(cc))
    return k - maxlag, float(cc[k] / (np.sqrt(np.sum(a ** 2) * np.sum(b ** 2)) + 1e-30))


def _ti_bands():
    e = [3]
    while e[-1] < 500:
        e.append(min(500, e[-1] + max(3, min(12, e[-1] // 4))))
    return np.array(e)


def _ti_found(Cxx, Cyx, ey):
    s = 1 / np.sqrt(np.diagonal(Cxx, axis1=2, axis2=3).real + 1e-9)
    A = Cxx * s[..., :, None] * s[..., None, :] + 1e-3 * np.eye(Cxx.shape[-1])
    B = Cyx * s[..., None, :]
    S = np.linalg.solve(A, B.conj().swapaxes(2, 3))
    return np.clip(np.einsum("bfyx,bfxy->bfy", B, S).real, 0, ey).sum(1)


def ti_same(xr, xe, nr, ne, check=lambda: None):
    ed = _ti_bands()
    w = np.hanning(TI_WN).astype(np.float32)

    def spec(x, n_):
        check()
        v = np.lib.stride_tricks.sliding_window_view(x[:n_ * TI_BLK].astype(np.float32).reshape(n_, TI_BLK, -1),
                                                     TI_WN, axis=1)[:, ::TI_WH]
        return np.stack([np.fft.rfft(v[:, :, k] * w, axis=2)[:, :, ed[0]:ed[-1]].astype(np.complex64)
                         for k in range(x.shape[1])], 3).transpose(0, 2, 3, 1)

    def cov(p, q):
        check()
        return np.add.reduceat(p @ q.conj().swapaxes(2, 3), ed[:-1] - ed[0], axis=1).astype(np.complex128)
    out = [[], [], []]
    for b0 in range(0, len(xr) // TI_BLK, 20):
        check()
        n_ = min(20, len(xr) // TI_BLK - b0)
        Sr, Se = spec(xr[b0 * TI_BLK:], n_), spec(xe[b0 * TI_BLK:], n_)
        Crr, Cee, Cre = cov(Sr, Sr), cov(Se, Se), cov(Sr, Se)
        er, ee = np.diagonal(Crr, axis1=2, axis2=3).real, np.diagonal(Cee, axis1=2, axis2=3).real
        check()
        out[0].append((_ti_found(Cee, Cre, er) / (er.sum(1) + 1e-9))[:, -nr:].T)
        check()
        out[1].append((_ti_found(Crr, Cre.conj().swapaxes(2, 3), ee) / (ee.sum(1) + 1e-9))[:, -ne:].T)
        c2 = np.abs(Cre[:, :, -nr:, -ne:]) ** 2
        out[2].append(np.sqrt((c2 / (ee[:, :, None, -ne:] + 1e-9)).sum(1) / (er.sum(1)[:, -nr:, None] + 1e-9) *
                              (c2 / (er[:, :, -nr:, None] + 1e-9)).sum(1) / (ee.sum(1)[:, None, -ne:] + 1e-9)
                              ).transpose(2, 1, 0))
    return [np.concatenate(o, -1) for o in out]


def _ti_lfe_same(a, b):
    n = 16384
    w = np.hanning(n)
    A, B = (np.fft.rfft(np.lib.stride_tricks.sliding_window_view(x, n)[::n // 4] * w, axis=1)[:, 6:42] for x in (a, b))
    ed = np.arange(0, 36, 3)
    f = lambda p, q: np.add.reduceat((p * q.conj()).sum(0), ed)
    eb = f(B, B).real
    return float((np.abs(f(B, A)) ** 2 / (f(A, A).real + 1e-12)).sum() / (eb.sum() + 1e-12))


def ti_analyze(path, tools, R, log, prog, a=0.0, dur=300.0, use_model=False, abort=lambda: False):
    if np is None:
        raise RuntimeError("нужен numpy")
    db = lambda e: 10 * np.log10(np.maximum(e, 1e-20))
    lines, D = [], {"file": path}
    tmp = tmp_own(os.path.join(TOOLS, "_trackinfo"))
    os.makedirs(tmp, exist_ok=True)
    if path.lower().endswith(".atmos"):
        a = 0.0

    def tname(t):
        nm = {"truehd": "TrueHD", "eac3": "E-AC-3", "ac3": "AC-3", "dts": "DTS", "flac": "FLAC",
              "aac": "AAC", "opus": "Opus"}.get(t.get("codec"), t.get("codec") or "?")
        if t.get("atmos") or t.get("joc") or (t.get("codec") == "truehd" and t.get("channels", 0) >= 8):
            nm += " Atmos"
        elif t.get("dtsx"):
            nm = (t.get("profile") or "DTS:X") + " (Atmos из DTS:X)"
        elif t.get("codec") == "dts" and t.get("profile"):
            nm = t["profile"]
        ch = t.get("channels", 0)
        s = f"№ {t['index']:<3} {nm} {({8: '7.1', 6: '5.1', 2: '2.0', 1: '1.0'}.get(ch) or str(ch) + ' кан.')}"
        if t.get("lang") and t["lang"] != "und":
            s += f", {t['lang']}"
        if t.get("title"):
            s += f"   «{t['title']}»"
        return s
    try:
        if path.lower().endswith(".atmos"):
            trs, ru, en, dub, info = [], {"index": 0, "title": os.path.basename(path)}, None, None, {}
        else:
            info = ffprobe_json(tools["ffprobe"], path)
            trs = audio_tracks(info)
            ru, en, dub = ti_pick_tracks(trs)
        if ru is None:
            oth = [t for t in trs if av_has_obj(t) or (t["codec"] == "truehd" and t["channels"] >= 8)]
            if oth:
                raise RuntimeError("в файле нет русской дорожки Atmos.\n\nAtmos есть только на другом языке:\n" +
                                   "\n".join("  " + tname(t) for t in oth) +
                                   "\n\nЭто окно разбирает русскую дорожку. Объекты остальных дорожек показывает "
                                   "«Карта Atmos».")
            raise RuntimeError("в файле нет дорожки Dolby Atmos (TrueHD или DD+) или DTS:X")
        en_no, need = None, (ti_need(ru, tools) if trs else None)
        if need == "Cavernize":
            raise TiNeed("Объекты DD+ Atmos раскрывает Cavernize — он ещё не установлен. Основная программа → "
                         "«Инструменты» → «Cavernize» → «Скачать».", True)
        if need == AV_DTSX_TOOL:
            raise TiNeed(AV_DTSX_NEED, True)
        if need:
            raise TiNeed(f"Не найдены компоненты: {need}. Установите их в основной программе: «Инструменты».")
        if en and ti_need(en, tools):
            en_no, en = (en, ti_need(en, tools)), None
        joc = bool(ru.get("joc") or (en and en.get("joc")))

        xdt = bool(ru.get("dtsx") or (en and en.get("dtsx")))
        joc = joc or xdt
        tag_ = ""
        for s_ in (info.get("streams") or []):
            if s_.get("index") == ru.get("index"):
                tag_ = " ".join(str(v) for k, v in (s_.get("tags") or {}).items() if WM_TAG.lower() in str(v).lower())
        D["tag"] = bool(tag_)
        def cut(t, nm, p0, p1):
            def pr(f, m=""):
                R.check()
                prog(p0 + (p1 - p0) * f, m)
            return av_cut_and_decode(tools, path, t["index"], a, dur, os.path.join(tmp, nm), R, log, pr)
        atm_r, st_r = cut(ru, "ru", 0.0, 0.25)
        if abort():
            return None, None
        try:
            atm_e, st_e = (cut(en, "en", 0.25, 0.5) if en else (None, None))
        except Cancelled:
            raise
        except Exception as ex:
            if not (en and en.get("dtsx")):
                raise


            log(f"  ! объекты DTS:X оригинала не раскрыты: {ex}")
            shutil.rmtree(os.path.join(tmp, "en"), ignore_errors=True)
            en_no, en, atm_e, st_e = (en, "ошибка dtsx-decode"), None, None, None
        def open_(atm):
            text, an, mn, ids, beds = parse_atmos(atm)
            audio = os.path.join(os.path.dirname(os.path.abspath(atm)), os.path.basename(an))
            off, size, nch = caf_data(audio)
            bed = re.search(r"bedInstances:(.*?)(?:^\s*objects:|\Z)", text, re.M | re.S)
            bn = re.findall(r"channel:\s*(\w+)", bed.group(1)) if bed else []
            return dict(audio=audio, off=off, nch=nch, total=size // (nch * 3), beds=beds,
                        meta=os.path.join(os.path.dirname(os.path.abspath(atm)), os.path.basename(mn)), ids=ids,
                        lfe=bn.index("LFE") if "LFE" in bn else None,
                        cav=bool(re.search(r"creationTool:\s*Cavern", text)))
        Ar = open_(atm_r)
        Ae = open_(atm_e) if atm_e else None
        nob = Ar["nch"] - Ar["beds"]
        noe = (Ae["nch"] - Ae["beds"]) if Ae else 0
        use_g = joc or Ar["cav"] or bool(Ae and Ae["cav"])
        for A_ in (Ar, Ae):
            R.check()
            if A_:
                A_["g"] = ti_gains(A_["meta"], TI_CAV_GAIN if A_["cav"] else 0.0) if use_g and os.path.isfile(A_["meta"]) else {}
        S0 = E0 = 0
        if Ae:
            n_ = min(30 * 48000, Ar["total"], Ae["total"])
            with open(Ar["audio"], "rb") as fr_, open(Ae["audio"], "rb") as fe_:
                xr = av_read_caf(fr_, Ar["off"], Ar["nch"], 0, n_)
                xe = av_read_caf(fe_, Ae["off"], Ae["nch"], 0, n_)
            R.check()
            if joc:
                L, c = _ti_xcorr_env(xe.sum(1), xr.sum(1))
                if c < 0.3 and Ar["lfe"] is not None and Ae["lfe"] is not None:
                    L2, c2 = _ti_xcorr_env(xe[:, Ae["lfe"]], xr[:, Ar["lfe"]])
                    L, c = (L2, c2) if c2 > 0.5 else (L, c)
            else:
                L, c = _ti_xcorr(xe[:, 0], xr[:, 0]) if Ar["beds"] and Ae["beds"] else (0, 0.0)
                if c < 0.5:
                    L, c = _ti_xcorr(xe.sum(1), xr.sum(1))
            if c < (0.3 if joc else 0.5):
                R.check()
                L2, c2 = (_ti_xcorr_env if joc else _ti_xcorr)(xe.sum(1), xr.sum(1), min(480000, n_ // 2))
                L, c = (L2, c2) if c2 > 0.5 else (L, c)
            R.check()
            S0, E0 = (L, 0) if L > 0 else (0, -L)
            D["lfe_same"] = None
            if joc:
                if Ar["lfe"] is not None and Ae["lfe"] is not None:
                    m_ = min(n_ - S0, n_ - E0)
                    le_, lr_ = xe[E0:E0 + m_, Ae["lfe"]], xr[S0:S0 + m_, Ar["lfe"]]
                    if min(db(np.mean(le_ ** 2)), db(np.mean(lr_ ** 2))) > -70:
                        D["lfe_sim"] = min(_ti_lfe_same(le_, lr_), _ti_lfe_same(lr_, le_)) if m_ >= 48000 else \
                            _ti_xcorr(le_, lr_, 2400)[1]
                        g_ = [ti_gain_at(A_["g"], A_["ids"][A_["lfe"]], np.zeros(1))[0] for A_ in (Ar, Ae)]
                        D["lfe_db"] = float(db(np.sum(lr_ ** 2) * g_[0]) - db(np.sum(le_ ** 2) * g_[1]))
                    elif max(db(np.mean(le_ ** 2)), db(np.mean(lr_ ** 2))) > -60:
                        D["lfe_sim"], D["lfe_db"] = 0.0, 0.0
            elif Ar["beds"] and Ae["beds"]:
                m_ = min(n_ - S0, n_ - E0)
                d_ = xr[S0:S0 + m_, 0] - xe[E0:E0 + m_, 0]
                if max(np.mean(xe[E0:E0 + m_, 0] ** 2), np.mean(xr[S0:S0 + m_, 0] ** 2)) > 1e-12:
                    D["lfe_same"] = float(db(np.sum(d_ ** 2)) - db(np.sum(xe[E0:E0 + m_, 0] ** 2)))
            del xr, xe
        tot = min(Ar["total"] - S0, (Ae["total"] - E0) if Ae else 10 ** 12) // TI_BLK * TI_BLK
        if tot <= 0:
            raise RuntimeError("в этом отрезке меньше 0,5 с звука" + (", общего для обеих дорожек" if Ae else "") +
                               ". Возьмите начало раньше или отрезок длиннее.")
        nb = tot // TI_BLK
        nf = tot // TI_FR
        DB = None
        if dub and Ae:
            prog(0.5, "дубляж")

            def plain(t, nm, dur_):
                raw = os.path.join(tmp, nm)
                cmd = [tools["ffmpeg"], "-v", "error", "-y", "-ss", f"{a:.3f}", "-i", path, "-map", f"0:{t['index']}",
                       "-t", f"{dur_:.3f}"]
                cmd += ["-af", "aresample=async=1:first_pts=0"]
                cmd += ["-ar", "48000", "-f", "f32le", "-acodec", "pcm_f32le", raw]
                code, o = R.run(cmd)
                return np.memmap(raw, dtype="<f4", mode="r").reshape(-1, t["channels"]) \
                    if code == 0 and os.path.isfile(raw) and os.path.getsize(raw) else None
            DB = plain(dub, "dub.f32", dur + 2)
            if DB is not None:
                ci_ = 2 if dub["channels"] >= 3 else 0
                xr, D["dub_base"] = None, 0
                RB = plain(ru, "ru.f32", 30.0)
                if RB is not None:
                    xr = np.asarray(RB[:, 2 if RB.shape[1] >= 3 else 0], np.float64)
                    del RB
                Ld, cd = _ti_xcorr(xr, np.asarray(DB[:len(xr) + 48000, ci_], np.float64)) if xr is not None else (0, 0.0)
                D["dub_lag"], D["dub_corr"] = Ld, cd
                DB = True
        ES = None
        if use_model and Ae:
            if not bandit_ready("kim"):
                D["kim_missing"] = True
            else:
                ES = np.zeros((max(nob, noe), nb))
                Lc, Pd = int(120 * 48000), int(3 * 48000)
                with open(Ae["audio"], "rb") as fe_:
                    for c0 in range(0, tot, Lc):
                        if abort():
                            return None, None
                        prog(0.55 + 0.3 * c0 / max(tot, 1), "английская речь — модель Kim")
                        c1 = min(tot, c0 + Lc)
                        a0, b0 = max(0, c0 - Pd), min(tot, c1 + Pd)
                        xe = av_read_caf(fe_, Ae["off"], Ae["nch"], E0 + a0, b0 - a0)
                        sigs = {f"ob{k:03d}": xe[:, Ae["beds"] + k] for k in range(noe)
                                if float(np.mean(xe[:, Ae["beds"] + k] ** 2)) > 1e-12}
                        st_ = _bandit_chunk("kim", tools, sigs, R, log) if sigs else {}
                        for nm, v in st_.items():
                            k = int(nm[2:])
                            v = np.asarray(v[c0 - a0:c1 - a0], np.float64)
                            m = len(v) // TI_BLK
                            ES[k, c0 // TI_BLK:c0 // TI_BLK + m] = (v[:m * TI_BLK].reshape(m, TI_BLK) ** 2).sum(1)
                if not _KIM_STAT.get("in"):
                    _kim_stat_flush()
        eo = np.zeros((noe, nb)); eh = np.zeros((nob, nb)); oh = np.zeros((noe, nob, nb))
        eof = np.zeros((noe, nf)); ehf = np.zeros((nob, nf))
        ebr, ebe = np.zeros(nb), np.zeros(nb)
        if joc and Ae:
            fr, fe, fp = np.zeros((nob, nb)), np.zeros((noe, nb)), np.zeros((noe, nob, nb))
            nolfe = lambda A_: [k for k in range(A_["nch"]) if k != A_["lfe"]]

        def bed_e(x, A_, p0, n_):
            e = np.zeros(n_)
            for k in range(A_["beds"]):
                if k != A_["lfe"]:
                    e += (x[:n_ * TI_BLK, k].reshape(n_, TI_BLK) ** 2).sum(1) * \
                        ti_gain_at(A_["g"], A_["ids"][k], p0 + (np.arange(n_) + 0.5) * TI_BLK)
            return e
        fold = WmFold(nob)
        fr_ = open(Ar["audio"], "rb"); fe_ = open(Ae["audio"], "rb") if Ae else None
        try:
            for s in range(0, tot, TI_SEG):
                if abort():
                    return None, None
                prog(0.85 + 0.12 * s / max(tot, 1), "подсчёт по объектам")
                m = min(TI_SEG, tot - s)
                mb, mf = m // TI_BLK, m // TI_FR
                i0, f0 = s // TI_BLK, s // TI_FR
                xr = av_read_caf(fr_, Ar["off"], Ar["nch"], S0 + s, m)
                if joc and Ae:
                    ebr[i0:i0 + mb] = bed_e(xr, Ar, S0 + s, mb)
                    xr_ = xr[:, nolfe(Ar)]
                xr = xr[:, Ar["beds"]:]
                fold.add(xr, S0 + s)
                R.check()
                for j in range(nob):
                    h = xr[:mb * TI_BLK, j].reshape(mb, TI_BLK)
                    eh[j, i0:i0 + mb] = (h * h).sum(1)
                    ehf[j, f0:f0 + mf] = (xr[:mf * TI_FR, j].reshape(mf, TI_FR) ** 2).sum(1)
                if fe_:
                    xe = av_read_caf(fe_, Ae["off"], Ae["nch"], E0 + s, m)
                    if joc:
                        ebe[i0:i0 + mb] = bed_e(xe, Ae, E0 + s, mb)
                        if nob and noe and mb:
                            fr[:, i0:i0 + mb], fe[:, i0:i0 + mb], fp[:, :, i0:i0 + mb] = \
                                ti_same(xr_, xe[:, nolfe(Ae)], nob, noe, R.check)
                    xe = xe[:, Ae["beds"]:]
                    for i in range(noe):
                        R.check()
                        o = xe[:mb * TI_BLK, i].reshape(mb, TI_BLK)
                        eo[i, i0:i0 + mb] = (o * o).sum(1)
                        eof[i, f0:f0 + mf] = (xe[:mf * TI_FR, i].reshape(mf, TI_FR) ** 2).sum(1)
                        for j in range(nob):
                            oh[i, j, i0:i0 + mb] = (o * xr[:mb * TI_BLK, j].reshape(mb, TI_BLK)).sum(1)
        finally:
            fr_.close()
            if fe_:
                fe_.close()
        if use_g:
            tb, tf = (np.arange(nb) + 0.5) * TI_BLK, (np.arange(nf) + 0.5) * TI_FR
            for j in range(nob):
                o_ = Ar["ids"][Ar["beds"] + j]
                g_ = ti_gain_at(Ar["g"], o_, S0 + tb)
                eh[j] *= g_; ehf[j] *= ti_gain_at(Ar["g"], o_, S0 + tf)
                oh[:, j] *= np.sqrt(g_)
            for i in range(noe):
                o_ = Ae["ids"][Ae["beds"] + i]
                g_ = ti_gain_at(Ae["g"], o_, E0 + tb)
                eo[i] *= g_; eof[i] *= ti_gain_at(Ae["g"], o_, E0 + tf)
                oh[i] *= np.sqrt(g_)
                if ES is not None:
                    ES[i] *= g_
        prog(0.98, "метка AtmosDub")
        wz, wh = fold.detect(R.check)
        D["wm_z"], D["wm_objects"] = wz, wh

        def num(v, d=1):
            v = round(float(v), d) + 0.0
            return f"{v:.{d}f}".replace(".", ",").replace("-", "−")

        def sdb(v):
            if v is None or not np.isfinite(v):
                return "—"
            if v < -80:
                return "тишина"
            v = round(float(v), 1) + 0.0
            return ("+" if v > 0 else "") + num(v) + " дБ"

        def hms(s):
            s = int(round(s))
            return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}"

        def kv(k, v, w=27):
            return "  " + k.ljust(w) + v

        def table(cols, rows):
            out = ["  " + "".join(h.rjust(w) for h, w in cols)]
            for r in rows:
                if isinstance(r, str):
                    out.append("  " + r)
                    continue
                out.append("  " + "".join(str(c).rjust(cols[i][1]) for i, c in enumerate(r)))
            return out

        lines = [f"Файл:      {os.path.basename(path)}",
                 f"Отрезок:   {hms(a)} – {hms(a + Ar['total'] / 48000)}", "", "ДОРОЖКИ"]
        if trs:
            lines.append(kv("Русский Atmos", tname(ru), 16))
            lines.append(kv("Оригинал", tname(en) if en else tname(en_no[0]) if en_no else "не найден", 16))
            lines.append(kv("Дубляж", tname(dub) if dub else "не найден", 16))
            rest = len(trs) - sum(1 for t in (ru, en or en_no, dub) if t is not None)
            if rest > 0:
                lines.append(f"  Остальные дорожки ({rest}) в анализе не участвуют.")
        else:
            lines.append(kv("Русский Atmos", os.path.basename(path), 16))

        lines += ["", "РУССКИЙ ATMOS"]
        wm_ = wz >= WM_Z
        lines.append(kv("Сделан в AtmosDub",
                        "да — метка есть в звуке и в свойствах файла" if wm_ and D["tag"] else
                        "да — метка есть в звуке (в свойствах файла её нет)" if wm_ else
                        "да — метка есть в свойствах файла (в звуке DD+ она не сохраняется)" if D["tag"] and ru.get("joc") else
                        "неизвестно — в звуке DD+ метка не сохраняется, в свойствах файла её нет" if ru.get("joc") else
                        "метка только в свойствах файла, в звуке её нет" if D["tag"] else
                        "нет — метки AtmosDub нет"))
        lines.append(kv("Состав", f"каналов (bed) {Ar['beds']}, объектов {nob}"))
        if Ae and (noe != nob or Ae["beds"] != Ar["beds"]):
            lines.append(kv("", f"у оригинала: каналов (bed) {Ae['beds']}, объектов {noe}"))
        if Ae:
            if joc and (ebr.any() or ebe.any()):
                D["loud"] = float(db(eh.sum() + ebr.sum()) - db(eo.sum() + ebe.sum()))
                lines.append(kv("Громкость без сабвуфера", ("молчит" if D["loud"] < -80 else sdb(D["loud"]) + " к оригиналу")))
            else:
                D["loud"] = float(db(eh.sum()) - db(eo.sum()))
                lines.append(kv("Громкость объектов", ("молчит" if D["loud"] < -80 else sdb(D["loud"]) + " к оригиналу")))
            if D.get("lfe_sim") is not None:
                lines.append(kv("Сабвуфер (LFE)", ("как в оригинале" if D["lfe_sim"] > 0.8 else
                                                   "почти как в оригинале" if D["lfe_sim"] > 0.6 else
                                                   "отличается от оригинала") +
                                (f", громкость {sdb(D['lfe_db'])}" if abs(D["lfe_db"]) >= 1 and D["lfe_sim"] > 0.6 else "")))
            if D.get("lfe_same") is not None:
                lines.append(kv("Сабвуфер (LFE)", "как в оригинале" if D["lfe_same"] < -40 else "отличается от оригинала"))
        if DB is not None:
            ms_ = (D["dub_base"] - D["dub_lag"]) / 48.0
            lines.append(kv("Синхронность с дубляжом",
                            "не удалось определить" if D["dub_corr"] < 0.3 else
                            "совпадает" if abs(ms_) < 20 else
                            f"русский Atmos позже дубляжа на {num(ms_, 0)} мс" if ms_ > 0 else
                            f"русский Atmos раньше дубляжа на {num(-ms_, 0)} мс"))

        mp = {}
        if Ae:
            M = np.abs(oh.sum(2)) / np.sqrt(np.outer(eo.sum(1), eh.sum(1)) + 1e-30)
            onb = (db(eo / TI_BLK) > -60)[:, None, :] & (db(eh / TI_BLK) > -60)[None, :, :]
            fhb = oh ** 2 / np.maximum(eo[:, None, :] * eh[None, :, :], 1e-30)
            Sh = ((fhb > 0.7) & onb).sum(2) / np.maximum(onb.sum(2), 1)
            smin = 0.02
            if joc:
                M = Sh = (fp * onb).sum(2) / np.maximum(onb.sum(2), 4)
                k_ = np.arange(min(noe, nob))
                Sh[k_, k_] += 0.05
                smin = 0.35
            del onb, fhb
            used_i = set()
            Sm = Sh.copy()
            for _ in range(min(noe, nob)):
                i_, j_ = np.unravel_index(int(np.argmax(Sm)), Sm.shape)
                if Sm[i_, j_] < smin:
                    break
                mp[int(j_)] = int(i_); used_i.add(int(i_))
                Sm[i_, :] = -1; Sm[:, j_] = -1
            mp_ok = set(mp)
            for j in range(nob):
                if j in mp:
                    continue
                free = [i for i in range(noe) if i not in used_i]
                if not free:
                    mp[j] = noe
                    continue
                b_ = max(free, key=lambda i: (M[i, j], i == j))
                if j in free and M[j, j] >= M[b_, j] - 1e-9:
                    b_ = j
                mp[j] = b_; used_i.add(b_)

        T = dict(on=0, org=0, rep=0, j=0, S=0, Sk=0, un=0)
        DLr, DLs, rows, jobj = [], [], [], []
        for j in range(nob):
            if not Ae:
                on = db(eh[j] / TI_BLK) > -60
                rows.append(f"{j + 1:>6}    не звучит" if not on.any() else
                            (j + 1, num(on.sum() / 2) + " с", sdb(db(eh[j][on].mean()) - db(TI_BLK))))
                continue
            i = mp.get(j, j)
            if i >= noe:
                rows.append(f"{j + 1:>6}    нет пары в оригинале")
                continue
            o_, h_, x_ = eo[i], eh[j], oh[i, j]
            on = db(np.maximum(o_, h_) / TI_BLK) > -60
            if not on.any():
                rows.append(f"{j + 1:>6}    не звучит")
                continue
            fh = x_ ** 2 / np.maximum(o_ * h_, 1e-20)
            org = on & (fh > 0.7)
            rep = on & (fh < 0.3) & (db(np.maximum(o_, h_) / TI_BLK) > TI_QUIET_DB)
            if joc:
                on = db(np.maximum(o_, h_) / TI_BLK) > TI_QUIET_DB
                if not on.any():
                    rows.append(f"{j + 1:>6}    почти тишина — не определить")
                    continue
                f_ = np.minimum(np.where(db(h_ / TI_BLK) > -60, fr[j], 1.0), np.where(db(o_ / TI_BLK) > -60, fe[i], 1.0))
                org, rep = on & (f_ > TI_ORG), on & (f_ < TI_REP)
                T["un"] += int((on & ~org & ~rep).sum())
                if (org | rep).sum() * 2 < on.sum():
                    T["un"] += int((org | rep).sum())
                    rows.append(f"{j + 1:>6}    не определить — " + ("звук объекта разошёлся по другим объектам"
                                if xdt and not (ru.get("joc") or (en and en.get("joc"))) else
                                "при сжатии DD+ звук объекта смешан с соседними"))
                    continue
                on = org | rep
            dl = db(h_[rep]) - db(o_[rep]) if rep.any() else np.array([])
            DLr += list(dl[np.isfinite(dl)])
            d_ = np.abs(np.diff(db(ehf[j]))); do = np.abs(np.diff(db(eof[i]))); onf = db(eof[i] / TI_FR) > -55
            ok_ = (d_ > 6) & (do < 3) & onf[1:] & onf[:-1]
            if joc:
                r2 = np.repeat(np.convolve(rep, np.ones(3), "same") > 0, TI_BLK // TI_FR)
                ok_ &= r2[1:nf] & r2[:nf - 1]
            jj = int(np.sum(ok_))
            row = [j + 1, num(100 * org.sum() / on.sum(), 0) + " %", num(rep.sum() / 2) + " с",
                   sdb(np.median(dl)) if dl.size else "—", jj]
            if ES is not None:
                S = on & (db(ES[i]) - db(o_) > -6)
                Sk = S & (org if joc else fh > 0.7)
                dls = db(h_[S]) - db(o_[S]) if S.any() else np.array([])
                row += [num(S.sum() / 2) + " с", num(Sk.sum() / 2) + " с", sdb(np.median(dls)) if dls.size else "—"]
                T["S"] += int(S.sum()); T["Sk"] += int(Sk.sum()); DLs += list(dls[np.isfinite(dls)])
            rows.append(row)
            T["on"] += int(on.sum()); T["org"] += int(org.sum()); T["rep"] += int(rep.sum()); T["j"] += jj
            jobj.append((jj, j + 1))

        if Ae:
            pct = 100 * T["org"] / max(T["on"], 1)
            D.update(orig_pct=pct, jumps=T["j"])
            lines += ["", "СРАВНЕНИЕ С ОРИГИНАЛОМ"]
            lines.append(kv("Звук оригинала", f"{num(min(pct, 99) if joc and T['rep'] else pct, 0)} % времени, "
                                              "когда объекты звучат"))
            lines.append(kv("Заменено", f"{num(T['rep'] / 2, 0)} с (сумма по объектам)"))
            if joc and T["un"]:
                lines.append(kv("Не определить", f"{num(T['un'] / 2, 0)} с (сумма по объектам) — в счёт не идёт"))
            lines.append(kv("Громкость заменённого", "молчит, а в оригинале звучит" if DLr and np.median(DLr) < -80 else
                            (sdb(np.median(DLr)) + " к оригиналу") if DLr else "—"))
            top_ = max(jobj) if jobj else (0, 0)
            lines.append(kv("Резкие скачки громкости", str(T["j"]) + (
                f" (больше всего — объект {top_[1]}: {top_[0]})" if T["j"] and top_[0] * 2 > T["j"] else "")))
            if ES is not None:
                lines.append(kv("Английская речь", f"осталось {num(T['Sk'] / 2, 0)} с из {num(T['S'] / 2, 0)} с"))
                lines.append(kv("Громкость русского в речи", (sdb(np.median(DLs)) + " к английскому") if DLs else "—"))
            elif D.get("kim_missing"):
                lines.append(kv("Английская речь", "не проверялась: модель Kim не установлена («Инструменты» → ИИ)"))
            else:
                lines.append(kv("Английская речь", "не проверялась (галочка «Искать английскую речь моделью Kim»)"))
            sw = [f"{j + 1} ← {mp[j] + 1}" for j in range(nob) if mp[j] != j and mp[j] < noe and (not joc or j in mp_ok)]
            if sw:
                lines.append(kv("Порядок объектов", "отличается (русский ← оригинал): " + ", ".join(sw)))
            cols = [("Объект", 6), ("Оригинал", 10), ("Заменено", 11), ("Громкость", 12), ("Скачки", 8)]
            if ES is not None:
                cols += [("Англ. речь", 12), ("Осталась", 10), ("Громк. в речи", 15)]
            lines += ["", "ПО ОБЪЕКТАМ"] + table(cols, rows)
            lines += ["",
                      "Оригинал — доля времени, когда звук объекта совпадает с английским Atmos.",
                      "Заменено — сколько секунд звук объекта другой (обычно русская речь); громкость — его громкость",
                      "к оригиналу. Почти тишина (тише −50 дБ) в «Заменено» и «Громкость» не считается.",
                      "Скачки — резкие перепады громкости (больше 6 дБ за 50 мс), которых нет в оригинале."]
            if ES is not None:
                lines.append("Англ. речь — сколько в объекте английской речи (модель Kim); осталась — сколько её звучит"
                             " без замены.")
            if xdt and not (ru.get("joc") or en.get("joc")):
                lines.append("DTS:X сжат без потерь, но объекты из него раскрывает сторонний декодер (dtsx-decode) — "
                             "раскрытие экспериментальное; состав объектов у DTS:X и у TrueHD разный.")
                lines.append("Поэтому сравнивается не форма волны, а состав звука; что различить нельзя — «не определить».")
            elif joc:
                lines.append("У DD+ Atmos звук сжат, объекты раскрываются приближённо" +
                             (", " if ru.get("joc") and en.get("joc") else ", а у TrueHD они разложены по-другому, ") +
                             "фаза боков и верха повёрнута кодером.")
                lines.append("Поэтому сравнивается не форма волны, а состав звука; что различить нельзя — «не определить».")
        else:
            lines += ["", "ПО ОБЪЕКТАМ"] + table([("Объект", 6), ("Звучит", 10), ("Громкость", 12)], rows)
            lines += ["", "Английского оригинала в файле нет — сравнения с ним не будет." if not en_no else
                      "Сравнения с оригиналом нет: для его дорожки DTS:X нужен декодер DTS:X, а он не установлен "
                      f"(«Инструменты» → «{AV_DTSX_TOOL}» → «Скачать»)." if en_no[1] == AV_DTSX_TOOL else
                      "Сравнения с оригиналом нет: декодер DTS:X не смог раскрыть объекты его дорожки (раскрытие "
                      "экспериментальное), подробности — в журнале." if en_no[1] == "ошибка dtsx-decode" else
                      f"Сравнения с оригиналом нет: для его дорожки нужен {en_no[1]}, а он не установлен "
                      f"(«Инструменты» → «{en_no[1]}»)."]
        prog(1.0, "готово")
        return "\n".join(lines), D
    finally:
        for k_ in range(10):
            if tmp_free(tmp):
                break
            time.sleep(0.3)


def run_trackinfo(argv):
    import threading
    import queue as _q
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    settings = load_settings()
    win_dpi_setup(settings)
    PANEL = PAL["PANEL"]
    TXT, MUT, ACC, OK, BAD = PAL["TXT"], PAL["MUT"], PAL["ACC"], PAL["OK"], PAL["ERR"]
    root, Btn = ui_proc_window("Информация о дорожке", settings, "информация о дорожке", (1250, 820))

    top = ttk.Frame(root, style="Card.TFrame", padding=(sp(16), sp(12)))
    top.pack(fill="x", padx=sp(8), pady=(sp(8), sp(8)))
    path_v = tk.StringVar(value=(argv[0] if argv else ""))
    ui_wrap(ttk.Label(top, text="Файл с русским Atmos — TrueHD или DD+ (MKV, MKA или .atmos). Если в нём есть английский оригинал "
                                "(TrueHD, DD+ или DTS:X) и дубляж, отчёт полнее.", style="Muted.TLabel", justify="left"), pad=sp(4)).grid(
        row=0, column=0, columnspan=2, sticky="we")
    ttk.Entry(top, textvariable=path_v, width=20).grid(row=1, column=0, sticky="we", pady=(sp(8), 0))

    def pick():
        p = filedialog.askopenfilename(parent=root, title="Файл с дорожкой Atmos",
                                       filetypes=[("Видео и звук", "*.mkv *.mka *.atmos"), ("Все файлы", "*.*")])
        if p:
            path_v.set(p)
    Btn(top, text="Файл…", command=pick).grid(row=1, column=1, padx=(sp(8), 0), pady=(sp(8), 0))
    top.columnconfigure(0, weight=1)
    a_v, d_v = tk.StringVar(value="0:00:00"), tk.StringVar(value="5:00")
    model_v = tk.BooleanVar(value=False)
    row2 = flow_row(top, gap=sp(8), rowgap=sp(4))
    row2.grid(row=2, column=0, columnspan=2, sticky="we", pady=(sp(8), 0))
    row2.add(ttk.Label(row2, text="Начало", style="Card.TLabel"))
    row2.add(ttk.Entry(row2, textvariable=a_v, width=9), keep=True)
    row2.add(ttk.Label(row2, text="Длительность (мм:сс)", style="Card.TLabel"), gap=sp(16))
    row2.add(ttk.Entry(row2, textvariable=d_v, width=7), keep=True)
    row2.add(ttk.Checkbutton(row2, text="Искать английскую речь моделью Kim (дольше)", variable=model_v), gap=sp(16))
    row3 = flow_row(top, gap=sp(8), rowgap=sp(4))
    row3.grid(row=3, column=0, columnspan=2, sticky="we", pady=(sp(12), 0))
    b_go = Btn(row3, text="Анализировать", kind="primary")
    row3.add(b_go)
    b_stop = Btn(row3, text="Остановить", icon="stop", state="disabled")
    row3.add(b_stop)
    b_save = Btn(row3, text="Сохранить отчёт…", state="disabled")
    row3.add(b_save)
    prg = ttk.Progressbar(row3, length=uipx(220), mode="determinate", maximum=1.0)
    row3.add(prg, gap=sp(16))
    stat = tk.StringVar(value="Выберите файл и нажмите «Анализировать»")
    ui_wrap(ttk.Label(top, textvariable=stat, style="Muted.TLabel", justify="left")).grid(
        row=4, column=0, columnspan=2, sticky="we", pady=(sp(8), 0))

    body = ttk.Frame(root, style="Card.TFrame", padding=(sp(16), sp(12)))
    body.pack(fill="both", expand=True, padx=sp(8), pady=(0, sp(8)))
    txt = tk.Text(body, bg=PANEL, fg=TXT, insertbackground=TXT, font="AD.Mono", wrap="none", relief="flat",
                  highlightthickness=0, borderwidth=0, selectbackground=ACC, selectforeground="white",
                  padx=sp(4), pady=sp(2), spacing1=max(1, sp(1)), spacing3=max(1, sp(1)), cursor="arrow")
    ysb = ttk.Scrollbar(body, orient="vertical", command=txt.yview)
    xsb = ttk.Scrollbar(body, orient="horizontal", command=txt.xview)
    txt.configure(yscrollcommand=ysb.set, xscrollcommand=xsb.set)
    ysb.pack(side="right", fill="y")
    xsb.pack(side="bottom", fill="x")
    txt.pack(side="left", fill="both", expand=True)
    from tkinter import font as tkfont
    try:
        mono_ = tkfont.nametofont("AD.Mono").actual()
        th_font = (mono_["family"], mono_["size"], "bold")
    except Exception:
        th_font = "AD.Mono"
    txt.tag_configure("h", font="AD.Label", foreground=PAL["ACC_H"], spacing1=sp(8), spacing3=sp(4))
    txt.tag_configure("key", foreground=MUT)
    txt.tag_configure("th", foreground=MUT, font=th_font)
    txt.tag_configure("dim", foreground=PAL["DIS"])
    txt.tag_configure("note", foreground=MUT, font="AD.Small")
    txt.tag_configure("ok", foreground=OK)
    txt.tag_configure("bad", foreground=BAD)
    txt.bind("<Key>", lambda e: None if (e.state & 0x4) else "break")

    def show_report(text):
        txt.delete("1.0", "end")
        sec, th_next, note = "", False, False
        for ln in text.split("\n"):
            s_ = txt.index("end-1c")
            txt.insert("end", ln + "\n")
            ln_ = s_.split(".")[0]
            if ln and not ln.startswith(" ") and ln.isupper():
                sec, th_next, note = ln, ln == "ПО ОБЪЕКТАМ", False
                txt.tag_add("h", f"{ln_}.0", f"{ln_}.end")
            elif th_next:
                th_next = False
                txt.tag_add("th", f"{ln_}.0", f"{ln_}.end")
            elif not ln:
                note = sec == "ПО ОБЪЕКТАМ"
            elif note or (not ln.startswith(" ") and not ln.startswith(("Файл:", "Отрезок:"))):
                txt.tag_add("note", f"{ln_}.0", f"{ln_}.end")
            elif ln.startswith(("Файл:", "Отрезок:")):
                txt.tag_add("key", f"{ln_}.0", f"{ln_}.11")
            elif sec == "ПО ОБЪЕКТАМ":
                if "не звучит" in ln or "нет пары" in ln:
                    txt.tag_add("dim", f"{ln_}.0", f"{ln_}.end")
            elif sec == "ДОРОЖКИ" and ln.startswith("  Остальные"):
                txt.tag_add("dim", f"{ln_}.0", f"{ln_}.end")
            else:
                w_ = 18 if sec == "ДОРОЖКИ" else 29
                txt.tag_add("key", f"{ln_}.0", f"{ln_}.{w_}")
                v_ = ln[w_:]
                if v_.startswith(("да", "как в оригинале")) or v_ == "совпадает":
                    txt.tag_add("ok", f"{ln_}.{w_}", f"{ln_}.end")
                elif v_.startswith("отличается от оригинала"):
                    txt.tag_add("bad", f"{ln_}.{w_}", f"{ln_}.end")
                elif v_.startswith(("не найден", "не проверялась", "не удалось", "неизвестно")):
                    txt.tag_add("dim", f"{ln_}.{w_}", f"{ln_}.end")
    Q = _q.Queue()
    S = {"abort": False, "busy": False, "text": "", "R": None, "th": None}

    def go():
        p = path_v.get().strip().strip('"')
        if not os.path.isfile(p):
            messagebox.showinfo("Информация о дорожке", "Выберите файл с дорожкой Atmos.", parent=root); return
        a_ = tr_parse_time(a_v.get()) or 0.0
        d_ = tr_parse_time(d_v.get()) or 300.0
        tools = {n: find_tool(n, settings) for n in ("ffmpeg", "ffprobe", "truehdd")}
        miss = [n for n in ("ffmpeg", "ffprobe") if not tools[n]]
        if miss:
            messagebox.showerror("Информация о дорожке", "Не найдены компоненты: " + ", ".join(miss) +
                                 ". Установите их в основной программе: «Инструменты».", parent=root); return
        R = Runner(lambda m: act_log("информация о дорожке", m))
        S.update(abort=False, busy=True, R=R)
        b_go.configure(state="disabled"); b_stop.configure(state="normal"); b_save.configure(state="disabled")
        txt.delete("1.0", "end")
        use_m = model_v.get()

        def work():
            try:
                t_, d__ = ti_analyze(p, tools, R, lambda m: Q.put(("log", str(m))),
                                     lambda f, m="": Q.put(("prog", f, m)), a_, d_, use_m,
                                     lambda: S["abort"])
                Q.put(("done", t_))
            except Cancelled:
                Q.put(("done", None))
            except TiNeed as ex:
                Q.put(("need", str(ex), ex.soft))
            except Exception as ex:
                Q.put(("done", None) if S["abort"] else ("err", str(ex)))
        S["th"] = threading.Thread(target=work, daemon=True)
        S["th"].start()

    def stop():
        S["abort"] = True
        b_stop.configure(state="disabled")
        stat.set("Останавливаю…")
        if S["R"]:
            S["R"].kill()

    def on_close(left=None):
        if left is None:
            left = 50
            if S["busy"]:
                stop()
                root.withdraw()
        if left > 0 and S["th"] is not None and S["th"].is_alive():
            root.after(100, on_close, left - 1)
            return
        root.destroy()

    def save():
        p = filedialog.asksaveasfilename(parent=root, title="Сохранить отчёт", defaultextension=".txt",
                                         initialfile=os.path.splitext(os.path.basename(path_v.get()))[0] + " — информация.txt",
                                         filetypes=[("Текст", "*.txt")])
        if p:
            with open(p, "w", encoding="utf-8") as f:
                f.write(f"{version_line()} — информация о дорожке, {time.strftime('%Y-%m-%d %H:%M:%S')}\n\n")
                f.write(S["text"])

    def poll():
        try:
            while True:
                m = Q.get_nowait()
                if m[0] == "prog":
                    prg["value"] = m[1]
                    if m[2] and not S["abort"]:
                        stat.set(m[2][:1].upper() + m[2][1:])
                elif m[0] == "log":
                    act_log("информация о дорожке", m[1])
                elif m[0] in ("done", "err", "need"):
                    S["busy"] = False
                    if m[0] != "done" or not m[1]:
                        prg["value"] = 0
                    b_go.configure(state="normal"); b_stop.configure(state="disabled")
                    if m[0] == "err":
                        stat.set("Ошибка")
                        txt.insert("end", "Не удалось: " + m[1])
                    elif m[0] == "need":
                        stat.set("Анализ не начат: не хватает программы для этой дорожки")
                        (messagebox.showinfo if m[2] else messagebox.showerror)("Информация о дорожке", m[1], parent=root)
                    elif m[1]:
                        S["text"] = m[1]
                        show_report(m[1])
                        b_save.configure(state="normal")
                        stat.set("Готово")
                    else:
                        stat.set("Остановлено")
        except _q.Empty:
            pass
        root.after(200, poll)
    b_go.configure(command=go)
    b_stop.configure(command=stop)
    b_save.configure(command=save)
    root.protocol("WM_DELETE_WINDOW", on_close)
    poll()
    root.mainloop()
