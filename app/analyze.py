# -*- coding: utf-8 -*-
import os
import json
import time

try:
    import numpy as np
except Exception:
    np = None

AN_VER = 2
AN_BLK = 24000
AN_SPEECH_DB = -30.0
AN_SIDE_DB = 6.0
AN_COH_SAME = 0.6
AN_COH_OTHER = 0.3
AN_TWO_SHARE = 0.25
AN_TWO_DIST = 0.7
AN_NOTR_DB = 20.0
AN_LEAK_DB = -12.0
AN_LEAK_MIX = -8.0
AN_LEAK_RU = -6.0
AN_GAP_DB = -8.0
AN_LOUD_DB = 6.0
AN_LEVEL_DB = 3.0
AN_DBL = 0.25
AN_DRIFT_MS = 10.0

AN_KINDS = {
    "montage": ("Дубляж не совпадает с оригиналом", 3, 4.0),
    "side_only": ("Русский голос только сбоку", 3, 1.0),
    "en_no_ru": ("Английская речь без русской", 2, 1.5),
    "two": ("Двое говорят одновременно", 2, 1.0),
    "drift": ("Сдвиг дубляжа меняется", 2, 0.0),
    "panned": ("Голос дубляжа сдвинут в сторону", 1, 1.5),
    "ru_no_en": ("Русская речь без английской", 1, 1.5),
    "leak": ("Английский отголосок", 3, 1.0),
    "gap": ("Провал русской речи", 3, 1.0),
    "doubling": ("Задвоение голоса", 3, 2.0),
    "loud": ("Русская речь громче английской", 1, 1.5),
    "level": ("Громкость не как в оригинале", 1, 10.0),
}


def an_place_word(p):
    x, y, z = (float(v) for v in p[:3])
    fy = "впереди" if y > 0.35 else ("сзади" if y < -0.35 else "сбоку")
    fx = "слева" if x < -0.35 else ("справа" if x > 0.35 else ("по центру" if fy == "впереди" else ""))
    s = " ".join(w for w in ((fy, fx) if fy != "сбоку" else (fx or "посередине", "сбоку" if fx else "")) if w)
    return s + (", сверху" if z > 0.35 else "")


def _an_band(x, lo=250.0, hi=5000.0, sr=48000):
    x = np.asarray(x, np.float64)
    F = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / sr)
    F[(f < lo) | (f > hi)] = 0
    return np.fft.irfft(F, len(x))


def _an_blk_e(x, nb):
    return (np.asarray(x[:nb * AN_BLK], np.float64).reshape(nb, AN_BLK) ** 2).sum(1)


def _an_proj(xb, EBs):
    m = len(EBs)
    nb = xb.shape[0]
    if not m:
        return np.zeros(nb)
    EE = np.zeros((nb, m, m))
    for p in range(m):
        for q in range(p, m):
            EE[:, p, q] = EE[:, q, p] = (EBs[p] * EBs[q]).sum(1)
    lam = 1e-6 * np.trace(EE, axis1=1, axis2=2)[:, None, None] * np.eye(m)[None] + 1e-20 * np.eye(m)[None]
    XE = np.stack([(xb * eb).sum(1) for eb in EBs], 1)
    v = np.einsum("bi,bij,bj->b", XE, np.linalg.inv(EE + lam), XE)
    return np.clip(v, 0.0, (xb ** 2).sum(1))


def _an_acf(x, sr=48000):
    q = 4
    fs = sr // q
    from numpy.fft import rfft, irfft
    n = len(x) // q * q
    y = np.asarray(x[:n], np.float64).reshape(-1, q).mean(1)
    F = rfft(y)
    f = np.fft.rfftfreq(len(y), 1 / fs)
    F[(f < 300) | (f > 4000)] = 0
    y = irfft(F, len(y))
    M, m3 = int(0.060 * fs), int(0.003 * fs)
    nf = 1 << int(np.ceil(np.log2(fs + M + 1)))
    out = []
    for s in range(0, len(y) - fs + 1, fs):
        a_ = y[s:s + fs]
        e_ = float(a_ @ a_)
        if e_ < 1e-12:
            out.append(None)
            continue
        A_ = rfft(a_, nf)
        c = irfft(A_ * np.conj(A_), nf)[m3:M + 1] / e_
        out.append(np.abs(c))
    return out


