# -*- coding: utf-8 -*-

def bandfilt(x, lo=800, hi=4000):
    n = len(x)
    N = 1 << max(1, (n - 1).bit_length())
    X = np.fft.rfft(np.asarray(x, dtype=np.float64), N)
    f = np.fft.rfftfreq(N, 1 / FS)
    X[(f < lo) | (f > hi)] = 0
    return np.fft.irfft(X, N)[:n]


def foreign_speech(en_path, ru_path, delays, progress, runner, min_len=1.5):
    e = np.memmap(en_path, dtype="<f4", mode="r")
    r = np.memmap(ru_path, dtype="<f4", mode="r")
    n = min(len(e), len(r))
    bounds = [(int(round(t * FS)), int(round(d / 3))) for t, d in delays] or [(0, 0)]
    def lag_at(pos):
        L = bounds[0][1]
        for b, d in bounds:
            if b <= pos:
                L = d
        return L
    BLK, WIN = FS * 10, FS // 2
    res_frac, lev = [], []
    for b0 in range(0, n - BLK // 2, BLK):
        runner.check()
        b1 = min(n, b0 + BLK)
        L = lag_at(b0)
        a0, a1 = b0 - L, b1 - L
        rr = np.zeros(b1 - b0)
        lo, hi = max(a0, 0), min(a1, len(r))
        if hi > lo:
            rr[lo - a0:hi - a0] = r[lo:hi]
        E = bandfilt(np.asarray(e[b0:b1], dtype=np.float64), 300, 3400)
        R = bandfilt(rr, 300, 3400)
        g = float(np.dot(E, R) / (np.dot(R, R) + 1e-12))
        D = E - max(0.0, g) * R
        for w0 in range(0, len(E) - WIN + 1, WIN):
            ee = float(np.sum(E[w0:w0 + WIN] ** 2))
            dd = float(np.sum(D[w0:w0 + WIN] ** 2))
            res_frac.append(dd / (ee + 1e-12))
            lev.append(ee / WIN)
        progress(b1 / n, f"непереведённая речь {fmt_time(b1 / FS)}")
    lev = np.array(lev)
    if not len(lev):
        return []
    gate = 0.3 * float(np.median(lev[lev > 0])) if np.any(lev > 0) else 0
    rf = np.array(res_frac)
    sm = np.array([np.median(rf[max(0, k - 1):k + 2]) for k in range(len(rf))])
    flags = [(f > 0.4 and l > gate) for f, l in zip(sm, lev)]
    out, start = [], None
    for k, fl in enumerate(flags + [False]):
        t = k * 0.5
        if fl and start is None:
            start = t
        elif not fl and start is not None:
            if out and start - out[-1][1] < 1.5:
                out[-1] = (out[-1][0], t)
            else:
                out.append((start, t))
            start = None
    return [(a, b) for a, b in out if b - a >= min_len]


def _env_mod(x):
    if len(x) < FS:
        return 0.0
    hop = FS // 100
    e = np.sqrt(np.convolve(np.asarray(x, dtype=np.float64) ** 2, np.ones(hop) / hop, "same"))[::hop]
    e = e - e.mean()
    E = np.abs(np.fft.rfft(e)) ** 2
    f = np.fft.rfftfreq(len(e), 1 / 100)
    return float(E[(f >= 2) & (f <= 8)].sum() / (E[f > 0.5].sum() + 1e-12))


def decode_channels(ffmpeg, src, aidx, out, runner, ss=None, dur=None):
    cmd = [ffmpeg, "-v", "error", "-y"] + (["-ss", f"{ss:.3f}"] if ss else []) + ["-i", src, "-map", f"0:{aidx}"]
    cmd += (["-t", f"{dur:.3f}"] if dur else []) + ["-ar", str(FS), "-c:a", "pcm_s16le", "-f", "s16le", out]
    code, o = runner.run(cmd, quiet=True)
    if code != 0:
        raise RuntimeError("ffmpeg: " + o[-300:])


def _pair_voice(seg, pairs, coh_min=0.6, mod_min=0.4):
    c = bandfilt(seg[:, 2], 300, 3400)
    ec = float(np.dot(c, c)) + 1e-9
    best = None
    for l, r, name in pairs:
        L, R = bandfilt(seg[:, l], 300, 3400), bandfilt(seg[:, r], 300, 3400)
        el, er = float(np.dot(L, L)), float(np.dot(R, R))
        if el <= 0 or er <= 0:
            continue
        coh = float(np.dot(L, R)) / math.sqrt(el * er)
        M = (L + R) / 2
        em = float(np.dot(M, M)) + 1e-9
        lvl = 10 * math.log10(em / ec)
        cc = abs(float(np.dot(M, c))) / math.sqrt(em * ec)
        if coh >= coh_min and lvl >= -10 and cc < 0.4:
            mod = _env_mod(M)
            if mod >= mod_min and (best is None or mod > best[0]):
                best = (mod, name)
    return best


def side_speech_regions(x, progress=lambda *a: None, runner=None):
    n, ch = x.shape
    if ch < 6:
        return []
    pairs = [(0, 1, "FL/FR")] + ([(4, 5, "BL/BR")] if ch >= 6 else []) + ([(6, 7, "SL/SR")] if ch >= 8 else [])
    W, H = 2 * FS, FS
    hits = []
    for k0 in range(0, n - W + 1, H):
        if runner is not None and k0 % (H * 60) == 0:
            runner.check()
            progress(k0 / n, f"речь в боковых каналах {fmt_time(k0 / FS)}")
        best = _pair_voice(np.asarray(x[k0:k0 + W], dtype=np.float64), pairs)
        if best:
            hits.append((k0 / FS, (k0 + W) / FS, best[1]))
    out = []
    for a, b, name in hits:
        if out and a - out[-1][1] < 1.5:
            out[-1] = (out[-1][0], b, out[-1][2])
        else:
            out.append((a, b, name))
    return [(a, b, nm) for a, b, nm in out if b - a >= 2.5]


def side_forced_items(ffmpeg, src, aidx, en_lines, ru_lines, runner, log, progress=lambda *a: None, work=None):
    if np is None:
        return [], []
    tmp = tempfile.mkdtemp(prefix="atmosdub_side_", dir=work)
    try:
        raw = os.path.join(tmp, "ch.raw")
        progress(None, "читаю каналы дорожки")
        decode_channels(ffmpeg, src, aidx, raw, runner)
        info = ffprobe_json(find_tool("ffprobe", load_settings()) or "ffprobe", src)
        nch = next((s_.get("channels") for s_ in info["streams"] if s_["index"] == aidx), 0) or 0
        if nch < 6:
            log("  Поиск речи в боковых каналах: у дорожки нет боковых каналов")
            return [], []
        x = np.memmap(raw, dtype="<i2", mode="r")
        x = x[: len(x) // nch * nch].reshape(-1, nch)
        regions = side_speech_regions(x, progress, runner)
        if not regions:
            log("  Английской речи в боковых каналах не найдено")
            return [], []
        log(f"  Речь в боковых каналах: {len(regions)} мест — " +
            ", ".join(f"{fmt_time(a)}–{fmt_time(b)} ({nm})" for a, b, nm in regions[:8]))
        pairs_ = [(0, 1, "FL/FR"), (4, 5, "BL/BR")] + ([(6, 7, "SL/SR")] if nch >= 8 else [])
        src_lines, dropped = [], 0
        for a, b, t in en_lines:
            if not any(min(b, r1) - max(a, r0) >= 0.4 * (b - a) for r0, r1, _ in regions):
                continue
            seg = np.asarray(x[int(a * FS):int(b * FS)], dtype=np.float64)
            if len(seg) >= FS // 2 and _pair_voice(seg, pairs_, 0.5, 0.3):
                src_lines.append((a, b, clean_sub_text(t).replace("\n", " ")))
            else:
                dropped += 1
        if dropped:
            log(f"  Строк субтитров в этих местах, где голос не из боковых каналов (пропущены): {dropped}")
        if not en_lines and whisper_ready():
            log("  Английских субтитров нет — распознаю речь (whisper)")
            for a, b, nm in regions:
                l_, r_ = {"FL/FR": (0, 1), "BL/BR": (4, 5), "SL/SR": (6, 7)}[nm]
                seg = np.asarray(x[int(a * FS):int(b * FS)], dtype=np.float64)
                mono = (seg[:, l_] + seg[:, r_]) / 2
                pk = float(np.max(np.abs(mono))) or 1.0
                wav = os.path.join(tmp, f"r{int(a)}.wav")
                import wave
                with wave.open(wav, "wb") as w:
                    w.setnchannels(1); w.setsampwidth(2); w.setframerate(FS)
                    w.writeframes((mono / pk * 20000).astype("<i2").tobytes())
                src_lines += [(a + x0, a + x1, t) for x0, x1, t in whisper_transcribe(wav, runner)
                              if not re.fullmatch(r"\W*[\[(].*[\])]\W*", t)]
        del x
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if not src_lines:
        log("  Текста для этих мест нет (ни английских субтитров, ни распознавания речи)")
        return [], regions
    items, to_tr = [], []
    for a, b, txt in src_lines:
        ru = [x_ for x_ in ru_lines if min(b, x_[1]) - max(a, x_[0]) >= 0.4 * min(b - a, x_[1] - x_[0])]
        if ru:
            items += [[x_[0], x_[1], x_[2]] for x_ in ru]
        else:
            to_tr.append((a, b, txt))
    if to_tr:
        if translator_ready():
            progress(None, f"перевожу {len(to_tr)} строк")
            tr = LocalTranslator(runner, log)
            try:
                rus = tr.translate([t for _, _, t in to_tr])
            finally:
                tr.close()
            items += [[a, b, r] for (a, b, _), r in zip(to_tr, rus) if r]
            log(f"  Переведено офлайн-моделью: {len(to_tr)} строк")
        else:
            log(f"  {len(to_tr)} строк пропущены — переводчик не установлен («Инструменты» → строка «Переводчик Argos» → «Скачать»)")
    seen, uniq = set(), []
    for it in sorted(items, key=lambda z: z[0]):
        k = (round(it[0], 2), it[2])
        if k not in seen:
            seen.add(k); uniq.append(it)
    for a, b, t in uniq[:10]:
        log(f"    {fmt_time(a)}  {clean_sub_text(t)[:70]}")
    return uniq, regions


def wait_subs_edit(q, runner, items, lines, media=None):
    ev, res = threading.Event(), {}
    q.put(("subs_edit", items, lines, ev, res, media))
    while not ev.wait(0.3):
        runner.check()
    if res.get("skip"):
        return None
    return [[a, b, t] for a, b, t, *_ in res.get("items", items) if t.strip()]


def stream_order(ffprobe, path, idx):
    try:
        a = [x["index"] for x in ffprobe_json(ffprobe, path)["streams"] if x.get("codec_type") == "audio"]
        return a.index(idx) + 1 if idx in a else 1
    except Exception:
        return 1
