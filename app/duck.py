# -*- coding: utf-8 -*-


START_MIN = 1e-10
START_MAX = 48000


def track_start_offset(ffmpeg, src, idx, runner, span=30.0):
    SR = 48000
    for span in (span, 120.0, 600.0):
        outs = []
        for pad in (False, True):
            tmp = os.path.join(tempfile.gettempdir(), f"atmosdub_so_{os.getpid()}_{int(pad)}.f32")
            cmd = [ffmpeg, "-v", "error", "-y"] + (["-copyts"] if pad else []) + ["-i", src]
            cmd += (["-map", f"0:{idx}"] if idx is not None else [])
            cmd += ["-af", ("aresample=async=1:min_hard_comp=0.001:first_pts=0," if pad else "") + "pan=mono|c0=c0+c1",
                    "-t", f"{span + 6:.1f}", "-ar", str(SR), "-c:a", "pcm_f32le", "-f", "f32le", tmp]
            try:
                code, o = runner.run(cmd, quiet=True)
                if code != 0:
                    raise RuntimeError("ffmpeg: " + o[-300:])
                outs.append(np.fromfile(tmp, dtype="<f4"))
            finally:
                try: os.remove(tmp)
                except Exception: pass
        a, b = outs
        W0 = SR // 2
        W1 = min(int(SR * (span - 1)), len(a) - SR // 2, len(b) - SR // 2)
        if W1 - W0 < SR * 3:
            return 0
        if span > 30:
            h = np.flatnonzero(np.abs(a[W0:W1]) > 1e-3)
            if not len(h):
                continue
            W0 = max(W0, W0 + int(h[0]) - SR)
            W1 = min(W1, W0 + SR * 29)
            if W1 - W0 < SR * 3:
                continue
        seg = a[W0:W1].astype(np.float64)
        if float(np.mean(seg ** 2)) < START_MIN:
            if len(a) < (span + 5) * SR:
                return 0
            continue
        b0 = max(0, W0 - SR // 2) if span > 30 else 0
        big = b[b0:min(len(b), W1 + SR * 5)].astype(np.float64)
        Nf = 1 << (len(seg) + len(big)).bit_length()
        cc = np.fft.irfft(np.fft.rfft(big, Nf) * np.conj(np.fft.rfft(seg, Nf)), Nf)[:max(1, len(big) - len(seg) + 1)]
        return b0 + int(np.argmax(cc)) - W0
    return 0


def atmos_start_offset(ffmpeg, en_src, en_idx, audio, runner, log=lambda t: None):
    off, size, nch = caf_data(audio)
    total = size // (nch * 3)
    SR = 48000
    W3 = SR * 3

    def master(s0, n):
        with open(audio, "rb") as f:
            f.seek(off + s0 * nch * 3)
            raw = np.frombuffer(f.read(n * nch * 3), dtype=np.uint8)
        m = len(raw) // (nch * 3)
        bb = raw[:m * nch * 3].reshape(m, nch, 3).astype(np.int32)
        return ((((bb[:, :, 0] << 24) | (bb[:, :, 1] << 16) | (bb[:, :, 2] << 8)) >> 8) / 8388608.0).sum(1)

    def one(s0):
        A = master(s0, min(total - s0, SR * 24))
        m = len(A)
        if m <= W3 * 3 or float(np.mean(A[W3:m - W3] ** 2)) < START_MIN:
            return (0 if m <= W3 * 3 else None), 0.0
        tmp = audio + ".d.f32"
        cmd = [ffmpeg, "-v", "error", "-y", "-i", en_src] + (["-map", f"0:{en_idx}"] if en_idx is not None else []) + \
              (["-af", f"aresample={SR},atrim=start_sample={s0},asetpts=N/SR/TB"] if s0 else []) + \
              ["-t", f"{m / SR + 3.0:.3f}", "-ac", "8", "-ar", str(SR), "-f", "f32le", tmp]
        try:
            code, o = runner.run(cmd, quiet=True)
            if code != 0:
                raise RuntimeError("ffmpeg: " + o[-300:])
            r = np.fromfile(tmp, dtype="<f4").astype(np.float64)
        finally:
            try: os.remove(tmp)
            except Exception: pass
        Bf = r[: len(r) // 8 * 8].reshape(-1, 8).sum(1)
        if len(Bf) <= W3 * 3:
            return 0, 0.0
        a_ = A[W3:m - W3]
        Nf = 1 << (len(a_) + len(Bf)).bit_length()
        cc = np.fft.irfft(np.fft.rfft(Bf, Nf) * np.conj(np.fft.rfft(a_, Nf)), Nf)[:max(1, len(Bf) - len(a_) + 1)]
        k = int(np.argmax(cc))
        w = Bf[k:k + len(a_)]
        return k - W3, float(cc[k] / np.sqrt((a_ @ a_) * (w @ w) + 1e-30))

    D, q = one(0)
    if D is not None and abs(D) <= START_MAX:
        return D
    s0, tries = 0, 0
    for s in range(0, min(total - SR, SR * 1200), SR):
        runner.check()
        if s < s0 or float(np.mean(master(s, SR) ** 2)) < 1e-7:
            continue
        a = max(1, min(s - W3, total - SR * 24))
        D, q = one(a)
        if D is not None and abs(D) <= START_MAX and q > 0.1:
            log(f"  Начало фильма — тишина: начало звука сверено с {fmt_time((a + W3) / SR)}")
            return D
        s0, tries = s + SR * 60, tries + 1
        if tries == 3:
            break
    log("  ! Начало звука сверить не по чему (тишина или непохожий звук) — принято, что новая дорожка начинается вместе "
        "с оригиналом. Проверьте синхронность на слух")
    return 0
