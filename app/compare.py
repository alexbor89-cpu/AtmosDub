



import os
import sys
import time
import threading
import subprocess

try:
    import numpy as np
except Exception:
    np = None

CMP_ENV = 240
CMP_MAX_LEN = 900.0
CMP_CAV_LAG = 0.076


def _cmp_tracks(ffprobe, src):
    info = ffprobe_json(ffprobe, src)
    return audio_tracks(info), info


def cmp_is_joc(src, tr):
    if not src.lower().endswith(".atmos"):
        return bool(tr.get("joc"))
    try:
        with open(src, encoding="utf-8") as f:
            return any(ln.strip().startswith("creationTool:") and "Cavern" in ln for ln in f)
    except Exception:
        return False


def cmp_as_51(tr):
    return dict(tr, joc=False, dtsx=False, as51=True) if tr.get("joc") or tr.get("dtsx") else tr


def cmp_default_tracks(trs, side, a_cur=None):
    joc = [i for i, t in enumerate(trs) if t.get("joc")]
    dtx = [i for i, t in enumerate(trs) if t.get("dtsx")]
    atm = [i for i, t in enumerate(trs) if t.get("atmos")] + joc + dtx or list(range(len(trs)))
    if side == "A":
        return next((i for i in atm if (trs[i].get("lang") or "").startswith("en")), atm[0])
    oth = [i for i in atm if i != a_cur]
    if joc:
        if not oth:
            oth = [i for i in range(len(trs)) if i != a_cur]
        if a_cur in joc:
            oth.sort(key=lambda i: i not in joc)
        if oth and oth[0] in joc:
            oth.sort(key=lambda i: (i not in joc, (trs[i].get("lang") or "") not in ("rus", "ru")))
    return oth[0] if oth else atm[0]


def cmp_load(tools, src, tr, a, dur, tmpd, R, log, prog, drc0=False):
    os.makedirs(tmpd, exist_ok=True)
    if src.lower().endswith(".atmos") or av_has_obj(tr):
        atm, start = av_cut_and_decode(tools, src, tr["index"] if tr else 0, a, dur, tmpd, R, log, prog)
        text, an, mn, ids, beds = parse_atmos(atm)
        audio = os.path.join(os.path.dirname(atm), os.path.basename(an))
        off, size, nch = caf_data(audio)
        total = size // (nch * 3)
        import re
        bed = re.search(r"bedInstances:(.*?)(?:^\s*objects:|\Z)", text, re.M | re.S)
        bn = re.findall(r"channel:\s*(\w+)", bed.group(1)) if bed else []
        names = [AV_BED_RU.get(bn[k], bn[k]) if k < len(bn) else f"К{k + 1}" for k in range(beds)] + \
                [f"объект {k - beds + 1}" for k in range(beds, nch)]
        fh = open(audio, "rb")
        lock = threading.Lock()

        def read(f0, n):
            f0 = max(0, min(total, int(f0))); n = max(0, min(total - f0, int(n)))
            with lock:
                return av_read_caf(fh, off, nch, f0, n) if n else np.zeros((0, nch))
        close = fh.close
        kind = "atmos"
    else:
        prog(0.1, "разложение дорожки на каналы (ffmpeg)")
        atm = None
        nch = int(tr.get("channels") or 2)
        raw = os.path.join(tmpd, "каналы.f32")
        cmd = [tools["ffmpeg"], "-v", "error", "-y"]
        if drc0 and tr.get("codec") in ("ac3", "eac3"):
            cmd += ["-drc_scale", "0"]
        if a > 0:
            cmd += ["-ss", f"{a:.3f}"]
        cmd += ["-i", src, "-map", f"0:{tr['index']}", "-t", f"{dur:.3f}", "-ar", "48000", "-f", "f32le",
                "-acodec", "pcm_f32le", raw]
        code, o = R.run(cmd)
        if code != 0 or not os.path.isfile(raw):
            raise RuntimeError("ffmpeg не разложил дорожку:\n" + o[-600:])
        mm0 = np.memmap(raw, np.float32, "r")
        mm = mm0
        total = len(mm) // nch
        mm = mm[:total * nch].reshape(total, nch)
        lay = CMP_LAYOUTS.get(tr.get("layout") or "", None)
        names = lay if lay and len(lay) == nch else [f"канал {k + 1}" for k in range(nch)]
        start = a
        try:
            start = a + av_track_start(tools, src, tr["index"], a, R)
        except Exception:
            pass

        def read(f0, n):
            f0 = max(0, min(total, int(f0))); n = max(0, min(total - f0, int(n)))
            return np.asarray(mm[f0:f0 + n], np.float64)

        def close():
            try:
                mm0._mmap.close()
            except Exception:
                pass
        kind = "pcm"
    T = {"src": src, "track": tr, "kind": kind, "start": start, "atmos_path": atm if kind == "atmos" else None,
         "obj": _cmp_view(names, nch, total, read, close, R, lambda f, m=None: prog(0.55 + 0.25 * f, m))}
    if tr.get("joc") and kind == "atmos":
        T["start"] = cmp_start_joc(tools, src, tr["index"], a, T["obj"], tmpd, R)
        log(f"  начало куска в фильме: {T['start']:.3f} с")
    if kind == "atmos":
        prog(0.8, "сведение в 7.1")
        T["ch"] = cmp_render71(tools, atm, tmpd, R, log, lambda f, m=None: prog(0.8 + 0.2 * f, m))
        T["mpos"] = cmp_obj_pos(atm)
    else:
        T["ch"] = T["obj"]
    return T


def cmp_start_joc(tools, src, idx, a, V, tmpd, R):
    q = 48000 // CMP_ENV
    ks = [k for k, nm in enumerate(V["names"]) if nm != "Саб"]
    e = (V["env"][2][:60 * q, ks].astype(np.float64) ** 2).sum(1)
    n = min(len(e), 10 * q)
    if n < 2 * q or not np.any(e):
        return a - CMP_CAV_LAG
    c_ = np.concatenate([[0.0], np.cumsum(e)])
    f0 = int(np.argmax(c_[n:] - c_[:-n])) * CMP_ENV
    n *= CMP_ENV
    b0 = max(0.0, a - 8.0)
    tmp = os.path.join(tmpd, "начало.f32")
    code, o = R.run([tools["ffmpeg"], "-v", "error", "-y", "-drc_scale", "0", "-ss", f"{b0:.3f}", "-i", src, "-map", f"0:{idx}", "-t",
                     f"{(a - b0) + (f0 + n) / 48000 + 2:.3f}", "-af", "aresample=async=1:first_pts=0,pan=mono|c0=c0+c1+c2+c4+c5",
                     "-ar", "48000", "-f", "f32le", "-acodec", "pcm_f32le", tmp], quiet=True)
    try:
        y = np.fromfile(tmp, "<f4").astype(np.float64) if code == 0 else np.zeros(0)
    finally:
        try:
            os.remove(tmp)
        except Exception:
            pass
    y0 = min(f0, max(0, len(y) - n))
    y = y[y0:]
    x = V["read"](f0, n)[:, ks].sum(1)
    if len(y) >= n and np.any(y):
        N = 1 << int(len(x) + len(y)).bit_length()
        r = np.fft.irfft(np.fft.rfft(y, N) * np.conj(np.fft.rfft(x, N)), N)
        L = 48000
        r = np.concatenate([r[-L:], r[:len(y)]])
        k = int(np.argmax(r)) - L
        y_ = y[max(0, k):max(0, k) + n]
        if r[k + L] / (np.sqrt(np.sum(x ** 2) * np.sum(y_ ** 2)) + 1e-30) > 0.3:
            return b0 + (y0 + k - f0) / 48000
    return a - CMP_CAV_LAG


def _cmp_view(names, nch, total, read, close, R, prog):
    ne = total // CMP_ENV
    mn_ = np.zeros((ne, nch), np.float32); mx_ = np.zeros((ne, nch), np.float32); rm_ = np.zeros((ne, nch), np.float32)
    step = CMP_ENV * 2000
    for i0 in range(0, ne * CMP_ENV, step):
        R.check()
        n_ = min(step, ne * CMP_ENV - i0)
        x = read(i0, n_).reshape(-1, CMP_ENV, nch)
        e0 = i0 // CMP_ENV
        mn_[e0:e0 + len(x)] = x.min(1); mx_[e0:e0 + len(x)] = x.max(1)
        rm_[e0:e0 + len(x)] = np.sqrt(np.mean(x ** 2, 1))
        prog((i0 + n_) / max(1, ne * CMP_ENV), "расчёт волн")
    return {"names": names, "nch": nch, "total": total, "read": read, "env": (mn_, mx_, rm_), "close": close}


CMP_71 = ["Л", "П", "Ц", "Саб", "ЛБ", "ПБ", "ЛТ", "ПТ"]


def cmp_render71(tools, atm, tmpd, R, log, prog):
    fold = os.path.join(tmpd, "r71")
    ao_render_71(atm, fold, log, R)
    fs = sorted(f for f in os.listdir(fold) if f.lower().endswith(".wav"))
    if len(fs) != 8:
        raise RuntimeError(f"сведение 7.1: файлов {len(fs)} вместо 8")
    raw = os.path.join(tmpd, "7.1.f32")
    cmd = [tools["ffmpeg"], "-v", "error", "-y"]
    for f in fs:
        cmd += ["-i", os.path.join(fold, f)]
    cmd += ["-filter_complex", "".join(f"[{i}]" for i in range(8)) +
            "join=inputs=8:channel_layout=7.1:map=0.0-FL|1.0-FR|2.0-FC|3.0-LFE|4.0-SL|5.0-SR|6.0-BL|7.0-BR",
            "-f", "f32le", "-acodec", "pcm_f32le", raw]
    code, o = R.run(cmd, quiet=True)
    import shutil
    shutil.rmtree(fold, ignore_errors=True)
    if code != 0 or not os.path.isfile(raw):
        raise RuntimeError("ffmpeg не собрал 7.1:\n" + o[-400:])
    mm0 = np.memmap(raw, np.float32, "r")
    mm = mm0
    total = len(mm) // 8
    mm = mm[:total * 8].reshape(total, 8)
    perm = [0, 1, 2, 3, 6, 7, 4, 5]

    def read(f0, n):
        f0 = max(0, min(total, int(f0))); n = max(0, min(total - f0, int(n)))
        return np.asarray(mm[f0:f0 + n][:, perm], np.float64)

    def close():
        try:
            mm0._mmap.close()
        except Exception:
            pass
    V = _cmp_view(CMP_71, 8, total, read, close, R, prog)
    V["raw"] = raw
    return V


