



AV_FR = 0.02
AV_WIN, AV_STEP, AV_MAXLAG = 0.5, 0.1, 0.2
AV_FLOOR = -70.0
AV_PH_BAND = (150.0, 4000.0)
AV_PH_BIAS = 3.0
AV_PH_OBJ_Y, AV_PH_OBJ_Z = 0.7, 0.3
AV_PH_OBJ_XF, AV_PH_OBJ_XC = 0.5, 0.3
AV_PH_MINC = 0.2


def av_measure_start(tools, src, idx, a, audio, R):
    off, size, nch = caf_data(audio)
    total = size // (nch * 3)
    SR = 48000
    n0 = min(total, SR * 12)
    with open(audio, "rb") as f:
        f.seek(off)
        raw = np.frombuffer(f.read(n0 * nch * 3), dtype=np.uint8)
    m = len(raw) // (nch * 3)
    if m < SR * 2:
        return a
    bb = raw[:m * nch * 3].reshape(m, nch, 3).astype(np.int32)
    A = ((((bb[:, :, 0] << 24) | (bb[:, :, 1] << 16) | (bb[:, :, 2] << 8)) >> 8) / 8388608.0).sum(1)
    b0 = max(0.0, a - 8.0)
    tmp = audio + ".start.f32"
    code, o = R.run([tools["ffmpeg"], "-v", "error", "-y", "-ss", f"{b0:.3f}", "-i", src, "-map", f"0:{idx}",
                     "-t", f"{(a - b0) + m / SR + 6:.3f}", "-ac", "8", "-ar", str(SR), "-f", "f32le", tmp], quiet=True)
    try:
        if code != 0:
            return a
        r = np.fromfile(tmp, dtype="<f4").astype(np.float64)
    finally:
        try: os.remove(tmp)
        except Exception: pass
    B = r[: len(r) // 8 * 8].reshape(-1, 8).sum(1)
    a_ = A[SR // 2: SR // 2 + SR * 6]
    if len(B) <= len(a_) + 10 or not np.any(a_):
        return a
    Nf = 1 << (len(a_) + len(B)).bit_length()
    cc = np.fft.irfft(np.fft.rfft(B, Nf) * np.conj(np.fft.rfft(a_, Nf)), Nf)[:len(B) - len(a_) + 1]
    lag = int(np.argmax(cc))
    return b0 + (lag - SR // 2) / SR


def av_is_joc(tools, src, idx):
    return av_obj_kind(tools, src, idx) == "joc"




AV_DTSX_TOOL = "dtsx-decode"
AV_DTSX_NEED = ("Для DTS:X нужен декодер DTS:X (dtsx-decode) — он ещё не установлен. Основная программа → "
                "«Инструменты» → «dtsx-decode» → «Скачать».")
AV_DTSX_NOTE = ("DTS:X сжат без потерь, но объекты из него раскрывает сторонний декодер dtsx-decode — раскрытие "
                "экспериментальное: положения и громкость объектов могут отличаться от того, что сделал бы "
                "фирменный декодер DTS:X.")


def av_obj_kind(tools, src, idx):
    if idx is None or src.lower().endswith(".atmos"):
        return "thd"
    t = next((t for t in audio_tracks(ffprobe_json(tools["ffprobe"], src)) if t["index"] == idx), None)
    return "joc" if t and t.get("joc") else "dtsx" if t and t.get("dtsx") else "thd"


def av_has_obj(t):
    return bool(t.get("atmos") or t.get("joc") or t.get("dtsx"))


def av_trk_label(t):
    return t["label"] + ("  — Atmos из DTS:X" if t.get("dtsx") else "")


_TMP_LOCKS = {}


def tmp_own(base):
    import glob as _g

    def lock(p):
        fh = open(p, "a+b")
        try:
            if IS_WIN:
                import msvcrt
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except Exception:
            fh.close()
            raise
        return fh
    for d_ in _g.glob(_g.escape(base) + "*"):
        try:
            if not re.fullmatch(r"(_\d+_\d+)?", d_[len(base):]) or not os.path.isdir(d_) or d_ in _TMP_LOCKS:
                continue
            lk = os.path.join(d_, "занято")
            if os.path.isfile(lk):
                lock(lk).close()
            elif time.time() - os.path.getmtime(d_) < 3600:
                continue
            shutil.rmtree(d_, ignore_errors=True)
        except Exception:
            pass
    n_ = 1
    while os.path.exists(f"{base}_{os.getpid()}_{n_}"):
        n_ += 1
    d_ = f"{base}_{os.getpid()}_{n_}"
    try:
        os.makedirs(d_, exist_ok=True)
        _TMP_LOCKS[d_] = None
        _TMP_LOCKS[d_] = lock(os.path.join(d_, "занято"))
    except Exception:
        pass
    return d_


def tmp_free(d_):
    fh = _TMP_LOCKS.pop(d_, None)
    if fh:
        try: fh.close()
        except Exception: pass
    shutil.rmtree(d_, ignore_errors=True)
    return not os.path.exists(d_)


def av_cut_and_decode(tools, src, idx, a, dur, tmpd, R, log, prog):
    if src.lower().endswith(".atmos"):
        return src, 0.0
    os.makedirs(tmpd, exist_ok=True)
    kind = av_obj_kind(tools, src, idx)
    joc, dtsx = kind == "joc", kind == "dtsx"
    if dtsx and not find_dtsx():
        raise RuntimeError(AV_DTSX_NEED)
    thd = os.path.join(tmpd, "кусок.ec3" if joc else "кусок.dts" if dtsx else "кусок.thd")
    prog(0.05, "вырезание фрагмента дорожки")
    cmd = [tools["ffmpeg"], "-v", "error", "-y"]
    if a > 0:
        cmd += ["-ss", f"{a:.3f}"]
    cmd += ["-i", src, "-map", f"0:{idx}", "-t", f"{dur:.3f}", "-c", "copy",
            "-f", "eac3" if joc else "dts" if dtsx else "truehd", thd]
    code, o = R.run(cmd)
    if code != 0 or not os.path.exists(thd) or os.path.getsize(thd) == 0:
        raise RuntimeError("ffmpeg не вырезал фрагмент:\n" + o[-600:])
    prog(0.25, "разложение Atmos на объекты (" + ("Cavernize)" if joc else "dtsx-decode)" if dtsx else "truehdd)"))
    mdir = os.path.join(tmpd, "мастер")
    os.makedirs(mdir, exist_ok=True)
    try:
        if dtsx:

            def dp_(f, tx=""):
                R.check()
                prog(0.25 + 0.3 * (f or 0.0), tx)
            dtsx_decode(thd, 0, os.path.join(mdir, "atmos.atmos"), R, log, dp_)
            code, o = 0, ""
        elif joc:
            def cp_(f, tx=""):
                R.check()
                prog(0.25 + 0.3 * (f or 0.0), tx)
            cavern_decode(thd, os.path.join(mdir, "atmos.atmos"), R, log, cp_, dur)
            code, o = 0, ""
        else:
            code, o = R.run([tools["truehdd"], "decode", "--loglevel", "warn", "--presentation", "3", thd,
                             "--output-path", os.path.join(mdir, "atmos")])
    finally:
        try: os.remove(thd)
        except Exception: pass
    at = [os.path.join(mdir, f) for f in os.listdir(mdir) if f.lower().endswith(".atmos")]
    if code != 0 or not at:
        raise RuntimeError("Cavernize не раскрыл DD+ Atmos: мастер не записан" if joc else
                           "dtsx-decode не раскрыл DTS:X: мастер не записан" if dtsx else
                           "truehdd не разложил Atmos:\n" + o[-600:])
    prog(0.55, "поиск начала фрагмента в фильме")
    text, an, mn, ids, beds = parse_atmos(at[0])
    try:
        start = av_measure_start(tools, src, idx, a, os.path.join(mdir, os.path.basename(an)), R)
    except Cancelled:
        raise
    except Exception as ex:
        log(f"  ! начало куска не измерено ({ex}) — используется {fmt_time(a)}")
        start = a
    return at[0], start


def av_analyze(atmos, R=None, prog=lambda *a: None):
    base = os.path.dirname(os.path.abspath(atmos))
    text, an, mn, ids, beds = parse_atmos(atmos)
    audio = os.path.join(base, os.path.basename(an))
    meta = os.path.join(base, os.path.basename(mn))
    off, size, nch = caf_data(audio)
    SR = 48000
    total = size // (nch * 3)
    hop = int(AV_FR * SR)
    nf = total // hop
    if nf < 10:
        raise RuntimeError("фрагмент слишком короткий")
    bed = re.search(r"bedInstances:(.*?)(?:^\s*objects:|\Z)", text, re.M | re.S)
    bed_names = re.findall(r"channel:\s*(\w+)", bed.group(1)) if bed else []
    names, kinds = [], []
    for k in range(nch):
        if k < beds:
            names.append(bed_names[k] if k < len(bed_names) else f"К{k + 1}")
            kinds.append("bed")
        else:
            names.append(f"{k - beds + 1}")
            kinds.append("obj")
    mpos = parse_meta_pos(meta) if os.path.exists(meta) else {}
    tmid = (np.arange(nf) + 0.5) * hop
    P = np.full((nf, nch, 3), np.nan, np.float32)
    for k in range(nch):
        if kinds[k] == "bed":
            nm = names[k]
            if nm == "LFE":
                P[:, k] = (0.0, 1.0, -0.15)
            elif nm in BED_POS:
                P[:, k] = BED_POS[nm]
            continue
        oid = ids[k] if k < len(ids) else None
        if oid in mpos:
            sp, pp = mpos[oid]
            for j in range(3):
                P[:, k, j] = np.interp(tmid, sp, pp[:, j])
    cen = np.zeros((nf, nch), bool)
    for k in range(nch):
        if kinds[k] == "bed":
            cen[:, k] = names[k] == "C"
        else:
            p = P[:, k]
            cen[:, k] = (np.abs(p[:, 0]) < TOL) & (p[:, 1] > 1 - TOL) & (p[:, 2] < TOL)
    lev = np.full((nf, nch), -120.0, np.float32)
    NP = hop * 2
    win = np.hanning(NP)
    fr = np.fft.rfftfreq(NP, 1 / SR)
    band = np.nonzero((fr >= 200) & (fr <= 4000))[0]
    bs = slice(band[0], band[-1] + 1)
    nb = len(band)
    LS = np.zeros((nf, nch, nb), np.float16)
    LR = np.zeros((nf, nb), np.float32)
    FCH = 500
    prev = np.zeros((hop, nch))
    W, ST, ML = int(round(AV_WIN / AV_FR)), int(round(AV_STEP / AV_FR)), int(round(AV_MAXLAG / AV_FR))
    nwin = max(0, (nf - W - ML) // ST + 1)
    ph = np.full((nwin, nch), np.nan, np.float32)
    phc = np.zeros((nwin, nch), np.float32)
    PH = _av_ph_setup(names, kinds, NP, SR, fr, win, W, ST, P)
    with open(audio, "rb") as fh:
        for f0 in range(0, nf, FCH):
            if R is not None:
                R.check()
            f1 = min(nf, f0 + FCH)
            m = (f1 - f0) * hop
            fh.seek(off + f0 * hop * nch * 3)
            u = np.frombuffer(fh.read(m * nch * 3), dtype=np.uint8)
            u = u[: (len(u) // (nch * 3)) * nch * 3].reshape(-1, nch, 3).astype(np.int32)
            if len(u) < m:
                u = np.concatenate([u, np.zeros((m - len(u), nch, 3), np.int32)])
            v = (u[..., 0] << 16) | (u[..., 1] << 8) | u[..., 2]
            x = (v - ((v & 0x800000) << 1)).astype(np.float64) / 8388608.0
            xf = x.reshape(f1 - f0, hop, nch)
            lev[f0:f1] = 10 * np.log10(np.mean(xf * xf, axis=1) + 1e-12)
            xx = np.concatenate([prev, x])
            prev = x[-hop:]
            fr_ = np.stack([xx[i * hop:i * hop + NP] for i in range(f1 - f0)])
            Fc = np.fft.rfft(fr_ * win[None, :, None], axis=1)
            del fr_
            _av_ph_chunk(PH, Fc, f0, lev, ph, phc, nwin)
            S = np.abs(Fc[:, bs, :]) ** 2
            del Fc
            S = np.transpose(S, (0, 2, 1))
            w_ = cen[f0:f1].astype(np.float64)
            LR[f0:f1] = np.log10((S * w_[:, :, None]).sum(1) + 1e-10)
            LS[f0:f1] = np.log10(S + 1e-10).astype(np.float16)
            prog(0.6 + 0.3 * f1 / nf, f"разбор {fmt_time(f1 * AV_FR)}")
    sim = np.zeros((nwin, nch), np.float32)
    lagms = np.zeros((nwin, nch), np.float32)
    lr_e = 10 * np.log10(np.maximum(10 ** LR.astype(np.float64), 1e-12).sum(1) + 1e-12)
    for wi in range(nwin):
        if R is not None and wi % 200 == 0:
            R.check()
        s = wi * ST
        A = LR[s:s + W].astype(np.float64)
        if lr_e[s:s + W].max() < -60:
            continue
        A = A - A.mean(0)
        na = np.sqrt((A * A).sum())
        if na < 1e-6:
            continue
        best = np.zeros(nch); blag = np.zeros(nch)
        for L in range(ML + 1):
            B = LS[s + L:s + L + W].astype(np.float64)
            B = B - B.mean(0)
            nbn = np.sqrt((B * B).sum((0, 2)))
            c_ = (A[:, None, :] * B).sum((0, 2)) / (na * nbn + 1e-9)
            upd = c_ > best
            best[upd] = c_[upd]; blag[upd] = L * AV_FR * 1000
        loud = lev[s:s + W].max(0) > -60
        sim[wi] = np.where(loud, np.clip(best, 0, 1), 0)
        lagms[wi] = blag
        if wi % 50 == 0:
            prog(0.9 + 0.1 * wi / max(1, nwin), "похожесть на звук центра")
    del LS
    return {"names": names, "kinds": kinds, "nch": nch, "beds": beds, "nf": nf, "lev": lev, "pos": P,
            "cen": cen, "sim": sim, "lag": lagms, "ph": ph, "phc": phc, "dur": nf * AV_FR}


def _av_ph_setup(names, kinds, NP, SR, fr, win, W, ST, P):
    pb = np.nonzero((fr >= AV_PH_BAND[0]) & (fr <= AV_PH_BAND[1]))[0]
    bed = lambda n_: next((k for k in range(len(names)) if kinds[k] == "bed" and names[k] == n_), None)
    iL, iR, iC = bed("L"), bed("R"), bed("C")
    front = [k for k in (iL, iR) if k is not None]
    nf, nch = P.shape[0], len(names)
    obj = np.array([kd == "obj" for kd in kinds])
    with np.errstate(invalid="ignore"):
        x_, y_, z_ = P[:, :, 0], P[:, :, 1], P[:, :, 2]
        fl_ = (y_ >= AV_PH_OBJ_Y) & (z_ <= AV_PH_OBJ_Z) & obj[None, :]
        oF = fl_ & (np.abs(x_) >= AV_PH_OBJ_XF)
        oC = fl_ & (np.abs(x_) < AV_PH_OBJ_XC)
    mF = np.zeros((nf, nch), bool)
    mC = np.zeros((nf, nch), bool)
    if front:
        mF[:, front] = True
    elif oF.any():
        mF = oF
    if iC is not None:
        mC[:, iC] = True
    elif oC.any():
        mC = oC
    ww = np.correlate(win, win, "full")[NP - 1:] / float((win * win).sum())
    M = 1024
    df = float(fr[1] - fr[0])
    return {"pb": slice(pb[0], pb[-1] + 1), "f": fr[pb], "k": pb, "front": front, "iC": iC, "mF": mF, "mC": mC,
            "hasF": bool(mF.any()), "hasC": bool(mC.any()),
            "lfe": [k for k in range(len(names)) if kinds[k] == "bed" and names[k] == "LFE"],
            "ww": ww, "M": M, "df": df, "SR": SR, "W": W, "ST": ST, "BL": [], "b0": 0}


def _av_ph_chunk(PH, Fc, f0, lev, ph, phc, nwin):
    ST, W = PH["ST"], PH["W"]
    X = Fc[:, PH["pb"], :].astype(np.complex64)
    n, nbp, nch = X.shape
    if PH["front"]:
        RF = X[:, :, PH["front"]].sum(2)
    elif PH["hasF"]:
        RF = np.einsum("nfk,nk->nf", X, PH["mF"][f0:f0 + n].astype(X.real.dtype))
    else:
        RF = np.zeros((n, nbp), X.dtype)
    if PH["iC"] is not None:
        RC = X[:, :, PH["iC"]]
    elif PH["hasC"]:
        RC = np.einsum("nfk,nk->nf", X, PH["mC"][f0:f0 + n].astype(X.real.dtype))
    else:
        RC = np.zeros((n, nbp), X.dtype)
    nb_ = -(-n // ST)
    pad = nb_ * ST - n

    def blk(a):
        if pad:
            a = np.concatenate([a, np.zeros((pad,) + a.shape[1:], a.dtype)])
        return a.reshape((nb_, ST) + a.shape[1:])
    X, RF, RC = blk(X), blk(RF), blk(RC)
    GF = np.einsum("bsfk,bsf->bfk", X, np.conj(RF))
    GC = np.einsum("bsfk,bsf->bfk", X, np.conj(RC)) if PH["hasC"] else np.zeros_like(GF)
    PX = (X.real ** 2 + X.imag ** 2).sum(1)
    PF = (RF.real ** 2 + RF.imag ** 2).sum(1)
    PC = (RC.real ** 2 + RC.imag ** 2).sum(1)
    del X
    BL = PH["BL"]
    if BL:
        GF = np.concatenate([BL[0], GF]); GC = np.concatenate([BL[1], GC]); PX = np.concatenate([BL[2], PX])
        PF = np.concatenate([BL[3], PF]); PC = np.concatenate([BL[4], PC])
    b0 = PH["b0"]
    nbw = W // ST
    w_lo, w_hi = b0, min(nwin, b0 + len(GF) - nbw + 1)
    if w_hi > w_lo:
        cs = lambda a: np.concatenate([np.zeros((1,) + a.shape[1:], a.dtype), np.cumsum(a, 0, dtype=a.dtype)])
        j = np.arange(w_lo, w_hi) - b0
        cG = [cs(a) for a in (GF, GC, PX, PF, PC)]
        for q0 in range(0, len(j), 20):
            jj = j[q0:q0 + 20]
            bb = jj[:, None] + np.arange(nbw)[None, :]
            _av_ph_windows(PH, *[c[jj + nbw] - c[jj] for c in cG], jj + b0, lev, ph, phc,
                           PX.sum(1)[bb], PF.sum(1)[bb], PC.sum(1)[bb])
    keep = nbw - 1
    cut = max(0, len(GF) - keep)
    PH["BL"] = [a[cut:] for a in (GF, GC, PX, PF, PC)]
    PH["b0"] = b0 + cut


def _av_ph_windows(PH, GF, GC, PX, PF, PC, wis, lev, ph, phc, EX, EF, EC):
    ST, W, M, df = PH["ST"], PH["W"], PH["M"], PH["df"]
    nw, nbp, nch = GF.shape
    s0 = wis * ST
    loud = np.stack([lev[s:s + W].max(0) > -60 for s in s0])
    inF = np.stack([PH["mF"][s:s + W].mean(0) > 0.5 for s in s0])
    inC = np.stack([PH["mC"][s:s + W].mean(0) > 0.5 for s in s0])
    fr_ok = (loud & inF).any(1)
    c_ok = (loud & inC).any(1)
    useF = fr_ok & (PF.sum(1) > 1e-9)
    useC = ~useF & c_ok & (PC.sum(1) > 1e-9)
    G = np.where(useF[:, None, None], GF, GC)
    Pr = np.where(useF[:, None], PF, PC)
    ok = (useF | useC)[:, None] & loud
    rmask = Pr > 1e-4 * Pr.max(1, keepdims=True)
    wf = np.sqrt(PX * Pr[:, :, None])
    g = np.where(rmask[:, :, None], G / (wf + 1e-20), 0)
    A = np.zeros((nw, nch, M), np.complex64)
    A[:, :, PH["k"] % M] = np.transpose(g, (0, 2, 1))
    C = np.abs(np.fft.ifft(A, axis=2))
    del A
    mm = np.arange(M)
    mi = np.argmax(C * (1.0 - 0.1 * np.minimum(mm, M - mm) / (M / 2))[None, None, :], axis=2)
    cm, c0, cp = (np.take_along_axis(C, ((mi + d) % M)[..., None], 2)[..., 0] for d in (-1, 0, 1))
    dd = cm - 2 * c0 + cp
    fr_ = np.where(np.abs(dd) > 1e-12, 0.5 * (cm - cp) / np.where(dd == 0, 1, dd), 0.0)
    m_ = mi + np.clip(fr_, -0.5, 0.5)
    m_ = np.where(m_ >= M / 2, m_ - M, m_)
    tau = m_ / (M * df)
    E = np.einsum("wfk,wkf->wk", G, np.exp(2j * np.pi * PH["f"][None, None, :] * tau[:, :, None]).astype(np.complex64))
    nrm = wf.sum(1, dtype=np.float64) + 1e-20
    lagn = np.clip(np.round(np.abs(tau) * PH["SR"]).astype(int), 0, len(PH["ww"]) - 1)
    rw = np.maximum(PH["ww"][lagn], 0.25)
    conf = np.clip(np.abs(E) / nrm / rw, 0.0, 1.0)
    nf_ = nrm ** 2 / ((wf * wf).sum(1, dtype=np.float64) + 1e-30)
    one_f = nf_ < 2.0
    eb = np.sqrt(EX.astype(np.float64) * np.where(useF[:, None], EF, EC).astype(np.float64)[:, :, None])
    nt_ = ST * eb.sum(1) ** 2 / ((eb * eb).sum(1) + 1e-30)
    b2 = np.clip(AV_PH_BIAS / (nf_ * nt_ + 1e-9), 0.0, 1.0)
    conf = np.sqrt(np.maximum(0.0, conf * conf - b2))
    ang = np.degrees(np.angle(E))
    conf = np.where(ok & ~one_f, conf, 0.0)
    ang = np.where(ok & (conf >= AV_PH_MINC), ang, np.nan)
    sF = useF[:, None] & inF & loud
    ang = np.where(sF, 0.0, ang)
    conf = np.where(sF, 1.0, conf)
    sC = useC[:, None] & inC
    ang = np.where(sC, 0.0, ang)
    conf = np.where(sC, 1.0, conf)
    for k in PH["lfe"]:
        ang[:, k] = np.nan
        conf[:, k] = 0.0
    ph[wis] = ang
    phc[wis] = conf


AV_BG = (12, 12, 18)


def _hx(c):
    return "#%02x%02x%02x" % tuple(int(max(0, min(255, v))) for v in c)


def _mix(a, b, t):
    t = float(min(1.0, max(0.0, t)))
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def _lev_t(db):
    return float(np.clip((db - AV_FLOOR) / (-AV_FLOOR - 6), 0.0, 1.0))


AV_HEIGHT = [(0.0, (25, 211, 240)), (0.5, (157, 123, 255)), (1.0, (255, 95, 168))]


def av_rgb_height(z):
    z = 0.0 if z != z else float(np.clip(z, 0, 1))
    for (z0, c0), (z1, c1) in zip(AV_HEIGHT, AV_HEIGHT[1:]):
        if z <= z1:
            return _mix(c0, c1, (z - z0) / (z1 - z0))
    return AV_HEIGHT[-1][1]


def av_rgb_sim(s):
    s = float(np.clip((s - 0.2) / 0.6, 0, 1))
    return _mix((90, 100, 130), (255, 214, 0), s * 2) if s < 0.5 else _mix((255, 214, 0), (255, 40, 80), (s - 0.5) * 2)


def av_rgb_ai(echo_rel, own_rel):
    if max(echo_rel, own_rel) < -30:
        return (70, 78, 105)
    if echo_rel >= own_rel:
        return _mix((120, 60, 90), (255, 40, 130), (echo_rel + 30) / 30)
    return _mix((50, 90, 120), (40, 200, 255), (own_rel + 30) / 30)


AV_PH_CONF = 0.5
AV_PH_IN, AV_PH_OUT = 30.0, 150.0
AV_PH_RGB = {"in": (60, 220, 110), "rot": (255, 214, 0), "inv": (255, 60, 70), "na": (110, 116, 140)}


def av_ph_at(d, wi, k):
    ph, pc = d.get("ph"), d.get("phc")
    if ph is None or pc is None or wi is None or not len(ph):
        return float("nan"), 0.0
    wi = int(min(max(0, wi), len(ph) - 1))
    try:
        return float(ph[wi, k]), float(pc[wi, k])
    except Exception:
        return float("nan"), 0.0


def av_ph_class(deg, conf):
    if deg != deg or conf != conf or conf < AV_PH_CONF:
        return "na"
    a = abs((float(deg) + 180.0) % 360.0 - 180.0)
    return "in" if a <= AV_PH_IN else "inv" if a >= AV_PH_OUT else "rot"


def av_ph_text(deg, conf):
    if av_ph_class(deg, conf) == "na":
        return "фаза к фронту: не определить"
    v = int(round((float(deg) + 180.0) % 360.0 - 180.0))
    return f"фаза к фронту: {v:+d}°".replace("-", "\u2212")


def av_shade(rgb, db, floor=0.22):
    return _mix(AV_BG, rgb, floor + (1 - floor) * _lev_t(db) ** 0.8)


def av_read_caf(fh, off, nch, f0, n):
    fh.seek(off + f0 * nch * 3)
    u = np.frombuffer(fh.read(n * nch * 3), dtype=np.uint8)
    u = u[: (len(u) // (nch * 3)) * nch * 3].reshape(-1, nch, 3).astype(np.int32)
    v = (u[..., 0] << 16) | (u[..., 1] << 8) | u[..., 2]
    return (v - ((v & 0x800000) << 1)).astype(np.float64) / 8388608.0


def av_read_caf32(fh, off, nch, f0, n):
    fh.seek(off + f0 * nch * 3)
    u = np.frombuffer(fh.read(n * nch * 3), dtype=np.uint8)
    m = len(u) // (nch * 3)
    w = np.zeros((m, nch, 4), np.uint8)
    w[..., :3] = u[: m * nch * 3].reshape(m, nch, 3)
    out = (w.view(">i4")[..., 0] >> 8).astype(np.float32)
    out *= np.float32(1.0 / 8388608.0)
    return out


def av_write_caf(fh, off, nch, f0, x):
    q_ = np.clip(np.round(x * 8388608.0), -8388608, 8388607).astype(">i4")
    fh.seek(off + f0 * nch * 3)
    fh.write(q_.view(np.uint8).reshape(len(x), nch, 4)[:, :, 1:].tobytes())


def av_cache_fresh(w, atmos):
    try:
        if not os.path.isfile(w):
            return False
        text, an, mn, ids, beds = parse_atmos(atmos)
        d_ = os.path.dirname(os.path.abspath(atmos))
        t_ = os.path.getmtime(atmos)
        for f_ in (an, mn):
            p_ = os.path.join(d_, os.path.basename(f_)) if f_ else None
            if p_ and os.path.isfile(p_):
                t_ = max(t_, os.path.getmtime(p_))
        return os.path.getmtime(w) >= t_
    except Exception:
        return os.path.isfile(w)


def av_obj_wav(atmos, k, out):
    import struct
    text, an, mn, ids, beds = parse_atmos(atmos)
    audio = os.path.join(os.path.dirname(os.path.abspath(atmos)), os.path.basename(an))
    off, size, nch = caf_data(audio)
    total = size // (nch * 3)
    tmp = out + ".tmp"
    with open(audio, "rb") as fh, open(tmp, "wb") as fo:
        n_b = total * 4
        fo.write(b"RIFF" + struct.pack("<I", 36 + n_b) + b"WAVEfmt " +
                 struct.pack("<IHHIIHH", 16, 3, 1, 48000, 48000 * 4, 4, 32) + b"data" + struct.pack("<I", n_b))
        CH = 48000 * 10
        for f0 in range(0, total, CH):
            x = av_read_caf(fh, off, nch, f0, min(CH, total - f0))[:, k]
            fo.write(x.astype("<f4").tobytes())
    os.replace(tmp, out)
    return out


AV_HRTF_URL = "https://sound.media.mit.edu/resources/KEMAR/diffuse.zip"
AV_HRTF_URL2 = "http://sound.media.mit.edu/resources/KEMAR/diffuse.zip"
AV_HRTF_SHA256 = "a48e73137390626ef1e45d1de6a4d98530c6aa570e71b40f7c4442241ed5fa22"
AV_HRTF_SIZE = 226611
AV_HRTF_DIR = os.path.join(TOOLS, "hrtf")
AV_HRTF_ZIP = os.path.join(AV_HRTF_DIR, "diffuse.zip")
AV_HRTF_NPZ = os.path.join(AV_HRTF_DIR, "hrtf.npz")
AV_HP_DIR = {"L": (-30, 0), "R": (30, 0), "C": (0, 0), "Lw": (-60, 0), "Rw": (60, 0),
             "Ls": (-110, 0), "Rs": (110, 0), "Lss": (-90, 0), "Rss": (90, 0), "Lrs": (-150, 0), "Rrs": (150, 0),
             "Ltf": (-45, 45), "Rtf": (45, 45), "Ltm": (-90, 60), "Rtm": (90, 60), "Lts": (-90, 60), "Rts": (90, 60),
             "Ltr": (-135, 45), "Rtr": (135, 45)}
_AV_HRTF = {}


def av_hrtf_ready():
    return os.path.isfile(AV_HRTF_NPZ) or os.path.isfile(AV_HRTF_ZIP)


def _av_hrtf_parse(zpath):
    import zipfile, wave, io, re
    pat = re.compile(r"(?:^|/)([LRH])(-?\d+)e(\d{1,3})a\.(wav|dat)$", re.I)
    L_, R_, H_ = {}, {}, {}
    sr = 44100
    with zipfile.ZipFile(zpath) as z:
        for nm in z.namelist():
            m = pat.search(nm)
            if not m:
                continue
            ear, el, az, ext = m.group(1).upper(), int(m.group(2)), int(m.group(3)) % 360, m.group(4).lower()
            raw = z.read(nm)
            if ext == "wav":
                with wave.open(io.BytesIO(raw)) as w:
                    nc, sw, sr = w.getnchannels(), w.getsampwidth(), w.getframerate()
                    if sw != 2:
                        continue
                    x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float64) / 32768.0
            else:
                x = np.frombuffer(raw, ">i2").astype(np.float64) / 32768.0
                nc = 2 if ear == "H" else 1
            x = x[:len(x) // nc * nc].reshape(-1, nc)
            if ear == "H":
                if nc == 2:
                    H_[(el, az)] = (x[:, 0], x[:, 1])
            elif ear == "L":
                L_[(el, az)] = x[:, 0]
            else:
                R_[(el, az)] = x[:, 0]
    D = {}
    if L_:
        for (el, az), l in L_.items():
            r = L_.get((el, (360 - az) % 360))
            if r is None:
                r = R_.get((el, az))
            if r is not None:
                D[(el, az)] = (l, r)
    elif H_:
        for (el, az), (l, r) in H_.items():
            D[(el, az)] = (l, r)
        for (el, az), (l, r) in H_.items():
            D.setdefault((el, (360 - az) % 360), (r, l))
    elif R_:
        for (el, az), r in R_.items():
            l = R_.get((el, (360 - az) % 360))
            if l is not None:
                D[(el, az)] = (l, r)
    if not D:
        raise RuntimeError("в архиве HRTF нет откликов (ожидались файлы вида L0e000a.wav / H0e000a.dat)")
    n1 = max(max(len(l), len(r)) for l, r in D.values())
    n2 = int(round(n1 * 48000 / sr))

    def rs(v):
        v = np.pad(v, (0, n1 - len(v)))
        if sr == 48000:
            return v
        X = np.fft.rfft(v)
        Y = np.zeros(n2 // 2 + 1, complex)
        m_ = min(len(X), len(Y))
        Y[:m_] = X[:m_]
        return np.fft.irfft(Y, n2) * (n2 / n1)
    keys = sorted(D)
    el = np.array([k[0] for k in keys], np.float64)
    az = np.array([k[1] for k in keys], np.float64)
    hl = np.array([rs(D[k][0]) for k in keys])
    hr = np.array([rs(D[k][1]) for k in keys])
    i0 = int(np.argmin(np.abs(el) + np.minimum(az, 360 - az)))
    g = 1.0 / np.sqrt(np.sum(hl[i0] ** 2) + np.sum(hr[i0] ** 2) + 1e-20)
    return el, az, (hl * g).astype(np.float32), (hr * g).astype(np.float32)


def av_hrtf_load():
    if "d" in _AV_HRTF:
        return _AV_HRTF["d"]
    if os.path.isfile(AV_HRTF_NPZ):
        z = np.load(AV_HRTF_NPZ)
        d = (z["el"], z["az"], z["hl"], z["hr"])
    elif os.path.isfile(AV_HRTF_ZIP):
        d = _av_hrtf_parse(AV_HRTF_ZIP)
        np.savez(AV_HRTF_NPZ, el=d[0], az=d[1], hl=d[2], hr=d[3])
    else:
        raise RuntimeError("нет HRTF для наушников — «Инструменты» → «HRTF для наушников» → «Скачать»")
    _AV_HRTF["d"] = d
    return d


def _av_sha256(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _av_hrtf_note(log, msg):
    try:
        log(msg)
    except Exception:
        pass
    try:
        act_log("HRTF", msg)
    except Exception:
        pass


def av_hrtf_download(progress, log):
    os.makedirs(AV_HRTF_DIR, exist_ok=True)
    import http.client as _hc
    tmp = AV_HRTF_ZIP + ".dl"
    src, err = None, None
    for u in (AV_HRTF_URL, AV_HRTF_URL2):
        try:
            http_download(u, tmp, progress, log, "HRTF MIT KEMAR для наушников")
            src = u
            break
        except (OSError, RuntimeError, ValueError, _hc.HTTPException) as ex:
            err = ex
            for x in (tmp + ".part", tmp):
                try:
                    os.remove(x)
                except OSError:
                    pass
            _av_hrtf_note(log, f"HRTF: не скачался с {u} — {_net_reason(ex)}")
    if src is None:
        raise RuntimeError(f"HRTF не скачался: {_net_reason(err)}")
    sha, size = _av_sha256(tmp), os.path.getsize(tmp)
    if sha != AV_HRTF_SHA256:
        try:
            os.remove(tmp)
        except OSError:
            pass
        _av_hrtf_note(log, f"HRTF с {src}: проверка sha256 — НЕ совпало ({size} байт, sha256 {sha}; ожидался "
                           f"{AV_HRTF_SIZE} байт, {AV_HRTF_SHA256}) — файл удалён")
        raise RuntimeError(f"файл HRTF не тот — скачан не с того сайта или подменён ({size} байт вместо "
                           f"{AV_HRTF_SIZE}, sha256 не совпал); файл удалён")
    _av_hrtf_note(log, f"HRTF скачан с {src} ({size} байт); проверка sha256: совпало")
    d = _av_hrtf_parse(tmp)
    os.replace(tmp, AV_HRTF_ZIP)
    np.savez(AV_HRTF_NPZ, el=d[0], az=d[1], hl=d[2], hr=d[3])
    _AV_HRTF.pop("d", None)
    log(f"HRTF готов: {len(d[0])} направлений")
    return AV_HRTF_NPZ


def av_hrtf_pick(zpath):
    d = _av_hrtf_parse(zpath)
    try:
        sha = _av_sha256(zpath)
        act_log("HRTF", f"свой архив {os.path.basename(zpath)}: проверка sha256 — " +
                ("совпало (diffuse.zip MIT)" if sha == AV_HRTF_SHA256 else f"не совпало с diffuse.zip MIT ({sha}) — "
                 "принят как есть (другой набор MIT KEMAR или другая копия)"))
    except Exception:
        pass
    os.makedirs(AV_HRTF_DIR, exist_ok=True)
    import shutil
    shutil.copyfile(zpath, AV_HRTF_ZIP)
    np.savez(AV_HRTF_NPZ, el=d[0], az=d[1], hl=d[2], hr=d[3])
    _AV_HRTF.pop("d", None)
    return AV_HRTF_NPZ


def av_hrtf_for(n_, H):
    el, az, hl, hr = H
    if n_ in AV_HP_DIR:
        a_, e_ = AV_HP_DIR[n_]
    else:
        x_, y_, z_ = R3_SPK.get(n_, (0, 1, 0))
        a_, e_ = math.degrees(math.atan2(x_, y_)), (45.0 if z_ > 0 else 0.0)
    ra, re_ = np.radians(az), np.radians(el)
    v = np.stack([np.cos(re_) * np.sin(ra), np.cos(re_) * np.cos(ra), np.sin(re_)], 1)
    t = np.array([math.cos(math.radians(e_)) * math.sin(math.radians(a_)),
                  math.cos(math.radians(e_)) * math.cos(math.radians(a_)), math.sin(math.radians(e_))])
    i = int(np.argmax(v @ t))
    return hl[i].astype(np.float64), hr[i].astype(np.float64)



def av_spk_wav(atmos, d, layout, sel, out, R=None, prog=lambda *a: None, hrtf=None):
    import struct
    text, an, mn, ids, beds = parse_atmos(atmos)
    audio = os.path.join(os.path.dirname(os.path.abspath(atmos)), os.path.basename(an))
    off, size, nch = caf_data(audio)
    total = size // (nch * 3)
    SR = 48000
    hop = int(round(AV_FR * SR))
    sel = [n_ for n_ in layout if n_ in sel]
    if not sel:
        raise RuntimeError("не выбрано ни одной колонки")
    mono = len(sel) == 1 and hrtf is None
    nout = 1 if mono else 2
    if hrtf is not None:
        hp_spk = [n_ for n_ in sel if n_ != "LFE"]
        hp_h = [av_hrtf_for(n_, hrtf) for n_ in hp_spk]
        hp_T = max(len(h_[0]) for h_ in hp_h) if hp_h else 1
        hp_tail = np.zeros((hp_T - 1, 2))
        hp_fft = {}

    def pan(n_):
        if hrtf is not None:
            v_ = np.zeros(nout + len(hp_spk))
            if n_ == "LFE":
                v_[:2] = math.sqrt(0.5)
            else:
                v_[2 + hp_spk.index(n_)] = 1.0
            return v_
        if mono:
            return np.array([1.0])
        x_ = 0.0 if n_ == "LFE" else float(R3_SPK[n_][0])
        th = (x_ + 1.0) * math.pi / 4
        return np.array([math.cos(th), math.sin(th)])
    full = [n_ for n_ in layout if n_ != "LFE"]
    SP = np.array([R3_SPK[n_] for n_ in full], np.float64).reshape(-1, 3)
    nf = int(d["nf"])
    names, kinds, P = d["names"], d["kinds"], d["pos"]
    G = []
    for k in range(nch):
        if k >= len(names):
            G.append(None)
            continue
        nm, bed = names[k], kinds[k] == "bed"
        g = np.zeros((nf, nout + (len(hp_spk) if hrtf is not None else 0)))
        if bed and nm == "LFE":
            if "LFE" in sel:
                g[:] = pan("LFE")
            G.append(g if g.any() else None)
            continue
        tgt = nm if nm in layout else (R3_SAME.get(nm) if R3_SAME.get(nm) in layout else None)
        if bed and tgt:
            if tgt in sel:
                g[:] = pan(tgt)
            G.append(g if g.any() else None)
            continue
        if not full:
            G.append(None)
            continue
        p = np.asarray(P[:nf, k], np.float64)
        ok = np.isfinite(p).all(1)
        p = np.where(ok[:, None], p, 0.0)
        d2 = ((SP[None, :, :] - p[:, None, :]) ** 2 * (1.0, 1.0, 1.6)).sum(2)
        w = 1.0 / (d2 + 0.03) ** 2
        a = np.sqrt(w / w.sum(1, keepdims=True))
        a[~ok] = 0.0
        for j, n_ in enumerate(full):
            if n_ in sel:
                g += a[:, j:j + 1] * pan(n_)[None, :]
        G.append(g if g.any() else None)
    centers = (np.arange(nf) + 0.5) * hop
    tmp = f"{out}.{threading.get_ident()}.tmp"
    with open(audio, "rb") as fh, open(tmp, "wb") as fo:
        n_b = total * 4 * nout
        fo.write(b"RIFF" + struct.pack("<I", 36 + n_b) + b"WAVEfmt " +
                 struct.pack("<IHHIIHH", 16, 3, nout, SR, SR * 4 * nout, 4 * nout, 32) + b"data" +
                 struct.pack("<I", n_b))
        CH = SR * 5
        for f0 in range(0, total, CH):
            if R is not None:
                R.check()
            n = min(CH, total - f0)
            x = av_read_caf(fh, off, nch, f0, n)
            idx = np.arange(f0, f0 + n, dtype=np.float64)
            y = np.zeros((n, nout + (len(hp_spk) if hrtf is not None else 0)))
            for k, g in enumerate(G):
                if g is None:
                    continue
                xs = x[:, k]
                if not xs.any():
                    continue
                for c in range(g.shape[1]):
                    gc = g[:, c]
                    if gc.min() == gc.max():
                        if gc[0]:
                            y[:, c] += xs * gc[0]
                    else:
                        y[:, c] += xs * np.interp(idx, centers, gc)
            if hrtf is not None:
                yb = np.zeros((n + hp_T - 1, 2))
                yb[:n] += y[:, :2]
                nfft = 1 << int(math.ceil(math.log2(n + hp_T - 1)))
                if nfft not in hp_fft:
                    hp_fft.clear()
                    hp_fft[nfft] = [(np.fft.rfft(hl_, nfft), np.fft.rfft(hr_, nfft)) for hl_, hr_ in hp_h]
                for j, (fl_, fr_) in enumerate(hp_fft[nfft]):
                    s_ = y[:, 2 + j]
                    if not s_.any():
                        continue
                    S_ = np.fft.rfft(s_, nfft)
                    yb[:, 0] += np.fft.irfft(S_ * fl_, nfft)[:n + hp_T - 1]
                    yb[:, 1] += np.fft.irfft(S_ * fr_, nfft)[:n + hp_T - 1]
                yb[:hp_T - 1] += hp_tail
                hp_tail = yb[n:].copy()
                y = yb[:n]
            fo.write(y.astype("<f4").tobytes())
            prog((f0 + n) / max(1, total))
    os.replace(tmp, out)
    return out


class AvFilm:

    def __init__(self, ffmpeg, src, vst, log=None):
        self.ffmpeg, self.src, self.log = ffmpeg, src, (log or (lambda m: None))
        self.idx = int(vst.get("index", 0))
        fr = str(vst.get("avg_frame_rate") or vst.get("r_frame_rate") or "24/1")
        try:
            n_, d_ = (fr.split("/") + ["1"])[:2]
            fps = float(n_) / float(d_)
        except Exception:
            fps = 24.0
        if not 1.0 < fps < 1000.0:
            fps, fr = 24.0, "24"
        self.rate, self.fps = (fr, fps) if fps <= 30.5 else ("30", 30.0)
        self.hdr = str(vst.get("color_transfer", "")) in ("smpte2084", "arib-std-b67")
        self.want, self.active, self.cur = 0.0, False, None
        self.proc, self.err, self.t0, self.k, self.got, self.eof = None, None, 0.0, 0, 0, False
        self.stop, self.dead, self.hw, self.tm = False, False, True, self.hdr
        self.skip = ""
        self.lag = []
        self.seek_at, self.pw = 0.0, None
        self.said = False
        threading.Thread(target=self._run, daemon=True, name="кадры экрана").start()

    def _vf(self):
        TW, TH = R3_TEX
        f = f"scale={TW}:{TH}:force_original_aspect_ratio=decrease"
        if self.tm:
            f += (",zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable:desat=0,"
                  "zscale=t=bt709:m=bt709:r=tv,format=yuv420p")
        return f + f",pad={TW}:{TH}:(ow-iw)/2:(oh-ih)/2:black,format=rgb24"

    def _kill(self):
        p_ = self.proc
        self.proc = None
        if p_:
            try:
                p_.kill()
                p_.wait(timeout=2)
            except Exception:
                pass
        try:
            if self.err:
                self.err.close()
        except Exception:
            pass
        self.err = None

    def _spawn(self, t):
        self._kill()
        t = max(0.0, t)
        a = [self.ffmpeg, "-hide_banner", "-nostats", "-v", "error", "-nostdin"]
        if self.hw:
            a += ["-hwaccel", "auto"]
        if self.skip:
            a += ["-skip_frame", self.skip]
        a += ["-ss", f"{t:.3f}", "-i", self.src, "-map", f"0:{self.idx}", "-an", "-sn", "-dn",
              "-vf", self._vf(), "-r", self.rate, "-f", "rawvideo", "-"]
        self.err = tempfile.TemporaryFile()
        a[a.index("-v") + 1] = "info" if not self.said else "error"
        self.proc = subprocess.Popen(a, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=self.err,
                                     creationflags=NOWIN, bufsize=0)
        try:
            import fcntl
            for sz_ in (4 << 20, 1 << 20):
                try:
                    fcntl.fcntl(self.proc.stdout.fileno(), 1031, sz_)
                    break
                except OSError:
                    pass
        except Exception:
            pass
        self.t0, self.k, self.got, self.eof = t, 0, 0, False

    def _read(self, n):
        buf = bytearray(n)
        mv = memoryview(buf)
        fo = self.proc.stdout if self.proc else None
        got = 0
        while fo is not None and got < n:
            k = fo.readinto(mv[got:])
            if not k:
                return None
            got += k
        return buf

    def _ended(self):
        rc = None
        try:
            rc = self.proc.wait(timeout=3)
        except Exception:
            pass
        if self.got > 0 or rc == 0:
            self.eof = True
            return
        msg = ""
        try:
            self.err.seek(0)
            msg = self.err.read().decode("utf-8", "replace").strip()[-600:]
        except Exception:
            pass
        what = "видеокарта" if self.hw else ("перевод HDR в SDR" if self.tm else "")
        self.log(f"кадры экрана: ffmpeg не дал кадров{' (' + what + ')' if what else ''}: {msg or 'без сообщения'}")
        if self.hw:
            self.hw = False
        elif self.tm:
            self.tm = False
        else:
            self.dead = True
            self._kill()
            return
        self.proc = None

    def _run(self):
        TW, TH = R3_TEX
        fsz = TW * TH * 3
        while not self.stop and not self.dead:
            try:
                if not self.active:
                    time.sleep(0.03)
                    continue
                want = self.want
                pts = self.t0 + self.k / self.fps
                now = time.time()
                if self.pw is not None and abs((want - self.pw[0]) - (now - self.pw[1])) > 0.5:
                    self.seek_at = now
                self.pw = (want, now)
                seek_ = now - self.seek_at < 3.0
                behind = (self.proc is not None and self.got > 0 and not seek_ and want > pts + 4.0)
                jump = self.proc is not None and seek_ and want > pts + 1.5
                if self.proc is None or want < pts - 0.4 - 1.0 / self.fps or want > pts + 8.0 or behind or jump:
                    if behind:
                        self.lag = [x for x in self.lag if now - x < 30.0] + [now]
                        if len(self.lag) >= 2 and self.skip != "nokey":
                            self.skip = "bidir" if not self.skip else "nokey"
                            self.lag = []
                            self.log("кадры экрана не успевают за фильмом — декодер пропускает " +
                                     ("промежуточные кадры (B)" if self.skip == "bidir" else "всё, кроме опорных кадров"))
                    self._spawn(want)
                    continue
                if self.eof or (pts > want + 0.5 / self.fps and self.got > 0):
                    time.sleep(0.01)
                    continue
                buf = self._read(fsz)
                if buf is None:
                    if not self.stop:
                        self._ended()
                    continue
                self.k += 1
                self.got += 1
                self.n_read = getattr(self, "n_read", 0) + 1
                if not self.said:
                    self.said = True
                    try:
                        self.err.seek(0)
                        lines = [l_.strip() for l_ in self.err.read().decode("utf-8", "replace").splitlines()
                                 if re.search(r"hwaccel|vaapi|vdpau|cuda|d3d11|dxva|vulkan|Stream #0:\d+.*Video", l_)]
                        self.log("кадры экрана: " + (" | ".join(lines[:4])[:400] or "декодер программный"))
                    except Exception:
                        pass
                self.cur = (round(pts, 3), np.frombuffer(buf, np.uint8).reshape(TH, TW, 3))
            except Exception as ex:
                self.log(f"кадры экрана: {ex}")
                self.dead = True
        self._kill()

    def close(self):
        self.stop = True
        self._kill()


def av_join71(ffmpeg, folder, out, R):
    fs = sorted(f for f in os.listdir(folder) if f.lower().endswith(".wav"))
    if len(fs) != 8:
        raise RuntimeError(f"сведение 7.1: файлов {len(fs)} вместо 8")
    cmd = [ffmpeg, "-v", "error", "-y"]
    for f in fs:
        cmd += ["-i", os.path.join(folder, f)]
    cmd += ["-filter_complex", "".join(f"[{i}]" for i in range(8)) +
            "join=inputs=8:channel_layout=7.1:map=0.0-FL|1.0-FR|2.0-FC|3.0-LFE|4.0-SL|5.0-SR|6.0-BL|7.0-BR",
            "-c:a", "flac", "-sample_fmt", "s32", out]
    code, o = R.run(cmd, quiet=True)
    shutil.rmtree(folder, ignore_errors=True)
    if code != 0:
        raise RuntimeError("ffmpeg (7.1):\n" + o[-500:])


AV_ENP, AV_EH, AV_ED = 16384, 4096, 7
AV_EBLOCK, AV_EPAD = 20.0, 2.0
AV_AI_MAX = 120.0


def _av_ref(sc_, key, cache, NP, H, D, fs_, lam, greg=0.02):
    from numpy.lib.stride_tricks import sliding_window_view as swv
    if cache is not None and key in cache:
        return cache[key]
    Cb = _stft(sc_, NP, H)[:, fs_]
    T, F = Cb.shape
    Cp = np.concatenate([np.zeros((D - 1, F), Cb.dtype), Cb, np.zeros((1, F), Cb.dtype)])
    X = swv(Cp, D, axis=0)[1:T + 1][:, :, ::-1]
    Xc = swv(Cp.conj(), D, axis=0)[1:T + 1][:, :, ::-1]
    R_ = np.einsum("tfd,tfe->fde", Xc, X)
    tr = np.real(np.einsum("fdd->f", R_)) / D
    R_ = R_ + (lam * tr + greg * float(np.mean(tr)) + 1e-20)[:, None, None] * np.eye(D)[None]
    Ri = np.linalg.inv(R_)
    zero = tr < 1e-3 * float(tr.max() or 1.0)
    out = (X, Ri, zero, Xc)
    if cache is not None:
        cache[key] = out
    return out


def av_echo_split(sc, sk, lam=1e-3, mask=0.0, block=None, floor=0.25, cache=None, need=None, fhi=12000.0,
                  greg=0.02):
    n = len(sk)
    out = np.zeros(n)
    NP, H, D = AV_ENP, AV_EH, AV_ED
    fr = np.fft.rfftfreq(NP, 1 / 48000)
    fb = np.nonzero((fr >= 80) & (fr <= fhi))[0]
    fs_ = slice(fb[0], fb[-1] + 1)
    B, P = int((block or AV_EBLOCK) * 48000), int(AV_EPAD * 48000)
    for a in range(0, n, B):
        b = min(n, a + B)
        a0, b0 = max(0, a - P), min(n, b + P)
        if need is not None and not np.any(need[a:b]):
            continue
        sk_ = np.asarray(sk[a0:b0], np.float64)
        sc_ = np.asarray(sc[a0:b0], np.float64)
        if not np.any(sk_) or not np.any(sc_):
            continue
        X, Ri, zero, Xc = _av_ref(sc_, (a, B, n), cache, NP, H, D, fs_, lam, greg)
        K = _stft(sk_, NP, H)
        Kb = K[:, fs_]
        r_ = np.einsum("tfd,tf->fd", Xc, Kb)
        Hh = np.einsum("fde,fe->fd", Ri, r_)
        Hh[zero] = 0
        gsum = np.sum(np.abs(Hh), 1)
        Hh *= np.minimum(1.0, 1.5 / np.maximum(gsum, 1e-20))[:, None]
        E = np.einsum("tfd,fd->tf", X, Hh)
        E = E * np.minimum(1.0, np.abs(Kb) / (np.abs(E) + 1e-20))
        if mask:
            Y = Kb - E
            G = np.clip(1 - mask * np.abs(E) ** 2 / (np.abs(Kb) ** 2 + 1e-20), floor, 1.0)
            E = Kb - G * Y
        Ef = np.zeros_like(K)
        Ef[:, fs_] = E
        e = _istft(Ef, b0 - a0, NP, H)
        out[a:b] = e[a - a0:a - a0 + (b - a)]
    return out, np.asarray(sk, np.float64) - out


def av_dub_offset(tools, en_src, en_idx, start, dur, ru_src, ru_idx, R):
    SR, W = 8000, min(dur, 60.0)
    outs = []
    for src, idx, a, d in ((en_src, en_idx, start, W), (ru_src, ru_idx, start - 5, W + 10)):
        tmp = os.path.join(BANDIT_DIR, f"_off_{len(outs)}.f32")
        os.makedirs(BANDIT_DIR, exist_ok=True)
        code, o = R.run([tools["ffmpeg"], "-v", "error", "-y", "-ss", f"{max(0.0, a):.3f}", "-i", src, "-map",
                         f"0:{idx}", "-t", f"{d:.3f}", "-ac", "1", "-ar", str(SR), "-f", "f32le", tmp], quiet=True)
        v = np.fromfile(tmp, dtype="<f4").astype(np.float64) if code == 0 and os.path.exists(tmp) else np.zeros(0)
        try: os.remove(tmp)
        except Exception: pass
        outs.append(v)
    A, B_ = outs
    pre = min(5.0, start)
    if len(A) < SR * 2 or len(B_) <= len(A):
        return 0.0, 0.0
    Nf = 1 << (len(A) + len(B_)).bit_length()
    cc = np.fft.irfft(np.fft.rfft(B_, Nf) * np.conj(np.fft.rfft(A, Nf)), Nf)[:len(B_) - len(A) + 1]
    k = int(np.argmax(cc))
    seg = B_[k:k + len(A)]
    q_ = float(cc[k] / (np.sqrt(np.sum(A * A) * np.sum(seg * seg)) + 1e-20))
    return k / SR - pre, q_


def _av_ru_center(tools, dub, t0, n, R):
    af = "pan=mono|c0=FC" if dub.get("has_center", True) else "pan=mono|c0=0.5*FL+0.5*FR"
    os.makedirs(BANDIT_DIR, exist_ok=True)
    tmp = os.path.join(BANDIT_DIR, "_ru_c.f32")
    pad = 0
    if t0 < 0:
        pad, t0 = int(round(-t0 * 48000)), 0.0
    code, o = R.run([tools["ffmpeg"], "-v", "error", "-y", "-ss", f"{t0:.4f}", "-i", dub["src"], "-map",
                     f"0:{dub['idx']}", "-t", f"{n / 48000 + 0.5:.3f}", "-af", af + ",aresample=48000",
                     "-f", "f32le", tmp], quiet=True)
    if code != 0:
        raise RuntimeError("ffmpeg (центр озвучки):\n" + o[-400:])
    v = np.fromfile(tmp, dtype="<f4").astype(np.float64)
    os.remove(tmp)
    v = np.concatenate([np.zeros(pad), v])
    return np.concatenate([v, np.zeros(max(0, n - len(v)))])[:n]


def av_regions(mask, min_len=20, gap=15):
    out, s, last = [], None, -10 ** 9
    for i in np.nonzero(mask)[0]:
        if s is None:
            s = i
        elif i - last > gap:
            if last - s + 1 >= min_len:
                out.append((s, last + 1))
            s = i
        last = i
    if s is not None and last - s + 1 >= min_len:
        out.append((s, last + 1))
    return out


def av_bandit_job(tools, src, idx, a, dur, mid, strength, echo_on, center_on, dub, out_dir, R, log, prog):
    os.makedirs(out_dir, exist_ok=True)
    mdir = os.path.join(out_dir, "мастер")
    try:
        prog(0.02, "повторное разложение фрагмента")
        if src.lower().endswith(".atmos"):
            os.makedirs(mdir, exist_ok=True)
            text, an, mn, ids, beds = parse_atmos(src)
            b_ = os.path.dirname(os.path.abspath(src))
            for f in (src, os.path.join(b_, os.path.basename(an)), os.path.join(b_, os.path.basename(mn))):
                shutil.copy2(f, mdir)
            atmos, start = os.path.join(mdir, os.path.basename(src)), 0.0
        else:
            atmos, start = av_cut_and_decode(tools, src, idx, a, dur, out_dir, R, log,
                                             lambda f, t="": prog(0.02 + 0.08 * f, t))
        dA = av_analyze(atmos, R, lambda f, t="": prog(0.1 + 0.04 * f, "разбор до"))
        text, an, mn, ids, beds = parse_atmos(atmos)
        base = os.path.dirname(atmos)
        audio = os.path.join(base, os.path.basename(an))
        off, size, nch = caf_data(audio)
        total = size // (nch * 3)
        hop = int(AV_FR * 48000)
        names = dA["names"]
        kc = next((k for k in range(beds) if names[k] == "C"), None)
        trans = parse_meta_centers(os.path.join(base, os.path.basename(mn)))
        segs = {ids.index(oid): weight_segments(tr, total) for oid, tr in trans.items() if oid in ids}
        CHK = 48000 * 10
        x = np.zeros((total, nch), np.float32)
        with open(audio, "rb") as fh:
            for f0 in range(0, total, CHK):
                x[f0:f0 + CHK] = av_read_caf(fh, off, nch, f0, min(CHK, total - f0))

        def write_all(arr):
            with open(audio, "r+b") as fh:
                for f0 in range(0, total, CHK):
                    av_write_caf(fh, off, nch, f0, np.asarray(arr[f0:f0 + CHK], np.float64))
        cw = {k: center_weights_chunk(segs[k], 0, total) for k in segs if k >= beds}
        cw = {k: w for k, w in cw.items() if w.any()}
        cen = (x[:, kc].astype(np.float64) if kc is not None else np.zeros(total))
        for k, w in cw.items():
            cen += w * x[:, k]
        act = [k for k in range(nch) if names[k] != "LFE" and float(np.mean(x[:, k] ** 2)) > 1e-8]
        log(f"  ИИ: каналов со звуком {len(act)}, объектов в центре {len(cw)}")
        sigs_n = {"cen": None, **{f"ch{k:03d}": k for k in act}}
        SP = {nm: np.zeros(total, np.float32) for nm in sigs_n}
        L, P = 60 * 48000, 3 * 48000
        for c0 in range(0, total, L):
            c1 = min(total, c0 + L)
            a0, b0 = max(0, c0 - P), min(total, c1 + P)
            prog(0.15 + 0.4 * c0 / total, f"BandIt ищет речь: {fmt_time(c0 / 48000)}")
            part = {nm: (cen[a0:b0] if k is None else x[a0:b0, k]) for nm, k in sigs_n.items()}
            sp = _bandit_chunk(mid, tools, part, R, log)
            for nm, v in sp.items():
                SP[nm][c0:c1] = v[c0 - a0:c0 - a0 + (c1 - c0)]
        ru_sp, off_s = None, None
        if dub:
            prog(0.56, "сдвиг озвучки в этом месте")
            off_s, qv = av_dub_offset(tools, src, idx, start, total / 48000, dub["src"], dub["idx"], R)
            log(f"  Озвучка в этом месте сдвинута на {off_s * 1000:+.0f} мс (совпадение {qv:.2f})"
                + ("" if qv > 0.3 else " — слабое совпадение: музыка и эффекты озвучки не похожи на оригинал, сдвиг ненадёжен"))
            rc = _av_ru_center(tools, dub, start + off_s, total, R)
            prog(0.6, "BandIt: русская речь из центра озвучки")
            ru_sp = np.zeros(total)
            for c0 in range(0, total, L):
                c1 = min(total, c0 + L)
                a0, b0 = max(0, c0 - P), min(total, c1 + P)
                v = _bandit_chunk(mid, tools, {"ru": rc[a0:b0]}, R, log).get("ru")
                if v is not None:
                    ru_sp[c0:c1] = v[c0 - a0:c0 - a0 + (c1 - c0)]
            del rc
        sc = SP["cen"].astype(np.float64)
        nf = dA["nf"]
        fdb = lambda v: 10 * np.log10(np.mean(np.asarray(v[:nf * hop], np.float64).reshape(nf, hop) ** 2, 1) + 1e-12)
        echo_db = np.full((nf, nch), -120.0, np.float32)
        own_db = np.full((nf, nch), -120.0, np.float32)
        cen_db = np.full((nf, nch), -120.0, np.float32)
        y = x
        own = np.memmap(os.path.join(out_dir, "own.f32"), dtype=np.float32, mode="w+", shape=(total, nch))
        for n_, k in enumerate(act):
            R.check()
            prog(0.66 + 0.2 * n_ / max(1, len(act)), f"эхо или своя речь: {names[k]}")
            s_ = SP[f"ch{k:03d}"].astype(np.float64)
            xk = x[:, k].astype(np.float64)
            if k == kc or k in cw:
                wc = np.ones(total) if k == kc else cw[k]
                if center_on and ru_sp is not None:
                    dry = wc * s_
                    tail, _ = av_echo_split(sc, wc * xk - dry)
                    y[:, k] -= strength * (dry + tail)
                    cen_db[:, k] = fdb(dry + tail)
                if k == kc:
                    continue
                s_ = (1 - cw[k]) * s_
                xk = (1 - cw[k]) * xk
            if np.any(s_):
                _, i_ = av_echo_split(sc, s_)
                own_db[:, k] = fdb(i_)
                own[:, k] = i_
            e_, _ = av_echo_split(sc, xk)
            echo_db[:, k] = fdb(e_)
            if echo_on:
                y[:, k] -= strength * e_
        if center_on and ru_sp is not None:
            S_ = sum(cw.values(), np.zeros(total))
            norm = np.where(S_ > 1, 1 / np.maximum(S_, 1e-9), 1.0)
            for k, w in cw.items():
                y[:, k] += ru_sp * w * norm
            if kc is not None:
                y[:, kc] += ru_sp * np.clip(1 - S_, 0, 1)
        ru_db = fdb(ru_sp) if ru_sp is not None else None
        regions = []
        for k in act:
            if k == kc:
                continue
            m_ = (own_db[:, k] > -48) & (own_db[:, k] - dA["lev"][:, k] > -12)
            for f0, f1 in av_regions(m_):
                ru_here = None if ru_db is None else bool(np.mean(10 ** (ru_db[f0:f1] / 10)) > 10 ** (-48 / 10))
                regions.append((f0, f1, k, ru_here))
        regions.sort()
        for f0, f1, k, ru_here in regions[:40]:
            log(f"  своя речь {fmt_time(start + f0 * AV_FR)}–{fmt_time(start + f1 * AV_FR)} в «{names[k]}»: " +
                ("озвучки не выбрано" if ru_here is None else
                 "в озвучке в это время есть русская речь" if ru_here else
                 "в озвучке нет русской речи → оставить английскую и добавить субтитр"))
        if not regions:
            log("  своей речи вне центра (рация, ТВ) в куске не найдено")
        files = {k: os.path.join(out_dir, f"{k}.flac") for k in ("before", "after", "removed", "own")}
        prog(0.87, "сведение «до» в 7.1")
        ao_render_71(atmos, os.path.join(out_dir, "r_before"), log, R)
        av_join71(tools["ffmpeg"], os.path.join(out_dir, "r_before"), files["before"], R)
        write_all(own)
        ao_render_71(atmos, os.path.join(out_dir, "r_own"), log, R)
        av_join71(tools["ffmpeg"], os.path.join(out_dir, "r_own"), files["own"], R)
        del own
        try: os.remove(os.path.join(out_dir, "own.f32"))
        except Exception: pass
        write_all(y)
        prog(0.93, "сведение «после» в 7.1")
        ao_render_71(atmos, os.path.join(out_dir, "r_after"), log, R)
        av_join71(tools["ffmpeg"], os.path.join(out_dir, "r_after"), files["after"], R)
        code, o = R.run([tools["ffmpeg"], "-v", "error", "-y", "-i", files["before"], "-i", files["after"],
                         "-filter_complex", "[1]volume=-1[n];[0][n]amix=inputs=2:normalize=0",
                         "-c:a", "flac", "-sample_fmt", "s32", files["removed"]], quiet=True)
        if code != 0:
            files.pop("removed")
        dB = av_analyze(atmos, R, lambda f, t="": prog(0.96 + 0.04 * f, "разбор после"))
        dB["start"] = start
        return {"echo_db": echo_db, "own_db": own_db, "cen_db": cen_db, "after": dB, "files": files,
                "regions": regions, "model": mid, "strength": strength, "echo": echo_on, "center": center_on,
                "dub_offset": off_s}
    finally:
        shutil.rmtree(mdir, ignore_errors=True)
        shutil.rmtree(BANDIT_WORK, ignore_errors=True)
        for f in os.listdir(out_dir) if os.path.isdir(out_dir) else []:
            p_ = os.path.join(out_dir, f)
            if f.startswith("r_"):
                shutil.rmtree(p_, ignore_errors=True)
            elif f.endswith(".f32"):
                try: os.remove(p_)
                except Exception: pass


def av_program_job(tools, src, idx, a, dur, start, dub, out_dir, R, log, prog):
    os.makedirs(out_dir, exist_ok=True)
    wk = os.path.join(out_dir, "работа")
    cut = os.path.join(out_dir, "кусок.mka")
    st_ = load_settings()
    T = {n: find_tool(n, st_) for n in TOOL_INFO}
    try:
        prog(0.01, "вырезание фрагмента дорожек")
        cmd = [T["ffmpeg"], "-v", "error", "-y", "-ss", f"{max(0.0, a):.3f}", "-t", f"{dur:.3f}", "-i", src]
        same = os.path.normcase(os.path.abspath(dub["src"])) == os.path.normcase(os.path.abspath(src))
        if not same:
            cmd += ["-ss", f"{max(0.0, a):.3f}", "-t", f"{dur:.3f}", "-i", dub["src"]]
        cmd += ["-map", f"0:{idx}", "-map", f"{0 if same else 1}:{dub['idx']}", "-c", "copy", cut]
        code, o = R.run(cmd)
        if code != 0 or not os.path.isfile(cut):
            raise RuntimeError("ffmpeg не вырезал фрагмент:\n" + o[-600:])
        ci = ffprobe_json(T["ffprobe"], cut)
        trs = audio_tracks(ci)
        en_c = next((t for t in trs if t["codec"] == "truehd" or t.get("joc") or t.get("dtsx")), None)
        ru_c = next((t for t in trs if t is not en_c), None)
        if not (en_c and ru_c):
            raise RuntimeError("в вырезанном фрагменте не нашлось двух дорожек (Atmos и озвучка)")
        cfg = {"source": cut, "source_size": os.path.getsize(cut), "info": ci, "en": en_c, "en_src": cut,
               "ru": ru_c, "ru_src": cut, "work": wk, "tools": T, "keep_all": False, "keep_sel": [],
               "track_order": [], "cleanup": False, "qa": True, "auto_dme": False, "forced_plus": False,
               "add_en": False, "add_ru": False, "subs_edit": False, "auto_level": st_.get("auto_level", False),
               "sync_from": None, "ai_echo": False, "ai_center": True,
               "ai_model": st_.get("bandit_model", "v2"), "voice": dict(st_.get("voice") or {}),
               "out_mkv": os.path.join(out_dir, "не_нужен.mkv"), "subs": None, "audio_only": True}
        q_ = queue.Queue()
        pp = Pipeline(cfg, q_)
        pp.start()
        res_m, lastf = None, 0.03
        while True:
            try:
                m = q_.get(timeout=0.3)
            except queue.Empty:
                try:
                    R.check()
                except Cancelled:
                    pp.runner.kill()
                    raise
                continue
            k_ = m[0]
            if k_ == "log":
                log(m[1])
            elif k_ == "progress":
                stp_ = dict(STEPS).get(getattr(pp, "cur_step", ""), "")
                prog(lastf, (stp_ + ": " if stp_ else "") + (m[2] if len(m) > 2 and m[2] else
                                                               f"{float(m[1] or 0) * 100:.0f} %"))
            elif k_ == "step" and m[2] in ("run", "ok"):
                keys_ = [k for k, _ in STEPS]
                if m[1] in keys_:
                    lastf = max(lastf, 0.03 + 0.8 * keys_.index(m[1]) / len(keys_))
                prog(lastf, f"программа: {dict(STEPS).get(m[1], m[1])}" + (f" — {m[3]}" if len(m) > 3 and m[3] else ""))
            elif k_ == "finished":
                res_m = m[1]
                break
            elif k_ == "error":
                raise RuntimeError(str(m[1])[-800:])
            elif k_ == "cancelled":
                raise Cancelled()
            else:
                ev_ = next((x for x in m if isinstance(x, threading.Event)), None)
                if ev_ is not None:
                    rs_ = next((x for x in m if isinstance(x, dict)), None)
                    if rs_ is not None:
                        if k_ == "ask":
                            rs_["answer"] = m[5] if len(m) > 5 else True
                            rs_["auto"] = True
                        elif k_ == "ai_plan":
                            rs_["go"] = True
                    ev_.set()
        if not res_m or not os.path.isfile(res_m):
            raise RuntimeError("программа не собрала русский мастер")
        prog(0.84, "оригинал фрагмента для «до»")
        atm_b, _st = av_cut_and_decode(tools, src, idx, a, dur, os.path.join(out_dir, "до"), R, log,
                                       lambda f, t="": None)
        dA = av_analyze(atm_b, R)
        dB = av_analyze(res_m, R, lambda f, t="": prog(0.86 + 0.03 * f, "разбор «после»"))
        dB["start"] = start
        _, anb, _, _, _ = parse_atmos(atm_b)
        _, ana, _, _, _ = parse_atmos(res_m)
        au_b = os.path.join(os.path.dirname(atm_b), os.path.basename(anb))
        au_a = os.path.join(os.path.dirname(res_m), os.path.basename(ana))
        ob, sb, nb_ = caf_data(au_b)
        oa, sa, na_ = caf_data(au_a)
        nch = min(nb_, na_)
        total = min(sb // (nb_ * 3), sa // (na_ * 3))
        hop = int(AV_FR * 48000)
        nf = dA["nf"]
        echo_db = np.full((nf, nch), -120.0, np.float32)
        CHK = hop * 500
        with open(au_b, "rb") as fb, open(au_a, "rb") as fa:
            for f0 in range(0, min(total, nf * hop), CHK):
                n_ = min(CHK, nf * hop - f0, total - f0)
                n_ -= n_ % hop
                if n_ <= 0:
                    break
                d_ = av_read_caf(fb, ob, nb_, f0, n_)[:, :nch] - av_read_caf(fa, oa, na_, f0, n_)[:, :nch]
                e_ = np.mean(d_.reshape(n_ // hop, hop, nch) ** 2, axis=1)
                i0 = f0 // hop
                echo_db[i0:i0 + n_ // hop] = 10 * np.log10(e_ + 1e-12)
        zero = np.full((nf, nch), -120.0, np.float32)
        files = {k: os.path.join(out_dir, f"{k}.flac") for k in ("before", "after", "removed")}
        prog(0.9, "сведение «до» в 7.1")
        ao_render_71(atm_b, os.path.join(out_dir, "r_before"), log, R)
        av_join71(tools["ffmpeg"], os.path.join(out_dir, "r_before"), files["before"], R)
        prog(0.94, "сведение «после» в 7.1")
        ao_render_71(res_m, os.path.join(out_dir, "r_after"), log, R)
        av_join71(tools["ffmpeg"], os.path.join(out_dir, "r_after"), files["after"], R)
        code, o = R.run([tools["ffmpeg"], "-v", "error", "-y", "-i", files["before"], "-i", files["after"],
                         "-filter_complex", "[1]volume=-1[n];[0][n]amix=inputs=2:normalize=0",
                         "-c:a", "flac", "-sample_fmt", "s32", files["removed"]], quiet=True)
        if code != 0:
            files.pop("removed")
        keep_ = os.path.join(out_dir, "после_мастер")
        os.makedirs(keep_, exist_ok=True)
        _, an_, mn_, _, _ = parse_atmos(res_m)
        for f_ in (res_m, os.path.join(os.path.dirname(res_m), os.path.basename(an_)),
                   os.path.join(os.path.dirname(res_m), os.path.basename(mn_))):
            if os.path.isfile(f_):
                os.replace(f_, os.path.join(keep_, os.path.basename(f_)))
        prog(1.0, "Готово")
        return {"echo_db": echo_db, "own_db": zero, "cen_db": zero, "after": dB, "files": files, "regions": [],
                "model": "программа", "strength": 1.0, "echo": True, "center": True, "program": True,
                "dub_offset": None, "master": os.path.join(keep_, os.path.basename(res_m))}
    finally:
        for f in os.listdir(out_dir) if os.path.isdir(out_dir) else []:
            p_ = os.path.join(out_dir, f)
            if f.startswith("r_"):
                shutil.rmtree(p_, ignore_errors=True)
            elif f.endswith(".f32"):
                try: os.remove(p_)
                except Exception: pass


AV_BED_RU = {"L": "Л", "R": "П", "C": "Ц", "LFE": "Саб", "Ls": "ЛБ", "Rs": "ПБ", "Lss": "ЛБ", "Rss": "ПБ",
             "Lrs": "ЛТ", "Rrs": "ПТ", "Ltf": "ВЛФ", "Rtf": "ВПФ", "Ltm": "ВЛ", "Rtm": "ВП", "Ltr": "ВЛТ",
             "Rtr": "ВПТ", "Lts": "ВЛ", "Rts": "ВП"}


def _save_keys(**kw):
    cur = load_settings()
    cur.update(kw)
    save_settings(cur)


def ui_proc_window(title, settings, log_name, size=(1480, 960)):
    import tkinter as tk
    root = tk.Tk()
    root.title(title)
    fix_clipboard_keys(root)
    app_icon(root)
    install_error_log(root, log_name)
    try:
        ui_fit_screen(root, settings)
    except Exception:
        pass
    root._adub_fonts = ui_fonts(root)
    theme_apply(root)
    for c_ in ("TEntry", "TCombobox", "Spinbox"):
        root.option_add(f"*{c_}.font", "AD.Body")
    sx_, sy_, sw_, sh_ = screen_primary(root)
    pad_w, pad_h = uipx(8), uipx(UI_PAD_H)
    gw_, gh_ = min(uipx(size[0]), sw_ - pad_w), min(uipx(size[1]), sh_ - pad_h)
    root.geometry(f"{gw_}x{gh_}+{sx_ + max(0, (sw_ - gw_) // 2)}+{sy_}")
    root.minsize(min(uipx(760), sw_ - pad_w), min(uipx(480), sh_ - pad_h))
    return root, ui_btn_class()


def ui_wrap(lbl, pad=0):
    def cfg(e):
        try:
            w_ = max(sp(60), e.width - pad)
            if abs(int(float(str(lbl.cget("wraplength") or 0))) - w_) > 2:
                lbl.configure(wraplength=w_)
        except Exception:
            pass
    lbl.bind("<Configure>", cfg, add="+")
    return lbl


def ui_tip_ctl(root, text_of):
    import tkinter as tk
    box = {}

    def make(wd, xr, yr):
        t_ = text_of(wd)
        t_ = t_() if callable(t_) else t_
        if not t_:
            return None
        w_ = tk.Toplevel(root)
        w_.withdraw()
        w_.wm_overrideredirect(True)
        w_.configure(bg=PAL["BORDER"])
        tk.Label(w_, text=t_, bg=PAL["HEAD"], fg=PAL["TXT"], font="AD.Small", justify="left", wraplength=sp(380),
                 padx=sp(10), pady=sp(7)).pack(padx=1, pady=1)
        tip_place(w_, xr, yr, 12, 16)
        w_.deiconify()
        w_.bind("<Leave>", box["c"].leave, add="+")
        return w_
    box["c"] = TipCtl(make)
    return box["c"]


def ui_split_both(s):
    if not s.solo:
        return
    s.solo = False
    for w_ in (s.a, s.sash, s.b):
        w_.place_forget()
    s.pos = None
    s.layout(force=True)
    s.draw()


def ui_split_frac(settings, key):
    try:
        v_ = float(settings.get(key))
        return v_ if 0.0 < v_ < 1.0 else None
    except Exception:
        return None


def ui_seg(row, Btn, items, get, on_pick, first_gap=0, keep=True):
    bs = {}

    def refresh(*_a):
        cur_ = get()
        for v_, b_ in bs.items():
            b_.select(v_ == cur_)
    for i_, (v_, t_) in enumerate(items):
        b_ = Btn(row, text=t_, command=lambda v_=v_: (on_pick(v_), refresh()))
        row.add(b_, gap=first_gap if i_ == 0 else sp(2), keep=bool(keep and i_ > 0))
        bs[v_] = b_
    refresh()
    refresh.buttons = bs
    return refresh


def run_atmos_view(argv):
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    if np is None:
        messagebox.showerror("Карта Atmos", "Нужен NumPy (папка lib программы).")
        return
    settings = load_settings()
    win_dpi_setup(settings)
    PANEL, FIELD, BORDER = PAL["PANEL"], PAL["FIELD"], PAL["BORDER"]
    TXT, MUT, ACC = PAL["TXT"], PAL["MUT"], PAL["ACC"]
    CVB = _hx(AV_BG)
    root, Btn = ui_proc_window("Карта Atmos", settings, "карта_atmos", (1480, 960))
    from tkinter import font as tkfont
    RS = dict(settings.get("atmosview_room") or {})

    S = {"src": None, "info": None, "tracks": [], "data": {}, "cur": None, "t": 0.0, "ft": 0.0, "fdur": 0.0,
         "mode": "browse", "playing": False, "t0": 0.0, "pl": None, "pl_path": None, "busy": False, "R": None,
         "tmp": None, "hm": None, "snd": "film", "dubs": [], "dub_files": {}}
    q = queue.Queue()

    def log(s):
        act_log("журнал карты", s)
        q.put(("log", s))

    def dbg(msg):
        try:
            k_ = S.get("cur")
            st_ = (f"[mode={S.get('mode')} cur={k_[0] if k_ else None}/{k_[1] if k_ else ''} t={S.get('t', 0):.2f} "
                   f"ft={S.get('ft', 0):.2f} play={int(bool(S.get('playing')))} want={int(bool(S.get('want')))} "
                   f"hold={int(bool(S.get('hold')))} snd={S.get('snd')}]")
            act_log("карта", f"{msg}  {st_}")
        except Exception:
            pass

    top = ttk.Frame(root, style="Card.TFrame", padding=(sp(12), sp(8), sp(12), sp(8)))
    top.pack(side="top", fill="x")
    rowt = flow_row(top, gap=sp(8), rowgap=sp(4))
    rowt.pack(fill="x")
    rowt.add(Btn(rowt, text="Открыть фильм…", command=lambda: open_file()))
    rowt.add(Btn(rowt, text="Результат сэмпла", command=lambda: open_sample_result()))
    file_v = tk.StringVar(value="")
    file_v.trace_add("write", lambda *a: root.title(
        (os.path.basename(file_v.get()) + " — " if file_v.get() else "") + "Карта Atmos"))
    rowt.add(ttk.Label(rowt, text="Atmos", style="H.TLabel"), gap=sp(16))
    trk_v = tk.StringVar()
    trk_cb = ttk.Combobox(rowt, textvariable=trk_v, state="readonly", width=30)
    rowt.add(trk_cb, gap=sp(8), keep=True)
    rowt.add(ttk.Label(rowt, text="Озвучка", style="H.TLabel"), gap=sp(16))
    dub_v = tk.StringVar()
    dub_cb = ttk.Combobox(rowt, textvariable=dub_v, state="readonly", width=30)
    rowt.add(dub_cb, gap=sp(8), keep=True)
    rowt.add(Btn(rowt, text="Другой файл…", command=lambda: dub_other()), keep=True)

    FTH = max(30, sp(40))
    cv_ft = tk.Canvas(top, height=FTH, bg=PANEL, highlightthickness=0, cursor="hand2")
    cv_ft.pack(fill="x", pady=(sp(8), 0))
    rowf2 = flow_row(top, gap=sp(8), rowgap=sp(4))
    rowf2.pack(fill="x", pady=(sp(8), 0))
    rowf2.add(Btn(rowf2, text="Начало здесь", command=lambda: mark_start()))
    rowf2.add(Btn(rowf2, text="Конец здесь", command=lambda: mark_end()))
    rowf2.add(ttk.Label(rowf2, text="Начало", style="Card.TLabel"), gap=sp(16))
    start_v = tk.StringVar(value="0:00:00")
    e_start = ttk.Entry(rowf2, textvariable=start_v, width=9)
    rowf2.add(e_start, gap=sp(4), keep=True)
    rowf2.add(ttk.Label(rowf2, text="Длительность, с", style="Card.TLabel"), gap=sp(16))
    len_v = tk.StringVar(value="60")
    rowf2.add(tk.Spinbox(rowf2, from_=5, to=600, increment=5, textvariable=len_v, width=5, bg=FIELD, fg=TXT,
                         buttonbackground=FIELD, insertbackground=TXT, relief="flat", font="AD.Body",
                         highlightthickness=1, highlightbackground=BORDER, highlightcolor=PAL["ACC_H"],
                         command=lambda: draw_ft()), gap=sp(4), keep=True)
    e_start.bind("<KeyRelease>", lambda e: draw_ft())
    b_go = Btn(rowf2, text="1. Разобрать фрагмент", kind="primary", command=lambda: analyze())
    rowf2.add(b_go, gap=sp(16))
    b_prog = Btn(rowf2, text="2. Обработать", command=lambda: run_program())
    rowf2.add(b_prog)
    b_stop = Btn(rowf2, text="Остановить", icon="stop",
                 command=lambda: S["R"] and (S["R"].cancel.set(), S["R"].kill()))
    rowf2.add(b_stop)
    b_stop.configure(state="disabled")
    ttk.Style(root).configure("Thin.Horizontal.TProgressbar", thickness=max(3, sp(6)), arrowsize=max(2, sp(6) - 4))
    pb = ttk.Progressbar(rowf2, length=sp(160), maximum=1.0, style="Thin.Horizontal.TProgressbar")
    rowf2.add(pb, gap=sp(16))
    stat_v = tk.StringVar(value="")

    def prim_upd():
        seg_ = S.get("mode") == "seg" and bool(S.get("cur")) and not str(S.get("src") or "").lower().endswith(".atmos")
        for b_, on_ in ((b_go, not seg_), (b_prog, seg_)):
            k_ = "primary" if on_ else "secondary"
            if getattr(b_, "_adub_kind", None) != k_:
                b_._adub_kind = k_
                b_.configure(kind=k_)

    rowa = flow_row(top, gap=sp(8), rowgap=sp(4))
    rowa.add(ttk.Label(rowa, text="ИИ BandIt", style="H.TLabel"))
    MIDS = list(BANDIT_MODELS)
    mdl_cb = ttk.Combobox(rowa, state="readonly", width=34, values=[BANDIT_MODELS[m]["title"] for m in MIDS])
    m0 = settings.get("bandit_model", "v2")
    mdl_cb.current(MIDS.index(m0) if m0 in MIDS else 0)
    rowa.add(mdl_cb, keep=True)
    b_inst = Btn(rowa, text="Установить", command=lambda: install())
    rowa.add(b_inst)
    echo_on = tk.BooleanVar(value=True)
    cen_on = tk.BooleanVar(value=True)
    rowa.add(ttk.Checkbutton(rowa, text="Убрать эхо английской речи (рацию и ТВ — оставить)", variable=echo_on), gap=14)
    rowa.add(ttk.Checkbutton(rowa, text="Центр: эффекты оригинала + русская речь", variable=cen_on), gap=10)
    rowa.add(ttk.Label(rowa, text="Сила, %", style="Card.TLabel"), gap=12)
    str_v = tk.StringVar(value=str(settings.get("bandit_strength", 100)))
    rowa.add(tk.Spinbox(rowa, from_=10, to=100, increment=10, textvariable=str_v, width=4, bg=FIELD, fg=TXT,
                        buttonbackground=FIELD, insertbackground=TXT, relief="flat", font="AD.Body"), gap=4, keep=True)
    b_ai = Btn(rowa, text="2. Обработать ИИ (+ озвучка)", command=lambda: run_bandit())
    rowa.add(b_ai, gap=12)
    ai_v = tk.StringVar()
    rowa.add(ttk.Label(rowa, textvariable=ai_v, style="Muted.TLabel"), gap=10)
    if globals().get("SHOW_AV_PROBE", False):
        rowa.pack(fill="x", pady=(sp(8), 0))

    def cur_mid():
        i = mdl_cb.current()
        return MIDS[i if 0 <= i < len(MIDS) else 0]

    def upd_ai():
        ok = bandit_ready(cur_mid())
        b_inst.configure(text="Проверить" if ok else "Установить")
        ai_v.set("готов" if ok else f"не установлен (≈{BANDIT_SIZE_GB:g} ГБ)")
    mdl_cb.bind("<<ComboboxSelected>>", lambda e: upd_ai())

    TIPF = {}
    TIPC = ui_tip_ctl(root, lambda wd: TIPF.get(str(wd)))

    def tip_hide(_e=None):
        if _e is not None and "Leave" in str(getattr(_e, "type", "")):
            TIPC.leave(_e)
        else:
            TIPC.hide()

    def tip_on(widget, text_fn):
        TIPF[str(widget)] = text_fn
        TIPC.bind(widget)
    tip_on(b_prog, "То же, что программа делает в сэмпле и фильме (без DME): разметка Kim, план, сборка с русской "
                   "озвучкой. Потом — «Звук: после ИИ» и переключатель «До / После ИИ».")

    sbar = ttk.Frame(root, style="Head.TFrame", padding=(sp(12), sp(4), sp(12), sp(4)))
    sbar.pack(side="bottom", fill="x")
    Btn(sbar, text="Как читать", kind="link", command=lambda: legend_win()).pack(side="right")
    Btn(sbar, text="Журнал", kind="link", command=lambda: log_win()).pack(side="right", padx=(0, sp(8)))
    stat_lbl = ui_wrap(ttk.Label(sbar, textvariable=stat_v, style="Bar.TLabel", anchor="w", justify="left",
                                 width=20))
    stat_lbl.pack(side="left", fill="x", expand=True)
    logw = tk.Text(root, height=4, bg=PAL["LOG_BG"], fg=MUT, relief="flat", font="AD.Mono", wrap="word")

    def text_win(title, text, key):
        old = S.get(key)
        try:
            if old is not None and old.winfo_exists():
                old.lift(); return
        except Exception:
            pass
        w_ = tk.Toplevel(root)
        w_.title(title)
        w_.configure(bg=PANEL)
        w_.geometry(f"{min(uipx(720), root.winfo_width())}x{min(uipx(440), root.winfo_height())}")
        w_.minsize(min(uipx(360), root.winfo_width()), min(uipx(220), root.winfo_height()))
        bar_ = ttk.Frame(w_, style="Head.TFrame", padding=(sp(16), sp(8)))
        bar_.pack(side="bottom", fill="x")
        b_cl = Btn(bar_, text="Закрыть", kind="primary", command=w_.destroy)
        b_cl.pack(side="right")
        w_.bind("<Escape>", lambda e: w_.destroy())
        w_.bind("<Return>", lambda e: w_.destroy())
        t_ = tk.Text(w_, bg=PAL["LOG_BG"] if key == "w_log" else PANEL, fg=TXT, relief="flat",
                     font="AD.Mono" if key == "w_log" else "AD.Body", wrap="word", padx=sp(16), pady=sp(12),
                     highlightthickness=0, borderwidth=0, selectbackground=ACC, selectforeground="white")
        sb_ = ttk.Scrollbar(w_, orient="vertical", command=t_.yview)
        t_.configure(yscrollcommand=sb_.set)
        sb_.pack(side="right", fill="y")
        t_.pack(fill="both", expand=True)
        t_.insert("1.0", text)
        t_.configure(state="disabled")
        t_.see("end" if key == "w_log" else "1.0")
        S[key] = w_

    def log_win():
        text_win("Карта Atmos — журнал", logw.get("1.0", "end").strip() or "Журнал пуст.", "w_log")

    def legend_win():
        text_win("Карта Atmos — как читать",
                 "Комната. Тяните мышью — комната вращается (и над фильмом тоже), колесо — ближе и дальше к месту под "
                 "курсором (над фильмом колесо меняет громкость). Кнопки «Вид» ставят её из зала, "
                 "под углом, сверху, сбоку и от экрана. Двойной щелчок по объекту — слушать только его (ещё раз — "
                 "снова все), двойной щелчок мимо — вернуть вид из зала.\n\n"
                 "Шарики — объекты Atmos, цветные подложки под колонками — каналы (полые — верхние). Крупнее и "
                 "ярче — громче. Тёмная тень на полу и нитка к ней показывают высоту. «След» — путь объекта "
                 "за последние полсекунды. «ц» — объект в точке центра (там речь).\n\n"
                 "Колонки. В списке «Колонки» выбирается сэтап (от 2.0 до 9.1.6). Колонка светится тёплым, когда в "
                 "неё идёт звук: объект слышен из ближайших к нему колонок. У выбранного объекта видны лучи к "
                 "колонкам, из которых он звучит.\n\n"
                 "Слушать колонки. Справа, в «Слушать колонки», отметьте колонки, которые должны звучать, или "
                 "нажмите группу: «Перед», «Бока и тылы», «Верх», «Саб»; «Все» — снова весь звук. Одна колонка "
                 "звучит моно, несколько — стерео, каждая слева или справа по своему месту. Двойной щелчок по "
                 "колонке в комнате — только она (ещё раз — снова все). Выбранные колонки обведены белым, "
                 "остальные погашены. Работает в разобранном фрагменте, «до» и «после ИИ» — по «Показать».\n\n"
                 "Экран. Фильм идёт на экране передней стены и при повороте комнаты поворачивается вместе с ним; "
                 "объекты перед экраном видны поверх фильма. Если экран виден ребром или сзади, картинки нет. Если экран закрывает объекты — снимите галочку "
                 "«Экран» (клавиша V): звук продолжит играть.\n\n"
                 "Цвет. «Высота»: бирюзовый — пол, фиолетовый — середина, розовый — потолок. «Похоже на центр»: "
                 "жёлтый и красный — в канале звучит то же, что в центре (эхо речи). «ИИ»: малиновый — эхо речи "
                 "центра (уберётся), голубой — своя речь канала: рация, ТВ (останется).\n\n"
                 "Фаза (галочка «Фаза»). Цветная рамка у колонки и кольцо у объекта — фаза относительно фронта "
                 "(Л + П; если их нет или они молчат — центра) за эти полсекунды, поверх обычного цвета: зелёный — "
                 "в фазе (до 30°), жёлтый — повёрнута (30–150°, обычно около 90°), красный — противофаза (от 150°); "
                 "без отметки — не определить (тишина, нет общего звука с фронтом). Угол — при наведении. В DD+ Atmos кодер "
                 "поворачивает фазу боков, тылов и верха примерно на 90°; у правильно сделанной дорожки она такая "
                 "же, как в оригинале. Сравнивать — открыв оригинал и нашу дорожку по очереди и разобрав одно и то "
                 "же место. «До / После ИИ» — фаза того звука, что выбран.\n\n"
                 "Лента каналов внизу — все каналы и объекты во времени; щелчок — перейти в это место. В раскраске "
                 "«ИИ» на ленте метки своей речи: зелёная — в озвучке в это время есть русская речь, оранжевая — "
                 "нет (нужен субтитр).\n\n"
                 "Клавиши: пробел — играть / пауза, ← → — перемотка, F — комната во всё окно, V — экран.", "w_leg")

    def heat_def():
        try:
            return int(max(sp(64), min(sp(190), root.winfo_height() * 0.13)))
        except Exception:
            return 96
    msplit = UiSplit(root, orient="vertical", min_a=lambda: sp(240), min_b=lambda: sp(40),
                     default=lambda: max(0, msplit.total() - msplit.T - heat_def()),
                     frac=ui_split_frac(settings, "atmosview_split_heat"),
                     on_change=lambda s_: _save_keys(atmosview_split_heat=s_.frac))
    msplit.box.pack(side="top", fill="both", expand=True, padx=sp(8), pady=(sp(8), sp(8)))

    bot = ttk.Frame(msplit.a, style="Card.TFrame", padding=(sp(12), sp(8), sp(12), sp(8)))
    bot.pack(side="bottom", fill="x", pady=(sp(8), 0))
    heat_v = tk.BooleanVar(value=bool(RS.get("heat", True)))
    b_heat = Btn(bot, text="Лента каналов", command=lambda: (heat_v.set(not heat_v.get()), heat_show()))
    b_heat.pack(side="right", anchor="n", padx=(sp(16), 0))
    ctl = flow_row(bot, gap=sp(8), rowgap=sp(4))
    ctl.pack(side="left", fill="x", expand=True)
    b_play = Btn(ctl, text="Играть", icon="play", width=6, command=lambda: toggle_play())
    ctl.add(b_play)
    time_v = tk.StringVar(value="0:00:00.00")
    ctl.add(ttk.Label(ctl, textvariable=time_v, style="Card.TLabel", font="AD.Mono"), gap=sp(12))
    mode_lbl_v = tk.StringVar(value="Выбор фрагмента")
    mode_lbl = ttk.Label(ctl, textvariable=mode_lbl_v, style="Muted.TLabel")
    ctl.add(mode_lbl, gap=sp(8), keep=True)
    b_back = Btn(ctl, text="К разобранному фрагменту", kind="link", command=lambda: S["cur"] and show(S["cur"]))
    ctl.add(b_back, gap=sp(12))
    try:
        vol0 = max(0, min(130, int(settings.get("atmosview_volume", 100))))
    except Exception:
        vol0 = 100

    def mpv_input_conf():
        try:
            os.makedirs(logs_dir(), exist_ok=True)
            p_ = os.path.join(logs_dir(), "atmosdub_map_input.conf")
            with open(p_, "w", encoding="utf-8") as f_:
                f_.write("WHEEL_UP add volume 2\nWHEEL_DOWN add volume -2\n"
                         "WHEEL_LEFT ignore\nWHEEL_RIGHT ignore\n")
            return p_
        except Exception:
            return None
    HINT_PIECE = "Щелчок по шкале фильма вне фрагмента вернёт к выбору фрагмента"
    tip_on(mode_lbl, lambda: HINT_PIECE if mode_lbl_v.get().startswith("Разобранный") else
           "Выберите фрагмент на шкале фильма и нажмите «Разобрать фрагмент»")
    tip_on(b_back, lambda: "Вернуться к разобранному фрагменту. " + HINT_PIECE)
    LBLW = tkfont.nametofont("AD.Caption").measure("об 00") + sp(24)
    S["hmh"] = sp(96)
    cv_hm = tk.Canvas(msplit.b, height=S["hmh"], bg=R3_C["bg"], highlightthickness=0, cursor="hand2")
    cv_hm.pack(fill="both", expand=True)

    def heat_show():
        if heat_v.get() and not S.get("full"):
            ui_split_both(msplit)
        else:
            msplit.only_a()
        b_heat.select(bool(heat_v.get()))
        if S.get("min_later"):
            S["min_later"]()
    heat_show()

    mid = ttk.Frame(msplit.a)
    mid.pack(side="top", fill="both", expand=True)
    EM = max(6, tkfont.nametofont("AD.Body").measure("0"))
    hsplit = UiSplit(mid, orient="horizontal", min_a=lambda: sp(360), min_b=lambda: side_min(),
                     default=lambda: max(0, hsplit.total() - hsplit.T - EM * 40),
                     frac=ui_split_frac(settings, "atmosview_split_side"),
                     on_change=lambda s_: _save_keys(atmosview_split_side=s_.frac))
    hsplit.box.pack(fill="both", expand=True)
    side = ttk.Frame(hsplit.b, style="Card.TFrame")
    side.pack(fill="both", expand=True)
    roomw = ttk.Frame(hsplit.a, style="Card.TFrame", padding=(sp(8), sp(8), sp(8), sp(8)))
    roomw.pack(fill="both", expand=True)
    def lst_room():
        return min(S.get("lst_need", 0), int(0.7 * (sside.total() - sside.T)))
    sside = UiSplit(side, orient="vertical", min_a=lambda: sp(96), min_b=lambda: sp(96), bg=PANEL,
                    default=lambda: min(side_in.winfo_reqheight() + 2, sside.total() - sside.T - sp(96),
                                        sside.total() - sside.T - lst_room()),
                    frac=ui_split_frac(settings, "atmosview_split_list"),
                    on_change=lambda s_: _save_keys(atmosview_split_list=s_.frac))
    sside.box.pack(fill="both", expand=True)
    side_in = scroll_area(sside.a, PANEL, padding=0, on_req=lambda: sside.refresh())
    side_lst = ttk.Frame(sside.b, style="Card.TFrame", padding=0)
    side_lst.pack(fill="both", expand=True)
    root._adub_splits = {"heat": msplit, "side": hsplit, "list": sside}

    def seg_glue(row, refresh):
        b0 = next(iter(refresh.buttons.values()))
        row._flow[:] = [(w_, g_, True if w_ is b0 else k_) for w_, g_, k_ in row._flow]

    rtool = flow_row(roomw, gap=sp(4), rowgap=sp(4))
    rtool.pack(fill="x")
    rtool.add(ttk.Label(rtool, text="Вид", style="H.TLabel"))
    VSEL = {"k": None}

    def view_cur():
        k_ = None
        try:
            y_, p_, z_ = room.yaw, room.pitch, room.zoom
        except NameError:
            y_ = p_ = z_ = None
        if y_ is not None and (room.keep or abs(z_ - 1.0) < 1e-3):
            for vk_, _t, vy_, vp_ in R3_VIEWS:
                if abs((y_ - vy_ + 180.0) % 360.0 - 180.0) <= 0.5 and abs(p_ - vp_) <= 0.5:
                    k_ = vk_
                    break
        VSEL["k"] = k_
        return k_

    def view_pick(vk_):
        _k, _t, vy_, vp_ = next(v_ for v_ in R3_VIEWS if v_[0] == vk_)
        spin_v.set(False)
        room.set_view(vy_, vp_, room.goal()[2] if room.keep else 1.0)
    view_seg = ui_seg(rtool, Btn, [(vk_, vt_) for vk_, vt_, _y, _p in R3_VIEWS], view_cur, view_pick,
                      first_gap=sp(8), keep=False)
    seg_glue(rtool, view_seg)

    def view_upd():
        k_ = VSEL["k"]
        if view_cur() != k_:
            view_seg()
    rtool.add(ttk.Label(rtool, text="Колонки", style="H.TLabel"), gap=sp(16))
    lay_cb = ttk.Combobox(rtool, state="readonly", width=7, values=[n_ for n_, _ in R3_LAYOUTS])
    lay_cb.set(RS.get("layout") if RS.get("layout") in [n_ for n_, _ in R3_LAYOUTS] else R3_LAYOUT_DEF)
    rtool.add(lay_cb, gap=sp(8), keep=True)
    rtool.add(ttk.Label(rtool, text="Цвет", style="H.TLabel"), gap=sp(16))
    MODES = [("level", "Высота"), ("sim", "Похоже на центр"), ("ai", "ИИ")]
    mode_v = tk.StringVar(value="level")
    mode_seg = ui_seg(rtool, Btn, MODES, mode_v.get, mode_v.set, first_gap=sp(8))
    seg_glue(rtool, mode_seg)
    for k_, t_ in (("level", "Цвет по высоте: бирюзовый — пол, фиолетовый — середина, розовый — потолок"),
                   ("sim", "Жёлтый и красный — в канале звучит то же, что в центре (эхо речи)"),
                   ("ai", "Малиновый — эхо речи центра, голубой — своя речь канала")):
        tip_on(mode_seg.buttons[k_], t_)

    def mode_changed(*_a):
        mode_seg()
        room.legend_mode = mode_v.get()
        room.draw_static()
        draw_heat()
        draw()
    mode_v.trace_add("write", mode_changed)

    rshow_box = ttk.Frame(roomw, style="Card.TFrame")
    rshow_box.pack(fill="x", pady=(sp(8), 0))
    b_full = Btn(rshow_box, text="Во весь экран", command=lambda: full_toggle())
    b_full.pack(side="right", padx=(sp(16), 0))
    rshow = flow_row(rshow_box, gap=sp(12), rowgap=sp(4))
    rshow.pack(side="left", fill="x", expand=True)
    rshow.add(ttk.Label(rshow, text="Показывать", style="Muted.TLabel"))
    scr_v = tk.BooleanVar(value=bool(RS.get("screen", True)))
    trail_v = tk.BooleanVar(value=bool(RS.get("trail", True)))
    spk_v = tk.BooleanVar(value=bool(RS.get("spk", True)))
    hgt_v = tk.BooleanVar(value=bool(RS.get("height", True)))
    spin_v = tk.BooleanVar(value=False)
    hp_v = tk.BooleanVar(value=bool(RS.get("hp", False)) and av_hrtf_ready())
    for tx_, var_ in (("Экран", scr_v), ("След", trail_v), ("Колонки", spk_v), ("Высота", hgt_v)):
        rshow.add(ttk.Checkbutton(rshow, text=tx_, variable=var_, command=lambda: room_opts()))
    sep_ = ttk.Frame(rshow, style="Card.TFrame", width=max(1, sp(1)), height=sp(16))
    sep_.pack_propagate(False)
    ttk.Separator(sep_, orient="vertical").pack(fill="y", expand=True)
    rshow.add(sep_)
    rshow.add(ttk.Checkbutton(rshow, text="Вращать", variable=spin_v, command=lambda: room_opts()))
    keep_v = tk.BooleanVar(value=bool(RS.get("keep", False)))
    keep_cb = ttk.Checkbutton(rshow, text="Не менять размер", variable=keep_v,
                              command=lambda: room.set_keep(keep_v.get()))
    rshow.add(keep_cb)
    tip_on(keep_cb, "Когда комнату крутят, она остаётся одного размера и на одном месте. Только при сильном наклоне "
                    "(к виду сверху) плавно уменьшается, чтобы помещаться целиком. Крупнее или мельче — колёсиком, "
                    "это сохранится при повороте и смене вида. Двойной щелчок мимо объектов — снова вся комната.")
    rshow.add(ttk.Checkbutton(rshow, text="Наушники 3D", variable=hp_v, command=lambda: hp_toggle()))
    ph_v = tk.BooleanVar(value=bool(RS.get("phase", False)))
    ph_cb = ttk.Checkbutton(rshow, text="Фаза", variable=ph_v, command=lambda: ph_toggle())
    rshow.add(ph_cb)
    tip_on(ph_cb, "Цветная рамка у колонки и кольцо у объекта — фаза относительно фронта (Л + П): зелёный — в фазе, "
                  "жёлтый — повёрнута (около 90°), красный — противофаза; без отметки — не определить. "
                  "Угол — при наведении.")

    cv_room = tk.Canvas(roomw, bg=CVB, highlightthickness=0, cursor="fleur", width=sp(320), height=sp(180))
    cv_room.pack(fill="both", expand=True, pady=(sp(8), 0))
    vid = tk.Frame(cv_room)
    room = Room3D(cv_room, px=float(globals().get("UI_PXK", 1.0) or 1.0),
                  on_change=lambda: (view_upd(), S.get("ready") and draw_room()), on_pick=lambda k_: room_pick(k_))
    room.on_film_wheel = lambda up_: film_wheel(up_)
    room.on_film_error = lambda m_: act_log("карта Atmos", f"экран: {m_}")
    room.yaw, room.pitch = float(RS.get("yaw", R3_VIEWS[0][2])), float(RS.get("pitch", R3_VIEWS[0][3]))
    room.keep = keep_v.get()
    room._keep_a = 1.0 if room.keep else 0.0
    room.zoom = max(0.5, min(R3_KEEP_ZMAX if room.keep else 4.0, float(RS.get("zoom", 1.0))))
    room.show_phase = ph_v.get()

    def ph_note():
        if not ph_v.get() or not S.get("cur") or S["cur"] not in S["data"]:
            return
        d_, _b = view_d()
        if d_.get("ph") is None:
            stat_v.set("Фаза не посчитана в этом разборе — «Разобрать фрагмент» ещё раз" if d_ is _b else
                       "Фаза «после ИИ» не посчитана — обработайте фрагмент ещё раз; пока отметок нет")

    def ph_toggle():
        room.show_phase = ph_v.get()
        room.draw_static()
        S["lst_fix"] = S["lst_geo"] = None
        ph_note()
        if S.get("ready"):
            draw()

    ROOM_MIN = sp(140)
    MIN_W0, MIN_H0 = root.minsize()
    try:
        H_CAP = screen_primary(root)[3] - uipx(UI_PAD_H)
    except Exception:
        H_CAP = root.winfo_screenheight() - uipx(UI_PAD_H)

    def _pady(w_):
        try:
            v_ = w_.pack_info().get("pady", 0)
            v_ = [int(float(str(x_))) for x_ in (v_ if isinstance(v_, (tuple, list)) else str(v_).split())]
            return 2 * v_[0] if len(v_) == 1 else sum(v_)
        except Exception:
            return 0

    def room_need():
        try:
            return (2 * sp(8) + rtool.winfo_reqheight() + _pady(rshow_box) + rshow_box.winfo_reqheight()
                    + _pady(cv_room) + ROOM_MIN + _pady(bot) + bot.winfo_reqheight())
        except Exception:
            return sp(240)
    msplit.min_a = lambda: max(sp(240), room_need())

    def min_fit():
        S["min_job"] = None
        try:
            other_ = sum(w_.winfo_reqheight() + _pady(w_) for w_ in root.pack_slaves() if w_ is not msplit.box)
            need_ = other_ + _pady(msplit.box) + msplit.min_a()
            if not msplit.solo:
                need_ += msplit.T + max(0, msplit._call(msplit.min_b, 0))
            mh_ = max(MIN_H0, min(H_CAP, need_))
            if tuple(root.minsize()) != (MIN_W0, mh_):
                root.minsize(MIN_W0, mh_)
            msplit.layout(force=True)
        except Exception:
            pass

    def min_later(e=None):
        if e is not None and e.widget not in MIN_WATCH:
            return
        if not S.get("min_job"):
            S["min_job"] = root.after_idle(min_fit)
    MIN_WATCH = (root, top, sbar, rtool, rshow_box, bot, msplit.box)
    S["min_later"] = min_later
    root.bind("<Configure>", min_later, add="+")
    root.after(400, min_later)

    def room_opts():
        lay_ = r3_layout(lay_cb.get())
        changed_ = lay_ != room.layout
        room.layout = lay_
        if changed_ and S.get("spk_ui"):
            spk_build()
            if S.get("spk") is not None:
                set_spk(None)
        room.show_screen, room.show_trail = scr_v.get(), trail_v.get()
        room.show_spk, room.show_height = spk_v.get(), hgt_v.get()
        room.refresh()
    lay_cb.bind("<<ComboboxSelected>>", lambda e: room_opts())
    room_opts()

    def room_pick(k_):
        if isinstance(k_, tuple) and k_[0] == "spk":
            set_spk(None if S.get("spk") == frozenset([k_[1]]) else {k_[1]})
        elif k_ is None:
            spin_v.set(False)
            room.set_view(R3_VIEWS[0][2], R3_VIEWS[0][3], 1.0)
        elif S["mode"] == "seg" and S["cur"]:
            set_solo(None if S.get("solo") == k_ else k_)

    def full_toggle(on=None):
        on = (not S.get("full")) if on is None else on
        if on == bool(S.get("full")):
            return
        S["full"] = on
        if on:
            top.pack_forget()
            hsplit.only_a()
        else:
            top.pack(side="top", fill="x", before=msplit.box)
            ui_split_both(hsplit)
        heat_show()
        b_full.configure(text="Вернуть панели" if on else "Во весь экран")

    def film_wheel(up_):
        pl_ = S.get("pl") or None
        if not pl_:
            return
        try:
            pl_.cmd("add", "volume", 2 if up_ else -2)
            v_ = pl_.get("volume")
            stat_v.set(f"Громкость {int(round(float(v_)))}\u00a0%")
        except Exception:
            pass

    FILM_MS = 15

    def film_loop():
        try:
            film_tick()
        except Exception as ex:
            act_log("карта Atmos", f"экран: {ex}")
        root.after(FILM_MS, film_loop)
    root.after(200, film_loop)

    def film_open():
        f_ = S.pop("film", None)
        if f_:
            f_.close()
        room.draw_film(None)
        src_ = S.get("src") or ""
        vs_ = [x for x in (S.get("info") or {}).get("streams", []) if x.get("codec_type") == "video"
               and not (x.get("disposition") or {}).get("attached_pic")]
        ff_ = find_tool("ffmpeg", settings)
        if not vs_ or not src_ or src_.lower().endswith(".atmos") or not ff_:
            return
        S["film"] = AvFilm(ff_, src_, vs_[0], log=lambda m_: act_log("карта Atmos", m_))
        act_log("карта Atmos", f"экран: кадры фильма через ffmpeg, дорожка {vs_[0].get('index')}, "
                               f"{vs_[0].get('width')}×{vs_[0].get('height')}, "
                               f"{'HDR' if S['film'].hdr else 'SDR'}, {S['film'].rate} к/с")

    def film_time():
        if S["mode"] == "browse" or not S["cur"] or S["cur"] not in S["data"]:
            return S["ft"]
        return S["data"][S["cur"]]["start"] + S["t"]

    def film_tick():
        f_ = S.get("film")
        if not f_:
            return
        now_ = time.time()
        st_ = S.setdefault("film_stat", {"t": now_, "r": 0, "s": 0, "n": 0})
        if not S["playing"]:
            st_.update(t=now_, r=getattr(f_, "n_read", 0), s=getattr(room, "film_shown", 0))
        elif now_ - st_["t"] >= 10.0:
            dt_ = now_ - st_["t"]
            rd_ = (getattr(f_, "n_read", 0) - st_["r"]) / dt_
            sh_ = (getattr(room, "film_shown", 0) - st_["s"]) / dt_
            st_["n"] += 1
            if st_["n"] <= 2 or sh_ < 0.75 * f_.fps:
                act_log("карта Atmos", f"экран: за {dt_:.0f} с пришло {rd_:.1f} к/с, показано {sh_:.1f} к/с "
                                       f"(у фильма {f_.fps:.2f}; пропуск кадров: {f_.skip or 'нет'})")
            st_.update(t=now_, r=getattr(f_, "n_read", 0), s=getattr(room, "film_shown", 0))
        f_.want = film_time()
        f_.active = room.film_geo is not None
        cur_ = f_.cur
        if cur_ is not None and f_.active:
            room.draw_film(cur_[1], cur_[0])
        elif not f_.active:
            room.draw_film(None)

    SIDE_PAD = (sp(12), sp(8), sp(12), sp(8))
    sec_snd, _hd = ui_section(side_in, "Звук", pad=SIDE_PAD, pady=0)
    view_v = tk.StringVar(value="before")
    rv_ = flow_row(sec_snd, gap=sp(8), rowgap=sp(4))
    rv_.pack(fill="x")
    rv_.add(ttk.Label(rv_, text="Показать", style="H.TLabel"))
    ba_seg = ui_seg(rv_, Btn, [("before", "До"), ("after", "После ИИ")], view_v.get,
                    lambda v_: (view_v.set(v_), draw_heat(), draw(), snd_reselect(), ph_note()),
                    first_gap=sp(8))
    view_v.trace_add("write", ba_seg)
    b_save = Btn(rv_, text="Сохранить звук…", command=lambda: save_snd())
    rv_.add(b_save, gap=sp(12))
    SNDS = [("film", "Звук: дорожка фильма"), ("before", "Звук: до — 7.1 из объектов"),
            ("after", "Звук: после ИИ — 7.1"), ("removed", "Звук: что убрано"),
            ("own", "Звук: своя речь каналов (оставлена)")]
    snd_cb = ttk.Combobox(sec_snd, state="readonly", width=12, values=[t for _, t in SNDS])
    snd_cb.current(0)
    snd_cb.pack(fill="x", pady=(sp(8), 0))
    obj_cb = ttk.Combobox(sec_snd, state="readonly", width=12, values=["Слушать: все объекты"])
    obj_cb.current(0)
    obj_cb.pack(fill="x", pady=(sp(4), 0))
    sec_spk, _hd = ui_section(side_in, "Слушать колонки", pad=SIDE_PAD, pady=0)
    spk_grp = flow_row(sec_spk, gap=sp(2), rowgap=sp(4))
    spk_grp.pack(fill="x")
    SPK_GROUPS = [("Все", None), ("Перед", ("L", "C", "R", "Lw", "Rw")),
                  ("Бока и тылы", ("Ls", "Rs", "Lss", "Rss", "Lrs", "Rrs")),
                  ("Верх", tuple(n_ for n_, p_ in R3_SPK.items() if p_[2] > 0.5)), ("Саб", ("LFE",))]

    def spk_seg_cur():
        sel_ = S.get("spk")
        if sel_ is None:
            return "Все"
        for gt_, gg_ in SPK_GROUPS[1:]:
            if frozenset(n_ for n_ in room.layout if n_ in gg_) == sel_:
                return gt_
        return None
    spk_seg = ui_seg(spk_grp, Btn, [(gt_, gt_) for gt_, _g in SPK_GROUPS], spk_seg_cur,
                     lambda gt_: spk_group(gt_, dict(SPK_GROUPS)[gt_]), keep=False)
    spk_box = ttk.Frame(sec_spk, style="Card.TFrame")
    spk_box.pack(fill="x", pady=(sp(8), 0))
    tip_on(spk_box, "Звучат только отмеченные колонки: одна — моно, несколько — стерео по их местам. "
                    "Двойной щелчок по колонке в комнате — только она (ещё раз — снова все)")

    def spk_build():
        for w_ in spk_box.winfo_children():
            w_.destroy()
        S["spk_vars"] = {}
        S["spk_cols"] = None
        for i_, n_ in enumerate(room.layout):
            v_ = tk.BooleanVar(value=S.get("spk") is None or n_ in S["spk"])
            ttk.Checkbutton(spk_box, text=R3_RU.get(n_, AV_BED_RU.get(n_, n_)), variable=v_,
                            command=lambda: set_spk({n_ for n_, v_ in S["spk_vars"].items() if v_.get()})
                            ).grid(row=i_ // 4, column=i_ % 4, sticky="w", padx=(0, sp(8)))
            S["spk_vars"][n_] = v_
        spk_box.after_idle(spk_regrid)

    def spk_regrid(e=None):
        try:
            ch_ = spk_box.winfo_children()
            W_ = spk_box.winfo_width()
            if not ch_ or W_ <= 1:
                return
            cw_ = max(c_.winfo_reqwidth() for c_ in ch_) + sp(8)
            n_ = max(1, min(4, W_ // max(1, cw_)))
            if S.get("spk_cols") == (n_, len(ch_)):
                return
            S["spk_cols"] = (n_, len(ch_))
            nr_ = (len(ch_) + n_ - 1) // n_
            for c_ in range(4):
                spk_box.grid_columnconfigure(c_, weight=1 if c_ < n_ else 0, uniform="spk" if c_ < n_ else "")
            for r_ in range(len(ch_)):
                spk_box.grid_rowconfigure(r_, minsize=sp(26) if r_ < nr_ else 0)
            for i_, c_ in enumerate(ch_):
                c_.grid(row=i_ // n_, column=i_ % n_, sticky="w", padx=(0, sp(8)))
        except Exception:
            pass
    spk_box.bind("<Configure>", spk_regrid, add="+")

    def side_min():
        def row_w(fr_):
            it_ = list(getattr(fr_, "_flow", []))
            return sum(w_.winfo_reqwidth() + g_ for w_, g_, _k in it_) - (it_[0][1] if it_ else 0)
        pad_ = 2 * sp(12) + sp(UI_SB_THIN) + sp(4)
        try:
            w_ = max(x_.winfo_reqwidth() for fr_ in (rv_, spk_grp) for x_, _g, _k in fr_._flow) + pad_
            w_ = max(w_, min(max(row_w(rv_), row_w(spk_grp)) + pad_, int(0.34 * hsplit.total())))
        except Exception:
            w_ = 0
        return max(EM * 26, w_)

    def spk_sync():
        for n_, v_ in (S.get("spk_vars") or {}).items():
            v_.set(S.get("spk") is None or n_ in S["spk"])
        room.spk_sel = S.get("spk")
        spk_seg()

    def spk_names(sel):
        return ", ".join(R3_RU.get(n_, AV_BED_RU.get(n_, n_)) for n_ in room.layout if n_ in sel)

    def spk_group(title, grp):
        if grp is None:
            set_spk(None)
            return
        sel = {n_ for n_ in room.layout if n_ in grp}
        if not sel:
            stat_v.set(f"В сэтапе {lay_cb.get()} нет колонок «{title}»")
            spk_sync()
            return
        set_spk(sel)

    def hp_on():
        return bool(hp_v.get())

    def hp_toggle():
        act_log("карта Atmos", f"наушники 3D: {'вкл' if hp_on() else 'выкл'}")
        if hp_on() and not av_hrtf_ready():
            if not messagebox.askyesno("Наушники 3D", "Для объёмного звука в наушниках нужен набор HRTF MIT KEMAR "
                                       "(около 0,2\u00a0МБ, бесплатно) — как звучит колонка с каждого направления для "
                                       "левого и правого уха. Скачать сейчас?", parent=root):
                hp_v.set(False)
                return
            stat_v.set("Скачивание HRTF для наушников…")

            def job():
                try:
                    av_hrtf_download(lambda *a: None, lambda m: None)
                    q.put(("hp_ok",))
                except Exception as ex:
                    q.put(("hp_err", str(ex)))
            threading.Thread(target=job, daemon=True, name="hrtf").start()
            return
        if hp_on() and (S["mode"] != "seg" or not S["cur"]):
            stat_v.set("Наушники 3D — в разобранном фрагменте: «1. Разобрать фрагмент»")
        set_spk(S.get("spk"), force=True)

    def set_spk(sel, force=False):
        if sel is not None:
            sel = frozenset(n_ for n_ in room.layout if n_ in sel)
            if not sel:
                stat_v.set("Не отмечено ни одной колонки — звучат все")
                sel = None
            elif len(sel) == len(room.layout):
                sel = None
        if sel is not None and (S["mode"] != "seg" or not S["cur"]):
            stat_v.set("Отдельные колонки слушаются в разобранном фрагменте — сначала «1. Разобрать фрагмент»")
            sel = None
        if sel == S.get("spk") and not force:
            spk_sync()
            draw()
            return
        S["spk"] = sel
        if sel is None:
            S["spk_job"] = None
        if sel is not None and S.get("solo") is not None:
            S["solo"] = None
            obj_cb.current(0)
        spk_sync()
        if sel is None and S["mode"] == "seg" and S["cur"]:
            stat_v.set("Звучат все колонки")
        was = S["playing"] or bool(S.get("spk_resume"))
        set_play(False)
        S["spk_resume"] = False
        load_for_mode()
        if was:
            set_play(True)
        draw()

    def spk_file():
        sel = S.get("spk")
        if sel is None and hp_on():
            sel = frozenset(room.layout)
        if sel is None or S["mode"] != "seg" or not S["cur"] or S["cur"] not in S["data"]:
            return None
        d_ = S["data"][S["cur"]]
        aft_ = view_v.get() == "after" and (d_.get("ai") or {}).get("master")
        m_ = (d_["ai"]["master"] if aft_ else d_.get("master"))
        if not (m_ and os.path.isfile(m_)):
            stat_v.set("Звука объектов этого фрагмента нет (разобран до обновления) — «Разобрать фрагмент» ещё раз")
            return None
        dv_ = d_["ai"]["after"] if aft_ else d_
        lay_ = lay_cb.get()
        hp_ = hp_on() and av_hrtf_ready()
        w_ = m_ + f".spk-{lay_}-{'_'.join(sorted(sel))}{'-hp' if hp_ else ''}.wav"
        run_ = S.setdefault("spk_run", set())
        if av_cache_fresh(w_, m_) and w_ not in run_:
            S["spk_job"] = None
            if hp_:
                stat_v.set(f"Наушники 3D: {'все колонки' if len(sel) == len(room.layout) else spk_names(sel)} "
                           f"({lay_}) — {'после ИИ' if aft_ else 'до'}")
            else:
                stat_v.set(f"Слушаем только колонки: {spk_names(sel)} ({lay_}) — {'после ИИ' if aft_ else 'до'}"
                           + ("" if len(sel) == 1 else "; стерео — по местам колонок"))
            return w_
        S["spk_job"] = w_
        if w_ in run_:
            stat_v.set(f"Подготовка звука колонок: {spk_names(sel)}…")
            return None
        run_.add(w_)
        stat_v.set(f"Подготовка звука колонок: {spk_names(sel)}…")
        lay_list, sel_ = list(room.layout), set(sel)
        act_log("карта Atmos", f"звук колонок {lay_}: {', '.join(sorted(sel_))} — {'после ИИ' if aft_ else 'до'}")

        def job():
            try:
                av_spk_wav(m_, dv_, lay_list, sel_, w_, hrtf=(av_hrtf_load() if hp_ else None))
                q.put(("spk_ok", w_))
            except Exception as ex:
                q.put(("spk_err", w_, str(ex)))
        threading.Thread(target=job, daemon=True, name="колонки").start()
        return None

    def snd_reselect():
        if S.get("solo") is not None:
            set_solo(S["solo"])
        elif S.get("spk") is not None:
            set_spk(S["spk"], force=True)
    S["spk_ui"] = True
    spk_build()
    sec_lst, _hd = ui_section(side_lst, "Сейчас громче всех", pad=(0, sp(2), 0, sp(4)), fill="both", expand=True,
                              pady=0)
    cv_lst = tk.Canvas(sec_lst, bg=PANEL, highlightthickness=0, width=sp(100), height=sp(60), cursor="hand2")
    cv_lst.pack(side="left", fill="both", expand=True)
    pin_v = tk.BooleanVar(value=bool(settings.get("atmosview_list_pin", False)))
    lst_hd = next(w_ for w_ in _hd.winfo_children() if w_.winfo_class() == "TLabel")
    lst_sb = ttk.Scrollbar(sec_lst, orient="vertical", style="Thin.Vertical.TScrollbar",
                           command=lambda *a_: lst_scroll(*a_))

    def lst_pin(save=True):
        lst_hd.configure(text=("Каналы и объекты" if pin_v.get() else "Сейчас громче всех").upper())
        if save:
            _save_keys(atmosview_list_pin=bool(pin_v.get()))
            S["lst_off"] = 0
            draw()
            if not pin_v.get() and S.get("lst_need"):
                S["lst_need"] = 0
                sside.refresh()
    pin_cb = ttk.Checkbutton(_hd, text="Не переставлять", variable=pin_v, style="Bar.TCheckbutton", command=lst_pin)
    pin_cb.pack(side="right", before=lst_hd)
    tip_on(pin_cb, "Строки стоят по порядку: каналы, затем объекты 1, 2, 3… Меняются только шкала, дБ и место. "
                   "Не помещаются — прокрутите колесом")
    lst_pin(save=False)
    tip_on(cv_lst, "Щелчок по строке — слушать только этот объект или канал (ещё раз — снова все)")

    def lst_click(e):
        for y0_, y1_, k_ in S.get("lst_rows") or []:
            if y0_ <= e.y < y1_:
                if S["mode"] == "seg" and S["cur"]:
                    set_solo(None if S.get("solo") == k_ else k_)
                return
    cv_lst.bind("<Button-1>", lst_click)

    def lst_hover(e=None):
        S["lst_my"] = None if e is None else e.y
        r_ = None if e is None else next((r_ for r_ in S.get("lst_rows") or [] if r_[0] <= e.y < r_[1]), None)
        if r_ == S.get("lst_hov"):
            return
        S["lst_hov"] = r_
        cv_lst.delete("hov")
        if r_ is not None and r_[2] != S.get("solo"):
            cv_lst.create_rectangle(0, r_[0], cv_lst.winfo_width(), r_[1], fill=R3_C["row_hover"], outline="",
                                    tags="hov")
            cv_lst.tag_lower("hov")
    cv_lst.bind("<Motion>", lst_hover, add="+")
    cv_lst.bind("<Leave>", lambda e: lst_hover(None), add="+")

    def lst_scroll(*a_):
        F = S.get("lst_fix")
        if not F or not pin_v.get():
            return
        off = S.get("lst_off", 0)
        if a_[0] == "moveto":
            off = int(round(float(a_[1]) * F["n"]))
        elif a_[0] == "scroll":
            off += int(a_[1]) * (max(1, F["nv"] - 1) if str(a_[2]).startswith("page") else 1)
        else:
            off += a_[1]
        off = max(0, min(F["n"] - F["nv"], off))
        if off != S.get("lst_off", 0):
            S["lst_off"] = off
            draw()
    cv_lst.bind("<MouseWheel>", lambda e: lst_scroll("wheel", -2 if e.delta > 0 else 2), add="+")

    def obj_fill():
        d_ = S["data"].get(S["cur"]) if S["cur"] else None
        vals = ["Слушать: все объекты"]
        if d_:
            for k_, nm_ in enumerate(d_["names"]):
                bed_ = d_["kinds"][k_] == "bed"
                vals.append("только " + (f"канал {AV_BED_RU.get(nm_, nm_)}" if bed_ else f"объект {nm_}"))
        obj_cb.configure(values=vals)
        obj_cb.current(0 if S.get("solo") is None else S["solo"] + 1)

    def set_solo(k_):
        if S["mode"] != "seg" or not S["cur"]:
            stat_v.set("Отдельно объект — в разобранном фрагменте")
            k_ = None
        S["solo"] = k_
        if k_ is not None and S.get("spk") is not None:
            S["spk"] = None
            S["spk_job"] = None
            spk_sync()
        obj_cb.current(0 if k_ is None else k_ + 1)
        was = S["playing"] or bool(S.get("spk_resume"))
        S["spk_resume"] = False
        set_play(False)
        load_for_mode()
        if was:
            set_play(True)
        draw()
    obj_cb.bind("<<ComboboxSelected>>", lambda e: set_solo(None if obj_cb.current() <= 0 else obj_cb.current() - 1))

    def save_snd():
        k_ = SNDS[max(0, snd_cb.current())][0]
        d_ = S["data"].get(S["cur"]) if S["cur"] else None
        f_ = (d_ or {}).get("ai", {}).get("files", {}).get(k_) if d_ and d_.get("ai") else None
        if not f_ or not os.path.isfile(f_):
            messagebox.showinfo("Карта Atmos", "Сохраняются звуки после «2. Обработать» — выберите в "
                                               "списке «после ИИ», «что убрано» или «своя речь» (дорожка фильма уже "
                                               "есть в самом фильме).", parent=root)
            return
        nm = {"before": "до", "after": "после ИИ", "removed": "убрано", "own": "своя речь"}[k_]
        out = filedialog.asksaveasfilename(
            parent=root, title="Сохранить звук фрагмента (FLAC 7.1)", defaultextension=".flac",
            initialdir=os.path.dirname(os.path.abspath(S["src"])),
            initialfile=f"{os.path.splitext(os.path.basename(S['src']))[0]} {fmt_time(d_['start'])[:-3].replace(':', '-')}"
                        f" {nm}.flac", filetypes=[("FLAC 7.1", "*.flac")])
        if out:
            shutil.copy2(f_, out)
            stat_v.set(f"Сохранено: {out}")

    def on_snd(e=None):
        k_ = SNDS[max(0, snd_cb.current())][0]
        d_ = S["data"].get(S["cur"]) if S["cur"] else None
        if k_ != "film" and not (d_ and d_.get("ai") and k_ in d_["ai"]["files"]):
            snd_cb.current(0)
            stat_v.set("Сначала «2. Обработать» — тогда появятся звуки «до / после»")
            k_ = "film"
        if k_ != S["snd"]:
            S["snd"] = k_
            if S["mode"] == "seg":
                was = S["playing"]
                set_play(False)
                load_for_mode()
                if was:
                    set_play(True)
    snd_cb.bind("<<ComboboxSelected>>", on_snd)

    def parse_t(s):
        s = s.strip().replace(",", ".")
        if not s:
            return 0.0
        v = 0.0
        for x_ in s.split(":"):
            v = v * 60 + float(x_)
        return max(0.0, v)

    def cur_track():
        i = trk_cb.current()
        return S["tracks"][i] if 0 <= i < len(S["tracks"]) else None

    def aid_of(info, idx):
        a_ = [x["index"] for x in info["streams"] if x.get("codec_type") == "audio"]
        return a_.index(idx) + 1 if idx in a_ else None

    def fill_dubs():
        vals = ["— без озвучки —"] + [lbl for lbl, _ in S["dubs"]]
        dub_cb.configure(values=vals)
        if dub_cb.current() < 0 or dub_cb.current() >= len(vals):
            me_ = next((t["index"] for t in S["tracks"] if av_has_obj(t)), None)
            ru = next((i + 1 for i, (_, d) in enumerate(S["dubs"]) if d.get("lang") in ("rus", "ru")
                       and not (d["src"] == S["src"] and d["idx"] == me_)), 0)
            dub_cb.current(ru)

    def cur_dub():
        i = dub_cb.current()
        return S["dubs"][i - 1][1] if 1 <= i <= len(S["dubs"]) else None

    def dub_other(p_=None):
        p_ = p_ or filedialog.askopenfilename(parent=root, title="Файл с дорожкой озвучки",
                                              filetypes=[("Видео и звук", "*.mkv *.mka *.mp4 *.m2ts *.ac3 *.eac3 "
                                                          "*.dts *.thd *.flac *.wav"), ("Все файлы", "*.*")])
        if not p_:
            return
        try:
            info = ffprobe_json(find_tool("ffprobe", settings), p_)
        except Exception as ex:
            messagebox.showerror("Карта Atmos", str(ex), parent=root); return
        add = [(f"[{os.path.basename(p_)}] " + t["label"], {"src": p_, "idx": t["index"], "lang": t["lang"],
                                                             "has_center": t["has_center"]}) for t in audio_tracks(info)]
        S["dubs"] = [d for d in S["dubs"] if d[1]["src"] != p_] + add
        fill_dubs()
        dub_cb.current(len(S["dubs"]) - len(add) + 1)

    def open_sample_result():
        job_ = None
        try:
            p_ = settings.get("last_sample_job")
            job_ = json.load(open(p_, encoding="utf-8")) if p_ and os.path.isfile(p_) else None
        except Exception:
            job_ = None
        if not job_:
            messagebox.showinfo("Карта Atmos", "Последний сэмпл не найден. Соберите сэмпл в основной программе "
                                               "(«Сэмпл» с «Дубляж в объекты») — потом откройте его здесь.",
                                parent=root)
            return
        out_ = job_.get("out_mkv") or ""
        mst_ = os.path.join(job_.get("work") or "", "film_ru.atmos")
        if os.path.isfile(out_):
            open_file(out_)
            if S["fdur"]:
                start_v.set("0:00:00"); len_v.set(str(int(min(600, S["fdur"]))))
                draw_ft()
            ru_ = next((i for i, t in enumerate(S["tracks"]) if t.get("lang") in ("rus", "ru") and av_has_obj(t)), None)
            if ru_ is not None:
                trk_cb.current(ru_); S["trk_i"] = ru_
                load_for_mode()
            stat_v.set("Готовый сэмпл: дорожка «Atmos» — новая русская; оригинал (если добавлен в сэмпл) — другая "
                       "дорожка в списке. «Разобрать фрагмент» — и смотреть объекты")
            log(f"Результат сэмпла: {out_}")
        elif os.path.isfile(mst_) and os.path.isfile(mst_ + ".audio"):
            open_file(mst_)
            stat_v.set("Сэмпл до DME: русский мастер (без видео). «Разобрать фрагмент» — и смотреть объекты")
            log(f"Результат сэмпла (мастер до DME): {mst_}")
        else:
            messagebox.showinfo("Карта Atmos", "У последнего сэмпла нет ни готового файла, ни русского мастера:\n"
                                               f"{out_}\n\nСоберите его до конца или хотя бы до DME.", parent=root)

    def open_file(path=None):
        if S["busy"]:
            return
        if path is None:
            path = filedialog.askopenfilename(
                parent=root, title="Фильм с дорожкой Dolby Atmos (TrueHD или DD+), DTS:X или мастер .atmos",
                initialdir=settings.get("film_dir") or settings.get("last_dir") or os.path.expanduser("~"),
                filetypes=[("Фильмы и Atmos", "*.mkv *.mka *.m2ts *.mts *.mp4 *.thd *.atmos"), ("Все файлы", "*.*")])
            if not path:
                return
        if S.get("tmp"):
            tmp_free(S["tmp"])
            S["tmp"] = None
        set_play(False)
        S.update(src=path, cur=None, mode="browse", ft=0.0, t=0.0, snd="film", pl_path=None)
        S["data"].clear()
        snd_cb.current(0)
        file_v.set(path)
        draw_heat(); draw()
        if path.lower().endswith(".atmos"):
            S["tracks"], S["info"], S["dubs"], S["fdur"] = [], None, [], 0.0
            trk_cb.configure(values=["Мастер .atmos — разобрать целиком"])
            trk_cb.current(0)
            S["trk_i"] = 0
            fill_dubs()
            draw_ft()
            nt_ = joc_master_note(path)
            if nt_:
                messagebox.showwarning("Карта Atmos", nt_, parent=root)
            return
        ffp = find_tool("ffprobe", settings)
        if not ffp:
            messagebox.showerror("Карта Atmos", "Не найден ffprobe (папка tools программы).", parent=root)
            return
        try:
            info = ffprobe_json(ffp, path)
        except Exception as ex:
            messagebox.showerror("Карта Atmos", str(ex), parent=root)
            return
        S["info"] = info
        try:
            film_open()
        except Exception as ex:
            act_log("карта Atmos", f"экран: кадры фильма не запущены: {ex}")
        S["fdur"] = float((info.get("format") or {}).get("duration") or 0)
        at = audio_tracks(info)
        S["tracks"] = [t for t in at if t["codec"] == "truehd" or t.get("joc") or t.get("dtsx")]
        S["dubs"] = [(t["label"], {"src": path, "idx": t["index"], "lang": t["lang"], "has_center": t["has_center"]})
                     for t in at if not t["atmos"]]
        dub_cb.set("")
        fill_dubs()
        if not S["tracks"]:
            trk_cb.configure(values=[])
            trk_v.set("")
            messagebox.showwarning("Карта Atmos", "В файле нет дорожки Dolby Atmos (TrueHD или DD+) или DTS:X. В "
                                                  "обычных дорожках 5.1 и 7.1 объектов нет.", parent=root)
            return
        trk_cb.configure(values=[av_trk_label(t) for t in S["tracks"]])
        trk_cb.current(next((i for i, t in enumerate(S["tracks"]) if av_has_obj(t)), 0))
        S["trk_i"] = trk_cb.current()
        S["ft"] = min(parse_t(start_v.get()), S["fdur"])
        load_for_mode()
        draw_ft()
        stat_v.set("Выберите место плеером или щелчком по шкале, «Начало здесь» / «Конец здесь» — и «Разобрать фрагмент»")
    def on_trk(e=None):
        dbg(f"on_trk {trk_cb.current()} (было {S.get('trk_i')})")
        i = trk_cb.current()
        if i == S.get("trk_i"):
            return
        S["trk_i"] = i
        if not (S["info"] and cur_track()):
            return
        set_play(False)
        if S["mode"] != "browse":
            S["mode"] = "browse"
            mode_lbl_v.set("Выбор фрагмента")
        S["ft"] = 0.0
        load_for_mode()
        seek(0.0)
    trk_cb.bind("<<ComboboxSelected>>", on_trk)

    def film_now():
        if S["mode"] != "browse" and S["cur"] in S["data"]:
            S["ft"] = S["data"][S["cur"]]["start"] + S["t"]
        return S["ft"]

    def mark_start():
        if not S["fdur"]:
            stat_v.set("Сначала откройте фильм")
            return
        film_now()
        old_end = parse_t(start_v.get()) + float(len_v.get() or 60)
        start_v.set(fmt_time(S["ft"])[:-1])
        if old_end > S["ft"] + 5:
            len_v.set(str(int(round(min(600, old_end - S["ft"])))))
        draw_ft()

    def mark_end():
        if not S["fdur"]:
            stat_v.set("Сначала откройте фильм")
            return
        film_now()
        a_ = parse_t(start_v.get())
        if S["ft"] - a_ < 5:
            stat_v.set("Конец должен быть хотя бы на 5\u00a0с позже начала")
            return
        len_v.set(str(int(round(min(600, S["ft"] - a_)))))
        draw_ft()

    def player():
        if S["pl"] is None:
            try:
                ic_ = mpv_input_conf()
                S["pl"] = MpvPlayer(vid, extra=("--pause=yes", f"--volume={vol0}", "--volume-max=130",
                                                "--vid=no", "--force-window=no",
                                                "--terminal", "--quiet", "--msg-level=all=warn")
                                    + ((f"--input-conf={ic_}",) if ic_ else ()))
            except Exception as ex:
                stat_v.set(f"Плеер: {ex} — будет без звука")
                S["pl"] = False
        return S["pl"] or None

    def load_for_mode():
        pl = player()
        if not pl:
            return
        so_ = solo_file()
        S["solo_f"] = so_
        if so_:
            d_ = S["data"][S["cur"]]
            if no_video():
                pl.load(so_, start=S["t"])
            else:
                n_a = sum(1 for x in S["info"]["streams"] if x.get("codec_type") == "audio") if S["info"] else 0
                q_ = lambda v: f"%{len(v.encode('utf-8'))}%{v}"
                opts = [f"start={max(0.0, d_['start'] + S['t']):.3f}", "audio-files=" + q_(so_), f"aid={n_a + 1}",
                        f"audio-delay={d_['start']:.3f}"]
                pl.cmd("loadfile", S["src"], "replace", -1, ",".join(opts))
            dbg(f"loadfile {'колонки ' + ','.join(sorted(S['spk'])) if S.get('spk') else 'объект ' + str(S['solo'])}"
                f" t={S['t']:.3f}")
            S["pl_path"] = so_
            expect()
            return
        if S["mode"] == "browse" or S["snd"] == "film":
            if not S["src"]:
                return
            if S["src"].lower().endswith(".atmos"):
                f71 = (S["data"].get(S["cur"]) or {}).get("snd71") if S["mode"] == "seg" and S["cur"] else None
                if not (f71 and os.path.isfile(f71)):
                    stat_v.set("У мастера .atmos звук появится после «Разобрать фрагмент»")
                    return
                pl.load(f71, start=S["t"])
                dbg(f"loadfile мастер 7.1 t={S['t']:.3f}")
                S["pl_path"] = f71
                expect()
                return
            t_ = cur_track()
            aid = aid_of(S["info"], (S["data"][S["cur"]]["idx"] if S["mode"] == "seg" else t_["index"])) \
                if (S["info"] and t_) else None
            pos = S["ft"] if S["mode"] == "browse" else S["data"][S["cur"]]["start"] + S["t"]
            pl.load(S["src"], start=pos, aid=aid)
            dbg(f"loadfile фильм start={pos:.3f} aid={aid}")
            S["pl_path"] = S["src"]
            expect()
            return
        else:
            d = S["data"][S["cur"]]
            f_ = d["ai"]["files"].get(S["snd"])
            if not (f_ and os.path.isfile(f_)):
                return
            if no_video():
                pl.load(f_, start=S["t"])
            else:
                n_a = sum(1 for x in S["info"]["streams"] if x.get("codec_type") == "audio") if S["info"] else 0
                q_ = lambda v: f"%{len(v.encode('utf-8'))}%{v}"
                opts = ",".join([f"start={max(0.0, d['start'] + S['t']):.3f}", "audio-files=" + q_(f_), f"aid={n_a + 1}",
                                 f"audio-delay={d['start']:.3f}"])
                pl.cmd("loadfile", S["src"], "replace", -1, opts)
            dbg(f"loadfile {S['snd']} t={S['t']:.3f}")
            S["pl_path"] = f_
        expect()

    def expect():
        S["want"], S["want_at"], S["tp_last"] = True, time.time(), None

    def no_video():
        return True

    def solo_file():
        if S.get("spk") is not None or (hp_on() and S.get("solo") is None):
            return spk_file()
        k_ = S.get("solo")
        if k_ is None or S["mode"] != "seg" or not S["cur"] or S["cur"] not in S["data"]:
            return None
        d_ = S["data"][S["cur"]]
        aft_ = view_v.get() == "after" and (d_.get("ai") or {}).get("master")
        m_ = (d_["ai"]["master"] if aft_ else d_.get("master"))
        if not (m_ and os.path.isfile(m_)):
            stat_v.set("Звука объектов этого фрагмента нет (разобран до обновления) — «Разобрать фрагмент» ещё раз")
            return None
        w_ = m_ + f".obj{k_:03d}.wav"
        if not av_cache_fresh(w_, m_):
            try:
                av_obj_wav(m_, k_, w_)
            except Exception as ex:
                stat_v.set(f"Объект не вырезан: {ex}")
                return None
        nm_ = d_["names"][k_]
        stat_v.set(f"Звучит только {'канал ' + nm_ if d_['kinds'][k_] == 'bed' else 'объект ' + nm_}"
                   f" — {'после ИИ' if aft_ else 'до'}")
        return w_

    def snd_off():
        if S["mode"] == "browse" or not S["cur"]:
            return 0.0
        if S.get("solo_f") and S["pl_path"] == S["solo_f"]:
            return 0.0 if no_video() else S["data"][S["cur"]]["start"]
        if S["snd"] == "film" or not no_video():
            return S["data"][S["cur"]]["start"]
        return 0.0

    def set_play(on):
        if on and S.get("spk_job"):
            S["spk_resume"] = True
            on = False
        S["playing"] = bool(on)
        S["dbg_until"] = max(S.get("dbg_until", 0), time.time() + 8) if on else S.get("dbg_until", 0)
        b_play.configure(text="Пауза" if on else "Играть", icon="pause" if on else "play")
        pl = S["pl"] or None
        S["hold"] = time.time() if (on and pl and S["pl_path"] and S.get("want")) else None
        if pl:
            try:
                pl.set("pause", not on or bool(S["hold"]))
            except Exception:
                pass
        S["t0"] = time.time() - (S["ft"] if S["mode"] == "browse" else S["t"])
        if on:
            S["want_at"], S["tp_last"], S["unp_at"] = time.time(), None, time.time()
        dbg(f"set_play {int(bool(on))}")

    def toggle_play():
        dbg("кнопка Играть/Пауза")
        if S["mode"] == "seg" and S["cur"]:
            d = S["data"][S["cur"]]
            if S["t"] >= d["dur"] - 0.05:
                seek(0.0)
        if not S["pl_path"]:
            load_for_mode()
        set_play(not S["playing"])

    def seek(t):
        dbg(f"seek {t:.3f}")
        pl = S["pl"] or None
        if S["mode"] == "browse":
            S["ft"] = max(0.0, min(S["fdur"] or 0.0, t))
            if pl and S["pl_path"]:
                pl.seek(S["ft"])
                expect()
            draw_ft()
            browse_map()
        else:
            d = S["data"][S["cur"]]
            S["t"] = max(0.0, min(d["dur"], t))
            if pl and S["pl_path"]:
                pl.seek(snd_off() + S["t"])
                expect()
            draw()
        S["t0"] = time.time() - (S["ft"] if S["mode"] == "browse" else S["t"])

    def follow_paused(pl):
        if time.time() < S.get("dbg_until", 0) and pl and S["pl_path"] and S.get("pk", 0) % 5 == 4:
            dbg(f"пауза: tp={pl.get('time-pos')} pause={pl.get('pause')}")
        S["pk"] = S.get("pk", 0) + 1
        if not (pl and S["pl_path"]) or S["pk"] % 5 or (S["mode"] == "seg" and not S["cur"]):
            return
        pz = pl.get("pause")
        tp = pl.get("time-pos")
        tp = float(tp) if isinstance(tp, (int, float)) else None
        br = S["mode"] == "browse"
        off = 0.0 if br else snd_off()
        if tp is not None and S.get("want"):
            if abs(tp - (off + (S["ft"] if br else S["t"]))) < 1.0:
                S["want"] = False
            else:
                return
        if pz is False:
            S["want"] = False
            if tp is not None:
                if br:
                    S["ft"] = max(0.0, tp)
                else:
                    S["t"] = max(0.0, min(S["data"][S["cur"]]["dur"], tp - off))
            S["playing"] = True
            b_play.configure(text="Пауза", icon="pause")
            S["t0"] = time.time() - (S["ft"] if br else S["t"])
            S["want_at"], S["tp_last"] = time.time(), None
            return
        if tp is None or S.get("want"):
            return
        if br:
            if abs(tp - S["ft"]) > 0.05:
                S["ft"] = max(0.0, tp)
                draw_ft()
                browse_map()
        else:
            t_ = max(0.0, min(S["data"][S["cur"]]["dur"], tp - off))
            if abs(t_ - S["t"]) > 0.05:
                S["t"] = t_
                draw()

    def tick():
        pl = S["pl"] or None
        if not S["playing"]:
            follow_paused(pl)
            return
        tp = pl.get("time-pos") if (pl and S["pl_path"]) else None
        tp = float(tp) if isinstance(tp, (int, float)) else None
        br = S["mode"] == "browse"
        off = 0.0 if br else snd_off()
        now = time.time()
        if now < S.get("dbg_until", 0):
            dbg(f"tick tp={tp} off={off:.3f} pause={pl.get('pause') if pl else None}")
        if S.get("hold"):
            exp = max(0.0, off + (S["ft"] if br else S["t"]))
            ok = tp is not None and abs(tp - exp) < 1.0
            if not ok and now - S["hold"] < 3.0:
                return
            if not ok and pl:
                pl.seek(exp)
            S["hold"], S["want"], S["want_at"] = None, not ok, now
            if pl:
                pl.set("pause", False)
            S["t0"], S["tp_last"], S["unp_at"] = now - (exp - off), None, now
            return
        wall = now - S["t0"]
        if tp is not None and S.get("want"):
            if abs(tp - (off + wall)) < 1.0:
                S["want"] = False
            else:
                if now - S.get("want_at", now) > 2.5 and pl:
                    pl.seek(off + wall)
                    S["want_at"] = now
                tp = None
        if tp is not None:
            if S.get("tp_last") is None or abs(tp - S["tp_last"]) > 1e-4:
                S["tp_last"], S["tp_last_at"] = tp, now
            elif now - S["tp_last_at"] > 0.5:
                if pl and pl.get("pause") is True:
                    if now - S.get("unp_at", 0) < 2.0:
                        pl.set("pause", False)
                        S["tp_last"] = None
                        return
                    set_play(False)
                    return
                tp = None
        if tp is not None:
            S["t0"] = now - (tp - off)
        t = (tp - off) if tp is not None else wall
        if br:
            S["ft"] = max(0.0, t)
            time_v.set(fmt_time(S["ft"]))
            draw_ft()
            browse_map()
            return
        d = S["data"][S["cur"]]
        S["t"] = max(0.0, t)
        if S["t"] >= d["dur"]:
            S["t"] = d["dur"]
            set_play(False)
        draw()

    def analyze():
        if S["busy"] or not S["src"]:
            return
        src = S["src"]
        is_master = src.lower().endswith(".atmos")
        if not is_master:
            t = cur_track()
            if not t:
                return
            if not av_has_obj(t) and not messagebox.askyesno(
                    "Карта Atmos", "У этой дорожки TrueHD нет пометки Atmos — объектов может не быть, будет "
                                   "только кровать. Разобрать всё равно?", parent=root):
                return
            idx = t["index"]
        else:
            idx = None
        try:
            a = parse_t(start_v.get())
            dur = max(5.0, min(600.0, float(len_v.get().replace(",", "."))))
        except Exception:
            messagebox.showerror("Карта Atmos", "Начало — как 1:23:45, длина — число секунд.", parent=root)
            return
        key = (idx, round(a, 2), round(dur, 1))
        if key in S["data"]:
            show(key)
            return
        tools = {n: find_tool(n, settings) for n in ("ffmpeg", "ffprobe", "truehdd")}
        joc = not is_master and bool(t.get("joc"))
        dtsx = not is_master and bool(t.get("dtsx"))
        miss = [n for n in (("ffmpeg", "ffprobe") if joc or dtsx else ("ffmpeg", "truehdd")) if not tools[n]]
        if joc and not miss and not find_cavernize():
            messagebox.showinfo("Карта Atmos", "Объекты DD+ Atmos раскрывает Cavernize — он ещё не установлен. "
                                               "Основная программа → «Инструменты» → «Cavernize» → «Скачать».", parent=root)
            return
        if dtsx and not miss and not find_dtsx():
            messagebox.showinfo("Карта Atmos", AV_DTSX_NEED, parent=root)
            return
        if miss and not is_master:
            messagebox.showerror("Карта Atmos", "Не найдено: " + ", ".join(miss) + " (папка tools программы).",
                                 parent=root)
            return
        set_play(False)
        if not S.get("tmp"):
            S["tmp"] = tmp_own(os.path.join(os.path.dirname(os.path.abspath(src)), "_КартаAtmos_временное"))
        tmpd = S["tmp"]
        R = Runner(log)
        S["R"] = R; S["busy"] = True
        b_go.configure(state="disabled"); b_stop.configure(state="normal")

        def job():
            try:
                prog = lambda f, tx="": q.put(("prog", f, tx))
                atmos, start = av_cut_and_decode(tools, src, idx, a, dur, tmpd, R, log, prog)
                prog(0.6, "разбор объектов")
                d = av_analyze(atmos, R, prog)
                d["start"], d["idx"] = start, idx
                d["dtsx"] = dtsx
                if dtsx:
                    log("  " + AV_DTSX_NOTE)
                if not is_master:
                    keep_ = os.path.join(tmpd, f"мастер_{abs(hash(key)) % 100000:05d}")
                    shutil.rmtree(keep_, ignore_errors=True)
                    os.replace(os.path.join(tmpd, "мастер"), keep_)
                    d["master"] = os.path.join(keep_, os.path.basename(atmos))
                    S.setdefault("masters", []).append(keep_)
                    while len(S["masters"]) > 3:
                        shutil.rmtree(S["masters"].pop(0), ignore_errors=True)
                else:
                    d["master"] = atmos
                    try:
                        prog(0.85, "сведение звука в 7.1 для «Играть»")
                        os.makedirs(tmpd, exist_ok=True)
                        f71 = os.path.join(tmpd, f"звук71_{abs(hash(key)) % 100000:05d}.flac")
                        r71 = f71 + "_7.1"
                        ao_render_71(atmos, r71, log, R)
                        av_join71(tools["ffmpeg"], r71, f71, R)
                        d["snd71"] = f71
                    except Cancelled:
                        raise
                    except Exception as ex:
                        log(f"  ! звук 7.1 мастера не собран: {ex}")
                q.put(("done", key, d))
            except Cancelled:
                q.put(("err", "Остановлено."))
            except Exception as ex:
                q.put(("err", f"{ex}"))
            finally:
                if not is_master:
                    shutil.rmtree(os.path.join(tmpd, "мастер"), ignore_errors=True)
                q.put(("free",))
        S["th"] = threading.Thread(target=job, daemon=True)
        S["th"].start()

    def install():
        if S["busy"]:
            return
        m = cur_mid()
        settings["bandit_model"] = m; _save_keys(bandit_model=m)
        if not bandit_ready(m):
            free = shutil.disk_usage(TOOLS).free / 2 ** 30
            if not messagebox.askyesno(
                    "Карта Atmos", f"Будет скачано и установлено в tools\\ai\\bandit примерно {BANDIT_SIZE_GB:g} ГБ: свой "
                              f"Python 3.12, PyTorch ({gpu_text()}), код MSST и модель «{BANDIT_MODELS[m]['title']}»."
                              f"\n\nСвободно на диске: {free:.0f} ГБ. Нужен интернет, займёт 10–30 минут. Ставить?", parent=root):
                return
        R = Runner(log)
        S["R"] = R; S["busy"] = True
        b_go.configure(state="disabled"); b_stop.configure(state="normal")

        def job():
            try:
                ti = bandit_install(m, lambda f, t="": q.put(("prog", f, t)), log, R, retry_gpu=True, fix_imports=True)
                q.put(("inst_done", ti))
                q.put(("prog", 1.0, "Модели ИИ установлены и проверены"))
            except Cancelled:
                q.put(("err", "Остановлено."))
            except Exception as ex:
                q.put(("err", f"Установка BandIt: {ex}"))
            finally:
                q.put(("free",))
        threading.Thread(target=job, daemon=True).start()

    def run_bandit():
        if S["busy"]:
            return
        if not S["cur"]:
            stat_v.set("Сначала «Разобрать фрагмент»")
            return
        m = cur_mid()
        if not bandit_ready(m):
            install()
            return
        d = S["data"][S["cur"]]
        if S["cur"][2] > AV_AI_MAX + 0.5 or d["dur"] > AV_AI_MAX + 30:
            messagebox.showinfo("Карта Atmos", f"Для ИИ возьмите фрагмент до {AV_AI_MAX:.0f}\u00a0с — отметьте конец ближе.",
                                parent=root)
            return
        dub = cur_dub()
        c_on = cen_on.get() and dub is not None
        if cen_on.get() and dub is None:
            stat_v.set("Центр: нужна озвучка — выберите её вверху (пока только эхо)")
        if S["src"].lower().endswith(".atmos") and c_on:
            c_on = False
            stat_v.set("У мастера .atmos нет дорожки фильма для сдвига озвучки — центр не обрабатывается")
        if not (echo_on.get() or c_on):
            stat_v.set("Отметьте «Убрать эхо…» и/или «Центр…»")
            return
        try:
            strength = max(0.1, min(1.0, float(str_v.get().replace(",", ".")) / 100))
        except Exception:
            strength = 1.0
        settings["bandit_model"] = m; settings["bandit_strength"] = int(round(strength * 100)); _save_keys(bandit_model=m, bandit_strength=settings["bandit_strength"])
        key = S["cur"]
        set_play(False)
        tools = {n: find_tool(n, settings) for n in ("ffmpeg", "ffprobe", "truehdd")}
        out_dir = os.path.join(S["tmp"], f"ИИ_{abs(hash(key)) % 100000:05d}")
        R = Runner(log)
        S["R"] = R; S["busy"] = True
        b_go.configure(state="disabled"); b_stop.configure(state="normal")
        idx, a, dur = key
        src, eo = S["src"], echo_on.get()

        def job():
            t0 = time.time()
            try:
                res = av_bandit_job(tools, src, idx, a, dur, m, strength, eo, c_on, dub if c_on or dub else None,
                                    out_dir, R, log, lambda f, t="": q.put(("prog", f, t)))
                log(f"  ИИ готов за {fmt_dur_short(time.time() - t0)}")
                q.put(("ai_done", key, res))
            except Cancelled:
                q.put(("err", "Остановлено."))
            except Exception as ex:
                q.put(("err", f"BandIt: {ex}"))
            finally:
                if not _KIM_STAT.get("in"):
                    _kim_stat_flush()
                q.put(("free",))
        threading.Thread(target=job, daemon=True).start()

    def run_program():
        if S["busy"]:
            return
        if not S["cur"]:
            stat_v.set("Сначала «Разобрать фрагмент»")
            return
        if S["src"].lower().endswith(".atmos"):
            messagebox.showinfo("Карта Atmos", "Для обработки нужен фильм (или файл с дорожками), а не мастер .atmos.",
                                parent=root)
            return
        dub = cur_dub()
        if dub is None:
            messagebox.showinfo("Карта Atmos", "Выберите озвучку вверху (список «Озвучка» или «Другой файл…»).",
                                parent=root)
            return
        if not (bandit_ready(AI_MAP_MODEL) or bandit_ready("v2")):
            messagebox.showinfo("Карта Atmos", "Модели ИИ не установлены: основная программа → «Инструменты» → «ИИ».",
                                parent=root)
            return
        d = S["data"][S["cur"]]
        if S["cur"][2] > AV_AI_MAX + 0.5 or d["dur"] > AV_AI_MAX + 30:
            messagebox.showinfo("Карта Atmos", f"Возьмите фрагмент до {AV_AI_MAX:.0f}\u00a0с — отметьте конец ближе.",
                                parent=root)
            return
        key = S["cur"]
        set_play(False)
        tools = {n: find_tool(n, settings) for n in ("ffmpeg", "ffprobe", "truehdd")}
        out_dir = os.path.join(S["tmp"], f"ИИп_{abs(hash(key)) % 100000:05d}")
        shutil.rmtree(out_dir, ignore_errors=True)
        R = Runner(log)
        S["R"] = R; S["busy"] = True
        b_go.configure(state="disabled"); b_stop.configure(state="normal"); b_prog.configure(state="disabled")
        idx, a, dur = key
        src = S["src"]
        log(f"=== Обработка как программа: {fmt_time(a)} + {dur:.0f} с ===")

        def job():
            t0 = time.time()
            try:
                res = av_program_job(tools, src, idx, a, dur, d["start"], dub, out_dir, R, log,
                                     lambda f, t="": q.put(("prog", f, t)))
                log(f"  Обработка как программа готова за {fmt_dur_short(time.time() - t0)}")
                q.put(("ai_done", key, res))
            except Cancelled:
                q.put(("err", "Остановлено."))
            except Exception as ex:
                q.put(("err", f"Обработка: {ex}"))
            finally:
                q.put(("free",))
        threading.Thread(target=job, daemon=True, name="как программа").start()

    def pump():
        if S.get("closing"):
            return
        try:
            while True:
                m = q.get_nowait()
                if m[0] == "prog":
                    pb["value"] = m[1]
                    stat_v.set(m[2])
                elif m[0] == "done":
                    dbg(f"разобран {m[1]} start={m[2]['start']:.3f} dur={m[2]['dur']:.2f}")
                    S["data"][m[1]] = m[2]
                    pb["value"] = 1.0
                    d = m[2]
                    stat_v.set(f"Разобран оригинал: кровать {d['beds']}, объектов {d['nch'] - d['beds']}, "
                               f"{fmt_time(d['dur'])}. Дальше — «2. Обработать»: туда встанет русская речь "
                               "из озвучки, слушать — «Звук: после ИИ»" +
                               (". DTS:X: объекты раскрыты экспериментальным декодером (dtsx-decode)" if d.get("dtsx") else ""))
                    show(m[1])
                elif m[0] == "err":
                    stat_v.set(m[1])
                    if m[1] != "Остановлено.":
                        messagebox.showerror("Карта Atmos", m[1][-1500:], parent=root)
                elif m[0] == "log":
                    logw.insert("end", m[1] + "\n")
                    logw.see("end")
                elif m[0] == "ai_done":
                    d_ = S["data"].get(m[1])
                    if d_ is not None:
                        d_["ai"] = m[2]
                        rg = m[2]["regions"]
                        stat_v.set("ИИ готов — сейчас звучит «после ИИ»" +
                                   (f"; своей речи вне центра — {len(rg)} мест (в журнале)" if rg else ""))
                        mode_v.set("ai")
                        if S["cur"] == m[1]:
                            set_play(False)
                            S["snd"] = "after"; snd_cb.current([k for k, _ in SNDS].index("after"))
                            view_v.set("after")
                            S["mode"], S["t"] = "seg", 0.0
                            load_for_mode()
                            draw_heat(); draw()
                            set_play(True)
                            if m[2].get("program"):
                                messagebox.showinfo(
                                    "Карта Atmos — готово",
                                    "Сейчас играет то, что сделает программа: «после ИИ» — русская дорожка, "
                                    "собранная так же, как в сэмпле и фильме (без DME).\n\n"
                                    "«Показать: До / После ИИ» — объекты оригинала и русской дорожки на одних и тех же "
                                    "местах. Раскраска «ИИ» — где и насколько программа изменила звук.\n\n"
                                    "В списке «Звук»: «дорожка фильма» — оригинал, «до — 7.1 из объектов», "
                                    "«после ИИ», «что убрано» — разница до и после.", parent=root)
                            else:
                              messagebox.showinfo(
                                "Карта Atmos — готово",
                                "Сейчас играет результат: видео фильма и звук «после ИИ»"
                                + (" — русская речь в центре, " if m[2].get("center") else " — ")
                                + "эхо английской речи убрано.\n\n"
                                "Под видео, в списке «Звук», можно переключить:\n"
                                "• «дорожка фильма» — оригинал, как был;\n"
                                "• «до — 7.1 из объектов» — оригинал, сведённый так же, как результат (сравнивать с ним);\n"
                                "• «что убрано» — только то, что вычел ИИ;\n"
                                "• «своя речь каналов» — рация, ТВ, что ИИ оставил.\n\n"
                                "«Сохранить звук…» — выбранный звук в файл FLAC 7.1. Это проба на фрагменте; "
                                "готовый фильм с Atmos собирает основная программа.", parent=root)
                elif m[0] in ("spk_ok", "spk_err"):
                    S.setdefault("spk_run", set()).discard(m[1])
                    if S.get("spk_job") == m[1]:
                        S["spk_job"] = None
                    if m[0] == "spk_err":
                        stat_v.set(f"Звук колонок не собран: {m[2]}")
                        act_log("карта Atmos", f"звук колонок не собран: {m[2]}")
                        S["spk"], S["spk_resume"] = None, False
                        spk_sync()
                        load_for_mode()
                        draw()
                    elif (S.get("spk") is not None or hp_on()) and not S.get("spk_job"):
                        was = bool(S.get("spk_resume"))
                        S["spk_resume"] = False
                        set_play(False)
                        load_for_mode()
                        if was:
                            set_play(True)
                elif m[0] in ("hp_ok", "hp_err"):
                    if m[0] == "hp_err":
                        hp_v.set(False)
                        stat_v.set(f"HRTF не скачан: {m[1]}")
                        act_log("карта Atmos", f"HRTF не скачан: {m[1]}")
                    else:
                        stat_v.set("HRTF скачан — наушники 3D")
                        set_spk(S.get("spk"), force=True)
                elif m[0] == "inst_done":
                    upd_ai()
                    ti = m[1]
                    if ti:
                        ai_v.set(f"Готов: PyTorch {ti[0]}, " + (f"видеокарта {ti[2]}" if ti[1] else "процессор"))
                elif m[0] == "free":
                    S["busy"] = False
                    b_go.configure(state="normal"); b_stop.configure(state="disabled")
                    try: b_prog.configure(state="normal")
                    except Exception: pass
        except queue.Empty:
            pass
        spin_tick()
        tick()
        root.after(40, pump)

    def show(key, keep_t=False):
        S["dbg_until"] = time.time() + 30
        dbg(f"show key={key}")
        set_play(False)
        S["cur"], S["mode"] = key, "seg"
        S["solo"] = None
        S["spk"], S["spk_resume"], S["spk_job"] = None, False, None
        spk_sync()
        obj_fill()
        if not keep_t:
            S["t"] = 0.0
        if not S["data"][key].get("ai"):
            S["snd"] = "film"; snd_cb.current(0); view_v.set("before")
        mode_lbl_v.set("Разобранный фрагмент")
        load_for_mode()
        draw_heat(); draw(); draw_ft()
        ph_note()

    def view_d():
        d = S["data"][S["cur"]]
        if view_v.get() == "after" and d.get("ai"):
            return d["ai"]["after"], d
        return d, d

    def ai_rel(base, f, k):
        ai = base.get("ai")
        if not ai:
            return -120.0, -120.0, -120.0
        f = min(f, len(ai["echo_db"]) - 1)
        lv = float(base["lev"][f, k])
        return (float(ai["echo_db"][f, k]) - lv, float(ai["own_db"][f, k]) - lv, float(ai["cen_db"][f, k]) - lv)

    def col_of(d, base, f, k, db, z, sim):
        md = mode_v.get()
        if md == "ai" and base.get("ai"):
            e_, o_, c_ = ai_rel(base, f, k)
            return av_shade(av_rgb_ai(max(e_, c_), o_), db)
        if md == "sim":
            return av_shade(av_rgb_sim(sim), db)
        return av_shade(av_rgb_height(z), db)

    def ph_draw(cv, x, y0, y1, tag):
        cv.delete(tag)
        wh_ = R3_C["ray"]
        cv.create_line(x, y0, x, y1, fill=R3_C["ph_edge"], width=max(2, sp(4)), tags=tag)
        cv.create_line(x, y0, x, y1, fill=wh_, width=max(1, sp(2)), tags=tag)
        hw_ = sp(10) / 2
        cv.create_polygon(x - hw_, y0, x + hw_, y0, x, y0 + sp(6), fill=wh_, outline=R3_C["ph_edge"],
                          width=max(1, sp(1)), tags=tag)

    def draw_ft():
        cv_ft.delete("all")
        W = max(sp(300), cv_ft.winfo_width())
        x0, x1, y0, y1 = sp(8), W - sp(8), sp(18), sp(30)
        r_ = sp(3)
        cv_ft.create_polygon(x0 + r_, y0, x1 - r_, y0, x1, y0, x1, y0 + r_, x1, y1 - r_, x1, y1, x1 - r_, y1,
                             x0 + r_, y1, x0, y1, x0, y1 - r_, x0, y0 + r_, x0, y0, smooth=True, fill=FIELD,
                             outline="")
        fd = S["fdur"]
        prim_upd()
        if not fd:
            cv_ft.create_text(W / 2, (y0 + y1) / 2, text="шкала фильма появится после открытия файла", fill=MUT,
                              font="AD.Small")
            return
        X = lambda t: x0 + (x1 - x0) * max(0.0, min(1.0, t / fd))
        for i in range(1, 24):
            xx = x0 + (x1 - x0) * i / 24
            cv_ft.create_line(xx, y1 - sp(3), xx, y1, fill=BORDER, width=max(1, sp(1)))
        tr_ = cur_track()
        for k_ in S["data"]:
            dd = S["data"][k_]
            if dd.get("idx") != (tr_["index"] if tr_ else None):
                continue
            xa_ = X(dd["start"])
            cv_ft.create_rectangle(xa_, y0 + sp(2), max(X(dd["start"] + dd["dur"]), xa_ + sp(2)), y1 - sp(2),
                                   fill=R3_C["piece"] if k_ != S["cur"] else PAL["ACC_P"], outline="")
        try:
            a_ = parse_t(start_v.get()); L_ = float(len_v.get())
        except Exception:
            a_, L_ = 0.0, 0.0
        xa, xb = X(a_), X(a_ + L_)
        cv_ft.create_rectangle(xa, y0 - sp(1), max(xb, xa + sp(2)), y1 + sp(1), fill=ACC, outline=PAL["ACC_H"],
                               width=max(1, sp(1)))
        tp = S["ft"] if S["mode"] == "browse" else ((S["data"][S["cur"]]["start"] + S["t"]) if S["cur"] else 0.0)
        ph_draw(cv_ft, X(tp), y0 - sp(6), y1 + sp(4), "ph")
        F_ = tkfont.nametofont("AD.Caption")
        t0_, t1_ = "0:00:00", fmt_time(fd)[:-3]
        tc_ = f"{fmt_time(a_)[:-3]} – {fmt_time(a_ + L_)[:-3]}"
        wc_ = F_.measure(tc_)
        xc_ = min(max((xa + xb) / 2, x0 + wc_ / 2), x1 - wc_ / 2)
        if xc_ - wc_ / 2 > x0 + F_.measure(t0_) + sp(8):
            cv_ft.create_text(x0, sp(1), anchor="nw", text=t0_, fill=MUT, font="AD.Caption")
        if xc_ + wc_ / 2 < x1 - F_.measure(t1_) - sp(8):
            cv_ft.create_text(x1, sp(1), anchor="ne", text=t1_, fill=MUT, font="AD.Caption")
        cv_ft.create_text(xc_, sp(1), anchor="n", fill=PAL["TXT_HEAD"], font="AD.Caption", text=tc_)
        if S["mode"] == "browse":
            time_v.set(fmt_time(tp))

    def piece_at(t_):
        tr = cur_track()
        idx = tr["index"] if tr else None
        ks = [k for k, d in S["data"].items() if d.get("idx") == idx and d["start"] <= t_ < d["start"] + d["dur"]]
        return S["cur"] if S["cur"] in ks else (ks[-1] if ks else None)

    def browse_map():
        k = piece_at(S["ft"])
        if k is None:
            return
        if k != S["cur"]:
            S["cur"] = k
            draw_heat()
        S["t"] = S["ft"] - S["data"][k]["start"]
        draw()

    def on_ft(e):
        dbg(f"шкала фильма x={e.x}")
        if not S["fdur"]:
            return
        W = max(sp(300), cv_ft.winfo_width())
        t_ = max(0.0, min(S["fdur"], (e.x - sp(8)) / max(1, W - 2 * sp(8)) * S["fdur"]))
        k = piece_at(t_)
        if k is not None:
            d = S["data"][k]
            if S["mode"] == "seg" and S["cur"] == k:
                seek(t_ - d["start"])
                return
            was = S["playing"]
            set_play(False)
            S["cur"], S["mode"], S["t"] = k, "seg", t_ - d["start"]
            if not d.get("ai"):
                S["snd"] = "film"; snd_cb.current(0); view_v.set("before")
            mode_lbl_v.set("Разобранный фрагмент")
            load_for_mode()
            draw_heat(); draw(); draw_ft()
            if was:
                set_play(True)
            return
        if S["mode"] != "browse":
            set_play(False)
            S["mode"] = "browse"
            mode_lbl_v.set("Выбор фрагмента")
            S["ft"] = max(0.0, min(S["fdur"], t_))
            load_for_mode()
        seek(t_)
    cv_ft.bind("<Button-1>", on_ft)
    cv_ft.bind("<B1-Motion>", on_ft)
    cv_ft.bind("<Configure>", lambda e: draw_ft())

    def heat_rows(d):
        mx = d["lev"].max(0)
        return [k for k in range(d["nch"]) if mx[k] > AV_FLOOR]

    def draw_heat():
        cv_hm.delete("all")
        W_, H_ = max(sp(200), cv_hm.winfo_width()), S["hmh"]
        if not S["cur"]:
            cv_hm.create_text(W_ / 2, H_ / 2, text="Лента каналов появится после «1. Разобрать фрагмент»",
                              fill=MUT, font="AD.Small", width=max(sp(160), W_ - sp(24)), justify="center")
            return
        d, base = view_d()
        rows = heat_rows(base)
        nr = len(rows)
        Wd = max(sp(200), cv_hm.winfo_width() - LBLW - sp(6))
        RUL = sp(18)
        Y0 = RUL + max(1, sp(1))
        rh = max(max(3, sp(3)), min(sp(12), (H_ - Y0 - sp(2)) // max(1, nr)))
        nf, dur = d["nf"], d["dur"]
        F_ = tkfont.nametofont("AD.Caption")
        cv_hm.create_rectangle(0, 0, W_, RUL, fill=R3_C["ruler"], outline="")
        t_a, t_b = base["start"], base["start"] + base["dur"]
        pxs = Wd / max(1e-6, dur)
        lw_ = F_.measure("0:00:00")
        N_ = next((n_ for n_ in (1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 1800, 3600)
                   if n_ * pxs >= max(sp(48), (lw_ + sp(12)) / 2)), 3600)
        s_a, s_b = fmt_time(t_a)[:-3], fmt_time(t_b)[:-3]
        cv_hm.create_text(LBLW, RUL / 2, anchor="w", fill=MUT, font=F_, text=s_a)
        cv_hm.create_text(LBLW + Wd, RUL / 2, anchor="e", fill=MUT, font=F_, text=s_b)
        xa_lim, xb_lim = LBLW + F_.measure(s_a) + sp(8), LBLW + Wd - F_.measure(s_b) - sp(8)
        n0_ = int(math.ceil(t_a / N_ - 1e-9))
        for n_ in range(n0_, int(math.floor(t_b / N_ + 1e-9)) + 1):
            x_ = LBLW + (n_ * N_ - t_a) * pxs
            cv_hm.create_line(x_, RUL - sp(6), x_, RUL, fill=BORDER, width=max(1, sp(1)))
            if n_ % 2 == 0:
                lab_ = fmt_time(n_ * N_)[:-3]
                xl_ = x_ + sp(3)
                if xl_ > xa_lim and xl_ + F_.measure(lab_) < xb_lim:
                    cv_hm.create_text(xl_, RUL / 2, anchor="w", fill=MUT, font=F_, text=lab_)
        if not nr:
            S["hm_w"] = Wd
            return
        cols = np.minimum((np.arange(Wd) * nf / Wd).astype(int), nf - 1)
        LV = d["lev"][:, rows]
        L = (np.maximum.reduceat(LV, cols, axis=0) if nf > Wd else LV[cols]).T
        Z = np.nan_to_num(d["pos"][cols][:, rows, 2]).T
        if len(d["sim"]):
            wi = np.clip(((np.arange(Wd) * dur / Wd) / AV_STEP).astype(int), 0, len(d["sim"]) - 1)
            SM = d["sim"][wi][:, rows].T
        else:
            SM = np.zeros_like(L)
        on = L > AV_FLOOR
        md = mode_v.get()
        ai = base.get("ai")
        key = np.clip(np.round(L), -250, 5).astype(np.int64) + 256
        if md == "ai" and ai:
            fa = np.minimum(cols, len(ai["echo_db"]) - 1)
            lb = base["lev"][cols][:, rows]
            e_ = np.maximum(ai["echo_db"][fa][:, rows], ai["cen_db"][fa][:, rows]) - lb
            o_ = ai["own_db"][fa][:, rows] - lb
            for v_ in (e_, o_):
                key = key * 256 + (np.clip(np.round(np.nan_to_num(v_.T, nan=-120.0)), -127, 128).astype(np.int64) + 127)
        elif md == "sim":
            key = key * 64 + np.clip(np.round(SM * 32), 0, 63).astype(np.int64)
        else:
            key = key * 128 + np.clip(np.round(Z * 32), -32, 64).astype(np.int64) + 32
        sel = np.flatnonzero(on.ravel())
        RGB = np.zeros((nr, Wd, 3), np.float32)
        bgs = np.array([[int(R3_C[c_][i_:i_ + 2], 16) for i_ in (1, 3, 5)] for c_ in ("rib_a", "rib_b")], np.float32)
        BG = bgs[np.arange(nr) % 2]
        RGB[:] = BG[:, None, :]
        if len(sel):
            uk, first, inv = np.unique(key.ravel()[sel], return_index=True, return_inverse=True)
            lut = np.empty((len(uk), 3), np.float32)
            for j_, i_ in enumerate(sel[first]):
                n_, c_ = divmod(int(i_), Wd)
                lut[j_] = col_of(d, base, int(cols[c_]), rows[n_], float(L[n_, c_]), float(Z[n_, c_]),
                                 float(SM[n_, c_]))
            RGB.reshape(-1, 3)[sel] = np.clip(lut[inv.ravel()], 0, 255)
        img = np.empty((nr, rh, Wd, 3), np.uint8)
        BGc = BG[:, None, :]
        if rh >= sp(6):
            amp = np.where(on, (rh - 2) * (0.2 + 0.8 * np.clip((L - AV_FLOOR) / (-AV_FLOOR - 6), 0.0, 1.0)), 0.0)
            half = (amp / 2 + 0.5).astype(np.float32)
            DR = RGB - BGc
            for y_ in range((rh + 1) // 2):
                cov = np.clip(half - abs(y_ + 0.5 - rh / 2), 0.0, 1.0)
                img[:, y_] = img[:, rh - 1 - y_] = BGc + DR * cov[:, :, None]
        else:
            img[:, :rh - 1] = RGB[:, None]
            img[:, rh - 1] = BGc
        img = img.reshape(nr * rh, Wd, 3)
        pic = tk.PhotoImage(master=cv_hm)
        try:
            pic.configure(data=b"P6\n%d %d\n255\n" % (Wd, nr * rh) + img.tobytes(), format="ppm")
        except Exception:
            import base64
            pic.configure(data=base64.b64encode(r3_png(img)), format="png")
        S["hm"] = pic
        cv_hm.create_image(LBLW, Y0, image=pic, anchor="nw")
        kinds = [base["kinds"][k] == "bed" for k in rows]
        for n_ in range(1, nr):
            if kinds[n_ - 1] and not kinds[n_]:
                cv_hm.create_line(0, Y0 + n_ * rh, W_, Y0 + n_ * rh, fill=R3_C["rib_sep"], width=max(1, sp(1)))
                break
        lstep = max(1, int(math.ceil(F_.metrics("linespace") * 0.85 / rh)))
        ic_ = min(sp(8), max(3, rh * lstep - 2))
        for n_, k in enumerate(rows):
            if n_ % lstep:
                continue
            nm = base["names"][k]
            bed = base["kinds"][k] == "bed"
            lab = AV_BED_RU.get(nm, nm) if bed else f"об {nm}"
            zs_ = d["pos"][:, k, 2][(d["lev"][:, k] > AV_FLOOR) & np.isfinite(d["pos"][:, k, 2])]
            c_ = _hx(av_rgb_height(float(np.median(zs_)) if len(zs_) else 0.0))
            yc_ = Y0 + n_ * rh + rh / 2
            mk_ = cv_hm.create_rectangle if bed else cv_hm.create_oval
            mk_(sp(6), yc_ - ic_ / 2, sp(6) + ic_, yc_ + ic_ / 2, fill=c_, outline="")
            cv_hm.create_text(sp(6) + sp(8) + sp(5), yc_, text=lab, anchor="w", fill=MUT, font=F_)
        if ai and md == "ai":
            for f0, f1, k, ru_here in ai["regions"]:
                if k not in rows:
                    continue
                y_ = Y0 + rows.index(k) * rh
                c_ = PAL["OK"] if ru_here else (PAL["WARN"] if ru_here is False else TXT)
                cv_hm.create_rectangle(LBLW + f0 / nf * Wd, y_, LBLW + f1 / nf * Wd, y_ + rh - 1, outline=c_,
                                       width=max(1, sp(1)))
        S["hm_w"] = Wd

    def on_hm_click(e):
        if not S["cur"] or not S.get("hm_w"):
            return
        if S["mode"] != "seg":
            show(S["cur"], keep_t=True)
        seek((e.x - LBLW) / S["hm_w"] * S["data"][S["cur"]]["dur"])
    cv_hm.bind("<Button-1>", on_hm_click)
    cv_hm.bind("<B1-Motion>", on_hm_click)

    def on_hm_cfg(e):
        h_ = max(sp(24), int(e.height))
        if h_ != S["hmh"] or e.width != S.get("hm_cw"):
            S["hmh"], S["hm_cw"] = h_, e.width
            if not S.get("hm_job"):
                S["hm_job"] = root.after_idle(hm_redraw)

    def hm_redraw():
        S["hm_job"] = None
        draw_heat()
        if S["cur"]:
            draw()
    cv_hm.bind("<Configure>", on_hm_cfg)

    def room_srcs():
        if not S["cur"] or S["cur"] not in S["data"]:
            return [], None
        d, base = view_d()
        t = S["t"]
        f = int(min(d["nf"] - 1, max(0, t / AV_FR)))
        wi = int(min(max(0, len(d["sim"]) - 1), max(0, (t - AV_WIN / 2) / AV_STEP))) if len(d["sim"]) else None
        lev = d["lev"][f]
        solo = S.get("solo")
        tr_on = trail_v.get()
        ph_on = ph_v.get()
        out = []
        for k in range(d["nch"]):
            db = float(lev[k])
            p = d["pos"][f, k]
            if db < AV_FLOOR or not np.isfinite(p).all():
                continue
            sm = float(d["sim"][wi, k]) if wi is not None else 0.0
            bed = d["kinds"][k] == "bed"
            nm = d["names"][k]
            tr = None
            if tr_on and not bed:
                tr = d["pos"][max(0, f - int(0.9 / AV_FR)):f + 1:2, k]
                tr = tr[np.isfinite(tr).all(1)]
            out.append({"key": k, "name": nm, "label": AV_BED_RU.get(nm, nm) if bed else nm, "bed": bed, "p": p,
                        "db": db, "rgb": col_of(d, base, f, k, db, float(p[2]), sm), "cen": bool(d["cen"][f, k]),
                        "solo": k == solo, "trail": tr, **(ph_src(d, wi, k) if ph_on else {})})
        return out, (d, base, f, wi, lev)

    def ph_src(d, wi, k):
        deg, c_ = av_ph_at(d, wi, k)
        cl = av_ph_class(deg, c_)
        return {"ph_rgb": None if cl == "na" else AV_PH_RGB[cl], "note": av_ph_text(deg, c_)}

    def draw_room():
        srcs, _ctx = room_srcs()
        room.draw_dyn(srcs)
        if not S["cur"]:
            cv_room.create_text(cv_room.winfo_width() / 2, cv_room.winfo_height() - sp(14), anchor="s", tags="dyn",
                                fill=MUT, font="AD.Body", width=max(sp(200), cv_room.winfo_width() - sp(40)),
                                justify="center",
                                text="Откройте фильм с Dolby Atmos — TrueHD или DD+, с DTS:X (или мастер .atmos), отметьте фрагмент на шкале "
                                     "и нажмите «1. Разобрать фрагмент» — в комнате появятся объекты")
        return _ctx

    F_LST = tkfont.nametofont("AD.Small")
    F_NUM = tkfont.nametofont("AD.Mono")

    def lst_icon(nm, bed, yc, col, tags):
        XI, ic, icw = sp(12), sp(10) / 2.0, max(1, sp(2))
        if not bed:
            return cv_lst.create_oval(XI, yc - ic, XI + 2 * ic, yc + ic, fill=col, outline="", tags=tags), "fill"
        r_, x0_, y0_, x1_, y1_ = max(1, sp(2)), XI, yc - ic, XI + 2 * ic, yc + ic
        top_ = R3_SPK.get(nm, (0, 0, 0))[2] > 0.5
        if top_:
            x0_, y0_, x1_, y1_ = x0_ + icw / 2, y0_ + icw / 2, x1_ - icw / 2, y1_ - icw / 2
        return cv_lst.create_polygon(
            x0_ + r_, y0_, x1_ - r_, y0_, x1_, y0_, x1_, y0_ + r_, x1_, y1_ - r_, x1_, y1_, x1_ - r_, y1_, x0_ + r_, y1_,
            x0_, y1_, x0_, y1_ - r_, x0_, y0_ + r_, x0_, y0_, smooth=True, fill="" if top_ else col,
            outline=col if top_ else "", width=icw if top_ else 1, tags=tags), "outline" if top_ else "fill"

    def lst_ring(yc, rgb, tags, state="normal"):
        XI, ic = sp(12), sp(10) / 2.0
        g_ = ic + max(2, sp(3))
        return cv_lst.create_oval(XI + ic - g_, yc - g_, XI + ic + g_, yc + g_, outline=_hx(rgb) if rgb else "",
                                  width=max(1, sp(2)), tags=tags, state=state if rgb else "hidden")

    def lst_fixed(ctx, G, tail_of, Wl, Hl):
        d, base, f, wi, lev = ctx
        n = int(d["nch"])
        ls = F_LST.metrics("linespace")
        rh = max(ls + sp(2), min(ls + sp(8), (Hl - G["hh"]) // max(1, n)))
        nv = max(1, min(n, int((Hl - G["hh"]) // rh)))
        off = S["lst_off"] = max(0, min(n - nv, S.get("lst_off", 0)))
        want = _hd.winfo_reqheight() + G["hh"] + n * (ls + sp(2)) + sp(8)
        if want != S.get("lst_need"):
            S["lst_need"] = want
            root.after_idle(sside.refresh)
        need = nv < n
        if need != bool(lst_sb.winfo_manager()):
            if need:
                lst_sb.pack(side="right", fill="y", before=cv_lst)
            else:
                lst_sb.pack_forget()
        key = (S["cur"], G["key"], Hl, rh, nv, off, S.get("solo"), tuple(d["names"]), tuple(d["kinds"]), ph_v.get())
        F = S.get("lst_fix")
        xb, bw, bh = G["xb"], G["bw"], max(2, sp(6))
        DIS_ = PAL["DIS"]
        if not F or F["key"] != key:
            cv_lst.delete("dyn", "hov", "fix")
            S["lst_rows"], S["lst_hov"] = [], None
            F = S["lst_fix"] = {"key": key, "n": n, "nv": nv, "rows": []}
            for x_, an_, tx_ in ((sp(30), "w", "имя"), (xb, "w", "уровень"), (G["x_db"], "e", "дБ")) + \
                    (((G["x_det"], "w", G["det_h"]),) if G["det"] else ()):
                cv_lst.create_text(x_, G["hh"] / 2, anchor=an_, fill=DIS_, font="AD.Caption", tags="fix", text=tx_)
            y = G["hh"]
            for k in range(off, off + nv):
                yc, solo = y + rh / 2, k == S.get("solo")
                if solo:
                    cv_lst.create_rectangle(0, y, Wl, y + rh, fill=R3_C["row_solo"], outline="", tags="fix")
                    cv_lst.create_rectangle(0, y, sp(3), y + rh, fill=PAL["ACC_H"], outline="", tags="fix")
                ic_, opt_ = lst_icon(d["names"][k], d["kinds"][k] == "bed", yc, DIS_, "fix")
                cv_lst.create_line(xb + bh / 2, yc, xb + bw - bh / 2, yc, width=bh, fill=R3_C["track"],
                                   capstyle="round", tags="fix")
                tx_ = lambda x_, an_, fn_: cv_lst.create_text(x_, yc, anchor=an_, fill=DIS_, font=fn_, tags="fix")
                F["rows"].append({"k": k, "yc": yc, "solo": solo, "icon": ic_, "opt": opt_, "was": {},
                                  "ring": lst_ring(yc, None, "fix") if ph_v.get() else None,
                                  "name": tx_(sp(30), "w", F_LST), "db": tx_(G["x_db"], "e", F_NUM),
                                  "det": tx_(G["x_det"], "w", F_NUM) if G["det"] else None,
                                  "bar": cv_lst.create_line(xb + bh / 2, yc, xb + bh / 2, yc, width=bh, fill=DIS_,
                                                            capstyle="round", tags="fix", state="hidden")})
                S["lst_rows"].append((y, y + rh, k))
                y += rh
            lst_sb.set(off / n, (off + nv) / n)
            if S.get("lst_my") is not None:
                r_ = next((r_ for r_ in S["lst_rows"] if r_[0] <= S["lst_my"] < r_[1]), None)
                S["lst_hov"] = r_
                if r_ is not None and r_[2] != S.get("solo"):
                    cv_lst.create_rectangle(0, r_[0], Wl, r_[1], fill=R3_C["row_hover"], outline="", tags="hov")
                    cv_lst.tag_lower("hov")
        rec = d["lev"][max(0, f - int(0.5 / AV_FR)):f + 1].max(0)

        def put(w_, what, val, opt):
            if w_["was"].get((what, opt)) != val:
                w_["was"][(what, opt)] = val
                cv_lst.itemconfigure(w_[what], **{opt: val})
        md, ai_m = G["key"][1], G["key"][2]
        ph_on = ph_v.get()
        pos, cen = d["pos"][f], d["cen"][f]
        num = not S["playing"] or F.get("num") != f // 6
        F["num"] = f // 6
        for w_ in F["rows"]:
            k = w_["k"]
            db_, on = float(lev[k]), bool(rec[k] > AV_FLOOR)
            sg = (pos[k].tobytes(), bool(cen[k]), on, f if ai_m else wi if md != "level" or ph_on else 0)
            if num and w_.get("sg") != sg:
                w_["sg"] = sg
                nm = d["names"][k]
                sm = float(d["sim"][wi, k]) if wi is not None else 0.0
                w_["col"] = _hx(col_of(d, base, f, k, 0.0, float(np.nan_to_num(pos[k][2])), sm)) if on else DIS_
                put(w_, "icon", w_["col"], w_["opt"])
                if w_["ring"] is not None:
                    rc_ = ph_src(d, wi, k)["ph_rgb"] if on else None
                    put(w_, "ring", "normal" if rc_ else "hidden", "state")
                    if rc_:
                        put(w_, "ring", _hx(rc_), "outline")
                put(w_, "name", (AV_BED_RU.get(nm, nm) if d["kinds"][k] == "bed" else f"объект {nm}") +
                    (" ц" if cen[k] else ""), "text")
                put(w_, "name", "white" if w_["solo"] else TXT if on else DIS_, "fill")
                put(w_, "db", TXT if on else DIS_, "fill")
                if w_["det"] is not None:
                    put(w_, "det", tail_of(k, sm), "text")
                    put(w_, "det", MUT if on else DIS_, "fill")
            if num:
                put(w_, "db", f"{db_:.0f}".replace("-", "\u2212") if db_ > AV_FLOOR else "\u2014", "text")
            x1_ = round(xb + bh / 2 + (bw - bh) * _lev_t(db_)) if db_ > AV_FLOOR else None
            put(w_, "bar", "hidden" if x1_ is None else "normal", "state")
            if x1_ is not None:
                put(w_, "bar", w_["col"], "fill")
                if w_["was"].get("x") != x1_:
                    w_["was"]["x"] = x1_
                    cv_lst.coords(w_["bar"], xb + bh / 2, w_["yc"], x1_ + 0.01, w_["yc"])

    def draw():
        ctx = draw_room()
        pin = bool(ctx) and pin_v.get()
        if not pin:
            cv_lst.delete("dyn", "hov", "fix")
            S["lst_rows"] = []
            S["lst_hov"] = S["lst_fix"] = None
            if lst_sb.winfo_manager():
                lst_sb.pack_forget()
        if not ctx:
            return
        d, base, f, wi, lev = ctx
        t = S["t"]
        if S["mode"] == "seg":
            time_v.set(fmt_time(base["start"] + t))
        md = mode_v.get()
        ai_m = md == "ai" and bool(base.get("ai"))
        Wl, Hl = max(sp(120), cv_lst.winfo_width()), max(sp(40), cv_lst.winfo_height())
        gk_ = (Wl, md, ai_m)
        G = S.get("lst_geo")
        if not G or G["key"] != gk_:
            F_CAP = tkfont.nametofont("AD.Caption")
            xb_ = sp(30) + F_LST.measure("объект 00 ц") + sp(8)
            bw_ = int(min(sp(96), max(sp(48), 0.2 * Wl)))
            det_h = "эхо / своя / центр" if ai_m else ("похоже, задержка" if md == "sim" else "x y z")
            det_t = "+000 +000 +000" if ai_m else ("100%  200 мс" if md == "sim" else "+0.0 +0.0 +0.0")
            x_det = xb_ + bw_ + sp(32) + sp(10)
            G = S["lst_geo"] = {"key": gk_, "xb": xb_, "bw": bw_, "x_db": xb_ + bw_ + sp(32), "x_det": x_det,
                                "det": x_det + max(F_NUM.measure(det_t), F_CAP.measure(det_h)) <= Wl - sp(8),
                                "det_h": det_h, "hh": F_CAP.metrics("linespace") + sp(8)}
        xb, bw, x_db, x_det, det = G["xb"], G["bw"], G["x_db"], G["x_det"], G["det"]

        def tail_of(k, sm):
            if ai_m:
                fm = lambda v: f"{v:+4.0f}" if v > -60 else "   —"
                return " ".join(fm(v_) for v_ in ai_rel(base, f, k))
            if md == "sim":
                return f"{int(sm * 100):3d}%  {int(float(d['lag'][wi, k]) if wi is not None else 0.0):3d} мс"
            return " ".join(f"{v:+.1f}" if np.isfinite(v) else "  —" for v in d["pos"][f, k])
        if pin:
            lst_fixed(ctx, G, tail_of, Wl, Hl)
            draw_rest(d, t)
            return
        rh = F_LST.metrics("linespace") + sp(8)
        bh = max(2, sp(6))
        XN = sp(30)
        DIS_ = PAL["DIS"]
        for x_, an_, tx_ in ((XN, "w", "имя"), (xb, "w", "уровень"), (x_db, "e", "дБ")) + \
                (((x_det, "w", G["det_h"]),) if det else ()):
            cv_lst.create_text(x_, G["hh"] / 2, anchor=an_, fill=DIS_, font="AD.Caption", tags="dyn", text=tx_)
        y = G["hh"]
        my_ = S.get("lst_my")
        nrow = max(3, int((Hl - y) // rh))
        for k in [k for k in np.argsort(-lev)[:nrow] if lev[k] > AV_FLOOR]:
            k = int(k)
            p = d["pos"][f, k]
            nm = d["names"][k]
            bed = d["kinds"][k] == "bed"
            lab = (AV_BED_RU.get(nm, nm) if bed else f"объект {nm}") + (" ц" if d["cen"][f, k] else "")
            sm = float(d["sim"][wi, k]) if wi is not None else 0.0
            col = _hx(col_of(d, base, f, k, 0.0, float(np.nan_to_num(p[2])), sm))
            yc = y + rh / 2
            solo = k == S.get("solo")
            if solo:
                cv_lst.create_rectangle(0, y, Wl, y + rh, fill=R3_C["row_solo"], outline="", tags="dyn")
                cv_lst.create_rectangle(0, y, sp(3), y + rh, fill=PAL["ACC_H"], outline="", tags="dyn")
            elif my_ is not None and y <= my_ < y + rh:
                cv_lst.create_rectangle(0, y, Wl, y + rh, fill=R3_C["row_hover"], outline="", tags="hov")
                S["lst_hov"] = (y, y + rh, k)
            lst_icon(nm, bed, yc, col, "dyn")
            if ph_v.get():
                lst_ring(yc, ph_src(d, wi, k)["ph_rgb"], "dyn")
            cv_lst.create_text(XN, yc, anchor="w", fill="white" if solo else TXT, font=F_LST, tags="dyn", text=lab)
            cv_lst.create_line(xb + bh / 2, yc, xb + bw - bh / 2, yc, width=bh, fill=R3_C["track"],
                               capstyle="round", tags="dyn")
            cv_lst.create_line(xb + bh / 2, yc, xb + bh / 2 + (bw - bh) * _lev_t(float(lev[k])) + 0.01, yc, width=bh,
                               fill=col, capstyle="round", tags="dyn")
            cv_lst.create_text(x_db, yc, anchor="e", fill=TXT, font=F_NUM, tags="dyn",
                               text=f"{lev[k]:.0f}".replace("-", "\u2212"))
            if det:
                cv_lst.create_text(x_det, yc, anchor="w", fill=MUT, font=F_NUM, tags="dyn", text=tail_of(k, sm))
            S["lst_rows"].append((y, y + rh, k))
            y += rh
        cv_lst.tag_lower("hov")
        draw_rest(d, t)

    def draw_rest(d, t):
        if S.get("hm_w"):
            ph_draw(cv_hm, LBLW + t / d["dur"] * S["hm_w"], 0, S["hmh"], "ph")
        draw_ft()
    cv_lst.bind("<Configure>", lambda e: draw(), add="+")

    def spin_tick():
        if spin_v.get() and not room._drag and not room._anim:
            room.yaw = (room.yaw + 0.4 + 180.0) % 360.0 - 180.0
            room._b = None
            room.draw_static()
            if not (S["playing"] and S["mode"] == "seg"):
                draw_room()


    upd_ai()
    S["ready"] = True

    def key_ok():
        return not isinstance(root.focus_get(), (tk.Entry, ttk.Entry, tk.Spinbox))
    root.bind("<space>", lambda e: key_ok() and toggle_play())
    root.bind("<Left>", lambda e: key_ok() and seek((S["ft"] if S["mode"] == "browse" else S["t"])
                                                    - (10 if S["mode"] == "browse" else 2)))
    root.bind("<Right>", lambda e: key_ok() and seek((S["ft"] if S["mode"] == "browse" else S["t"])
                                                     + (10 if S["mode"] == "browse" else 2)))
    for sq_ in ("<f>", "<F>", "<Cyrillic_a>", "<Cyrillic_A>", "<F11>"):
        try: root.bind(sq_, lambda e: key_ok() and full_toggle())
        except Exception: pass
    for sq_ in ("<v>", "<V>", "<Cyrillic_em>", "<Cyrillic_EM>"):
        try: root.bind(sq_, lambda e: key_ok() and (scr_v.set(not scr_v.get()), room_opts()))
        except Exception: pass
    root.bind("<Escape>", lambda e: full_toggle(False))

    def on_close():
        if S.get("closing"):
            return
        try:
            if S["R"]:
                S["R"].cancel.set(); S["R"].kill()
        except Exception:
            pass
        if S["pl"]:
            try:
                v_ = S["pl"].get("volume")
                if v_ is not None:
                    settings["atmosview_volume"] = int(round(float(v_)))
            except Exception:
                pass
            try: S["pl"].close()
            except Exception: pass
        try:
            cur_ = load_settings()
            cur_["atmosview_room"] = {"layout": lay_cb.get(), "screen": scr_v.get(), "trail": trail_v.get(),
                                      "spk": spk_v.get(), "height": hgt_v.get(), "heat": heat_v.get(),
                                      "yaw": round(room.yaw, 1), "pitch": round(room.pitch, 1),
                                      "zoom": round(room.zoom, 3), "hp": bool(hp_v.get()),
                                      "keep": bool(keep_v.get()), "phase": bool(ph_v.get())}
            if settings.get("atmosview_volume") is not None:
                cur_["atmosview_volume"] = settings["atmosview_volume"]
            save_settings(cur_)
        except Exception:
            pass
        if S.get("film"):
            S["film"].close()
        S["closing"] = True
        root.withdraw()

        def wipe(left=100):
            th_ = S.get("th")
            if left > 0 and th_ is not None and th_.is_alive():
                root.after(100, wipe, left - 1)
            elif S.get("tmp") and not tmp_free(S["tmp"]) and left > 0:
                root.after(100, wipe, left - 1)
            else:
                root.destroy()
        wipe()
    root.protocol("WM_DELETE_WINDOW", on_close)
    root.after(40, pump)
    root.after(100, draw_ft)
    files_, opts_ = [], {}
    i_ = 0
    while i_ < len(argv or []):
        if argv[i_].startswith("--") and i_ + 1 < len(argv):
            opts_[argv[i_][2:]] = argv[i_ + 1]; i_ += 2
        else:
            files_.append(argv[i_]); i_ += 1

    def start_from_args():
        open_file(files_[0])
        try:
            if "track" in opts_:
                ti_ = int(opts_["track"])
                k_ = next((i for i, t in enumerate(S["tracks"]) if t["index"] == ti_), None)
                if k_ is not None:
                    trk_cb.current(k_)
            if "start" in opts_:
                start_v.set(fmt_time(float(opts_["start"]))[:-1])
                S["ft"] = float(opts_["start"])
            if "len" in opts_:
                len_v.set(str(int(round(float(opts_["len"])))))
            if opts_.get("dub"):
                di_ = int(opts_.get("dub-idx", "-1"))
                if os.path.abspath(opts_["dub"]) != os.path.abspath(files_[0]):
                    dub_other(opts_["dub"])
                k_ = next((i for i, (_, d_) in enumerate(S["dubs"])
                           if d_["idx"] == di_ and os.path.abspath(d_["src"]) == os.path.abspath(opts_["dub"])), None)
                if k_ is not None:
                    dub_cb.current(k_ + 1)
            load_for_mode()
            draw_ft()
            if S["src"]:
                stat_v.set("Отрезок выставлен — нажмите «Разобрать фрагмент»" if "start" in opts_ else
                           "Фильм открыт — укажите начало отрезка и нажмите «Разобрать фрагмент»")
        except Exception as ex:
            stat_v.set(f"Параметры из «Сэмпла» не применились: {ex}")
    if "--demo" in (argv or []):
        def demo_():
            S["src"], S["data"][("demo", 0)] = "demo.atmos", r3_demo_data()
            S["fdur"] = S["data"][("demo", 0)]["dur"]
            show(("demo", 0))
            S["playing"], S["t0"] = True, time.time() - 14.0
            stat_v.set("Проверка комнаты: придуманные объекты, звука нет")
        root.after(300, demo_)
    if files_ and os.path.isfile(files_[0]):
        root.after(250, start_from_args if opts_ else (lambda: open_file(files_[0])))
    root.mainloop()
