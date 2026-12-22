# -*- coding: utf-8 -*-


VOICE_KEYS = [("C", "Центр — русская речь"), ("SLR", "Бока SL/SR — русский голос"),
              ("BLR", "Тыл BL/BR — русский голос")]


def voice_keys_shown():
    return VOICE_KEYS if SHOW_SIDE_ECHO else [kv for kv in VOICE_KEYS if kv[0] == "C"]


def voice_gain(cfg, key):
    try:
        return float((cfg.get("voice") or {}).get(key, 0.0))
    except Exception:
        return 0.0


def _i24(buf, n, nch):
    b = np.frombuffer(bytes(buf), dtype=np.uint8).reshape(n, nch, 3).astype(np.int32)
    return ((b[:, :, 0] << 24) | (b[:, :, 1] << 16) | (b[:, :, 2] << 8)) >> 8


def _b24(v):
    q = np.clip(np.round(v), -0x800000, 0x7FFFFF).astype(np.int32)
    out = np.empty(q.shape + (3,), dtype=np.uint8)
    out[..., 0] = (q >> 16) & 255; out[..., 1] = (q >> 8) & 255; out[..., 2] = q & 255
    return out


_TW = {}


def _stft(v, NP=2048, H=512):
    from numpy.lib.stride_tricks import sliding_window_view as swv
    if NP not in _TW:
        _TW[NP] = np.hanning(NP)
    pad = np.concatenate([np.zeros(NP), v, np.zeros(NP + H)])
    return np.fft.rfft(swv(pad, NP)[::H] * _TW[NP], axis=1)


def _istft(F, n, NP=2048, H=512):
    w = _TW[NP]
    q = NP // H
    fr = (np.fft.irfft(F, NP, axis=1) * w).reshape(len(F), q, H)
    out = np.zeros((len(F) + q - 1, H))
    ws = np.zeros((len(F) + q - 1, H))
    w2 = (w * w).reshape(q, H)
    for j in range(q):
        out[j:j + len(F)] += fr[:, j, :]
        ws[j:j + len(F)] += w2[j]
    out = out.ravel() / np.maximum(ws.ravel(), 1e-8)
    return out[NP:NP + n]


def keep_weights(keep, starts, a, b, ramp=2400):
    w = np.zeros(b - a)
    i = max(bisect.bisect_right(starts, a) - 1, 0)
    while i < len(keep) and keep[i][0] < b:
        s, e = keep[i]
        lo, hi = max(s, a), min(e, b)
        if hi > lo:
            idx = np.arange(lo, hi)
            w[lo - a:hi - a] = np.clip(np.minimum((idx - s) / ramp, (e - idx) / ramp), 0, 1)
        i += 1
    return w