def cmp_obj_pos(atm):
    base = os.path.dirname(os.path.abspath(atm))
    text, an, mn, ids, beds = parse_atmos(atm)
    try:
        pos = parse_meta_pos(os.path.join(base, os.path.basename(mn)))
    except Exception:
        return None
    out = {}
    for k, oid in enumerate(ids):
        if oid in pos:
            out[beds + k] = (np.asarray(pos[oid][0], float) / 48000.0, np.asarray(pos[oid][1], float)[:, :3])
    return out


def cmp_same_objects(A, B):
    pa, pb = A.get("mpos"), B.get("mpos")
    if not pa or not pb or set(pa) != set(pb):
        return False
    sa, sb = float(A.get("start") or 0.0), float(B.get("start") or 0.0)
    t0 = max(sa, sb)
    t1 = min(sa + A["ch"]["total"] / 48000.0, sb + B["ch"]["total"] / 48000.0)
    if t1 <= t0:
        return False
    tg = np.linspace(t0, t1, 400)

    def at(P_, st):
        tm, ps = P_
        j = np.clip(np.searchsorted(tm, tg - st, side="right") - 1, 0, len(tm) - 1)
        return ps[j]
    return all(float(np.median(np.linalg.norm(at(pa[k], sa) - at(pb[k], sb), axis=1))) < 0.35 for k in pa)


CMP_PAIR_MIN = 0.2


def cmp_match_objects(A, B, shift):
    TA, TB = A["obj"], B["obj"]
    oa = [k for k, nm in enumerate(TA["names"]) if nm.startswith("объект")]
    ob = [k for k, nm in enumerate(TB["names"]) if nm.startswith("объект")]
    if not oa or not ob:
        return {}
    D = 10
    ra, rb = TA["env"][2], TB["env"][2]
    na, nb_ = len(ra) // D, len(rb) // D
    pa = (ra[:na * D].astype(np.float64) ** 2).reshape(na, D, -1).mean(1)[:, oa]
    pb = (rb[:nb_ * D].astype(np.float64) ** 2).reshape(nb_, D, -1).mean(1)[:, ob]
    off = int(round(shift / (CMP_ENV * D / 48000.0)))
    i0, i1 = max(0, off), min(na, nb_ + off)
    if i1 - i0 < 20:
        return {}
    pa = pa[i0:i1]; pb = pb[i0 - off:i1 - off]
    sa = pa.mean(0) + 1e-20; sb = pb.mean(0) + 1e-20
    Xa = pa / sa; Xb = pb / sb
    M = np.full((len(ob), len(oa)), 1.0 / len(oa))
    AA = Xa.T @ Xa; BA = Xb.T @ Xa
    for _ in range(300):
        M *= BA / (M @ AA + 1e-12)
    flow = M * (sb[:, None] / sa[None, :])
    frac = flow / (flow.sum(0, keepdims=True) + 1e-20)
    pos_a, pos_b = A.get("mpos"), B.get("mpos")
    PA = PB = None
    if pos_a and pos_b and len(pos_a) == len(oa) and len(pos_b) == len(ob):
        PA = dict(zip(oa, (pos_a[q] for q in sorted(pos_a)))); PB = dict(zip(ob, (pos_b[q] for q in sorted(pos_b))))
    tg = (np.arange(i0, i1) + 0.5) * (CMP_ENV * D / 48000.0)
    sa0 = 0.0

    def at(P_, t_):
        tm, ps = P_
        j = np.clip(np.searchsorted(tm, t_, side="right") - 1, 0, len(tm) - 1)
        return ps[j]
    out = {}
    for i, ka in enumerate(oa):
        res = []
        for j, kb in enumerate(ob):
            c = float(frac[j, i])
            if PA is not None:
                d = float(np.median(np.linalg.norm(at(PA[ka], tg + sa0) - at(PB[kb], tg + sa0 - shift), axis=1)))
                c = 0.8 * float(np.exp(-d / 0.1)) + 0.2 * c
            res.append((kb, round(max(0.0, c), 3)))
        res.sort(key=lambda r: -r[1])
        out[ka] = res
    return out


CMP_JOC_SURE = 0.6
CMP_JOC_MIN = 0.35
CMP_JOC_SEC = 60


def cmp_assign(S):
    nr, nc = S.shape
    n = max(nr, nc)
    C = np.zeros((n + 1, n + 1))
    C[1:nr + 1, 1:nc + 1] = -S
    u, v = np.zeros(n + 1), np.zeros(n + 1)
    p, way = np.zeros(n + 1, int), np.zeros(n + 1, int)
    for i in range(1, n + 1):
        p[0] = i
        j0 = 0
        mv, used = np.full(n + 1, np.inf), np.zeros(n + 1, bool)
        while True:
            used[j0] = True
            cur = C[p[j0]] - u[p[j0]] - v
            cur[used] = np.inf
            cur[0] = np.inf
            b_ = cur < mv
            mv[b_] = cur[b_]; way[b_] = j0
            j1 = int(np.argmin(np.where(used, np.inf, mv)))
            d = mv[j1]
            u[p[used]] += d; v[used] -= d; mv[~used] -= d
            j0 = j1
            if p[j0] == 0:
                break
        while j0:
            p[j0] = p[way[j0]]; j0 = way[j0]
    out = [None] * nr
    for j in range(1, nc + 1):
        if 1 <= p[j] <= nr:
            out[p[j] - 1] = j - 1
    return out


