# -*- coding: utf-8 -*-

def parse_srt(text):
    items = []
    for blk in re.split(r"\r?\n\s*\r?\n", text.strip()):
        m = re.search(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)", blk)
        if not m:
            continue
        g = [int(x) for x in m.groups()]
        t0 = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
        t1 = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
        body = blk[m.end():].strip("\r\n")
        items.append([t0, t1, body])
    return items


def clean_sub_text(t):
    t = re.sub(r"\{[^}]*\}", "", t)
    t = re.sub(r"</?[a-zA-Z][^>]*>", "", t)
    t = "\n".join(re.sub(r"^\s*[A-ZА-ЯЁ][A-ZА-ЯЁ0-9 .\-]{1,24}(\([^)]*\))?:\s*", "", ln) for ln in t.splitlines())
    return t.strip()


def write_srt(items, path):
    def tc(x):
        ms = int(round(x * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    with open(path, "w", encoding="utf-8") as f:
        for n, (a, b, t) in enumerate(items, 1):
            f.write(f"{n}\n{tc(a)} --> {tc(b)}\n{t}\n\n")


TEXT_SUBS = ("subrip", "ass", "ssa", "mov_text", "webvtt", "text")


def xlag(a, b, M):
    W, n = len(a), len(b)
    N = 1 << (n + W).bit_length()
    c = np.fft.irfft(np.fft.rfft(b, N) * np.conj(np.fft.rfft(a, N)), N)[:2 * M + 1]
    s = int(np.argmax(c))
    d = 0.0
    if 0 < s < 2 * M:
        y0, y1, y2 = c[s - 1], c[s], c[s + 1]
        den = y0 - 2 * y1 + y2
        d = 0.5 * (y0 - y2) / den if den else 0.0
    ea = float(np.dot(a, a))
    eb = float(np.dot(b[s:s + W], b[s:s + W]))
    return s + d, float(c[s]) / math.sqrt(ea * eb + 1e-9), ea


def _measure_short(e, r, n, thr, log):
    M = int(min(2.0, n / FS * 0.3) * FS)
    W = n - 2 * M
    if W < FS:
        raise RuntimeError("Отрезок слишком короткий для замера сдвига — возьмите сэмпл не короче 3 секунд.")
    a = bandfilt(e[M:M + W])
    if float(np.dot(a, a)) < W * thr:
        raise RuntimeError("На отрезке почти нет звука — сдвиг русской дорожки не замерить. "
                           "Возьмите сэмпл с речью или подлиннее.")
    s, cc, _ = xlag(a, bandfilt(r[:W + 2 * M]), M)
    how, prom_ok = "", False
    if cc < 0.4:
        s2, cc2, _ = xlag(bandfilt(e[M:M + W], 120, 900), bandfilt(r[:W + 2 * M], 120, 900), M)
        if cc2 > cc:
            s, cc, how = s2, cc2, ", по низким частотам"
    if cc < 0.4 and n < 12 * FS:
        dec = 16
        def env(x):
            y = np.abs(bandfilt(x, 300, 4000))
            y = y[: len(y) // dec * dec].reshape(-1, dec).mean(1)
            return y - y.mean()
        ea, eb = env(e[M:M + W]), env(r[:W + 2 * M])
        Md = (len(eb) - len(ea)) // 2
        se, cce, _ = xlag(ea, eb[: len(ea) + 2 * Md], Md)
        if cce >= 0.5:
            s0 = se * dec
            k = int(round(s0))
            R_ = 3 * dec
            lo_, hi_ = k - R_, k + R_
            if lo_ >= 0 and hi_ + W <= len(r):
                sf, ccf, _ = xlag(bandfilt(e[M:M + W], 120, 900), bandfilt(r[lo_:hi_ + W], 120, 900), R_)
                s = lo_ + sf if ccf > 0.3 else s0
            else:
                s = s0
            cc, how = cce, ", по огибающей громкости"
    if cc < 0.4:
        a_, b_ = bandfilt(e[M:M + W], 50, 4000), bandfilt(r[:W + 2 * M], 50, 4000)
        Nn = 1 << (len(b_) + W).bit_length()
        cc_ = np.fft.irfft(np.fft.rfft(b_, Nn) * np.conj(np.fft.rfft(a_, Nn)), Nn)[:2 * M + 1]
        k = int(np.argmax(cc_))
        far = np.ones(len(cc_), bool)
        far[max(0, k - FS // 200):k + FS // 200 + 1] = False
        prom = float(cc_[k] / (np.max(np.abs(cc_[far])) + 1e-12)) if far.any() else 0.0
        if prom >= 3.0 and cc_[k] > 0:
            s2, cc2, _ = xlag(a_, b_, M)
            s, how = s2, f", тихая сцена: пик выше остальных в {prom:.1f} раза"
            cc, prom_ok = cc2, True
    if cc < 0.4 and not prom_ok:
        raise RuntimeError("Не удалось сопоставить русскую дорожку с оригиналом на этом отрезке "
                           f"(сходство {cc:.2f}): озвучку программа сверяет по общей музыке и эффектам, а их тут "
                           "почти нет — одни голоса. Возьмите сэмпл подлиннее (от 30 с) или в месте, где есть "
                           "музыка или шумы; если не поможет — проверьте, что озвучка от этой же версии фильма.")
    L = M - s
    d = int(round(L * 3))
    log(f"  Короткий отрезок — сдвиг замерен по всему отрезку: {d / 48:+.1f} мс (сходство {cc:.2f}{how})")
    return [(0.0, d)], [(0.0, d, 1)], 1


def voice_only_dub(en_path, ru_path):
    e, r = f32(en_path), f32(ru_path)
    n = min(len(e), len(r)) // (FS // 2) * (FS // 2)
    if n < 8 * FS:
        return False, "слишком коротко"
    def rms(x):
        out, B = [], FS // 2 * 2400
        for a in range(0, n, B):
            v = np.asarray(x[a:min(n, a + B)], np.float64)
            out.append(np.sqrt((v.reshape(-1, FS // 2) ** 2).mean(1)))
        return np.concatenate(out)
    er, rr = rms(e), rms(r)
    e_ref, r_ref = float(np.percentile(er, 90)), float(np.percentile(rr, 90))
    if e_ref < 1e-6:
        return False, "оригинал без звука вне центра"
    if r_ref < e_ref * 10 ** (-50 / 20):
        return True, "вне центра у озвучки тишина (каналы пустые)"
    k = 10 ** (-40 / 20)
    e_sil, r_sil = float(np.mean(er < e_ref * k)), float(np.mean(rr < r_ref * k))
    txt = f"тишина вне центра: озвучка {r_sil * 100:.0f} % времени, оригинал {e_sil * 100:.0f} %"
    return (r_sil > 0.25 and e_sil < 0.15 and r_sil - e_sil > 0.2), txt


ENV_BANDS = ((200, 600), (600, 1600), (1600, 3500), (3500, 7500))
SYNC_DEC = 32
SYNC_BLK = 3.0
SYNC_TOP = 12.0
SYNC_COST = (0.15, 16.0)
SYNC_OK = 4.5
SYNC_MIN = 0.2
SYNC_STEP = 15.0
SYNC_GAP = 20.0


def _sync_env(x, n, check):
    B, P_, out = 60 * FS, FS, []
    for a in range(0, n, B):
        check()
        a0, b0 = max(0, a - P_), min(n, a + B + P_)
        v, i0, m = np.asarray(x[a0:b0], np.float64), (a - a0) // SYNC_DEC, (min(n, a + B) - a) // SYNC_DEC
        rows = []
        for lo, hi in ENV_BANDS:
            y = np.abs(bandfilt(v, lo, hi))
            y = np.log(y[: len(y) // SYNC_DEC * SYNC_DEC].reshape(-1, SYNC_DEC).mean(1) + 1e-5)
            h = 75
            c = np.cumsum(np.pad(y, (h + 1, h), mode="edge"))
            rows.append((y - (c[2 * h + 1:] - c[:-2 * h - 1]) / (2 * h + 1))[i0:i0 + m])
        out.append(np.stack(rows).astype(np.float32))
    return np.concatenate(out, 1)


def _sync_curve(A, B):
    w, tot = A.shape[1], 0.0
    N = 1 << (B.shape[1] + w).bit_length()
    for a, b in zip(A.astype(np.float64), B.astype(np.float64)):
        a = a - a.mean()
        c = np.fft.irfft(np.fft.rfft(b, N) * np.conj(np.fft.rfft(a, N)), N)[: len(b) - w + 1]
        s1, s2 = np.concatenate([[0.0], np.cumsum(b)]), np.concatenate([[0.0], np.cumsum(b * b)])
        v = s2[w:] - s2[:-w] - (s1[w:] - s1[:-w]) ** 2 / w
        tot = tot + np.where(v > 0.02 * w * 0.05, c / np.sqrt(np.maximum(v, 1e-9) * (np.dot(a, a) + 1e-9)), 0.0)
    live = tot[tot != 0]
    if len(live) < 100:
        return np.zeros(len(tot))
    return (tot - np.median(live)) / (1.4826 * np.median(np.abs(live - np.median(live))) + 1e-9)


def _sync_path(E_, R_, e, thr, search, bounds, check, prog, peaks=None):
    hz, M = FS // SYNC_DEC, search * FS // SYNC_DEC
    R_ = np.pad(R_, ((0, 0), (M, M)))
    blk = []
    for s0, s1 in zip(bounds, bounds[1:]):
        i0, i1 = int(round(s0 * hz)), min(E_.shape[1], int(round(s1 * hz)))
        k = max(1, int(round((i1 - i0) / hz / SYNC_BLK)))
        ed = np.linspace(i0, i1, k + 1).astype(int)
        blk += [(int(a), int(b), j == 0) for j, (a, b) in enumerate(zip(ed, ed[1:])) if b - a >= hz]
    per_ms, top = SYNC_COST
    per = per_ms * 1000 / hz
    ix = np.arange(2 * M + 1)
    best, back, Z, loud = None, [], [], []
    for q, (a, b, first) in enumerate(blk):
        check()
        prog(q / len(blk))
        x = bandfilt(np.asarray(e[a * SYNC_DEC:b * SYNC_DEC], np.float64))
        loud.append(float(np.dot(x, x)) >= len(x) * thr)
        z = _sync_curve(E_[:, a:b], R_[:, a:b + 2 * M])[::-1] if loud[-1] else np.zeros(2 * M + 1)
        Z.append(z.astype(np.float16))
        if peaks is not None:
            j_ = int(np.argmax(z))
            peaks.append(((j_ - M) * SYNC_DEC, float(z[j_])))
        z = z * min(1.0, SYNC_TOP / max(1e-9, float(z.max())))
        if best is None:
            best = z
            continue
        k_ = 0.25 if first else 1.0
        up, dn = best + per * k_ * ix, (best - per * k_ * ix)[::-1]
        mu, md = np.maximum.accumulate(up), np.maximum.accumulate(dn)
        iu = np.maximum.accumulate(np.where(up == mu, ix, 0))
        id_ = (2 * M - np.maximum.accumulate(np.where(dn == md, ix, 0)))[::-1]
        vu, vd = mu - per * k_ * ix, md[::-1] + per * k_ * ix
        j = int(np.argmax(best))
        src = np.where(vu >= vd, iu, id_)
        v = np.maximum(vu, vd)
        far = best[j] - top * k_ > v
        back.append(np.where(far, j, src).astype(np.uint16))
        best = np.where(far, best[j] - top * k_, v) + z
    path = [int(np.argmax(best))]
    for bk in reversed(back):
        path.append(int(bk[path[-1]]))
    out = []
    for (a, b, _), j, z, l_ in zip(blk, reversed(path), Z, loud):
        w_ = z[max(0, j - 4):j + 5].astype(np.float64)
        k = max(0, j - 4) + int(np.argmax(w_))
        d = 0.0
        if 0 < k < 2 * M:
            y0, y1, y2 = (float(v) for v in z[k - 1:k + 2])
            d = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2) if y0 - 2 * y1 + y2 < 0 else 0.0
        out.append((a / hz, b / hz, (k + d - M) * SYNC_DEC, float(w_.max()), l_))
    return out















SYNC_HI = (2, 3)
SYNC_SWING = 2
SYNC_SWING_MAX = 150.0
SYNC_WAVE = 0.3
SYNC_LO = (0, 1)
SYNC_PROF = 5.0
SYNC_PROF_GAP = 12.0
SYNC_CO = 5
SYNC_SPLIT = 1.25
SYNC_EDGE = 10
SYNC_RUN = 1

SYNC_WAVE_MIN = 0.1


def _sync_swing(E_, R_, e, r, path, peaks, bounds, search):
    hz, M = FS // SYNC_DEC, search * FS // SYNC_DEC
    tol, cap, W8 = SYNC_STEP * FS / 1000, SYNC_SWING_MAX * FS / 1000, int(0.008 * FS)
    path, on, ok_any, cuts, notes = list(path), [False] * len(path), [False] * len(path), [], []
    Rp = None
    ms = lambda L: f"{L / 16:+.0f}"

    def wave(ch, L):
        hit = 0
        for i in ch:
            s0, s1 = int(path[i][0] * FS), int(path[i][1] * FS)
            rs = s0 - int(round(L)) - W8
            if rs < 0 or rs + (s1 - s0) + 2 * W8 > len(r):
                continue
            hit += xlag(bandfilt(e[s0:s1]), bandfilt(r[rs:rs + (s1 - s0) + 2 * W8]), W8)[1] > 0.6
        return hit / max(1, len(ch))

    for a0, a1 in zip(bounds, bounds[1:]):
        idx = [i for i, p in enumerate(path) if a0 - 0.01 <= p[0] < a1 - 0.01]
        live = [i for i in idx if path[i][4] and peaks[i][1] >= SYNC_OK]


        cen = []
        for x, i in enumerate(live):
            for j in live[x + 1:]:
                if j - i > 3:
                    break
                if abs(peaks[i][0] - peaks[j][0]) <= tol:
                    m = (peaks[i][0] + peaks[j][0]) / 2
                    f = next((k for k, c in enumerate(cen) if abs(m - float(np.median(c))) <= tol), None)
                    if f is None:
                        cen.append([])
                        f = len(cen) - 1
                    cen[f] += [peaks[i][0], peaks[j][0]]
        if len(cen) < 2:
            continue
        cv = [float(np.median(c)) for c in cen]

        runs = []
        for i in live:
            f = min(range(len(cv)), key=lambda k: abs(peaks[i][0] - cv[k]))
            if abs(peaks[i][0] - cv[f]) > tol:
                continue
            if runs and runs[-1][0] == f:
                runs[-1][2] = i
                runs[-1][3].append(i)
            else:
                runs.append([f, i, i, [i]])
        fam = [r_[0] for r_ in runs]


        seq = []
        for k, r_ in enumerate(runs):
            if len(r_[3]) < SYNC_RUN:
                continue
            if seq and seq[-1][0] == r_[0]:
                seq[-1][2] = k
            else:
                seq.append([r_[0], k, k])


        fq = [x[0] for x in seq]
        span = {}
        for x in seq:
            if fq.count(x[0]) > 1:
                span[x[0]] = (span[x[0]][0] if x[0] in span else x[1], x[2])
        areas = []
        for f, (k0, k1) in sorted(span.items(), key=lambda x: x[1]):
            if areas and k0 <= areas[-1][1]:
                areas[-1][1] = max(areas[-1][1], k1)
                areas[-1][2].add(f)
            else:
                areas.append([k0, k1, {f}])
        done = []
        for k0, k1, fs in areas:
            n_back = sum(1 for x in seq if k0 <= x[1] <= k1 and x[0] in fs) - len(fs)
            if n_back < SYNC_SWING or max(cv[f] for f in fs) - min(cv[f] for f in fs) > cap:
                continue
            nr = set()
            for k in range(k0, k1):
                if fam[k] != fam[k + 1]:
                    nr.update(range(runs[k][2] - SYNC_EDGE + 1, runs[k + 1][1] + SYNC_EDGE))
            chs = {f: [i for k in range(k0, k1 + 1) if fam[k] == f for i in runs[k][3] if i in nr]
                   for f in set(fam[k0:k1 + 1])}
            wv = {f: wave(ch, cv[f]) for f, ch in chs.items()}

            if sum(wv[f] >= SYNC_WAVE for f in fs) >= 2:
                continue


            for f in set(fam[k0:k1 + 1]) - fs:
                if wv[f] < SYNC_WAVE and max(abs(cv[f] - cv[g]) for g in fs) <= cap:
                    fs.add(f)
            done.append([k0, k1, sorted(fs), wv, chs])
        for q, (k0, k1, fs, wv, chs) in enumerate(done):


            i0 = next((runs[k][2] + 1 for k in range(k0 - 1, -1, -1) if fam[k] not in fs), idx[0])
            i1 = next((runs[k][1] - 1 for k in range(k1 + 1, len(runs)) if fam[k] not in fs), idx[-1])
            if q and done[q - 1][1] < k0:
                lo, hi = path[runs[done[q - 1][1]][2]][1], path[runs[k0][1]][0]
                i0 = max(i0, min(range(len(path)), key=lambda i: abs(path[i][0] - (lo + hi) / 2)))
            if q + 1 < len(done) and k1 < done[q + 1][0]:
                lo, hi = path[runs[k1][2]][1], path[runs[done[q + 1][0]][1]][0]
                i1 = min(i1, min(range(len(path)), key=lambda i: abs(path[i][0] - (lo + hi) / 2)) - 1)
            keep = {i for k in range(k0, k1 + 1) if fam[k] not in fs for i in range(runs[k][1], runs[k][2] + 1)}


            near = set()
            for k in range(k0, k1):
                if fam[k] != fam[k + 1]:
                    near.update(range(runs[k][2] - SYNC_EDGE + 1, runs[k + 1][1] + SYNC_EDGE))


            clip = max([runs[k][2] - runs[k][1] + 1 for k in range(k0 + 1, k1)] + [SYNC_EDGE])
            if runs[k0][2] - runs[k0][1] + 1 > clip:
                i0 = max(i0, runs[k0][2] - clip + 1)
            if runs[k1][2] - runs[k1][1] + 1 > clip:
                i1 = min(i1, runs[k1][1] + clip - 1)
            if Rp is None:
                Rp = np.pad(R_, ((0, 0), (M, M)))
            Ls = [cv[f] for f in fs]
            js = [int(round(L / SYNC_DEC)) + M for L in Ls]

            def look(i, bands):
                a, b = int(round(path[i][0] * hz)), int(round(path[i][1] * hz))
                za = _sync_curve(E_[:, a:b], Rp[:, a:b + 2 * M])[::-1]
                w_ = [(lo0, za[lo0 - 1:lo0 + 10].astype(np.float32))
                      for lo0 in (min(max(1, j - 4), len(za) - 10) for j in js)]
                if not bands:
                    return w_, None, None
                zh = _sync_curve(E_[list(SYNC_HI), a:b], Rp[list(SYNC_HI), a:b + 2 * M])[::-1]
                zl = _sync_curve(E_[list(SYNC_LO), a:b], Rp[list(SYNC_LO), a:b + 2 * M])[::-1]
                return (w_, np.array([float(zh[max(0, j - 4):j + 5].max()) for j in js]),
                        np.array([float(zl[max(0, j - 4):j + 5].max()) for j in js]))



            co_h, co_l, win, ok_, hl = np.zeros(len(Ls)), np.zeros(len(Ls)), {}, {}, {}
            n_co, own = 0, np.zeros((len(Ls), 3))
            for i in sorted(near):
                if not (i0 <= i <= i1) or not path[i][4] or i in keep:
                    continue
                win[i], h_, l_ = look(i, True)
                hl[i] = (h_, l_)
                ok_[i] = [float(x[1][1:-1].max()) >= SYNC_OK for x in win[i]]
                if sum(ok_[i]) == 1:
                    c = ok_[i].index(True)
                    own[c] += [h_[c], l_[c], 1]
                if sum(ok_[i]) >= 2:
                    n_co += 1
                    co_h += h_
                    co_l += l_






            pr = [(h / n - l / n) if n >= 2 else None for h, l, n in own]
            mu = [c for c, d in enumerate(pr) if d is not None and d <= -SYNC_PROF]
            ef = [c for c, d in enumerate(pr) if d is not None and mu and d >= min(pr[m] for m in mu) + SYNC_PROF_GAP]
            rat = lambda x, y: x / y if y > 0 else (np.inf if x > 0 else 0.0)
            hb, lb = int(np.argmax(co_h)), int(np.argmax(co_l))
            mixed = n_co >= SYNC_CO and hb != lb and rat(co_h[hb], co_h[lb]) >= SYNC_SPLIT and \
                rat(co_l[lb], co_l[hb]) >= SYNC_SPLIT
            prof = bool(ef and mu)
            strong = prof or (mixed and rat(co_h[hb], co_h[lb]) >= 2 and rat(co_l[lb], co_l[hb]) >= 2)
            if prof:
                hb, lb = max(ef, key=lambda c: pr[c]), min(mu, key=lambda c: pr[c])
            elif not mixed:
                continue
            Lb = Ls[hb]



            if not strong and any(wv[f] >= SYNC_WAVE_MIN and wv[f] > wave(chs[f], Lb) for f in fs if cv[f] != Lb):
                continue



            if prof:
                for k, step in ((k0, -1), (k1, 1)):
                    c = next((c for c in range(len(Ls)) if cv[fam[k]] == Ls[c]), hb)
                    if c == hb:
                        continue
                    i = runs[k][2] if step < 0 else runs[k][1]
                    while i0 <= i <= i1:
                        h_, l_ = hl[i] if i in hl else (None, None)
                        if h_ is not None and h_[c] >= 2 * SYNC_OK and l_[c] >= SYNC_OK and h_[c] > h_[hb] and \
                                (pr[c] is None or h_[c] - l_[c] >= pr[c] / 2):
                            if step < 0:
                                i0 = i + 1
                            else:
                                i1 = i - 1
                            break
                        i += step
            for i in range(i0, i1 + 1):
                if path[i][4] and i not in keep and i not in win:
                    win[i] = look(i, False)[0]
                    ok_[i] = [float(x[1][1:-1].max()) >= SYNC_OK for x in win[i]]
            for i in ok_:
                ok_any[i] = any(ok_[i])
            done[q].append(True)
            if q and done[q - 1][1] < k0 and len(done[q - 1]) > 5:
                cuts.append((path[runs[done[q - 1][1]][2]][1], path[runs[k0][1]][0]))
            alt = []
            for i in range(i0, i1 + 1):
                if i in keep:
                    continue
                a, b, _, _, loud = path[i]
                on[i] = True
                if i not in win:
                    path[i] = (a, b, Lb, 0.0, loud)
                    continue
                if any(ok_[i]) and not ok_[i][hb]:
                    alt.append(i)
                lo0, z = win[i][hb]
                k_ = int(np.argmax(z[1:-1])) + 1
                y0, y1, y2 = (float(v) for v in z[k_ - 1:k_ + 2])
                d = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2) if y0 - 2 * y1 + y2 < 0 else 0.0
                path[i] = (a, b, (lo0 + k_ - 1 + d - M) * SYNC_DEC, y1, loud)
            n_ch = sum(1 for k in range(k0, k1) if fam[k] != fam[k + 1])
            vals = [ms(Lb)] + [ms(L) for c, L in enumerate(Ls) if c != hb]
            notes.append(f"  Сдвиг озвучки с {fmt_time(path[i0][0])} до {fmt_time(path[i1][1])} ходил туда-обратно между "
                         f"{', '.join(vals[:-1])} и {vals[-1]} мс (смен: {n_ch}): по верхним полосам (удары, шаги) совпадает "
                         f"{ms(Lb)} мс, по нижним (музыка) — {ms(Ls[lb])} мс — похоже, музыка и эффекты в озвучке сведены с "
                         f"разным сдвигом; взят сдвиг по эффектам {ms(Lb)} мс")
            if alt:
                n_pl = 1 + sum(1 for x, y in zip(alt, alt[1:]) if y - x > 2)
                sec = sum(path[i][1] - path[i][0] for i in alt)
                dd = sorted({round((Lb - Ls[c]) / 16) for i in alt for c in range(len(Ls)) if c != hb and ok_[i][c]})
                x_ = f"{abs(dd[0])}" if len(dd) == 1 else f"{min(abs(d) for d in dd)}–{max(abs(d) for d in dd)}"
                side = "позже" if dd[0] > 0 else "раньше"
                notes.append(f"  В {n_pl} местах (всего {sec:.0f} с) совпадает только музыка — она в озвучке на {x_} мс "
                             f"{side} эффектов, это нормально")
    return path, on, ok_any, cuts, notes


def _sync_cut(E_, R_, L1, L2, lo, hi):
    hz = FS // SYNC_DEC
    i0, i1 = max(0, int(lo * hz)), min(E_.shape[1], int(hi * hz))
    def fit(L):
        j = np.clip(np.arange(i0, i1) - int(round(L / SYNC_DEC)), 0, R_.shape[1] - 1)
        return (E_[:, i0:i1] * R_[:, j]).sum(0)
    return lo + int(np.argmax(np.cumsum(fit(L1) - fit(L2)))) / hz if i1 - i0 > 1 else lo


def measure_offsets(en_path, ru_path, branches, duration, progress, runner, log, quiet=None, stat=None):
    e, r = f32(en_path), f32(ru_path)
    n = min(len(e), len(r))
    probe = [float(np.sqrt(np.mean(bandfilt(e[s:s + 2 * FS]) ** 2)))
             for s in np.linspace(FS, max(FS, n - 3 * FS), 40).astype(int)]
    ref = float(np.median([p for p in probe if p > 0] or [1e-4]))
    thr = (0.05 * ref) ** 2
    total = n / FS
    if total < 12:
        return _measure_short(e, r, n, thr, log)
    search = int(min(30, max(2, total / 8)))
    bounds = [0.0] + sorted(b for b in branches if 1 < b < min(duration, total) - 1) + [total]
    progress(0.0, "замер сдвига: огибающие")
    E_, R_ = _sync_env(e, n, runner.check), _sync_env(r, n, runner.check)
    peaks = []
    path = _sync_path(E_, R_, e, thr, search, bounds, runner.check,
                      lambda f: progress(0.1 + 0.6 * f, f"замер сдвига: {fmt_time(int(f * 10) * total / 10)} из {fmt_time(total)}"), peaks)
    path, swing, swing_ok, cuts, notes = _sync_swing(E_, R_, e, r, path, peaks, bounds, search)
    at = np.array([p[1] for p in path])
    pts, M = [], 400
    for k, (a0, a1) in enumerate(zip(bounds, bounds[1:])):
        m0, m1 = a0 + (0.3 if k else 1.0), a1 - (0.3 if a1 < total else 1.0)
        W = int(min(4.0, m1 - m0) * FS)
        for i, st in enumerate(range(int(m0 * FS), int(m1 * FS) - W + 1, max(W, FS)) if W >= FS else ()):
            if i % 10 == 0:
                runner.check()
                progress(0.7 + 0.3 * st / n, f"точный замер: {fmt_time(st / FS)} из {fmt_time(total)}")
            t = (st + W / 2) / FS
            _, _, L, z, _ = path[min(len(path) - 1, int(np.searchsorted(at, t)))]
            rs, a = st - int(round(L)) - M, bandfilt(e[st:st + W])
            if rs < 0 or rs + W + 2 * M > len(r) or float(np.dot(a, a)) < W * thr:
                continue
            s, cc, _ = xlag(a, bandfilt(r[rs:rs + W + 2 * M]), M)
            on_ = swing[min(len(path) - 1, int(np.searchsorted(at, t)))]
            if cc > 0.6 and ((z < SYNC_OK and not on_) or abs(M - s) <= 0.008 * FS):
                pts.append((t, int(round(L)) + M - s, True))
    exact = np.array([p[0] for p in pts] or [-1e9])
    seen = [float(np.min(np.abs(exact - (a + b) / 2))) <= 2.0 for a, b, *_ in path]
    pts = sorted(pts + [((a + b) / 2, L, False) for (a, b, L, z, _), x in zip(path, seen) if z >= SYNC_OK and not x])

    ok = [x or z >= SYNC_OK or sw for (_, _, _, z, _), x, sw in zip(path, seen, swing_ok)]
    n_loud = sum(1 for x in path if x[4])
    n_ok = sum(1 for x, p in zip(ok, path) if x and p[4])
    n_jump = sum(1 for p, q in zip(path, path[1:]) if abs(q[2] - p[2]) > SYNC_STEP * FS / 1000 and
                 not any(abs(q[0] - b) < 0.1 for b in bounds))
    if n_ok - 3 * n_jump < max(3, min(5, 0.7 * n_loud), SYNC_MIN * n_loud):
        if total < 40:
            return _measure_short(e, r, n, thr, log)
        raise RuntimeError("Не удалось сопоставить русскую дорожку с оригиналом: звук не похож. "
                           "Проверьте, что выбрана озвучка этого же фильма и той же версии.")
    n_ex = sum(p[2] for p in pts)
    if stat is not None:
        stat.update(exact=int(n_ex), ok=int(n_ok), loud=int(n_loud))
    log(f"  Сдвиг подтверждён в {n_ok} местах из {n_loud} (куски по {SYNC_BLK:.0f} с); точных замеров по форме волны — {n_ex}" +
        ("" if n_ex else "; озвучка сведена иначе, чем оригинал, — сдвиг по началам звуков (точность 1–2 мс)"))
    for t in notes:
        log(t)
    med = lambda g: (float(np.median([p[1] for p in g if p[2]] or [p[1] for p in g])), any(p[2] for p in g))
    segs, last = [], 0.0


    cut_at = []
    for lo, hi in cuts:
        t_ = (lo + hi) / 2
        if quiet is not None:
            try:
                L_ = path[min(len(path) - 1, int(np.searchsorted(at, lo)))][2]
                t_ = quiet(max(lo, t_ - 2.0), min(hi, t_ + 2.0), int(round(L_ * 3)))
            except Cancelled:
                raise
            except Exception as ex_:
                log(f"  ! Пауза для смены сдвига не найдена ({ex_}) — смена в {fmt_time(t_)}")
        cut_at.append(t_)
    for a0, a1 in zip(*(lambda b_: (b_, b_[1:]))(sorted(bounds + cut_at))):
        groups = []
        for p in (p for p in pts if a0 <= p[0] < a1):
            if groups:
                g, far = groups[-1], lambda q: q[1] - med(groups[-1])[0]
                prev = g[-1]
                if len(g) > 1 and min(abs(far(p)), abs(far(prev))) > SYNC_STEP * FS / 1000 and far(p) * far(prev) > 0:
                    groups.append([g.pop(), p])
                    continue
                g.append(p)
            else:
                groups.append([p])
        if not groups:
            segs.append([a0, segs[-1][1] if segs else None, 0, False])
            continue
        for k, g in enumerate(groups):
            (L, ex), at_ = med(g), a0
            if k:
                lo, hi = max(last + 0.5, groups[k - 1][-1][0] - SYNC_BLK / 2), g[0][0] + SYNC_BLK / 2
                at_ = _sync_cut(E_, R_, segs[-1][1], L, lo, hi)
                if quiet is not None:
                    try:
                        at_ = quiet(max(lo, at_ - 2.0), min(hi, at_ + 2.0), int(round(segs[-1][1] * 3)))
                    except Cancelled:
                        raise
                    except Exception as ex_:
                        log(f"  ! Пауза для смены сдвига не найдена ({ex_}) — смена в {fmt_time(at_)}")
            elif segs and segs[-1][1] is not None and not (ex and segs[-1][3]) and \
                    abs(L - segs[-1][1]) <= SYNC_STEP * FS / 1000:
                L, ex = segs[-1][1], segs[-1][3]
            segs.append([at_, L, len(g), ex])
            last = at_
    first = next(s[1] for s in segs if s[1] is not None)
    segs = [(round(t, 3), int(round((first if L is None else L) * 3)), k) for t, L, k, _ in segs]
    gap = []
    for (a, b, _, _, loud), x in zip(path + [(total, total, 0, 0, True)], ok + [True]):
        if loud and x:
            if sum(y - x for x, y in gap) > SYNC_GAP:
                log(f"  ! Сдвиг не подтверждён с {fmt_time(gap[0][0])} до {fmt_time(gap[-1][1])}: общих звуков с "
                    "оригиналом не слышно, взят соседний сдвиг — проверьте это место на слух")
            gap = []
        elif loud:
            gap.append((a, b))
    delays = []
    for t, d, _ in segs:
        if not delays or delays[-1][1] != d:
            delays.append((t, d))
    return delays, segs, len(pts)
