# -*- coding: utf-8 -*-


FS = 16000


def pcm16(path):
    return np.memmap(path, dtype="<i2", mode="r")


def f32(path):
    return np.memmap(path, dtype="<f4", mode="r")


def lowpass_fir(taps=95, cutoff=7000.0, fs=48000.0):
    n = np.arange(taps) - (taps - 1) / 2
    h = np.sinc(2 * cutoff / fs * n) * np.blackman(taps)
    return h / h.sum()


class Decim3:
    def __init__(self, out):
        self.h = lowpass_fir()
        self.D = len(self.h) // 2
        self.left = np.zeros(self.D)
        self.pending = None
        self.pos = 0
        self.out = out

    def _emit(self, x, right):
        buf = np.concatenate([self.left, x, right])
        y = np.convolve(buf, self.h, mode="valid")
        start = (-self.pos) % 3
        self.out.write(y[start::3].astype("<f4").tobytes())
        tail = np.concatenate([self.left, x])[-self.D:]
        self.left = tail
        self.pos += len(x)

    def push(self, x):
        x = np.asarray(x, dtype=np.float64)
        if self.pending is None:
            self.pending = x
            return
        if len(x) < self.D:
            self.pending = np.concatenate([self.pending, x])
            return
        self._emit(self.pending, x[:self.D])
        self.pending = x

    def close(self):
        if self.pending is not None:
            self._emit(self.pending, np.zeros(self.D))
            self.pending = None


def center_weights_chunk(segs_k, a, b):
    w = np.zeros(b - a)
    i = bisect.bisect_right([s[0] for s in segs_k], a) - 1
    i = max(i, 0)
    while i < len(segs_k) and segs_k[i][0] < b:
        s, e, w0, w1 = segs_k[i]
        lo, hi = max(s, a), min(e, b)
        if hi > lo:
            if w0 == w1:
                if w0:
                    w[lo - a:hi - a] = w0
            else:
                idx = np.arange(lo, hi)
                w[lo - a:hi - a] = w0 + (w1 - w0) * (idx - s) / (e - s)
        i += 1
    return w


def build_en_mix(atmos_path, out_path, progress, runner, center=False):
    base = os.path.dirname(os.path.abspath(atmos_path))
    text, an, mn, ids, beds = parse_atmos(atmos_path)
    audio = os.path.join(base, an)
    off, size, nch = caf_data(audio)
    fb = nch * 3
    total = size // fb
    trans = parse_meta_centers(os.path.join(base, mn))
    segs = {ids.index(o): weight_segments(t, total) for o, t in trans.items() if o in ids}
    segs = {k: v for k, v in segs.items() if any(s[2] or s[3] for s in v)}
    CH = 48000 * 10
    with open(audio, "rb") as f, open(out_path, "wb") as fo:
        dec = Decim3(fo)
        f.seek(off)
        done = 0
        while done < total:
            runner.check()
            n = min(CH, total - done)
            raw = np.frombuffer(f.read(n * fb), dtype=np.uint8)
            if len(raw) < n * fb:
                n = len(raw) // fb
                raw = raw[:n * fb]
                if n == 0:
                    break
            b = raw.reshape(n, nch, 3).astype(np.int32)
            x = ((b[:, :, 0] << 24) | (b[:, :, 1] << 16) | (b[:, :, 2] << 8)) >> 8
            x = x.astype(np.float64) / 8388608.0
            mix = np.zeros(n)
            for k in range(beds, nch):
                if k in segs:
                    w = center_weights_chunk(segs[k], done, done + n)
                    mix += x[:, k] * (w if center else 1.0 - w)
                elif not center:
                    mix += x[:, k]
            dec.push(mix)
            done += n
            progress(done / total, f"{'центр мастера' if center else 'оригинал'} {fmt_time(done / 48000)}")
        dec.close()


def build_ru_mix(ffmpeg, src, idx, channels, out_path, dur, progress, runner, pan=None):
    keep = [0, 1] + list(range(4, channels)) if channels >= 4 else list(range(channels))
    g = 1.0 / max(1, len(keep))
    pan = pan or "+".join(f"{g:.4f}*c{i}" for i in keep)
    cmd = [ffmpeg, "-v", "error", "-i", src, "-map", f"0:{idx}", "-af", f"pan=mono|c0={pan}",
           "-c:a", "pcm_f32le", "-ar", "48000", "-f", "f32le", "-"]
    p = runner.spawn(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=1 << 22)
    got, rc = 0, None
    try:
        with open(out_path, "wb") as fo:
            dec = Decim3(fo)
            rest = b""
            while True:
                runner.check()
                chunk = p.stdout.read(48000 * 4 * 5)
                if not chunk:
                    break
                chunk = rest + chunk
                k = len(chunk) // 4 * 4
                rest = chunk[k:]
                x = np.frombuffer(chunk[:k], dtype="<f4")
                dec.push(x)
                got += len(x)
                if dur:
                    progress(min(got / 48000 / dur, 1.0), f"озвучка {fmt_time(got / 48000)}")
            dec.close()
        try:
            rc = p.wait(timeout=60)
        except subprocess.TimeoutExpired:
            rc = None
    finally:
        try:
            p.kill()
        except Exception:
            pass
        runner.release(p)
    if runner.killed_by_stop(p):
        raise Cancelled()
    if got == 0:
        raise RuntimeError("ffmpeg не смог декодировать русскую дорожку")
    if rc:
        raise RuntimeError(f"ffmpeg оборвался при чтении дорожки (код {rc}) — сводка неполная, "
                           f"прочитано {fmt_time(got / 48000)}")
