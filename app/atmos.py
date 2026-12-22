# -*- coding: utf-8 -*-


def parse_atmos(path):
    text = open(path, encoding="utf-8").read()
    audio = re.search(r"^\s*audio:\s*(\S+)", text, re.M).group(1)
    meta = re.search(r"^\s*metadata:\s*(\S+)", text, re.M).group(1)
    ids = []
    bed = re.search(r"bedInstances:(.*?)(?:^\s*objects:|\Z)", text, re.M | re.S)
    if bed:
        ids += [int(x) for x in re.findall(r"ID:\s*(\d+)", bed.group(1))]
    objs = re.search(r"^\s*objects:(.*?)(?:^\S|\Z)", text, re.M | re.S)
    if objs:
        ids += [int(x) for x in re.findall(r"ID:\s*(\d+)", objs.group(1))]
    beds = len(re.findall(r"channel:\s*\w+", bed.group(1))) if bed else 0
    return text, audio, meta, ids, beds


def caf_data(path):
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        if f.read(8)[:4] != b"caff":
            raise RuntimeError("Аудио мастера не в формате CAF")
        p = 8
        nch = None
        while p < size:
            f.seek(p)
            t = f.read(4)
            sz = struct.unpack(">q", f.read(8))[0]
            if t == b"desc":
                rate, fmt, flags, bpp, fpp, ch, bpc = struct.unpack(">d4sIIIII", f.read(32))
                if fmt != b"lpcm" or bpc != 24 or flags & 2:
                    raise RuntimeError(f"Неожиданный формат CAF ({fmt}, {bpc} бит)")
                nch = ch
            if t == b"data":
                if sz < 0:
                    sz = size - p - 12
                return p + 12 + 4, sz - 4, nch
            p += 12 + sz
    raise RuntimeError("В CAF нет блока data")


def caf_channels(path):
    try:
        with open(path, "rb") as f:
            h = f.read(52)
        if len(h) >= 52 and h[:4] == b"caff" and h[8:12] == b"desc":
            return struct.unpack(">I", h[44:48])[0]
    except Exception:
        pass
    return None


TOL = 0.05


def is_center(p):
    return abs(p[0]) < TOL and p[1] > 1 - TOL and p[2] < TOL


def parse_meta_centers(path):
    out, cur, ramp = {}, None, {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            m = re.match(r"\s*-\s*ID:\s*(\d+)", line)
            if m:
                cur = {"ID": int(m.group(1))}; continue
            if cur is None:
                continue
            m = re.match(r"\s*samplePos:\s*(\d+)", line)
            if m:
                cur["sp"] = int(m.group(1)); continue
            m = re.match(r"\s*rampLength:\s*(\d+)", line)
            if m:
                ramp[cur["ID"]] = int(m.group(1)); continue
            m = re.match(r"\s*pos:\s*\[([^\]]*)\]", line)
            if m and "sp" in cur:
                p = [float(v) for v in m.group(1).split(",")]
                i = cur["ID"]
                c = 1 if is_center(p) else 0
                lst = out.setdefault(i, [])
                if not lst or lst[-1][2] != c:
                    lst.append((cur["sp"], ramp.get(i, 0), c))
    return out


def weight_segments(trans, total):
    if not trans:
        return []
    segs, t, w = [], 0, trans[0][2]
    for sp, rl, c in trans[1:]:
        if sp > t:
            segs.append((t, sp, w, w))
        s = max(sp, t)
        if rl > 0:
            segs.append((s, s + rl, w, c)); t = s + rl
        else:
            t = s
        w = c
    segs.append((t, total, w, w))
    return [x for x in segs if x[1] > x[0]]


def s24(b, i):
    v = (b[3 * i] << 16) | (b[3 * i + 1] << 8) | b[3 * i + 2]
    return v - 0x1000000 if v & 0x800000 else v


def put24(buf, pos, v):
    if v > 0x7FFFFF: v = 0x7FFFFF
    elif v < -0x800000: v = -0x800000
    v &= 0xFFFFFF
    buf[pos] = v >> 16; buf[pos + 1] = (v >> 8) & 0xFF; buf[pos + 2] = v & 0xFF


class RuStream:
    HIST = 10 * 48000
    hist = b""
    BACK = 24000

    def __init__(self, ffmpeg, src, idx):
        cmd = [ffmpeg, "-v", "error", "-i", src, "-map", f"0:{idx}", "-af", "pan=mono|c0=FC",
               "-c:a", "pcm_s24be", "-f", "s24be", "-"]
        self.p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  stdin=subprocess.DEVNULL, creationflags=NOWIN, bufsize=1 << 22)
        self.buf = bytearray()
        self.eof = False
        self.consumed = 0

    def _fill(self, nbytes):
        while len(self.buf) < nbytes and not self.eof:
            b = self.p.stdout.read(1 << 20)
            if not b:
                self.eof = True; break
            self.buf += b

    def skip(self, n):
        self._fill(n * 3)
        k = min(n * 3, len(self.buf))
        z = b"\x00" * min(n * 3 - k, self.HIST * 3)
        self.hist = (self.hist + bytes(self.buf[max(0, k - self.HIST * 3):k]) + z)[-self.HIST * 3:]
        del self.buf[:k]
        self.consumed += n

    def read(self, n):
        self._fill(n * 3)
        out = bytes(self.buf[:n * 3])
        del self.buf[:n * 3]
        if len(out) < n * 3:
            out += b"\x00" * (n * 3 - len(out))
        self.hist = (self.hist + out[-self.HIST * 3:])[-self.HIST * 3:]
        self.consumed += n
        return out

    def jump(self, pos, fade=True):
        diff = pos - self.consumed
        if not diff:
            return
        m = 480
        old = None
        if fade and np is not None:
            self._fill(m * 3)
            old = bytes(self.buf[:m * 3])
        if diff > 0:
            RuStream.skip(self, diff)
        elif fade and -diff > self.BACK:
            self._fill(m * 3)
            if np is not None and len(self.buf) >= m * 3:
                v = _i24(bytes(self.buf[:m * 3]), m, 1)[:, 0].astype(np.float64)
                self.buf[:m * 3] = _b24(v * np.sin((np.arange(m) + 0.5) / m * np.pi / 2) ** 2).tobytes()
            self.hist = b""
            self.buf[:0] = b"\x00" * (-diff * 3)
            self.consumed += diff
        else:
            back = self.hist[len(self.hist) + diff * 3:] if -diff * 3 <= len(self.hist) else \
                b"\x00" * (-diff * 3 - len(self.hist)) + self.hist
            self.hist = self.hist[:max(0, len(self.hist) + diff * 3)]
            self.buf[:0] = back
            self.consumed += diff
        if old and len(old) == m * 3:
            self._fill(m * 3)
            if len(self.buf) >= m * 3:
                a, b = (_i24(x, m, 1)[:, 0].astype(np.float64) for x in (old, bytes(self.buf[:m * 3])))
                w = (np.arange(m) + 0.5) / m * np.pi / 2
                self.buf[:m * 3] = _b24(a * np.cos(w) ** 2 + b * np.sin(w) ** 2).tobytes()

    def close(self):
        try:
            self.p.kill()
        except Exception:
            pass


