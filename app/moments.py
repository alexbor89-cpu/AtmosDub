# -*- coding: utf-8 -*-


def _moments_rank(rows, sp, mode, extra, top, WIN, opts=None):
    opts = opts or {}
    use_fx, use_mv = opts.get("fx", True), opts.get("mv", True)
    if not (use_fx or use_mv):
        use_fx = use_mv = True
    if not rows:
        return []
    A = np.array(rows)
    def norm(v):
        lo, hi = np.percentile(v, 5), np.percentile(v, 98)
        if hi - lo < 1e-6:
            hi = float(np.max(v))
        return np.clip((v - lo) / (hi - lo + 1e-9), 0, 1)
    loud, sur, lfe = norm(A[:, 0]), norm(A[:, 1]), norm(A[:, 2])
    objs = A.shape[1] >= 5
    dyn = np.zeros(len(A))
    for k in range(len(A)):
        prev = A[max(0, k - 6):k, 0]
        dyn[k] = max(0.0, A[k, 0] - (np.median(prev) if len(prev) else A[k, 0]))
    dyn = norm(dyn)
    if objs:
        up, mov = norm(A[:, 3]), norm(A[:, 4])
        if use_fx and use_mv:
            score = 0.45 * mov + 0.25 * up + 0.15 * lfe + 0.15 * sur
        elif use_mv:
            score = mov
        else:
            score = (0.25 * up + 0.15 * lfe + 0.15 * sur) / 0.55
    else:
        score = 0.35 * sur + 0.3 * lfe + 0.2 * dyn + 0.15 * loud
    speech = np.zeros(len(score))
    if mode == "check" and sp:
        n = min(len(sp), len(score))
        speech = norm(np.array(sp[:n]))
        score = 0.5 * speech + 0.5 * score[:n]
        sur, lfe = sur[:n], lfe[:n]
        if extra:
            for a, b in extra:
                for k in range(int(a // WIN), min(n, int(b // WIN) + 1)):
                    score[k] = max(score[k], 0.95)
    L = 12
    def seg_val(v, k):
        w = np.sort(v[k:k + L])[::-1]
        return 0.6 * float(np.mean(w[:4])) + 0.4 * float(np.mean(w))
    nk = max(1, len(score) - L + 1)
    agg = np.array([seg_val(score, k) for k in range(nk)])
    order = np.argsort(-agg)
    picked = []
    for k in order:
        k = int(k)
        t = k * WIN
        if all(abs(t - q[0]) >= 60 for q in picked):
            m10 = lambda v: round(10 * seg_val(v, k), 1)
            if mode == "atmos" and objs:
                if use_mv and m10(mov) < 2:
                    continue
                mets = ([("движение", m10(mov))] if use_mv else []) + \
                       ([("верх", m10(up)), ("бас", m10(lfe)), ("тылы", m10(sur))] if use_fx else [])
                flag = ""
            elif mode == "atmos":
                mets = [("тылы", m10(sur)), ("бас", m10(lfe)), ("перепады", m10(dyn))]
                flag = ""
            else:
                mets = [("речь", m10(speech)), ("эффекты", m10((sur + lfe) / 2))]
                flag = "проблемное место" if extra and any(a < t + 60 and b > t for a, b in extra) else ""
            d = ", ".join(f"{n_} {v_:.0f}/10" for n_, v_ in mets) + (f", {flag}" if flag else "")
            wts = {"движение": 0.45, "верх": 0.25, "бас": 0.15, "тылы": 0.15, "перепады": 0.15,
                   "речь": 0.5, "эффекты": 0.5}
            sw = sum(wts.get(n_, 0.1) for n_, _ in mets)
            total = sum(wts.get(n_, 0.1) * v_ for n_, v_ in mets) / sw
            seg = score[k:k + L]
            hit = np.nonzero(seg >= 0.6 * float(seg.max()))[0] if len(seg) else np.array([0])
            s0, s1 = int(hit[0]), int(hit[-1])
            while s1 - s0 + 1 < 3 and (s0 > 0 or s1 < len(seg) - 1):
                if s0 > 0: s0 -= 1
                if s1 - s0 + 1 < 3 and s1 < len(seg) - 1: s1 += 1
            picked.append(((k + s0) * WIN, round(total, 1), d, mets, flag, (k + s1 + 1) * WIN))
        if len(picked) >= top:
            break
    return sorted(picked)


BED_POS = {"L": (-1, 1, 0), "R": (1, 1, 0), "C": (0, 1, 0), "Ls": (-1, -0.3, 0), "Rs": (1, -0.3, 0),
           "Lss": (-1, 0, 0), "Rss": (1, 0, 0), "Lrs": (-1, -1, 0), "Rrs": (1, -1, 0),
           "Lts": (-1, 0, 1), "Rts": (1, 0, 1), "Ltf": (-1, 0.5, 1), "Rtf": (1, 0.5, 1),
           "Ltm": (-1, 0, 1), "Rtm": (1, 0, 1), "Ltr": (-1, -0.5, 1), "Rtr": (1, -0.5, 1)}


def parse_meta_pos(path):
    ev, cur = {}, None
    with open(path, encoding="utf-8") as f:
        for line in f:
            m = re.match(r"\s*-\s*ID:\s*(\d+)", line)
            if m:
                cur = [int(m.group(1)), None]; continue
            if cur is None:
                continue
            m = re.match(r"\s*samplePos:\s*(\d+)", line)
            if m:
                cur[1] = int(m.group(1)); continue
            m = re.match(r"\s*pos:\s*\[([^\]]*)\]", line)
            if m and cur[1] is not None:
                ev.setdefault(cur[0], []).append((cur[1], [float(v) for v in m.group(1).split(",")]))
    return {i: (np.array([a for a, _ in v]), np.array([b for _, b in v])) for i, v in ev.items()}


def atmos_window_rows(atmos, WIN=5, SUB=0.5):
    text, an, mn, ids, beds = parse_atmos(atmos)
    d = os.path.dirname(atmos)
    audio, meta = os.path.join(d, os.path.basename(an)), os.path.join(d, os.path.basename(mn))
    off, size, nch = caf_data(audio)
    sr = 48000
    names = re.findall(r"channel:\s*(\w+)", text)[:beds]
    sub_n = int(SUB * sr)
    frames = size // (3 * nch)
    nsub = frames // sub_n
    per_win = int(round(WIN / SUB))
    nwin = nsub // per_win
    if nwin <= 0:
        return []
    nsub = nwin * per_win
    dec = 4
    E = np.zeros((nsub, nch))
    g = 20
    with open(audio, "rb") as f:
        f.seek(off)
        for k0 in range(0, nsub, g):
            k1 = min(nsub, k0 + g)
            b = f.read((k1 - k0) * sub_n * nch * 3)
            u = np.frombuffer(b[:(k1 - k0) * sub_n * nch * 3], dtype=np.uint8).reshape(k1 - k0, sub_n, nch, 3)
            u = u[:, ::dec].astype(np.int32)
            v = (u[..., 0] << 16) | (u[..., 1] << 8) | u[..., 2]
            v = v - ((v & 0x800000) << 1)
            x = v.astype(np.float64) / 8388608.0
            E[k0:k1] = np.mean(x * x, axis=1)
    mid = (np.arange(nsub) + 0.5) * sub_n
    P = np.zeros((nsub, nch, 3))
    lfe = []
    mp = parse_meta_pos(meta) if os.path.exists(meta) else {}
    for ch, i in enumerate(ids[:nch]):
        if ch < beds:
            nm = names[ch] if ch < len(names) else ""
            if nm.upper() == "LFE":
                lfe.append(ch)
            P[:, ch] = BED_POS.get(nm, (0, 0, 0))
        elif i in mp:
            sp_, ps = mp[i]
            j = np.clip(np.searchsorted(sp_, mid, side="right") - 1, 0, len(sp_) - 1)
            P[:, ch] = ps[j]
    keep = [c for c in range(nch) if c not in lfe]
    Ek, Pk = E[:, keep], P[:, keep]
    z = np.clip(Pk[..., 2], 0, 1)
    rear = np.clip(-Pk[..., 1], 0, 1)
    mv = np.zeros_like(Ek)
    mv[1:] = np.linalg.norm(Pk[1:] - Pk[:-1], axis=2)
    def win(v):
        return v.reshape(nwin, per_win).mean(axis=1)
    tot = win(Ek.sum(axis=1)) + 1e-12
    lf = win(E[:, lfe].sum(axis=1)) if lfe else np.full(nwin, 1e-12)
    db = lambda v: 10 * np.log10(np.maximum(v, 1e-12))
    rows = np.stack([db(tot + lf), db(win((Ek * rear).sum(axis=1))), db(lf),
                     db(win((Ek * z).sum(axis=1))), db(win((Ek * mv).sum(axis=1)))], axis=1)
    return [tuple(map(float, r)) for r in rows]


def atmos_moment_rows(ffmpeg, truehdd, src, idx, dur, state, progress, runner, stop, partial, tmp, WIN=5, CH=120):
    import concurrent.futures as cf
    rows = state.setdefault("rows", [])
    t0 = len(rows) * WIN
    if dur and t0 >= dur - 1:
        return
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp, exist_ok=True)
    nw = max(1, min(8, (os.cpu_count() or 2) // 2))
    seglist = os.path.join(tmp, "segs.csv")
    ff = runner.spawn([ffmpeg, "-v", "quiet", "-y"] + (["-ss", f"{t0:.3f}"] if t0 else []) +
                      ["-i", src, "-map", f"0:{idx}", "-c", "copy", "-f", "segment", "-segment_time", str(CH),
                       "-segment_format", "truehd", "-segment_list", seglist, "-segment_list_type", "csv",
                       os.path.join(tmp, "s%05d.thd")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    halt = threading.Event()
    def stopped():
        return halt.is_set() or (stop is not None and stop.is_set()) or runner.cancel.is_set()
    def decode(n, seg):
        d = os.path.join(tmp, f"d{n}")
        os.makedirs(d, exist_ok=True)
        base = os.path.join(d, "c")
        try:
            if stopped():
                return None
            p = runner.spawn([truehdd, "decode", "--loglevel", "error", seg, "--output-path", base],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                while p.poll() is None:
                    if stopped():
                        try: p.kill()
                        except Exception: pass
                        return None
                    time.sleep(0.2)
            finally:
                runner.release(p)
            if runner.killed_by_stop(p):
                return None
            if not os.path.exists(base + ".atmos"):
                return [], 0.0
            try:
                _, sz_, n_ = caf_data(base + ".atmos.audio")
                got = sz_ / (3 * n_ * 48000)
            except Exception:
                got = 0.0
            return atmos_window_rows(base + ".atmos", WIN), got
        finally:
            shutil.rmtree(d, ignore_errors=True)
            try: os.remove(seg)
            except Exception: pass
    pool = cf.ThreadPoolExecutor(max_workers=nw)
    futs, done_n, seen, last = {}, 0, 0, 0.0
    try:
        while True:
            if stopped():
                return
            try:
                lines = [ln.split(",") for ln in open(seglist, encoding="utf-8").read().splitlines() if ln.strip()]
            except Exception:
                lines = []
            for ln in lines[seen:]:
                n = seen
                futs[n] = (float(ln[1]), float(ln[2]), pool.submit(decode, n, os.path.join(tmp, ln[0])))
                seen += 1
            while done_n in futs and futs[done_n][2].done():
                start, end, fu = futs.pop(done_n)
                res = fu.result()
                if res is None:
                    return
                new, got = res
                real0 = max(start, end - got) if got else start
                want = int(round((t0 + real0) / WIN))
                if want > len(rows) and rows:
                    rows.extend([rows[-1]] * (want - len(rows)))
                elif want < len(rows):
                    new = new[len(rows) - want:]
                rows.extend(new)
                done_n += 1
                if partial:
                    try: partial()
                    except Exception: pass
            ff_end = ff.poll() is not None
            if dur:
                progress(min(1.0, len(rows) * WIN / dur), f"объекты Atmos — {nw} потоков")
            if ff_end and not futs and done_n >= seen:
                try:
                    if len([ln for ln in open(seglist, encoding="utf-8").read().splitlines() if ln.strip()]) > seen:
                        continue
                except Exception:
                    pass
                if stopped():
                    return
                if ff.returncode:
                    raise RuntimeError(f"ffmpeg оборвался при чтении дорожки (код {ff.returncode}), "
                                       f"просмотрено до {fmt_time(len(rows) * WIN)}")
                return
            time.sleep(0.2)
    finally:
        halt.set()
        try: ff.kill()
        except Exception: pass
        runner.release(ff)
        pool.shutdown(wait=True, cancel_futures=True)
        shutil.rmtree(tmp, ignore_errors=True)


def best_moments(ffmpeg, src, en_idx, en_layout, en_ch, ru_src, ru_idx, dur, mode, progress, runner, extra=None, top=8,
                 partial=None, stop=None, state=None, truehdd=None, tmp=None, opts=None, ru_mid="FC"):
    SR, WIN = 8000, 5
    if mode == "atmos" and truehdd and tmp:
        state = state if state is not None else {}
        last = [0.0]
        def part():
            if partial and time.time() - last[0] >= 1:
                last[0] = time.time()
                partial(_moments_rank(state["rows"], [], mode, extra, top, WIN, opts))
        atmos_moment_rows(ffmpeg, truehdd, src, en_idx, dur, state, progress, runner, stop, part, tmp, WIN)
        runner.check()
        return _moments_rank(state.get("rows", []), [], mode, extra, top, WIN, opts)
    try:
        _, names = layout_channels(ffmpeg, en_layout, en_ch)
    except Exception:
        names = ["FL", "FR", "FC", "LFE"][:en_ch] + [f"S{k}" for k in range(max(0, en_ch - 4))]
    state = state if state is not None else {}
    rows, sp = state.setdefault("rows", []), state.setdefault("sp", [])
    t0 = len(rows) * WIN
    ss = ["-ss", f"{t0:.3f}"] if t0 else []
    want_sp = mode == "check" and ru_src is not None and len(sp) >= len(rows)
    one_pass = want_sp and os.path.abspath(ru_src) == os.path.abspath(src) and bool(en_layout)
    if one_pass:
        fc = (f"[0:{en_idx}]aresample={SR},aformat=sample_fmts=fltp:sample_rates={SR}:channel_layouts={en_layout}[a];"
              f"[0:{ru_idx}]pan=mono|c0={ru_mid},highpass=300,lowpass=3400,aresample={SR},"
              f"aformat=sample_fmts=fltp:sample_rates={SR}:channel_layouts=mono[b];[a][b]amerge=inputs=2[o]")
        cmd = [ffmpeg, "-v", "error"] + ss + ["-i", src, "-filter_complex", fc, "-map", "[o]", "-c:a", "pcm_f32le",
                                              "-f", "f32le", "-"]
    else:
        cmd = [ffmpeg, "-v", "error"] + ss + ["-i", src, "-map", f"0:{en_idx}", "-ar", str(SR), "-c:a", "pcm_f32le",
                                              "-f", "f32le", "-"]
    p = runner.spawn(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=1 << 22)
    p2 = None
    nch = en_ch + (1 if one_pass else 0)
    def speech_of(y):
        fr = y[:len(y) // 400 * 400].reshape(-1, 400)
        en_ = np.mean(fr * fr, axis=1) + 1e-12
        return float(np.mean(en_ > np.median(en_) * 0.5)) * float(np.std(np.log10(en_)))
    if want_sp and not one_pass:
        cmd2 = [ffmpeg, "-v", "error"] + ss + ["-i", ru_src, "-map", f"0:{ru_idx}", "-af",
                f"pan=mono|c0={ru_mid},highpass=300,lowpass=3400", "-ar", str(SR), "-c:a", "pcm_f32le", "-f", "f32le", "-"]
        p2 = runner.spawn(cmd2, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=1 << 22)
    sur_i = [k for k, n in enumerate(names) if n not in ("FL", "FR", "FC", "LFE")]
    lfe_i = names.index("LFE") if "LFE" in names else None
    blk = SR * WIN * nch * 4
    last = time.time()
    ru_p, rc, rc2 = p2, None, None
    try:
        while True:
            runner.check()
            if stop is not None and stop.is_set():
                break
            b = p.stdout.read(blk)
            if runner.killed_by_stop(p):
                raise Cancelled()
            if len(b) < nch * 4 * SR:
                try:
                    rc = p.wait(timeout=60)
                except subprocess.TimeoutExpired:
                    rc = None
                break
            xa = np.frombuffer(b[:len(b) // (nch * 4) * nch * 4], dtype="<f4").reshape(-1, nch).astype(np.float64)
            x = xa[:, :en_ch]
            e = np.mean(x * x, axis=0) + 1e-12
            tot = float(np.sum(e))
            row = (10 * np.log10(tot), float(np.sum(e[sur_i]) / tot) if sur_i else 0.0,
                   10 * np.log10(e[lfe_i]) if lfe_i is not None else -120.0)
            s_ = speech_of(xa[:, en_ch]) if one_pass else None
            if p2 is not None:
                b2 = p2.stdout.read(SR * WIN * 4)
                if runner.killed_by_stop(p2):
                    raise Cancelled()
                if len(b2) >= SR * 4:
                    s_ = speech_of(np.frombuffer(b2[:len(b2) // 4 * 4], dtype="<f4").astype(np.float64))
                else:
                    try:
                        rc2 = p2.wait(timeout=60)
                    except subprocess.TimeoutExpired:
                        rc2 = None
                    if rc2:
                        raise RuntimeError(f"ffmpeg оборвался при чтении озвучки (код {rc2}), "
                                           f"прочитано {fmt_time(len(rows) * WIN)}")
                    p2 = None
            rows.append(row)
            if s_ is not None:
                sp.append(s_)
            if dur:
                progress(min(len(rows) * WIN / dur, 1.0), "анализ звука и речи" if mode == "check" else "анализ оригинала")
            if partial and len(rows) >= 24 and time.time() - last >= 2:
                last = time.time()
                try:
                    partial(_moments_rank(rows, sp, mode, extra, top, WIN, opts))
                except Exception:
                    pass
    finally:
        for q in (p, ru_p):
            if q is None:
                continue
            try: q.kill()
            except Exception: pass
            runner.release(q)
    if runner.killed_by_stop(p):
        raise Cancelled()
    if rc:
        raise RuntimeError(f"ffmpeg оборвался при чтении дорожки (код {rc}), просмотрено до {fmt_time(len(rows) * WIN)}")
    return _moments_rank(rows, sp, mode, extra, top, WIN, opts)