def speech_balance(T, src, idx, runner, progress=lambda *a: None, label=""):
    if np is None:
        return None
    info = ffprobe_json(T["ffprobe"], src)
    st = [x for x in info.get("streams", []) if x.get("codec_type") == "audio"]
    s = next((x for x in st if x.get("index") == idx), None) if idx is not None else (st[0] if st else None)
    if not s:
        return None
    nch = int(s.get("channels") or 0)
    if nch < 3:
        return None
    try:
        _, names = layout_channels(T["ffmpeg"], s.get("channel_layout"), nch)
    except Exception:
        return None
    ci = names.index("FC")
    oth = [i for i, nm in enumerate(names) if nm not in ("FC", "LFE")]
    try:
        dur = float(info.get("format", {}).get("duration") or 0)
    except Exception:
        dur = 0.0
    cmd = [T["ffmpeg"], "-v", "error", "-i", src, "-map", f"0:{s['index']}", "-ar", str(FS),
           "-c:a", "pcm_s16le", "-f", "s16le", "-"]
    p = runner.spawn(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    W = FS // 2
    fb = nch * 2
    cdb, odb, mods = [], [], []
    t, rc = 0.0, None
    try:
        while True:
            runner.check()
            raw = p.stdout.read(W * 20 * fb)
            m = len(raw) // fb
            if m < W:
                break
            m = m // W * W
            x = np.frombuffer(raw[:m * fb], dtype="<i2").reshape(m, nch).astype(np.float64) / 32768.0
            c = bandfilt(x[:, ci], 300, 3400)
            o = np.zeros(m)
            for k in oth:
                o += bandfilt(x[:, k], 300, 3400) ** 2
            cdb += list(10 * np.log10((c * c).reshape(-1, W).mean(1) + 1e-12))
            odb += list(10 * np.log10(o.reshape(-1, W).mean(1) + 1e-12))
            for j0 in range(0, m, 2 * W):
                seg = c[j0:j0 + 2 * W]
                mods += [_env_mod(seg) if len(seg) >= FS else 0.0] * (len(seg) // W)
            t += m / FS
            if dur:
                progress(min(1.0, t / dur), f"громкость речи{label} {fmt_time(t)}")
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
    if rc:
        raise RuntimeError(f"ffmpeg оборвался при чтении дорожки (код {rc}), прочитано {fmt_time(t)}")
    cdb, odb, mods = np.array(cdb), np.array(odb), np.array(mods[:len(cdb)])
    if len(cdb) < 4:
        return None
    act = (mods >= 0.35) & (cdb > -55)
    loud = odb > -70
    res = {"speech_sec": float(act.sum() * 0.5), "oth": float(np.median(odb[loud])) if loud.any() else None,
           "med": None, "low": None, "center": None, "worst": []}
    if act.sum() >= 4:
        r = (cdb - odb)[act]
        tt = np.nonzero(act)[0] * 0.5
        res.update(med=float(np.median(r)), low=float(np.mean(r < -3)), center=float(np.median(cdb[act])))
        for j in np.argsort(r):
            if r[j] >= -3 or len(res["worst"]) >= 5:
                break
            if all(abs(tt[j] - w_[0]) > 30 for w_ in res["worst"]):
                res["worst"].append((float(tt[j]), float(r[j])))
    return res


def balance_text(b):
    if not b or b.get("med") is None:
        return "речи в центре почти нет — громкость не оценить"
    return (f"речь {b['speech_sec']:.0f} с: {'громче' if b['med'] >= 0 else 'тише'} фона на {abs(b['med']):.1f} дБ "
            f"(медиана), тише фона {b['low'] * 100:.0f} % времени")


def speech_verdict(new, ref=None):
    if not new or new.get("med") is None:
        return None, 0.0
    want = 3.0
    if ref and ref.get("med") is not None:
        want = ref["med"]
        d = new["med"] - ref["med"]
        if d < -2.5:
            add = round(min(9.0, -d) * 2) / 2
            return (f"русская речь тише, чем английская в оригинале, на {-d:.1f} дБ относительно фона — "
                    f"«Громкость речи…» → «Центр» +{add:g} дБ"), add
    if new["low"] > 0.4 or new["med"] < 0:
        add = round(min(9.0, max(1.0, want - new["med"])) * 2) / 2
        w_ = ", ".join(f"{fmt_time(t)[:-3]} ({d:+.0f} дБ)" for t, d in new["worst"][:3])
        return (f"речь тонет в эффектах ({new['low'] * 100:.0f} % времени); тише всего: {w_} — "
                f"«Громкость речи…» → «Центр» +{add:g} дБ"), add
    return None, 0.0











POOR_WIN = 8.0
POOR_NWIN = 20
POOR_NFFT = 2048









POOR_BAND = 5.0
POOR_BAND_HARD = 20.0
POOR_HISS = 15.0
POOR_QUIET = -2.0

POOR_EXACT = 0.1
POOR_SIGNS = 3
POOR_TITLE = re.compile(r"\bVHS\b|\bВХС\b|кассет", re.I)


def _poor_stream(T, src, idx):
    info = ffprobe_json(T["ffprobe"], src)
    st = [x for x in info.get("streams", []) if x.get("codec_type") == "audio"]
    s = next((x for x in st if x.get("index") == idx), None) if idx is not None else (st[0] if st else None)
    if not s:
        return None
    nch = int(s.get("channels") or 0)
    try:
        names = layout_channels(T["ffmpeg"], s.get("channel_layout"), nch)[1]
    except Exception:
        names = ["FL", "FR"] if nch == 2 else (["FC"] if nch == 1 else [f"c{k}" for k in range(nch)])
    return (s["index"] if idx is not None else None), names


def _poor_read(T, src, idx, nch, t0, L, runner):
    cmd = [T["ffmpeg"], "-v", "error", "-ss", f"{t0:.3f}", "-i", src, "-t", f"{L:.3f}"] + \
          (["-map", f"0:{idx}"] if idx is not None else ["-map", "0:a:0"]) + \
          ["-ar", "48000", "-c:a", "pcm_f32le", "-f", "f32le", "-"]
    p = runner.spawn(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        raw = p.stdout.read()
        try:
            p.wait(timeout=60)
        except subprocess.TimeoutExpired:
            pass
    finally:
        try:
            p.kill()
        except Exception:
            pass
        runner.release(p)
    if runner.killed_by_stop(p):
        raise Cancelled()
    m = len(raw) // (4 * nch)
    return np.frombuffer(raw[:m * 4 * nch], dtype="<f4").reshape(m, nch)


def _poor_frames(x, names):
    N = POOR_NFFT
    keep = [k for k, nm in enumerate(names) if nm != "LFE"] or list(range(x.shape[1]))
    nf = len(x) // N
    if nf < 1:
        return None
    w = np.hanning(N).astype(np.float32)
    P = np.zeros((nf, N // 2 + 1))
    for k in keep:
        X = np.fft.rfft(x[:nf * N, k].reshape(nf, N) * w, axis=1)
        P += X.real ** 2 + X.imag ** 2
    f = np.fft.rfftfreq(N, 1 / 48000)
    band = lambda lo, hi: P[:, (f >= lo) & (f < hi)].sum(1)
    return {"all": band(100, 20000), "mid": band(2000, 8000), "top": band(13000, 16000), "air": band(16500, 20000),
            "hiss": band(3000, 10000)}


def _poor_speech(x, names):
    if "FC" not in names or len(x) < 48000:
        return []
    ci = names.index("FC")
    oth = [k for k, nm in enumerate(names) if nm not in ("FC", "LFE")]
    if not oth:
        return []
    def bp(v):
        n = len(v)
        X = np.fft.rfft(np.asarray(v, np.float64))
        fr = np.fft.rfftfreq(n, 1 / 48000)
        X[(fr < 300) | (fr > 3400)] = 0
        return np.fft.irfft(X, n)[::3]
    c = bp(x[:, ci])
    o = sum(bp(x[:, k]) ** 2 for k in oth)
    W = FS // 2
    nb = len(c) // W
    out = []
    for b in range(nb):
        seg = c[b * W:b * W + 2 * W] if b * W + 2 * W <= len(c) else c[max(0, len(c) - 2 * W):]
        cd = 10 * np.log10(np.mean(c[b * W:(b + 1) * W] ** 2) + 1e-12)
        od = 10 * np.log10(np.mean(o[b * W:(b + 1) * W]) + 1e-12)
        if cd > -55 and _env_mod(seg) >= 0.35:
            out.append(cd - od)
    return out


def _poor_sum(fr):
    db = lambda v: 10 * math.log10(max(float(v), 1e-30))
    a = np.concatenate([f_["all"] for f_ in fr])
    live = a > 1e-9 * max(float(a.max()), 1e-30)
    h = np.concatenate([f_["hiss"] for f_ in fr])[live]
    mid = sum(float(f_["mid"].sum()) for f_ in fr)
    return {"top": db(sum(float(f_["top"].sum()) for f_ in fr)) - db(mid),
            "air": db(sum(float(f_["air"].sum()) for f_ in fr)) - db(mid),
            "floor": (db(np.percentile(h, 10)) - db(np.percentile(a[live], 90))) if live.sum() >= 20 else None}


def dub_poor_measure(T, en, ru, dur, runner, progress=lambda *a: None, speech=True):
    se, sr = _poor_stream(T, *en), _poor_stream(T, *ru)
    if not se or not sr:
        raise RuntimeError("дорожка не найдена")
    L = min(POOR_WIN, max(2.0, dur - 2.0))
    n = int(max(1, min(POOR_NWIN, (dur - 2.0) // L)))
    span = max(0.0, dur - 2.0 - L)
    starts = [1.0 + span * (k + 0.5) / n for k in range(n)] if n > 1 else [min(1.0, max(0.0, dur - L))]
    if n > 1 and span <= n * L:
        starts = [1.0 + k * (span / max(1, n - 1)) for k in range(n)]
    fe, fr, sp = [], [], []
    done_ = [0]

    def one(t0):
        runner.check()
        xe = _poor_read(T, en[0], se[0], len(se[1]), t0, L, runner)
        xr = _poor_read(T, ru[0], sr[0], len(sr[1]), t0, L, runner)
        out = (_poor_frames(xe, se[1]), _poor_frames(xr, sr[1]), _poor_speech(xr, sr[1]) if speech else [])
        done_[0] += 1
        progress(done_[0] / len(starts), f"качество озвучки: кусок {done_[0]} из {len(starts)}")
        return out
    import concurrent.futures as cf_
    with cf_.ThreadPoolExecutor(max_workers=3) as ex_:
        for a_, b_, s_ in ex_.map(one, starts):
            if a_ is None or b_ is None:
                continue
            fe.append(a_); fr.append(b_); sp += s_
    if not fe:
        raise RuntimeError("дорожки не прочитались")
    e_, r_ = _poor_sum(fe), _poor_sum(fr)
    res = {"band": round(e_["top"] - r_["top"], 1), "en_top": round(e_["top"], 1), "ru_top": round(r_["top"], 1),
           "ru_air": round(r_["air"], 1), "en_air": round(e_["air"], 1),
           "en_floor": None if e_["floor"] is None else round(e_["floor"], 1),
           "ru_floor": None if r_["floor"] is None else round(r_["floor"], 1),
           "speech_db": round(float(np.median(sp)), 1) if len(sp) >= 4 else None,
           "sec": round(len(fe) * L, 1)}
    res["hiss"] = None if res["en_floor"] is None or res["ru_floor"] is None else \
        round(res["ru_floor"] - res["en_floor"], 1)
    return res


def dub_poor_decide(m, src=None, sync=None, bal=None, title=""):
    why, key = [], 0
    band, hiss = m.get("band"), m.get("hiss")
    if band is not None and band >= POOR_BAND:
        why.append(f"полоса уже: верх 13–16 кГц на {band:.0f} дБ ниже, чем у оригинала")
        key += 1
    if hiss is not None and hiss >= POOR_HISS:
        why.append(f"шипение: пол шума в паузах на {hiss:.0f} дБ выше, чем у оригинала")
        key += 1
    if title and POOR_TITLE.search(title):
        why.append(f"дорожка помечена «{title}»")
        key += 1
    if src:
        why.append(f"{src}-источник")
    else:
        if sync and sync.get("loud") and sync.get("exact") is not None and \
                sync["exact"] < POOR_EXACT * sync["loud"]:
            why.append(f"сведена иначе, чем оригинал (точных замеров формы волны {sync['exact']} из {sync['loud']})")
        sp = bal.get("med") if bal and bal.get("med") is not None else m.get("speech_db")
        if sp is not None and sp <= POOR_QUIET:
            why.append(f"речь тише своего фона на {-sp:.1f} дБ")
    poor = (band is not None and band >= POOR_BAND_HARD) or (key and (src or len(why) >= POOR_SIGNS))
    return bool(poor), why


def dub_poor_text(r):
    m_ = (f"верх к оригиналу {-r['band']:+.1f} дБ" if r.get("band") is not None else "") + \
         (f", шум в паузах {r['hiss']:+.1f} дБ" if r.get("hiss") is not None else "")
    if r.get("poor"):
        return "Озвучка плохого качества: " + "; ".join(r.get("why") or []) + f" ({m_})"
    return "Качество озвучки — обычное (" + m_ + ")" + \
        (": есть признаки, но их мало для решения — " + "; ".join(r["why"]) if r.get("why") else "")





DUB_POOR_ASK_TITLE = "Озвучка плохого качества"
DUB_POOR_BTNS = [("stop", "Остановить", "danger"), ("asis", "Брать озвучку как есть", None),
                 ("go", "Продолжить", "primary")]


def dub_poor_on(r):
    if isinstance(r, dict):
        return bool(r.get("poor")) and r.get("user") != "asis"
    return bool(r)


def dub_poor_reasons(why):
    out = []
    for w in why or []:
        if w.startswith("полоса"):
            t = "звук глухой, «кассетный»: верхние частоты срезаны"
        elif w.startswith("шипение"):
            t = "в паузах слышно шипение"
        elif w.startswith("дорожка помечена"):
            t = w.replace("дорожка помечена", "в названии дорожки —", 1)
        elif w.endswith("-источник"):
            t = ("озвучка стерео" if w.startswith("стерео") else "озвучка моно") + \
                " — отдельного канала с голосом в ней нет"
        elif w.startswith("сведена иначе"):
            t = "своё сведение: музыка и эффекты в ней не те, что в оригинале"
        elif w.startswith("речь тише"):
            t = "голос тише своего фона"
        else:
            t = w
        if t not in out:
            out.append(t)
    return out


def dub_poor_warn(r):
    rs = dub_poor_reasons(r.get("why"))
    return ("Что найдено в русской озвучке" + (":\n• " + "\n• ".join(rs) if rs else ": признаки старой записи.") +
            "\n\nПоэтому русская дорожка будет сделана вырезанием голоса из озвучки (ИИ), а музыка и эффекты "
            "возьмутся из оригинала.\n\nВозможны:\n"
            "• непереведённые слова — где ИИ не нашёл русскую речь или озвучка там молчит;\n"
            "• искажения и призвуки в голосе;\n"
            "• кассетное звучание самого голоса;\n"
            "• пропуски тихих реплик.\n\n"
            "«Брать озвучку как есть» — как раньше: на время реплик звук озвучки идёт целиком, вместе с её "
            "шипением, глухотой и своей музыкой поверх оригинальной.")

def bed_names(atmos_path):
    text = open(atmos_path, encoding="utf-8").read()
    bed = re.search(r"bedInstances:(.*?)(?:^\s*objects:|\Z)", text, re.M | re.S)
    return re.findall(r"channel:\s*(\w+)", bed.group(1)) if bed else []


def scale_center_atmos(atmos_path, gain_db, runner, progress=lambda *a: None):
    base = os.path.dirname(os.path.abspath(atmos_path))
    text, an, mn, ids, beds = parse_atmos(atmos_path)
    audio = os.path.join(base, os.path.basename(an))
    off, size, nch = caf_data(audio)
    total = size // (nch * 3)
    trans = parse_meta_centers(os.path.join(base, mn))
    segs = {ids.index(o): weight_segments(t, total) for o, t in trans.items() if o in ids}
    segs = {k: v for k, v in segs.items() if any(s[2] or s[3] for s in v)}
    g = 10 ** (gain_db / 20)
    CH = 48000 * 10
    clipped = 0
    with open(audio, "r+b") as f:
        done = 0
        while done < total:
            runner.check()
            n = min(CH, total - done)
            f.seek(off + done * nch * 3)
            raw = f.read(n * nch * 3)
            n = len(raw) // (nch * 3)
            if n == 0:
                break
            x = _i24(raw, n, nch).astype(np.float64)
            for k in segs:
                w = center_weights_chunk(segs[k], done, done + n)
                if w.any():
                    x[:, k] *= 1 + (g - 1) * w
            clipped += int(np.count_nonzero(np.abs(x) > 0x7FFFFF))
            f.seek(off + done * nch * 3)
            f.write(_b24(x).tobytes())
            done += n
            progress(done / total, f"громкость центра {fmt_time(done / 48000)}")
    return {"objects": len(segs), "clipped": clipped}


def atmos_identity(T, master_atmos, new_thd, tmpd, runner, log, progress=lambda *a: None, locate16=None):
    SR = 48000
    problems, notes = [], []
    base = os.path.dirname(os.path.abspath(master_atmos))
    text, an, mn, ids, beds = parse_atmos(master_atmos)
    m_audio = os.path.join(base, os.path.basename(an))
    off, size, nch = caf_data(m_audio)
    total = size // (nch * 3)
    mpos = parse_meta_pos(os.path.join(base, mn)) or {}
    trans = parse_meta_centers(os.path.join(base, mn))
    cen = set()
    env_full = None
    if locate16 and os.path.exists(locate16) and os.path.getsize(locate16) > 0:
        try:
            ef = np.memmap(locate16, dtype="<f4", mode="r")
            parts_ = []
            BL_ = 160 * 100000
            for i0 in range(0, len(ef) // 160 * 160, BL_):
                seg_ = np.abs(np.asarray(ef[i0:min(i0 + BL_, len(ef) // 160 * 160)], dtype=np.float64))
                parts_.append(seg_.reshape(-1, 160).mean(1))
            env_full = np.concatenate(parts_) if parts_ else None
            del ef
        except Exception:
            env_full = None
    fsz = os.path.getsize(new_thd)
    CH = 40 * 1024 * 1024
    spots = [0.0] if fsz <= 3 * CH else [0.2, 0.5, 0.8]
    worst, tops, moved = [], [], []
    for n_, frac in enumerate(spots):
        runner.check()
        progress(n_ / len(spots), "проверка Atmos по объектам")
        piece = os.path.join(tmpd, f"chk_{n_}.thd")
        with open(new_thd, "rb") as fi, open(piece, "wb") as fo:
            fi.seek(int(frac * fsz) if frac else 0)
            fo.write(fi.read(fsz if not frac else CH))
        outp = os.path.join(tmpd, f"chk_{n_}")
        code, o = runner.run([T["truehdd"], "decode", "--loglevel", "warn", "--presentation", "3", piece,
                              "--output-path", outp], quiet=True)
        try: os.remove(piece)
        except Exception: pass
        ca = outp + ".atmos"
        if code != 0 or not os.path.exists(ca):
            notes.append(f"проверка Atmos: кусок {n_ + 1} не разобрался truehdd")
            continue
        t2, an2, mn2, ids2, beds2 = parse_atmos(ca)
        a2 = os.path.join(tmpd, os.path.basename(an2))
        off2, size2, nch2 = caf_data(a2)
        if nch2 != nch:
            problems.append(f"в готовой дорожке {nch2} элементов Atmos, а в мастере {nch}")
            break
        n2 = min(size2 // (nch2 * 3), SR * 60)
        with open(a2, "rb") as f2:
            f2.seek(off2)
            y = _i24(f2.read(n2 * nch2 * 3), n2, nch2).astype(np.float64) / 8388608.0
        t_est = int(frac * total)
        L = SR * 40
        if env_full is not None and frac:
            try:
                rp_ = parse_meta_pos(os.path.join(tmpd, os.path.basename(mn2)))
            except Exception:
                rp_ = {}
            nc_ = [j for j in range(nch2) if not (j < len(ids2) and ids2[j] in rp_ and
                                                  is_center(list(rp_[ids2[j]][1][0][:3])))]
            y16 = np.abs(y[:, nc_].sum(1)[::3])
            ec = y16[:len(y16) // 160 * 160].reshape(-1, 160).mean(1)
            if len(ec) > 200 and len(env_full) > len(ec):
                a_ = ec - ec.mean(); b_ = env_full - env_full.mean()
                Nf_ = 1 << (len(b_) + len(a_)).bit_length()
                c_ = np.fft.irfft(np.fft.rfft(b_, Nf_) * np.conj(np.fft.rfft(a_, Nf_)), Nf_)[:len(b_) - len(a_) + 1]
                t_est = int(np.argmax(c_)) * 480
                L = SR * 1
        a0 = max(0, min(t_est - L, total - n2 - 2 * L))
        a1 = min(total, a0 + n2 + 2 * L)
        if a1 - a0 < n2:
            continue
        with open(m_audio, "rb") as f1:
            f1.seek(off + a0 * nch * 3)
            mm = _i24(f1.read((a1 - a0) * nch * 3), (a1 - a0), nch).astype(np.float64) / 8388608.0
        ys = y[:, [k for k in range(nch) if k not in cen]].sum(1)
        ms = mm[:, [k for k in range(nch) if k not in cen]].sum(1)
        if len(ms) < len(ys):
            continue
        Nf = 1 << (len(ms) + len(ys)).bit_length()
        cc = np.fft.irfft(np.fft.rfft(ms, Nf) * np.conj(np.fft.rfft(ys, Nf)), Nf)[:len(ms) - len(ys) + 1]
        p = int(np.argmax(cc))
        ref = mm[p:p + n2]
        if len(ref) < n2:
            continue
        rs_ = ms[p:p + n2]
        okc = float(np.dot(rs_, ys) / math.sqrt(float(np.dot(rs_, rs_)) * float(np.dot(ys, ys)) + 1e-30))
        if okc < 0.5:
            notes.append(f"проверка Atmos: кусок {n_ + 1} — не нашлось его место в мастере (сходство {okc:.2f}), пропущен")
            for f_ in os.listdir(tmpd):
                if f_.startswith(f"chk_{n_}"):
                    try: os.remove(os.path.join(tmpd, f_))
                    except Exception: pass
            continue
        tm = a0 + p
        try:
            rpos = parse_meta_pos(os.path.join(tmpd, os.path.basename(mn2)))
        except Exception:
            rpos = {}
        R3, Y3 = ref[::3], y[::3]
        er = np.sum(R3 * R3, axis=0); ey = np.sum(Y3 * Y3, axis=0)
        live_m = [k for k in range(nch) if k not in cen and er[k] > 1e-8 * len(R3)]
        live_y = [j for j in range(nch2) if ey[j] > 1e-8 * len(Y3)]
        cm = {}
        for k in live_m:
            for j in live_y:
                cm[(k, j)] = float(np.dot(R3[:, k], Y3[:, j]) / math.sqrt(er[k] * ey[j] + 1e-30))
        used_m, used_y, pairs = set(), set(), []
        for (k, j), v in sorted(cm.items(), key=lambda kv: -kv[1]):
            if k in used_m or j in used_y:
                continue
            used_m.add(k); used_y.add(j); pairs.append((k, j, v))
        for k, j, v in pairs:
            worst.append((v, ids[k] if k < len(ids) else k, n_))
            o, o2 = (ids[k] if k < len(ids) else None), (ids2[j] if j < len(ids2) else None)
            if o in mpos and o2 in rpos:
                sp_, ps_ = mpos[o]
                sp2_, ps2_ = rpos[o2]
                bad_ = 0
                for fr_ in (0.25, 0.5, 0.75):
                    t_in = int(n2 * fr_)
                    jj = max(0, int(np.searchsorted(sp_, tm + t_in, side="right")) - 1)
                    j2 = max(0, int(np.searchsorted(sp2_, t_in, side="right")) - 1)
                    if float(np.max(np.abs(np.asarray(ps_[jj])[:3] - np.asarray(ps2_[j2])[:3]))) > 0.1:
                        bad_ += 1
                if bad_ >= 2:
                    moved.append(o)
        for k in live_m:
            if k not in used_m:
                worst.append((0.0, ids[k] if k < len(ids) else k, n_))
        def ez_(col, pp, o, t0):
            if o not in pp:
                return 0.0
            sp_, ps_ = pp[o]
            ps_ = np.asarray(ps_, np.float64)
            if ps_.ndim < 2 or ps_.shape[1] < 3:
                return 0.0
            Bz = 1536
            nb_ = len(col) // Bz
            if nb_ < 1:
                return 0.0
            eb_ = np.sum(col[:nb_ * Bz].reshape(nb_, Bz) ** 2, 1)
            ix_ = np.clip(np.searchsorted(np.asarray(sp_), t0 + np.arange(nb_) * Bz + Bz // 2, side="right") - 1,
                          0, len(ps_) - 1)
            return float(np.sum(eb_ * ps_[ix_, 2]))
        e_m = sum(ez_(ref[:, k], mpos, ids[k], tm) for k in range(min(nch, len(ids))))
        e_n = sum(ez_(y[:, j], rpos, ids2[j], 0) for j in range(min(nch2, len(ids2))))
        if e_m > 1e-6 * n2 and e_n > 1e-6 * n2:
            tops.append(10 * math.log10(e_n / e_m))
        for f_ in os.listdir(tmpd):
            if f_.startswith(f"chk_{n_}"):
                try: os.remove(os.path.join(tmpd, f_))
                except Exception: pass
    if moved:
        notes.append("Atmos по объектам: положение в момент проверки не совпало у объектов " +
                     ", ".join(str(o) for o in sorted(set(moved))) + " (у движущихся объектов это возможно)")
    if worst and float(np.median([w[0] for w in worst])) < 0.5:
        notes.append("Atmos по объектам: Dolby Media Encoder перераспределил звук между объектами по-своему — "
                     "по отдельным объектам не сравнить" +
                     (f"; звук сверху {np.mean(tops):+.1f} дБ к мастеру" if tops else ""))
        if tops and abs(float(np.mean(tops))) > 3.0:
            problems.append(f"звук сверху в готовой дорожке отличается от мастера на {np.mean(tops):+.1f} дБ")
        worst = []
        tops = []
        notes_done = True
    else:
        notes_done = False
    if worst:
        mn_r = min(worst)
        notes.append(f"Atmos по объектам: объектов сравнено {len({w[1] for w in worst})}, сходство с мастером — "
                     f"худшее {mn_r[0]:.3f} (объект {mn_r[1]})" +
                     (f"; звук сверху {np.mean(tops):+.1f} дБ к мастеру" if tops else ""))
        if mn_r[0] < 0.9:
            problems.append(f"объект Atmos {mn_r[1]} в готовой дорожке заметно отличается от мастера "
                            f"(сходство {mn_r[0]:.2f})")
        if tops and abs(float(np.mean(tops))) > 1.0:
            problems.append(f"звук сверху в готовой дорожке отличается от мастера на {np.mean(tops):+.1f} дБ")
    elif not notes_done:
        notes.append("Atmos по объектам: сравнить не удалось")
    return problems, notes