def _an_doubling(mix, ref, sr=48000):
    am, ar = _an_acf(mix, sr), _an_acf(ref, sr)
    fs = sr // 4
    m3 = int(0.003 * fs)
    out = []
    for i in range(min(len(am), len(ar))):
        if am[i] is None or ar[i] is None:
            out.append((np.nan, 0.0))
            continue
        ex = am[i] - ar[i]
        j = int(np.argmax(ex))
        out.append((float(max(0.0, ex[j])), float((j + m3) * 1000 / fs)))
    return out


def _an_runs(mask, min_blk, gap=1):
    out, i, n = [], 0, len(mask)
    while i < n:
        if not mask[i]:
            i += 1
            continue
        j, last = i, i
        while j < n and (mask[j] or j - last <= gap):
            if mask[j]:
                last = j
            j += 1
        if last + 1 - i >= min_blk:
            out.append((i, last + 1))
        i = j
    return out


def track_analysis(work, tools, ru_src, ru_idx, pans, delays, R, log=lambda *a: None, prog=lambda *a: None,
                   result=None, t_shift=0.0):
    t_start = time.time()
    atmos = os.path.join(work, "film.atmos")
    A = _ai_setup(atmos)
    lanes = ["C"] + [g for g in SIDE_GROUPS if g in pans]
    exprs = ["FC"] + [pans[g] for g in lanes[1:]]
    total, nch, off, beds = A["total"], A["nch"], A["off"], A["beds"]
    objs = [k for k in range(nch) if A["names"][k] != "LFE"]
    nb = total // AN_BLK
    L, P = int(BANDIT_CHUNK * 48000), int(BANDIT_PAD * 48000)
    sdir = os.path.join(work, "ai_stems")
    nl = len(lanes)
    OE = np.zeros((nch, nb), np.float32)
    OV = np.zeros((nch, nb), np.float32)
    PW = np.zeros((nch, nl, nb), np.float16)
    PX = np.zeros((nch, 3, nb), np.float16)
    ES = np.zeros((nl, nb), np.float32)
    RS = np.zeros((nl, nb), np.float32)
    RC = np.zeros((nl, nb), np.float32)
    DE = np.zeros((nl, nb), np.float32)
    OR = np.zeros((nl, nb), np.float32)
    nsec = total // 48000 + 1
    LAG = np.full(nsec, np.nan, np.float32)
    LCR = np.full(nsec, np.nan, np.float32)
    post = bool(result and os.path.isfile(result))
    if post:
        AR = _ai_setup(result)
        if AR["nch"] != nch or AR["total"] < total - 48000:
            log(f"  ! мастер сборки ({os.path.basename(result)}) — другие объекты или длина: «после сборки» пропущено")
            post = False
    if post:
        XE = np.zeros((nch, nb), np.float32)
        XV = np.zeros((nch, nb), np.float32)
        XR = np.zeros((nch, nb), np.float32)
        DBL = np.full((nsec, 2), np.nan, np.float32)
    dub = _DubRange(tools["ffmpeg"], ru_src, ru_idx, exprs, delays)
    fr = open(AR["audio"], "rb") if post else None
    try:
        with open(A["audio"], "rb") as fh:
            nck = (total + L - 1) // L
            for ci, a in enumerate(range(0, total, L)):
                R.check()
                b = min(total, a + L)
                a0, b0 = max(0, a - P), min(total, b + P)
                n0 = b0 - a0
                prog(ci / nck, f"анализ: кусок {ci + 1} из {nck}")
                dsig = dub.read(a0, b0)
                xp = av_read_caf(fh, off, nch, a0, n0).astype(np.float32)
                ln, ww, srows = _ai_lanes(A, xp, a0, n0, lanes)
                ST = {}

                def st_(nm, _ci=ci, _n=n0):
                    if nm not in ST:
                        v_ = _stem(sdir, _ci, nm, _n, tools, R)
                        ST[nm] = None if v_ is None else np.asarray(v_[:_n], np.float32)
                    v_ = ST[nm]
                    return None if v_ is None else np.asarray(v_, np.float64)
                try:
                    _lg, pts = _dub_lag(ln, dsig, st_, lanes, a0, n0)
                except Exception as ex:
                    _lg, pts = None, []
                    log(f"  ! сдвиг дубляжа на куске {ci + 1} не измерен: {ex}")
                for t_, l_, c_ in pts:
                    s_ = int(round(t_ / 48000))
                    if a <= t_ < b and 0 <= s_ < nsec:
                        LAG[s_], LCR[s_] = l_ * 1000 / 48000, c_
                i0, i1 = a // AN_BLK, min(nb, b // AN_BLK)
                o_ = i0 * AN_BLK - a0
                m_ = i1 - i0
                if m_ <= 0:
                    continue
                cut = slice(o_, o_ + m_ * AN_BLK)
                ENs = {g: st_(f"en{g}") for g in lanes}
                RUs = {g: st_(f"ru{g}") for g in lanes}
                RUx = RUs
                if post and _lg is not None:
                    RUx = {g: (None if v_ is None else _vdelay(v_, _lg)) for g, v_ in RUs.items()}
                EBs = [_an_band(ENs[g][cut]).reshape(m_, AN_BLK) for g in lanes
                       if ENs[g] is not None and len(ENs[g]) >= cut.stop]
                RBs = [_an_band(RUx[g][cut]).reshape(m_, AN_BLK) for g in lanes
                       if RUx[g] is not None and len(RUx[g]) >= cut.stop] if post else []
                for j, g in enumerate(lanes):
                    e_ = ENs[g]
                    r_ = RUs[g]
                    if e_ is not None and len(e_) >= cut.stop:
                        ES[j, i0:i1] = _an_blk_e(e_[cut], m_)
                        if g in ln:
                            OR[j, i0:i1] = _an_blk_e(np.asarray(ln[g][cut], np.float64) - e_[cut], m_)
                    if r_ is not None and len(r_) >= cut.stop:
                        RS[j, i0:i1] = _an_blk_e(r_[cut], m_)
                        if j < len(dsig) and len(dsig[j]) >= cut.stop:
                            DE[j, i0:i1] = _an_blk_e(np.asarray(dsig[j][cut], np.float64) - r_[cut], m_)
                rc_ = RUs.get("C")
                if rc_ is not None and len(rc_) >= cut.stop:
                    cb = rc_[cut].reshape(m_, AN_BLK)
                    ec = (cb ** 2).sum(1)
                    for j, g in enumerate(lanes):
                        r_ = RUs[g]
                        if g == "C":
                            RC[j, i0:i1] = 1.0
                        elif r_ is not None and len(r_) >= cut.stop:
                            xb = r_[cut].reshape(m_, AN_BLK)
                            RC[j, i0:i1] = (cb * xb).sum(1) / (np.sqrt(ec * (xb ** 2).sum(1)) + 1e-20)
                tcb = a0 + o_ + (np.arange(m_) + 0.5) * AN_BLK
                for k in objs:
                    xb = np.asarray(xp[cut, k], np.float64).reshape(m_, AN_BLK)
                    OE[k, i0:i1] = (xb ** 2).sum(1)
                    OV[k, i0:i1] = _an_proj(_an_band(xb.reshape(-1)).reshape(m_, AN_BLK), EBs) if np.any(xb) else 0.0
                    oid = A["ids"][k] if k < len(A["ids"]) else None
                    if k >= beds and oid in A["mpos"]:
                        sp_, ps_ = A["mpos"][oid]
                        ps_ = np.asarray(ps_, np.float64)[:, :3]
                        jq = np.clip(np.searchsorted(sp_, tcb, side="right") - 1, 0, len(sp_) - 1)
                        pp = ps_[jq]
                        G8 = ao_pan71(pp)
                        pw = {"FL": G8[:, 0], "FR": G8[:, 1], "C": G8[:, 2],
                              "SL": np.sqrt(G8[:, 6] ** 2 + G8[:, 4] ** 2), "SR": np.sqrt(G8[:, 7] ** 2 + G8[:, 5] ** 2)}
                        nrm = sum(pw[g] ** 2 for g in lanes) + 1e-12
                        for j, g in enumerate(lanes):
                            PW[k, j, i0:i1] = pw[g] ** 2 / nrm
                        PX[k, :, i0:i1] = pp.T
                    elif A["names"][k] in lanes:
                        PW[k, lanes.index(A["names"][k]), i0:i1] = 1.0
                        PX[k, :, i0:i1] = np.array([[0.0], [1.0], [0.0]]) if A["names"][k] == "C" else 0.0
                if post:
                    xr = av_read_caf(fr, AR["off"], nch, a0, max(0, min(n0, AR["total"] - a0))).astype(np.float32)
                    if len(xr) < n0:
                        xr = np.concatenate([xr, np.zeros((n0 - len(xr), nch), np.float32)])
                    mix = np.zeros(m_ * AN_BLK)
                    for k in objs:
                        xb = np.asarray(xr[cut, k], np.float64).reshape(m_, AN_BLK)
                        XE[k, i0:i1] = (xb ** 2).sum(1)
                        xbb = _an_band(xb.reshape(-1)).reshape(m_, AN_BLK) if np.any(xb) else xb
                        XV[k, i0:i1] = _an_proj(xbb, EBs)
                        XR[k, i0:i1] = _an_proj(xbb, RBs)
                        wv_ = np.sqrt(XR[k, i0:i1] / (XE[k, i0:i1] + 1e-30))
                        mix += (xb * wv_[:, None]).reshape(-1)
                    dc_ = np.asarray(dsig[0], np.float64) if len(dsig) and len(dsig[0]) >= cut.stop else None
                    if dc_ is not None and np.any(dc_):
                        if _lg is not None:
                            dc_ = _vdelay(dc_, _lg)
                        for s_off, (fr_, lg_) in enumerate(_an_doubling(mix, dc_[cut])):
                            s_ = (a0 + o_) // 48000 + s_off
                            if 0 <= s_ < nsec:
                                DBL[s_] = (fr_, lg_)
                    xr = None
                xp = ln = dsig = None
                ST.clear()
    finally:
        dub.close()
        if fr:
            fr.close()
    prog(0.97, "анализ: итог")
    S = dict(OE=OE, OV=OV, PW=PW, PX=PX, ES=ES, RS=RS, RC=RC, DE=DE, OR=OR, LAG=LAG, LCR=LCR)
    if post:
        S.update(XE=XE, XV=XV, XR=XR, DBL=DBL)
    rep = an_report(S, A, lanes, objs, post, t_shift)
    rep.update(ver=AN_VER, work=work, result=result if post else None, made=time.strftime("%Y-%m-%d %H:%M"),
               took=round(time.time() - t_start, 1), t_shift=t_shift)
    try:
        np.savez_compressed(os.path.join(work, "analysis.npz"), **S)
        with open(os.path.join(work, "analysis.json"), "w", encoding="utf-8") as f:
            json.dump(rep, f, ensure_ascii=False, indent=1)
    except Exception as ex:
        log(f"  ! анализ не сохранён: {ex}")
    return rep