def cmp_match_joc(A, B, shift, R=None, prog=lambda *a: None):
    TA, TB = A["obj"], B["obj"]
    oa = [k for k, nm in enumerate(TA["names"]) if nm.startswith("объект")]
    ob = [k for k, nm in enumerate(TB["names"]) if nm.startswith("объект")]
    L = TI_BLK
    s0 = int(round(shift * 48000))
    a0, b0 = max(0, s0), max(0, -s0)
    nb = min(TA["total"] - a0, TB["total"] - b0) // L
    if not oa or not ob or nb < 2:
        return {}, {}

    def lev(T, ks, f0):
        e0, q = f0 // CMP_ENV, L // CMP_ENV
        r_ = T["env"][2][e0:e0 + nb * q, ks].astype(np.float64) ** 2
        return r_[:len(r_) // q * q].reshape(-1, q, len(ks)).mean(1)
    ea, eb = lev(TA, oa, a0), lev(TB, ob, b0)
    nb = min(nb, len(ea), len(eb))
    ea, eb = ea[:nb], eb[:nb]
    mx = int(CMP_JOC_SEC * 48000 / L)
    if nb > mx:
        e_ = np.concatenate([ea, eb], 1)
        top = np.argsort(-e_, 0)[:max(1, mx * 2 // 3 // e_.shape[1])]
        blk = set(top[np.take_along_axis(e_, top, 0) > 1e-9].tolist())
        for i in np.random.RandomState(0).permutation(np.linspace(0, nb - 1, mx).astype(int)):
            if len(blk) >= mx:
                break
            blk.add(int(i))
        blk = np.array(sorted(blk))
    else:
        blk = np.arange(nb)
    P_ = []
    for i in range(0, len(blk), 20):
        if R is not None:
            R.check()
        prog(i / len(blk), "подбор пар объектов по звуку")
        xa, xb = (np.concatenate([T["read"](f0 + int(j) * L, L)[:, ks] for j in blk[i:i + 20]])
                  for T, ks, f0 in ((TA, oa, a0), (TB, ob, b0)))
        P_.append(ti_same(xb, xa, len(ob), len(oa))[2])
    pp = np.nan_to_num(np.concatenate(P_, -1))
    ea, eb = ea[blk], eb[blk]
    w = np.sqrt(ea.T[:, None] * eb.T[None])
    Sm = (pp * w).sum(-1) / (w.sum(-1) + 1e-15)
    qa, qb = ea.max(0) < 1e-9, eb.max(0) < 1e-9
    Sm[qa] = 0; Sm[:, qb] = 0
    Sm[np.ix_(qa, qb)] = 1.0
    near = np.zeros_like(Sm)
    ma, mb = A.get("mpos"), B.get("mpos")
    if ma and mb and len(ma) == len(oa) and len(mb) == len(ob):
        tm = (blk + 0.5) * L / 48000.0

        def at(q_, t_):
            return q_[1][np.clip(np.searchsorted(q_[0], t_, side="right") - 1, 0, len(q_[0]) - 1)]
        xa = [at(ma[k], tm + a0 / 48000.0) for k in sorted(ma)]
        xb = [at(mb[k], tm + b0 / 48000.0) for k in sorted(mb)]
        near = np.array([[np.exp(-np.mean(np.linalg.norm(p_ - q_, axis=1)) / 0.3) for q_ in xb] for p_ in xa])
    one = len(oa) == len(ob) and bool(A.get("joc")) and bool(B.get("joc"))
    W_ = Sm + 0.1 * near + (0.02 * np.eye(len(oa)) if one else 0.0)
    best = cmp_assign(W_) if one else [int(j) for j in W_.argmax(1)]
    pairs, doubt = {}, {}
    for i, ka in enumerate(oa):
        j = best[i]
        rest = sorted((q for q in range(len(ob)) if q != j), key=lambda q: -Sm[i, q])
        pairs[ka] = [(ob[q], round(float(min(1.0, Sm[i, q])), 3)) for q in ([j] if j is not None else []) + rest]
        left = one and (near[i, j] > 0.5 or max(Sm[i].max(), Sm[:, j].max()) < CMP_JOC_MIN)
        if j is None or (Sm[i, j] < CMP_JOC_MIN and not left):
            doubt[ka] = ""
        elif Sm[i, j] < CMP_JOC_SURE or (rest and Sm[i, rest[0]] > Sm[i, j] + 0.05):
            doubt[ka] = "?"
    return pairs, doubt


def cmp_obj_rows(A, B, pairs, manual, doubt=None):
    rows = [r for r in cmp_rows(A, B) if not r[0].startswith("объект")]
    used = set()
    for ka, nm in enumerate(A["names"]):
        if not nm.startswith("объект"):
            continue
        cand = pairs.get(ka) or []
        if ka in manual:
            kb = manual[ka]
            how = "вручную"
        else:
            kb = cand[0][0] if cand and cand[0][1] >= CMP_PAIR_MIN else None
            if doubt is not None:
                kb = cand[0][0] if cand and doubt.get(ka) != "" else None
            how = None
        sc = next((c for k_, c in cand if k_ == kb), None)
        if kb is None:
            lab = f"{nm}\n↔ B: нет пары"
        else:
            used.add(kb)
            lab = f"{nm}\n↔ B {B['names'][kb].replace('объект ', 'об. ')}" + (
                f" ({how})" if how else (f" ({sc:.2f}{(doubt or {}).get(ka, '')})" if sc is not None else ""))
        rows.append((lab, ka, kb))
    for kb, nm in enumerate(B["names"]):
        if nm.startswith("объект") and kb not in used:
            rows.append((f"B {nm}\nбез пары", None, kb))
    return rows


CMP_LAYOUTS = {
    "5.1": ["Л", "П", "Ц", "Саб", "ЛТ", "ПТ"], "5.1(side)": ["Л", "П", "Ц", "Саб", "ЛБ", "ПБ"],
    "7.1": ["Л", "П", "Ц", "Саб", "ЛТ", "ПТ", "ЛБ", "ПБ"],
}


def av_track_start(tools, src, idx, a, R):
    code, o = R.run([tools["ffprobe"], "-v", "error", "-read_intervals", f"{max(0.0, a):.3f}%+#1", "-select_streams",
                     str(idx), "-show_entries", "packet=pts_time", "-of", "csv=p=0", src], quiet=True)
    t = float(o.strip().splitlines()[0]) if code == 0 and o.strip() else a
    return max(0.0, t - a)


def cmp_align(A, B, max_s=2.0):
    ea = np.sqrt(np.sum(A["env"][2].astype(np.float64) ** 2, 1)); eb = np.sqrt(np.sum(B["env"][2].astype(np.float64) ** 2, 1))
    ea = np.log10(ea + 1e-6); eb = np.log10(eb + 1e-6)
    ea -= ea.mean(); eb -= eb.mean()
    L = int(max_s * 48000 / CMP_ENV)
    n = min(len(ea), len(eb))
    best = (-2.0, 0)
    for s in range(-L, L + 1):
        x = ea[max(0, s):n + min(0, s)]; y = eb[max(0, -s):n - max(0, s)]
        m = min(len(x), len(y))
        if m < 200:
            continue
        c = float(np.corrcoef(x[:m], y[:m])[0, 1])
        if c > best[0]:
            best = (c, s)
    return best[1] * CMP_ENV / 48000, best[0]


def cmp_close(T):
    if not T:
        return
    for v in {id(T["obj"]): T["obj"], id(T["ch"]): T["ch"]}.values():
        try:
            v["close"]()
        except Exception:
            pass


def cmp_align_lfe(VA, VB, max_s=3.0):
    if "Саб" not in VA["names"] or "Саб" not in VB["names"]:
        return None
    ka, kb = VA["names"].index("Саб"), VB["names"].index("Саб")
    n = int(min(VA["total"], VB["total"], 48000 * 90))
    x = VA["read"](0, n)[:, ka]; y = VB["read"](0, n)[:, kb]
    if not (np.any(x) and np.any(y)):
        return None
    N = 1 << int(2 * n - 1).bit_length()
    r = np.fft.irfft(np.fft.rfft(x, N) * np.conj(np.fft.rfft(y, N)), N)
    L = int(max_s * 48000)
    cand = np.concatenate([r[:L + 1], r[-L:]])
    lags = np.concatenate([np.arange(L + 1), np.arange(-L, 0)])
    i = int(np.argmax(np.abs(cand)))
    c = float(cand[i] / np.sqrt(np.sum(x ** 2) * np.sum(y ** 2)))
    if c < 0.6:
        return None
    return lags[i] / 48000, c


def cmp_align_joc(VA, VB, max_s=3.0):
    com = [(ka, VB["names"].index(nm)) for ka, nm in enumerate(VA["names"]) if nm != "Саб" and nm in VB["names"]]
    n = int(min(VA["total"], VB["total"], 1 << 20))
    if not com or n < 48000:
        return None
    ka, kb = [c[0] for c in com], [c[1] for c in com]
    ea, eb = (V["env"][2][:, k].astype(np.float64) ** 2 for V, k in ((VA, ka), (VB, kb)))
    m, q = min(len(ea), len(eb)), n // CMP_ENV
    c_ = np.concatenate([[0.0], np.cumsum(np.minimum(ea[:m].sum(1), eb[:m].sum(1)))])
    f0 = int(np.argmax(c_[q:] - c_[:-q])) * CMP_ENV if m > q else 0
    lo = np.minimum(ea[f0 // CMP_ENV:][:q].mean(0), eb[f0 // CMP_ENV:][:q].mean(0))
    use = [i for i in np.argsort(-lo)[:4] if lo[i] > 1e-9]
    if not use:
        return None
    xa, xb = VA["read"](f0, n), VB["read"](f0, n)
    N = 1 << int(2 * n - 1).bit_length()
    L = int(max_s * 48000)
    tot, per = np.zeros(2 * L + 1), []
    for i in use:
        x, y = xa[:, ka[i]], xb[:, kb[i]]
        X = np.zeros(N, np.complex128)
        X[:N // 2 + 1] = np.fft.rfft(x, N) * np.conj(np.fft.rfft(y, N))
        X[1:N // 2] *= 2
        r_ = np.abs(np.fft.ifft(X))
        r_ = np.concatenate([r_[-L:], r_[:L + 1]]) / (np.sqrt(np.sum(x ** 2) * np.sum(y ** 2)) + 1e-30)
        per.append(r_); tot += r_
    k = int(np.argmax(tot))
    c = max(float(r_[k]) for r_ in per)
    return ((k - L) / 48000, c) if c >= 0.2 else None


def cmp_rows(A, B):
    rows, used = [], set()
    for ka, nm in enumerate(A["names"]):
        kb = B["names"].index(nm) if (B and nm in B["names"]) else None
        if kb is not None:
            used.add(kb)
        rows.append((nm, ka, kb))
    if B:
        for kb, nm in enumerate(B["names"]):
            if kb not in used:
                rows.append((nm, None, kb))
    return rows


def cmp_window(T, k, t0, t1, npx, offs=0.0):
    sr = 48000
    f0, f1 = (t0 - offs) * sr, (t1 - offs) * sr
    per = (f1 - f0) / npx
    if per >= CMP_ENV:
        mn_, mx_, rm_ = T["env"]
        e0, e1 = f0 / CMP_ENV, f1 / CMP_ENV
        idx = np.linspace(e0, e1, npx + 1)
        lo = np.clip(np.floor(idx[:-1]).astype(int), 0, len(rm_))
        hi = np.clip(np.maximum(np.ceil(idx[1:]).astype(int), lo + 1), 0, len(rm_))
        out = np.full((3, npx), np.nan)
        ok = hi > lo
        if not ok.any():
            return out
        s0 = int(lo[ok].min()); s1 = int(hi[ok].max())
        cm = np.concatenate([[0.0], np.cumsum(rm_[s0:s1, k].astype(np.float64) ** 2)])
        out[2, ok] = np.sqrt((cm[hi[ok] - s0] - cm[lo[ok] - s0]) / (hi[ok] - lo[ok]))
        q = np.flatnonzero(ok)
        li = lo[q] - s0
        out[0, q] = np.minimum.reduceat(mn_[s0:s1, k], li)
        out[1, q] = np.maximum.reduceat(mx_[s0:s1, k], li)
        return out
    a_ = int(max(0, np.floor(f0))); b_ = int(min(T["total"], np.ceil(f1)))
    out = np.full((3, npx), np.nan)
    if b_ - a_ < 2:
        return out
    x = _cmp_raw(T, a_, b_)[:, k].astype(np.float64)
    pos = (np.arange(a_, b_) - f0) / max(per, 1e-9)
    bi = np.clip(pos.astype(int), 0, npx - 1)
    ok = (pos >= 0) & (pos < npx)
    bi, xv = bi[ok], x[ok]
    if not len(bi):
        return out
    cnt = np.bincount(bi, minlength=npx)
    s2 = np.bincount(bi, weights=xv ** 2, minlength=npx)
    has = cnt > 0
    out[2, has] = np.sqrt(s2[has] / cnt[has])
    st_ = np.flatnonzero(np.r_[True, np.diff(bi) != 0])
    pix = bi[st_]
    out[0, pix] = np.minimum.reduceat(xv, st_)
    out[1, pix] = np.maximum.reduceat(xv, st_)
    return out


CMP_BANDS = ((20, 300, "низ"), (300, 4000, "середина"), (4000, 20000, "верх"))
CMP_BBLK = 24000


def cmp_bands(T, blocks, offs=0.0, budget=0.25):
    import time as _t
    cache = T.setdefault("_bands", {}).setdefault(round(float(offs), 4), {})
    B = CMP_BBLK
    o_ = int(round(offs * 48000))
    fr = np.fft.rfftfreq(B, 1 / 48000)
    ms = [(fr >= lo) & (fr < hi) for lo, hi, _ in CMP_BANDS]
    nch = T["nch"]
    t0 = _t.time()
    full = True
    for i in sorted(set(int(v) for v in blocks)):
        if i in cache:
            continue
        if _t.time() - t0 > budget:
            full = False
            break
        a_ = i * B - o_
        if i < 0 or a_ < 0 or a_ + B > T["total"]:
            cache[i] = np.full((nch, len(ms)), np.nan)
            continue
        x = np.asarray(T["read"](a_, B), np.float64)
        P = np.abs(np.fft.rfft(x, axis=0)) ** 2
        cache[i] = np.stack([P[m].sum(0) for m in ms], 1)
    E = np.full((len(blocks), nch, len(ms)), np.nan)
    for j, i in enumerate(blocks):
        v = cache.get(int(i))
        if v is not None:
            E[j] = v
    return E, full


CMP_CHUNK = 24000
CMP_CACHE_MB = 200


def _cmp_raw(T, a_, b_):
    from collections import OrderedDict
    cc = T.setdefault("_cc", OrderedDict())
    parts = []
    for c in range(a_ // CMP_CHUNK, (b_ - 1) // CMP_CHUNK + 1):
        blk = cc.get(c)
        if blk is None:
            blk = np.asarray(T["read"](c * CMP_CHUNK, CMP_CHUNK), np.float32)
            cc[c] = blk
            T["_ccb"] = T.get("_ccb", 0) + blk.nbytes
            while T["_ccb"] > CMP_CACHE_MB * 2 ** 20 and len(cc) > 4:
                _, old = cc.popitem(last=False)
                T["_ccb"] -= old.nbytes
        else:
            cc.move_to_end(c)
        parts.append(blk)
    x = parts[0] if len(parts) == 1 else np.concatenate(parts)
    o_ = a_ - (a_ // CMP_CHUNK) * CMP_CHUNK
    return x[o_:o_ + (b_ - a_)]


def run_compare(argv):
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    if np is None:
        messagebox.showerror("Сравнение дорожек", "Нужен NumPy (папка lib программы).")
        return
    settings = load_settings()
    win_dpi_setup(settings)
    PANEL = PAL["PANEL"]
    TXT, MUT, ACC = PAL["TXT"], PAL["MUT"], PAL["ACC"]
    CA, CB, CUR = "#4fa3ff", "#ff9a3c", "#ff4f6a"
    root, Btn = ui_proc_window("Сравнение дорожек", settings, "сравнение", (1500, 980))

    tools = {n: find_tool(n, settings) for n in ("ffmpeg", "ffprobe", "truehdd")}
    S = {"A": None, "B": None, "rows": [], "shift": 0.0, "v0": 0.0, "v1": 10.0, "cur": 0.0, "sel": None,
         "play": None, "play_t0": 0.0, "play_at": 0.0, "play_side": None, "busy": False, "tmp": None,
         "files": {"A": None, "B": None}, "tracks": {"A": [], "B": []}}
    ROW_H = sp(64)
    Q = []

    def pump():
        while Q:
            try:
                Q.pop(0)()
            except Exception as ex:
                act_log("сравнение", f"окно: {ex}")
        root.after(50, pump)

    top = ttk.Frame(root, style="Card.TFrame", padding=(sp(16), sp(12)))
    top.pack(fill="x", padx=sp(8), pady=(sp(8), sp(8)))
    vf = {"A": tk.StringVar(), "B": tk.StringVar()}
    cbs = {}
    for r_, side, col in ((0, "A", CA), (1, "B", CB)):
        tk.Label(top, text=side, bg=col, fg="black", font="AD.Label", padx=sp(8)).grid(
            row=r_, column=0, sticky="nsw", pady=sp(4))
        e_ = ttk.Entry(top, textvariable=vf[side], width=16)
        e_.grid(row=r_, column=1, sticky="we", padx=sp(8), pady=sp(4))

        def pick(sd=side):
            p_ = filedialog.askopenfilename(parent=root, title=f"Файл для {sd}",
                                            filetypes=[("Видео и звук", "*.mkv *.mka *.mp4 *.m2ts *.thd *.atmos *.wav "
                                                                         "*.flac *.ac3 *.eac3 *.ec3"), ("Все файлы", "*.*")])
            if p_:
                set_file(sd, p_)
        Btn(top, text="Файл…", command=pick).grid(row=r_, column=2, pady=sp(4))
        cb = ttk.Combobox(top, state="readonly", width=16)
        cb.grid(row=r_, column=3, sticky="we", padx=(sp(8), 0), pady=sp(4))
        cbs[side] = cb
    top.columnconfigure(1, weight=1)
    top.columnconfigure(3, weight=1)
    rowp = flow_row(top, gap=sp(8), rowgap=sp(4))
    rowp.grid(row=2, column=0, columnspan=4, sticky="we", pady=(sp(8), 0))
    rowp.add(ttk.Label(rowp, text="Начало", style="Card.TLabel"))
    start_v = tk.StringVar(value="0:00:00")
    rowp.add(ttk.Entry(rowp, textvariable=start_v, width=10), keep=True)
    rowp.add(ttk.Label(rowp, text="Длительность, с", style="Card.TLabel"), gap=sp(16))
    len_v = tk.StringVar(value="60")
    rowp.add(ttk.Entry(rowp, textvariable=len_v, width=6), keep=True)
    b_go = Btn(rowp, text="Разобрать обе", kind="primary")
    rowp.add(b_go, gap=sp(16))
    prg = ttk.Progressbar(rowp, length=sp(240), mode="determinate", maximum=1.0)
    rowp.add(prg, gap=sp(12))
    stat_v = tk.StringVar(value="Выберите файл (можно один: в сэмпле с оригиналом обе дорожки Atmos в одном файле)")
    ui_wrap(ttk.Label(top, textvariable=stat_v, style="Muted.TLabel", justify="left")).grid(
        row=3, column=0, columnspan=4, sticky="we", pady=(sp(8), 0))

    ctlw = ttk.Frame(root, style="Card.TFrame", padding=(sp(16), sp(8)))
    ctlw.pack(fill="x", padx=sp(8), pady=(0, sp(8)))
    ctl = flow_row(ctlw, gap=sp(8), rowgap=sp(4))
    ctl.pack(fill="x")
    mode_v = tk.StringVar(value="db")
    ctl.add(ttk.Radiobutton(ctl, text="Громкость (дБ)", variable=mode_v, value="db", command=lambda: draw()))
    ctl.add(ttk.Radiobutton(ctl, text="Волны", variable=mode_v, value="wave", command=lambda: draw()))
    ctl.add(ttk.Radiobutton(ctl, text="Тембр (низ / середина / верх)", variable=mode_v, value="bands",
                            command=lambda: draw()))
    view_v = tk.StringVar(value="ch")
    ctl.add(ttk.Radiobutton(ctl, text="Каналы 7.1", variable=view_v, value="ch", command=lambda: set_view()),
            gap=sp(24))
    ctl.add(ttk.Radiobutton(ctl, text="Объекты", variable=view_v, value="obj", command=lambda: set_view()))
    diff_v = tk.BooleanVar(value=True)
    ctl.add(ttk.Checkbutton(ctl, text="Разница B − A", variable=diff_v, command=lambda: draw()))
    b_pa = Btn(ctl, text="A", icon="play")
    ctl.add(b_pa, gap=sp(24))
    b_pb = Btn(ctl, text="B", icon="play")
    ctl.add(b_pb, gap=sp(4), keep=True)
    b_st = Btn(ctl, icon="stop")
    ctl.add(b_st, gap=sp(4), keep=True)
    solo_v = tk.BooleanVar(value=False)
    ctl.add(ttk.Checkbutton(ctl, text="Только выбранная строка", variable=solo_v), gap=sp(16))
    hint_ = ttk.Frame(ctlw, style="Card.TFrame")
    hint_.pack(fill="x", pady=(sp(4), 0))
    shift_v = tk.StringVar(value="")
    ttk.Label(hint_, textvariable=shift_v, style="Muted.TLabel").pack(side="right", padx=(sp(16), 0))
    ui_wrap(ttk.Label(hint_, text="Tab — переключить A/B на ходу; пробел — пуск / стоп; колесо — масштаб, полоса "
                                  "снизу, Shift+колесо и перетаскивание — сдвиг", style="Muted.TLabel",
                      justify="left", width=20)).pack(side="left", fill="x", expand=True)

    body = ttk.Frame(root)
    body.pack(fill="both", expand=True, padx=sp(8), pady=(0, sp(8)))
    ruler = tk.Canvas(body, height=sp(26), bg=PANEL, highlightthickness=0)
    ruler.pack(fill="x")
    wrap = ttk.Frame(body)
    wrap.pack(fill="both", expand=True)
    cv = tk.Canvas(wrap, bg=PAL["LOG_BG"], highlightthickness=0)
    vsb = ttk.Scrollbar(wrap, orient="vertical", command=lambda *a: (cv.yview(*a), draw()))
    cv.configure(yscrollcommand=vsb.set)
    vsb.pack(side="right", fill="y")
    cv.pack(side="left", fill="both", expand=True)

    def on_hscroll(*a):
        if not S["A"]:
            return
        tot = S["A"]["ch"]["total"] / 48000
        span = S["v1"] - S["v0"]
        if a[0] == "moveto":
            v0 = float(a[1]) * tot
        else:
            n_ = int(a[1])
            v0 = S["v0"] + n_ * span * (0.9 if a[2] == "pages" else 0.1)
        v0 = min(max(0.0, v0), max(0.0, tot - span))
        S["v0"], S["v1"] = v0, v0 + span
        draw()
    hsb = ttk.Scrollbar(body, orient="horizontal", command=on_hscroll)
    hshown = [False]

    def hbar(on):
        if on and not hshown[0]:
            hsb.pack(side="bottom", fill="x", before=wrap)
            hshown[0] = True
        elif not on and hshown[0]:
            hsb.pack_forget()
            hshown[0] = False
    LBL = max(120, sp(150))

    def fmt_t(t):
        return fmt_time(max(0.0, t))[:-1]

    def set_file(side, path):
        vf[side].set(path)
        S["files"][side] = path
        try:
            trs, _ = _cmp_tracks(tools["ffprobe"], path) if not path.lower().endswith(".atmos") else (
                [{"index": 0, "label": "мастер .atmos", "atmos": True}], None)
        except Exception as ex:
            messagebox.showerror("Сравнение дорожек", f"Файл не прочитан:\n{path}\n\n{ex}", parent=root)
            return
        nt_ = joc_master_note(path)
        if nt_:
            messagebox.showwarning("Сравнение дорожек", nt_, parent=root)
        S["tracks"][side] = trs
        cbs[side].configure(values=[av_trk_label(t) for t in trs])
        if trs:
            cbs[side].current(cmp_default_tracks(trs, side, cbs["A"].current() if S["files"]["A"] == path else None))
        if side == "A" and not vf["B"].get():
            set_file("B", path)

    def parse_t(s):
        try:
            p_ = [float(x) for x in s.replace(",", ".").split(":")]
            v = 0.0
            for x in p_:
                v = v * 60 + x
            return v
        except Exception:
            return 0.0

    def go():
        if S["busy"]:
            return
        fa, fb = vf["A"].get().strip(), vf["B"].get().strip()
        if not (fa and os.path.isfile(fa)):
            messagebox.showinfo("Сравнение дорожек", "Выберите файл A.", parent=root)
            return
        if not (fb and os.path.isfile(fb)):
            fb = fa
        ia, ib = cbs["A"].current(), cbs["B"].current()
        if ia < 0 or ib < 0:
            messagebox.showinfo("Сравнение дорожек", "Выберите дорожки A и B.", parent=root)
            return
        ta, tb = S["tracks"]["A"][ia], S["tracks"]["B"][ib]
        a = parse_t(start_v.get())
        try:
            dur = min(CMP_MAX_LEN, max(2.0, float(len_v.get().replace(",", "."))))
        except Exception:
            dur = 60.0
        joc_a, joc_b = cmp_is_joc(fa, ta), cmp_is_joc(fb, tb)
        joc = joc_a or joc_b
        miss = [n for n in ("ffmpeg", "ffprobe") if not tools[n]] + \
               (["truehdd"] if any(t_.get("atmos") and not (joc and f_.lower().endswith(".atmos"))
                                   for f_, t_ in ((fa, ta), (fb, tb))) and not tools["truehdd"] else [])
        if miss:
            messagebox.showerror("Сравнение дорожек", "Не найдено: " + ", ".join(miss), parent=root)
            return
        no_dtx = False
        if (ta.get("dtsx") or tb.get("dtsx")) and not find_dtsx():
            if not messagebox.askyesno(
                    "Сравнение дорожек", AV_DTSX_NEED + "\n\nСравнить пока без объектов, как обычные дорожки "
                                                        "(каналы DTS раскодирует ffmpeg)?", parent=root):
                stat_v.set("Для объектов DTS:X нужен декодер DTS:X: основная программа → «Инструменты» → "
                           f"«{AV_DTSX_TOOL}» → «Скачать»")
                return
            no_dtx = True
            ta, tb = (dict(t_, dtsx=False, as51=True) if t_.get("dtsx") else t_ for t_ in (ta, tb))
            act_log("сравнение", "декодер DTS:X не установлен — DTS:X сравнивается без объектов, как обычная дорожка")
        no_cav = False
        if (ta.get("joc") or tb.get("joc")) and not find_cavernize():
            if not messagebox.askyesno(
                    "Сравнение дорожек", "Объекты DD+ Atmos раскрывает Cavernize — он ещё не установлен.\nОсновная программа → "
                                         "«Инструменты» → «Cavernize» → «Скачать».\n\nСравнить пока без объектов, как обычные "
                                         "дорожки 5.1?", parent=root):
                stat_v.set("Для объектов DD+ Atmos нужен Cavernize: основная программа → «Инструменты» → «Cavernize» → «Скачать»")
                return
            no_cav = True
            ta, tb = cmp_as_51(ta), cmp_as_51(tb)
            act_log("сравнение", "Cavernize не установлен — DD+ Atmos сравнивается как 5.1, без объектов")
        stop_play()
        for side in ("A", "B"):
            cmp_close(S[side])
            S[side] = None
        draw()
        S["busy"] = True
        b_go.configure(state="disabled")
        tmpd = os.path.join(os.path.dirname(os.path.abspath(fa)), "_Сравнение_временное")
        import shutil
        shutil.rmtree(tmpd, ignore_errors=True)
        for d_ in {S.get("tmp"), os.path.join(os.path.dirname(os.path.abspath(fb)), "_Сравнение_временное")}:
            if d_ and d_ != tmpd:
                shutil.rmtree(d_, ignore_errors=True)
        S["tmp"] = tmpd
        R = Runner(lambda m: act_log("сравнение", m))
        S["R"] = R
        res = {}
        if ta.get("dtsx") or tb.get("dtsx"):
            act_log("сравнение", AV_DTSX_NOTE)
        if joc:
            act_log("сравнение", "DD+ Atmos: " + ", ".join(
                f"{s_} — {os.path.basename(f_)}, {t_.get('label')}" for s_, f_, t_ in (("A", fa, ta), ("B", fb, tb))))

        def prog(f, msg=None, side=None):
            Q.append(lambda: (prg.configure(value=f), msg and stat_v.set(msg)))

        def job():
            try:
                for side, f_, t_, w_ in (("A", fa, ta, 0.0), ("B", fb, tb, 0.5)):
                    d_ = os.path.join(tmpd, side)
                    if os.path.isdir(d_):
                        shutil.rmtree(d_, ignore_errors=True)
                    lg_ = lambda m: act_log("сравнение", m)
                    pr_ = lambda f, m=None, s=side, w=w_: prog(w + 0.5 * f, f"{s}: {m}" if m else None)
                    try:
                        res[side] = cmp_load(tools, f_, t_, a, dur, d_, R, lg_, pr_, drc0=joc)
                    except Cancelled:
                        raise
                    except Exception as ex:
                        if not (t_.get("joc") or t_.get("dtsx")):
                            raise

                        act_log("сравнение", f"{side}: объекты " + ("DTS:X" if t_.get("dtsx") else "DD+ Atmos") +
                                f" не раскрыты — дальше без объектов, по каналам: {ex}")
                        res["no_obj"] = res.get("no_obj", []) + [side]
                        shutil.rmtree(d_, ignore_errors=True)
                        res[side] = cmp_load(tools, f_, cmp_as_51(t_), a, dur, d_, R, lg_, pr_, drc0=True)
                        res.setdefault("no_obj_x", []).append(bool(t_.get("dtsx")))
                    res[side]["joc"] = joc_a if side == "A" else joc_b
                A, B = res["A"], res["B"]
                same = os.path.normcase(os.path.abspath(fa)) == os.path.normcase(os.path.abspath(fb))
                jc_ = cmp_align_joc(A["ch"], B["ch"]) if joc else None
                lf_ = None if jc_ else cmp_align_lfe(A["ch"], B["ch"])
                if jc_:
                    sh, c_ = jc_
                    how = f"по звуку без сабвуфера, сходство {c_:.2f}"
                elif lf_:
                    sh, c_ = lf_
                    how = f"по сабвуферу, сходство {c_:.2f}"
                elif same:
                    sh = B["start"] - A["start"]
                    how = "по началу кусков"
                else:
                    sh, c_ = cmp_align(A["ch"], B["ch"])
                    how = f"по громкости, сходство {c_:.2f}"
                res["shift"], res["how"] = sh, how
                if joc:
                    act_log("сравнение", f"сдвиг B {sh * 1000:+.1f} мс ({how})")
                    if A["kind"] == "atmos" and B["kind"] == "atmos":
                        try:
                            res["pairs"], res["doubt"] = cmp_match_joc(
                                A, B, sh, R, lambda f, m=None: prog(0.97 + 0.03 * f, m))
                            act_log("сравнение", "пары объектов A ↔ B: " + ", ".join(
                                f"{A['obj']['names'][k_][7:]}↔" + (f"{B['obj']['names'][v_[0][0]][7:]} ({v_[0][1]:.2f}{res['doubt'].get(k_, '')})"
                                                                   if res["doubt"].get(k_) != "" else "нет")
                                for k_, v_ in res["pairs"].items()))
                        except Cancelled:
                            raise
                        except Exception as ex:
                            act_log("сравнение", f"подбор пар объектов: {ex}")
                Q.append(done)
            except Cancelled:
                for side in ("A", "B"):
                    cmp_close(res.get(side))
            except Exception as ex:
                for side in ("A", "B"):
                    cmp_close(res.get(side))
                e_ = str(ex)
                act_log("сравнение", "не удалось: " + e_)
                Q.append(lambda: (stat_v.set("Не удалось: " + e_[:200]), finish()))

        def done():
            S["A"], S["B"] = res["A"], res["B"]
            S["shift"] = res["shift"]
            jp_ = bool(res.get("pairs"))
            S["same_obj"] = not jp_ and cmp_same_objects(S["A"], S["B"])
            S["pairs"] = res["pairs"] if jp_ else None
            S["doubt"] = res["doubt"] if jp_ else None
            S["pairs_manual"] = {}
            strong_ = False
            if jp_:
                ok_ = [k_ for k_ in S["pairs"] if S["doubt"].get(k_) != ""]
                qs_ = sum(1 for v_ in S["doubt"].values() if v_ == "?")
                nums_ = all(S["B"]["obj"]["names"][S["pairs"][k_][0][0]] == S["A"]["obj"]["names"][k_] for k_ in ok_)
                view_v.set("obj" if sum(v_[0][1] >= CMP_JOC_MIN for v_ in S["pairs"].values()) * 2 >= len(S["pairs"]) else "ch")
                S["pairs_txt"] = (f"DD+ Atmos: пары объектов подобраны по звуку — {len(ok_)} из {len(S['pairs'])}" +
                                  (", номера совпадают" if ok_ and nums_ else "") +
                                  (f", сомнительных {qs_} (знак «?»)" if qs_ else "") +
                                  "; в скобках — сходство; правый щелчок по имени строки — выбрать пару вручную")
            elif not S["same_obj"] and S["A"]["kind"] == "atmos" and S["B"]["kind"] == "atmos":
                try:
                    S["pairs"] = cmp_match_objects(S["A"], S["B"], S["shift"])
                    strong_ = bool(S["pairs"]) and all(v_ and v_[0][1] >= 0.6 for v_ in S["pairs"].values())
                except Exception as ex:
                    act_log("сравнение", f"подбор пар объектов: {ex}")
                    S["pairs"] = {}
            if not jp_:
                view_v.set("obj" if (S["same_obj"] or strong_) else "ch")
            S["v0"], S["v1"] = 0.0, S["A"]["ch"]["total"] / 48000
            S["cur"] = 0.0
            shift_v.set(f"B сдвинута на {S['shift'] * 1000:+.1f} мс ({res['how']})")
            both_atm = S["A"]["kind"] == "atmos" and S["B"]["kind"] == "atmos"

            nx_ = [sd_ for sd_, x_ in zip(res.get("no_obj", []), res.get("no_obj_x", [])) if x_]
            no_j_ = [sd_ for sd_ in res.get("no_obj", []) if sd_ not in nx_]
            dx_ok_ = any(S[sd_]["kind"] == "atmos" and S[sd_]["track"].get("dtsx") for sd_ in ("A", "B"))
            dx_txt_ = ("DTS:X — без объектов, по каналам: " + (
                f"нужен декодер DTS:X («Инструменты» → «{AV_DTSX_TOOL}» → «Скачать»)" if no_dtx else
                "dtsx-decode не раскрыл дорожку " + " и ".join(nx_) + ", подробности — в «Журнале»")
                if no_dtx or nx_ else "")
            dx_note_ = "; DTS:X: объекты раскрыты экспериментальным декодером (dtsx-decode)" if dx_ok_ else ""
            stat_v.set(f"Разобрано {fmt_t(S['A']['ch']['total'] / 48000)}; " + (dx_txt_ + "; " if dx_txt_ else "") + (
                S["pairs_txt"] if jp_ else
                ("DD+ Atmos — как обычные 5.1, без объектов: " + (
                    "нужен Cavernize («Инструменты» → «Cavernize» → «Скачать»)" if no_cav else
                    "Cavernize не раскрыл дорожку " + " и ".join(no_j_) + ", подробности — в «Журнале»"))
                if no_cav or no_j_ else
                "объекты A и B — одни и те же: можно по объектам" if S["same_obj"] else
                ("объекты B после DME — с другими номерами: пары подобраны по месту и звуку (у каждой строки — "
                 "«↔ B об. N»); правый щелчок по имени строки — выбрать пару вручную" if strong_ else
                 None) or
                ("B перекодирован (DME): объекты там сгруппированы заново — сравнение по каналам 7.1; «объекты» — "
                 "пары подберутся сами по звуку и месту" if both_atm else "сравнение по каналам")) + dx_note_)
            finish()
            set_view()

        def finish():
            S["busy"] = False
            b_go.configure(state="normal")
            prg.configure(value=0)
        S["th"] = threading.Thread(target=job, daemon=True)
        S["th"].start()
    b_go.configure(command=go)

    def t2x(t, W):
        return LBL + (t - S["v0"]) / max(1e-9, S["v1"] - S["v0"]) * (W - LBL)

    def x2t(x, W):
        return S["v0"] + (x - LBL) / max(1, W - LBL) * (S["v1"] - S["v0"])

    window = cmp_window

    def VW(side):
        T = S[side]
        return T and T[view_v.get() if view_v.get() in T else "ch"]

    def set_view(*_):
        if not S["A"]:
            return
        if view_v.get() == "obj" and not S.get("same_obj"):
            if not (S["A"]["kind"] == "atmos" and S["B"] and S["B"]["kind"] == "atmos"):
                view_v.set("ch")
            else:
                if S.get("pairs") is None:
                    try:
                        S["pairs"] = cmp_match_objects(S["A"], S["B"], S["shift"])
                    except Exception as ex:
                        act_log("сравнение", f"подбор пар объектов: {ex}")
                        S["pairs"] = {}
                    np_ = sum(1 for v_ in S["pairs"].values() if v_ and v_[0][1] >= CMP_PAIR_MIN)
                    stat_v.set(f"Объекты B после DME сгруппированы заново — пары подобраны по звуку и месту: {np_} из "
                               f"{len(S['pairs'])}; правый щелчок по имени строки — выбрать пару вручную")
                S["rows"] = cmp_obj_rows(VW("A"), VW("B"), S["pairs"], S.setdefault("pairs_manual", {}), S.get("doubt"))
                S["sel"] = None
                cv.configure(scrollregion=(0, 0, 10, ROW_H * len(S["rows"])))
                cv.yview_moveto(0)
                draw()
                return
        S["rows"] = cmp_rows(VW("A"), VW("B"))
        S["sel"] = None
        cv.configure(scrollregion=(0, 0, 10, ROW_H * len(S["rows"])))
        cv.yview_moveto(0)
        draw()

    def db(v):
        return 20 * np.log10(np.maximum(v, 1e-7))

    pend = {"id": None}

    def draw(*_):
        if pend["id"] is None:
            pend["id"] = root.after_idle(draw_now)

    bands_more = {"need": False}

    def draw_now():
        pend["id"] = None
        cv.delete("all"); ruler.delete("all")
        S["imgs"] = []
        bands_more["need"] = False
        bands_more.pop("E", None)
        W = max(sp(400), cv.winfo_width()); H = max(sp(100), cv.winfo_height())
        A, B = VW("A"), VW("B")
        if not A:
            cv.create_text(W // 2, H // 2, text="Выберите файл и дорожки A и B — «Разобрать обе»", fill=MUT,
                           font="AD.Body", width=max(200, W - 40), justify="center")
            hbar(False)
            return
        tot_ = S["A"]["ch"]["total"] / 48000
        hbar(S["v1"] - S["v0"] < tot_ * 0.999)
        hsb.set(S["v0"] / max(1e-9, tot_), S["v1"] / max(1e-9, tot_))
        span = S["v1"] - S["v0"]
        steps = [0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300]
        stp = next((s for s in steps if span / s <= (W - LBL) / 90), 600)
        t_ = np.ceil(S["v0"] / stp) * stp
        while t_ <= S["v1"]:
            x = t2x(t_, W)
            ruler.create_line(x, sp(14), x, sp(26), fill=MUT)
            tf_ = S["A"]["start"] + t_
            lab = fmt_t(tf_) if stp >= 1 else f"{int(tf_ // 3600)}:{int(tf_ % 3600 // 60):02d}:{tf_ % 60:06.3f}"
            ruler.create_text(x + sp(3), sp(7), text=lab, fill=MUT, anchor="w", font="AD.Caption")
            t_ += stp
        ruler.create_text(sp(6), sp(13), text="время в фильме", fill=MUT, anchor="w", font="AD.Caption")
        npx = int(W - LBL)
        y_top = cv.canvasy(0)
        r0 = max(0, int(y_top // ROW_H)); r1 = min(len(S["rows"]), int((y_top + H) // ROW_H) + 1)
        mode = mode_v.get()
        for r in range(r0, r1):
            nm, ka, kb = S["rows"][r]
            y0 = r * ROW_H
            bgc = PAL["FIELD"] if S["sel"] == r else (PAL["BG"] if r % 2 else PAL["LOG_BG"])
            cv.create_rectangle(0, y0, W, y0 + ROW_H, fill=bgc, outline="")
            cv.create_line(0, y0 + ROW_H, W, y0 + ROW_H, fill=PAL["PANEL_ALT"])
            wa = window(A, ka, S["v0"], S["v1"], npx) if ka is not None else None
            wb = window(B, kb, S["v0"], S["v1"], npx, offs=S["shift"]) if kb is not None else None
            dtxt = ""
            if wa is not None and wb is not None:
                ra, rb = np.nanmean(wa[2] ** 2), np.nanmean(wb[2] ** 2)
                if ra > 0 and rb > 0:
                    dd = 10 * np.log10(rb / ra)
                    dtxt = f"B {dd:+.1f} дБ"
            two_ = "\n" in nm
            if two_:
                n1_, n2_ = nm.split("\n", 1)
                cv.create_text(sp(8), y0 + sp(12), text=n1_, fill=TXT, anchor="w", font="AD.Label")
                cv.create_text(sp(8), y0 + sp(29), text=n2_, fill=(CB if "вручную" in n2_ else MUT), anchor="w", font="AD.Small")
            else:
                cv.create_text(sp(8), y0 + sp(14), text=nm, fill=TXT, anchor="w", font="AD.Label")
            if dtxt:
                cv.create_text(sp(8), y0 + sp(46 if two_ else 34), text=dtxt, fill=(CB if "+" in dtxt else "#8fd18f") if abs(dd) >= 1 else MUT,
                               anchor="w", font="AD.Small")
            xs = LBL + np.arange(npx)
            if mode == "bands" and ka is not None and kb is not None:
                try:
                    if "E" not in bands_more:
                        if "bpx" not in S or S["bpx"][0] != (S["v0"], S["v1"], npx, S["shift"]):
                            tpx_ = S["v0"] + (np.arange(npx) + 0.5) / npx * (S["v1"] - S["v0"])
                            S["bpx"] = ((S["v0"], S["v1"], npx, S["shift"]), np.floor(tpx_ * 2).astype(int), {})
                        blk_, ecache_ = S["bpx"][1], S["bpx"][2]
                        if "full" not in ecache_:
                            Ea_, fa_ = cmp_bands(A, blk_, 0.0, budget=0.15)
                            Eb_, fb_ = cmp_bands(B, blk_, S["shift"], budget=0.15)
                            if fa_ and fb_:
                                ecache_["full"] = (Ea_, Eb_)
                            else:
                                bands_more["need"] = True
                        else:
                            Ea_, Eb_ = ecache_["full"]
                        bands_more["E"] = (Ea_, Eb_)
                    Ea_, Eb_ = bands_more["E"]
                    Ea = Ea_[:, ka]; Eb = Eb_[:, kb]
                except Exception as ex:
                    act_log("сравнение", f"тембр: {ex}")
                    Ea = Eb = None
                if Ea is not None:
                    ref = float(np.nanmax(Ea)) if np.isfinite(Ea).any() else 0.0
                    with np.errstate(divide="ignore", invalid="ignore"):
                        D_ = 10 * np.log10(Eb / Ea)
                        live_ = Ea > ref * 1e-6
                    hh = int((ROW_H - sp(10)) / 3)
                    f_ = np.clip((np.abs(D_) - 1.5) / 10.5, 0.0, 1.0)
                    rgb_ = np.empty(D_.shape + (3,), np.int32)
                    neg_ = D_ < 0
                    rgb_[..., 0] = np.where(neg_, 30 + 20 * f_, 80 + 175 * f_)
                    rgb_[..., 1] = np.where(neg_, 50 + 60 * f_, 50 + 90 * f_)
                    rgb_[..., 2] = np.where(neg_, 80 + 175 * f_, 30 + 10 * f_)
                    small_ = np.abs(D_) < 1.5
                    rgb_[small_] = _ui_rgb(PAL["FIELD"])
                    rgb_[~(live_ & np.isfinite(D_))] = _ui_rgb(PAL["LOG_BG"])
                    meds = []
                    img_ = tk.PhotoImage(width=npx, height=3 * hh)
                    for bi_ in range(3):
                        okm = live_[:, bi_] & np.isfinite(D_[:, bi_])
                        meds.append(float(np.median(D_[okm, bi_])) if okm.any() else None)
                        row_ = "{" + " ".join("#%02x%02x%02x" % tuple(c_) for c_ in rgb_[:, bi_].tolist()) + "}"
                        img_.put(" ".join([row_] * (hh - 1)), to=(0, bi_ * hh))
                    S.setdefault("imgs", []).append(img_)
                    cv.create_image(LBL, y0 + sp(4), image=img_, anchor="nw")
                    for bi_ in range(3):
                        cv.create_text(LBL + sp(4), y0 + sp(4) + bi_ * hh + hh / 2, text=CMP_BANDS[bi_][2], fill=MUT,
                                       anchor="w", font="AD.Caption")
                    txt_ = "  ".join(f"{CMP_BANDS[i][2][:3]} {m:+.1f}" for i, m in enumerate(meds) if m is not None)
                    if txt_:
                        cv.create_text(sp(8), y0 + ROW_H - sp(12), text=txt_, fill=MUT, anchor="w", font="AD.Caption")
            elif mode == "wave":
                hh = (ROW_H - sp(8)) / 4
                pk = 1e-4
                for w_ in (wa, wb):
                    if w_ is not None and np.isfinite(w_[:2]).any():
                        pk = max(pk, float(np.nanmax(np.abs(w_[:2]))))
                for w_, yc, col in ((wa, y0 + sp(4) + hh, CA), (wb, y0 + sp(4) + 3 * hh, CB)):
                    if w_ is None:
                        continue
                    sc = hh / pk
                    cv.create_line(LBL, yc, W, yc, fill=PAL["PANEL_ALT"])
                    ok_ = np.isfinite(w_[0])
                    for seg in np.split(np.arange(npx), np.flatnonzero(np.diff(ok_.astype(int))) + 1):
                        if not len(seg) or not ok_[seg[0]]:
                            continue
                        r_ = seg[::-1]
                        pts = np.concatenate((np.column_stack((xs[seg], yc - w_[1, seg] * sc - 0.5)).ravel(),
                                              np.column_stack((xs[r_], yc - w_[0, r_] * sc + 0.5)).ravel())).tolist()
                        if len(pts) >= 6:
                            cv.create_polygon(*pts, fill=col, outline=col)
            else:
                lo_db, hi_db = -80.0, 0.0
                def ypos(v):
                    return y0 + ROW_H - sp(4) - (np.clip(v, lo_db, hi_db) - lo_db) / (hi_db - lo_db) * (ROW_H - sp(8))
                for dv_ in (-60, -40, -20):
                    yy = ypos(dv_)
                    cv.create_line(LBL, yy, W, yy, fill=PAL["PANEL_ALT"])
                if diff_v.get() and wa is not None and wb is not None:
                    da, db_ = db(wa[2]), db(wb[2])
                    fin = np.isfinite(da) & np.isfinite(db_) & (np.maximum(da, db_) > -70)
                    for sign_, col_ in ((1, "#5a3418"), (-1, "#173a5c")):
                        m_ = fin & ((db_ - da) * sign_ >= 3)
                        for seg in np.split(np.arange(npx), np.flatnonzero(np.diff(m_.astype(int))) + 1):
                            if len(seg) < 1 or not m_[seg[0]]:
                                continue
                            if len(seg) == 1:
                                i = seg[0]
                                cv.create_line(xs[i], ypos(da[i]), xs[i], ypos(db_[i]), fill=col_)
                                continue
                            pts = [c for i in seg for c in (float(xs[i]), float(ypos(db_[i])))] + \
                                  [c for i in seg[::-1] for c in (float(xs[i]), float(ypos(da[i])))]
                            cv.create_polygon(*pts, fill=col_, outline=col_)
                for w_, col in ((wa, CA), (wb, CB)):
                    if w_ is None:
                        continue
                    d_ = db(w_[2])
                    fin_ = np.isfinite(d_)
                    yy_ = ypos(np.where(fin_, d_, lo_db))
                    for seg in np.split(np.arange(npx), np.flatnonzero(np.diff(fin_.astype(int))) + 1):
                        if len(seg) >= 2 and fin_[seg[0]]:
                            cv.create_line(*np.column_stack((xs[seg], yy_[seg])).ravel().tolist(), fill=col,
                                           width=max(1, sp(1)))
            if ka is None or kb is None:
                cv.create_text(LBL + sp(8), y0 + ROW_H - sp(12), text=("нет в A" if ka is None else "нет в B"), fill=MUT,
                               anchor="w", font="AD.Small")
        if bands_more["need"]:
            root.after(30, draw)
        draw_cur()

    def draw_cur():
        cv.delete("cur"); ruler.delete("cur")
        if not S["A"]:
            return
        W = max(sp(400), cv.winfo_width()); H = max(sp(100), cv.winfo_height())
        y_top = cv.canvasy(0)
        for t_, col in ((S["cur"], CUR),) + (((play_pos(), "#ffffff"),) if S["play"] else ()):
            if S["v0"] <= t_ <= S["v1"]:
                x = t2x(t_, W)
                cv.create_line(x, y_top, x, y_top + H, fill=col, width=max(1, sp(1)), tags="cur")
                ruler.create_line(x, 0, x, sp(26), fill=col, width=max(1, sp(1)), tags="cur")

    drag = {"x": None, "v0": 0, "v1": 0, "moved": False}

    def on_down(e):
        drag.update(x=e.x, v0=S["v0"], v1=S["v1"], moved=False)

    def on_move(e):
        if drag["x"] is None or not S["A"]:
            return
        W = max(sp(400), cv.winfo_width())
        dt = (e.x - drag["x"]) / max(1, W - LBL) * (drag["v1"] - drag["v0"])
        if abs(e.x - drag["x"]) > sp(3):
            drag["moved"] = True
        tot = S["A"]["ch"]["total"] / 48000
        span = drag["v1"] - drag["v0"]
        v0 = min(max(0.0, drag["v0"] - dt), max(0.0, tot - span))
        S["v0"], S["v1"] = v0, v0 + span
        draw()

    def on_up(e):
        if drag["x"] is not None and not drag["moved"] and S["A"]:
            W = max(sp(400), cv.winfo_width())
            if e.x > LBL:
                S["cur"] = max(0.0, x2t(e.x, W))
                if S["play"]:
                    start_play(S["play_side"], S["cur"])
            r = int(cv.canvasy(e.y) // ROW_H)
            if 0 <= r < len(S["rows"]):
                S["sel"] = r
                if S["play"] and solo_v.get():
                    start_play(S["play_side"], play_pos())
            draw()
        drag["x"] = None

    def on_menu(e):
        if not S["A"] or view_v.get() != "obj" or S.get("same_obj") or S.get("pairs") is None or e.x > LBL:
            return
        r = int(cv.canvasy(e.y) // ROW_H)
        if not (0 <= r < len(S["rows"])):
            return
        nm, ka, kb = S["rows"][r]
        if ka is None or not S["A"]["obj"]["names"][ka].startswith("объект"):
            return
        Bn = S["B"]["obj"]["names"]
        sc = dict(S["pairs"].get(ka) or [])
        m = tk.Menu(root, tearoff=0, bg=PANEL, fg=TXT, activebackground=ACC, activeforeground="white",
                    disabledforeground=MUT, font="AD.Body", relief="flat", bd=1)
        m.add_command(label=f"{S['A']['obj']['names'][ka]} — пара в B:", state="disabled")

        def pick(v):
            if v == "auto":
                S["pairs_manual"].pop(ka, None)
            else:
                S["pairs_manual"][ka] = v
            S["rows"] = cmp_obj_rows(VW("A"), VW("B"), S["pairs"], S["pairs_manual"], S.get("doubt"))
            act_log("сравнение", f"пара объекта A {ka}: {v}")
            draw()
        m.add_command(label="Как подобрала программа", command=lambda: pick("auto"))
        m.add_command(label="Нет пары", command=lambda: pick(None))
        m.add_separator()
        for kb2 in sorted((k_ for k_, n_ in enumerate(Bn) if n_.startswith("объект")), key=lambda k_: -sc.get(k_, -1)):
            m.add_command(label=f"B {Bn[kb2]}" + (f" — сходство {sc[kb2]:.2f}" if kb2 in sc else "")
                          + ("  ✓" if kb2 == kb else ""), command=lambda v=kb2: pick(v))
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()

    def zoom(e, f):
        if not S["A"]:
            return
        W = max(sp(400), cv.winfo_width())
        tot = S["A"]["ch"]["total"] / 48000
        tc = x2t(max(LBL, e.x), W)
        span = min(tot, max(0.02, (S["v1"] - S["v0"]) * f))
        v0 = tc - (tc - S["v0"]) * span / max(1e-9, S["v1"] - S["v0"])
        v0 = min(max(0.0, v0), max(0.0, tot - span))
        S["v0"], S["v1"] = v0, v0 + span
        draw()

    def pan(f):
        if not S["A"]:
            return
        tot = S["A"]["ch"]["total"] / 48000
        span = S["v1"] - S["v0"]
        v0 = min(max(0.0, S["v0"] + span * f), max(0.0, tot - span))
        S["v0"], S["v1"] = v0, v0 + span
        draw()

    def on_wheel(e):
        up = (getattr(e, "delta", 0) > 0) or getattr(e, "num", 0) == 4
        if e.state & 0x1:
            pan(-0.15 if up else 0.15)
        elif e.state & 0x4:
            cv.yview_scroll(-2 if up else 2, "units"); draw()
        else:
            zoom(e, 0.8 if up else 1.25)
    cv.bind("<ButtonPress-1>", on_down)
    cv.bind("<B1-Motion>", on_move)
    cv.bind("<ButtonRelease-1>", on_up)
    cv.bind("<Button-3>", on_menu)
    cv.bind("<MouseWheel>", on_wheel)
    cv.bind("<Button-4>", on_wheel)
    cv.bind("<Button-5>", on_wheel)
    cv.bind("<Configure>", lambda e: draw())
    ruler.bind("<ButtonRelease-1>", lambda e: (S.__setitem__("cur", max(0.0, x2t(e.x, max(sp(400), cv.winfo_width())))),
                                               S["play"] and start_play(S["play_side"], S["cur"]), draw())
               if S["A"] else None)

    def play_pos():
        if not S["play"]:
            return S["cur"]
        return S["play_at"] + (time.time() - S["play_t0"])

    def stop_play():
        p_ = S["play"]
        S["play"] = None
        try:
            b_pa.select(False); b_pb.select(False)
        except Exception:
            pass
        if p_:
            try:
                p_.kill()
            except Exception:
                pass

    def solo_wav(side, k):
        T = VW(side)
        out = os.path.join(S["tmp"], side, f"строка_{view_v.get()}_{k:02d}.wav")
        if os.path.isfile(out):
            return out
        import struct
        n = T["total"]
        with open(out, "wb") as f:
            f.write(b"RIFF" + struct.pack("<I", 36 + n * 4) + b"WAVEfmt " +
                    struct.pack("<IHHIIHH", 16, 3, 1, 48000, 48000 * 4, 4, 32) + b"data" + struct.pack("<I", n * 4))
            for i0 in range(0, n, 48000 * 10):
                f.write(T["read"](i0, min(48000 * 10, n - i0))[:, k].astype("<f4").tobytes())
        return out

    def start_play(side, at):
        stop_play()
        T = S[side]
        if not T:
            return
        mpv = find_mpv()
        if not mpv:
            messagebox.showerror("Сравнение дорожек", "Плеер mpv не установлен: откройте «Инструменты» → «Скачать всё нужное».",
                                 parent=root)
            return
        offs = S["shift"] if side == "B" else 0.0
        t_in = max(0.0, at - offs)
        r = S["sel"]
        cmd = [mpv, "--no-video", "--no-terminal", "--force-window=no", "--volume=90"]
        if solo_v.get() and r is not None:
            k = S["rows"][r][1 if side == "A" else 2]
            if k is None:
                stat_v.set(f"Строки «{S['rows'][r][0]}» нет в {side}")
                return
            cmd += [f"--start={t_in:.3f}", solo_wav(side, k)]
        elif T["kind"] == "atmos" and T["src"].lower().endswith(".atmos"):
            cmd += ["--demuxer=rawaudio", "--demuxer-rawaudio-format=floatle", "--demuxer-rawaudio-rate=48000",
                    "--demuxer-rawaudio-channels=7.1", f"--start={t_in:.3f}", T["ch"]["raw"]]
        else:
            tr = T["track"]
            ixs = [t["index"] for t in S["tracks"][side]]
            aid = 1 + ixs.index(tr["index"]) if tr["index"] in ixs else None
            same_ = side == "B" and S["A"] and os.path.normcase(os.path.abspath(S["A"]["src"])) == \
                os.path.normcase(os.path.abspath(T["src"])) and not (S["A"].get("joc") or T.get("joc"))
            pos_ = (S["A"]["start"] + t_in) if same_ else (T["start"] + t_in)
            cmd += [f"--start={max(0.0, pos_):.3f}"] + ([f"--aid={aid}"] if aid else []) + [T["src"]]
        try:
            S["play"] = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                         stderr=subprocess.DEVNULL, creationflags=NOWIN)
        except Exception as ex:
            messagebox.showerror("Сравнение дорожек", str(ex), parent=root)
            return
        S["play_t0"], S["play_at"], S["play_side"] = time.time() + 0.15, at, side
        b_pa.select(side == "A")
        b_pb.select(side == "B")

    def tick():
        if S["play"]:
            if S["play"].poll() is not None:
                stop_play()
            else:
                t_ = play_pos()
                if t_ > S["v1"] or t_ < S["v0"]:
                    span = S["v1"] - S["v0"]
                    S["v0"] = max(0.0, t_ - span * 0.1); S["v1"] = S["v0"] + span
                    draw()
                else:
                    draw_cur()
        root.after(120, tick)
    b_pa.configure(command=lambda: start_play("A", S["cur"]))
    b_pb.configure(command=lambda: start_play("B", S["cur"]))
    b_st.configure(command=lambda: (S.__setitem__("cur", play_pos()) if S["play"] else None, stop_play(), draw()))

    def key_tab(e):
        if S["play"]:
            start_play("B" if S["play_side"] == "A" else "A", play_pos())
        return "break"

    def key_space(e):
        if isinstance(e.widget, (tk.Entry, ttk.Entry)):
            return
        if S["play"]:
            S["cur"] = play_pos(); stop_play()
        else:
            start_play(S["play_side"] or "A", S["cur"])
        draw()
        return "break"
    root.bind("<Tab>", key_tab)
    root.bind("<space>", key_space)
    root.bind("<Left>", lambda e: pan(-0.2))
    root.bind("<Right>", lambda e: pan(0.2))

    def on_close():
        stop_play()
        th_ = S.get("th")
        if th_ is not None and th_.is_alive():
            S["R"].kill()
            th_.join(10)
        for side in ("A", "B"):
            cmp_close(S[side])
        root.destroy()
        if S["tmp"]:
            import shutil
            for _ in range(10):
                shutil.rmtree(S["tmp"], ignore_errors=True)
                if not os.path.isdir(S["tmp"]):
                    break
                time.sleep(0.3)
    root.protocol("WM_DELETE_WINDOW", on_close)

    files_, opts_ = [], {}
    i_ = 0
    while i_ < len(argv):
        if argv[i_].startswith("--") and i_ + 1 < len(argv):
            opts_[argv[i_][2:]] = argv[i_ + 1]; i_ += 2
        else:
            files_.append(argv[i_]); i_ += 1

    def init_args():
        if files_ and os.path.isfile(files_[0]):
            set_file("A", files_[0])
            if opts_.get("b") and os.path.isfile(opts_["b"]):
                set_file("B", opts_["b"])
            for side in ("A", "B"):
                n_ = opts_.get(f"{side.lower()}-track")
                if n_ is not None:
                    k_ = next((i for i, t in enumerate(S["tracks"][side]) if str(t["index"]) == str(n_)), None)
                    if k_ is not None:
                        cbs[side].current(k_)
                        if side == "A" and S["files"]["B"] == S["files"]["A"] and cbs["B"].current() == k_ and \
                                any(t.get("joc") for t in S["tracks"]["A"]):
                            cbs["B"].current(cmp_default_tracks(S["tracks"]["B"], "B", k_))
        if "start" in opts_:
            start_v.set(fmt_t(float(opts_["start"])))
        if "len" in opts_:
            len_v.set(str(int(round(float(opts_["len"])))))
        draw()
    root.after(200, init_args)
    root.after(300, tick)
    root.after(50, pump)
    root.mainloop()
