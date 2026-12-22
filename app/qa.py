# -*- coding: utf-8 -*-


def qa_compare(N_, R_, E_, delays, progress, runner):
    n = min(len(N_), len(R_), len(E_))
    W, M = 5 * FS, 300
    dl = sorted(delays)
    probe = [float(np.sqrt(np.mean(bandfilt(N_[s:s + 2 * FS], 150, 6000) ** 2)))
             for s in np.linspace(FS, max(FS, n - 3 * FS), 40).astype(int)]
    ref = float(np.median([p for p in probe if p > 0] or [1e-9]))
    thr = (0.05 * ref) ** 2
    rows = []
    lag_e = 0
    total_w = max(1, n // W)
    for i, st in enumerate(range(FS, n - W - FS, W)):
        if i % 40 == 0:
            runner.check()
            progress(i / total_w, f"{fmt_time(st / FS)}")
        a = bandfilt(N_[st:st + W], 150, 6000)
        if float(np.dot(a, a)) < W * thr:
            continue
        t = st / FS
        d = 0
        for tt, dd in dl:
            if tt <= t:
                d = dd
        L0 = int(round(d / 3))
        rs = st - L0 - M
        if rs < 0 or rs + W + 2 * M > len(R_):
            continue
        b = bandfilt(R_[rs:rs + W + 2 * M], 150, 6000)
        s_r, cr, _ = xlag(a, b, M)
        Me = 800
        es = st - lag_e - Me
        if es < 0 or es + W + 2 * Me > len(E_):
            continue
        eb = bandfilt(E_[es:es + W + 2 * Me], 150, 6000)
        s_e, ce, _ = xlag(a, eb, Me)
        le_ms = (lag_e + Me - s_e) / FS * 1000
        if ce > 0.7:
            lag_e = lag_e + Me - int(round(s_e))
        ra = bandfilt(R_[st - L0:st - L0 + W], 150, 6000)
        ea_ = eb[int(round(s_e)):int(round(s_e)) + W]
        cre = float(np.dot(ra, ea_) / math.sqrt(np.dot(ra, ra) * np.dot(ea_, ea_) + 1e-9))
        rows.append((t, cr, ce, cre, (s_r - M) / FS * 1000, le_ms))
    return rows


def summarize_qa(rows):
    speech = [r for r in rows if r[3] < 0.7]
    if not speech:
        return None
    med_ru = float(np.median([r[1] for r in speech]))
    med_en = float(np.median([r[2] for r in speech]))
    good = [r[4] for r in speech if r[1] > 0.8]
    sync = float(np.median(np.abs(good))) if good else None
    sus = [r for r in speech if r[2] > r[1] - 0.1 and r[1] < 0.8 and r[2] > 0.5]
    me = [r[5] for r in rows if r[3] >= 0.8 and r[2] > 0.8]
    vs_orig = float(np.median(me)) if len(me) >= 3 else None
    return {"n": len(speech), "ru": med_ru, "en": med_en, "sync_ms": sync, "sus": sus,
            "vs_orig_ms": vs_orig, "n_me": len(me)}