def replace_center(atmos_path, ffmpeg, ru_src, ru_idx, delays, progress, runner, log, center_out=None,
                   keep=None, gain_db=0.0):
    base = os.path.dirname(os.path.abspath(atmos_path))
    text, audio_name, meta_name, ids, beds = parse_atmos(atmos_path)
    audio_path = os.path.join(base, audio_name)
    off, size, nch = caf_data(audio_path)
    fb = nch * 3
    total = size // fb
    trans = parse_meta_centers(os.path.join(base, meta_name))
    segs = {ids.index(oid): weight_segments(tr, total) for oid, tr in trans.items() if oid in ids}
    starts = {k: [s[0] for s in v] for k, v in segs.items()}
    dl = sorted((int(round(t * 48000)), int(d)) for t, d in delays)
    log(f"  Мастер: {nch} каналов, {fmt_time(total / 48000)}; объектов, бывающих в центре: "
        f"{sum(1 for v in segs.values() if any(s[2] or s[3] for s in v))}")

    def w_at(k, n):
        st = starts[k]
        i = bisect.bisect_right(st, n) - 1
        return segs[k][max(i, 0)]

    try:
        os.chmod(audio_path, 0o644)
    except Exception:
        pass
    ru = RuStream(ffmpeg, ru_src, ru_idx)
    cur_delay = None
    keep = sorted(keep or []) if np is not None else []
    kstarts = [a for a, b in keep]
    kept = 0.0
    g_lin = 10 ** (gain_db / 20) if (gain_db and np is not None) else 1.0
    cfo = open(center_out, "wb") if (center_out and np is not None) else None
    cdec = Decim3(cfo) if cfo else None
    clipped = 0
    st_none = st_multi = st_ramp = 0
    none_ranges = []
    CH = 48000
    try:
        with open(audio_path, "r+b") as f:
            done = 0
            while done < total:
                runner.check()
                n_chunk = min(CH, total - done)
                for t, d in dl:
                    if done < t < done + n_chunk:
                        n_chunk = t - done; break
                want = 0
                for t, d in dl:
                    if t <= done:
                        want = d
                if want != cur_delay:
                    ru.jump(done - want, cur_delay is not None)
                    cur_delay = want
                pos = off + done * fb
                f.seek(pos)
                buf = bytearray(f.read(n_chunk * fb))
                if len(buf) != n_chunk * fb:
                    raise RuntimeError("Ошибка чтения мастера")
                r = ru.read(n_chunk)
                if g_lin != 1.0:
                    r = _b24(_i24(r, n_chunk, 1)[:, 0].astype(np.float64) * g_lin).tobytes()
                k_any = bool(keep) and keep_weights(keep, kstarts, done, done + n_chunk).any()
                orig = bytes(buf) if k_any else None
                cuts = {done, done + n_chunk}
                for k in segs:
                    st = starts[k]
                    i = max(bisect.bisect_right(st, done) - 1, 0)
                    while i < len(st) and segs[k][i][0] < done + n_chunk:
                        s, e, _, _ = segs[k][i]
                        if done < s < done + n_chunk: cuts.add(s)
                        if done < e < done + n_chunk: cuts.add(e)
                        i += 1
                cuts = sorted(cuts)
                changed = False
                for s0, s1 in zip(cuts, cuts[1:]):
                    const1, ramp = [], []
                    for k in segs:
                        s, e, w0, w1 = w_at(k, s0)
                        if w0 == w1:
                            if w0 == 1:
                                const1.append(k)
                        else:
                            ramp.append((k, s, e, w0, w1))
                    ls, le = s0 - done, s1 - done
                    cnt = le - ls
                    if not ramp:
                        if not const1:
                            st_none += cnt
                            if none_ranges and none_ranges[-1][1] == s0:
                                none_ranges[-1][1] = s1
                            else:
                                none_ranges.append([s0, s1])
                            continue
                        if len(const1) > 1:
                            st_multi += cnt
                        for j, k in enumerate(const1):
                            src = r[ls * 3:le * 3] if j == 0 else b"\x00" * (cnt * 3)
                            a0 = ls * fb + k * 3
                            buf[a0:a0 + cnt * fb:fb] = src[0::3]
                            buf[a0 + 1:a0 + 1 + cnt * fb:fb] = src[1::3]
                            buf[a0 + 2:a0 + 2 + cnt * fb:fb] = src[2::3]
                        changed = True
                    else:
                        st_ramp += cnt
                        items = [(k, None) for k in const1] + [(k, rr) for k, *rr in ramp]
                        for n in range(ls, le):
                            gn = done + n
                            ws, S = [], 0.0
                            for k, rr in items:
                                if rr is None:
                                    w = 1.0
                                else:
                                    s, e, w0, w1 = rr
                                    w = w0 + (w1 - w0) * (gn - s) / (e - s)
                                ws.append((k, w)); S += w
                            if S <= 0:
                                continue
                            rv = s24(r, n)
                            norm = 1.0 / S if S > 1 else 1.0
                            for k, w in ws:
                                if w <= 0:
                                    continue
                                p = n * fb + k * 3
                                put24(buf, p, int(round(s24(buf, p // 3) * (1 - w) + rv * w * norm)))
                        changed = True
                if changed and orig is not None:
                    wk = keep_weights(keep, kstarts, done, done + n_chunk)
                    kept += float(wk.sum()) / 48000
                    ks = sorted(segs)
                    o_ = _i24(orig, n_chunk, nch)[:, ks].astype(np.float64)
                    nb = _i24(buf, n_chunk, nch).astype(np.float64)
                    nb[:, ks] = o_ * wk[:, None] + nb[:, ks] * (1 - wk[:, None])
                    buf = bytearray(_b24(nb).tobytes())
                if changed:
                    f.seek(pos)
                    f.write(buf)
                if cdec is not None:
                    rr = np.frombuffer(r, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
                    rv_ = ((rr[:, 0] << 24) | (rr[:, 1] << 16) | (rr[:, 2] << 8)) >> 8
                    clipped += int(np.count_nonzero(np.abs(rv_) >= 0x7FFF00))
                    b3 = np.frombuffer(bytes(buf), dtype=np.uint8).reshape(n_chunk, nch, 3)
                    cen = np.zeros(n_chunk)
                    for k in segs:
                        w = center_weights_chunk(segs[k], done, done + n_chunk)
                        if w.any():
                            bk = b3[:, k, :].astype(np.int32)
                            v = ((bk[:, 0] << 24) | (bk[:, 1] << 16) | (bk[:, 2] << 8)) >> 8
                            cen += v * w
                    cdec.push(cen / 8388608.0)
                done += n_chunk
                progress(done / total, f"{fmt_time(done / 48000)} из {fmt_time(total / 48000)}")
    finally:
        ru.close()
        if cdec is not None:
            cdec.close()
            cfo.close()
    long_none = [(a / 48000, b / 48000) for a, b in none_ranges if b - a > 48000 * 2]
    return {"none_sec": st_none / 48000, "multi_sec": st_multi / 48000, "ramp_sec": st_ramp / 48000,
            "none_ranges": long_none, "clipped": clipped, "frames": total, "kept_sec": kept}