def an_report(S, A, lanes, objs, post, t_shift=0.0):
    OE, OV, PW, PX, ES, RS, RC = (np.asarray(S[k], np.float64) for k in ("OE", "OV", "PW", "PX", "ES", "RS", "RC"))
    DE, OR, LAG = (np.asarray(S[k], np.float64) for k in ("DE", "OR", "LAG"))
    nb = OE.shape[1]
    bs = AN_BLK / 48000
    db = lambda x: 10 * np.log10(np.maximum(x, 1e-30))
    names = A["names"]
    oname = lambda k: (names[k] if k < A["beds"] else f"объект {k - A['beds'] + 1}")
    sv = OV[objs].sum(0)
    se, sr = ES.sum(0), RS.sum(0)
    ref_e = np.percentile(se[se > 0], 90) if np.any(se > 0) else 1.0
    ref_r = np.percentile(sr[sr > 0], 90) if np.any(sr > 0) else 1.0
    en_on = se > ref_e * 10 ** (AN_SPEECH_DB / 10)
    ru_on = sr > ref_r * 10 ** (AN_SPEECH_DB / 10)
    both = en_on & ru_on
    ratio = np.median(db(sr[both]) - db(se[both])) if both.any() else 0.0
    M = []

    def add(kind, b0, b1, text, where="", value=None):
        M.append(dict(kind=kind, title=AN_KINDS[kind][0], sev=AN_KINDS[kind][1], t0=round(b0 * bs + t_shift, 2),
                      t1=round(b1 * bs + t_shift, 2), text=text, where=where,
                      value=None if value is None else round(float(value), 1)))

    def runs(mask, kind):
        return _an_runs(mask, max(1, int(round(AN_KINDS[kind][2] / bs))))
    jC = lanes.index("C") if "C" in lanes else 0
    side = [j for j, g in enumerate(lanes) if g != "C"]
    cq = np.lib.stride_tricks.sliding_window_view(np.pad(RS[jC], 2, mode="edge"), 5).max(1)
    for j in side:
        g = lanes[j]
        louder = db(RS[j]) - db(RS[jC])
        m1 = ru_on & (louder >= AN_SIDE_DB) & (RC[j] < AN_COH_OTHER) & (cq < RS[j] * 0.01)
        for b0, b1 in runs(m1, "side_only"):
            add("side_only", b0, b1, f"Русская реплика стоит в {g} дубляжа, в центре её нет (громче центра на "
                f"{np.median(louder[b0:b1]):.0f} дБ). Вариант 6 берёт голос из центра — эта реплика ляжет как музыка "
                f"по месту {g}, а не в объект говорящего.", g, np.median(louder[b0:b1]))
        m2 = ru_on & (louder >= -6.0) & (RC[j] >= AN_COH_SAME) & ~m1
        for b0, b1 in runs(m2, "panned"):
            lm = float(np.median(louder[b0:b1]))
            add("panned", b0, b1, f"Тот же голос и в центре, и в {g} дубляжа (студия сдвинула его в сторону, "
                f"связность {np.median(RC[j, b0:b1]):.2f}; в {g} " + (f"громче центра на {lm:.0f} дБ" if lm > 0 else
                f"тише центра на {-lm:.0f} дБ") + "). " + ("Голос из центра и из сторон, где он тот же, берётся вместе"
                " (1.45.1)." if AI_DUBOBJ_RVC == "coh" else "В объекты идёт только центр — голос тоньше и тише, чем в"
                " дубляже."), g, lm)
            if lm > 0 and AI_DUBOBJ_RVC != "coh":
                M[-1]["sev"] = 2
    sh = OV[objs] / (sv + 1e-30)
    two = np.zeros(nb, bool)
    pair = [None] * nb
    for b in np.where(en_on)[0]:
        big = [objs[i] for i in np.argsort(-sh[:, b])[:3] if sh[i, b] >= AN_TWO_SHARE]
        for x_ in range(len(big)):
            for y_ in range(x_ + 1, len(big)):
                d_ = float(np.linalg.norm(PX[big[x_], :2, b] - PX[big[y_], :2, b]))
                if d_ > AN_TWO_DIST:
                    two[b] = True
                    pair[b] = (big[x_], big[y_])
                    break
            if two[b]:
                break
    for b0, b1 in runs(two, "two"):
        ps = [p for p in pair[b0:b1] if p]
        k1, k2 = max(set(ps), key=ps.count)
        bm = b0 + (b1 - b0) // 2
        add("two", b0, b1, f"Английская речь одновременно в {oname(k1)} ({an_place_word(PX[k1, :, bm])}) и "
            f"{oname(k2)} ({an_place_word(PX[k2, :, bm])}). Русский голос берётся из центра дубляжа и делится по "
            f"долям — в каждом из них будут оба русских голоса (свой громче).", f"{oname(k1)}, {oname(k2)}")
    rel = db(sr + 1e-30) - db(se + 1e-30) - ratio
    for b0, b1 in runs(en_on & (rel < -AN_NOTR_DB), "en_no_ru"):
        add("en_no_ru", b0, b1, "Английская речь есть, русской почти нет (на "
            f"{-np.median(rel[b0:b1]):.0f} дБ меньше обычного). Нет перевода (так бывает: чужой язык, пение) или "
            "дубляж с другого монтажа. Здесь останется оригинал — английская речь.", "", -np.median(rel[b0:b1]))
    for b0, b1 in runs(ru_on & (rel > AN_NOTR_DB), "ru_no_en"):
        add("ru_no_en", b0, b1, "Русская речь есть, английской почти нет: в дубляже добавлена реплика или закадровый "
            "голос, либо другой монтаж.", "", np.median(rel[b0:b1]))
    nsec = len(LAG)
    de_s = np.zeros(nsec)
    or_s = np.zeros(nsec)
    for s_ in range(nsec):
        b_ = slice(2 * s_, min(nb, 2 * s_ + 2))
        de_s[s_] = DE[:, b_].sum()
        or_s[s_] = OR[:, b_].sum()
    ref_m = np.percentile(or_s[or_s > 0], 50) if np.any(or_s > 0) else 1.0
    loud_s = (de_s > ref_m * 0.03) & (or_s > ref_m * 0.03)
    ea, eb = db(OR.sum(0)), db(DE.sum(0))
    envc = np.ones(nb)
    for i in range(nb):
        sl = slice(max(0, i - 8), min(nb, i + 9))
        x_, y_ = ea[sl] - ea[sl].mean(), eb[sl] - eb[sl].mean()
        envc[i] = (x_ @ y_) / np.sqrt((x_ @ x_) * (y_ @ y_) + 1e-9)
    envs = np.array([envc[2 * s_:2 * s_ + 2].mean() if 2 * s_ < nb else 1.0 for s_ in range(nsec)])
    miss = loud_s & np.isnan(LAG) & (envs < 0.3)
    for s0, s1 in _an_runs(miss, int(AN_KINDS["montage"][2]), gap=1):
        add("montage", 2 * s0, 2 * s1, "Музыка и шумы дубляжа здесь не совпадают с оригиналом (или разошлись больше "
            "чем на 60 мс): другой монтаж, вставка, другая версия фильма. Сборка тут не подстроит дубляж — "
            "возможны задвоения и обрывы.", "")
    ok = ~np.isnan(LAG)
    if ok.sum() >= 3:
        lg = LAG.copy()
        idx = np.where(ok)[0]
        for i in range(1, len(idx)):
            s0, s1 = idx[i - 1], idx[i]
            if s1 - s0 <= 3 and abs(lg[s1] - lg[s0]) > AN_DRIFT_MS:
                add("drift", 2 * s0, 2 * s1 + 2, f"Сдвиг дубляжа к оригиналу меняется: {lg[s0]:+.0f} → {lg[s1]:+.0f} мс "
                    "(склейка в дубляже?). Сборка подстраивает его по окнам 3 с — на стыке возможен короткий шов.",
                    "", lg[s1] - lg[s0])
    lag_med = float(np.nanmedian(LAG)) if ok.any() else None
    if post:
        XE, XV, XR = (np.asarray(S[k], np.float64) for k in ("XE", "XV", "XR"))
        DBL = np.asarray(S["DBL"], np.float64)
        xv, xr = XV[objs].sum(0), XR[objs].sum(0)
        leak = db(xv) - db(sv)
        ref_v = np.percentile(sv[en_on], 50) if en_on.any() else 1.0
        xe_ = XE[objs].sum(0)
        mL = (en_on & (leak > AN_LEAK_DB) & (sv > ref_v * 0.1) & (sv > 0.05 * OE[objs].sum(0))
              & (xv > xe_ * 10 ** (AN_LEAK_MIX / 10)) & (xv > xr * 10 ** (AN_LEAK_RU / 10)))
        for b0, b1 in runs(mL, "leak"):
            ks = np.argsort(-XV[objs, b0:b1].sum(1))[:2]
            add("leak", b0, b1, f"После сборки английской речи осталось {np.median(leak[b0:b1]):+.0f} дБ от исходной "
                "(убрано мало). Больше всего — в " + ", ".join(oname(objs[i]) for i in ks) + ".",
                ", ".join(oname(objs[i]) for i in ks), np.median(leak[b0:b1]))
        rr = db(xr) - db(sr)
        strong = ru_on & (sr > ref_r * 0.03)
        rr_med = float(np.median(rr[strong])) if strong.any() else 0.0
        rel_r = rr - rr_med
        for b0, b1 in runs(strong & (rel_r < AN_GAP_DB), "gap"):
            add("gap", b0, b1, f"Русской речи дубляжа в сборке на {-np.median(rel_r[b0:b1]):.0f} дБ меньше обычного: "
                "голос провалился (стал тихим или ушёл не туда).", "", np.median(rel_r[b0:b1]))
        rvse = db(xr) - db(sv)
        for b0, b1 in runs(en_on & strong & (rvse > AN_LOUD_DB), "loud"):
            add("loud", b0, b1, f"Русская речь после сборки громче английской на {np.median(rvse[b0:b1]):.0f} дБ.",
                "", np.median(rvse[b0:b1]))
        dm = np.nan_to_num(DBL[:, 0]) >= AN_DBL
        for s0, s1 in _an_runs(dm, int(AN_KINDS["doubling"][2]), gap=1):
            lgs = DBL[s0:s1, 1]
            add("doubling", 2 * s0, 2 * s1, f"Русский голос звучит дважды: копия через {np.nanmedian(np.abs(lgs)):.0f} мс "
                f"(в дубляже такой копии нет; сила {np.nanmedian(DBL[s0:s1, 0]):.2f}). Похоже на эхо или двойную вставку.",
                "", np.nanmedian(np.abs(lgs)))
        W = 20
        for w0 in range(0, nb - W + 1, W):
            eo, ex = OE[objs, w0:w0 + W].sum(), XE[objs, w0:w0 + W].sum()
            if eo > 0 and ex > 0 and abs(db(ex) - db(eo)) > AN_LEVEL_DB and (en_on[w0:w0 + W].mean() > 0.3):
                add("level", w0, w0 + W, f"За эти 10 с сборка {'громче' if ex > eo else 'тише'} оригинала на "
                    f"{abs(db(ex) - db(eo)):.1f} дБ.", "", db(ex) - db(eo))
    M.sort(key=lambda m: (m["t0"], -m["sev"]))
    tot_v = sv.sum() + 1e-30
    rows = []
    for k in objs:
        e_ = OE[k]
        if e_.sum() <= 0:
            continue
        on = e_ > 0
        w_ = e_ / (e_.sum() + 1e-30)
        pos = (PX[k] * w_).sum(1)
        pwm = (PW[k] * w_).sum(1)
        r = dict(k=int(k), name=oname(k), place=an_place_word(pos) if k >= A["beds"] else names[k],
                 pos=[round(float(v), 2) for v in pos],
                 lanes={lanes[j]: int(round(100 * float(pwm[j]))) for j in range(len(lanes))},
                 moves=bool(np.nanstd(PX[k, 0, on]) + np.nanstd(PX[k, 1, on]) > 0.15) if on.any() else False,
                 level=round(float(db(e_[on].mean())), 1) if on.any() else None,
                 en_share=round(100 * float(OV[k].sum() / tot_v), 1),
                 en_time=round(float((OV[k] > 0.25 * sv)[en_on].mean() * 100) if en_on.any() else 0.0, 1))
        if post:
            xe = np.asarray(S["XE"][k], np.float64)
            r["level_diff"] = round(float(db(xe.sum()) - db(e_.sum())), 1)
            ov, xv_ = float(OV[k][en_on].sum()), float(np.asarray(S["XV"][k], np.float64)[en_on].sum())
            r["en_left"] = round(float(db(xv_) - db(ov)), 1) if ov > 0 else None
            xr_ = float(np.asarray(S["XR"][k], np.float64)[en_on].sum())
            r["ru_vs_en"] = round(float(db(xr_) - db(ov)), 1) if ov > 0 and xr_ > 0 else None
        rows.append(r)
    rows.sort(key=lambda r: -r["en_share"])
    dur = nb * bs
    lanes_ru = {lanes[j]: int(round(100 * float(RS[j][ru_on].sum() / (sr[ru_on].sum() + 1e-30)))) for j in range(len(lanes))}
    lanes_en = {lanes[j]: int(round(100 * float(ES[j][en_on].sum() / (se[en_on].sum() + 1e-30)))) for j in range(len(lanes))}
    cover = {}
    for m in M:
        cover[m["kind"]] = cover.get(m["kind"], 0.0) + (m["t1"] - m["t0"])
    summ = dict(dur=round(dur, 1), en_speech=round(float(en_on.sum() * bs), 1), ru_speech=round(float(ru_on.sum() * bs), 1),
                lanes_en=lanes_en, lanes_ru=lanes_ru, lag_ms=None if lag_med is None else round(lag_med, 1),
                lag_ok=round(100 * float(ok[loud_s].mean()), 1) if loud_s.any() else None,
                cover={k: round(v, 1) for k, v in cover.items()}, ratio_db=round(float(ratio), 1))
    if post:
        summ["en_left"] = round(float(db(np.asarray(S["XV"], np.float64)[objs][:, en_on].sum()) - db(sv[en_on].sum())), 1)
        summ["ru_vs_en"] = round(float(db(np.asarray(S["XR"], np.float64)[objs][:, en_on].sum()) - db(sv[en_on].sum())), 1)
        summ["level_diff"] = round(float(db(np.asarray(S["XE"], np.float64)[objs].sum()) - db(OE[objs].sum())), 1)
    return dict(moments=M, objects=rows, summary=summ, lanes=lanes, post=bool(post))
