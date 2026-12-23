# -*- coding: utf-8 -*-

BANDIT_DIR = os.path.join(AI_DIR, "bandit")
BANDIT_UV = os.path.join(BANDIT_DIR, "uv", "uv.exe" if IS_WIN else "uv")
BANDIT_VENV = os.path.join(BANDIT_DIR, "venv")
BANDIT_MSST = os.path.join(BANDIT_DIR, "msst")
BANDIT_WORK = os.path.join(BANDIT_DIR, "work")
UV_URL = UV_SELF_URL
MSST_COMMIT = "2372edbaf05ab34edf3e489f9bc046ab2cc6e047"
MSST_URL = "https://codeload.github.com/ZFTurbo/Music-Source-Separation-Training/zip/" + MSST_COMMIT
DBS_URL = "https://codeload.github.com/JusperLee/Dynamic-Band-Splitting/zip/refs/heads/main"
DBS_API = "https://api.github.com/repos/JusperLee/Dynamic-Band-Splitting/commits/main"
BANDIT_DBS = os.path.join(BANDIT_DIR, "dbs")
TORCH_INDEXES = ["cu130", "cu128", "cu126"]
_ROCM721 = "https://repo.radeon.com/rocm/windows/rocm-rel-7.2.1/"
ROCM_PLANS = [
    ("ROCm (AMD, новейшая)", ["torch[device-all]"], "https://stable.repo.amd.com/rocm/whl-next/"),
    ("ROCm (AMD, multi-arch)", ["torch[device-all]"], "https://repo.amd.com/rocm/whl-multi-arch/"),
    ("ROCm 7.2.1 (AMD, официальная для Windows)",
     [_ROCM721 + "rocm_sdk_core-7.2.1-py3-none-win_amd64.whl", _ROCM721 + "rocm_sdk_devel-7.2.1-py3-none-win_amd64.whl",
      _ROCM721 + "rocm_sdk_libraries_custom-7.2.1-py3-none-win_amd64.whl", _ROCM721 + "rocm-7.2.1.tar.gz",
      _ROCM721 + "torch-2.9.1%2Brocm7.2.1-cp312-cp312-win_amd64.whl"], None),
]
_AMD_WHL_MULTI = "https://repo.amd.com/rocm/whl-multi-arch/"
_AMD_WHL_STABLE = "https://stable.repo.amd.com/rocm/whl-next/"
_AMD_WHL_NIGHTLY = "https://nightly.repo.amd.com/rocm/whl-next/"
_AMD_WHL_FAMILY = "https://rocm.nightlies.amd.com/v2-staging/{}-dgpu/"
_ROCM_OLD_FAMILIES = {"gfx103": "gfx103X", "gfx101": "gfx101X"}
_ROCM_DEVICE_GFX = {"gfx1100", "gfx1101", "gfx1102", "gfx1103",
                    "gfx1150", "gfx1151", "gfx1152", "gfx1153",
                    "gfx1200", "gfx1201"}


def _amd_rdna34(gl):
    return bool(_amd_rdna34_gfx(gl, known=False))


def _amd_rdna34_gfx(gl, known=True):
    d_ = [g_ for g_ in gl if g_ not in _AMD_APU_GFX] or list(gl)
    return [g_ for g_ in dict.fromkeys(d_) if re.fullmatch(r"gfx1[12]\w+", g_) and (not known or g_ in _ROCM_DEVICE_GFX)]


def rocm_plans():
    if not IS_WIN:
        return ROCM_PLANS
    try:
        gl_ = [g_.split(":")[0].strip().lower() for g_ in (amd_gfx_list() or [])]
    except Exception:
        gl_ = []
    if not gl_:
        return ROCM_PLANS
    if _amd_rdna34(gl_):
        new_ = _amd_rdna34_gfx(gl_)
        if not new_:
            return ROCM_PLANS
        ext_ = "torch[" + ",".join("device-" + g_ for g_ in new_) + "]"
        return [("ROCm (AMD, новейшая, " + ", ".join(new_) + ")", [ext_], _AMD_WHL_STABLE),
                ("ROCm (AMD, multi-arch, " + ", ".join(new_) + ")", [ext_], _AMD_WHL_MULTI)] + ROCM_PLANS
    old_ = [g_ for g_ in dict.fromkeys(gl_) if g_[:6] in _ROCM_OLD_FAMILIES]
    if not old_:
        return ROCM_PLANS
    ext_ = "torch[" + ",".join("device-" + g_ for g_ in old_) + "]"
    plans_ = [("ROCm (AMD, multi-arch, " + ", ".join(old_) + ")", [ext_], _AMD_WHL_MULTI),
              ("ROCm (AMD, новейшая, " + ", ".join(old_) + ")", [ext_], _AMD_WHL_STABLE),
              ("ROCm (AMD, ночная, " + ", ".join(old_) + ")", [ext_], _AMD_WHL_NIGHTLY)]
    for fam_ in dict.fromkeys(_ROCM_OLD_FAMILIES[g_[:6]] for g_ in old_):
        plans_.append((f"ROCm (AMD, ночная {fam_})", ["torch"], _AMD_WHL_FAMILY.format(fam_)))
    return plans_


GPU_PLANS_REV = {"nvidia": 1, "amd": 1, "amd_rdna12": 2, "amd_rdna34": 2, "amd_zluda": 3, "intel": 1}


def _amd_plans_key():
    p_ = rocm_plans()
    if p_ is ROCM_PLANS:
        return "amd"
    return "amd_rdna34" if ROCM_PLANS[0] in p_ else "amd_rdna12"


def gpu_plans_rev():
    r_ = GPU_PLANS_REV["nvidia"] if has_nvidia() else 0
    if has_amd():
        r_ = max(r_, GPU_PLANS_REV[_amd_plans_key()])
        if zluda_applicable() and hip_sdk_find():
            r_ = max(r_, GPU_PLANS_REV["amd_zluda"])
    if has_intel():
        r_ = max(r_, GPU_PLANS_REV["intel"])
    return r_


def _cpu_mark_rev(path):
    try:
        m_ = re.search(r"rev (\d+)", open(path, encoding="utf-8").read())
    except Exception:
        return 1
    return int(m_.group(1)) if m_ else 1


def _cpu_mark_write(path, rev=None):
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"ok rev {gpu_plans_rev() if rev is None else rev}")
    except Exception:
        pass


if not IS_WIN:
    ROCM_PLANS = [("ROCm 7.1 (AMD, Linux)", ["torch"], "https://download.pytorch.org/whl/rocm7.1"),
                  ("ROCm 6.4 (AMD, Linux)", ["torch"], "https://download.pytorch.org/whl/rocm6.4")]
_HF = "https://huggingface.co/comsharp/UVR_resources/resolve/main/models/Bandit/"
_HF2 = "https://huggingface.co/Eddycrack864/Music-Source-Separation-Training/resolve/main/"
_HF_REV = {"KimberleyJSN/melbandroformer": "94a0e5de2622a4160198b158e6f8141296da887e",
           "comsharp/UVR_resources": "c78fce39d51d1094c9a63cf723bc8f1319bcce79",
           "Eddycrack864/Music-Source-Separation-Training": "4a3768dfdd3c74104f63b9edda5b1efc8bd29f2c",
           "Politrees/UVR_resources": "848ebc6354066288fc39131ecdf8a2d83057091e",
           "JusperLee/DBS-TIGER-DnR": "3106d9df9046bd844c9f1a13b7a7da8eb631e4ac",
           "oulianov/DBS-TIGER-DnR": "a7116b48a9bd661e32e5674460fe4be02f78ca5e"}
BANDIT_MODELS = {
    "v2": {"title": "BandIt v2 — многоязычная, 48 кГц (речь / музыка / эффекты)", "type": "bandit_v2",
           "cfg": ("config_dnr_bandit_v2_mus64.yaml", [_HF + "Bandit_v2/config_dnr_bandit_v2_mus64.yaml"]),
           "ckpt": ("checkpoint-multi_fixed.ckpt", [_HF + "Bandit_v2/checkpoint-multi_fixed.ckpt"]),
           "sha256": "20bcd513dc7eb0541dd045909a4e7dff8dab474cc2efba4904101c76524aee85"},
    "plus": {"title": "BandIt Plus — английская, 44,1 кГц (речь / музыка / эффекты)", "type": "bandit",
             "cfg": ("config_dnr_bandit_bsrnn_multi_mus64.yaml",
                     [_HF + "Bandit_Plus/config_dnr_bandit_bsrnn_multi_mus64.yaml",
                      _HF2 + "config_dnr_bandit_bsrnn_multi_mus64.yaml"]),
             "ckpt": ("model_bandit_plus_dnr_sdr_11.47.ckpt",
                      [_HF + "Bandit_Plus/model_bandit_plus_dnr_sdr_11.47.ckpt",
                       _HF2 + "model_bandit_plus_dnr_sdr_11.47.chpt"]),
             "sha256": "c48284779f7d1258a6527d3aaa18a532d45c1f506e2dcc25d5ab179a8c5e2573"},
    "kim": {"title": "MelBand-Roformer Kim (из UVR) — голос, 44,1 кГц", "type": "mel_band_roformer",
            "cfg": ("config_vocals_mel_band_roformer_kj.yaml",
                    ["https://raw.githubusercontent.com/ZFTurbo/Music-Source-Separation-Training/main/configs/"
                     "KimberleyJensen/config_vocals_mel_band_roformer_kj.yaml"]),
            "local_cfg": ("configs", "KimberleyJensen", "config_vocals_mel_band_roformer_kj.yaml"),
            "ckpt": ("MelBandRoformer.ckpt",
                     ["https://huggingface.co/KimberleyJSN/melbandroformer/resolve/main/MelBandRoformer.ckpt"]),
            "sha256": "87201f4d31afb5bc79993230fc49446918425574db48c01c405e44f365c7559e"},
    "bsr": {"title": "BS-RoFormer viperx 1297 — голос, 44,1 кГц", "type": "bs_roformer",
            "cfg": ("model_bs_roformer_ep_317_sdr_12.9755.yaml",
                    ["https://github.com/nomadkaraoke/python-audio-separator/releases/download/model-configs/"
                     "model_bs_roformer_ep_317_sdr_12.9755.yaml",
                     "https://huggingface.co/Politrees/UVR_resources/resolve/main/models/Roformer/BandSplit/"
                     "config_bs_roformer_ep_317_sdr_12.9755.yaml"]),
            "local_cfg": ("configs", "viperx", "model_bs_roformer_ep_317_sdr_12.9755.yaml"),
            "ckpt": ("model_bs_roformer_ep_317_sdr_12.9755.ckpt",
                     ["https://github.com/TRvlvr/model_repo/releases/download/all_public_uvr_models/"
                      "model_bs_roformer_ep_317_sdr_12.9755.ckpt",
                      "https://github.com/nomadkaraoke/python-audio-separator/releases/download/model-configs/"
                      "model_bs_roformer_ep_317_sdr_12.9755.ckpt",
                      "https://huggingface.co/Politrees/UVR_resources/resolve/main/models/Roformer/BandSplit/"
                      "model_bs_roformer_ep_317_sdr_12.9755.ckpt"]),
            "sha256": "5b84f37e8d444c8cb30c79d77f613a41c05868ff9c9ac6c7049c00aefae115aa"},
    "mdx": {"title": "MDX23C InstVocHQ — голос, 44,1 кГц", "type": "mdx23c",
            "cfg": ("config_vocals_mdx23c.yaml",
                    ["https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/download/v1.0.0/"
                     "config_vocals_mdx23c.yaml",
                     "https://raw.githubusercontent.com/ZFTurbo/Music-Source-Separation-Training/main/configs/"
                     "config_vocals_mdx23c.yaml"]),
            "local_cfg": ("configs", "config_vocals_mdx23c.yaml"),
            "ckpt": ("model_vocals_mdx23c_sdr_10.17.ckpt",
                     ["https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/download/v1.0.0/"
                      "model_vocals_mdx23c_sdr_10.17.ckpt"])},
    "tiger": {"title": "DBS-TIGER DnR — речь / музыка / эффекты, 44,1 кГц", "type": "dbs_tiger", "stem": r"speech",
              "runner": "dbs",
              "cfg": ("config.json", ["https://huggingface.co/JusperLee/DBS-TIGER-DnR/resolve/main/config.json",
                                      "https://huggingface.co/oulianov/DBS-TIGER-DnR/resolve/main/config.json"]),
              "ckpt": ("model.safetensors",
                       ["https://huggingface.co/JusperLee/DBS-TIGER-DnR/resolve/main/model.safetensors",
                        "https://huggingface.co/oulianov/DBS-TIGER-DnR/resolve/main/model.safetensors"]),
              "sha256": "3d8205743f2a6f5a6704f5d4104d7cf5bf7bf02dab2fd728da31f4c69225cadb"},
}
AI_REFIND_MODELS = ("kim", "v2", "bsr")
AI_MAP_MODEL = "kim"
AI_DUBOBJ_LOWORIG = True
AI_DUBOBJ_LOWVOICE = True
AI_DUBOBJ_CAP = 3.0
AI_DUBOBJ_SPV = 3
AI_DUBOBJ_SPMAX = 2.0
AI_DUBOBJ_SPF = 8
AI_DUBOBJ_RVC = True
AI_DUBOBJ_REVDB = 20.0
AI_DUBOBJ_SIDEV = True
AI_DUBOBJ_SIDEDB = 6.0
AI_DUBOBJ_SIDEQ = 2
AI_DUBOBJ_PCAP = 1.0
AI_DUBOBJ_KEEPO = (0.03, 0.10, 0.05, 0.15)
AI_DUBOBJ_TFK = None
AI_DUBOBJ_TFTAIL = 6
AI_DUBOBJ_ALIGN = True
AI_DUBOBJ_ALMAX = 60.0
AI_DUBOBJ_ALCOR = 0.35
AI_DUBOBJ_LVB = 12000
AI_DUBOBJ_UP = 1.0
AI_DUBOBJ_GAP = 6
AI_DUBOBJ_KEEPO_HOLD = 2
AI_X71 = True
AI_X71_F = (0.20, 0.35)
AI_X71_A = (-65.0, -58.0)
AI_X71_G = 0.1
AI_71_CH = ("FL", "FR", "FC", "SL", "SR", "BL", "BR")
AI_GONE = (-72.0, 0.2, -72.0, -36.0, 0.1)
AI_GONE_UP = 20.0
AI_GAPF = 6
AI_GAPF_N = 1
AI_GAPF_DB = -60.0
AI_OTHER_MIX = (0.9, 0.2, -12.0, 5)
AI_FLOOR_W = 4
AI_FLOOR = 10.0
AI_FLOOR_MAX = 20.0
AI_71_MARK = "_by_71.json"
AI_QK = False
AI_QK_REL = -30.0
AI_QK_ABS = -55.0
AI_QK_SUM = -30.0
AI_QK_ECHO = 0.5
AI_DUBOBJ_KEEPO_OBJ = (-20.0, -12.0)
AI_DUBOBJ_KEEPO_FLOOR = (10, 4.0, -14.0, -10.0)
AI_DUBOBJ_KEEPO_TIGHT = True
AI_DUBOBJ_KEEPO_EDGE = True
AI_DUBOBJ_GMAX = 6.0
AI_DUBOBJ_GCUT = (20.0, -60.0, 10, -15.0)
AI_DUBOBJ_GSCENE = None
AI_DUBOBJ_ECHO = True
AI_DUBOBJ_ECHO_WIN = 8
AI_DUBOBJ_ECHO_LAG = (0.015, 0.5)
AI_DUBOBJ_ECHO_SIM = (0.08, 0.16)
AI_DUBOBJ_ECHO_SAME = 0.3
AI_DUBOBJ_ECHO_DB = -25.0
AI_DUBOBJ_ECHO_FLOOR = -45.0
AI_DUBOBJ_ROOM = True
AI_DUBOBJ_ROOM_REAL = (-17.0, -23.0)
AI_DUBOBJ_ROOM_DB = -40.0
AI_DUBOBJ_ROOM_FIT = (0.05, 0.15)
AI_DUBOBJ_ROOM_LEVEL = True
AI_DUBOBJ_ROOM_GREST = True
AI_DUBOBJ_ROOM_GQ = (-13.0, 20)
AI_DUBOBJ_PUNCH = True
AI_DUBOBJ_PUNCH_DB = (3.0, 5.0)
AI_DUBOBJ_PUNCH_MAX = 9.0
AI_DUBOBJ_PUNCH_REL = -15.0
AI_DUBOBJ_PUNCH_MIN = -45.0
AI_DUBOBJ_PUNCH_GAP = 0.12
AI_DUBOBJ_PUNCH_LEN = 0.25
AI_DUBOBJ_PUNCH_CLEAN = 0.5
AI_DUBOBJ_LONE = True
AI_RU_TAIL = 0
AI_RU_TAIL_DB = 6.0
AI_MISSED_VOICE = False
AI_MISSED_SPEECHY = 0.3
AI_MISSED_SIM = 0.8
AI_MISSED_MIN = 2
AI_DUBOBJ_LONE_PAD = 2
AI_DUBOBJ_LONE_RU = -60.0
AI_DUBOBJ_LONE_ADD = 3.0
AI_DUBOBJ_V2 = True
AI_DUBOBJ_V2_REL = -15.0
AI_DUBOBJ_V2_MIN = -60.0
AI_DUBOBJ_V2_NEAR = 1.5
AI_DUBOBJ_V2_ENSW = 15.0
AI_DUBOBJ_V2_RUSW = 15.0
AI_DUBOBJ_V2_LEV = 1.5
AI_DUBOBJ_V2_GAP = 0.15
AI_DUBOBJ_V2_GWIN = 2.5
AI_DUBOBJ_V2_PLACE = True
AI_V2_BACK = 1.0
AI_DUBOBJ_V2_REAL = None
AI_DUBOBJ_V2_COPY = (0.2, 0.5)
AI_DUBOBJ_V2_G = (-24.0, 3.0, 0.0)
AI_DUBOBJ_V2_GUP = 1.0
AI_DUBOBJ_V2_GCLEAN = (0.5, 0.8)
AI_DUBOBJ_V2_GSCENE = True
AI_DUBOBJ_V2_GSM = 0.3
AI_DUBOBJ_V2_GEAR = True
AI_DUBONLY = (-50.0, -15.0, -70.0, -35.0, 1.0)
AI_DUBONLY_SHARE = (0.5, 0.8)
AI_DUBONLY_EN = 0.2
AI_DUBONLY_GAP = 1.0
AI_DUBONLY_EDGE = (0.1, 0.3, 0.04)
AI_DUBONLY_LEVEL = (20.0, 10.0, 10.0)
AI_QUIET_REF = (17.0, 20.0, -36.0, -40.0, 12.0, 15.0, 0.75)
AI_DUB_SPEECH_PRE, AI_DUB_SPEECH_POST = 1, 2


AI_DUB_BAND = (180.0, 30000.0)


def _fast_len(n):
    best = 1 << int(np.ceil(np.log2(max(n, 1))))
    p5 = 1
    while p5 < best:
        p35 = p5
        while p35 < best:
            q = p35
            while q < n:
                q *= 2
            best = min(best, q)
            p35 *= 3
        p5 *= 5
    return best


def _bdec(v, n, lo=200.0, hi=4000.0, q=4, sr=48000):
    nf = q * _fast_len(-(-n // q))
    F = np.fft.rfft(np.asarray(v[:n], np.float64), nf)
    f_ = np.arange(len(F)) * (sr / nf)
    F[(f_ < lo) | (f_ > hi)] = 0
    m = nf // q
    return np.fft.irfft(F[:m // 2 + 1], m)[:n // q]


def _dub_lag(ln, dsig, st_, lanes, a0, n0, sr=48000):
    q = 4
    fs = sr // q
    M = int(AI_DUBOBJ_ALMAX * fs / 1000)
    O_, D_ = [], []
    for j, g in enumerate(lanes):
        if g not in ln or j >= len(dsig) or not np.any(dsig[j]):
            continue
        o = np.asarray(ln[g][:n0], np.float64)
        d = np.asarray(dsig[j][:n0], np.float64)
        if len(o) < n0 or len(d) < n0:
            continue
        e = st_(f"en{g}")
        r = st_(f"ru{g}")
        if e is not None and len(e) >= n0:
            o = o - e[:n0]
        if os.environ.get("ATMOSDUB_DBG") and r is not None and len(r) >= n0:
            for t0_ in range(0, n0 - 10 * sr, 20 * sr):
                dd_ = np.asarray(dsig[j][t0_:t0_ + 10 * sr], np.float64)
                rr_ = np.asarray(r[t0_:t0_ + 10 * sr], np.float64)
                nf_ = _fast_len(2 * len(dd_))
                c_ = np.fft.irfft(np.fft.rfft(dd_, nf_) * np.conj(np.fft.rfft(rr_, nf_)), nf_)
                c_ = np.concatenate([c_[-2400:], c_[:2401]]) / (np.sqrt((dd_ @ dd_) * (rr_ @ rr_)) + 1e-30)
                i_ = int(np.argmax(np.abs(c_)))
                print(f"DBGRU {g} {(a0 + t0_) / sr:.0f}с: дубляж к речи модели — сдвиг {(i_ - 2400) / 48:+.1f} мс, "
                      f"сходство {c_[i_]:+.2f}, на нуле {c_[2400]:+.2f}; речь/канал "
                      f"{10 * np.log10((rr_ @ rr_) / (dd_ @ dd_ + 1e-30) + 1e-30):+.1f} дБ", flush=True)
        if r is not None and len(r) >= n0:
            d = d - r[:n0]
        O_.append(_bdec(o, n0, q=q))
        D_.append(_bdec(d, n0, q=q))
        o = d = e = r = None
    if not O_:
        return None, []
    nd = min(len(v) for v in O_ + D_)
    WL = 3 * fs
    nf = _fast_len(2 * WL + 2 * M)
    pts = []
    s_ = int(np.ceil(a0 / sr))
    while True:
        st0 = (s_ * sr - a0) // q - WL // 2
        if st0 + WL + M > nd:
            break
        if st0 - M >= 0:
            num = np.zeros(2 * M + 1)
            nl_ = 0
            dbl_ = []
            for o, d in zip(O_, D_):
                os_ = o[st0:st0 + WL]
                ds_ = d[st0 - M:st0 + WL + M]
                c = np.fft.irfft(np.fft.rfft(ds_, nf) * np.conj(np.fft.rfft(os_, nf)), nf)[:2 * M + 1]
                q_ = float(os_ @ os_) * float(d[st0:st0 + WL] @ d[st0:st0 + WL])
                if q_ <= 1e-24:
                    continue
                if min(float(os_ @ os_), float(d[st0:st0 + WL] @ d[st0:st0 + WL])) < WL * 1e-9:
                    continue
                c = c / np.sqrt(q_)
                num += c
                nl_ += 1
                if os.environ.get("ATMOSDUB_DBG"):
                    dbl_.append(f"{(int(np.argmax(c)) - M) * 1000 / fs:+.1f}/{float(np.max(c)):.2f}")
            if nl_:
                cr = num / nl_
                if os.environ.get("ATMOSDUB_DBG"):
                    print(f"DBGLAG1 {s_} " + " ".join(dbl_) + f" | все {(int(np.argmax(cr)) - M) * 1000 / fs:+.1f}/"
                          f"{float(np.max(cr)):.2f}", flush=True)
                i = int(np.argmax(cr))
                if 2 <= i <= 2 * M - 2 and cr[i] >= AI_DUBOBJ_ALCOR:
                    den = cr[i - 1] - 2 * cr[i] + cr[i + 1]
                    dl = 0.5 * (cr[i - 1] - cr[i + 1]) / den if den < 0 else 0.0
                    pts.append((s_ * sr, (i - M + float(np.clip(dl, -0.5, 0.5))) * q, float(cr[i])))
        s_ += 1
    O_ = D_ = None
    if not pts:
        return None, []
    t_ = np.array([p_[0] for p_ in pts], np.float64)
    l_ = np.array([p_[1] for p_ in pts], np.float64)
    if len(l_) >= 3:
        md_ = np.array([np.median(l_[max(0, i - 4):i + 5]) for i in range(len(l_))])
        ok_ = np.abs(l_ - md_) <= 3 * sr / 1000
        if ok_.sum() >= 1:
            t_, l_ = t_[ok_], l_[ok_]
            pts = [p_ for p_, k_ in zip(pts, ok_) if k_]
    gt_ = np.arange(np.floor(a0 / sr), np.ceil((a0 + n0) / sr) + 1) * sr
    gl_ = np.interp(gt_, t_, l_)
    if len(gl_) >= 3:
        gl_ = np.convolve(np.pad(gl_, 1, mode="edge"), np.ones(3) / 3, "valid")
    return np.interp(a0 + np.arange(n0, dtype=np.float64), gt_, gl_), pts


def _ru_sync(dsig, st_, lanes, n0, ms=5.0, sr=48000):
    M = int(ms * sr / 1000)
    w0 = max(M, n0 // 2 - 15 * sr)
    w1 = min(n0 - M, w0 + 30 * sr)
    if w1 - w0 < sr:
        return None
    num = np.zeros(2 * M + 1)
    ed = er = 0.0
    nf = _fast_len(2 * (w1 - w0) + 2 * M)
    for j, g in enumerate(lanes):
        if j >= len(dsig) or not np.any(dsig[j]):
            continue
        r = st_(f"ru{g}")
        if r is None or len(r) < w1 or len(dsig[j]) < w1 + M:
            continue
        rr = np.asarray(r[w0:w1], np.float64)
        dd = np.asarray(dsig[j][w0 - M:w1 + M], np.float64)
        num += np.fft.irfft(np.fft.rfft(dd, nf) * np.conj(np.fft.rfft(rr, nf)), nf)[:2 * M + 1]
        er += float(rr @ rr)
        ed += float(dd[M:-M] @ dd[M:-M])
    if er <= 1e-20 or ed <= 1e-20:
        return None
    cr = num / np.sqrt(er * ed)
    i = int(np.argmax(cr))
    if cr[i] < 0.5 or i < 1 or i > 2 * M - 1:
        return None
    den = cr[i - 1] - 2 * cr[i] + cr[i + 1]
    dl = 0.5 * (cr[i - 1] - cr[i + 1]) / den if den < 0 else 0.0
    return float(i - M + np.clip(dl, -0.5, 0.5))


def _vdelay(v, L):
    v = np.asarray(v, np.float64)
    n = len(v)
    if len(L) < n:
        L = np.concatenate([L, np.full(n - len(L), L[-1] if len(L) else 0.0)])
    t = np.arange(n, dtype=np.float64) + L[:n]
    i = np.floor(t).astype(np.int64)
    f = t - i
    y0 = v.take(i - 1, mode="clip")
    y1 = v.take(i, mode="clip")
    y2 = v.take(i + 1, mode="clip")
    y3 = v.take(i + 2, mode="clip")
    return y1 + 0.5 * f * (y2 - y0 + f * (2 * y0 - 5 * y1 + 4 * y2 - y3 + f * (3 * (y1 - y2) + y3 - y0)))


class _LowBand:
    def __init__(self, n, band, sr=48000, D=40, tw=0.25):
        self.n, self.D = n, D
        self.M = _fast_len((n + D - 1) // D)
        self.N = self.M * D
        f_ = np.fft.rfftfreq(self.M, D / sr)
        oc = np.log2(np.maximum(f_, 1.0))
        a_ = np.clip((oc - (np.log2(band[0]) - tw)) / (2 * tw), 0, 1)
        self.H = 1 - np.sin(0.5 * np.pi * a_) ** 2
        self.H[-1] = 0.0

    def low(self, v):
        F_ = np.fft.rfft(np.asarray(v, np.float64), self.N)[:len(self.H)] * self.H
        return np.fft.irfft(F_, self.M) * (self.M / self.N)

    def up(self, r):
        F_ = np.zeros(self.N // 2 + 1, complex)
        F_[:len(self.H)] = np.fft.rfft(r, self.M) * (self.N / self.M)
        return np.fft.irfft(F_, self.N)[:self.n]


def ai_master_copy(atmos, out_dir, name):
    import shutil
    base = os.path.dirname(os.path.abspath(atmos))
    text = open(atmos, encoding="utf-8").read()
    an = re.search(r"^\s*audio:\s*(\S+)", text, re.M).group(1)
    mn = re.search(r"^\s*metadata:\s*(\S+)", text, re.M).group(1)
    os.makedirs(out_dir, exist_ok=True)
    shutil.copyfile(os.path.join(base, an), os.path.join(out_dir, name + ".atmos.audio"))
    shutil.copyfile(os.path.join(base, mn), os.path.join(out_dir, name + ".atmos.metadata"))
    text = re.sub(r"^(\s*audio:\s*)\S+", lambda m: m.group(1) + name + ".atmos.audio", text, flags=re.M)
    text = re.sub(r"^(\s*metadata:\s*)\S+", lambda m: m.group(1) + name + ".atmos.metadata", text, flags=re.M)
    out = os.path.join(out_dir, name + ".atmos")
    with open(out, "w", encoding="utf-8") as f:
        f.write(text)
    return out


def _low_voice(ol, ENL, mk, VB=None, st=1):
    VB = VB or AI_DUBOBJ_LVB
    n_ = len(ol)
    out = np.zeros(n_)
    if not ENL or n_ < 2 * VB or not np.any(mk):
        return out
    RL_ = [np.asarray(v, np.float64) for v in ENL.values()]
    hw = np.hanning(2 * VB + 2)[1:-1]
    for s0 in range(-VB, n_, VB):
        i0, i1 = max(0, s0), min(n_, s0 + 2 * VB)
        if i1 - i0 < 64 or not np.any(mk[i0:i1]):
            continue
        w_ = hw[i0 - s0:i1 - s0]
        X_ = np.stack([v[i0:i1:st] for v in RL_], 1) * w_[::st, None]
        y_ = ol[i0:i1:st] * w_[::st]
        if float(np.dot(y_, y_)) < 1e-14:
            continue
        on_ = np.flatnonzero(np.sum(X_ ** 2, 0) > 1e-14)
        if not len(on_):
            continue
        c_, *_ = np.linalg.lstsq(X_[:, on_], y_, rcond=None)
        f_ = np.zeros(i1 - i0)
        for q_, cq_ in zip(on_, c_):
            f_ += RL_[q_][i0:i1] * cq_
        out[i0:i1] += f_ * w_
    return out * np.clip(mk, 0.0, 1.0)


def _ru_tail(rv, dc, n, F=480):
    n = min(n, len(rv), len(dc))
    nf = n // F
    if nf < 3:
        return rv, 0
    v = np.asarray(rv[:nf * F], np.float64)
    c = np.asarray(dc[:nf * F], np.float64)
    ev = (v.reshape(nf, F) ** 2).mean(1)
    r = c - v
    er = (r.reshape(nf, F) ** 2).mean(1)
    on = ev > max(1e-9, float(ev.max()) * 1e-5)
    L = max(1, int(AI_RU_TAIL * 100))
    w = np.zeros(nf)
    last = -10 ** 9
    lv = 0.0
    cnt = 0
    for f in range(nf):
        if on[f]:
            last, lv = f, ev[f]
            continue
        k = f - last
        if 0 < k <= L:
            if k == 1:
                cnt += 1
            cap = lv * 10 ** (-AI_RU_TAIL_DB / 10)
            w[f] = (1.0 - k / (L + 1)) * min(1.0, float(np.sqrt(cap / (er[f] + 1e-30))))
    if not w.any():
        return rv, 0
    ws = np.convolve(np.repeat(w, F), np.ones(F) / F, "same")
    out = np.array(rv, np.float32, copy=True)
    out[:nf * F] = (v + r * ws).astype(np.float32)
    return out, cnt


def _missed_join(mv, dub):
    out = mv.copy()
    i, n = 0, len(mv)
    while i < n:
        if mv[i] or dub[i]:
            j = i
            while j < n and (mv[j] or dub[j]):
                j += 1
            out[i:j] = bool(mv[i:j].any())
            i = j
        else:
            i += 1
    return out


def ai_missed_voice(work, ru_src, ru_idx, delays, lanes, ffmpeg="ffmpeg", log=None):
    import subprocess as _sp
    mp = os.path.join(work, "ai_map.npz")
    try:
        key = json.load(open(os.path.join(work, AI_MAP_KEY), encoding="utf-8"))
        en_src, en_idx = key["en"][0], int(key["en_idx"])
        if not os.path.isabs(en_src):
            en_src = os.path.join(os.path.dirname(os.path.abspath(work)), en_src)
        with np.load(mp) as z_:
            E, Es, D, Ds = (np.array(z_[k], np.float64) for k in ("E", "Es", "D", "Ds"))
    except Exception:
        return None
    if "C" not in lanes or not os.path.isfile(en_src) or not os.path.isfile(ru_src):
        return None
    jc = lanes.index("C")
    nb = E.shape[1]
    cache = os.path.join(work, "ai_missed.npz")
    sig = json.dumps([os.path.getsize(en_src), en_idx, os.path.getsize(ru_src), int(ru_idx), delays, nb,
                      AI_MISSED_SPEECHY, AI_MISSED_SIM, AI_MISSED_MIN])
    try:
        with np.load(cache) as z_:
            if str(z_["sig"]) == sig:
                return np.array(z_["m"], bool)
    except Exception:
        pass
    FS_, Wn, H = 16000, 512, 160
    frq = np.fft.rfftfreq(Wn, 1 / FS_)
    bnd = np.array_split(np.flatnonzero((frq >= 300) & (frq <= 3400)), 24)
    win = np.hanning(Wn)

    def bands(src, idx):
        p = _sp.Popen([ffmpeg, "-v", "error", "-i", src, "-map", f"0:{idx}", "-af", f"pan=mono|c0=FC,aresample={FS_}",
                       "-f", "f32le", "-"], stdout=_sp.PIPE, stderr=_sp.DEVNULL)
        out, rest = [], np.zeros(0, np.float32)
        while True:
            b_ = p.stdout.read(FS_ * 4 * 30)
            if not b_:
                break
            x = np.concatenate([rest, np.frombuffer(b_[:len(b_) // 4 * 4], "<f4")])
            nf = max(0, (len(x) - Wn) // H + 1)
            if nf:
                ix = np.arange(Wn)[None, :] + H * np.arange(nf)[:, None]
                F = np.abs(np.fft.rfft(x[ix] * win, axis=1)) ** 2
                out.append(np.stack([F[:, b].mean(1) for b in bnd], 1).astype(np.float32))
                rest = x[nf * H:]
            else:
                rest = x
        p.wait()
        return np.concatenate(out) if out else np.zeros((0, 24), np.float32)
    Be, Bd = bands(en_src, en_idx), bands(ru_src, ru_idx)
    if len(Be) < 200 or len(Bd) < 200:
        return None
    Le, Ld = np.log(Be + 1e-12), np.log(Bd + 1e-12)
    ee, ed = Be.sum(1), Bd.sum(1)
    dl = sorted((float(t), float(d)) for t, d in (delays or [(0.0, 0.0)]))
    blk = AI_BLK / 48000

    def speechy(e):
        l_ = np.log(e + 1e-12)
        l_ = (l_ - l_.mean()) * np.hanning(len(l_))
        f_ = np.abs(np.fft.rfft(l_)) ** 2
        fr_ = np.fft.rfftfreq(len(l_), 0.01)
        return float(f_[(fr_ >= 3) & (fr_ < 8)].sum() / (f_[(fr_ >= 0.5) & (fr_ < 20)].sum() + 1e-20))
    live = 10 ** -5.5 * AI_BLK
    kim = ((Es[jc] > live) & (Es[jc] > E[jc] * 10 ** -2.5)) | ((Ds[jc] > live) & (Ds[jc] > D[jc] * 10 ** -2.5))
    kru = (Ds[jc] > live) & (Ds[jc] > D[jc] * 10 ** -2.5)
    flag = np.zeros(nb, bool)
    bridge = np.zeros(nb, bool)
    for b in range(nb):
        if E[jc, b] <= live or D[jc, b] <= live:
            continue
        f0 = int(b * blk * 100)
        d48 = next((d for t, d in reversed(dl) if t <= b * blk + 1e-6), dl[0][1])
        sh = int(round(-d48 / 480))
        a0, a1 = f0 - 75, f0 + 125
        if a0 < 0 or a1 > len(ee) or a0 + sh < 0 or a1 + sh > len(ed):
            continue
        se, sd = speechy(ee[a0:a1]), speechy(ed[a0 + sh:a1 + sh])
        if se < AI_MISSED_SPEECHY or sd < AI_MISSED_SPEECHY:
            continue
        x_ = Le[a0:a1] - Le[a0:a1].mean(0)
        y_ = Ld[a0 + sh:a1 + sh] - Ld[a0 + sh:a1 + sh].mean(0)
        sim = float((x_ * y_).sum() / np.sqrt((x_ * x_).sum() * (y_ * y_).sum() + 1e-20))
        if sim >= AI_MISSED_SIM:
            continue
        if not kim[b]:
            flag[b] = True
        elif not kru[b]:
            bridge[b] = True
    m = np.zeros(nb, bool)
    i = 0
    while i < nb:
        if flag[i] or bridge[i]:
            j = i
            while j < nb and (flag[j] or bridge[j]):
                j += 1
            if int(flag[i:j].sum()) >= AI_MISSED_MIN:
                m[i:j] = True
            i = j
        else:
            i += 1
    try:
        np.savez(cache, sig=np.array(sig), m=m)
    except Exception:
        pass
    return m


def ai_lone_voice(mp, lanes):
    if not AI_DUBOBJ_LONE:
        return None
    try:
        with np.load(mp) as z_:
            E, Es, D, Ds = (np.array(z_[k], np.float64) for k in ("E", "Es", "D", "Ds"))
    except Exception:
        return None
    nb, B = E.shape[1], AI_BLK
    en, ru = np.zeros(nb, bool), np.zeros(nb, bool)
    for j in range(min(len(lanes), len(E))):
        en |= (Es[j] > 10 ** -5.5 * B) & (Es[j] > E[j] * 10 ** -2.5)
        ru |= Ds[j] > 10 ** (AI_DUBOBJ_LONE_RU / 10) * B
    lone = np.zeros(nb, bool)
    if not en.any():
        return lone
    en[1:-1] |= en[:-2] & en[2:]
    cen = None
    if "C" in lanes and lanes.index("C") < len(E):
        j = lanes.index("C")
        lv = 1e-9 * B
        m = (E[j] > lv) & (D[j] > lv)
        q = 10 ** (AI_DUBOBJ_ROOM_GQ[0] / 10)
        mq = m & (Es[j] <= q * E[j]) & (Ds[j] <= q * D[j])
        if np.count_nonzero(mq) >= AI_DUBOBJ_ROOM_GQ[1]:
            m = mq
        g = float(E[j][m].sum() / D[j][m].sum()) if np.count_nonzero(m) >= 6 else 1.0
        g = min(max(g, 10 ** (-AI_DUBOBJ_GMAX / 10)), 10 ** (AI_DUBOBJ_GMAX / 10))
        cen = (D[j] * g, np.maximum(E[j] - Es[j], 0.0))
    pad = int(AI_DUBOBJ_LONE_PAD)
    i = 0
    while i < nb:
        if not en[i]:
            i += 1
            continue
        j2 = i
        while j2 < nb and en[j2]:
            j2 += 1
        ok = not ru[max(0, i - pad):min(nb, j2 + pad)].any()
        if ok and cen is not None:
            ok = float(cen[0][i:j2].sum()) <= float(cen[1][i:j2].sum()) * 10 ** (AI_DUBOBJ_LONE_ADD / 10) + 1e-6 * B * (j2 - i)
        if ok:
            lone[max(0, i - 1):min(nb, j2 + 1)] = True
        i = j2
    return lone


def ai_dub_lane_act(act, lanes, keep=None):
    act = np.array(act, copy=True)
    for j in range(act.shape[0]):
        m = act[j] != 0
        if not m.any():
            continue
        e = m.copy()
        for s_ in range(1, AI_DUB_SPEECH_POST + 1):
            e[s_:] |= m[:-s_]
        for s_ in range(1, AI_DUB_SPEECH_PRE + 1):
            e[:-s_] |= m[s_:]
        i_, nb_ = 0, len(e)
        while i_ < nb_:
            if not e[i_]:
                j_ = i_
                while j_ < nb_ and not e[j_]:
                    j_ += 1
                if 0 < i_ and j_ < nb_ and j_ - i_ <= AI_DUBOBJ_GAP:
                    e[i_:j_] = True
                i_ = j_
            else:
                i_ += 1
        if keep is not None and len(keep) == len(e):
            e &= m | ~keep
        act[j, e] = AI_DUB
        act[j, ~e] = AI_KEEP
    return act


AI_MODEL_TYPES = ("mel_band_roformer", "bs_roformer", "bandit", "bandit_v2", "mdx23c", "htdemucs", "scnet",
                  "scnet_unofficial", "segm_models", "bs_mamba2", "apollo", "torchseg")


def ai_custom_register(s=None):
    s = load_settings() if s is None else s
    ids = []
    for m in s.get("ai_custom_models") or []:
        try:
            mid = str(m["id"])
            if not mid.startswith("user_"):
                continue
            BANDIT_MODELS[mid] = {"title": f"{m.get('title') or mid} — своя модель", "type": m["type"],
                                  "cfg": (m["cfg"], []), "ckpt": (m["ckpt"], []), "custom": True}
            ids.append(mid)
        except Exception:
            continue
    for mid in [k for k in BANDIT_MODELS if BANDIT_MODELS[k].get("custom") and k not in ids]:
        BANDIT_MODELS.pop(mid, None)
    return ids


def ai_models_cfg(s=None):
    global AI_MAP_MODEL, AI_FULL_MODELS, AI_REFIND_MODELS
    s = load_settings() if s is None else s
    ai_custom_register(s)
    main = s.get("ai_main_model") or "kim"
    if main not in BANDIT_MODELS:
        main = "kim"
    full = list(s.get("ai_full_models") or [])
    spots = list(s.get("ai_spot_models") or [])
    ru2 = s.get("ai_ru2_model") or ("bsr" if main != "bsr" else "kim")
    ru2 = ru2 if (s.get("ai_ru2") and ru2 in BANDIT_MODELS and ru2 != main) else None
    if AI_BETA:
        if not beta_ok(main):
            main = AI_BETA_MODELS[0]
        full = [m for m in full if beta_ok(m)]
        spots = [m for m in spots if beta_ok(m)]
        ru2 = ru2 if (ru2 and beta_ok(ru2)) else None
    full = [m for m in dict.fromkeys(full) if m in BANDIT_MODELS and m != main]
    spots = [m for m in dict.fromkeys(spots) if m in BANDIT_MODELS]
    AI_MAP_MODEL = main
    AI_FULL_MODELS = tuple(full)
    AI_REFIND_MODELS = tuple(spots) or tuple(m for m in (AI_BETA_MODELS if AI_BETA else ("v2", "bsr")) if m != main)
    return {"main": main, "full": full, "spots": spots, "ru2": ru2}
BANDIT_SIZE_GB = 7.0


def bandit_python():
    p = os.path.join(BANDIT_VENV, "Scripts", "python.exe") if IS_WIN else os.path.join(BANDIT_VENV, "bin", "python")
    return p if os.path.isfile(p) else None


def bandit_inference():
    best = None
    for d, _, fs in os.walk(BANDIT_MSST):
        if "inference.py" in fs:
            p = os.path.join(d, "inference.py")
            if best is None or p.count(os.sep) < best.count(os.sep):
                best = p
    return best


def bandit_model_files(mid):
    m = BANDIT_MODELS[mid]
    d = os.path.join(BANDIT_DIR, "models", mid)
    return os.path.join(d, m["cfg"][0]), os.path.join(d, m["ckpt"][0])


def dbs_code_dir():
    if not os.path.isdir(BANDIT_DBS):
        return None
    for d, _, fs in os.walk(BANDIT_DBS):
        if "tiger.py" in fs and os.path.basename(d) == "models" and os.path.basename(os.path.dirname(d)) == "dbs":
            return os.path.dirname(os.path.dirname(d))
    return None


def _bandit_files_ready(mid):
    cfg, ck = bandit_model_files(mid)
    if BANDIT_MODELS[mid].get("runner") == "dbs" and not dbs_code_dir():
        return False
    return bool(bandit_python() and bandit_inference() and os.path.isfile(cfg) and os.path.isfile(ck))


def bandit_imports_bad(mid):
    return (_bstate().get("imports_bad") or {}).get(mid) or ""


def bandit_ready(mid):
    return _bandit_files_ready(mid) and not bandit_imports_bad(mid)


_GPUS = {}


def gpu_list():
    if "l" in _GPUS:
        return _GPUS["l"]
    out, dev_ = [], []
    if IS_WIN:
        try:
            r = subprocess.run([win_exe("powershell"), "-NoProfile", "-Command",
                                "Get-CimInstance Win32_VideoController | ForEach-Object { $_.Name + '|' + $_.PNPDeviceID }"],
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NOWIN, timeout=20)
            for ln in r.stdout.decode("utf-8", "replace").splitlines():
                if "|" not in ln:
                    continue
                nm, pid = ln.split("|", 1)
                pu = pid.upper()
                v = "nvidia" if "VEN_10DE" in pu else "amd" if "VEN_1002" in pu else "intel" if "VEN_8086" in pu else ""
                out.append((nm.strip(), v))
                md_ = re.search(r"DEV_([0-9A-F]{4})", pu)
                dev_.append(md_.group(1).lower() if md_ else "")
        except Exception:
            pass
    if not IS_WIN:
        try:
            seen_ = set()
            for c_ in sorted(os.path.join("/sys/class/drm", d_, "device", "vendor") for d_ in os.listdir("/sys/class/drm")
                             if re.fullmatch(r"card\d+", d_)):
                if not os.path.isfile(c_):
                    continue
                dv_ = os.path.realpath(os.path.dirname(c_))
                if dv_ in seen_:
                    continue
                seen_.add(dv_)
                ven_ = open(c_).read().strip().lower()
                v = {"0x10de": "nvidia", "0x1002": "amd", "0x8086": "intel"}.get(ven_, "")
                nm = {"nvidia": "NVIDIA", "amd": "AMD Radeon", "intel": "Intel"}.get(v, ven_)
                if v == "amd" and steam_deck():
                    nm = "AMD Radeon (Steam Deck)"
                out.append((nm, v))
                try:
                    dev_.append(open(os.path.join(dv_, "device")).read().strip().lower().replace("0x", ""))
                except Exception:
                    dev_.append("")
        except Exception:
            pass
    if not any(v == "nvidia" for _, v in out) and (shutil.which("nvidia-smi") or (IS_WIN and os.path.isfile(
            os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "nvidia-smi.exe")))):
        out.append(("NVIDIA", "nvidia"))
    _GPUS["d"] = [(n_, v_, dev_[i_] if i_ < len(dev_) else "") for i_, (n_, v_) in enumerate(out)]
    _GPUS["l"] = out
    return out


def has_amd():
    return any(v == "amd" for _, v in gpu_list())


def has_intel():
    return any(v == "intel" for _, v in gpu_list())


_AMD_GFX_IDS = {
    "gfx600": "6780 6784 6788 678a 6790 6791 6792 6798 6799 679a 679b 679e 679f",
    "gfx601": "6800 6801 6802 6806 6808 6809 6810 6811 6816 6817 6818 6819 "
              "6820 6821 6822 6823 6824 6825 6826 6827 6828 6829 682a 682b 682c 682d 682f 6830 6831 6835 6837 "
              "6838 6839 683b 683d 683f",
    "gfx602": "6600 6601 6602 6603 6604 6605 6606 6607 6608 6610 6611 6613 6617 6620 6621 6623 6631 "
              "6660 6663 6664 6665 6667 666f",
    "gfx700": "1304 1305 1306 1307 1309 130a 130b 130c 130d 130e 130f 1310 1311 1312 1313 1315 1316 1317 1318 "
              "131b 131c 131d",
    "gfx701": "67a0 67a1 67a2 67a8 67a9 67aa 67b0 67b1 67b8 67b9 67ba 67be",
    "gfx703": "9830 9831 9832 9833 9834 9835 9836 9837 9838 9839 983a 983b 983c 983d 983e 983f "
              "9850 9851 9852 9853 9854 9855 9856 9857 9858 9859 985a 985b 985c 985d 985e 985f",
    "gfx704": "6640 6641 6646 6647 6649 664d 6650 6651 6658 665c 665d 665f",
    "gfx801": "9870 9874 9875 9876 9877",
    "gfx802": "6900 6901 6902 6903 6907 6920 6921 6928 6929 692b 692f 6930 6938 6939 693b",
    "gfx803": "7300 730f "
              "67c0 67c1 67c2 67c4 67c7 67c8 67c9 67ca 67cc 67cf 67d0 67d4 67df 6fdf "
              "67e0 67e1 67e3 67e7 67e8 67e9 67eb 67ef 67ff "
              "6980 6981 6985 6986 6987 698f 6995 6997 699f 694c 694e 694f",
    "gfx810": "98e4",
    "gfx900": "6860 6861 6862 6863 6864 6867 6868 6869 686a 686b 686c 686d 686e 686f 687f",
    "gfx902": "15dd 15d8",
    "gfx904": "69a0 69a1 69a2 69a3 69af",
    "gfx906": "66a0 66a1 66a2 66a3 66a4 66a7 66af",
    "gfx908": "7388 738c 738e 7390",
    "gfx90a": "7408 740c 740f 7410",
    "gfx90c": "15e7 1636 1638 164c",
    "gfx942": "74a0 74a1 74a2 74a5 74a9 74b5 74b9 74bd",
    "gfx950": "75a0 75a3 75a8",
    "gfx1010": "7310 7312 7318 7319 731a 731b 731e 731f",
    "gfx1011": "7360 7362",
    "gfx1012": "7340 7341 7347 734f",
    "gfx1013": "13db 13f9 13fa 13fb 13fc 13fe 143f",
    "gfx1030": "73a0 73a1 73a2 73a3 73a5 73a8 73a9 73ab 73ac 73ad 73ae 73af 73bf",
    "gfx1031": "73c0 73c1 73c3 73da 73db 73dc 73dd 73de 73df",
    "gfx1032": "73e0 73e1 73e2 73e3 73e8 73e9 73ea 73eb 73ec 73ed 73ef 73ff",
    "gfx1033": "163f 1435",
    "gfx1034": "7420 7421 7422 7423 7424 743f",
    "gfx1035": "164d 1681",
    "gfx1036": "164e 13c0 1506",
    "gfx1100": "7448 7449 744a 744b 744c 745e",
    "gfx1101": "7460 7461 7470 747e",
    "gfx1102": "73f0 7480 7481 7483 7487 7489 748b 7499 749f",
    "gfx1103": "15bf 15c8 164f 1900 1901",
    "gfx1150": "150e",
    "gfx1151": "1586",
    "gfx1152": "1114",
    "gfx1200": "7590",
    "gfx1201": "7550 7551",
}
_AMD_GFX = {d_: g_ for g_, ds_ in _AMD_GFX_IDS.items() for d_ in ds_.split()}
_AMD_APU_GFX = {"gfx700", "gfx703", "gfx801", "gfx810", "gfx902", "gfx90c", "gfx1013", "gfx1033", "gfx1035",
                "gfx1036", "gfx1103", "gfx1150", "gfx1151", "gfx1152"}
_AMD_GFX_NAMES = [
    (r"steam deck|custom gpu 0405", "gfx1033"),
    (r"rx\s*9070|ai pro r9700", "gfx1201"), (r"rx\s*90[56]0", "gfx1200"),
    (r"rx\s*79\d0|w79\d0|w7800", "gfx1100"), (r"rx\s*7[78]00(?!\s*s)|w7700|v710", "gfx1101"),
    (r"rx\s*7[3-7]\d0|w7[4-6]00", "gfx1102"),
    (r"\b(?:740|760|780)m\b", "gfx1103"), (r"\b(?:880|890)m\b", "gfx1150"), (r"\b80[4-6]0s\b", "gfx1151"),
    (r"\b860m\b", "gfx1152"), (r"\b(?:660|680)m\b", "gfx1035"),
    (r"rx\s*6[6-8]00\s*s\b", "gfx1032"), (r"rx\s*6(?:800|850)\s*m\b", "gfx1031"),
    (r"rx\s*6[89][05]0|w6[89]00|v620", "gfx1030"), (r"rx\s*67[05]0|w67\d0", "gfx1031"),
    (r"rx\s*66[05]0|w66\d0", "gfx1032"), (r"rx\s*6[345]\d0|w6[345]00", "gfx1034"),
    (r"pro\s*(?:5600m|v520)", "gfx1011"), (r"rx\s*5[67]\d0|w5700|pro\s*5[67]\d0", "gfx1010"),
    (r"rx\s*5[35]\d0|w5[35]00|pro\s*5[35]00", "gfx1012"),
    (r"radeon\s*(?:pro\s*)?vii|mi50|mi60", "gfx906"), (r"vega\s*(?:56|64)|vega frontier", "gfx900"),
    (r"rx\s*(?:4[678]0|5[4-9]0x?)\b|r9\s*(?:fury|nano)", "gfx803"),
]


def _kfd_gfx():
    if "kfd" in _GPUS:
        return _GPUS["kfd"]
    r_ = {}
    try:
        top_ = "/sys/class/kfd/kfd/topology/nodes"
        for nd_ in os.listdir(top_):
            try:
                pr_ = dict(ln.split(None, 1) for ln in open(os.path.join(top_, nd_, "properties")) if " " in ln)
                gv_, did_ = int(pr_.get("gfx_target_version", "0")), int(pr_.get("device_id", "0"))
            except Exception:
                continue
            if gv_ and did_ and int(pr_.get("vendor_id", "0")) == 0x1002:
                r_[f"{did_:04x}"] = f"gfx{gv_ // 10000}{gv_ // 100 % 100}{gv_ % 100:x}"
    except Exception:
        pass
    _GPUS["kfd"] = r_
    return r_


def amd_gfx_list():
    lst_ = gpu_list()
    d_ = _GPUS.get("d") or []
    if [(n_, v_) for n_, v_, _ in d_] != list(lst_):
        d_ = [(n_, v_, "") for n_, v_ in lst_]
    kfd_ = {} if IS_WIN else _kfd_gfx()
    out = []
    for nm_, v_, did_ in d_:
        if v_ != "amd":
            continue
        g_ = "gfx1033" if steam_deck() else (kfd_.get(did_) or _AMD_GFX.get(did_) or "")
        if not g_:
            g_ = next((g for p_, g in _AMD_GFX_NAMES if re.search(p_, nm_.lower())), "")
        if g_ and g_ not in out:
            out.append(g_)
    out.sort(key=lambda g: g in _AMD_APU_GFX)
    return out


def steam_deck():
    try:
        return open("/sys/class/dmi/id/product_name").read().strip() in ("Jupiter", "Galileo")
    except Exception:
        return False


def gpu_text():
    g = [n for n, v in gpu_list() if v in ("nvidia", "amd")]
    if not g:
        return "видеокарта NVIDIA или AMD Radeon не найдена — BandIt будет на процессоре (медленнее)"
    return "видеокарта: " + ", ".join(g) + " — PyTorch для неё" + \
        ((" (у AMD — RX 7000/9000 и Ryzen AI; другие Radeon — пробно: сборками AMD для RX 5000/6000, через ZLUDA, "
          "если стоит AMD HIP SDK, или своим расчётом Kim через Vulkan; не посчитает — на процессоре)" if IS_WIN else
          " (AMD — пробно через ROCm; не посчитает — на процессоре)") if has_amd() else "")


def has_nvidia():
    if not IS_WIN:
        return bool(shutil.which("nvidia-smi"))
    return bool(shutil.which("nvidia-smi") or
                os.path.isfile(os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "nvidia-smi.exe")))


def _bandit_env():
    os.environ["UV_PYTHON_INSTALL_DIR"] = os.path.join(BANDIT_DIR, "python")
    os.environ["UV_CACHE_DIR"] = os.path.join(BANDIT_DIR, "uv", "cache")
    os.environ["UV_LINK_MODE"] = "copy"
    os.environ["UV_NO_PROGRESS"] = "1"
    os.environ["PYTHONIOENCODING"] = "utf-8"
    os.environ["PYTHONUTF8"] = "1"
    os.environ["PYTHONUNBUFFERED"] = "1"
    if not IS_WIN and steam_deck() and "HSA_OVERRIDE_GFX_VERSION" not in os.environ:
        os.environ["HSA_OVERRIDE_GFX_VERSION"] = "10.3.0"
    if not IS_WIN and steam_deck():
        os.environ.setdefault("OMP_NUM_THREADS", "8")
    _gpu_pick_apply()
    if IS_WIN:
        zluda_env()


def _hf_pinned(urls):
    first, last = [], []
    for u in urls:
        m_ = re.match(r"https://huggingface\.co/(.+?)/resolve/main/(.+)$", u)
        if m_ and m_.group(1) in _HF_REV:
            first.append(f"https://huggingface.co/{m_.group(1)}/resolve/{_HF_REV[m_.group(1)]}/{m_.group(2)}")
            last.append(u)
        else:
            first.append(u)
    return first + last


def _sha256_file(path, cancel=None):
    import hashlib
    h_ = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(8 << 20)
            if not b:
                break
            h_.update(b)
            if cancel:
                cancel()
    return h_.hexdigest()


def _sha_mark(path, sha, unverified=False):
    try:
        tmp_ = path + f".sha256.{os.getpid()}.{threading.get_ident()}.tmp"
        with open(tmp_, "w", encoding="utf-8") as f:
            f.write(f"{sha} {os.path.getsize(path)}" + (" unverified" if unverified else "") + "\n")
        os.replace(tmp_, path + ".sha256")
    except Exception:
        pass


def _sha_side(path):
    try:
        t_ = open(path + ".sha256", encoding="utf-8").read().split()
        if len(t_) >= 2 and int(t_[1]) == os.path.getsize(path):
            return t_[0].lower(), "unverified" in t_[2:]
    except Exception:
        pass
    return None


def _sha_marked(path, sha):
    s_ = _sha_side(path)
    return bool(s_ and not s_[1] and s_[0] == sha.lower())


def _dl_any(urls, dst, progress, log, title, sha256=None):
    err = None
    tmp = dst + ".dl"
    for u in _hf_pinned(urls):
        try:
            http_download(u, tmp if sha256 else dst, progress, log, title)
            if not sha256:
                return dst
            got = _sha256_file(tmp)
            if got.lower() != sha256.lower():
                try:
                    os.remove(tmp)
                except Exception:
                    pass
                err = RuntimeError("файл не совпал с проверенным")
                log(f"  Файл с {u.split('/')[2]} ({title}) не совпал с проверенным — не взят")
                continue
            os.replace(tmp, dst)
            _sha_mark(dst, sha256)
            return dst
        except Cancelled:
            raise
        except Exception as ex:
            err = ex
            log(f"  не скачалось с {u.split('/')[2]}: {ex}")
        finally:
            for f_ in (tmp, tmp + ".part"):
                if sha256 and os.path.isfile(f_):
                    try:
                        os.remove(f_)
                    except Exception:
                        pass
    raise RuntimeError(f"{title}: не удалось скачать ({err})")


def bandit_model_verify(mid, log=lambda t: None):
    m = BANDIT_MODELS[mid]
    sha = m.get("sha256")
    ck = bandit_model_files(mid)[1]
    if not os.path.isfile(ck):
        return False
    if not sha:
        return True
    s_ = _sha_side(ck)
    if s_ and (s_[1] or s_[0] == sha.lower()):
        return not s_[1] and s_[0] == sha.lower()
    title = m["title"].split(" — ")[0]
    log(f"  Проверка файла модели {title}…")
    try:
        got = _sha256_file(ck)
    except Exception as ex:
        log(f"  ! файл модели {title} не прочитался: {ex}")
        return False
    if got.lower() == sha.lower():
        _sha_mark(ck, sha)
        return True
    _sha_mark(ck, got, unverified=True)
    log(f"  Файл модели {title} отличается от проверенного — программа продолжает работать на нём")
    return False


def bandit_unverified_models():
    out = []
    for mid, m in BANDIT_MODELS.items():
        ck = bandit_model_files(mid)[1]
        s_ = _sha_side(ck) if m.get("sha256") and os.path.isfile(ck) else None
        if s_ and s_[1]:
            out.append(m["title"].split(" — ")[0])
    return out


def bandit_venv_fix(R, log=lambda t: None):
    py = bandit_python()
    if not py:
        return False
    home = ""
    try:
        for ln in open(os.path.join(BANDIT_VENV, "pyvenv.cfg"), encoding="utf-8", errors="replace"):
            if ln.split("=")[0].strip().lower() == "home":
                home = ln.split("=", 1)[1].strip()
    except Exception:
        pass
    if home and os.path.isdir(home):
        return True
    try:
        code, o = R.run([py, "-c", "print('PYOK')"], quiet=True)
    except Cancelled:
        raise
    except Exception as ex:
        code, o = -1, str(ex)
    if code == 0 and "PYOK" in (o or ""):
        return True
    if _BANDIT_SAID.get("venv_fix"):
        return False
    _BANDIT_SAID["venv_fix"] = 1
    log("  Окружение ИИ ссылается на Python, которого больше нет" + (f" ({home})" if home else "") +
        " — папку программы, похоже, перенесли. Ставлю Python 3.12 для ИИ заново (PyTorch и пакеты остаются)…")
    _bandit_env()
    if not os.path.isfile(BANDIT_UV):
        log("  ! нет uv — нажмите «Скачать» у ИИ в «Инструментах»")
        return False
    code, o = R.run([BANDIT_UV, "venv", "--python", "3.12", "--allow-existing", BANDIT_VENV], quiet=True)
    try:
        code2, o2 = R.run([bandit_python() or py, "-c", "print('PYOK')"], quiet=True)
    except Cancelled:
        raise
    except Exception as ex:
        code2, o2 = -1, str(ex)
    if code2 == 0 and "PYOK" in (o2 or ""):
        log("  ✓ окружение ИИ починено")
        return True
    log("  ! окружение ИИ не починилось: " + ((o or "") + "\n" + (o2 or "")).strip()[-300:] +
        "\n    «Инструменты» → ИИ → «Скачать» поставит его заново")
    return False


_TORCH_CHECK = """import torch
import torch.nn.functional as F
D = 'cuda'
def _chk(D):
 g = torch.Generator().manual_seed(1234)
 rn = lambda *s_: torch.randn(*s_, generator=g)
 dt = D.split(':')[0]
 x1, q, k, v = rn(4096) * 20, rn(2, 4, 64, 32), rn(2, 4, 64, 32), rn(2, 4, 64, 32)
 a, b = rn(8, 64, 32), rn(8, 32, 48)
 h1, h2, sm, wav = rn(128, 256), rn(256, 128), rn(64, 256) * 5, rn(2, 16384)
 def amp(f, d):
  if d == 'cpu':
   return f().float()
  with torch.autocast(device_type=dt, dtype=torch.float16):
   return f().float()
 def stft(d):
  w = torch.hann_window(2048, device=d)
  S = torch.stft(wav.to(d), 2048, 441, window=w, center=True, return_complex=True)
  return S, torch.istft(S, 2048, 441, window=w, center=True, length=wav.shape[-1])
 tests = [
  ('умножение', lambda d: (torch.ones(256, 256, device=d) @ torch.ones(256, 256, device=d), 1e-6)),
  ('arange', lambda d: (torch.arange(4096, device=d).float().cumsum(0) / 4096 + x1.to(d) * 2, 1e-5)),
  ('sin/cos/exp', lambda d: (torch.sin(x1.to(d)) + torch.cos(x1.to(d)) * torch.exp(-x1.to(d).abs() / 10), 1e-4)),
  ('einsum', lambda d: (torch.einsum('bhid,bhjd->bhij', q.to(d), k.to(d)), 1e-2)),
  ('bmm', lambda d: (torch.bmm(a.to(d), b.to(d)), 1e-2)),
  ('softmax', lambda d: (F.softmax(sm.to(d), dim=-1) + F.normalize(sm.to(d), dim=-1), 1e-4)),
  ('float16', lambda d: (amp(lambda: h1.to(d) @ h2.to(d), d), 1e-2)),
  ('stft/istft', lambda d: (stft(d), 1e-3)),
  ('внимание', lambda d: (F.scaled_dot_product_attention(q.to(d), k.to(d), v.to(d)), 1e-2)),
  ('внимание float16', lambda d: (amp(lambda: F.scaled_dot_product_attention(q.to(d), k.to(d), v.to(d)), d), 2e-2)),
 ]
 bad = []
 for nm, f in tests:
  try:
   r, tol = f(D)
   e_ = f('cpu')[0]
   if D != 'cpu':
    torch.cuda.synchronize()
   r, e_ = (r, e_) if isinstance(r, tuple) else ((r,), (e_,))
   if nm == 'stft/istft':
    r, e_ = r + (r[1],), e_ + (wav,)
   er = [float((x_.detach().cpu() - y_).abs().max() / y_.abs().max().clamp_min(1e-6)) for x_, y_ in zip(r, e_)]
   if not all(x_ <= tol for x_ in er):
    nan_ = any(x_ != x_ or x_ == float('inf') for x_ in er)
    bad.append((nm, 'не числа (NaN/inf)' if nan_ else 'расхождение %.2g' % max(er)))
  except Exception as ex:
   bad.append((nm, ('ошибка ' + type(ex).__name__ + ': ' + str(ex).strip().splitlines()[0][:60]).strip(': ')))
 return bad
c = torch.cuda.is_available()
#PICK#
n = '-'
if c:
 try:
  n = torch.cuda.get_device_name()
  bad = _chk(D)
  if bad:
   c = False
   w_ = '; '.join(k_ + ': ' + v_ for k_, v_ in bad[:4]).replace(chr(10), ' ').replace(chr(13), ' ')
   if [k_ for k_, _ in bad] == ['stft/istft']:
    w_ = 'только ' + w_ + '; остальное верно'
   n = 'считает неверно: ' + n + ' (' + w_ + ')'
 except Exception:
  c = False
print('TORCH', torch.__version__, int(c), n)
if c:
 try:
  print('VRAM', torch.cuda.get_device_properties(torch.cuda.current_device()).total_memory / 2**30)
 except Exception:
  pass
"""


_TI_CACHE = {}
_TI_ERR = {}


def bandit_torch_info(R, cached=False):
    py = bandit_python()
    if not py or not bandit_venv_fix(R):
        _TI_ERR.clear()
        return None
    key_ = (py, os.environ.get("ATMOSDUB_ZLUDA", ""), os.environ.get("ATMOSDUB_ZLUDA_STFT", ""))
    if cached and _TI_CACHE.get("key") == key_:
        return _TI_CACHE["ti"]
    _TI_CACHE.clear()
    ti_ = _bandit_torch_check(R, py)
    if ti_ and ti_[1] and IS_WIN and os.environ.get("ATMOSDUB_ZLUDA"):
        zluda_adopt(ti_)
    hang_ = _TI_CACHE.pop("idle", False)
    if hang_ or (ti_ is not None and (ti_[1] or not re.search(r"(?i)memory|памят", ti_[2]))):
        _TI_CACHE.update(key=key_, ti=ti_)
    return ti_


def _bandit_torch_check(R, py):
    pick_ = _gpu_pick_wanted()
    src_ = _TORCH_CHECK.replace("#PICK#\n", _TORCH_PICK_SRC if pick_ else "")
    code, o = R.run([py, "-c", (_TORCH_PICK_PRE if pick_ else "") + src_], quiet=True,
                    idle_timeout=1500 if os.environ.get("ATMOSDUB_ZLUDA") else 180)
    if "ATMOSDUB_IDLE_TIMEOUT" in o:
        _TI_CACHE["idle"] = True
    m = re.search(r"TORCH (\S+) (\d) (.*)", o)
    _TI_ERR.clear()
    if not (code == 0 and m):
        try:
            _TI_ERR["hang"] = "ATMOSDUB_IDLE_TIMEOUT" in o
            _TI_ERR["t"] = "проверка PyTorch не ответила (зависла)" if _TI_ERR["hang"] else torch_load_diag(o)
        except Exception as ex_:
            act_log("ИИ", f"разбор ошибки PyTorch не удался: {ex_}")
    mv = re.search(r"VRAM ([\d.]+)", o)
    if mv:
        _BANDIT_SAID["vram"] = float(mv.group(1))
    if m and m.group(2) == "1" and os.environ.get("ATMOSDUB_ZLUDA"):
        m = re.search(r"TORCH (\S+) (\d) (.*)", f"TORCH {m.group(1)} 1 " +
                      re.sub(r"\s*\[ZLUDA\]", "", m.group(3).strip()) + " через ZLUDA")
    if m:
        _BANDIT_SAID["gpu_name"] = m.group(3).strip()
    if pick_ and code == 0 and m:
        mp_ = re.search(r"PICK (\d+) (\d+)", o)
        _gpu_pick_save(int(mp_.group(1)) if (mp_ and m.group(2) == "1") else None)
    return (m.group(1), m.group(2) == "1", m.group(3).strip()) if (code == 0 and m) else None


_TORCH_PICK_PRE = ("import os\nif os.environ.get('ATMOSDUB_GPU_PICK'):\n"
                   " os.environ.pop('HIP_VISIBLE_DEVICES', None); os.environ.pop('ATMOSDUB_GPU_PICK', None)\n")
_TORCH_PICK_SRC = ("if c and torch.cuda.device_count() > 1:\n try:\n"
                   "  k_ = max(range(torch.cuda.device_count()),\n"
                   "           key=lambda i_: torch.cuda.get_device_properties(i_).total_memory)\n"
                   "  torch.cuda.set_device(k_)\n  print('PICK', k_, torch.cuda.device_count())\n except Exception:\n  pass\n")


def _gpu_pick_wanted():
    return IS_WIN and has_amd() and not has_nvidia()


def _gpu_pick_save(k):
    if _bstate().get("gpu_pick") != k:
        _bstate_set(gpu_pick=k)
    _gpu_pick_apply()


def _gpu_pick_apply():
    if not _gpu_pick_wanted():
        return
    k_ = _bstate().get("gpu_pick")
    ours_ = bool(os.environ.get("ATMOSDUB_GPU_PICK"))
    if k_ is None:
        if ours_:
            os.environ.pop("HIP_VISIBLE_DEVICES", None)
            os.environ.pop("ATMOSDUB_GPU_PICK", None)
    elif ours_ or "HIP_VISIBLE_DEVICES" not in os.environ:
        os.environ["HIP_VISIBLE_DEVICES"] = str(k_)
        os.environ["ATMOSDUB_GPU_PICK"] = "1"


BANDIT_STATE = os.path.join(BANDIT_DIR, "state.json")


def _bstate():
    try:
        return json.load(open(BANDIT_STATE, encoding="utf-8"))
    except Exception:
        return {}


_BSTATE_LOCK = threading.Lock()


def _bstate_set(**kw):
    with _BSTATE_LOCK:
        st_ = _bstate()
        st_.update(kw)
        try:
            os.makedirs(BANDIT_DIR, exist_ok=True)
            tmp_ = BANDIT_STATE + f".{os.getpid()}.tmp"
            with open(tmp_, "w", encoding="utf-8") as f:
                json.dump(st_, f, ensure_ascii=False)
            os.replace(tmp_, BANDIT_STATE)
        except Exception:
            pass


def _http_json(url):
    import urllib.request
    return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "AtmosDub"}),
                                             timeout=20).read().decode("utf-8"))


def _d(iso):
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", iso or "")
    return f"{m.group(1)}.{m.group(2)}.{m.group(3)}" if m else None


MSST_DIR_NAME = "Music-Source-Separation-Training-main"


def msst_commit_local():
    try:
        c_ = open(os.path.join(BANDIT_MSST, "commit.txt"), encoding="utf-8").read().strip()
        if re.fullmatch(r"[0-9a-f]{40}", c_):
            return c_
    except Exception:
        pass
    try:
        for n_ in os.listdir(BANDIT_MSST):
            m_ = re.fullmatch(r"Music-Source-Separation-Training-([0-9a-f]{40})", n_)
            if m_:
                return m_.group(1)
    except Exception:
        pass
    return None


def _msst_settle(commit=None):
    main_ = os.path.join(BANDIT_MSST, MSST_DIR_NAME)
    try:
        for n_ in os.listdir(BANDIT_MSST):
            m_ = re.fullmatch(r"Music-Source-Separation-Training-([0-9a-f]{40})", n_)
            if not m_:
                continue
            src_ = os.path.join(BANDIT_MSST, n_)
            if os.path.exists(main_):
                old_ = os.path.join(BANDIT_DIR, "msst-old")
                shutil.rmtree(old_, ignore_errors=True)
                try:
                    os.rename(main_, old_)
                except Exception:
                    return False
                shutil.rmtree(old_, ignore_errors=True)
            try:
                os.rename(src_, main_)
            except Exception:
                return False
            commit = m_.group(1)
        if commit and os.path.isfile(os.path.join(main_, "inference.py")):
            with open(os.path.join(BANDIT_MSST, "commit.txt"), "w", encoding="utf-8") as f:
                f.write(commit + "\n")
        return os.path.isdir(main_)
    except Exception:
        return False


def msst_pin_moved():
    c_ = msst_commit_local()
    return bool(c_ and bandit_inference() and c_ != MSST_COMMIT)


def bandit_updates():
    st_ = _bstate()
    stamp = st_.get("stamp")
    if not stamp:
        return {}
    try:
        bandit_imports_precheck(Runner(lambda t: None), lambda t: None)
    except Exception:
        pass
    out, notes = {}, {}
    today_ = time.strftime("%Y.%m.%d") + ".1"
    if msst_pin_moved():
        out["код MSST"] = today_
    plan = st_.get("plan") or []
    try:
        if ((plan and plan[0] == "cpu") or "+cpu" in str(st_.get("torch") or "")) and \
                _cpu_mark_rev(os.path.join(BANDIT_DIR, "torch_cpu.ok")) < gpu_plans_rev():
            out["сборки PyTorch для видеокарты"] = today_
    except Exception:
        pass
    if len(plan) == 3 and plan[2] and "download.pytorch.org" in plan[2] and st_.get("torch") and \
            not zluda_in_use(st_):
        try:
            j = _http_json("https://pypi.org/pypi/torch/json")
            lv = j["info"]["version"]
            cur_ = st_["torch"].split("+")[0]
            if _vtuple(lv) > _vtuple(cur_):
                d_ = _d((j["releases"].get(lv) or [{}])[0].get("upload_time_iso_8601") or
                        (j["releases"].get(lv) or [{}])[0].get("upload_time"))
                notes[f"Вышел PyTorch {lv} — программа остаётся на проверенной версии {cur_}"] = d_ or stamp
        except Exception:
            pass
    if dbs_code_dir():
        try:
            d_ = _d(_http_json(DBS_API)["commit"]["committer"]["date"])
            if d_ and d_ > stamp:
                notes["Авторы DBS-TIGER изменили код — программа продолжает работать на проверенном"] = d_
        except Exception:
            pass
    for mid, m in BANDIT_MODELS.items():
        if not bandit_ready(mid):
            if bandit_imports_bad(mid):
                out["нет пакетов для " + m["title"].split(" — ")[0]] = today_
                continue
            if AI_BETA and mid not in AI_BETA_MODELS:
                continue
            if bandit_python() and bandit_inference():
                out["нет модели " + m["title"].split(" — ")[0]] = today_
            continue
        try:
            u = m["ckpt"][1][0]
            tail_ = u.split("/resolve/main/")[1]
            folder = tail_.rsplit("/", 1)[0] if "/" in tail_ else ""
            repo = u.split("huggingface.co/")[1].split("/resolve/")[0]
            for f in _http_json(f"https://huggingface.co/api/models/{repo}/tree/main/{folder}?expand=true"):
                if f.get("path", "").endswith(m["ckpt"][0]):
                    d_ = _d((f.get("lastCommit") or {}).get("date"))
                    if d_ and d_ > stamp:
                        notes[f"На сайте автора изменился файл модели {m['title'].split(' — ')[0]} — программа "
                              f"продолжает работать на проверенном"] = d_
        except Exception:
            pass
    _bstate_set(notes=notes)
    return out


def bandit_latest():
    up = bandit_updates()
    _bstate_set(updates=up)
    return max(up.values()) if up else _bstate().get("stamp")


def bandit_update_tip(todo=True):
    st_ = _bstate()
    up_, notes_ = (st_.get("updates") or {}) if todo else {}, st_.get("notes") or {}
    todo_ = []
    for k_ in up_:
        if k_.startswith("нет модели "):
            todo_.append("скачать модель " + k_[len("нет модели "):])
        elif k_.startswith("нет пакетов для "):
            todo_.append("доставить пакеты Python для " + k_[len("нет пакетов для "):])
        elif k_ == "код MSST" and msst_pin_moved():
            todo_.append("поставить код MSST той версии, на которой проверена программа")
        elif k_ == "сборки PyTorch для видеокарты":
            todo_.append("один раз попробовать новые сборки PyTorch для видеокарты (сейчас ИИ считает на процессоре)")
    t_ = ("Нажмите «Скачать», чтобы " + ", ".join(todo_) + ". Остальное не скачивается заново.") if todo_ else ""
    notes_ = list(notes_)
    un_ = bandit_unverified_models()
    if un_:
        notes_.append((f"Файл модели {un_[0]} отличается" if len(un_) == 1 else
                       "Файлы моделей " + ", ".join(un_) + " отличаются") +
                      " от проверенного — программа работает на " + ("нём" if len(un_) == 1 else "них"))
    if notes_:
        t_ += ("\n\n" if t_ else "") + ".\n".join(notes_) + "."
    return t_


def bandit_local():
    return _bstate().get("stamp")


_BANDIT_LOCK = threading.Lock()
_TORCH_SYS_LIBS = {"libatomic.so": "libatomic1", "libnuma.so": "libnuma1", "libelf.so": "libelf1",
                   "libdrm_amdgpu.so": "libdrm-amdgpu1", "libdrm.so": "libdrm2", "libgomp.so": "libgomp1"}


def _torch_sys_lib_missing(R, py):
    try:
        code, o = R.run([py, "-c", "import torch"], quiet=True)
    except Cancelled:
        raise
    except Exception:
        return None
    m = re.search(r"(lib[\w.+-]+\.so[.\d]*): cannot open shared object file", o or "")
    if code == 0 or not m:
        return None
    lib = m.group(1)
    pkg = next((v for k, v in _TORCH_SYS_LIBS.items() if lib.startswith(k)), None)
    return lib, pkg


def _torch_pin(pk, ver):
    if not ver:
        return list(pk)
    return [p_ + "==" + ver if re.fullmatch(r"torch(\[[\w,-]+\])?", p_) else p_ for p_ in pk]


AI_PKG_LOCK = dict(s_.split("==") for s_ in """
    absl-py==2.5.1 accelerate==1.16.0 aiohappyeyeballs==2.7.1 aiohttp==3.14.5 aiosignal==1.4.0
    annotated-types==0.8.0 antlr4-python3-runtime==4.9.3 asteroid==0.7.0 asteroid-filterbanks==0.4.0 attrs==26.1.0
    audiomentations==0.24.0 audioread==3.1.0 auraloss==0.4.0 beartype==0.14.1 cached-property==2.0.1 cffi==2.1.1
    charset-normalizer==3.5.2 click==8.5.1 cloudpickle==3.1.3 contourpy==1.4.0 cycler==0.12.1 decorator==5.3.2
    demucs==4.0.0 dora-search==0.1.13 efficientnet-pytorch==0.7.1 einops==0.8.1 filelock==4.2.4 fonttools==4.68.0
    frozenlist==1.8.0 fsspec==2026.9.0 hf-xet==1.8.0 huggingface-hub==0.36.2 hyper-connections==0.1.11 idna==3.20
    jinja2==3.1.6 joblib==1.6.0 julius==0.2.8 keyboard==0.13.5 kiwisolver==1.5.1 lameenc==1.9.0 librosa==0.9.2
    lightning-utilities==0.15.3 llvmlite==0.50.0 loralib==0.1.2 markupsafe==3.0.3 matplotlib==3.11.2
    mir-eval==0.8.2 ml-collections==1.1.0 moises-light==0.1.5 mpmath==1.3.0 multidict==7.2.1 munch==4.0.0
    narwhals==2.29.0 networkx==3.7 numba==0.68.1 numpy==2.5.5 omegaconf==2.2.3 openunmix==1.3.0 packaging==26.3
    pandas==3.1.1 pb-bss-eval==0.0.2 pedalboard==0.8.9 pillow==13.0.0 platformdirs==4.14.8 pooch==1.9.0
    pretrainedmodels==0.7.4 primepy==1.3 prodigyopt==1.1.2 propcache==0.5.4 psutil==7.2.2 pycparser==3.12
    pydantic==2.14.4 pydantic-core==2.50.5 pyparsing==3.3.3 pystoi==0.4.1 python-dateutil==4.0.0
    pytorch-lightning==2.6.6 pytorch-ranger==0.1.1 pyyaml==6.0.4 regex==2026.11.19 requests==2.34.2 resampy==0.4.3
    retrying==1.4.2 rotary-embedding-torch==0.3.5 safetensors==0.8.0 scikit-learn==1.9.1 scipy==1.18.1
    segmentation-models-pytorch==0.3.3 soundfile==0.14.0 spafe==0.3.2 submitit==1.5.4 sympy==1.14.0
    threadpoolctl==3.8.0 tokenizers==0.15.2 torch-audiomentations==0.12.0 torch-l1-snr==0.2.1 torch-log-wmse==1.1.0
    torch-optimizer==0.1.0 torch-pitch-shift==1.2.5 torch-stoi==0.2.3 torchmetrics==0.11.4 tqdm==4.70.1
    transformers==4.35.2 treetable==0.2.6 typing-extensions==4.16.0 typing-inspection==0.4.5 tzdata==2026.6
    urllib3==2.8.0 yarl==1.25.1
""".split())


def _pep503(n):
    return re.sub(r"[-_.]+", "-", n.strip()).lower()


def _ver_tuple(v):
    return tuple(int(x_) for x_ in re.findall(r"\d+", v.split("+")[0]))


def _ver_fits(ver, spec):
    for cl_ in spec.split(","):
        cl_ = cl_.strip()
        if not cl_:
            continue
        m_ = re.fullmatch(r"(===|==|~=|>=|<=|!=|>|<)\s*([\w.*+!-]+)", cl_)
        if not m_:
            return False
        op_, w_ = m_.groups()
        v_, t_ = _ver_tuple(ver), _ver_tuple(w_.rstrip(".*"))
        if not t_:
            return False
        k_ = len(t_)
        n_ = max(len(v_), k_)
        v_, t_ = v_ + (0,) * (n_ - len(v_)), t_ + (0,) * (n_ - k_)
        if op_ in ("==", "===", "!="):
            eq_ = v_[:k_] == t_[:k_] if w_.endswith(".*") else v_ == t_
            ok_ = eq_ if op_ != "!=" else not eq_
        elif op_ == "~=":
            ok_ = v_ >= t_ and v_[:k_ - 1] == t_[:k_ - 1]
        else:
            ok_ = {">=": v_ >= t_, "<=": v_ <= t_, ">": v_ > t_, "<": v_ < t_}[op_]
        if not ok_:
            return False
    return True


def _lock_pins(lines=(), have=None):
    pins_ = dict(AI_PKG_LOCK)
    pins_.update(have or {})
    for s_ in lines:
        s0_ = s_.split(";")[0].strip()
        n_ = _pep503(re.split(r"[<>=~!\[; @]", s0_)[0])
        spec_ = re.sub(r"^[\w.-]+(\[[^\]]*\])?", "", s0_).strip()
        if n_ in pins_ and spec_ and not _ver_fits(pins_[n_], spec_):
            pins_.pop(n_)
    return pins_


_NO_SOLUTION_RE = r"No solution found|unsatisfiable"


def _lock_have(py, R, start=None):
    now_ = _installed_versions(py, R, tuple(AI_PKG_LOCK))
    return {k: v for k, v in now_.items() if not (start and start.get(k) == v)}


def _torch_constraint(ti, pins=None, fname=None):
    ver_ = (ti[0] if ti else "").split("+")[0]
    if not ver_:
        return []
    cfl_ = os.path.join(BANDIT_DIR, fname or ("constraints-atmosdub-fix.txt" if pins else "constraints-atmosdub.txt"))
    with open(cfl_, "w", encoding="utf-8") as f:
        f.write(f"torch=={ver_}\n" + "".join(f"{k}=={v}\n" for k, v in sorted((pins or {}).items())
                                            if _pep503(k) not in _NO_AUTO_PKGS))
    return ["-c", cfl_]


_FIX_PIN_PKGS = ("numpy", "scipy", "librosa")
_VER_SRC = """import sys, importlib.metadata as md
for n_ in sys.argv[1:]:
    try:
        print('ATMOSDUB_VER', n_, md.version(n_), flush=True)
    except Exception:
        pass
"""


def _installed_versions(py, R, names=_FIX_PIN_PKGS):
    try:
        code, o = R.run([py, "-c", _VER_SRC] + list(names), quiet=True, idle_timeout=120)
    except Cancelled:
        raise
    except Exception:
        return {}
    return dict(re.findall(r"ATMOSDUB_VER (\S+) (\S+)", o or ""))


def _req_name(s):
    return re.split(r"[<>=~!\[; @]", s.strip())[0].lower().replace("-", "_").replace(".", "_")


MSST_EXTRA_PKGS = ("pytorch_lightning>=2.0,<3",)
_MSST_TYPE_MODULES = {"bandit_v2": "models.bandit_v2.bandit", "bandit": "models.bandit.core.model",
                      "mel_band_roformer": "models.bs_roformer", "bs_roformer": "models.bs_roformer",
                      "mdx23c": "models.mdx23c_tfc_tdf_v3", "htdemucs": "models.demucs4ht", "scnet": "models.scnet"}
_MSST_COMMON_MODULES = ("utils.settings", "utils.model_utils", "utils.audio_utils")
_DBS_MODULES = ("dbs.models.tiger", "safetensors.torch", "soundfile", "scipy.signal")
_PIP_NAMES = {"pytorch_lightning": MSST_EXTRA_PKGS[0], "sklearn": "scikit-learn", "yaml": "pyyaml",
              "cv2": "opencv-python-headless", "PIL": "pillow", "attr": "attrs", "skimage": "scikit-image",
              "google": "protobuf"}
_NO_AUTO_PKGS = ("torch", "torchaudio", "torchvision")
_IMPORT_CHECK_SRC = r"""import importlib, os, sys, types
sys.path.insert(0, sys.argv[1])


def dbs_prep():
    # как dbs_infer.py (load_model_class): без huggingface_hub — заглушка dbs.hub; пакет dbs.models — пустой (его
    # __init__ грузит модели RoFormer, которым нужен rotary-embedding-torch новее, чем в окружении MSST); иначе
    # проверка ложно считала бы DBS-TIGER сломанной, хотя запуск её грузит
    import dbs                                                      # noqa: F401
    try:
        import dbs.hub                                              # noqa: F401
    except Exception:
        hub = types.ModuleType("dbs.hub")

        class PyTorchModelHubMixin:
            def __init_subclass__(cls, **kw):
                super().__init_subclass__()
        hub.PyTorchModelHubMixin = PyTorchModelHubMixin
        hub.HUB_KWARGS = {}
        sys.modules["dbs.hub"] = hub
    pkg = types.ModuleType("dbs.models")
    pkg.__path__ = [os.path.join(sys.argv[1], "dbs", "models")]
    sys.modules["dbs.models"] = pkg


for m_ in sys.argv[2:]:
    try:
        if m_ == "dbs.models.tiger":
            dbs_prep()
        importlib.import_module(m_)
    except ModuleNotFoundError as e_:
        print('ATMOSDUB_NOMOD', m_, e_.name or '?', flush=True)
        sys.exit(3)
    except BaseException as e_:
        print('ATMOSDUB_IMPERR', m_, type(e_).__name__, str(e_).replace(chr(10), ' ')[:300], flush=True)
        sys.exit(4)
print('ATMOSDUB_IMPORTS_OK', flush=True)
"""
_IMPORT_LOCK = threading.Lock()


class BanditImportError(RuntimeError):
    pass


def _import_key():
    try:
        t_ = int(os.path.getmtime(os.path.join(BANDIT_DIR, "packages.ok")))
    except Exception:
        t_ = 0
    return f"{msst_commit_local() or ''}|{_bstate().get('torch') or ''}|{t_}"


def _import_plan(mid):
    m = BANDIT_MODELS[mid]
    if m.get("runner") == "dbs":
        return dbs_code_dir(), list(_DBS_MODULES)
    inf_ = bandit_inference()
    if not inf_:
        return None, []
    d_ = os.path.dirname(inf_)
    mods = list(_MSST_COMMON_MODULES)
    if _MSST_TYPE_MODULES.get(m.get("type")):
        mods.append(_MSST_TYPE_MODULES[m["type"]])

    def _have(mod):
        p_ = os.path.join(d_, *mod.split("."))
        return os.path.isfile(p_ + ".py") or os.path.isfile(os.path.join(p_, "__init__.py"))
    return d_, [x for x in mods if _have(x)]


_ROW_HINT = "нажмите «Скачать» в строке «ИИ: Kim и BandIt» («Инструменты»)"


def bandit_import_check(mid, R, log, ti=None, fix=False, cached=False):
    nm = BANDIT_MODELS[mid]["title"].split(" — ")[0]
    py = bandit_python()
    d_, mods = _import_plan(mid)
    if not py or not d_ or not mods:
        return ""
    with _IMPORT_LOCK:
        key_ = _import_key()
        st_ = _bstate()
        if cached and (st_.get("imports_ok") or {}).get(mid) == key_:
            return ""
        tried, err = set(), ""
        cst0_ = None
        for _ in range(12):
            R.check()
            code, o = R.run([py, "-c", _IMPORT_CHECK_SRC, d_] + mods, cwd=d_, quiet=True, idle_timeout=600)
            if code == 0 and "ATMOSDUB_IMPORTS_OK" in (o or ""):
                err = ""
                break
            m_ = re.search(r"ATMOSDUB_NOMOD (\S+) (\S+)", o or "")
            e_ = re.search(r"ATMOSDUB_IMPERR (\S+) (\S+) (.*)", o or "")
            if not m_:
                tail_ = (e_.group(2) + ": " + e_.group(3).strip()) if e_ else \
                    ((o or "").strip().splitlines() or ["?"])[-1].strip()
                err = (f"{nm}: код модели не загружается в окружении ИИ ({tail_[-200:]}) — модель пропускается. "
                       f"Попробуйте: {_ROW_HINT}; не поможет — пришлите журнал")
                break
            mod_ = m_.group(2)
            top_ = mod_.split(".")[0]
            if os.path.exists(os.path.join(d_, top_)) or os.path.isfile(os.path.join(d_, top_ + ".py")):
                err = f"{nm}: в скачанном коде модели нет части «{mod_}» — модель пропускается; {_ROW_HINT}"
                break
            pkg_ = _PIP_NAMES.get(mod_) or _PIP_NAMES.get(top_) or top_
            show_ = re.split(r"[<>=~!;, ]", pkg_)[0]
            if top_ in _NO_AUTO_PKGS or not fix or pkg_ in tried or not os.path.isfile(BANDIT_UV):
                err = (f"{nm}: в окружении ИИ нет пакета Python «{show_}» — модель пропускается. " +
                       ("Сам он не ставится (его сборка должна совпадать с PyTorch): " if top_ in _NO_AUTO_PKGS else
                        "Установить его не вышло — " if pkg_ in tried else "Чтобы его доставить, ") +
                       _ROW_HINT + " (нужен интернет)")
                break
            tried.add(pkg_)
            if cst0_ is None:
                if not ti:
                    ti = bandit_torch_info(R)
                if not ti and _bstate().get("torch"):
                    ti = (_bstate()["torch"], False, "")
                cst0_ = _torch_constraint(ti, _installed_versions(py, R), "constraints-atmosdub-fix-torch.txt") \
                    if ti else []
            cst_ = _torch_constraint(ti, _lock_pins((pkg_,), _lock_have(py, R))) if ti else []
            if not cst_:
                err = (f"{nm}: в окружении ИИ нет пакета Python «{show_}», а PyTorch не отвечает — модель "
                       f"пропускается; {_ROW_HINT}")
                break
            log(f"  {nm}: не хватает пакета {show_} — ставлю")
            c2, o2 = R.run([BANDIT_UV, "pip", "install", "--python", py, pkg_] + cst_, quiet=True)
            if c2 != 0 and re.search(_NO_SOLUTION_RE, o2 or ""):
                log(f"  {nm}: {show_}: проверенная версия не встала — ставлю новейшую")
                c2, o2 = R.run([BANDIT_UV, "pip", "install", "--python", py, pkg_] + cst0_, quiet=True)
            if c2 != 0:
                log(f"  {nm}: {show_} целиком не встал — ставлю без зависимостей")
                c2, o2 = R.run([BANDIT_UV, "pip", "install", "--python", py, "--no-deps", pkg_] + cst_, quiet=True)
                if c2 != 0 and re.search(_NO_SOLUTION_RE, o2 or ""):
                    c2, o2 = R.run([BANDIT_UV, "pip", "install", "--python", py, "--no-deps", pkg_] + cst0_,
                                   quiet=True)
            if c2 != 0:
                tail_ = [ln_.strip() for ln_ in (o2 or "").splitlines() if ln_.strip()][-1:]
                err = (f"{nm}: в окружении ИИ нет пакета Python «{show_}» — модель пропускается. Установить его не "
                       f"вышло" + (f" ({tail_[0][-160:]})" if tail_ else "") +
                       f". Проверьте интернет и {_ROW_HINT} ещё раз")
                break
        else:
            err = f"{nm}: код модели так и не загрузился после установки пакетов — модель пропускается; пришлите журнал"
        st_ = _bstate()
        ok_ = dict(st_.get("imports_ok") or {})
        bad_ = dict(st_.get("imports_bad") or {})
        if err:
            ok_.pop(mid, None)
            bad_[mid] = err
        else:
            ok_[mid] = key_
            bad_.pop(mid, None)
            if tried:
                log(f"  {nm}: пакеты доставлены, код модели загружается")
        _bstate_set(imports_ok=ok_, imports_bad=bad_)
    if err:
        log("  ! " + err)
    return err


def bandit_imports_precheck(R, log, mids=None):
    bad = {}
    for mid in (mids or list(BANDIT_MODELS)):
        if mid not in BANDIT_MODELS or not _bandit_files_ready(mid):
            continue
        err_ = bandit_import_check(mid, R, lambda t: None, fix=False, cached=True)
        if err_:
            bad[mid] = err_
            log("  ! " + err_)
    return bad


def _uv_cache_free(R):
    try:
        if os.path.isfile(BANDIT_UV):
            R.run([BANDIT_UV, "cache", "clean"], quiet=True)
    except Cancelled:
        raise
    except Exception:
        pass


def bandit_install(mid, progress, log, R, retry_gpu=False, update=False, fix_imports=False, zluda_only=False):
    if not _BANDIT_LOCK.acquire(blocking=False):
        raise RuntimeError("Установка ИИ уже идёт — дождитесь её окончания.")
    try:
        return _bandit_install(mid, progress, log, R, retry_gpu, update, fix_imports, zluda_only)
    finally:
        try:
            if os.path.isfile(BANDIT_UV):
                code_, o_ = R.run([BANDIT_UV, "cache", "clean"], quiet=True)
                if code_ == 0:
                    log("  кэш загрузок uv очищен")
        except Exception:
            pass
        _BANDIT_LOCK.release()


def _bandit_install(mid, progress, log, R, retry_gpu=False, update=False, fix_imports=False, zluda_only=False):
    if not fix_imports and bandit_imports_bad(mid):
        raise BanditImportError(bandit_imports_bad(mid))
    _bandit_env()
    os.makedirs(BANDIT_DIR, exist_ok=True)
    _TI_CACHE.clear()
    if retry_gpu:
        _zl_off_reset()
    _uv_restore_old(BANDIT_UV)
    if not os.path.isfile(BANDIT_UV):
        progress(0.02, "скачиваю установщик uv")
        uv_fetch(BANDIT_UV, log, lambda f: progress(0.02 + 0.03 * f, "скачиваю uv"))
    else:
        uv_pinned(BANDIT_UV, log, lambda f: progress(0.02 + 0.03 * f, "заменяю uv"))
    R.check()
    moved_ = msst_pin_moved()
    if moved_ or not bandit_inference():
        progress(0.06, "скачиваю Music-Source-Separation-Training")
        arc = os.path.join(BANDIT_DIR, "msst.zip")
        http_download(MSST_URL, arc, lambda f: progress(0.06 + 0.04 * f, "скачиваю код MSST"), log,
                      "Music-Source-Separation-Training (ZFTurbo)")
        if moved_:
            log("  код MSST — другой версии, чем закреплена в программе: ставится закреплённая")
            shutil.rmtree(BANDIT_MSST, ignore_errors=True)
            try: os.remove(os.path.join(BANDIT_DIR, "packages.ok"))
            except Exception: pass
        _unzip(arc, BANDIT_MSST)
        if not _msst_settle(MSST_COMMIT):
            log("  ! папка кода MSST занята — переименуется при следующем «Скачать»")
        if not bandit_inference():
            raise RuntimeError("в архиве MSST нет inference.py")
    else:
        _msst_settle()
    R.check()
    if bandit_python() and not bandit_venv_fix(R, log):
        log("  окружение ИИ создаётся заново (PyTorch скачается ещё раз)")
        shutil.rmtree(BANDIT_VENV, ignore_errors=True)
        for f_ in ("packages.ok", "torch_cpu.ok"):
            try:
                os.remove(os.path.join(BANDIT_DIR, f_))
            except Exception:
                pass
    fresh_ = not bandit_python()
    if fresh_:
        progress(0.11, "ставлю Python 3.12 для ИИ")
        code, o = R.run([BANDIT_UV, "venv", "--python", "3.12", BANDIT_VENV])
        if code != 0 or not bandit_python():
            raise RuntimeError("uv не создал окружение Python 3.12:\n" + o[-800:])
    py = bandit_python()
    R.check()
    if IS_WIN and zluda_torch_patched() and zluda_dir():
        zluda_torch_patch(log)
        if os.environ.get("ATMOSDUB_ZLUDA") and not zluda_in_use():
            log("  В PyTorch окружения ИИ уже стоят библиотеки ZLUDA (от прошлой попытки) — он проверяется через неё")
            zluda_report(log)
    ti = bandit_torch_info(R)
    if not ti and _TI_ERR.get("t"):
        log("  ! PyTorch в окружении ИИ не загружается: " + _TI_ERR["t"])
    zl_skip_ = None
    if IS_WIN and os.environ.get("ATMOSDUB_ZLUDA") and not (ti and ti[1]) and not zluda_in_use() and \
            not _TI_ERR.get("hang"):
        zl_skip_ = (_vers_load().get("zluda_tag") or os.environ["ATMOSDUB_ZLUDA"],
                    ti[2] if ti else _TI_ERR.get("t"))
    want_cuda = has_nvidia() or has_amd()
    cpu_mark = os.path.join(BANDIT_DIR, "torch_cpu.ok")
    rev_ = gpu_plans_rev() if want_cuda else 0
    zl_only_ = False
    if zluda_only and ti and ti[1]:
        log(f"  ✓ ИИ считает через ZLUDA: {ti[2]} (PyTorch под неё уже стоял)" if os.environ.get("ATMOSDUB_ZLUDA") else
            f"  PyTorch уже считает на видеокарте ({ti[2]}) — ИИ на ZLUDA не переводится")
    if zluda_only and not (ti and ti[1]) and zluda_applicable() and hip_sdk_find():
        zl_only_ = retry_gpu = True
        _cpu_mark_write(cpu_mark, max(rev_, _cpu_mark_rev(cpu_mark)))
    if ti and want_cuda and not ti[1] and not retry_gpu and fix_imports and _cpu_mark_rev(cpu_mark) < rev_:
        zl_only_ = has_amd() and not has_nvidia() and _cpu_mark_rev(cpu_mark) >= \
            GPU_PLANS_REV[_amd_plans_key()]
        log("  PyTorch сейчас считает на процессоре, а для этой видеокарты в программе появились новые сборки — "
            + ("один раз пробуется PyTorch через ZLUDA (≈3 ГБ); не заработает" if zl_only_ else
               "они пробуются один раз, по очереди (несколько сборок по 2–4 ГБ); не заработают")
            + " — останется процессор. Загрузки не копятся: каждая не подошедшая сборка сразу убирается из кэша")
        _cpu_mark_write(cpu_mark, rev_)
        retry_gpu = True
    if ti and want_cuda and not ti[1] and not retry_gpu and not os.path.isfile(cpu_mark):
        _cpu_mark_write(cpu_mark, 1)
    if not ti or (want_cuda and not ti[1] and retry_gpu):
        done = False
        st0_ = _bstate()
        rec_ = (st0_.get("torch") or "").split("+")[0] if st0_.get("stamp") else ""
        plans = [(ix, ["torch"], f"https://download.pytorch.org/whl/{ix}") for ix in TORCH_INDEXES if has_nvidia()]
        plans += rocm_plans() if has_amd() and not (zl_only_ or zluda_only) else []
        plans += zluda_plans(log)
        zl_tried_ = set()
        rocm_names_ = {p_[0] for p_ in rocm_plans()} if has_amd() else set()
        rocm_tried_, rocm_same_ = set(), {}
        touched_ = False
        plans.append(("cpu", ["torch"], "https://download.pytorch.org/whl/cpu"))
        passes_ = [(rec_, plans), ("", plans)] if rec_ else [("", plans)]
        if rec_ and retry_gpu and want_cuda and len(plans) > 1:
            passes_ = [(rec_, plans[:-1]), ("", plans[:-1]), (rec_, plans[-1:]), ("", plans[-1:])]
        for pin_, plans_ in passes_:
            if done:
                break
            if rec_ and not pin_ and plans_[-1][0] != "cpu":
                if any(p_[0] != ZLUDA_PLAN_NAME for p_ in plans_):
                    log(f"  ! PyTorch {rec_} на видеокарте не заработал — пробуются новейшие сборки для неё")
            elif rec_ and not pin_:
                ti = bandit_torch_info(R)
                if ti:
                    log(f"  PyTorch {ti[0]} остаётся" + (f", видеокарта: {ti[2]}" if ti[1] else ", CPU"))
                    done = True
                    break
                log(f"  ! PyTorch {rec_} не установился — ставится новейший")
            elif retry_gpu and not touched_ and ti and not ti[1] and [p_[0] for p_ in plans_] == ["cpu"]:
                ti_ = bandit_torch_info(R)
                if ti_:
                    ti = ti_
                    log("  ! ни одна сборка PyTorch для видеокарты не заработала — модели ИИ работают на процессоре, "
                        f"PyTorch {ti[0]} остаётся")
                    done = True
                    break
            for ix, pk0, url in plans_:
                pk = _torch_pin(pk0, pin_)
                R.check()
                zl_ = ix == ZLUDA_PLAN_NAME
                if zl_:
                    if pin_ and plans_[-1][0] != "cpu":
                        continue
                    if ix in zl_tried_ or not zluda_prepare(R, log, progress):
                        continue
                    zl_tried_.add(ix)
                elif IS_WIN:
                    zluda_env(on=False)
                rocm_ = ix in rocm_names_
                if rocm_:
                    if (tuple(pk), url) in rocm_tried_:
                        log(f"  {ix}: эта сборка в этой установке уже пробовалась — не повторяю")
                        continue
                    if pk0 == ["torch[device-all]"] and url in rocm_same_:
                        log(f"  {ix}: device-all с того же адреса пропускаю: библиотеки для {rocm_same_[url]} те же")
                        continue
                    rocm_tried_.add((tuple(pk), url))
                reused_ = zl_ and zluda_torch_ready()
                if reused_:
                    log(f"  PyTorch {ZLUDA_TORCH}+cu118 для ZLUDA уже стоит — заново не скачивается")
                    code, o = 0, ""
                else:
                    progress(0.15, f"ставлю PyTorch ({ix}) — это самое долгое, 2–4 ГБ")
                    code, o = R.run([BANDIT_UV, "pip", "install", "--python", py, "--reinstall-package", "torch"] + pk +
                                    (["--index-url", url] if url else []))
                if code == 0:
                    touched_ = True
                    ti = zluda_try(R, log, py, lambda: bandit_torch_info(R), zl_skip_ if reused_ else None) if zl_ \
                        else bandit_torch_info(R)
                    if zl_ and not ti and not zluda_torch_patched():
                        ti = bandit_torch_info(R)
                    miss_ = None if (ti or zl_) else _torch_sys_lib_missing(R, py)
                    if miss_:
                        raise RuntimeError(f"PyTorch установился, но не загружается: в системе нет {miss_[0]}.\n"
                                           + (f"Поставьте её: sudo apt install {miss_[1]}" if miss_[1] else
                                              "Поставьте эту библиотеку пакетом системы")
                                           + " — и нажмите «Скачать» ещё раз (PyTorch заново не скачивается).")
                    if ti and (ti[1] or ix == "cpu"):
                        _bstate_set(plan=[ix, pk0, url])
                        if zl_:
                            h_ = hip_sdk_find() or {}
                            _bstate_set(zluda={"dir": zluda_dir(), "hip": h_.get("ver"), "stft": _ZL_SAID.get("stft"),
                                               "ver": _vers_load().get("zluda")})
                        elif IS_WIN:
                            zluda_torch_unpatch(log)
                        if want_cuda and not ti[1]:
                            _cpu_mark_write(cpu_mark, rev_)
                            log("  ! ни одна сборка PyTorch для видеокарты не заработала — модели ИИ будут работать на процессоре"
                                + (" (обновите драйвер видеокарты и нажмите «Проверить» — сборки для карты попробуются "
                                   "заново)"))
                        log(f"  PyTorch {ti[0]}, " + (f"видеокарта: {ti[2]}" if ti[1] else "без видеокарты (CPU)"))
                        try:
                            c_ta, _ = R.run([BANDIT_UV, "pip", "install", "--python", py] +
                                            ([f"torch=={ti[0]}", "torchaudio", "--index-url", url] if url else
                                             [_ROCM721 + "torchaudio-2.9.1%2Brocm7.2.1-cp312-cp312-win_amd64.whl"]))
                            if c_ta != 0:
                                log(f"  ! torchaudio под PyTorch {ti[0]} не установился (код {c_ta})")
                            if IS_WIN and url and zluda_applicable() and \
                                    _installed_versions(py, R, ("torchvision",)):
                                c_tv, _ = R.run([BANDIT_UV, "pip", "install", "--python", py, "--reinstall-package",
                                                 "torchvision", f"torch=={ti[0]}", "torchvision", "--index-url", url])
                                if c_tv != 0:
                                    log(f"  ! torchvision под PyTorch {ti[0]} не установился (код {c_tv})")
                        except Cancelled:
                            raise
                        except Exception:
                            pass
                        if zl_:
                            zluda_torch_patch(log)
                        _zl_off_reset()
                        done = True
                        break
                if code == 0:
                    m_ = re.fullmatch(r"torch\[((?:device-gfx\w+,?)+)\]", pk0[0]) if rocm_ and len(pk0) == 1 else None
                    if m_ and ti and not ti[1]:
                        rocm_same_[url] = m_.group(1).replace("device-", "").replace(",", ", ")
                    if zl_:
                        log("  PyTorch через ZLUDA на видеокарте не заработал — следующая попытка")
                    else:
                        log(f"  PyTorch из {ix} установился, но " + ("на видеокарте не считает" if ti else
                                                                      "не загружается" + (f" ({_TI_ERR['t']})" if
                                                                                          _TI_ERR.get("t") else ""))
                            + " — следующая попытка")
                    _uv_cache_free(R)
                    continue
                tail_ = [ln_ for ln_ in (o or "").splitlines() if ln_.strip()][-4:]
                log(f"  PyTorch из {ix} не установился (код {code}): " + " | ".join(t_.strip()[-200:] for t_ in tail_))
                if re.search(r"(?i)os error 5|WinError 5|Отказано в доступе|Access is denied|used by another process|"
                             r"занят другим процессом", o or ""):
                    raise RuntimeError("Файлы PyTorch заняты другим процессом (скорее всего, завис прошлый расчёт ИИ "
                                       "после сбоя видеокарты). Перезагрузите компьютер и нажмите «Скачать» ещё раз.")
                if re.search(r"(?i)No space left|os error 112|недостаточно места", o or ""):
                    _uv_cache_free(R)
                    raise RuntimeError("Не хватает места на диске для PyTorch (нужно 5–10 ГБ на диске с программой и на "
                                       "системном диске для временных файлов).")
                _uv_cache_free(R)
        if not done:
            raise RuntimeError("PyTorch не установился — подробности в журнале выше")
    else:
        log(f"  PyTorch уже есть: {ti[0]}" + (f", видеокарта: {ti[2]}" if ti[1] else ", CPU"))
    R.check()
    mark = os.path.join(BANDIT_DIR, "packages.ok")
    if not os.path.isfile(mark):
        progress(0.55, "ставлю пакеты MSST")
        req = os.path.join(os.path.dirname(bandit_inference()), "requirements.txt")
        lines = []
        if os.path.isfile(req):
            for ln in open(req, encoding="utf-8", errors="replace"):
                s = ln.split("#")[0].strip()
                if s and not re.match(r"(torch|torchaudio|torchvision)\b", s, re.I):
                    lines.append(s)
        have_ = {_req_name(s) for s in lines}
        lines += [s for s in MSST_EXTRA_PKGS if _req_name(s) not in have_]
        flt = os.path.join(BANDIT_DIR, "requirements-atmosdub.txt")
        with open(flt, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        start_ = _installed_versions(py, R, tuple(AI_PKG_LOCK)) if fresh_ else None
        cst_ = _torch_constraint(ti, _lock_pins(lines, _lock_have(py, R, start_)), "constraints-atmosdub.txt")
        cst0_ = _torch_constraint(ti, None, "constraints-atmosdub-torch.txt")
        code, o = R.run([BANDIT_UV, "pip", "install", "--python", py, "-r", flt] + cst_)
        if code != 0 and cst0_ != cst_ and re.search(_NO_SOLUTION_RE, o or ""):
            log("  проверенные версии пакетов не сошлись с требованиями MSST — ставлю новейшие")
            code, o = R.run([BANDIT_UV, "pip", "install", "--python", py, "-r", flt] + cst0_)
        if code != 0:
            log("  одновременно не установились — установка по одному, необязательные пропускаются")
            bad = []
            for i, s in enumerate(lines):
                R.check()
                progress(0.55 + 0.25 * i / max(1, len(lines)), f"пакет {s}")
                if cst0_:
                    cst_ = _torch_constraint(ti, _lock_pins(lines, _lock_have(py, R, start_)),
                                             "constraints-atmosdub.txt")
                c2, o2 = R.run([BANDIT_UV, "pip", "install", "--python", py, s] + cst_, quiet=True)
                name = re.split(r"[<>=~!\[; ]", s)[0]
                if c2 != 0 and cst0_ != cst_ and re.search(_NO_SOLUTION_RE, o2 or ""):
                    log(f"  {name}: проверенная версия не встала — ставлю новейшую")
                    c2, o2 = R.run([BANDIT_UV, "pip", "install", "--python", py, s] + cst0_, quiet=True)
                if c2 != 0:
                    c3, o3 = R.run([BANDIT_UV, "pip", "install", "--python", py, name] + cst0_, quiet=True)
                    if c3 != 0:
                        bad.append(s)
            if bad:
                log("  не установились (для разделения обычно не нужны; нужное моделям проверится в конце): " +
                    ", ".join(bad))
        open(mark, "w").write("ok")
    R.check()
    plan = _bstate().get("plan") or []
    tv_mark = os.path.join(BANDIT_DIR, "torchvision.ok")
    if (not IS_WIN) and len(plan) == 3 and plan[2] and "rocm" in str(plan[2]) and not os.path.isfile(tv_mark):
        ti_ = bandit_torch_info(R)
        if ti_:
            progress(0.8, "torchvision под PyTorch")
            c_, o_ = R.run([BANDIT_UV, "pip", "install", "--python", py, "--reinstall-package", "torchvision",
                            f"torch=={ti_[0]}", "torchvision", "--index-url", plan[2], "--extra-index-url",
                            "https://pypi.org/simple", "--index-strategy", "unsafe-best-match"])
            if c_ == 0:
                open(tv_mark, "w").write("ok")
            else:
                log("  ! torchvision под PyTorch не встал — BandIt на этом компьютере может не запуститься")
    R.check()
    cfg, ck = bandit_model_files(mid)
    m = BANDIT_MODELS[mid]
    if m.get("custom") and not (os.path.isfile(cfg) and os.path.isfile(ck)):
        raise RuntimeError(f"нет файлов своей модели «{m['title']}» — добавьте её заново в окне «Модели ИИ»")
    if not os.path.isfile(cfg) and m.get("local_cfg"):
        inf_ = bandit_inference()
        loc = os.path.join(os.path.dirname(inf_), *m["local_cfg"]) if inf_ else ""
        if loc and os.path.isfile(loc):
            os.makedirs(os.path.dirname(cfg), exist_ok=True)
            shutil.copyfile(loc, cfg)
    if not os.path.isfile(cfg):
        _dl_any(m["cfg"][1], cfg, lambda f: None, log, f"настройки {m['title']}")
    old_ = os.path.join(BANDIT_DIR, "models", "uvr", m["ckpt"][0])
    if not os.path.isfile(ck) and os.path.isfile(old_):
        os.makedirs(os.path.dirname(ck), exist_ok=True)
        shutil.move(old_, ck)
    if os.path.isfile(ck):
        progress(0.8, "проверяю файл модели")
        bandit_model_verify(mid, log)
    if not os.path.isfile(ck):
        _dl_any(m["ckpt"][1], ck, lambda f: progress(0.8 + 0.15 * f, "скачиваю модель"), log, f"модель {m['title']}",
                sha256=m.get("sha256"))
    if m.get("runner") == "dbs":
        if not dbs_code_dir():
            arc = os.path.join(BANDIT_DIR, "dbs.zip")
            http_download(DBS_URL, arc, lambda f: progress(0.95 + 0.04 * f, "скачиваю код DBS"), log,
                          "код DBS-TIGER (GitHub)")
            _unzip(arc, BANDIT_DBS)
            if not dbs_code_dir():
                raise RuntimeError("в архиве DBS нет dbs/models/tiger.py")
    try:
        R.run([BANDIT_UV, "cache", "clean"], quiet=True)
    except Cancelled:
        raise
    except Exception:
        pass
    shutil.rmtree(os.path.join(BANDIT_DIR, "uv", "cache"), ignore_errors=True)
    progress(1.0, "BandIt готов")
    ti = bandit_torch_info(R)
    if ti:
        kw = {"torch": ti[0], "gpu": ti[2] if ti[1] else ""}
        if not _bstate().get("stamp"):
            kw["stamp"] = time.strftime("%Y.%m.%d")
        _bstate_set(**kw)
    progress(1.0, "проверяю, что модель загружается")
    err_ = bandit_import_check(mid, R, log, ti=ti, fix=fix_imports)
    if err_:
        raise BanditImportError(err_)
    return ti


def bandit_state_text():
    ms = [BANDIT_MODELS[m]["title"].split(" — ")[0] for m in BANDIT_MODELS if bandit_ready(m)]
    if not ms:
        return None
    try:
        st_ = json.load(open(os.path.join(BANDIT_DIR, "state.json"), encoding="utf-8"))
    except Exception:
        st_ = {}
    sh_ = ", ".join(ms[:2]) + (f" и ещё {len(ms) - 2}" if len(ms) > 2 else "")
    return (sh_ + (f"; PyTorch {st_['torch'].split('+')[0]}" if st_.get("torch") else "") +
            (f", {st_['gpu']}" if st_.get("gpu") else (", на процессоре" if st_ else "")))


def bandit_state_tip():
    ms = [BANDIT_MODELS[m]["title"] for m in BANDIT_MODELS if bandit_ready(m)]
    return (f"Папка: {BANDIT_DIR}\nМодели:\n  " + "\n  ".join(ms)) if ms else ""


def bandit_install_all(progress, log):
    R = Runner(log)
    ti = None
    up = bandit_updates() if bandit_local() else {}
    _bstate_set(updates=up)
    if up:
        log("  BandIt: " + ", ".join(up))
    ml_ = [m for m in BANDIT_MODELS if not AI_BETA or m in AI_BETA_MODELS]
    bad_ = []
    for i, m in enumerate(ml_):
        try:
            ti = bandit_install(m, lambda f, t="", i=i: progress((i + f) / len(ml_)), log, R, fix_imports=True)
        except BanditImportError as ex:
            bad_.append(str(ex))
    for m in BANDIT_MODELS:
        if m not in ml_ and _bandit_files_ready(m) and not BANDIT_MODELS[m].get("custom"):
            err_ = bandit_import_check(m, R, log, ti=ti, fix=True, cached=True)
            if err_:
                bad_.append(err_)
    if up:
        _bstate_set(stamp=time.strftime("%Y.%m.%d"), updates={})
    if bad_:
        raise BanditImportError("\n".join(bad_))
    return ti


_BANDIT_SAID = {}
BANDIT_SMALL_VRAM = 3.5


def _tdr_file():
    return os.path.join(BANDIT_DIR, "gpu_tdr.json")


def _tdr_known():
    try:
        j = json.load(open(_tdr_file(), encoding="utf-8"))
        n = _BANDIT_SAID.get("gpu_name")
        return j.get("gpu") if (j.get("gpu") and (not n or n == j.get("gpu"))) else None
    except Exception:
        return None


def _tdr_remember():
    try:
        json.dump({"gpu": _BANDIT_SAID.get("gpu_name") or "?", "when": time.strftime("%Y-%m-%d %H:%M")},
                  open(_tdr_file(), "w", encoding="utf-8"), ensure_ascii=False)
    except Exception:
        pass


def _zl_off_file():
    return os.path.join(BANDIT_DIR, "zluda_off.json")


def _zl_off_known():
    try:
        j = json.load(open(_zl_off_file(), encoding="utf-8"))
    except Exception:
        return None
    tg_ = _vers_load().get("zluda_tag")
    if j.get("zluda") and tg_ and j["zluda"] != tg_:
        return None
    return j.get("why") or "ошибка"


def _zl_off_remember(why):
    try:
        with open(_zl_off_file(), "w", encoding="utf-8") as f:
            json.dump({"gpu": _BANDIT_SAID.get("gpu_name") or "?", "zluda": _vers_load().get("zluda_tag"),
                       "why": why, "when": time.strftime("%Y-%m-%d %H:%M")}, f, ensure_ascii=False)
    except Exception:
        pass


def _zl_off_reset():
    try:
        os.remove(_zl_off_file())
    except OSError:
        pass


class _MsstServer:
    MIN_VRAM_GB = 6.0

    def __init__(self, key, cmd, cwd, R, log):
        self.key, self.R, self.ok, self.vram = key, R, False, 0.0
        self.q = queue.Queue()
        self.p = R.spawn(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=cwd)

        def rd():
            for b in iter(self.p.stdout.readline, b""):
                self.q.put(b.decode("utf-8", "replace").rstrip("\r\n"))
            self.q.put(None)
        threading.Thread(target=rd, daemon=True).start()
        self.head = []
        t0 = time.time()
        while time.time() - t0 < 600:
            R.check()
            try:
                ln = self.q.get(timeout=1)
            except queue.Empty:
                continue
            if ln is None:
                break
            if ln.startswith("READY"):
                try:
                    self.vram = float(ln.split()[1])
                except Exception:
                    pass
                self.ok = True
                break
            self.head.append(ln)
        if not self.ok:
            log("  (модель не загрузилась одним процессом — запуск на каждый кусок)")
            self.close()

    def job(self, in_dir, out_dir, on_line):
        self.p.stdin.write(f"JOB {in_dir}\t{out_dir}\n".encode("utf-8"))
        self.p.stdin.flush()
        out = []
        while True:
            self.R.check()
            try:
                ln = self.q.get(timeout=1)
            except queue.Empty:
                if self.p.poll() is not None:
                    return False, "\n".join(out)
                continue
            if ln is None:
                return False, "\n".join(out)
            if ln == "DONE":
                return True, "\n".join(out)
            if ln.startswith("ERR "):
                out.append(ln)
                return False, "\n".join(out)
            out.append(ln)
            on_line(ln)

    def close(self):
        try:
            self.p.stdin.write(b"QUIT\n"); self.p.stdin.flush()
            self.p.wait(10)
        except Exception:
            pass
        try:
            if self.p.poll() is None:
                self.p.kill()
        except Exception:
            pass
        self.R.release(self.p)
        self.ok = False


_MSST_SRV = {"s": None}


def bandit_server_close():
    s_ = _MSST_SRV.get("s")
    _MSST_SRV["s"] = None
    if s_:
        s_.close()
    for e_ in _MSST_SRV.pop("extra", []) or []:
        e_.close()
    if not _KIM_STAT.get("in"):
        _kim_stat_flush()


def _kim_par_n():
    v_ = os.environ.get("ATMOSDUB_KIM_PAR", "").strip()
    if not v_:
        return 1
    if v_ == "auto":
        c_ = os.cpu_count() or 4
        return 1 if c_ < 8 else max(2, min(4, c_ // 8))
    try:
        return max(1, min(8, int(v_)))
    except ValueError:
        return 1


def _par_job(srv, in_dir, out_dir, on_line, R, log):
    n_ = _kim_par_n()
    files = sorted(f for f in os.listdir(in_dir) if f.lower().endswith(".wav"))
    if n_ <= 1 or len(files) < 2 or not getattr(srv, "cmd", None):
        return srv.job(in_dir, out_dir, on_line)
    ex_ = [e_ for e_ in (_MSST_SRV.get("extra") or []) if e_.ok and e_.key == srv.key and e_.p.poll() is None]
    while len(ex_) < min(n_, len(files)) - 1:
        e_ = _MsstServer(srv.key, srv.cmd, srv.cwd, R, log)
        if not e_.ok:
            break
        ex_.append(e_)
    _MSST_SRV["extra"] = ex_
    srvs = [srv] + ex_[:len(files) - 1]
    if len(srvs) < 2:
        return srv.job(in_dir, out_dir, on_line)
    if _BANDIT_SAID.get("par") != len(srvs):
        _BANDIT_SAID["par"] = len(srvs)
        log(f"  Kim: {len(srvs)} копии модели на одной видеокарте — дорожки куска считаются параллельно")
    subs = []
    for k_, s_ in enumerate(srvs):
        d_ = in_dir.rstrip("/\\") + f"_par{k_}"
        shutil.rmtree(d_, ignore_errors=True)
        os.makedirs(d_)
        for f_ in files[k_::len(srvs)]:
            try:
                os.link(os.path.join(in_dir, f_), os.path.join(d_, f_))
            except Exception:
                shutil.copy2(os.path.join(in_dir, f_), os.path.join(d_, f_))
        subs.append(d_)
    lk_ = threading.Lock()

    def ol_(ln):
        with lk_:
            on_line(ln)
    res = [None] * len(srvs)

    def run_(k_):
        try:
            res[k_] = srvs[k_].job(subs[k_], out_dir, ol_)
        except Exception as ex:
            res[k_] = (False, str(ex))
    ths = [threading.Thread(target=run_, args=(k_,), daemon=True) for k_ in range(len(srvs))]
    for t_ in ths:
        t_.start()
    for t_ in ths:
        t_.join()
    for d_ in subs:
        shutil.rmtree(d_, ignore_errors=True)
    ok_ = all(r_ and r_[0] for r_ in res)
    return ok_, "\n".join((r_ or (False, ""))[1] for r_ in res)


def _bandit_server(mid, cmd, cfg_path, R, log):
    try:
        cfg_txt_ = open(cfg_path, encoding="utf-8").read()
    except Exception:
        cfg_txt_ = ""
    key = (mid, cfg_path, id(R), cfg_txt_)
    s_ = _MSST_SRV.get("s")
    if s_ and s_.ok and s_.key == key and s_.p.poll() is None:
        return s_
    bandit_server_close()
    sp = os.path.join(BANDIT_DIR, "kim_server.py")
    try:
        if not os.path.exists(sp) or open(sp, encoding="utf-8").read() != KIM_SERVER:
            with open(sp, "w", encoding="utf-8") as f:
                f.write(KIM_SERVER)
    except Exception:
        return None
    if mid == "kim" and kim_trt_ready():
        os.environ["ATMOSDUB_TRT_LIB"] = kim_trt_lib()
        os.environ["ATMOSDUB_KIM_TRT"] = KIM_TRT_ENGINE
    else:
        os.environ.pop("ATMOSDUB_KIM_TRT", None)
    s_ = _MsstServer(key, [cmd[0], "-u", sp] + cmd[1:], os.path.dirname(cmd[1]), R, log)
    if not s_.ok:
        return None
    s_.cmd, s_.cwd = [cmd[0], "-u", sp] + cmd[1:], os.path.dirname(cmd[1])
    if s_.vram and s_.vram < _MsstServer.MIN_VRAM_GB:
        log(f"  Видеопамяти {s_.vram:.0f} ГБ — модель не держится постоянно (запуск на каждый кусок)")
        s_.close()
        _MSST_SRV["no"] = True
        return None
    _MSST_SRV["s"] = s_
    log(f"  {BANDIT_MODELS[mid]['title'].split(' — ')[0]}: загружена один раз на всю разметку"
        + (f" (видеопамять {s_.vram:.0f} ГБ)" if s_.vram else ""))
    return s_


_VK_LOST = r"(?i)device[^\n]{0,30}lost|DEVICE_REMOVED|DEVICE_HUNG|DEVICE_RESET"


def _vk_file():
    return os.path.join(BANDIT_DIR, "gpu_vk.json")


def _vk_state():
    try:
        j = json.load(open(_vk_file(), encoding="utf-8"))
        return j if isinstance(j, dict) else {}
    except Exception:
        return {}


def _vk_remember(gpu, mid, res):
    st_ = _vk_state()
    if st_.get("gpu") != gpu:
        st_ = {"gpu": gpu}
    st_[mid] = res
    st_["when"] = time.strftime("%Y-%m-%d %H:%M")
    try:
        with open(_vk_file(), "w", encoding="utf-8") as f:
            json.dump(st_, f, ensure_ascii=False)
    except Exception:
        pass


def _vk_adapter(py, R, log):
    _msst_settle()
    try:
        for fn, txt in (("kim_vk.py", KIM_VK_SRC), ("kim_vk_infer.py", KIM_VK_INFER_SRC),
                        ("mdx_vk.py", MDX_VK_SRC), ("mdx_vk_infer.py", MDX_VK_INFER_SRC)):
            fp = os.path.join(BANDIT_DIR, fn)
            if not os.path.isfile(fp) or open(fp, encoding="utf-8").read() != txt:
                with open(fp, "w", encoding="utf-8") as f:
                    f.write(txt)
        probe = [py, os.path.join(BANDIT_DIR, "kim_vk.py"), "probe"]
        code, o = R.run(probe, quiet=True, cwd=BANDIT_DIR, idle_timeout=120)
        if code != 0 and "No module named 'wgpu'" in (o or "") and os.path.isfile(BANDIT_UV):
            log("  ставлю wgpu (Vulkan для Kim, ≈20 МБ)…")
            R.run([BANDIT_UV, "pip", "install", "--python", py, "wgpu"], quiet=True)
            code, o = R.run(probe, quiet=True, cwd=BANDIT_DIR, idle_timeout=120)
        m_ = re.search(r"VK (\S+) (.*)", o or "")
        if code == 0 and m_ and m_.group(1) in ("IntegratedGPU", "DiscreteGPU"):
            return m_.group(2).strip()
        log("  (Vulkan для Kim недоступен: " + (
            f"нашёлся только программный адаптер {m_.group(2).strip()}" if code == 0 and m_ else
            ((o or "").strip().splitlines() or ["?"])[-1][-160:]) + ")")
    except Cancelled:
        raise
    except Exception as ex:
        log(f"  (Vulkan для Kim недоступен: {ex})")
    return ""


def _vk_checked(py, R, log, mid, ad):
    nm = "MDX23C" if mid == "mdx" else "Kim"
    st_ = _vk_state()
    if st_.get("gpu") == ad and mid in st_:
        if st_[mid] != "ok" and _BANDIT_SAID.get("vk_said_" + mid) != 1:
            _BANDIT_SAID["vk_said_" + mid] = 1
            log(f"  {nm} через свой расчёт на видеокарте {ad} не годится ({st_[mid]}) — процессор. "
                f"Проверить снова — удалите {_vk_file()}")
        return st_[mid] == "ok"
    if not IS_WIN:
        if mid == "mdx":
            return True
        try:
            tj_ = json.load(open(os.path.join(BANDIT_DIR, "kim_vk_tune.json"), encoding="utf-8"))
        except Exception:
            tj_ = {}
        if tj_.get("mode") and tj_.get("gpu") in (None, ad):
            return True
    if mid == "kim":
        if not _bandit_files_ready("kim"):
            return False
        cmd_ = [py, os.path.join(BANDIT_DIR, "kim_vk.py"), "test", BANDIT_DIR, os.devnull, "auto"]
    else:
        cmd_ = [py, os.path.join(BANDIT_DIR, "mdx_vk.py"), "check", BANDIT_DIR]
    log(f"  Первая проверка {nm} на видеокарте {ad} (свой расчёт AtmosDub, один раз, 1–5 мин): точность против "
        f"PyTorch и скорость против процессора")
    code, o = R.run(cmd_, quiet=True, cwd=BANDIT_DIR, idle_timeout=600)
    o = o or ""
    m_ = re.search(r"ATMOSDUB_VK_CHECK: (ok|fail) ?(.*)", o)
    if m_ and m_.group(1) == "ok" and code == 0:
        v_ = m_.group(2).split()
        res = "ok"
        if len(v_) >= 4:
            log(f"  {nm} на видеокарте проверен: {v_[1]} с на кусок против {v_[2]} с у процессора, расхождение с "
                f"PyTorch {v_[3]} %" + (f", режим {v_[0]}" if mid == "kim" else ""))
    elif m_ and m_.group(1) == "fail":
        res = m_.group(2).strip() or "не прошла проверку"
    elif re.search(_VK_LOST, o):
        res = "Windows сбросил видеокарту при проверке (TDR)" if IS_WIN else "видеокарта сброшена при проверке"
    elif "ATMOSDUB_IDLE_TIMEOUT" in o:
        res = "проверка зависла (нет вывода 10 мин)"
    else:
        err_ = [ln_ for ln_ in o.splitlines() if re.search(r"Error|Exception|error:", ln_)]
        res = f"проверка прервалась, код {code}" + (": " + err_[-1].strip()[-160:] if err_ else "")
    _vk_remember(ad, mid, res)
    if res != "ok":
        _BANDIT_SAID["vk_said_" + mid] = 1
        log(f"  ! {nm} через свой расчёт на видеокарте {ad} не годится ({res}) — считает процессор. Проверить снова — "
            f"удалите {_vk_file()}")
    return res == "ok"


def _kim_vk_ready(py, R, log, mid="kim"):
    if _BANDIT_SAID.get("vk_off"):
        return False
    key_ = "vk_ok_" + mid
    if key_ in _BANDIT_SAID:
        return _BANDIT_SAID[key_]
    if "vk_ad" not in _BANDIT_SAID:
        _BANDIT_SAID["vk_ad"] = _vk_adapter(py, R, log)
    ok = False
    try:
        ok = bool(_BANDIT_SAID["vk_ad"]) and _vk_checked(py, R, log, mid, _BANDIT_SAID["vk_ad"])
    except Cancelled:
        raise
    except Exception as ex:
        log(f"  (проверка {'MDX23C' if mid == 'mdx' else 'Kim'} через Vulkan не вышла: {ex})")
    _BANDIT_SAID[key_] = ok
    return ok


_AMD_MATRIX_GFX9 = {"gfx908", "gfx90a", "gfx940", "gfx941", "gfx942", "gfx950"}


def _amd_no_matrix(g):
    m_ = re.fullmatch(r"gfx(\d+)[0-9a-f]{2}", g or "")
    if not m_:
        return None
    return int(m_.group(1)) <= 10 and g not in _AMD_MATRIX_GFX9


def _torch_gpu_no_matrix(name):
    if has_nvidia() or steam_deck():
        return ""
    nm_ = re.sub(r"\s*через ZLUDA$", "", name or "").strip()
    if has_amd():
        lst_ = amd_gfx_list()
        g_ = next((g for p_, g in _AMD_GFX_NAMES if re.search(p_, nm_.lower())), "")
        if not g_ and lst_:
            g_ = lst_[0] if len(lst_) == 1 else ""
        return g_ if _amd_no_matrix(g_) else ""
    if has_intel() and nm_:
        return "" if re.search(r"(?i)arc\W*(?:tm\W*)?(?:pro\s*)?[ab]\d{2,3}|\b1[34]0v\b", nm_) else nm_
    return ""


def bandit_separate(mid, in_dir, out_dir, R, log, prog=lambda *a: None):
    _bandit_env()
    py, inf = bandit_python(), bandit_inference()
    cfg, ck = bandit_model_files(mid)
    if BANDIT_MODELS[mid].get("sha256") and bandit_model_verify(mid, log):
        os.environ.pop("TORCH_FORCE_WEIGHTS_ONLY_LOAD", None)
    else:
        os.environ["TORCH_FORCE_WEIGHTS_ONLY_LOAD"] = "1"
    dbs_ = BANDIT_MODELS[mid].get("runner") == "dbs"
    if dbs_:
        inf = os.path.join(BANDIT_DIR, "dbs_infer.py")
        if not os.path.isfile(inf) or open(inf, encoding="utf-8").read() != DBS_INFER_SRC:
            with open(inf, "w", encoding="utf-8") as f:
                f.write(DBS_INFER_SRC)
        if not dbs_code_dir():
            raise RuntimeError("нет кода DBS-TIGER — установите модель заново в «Инструментах»")
        os.environ["ATMOSDUB_DBS_CODE"] = dbs_code_dir()
    if not bandit_venv_fix(R, log):
        raise RuntimeError("Окружение ИИ сломано (папку программы перенесли?) и само не починилось — "
                           "«Инструменты» → ИИ → «Скачать».")
    ti = bandit_torch_info(R, cached=True)
    err_ = bandit_import_check(mid, R, log, ti=ti, cached=True)
    if err_:
        raise BanditImportError(err_)
    cmd = [py, inf, "--model_type", BANDIT_MODELS[mid]["type"], "--config_path", cfg, "--start_check_point", ck,
           "--input_folder", in_dir, "--store_dir", out_dir]
    flac = ["--flac_file", "--pcm_type", "PCM_24"]
    cmd += flac
    base_cmd = list(cmd)
    cmd = kim_trt_cmd(cmd, mid)
    if not (ti and ti[1]):
        cmd.append("--force_cpu")
        msg_ = (f"  {BANDIT_MODELS[mid]['title'].split(' — ')[0]} на процессоре (видеокарта " +
                (ti[2] if ti and "неверно" in ti[2] else "PyTorch не видна") + ") — будет медленно")
    else:
        msg_ = f"  {BANDIT_MODELS[mid]['title'].split(' — ')[0]} на видеокарте: {_torch_dev_label(ti)}"
    nomx_ = _torch_gpu_no_matrix(ti[2]) if (ti and ti[1] and "--force_cpu" not in cmd and AI_CPU_OVERLAP) \
        else ""
    if nomx_:
        try:
            ov_ = re.search(r"\n\s+num_overlap:\s*(\d+)", open(cfg, encoding="utf-8").read().partition("\ninference:")[2])
        except Exception:
            ov_ = None
        if not ov_ or int(ov_.group(1)) <= AI_CPU_OVERLAP:
            nomx_ = ""
    if _BANDIT_SAID.get("dev") != msg_:
        _BANDIT_SAID["dev"] = msg_
        log(msg_)
        if nomx_:
            log(f"  Перекрытие кусков модели — {AI_CPU_OVERLAP} (видеокарта без матричных блоков: вдвое быстрее, "
                f"на слух без разницы)")
    names = [f[:-4] for f in os.listdir(in_dir) if f.lower().endswith(".wav")]
    seen = {"n": 0}

    def on_line(ln):
        if "ATMOSDUB_VK_STAT:" in ln:
            try:
                a_, s_, t_ = (int(v_) for v_ in ln.split(":", 1)[1].split()[:3])
                for k_, v_ in (("all", a_), ("sil", s_), ("tail", t_)):
                    seen["vk_" + k_] = seen.get("vk_" + k_, 0) + v_
            except ValueError:
                pass
            return
        if "ATMOSDUB_VK_MODE:" in ln:
            m_ = ln.split(":", 1)[1].split()
            t_ = "  Kim (Vulkan): " + {"f": "float32", "s": "float16 в общей памяти", "h": "float16"}.get(
                m_[0] if m_ else "", "?") + (", внимание одним ядром" if "flash" in m_ else "")
            if _BANDIT_SAID.get("vkmode") != t_:
                _BANDIT_SAID["vkmode"] = t_
                log(t_)
            return
        if "ATMOSDUB_VK_DEMIX_OFF" in ln:
            log("  ! Kim (Vulkan): свои куски не сработали — куски MSST: " + ln.split(":", 1)[-1].strip())
            return
        if "ATMOSDUB_TRT" in ln:
            t_ = {"on": "  Kim: ускоритель TensorRT включён"}.get(ln.split()[-1], "  ! Kim: TensorRT " +
                                                                   ln.split(":", 1)[-1].strip() + " — PyTorch")
            if _BANDIT_SAID.get("trt") != t_:
                _BANDIT_SAID["trt"] = t_
                log(t_)
            return
        m_ = re.search(r"(\d+)%\|", ln)
        if m_:
            prog(int(m_.group(1)) / 100, f"BandIt: {seen['n']}/{len(names)}")
        if re.search(r"(?i)\b(processing|обработ)", ln) or ln.lower().endswith(".wav"):
            seen["n"] = min(len(names), seen["n"] + 1)
    tries = [None, 2, 1, "cpu"] if "--force_cpu" not in cmd else ["cpu"]
    small_ = False
    if IS_WIN and "--force_cpu" not in cmd and 0 < _BANDIT_SAID.get("vram", 0) < BANDIT_SMALL_VRAM:
        tries = [1, "cpu"]
        small_ = True
        if _BANDIT_SAID.get("small_said") != 1:
            _BANDIT_SAID["small_said"] = 1
            log(f"  Видеопамяти {_BANDIT_SAID['vram']:.1f} ГБ — модель считает по 1 куску и с меньшим перекрытием "
                f"(вдвое меньше счёта); если Windows сбросит видеокарту — дальше процессор")
    if IS_WIN and "--force_cpu" not in cmd and not _BANDIT_SAID.get("tdr") and _tdr_known():
        _BANDIT_SAID["tdr"] = 1
        log(f"  Видеокарта {_tdr_known()} в прошлый раз не успевала (Windows сбрасывал её, TDR) — сразу процессор. "
            f"Проверить карту снова — удалите {_tdr_file()}")
    oom_ = _BANDIT_SAID.setdefault("oom_" + mid, {"bs": None, "n": 0})
    fast_ = oom_["n"] >= 2 and oom_["n"] % 10 != 0 and oom_["bs"] in tries
    if fast_:
        tries = tries[tries.index(oom_["bs"]):]
        if not oom_.get("said"):
            oom_["said"] = True
            log(f"  Видеопамяти мало и на прошлых кусках — дальше сразу по {oom_['bs']} за раз")
    if _BANDIT_SAID.get("tdr") and "--force_cpu" not in cmd:
        tries = ["cpu"]
    rocm_ = (not IS_WIN) and "--force_cpu" not in cmd and has_amd() and not has_nvidia()
    if rocm_:
        tries = [1, "cpu"]
    zl_ = IS_WIN and "--force_cpu" not in cmd and bool(os.environ.get("ATMOSDUB_ZLUDA")) and zluda_in_use()
    if zl_ and not _BANDIT_SAID.get("zl_off"):
        why_ = _zl_off_known()
        if why_:
            _BANDIT_SAID["zl_off"] = 1
            log(f"  Видеокарта через ZLUDA в прошлый раз не справилась ({why_}) — сразу без неё (свой расчёт на "
                f"видеокарте, если пройдёт проверку, иначе процессор). Попробовать ZLUDA снова — удалите "
                f"{_zl_off_file()} или нажмите «Проверить» у ИИ в «Инструментах»")
    if zl_ and not _BANDIT_SAID.get("zl_off") and not (_bstate().get("zluda") or {}).get("warm") and \
            not _BANDIT_SAID.get("zl_warm"):
        _BANDIT_SAID["zl_warm"] = 1
        log("  Первый расчёт через ZLUDA: ядра модели для видеокарты собираются один раз — первый кусок может идти "
            "10–20 минут, дальше — из кэша")
    if zl_ and _BANDIT_SAID.get("zl_off"):
        tries = ["cpu"]
    vk_ = mid in ("kim", "mdx") and ("--force_cpu" in cmd or (zl_ and _BANDIT_SAID.get("zl_off"))) and \
        (has_amd() or (IS_WIN and has_intel())) and not has_nvidia() and _kim_vk_ready(py, R, log, mid)
    if vk_:
        tries = ["vk", "cpu"]
    os.makedirs(BANDIT_WORK, exist_ok=True)
    tmp_cfg = os.path.join(BANDIT_WORK, "config_atmosdub.yaml")
    n_try = 0
    while n_try < len(tries):
        bs = tries[n_try]
        c_ = list(cmd)
        if bs == "vk":
            c_ = [py, os.path.join(BANDIT_DIR, "mdx_vk_infer.py" if mid == "mdx" else "kim_vk_infer.py")] + c_[2:]
            if "--force_cpu" not in c_:
                c_.append("--force_cpu")
            if _BANDIT_SAID.get("vk_" + mid) != 1:
                _BANDIT_SAID["vk_" + mid] = 1
                log(f"  {'MDX23C' if mid == 'mdx' else 'Kim'} на видеокарте через "
                    f"{'D3D12' if '(D3D12)' in (_BANDIT_SAID.get('vk_ad') or '') else 'Vulkan'} (свои вычисления AtmosDub)")
        elif bs == "cpu":
            if "--force_cpu" not in c_:
                c_.append("--force_cpu")
                if not rocm_ and not _BANDIT_SAID.get("tdr") and not _BANDIT_SAID.get("zl_off"):
                    log("  ! памяти видеокарты не хватило даже на один кусок — модель работает на процессоре (медленно)")
                elif _BANDIT_SAID.get("tdr") and _BANDIT_SAID.get("tdr_said") != 1:
                    _BANDIT_SAID["tdr_said"] = 1
                    log("  Модель считает на процессоре до конца работы (видеокарта не успевает, см. выше)")
        elif bs is not None and not ((rocm_ or fast_) and n_try == 0):
            log(f"  ! мало памяти видеокарты — повтор по {bs} кус{'ку' if bs == 1 else 'ка'} за раз")
        txt = open(cfg, encoding="utf-8").read()
        if rocm_ and bs != "cpu":
            txt = re.sub(r"(\n\s*flash_attn:\s*)(True|true)", r"\1False", txt)
        if bs not in (None, "cpu", "vk"):
            head, sep, tail = txt.partition("\ninference:")
            tail = re.sub(r"(\n\s+batch_size:\s*)\d+", lambda m: m.group(1) + str(bs), tail, count=1)
            txt = head + sep + tail
        if (bs == "cpu" or "--force_cpu" in c_ or small_ or nomx_) and AI_CPU_OVERLAP:
            head, sep, tail = txt.partition("\ninference:")
            tail = re.sub(r"(\n\s+num_overlap:\s*)(\d+)",
                          lambda m: m.group(1) + str(min(int(m.group(2)), AI_CPU_OVERLAP)), tail, count=1)
            txt = head + sep + tail
        with open(tmp_cfg, "w", encoding="utf-8") as f:
            f.write(txt)
        c_[c_.index("--config_path") + 1] = tmp_cfg
        shutil.rmtree(out_dir, ignore_errors=True)
        os.makedirs(out_dir, exist_ok=True)
        for k_ in [k_ for k_ in seen if k_.startswith("vk_")]:
            del seen[k_]
        seen["n"] = 0
        srv = None
        if bs is None and "--force_cpu" not in c_ and not _MSST_SRV.get("no") and not dbs_:
            b_ = list(base_cmd)
            b_[b_.index("--config_path") + 1] = tmp_cfg
            t_ld_ = time.time()
            try:
                srv = _bandit_server(mid, b_, tmp_cfg, R, log)
            except Cancelled:
                raise
            except Exception as ex:
                log(f"  (постоянный процесс модели не запустился: {ex})")
                srv = None
            _KIM_STAT["ld_call"] = _KIM_STAT.get("ld_call", 0.0) + time.time() - t_ld_
        if srv:
            for ln_ in srv.head:
                if "ATMOSDUB_TRT" in ln_:
                    on_line(ln_)
            srv.head = []
            ok_, o = _par_job(srv, in_dir, out_dir, on_line, R, log)
            if ok_:
                code = 0
            else:
                bandit_server_close()
                log("  (постоянный процесс модели прервался — этот кусок обрабатывается отдельным запуском)")
                code, o = R.run(c_, on_line=on_line, cwd=os.path.dirname(inf))
        else:
            code, o = R.run(c_, on_line=on_line, cwd=os.path.dirname(inf),
                            idle_timeout=300 if (rocm_ and bs != "cpu") else 600 if bs == "vk" else None)
        if code == 0:
            if zl_ and bs not in ("cpu", "vk") and not (_bstate().get("zluda") or {}).get("warm"):
                _bstate_set(zluda=dict(_bstate().get("zluda") or {}, warm=True))
            if bs is None:
                oom_.update(bs=None, n=0, said=False)
            elif bs in ("cpu", "vk") and 1 in tries and not (small_ or rocm_ or _BANDIT_SAID.get("tdr") or
                                                             _BANDIT_SAID.get("zl_off")):
                oom_.update(bs=1, n=oom_["n"] + 1)
            elif bs in (1, 2) and not (small_ or rocm_):
                oom_.update(bs=bs, n=oom_["n"] + 1)
            if bs == "vk" and seen.get("vk_all"):
                n_ = seen["vk_all"] - seen.get("vk_sil", 0) - seen.get("vk_tail", 0)
                log(f"  Kim (Vulkan): посчитано кусков {n_} из {seen['vk_all']} (тишина {seen.get('vk_sil', 0)}, "
                    f"лишние в конце {seen.get('vk_tail', 0)})")
            try:
                _KIM_STAT["cur"] = _kim_stat_note(bs, c_, txt, in_dir, names, seen, ti)
            except Exception as ex_:
                act_log("ИИ", f"итог расчёта модели не разобран: {ex_}")
            break
        if "Weights only load failed" in (o or ""):
            raise RuntimeError("В файле модели, кроме весов, есть посторонние объекты — он может содержать программу и "
                               "поэтому не загружен. Возьмите эту модель в формате .safetensors.")
        if bs == "vk":
            _BANDIT_SAID["vk_off"] = 1
            err_ = [ln_ for ln_ in o.splitlines() if re.search(r"Error|Exception|error:", ln_)]
            log(f"  ! Vulkan не справился (код {code}) — дальше на процессоре: " + (err_ or [""])[-1].strip()[-200:])
            if IS_WIN and re.search(_VK_LOST, o or ""):
                _vk_remember(_BANDIT_SAID.get("vk_ad") or "?", mid, "Windows сбросил видеокарту в работе (TDR)")
                log(f"  ! Windows сбросил видеокарту (TDR) — в следующий раз {'MDX23C' if mid == 'mdx' else 'Kim'} "
                    f"сразу на процессоре (проверить карту снова — удалить {_vk_file()})")
            n_try += 1
            continue
        if rocm_ and bs != "cpu" and n_try < len(tries) - 1:
            why_ = ("зависла (нет вывода 5 мин)" if "ATMOSDUB_IDLE_TIMEOUT" in o else
                    "не хватило памяти" if re.search(r"(?i)out of memory", o) else f"ошибка, код {code}")
            log(f"  ! видеокарта AMD не справилась ({why_}) — дальше на процессоре (медленнее)")
            n_try += 1
            continue
        if "unrecognized arguments" in o and flac[0] in cmd:
            for f_ in flac:
                cmd.remove(f_)
            log("  (MSST без ключей FLAC — стемы будут WAV)")
            continue
        if bs != "cpu" and re.search(r"(?i)launch timed out|cudaErrorLaunchTimeout|CUDA_ERROR_LAUNCH_TIMEOUT", o):
            _BANDIT_SAID["tdr"] = 1
            _BANDIT_SAID["tdr_said"] = 1
            _tdr_remember()
            log("  ! видеокарта не успевает: Windows прерывает расчёт дольше 2 секунд (TDR) — модель дальше считает "
                "на процессоре. Слабая карта, которая ещё и рисует экран, — обычная причина. В следующий раз — сразу "
                "процессор (проверить карту снова — удалить " + _tdr_file() + ")")
            n_try = len(tries) - 1
            if tries[n_try] != "cpu":
                tries.append("cpu"); n_try = len(tries) - 1
            continue
        if zl_ and bs not in ("cpu", "vk") and "cpu" in tries[n_try + 1:] and \
                not re.search(r"(?i)out of memory|CUDA_ERROR_OUT_OF_MEMORY|cudaErrorMemoryAllocation", o):
            err_ = [ln_ for ln_ in o.splitlines() if re.search(r"Error|Exception|error:", ln_)]
            vk2_ = mid in ("kim", "mdx") and not has_nvidia() and (has_amd() or has_intel())
            log(f"  ! видеокарта через ZLUDA не справилась (код {code}) — до конца работы " +
                ("без неё (свой расчёт на видеокарте, если пройдёт проверку, иначе процессор): " if vk2_ else
                 "на процессоре: ") + (err_ or [""])[-1].strip()[-200:])
            _BANDIT_SAID["zl_off"] = 1
            _zl_off_remember(f"код {code}" + (": " + err_[-1].strip()[-120:] if err_ else ""))
            log(f"  (в следующие запуски — сразу без ZLUDA; попробовать её снова — удалите {_zl_off_file()} или "
                f"нажмите «Проверить» у ИИ в «Инструментах»)")
            n_try = tries.index("cpu", n_try + 1)
            if vk2_ and _kim_vk_ready(py, R, log, mid):
                tries = tries[:n_try] + ["vk"] + tries[n_try:]
            continue
        if not re.search(r"(?i)out of memory|CUDA_ERROR_OUT_OF_MEMORY|cudaErrorMemoryAllocation", o) or \
                n_try == len(tries) - 1:
            raise RuntimeError("BandIt завершился с ошибкой:\n" + o[-1500:])
        if zl_ and tries[n_try + 1:n_try + 2] == ["cpu"] and "vk" not in tries and mid in ("kim", "mdx") and \
                not has_nvidia() and _kim_vk_ready(py, R, log, mid):
            if _BANDIT_SAID.get("zl_oom_vk") != 1:
                _BANDIT_SAID["zl_oom_vk"] = 1
                log("  ! памяти видеокарты через ZLUDA не хватило даже на один кусок — свой расчёт на видеокарте")
            tries = tries[:n_try + 1] + ["vk"] + tries[n_try + 1:]
        n_try += 1
    out = {}
    st_pat = BANDIT_MODELS[mid].get("stem") or r"speech|dialog|vocal"
    for d, _, fs in os.walk(out_dir):
        for f in fs:
            fl = f.lower()
            if not fl.endswith((".wav", ".flac")) or not re.search(st_pat, fl + d.lower()) or \
                    re.search(r"instrum|other|music", fl):
                continue
            full = os.path.join(d, f)
            for n in names:
                if n in os.path.relpath(full, out_dir):
                    if n not in out or len(os.path.basename(full)) < len(os.path.basename(out[n])):
                        out[n] = full
    if not out:
        raise RuntimeError("BandIt отработал, но файлов речи не нашлось. Вывод:\n" + o[-1200:])
    return out


_KIM_STAT = {}
_bandit_separate_once = bandit_separate


def bandit_separate(mid, in_dir, out_dir, R, log, prog=lambda *a: None):
    st_ = _KIM_STAT
    if st_.get("n") and (st_.get("log") is not log or st_.get("mid") != mid):
        _kim_stat_flush()
    st_["in"] = st_.get("in", 0) + 1
    st_["cur"], st_["ld_call"] = None, 0.0
    t0_ = time.time()
    try:
        out_ = _bandit_separate_once(mid, in_dir, out_dir, R, log, prog)
    finally:
        st_["in"] -= 1
    cur_, dt_ = st_.pop("cur", None), time.time() - t0_
    if cur_:
        ld_ = st_.pop("ld_call", 0.0)
        st_.update(log=log, mid=mid, n=st_.get("n", 0) + 1, sec=st_.get("sec", 0.0) + cur_["sec"],
                   t=st_.get("t", 0.0) + dt_, ld=st_.get("ld", 0.0) + ld_, ch=st_.get("ch", 0) + cur_["ch"])
        st_.setdefault("names", set()).update(cur_["names"])
        st_.setdefault("calls", []).append((cur_["sec"], dt_ - ld_))
        for k_ in ("dev", "ov", "bsz"):
            if cur_[k_] and cur_[k_] not in st_.setdefault(k_ + "s", []):
                st_[k_ + "s"].append(cur_[k_])
    return out_


def _torch_dev_label(ti):
    nm_ = (ti[2] if ti else "") or "?"
    if "через ZLUDA" in nm_:
        return nm_
    v_ = (ti[0] if ti else "") or ""
    return nm_ + (" (PyTorch ROCm)" if "rocm" in v_.lower() else " (PyTorch CUDA)" if "+cu" in v_ else
                  f" (PyTorch {v_})" if v_ else "")


def _kim_stat_note(bs, c_, txt, in_dir, names, seen, ti):
    import wave

    def num_(key, s_, dflt):
        m_ = re.search(r"\n\s*" + key + r":\s*(\d+)", s_)
        return int(m_.group(1)) if m_ else dflt
    head_, _, inf_ = txt.partition("\ninference:")
    chunk_, sr_ = num_("chunk_size", head_, 0), num_("sample_rate", head_, 44100)
    ov_, bsz_ = num_("num_overlap", inf_, 0), num_("batch_size", inf_, 0)
    step_ = chunk_ // ov_ if chunk_ and ov_ else 0
    sec_, ch_ = 0.0, 0
    for n_ in names:
        try:
            w_ = wave.open(os.path.join(in_dir, n_ + ".wav"), "rb")
            d_ = w_.getnframes() / float(w_.getframerate())
            w_.close()
        except Exception:
            continue
        sec_ += d_
        if step_:
            l_, b_ = int(round(d_ * sr_)), chunk_ - step_
            l_ += 2 * b_ if (b_ > 0 and l_ > 2 * b_) else 0
            ch_ += -(-l_ // step_)
    if bs == "vk":
        dev_ = ("видеокарта через " + ("D3D12" if "(D3D12)" in (_BANDIT_SAID.get("vk_ad") or "") else "Vulkan") +
                " (свои вычисления)")
        if seen.get("vk_all"):
            ch_ = seen["vk_all"] - seen.get("vk_sil", 0) - seen.get("vk_tail", 0)
        bsz_ = 0
    elif "--force_cpu" in c_:
        dev_ = "процессор"
    else:
        dev_ = _torch_dev_label(ti)
    if isinstance(bs, int) and not isinstance(bs, bool):
        bsz_ = bs
    return {"names": list(names), "sec": sec_, "ch": ch_, "dev": dev_, "ov": ov_, "bsz": bsz_}


def _ru_pl(n, one, few, many):
    n = abs(int(n))
    return one if n % 10 == 1 and n % 100 != 11 else few if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else many


def _num_ru(x):
    return f"{x:.{0 if x >= 10 else 1 if x >= 1 else 2 if x >= 0.1 else 3}f}".replace(".", ",")


def _kim_stat_flush():
    st_ = dict(_KIM_STAT)
    for k_ in [k_ for k_ in _KIM_STAT if k_ != "in"]:
        del _KIM_STAT[k_]
    if not st_.get("n") or not st_.get("log") or st_.get("sec", 0.0) <= 0:
        return
    nt_, sec_, t_ = len(st_.get("names") or ()), st_["sec"], max(st_["t"], 1e-3)
    tw_ = max(t_ - st_.get("ld", 0.0), 1e-3)
    m_ = (BANDIT_MODELS.get(st_["mid"]) or {}).get("title", st_["mid"]).split(" — ")[0]
    s_ = (f"  {m_}, {', затем '.join(st_.get('devs') or ['?'])}: {nt_} {_ru_pl(nt_, 'дорожка', 'дорожки', 'дорожек')}" +
          (f" в {st_['n']} {_ru_pl(st_['n'], 'части', 'частях', 'частях')} фильма" if st_["n"] > 1 else "") +
          f", {fmt_dur_short(sec_)} звука за {fmt_dur_short(t_)} — {_num_ru(sec_ / t_)} с звука в секунду")
    if st_.get("ch"):
        ov_, bz_ = st_.get("ovs") or [], st_.get("bszs") or []
        s_ += (f"; кусков модели {st_['ch']}, {_num_ru(tw_ / st_['ch'])} с на кусок" +
               (f"; перекрытие {', '.join(map(str, ov_))}" if ov_ else "") +
               (f", по {', '.join(map(str, bz_))} {_ru_pl(bz_[-1], 'куску', 'куска', 'кусков')} за раз" if bz_ else ""))
    if st_.get("ld", 0.0) >= 1:
        s_ += f"; загрузка модели {fmt_dur_short(st_['ld'])}"
    cl_ = st_.get("calls") or []
    if len(cl_) > 1 and len(st_.get("devs") or []) == 1 and sum(c_[1] for c_ in cl_[1:]) > 0:
        exp_ = cl_[0][0] * sum(c_[1] for c_ in cl_[1:]) / max(sum(c_[0] for c_ in cl_[1:]), 1e-3)
        if cl_[0][1] - exp_ >= max(30.0, 0.2 * exp_):
            s_ += (f"; первая часть фильма (прогрев) — {fmt_dur_short(cl_[0][1])} вместо ≈{fmt_dur_short(exp_)} "
                   f"по скорости остальных")
    try:
        st_["log"](s_)
    except Exception:
        pass



BANDIT_CHUNK, BANDIT_PAD = 120.0, 3.0
AI_CPU_OVERLAP = 2


def _bandit_wav(path, v):
    import wave
    w = wave.open(path, "wb")
    w.setnchannels(1); w.setsampwidth(3); w.setframerate(48000)
    q_ = np.clip(np.round(np.asarray(v, np.float64) * 8388608.0), -8388608, 8388607).astype("<i4")
    w.writeframes(q_.view(np.uint8).reshape(-1, 4)[:, :3].tobytes())
    w.close()


def _flac_channels(path):
    try:
        with open(path, "rb") as f_:
            h_ = f_.read(26)
        if len(h_) == 26 and h_[:4] == b"fLaC" and (h_[4] & 0x7F) == 0:
            return ((h_[20] >> 1) & 7) + 1
    except OSError:
        pass
    return None


def _flac_len(path):
    try:
        with open(path, "rb") as f_:
            h_ = f_.read(26)
        if len(h_) == 26 and h_[:4] == b"fLaC" and (h_[4] & 0x7F) == 0:
            v_ = int.from_bytes(h_[18:26], "big")
            return (v_ & ((1 << 36) - 1)) * 48000 // max(1, v_ >> 44)
    except OSError:
        pass
    return 0


class StemShort(RuntimeError):
    pass


_STEM_SHORT = set()


def _bandit_load(tools, path, n, R):
    ach = _flac_channels(path)
    if ach is None:
        info = ffprobe_json(tools["ffprobe"], path)
        ach = int(next((x.get("channels", 1) for x in info.get("streams", []) if x.get("codec_type") == "audio"), 1))
    R.check() if hasattr(R, "check") else None
    try:
        v_ = _pipe_mono([tools["ffmpeg"], "-v", "error", "-i", path, "-ar", "48000", "-f", "f32le", "pipe:1"],
                        ach, n, R, "ffmpeg (речь BandIt)", need=_flac_len(path) - 4800)
    except StemShort:
        _STEM_SHORT.add(path)
        raise
    _STEM_SHORT.discard(path)
    return v_


def _pipe_mono(cmd, ach, n, R, what, need=0):
    out = np.zeros(n)
    fr = 4 * max(1, int(ach))
    err = tempfile.TemporaryFile()
    p_ = None
    procs, lock = getattr(R, "procs", None), getattr(R, "lock", None)
    try:
        p_ = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=err, creationflags=NOWIN)
        if procs is not None and lock is not None:
            with lock:
                procs.add(p_)
        got, rest = 0, b""
        while True:
            b_ = p_.stdout.read(fr * 48000)
            if hasattr(R, "check"):
                R.check()
            if not b_:
                break
            if rest:
                b_ = rest + b_
            k_ = len(b_) // fr
            rest = b_[k_ * fr:]
            if k_ and got < n:
                m_ = min(k_, n - got)
                v_ = np.frombuffer(b_, dtype="<f4", count=k_ * (fr // 4)).astype(np.float64)
                out[got:got + m_] = v_.reshape(-1, fr // 4).mean(1)[:m_]
            got += k_
        code = p_.wait()
        if code != 0:
            err.seek(0)
            raise RuntimeError(what + ":\n" + err.read()[-4000:].decode("utf-8", "replace")[-400:])
        if got < need:
            raise StemShort(f"{what}: файл обрезан — {got / 48000:.1f} с звука из {(need + 4800) / 48000:.1f}")
        return out
    finally:
        if p_ is not None:
            if p_.poll() is None:
                try:
                    p_.kill()
                except Exception:
                    pass
                try:
                    p_.wait(timeout=10)
                except Exception:
                    pass
            try:
                p_.stdout.close()
            except Exception:
                pass
            if procs is not None and lock is not None:
                with lock:
                    procs.discard(p_)
        err.close()


def _fsync_path(p_):
    try:
        with open(p_, "rb+") as f_:
            os.fsync(f_.fileno())
    except Exception:
        pass


def _savez_safe(path, **kw):
    tmp = path + ".tmp.npz"
    with open(tmp, "wb") as f_:
        np.savez(f_, **kw)
        f_.flush(); os.fsync(f_.fileno())
    _replace_retry(tmp, path)


def _replace_retry(src, dst, wait=10.0):
    t_ = time.time()
    while True:
        try:
            return os.replace(src, dst)
        except PermissionError:
            if time.time() - t_ >= wait:
                raise
            time.sleep(0.25)


def _npz_read(path):
    with np.load(path) as z_:
        return {k: z_[k] for k in z_.files}


def _undo_save(fh, upath, off, nch, a, n):
    fh.seek(off + a * nch * 3)
    raw = fh.read(n * nch * 3)
    tmp = upath + ".tmp"
    with open(tmp, "wb") as f_:
        f_.write(np.array([a, n], "<i8").tobytes()); f_.write(raw)
        f_.flush(); os.fsync(f_.fileno())
    os.replace(tmp, upath)


def _undo_restore(fh, upath, off, nch, start_pos, log):
    try:
        if not os.path.exists(upath):
            return
        with open(upath, "rb") as f_:
            a, n = (int(v) for v in np.frombuffer(f_.read(16), "<i8"))
            raw = f_.read()
        if a == int(start_pos) and len(raw) == n * nch * 3:
            fh.seek(off + a * nch * 3); fh.write(raw)
            fh.flush(); os.fsync(fh.fileno())
            log(f"  Кусок с {fmt_time(a / 48000)} возвращён к исходному (запись была прервана) — повторяется заново")
    except Exception as ex:
        log(f"  ! Журнал отката не прочитан: {ex}")


def _undo_tail(upath, nch, a, m):
    try:
        with open(upath, "rb") as f_:
            a_u, n_u = (int(v) for v in np.frombuffer(f_.read(16), "<i8"))
            if a_u + n_u != int(a) or n_u < m:
                return None
            f_.seek(16 + (n_u - m) * nch * 3)
            u = np.frombuffer(f_.read(m * nch * 3), dtype=np.uint8)
        if len(u) != m * nch * 3:
            return None
        u = u.reshape(-1, nch, 3).astype(np.int32)
        v = (u[..., 0] << 16) | (u[..., 1] << 8) | u[..., 2]
        return ((v - ((v & 0x800000) << 1)).astype(np.float64) / 8388608.0).astype(np.float32)
    except Exception:
        return None


def _bandit_chunk(mid, tools, sigs, R, log, keep=None):
    shutil.rmtree(BANDIT_WORK, ignore_errors=True)
    win, wout = os.path.join(BANDIT_WORK, "in"), os.path.join(BANDIT_WORK, "out")
    os.makedirs(win, exist_ok=True); os.makedirs(wout, exist_ok=True)
    try:
        for nm, v in sigs.items():
            _bandit_wav(os.path.join(win, nm + ".wav"), v)
        stems = bandit_separate(mid, win, wout, R, log)
        out = {nm: _bandit_load(tools, stems[nm], len(v), R) for nm, v in sigs.items() if nm in stems}
        if keep:
            for nm in out:
                ext = os.path.splitext(stems[nm])[1]
                shutil.move(stems[nm], f"{keep}_{nm}{ext}")
                _fsync_path(f"{keep}_{nm}{ext}")
        return out
    finally:
        shutil.rmtree(BANDIT_WORK, ignore_errors=True)


AI_BLK = 24000
SIDE_GROUPS = ("FL", "FR", "SL", "SR")
SIDE_STEP = 4800


def side_pans(layout):
    l_ = (layout or "").lower()
    if "7.1" in l_:
        return {"FL": "FL", "FR": "FR", "SL": "0.71*SL+0.71*BL", "SR": "0.71*SR+0.71*BR"}
    if "side" in l_:
        return {"FL": "FL", "FR": "FR", "SL": "SL", "SR": "SR"}
    if l_.startswith(("5.1", "5.0", "quad")):
        return {"FL": "FL", "FR": "FR", "SL": "BL", "SR": "BR"}
    if l_.startswith(("stereo", "2.1", "3.0", "3.1", "4.0", "4.1")):
        return {"FL": "FL", "FR": "FR"}
    return {}


def _side_gain(P_):
    x = np.clip(P_[..., 0], -1, 1); y = np.clip(P_[..., 1], -1, 1)
    gl, gr = (1 - x) / 2, (1 + x) / 2
    gf = np.clip((y + 0.3) / 1.3, 0, 1); gs = 1 - gf
    return np.stack([gl * gf, gr * gf, gl * gs, gr * gs], -1)


def _side_rows(mpos, ids, beds, bnames, a, n):
    rows = (n + SIDE_STEP - 1) // SIDE_STEP
    t = a + np.arange(rows) * SIDE_STEP
    out = np.zeros((rows, len(ids), 4))
    for k, oid in enumerate(ids):
        if k < beds:
            nm = bnames[k] if k < len(bnames) else ""
            if nm in ("LFE", "C") or nm not in BED_POS:
                continue
            out[:, k] = _side_gain(np.array(BED_POS[nm], float))[None, :]
        elif oid in mpos:
            sp, ps = mpos[oid]
            j = np.clip(np.searchsorted(sp, t, side="right") - 1, 0, len(sp) - 1)
            out[:, k] = _side_gain(np.asarray(ps)[j][:, :3])
    return out


def _side_w(rows, k, g, n):
    return np.repeat(rows[:, k, g], SIDE_STEP)[:n]


def _blk_energy(v, a, nb):
    v = np.asarray(v, np.float64)
    n = (len(v) // AI_BLK) * AI_BLK
    e = np.zeros(nb)
    i0 = a // AI_BLK
    if n:
        part = np.sum(v[:n].reshape(-1, AI_BLK) ** 2, 1)
        m = min(len(part), nb - i0)
        e[i0:i0 + m] = part[:m]
    return e


class _RuAligned:
    def __init__(self, ffmpeg, srcs, delays):
        self.st = [RuStream(ffmpeg, p_, i_) for p_, i_ in srcs]
        self.dl = sorted((int(round(t * 48000)), int(d)) for t, d in delays)
        self.cur = None

    def cut(self, done, n):
        for t, d in self.dl:
            if done < t < done + n:
                return t - done
        return n

    def read(self, done, n):
        want = 0
        for t, d in self.dl:
            if t <= done:
                want = d
        if want != self.cur:
            for ru in self.st:
                ru.jump(done - want, self.cur is not None)
            self.cur = want
        out = []
        for ru in self.st:
            rb = np.frombuffer(ru.read(n), dtype=np.uint8).reshape(n, 3).astype(np.int32)
            out.append((((rb[:, 0] << 24) | (rb[:, 1] << 16) | (rb[:, 2] << 8)) >> 8) / 8388608.0)
        return out

    def close(self):
        for ru in self.st:
            ru.close()


def _spec_bands(v):
    v = np.asarray(v, np.float64)
    if len(v) < 2048:
        return None
    f = np.abs(np.fft.rfft(v * np.hanning(len(v)))) ** 2
    fr = np.fft.rfftfreq(len(v), 1 / 48000)
    edges = np.geomspace(100, 8000, 49)
    idx = np.searchsorted(fr, edges)
    return np.log(np.array([f[idx[j]:max(idx[j] + 1, idx[j + 1])].sum() for j in range(48)]) + 1e-12)



AI_KEEP, AI_SWAP, AI_DUB = 0, 1, 2
AI_RAMP = 9600


_ST0 = {}


def _stream_start(ffmpeg, src, idx):
    k_ = (src, int(idx))
    if k_ not in _ST0:
        v_ = 0.0
        try:
            d_, b_ = os.path.split(ffmpeg)
            fp_ = os.path.join(d_, b_.replace("ffmpeg", "ffprobe")) if "ffmpeg" in b_ else "ffprobe"
            o_ = subprocess.run([fp_, "-v", "error", "-show_entries", "stream=index,start_time", "-of", "json", src],
                                capture_output=True, text=True, stdin=subprocess.DEVNULL, creationflags=NOWIN,
                                timeout=60).stdout
            for st_ in json.loads(o_ or "{}").get("streams", []):
                if int(st_.get("index", -1)) == int(idx):
                    v_ = float(st_.get("start_time") or 0.0)
        except Exception:
            v_ = 0.0
        _ST0[k_] = v_ if abs(v_) < 10 else 0.0
    return _ST0[k_]


class _PanStream:
    HIST, BACK = 10 * 48000, 24000

    def __init__(self, ffmpeg, src, idx, expr="FC", ss=0):
        cmd = [ffmpeg, "-v", "error"] + (["-ss", f"{max(0.0, ss / 48000 + _stream_start(ffmpeg, src, idx)):.6f}"]
                                         if ss else []) + [
               "-i", src, "-map", f"0:{idx}", "-af", f"pan=mono|c0={expr}",
               "-c:a", "pcm_s24be", "-f", "s24be", "-"]
        self.p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  stdin=subprocess.DEVNULL, creationflags=NOWIN, bufsize=1 << 22)
        self.buf = bytearray()
        self.hist = b""
        self.eof = False
        self.consumed = ss

    def _fill(self, nbytes):
        return RuStream._fill(self, nbytes)

    def skip(self, n):
        return RuStream.skip(self, n)

    def read(self, n):
        return RuStream.read(self, n)

    def jump(self, pos, fade=True):
        return RuStream.jump(self, pos, fade)

    def close(self):
        return RuStream.close(self)


class _DubRange:
    def __init__(self, ffmpeg, src, idx, exprs, delays, start=0):
        self.rd = _RuAligned.__new__(_RuAligned)
        dl = sorted((int(round(t * 48000)), int(d)) for t, d in delays)
        want = 0
        for t, d in dl:
            if t <= start:
                want = d
        ss = max(0, start - want - _PanStream.HIST) if start else 0
        self.rd.st = [_PanStream(ffmpeg, src, idx, e_, ss) for e_ in exprs]
        self.rd.dl = dl
        self.rd.cur = None
        self.pos, self.buf0 = start, start
        self.buf = [np.zeros(0) for _ in exprs]

    def read(self, a0, b0):
        while self.pos < b0:
            n = self.rd.cut(self.pos, b0 - self.pos)
            got = self.rd.read(self.pos, n)
            self.buf = [np.concatenate([b_, g_]) for b_, g_ in zip(self.buf, got)]
            self.pos += n
        if a0 > self.buf0:
            d = a0 - self.buf0
            self.buf = [b_[d:] for b_ in self.buf]
            self.buf0 = a0
        return [b_[: b0 - a0].copy() for b_ in self.buf]

    def close(self):
        self.rd.close()


def _ai_setup(atmos):
    base = os.path.dirname(os.path.abspath(atmos))
    text, an, mn, ids, beds = parse_atmos(atmos)
    audio = os.path.join(base, os.path.basename(an))
    off, size, nch = caf_data(audio)
    total = size // (nch * 3)
    bed = re.search(r"bedInstances:(.*?)(?:^\s*objects:|\Z)", text, re.M | re.S)
    bnames = re.findall(r"channel:\s*(\w+)", bed.group(1)) if bed else []
    names = [bnames[k] if k < len(bnames) else f"К{k + 1}" for k in range(beds)] + \
            [f"объект {k - beds + 1}" for k in range(beds, nch)]
    meta = os.path.join(base, os.path.basename(mn))
    trans = parse_meta_centers(meta)
    segs = {ids.index(oid): weight_segments(tr, total) for oid, tr in trans.items() if oid in ids}
    kc = next((k for k in range(beds) if names[k] == "C"), None)
    return dict(audio=audio, off=off, nch=nch, total=total, ids=ids, beds=beds, bnames=bnames, names=names,
                segs=segs, kc=kc, mpos=parse_meta_pos(meta))


def _ai_lanes(A, xp, a0, n, lanes):
    ww = {k: center_weights_chunk(A["segs"][k], a0, a0 + n) for k in A["segs"] if k >= A["beds"]}
    ww = {k: w for k, w in ww.items() if w.any()}
    kc = A["kc"]
    cen = xp[:, kc].copy() if kc is not None else np.zeros(n)
    for k, w in ww.items():
        cen += w * xp[:, k]
    out = {"C": cen}
    side = [g for g in lanes if g != "C"]
    srows = _side_rows(A["mpos"], A["ids"], A["beds"], A["bnames"], a0, n) if side else None
    for g in side:
        gi = SIDE_GROUPS.index(g)
        G_ = np.zeros(n)
        for k in range(A["nch"]):
            if A["names"][k] == "LFE" or k == kc or not srows[:, k, gi].any():
                continue
            G_ += _side_w(srows, k, gi, n) * (1 - ww.get(k, 0)) * xp[:, k]
        out[g] = G_
    return out, ww, srows


def ai_map(*a, **k):
    try:
        return _ai_map(*a, **k)
    finally:
        bandit_server_close()


def _ai_map(atmos, mid, tools, ru_src, ru_idx, pans, delays, work, R, log, prog):
    A = _ai_setup(atmos)
    lanes = ["C"] + [g for g in SIDE_GROUPS if g in pans]
    exprs = ["FC"] + [pans[g] for g in lanes[1:]]
    total, nch, off = A["total"], A["nch"], A["off"]
    nb = total // AI_BLK + 1
    sdir = os.path.join(work, "ai_stems")
    os.makedirs(sdir, exist_ok=True)
    mp = os.path.join(work, "ai_map.npz")
    M = {k: np.zeros((len(lanes), nb)) for k in ("E", "Es", "D", "Ds", "X", "S")}
    L = int(BANDIT_CHUNK * 48000)
    cdone = np.zeros((total + L - 1) // L + 1, bool)
    O = np.zeros((nch, nb), np.float32)
    odone = np.zeros_like(cdone)
    if os.path.exists(mp):
        try:
            z = _npz_read(mp)
            if z["E"].shape == M["E"].shape and "cdone" in z and z["cdone"].shape == cdone.shape:
                M = {k: z[k].copy() for k in M}
                cdone = z["cdone"].copy()
                if "O" in z and z["O"].shape == O.shape and "odone" in z:
                    O, odone = z["O"].copy(), z["odone"].copy()
            elif "cdone" in z and z["E"].shape[0] == M["E"].shape[0]:
                nbo = z["E"].shape[1]
                lim_ = min(total, (nbo - 1) * AI_BLK)
                k_ = 0
                while k_ < len(z["cdone"]) - 1 and k_ < len(cdone) - 1 and bool(z["cdone"][k_]) and (k_ + 1) * L <= lim_:
                    k_ += 1
                kb_ = k_ * L // AI_BLK
                if k_:
                    for k in M:
                        M[k][:, :kb_] = z[k][:, :kb_]
                    cdone[:k_] = True
                    if "O" in z and "odone" in z and z["O"].shape[0] == O.shape[0]:
                        O[:, :kb_] = z["O"][:, :kb_]
                        odone[:k_] = np.asarray(z["odone"][:k_], bool)
                for mk_ in (os.path.join(sdir, AI_OBJ_MARK), os.path.join(sdir, AI_71_MARK)):
                    if os.path.isfile(mk_):
                        try:
                            od_ = [c_ for c_ in json.load(open(mk_, encoding="utf-8")) if c_ < k_]
                            with open(mk_ + ".tmp", "w", encoding="utf-8") as f_:
                                json.dump(sorted(od_), f_)
                            os.replace(mk_ + ".tmp", mk_)
                        except Exception:
                            pass
                log(f"  Разметка ИИ в рабочей папке сделана под другую длину оригинала (там ≈{fmt_time((nbo - 1) * AI_BLK / 48000)}, "
                    f"здесь {fmt_time(total / 48000)}): готовыми взяты куски до {fmt_time(k_ * L / 48000)}, дальше — заново")
        except Exception:
            pass
    L, P = int(BANDIT_CHUNK * 48000), int(BANDIT_PAD * 48000)
    dub = _DubRange(tools["ffmpeg"], ru_src, ru_idx, exprs, delays)
    t0, done0 = time.time(), None
    try:
        with open(A["audio"], "rb") as fh:
            for ci, a in enumerate(range(0, total, L)):
                R.check()
                b = min(total, a + L)
                a0, b0 = max(0, a - P), min(total, b + P)
                dsig = dub.read(a0, b0)
                if cdone[ci]:
                    continue
                if done0 is None:
                    done0, t0 = a, time.time()
                xp = av_read_caf(fh, off, nch, a0, b0 - a0)
                sl = slice(a - a0, a - a0 + (b - a))
                for k in range(nch):
                    O[k] += _blk_energy(xp[sl, k], a, nb).astype(np.float32)
                odone[ci] = True
                ln, ww, srows = _ai_lanes(A, xp, a0, b0 - a0, lanes)
                want = {}
                for j, g in enumerate(lanes):
                    if float(np.mean(ln[g] ** 2)) > 1e-10:
                        want[f"en{g}"] = ln[g]
                    if float(np.mean(dsig[j] ** 2)) > 1e-10:
                        want[f"ru{g}"] = dsig[j]
                for k in list(ww) + ([A["kc"]] if A["kc"] is not None else []):
                    if float(np.mean(xp[:, k] ** 2)) > 1e-10:
                        want[f"ch{k:03d}"] = xp[:, k]
                sp = _bandit_chunk(mid, tools, want, R, log, keep=os.path.join(sdir, f"{ci:05d}")) if want else {}
                for j, g in enumerate(lanes):
                    o_, d_ = ln[g][sl], dsig[j][sl]
                    es = sp.get(f"en{g}"); ds = sp.get(f"ru{g}")
                    M["E"][j] += _blk_energy(o_, a, nb)
                    M["D"][j] += _blk_energy(d_, a, nb)
                    M["X"][j] += _blk_energy(o_ - d_, a, nb)
                    if es is not None:
                        M["Es"][j] += _blk_energy(es[sl], a, nb)
                    if ds is not None:
                        M["Ds"][j] += _blk_energy(ds[sl], a, nb)
                    for jj in range(0, (b - a) // AI_BLK * AI_BLK, AI_BLK):
                        bi = (a + jj) // AI_BLK
                        c1, c2 = o_[jj:jj + AI_BLK], d_[jj:jj + AI_BLK]
                        e1, e2 = float(np.sum(c1 ** 2)), float(np.sum(c2 ** 2))
                        if max(e1, e2) <= 1e-9 * AI_BLK:
                            M["S"][j][bi] = 1; continue
                        s1, s2 = _spec_bands(c1), _spec_bands(c2)
                        with np.errstate(all="ignore"):
                            cc_ = float(np.corrcoef(s1, s2)[0, 1]) if s1 is not None else 0.0
                        M["S"][j][bi] = float(cc_ > 0.9 and
                                              abs(10 * math.log10((e2 + 1e-20) / (e1 + 1e-20))) < 4)
                cdone[ci] = True
                _savez_safe(mp, cdone=cdone, O=O, odone=odone, **M)
                el = time.time() - t0
                left = el / max(1, b - done0) * (total - b) if done0 is not None else 0
                prog(b / total, f"разметка ИИ {fmt_time(b / 48000)} из {fmt_time(total / 48000)}"
                                + (f", осталось ≈{fmt_dur_short(left)}" if b - (done0 or 0) > L else ""))
    finally:
        dub.close()
    return {"lanes": lanes, "map": mp, "stems": sdir}


AI_FULL_MODELS = ()


AI_STEPS_MAX_MIN = 10


class _StepWav:
    def __init__(self, folder):
        self.dir = folder
        self.f = {}
        os.makedirs(folder, exist_ok=True)

    @staticmethod
    def on(total):
        try:
            return bool(load_settings().get("ai_steps_wav")) and total <= AI_STEPS_MAX_MIN * 60 * 48000
        except Exception:
            return False

    def add(self, name, v):
        v = np.asarray(v, np.float64).reshape(-1)
        fh = self.f.get(name)
        if fh is None:
            fh = open(os.path.join(self.dir, name + ".wav"), "wb")
            fh.write(b"\0" * 44)
            self.f[name] = fh
        q = np.clip(np.round(v * 8388607.0), -8388608, 8388607).astype("<i4")
        fh.write(q.view(np.uint8).reshape(-1, 4)[:, :3].tobytes())

    def close(self):
        for fh in self.f.values():
            try:
                nb = fh.tell() - 44
                fh.seek(0)
                fh.write(b"RIFF" + struct.pack("<I", 36 + nb) + b"WAVEfmt " +
                         struct.pack("<IHHIIHH", 16, 1, 1, 48000, 48000 * 3, 3, 24) + b"data" + struct.pack("<I", nb))
                fh.close()
            except Exception:
                pass
        self.f = {}


def _steps_lane_name(nm, names=None):
    if nm.startswith("en"):
        return "центр" if nm[2:] == "C" else nm[2:]
    try:
        k = int(nm[2:])
        return (names[k] if names else f"объект {k}") + (" (центр)" if nm.startswith("ch") else "")
    except Exception:
        return nm


AI_OBJ_MARK = "_by_obj.json"


def _mark_load(mk):
    if not os.path.isfile(mk):
        return set(), False
    try:
        with open(mk, encoding="utf-8") as f_:
            return {int(c_) for c_ in json.load(f_)}, False
    except Exception:
        return set(), True


def _mark_save(mk, done):
    with open(mk + ".tmp", "w", encoding="utf-8") as f_:
        json.dump(sorted(done), f_)
        f_.flush(); os.fsync(f_.fileno())
    os.replace(mk + ".tmp", mk)


def _stems_there(tools, sdir, ci, names, n, R):
    try:
        for nm in names:
            p_ = os.path.join(sdir, f"{ci:05d}_{nm}.flac")
            if not (_flac_len(p_) and os.path.isfile(p_)):
                return False
            _bandit_load(tools, p_, n, R)
        return True
    except Cancelled:
        raise
    except Exception:
        return False


def ai_map_whole(work):
    try:
        with np.load(os.path.join(work, "ai_map.npz")) as z:
            return bool(np.all(z["cdone"][:-1]))
    except Exception:
        return False


def ai_chunk_redo(work, ci):
    mp, sdir = os.path.join(work, "ai_map.npz"), os.path.join(work, "ai_stems")
    with np.load(mp) as z_:
        z = {k: z_[k].copy() for k in z_.files if k != "SV"}
    i0, i1 = (int(BANDIT_CHUNK * 48000) * c_ // AI_BLK for c_ in (ci, ci + 1))
    for k in ("E", "Es", "D", "Ds", "X", "S", "O"):
        if k in z:
            z[k][:, i0:i1] = 0
    for k in ("cdone", "odone"):
        if k in z:
            z[k][ci] = False
    _savez_safe(mp, **z)
    for f_ in os.listdir(sdir):
        if f_ in (AI_OBJ_MARK, AI_71_MARK) or re.fullmatch(r"_(full|ru2)_.+\.json", f_):
            done, bad = _mark_load(os.path.join(sdir, f_))
            if not bad:
                _mark_save(os.path.join(sdir, f_), done - {ci})


def ai_by_obj(work):
    try:
        s_ = load_settings()
        return bool(s_.get("ai_by_obj")) and \
            os.path.isfile(os.path.join(work, "ai_stems", AI_OBJ_MARK))
    except Exception:
        return False


def _obj_list(A, xp, sl, ww, kc):
    out = []
    for k in range(A["nch"]):
        if A["names"][k] == "LFE" or k == kc or k in ww:
            continue
        if float(np.mean(np.asarray(xp[sl, k], np.float64) ** 2)) < 1e-12:
            continue
        out.append(k)
    return out


def ai_obj_pending(atmos, work):
    mk = os.path.join(work, "ai_stems", AI_OBJ_MARK)
    if not os.path.isfile(mk):
        return True
    done, bad = _mark_load(mk)
    if bad:
        return True
    try:
        L = int(BANDIT_CHUNK * 48000)
        return any(ci not in done for ci in range(len(range(0, _ai_setup(atmos)["total"], L))))
    except Exception:
        return False


def ai_map_objects(atmos, mid, tools, work, lanes, R, log, prog):
    A = _ai_setup(atmos)
    total, nch, off, kc = A["total"], A["nch"], A["off"], A["kc"]
    sdir = os.path.join(work, "ai_stems")
    os.makedirs(sdir, exist_ok=True)
    mk = os.path.join(sdir, AI_OBJ_MARK)
    L, P = int(BANDIT_CHUNK * 48000), int(BANDIT_PAD * 48000)
    done, bad = _mark_load(mk)
    stw = _StepWav(os.path.join(work, "Шаги ИИ")) if (_StepWav.on(total) and not done) else None
    e_sp, e_all = 0.0, 0.0
    try:
        with open(A["audio"], "rb") as fh:
            for ci, a in enumerate(range(0, total, L)):
                R.check()
                if ci in done:
                    continue
                b = min(total, a + L)
                a0, b0 = max(0, a - P), min(total, b + P)
                n0 = b0 - a0
                xp = av_read_caf(fh, off, nch, a0, n0)
                _ln, ww, _ = _ai_lanes(A, xp, a0, n0, lanes)
                sl = slice(a - a0, a - a0 + (b - a))
                ks = _obj_list(A, xp, slice(0, n0), ww, kc)
                sigs = {f"ob{k:03d}": np.asarray(xp[:, k], np.float64) for k in ks}
                if sigs and not (bad and _stems_there(tools, sdir, ci, sigs, n0, R)):
                    out_ = _bandit_chunk(mid, tools, sigs, R, log, keep=os.path.join(sdir, f"{ci:05d}"))
                    for nm, v_ in out_.items():
                        v_ = np.asarray(v_, np.float64)[:n0]
                        k = int(nm[2:])
                        e_sp += float(np.sum(v_[sl] ** 2)); e_all += float(np.sum(xp[sl, k] ** 2))
                        if stw is not None:
                            stw.add(f"{A['names'][k]} — речь, найденная в самом объекте "
                                    f"({BANDIT_MODELS.get(mid, {}).get('title', mid).split(' — ')[0]})", v_[sl])
                done.add(ci)
                _mark_save(mk, done)
                prog(b / total, f"ИИ по объектам {fmt_time(b / 48000)} из {fmt_time(total / 48000)}")
    finally:
        bandit_server_close()
        if stw is not None:
            stw.close()
    return (10 * np.log10(e_sp / e_all) if e_sp > 0 and e_all > 0 else None)


def _render71_chunk(A, xp, a0, n0):
    B = 480
    nb = -(-n0 // B)
    tmid = a0 + np.arange(nb) * B + B / 2
    out = {c: np.zeros(n0) for c in AI_71_CH}
    ix = {c: AO_71.index(c) for c in AI_71_CH}
    for k in range(min(A["nch"], xp.shape[1])):
        x_ = np.asarray(xp[:n0, k], np.float64)
        if k < A["beds"]:
            nm = A["bnames"][k] if k < len(A["bnames"]) else ""
            if nm in AO_BED_TO:
                c_ = AO_BED_TO[nm]
                if c_ in out:
                    out[c_] += x_
            elif nm in BED_POS:
                g_ = ao_pan71(np.array([BED_POS[nm]], float))[0] * AO_RENDER_GAIN
                for c_ in AI_71_CH:
                    if g_[ix[c_]] > 0:
                        out[c_] += x_ * g_[ix[c_]]
            continue
        oid = A["ids"][k] if k < len(A["ids"]) else None
        if oid not in A["mpos"]:
            continue
        sp, pp = A["mpos"][oid]
        pp = np.asarray(pp, np.float64)
        P_ = np.stack([np.interp(tmid, sp, pp[:, j]) for j in range(3)], 1)
        G_ = np.repeat(ao_pan71(P_) * AO_RENDER_GAIN, B, axis=0)[:n0]
        for c_ in AI_71_CH:
            g_ = G_[:, ix[c_]]
            if np.any(g_ > 0):
                out[c_] += x_ * g_
    return out


def ai_71_pending(atmos, work):
    mk = os.path.join(work, "ai_stems", AI_71_MARK)
    if not os.path.isfile(mk):
        return True
    done, bad = _mark_load(mk)
    if bad:
        return True
    try:
        L = int(BANDIT_CHUNK * 48000)
        return any(ci not in done for ci in range(len(range(0, _ai_setup(atmos)["total"], L))))
    except Exception:
        return False


def ai_map_71(atmos, mid, tools, work, R, log, prog):
    A = _ai_setup(atmos)
    total, nch, off = A["total"], A["nch"], A["off"]
    sdir = os.path.join(work, "ai_stems")
    os.makedirs(sdir, exist_ok=True)
    mk = os.path.join(sdir, AI_71_MARK)
    L, P = int(BANDIT_CHUNK * 48000), int(BANDIT_PAD * 48000)
    done, bad = _mark_load(mk)
    e_sp, e_all = 0.0, 0.0
    try:
        with open(A["audio"], "rb") as fh:
            for ci, a in enumerate(range(0, total, L)):
                R.check()
                if ci in done:
                    continue
                b = min(total, a + L)
                a0, b0 = max(0, a - P), min(total, b + P)
                n0 = b0 - a0
                xp = av_read_caf(fh, off, nch, a0, n0)
                sl = slice(a - a0, a - a0 + (b - a))
                ch_ = _render71_chunk(A, xp, a0, n0)
                xp = None
                sigs = {f"e7{c}": v for c, v in ch_.items() if float(np.mean(v ** 2)) >= 1e-12}
                if sigs and not (bad and _stems_there(tools, sdir, ci, sigs, n0, R)):
                    out_ = _bandit_chunk(mid, tools, sigs, R, log, keep=os.path.join(sdir, f"{ci:05d}"))
                    for nm, v_ in out_.items():
                        v_ = np.asarray(v_, np.float64)[:n0]
                        e_sp += float(np.sum(v_[sl] ** 2)); e_all += float(np.sum(sigs[nm][sl] ** 2))
                done.add(ci)
                _mark_save(mk, done)
                prog(b / total, f"ИИ по 7.1 {fmt_time(b / 48000)} из {fmt_time(total / 48000)}")
    finally:
        bandit_server_close()
    return (10 * np.log10(e_sp / e_all) if e_sp > 0 and e_all > 0 else None)


def _x71_proj(A, xp, a0, nb0, tcb_, Wk_, st_):
    N = nb0 * AI_BLK
    EV = []
    for c_ in AI_71_CH:
        v_ = st_(f"e7{c_}")
        if v_ is None:
            v_ = np.zeros(N, np.float32)
        elif len(v_) < N:
            v_ = np.concatenate([np.asarray(v_, np.float32), np.zeros(N - len(v_), np.float32)])
        EV.append(np.asarray(v_[:N], np.float32).reshape(nb0, AI_BLK))
    if not any(np.any(v_) for v_ in EV):
        return {}
    nc = len(AI_71_CH)
    EE = np.zeros((nb0, nc, nc))
    for p_ in range(nc):
        for q_ in range(p_, nc):
            EE[:, p_, q_] = EE[:, q_, p_] = (EV[p_] * EV[q_]).sum(1, dtype=np.float64)
    ix = [AO_71.index(c_) for c_ in AI_71_CH]
    out = {}
    for k in Wk_:
        if k < A["beds"]:
            continue
        oid = A["ids"][k] if k < len(A["ids"]) else None
        if oid not in A["mpos"]:
            continue
        sp_, ps_ = A["mpos"][oid]
        ps_ = np.asarray(ps_, np.float64)[:, :3]
        jq_ = np.clip(np.searchsorted(sp_, a0 + tcb_, side="right") - 1, 0, len(sp_) - 1)
        G8 = ao_pan71(ps_[jq_])[:, ix]
        m_ = (G8 >= AI_X71_G).astype(np.float64)
        xb_ = np.asarray(xp[:N, k], np.float64).reshape(nb0, AI_BLK)
        e_ = (xb_ ** 2).sum(1)
        XE = np.stack([(xb_ * ev_).sum(1) for ev_ in EV], 1) * m_
        EEm = EE * m_[:, :, None] * m_[:, None, :]
        lam_ = 1e-6 * np.trace(EEm, axis1=1, axis2=2)[:, None, None] * np.eye(nc)[None] + 1e-20 * np.eye(nc)[None]
        lam_ = lam_ + (1.0 - m_)[:, :, None] * np.eye(nc)[None]
        Ci = np.linalg.inv(EEm + lam_)
        v_ = np.clip(np.einsum("bi,bij,bj->b", XE, Ci, XE), 0.0, e_)
        out[k] = (v_, e_)
    return out


AI_SPEC_SEG = 20.0


def _box3(g):
    p_ = np.pad(g, 1, mode="edge")
    return (p_[:-2, :-2] + p_[:-2, 1:-1] + p_[:-2, 2:] + p_[1:-1, :-2] + p_[1:-1, 1:-1] + p_[1:-1, 2:] +
            p_[2:, :-2] + p_[2:, 1:-1] + p_[2:, 2:]) / 9.0


def _seg_stft_apply(fn, sigs, n, NP=2048, H=512, seg=AI_SPEC_SEG):
    out = np.zeros(n)
    S, P = int(seg * 48000), 2 * NP
    for a in range(0, n, S):
        b = min(n, a + S)
        a0, b0 = max(0, a - P), min(n, b + P)
        Fs = [_stft(np.asarray(v[a0:b0], np.float64), NP, H) for v in sigs]
        r_ = _istft(fn(Fs), b0 - a0, NP, H)
        out[a:b] = r_[a - a0:a - a0 + (b - a)]
    return out


def _voice_agree(d, k, v):
    def fn(F):
        D, K, V = F
        dd = np.maximum(np.abs(D) ** 2, 1e-20)
        a = np.clip(np.real(K * np.conj(D)) / dd, 0.0, 1.0)
        b = np.clip(np.real(V * np.conj(D)) / dd, 0.0, 1.0)
        return _box3(np.sqrt(a * b)) * D
    return _seg_stft_apply(fn, [d, k, v], len(d))


def ai_map_ru2(atmos, tools, ru_src, ru_idx, pans, delays, work, lanes, R, log, prog, mid):
    A = _ai_setup(atmos)
    total = A["total"]
    sdir = os.path.join(work, "ai_stems")
    mp = os.path.join(work, "ai_map.npz")
    mk = os.path.join(sdir, f"_ru2_{mid}.json")
    L, P = int(BANDIT_CHUNK * 48000), int(BANDIT_PAD * 48000)
    try:
        done = set(json.load(open(mk, encoding="utf-8")))
    except Exception:
        done = set()
    exprs = ["FC"] + [pans[g] for g in lanes[1:]]
    dub = _DubRange(tools["ffmpeg"], ru_src, ru_idx, exprs, delays)
    stw = _StepWav(os.path.join(work, "Шаги ИИ")) if (_StepWav.on(total) and not done) else None
    e_old, e_new = 0.0, 0.0
    try:
        for ci, a in enumerate(range(0, total, L)):
            R.check()
            b = min(total, a + L)
            a0, b0 = max(0, a - P), min(total, b + P)
            n0 = b0 - a0
            dsig = dub.read(a0, b0)
            if ci in done:
                continue
            sigs, pth, cur = {}, {}, {}
            for j, g in enumerate(lanes):
                nm = f"ru{g}"
                p_ = next((os.path.join(sdir, f"{ci:05d}_{nm}{e}") for e in (".flac", ".wav")
                           if os.path.exists(os.path.join(sdir, f"{ci:05d}_{nm}{e}"))), None)
                if p_ is None or float(np.mean(dsig[j] ** 2)) < 1e-10:
                    continue
                pth[nm], cur[nm] = p_, _bandit_load(tools, p_, n0, R)
                sigs[nm] = dsig[j]
            if sigs:
                out_ = _bandit_chunk(mid, tools, sigs, R, log)
                z = _npz_read(mp)
                nbm = z["E"].shape[1]
                sl = slice(a - a0, a - a0 + (b - a))
                for nm, v_ in out_.items():
                    if nm not in cur:
                        continue
                    v_ = np.asarray(v_, np.float64)[:n0]
                    if len(v_) < n0:
                        v_ = np.concatenate([v_, np.zeros(n0 - len(v_))])
                    j = lanes.index(nm[2:])
                    new = _voice_agree(np.asarray(sigs[nm], np.float64), cur[nm], v_)
                    if stw is not None:
                        stw.add(f"{nm[2:]} — русская речь (основная модель)", cur[nm][sl])
                        stw.add(f"{nm[2:]} — русская речь по двум моделям", new[sl])
                    e_old += float(np.sum(cur[nm][sl] ** 2)); e_new += float(np.sum(new[sl] ** 2))
                    _stem_write(pth[nm], new, tools["ffmpeg"])
                    z["Ds"][j] = np.maximum(z["Ds"][j] + _blk_energy(new[sl], a, nbm)
                                            - _blk_energy(cur[nm][sl], a, nbm), 0.0)
                tmp = mp + ".tmp.npz"
                np.savez(tmp, **z)
                _replace_retry(tmp, mp)
            done.add(ci)
            _mark_save(mk, done)
            prog(b / total, f"русская речь второй моделью {fmt_time(b / 48000)} из {fmt_time(total / 48000)}")
    finally:
        dub.close()
        bandit_server_close()
        if stw is not None:
            stw.close()
    return (10 * np.log10(max(e_new, 1e-30) / e_old) if e_old > 0 else None)


def ai_map_full(atmos, mid, tools, work, lanes, R, log, prog):
    A = _ai_setup(atmos)
    total, nch, off, kc = A["total"], A["nch"], A["off"], A["kc"]
    sdir = os.path.join(work, "ai_stems")
    mp = os.path.join(work, "ai_map.npz")
    mk = os.path.join(sdir, f"_full_{mid}.json")
    L, P = int(BANDIT_CHUNK * 48000), int(BANDIT_PAD * 48000)
    try:
        done = set(json.load(open(mk, encoding="utf-8")))
    except Exception:
        done = set()
    chunks = list(enumerate(range(0, total, L)))
    title = BANDIT_MODELS[mid]["title"].split(" — ")[0]
    added = [0.0, 0.0]
    gst = {}
    try:
        with np.load(mp) as z0_:
            ru_on = ai_ru_near(z0_)
    except Exception:
        ru_on = None
    t0 = time.time()
    stw = _StepWav(os.path.join(work, "Шаги ИИ")) if (_StepWav.on(total) and not done) else None
    try:
        with open(A["audio"], "rb") as fh:
            for ci, a in chunks:
                R.check()
                if ci in done:
                    continue
                b = min(total, a + L)
                a0, b0 = max(0, a - P), min(total, b + P)
                n0 = b0 - a0
                xp = av_read_caf(fh, off, nch, a0, n0)
                ln, ww, _ = _ai_lanes(A, xp, a0, n0, lanes)
                sigs, cur, inp, pth = {}, {}, {}, {}
                obn_ = ([f"ob{k:03d}" for k in _obj_list(A, xp, slice(0, n0), ww, kc)] if ai_by_obj(work) else [])
                for nm in _refind_names(lanes, ww, kc) + obn_:
                    p_ = next((os.path.join(sdir, f"{ci:05d}_{nm}{e}") for e in (".flac", ".wav")
                               if os.path.exists(os.path.join(sdir, f"{ci:05d}_{nm}{e}"))), None)
                    if p_ is None:
                        continue
                    i_ = ln.get(nm[2:]) if nm.startswith("en") else xp[:, int(nm[2:])]
                    if i_ is None or float(np.mean(np.asarray(i_) ** 2)) < 1e-10:
                        continue
                    c_ = _bandit_load(tools, p_, n0, R)
                    pth[nm], cur[nm], inp[nm] = p_, c_, np.asarray(i_, np.float64)
                    sigs[nm] = inp[nm] - c_
                if sigs:
                    ex_ = _bandit_chunk(mid, tools, sigs, R, log)
                    z = _npz_read(mp)
                    nbm = z["E"].shape[1]
                    sl = slice(a - a0, a - a0 + (b - a))
                    for nm, e_ in ex_.items():
                        e_ = np.asarray(e_, np.float64)[:n0]
                        if len(e_) < n0:
                            e_ = np.concatenate([e_, np.zeros(n0 - len(e_))])
                        raw_ = e_
                        e_, st_ = _gate_found(e_, inp[nm], cur[nm], a0, ru_on)
                        _gate_add(gst, st_)
                        if stw is not None:
                            ln_ = _steps_lane_name(nm, A.get("names"))
                            stw.add(f"{ln_} — 0 звук места", inp[nm][sl])
                            stw.add(f"{ln_} — речь до {title}", cur[nm][sl])
                            stw.add(f"{ln_} — {title} нашла", raw_[sl])
                            stw.add(f"{ln_} — {title} принято", e_[sl])
                        if float(np.sum(e_ ** 2)) <= 1e-9:
                            continue
                        new = cur[nm] + e_
                        _stem_write(pth[nm], new, tools["ffmpeg"])
                        added[0] += float(np.sum(e_[sl] ** 2)); added[1] += float(np.sum(inp[nm][sl] ** 2))
                        if nm.startswith("en") and nm[2:] in lanes:
                            j = lanes.index(nm[2:])
                            z["Es"][j] += _blk_energy(new[sl], a, nbm) - _blk_energy(cur[nm][sl], a, nbm)
                    tmp = mp + ".tmp.npz"
                    np.savez(tmp, **z)
                    _replace_retry(tmp, mp)
                done.add(ci)
                _mark_save(mk, done)
                el = time.time() - t0
                prog(b / total, f"{title}: полный проход {fmt_time(b / 48000)} из {fmt_time(total / 48000)}")
    finally:
        bandit_server_close()
        if stw is not None:
            stw.close()
    db = 10 * np.log10(added[0] / added[1]) if added[0] > 0 and added[1] > 0 else None
    return db, gst


AI_VOICE_FLAG = "ai_voice.flag"








AI_POOR_VUP = 6.0


def ai_poor(work):
    try:
        with open(os.path.join(work, "atmosdub_state.json"), encoding="utf-8") as f_:
            v_ = json.load(f_).get("ru_poor")

        return bool(v_.get("poor")) and v_.get("user") != "asis" if isinstance(v_, dict) else bool(v_)
    except Exception:
        return False


def ai_voice_mode(mp):
    try:
        return os.path.exists(os.path.join(os.path.dirname(os.path.abspath(mp)), AI_VOICE_FLAG))
    except Exception:
        return False


AI_MAP_KEY = "ai_map_key.json"
AI_EDITS = "ai_edits.json"


def file_fp(p):
    try:
        import hashlib
        n, h = os.path.getsize(p), hashlib.sha1()
        with open(p, "rb") as f:
            for k in (1, 2, 3):
                f.seek(n * k // 4)
                h.update(f.read(min(65536, n // 4)))
        return [n, h.hexdigest()[:16]]
    except Exception:
        return None


def ai_map_key_make(en_src, en_idx, ru_src, ru_idx, delays, lanes, pans):
    def f_(p):
        try:
            return [os.path.basename(p), os.path.getsize(p)]
        except Exception:
            return [os.path.basename(str(p)), None]
    return {"en": f_(en_src), "en_idx": en_idx, "ru": f_(ru_src), "ru_idx": ru_idx,
            "delays": [[int(a), int(b)] for a, b in (delays or [])], "lanes": list(lanes),
            "delays_x": [[float(a), int(b)] for a, b in (delays or [])],
            "pans": {k: str(v) for k, v in sorted((pans or {}).items())}, "ru_fp": file_fp(ru_src)}


def _ru_up_same(a, b):
    if a == b:
        return True
    if not (isinstance(a, dict) and isinstance(b, dict)) or a.get("af") != b.get("af"):
        return False
    if a.get("gain") is not None and b.get("gain") is not None and abs(float(a["gain"]) - float(b["gain"])) <= 1e-4:
        return True
    fa, fb = a.get("fp") or [], b.get("fp") or []
    return bool(fa) and len(fa) == len(fb) and all(
        len(x) == len(y) and all(abs(float(u) - float(v)) <= 0.1 for u, v in zip(x, y)) for x, y in zip(fa, fb))


AI_MAP_DTOL = (240, 3.0)


def _map_delays(old, key):
    do, dn = old.get("delays") or [], key.get("delays_x") or key.get("delays") or []
    dx = old.get("delays_x") or []
    dx = dx if len(dx) == len(do) else None
    if not do or len(do) != len(dn):
        return None
    out = []
    for i, (o, n) in enumerate(zip(dx or do, dn)):
        if abs(o[0] - n[0]) > AI_MAP_DTOL[1] or abs(o[1] - n[1]) > AI_MAP_DTOL[0]:
            return None
        out.append([float(o[0]) if dx or not i else min(o[0] + 0.999, max(float(o[0]), float(n[0]))), int(o[1])])
    return out


def ai_edits_backup(work, log=None):
    p = os.path.join(work, AI_EDITS)
    def rd(f):
        try:
            with open(f, encoding="utf-8") as fh:
                e = json.load(fh)
            return [x for x in e if isinstance(x, dict)] if isinstance(e, list) else []
        except Exception:
            return []
    new = rd(p)
    hand = [x for x in new if not x.get("auto")]
    if not new or (not hand and rd(p + ".bak")):
        return
    try:
        shutil.copyfile(p, p + ".bak.tmp")
        os.replace(p + ".bak.tmp", p + ".bak")
        if log and hand:
            log(f"  Прежние правки плана ИИ ({len(hand)}) сохранены в рабочей папке: {AI_EDITS}.bak")
    except Exception as ex:
        if log:
            log(f"  ! Копия правок плана не записалась: {ex}")


def ai_map_reuse(work, key, log=None):
    ok = _ai_map_same(work, key, log)
    if not ok:
        ai_edits_backup(work, log)
    return ok


def _ai_map_same(work, key, log=None):
    mp = os.path.join(work, "ai_map.npz")
    sd = os.path.join(work, "ai_stems")
    if not (os.path.isfile(mp) and os.path.isdir(sd)):
        return False
    kp = os.path.join(work, AI_MAP_KEY)
    try:
        old = json.load(open(kp, encoding="utf-8")) if os.path.isfile(kp) else None
    except Exception:
        old = None
    if old is not None:
        diff_ = [k for k in ("en", "en_idx", "ru", "ru_idx", "lanes", "pans") if old.get(k) != key.get(k)]
        fa_, fb_ = old.get("ru_fp"), key.get("ru_fp")
        if fa_ and fb_ and fa_[0] == (old.get("ru") or [None, None])[1] and fa_ != fb_ and "ru" not in diff_:
            diff_.append("ru")
        if not _ru_up_same(old.get("ru_up"), key.get("ru_up")):
            diff_.append("ru_up")
        same = not diff_
        if "model" in key:
            same = same and (old.get("model") or "kim") == key["model"]
        dk = _map_delays(old, key)
        if same and dk:
            key["delays_x"], key["delays"] = dk, [[int(a), int(b)] for a, b in dk]
        same = same and dk is not None
        if not same and log:
            if old.get("model", "kim") != key.get("model", "kim") and "model" in key:
                diff_.append("model")
            if dk is None:
                diff_.append("delays")
            log("  Разметка ИИ в рабочей папке относится к другому фильму, дорожкам, сдвигу, основной модели или "
                "раскладке стерео озвучки — разметка заново (не совпало: " + ", ".join(diff_) + ")")
            if "ru_up" in diff_:
                log(f"    раскладка там: {json.dumps(old.get('ru_up'), ensure_ascii=False)[:600]}")
                log(f"    раскладка здесь: {json.dumps(key.get('ru_up'), ensure_ascii=False)[:600]}")
        return same
    try:
        z = _npz_read(mp)
        ok = "cdone" in z and bool(np.all(z["cdone"][:-1])) and z["E"].shape[0] == len(key.get("lanes") or [])
    except Exception:
        ok = False
    return ok


def ai_map_key_save(work, key):
    try:
        with open(os.path.join(work, AI_MAP_KEY), "w", encoding="utf-8") as f:
            json.dump(key, f, ensure_ascii=False)
    except Exception:
        pass


AI_PLAN_LAYERS = {"en": True, "ru": True, "risk": True, "fc": True, "hatch": True, "edits": True, "marks": True}
AI_RISK_DB = -3.0


def ai_risk_map(mp, lanes):
    z = _npz_read(mp)
    E, Es = np.asarray(z["E"], np.float64), np.asarray(z["Es"], np.float64)
    live = 1e-6 * AI_BLK
    bg = np.maximum(E - Es, 1e-20)
    r = np.where(Es > live, 10 * np.log10(bg / np.maximum(Es, 1e-20)), -99.0)
    j = np.argmax(Es, 0)
    return r[j, np.arange(r.shape[1])], j

AI_OBJLEV = "ai_objlev.npz"


def ai_obj_levels(atmos, work, nb, prog=lambda f: None, stop=lambda: False):
    A = _ai_setup(atmos)
    nch, total, off = A["nch"], A["total"], A["off"]
    E = None
    try:
        z = _npz_read(os.path.join(work, "ai_map.npz"))
        if "O" in z and "odone" in z and bool(np.all(z["odone"][:-1] | ~z["cdone"][:-1])) \
                and bool(np.any(z["odone"])) and z["O"].shape[0] == nch:
            E = np.asarray(z["O"], np.float64)
    except Exception:
        E = None
    cp = os.path.join(work, AI_OBJLEV)
    if E is None:
        try:
            key = np.array([nch, total, int(os.path.getmtime(A["audio"]))], np.int64)
            if os.path.isfile(cp):
                z = _npz_read(cp)
                if np.array_equal(z["key"], key) and z["E"].shape[0] == nch:
                    E = np.asarray(z["E"], np.float64)
        except Exception:
            pass
    if E is None:
        nb_ = total // AI_BLK + 1
        E = np.zeros((nch, nb_))
        L = 20 * 48000
        with open(A["audio"], "rb") as fh:
            for a in range(0, total, L):
                if stop():
                    return None
                n = min(L, total - a)
                xp = av_read_caf(fh, off, nch, a, n)
                for k in range(nch):
                    E[k] += _blk_energy(xp[:, k], a, nb_)
                prog(min(1.0, (a + n) / total))
        try:
            _savez_safe(cp, E=E.astype(np.float32),
                        key=np.array([nch, total, int(os.path.getmtime(A["audio"]))], np.int64))
        except Exception:
            pass
    if E.shape[1] < nb:
        E = np.concatenate([E, np.zeros((nch, nb - E.shape[1]))], 1)
    db = 10 * np.log10(np.maximum(E[:, :nb] / AI_BLK, 1e-12))
    return list(A["names"]), db


def ai_edit_dead(e):
    return "str" in e or "fix" in e


def ai_obj_edits(edits):
    return [e for e in edits or [] if e.get("lane") == "obj" and "obj" in e and not ai_edit_dead(e)]


def ai_edits_load(work):
    try:
        e = json.load(open(os.path.join(work, AI_EDITS), encoding="utf-8"))
        e = [x for x in e if isinstance(x, dict) and "lane" in x]
        e = [x for x in e if not (x.get("lane") == "warp" and x.get("auto"))]
        e = [x for x in e if not ai_edit_dead(x)]
        return e
    except Exception:
        return []


def _json_put(p, d):
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    for k in range(10):
        try:
            os.replace(p + ".tmp", p)
            return
        except PermissionError:
            if k == 9:
                raise
            time.sleep(0.03)


def ai_edits_save(work, edits):
    p = os.path.join(work, AI_EDITS)
    try:
        if edits:
            _json_put(p, edits)
        elif os.path.exists(p):
            os.remove(p)
        return True
    except Exception as ex:
        act_log("план ИИ", f"правки не записались: {ex}")
        return False


AI_EDITS_OPEN = "ai_edits_open.json"
AI_MAP_LOCK = threading.Lock()


def ai_edits_open_save(work, spots):
    try:
        _json_put(os.path.join(work, AI_EDITS_OPEN),
                  {"spots": [[s_.get("t0"), s_.get("t1"), s_.get("fix")] for s_ in spots or []]})
        return True
    except Exception as ex:
        act_log("план ИИ", f"отметка правок не записалась: {ex}")
        return False


def ai_edits_open_load(work):
    p = os.path.join(work, AI_EDITS_OPEN)
    if not os.path.isfile(p):
        return None
    try:
        d = json.load(open(p, encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def ai_edits_open_clear(work):
    try:
        os.remove(os.path.join(work, AI_EDITS_OPEN))
    except OSError:
        pass


def ai_edits_apply(act, lanes, edits):
    act = act.copy()
    nb = act.shape[1]
    for e in edits or []:
        if e.get("lane") not in lanes or "a" not in e:
            continue
        i, j = max(0, int(float(e["t0"]) * 2)), min(nb, int(np.ceil(float(e["t1"]) * 2)))
        if j > i:
            act[lanes.index(e["lane"])][i:j] = {1: AI_SWAP, 2: AI_DUB}.get(int(e.get("a", 0)), AI_KEEP)
    return act


def ai_edits_gain(lanes, nb, edits):
    G = np.zeros((len(lanes), nb))
    for e in edits or []:
        if e.get("lane") not in lanes or "gain" not in e:
            continue
        i, j = max(0, int(float(e["t0"]) * 2)), min(nb, int(np.ceil(float(e["t1"]) * 2)))
        if j > i:
            G[lanes.index(e["lane"])][i:j] = float(e["gain"])
    return G


AI_CEN_DUB_COV = 0.1
AI_MUTE_DB = -60.0
AI_SHIFT_MAX = 1000


def ai_edits_shift(lanes, nb, edits):
    G = np.zeros((len(lanes), nb))
    for e in edits or []:
        if e.get("lane") not in lanes or "shift" not in e:
            continue
        i, j = max(0, int(float(e["t0"]) * 2)), min(nb, int(np.ceil(float(e["t1"]) * 2)))
        if j > i:
            G[lanes.index(e["lane"])][i:j] = float(np.clip(float(e["shift"]), -AI_SHIFT_MAX, AI_SHIFT_MAX))
    return G


def _shift_mix(full, off, n, sh):
    out = full[off:off + n].astype(np.float64, copy=True)
    vals = np.unique(sh[sh != 0])
    if not len(vals):
        return out
    pos = np.arange(off, off + n)
    k_ = np.ones(480) / 480.0
    for v in vals:
        m = np.convolve((sh == v).astype(np.float64), k_, "same")
        src = full[np.clip(pos - int(v), 0, len(full) - 1)]
        out = out * (1 - m) + src * m
    return out


def ai_fix_all(spots, nb, lanes, edits):
    f = ai_fix_arrays(spots, nb)
    G = ai_edits_gain(lanes, nb, edits)
    if np.any(G):
        f["vup_l"] = G
    SH = ai_edits_shift(lanes, nb, edits)
    if np.any(SH):
        f["shift_l"] = SH
    oe = ai_obj_edits(edits)
    if oe:
        f["obj"] = oe
    we = [e for e in edits or [] if e.get("lane") == "warp" and all(k in e for k in ("r0", "r1", "e0", "e1"))]
    if we:
        f["warp"] = we
    return f


AI_FC_WIN = 8
AI_FC_DB = 6.0


def _fc_parts(z, j, act_j, G):
    E, Es, D, Ds = (z[k][j].astype(np.float64) for k in ("E", "Es", "D", "Ds"))
    sw = act_j == AI_SWAP
    k_ = np.ones(AI_FC_WIN)
    cv = lambda x: np.convolve(x, k_, "same")
    return sw, cv(Ds * G * sw), cv(np.maximum(E - Es, 0)), cv(Ds), cv(np.maximum(D - Ds, 0))


_TFN, _TFH = 2048, 512


def _tf_an(v):
    v = np.asarray(v, np.float64)
    n = len(v)
    nf = max(1, -(-(n + _TFN) // _TFH))
    pad = np.zeros(nf * _TFH + _TFN)
    pad[_TFN // 2:_TFN // 2 + n] = v
    w = np.hanning(_TFN)
    idx = np.arange(nf)[:, None] * _TFH + np.arange(_TFN)[None, :]
    return np.fft.rfft(pad[idx] * w, axis=1), n


def _tf_syn(S, n):
    nf = S.shape[0]
    w = np.hanning(_TFN)
    fr = np.fft.irfft(S, _TFN, axis=1) * w
    out = np.zeros(nf * _TFH + _TFN)
    nrm = np.zeros_like(out)
    for i in range(nf):
        out[i * _TFH:i * _TFH + _TFN] += fr[i]
        nrm[i * _TFH:i * _TFH + _TFN] += w * w
    out /= np.maximum(nrm, 1e-8)
    return out[_TFN // 2:_TFN // 2 + n]


def _tf_smooth(P, t=1, f=2):
    c = np.cumsum(np.pad(P, ((t + 1, t), (0, 0)), mode="edge"), axis=0)
    P = c[2 * t + 1:] - c[:-(2 * t + 1)]
    c = np.cumsum(np.pad(P, ((0, 0), (f + 1, f)), mode="edge"), axis=1)
    return c[:, 2 * f + 1:] - c[:, :-(2 * f + 1)]


def _tf_mix(xo, vk, rst, K, tail, seg=48000 * 20, mar=16384):
    n = len(xo)
    out = np.zeros(n)
    e_m = e_a = 0.0
    for s0 in range(0, n, seg):
        s1 = min(n, s0 + seg)
        b0, b1 = max(0, s0 - mar), min(n, s1 + mar)
        SX, nn = _tf_an(xo[b0:b1])
        SV, _ = _tf_an(vk[b0:b1])
        pv = _tf_smooth((np.abs(SV) ** 2).astype(np.float32))
        SV = None
        ax = (np.abs(SX) ** 2).astype(np.float32)
        mk = np.clip(K * pv / (_tf_smooth(ax) + 1e-20), 0.0, 1.0).astype(np.float32)
        pv = None
        for q in range(1, int(tail) + 1):
            mk[q:] = np.maximum(mk[q:], mk[:-q] * (1 - q / (tail + 1)))
        f0, f1 = (s0 - b0) // _TFH, -(-(s1 - b0) // _TFH)
        e_m += float(np.sum((mk * ax)[f0:f1]))
        e_a += float(np.sum(ax[f0:f1]))
        ax = None
        SR, _ = _tf_an(rst[b0:b1])
        y = _tf_syn((1 - mk) * SX + mk * SR, nn)
        out[s0:s1] = y[s0 - b0:s1 - b0]
        SX = SR = mk = y = None
    return out, e_m, e_a


def ai_forecast(mp, lanes, act, gdb=None, gain_db=0.0):
    z = _npz_read(mp)
    live = 1e-6 * AI_BLK
    tot, d, med = {}, np.zeros(z["E"].shape), {}
    for j, g in enumerate(lanes):
        G = 10 ** ((gain_db + (gdb[j] if gdb is not None else 0.0)) / 10)
        E, Es, D, Ds = (z[k][j].astype(np.float64) for k in ("E", "Es", "D", "Ds"))
        R = E.copy()
        sw = act[j] == AI_SWAP
        R[sw] = np.maximum(E[sw] - Es[sw], 0) + (Ds * G)[sw]
        du = act[j] == AI_DUB
        R[du] = (D * G)[du]
        tot[g] = float(10 * np.log10(max(R.sum(), 1e-30) / max(E.sum(), 1e-30)))
        sw_, vr, br, vd, bd = _fc_parts(z, j, act[j], G)
        n8 = AI_FC_WIN * live
        ok = sw_ & (vd > n8) & (vr > n8 * 0.1) & (bd > n8 * 0.1) & (br > n8 * 0.1)
        d[j][ok] = 10 * np.log10((vr[ok] / br[ok]) / (vd[ok] / bd[ok]))
        med[g] = float(np.median(d[j][ok])) if np.any(ok) else None
    return tot, d, med


def ai_match_gain(mp, lanes, act, lane, t0, t1, gain_db=0.0):
    z = _npz_read(mp)
    j = lanes.index(lane)
    nb = z["E"].shape[1]
    i, k = max(0, int(t0 * 2)), min(nb, int(np.ceil(t1 * 2)))
    m = act[j][i:k] == AI_SWAP
    E, Es, D, Ds = (z[x][j][i:k][m].astype(np.float64) for x in ("E", "Es", "D", "Ds"))
    br, bd = float(np.maximum(E - Es, 0).sum()), float(np.maximum(D - Ds, 0).sum())
    if Ds.sum() < 1e-6 * AI_BLK or br < 1e-7 * AI_BLK or bd < 1e-7 * AI_BLK:
        return None
    g = 10 * np.log10(br / bd) - (gain_db or 0.0)
    return float(np.clip(round(g * 2) / 2, -12.0, 6.0))


QA_LISTEN = "qa_listen.json"


def qa_rows_ai(rows, work, lanes, W=5.0, rel_db=-25.0):
    try:
        if "C" not in (lanes or []):
            return rows, 0
        z = _npz_read(os.path.join(work, "ai_map.npz"))
        j = list(lanes).index("C")
        E, Es, D, Ds = (np.asarray(z[k][j], np.float64) for k in ("E", "Es", "D", "Ds"))
    except Exception:
        return rows, 0
    k_ = 10 ** (rel_db / 10)
    sp = (Es > E * k_) & (E > 1e-12) | (Ds > D * k_) & (D > 1e-12)
    bs = AI_BLK / 48000
    out, n_ = [], 0
    for r in rows:
        i0 = max(0, int(float(r[0]) / bs)); i1 = min(len(sp), int(math.ceil((float(r[0]) + W) / bs)))
        if i1 > i0 and not sp[i0:i1].any():
            n_ += 1
            continue
        out.append(r)
    return out, n_


def qa_listen_load(work):
    try:
        d = json.load(open(os.path.join(work, QA_LISTEN), encoding="utf-8"))
        return d.get("src"), sorted([x for x in d.get("spots", []) if "t" in x], key=lambda x: x["t"])
    except Exception:
        return None, []


def ai_edits_text(edits):
    return [t_ + (" (сама программа)" if e.get("auto") else "") for t_, e in zip(_edits_text0(edits), edits or [])]


def _edits_text0(edits):
    nm = {"C": "центр"}
    return [f"{fmt_time(float(e['t0']))[:-3]}–{fmt_time(float(e['t1']))[:-3]} русское слово → по английскому "
            f"({(int(e['e1']) - int(e['e0'])) / max(1, int(e['r1']) - int(e['r0'])):.2f}×)"
            if e.get("lane") == "warp" else
            f"{fmt_time(float(e['t0']))[:-3]}–{fmt_time(float(e['t1']))[:-3]} "
            f"{e.get('name') or ('канал ' + str(int(e['obj']) + 1))} → "
            + (f"весь звук {float(e['gain']):+g} дБ" if "gain" in e else
               f"русский голос {float(e['rgain']):+g} дБ" if "rgain" in e else "оригинал")
            if e.get("lane") == "obj" else
            f"{fmt_time(float(e['t0']))[:-3]}–{fmt_time(float(e['t1']))[:-3]} {nm.get(e['lane'], e['lane'])} → "
            + (("голос убран без замены" if float(e["gain"]) <= AI_MUTE_DB + 1 else f"голос {float(e['gain']):+g} дБ")
               if "gain" in e else
               ((f"голос позже на {float(e['shift']):g} мс" if float(e["shift"]) > 0 else
                 f"голос раньше на {-float(e['shift']):g} мс" if float(e["shift"]) < 0 else "голос без сдвига")
                if "shift" in e else
                {1: "замена речи", 2: "из озвучки целиком"}.get(int(e.get("a", 0)), "оригинал")))
            for e in edits or []]


AI_MIX_DIFF_DB = -8.0


def ai_mix_diff(mp, lanes):
    z = _npz_read(mp)
    E, Es, D, Ds, X = (z[k] for k in ("E", "Es", "D", "Ds", "X"))
    B = AI_BLK
    live = 1e-6 * B
    out = {}
    for j, g in enumerate(lanes):
        sp_ = ((Es[j] > 10 ** -5.5 * B) & (Es[j] > E[j] * 10 ** -2.5)) | \
              ((Ds[j] > 10 ** -5.5 * B) & (Ds[j] > D[j] * 10 ** -2.5))
        sp2 = sp_.copy(); sp2[1:] |= sp_[:-1]; sp2[:-1] |= sp_[1:]; sp2[2:] |= sp_[:-2]; sp2[:-2] |= sp_[2:]
        lv = (E[j] > live) & (D[j] > live)
        m_ = lv & ~sp2
        xr_ = 10 * np.log10(np.maximum(X[j], 1e-30) / np.maximum(np.maximum(E[j], D[j]), 1e-30))
        if np.count_nonzero(m_) >= 40:
            out[g] = float(np.median(xr_[m_]))
        elif np.count_nonzero(lv) >= 20:
            out[g] = float(np.percentile(xr_[lv], 25))
        else:
            out[g] = None
    return out


AI_SIDE_OWN = (-45.0, -6.0, 0.5)
AI_SIDE_PRE, AI_SIDE_POST = 1, 1
AI_SPEECH_ONLY = True


def ai_speech_only_lanes(mp, lanes):
    if AI_SPEECH_ONLY or ai_voice_mode(mp):
        return set(lanes)
    try:
        md = ai_mix_diff(mp, lanes)
    except Exception:
        return set()
    return {g for g, v in md.items() if v is not None and v > AI_MIX_DIFF_DB}


def ai_plan(mp, lanes, echo_dub=False):
    with np.load(mp) as z_:
        z = {k: z_[k] for k in z_.files}
    E, Es, D, Ds, X, S = (z[k] for k in ("E", "Es", "D", "Ds", "X", "S"))
    B = AI_BLK
    live = 1e-6 * B
    so = ai_speech_only_lanes(mp, lanes)

    voice = ai_voice_mode(mp)

    def speech_only(j):
        ru_ = (Ds[j] > 10 ** -5.5 * B) & (Ds[j] > D[j] * 10 ** -2.5)
        en_ = (Es[j] > 10 ** -5.5 * B) & (Es[j] > E[j] * 10 ** -2.5)
        sp_ = ru_ if voice else (ru_ | en_)
        a_ = np.where(sp_, AI_SWAP, AI_KEEP).astype(np.int8)
        fill = np.zeros(len(a_), bool); fill[1:-1] = (a_[:-2] == AI_SWAP) & (a_[2:] == AI_SWAP)
        a_[fill] = AI_SWAP
        return a_

    def present(sp, al):
        return (sp > 10 ** -5.5 * B) & (sp > al * 10 ** -2.5)
    act = np.zeros(E.shape, np.int8)
    uns = np.zeros(E.shape, bool)
    for j, g in enumerate(lanes):
        if g in so:
            act[j] = speech_only(j)
            if g == "C" and not voice:
                xr_ = 10 * np.log10(np.maximum(X[j], 1e-30) / np.maximum(np.maximum(E[j], D[j]), 1e-30))
                cv_ = (Es[j] + Ds[j]) / np.maximum(X[j], 1e-20)
                m_ = (act[j] == AI_SWAP) & (xr_ > -3) & (cv_ < AI_CEN_DUB_COV) & (E[j] > live)
                if "SV" in z and z["SV"].shape == E.shape:
                    m_ &= ~z["SV"][j].astype(bool)
                ext_ = m_.copy(); ext_[1:] |= m_[:-1]; ext_[:-1] |= m_[1:]
                if "SV" in z and z["SV"].shape == E.shape:
                    ext_ &= ~z["SV"][j].astype(bool)
                act[j][ext_ & (xr_ > -3)] = AI_DUB
                act[j][m_] = AI_DUB
            continue
        lv = (E[j] > live) | (D[j] > live)
        xr = 10 * np.log10(np.maximum(X[j], 1e-30) / np.maximum(np.maximum(E[j], D[j]), 1e-30))
        differ = lv & ((xr > -3) | ((xr > -6) & (S[j] < 0.5)))
        enS, ruS = present(Es[j], E[j]), present(Ds[j], D[j])
        cov = (Es[j] + Ds[j]) / np.maximum(X[j], 1e-20)
        a_ = np.zeros(len(E[j]), np.int8)
        sp_any = enS | ruS
        a_[differ & sp_any] = AI_SWAP
        a_[differ & sp_any & (cov < 0.3)] = AI_DUB
        a_[differ & enS & ~ruS] = AI_DUB
        if g != "C":
            dom = differ & enS & ruS & (Es[j] > E[j] * 10 ** -0.6)
            a_[dom] = AI_DUB
        nos = differ & ~sp_any
        uns[j] = nos if g == "C" else np.zeros_like(nos)
        if g == "C":
            a_[nos] = AI_DUB
        for v in (AI_SWAP, AI_DUB):
            m_ = a_ == v
            fill = np.zeros_like(m_); fill[1:-1] = m_[:-2] & m_[2:] & ~m_[1:-1]
            a_[fill] = v
        m2 = a_ == AI_DUB
        ext = m2.copy(); ext[1:] |= m2[:-1]; ext[:-1] |= m2[1:]
        a_[ext] = AI_DUB
        act[j] = a_
    if "SV" in z and z["SV"].shape == act.shape:
        act[z["SV"].astype(bool)] = AI_KEEP
    if "C" in lanes and not voice:
        jc_ = lanes.index("C")
        cS = (act[jc_] == AI_SWAP) & ((Es[jc_] > E[jc_] * 10 ** -1.5) | (Ds[jc_] > D[jc_] * 10 ** -1.5))
        near = cS.copy()
        try:
            with open(os.path.join(os.path.dirname(mp), AI_MAP_KEY), encoding="utf-8") as f_:
                up_ = bool(json.load(f_).get("ru_up"))
        except Exception:
            up_ = False
        for s_ in range(1, AI_SIDE_POST + 1):
            near[s_:] |= cS[:-s_]
        for s_ in range(1, AI_SIDE_PRE + 1):
            near[:-s_] |= cS[s_:]
        if AI_SIDE_OWN is not None and not up_:
            o0_, o1_, o2_ = AI_SIDE_OWN
            own_ = np.zeros(len(near), bool)
            for j, g in enumerate(lanes):
                if g == "C" or g not in so:
                    continue
                cr_ = (E[j] + D[j] - X[j]) / (2 * np.sqrt(E[j] * D[j]) + 1e-20)
                own_ |= ((act[j] == AI_SWAP) & (Es[j] > 10 ** (o0_ / 10) * B) & (Es[j] > E[j] * 10 ** (o1_ / 10))
                         & (cr_ < o2_))
            near |= own_
            near[1:] |= own_[:-1]
            near[:-1] |= own_[1:]
        for j, g in enumerate(lanes):
            if g == "C" or g not in so:
                continue
            act[j][(act[j] == AI_SWAP) & ~near] = AI_KEEP
    if echo_dub and "C" in lanes:
        c_ch = act[lanes.index("C")] != AI_KEEP
        c_ch2 = c_ch.copy(); c_ch2[1:] |= c_ch[:-1]; c_ch2[2:] |= c_ch[:-2]
        for j, g in enumerate(lanes):
            if g == "C" or g in so:
                continue
            xr = 10 * np.log10(np.maximum(X[j], 1e-30) / np.maximum(np.maximum(E[j], D[j]), 1e-30))
            lv = (E[j] > live) | (D[j] > live)
            m_ = c_ch2 & lv & (xr > -6) & (act[j] == AI_KEEP)
            act[j][m_] = AI_DUB
    ln_ = ai_lone_voice(mp, lanes)
    if ln_ is not None and len(ln_) == act.shape[1]:
        act[:, ln_] = AI_KEEP
    return act, uns


def ai_duck(mp, lanes, act):
    z = _npz_read(mp)
    E, D = z["E"], z["D"]
    G = np.zeros(E.shape)
    if "C" not in lanes or ai_voice_mode(mp):
        return G
    so = ai_speech_only_lanes(mp, lanes)
    c_ch = act[lanes.index("C")] != AI_KEEP
    c2 = c_ch.copy(); c2[1:] |= c_ch[:-1]; c2[:-1] |= c_ch[1:]
    live = 1e-6 * AI_BLK
    for j, g in enumerate(lanes):
        if g == "C" or g in so:
            continue
        d_ = 10 * np.log10(np.maximum(D[j], 1e-30) / np.maximum(E[j], 1e-30))
        base_m = (~c_ch) & (E[j] > live) & (D[j] > live)
        base = float(np.median(d_[base_m])) if np.count_nonzero(base_m) > 20 else float(np.median(d_[(E[j] > live)
                                                                                                 & (D[j] > live)]))
        d_ = d_ - base
        m_ = c2 & (E[j] > live) & (d_ < -3)
        gj = np.where(m_, np.clip(d_, -15, 0), 0.0)
        gs = gj.copy(); gs[1:] = np.minimum(gs[1:], gj[:-1]); gs[:-1] = np.minimum(gs[:-1], gj[1:])
        G[j] = np.where(c2, gs, 0.0)
    return G


AI_FIX = {"keep": "оставить как есть", "cdub": "центр из дубляжа", "vup": "русская речь громче (+3 дБ)"}


def ai_spots_norm(spots):
    out = []
    for sp in spots or []:
        sp = dict(sp)
        if sp.get("fix") not in AI_FIX:
            sp["fix"] = "keep"
        out.append(sp)
    return out


def ai_check(mp, lanes, act, G):
    if ai_voice_mode(mp):
        return []
    z = _npz_read(mp)
    E, Es, D, Ds, X = (z[k] for k in ("E", "Es", "D", "Ds", "X"))
    nb = E.shape[1]
    live = 1e-6 * AI_BLK
    db = lambda v: 10 * np.log10(np.maximum(v, 1e-30))
    sev = {}
    if "C" in lanes:
        jc = lanes.index("C")
        so = ai_speech_only_lanes(mp, lanes)
        side = [j for j, g in enumerate(lanes) if g != "C"]
        cch = act[jc] != AI_KEEP
        if side and not any(lanes[j] in so for j in side):
            ru = np.where(Ds[jc] > D[jc] * 10 ** -1.5, Ds[jc], D[jc])
            dub_bg = sum(D[j] for j in side)
            res_bg = sum(E[j] * 10 ** (G[j] / 10) for j in side)
            deficit = db(res_bg) - db(dub_bg)
            bm = (~cch) & (dub_bg > live) & (res_bg > live)
            if np.count_nonzero(bm) > 20:
                deficit = deficit - float(np.median(deficit[bm]))
            m_ = cch & (D[jc] > live) & (deficit > 4) & (ru > live)
            sev[("drown", "C")] = np.where(m_, deficit, 0.0)
    for j, g in enumerate(lanes):
        if g == "C":
            continue
        if "C" in lanes and g in so:
            continue
        enS = (Es[j] > 10 ** -5.5 * AI_BLK) & (Es[j] > E[j] * 10 ** -1.5)
        ruS = (Ds[j] > 10 ** -5.5 * AI_BLK) & (Ds[j] > D[j] * 10 ** -2.5)
        xr = db(X[j]) - db(np.maximum(E[j], D[j]))
        m_ = (act[j] == AI_KEEP) & enS & ~ruS & (xr > -6)
        sev[("english", g)] = np.where(m_, db(Es[j]) - db(E[j]) + 10, 0.0)
    out = []
    for (kind, g), v in sev.items():
        on = v > 0
        i = 0
        while i < nb:
            if not on[i]:
                i += 1; continue
            j = i
            while j < nb and (on[j] or (j + 2 < nb and on[j + 1:j + 3].any())):
                j += 1
            if j - i >= (4 if kind == "unsure" else 1):
                strength = float(np.max(v[i:j]))
                if kind == "drown":
                    text, fix = f"русскую речь перекрывает звук вокруг (+{strength:.0f} дБ против дубляжа)", "keep"
                elif kind == "unsure":
                    text, fix = "ИИ речи не нашёл, а дубляж отличается — центр взят из дубляжа", "keep"
                else:
                    text, fix = f"{g}: ИИ слышит английскую речь, русской там нет", "keep"
                out.append({"t0": i * 0.5, "t1": j * 0.5, "lane": g, "kind": kind, "text": text, "fix": fix,
                            "sev": strength + (j - i) * 0.1})
            i = j
    out.sort(key=lambda d_: -d_["sev"])
    out = sorted(out[:20], key=lambda d_: d_["t0"])
    return out


def ai_plan_html(path, title, lanes, act, uns, lines, spots=None, W=1600):
    import html as _h
    names = {"C": "Центр", "FL": "Фронт лев.", "FR": "Фронт пр.", "SL": "Бок лев.", "SR": "Бок пр."}
    COL = {0: "#3a3a40", 1: "#22c55e", 2: "#3b82f6"}
    nb = act.shape[1]
    dur = nb * 0.5
    LW, RH, TOP = 100, 34, 30
    H_ = TOP + RH * len(lanes) + 20
    sv = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{LW + W + 20}" height="{H_}" '
          f'style="background:#18181b;font-family:Segoe UI,Arial;font-size:12px" shape-rendering="crispEdges">']
    step = 60
    for nice in (10, 30, 60, 120, 300, 600, 900, 1800):
        if dur / nice <= W / 70:
            step = nice; break
    t = 0
    while t <= dur:
        x = LW + t / dur * W
        sv.append(f'<line x1="{x:.1f}" y1="{TOP - 6}" x2="{x:.1f}" y2="{TOP + RH * len(lanes)}" stroke="#2a2a30"/>')
        lab = f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{int(t % 60):02d}" if dur >= 3600 else \
            f"{int(t // 60)}:{int(t % 60):02d}"
        sv.append(f'<text x="{x + 2:.1f}" y="14" fill="#a1a1aa">{lab}</text>')
        t += step
    px = np.minimum((np.arange(nb) / max(nb, 1) * W).astype(int), W - 1)
    for j, g in enumerate(lanes):
        y0 = TOP + j * RH + 3
        sv.append(f'<text x="6" y="{y0 + RH / 2:.0f}" fill="#e4e4e7">{names.get(g, g)}</text>')
        colv = np.zeros(W, np.int8); unv = np.zeros(W, bool)
        np.maximum.at(colv, px, act[j]); np.logical_or.at(unv, px, uns[j])
        i = 0
        while i < W:
            k = i
            while k < W and colv[k] == colv[i]:
                k += 1
            sv.append(f'<rect x="{LW + i}" y="{y0}" width="{k - i}" height="{RH - 10}" fill="{COL[int(colv[i])]}"/>')
            i = k
        i = 0
        while i < W:
            if unv[i]:
                k = i
                while k < W and unv[k]:
                    k += 1
                sv.append(f'<rect x="{LW + i}" y="{y0 + RH - 14}" width="{k - i}" height="4" fill="#f87171"/>')
                i = k
            else:
                i += 1
    for sp in spots or []:
        x0 = LW + sp["t0"] / dur * W
        x1 = max(x0 + 3, LW + sp["t1"] / dur * W)
        sv.append(f'<rect x="{x0:.1f}" y="{TOP - 6}" width="{x1 - x0:.1f}" height="4" fill="#facc15"/>')
    sv.append("</svg>")
    rows = "".join(f"<tr><td>{fmt_time(sp['t0'])} – {fmt_time(sp['t1'])}</td><td>{_h.escape(sp['text'])}</td>"
                   f"<td>{AI_FIX.get(sp.get('fix'), AI_FIX['keep'])}</td></tr>" for sp in (spots or []))
    leg = "".join(f'<span style="display:inline-block;width:16px;height:10px;background:{c};margin:0 4px 0 14px">'
                  f'</span>{t_}' for c, t_ in ((COL[0], "оригинал"), (COL[1], "замена: английская речь ИИ → русская"),
                                              (COL[2], "из озвучки целиком"), ("#f87171", "ИИ речи не нашёл, а "
                                               "озвучка отличается"), ("#facc15", "сомнительное место")))
    doc = (f'<!doctype html><html lang="ru"><head><meta charset="utf-8">'
           f'<meta name="generator" content="{_h.escape(version_line())}"><title>План ИИ — {_h.escape(title)}</title>'
           '<style>body{background:#0f0f12;color:#e4e4e7;font-family:Segoe UI,Arial;margin:16px}'
           'td{padding:3px 10px;border-bottom:1px solid #27272a}th{text-align:left;padding:3px 10px;color:#a1a1aa}'
           '.m{color:#a1a1aa}</style></head><body>'
           f'<div class="m">{_h.escape(version_line())} — карта плана ИИ</div>'
           f'<h3>План ИИ — {_h.escape(title)}</h3><div class="m">{time.strftime("%Y-%m-%d %H:%M")}</div>'
           f'<p>{"<br>".join(_h.escape(l_) for l_ in lines)}</p><p>{leg}</p>'
           f'<div style="overflow-x:auto">{"".join(sv)}</div>'
           + (f'<h4>Сомнительные места ({len(spots)})</h4><table><tr><th>Время</th><th>Что</th><th>Что сделано</th>'
              f'</tr>{rows}</table>' if spots else '<p class="m">Сомнительных мест нет</p>')
           + '</body></html>')
    with open(path, "w", encoding="utf-8") as f:
        f.write(doc)
    return path


def ai_fix_arrays(spots, nb):
    cdub = np.zeros(nb, bool); vup = np.zeros(nb)
    for sp in spots or []:
        i, j = int(sp["t0"] * 2), min(nb, int(np.ceil(sp["t1"] * 2)))
        f = sp.get("fix", "keep")
        if f == "cdub":
            cdub[i:j] = True
        elif f == "vup":
            vup[i:j] = 3.0
    return {"cdub": cdub, "vup": vup}


def _blk_w(G_lane, a, n, ramp=AI_BLK // 2):
    lo = a - ramp
    idx = np.clip(np.arange(lo, a + n + ramp) // AI_BLK, 0, len(G_lane) - 1)
    f = 10 ** (G_lane[idx] / 20)
    c = np.concatenate([[0.0], np.cumsum(f)])
    sm = (c[ramp:] - c[:-ramp]) / ramp
    o_ = ramp - ramp // 2
    return sm[o_:o_ + n]


def _obj_rgain_list(OED):
    out = []
    for e_ in OED or []:
        if "rgain" not in e_ or ai_edit_dead(e_):
            continue
        try:
            k_, s0_, s1_ = int(e_["obj"]), int(float(e_["t0"]) * 48000), int(float(e_["t1"]) * 48000)
            g_ = float(e_["rgain"])
        except Exception:
            continue
        if k_ < 0 or s1_ <= s0_ or not np.isfinite(g_):
            continue
        out.append((k_, s0_, s1_, 10 ** (max(-24.0, min(12.0, g_)) / 20) - 1.0))
    return out


def _obj_rgain(RGE, k, a, n):
    g = None
    for k_, s0_, s1_, d_ in RGE:
        if k_ != k or s1_ - a <= -960 or s0_ - a >= n + 960:
            continue
        if g is None:
            g = np.zeros(n + 1920)
        g[max(0, s0_ - a + 960):max(0, min(n + 1920, s1_ - a + 960))] = d_
    if g is None or not g.any():
        return None
    return 1.0 + _box_same(g, 960)[960:960 + n]


def _quiet_keep(VO, kmain_ok, ru_c, nb0):
    B = AI_BLK
    if not VO or ru_c is None:
        return {}
    ev = {}
    env = {}
    for k, v in VO.items():
        v = np.asarray(v[:nb0 * B], np.float64)
        if len(v) < nb0 * B:
            continue
        ev[k] = (v.reshape(nb0, B) ** 2).sum(1)
        f = v[:len(v) // 480 * 480].reshape(-1, 480)
        env[k] = np.log10((f ** 2).mean(1) + 1e-12)
    if not ev:
        return {}
    vm = np.max(np.stack(list(ev.values())), 0)
    vmx = np.lib.stride_tricks.sliding_window_view(np.pad(vm, 4, mode="edge"), 9).max(1) + 1e-30
    kmain = max(ev, key=lambda k: float(np.sum(ev[k])))
    rc = np.asarray(ru_c[:nb0 * B], np.float64).reshape(nb0, B)
    erc = (rc ** 2).sum(1)
    ru_on = erc > (np.max(erc) + 1e-30) * 10 ** (-30 / 10)
    ru_on = np.lib.stride_tricks.sliding_window_view(np.pad(ru_on, 1, mode="edge"), 3).max(1)
    out = {}
    em = env[kmain]; em = em - em.mean()
    for k in ev:
        if k == kmain or not kmain_ok(k):
            continue
        e2 = env[k] - env[k].mean()
        cmax = 0.0
        for lag in range(0, 31, 2):
            a_, b_ = em[:len(em) - lag], e2[lag:]
            den = np.sqrt(np.dot(a_, a_) * np.dot(b_, b_)) + 1e-12
            cmax = max(cmax, float(np.dot(a_, b_) / den))
        if cmax > AI_QK_ECHO:
            continue
        evm = np.lib.stride_tricks.sliding_window_view(np.pad(ev[k], 1, mode="edge"), 3).max(1)
        rel = 10 * np.log10(evm / vmx + 1e-12)
        absd = 10 * np.log10(evm / B + 1e-12)
        w = np.clip((AI_QK_REL - rel) / 6.0, 0.0, 1.0) * np.clip((AI_QK_ABS - absd) / 5.0, 0.0, 1.0) * ru_on
        if w.any():
            out[k] = (w, evm)
    if not out:
        return {}
    tot = sum(w * e for w, e in out.values())
    f = np.minimum(1.0, vmx * 10 ** (AI_QK_SUM / 10) / (tot + 1e-30))
    return {k: w * f for k, (w, e) in out.items()}


def _obj_edits(x, xp_sl, a, n, OED):
    cnt = 0
    nch = x.shape[1]
    for e_ in OED:
        k_ = int(e_["obj"])
        if not 0 <= k_ < nch or "rgain" in e_ or ai_edit_dead(e_):
            continue
        s0_, s1_ = int(float(e_["t0"]) * 48000) - a, int(float(e_["t1"]) * 48000) - a
        if s1_ <= 0 or s0_ >= n:
            continue
        w_ = np.zeros(n + 1920)
        w_[max(0, s0_ + 960):max(0, min(n + 1920, s1_ + 960))] = 1.0
        w_ = _box_same(w_, 960)[960:960 + n]
        if "gain" in e_:
            x[:, k_] *= 1.0 + (10 ** (float(e_["gain"]) / 20) - 1.0) * w_
        else:
            x[:, k_] = x[:, k_] * (1 - w_) + xp_sl[:, k_] * w_
        cnt += 1
    return cnt


AI_UNTOUCH = True
AI_SEAM_DECLICK = True
AI_SEAM_DECLICK_MS = 10.0
AI_UNTOUCH_POST = 1.0
AI_RENDER_VER = "1.51.99"


def _wsola(x, L, N=1920, tol=480):
    x = np.asarray(x, np.float64)
    if L <= 0 or len(x) < N * 2:
        return np.interp(np.linspace(0, max(0, len(x) - 1), max(L, 0)), np.arange(len(x)), x) if len(x) else np.zeros(L)
    Hs = N // 2
    Ha = Hs * (len(x) - N) / max(1, L - N)
    w = np.hanning(N)
    out = np.zeros(L + N)
    ws = np.zeros(L + N)
    xp = np.concatenate([np.zeros(tol), x, np.zeros(N + tol)])
    prev = None
    k = 0
    while k * Hs < L:
        c = int(round(k * Ha)) + tol
        if prev is None:
            best = c
        else:
            tgt = xp[prev + Hs:prev + Hs + N]
            lo, hi = max(0, c - tol), min(len(xp) - N, c + tol)
            if hi <= lo:
                best = c
            else:
                seg = xp[lo:hi + N]
                cc = np.correlate(seg, tgt, "valid")
                best = lo + int(np.argmax(cc))
        fr = xp[best:best + N]
        if len(fr) < N:
            fr = np.concatenate([fr, np.zeros(N - len(fr))])
        o = k * Hs
        out[o:o + N] += fr * w
        ws[o:o + N] += w
        prev = best
        k += 1
    return (out / np.maximum(ws, 1e-3))[:L]


def _warp_apply(v, a0, warps):
    if not warps:
        return v
    n0 = len(v)
    out = None
    for R0, R1, E0, E1 in warps:
        if not (a0 <= min(R0, E0) and max(R1, E1) <= a0 + n0) or R1 - R0 < 960 or E1 - E0 < 960:
            continue
        if out is None:
            out = np.asarray(v, np.float64).copy()
        seg = np.asarray(v[R0 - a0:R1 - a0], np.float64).copy()
        r_ = 480
        cut = np.ones(R1 - R0)
        cut[:r_] = np.linspace(1, 0, r_); cut[-r_:] = np.linspace(0, 1, r_)
        out[R0 - a0:R1 - a0] *= cut
        st = _wsola(seg, E1 - E0)
        fd = np.ones(E1 - E0)
        fd[:r_] = np.linspace(0, 1, r_); fd[-r_:] = np.linspace(1, 0, r_)
        out[E0 - a0:E1 - a0] += st * fd
    return v if out is None else out


AI_PF = 480


def _pstats(v, F=AI_PF):
    v = np.asarray(v, np.float64)
    m = len(v) // F
    if not m:
        z_ = np.zeros(0, np.float32)
        return z_, z_, z_
    r = v[:m * F].reshape(m, F)
    return r.min(1).astype(np.float32), r.max(1).astype(np.float32), np.sqrt(np.mean(r ** 2, 1)).astype(np.float32)


def _probe_add(pr, A, lanes, a, n, xo, x, rem, rua, ln, sl):
    F = AI_PF
    if "f0" not in pr:
        pr["f0"] = a // F
    for k in range(x.shape[1]):
        for nm, v in ((f"o{k}", xo[:, k]), (f"r{k}", x[:, k])):
            mn, mx, rm = _pstats(v)
            pr.setdefault(nm + "mn", []).append(mn); pr.setdefault(nm + "mx", []).append(mx)
            pr.setdefault(nm + "rm", []).append(rm)
        pr.setdefault(f"e{k}", []).append(_pstats(rem[:, k])[2])
        pr.setdefault(f"u{k}", []).append(_pstats(rua[k] if k in rua else np.zeros(n))[2])
    try:
        lr_, _, _ = _ai_lanes(A, x, a, n, lanes)
    except Exception:
        lr_ = {}
    for g in lanes:
        for nm, v in ((f"oL{g}", ln[g][sl] if g in ln else None), (f"rL{g}", lr_.get(g))):
            if v is None:
                v = np.zeros(n)
            mn, mx, rm = _pstats(v)
            pr.setdefault(nm + "mn", []).append(mn); pr.setdefault(nm + "mx", []).append(mx)
            pr.setdefault(nm + "rm", []).append(rm)


def ai_probe_chunk(atmos, tools, ru_src, ru_idx, pans, delays, work, act, lanes, ci, fixes=None,
                   key="", gain_db=0.0, no_ru=False, cancel=None):
    A = _ai_setup(atmos)
    total = A["total"]
    L = int(BANDIT_CHUNK * 48000)
    a = ci * L
    if a >= total:
        return None
    b = min(total, a + L)
    cd = os.path.join(work, "ai_probe")
    sfx_ = "_c" if no_ru else ""
    cp = os.path.join(cd, f"{ci:05d}_{key}{sfx_}.npz")
    if os.path.isfile(cp) and os.path.isfile(cp[:-4] + ".f16.npy"):
        try:
            with np.load(cp) as z:
                return int(z["f0"]), {k: z[k] for k in z.files if k != "f0"}
        except Exception:
            pass
    pr = {}
    xa_ = ai_render(atmos, tools, ru_src, ru_idx, pans, delays, work, act, lanes, _QuietRunner(cancel), lambda *x_: None,
                    lambda *x_: None, gain_db=gain_db, preview=(a, b), fixes=fixes, probe=pr,
                    no_ru=no_ru)
    f0 = int(pr.pop("f0", a // AI_PF))
    out = {k: np.concatenate(v) for k, v in pr.items()}
    if no_ru:
        out = {"c" + k[1:]: v for k, v in out.items() if k.startswith("r")}
    try:
        os.makedirs(cd, exist_ok=True)
        for f_ in os.listdir(cd):
            if (f_.startswith(f"{ci:05d}_") and not f_.startswith(f"{ci:05d}_{key}{sfx_}.")
                    and ("_c." in f_) == bool(no_ru)):
                try: os.remove(os.path.join(cd, f_))
                except Exception: pass
        np.savez(cp, f0=f0, **out)
        if xa_ is not None and len(xa_):
            np.save(cp[:-4] + ".f16.npy", np.asarray(xa_, np.float16))
    except Exception:
        pass
    return f0, out


def ai_probe_audio(work, key, s0, s1, no_ru=False):
    L = int(BANDIT_CHUNK * 48000)
    cd = os.path.join(work, "ai_probe")
    parts = []
    for ci in range(s0 // L, max(s0, s1 - 1) // L + 1):
        fp = os.path.join(cd, f"{ci:05d}_{key}{'_c' if no_ru else ''}.f16.npy")
        if not os.path.isfile(fp):
            return None
        try:
            v = np.load(fp, mmap_mode="r")
        except Exception:
            return None
        a = ci * L
        x0, x1 = max(s0, a) - a, min(s1, a + len(v)) - a
        if x1 <= x0:
            return None
        parts.append(np.asarray(v[x0:x1], np.float64))
    return np.concatenate(parts) if parts else None


def ai_word_env(work, tools, lanes, ci, total):
    L, P = int(BANDIT_CHUNK * 48000), int(BANDIT_PAD * 48000)
    a = ci * L
    if a >= total:
        return None
    b = min(total, a + L)
    a0, b0 = max(0, a - P), min(total, b + P)
    cd = os.path.join(work, "ai_wordenv2")
    cp = os.path.join(cd, f"{ci:05d}.npz")
    F = 960
    if os.path.isfile(cp):
        try:
            with np.load(cp) as z:
                return int(z["f0"]), {k: z[k] for k in z.files if k != "f0"}
        except Exception:
            pass
    R = _QuietRunner()
    sdir = os.path.join(work, "ai_stems")
    names = [f"{p_}{g}" for g in lanes for p_ in ("en", "ru")]
    try:
        names += sorted({f[6:11] for f in os.listdir(sdir) if f.startswith(f"{ci:05d}_ch")})
    except Exception:
        pass
    out = {}
    for nm in names:
        v = _stem(sdir, ci, nm, b0 - a0, tools, R)
        if v is None:
            continue
        v = np.asarray(v[a - a0:b - a0], np.float64)
        m = len(v) // F
        if not m:
            continue
        e = np.mean(v[:m * F].reshape(m, F) ** 2, 1)
        out[nm] = (10 * np.log10(e + 1e-14)).astype(np.float32)
    try:
        os.makedirs(cd, exist_ok=True)
        np.savez(cp, f0=a // F, **out)
    except Exception:
        pass
    return a // F, out


AI_LEN_RATIO = 1.5


def ai_len_marks(f0, env, lanes):
    def tot(pre):
        acc = None
        for g in lanes:
            v = env.get(pre + g)
            if v is None:
                continue
            p_ = 10 ** (np.asarray(v, np.float64) / 10)
            acc = p_ if acc is None else acc[:len(p_)] + p_[:len(acc)]
        if acc is None:
            return None
        e = 10 * np.log10(np.convolve(acc, np.ones(3) / 3, "same") + 1e-14)
        return e

    def runs(e):
        if e is None or not len(e):
            return []
        thr = max(-50.0, float(np.percentile(e, 95)) - 25.0)
        m = e > thr
        idx = np.flatnonzero(m)
        for i, j in zip(idx[:-1], idx[1:]):
            if 1 < j - i <= 6:
                m[i:j] = True
        out, i, n = [], 0, len(m)
        while i < n:
            if not m[i]:
                i += 1; continue
            k = i
            while k < n and m[k]:
                k += 1
            out.append((i, k))
            i = k
        return out
    en, ru = tot("en"), tot("ru")
    if en is None or ru is None:
        return []
    ER, RR = runs(en), runs(ru)
    out = []
    for a, b in ER:
        le = (b - a) * 0.02
        if not 0.25 <= le <= 4.0:
            continue
        best, bo = None, 0
        for c, d in RR:
            ov = min(b + 15, d) - max(a - 15, c)
            if ov > bo:
                best, bo = (c, d), ov
        if best is None:
            continue
        lr = (best[1] - best[0]) * 0.02
        if lr < 0.15 or lr > 6.0:
            continue
        r = le / lr
        if r >= AI_LEN_RATIO:
            t0 = (f0 + min(a, best[0])) * 0.02
            t1 = (f0 + max(b, best[1])) * 0.02
            m_ = (round(t0 - 0.1, 2), round(t1 + 0.1, 2), round(le, 2), round(lr, 2))
            if out and m_[0] <= out[-1][1]:
                p_ = out[-1]
                m_ = (p_[0], max(p_[1], m_[1]), max(p_[2], m_[2]), max(p_[3], m_[3]))
                out[-1] = m_
            else:
                out.append(m_)
    return out


def ai_risk_lanes(mp):
    z = _npz_read(mp)
    E, Es = np.asarray(z["E"], np.float64), np.asarray(z["Es"], np.float64)
    live = 1e-6 * AI_BLK
    return np.where(Es > live, 10 * np.log10(np.maximum(E - Es, 1e-20) / np.maximum(Es, 1e-20)), -99.0)


def ai_warp_fit(atmos, tools, work, lanes, t0, t1, factor=None):
    A = _ai_setup(atmos)
    total = A["total"]
    L, P = int(BANDIT_CHUNK * 48000), int(BANDIT_PAD * 48000)
    s0, s1 = max(0, int(t0 * 48000)), min(total, int(t1 * 48000))
    ci = s0 // L
    a = ci * L
    a0, b0 = max(0, a - P), min(total, a + L + P)
    if s1 > b0:
        raise RuntimeError("кусок задевает две части разметки — выделите короче")
    R = _QuietRunner()
    sdir = os.path.join(work, "ai_stems")
    en = np.zeros(s1 - s0); ru = np.zeros(s1 - s0)
    for g in lanes:
        for nm, acc in ((f"en{g}", en), (f"ru{g}", ru)):
            v = _stem(sdir, ci, nm, b0 - a0, tools, R)
            if v is not None:
                acc += np.asarray(v[s0 - a0:s1 - a0], np.float64)

    def span(v):
        F = 960
        m = len(v) // F
        if m < 2:
            return None
        e = np.mean(v[:m * F].reshape(m, F) ** 2, 1)
        e = np.convolve(e, np.ones(3) / 3, "same")
        if e.max() <= 1e-10:
            return None
        on = e > e.max() * 10 ** (-20 / 10)
        idx = np.flatnonzero(on)
        for i, j in zip(idx[:-1], idx[1:]):
            if 1 < j - i <= 8:
                on[i:j] = True
        p_ = int(np.argmax(e))
        i0 = p_
        while i0 > 0 and on[i0 - 1]:
            i0 -= 1
        i1 = p_ + 1
        while i1 < m and on[i1]:
            i1 += 1
        return s0 + i0 * F, s0 + i1 * F
    rs, es = span(ru), span(en)
    if rs is None:
        raise RuntimeError("русской речи на выделенном нет")
    if factor is None:
        if es is None:
            raise RuntimeError("английской речи на выделенном нет — растяните на сколько-то раз")
        E0, E1 = es
        f_ = (E1 - E0) / max(1, rs[1] - rs[0])
        if not 0.4 <= f_ <= 3.0:
            raise RuntimeError(f"русское и английское слишком разной длины (в {f_:.1f} раза) — выделите точнее")
        return rs[0], rs[1], E0, E1
    E0 = rs[0]
    E1 = E0 + int((rs[1] - rs[0]) * float(factor))
    if E1 > b0:
        raise RuntimeError("растянутое выходит за часть разметки")
    return rs[0], rs[1], E0, E1


def av_echo_transfer(sc, sk, sr, lam=1e-3, block=None, mask=0.0, floor=0.25, cache=None, need=None):
    from numpy.lib.stride_tricks import sliding_window_view as swv
    n = len(sk)
    out_e, out_r = np.zeros(n), np.zeros(n)
    NP, H, D = AV_ENP, AV_EH, AV_ED
    fr = np.fft.rfftfreq(NP, 1 / 48000)
    fb = np.nonzero((fr >= 80) & (fr <= 12000))[0]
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
        X, Ri, zero, Xc = _av_ref(sc_, (a, B, n), cache, NP, H, D, fs_, lam)
        kr = ("r", a, B, n)
        if cache is not None and kr in cache:
            Xr = cache[kr]
        else:
            Rb = _stft(np.asarray(sr[a0:b0], np.float64), NP, H)[:, fs_]
            T, F = Rb.shape
            Rp = np.concatenate([np.zeros((D - 1, F), Rb.dtype), Rb, np.zeros((1, F), Rb.dtype)])
            Xr = swv(Rp, D, axis=0)[1:T + 1][:, :, ::-1]
            if cache is not None:
                cache[kr] = Xr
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
        Hh[:, 0] = 0
        Er = np.einsum("tfd,fd->tf", Xr, Hh)
        eE, eR = float(np.sum(np.abs(E) ** 2)), float(np.sum(np.abs(Er) ** 2))
        rr = float(np.sum(np.abs(Xr[:, :, 1]) ** 2)) / max(float(np.sum(np.abs(X[:, :, 1]) ** 2)), 1e-30)
        lim = eE * min(4.0, max(0.25, rr))
        if eR > lim:
            Er *= np.sqrt(lim / eR) if eR > 0 else 0.0
        for M_, o_ in ((E, out_e), (Er, out_r)):
            Ef = np.zeros_like(K)
            Ef[:, fs_] = M_
            e = _istft(Ef, b0 - a0, NP, H)
            o_[a:b] = e[a - a0:a - a0 + (b - a)]
    return out_e, out_r


def _act_w(act_lane, v, a, n):
    m = (act_lane == v)
    if not m.any():
        return None
    lo = a - AI_RAMP
    idx = np.clip(np.arange(lo, a + n + AI_RAMP) // AI_BLK, 0, len(m) - 1)
    f = m[idx].astype(np.float64)
    if not f.any():
        return None
    c = np.concatenate([[0.0], np.cumsum(f)])
    sm = (c[AI_RAMP:] - c[:-AI_RAMP]) / AI_RAMP
    o_ = AI_RAMP - AI_RAMP // 2
    w = sm[o_:o_ + n]
    return w if w.any() else None


class _StemPrefetch:
    def __init__(self, sdir, ci, n, tools, R, order, K=3, workers=None):
        from concurrent.futures import ThreadPoolExecutor
        self.a = (sdir, ci, n, tools, R)
        self.order, self.K, self.fut = list(order), K, {}
        w_ = workers or max(1, min(3, (os.cpu_count() or 2) - 1))
        self.ex = ThreadPoolExecutor(w_)
        self._top()

    def _top(self):
        while self.order and len(self.fut) < self.K:
            nm = self.order.pop(0)
            if nm not in self.fut:
                self.fut[nm] = self.ex.submit(_stem, *self.a[:2], nm, *self.a[2:])

    def get(self, nm):
        f_ = self.fut.pop(nm, None)
        if f_ is None:
            if nm in self.order:
                self.order.remove(nm)
            self._top()
            return _stem(self.a[0], self.a[1], nm, *self.a[2:])
        self._top()
        return f_.result()

    def close(self):
        for f_ in self.fut.values():
            f_.cancel()
        self.fut = {}
        self.ex.shutdown(wait=True)


def _stem_order(sdir, ci, lanes):
    try:
        have = sorted({f[6:].rsplit(".", 1)[0] for f in os.listdir(sdir) if f.startswith(f"{ci:05d}_")})
    except OSError:
        return []
    first = [f"{p_}{g}" for g in lanes for p_ in ("en", "ru")] + [f"e7{c}" for c in AI_71_CH]
    return [x for x in first if x in have] + [x for x in have if x[:2] in ("ch", "ob")]


def _stem(sdir, ci, nm, n, tools, R):
    for ext in (".flac", ".wav"):
        p_ = os.path.join(sdir, f"{ci:05d}_{nm}{ext}")
        if os.path.exists(p_):
            return _bandit_load(tools, p_, n, R)
    return None


class _QuietRunner:
    def __init__(self, cancel=None):
        self.cancel = cancel

    def check(self):
        if self.cancel is not None and self.cancel.is_set():
            raise Cancelled()

    def child(self):
        return self

    def run(self, cmd, quiet=False, **k):
        p_ = subprocess.run(cmd, capture_output=True, creationflags=NOWIN)
        return p_.returncode, (p_.stdout + p_.stderr).decode("utf-8", "replace")

    def spawn(self, cmd, **kw):
        return subprocess.Popen(cmd, creationflags=NOWIN, **kw)

    def release(self, p):
        pass


AI_SAME_VOICE = 0.75
AI_SAME_VOICE_C, AI_SAME_DB_C = 0.70, 3.0
AI_SAME_DB_C_EN = 8.0
AI_SAME_COH = False
AI_SAME_MIX = True
AI_SAME_COH_DB = 6.0
AI_SAME_COH_LAG = 0.1
AI_SAME_DB = 6.0
AI_SAME_PLACE = True
AI_DUB_STEREO_SIDE = (0.5, 0.9)
AI_SAME_PLACE_DB = 10.0
AI_SAME_PLACE_W2 = 0.1
AI_REFIND_CTX = 3.0
AI_PV_PIECE = 60.0
AI_REFIND_MAX = 30.0
AI_DOM_MAX = 5.0
AI_AUTO_MIN_DB = -20.0
AI_REFIND_RAM = 2.0e9

AI_RU_NEAR = 1.5
AI_RU_DB = -20.0
AI_KIM_DB = -30.0
AI_ENV_CORR = 0.3
AI_KIM_CHECK_DB = -10.0
AI_KIM_SUS_MIN = 1.0


def ai_ru_near(z, near=AI_RU_NEAR):
    try:
        Ds, D = np.asarray(z["Ds"], np.float64), np.asarray(z["D"], np.float64)
    except Exception:
        return None
    live = 1e-6 * AI_BLK
    on = np.any((Ds > live) & (Ds >= D * 10 ** (AI_RU_DB / 10)), axis=0)
    k = int(round(near * 2))
    if k > 0 and on.any():
        on = np.convolve(on.astype(np.float64), np.ones(2 * k + 1), "same") > 0.5
    return on


def _env20(v):
    F = 960
    m = len(v) // F
    if m < 1:
        return np.zeros(0)
    return np.sqrt(np.mean(np.asarray(v[:m * F], np.float64).reshape(m, F) ** 2, 1))


def _gate_found(e_, inp, ref, s_abs, ru_on, min_db=AI_AUTO_MIN_DB, sub=None):
    B, F = AI_BLK, 960
    e_ = np.asarray(e_, np.float64)
    n = len(e_)
    inp = np.asarray(inp, np.float64)[:n]
    if len(inp) < n:
        inp = np.concatenate([inp, np.zeros(n - len(inp))])
    if ref is not None:
        ref = np.asarray(ref, np.float64)[:n]
        if len(ref) < n:
            ref = np.concatenate([ref, np.zeros(n - len(ref))])
    gate, kgate = 10 ** (min_db / 10), 10 ** (AI_KIM_DB / 10)
    st = {"ok": 0.0, "quiet": 0.0, "noru": 0.0, "unlike": 0.0}
    nbk = (n + B - 1) // B
    w = np.zeros(nbk)
    ee_e, er_e = _env20(e_), (_env20(ref) if ref is not None else None)
    for i in range(nbk):
        sl = slice(i * B, min(n, (i + 1) * B))
        if sub is not None:
            dt = max(0, min(sl.stop, sub[1]) - max(sl.start, sub[0])) / 48000
        else:
            dt = (sl.stop - sl.start) / 48000
        ee = float(np.sum(e_[sl] ** 2))
        if ee <= 1e-12:
            continue
        ei = float(np.sum(inp[sl] ** 2))
        if ee < gate * max(ei, 1e-20):
            near_ = False
            if ref is not None:
                n0_, n1_ = max(0, sl.start - 2 * B), min(n, sl.stop + 2 * B)
                near_ = float(np.sum(ref[n0_:n1_] ** 2)) >= kgate * max(float(np.sum(inp[n0_:n1_] ** 2)), 1e-20)
            if not near_ and ru_on is not None:
                gb = (s_abs + i * B + B // 2) // AI_BLK
                near_ = bool(np.any(ru_on[max(0, gb - 2):max(0, gb + 3)])) if len(ru_on) else False
            if not near_:
                st["quiet"] += dt; continue
            w[i] = 1.0
            st["ok"] += dt
            continue
        ek = float(np.sum(ref[sl] ** 2)) if ref is not None else 0.0
        if ref is not None and ek >= kgate * max(ei, 1e-20):
            f0, f1 = max(0, (i * B - B // 2) // F), min(len(ee_e), ((i + 1) * B + B // 2) // F)
            a_, b_ = ee_e[f0:f1], er_e[f0:f1]
            cc = 0.0
            if len(a_) >= 5 and a_.std() > 1e-12 and b_.std() > 1e-12:
                with np.errstate(all="ignore"):
                    cc = float(np.corrcoef(a_, b_)[0, 1])
                if not np.isfinite(cc):
                    cc = 0.0
            if cc < AI_ENV_CORR:
                st["unlike"] += dt; continue
        else:
            gb = (s_abs + i * B + B // 2) // AI_BLK
            if ru_on is not None and not (0 <= gb < len(ru_on) and ru_on[gb]):
                st["noru"] += dt; continue
        w[i] = 1.0
        st["ok"] += dt
    if not w.any():
        return np.zeros(n), st
    ws = np.repeat(w, B)[:n]
    ws = _box_same(ws, 960)
    return e_ * ws, st


def _gate_add(tot, st):
    for k, v in st.items():
        tot[k] = tot.get(k, 0.0) + v
    return tot


def ai_gate_text(st):
    if not st:
        return ""
    parts = [f"{nm} {st[k]:.0f} с" for k, nm in (("quiet", "тише −20 дБ к звуку"),
                                                ("noru", "в озвучке рядом нет русской речи"),
                                                ("unlike", "не идёт по словам вместе с речью Kim (музыка под речью)"))
             if st.get(k, 0) >= 0.5]
    return f"принято {st.get('ok', 0):.0f} с" + ("; не принято: " + ", ".join(parts) if parts else "")


def _stem_span(sdir, tools, R, nm, s0, s1, total):
    L, P = int(BANDIT_CHUNK * 48000), int(BANDIT_PAD * 48000)
    out = np.zeros(s1 - s0)
    got = False
    for ci in range(s0 // L, (max(s0, s1 - 1)) // L + 1):
        a = ci * L
        b = min(total, a + L)
        a0, b0 = max(0, a - P), min(total, b + P)
        v = _stem(sdir, ci, nm, b0 - a0, tools, R)
        if v is None:
            continue
        x0, x1 = max(a, s0), min(b, s1)
        if x1 > x0:
            out[x0 - s0:x1 - s0] = np.asarray(v[x0 - a0:x1 - a0], np.float64)
            got = True
    return out if got else None


def ai_kim_suspects(mp, lanes):
    z = _npz_read(mp)
    ru = ai_ru_near(z)
    if ru is None:
        return []
    E, Es = np.asarray(z["E"], np.float64), np.asarray(z["Es"], np.float64)
    live = 1e-6 * AI_BLK
    nb = E.shape[1]
    Lb = int(BANDIT_CHUNK * 2)
    out = []
    for j, g in enumerate(lanes):
        sp = (Es[j] > live) & (Es[j] >= E[j] * 10 ** (AI_AUTO_MIN_DB / 10)) & ~ru[:nb]
        idx = np.flatnonzero(sp)
        for i, k in zip(idx[:-1], idx[1:]):
            if 1 < k - i <= 2:
                sp[i:k] = True
        i = 0
        while i < nb:
            if not sp[i]:
                i += 1; continue
            k = i
            while k < nb and sp[k]:
                k += 1
            a_ = i
            while a_ < k:
                b_ = min(k, (a_ // Lb + 1) * Lb, a_ + int(AI_REFIND_MAX * 2))
                if (b_ - a_) / 2 >= AI_KIM_SUS_MIN:
                    out.append((g, a_ / 2, b_ / 2))
                a_ = b_
            i = k
    return sorted(out, key=lambda x: (x[1], x[0]))


def ai_kim_verify(atmos, tools, work, lanes, sus, mid="v2", R=None, log=lambda *a: None, prog=lambda *a: None,
                  batch=24):
    R = R or _QuietRunner()
    A = _ai_setup(atmos)
    total, nch, off = A["total"], A["nch"], A["off"]
    sdir = os.path.join(work, "ai_stems")
    C = int(AI_REFIND_CTX * 48000)
    title = BANDIT_MODELS[mid]["title"].split(" — ")[0]
    res = [None] * len(sus)
    try:
        with open(A["audio"], "rb") as fh:
            for b0_ in range(0, len(sus), batch):
                R.check()
                prog(b0_ / max(1, len(sus)), f"Проверка Kim: {title}, {b0_} из {len(sus)} мест")
                sigs, meta = {}, {}
                for i in range(b0_, min(len(sus), b0_ + batch)):
                    g, t0, t1 = sus[i]
                    s0, s1 = max(0, int(t0 * 48000)), min(total, int(t1 * 48000))
                    if s1 - s0 < AI_BLK:
                        continue
                    w0, w1 = max(0, s0 - C), min(total, s1 + C)
                    xp = av_read_caf(fh, off, nch, w0, w1 - w0)
                    ln, _, _ = _ai_lanes(A, xp, w0, w1 - w0, lanes)
                    if g not in ln:
                        continue
                    kim = _stem_span(sdir, tools, R, f"en{g}", s0, s1, total)
                    if kim is None:
                        continue
                    key = f"k{i:05d}_en{g}"
                    sigs[key] = np.asarray(ln[g], np.float64)
                    meta[key] = (i, s0 - w0, s1 - w0, float(np.sum(kim ** 2)))
                if not sigs:
                    continue
                for key, e_ in _bandit_chunk(mid, tools, sigs, R, log).items():
                    i, x0, x1, ek = meta[key]
                    ev = float(np.sum(np.asarray(e_, np.float64)[x0:x1] ** 2))
                    res[i] = 10 * np.log10(max(ev, 1e-20) / max(ek, 1e-20)) if ek > 0 else None
    finally:
        bandit_server_close()
    return res


def _refind_names(lanes_sel, ww, kc):
    out = []
    for g in lanes_sel:
        if g == "C":
            out.append("enC")
            out += [f"ch{k:03d}" for k in list(ww) + ([kc] if kc is not None else [])]
        else:
            out.append(f"en{g}")
    return out


def _stem_write(path_old, v, ffmpeg="ffmpeg"):
    base, ext = os.path.splitext(path_old)
    tmp_w = base + ".tmpw.wav"
    _bandit_wav(tmp_w, v)
    try:
        if ext.lower() == ".flac":
            tmp_f = base + ".tmpf.flac"
            p_ = subprocess.run([ffmpeg, "-v", "error", "-y", "-i", tmp_w, "-c:a", "flac", "-sample_fmt", "s32", tmp_f],
                                capture_output=True, creationflags=NOWIN)
            if p_.returncode != 0 or not os.path.exists(tmp_f):
                raise RuntimeError("ffmpeg (стем): " + p_.stderr.decode("utf-8", "replace")[-300:])
            os.replace(tmp_f, path_old)
        else:
            os.replace(tmp_w, path_old)
    finally:
        try: os.remove(tmp_w)
        except Exception: pass


def ai_refind(atmos, tools, work, lanes, lanes_sel, t0, t1, log=lambda *a: None, restore=False, cancel=None):
    nd = os.path.join(work, "ai_stems", "_new")
    shutil.rmtree(nd, ignore_errors=True)
    try:
        return _ai_refind(atmos, tools, work, lanes, lanes_sel, t0, t1, log, restore, _QuietRunner(cancel), nd)
    finally:
        bandit_server_close()
        shutil.rmtree(nd, ignore_errors=True)


def _ai_refind(atmos, tools, work, lanes, lanes_sel, t0, t1, log, restore, R, nd):
    A = _ai_setup(atmos)
    put = []

    def put_(pth, new):
        R.check()
        os.makedirs(nd, exist_ok=True)
        _stem_write(os.path.join(nd, os.path.basename(pth)), new, tools["ffmpeg"])
        put.append(pth)
    total, nch, off, kc = A["total"], A["nch"], A["off"], A["kc"]
    sdir = os.path.join(work, "ai_stems")
    bdir = os.path.join(sdir, "_orig")
    mp = os.path.join(work, "ai_map.npz")
    L, P = int(BANDIT_CHUNK * 48000), int(BANDIT_PAD * 48000)
    C = int(AI_REFIND_CTX * 48000)
    s0, s1 = max(0, int(t0 * 48000)), min(total, int(t1 * 48000))
    if s1 - s0 < AI_BLK // 2:
        raise RuntimeError("слишком короткий кусок")
    if s1 - s0 > AI_REFIND_MAX * 48000:
        raise RuntimeError(f"кусок длиннее {AI_REFIND_MAX:.0f} с — выделите короче")
    mids = []
    if not restore:
        for m_ in (AI_MAP_MODEL,) + AI_REFIND_MODELS:
            if m_ not in mids and bandit_ready(m_):
                mids.append(m_)
        if not mids:
            mids = [next((m for m in BANDIT_MODELS if bandit_ready(m)), None)]
        if mids[0] is None:
            raise RuntimeError("модель ИИ не установлена («Инструменты» → «ИИ: Kim и BandIt»)")
    z = _npz_read(mp)
    nb = z["E"].shape[1]
    found = {g: [0.0, 0.0] for g in lanes_sel}
    ru_on, gst = ai_ru_near(z), {}
    chunks = [ci for ci, a in enumerate(range(0, total, L))
              if max(0, a - P) < s1 and min(total, a + L + P) > s0]
    with open(A["audio"], "rb") as fh:
        for ci in chunks:
            a = ci * L
            b = min(total, a + L)
            a0, b0 = max(0, a - P), min(total, b + P)
            cn = b0 - a0
            w0, w1 = max(a0, s0 - C), min(b0, s1 + C)
            if w1 <= w0:
                continue
            xp = av_read_caf(fh, off, nch, w0, w1 - w0)
            ln, ww, _ = _ai_lanes(A, xp, w0, w1 - w0, lanes)
            names = _refind_names(lanes_sel, ww, kc)
            m = np.zeros(w1 - w0)
            m[max(0, s0 - w0):max(0, s1 - w0)] = 1.0
            m = _box_same(m, 960)
            old, path_of, sigs = {}, {}, {}
            for nm in names:
                pth = next((os.path.join(sdir, f"{ci:05d}_{nm}{e}") for e in (".flac", ".wav")
                            if os.path.exists(os.path.join(sdir, f"{ci:05d}_{nm}{e}"))), None)
                if pth is None:
                    continue
                path_of[nm] = pth
                full = _bandit_load(tools, pth, cn, R)
                old[nm] = full
                if nm == "enC" or nm.startswith("en"):
                    inp = ln[nm[2:]] if nm[2:] in ln else None
                else:
                    inp = xp[:, int(nm[2:])]
                if inp is None:
                    continue
                sigs[nm] = np.asarray(inp, np.float64) - full[w0 - a0:w1 - a0]
            if restore:
                for nm, pth in path_of.items():
                    bp = os.path.join(bdir, os.path.basename(pth))
                    if not os.path.exists(bp):
                        continue
                    orig = _bandit_load(tools, bp, cn, R)
                    new = old[nm].copy()
                    seg = slice(w0 - a0, w1 - a0)
                    new[seg] = old[nm][seg] * (1 - m) + orig[seg] * m
                    put_(pth, new)
                    _refind_map(z, lanes, nm, old[nm][seg], new[seg], w0, max(s0, a), min(s1, b), nb, found)
                continue
            if not sigs:
                continue
            extra, cur = {}, dict(sigs)
            for mid in mids:
                R.check()
                ex_ = _bandit_chunk(mid, tools, cur, R, log)
                for nm, e_ in ex_.items():
                    e_ = np.asarray(e_, np.float64)
                    extra[nm] = extra[nm] + e_ if nm in extra else e_
                    cur[nm] = np.asarray(cur[nm], np.float64) - e_
            os.makedirs(bdir, exist_ok=True)
            in_ = slice(max(0, s0 - w0), max(0, s1 - w0))
            for nm in list(extra):
                ref_ = old[nm][w0 - a0:w1 - a0]
                inp_ = np.asarray(sigs[nm], np.float64) + ref_
                raw_ = np.asarray(extra[nm], np.float64)
                extra[nm], st_ = _gate_found(raw_, inp_, ref_, w0, ru_on, sub=(in_.start, in_.stop))
                _gate_add(gst, st_)
            for nm, ex in extra.items():
                pth = path_of[nm]
                if nm.startswith("en") and nm[2:] in found:
                    found[nm[2:]][1] += float(np.sum(np.asarray(ln[nm[2:]])[in_] ** 2))
                ex_e = float(np.sum(np.asarray(ex)[in_] ** 2))
                if ex_e <= 1e-5 * max(float(np.sum(np.asarray(sigs[nm])[in_] ** 2)), 1e-12):
                    continue
                bp = os.path.join(bdir, os.path.basename(pth))
                if not os.path.exists(bp):
                    shutil.copy2(pth, bp)
                seg = slice(w0 - a0, w1 - a0)
                new = old[nm].copy()
                new[seg] = old[nm][seg] + np.asarray(ex, np.float64) * m
                put_(pth, new)
                _refind_map(z, lanes, nm, old[nm][seg], new[seg], w0, max(s0, a), min(s1, b), nb, found)
                if nm.startswith("en") and nm[2:] in found:
                    found[nm[2:]][0] += ex_e
    tmp = mp + ".tmp.npz"
    R.check()
    with AI_MAP_LOCK:
        R.check()
        np.savez(tmp, **z)
        for pth in put:
            os.replace(os.path.join(nd, os.path.basename(pth)), pth)
        _replace_retry(tmp, mp)
    if restore:
        return {}
    out = {g: (10 * np.log10(v[0] / v[1]) if v[0] > 0 and v[1] > 0 else None) for g, v in found.items()}
    out["_gate"] = gst
    return out


def ai_refind_multi(atmos, tools, work, lanes, jobs, log=lambda *a: None, prog=lambda *a: None, R=None, min_db=None,
                    models=None):
    try:
        return _refind_multi(atmos, tools, work, lanes, jobs, log, prog, R, min_db, models)
    except MemoryError:
        raise RuntimeError("не хватило оперативной памяти компьютера — повторный поиск речи прерван, "
                           "звук мест остался как был") from None


def _refind_multi(atmos, tools, work, lanes, jobs, log, prog, R, min_db, models):
    R = R or _QuietRunner()
    A = _ai_setup(atmos)
    total, nch, off, kc = A["total"], A["nch"], A["off"], A["kc"]
    sdir = os.path.join(work, "ai_stems")
    bdir = os.path.join(sdir, "_orig")
    ndir = os.path.join(sdir, "_refind_new")
    mp = os.path.join(work, "ai_map.npz")
    L, P = int(BANDIT_CHUNK * 48000), int(BANDIT_PAD * 48000)
    C = int(AI_REFIND_CTX * 48000)
    mids = []
    for m_ in (models or (AI_MAP_MODEL,) + AI_REFIND_MODELS):
        if m_ not in mids and bandit_ready(m_):
            mids.append(m_)
    if not mids:
        mids = [m for m in BANDIT_MODELS if bandit_ready(m)][:1]
    if not mids:
        raise RuntimeError("модель ИИ не установлена («Инструменты» → «ИИ: Kim и BandIt»)")
    with np.load(mp) as z_:
        z = {k: np.array(z_[k]) for k in z_.files}
    nb = z["E"].shape[1]
    founds = [{g: [0.0, 0.0] for g in js[0]} for js in jobs]
    gates = [{} for _ in jobs]

    def _span(t0, t1):
        s0, s1 = max(0, int(t0 * 48000)), min(total, int(t1 * 48000))
        if s1 - s0 < AI_BLK // 2:
            return s0, s1, []
        return s0, s1, [ci for ci, a in enumerate(range(0, total, L))
                        if max(0, a - P) < s1 and min(total, a + L + P) > s0]
    spans = [_span(t0, t1) for _, t0, t1 in jobs]
    stems, sigs, meta = {}, {}, {}
    staged = {}
    S = {"est": 0.0, "ru": None, "srv": False, "any": False}

    def _flush(j0, j1):
        extra, cur = {}, dict(sigs)
        for k_, mid in enumerate(mids):
            prog(0.1 + 0.8 * (j0 + (j1 - j0) * k_ / len(mids)) / max(1, len(jobs)),
                 f"Повторный поиск речи: {BANDIT_MODELS[mid]['title'].split(' — ')[0]}, {len(jobs)} мест")
            S["srv"] = True
            ex_ = _bandit_chunk(mid, tools, cur, R, log)
            for key, e_ in ex_.items():
                e_ = np.asarray(e_, np.float64)
                extra[key] = extra[key] + e_ if key in extra else e_
                cur[key] = np.asarray(cur[key], np.float64) - e_
        cur = None
        if min_db is not None:
            if S["ru"] is None:
                S["ru"] = ai_ru_near(z)
            ru_on = S["ru"]
            for key in list(extra):
                mt = meta[key]
                inp_ = np.asarray(sigs[key], np.float64) + mt["ref"]
                raw_ = np.asarray(extra[key], np.float64)
                i_ = mt["in_"]
                extra[key], st_ = _gate_found(raw_, inp_, mt["ref"], mt["w0"], ru_on, min_db, sub=(i_.start, i_.stop))
                _gate_add(gates[mt["j"]], st_)
        ok_ = None
        if min_db is not None:
            pre = {}
            for key, ex in extra.items():
                mt = meta[key]
                nm = mt["nm"]
                if nm.startswith("en") and nm[2:] in founds[mt["j"]]:
                    pv = pre.setdefault(mt["j"], {g: [0.0, 0.0] for g in jobs[mt["j"]][0]})
                    pv[nm[2:]][0] += float(np.sum(np.asarray(ex)[mt["in_"]] ** 2))
                    pv[nm[2:]][1] += mt["lane_e"]
            ok_ = {j_: {g: (v[0] > 0 and v[1] > 0 and 10 * np.log10(v[0] / v[1]) >= min_db) for g, v in fd.items()}
                   for j_, fd in pre.items()}
        need = {ci for sp_ in spans[j1:] for ci in sp_[2]}
        for key, ex in sorted(extra.items()):
            mt = meta[key]
            nm, in_ = mt["nm"], mt["in_"]
            fd = founds[mt["j"]]
            if nm.startswith("en") and nm[2:] in fd:
                fd[nm[2:]][1] += mt["lane_e"]
            if ok_ is not None:
                oj = ok_.get(mt["j"], {g: False for g in jobs[mt["j"]][0]})
                if not (oj.get(nm[2:]) if nm.startswith("en") else (oj.get("C") if "C" in oj else any(oj.values()))):
                    continue
            ex_e = float(np.sum(np.asarray(ex)[in_] ** 2))
            if ex_e <= 1e-5 * max(float(np.sum(np.asarray(sigs[key])[in_] ** 2)), 1e-12):
                continue
            st = stems[mt["pth"]]
            if st["ci"] in need and st["o"] is None:
                st["o"] = st["v"].copy()
                S["est"] += st["v"].nbytes
            seg = slice(mt["w0"] - mt["a0"], mt["w1"] - mt["a0"])
            old_seg = st["v"][seg].copy()
            st["v"][seg] = old_seg + np.asarray(ex, np.float64) * mt["m"]
            st["dirty"] = True
            _refind_map(z, lanes, nm, old_seg, st["v"][seg], mt["w0"], max(mt["s0"], mt["a"]), min(mt["s1"], mt["b"]),
                        nb, fd)
            if nm.startswith("en") and nm[2:] in fd:
                fd[nm[2:]][0] += ex_e
        extra = None
        sigs.clear()
        meta.clear()
        for pth in list(stems):
            st = stems[pth]
            if st["ci"] in need:
                continue
            if st["dirty"]:
                os.makedirs(ndir, exist_ok=True)
                np_ = os.path.join(ndir, os.path.basename(pth))
                _stem_write(np_, st["v"], tools["ffmpeg"])
                staged[pth] = np_
            del stems[pth]
        S["est"] = float(sum(st["v"].nbytes + (st["o"].nbytes if st["o"] is not None else 0)
                             for st in stems.values()))

    shutil.rmtree(ndir, ignore_errors=True)
    prog(0.0, "Повторный поиск речи: подготовка кусков")
    done = False
    try:
        j_a = 0
        with open(A["audio"], "rb") as fh:
            for j, (lanes_sel, t0, t1) in enumerate(jobs):
                s0, s1, cis = spans[j]
                if not cis:
                    continue
                if sigs and S["est"] >= AI_REFIND_RAM and f"j{j:03d}" > f"j{j - 1:03d}":
                    _flush(j_a, j)
                    j_a = j
                if len(jobs) > 1:
                    prog(0.1 * j / len(jobs), f"Повторный поиск речи: подготовка кусков ({j + 1} из {len(jobs)})")
                for ci in cis:
                    a = ci * L
                    b = min(total, a + L)
                    a0, b0 = max(0, a - P), min(total, b + P)
                    w0, w1 = max(a0, s0 - C), min(b0, s1 + C)
                    if w1 <= w0:
                        continue
                    xp = av_read_caf(fh, off, nch, w0, w1 - w0)
                    ln, ww, _ = _ai_lanes(A, xp, w0, w1 - w0, lanes)
                    m = np.zeros(w1 - w0)
                    m[max(0, s0 - w0):max(0, s1 - w0)] = 1.0
                    m = _box_same(m, 960)
                    in_ = slice(max(0, s0 - w0), max(0, s1 - w0))
                    for nm in _refind_names(lanes_sel, ww, kc):
                        pth = next((os.path.join(sdir, f"{ci:05d}_{nm}{e}") for e in (".flac", ".wav")
                                    if os.path.exists(os.path.join(sdir, f"{ci:05d}_{nm}{e}"))), None)
                        if pth is None:
                            continue
                        if pth not in stems:
                            stems[pth] = {"v": _bandit_load(tools, pth, b0 - a0, R), "dirty": False, "o": None,
                                          "ci": ci}
                            S["est"] += (b0 - a0) * 8
                        inp = (ln.get(nm[2:]) if nm.startswith("en") else xp[:, int(nm[2:])])
                        if inp is None:
                            continue
                        key = f"j{j:03d}c{ci:05d}_{nm}"
                        st = stems[pth]
                        ref_ = (st["v"] if st["o"] is None else st["o"])[w0 - a0:w1 - a0].copy()
                        sigs[key] = np.asarray(inp, np.float64) - ref_
                        meta[key] = dict(j=j, nm=nm, pth=pth, a=a, b=b, a0=a0, w0=w0, w1=w1, m=m, in_=in_, s0=s0, s1=s1,
                                         ref=ref_,
                                         lane_e=(float(np.sum(np.asarray(ln[nm[2:]])[in_] ** 2))
                                                 if nm.startswith("en") and nm[2:] in ln else 0.0))
                        S["any"] = True
                        S["est"] += (w1 - w0) * 8 * 6
                    xp = ln = None
        if not S["any"]:
            return [{g: None for g in js[0]} for js in jobs]
        if sigs:
            _flush(j_a, len(jobs))
        for pth in [p_ for p_ in stems if stems[p_]["dirty"]]:
            os.makedirs(ndir, exist_ok=True)
            np_ = os.path.join(ndir, os.path.basename(pth))
            _stem_write(np_, stems[pth]["v"], tools["ffmpeg"])
            staged[pth] = np_
        stems.clear()
        done = True
    finally:
        if S["srv"]:
            bandit_server_close()
        if not done:
            shutil.rmtree(ndir, ignore_errors=True)
    os.makedirs(bdir, exist_ok=True)
    for pth, np_ in staged.items():
        bp = os.path.join(bdir, os.path.basename(pth))
        if not os.path.exists(bp):
            shutil.copy2(pth, bp)
        os.replace(np_, pth)
    shutil.rmtree(ndir, ignore_errors=True)
    tmp = mp + ".tmp.npz"
    np.savez(tmp, **z)
    _replace_retry(tmp, mp)
    prog(1.0, "Повторный поиск речи — готово")
    return [dict({g: (10 * np.log10(v[0] / v[1]) if v[0] > 0 and v[1] > 0 else None) for g, v in fd.items()},
                 _gate=gt) for fd, gt in zip(founds, gates)]


def _refind_map(z, lanes, nm, old_seg, new_seg, w0, s0, s1, nb, found):
    if not nm.startswith("en") or nm[2:] not in lanes or s1 <= s0:
        return
    j = lanes.index(nm[2:])
    B = AI_BLK
    for bi in range(s0 // B, min(nb, (s1 + B - 1) // B)):
        i0, i1 = max(0, max(bi * B, s0) - w0), max(0, min((bi + 1) * B, s1) - w0)
        if i1 <= i0:
            continue
        d_ = float(np.sum(new_seg[i0:i1] ** 2) - np.sum(old_seg[i0:i1] ** 2))
        z["Es"][j][bi] = max(0.0, float(z["Es"][j][bi]) + d_)


def _coh_new(x, y, nf=1024, hop=512):
    w = np.hanning(nf)
    m = (len(x) - nf) // hop + 1
    if m < 8:
        return 1.0, 1.0
    X = np.fft.rfft(np.lib.stride_tricks.sliding_window_view(x, nf)[::hop][:m] * w, axis=1)
    Y = np.fft.rfft(np.lib.stride_tricks.sliding_window_view(y, nf)[::hop][:m] * w, axis=1)
    sxx, syy = (np.abs(X) ** 2).sum(0), (np.abs(Y) ** 2).sum(0)
    c2 = np.abs((X * np.conj(Y)).sum(0)) ** 2 / (sxx * syy + 1e-30)
    return float((sxx * (1 - c2)).sum() / (sxx.sum() + 1e-30)), float((syy * (1 - c2)).sum() / (syy.sum() + 1e-30))


def _same_voice_blocks(st_, lanes, o_, a, n, nblk):
    out = []
    live = 10 ** -5.5 * AI_BLK
    L = 960
    N = 1 << int(2 * AI_BLK - 1).bit_length()
    for j, g in enumerate(lanes):
        thr_, tlo_, thi_ = ((AI_SAME_VOICE_C, -AI_SAME_DB_C, AI_SAME_DB_C_EN) if g == "C" else
                            (AI_SAME_VOICE, -AI_SAME_DB, AI_SAME_DB))
        en, ru = st_(f"en{g}"), st_(f"ru{g}")
        if en is None or ru is None:
            continue
        en, ru = en[o_:o_ + n], ru[o_:o_ + n]
        for b in range(a // AI_BLK, min(nblk, (a + n) // AI_BLK + 1)):
            i0, i1 = b * AI_BLK - a, (b + 1) * AI_BLK - a
            if i0 < 0 or i1 > n:
                continue
            x, y = en[i0:i1], ru[i0:i1]
            ex, ey = float(np.sum(x ** 2)), float(np.sum(y ** 2))
            if ex < live or ey < live or not (tlo_ <= 10 * np.log10(ex / ey) <= thi_):
                continue
            c = np.fft.irfft(np.fft.rfft(x, N) * np.conj(np.fft.rfft(y, N)), N)
            cm = max(float(np.max(np.abs(c[:L + 1]))), float(np.max(np.abs(c[-L:]))))
            if cm / np.sqrt(ex * ey) >= thr_:
                out.append((j, b))
        if AI_SAME_COH:
            out.extend(_same_coh_blocks(en, ru, j, a, n, nblk, set(b_ for j_, b_ in out if j_ == j)))
    return out


def _same_mix_blocks(st_, lanes, n0):
    B = AI_BLK
    nb = n0 // B
    en = ru = None
    for g in lanes:
        e_, r_ = st_(f"en{g}"), st_(f"ru{g}")
        if e_ is None or r_ is None or len(e_) < nb * B or len(r_) < nb * B:
            continue
        en = np.asarray(e_[:nb * B], np.float64) if en is None else en + e_[:nb * B]
        ru = np.asarray(r_[:nb * B], np.float64) if ru is None else ru + r_[:nb * B]
    if en is None:
        return None
    G = int(AI_SAME_COH_LAG * 48000)
    lim = 10 ** (-AI_SAME_COH_DB / 10)
    live = 10 ** -5.5 * B
    out = np.zeros(nb, bool)
    for b in range(nb):
        c0, c1 = b * B - B // 2, (b + 1) * B + B // 2
        if c0 - G < 0 or c1 + G > nb * B:
            continue
        if float(np.sum(en[b * B:(b + 1) * B] ** 2)) < live or float(np.sum(ru[b * B:(b + 1) * B] ** 2)) < live:
            continue
        xs, ys = en[c0:c1], ru[c0 - G:c1 + G]
        M = 1 << int(len(ys) + len(xs) - 1).bit_length()
        cc = np.fft.irfft(np.fft.rfft(ys, M) * np.conj(np.fft.rfft(xs, M)), M)[:2 * G + 1]
        d = int(np.argmax(np.abs(cc))) - G
        ne, nr = _coh_new(xs, ru[c0 + d:c1 + d])
        out[b] = ne < lim and nr < lim
    k = np.flatnonzero(np.diff(np.concatenate([[0], out.astype(np.int8), [0]])))
    for s0, s1 in zip(k[::2], k[1::2]):
        if s1 - s0 < 2:
            out[s0:s1] = False
    return out


def _voice_gone(o, d, v):
    B, nf, hop = AI_BLK, 1024, 480
    nb = min(len(o), len(d), len(v)) // B
    fr = np.fft.rfftfreq(nf, 1 / 48000)
    sb = (fr >= 150) & (fr <= 8000)
    w = np.hanning(nf)
    out = np.zeros(nb)
    live = 10 ** -7.2 * B
    G = int(AI_SAME_COH_LAG * 48000)
    fm = np.fft.rfftfreq(2 * B + 2 * G, 1 / 48000)
    fm = (fm >= 150) & (fm <= 8000)
    dp = np.pad(np.asarray(d[:nb * B], np.float64), G)
    ev = (np.asarray(v[:nb * B], np.float64).reshape(nb, B) ** 2).sum(1)

    def st(x, c0, c1):
        return np.fft.rfft(np.lib.stride_tricks.sliding_window_view(np.asarray(x[c0:c1], np.float64), nf)[::hop] * w,
                           axis=1)[:, sb]
    for b in np.flatnonzero(ev > live):
        c0, c1 = max(0, b * B - B // 2), min(nb * B, (b + 1) * B + B // 2)
        O, V = st(o, c0, c1), st(v, c0, c1)
        vv = float((np.abs(V) ** 2).sum()) + 1e-30
        vo = float((V * np.conj(O)).real.sum())

        def gone(t):
            D = st(dp, c0 + G + t, c1 + G + t)
            pd = (np.abs(D) ** 2).sum(0)
            N = O - (O * np.conj(D)).sum(0) / (pd + 1e-9 * pd.max() + 1e-20) * D
            vn = float((V * np.conj(N)).real.sum())
            nn = float((np.abs(N) ** 2).sum()) / (float((np.abs(O) ** 2).sum()) + 1e-30)
            return max(vn / max(vv, vo), 0.6 * (vn - nn * vo) / vv)
        out[b] = gone(0)
        if out[b] >= AI_GONE[1]:
            m = 2 * B + 2 * G
            cc = np.fft.irfft(np.fft.rfft(dp[c0:c1 + 2 * G], m) * np.conj(np.fft.rfft(np.asarray(o[c0:c1], np.float64), m)) * fm,
                              m)[:2 * G + 1]
            t = int(np.argmax(np.abs(cc))) - G
            if t:
                out[b] = min(out[b], gone(t))
    return out


def _other_mix(O, D, need):
    B, nf, G, H = AI_BLK, 1024, 24000, 108000
    nb = min([len(v) for v in O.values()] + [len(v) for v in D.values()] + [len(need) * B]) // B
    out = np.zeros(len(need), bool)
    fr = np.fft.rfftfreq(nf, 1 / 48000)
    sb = (fr >= 150) & (fr <= 8000)
    w = np.hanning(nf)
    M = 1 << 18
    fm = np.fft.rfftfreq(M, 1 / 48000)
    fm = (fm >= 150) & (fm <= 8000)
    e = lambda X: 2 * float((np.abs(X) ** 2).sum()) / M
    st = lambda x: np.fft.rfft(np.lib.stride_tricks.sliding_window_view(x, nf)[::960] * w, axis=1)[:, sb]
    for b in range(0, nb, 2):
        if not need[b:b + 2].any():
            continue
        c0, c1 = max(0, b * B + B - H), min(nb * B, b * B + B + H)
        res = None
        for g in O:
            x = np.asarray(O[g][c0:c1], np.float64)
            y = np.zeros(c1 - c0 + 2 * G)
            a0, a1 = max(0, c0 - G), min(nb * B, c1 + G)
            y[a0 - (c0 - G):a1 - (c0 - G)] = D[g][a0:a1]
            if min(float((x ** 2).mean()), float((y[G:-G] ** 2).mean())) < 1e-7:
                continue
            X = np.fft.rfft(x, M) * fm
            cc = np.abs(np.fft.irfft(np.fft.rfft(y, M) * np.conj(X) * fm, M)[:2 * G + 1])
            t = int(np.argmax(cc))
            y = y[t:t + len(x)]
            sim = cc[t] / np.sqrt(e(X) * e(np.fft.rfft(y, M) * fm) + 1e-30)
            res = False
            if sim >= AI_OTHER_MIX[1]:
                break
            P, Q = st(x), st(y)
            pd = (np.abs(Q) ** 2).sum(0)
            N = P - (P * np.conj(Q)).sum(0) / (pd + 1e-9 * pd.max() + 1e-20) * Q
            if float((np.abs(N) ** 2).sum()) <= AI_OTHER_MIX[0] * float((np.abs(P) ** 2).sum()):
                break
            res = True
        out[b:b + 2] = bool(res)
    return out & need


def _same_place_blocks(o, d, need=None):
    B = AI_BLK
    nb = min(len(o), len(d)) // B
    G = int(AI_SAME_COH_LAG * 48000)
    lim = 10 ** (-AI_SAME_PLACE_DB / 10)
    live = 1e-8 * B
    out = np.zeros(nb, bool)
    for b in range(nb):
        c0, c1 = b * B - B // 2, (b + 1) * B + B // 2
        if c0 - G < 0 or c1 + G > nb * B or (need is not None and not need[b]):
            continue
        if float(np.sum(o[b * B:(b + 1) * B] ** 2)) < live or float(np.sum(d[b * B:(b + 1) * B] ** 2)) < live:
            continue
        xs = o[c0:c1]
        x4, y4 = xs.reshape(-1, 4).mean(1), d[c0 - G:c1 + G].reshape(-1, 4).mean(1)
        M = 1 << int(len(y4) + len(x4) - 1).bit_length()
        cc = np.fft.irfft(np.fft.rfft(y4, M) * np.conj(np.fft.rfft(x4, M)), M)[:2 * (G // 4) + 1]
        d4 = (int(np.argmax(np.abs(cc))) - G // 4) * 4
        tt = [t for t in range(d4 - 4, d4 + 5) if -G <= t <= G]
        dd = max(tt, key=lambda t: abs(float(np.dot(xs, d[c0 + t:c1 + t]))))
        ne, nr = _coh_new(xs, d[c0 + dd:c1 + dd])
        out[b] = ne < lim and nr < lim
    k = np.flatnonzero(np.diff(np.concatenate([[0], out.astype(np.int8), [0]])))
    for s0, s1 in zip(k[::2], k[1::2]):
        if s1 - s0 < 2:
            out[s0:s1] = False
    return out


def _same_place_objs(A, xp, nb0, a0, lanes, dub_of, dvk):
    B = AI_BLK
    m = nb0 * B
    tcb = (np.arange(nb0) + 0.5) * B
    side = ("FL", "FR", "SL", "SR")
    to5 = {"FL": "FL", "FR": "FR", "FC": "C", "SL": "SL", "BL": "SL", "SR": "SR", "BR": "SR"}
    pls = [g for g in side if g in lanes]
    if not pls:
        return {}, {}
    fold = {g: np.zeros(m) for g in pls}
    shr = {}
    for k in range(A["nch"]):
        if k < A["beds"]:
            nm = A["bnames"][k] if k < len(A["bnames"]) else ""
            g = to5.get(AO_BED_TO.get(nm, ""))
            if g in fold:
                fold[g] += xp[:m, k]
            if k in dvk and g:
                shr[k] = {g: np.ones(nb0)}
            continue
        oid = A["ids"][k] if k < len(A["ids"]) else None
        if oid not in A["mpos"]:
            continue
        sp, ps = A["mpos"][oid]
        ps = np.asarray(ps, np.float64)[:, :3]
        jq = np.clip(np.searchsorted(sp, a0 + tcb, side="right") - 1, 0, len(sp) - 1)
        G8 = ao_pan71(ps[jq])
        amp = {"FL": G8[:, 0], "FR": G8[:, 1], "SL": G8[:, 6] + G8[:, 4], "SR": G8[:, 7] + G8[:, 5]}
        xk = None
        for g in pls:
            if np.any(amp[g] > 0):
                if xk is None:
                    xk = np.asarray(xp[:m, k], np.float64)
                fold[g] += xk * np.repeat(amp[g], B)
        if k in dvk:
            pw = {"FL": G8[:, 0] ** 2, "FR": G8[:, 1] ** 2, "C": G8[:, 2] ** 2,
                  "SL": G8[:, 6] ** 2 + G8[:, 4] ** 2, "SR": G8[:, 7] ** 2 + G8[:, 5] ** 2}
            tot = sum(pw.values()) + 1e-12
            shr[k] = {g: v / tot for g, v in pw.items()}
    same = {}
    for g in pls:
        need = np.zeros(nb0, bool)
        for k, w in shr.items():
            if g in w:
                need |= (np.asarray(w[g]) >= AI_SAME_PLACE_W2) & (np.asarray(dvk[k][:nb0]) > 0)
        if not need.any():
            continue
        need[:-1] |= need[1:]
        need[1:] |= need[:-1].copy()
        j = lanes.index(g)
        d = dub_of(g, j)
        if d is None or len(d) < m or not np.any(fold[g]):
            continue
        same[g] = _same_place_blocks(fold[g], np.asarray(d[:m], np.float64), need)
    fold = None
    out = {}
    if not any(v.any() for v in same.values()):
        return out, same
    for k, w in shr.items():
        ok = np.zeros(nb0, bool)
        anyp = np.zeros(nb0, bool)
        bad = np.zeros(nb0, bool)
        for g, v in w.items():
            on = np.asarray(v) >= AI_SAME_PLACE_W2
            anyp |= on
            if g in same:
                bad |= on & ~same[g][:nb0]
            else:
                bad |= on
        ok = anyp & ~bad
        if ok.any():
            out[k] = ok
    return out, same


def _same_coh_blocks(en, ru, j, a, n, nblk, done):
    out = []
    B = AI_BLK
    live = 10 ** -5.5 * B
    G = int(AI_SAME_COH_LAG * 48000)
    lim = 10 ** (-AI_SAME_COH_DB / 10)
    for b in range(a // B, min(nblk, (a + n) // B + 1)):
        if b in done:
            continue
        i0, i1 = b * B - a, (b + 1) * B - a
        c0, c1 = i0 - B // 2, i1 + B // 2
        if c0 - G < 0 or c1 + G > n:
            continue
        x, y = en[i0:i1], ru[i0:i1]
        if float(np.sum(x ** 2)) < live or float(np.sum(y ** 2)) < live:
            continue
        xs = np.asarray(en[c0:c1], np.float64)
        ys = np.asarray(ru[c0 - G:c1 + G], np.float64)
        M = 1 << int(len(ys) + len(xs) - 1).bit_length()
        cc = np.fft.irfft(np.fft.rfft(ys, M) * np.conj(np.fft.rfft(xs, M)), M)[:2 * G + 1]
        d = int(np.argmax(np.abs(cc))) - G
        ne, nr = _coh_new(xs, np.asarray(ru[c0 + d:c1 + d], np.float64))
        if ne < lim and nr < lim:
            out.append((j, b))
    return out


def ai_same_map(atmos, tools, work, lanes, R, prog=lambda *a: None):
    A = _ai_setup(atmos)
    total = A["total"]
    sdir = os.path.join(work, "ai_stems")
    mp = os.path.join(work, "ai_map.npz")
    with np.load(mp) as z_:
        M = {k: z_[k] for k in z_.files}
    nb = M["E"].shape[1]
    SV = np.zeros((len(lanes), nb), np.int8)
    L, P = int(BANDIT_CHUNK * 48000), int(BANDIT_PAD * 48000)
    for ci, a in enumerate(range(0, total, L)):
        R.check()
        b = min(total, a + L)
        a0, b0 = max(0, a - P), min(total, b + P)
        n0, n = b0 - a0, b - a

        def st_(nm, _ci=ci, _n=n0):
            return _stem(sdir, _ci, nm, _n, tools, R)
        for j_, b_ in _same_voice_blocks(st_, lanes, a - a0, a, n, nb):
            SV[j_, b_] = 1
        prog(b / total, f"Общий звук оригинала и озвучки {fmt_time(b / 48000)} из {fmt_time(total / 48000)}")
    M["SV"] = SV
    _savez_safe(mp, **M)
    sec = float(np.count_nonzero(SV)) * AI_BLK / 48000
    secc = float(np.count_nonzero(SV[lanes.index("C")])) * AI_BLK / 48000 if "C" in lanes else 0.0
    return sec, secc


def _box_same(v, L):
    v = np.asarray(v, np.float64)
    n = len(v)
    if n == 0:
        return v.copy()
    c = np.concatenate([[0.0], np.cumsum(v)])
    s_ = (L - 1) // 2
    i = np.arange(n)
    lo = np.clip(i + s_ - L + 1, 0, n)
    hi = np.clip(i + s_ + 1, 0, n)
    return (c[hi] - c[lo]) / L


AI_CLIP_LIM = 10 ** (-1.0 / 20)


def _ru_noclip(x, xb, cnt=None, lim=AI_CLIP_LIM):
    from numpy.lib.stride_tricks import sliding_window_view as swv_
    n = len(x)
    if n < 2:
        return
    for k in range(x.shape[1]):
        v = x[:, k]
        over = np.abs(v) > lim
        if not over.any():
            continue
        d = v - xb[:, k]
        vo, bo, do_ = v[over], xb[over, k], d[over]
        need = np.zeros(len(bo))
        ok_ = (np.abs(bo) < lim) & (np.abs(do_) > 1e-12)
        need[ok_] = (np.sign(vo[ok_]) * lim - bo[ok_]) / do_[ok_]
        need = np.clip(need, 0.0, 1.0)
        g = np.ones(n)
        g[over] = need
        H = 720
        gm = swv_(np.concatenate([np.ones(H), g, np.ones(H)]), 2 * H + 1).min(1)
        gs = _box_same(np.concatenate([np.ones(480), gm, np.ones(480)]), 960)[480:480 + n]
        gs = np.minimum(gs, 1.0)
        x[:, k] = xb[:, k] + d * gs
        if cnt is not None:
            cnt[0] += float(np.count_nonzero(gs < 0.999)) / 48000
            cnt[1] = min(cnt[1], 20 * math.log10(max(float(gs.min()), 1e-6)))


def _dubobj_main(stems, ks, n):
    nb = n // AI_BLK
    ev = np.stack([(np.asarray(stems[k][:n], np.float64).reshape(nb, AI_BLK) ** 2).sum(1) for k in ks], 1)
    evs = np.stack([np.convolve(np.pad(ev[:, i], 1, mode="edge"), np.ones(3), "valid") for i in range(len(ks))], 1)
    main = np.argmax(evs, 1)
    live = evs.max(1) > 0
    tcb = (np.arange(nb) + 0.5) * AI_BLK
    tq = np.arange(n, dtype=np.float64)
    ref = np.zeros(n)
    own = {}
    for i, k in enumerate(ks):
        m = ((main == i) & live).astype(np.float64)
        if m.any():
            own[k] = np.interp(tq, tcb, m).astype(np.float32)
            ref += np.asarray(stems[k][:n], np.float64) * own[k]
    return main, live, ref, own


_ROOM_THR = max(1, min(3, (os.cpu_count() or 2) - 1))
_ROOM_POOL = [None]


def _room_pool():
    if _ROOM_POOL[0] is None:
        from concurrent.futures import ThreadPoolExecutor
        _ROOM_POOL[0] = ThreadPoolExecutor(_ROOM_THR)
    return _ROOM_POOL[0]


def _dubobj_room(stems, rus, check=None, seams=None, keep=(), orig=None, share=None):
    n = (len(rus) // AI_BLK) * AI_BLK
    nb = n // AI_BLK
    ks = [k for k, v in stems.items() if v is not None and len(v) >= n and np.any(v[:n])]
    if nb < 2 or len(ks) < 2 or not np.any(rus[:n]):
        return {}, {}
    main, live, ref, own = share["mm"] if share and share.get("mm") is not None else _dubobj_main(stems, ks, n)

    def _sk(k, i0, i1):
        v = np.asarray(stems[k][i0:i1], np.float64)
        return v * (1.0 - own[k][i0:i1]) if k in own else v

    def _be(v):
        m = len(v) // AI_BLK
        return (v[:m * AI_BLK].reshape(m, AI_BLK) ** 2).sum(1)

    def _win(e):
        c = np.concatenate([[0.0], np.cumsum(e)])
        ix = np.arange(len(e))
        return c[np.minimum(len(e), ix + int(AI_DUBOBJ_SPV) + 1)] - c[np.maximum(0, ix - int(AI_DUBOBJ_SPV))]

    B, Pd = int(AV_EBLOCK * 48000), int(AV_EPAD * 48000)
    H = AI_BLK // 2
    up = (np.arange(2 * H) + 0.5) / (2 * H)
    lim = 10 ** (AI_DUBOBJ_ROOM_DB / 10)
    PV, EE, ES, RB = {}, {}, {}, {}
    RN, RD, RX = {}, {}, {}
    real = AI_DUBOBJ_ROOM_REAL is not None and orig is not None

    def _new(k):
        if k not in PV:
            PV[k] = np.zeros(len(rus), np.float32)
            EE[k], ES[k], RB[k] = np.zeros(nb), np.zeros(nb), np.zeros(nb)
            RN[k], RD[k], RX[k] = np.zeros(nb), np.zeros(nb), np.zeros(nb)

    def _real(k, ee, i0, i1):
        x = orig.get(k)
        if x is None or len(x) < i1:
            return
        m = (i1 - i0) // AI_BLK
        if m <= 0:
            return
        e = np.asarray(ee[:m * AI_BLK], np.float64).reshape(m, AI_BLK)
        o = np.asarray(x[i0:i0 + m * AI_BLK], np.float64).reshape(m, AI_BLK)
        b0 = i0 // AI_BLK
        RN[k][b0:b0 + m] = (e * o).sum(1)
        RD[k][b0:b0 + m] = (e * e).sum(1)
        RX[k][b0:b0 + m] = (o * o).sum(1)

    for a in range(0, n, B):
        b = min(n, a + B)
        er = float(np.sum(ref[a:b] ** 2))
        if er <= 0 or not np.any(rus[a:b]):
            continue
        a0, b0 = max(0, a - Pd), min(n, b + Pd)
        lo, hi = max(a0, a - H) if a > 0 else 0, min(b0, b + H) if b < n else n
        w = np.ones(hi - lo)
        if a > 0:
            w[:a + H - lo] = up[2 * H - (a + H - lo):]
        if b < n:
            w[b - H - lo:] = 1.0 - up[:hi - (b - H)]
        cache, rr = {}, None
        todo = []
        for k in ks:
            sk_ = _sk(k, a0, b0)
            es_ = _be(sk_[a - a0:a - a0 + (b - a)])
            if float(es_.sum()) <= er * lim:
                continue
            todo.append((k, sk_, es_))
        sk_ = None
        if todo:
            rr = np.asarray(rus[a0:b0], np.float64)
        def _job(t_):
            return av_echo_transfer(ref[a0:b0], t_[1], rr, block=(b0 - a0) / 48000.0, cache=cache)
        res_ = []
        i_ = 0
        while i_ < len(todo):
            if check is not None:
                check()
            grp_ = todo[i_:i_ + (1 if i_ == 0 else _ROOM_THR)]
            res_ += list(_room_pool().map(_job, grp_)) if len(grp_) > 1 else [_job(grp_[0])]
            i_ += len(grp_)
            while res_:
                k, sk_, es_ = todo[i_ - len(res_)]
                ee_, er_ = res_.pop(0)
                if share and k in share["use"].get(a, ()):
                    ER_ = share["ER"]
                    if k not in ER_:
                        ER_[k] = np.zeros(len(rus), np.float32)
                    ER_[k][a:b] = er_[a - a0:a - a0 + (b - a)]
                    share["done"].add((a, k))
                _new(k)
                PV[k][lo:hi] += (er_[lo - a0:hi - a0] * w).astype(np.float32)
                if real:
                    _real(k, ee_[a - a0:a - a0 + (b - a)], a, b)
                ee_ = _be(ee_[a - a0:a - a0 + (b - a)])
                EE[k][a // AI_BLK:a // AI_BLK + len(es_)] = ee_
                ES[k][a // AI_BLK:a // AI_BLK + len(es_)] = es_
                RB[k][a // AI_BLK:a // AI_BLK + len(es_)] = float(ee_.sum()) / float(es_.sum())
                sk_ = ee_ = er_ = None
        cache = rr = None
    for s0, s1, ts in (seams or ()):
        s0, s1 = max(0, (int(s0) + AI_BLK - 1) // AI_BLK * AI_BLK), min(n, int(s1) // AI_BLK * AI_BLK)
        if s1 - s0 < 4 * AI_BLK or not s0 <= ts <= s1:
            continue
        t = np.arange(s0, s1, dtype=np.float64)
        ws = np.clip((2.5 * 48000 - np.abs(t - ts)) / (0.5 * 48000), 0.0, 1.0)
        er = float(np.sum(ref[s0:s1] ** 2))
        ok = er > 0 and np.any(rus[s0:s1])
        cache, rr = {}, None
        for k in ks:
            ee_ = er_ = None
            if ok:
                sk_ = _sk(k, s0, s1)
                es_ = _be(sk_)
                if float(es_.sum()) > er * lim:
                    if check is not None:
                        check()
                    if rr is None:
                        rr = np.asarray(rus[s0:s1], np.float64)
                    ee_, er_ = av_echo_transfer(ref[s0:s1], sk_, rr, block=(s1 - s0) / 48000.0, cache=cache)
                    _new(k)
                    ES[k][s0 // AI_BLK:s1 // AI_BLK] = es_
                    if real:
                        _real(k, ee_, s0, s1)
            if k in PV:
                PV[k][s0:s1] = (PV[k][s0:s1] * (1.0 - ws) + (0.0 if er_ is None else er_ * ws)).astype(np.float32)
                ee_ = None if ee_ is None else _be(ee_)
                EE[k][s0 // AI_BLK:s1 // AI_BLK] = 0.0 if ee_ is None else ee_
                RB[k][s0 // AI_BLK:s1 // AI_BLK] = 0.0 if ee_ is None else float(ee_.sum()) / max(float(es_.sum()), 1e-30)
            sk_ = ee_ = er_ = None
        cache = rr = t = ws = None
    lo, hi = AI_DUBOBJ_ROOM_FIT
    WV = {k: np.clip((_win(EE[k]) / (_win(ES[k]) + 1e-30) - lo) / (hi - lo), 0.0, 1.0) *
          np.clip((RB[k] - lo) / (hi - lo), 0.0, 1.0) * (_win(ES[k]) > 0) for k in PV}
    if real:
        r0, r1 = AI_DUBOBJ_ROOM_REAL
        for k in WV:
            nw_, dw_, xw_ = _win(RN[k]), _win(RD[k]), _win(RX[k])
            amp_ = np.clip(nw_ / (dw_ + 1e-30), 0.0, 1.0)
            pr_ = 10 * np.log10(amp_ ** 2 * dw_ / (xw_ + 1e-30) + 1e-30)
            WV[k] = WV[k] * amp_ * np.clip((pr_ - r1) / (r0 - r1), 0.0, 1.0)
    for k in [k for k in PV if not WV[k].any() and k not in keep]:
        del PV[k], WV[k]
    return PV, WV


def _dubobj_punch(rus, dubc, een, erf, g2, lo, hi, seam_l, seam_r):
    F = 480
    nf = min(len(rus) // F, len(een), len(erf))
    st = [0, 0.0, 0.0, 0.0]
    if nf < 50 or not np.any(g2):
        return None, st
    er = (np.asarray(rus[:nf * F], np.float64).reshape(nf, F) ** 2).sum(1)
    sm = np.convolve(er, np.ones(3) / 3, "same")
    pk = np.lib.stride_tricks.sliding_window_view(np.pad(sm, 100, mode="edge"), 201).max(1)
    on = (sm > pk * 10 ** (AI_DUBOBJ_PUNCH_REL / 10)) & (er > F * 10 ** (AI_DUBOBJ_PUNCH_MIN / 10))
    idx = np.flatnonzero(on)
    if not len(idx):
        return None, st
    ed = None if dubc is None or len(dubc) < nf * F else (np.asarray(dubc[:nf * F], np.float64).reshape(nf, F) ** 2).sum(1)
    g2f = np.repeat(np.asarray(g2, np.float64), AI_BLK // F)
    g2f = np.concatenate([g2f, np.zeros(max(0, nf - len(g2f)))])[:nf]
    gap, mn = int(round(AI_DUBOBJ_PUNCH_GAP * 100)), int(round(AI_DUBOBJ_PUNCH_LEN * 100))
    cut = np.flatnonzero(np.diff(idx) > gap)
    ph = list(zip(idx[np.concatenate([[0], cut + 1])], idx[np.concatenate([cut, [len(idx) - 1]])] + 1))
    l0, l1 = AI_DUBOBJ_PUNCH_DB
    up2 = 10 ** (AI_DUBOBJ_UP / 10)
    seams = ([lo // F] if seam_l else []) + ([hi // F] if seam_r else [])
    HOLD, FALL, RISE, ZONE = 50, 25, 10, 200
    tp, vp = [], []
    for i, (fa, fb) in enumerate(ph):
        fa, fb = int(fa), int(fb)
        m = on[fa:fb] & (g2f[fa:fb] > 0)
        bd = 0.0
        e_en, e_o = float((een[fa:fb] * m).sum()), float((g2f[fa:fb] * erf[fa:fb] * m).sum())
        if fb - fa >= mn and int(m.sum()) >= mn // 2 and e_en > 0 and e_o > 0 and (
                ed is None or float((er[fa:fb] * m).sum()) >= AI_DUBOBJ_PUNCH_CLEAN * float((ed[fa:fb] * m).sum())):
            q = 10 * np.log10(up2 * e_en / e_o)
            bd = float(min(q * min(1.0, max(0.0, (q - l0) / (l1 - l0))), AI_DUBOBJ_PUNCH_MAX))
        for T in seams:
            if fa < T + HOLD + FALL + RISE and fb + HOLD + FALL > T and not (fa >= T - ZONE and fb <= T + ZONE):
                bd = 0.0
        if bd > 0.05 and lo <= fa * F < hi:
            st[0] += 1
            st[1] += (fb - fa) / 100.0
            st[2] += bd * (fb - fa) / 100.0
            st[3] = max(st[3], bd)
        nxt = int(ph[i + 1][0]) if i + 1 < len(ph) else None
        if i == 0:
            tp.append(fa - RISE); vp.append(0.0)
        tp.append(fa); vp.append(bd)
        if fb - 1 > fa:
            tp.append(fb - 1); vp.append(bd)
        if nxt is None or nxt - fb > HOLD + FALL + RISE:
            tp += [fb - 1 + HOLD, fb - 1 + HOLD + FALL]; vp += [bd, 0.0]
            if nxt is not None:
                tp.append(nxt - RISE); vp.append(0.0)
    if not any(v > 0.05 for v in vp):
        return None, st
    return 10 ** (np.interp(np.arange(nf, dtype=np.float64), tp, vp, left=0.0, right=0.0) / 20), st


def _potts(c, t):
    nf, K = c.shape
    bp = np.zeros((nf, K), np.int32)
    ar = np.arange(K)
    v = np.array(c[0], np.float64)
    for f in range(1, nf):
        j = int(np.argmin(v))
        m = v[j] + t[f]
        sw = m < v
        bp[f] = np.where(sw, j, ar)
        v = np.where(sw, m, v) + c[f]
    lab = np.empty(nf, np.int32)
    lab[-1] = int(np.argmin(v))
    for f in range(nf - 1, 0, -1):
        lab[f - 1] = bp[f, lab[f]]
    return lab


def _dubobj_voice2(stems, rfull, pv, pw, ew, o, n, up, stat=None, cen=None, vg=None, st98=False, poor=False):
    F = 480
    nf = len(rfull) // F
    ks = [k for k, v in stems.items() if v is not None and len(v) >= nf * F and np.any(v[:nf * F])]
    if nf < 50 or not ks:
        return None
    K = len(ks)

    def fe(v):
        return (np.asarray(v[:nf * F], np.float64).reshape(nf, F) ** 2).sum(1)

    def fks(vs):
        m = _fast_len(nf * F + 48000)
        z = np.exp(-2j * np.pi * np.arange(m // 2 + 1) / m)
        z = ((1.53512485958697 + z * (-2.69169618940638 + z * 1.19839281085285)) * (1.0 - z) ** 2 /
             ((1.0 + z * (-1.69065929318241 + z * 0.73248077421585)) * (1.0 + z * (-1.99004745483398 + z * 0.99007225036621))))
        return [fe(np.fft.irfft(np.fft.rfft(np.asarray(v[:nf * F], np.float64), m) * z, m)) for v in vs]

    def cs0(e):
        return np.concatenate([np.zeros((1,) + e.shape[1:]), np.cumsum(e, 0)])

    def box(e, h):
        c = cs0(e)
        ix = np.arange(len(e))
        return c[np.minimum(len(e), ix + h + 1)] - c[np.maximum(0, ix - h)]

    def lmax(e, h):
        return np.lib.stride_tricks.sliding_window_view(np.pad(e, h, mode="edge"), 2 * h + 1).max(1)

    EK = np.stack([fe(stems[k]) for k in ks], 1)
    ET = EK.sum(1)
    ER = fe(rfull)
    EKs = box(EK, 5)
    ETs = EKs.sum(1)
    ERs = box(ER, 5)
    flo = 11 * F * 10 ** (AI_DUBOBJ_V2_MIN / 10)
    rel = 10 ** (AI_DUBOBJ_V2_REL / 10)
    hw = int(AI_DUBOBJ_V2_NEAR * 100)
    len_ = (ETs > lmax(ETs, 100) * rel) & (ETs > flo)
    lmr = lmax(ERs, 100)
    lru = (ERs > lmr * rel) & (ERs > flo)
    if not len_.any() or not lru.any():
        return None
    sh = EKs / (ETs[:, None] + 1e-30)
    lab_en = _potts((1.0 - sh) * np.where(len_, 1.0, 0.05)[:, None], np.full(nf, float(AI_DUBOBJ_V2_ENSW)))
    BIG = 1e6
    D = np.full((nf, K + 1), BIG)
    ix = np.arange(nf)
    Ls, Lr = 10 * np.log10(ETs + 1e-30), 10 * np.log10(ERs + 1e-30)
    LE = np.zeros((nf, K))
    for i in range(K):
        J = np.flatnonzero(len_ & (lab_en == i))
        if not len(J):
            continue
        p = np.clip(np.searchsorted(J, ix), 0, len(J) - 1)
        q = np.maximum(p - 1, 0)
        jn = np.where(np.abs(J[p] - ix) <= np.abs(J[q] - ix), J[p], J[q])
        d = np.abs(jn - ix) / 100.0
        D[:, i] = np.where(d <= AI_DUBOBJ_V2_NEAR, d, BIG)
        LE[:, i] = Ls[jn]
    ib = np.argmin(D[:, :K], 1)
    sim = lru & (D[ix, ib] == 0)
    g0 = float(np.median((Lr - LE[ix, ib])[sim])) if int(sim.sum()) >= 50 else 0.0
    D[:, :K] += np.where(D[:, :K] < BIG, AI_DUBOBJ_V2_LEV * np.minimum(np.abs(Lr[:, None] - g0 - LE), 20.0) / 20.0, 0.0)
    D[:, K] = AI_DUBOBJ_V2_NEAR + AI_DUBOBJ_V2_LEV * 0.5
    rl = np.clip((10 * np.log10(ERs / (lmr + 1e-30) + 1e-30) + 25.0) / 10.0, 0.0, 1.0) * (ERs > flo)
    lab = _potts(D * np.where(lru, 1.0, 0.1)[:, None], 0.3 + AI_DUBOBJ_V2_RUSW * rl)
    S = np.zeros((nf, K))
    CO = np.zeros((nf, K))
    C2 = np.zeros((nf, K))
    c0, c1 = AI_DUBOBJ_V2_COPY
    for i in sorted(set(lab.tolist()) - {K}):
        m = len_ & (lab_en == i)
        ce = cs0(EK * m[:, None])
        fi = np.flatnonzero(lab == i)
        lo, hi = np.maximum(0, fi - hw), np.minimum(nf, fi + hw + 1)
        e = ce[hi] - ce[lo]
        ev = e.copy()
        if AI_DUBOBJ_V2_REAL is not None:
            ev[:, [j for j in range(K) if j != i]] = 0.0
        si = np.asarray(stems[ks[i]][:nf * F], np.float32)
        for j in range(K):
            if j == i or not np.any(e[:, j] > 1e-4 * e[:, i]):
                continue
            x = cs0((np.asarray(stems[ks[j]][:nf * F], np.float32) * si).reshape(nf, F).sum(1, dtype=np.float64) * m)
            num = x[hi] - x[lo]
            c2 = np.clip(num ** 2 / (e[:, i] * e[:, j] + 1e-30), 0.0, 1.0)
            if AI_DUBOBJ_V2_REAL is not None:
                r0_, r1_ = AI_DUBOBJ_V2_REAL
                ev[:, j] = e[:, j] * np.clip((c2 - r0_) / (r1_ - r0_), 0.0, 1.0)
            cw = np.clip((c2 - c0) / (c1 - c0), 0.0, 1.0)
            CO[fi, j] = num / (e[:, i] + 1e-30) * cw
            C2[fi, j] = c2 * cw
        S[fi] = ev / (ev.sum(1, keepdims=True) + 1e-30)
        si = x = ce = e = ev = None
    g = np.full(nf, np.nan)
    gm1 = 1.0 if st98 else 10 ** (AI_DUBOBJ_V2_G[1] / 20)
    if poor:
        gm1 = 10 ** (AI_POOR_VUP / 20)
    dd = np.diff(np.concatenate([[0], lru.astype(np.int8), [0]]))
    b0, b1 = np.flatnonzero(dd == 1), np.flatnonzero(dd == -1)
    ph = []
    for a_, b_ in zip(b0, b1):
        if ph and a_ - ph[-1][1] < int(AI_DUBOBJ_V2_GAP * 100):
            ph[-1][1] = int(b_)
        else:
            ph.append([int(a_), int(b_)])
    gw = int(AI_DUBOBJ_V2_GWIN * 100)
    nph = 0
    if AI_DUBOBJ_V2_GSCENE:
        me, mr = len_.astype(np.float64), lru.astype(np.float64)
        ne, nr = box(me, gw), box(mr, gw)
        eg, rg = ET, ER
        if AI_DUBOBJ_V2_GEAR and not st98:
            *eg, rg = fks([stems[k] for k in ks] + [rfull])
            eg = sum(eg)
        pe = box(eg * me, gw) / np.maximum(ne, 1.0)
        if vg is not None:
            rg = rg / np.maximum(np.asarray(vg[:nf * F:F], np.float64), 1e-3) ** 2
        pr = box(rg * mr, gw) / np.maximum(nr, 1.0)
        ok = (ne >= 30) & (nr >= 30) & (pe > 0) & (pr > 0)
        gr = np.where(ok, np.sqrt(pe / np.maximum(pr, 1e-30)), 1.0)
        if AI_QUIET_REF is not None and not st98:
            d0_, d1_, a0_, a1_, l0_, l1_, hs_ = AI_QUIET_REF
            rq = ER if vg is None else ER / np.maximum(np.asarray(vg[:nf * F:F], np.float64), 1e-3) ** 2
            hs_ = int(hs_ * 100)
            pl, rl_ = box(ET * me, gw) / np.maximum(ne, 1.0), box(rq * mr, gw) / np.maximum(nr, 1.0)
            ns, ms = box(me, hs_), box(mr, hs_)
            near = (ns >= 15) & (ms >= 15)
            ps = np.where(near, box(ET * me, hs_) / np.maximum(ns, 1.0), pl)
            rs = np.where(near, box(rq * mr, hs_) / np.maximum(ms, 1.0), rl_)
            dbr = lambda u, v: 10 * np.log10((u + 1e-30) / (v + 1e-30))
            wq = np.clip((dbr(rs, ps) - d0_) / (d1_ - d0_), 0.0, 1.0) * np.clip((a0_ - dbr(ps, F)) / (a0_ - a1_), 0.0, 1.0) * \
                np.clip((dbr(rl_, pl) - l0_) / (l1_ - l0_), 0.0, 1.0)
            gr = np.where(ok & (gr < 1.0), gr ** (1.0 - wq), gr)
            rq = pl = rl_ = ns = ms = near = ps = rs = wq = None
        gmx = np.clip(gr * 10 ** (-AI_DUBOBJ_V2_GUP / 20), 1.0, max(gm1, 1.0))
        if gm1 > 1.0 and AI_DUBOBJ_V2_GCLEAN is not None and not poor:
            q0, q1 = AI_DUBOBJ_V2_GCLEAN
            cl = np.zeros(nf)
            m = 0 if cen is None else min(nf, len(cen[0]) // F, len(cen[1]) // F)
            if m:
                cv, cd = (np.pad((np.asarray(v[:m * F], np.float64).reshape(m, F) ** 2).sum(1), (0, nf - m)) * mr for v in cen)
                cl = np.clip((box(cv, gw) / (box(cd, gw) + 1e-30) - q0) / (q1 - q0), 0.0, 1.0)
            gmx = gmx ** cl
        g = np.where(ok, np.minimum(gr, gmx), np.nan)
        nph = len(ph)
        eg = rg = me = mr = ne = nr = pe = pr = ok = gr = gmx = cv = cd = cl = None
    okg = np.flatnonzero(~np.isnan(g))
    if len(okg):
        p = np.clip(np.searchsorted(okg, ix), 0, len(okg) - 1)
        q = np.maximum(p - 1, 0)
        g = g[np.where(np.abs(okg[p] - ix) <= np.abs(okg[q] - ix), okg[p], okg[q])]
    else:
        g = np.ones(nf)
    g = np.maximum(g, 10 ** (AI_DUBOBJ_V2_G[0] / 20))
    gs = int(AI_DUBOBJ_V2_GSM * 100) if AI_DUBOBJ_V2_GSCENE else 3
    g = box(g, gs) / box(np.ones(nf), gs)
    nb = len(rfull) // AI_BLK
    tcb = (np.arange(nb) + 0.5) * AI_BLK / F
    tf = np.arange(nf) + 0.5
    ERw = box(ER, hw)
    isM = lab[:, None] == np.arange(K)[None]
    W = np.zeros((nf, K))
    NR = np.zeros((nf, K))
    for i, k in enumerate(ks):
        if k not in pv:
            continue
        wb = np.zeros(nb)
        if k in pw:
            wb = np.maximum(wb, np.asarray(pw[k][:nb], np.float64))
        if k in ew:
            wb = np.maximum(wb, np.asarray(ew[k][:nb], np.float64))
        if not wb.any():
            continue
        ep = box(fe(pv[k]), hw)
        okp = ep > ERw * 10 ** (AI_DUBOBJ_ECHO_FLOOR / 10)
        W[:, i] = np.interp(tf, tcb, wb) * okp
        NR[:, i] = np.where(okp, ERw / (ep + 1e-30), 0.0)
    Sm = (S * isM).sum(1)
    Sr = S * (1.0 - C2)
    dry = g[:, None] * np.where(isM, np.sqrt(S), np.sqrt(Sm)[:, None] * CO + Sr * (1.0 - W))
    room = g[:, None] * np.sqrt(Sr * W * NR) * (~isM)
    one = box(np.ones(nf), 2)[:, None]
    dry, room = box(dry, 2) / one, box(room, 2) / one
    t = np.arange(o, o + n, dtype=np.float64)
    tc = (np.arange(nf) + 0.5) * F
    r = np.asarray(rfull[o:o + n], np.float64)
    out = {}
    for i, k in enumerate(ks):
        v = None
        if dry[:, i].max() > 1e-6:
            v = r * np.interp(t, tc, dry[:, i])
        if k in pv and room[:, i].max() > 1e-6:
            p_ = np.asarray(pv[k][o:o + n], np.float64) * np.interp(t, tc, room[:, i])
            v = p_ if v is None else v + p_
        if v is not None:
            out[k] = (v * up).astype(np.float32)
    non = (lab == K).astype(np.float64)
    wn = None
    if non.any():
        wn = np.interp(t, tc, box(non, 3) / box(np.ones(nf), 3)).astype(np.float32)
    if os.environ.get("ATMOSDUB_DBG_V2"):
        np.savez(os.path.join(os.environ["ATMOSDUB_DBG_V2"], "v2_%d_%d.npz" % (id(rfull) % 100000, nf)), o=o, n=n, ks=np.array(ks),
                 lab=lab, lab_en=lab_en, g=g, lru=lru, len_=len_, ET=ET, ER=ER, S=S.astype(np.float32), W=W.astype(np.float32),
                 C2=C2.astype(np.float32))
    if stat is not None:
        f0, f1 = o // F, min(nf, (o + n) // F)
        sp = lru[f0:f1]
        stat[0] += nph
        stat[1] += int(np.count_nonzero(np.diff(lab[f0:f1]) != 0))
        stat[2] += float(sp.sum()) / 100.0
        stat[3] += float((sp & (lab[f0:f1] == K)).sum()) / 100.0
        gd = 20 * np.log10(g[f0:f1][sp] + 1e-30)
        if len(gd):
            stat[4] += float(gd.sum())
            stat[5] = max(stat[5], float(gd.max()))
    return out, wn


def _place_cut(E, Es, D, Ds):
    cut, efl, nmin, rel = AI_DUBOBJ_GCUT
    e, d = np.maximum(E - Es, 0.0), np.maximum(D - Ds, 0.0)
    m = (e > 10 ** (efl / 10) * AI_BLK) & (d > 1e-9 * AI_BLK) & (e >= 0.5 * E) & (d >= 0.5 * D)
    if not m.any():
        return None
    m &= d > d[m].max() * 10 ** (rel / 10)
    g = float(np.median(10 * np.log10(e[m] / d[m])))
    if len(m) * AI_BLK > 600 * 48000 and len(np.unique(np.flatnonzero(m) * AI_BLK // (30 * 48000))) < 4:
        return None
    return max(g, -cut) if np.count_nonzero(m) >= nmin and g < -AI_DUBOBJ_GMAX else None


def _loud_check(E, Es, D, Ds, G, jc):
    hw, lim_db, slew, far, nmin = AI_DUBOBJ_GSCENE
    cut, efl = AI_DUBOBJ_GCUT[:2] if AI_DUBOBJ_GCUT is not None else (AI_DUBOBJ_GMAX, -60.0)
    e, d = np.maximum(E - Es, 0.0), np.maximum(D - Ds, 0.0)
    m = (e > 10 ** (efl / 10) * AI_BLK) & (d > 1e-9 * AI_BLK) & (e >= 0.5 * E) & (d >= 0.5 * D)
    w = np.cos(np.pi * np.arange(-hw, hw + 1) / (2 * hw + 2)) ** 2
    sm = lambda x, w_: np.convolve(np.pad(x, hw), w_, mode="valid")
    nb, V, sp = E.shape[1], {}, []
    for j in G:
        ok = np.flatnonzero(sm(m[j] * 1.0, np.ones(2 * hw + 1)) > 5.5)
        if not len(ok):
            continue
        v = 10 * np.log10(sm(e[j] * m[j], w)[ok] / sm(d[j] * m[j], w)[ok])
        V[j] = (ok, v)
        if j != jc and np.count_nonzero(m[j]) >= nmin:
            sp.append(float(np.subtract(*np.percentile(v[m[j][ok]], [90, 10]))))
    if len(sp) < 2:
        return {}, None
    sp = float(np.median(sp))
    if sp < lim_db:
        return {}, sp
    out, ix, lim = {}, np.arange(nb), slew * AI_BLK / 48000
    for j, (ok, v) in V.items():
        p = np.searchsorted(ok, ix)
        ds = np.minimum(np.abs(ix - ok[np.minimum(p, len(ok) - 1)]), np.abs(ix - ok[np.maximum(p - 1, 0)]))
        v = np.where(ds > far, G[j], np.interp(ix, ok, np.clip(v, -cut, AI_DUBOBJ_GMAX)))
        a, b = v.copy(), v.copy()
        for i in range(1, nb):
            a[i] = min(max(a[i], a[i - 1] - lim), a[i - 1] + lim)
            b[nb - 1 - i] = min(max(b[nb - 1 - i], b[nb - i] - lim), b[nb - i] + lim)
        out[j] = (a + b) / 2
    return out, sp


def _dubonly_level(Es, Ds, SV, gl, jc):
    nb = Es.shape[1]
    own = np.ones((len(Es), nb)) if SV is None else ~SV[:len(Es), :nb]
    e, d = (Es * own).sum(0) / AI_BLK, (Ds * own).sum(0) / AI_BLK
    dg = (Ds * own * (np.asarray(gl)[:, None] ** 2)).sum(0) / AI_BLK
    lo = 10 ** (AI_DUBONLY[0] / 10)

    def lev(x):
        x = x[x > x.mean() * 0.1]
        return 10 * np.log10(x.mean()), len(x)
    both = ((Es * own)[jc] > lo * AI_BLK) & ((Ds * own)[jc] > lo * AI_BLK)
    if not both.any():
        return None
    le, ne = lev(e[both])
    if ne * AI_BLK / 48000 < AI_DUBONLY_LEVEL[0]:
        return None
    hw = int(round(AI_DUBOBJ_V2_NEAR * 48000 / AI_BLK))
    lmax = lambda x: np.lib.stride_tricks.sliding_window_view(np.pad(x, hw, mode="edge"), 2 * hw + 1).max(1)
    add = np.flatnonzero((d > lo) & (e < np.maximum(10 ** (AI_DUBONLY[2] / 10), lmax(d) * 10 ** (AI_DUBONLY[3] / 10))))
    if not len(add):
        return None
    out = np.zeros(nb)
    grs = np.split(add, np.flatnonzero(np.diff(add) * AI_BLK / 48000 > AI_DUBONLY_LEVEL[1]) + 1)
    for i, gr in enumerate(grs):
        c0 = 0 if i == 0 else (grs[i - 1][-1] + gr[0] + 1) // 2
        c1 = nb if i == len(grs) - 1 else (gr[-1] + grs[i + 1][0] + 1) // 2
        out[c0:c1] = np.clip(le + AI_DUBOBJ_UP - lev(dg[gr])[0], -AI_DUBONLY_LEVEL[2], 0.0)
    return out if out.min() < -0.05 else None


def _dubonly_frames(en2, ru2, x2, svf, ban, nf, quiet=True):
    lo_db, rel_db, efl_db, erel_db, amin = AI_DUBONLY
    c0, c1 = AI_DUBONLY_SHARE
    pre, post, rmp = (int(round(v * 100)) for v in AI_DUBONLY_EDGE)
    if nf < 100 or not ru2:
        return None

    def box(e, h):
        c = np.concatenate([[0.0], np.cumsum(e)])
        ix = np.arange(len(e))
        return c[np.minimum(len(e), ix + h + 1)] - c[np.maximum(0, ix - h)]

    def avg(e, h):
        return box(e, h) / box(np.ones(len(e)), h)

    def lmax(e, h):
        return np.lib.stride_tricks.sliding_window_view(np.pad(e, h, mode="edge"), 2 * h + 1).max(1)

    def grow(m, h):
        return box(m.astype(np.float64), h) > 0

    SH = {}
    for g in set(ru2) | set(en2):
        sh = np.ones(nf)
        if g in ru2 and g in en2 and g in x2:
            c = np.abs(box(x2[g], 25)) / np.sqrt(box(en2[g], 25) * box(ru2[g], 25) + 1e-30)
            sh = np.clip((c1 - c) / (c1 - c0), 0.0, 1.0)
        if svf.get(g) is not None:
            sh = sh * ~svf[g]
        SH[g] = sh
    RU = np.zeros(nf)
    for g in ru2:
        RU += avg(ru2[g], 2) * SH[g]
    EN = np.zeros(nf)
    for g in en2:
        EN = np.maximum(EN, avg(en2[g], 2) * SH[g])
    hw = int(AI_DUBOBJ_V2_NEAR * 100)
    ru_on = (RU > 10 ** (lo_db / 10)) & (RU > lmax(RU, 100) * 10 ** (rel_db / 10))
    en_on = (EN > 10 ** (efl_db / 10)) & (EN > lmax(RU, hw) * 10 ** (erel_db / 10))
    if AI_QUIET_REF is not None and quiet:
        side_ = lmax(avg(en2["C"], 2), hw) < 1e-6 if "C" in en2 else np.zeros(nf, bool)
        lim_, top_ = lmax(RU, hw) * 10 ** (-AI_QUIET_REF[1] / 10), 10 ** (AI_QUIET_REF[2] / 10)
        e_ = np.where(side_, avg(EN, 15), EN)
        hum_ = en_on & ~((e_ > lim_) | (e_ > top_))
        en_on &= ~hum_
        hum_ &= side_
    else:
        hum_ = np.zeros(nf, bool)
    if ban is not None:
        en_on |= ban
    if not ru_on.any():
        return None
    d = np.diff(np.concatenate([[0], ru_on.astype(np.int8), [0]]))
    ph = []
    for s, e in zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)):
        if ph and s - ph[-1][1] <= 5:
            ph[-1][1] = int(e)
        else:
            ph.append([int(s), int(e)])
    far = ~grow(en_on, hw)
    anc = (ru_on & far).astype(np.int64)
    gap = int(round(AI_DUBONLY_GAP * 100))
    M = np.zeros(nf, bool)
    grp = None

    def take(gr):
        if gr is not None and sum(int(anc[s:e].sum()) for s, e in gr) >= amin * 100 * (0.6 if hum_[
                max(0, gr[0][0] - hw):gr[-1][1] + hw].any() else 1.0):
            M[gr[0][0]:gr[-1][1]] = True
    for s, e in ph:
        if float(en_on[s:e].mean()) >= AI_DUBONLY_EN:
            take(grp)
            grp = None
        elif grp is not None and s - grp[-1][1] <= gap and not en_on[grp[-1][1]:s].any() and not (
                hum_[s:e].any() and RU[s:e].max() < 0.01 * max(RU[p:q].max() for p, q in grp)):
            grp.append((s, e))
        else:
            take(grp)
            grp = [(s, e)]
    take(grp)
    if not M.any():
        return None
    on = np.zeros(nf, bool)
    for s, e in ph:
        on[s:e] = True
    busy = grow((on & ~M) | en_on, rmp)
    d = np.diff(np.concatenate([[0], M.astype(np.int8), [0]]))
    for s, e in zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)):
        s2, e2 = int(s), int(e)
        while s2 > max(0, s - pre) and not busy[s2 - 1]:
            s2 -= 1
        while e2 < min(nf, e + post) and not busy[e2]:
            e2 += 1
        M[s2:e2] = True
    return avg(M.astype(np.float64), rmp), SH


def _dubobj_echo_fin(stems, rus, check, share, n, ks):
    W, use, ER = share["W"], share["use"], share["ER"]
    main, live, ref, own = share["mm"]

    def _sk(k, i0, i1):
        v = np.asarray(stems[k][i0:i1], np.float64)
        return v * (1.0 - own[k][i0:i1]) if k in own else v
    B, Pd = int(AV_EBLOCK * 48000), int(AV_EPAD * 48000)
    for a in range(0, n, B):
        b = min(n, a + B)
        todo = [k for k in use.get(a, ()) if (a, k) not in share["done"]]
        if not todo:
            continue
        if check is not None:
            check()
        a0, b0 = max(0, a - Pd), min(n, b + Pd)
        cache = {}
        rr = np.asarray(rus[a0:b0], np.float64)
        for k in todo:
            _, er_ = av_echo_transfer(ref[a0:b0], _sk(k, a0, b0), rr, block=(b0 - a0) / 48000.0, cache=cache)
            if k not in ER:
                ER[k] = np.zeros(len(rus), np.float32)
            ER[k][a:b] = er_[a - a0:a - a0 + (b - a)]
        cache = rr = None
    order = []
    for a in range(0, n, B):
        for k in use.get(a, ()):
            if k in ER and k not in order:
                order.append(k)
    return {k: W[k] for k in order}, {k: ER[k] for k in order}


def _dubobj_echo(stems, rus, check=None, share=None, plan=False):
    n = (len(rus) // AI_BLK) * AI_BLK
    nb = n // AI_BLK
    wb = int(AI_DUBOBJ_ECHO_WIN)
    ks = [k for k, v in stems.items() if v is not None and len(v) >= n and np.any(v[:n])]
    if nb < wb or len(ks) < 2 or not np.any(rus[:n]):
        return {}, {}
    if share is not None and not plan and share.get("W") is not None:
        return _dubobj_echo_fin(stems, rus, check, share, n, ks)
    main, live, ref, own = _dubobj_main(stems, ks, n)

    def _sk(k, i0, i1):
        v = np.asarray(stems[k][i0:i1], np.float64)
        return v * (1.0 - own[k][i0:i1]) if k in own else v

    Q = 4
    bl = AI_BLK // Q
    rd = ref.reshape(-1, Q).mean(1)
    l0, l1 = (int(x * 48000 / Q) for x in AI_DUBOBJ_ECHO_LAG)
    ls = int(0.005 * 48000 / Q)
    L = 1 << int(np.ceil(np.log2(2 * wb * bl)))
    st = list(range(0, nb - wb + 1, max(1, wb // 2)))
    if st[-1] != nb - wb:
        st.append(nb - wb)
    RF = [(np.conj(np.fft.rfft(rd[b * bl:(b + wb) * bl], L)), float((rd[b * bl:(b + wb) * bl] ** 2).sum())) for b in st]
    lo, hi = AI_DUBOBJ_ECHO_SIM
    W = {}
    for i, k in enumerate(ks):
        kd = _sk(k, 0, n).reshape(-1, Q).mean(1)
        acc, cnt = np.zeros(nb), np.zeros(nb)
        for b, (rf, er) in zip(st, RF):
            cnt[b:b + wb] += 1
            x = kd[b * bl:(b + wb) * bl]
            ek = float((x ** 2).sum())
            if er <= 0 or ek <= er * 10 ** (AI_DUBOBJ_ECHO_DB / 10):
                continue
            c = np.abs(np.fft.irfft(np.fft.rfft(x, L) * rf, L)) / np.sqrt(er * ek)
            pos, neg = float(c[l0:l1 + 1].max()), float(c[L - l1:L - l0 + 1].max())
            same = max(float(c[:ls + 1].max()), float(c[L - ls:].max()))
            if pos >= 1.5 * neg and same < AI_DUBOBJ_ECHO_SAME:
                acc[b:b + wb] += min(1.0, max(0.0, (pos - lo) / (hi - lo)))
        w = acc / np.maximum(cnt, 1) * (~((main == i) & live))
        if w.max() > 0.05:
            W[k] = w
        kd = None
    rd = RF = None
    if not W:
        return {}, {}
    if plan:
        B, Pd = int(AV_EBLOCK * 48000), int(AV_EPAD * 48000)
        use = {}
        for a in range(0, n, B):
            b = min(n, a + B)
            u_ = [k for k in W if W[k][a // AI_BLK:(b + AI_BLK - 1) // AI_BLK].max() > 0.05]
            if u_:
                use[a] = u_
        share.update(W=W, use=use, ER={}, done=set(), mm=(main, live, ref, own))
        keys = {k for u_ in use.values() for k in u_}
        return {k: W[k] for k in W if k in keys}, None
    B, Pd = int(AV_EBLOCK * 48000), int(AV_EPAD * 48000)
    ER = {}
    for a in range(0, n, B):
        b = min(n, a + B)
        use = [k for k in W if W[k][a // AI_BLK:(b + AI_BLK - 1) // AI_BLK].max() > 0.05]
        if not use:
            continue
        if check is not None:
            check()
        a0, b0 = max(0, a - Pd), min(n, b + Pd)
        cache = {}
        rr = np.asarray(rus[a0:b0], np.float64)
        for k in use:
            _, er_ = av_echo_transfer(ref[a0:b0], _sk(k, a0, b0), rr, block=(b0 - a0) / 48000.0, cache=cache)
            if k not in ER:
                ER[k] = np.zeros(len(rus), np.float32)
            ER[k][a:b] = er_[a - a0:a - a0 + (b - a)]
        cache = rr = None
    return {k: W[k] for k in ER}, ER


def ai_render(atmos, tools, ru_src, ru_idx, pans, delays, work, act, lanes, R, log, prog, gain_db=0.0,
              start_pos=0, save_pos=lambda p: None, center_out=None, preview=None, fixes=None, no_ru=False,
              probe=None, steps=None, poor=None):
    POOR_ = (ai_poor(work) if poor is None else bool(poor)) and not no_ru
    POOR_N = [0.0]
    STEREO_UP_ = False
    try:
        STEREO_UP_ = bool(json.load(open(os.path.join(work, "ai_map_key.json"), encoding="utf-8")).get("ru_up"))
    except Exception:
        pass
    A = _ai_setup(atmos)
    total, nch, off, kc, names = A["total"], A["nch"], A["off"], A["kc"], A["names"]
    act = np.array(act, copy=True)
    SAME_N = [0]
    CLIP_N = [0.0, 0.0]
    ALN_N = []
    RSY_ = {}
    PO_N = [0, 0.0]
    LOWV_N = [0.0, 0.0]
    OBJ_N = [0]
    TIM = dict(read=0.0, stems=0.0, all=0.0)
    CKT = [time.time()]
    try:
        with open(os.path.join(work, "ai_last_step.txt"), "w", encoding="utf-8") as f_:
            f_.write(f"{version_line()} — шаги сборки ИИ, {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
    except Exception:
        pass

    STP = {"sub": False, "lo": 0, "hi": 0, "v": {}, "ord": []}

    def CK(nm):
        t_ = time.time()
        try:
            mf_ = ""
            if os.path.exists("/proc/meminfo"):
                with open("/proc/meminfo") as f_:
                    for ln_ in f_:
                        if ln_.startswith(("MemAvailable", "SwapFree")):
                            mf_ += f" {ln_.split()[0]} {int(ln_.split()[1]) // 1024} МБ"
            with open(os.path.join(work, "ai_last_step.txt"), "a", encoding="utf-8") as f_:
                f_.write(f"{time.strftime('%H:%M:%S')} {nm}{mf_}\n")
        except Exception:
            pass
        TIM["ck:" + nm] = TIM.get("ck:" + nm, 0.0) + t_ - CKT[0]
        CKT[0] = t_
        if steps and STP["hi"] > STP["lo"]:
            try:
                for k_ in steps["ks"]:
                    xk_ = x[STP["lo"]:STP["hi"], k_]
                    if not STP["sub"]:
                        xk_ = xk_ - rem[STP["lo"]:STP["hi"], k_]
                    if nm not in STP["ord"]:
                        STP["ord"].append(nm)
                    STP["v"].setdefault((nm, k_), []).append(np.asarray(xk_, np.float64).copy())
            except Exception:
                pass
    T_ALL0 = time.time()
    UNT_S = [0.0]
    OED = list((fixes or {}).get("obj") or [])
    RGE = [] if no_ru else _obj_rgain_list(OED)
    RG_N = [0.0]
    WARPS = [tuple(int(v) for v in (e_["r0"], e_["r1"], e_["e0"], e_["e1"])) for e_ in ((fixes or {}).get("warp") or [])]
    exprs = ["FC"] + [pans[g] for g in lanes[1:]]
    sdir = os.path.join(work, "ai_stems")
    L, P = int(BANDIT_CHUNK * 48000), int(BANDIT_PAD * 48000)
    act = np.array(act, copy=True)
    if fixes and "C" in lanes and np.any(fixes.get("cdub", False)):
        act[lanes.index("C")][np.asarray(fixes["cdub"], bool)] = AI_DUB
    TAIL_N = [0]
    MISS_ = None
    lone_ = ai_lone_voice(os.path.join(work, "ai_map.npz"), lanes)
    if lone_ is not None and len(lone_) != act.shape[1]:
        lone_ = None
    if AI_MISSED_VOICE and "C" in lanes:
        try:
            mv_ = ai_missed_voice(work, ru_src, ru_idx, delays, lanes, tools.get("ffmpeg") or "ffmpeg")
        except Exception as e_:
            mv_ = None
            if not preview:
                log(f"  ! Голос, которого модель не слышит, — не проверен ({e_})")
        if mv_ is not None and len(mv_) == act.shape[1] and mv_.any():
            jc_ = lanes.index("C")
            mv_ = _missed_join(mv_, act[jc_] == AI_DUB)
            act[jc_][mv_] = AI_DUB
            MISS_ = mv_ if mv_.any() else None
            if lone_ is not None:
                lone_ = lone_ & ~mv_
            if not preview and mv_.any():
                ed_ = np.flatnonzero(np.diff(np.concatenate([[0], mv_.astype(np.int8), [0]])))
                sp_ = [(int(a_), int(b_)) for a_, b_ in zip(ed_[::2], ed_[1::2])]
                log(f"  Голос, которого модель не слышит (телефон, рация, динамик — речь в центре обеих дорожек): "
                    f"центр из дубляжа — {float(mv_.sum()) * AI_BLK / 48000:.1f} с; " + ", ".join(
                        f"{fmt_time(a_ * AI_BLK / 48000)}–{fmt_time(b_ * AI_BLK / 48000)}" for a_, b_ in sp_[:12]) +
                    (f" и ещё {len(sp_) - 12}" if len(sp_) > 12 else ""))
    act = ai_dub_lane_act(act, lanes, lone_)
    if not preview:
        log(f"  Дубляж в объекты: {float(np.sum(np.any(act == AI_DUB, 0))) * AI_BLK / 48000:.0f} с (речь и её "
            f"отзвук) — в объекты с английской речью, каждый сам по себе, остальное — оригинал")
        if lone_ is not None:
            lone_ = lone_ & ~np.any(act == AI_DUB, 0)
            if lone_.any():
                ed_ = np.flatnonzero(np.diff(np.concatenate([[0], lone_.astype(np.int8), [0]])))
                sp_ = [(int(a_), int(b_)) for a_, b_ in zip(ed_[::2], ed_[1::2])]
                log(f"  Голос без перевода (крик, смех, дыхание — в дубляже голоса нет): оригинал — "
                    f"{float(lone_.sum()) * AI_BLK / 48000:.1f} с; " + ", ".join(
                        f"{fmt_time(a_ * AI_BLK / 48000)}–{fmt_time(b_ * AI_BLK / 48000)}" for a_, b_ in sp_[:12]) +
                    (f" и ещё {len(sp_) - 12}" if len(sp_) > 12 else ""))
    try:
        with np.load(os.path.join(work, "ai_map.npz")) as z_:
            SV_IN_PLAN = "SV" in z_.files
            SVM_ = np.asarray(z_["SV"]).astype(bool) if SV_IN_PLAN else None
    except Exception:
        SV_IN_PLAN = False
        SVM_ = None
    VUP = {}
    SHL = {}
    DLGC = {}
    DLGQ = set()
    DLGV = {}
    DLGS = {}
    DOLV = None
    if np.any(act == AI_DUB):
        try:
            with np.load(os.path.join(work, "ai_map.npz")) as z_:
                E_, D_ = np.array(z_["E"], np.float64), np.array(z_["D"], np.float64)
                Es_ = Ds_ = None
                if AI_DUBOBJ_ROOM and AI_DUBOBJ_ROOM_GREST and "Es" in z_.files and "Ds" in z_.files:
                    Es_, Ds_ = np.array(z_["Es"], np.float64), np.array(z_["Ds"], np.float64)
            lv_ = 1e-9 * AI_BLK
            for j_, g_ in enumerate(lanes):
                if j_ < len(E_):
                    m_ = (E_[j_] > lv_) & (D_[j_] > lv_)
                    if np.count_nonzero(m_) >= 6:
                        if Es_ is not None and j_ < len(Es_) and j_ < len(Ds_):
                            q_ = 10 ** (AI_DUBOBJ_ROOM_GQ[0] / 10)
                            mq_ = m_ & (Es_[j_] <= q_ * E_[j_]) & (Ds_[j_] <= q_ * D_[j_])
                            if np.count_nonzero(mq_) >= AI_DUBOBJ_ROOM_GQ[1]:
                                m_ = mq_
                                DLGQ.add(g_)
                        DLGC[g_] = float(np.clip(10 * np.log10(E_[j_][m_].sum() / D_[j_][m_].sum()),
                                                 -AI_DUBOBJ_GMAX, AI_DUBOBJ_GMAX))
                        DLGV[g_] = DLGC[g_]
                        if AI_DUBOBJ_GCUT is not None and not STEREO_UP_ and Es_ is not None and j_ < len(Es_) and j_ < len(Ds_):
                            gc_ = _place_cut(E_[j_], Es_[j_], D_[j_], Ds_[j_])
                            if gc_ is not None:
                                DLGC[g_] = gc_
            if AI_DUBOBJ_GSCENE is not None and Es_ is not None and DLGC:
                n_ = min(len(lanes), len(E_), len(Es_), len(D_), len(Ds_))
                DLGS, sp_ = _loud_check(E_[:n_], Es_[:n_], D_[:n_], Ds_[:n_],
                                        {j_: DLGC[g_] for j_, g_ in enumerate(lanes[:n_]) if g_ in DLGC},
                                        lanes.index("C") if "C" in lanes else None)
                DLGS = {lanes[j_]: v_ for j_, v_ in DLGS.items()}
                if log is not None and not preview:
                    log("  Проверка громкости дубляжа: " + (
                        "мало звука без речи — одно значение на фильм" if sp_ is None else
                        f"ровная (по сценам расходится с оригиналом на {sp_:.0f} дБ) — одно значение на фильм" if not DLGS else
                        f"по сценам расходится с оригиналом на {sp_:.0f} дБ — громкость фона подстраивается по сценам"))
            if AI_DUBONLY is not None and AI_DUBONLY_LEVEL is not None and not STEREO_UP_ and Es_ is not None and "C" in lanes:
                DOLV = _dubonly_level(Es_[:len(lanes)], Ds_[:len(lanes)], SVM_,
                                      [10 ** ((DLGV.get(g_, 0.0) + AI_DUBOBJ_UP) / 20) for g_ in lanes[:len(Es_)]], lanes.index("C"))
                if DOLV is not None and log is not None and not preview:
                    log(f"  Речь, добавленная дубляжом, громче английской речи фильма — убавлена, до {DOLV.min():.1f} дБ")
            del E_, D_, Es_, Ds_
            if DLGC and log is not None and not preview:
                log("  Дубляж в объекты: громкость мест под оригинал, одна на весь фильм — " + ", ".join(
                    f"{'центр' if g == 'C' else g} {v:+.1f} дБ" for g, v in DLGC.items()) +
                    ("" if not DLGQ else " (по звуку без речи" + ("" if len(DLGQ) == len(DLGC) else ": " + ", ".join(
                        "центр" if g == "C" else g for g in DLGC if g in DLGQ)) + ")"))
        except Exception:
            DLGC, DLGV, DLGS, DOLV = {}, {}, {}, None

    def _sh_at(g, a_, n_):
        if g not in SHL:
            return None
        bi = np.clip((a_ + np.arange(n_)) // AI_BLK, 0, len(SHL[g]) - 1)
        sh = SHL[g][bi]
        return sh if np.any(sh) else None
    if fixes:
        if np.any(fixes.get("vup", 0)) and "C" in lanes:
            VUP["C"] = np.asarray(fixes["vup"], float)
        sl_ = fixes.get("shift_l")
        if sl_ is not None:
            for j, g in enumerate(lanes):
                if np.any(sl_[j]):
                    SHL[g] = np.round(np.asarray(sl_[j], float) * 48).astype(np.int64)
        vl = fixes.get("vup_l")
        if vl is not None:
            for j, g in enumerate(lanes):
                if np.any(vl[j]):
                    VUP[g] = VUP.get(g, 0.0) + np.asarray(vl[j], float)
    ci0 = (preview[0] // L) if preview else 0
    dub = _DubRange(tools["ffmpeg"], ru_src, ru_idx, exprs, delays, start=max(0, ci0 * L - P) if preview else 0)
    cfo = open(center_out, "wb") if (center_out and not start_pos and not preview) else None
    pv = []
    cdec = Decim3(cfo) if cfo else None
    e_all, e_rem = np.zeros(nch), np.zeros(nch)
    clipped = 0
    SIDEV_N = [0.0]
    ECHO_N = [0.0, 0]
    ROOM_N = [0.0, 0]
    LEV_N = [0.0, 0, 0.0]
    XT_ = {}
    SEAM_ = {}
    MIX_N = [0.0]
    V2P_N = [0.0]
    SPL_N = [0.0, 0]
    V2_N = [0, 0, 0.0, 0.0, 0.0, -99.0, 0]
    DON_N = [0.0, 0]
    PUNCH_N = [0, 0.0, 0.0, 0.0, 0]
    KEEPO_N = [0.0, 0.0, 0]
    QK_N = [0.0]
    OMX_N = [0.0]
    X71_N = [0.0, 0, 0, 0.0, 0.0, 0.0]
    TFM_N = [0.0, 0.0]
    t0 = time.time()
    stw = _StepWav(os.path.join(work, "Шаги ИИ")) if (_StepWav.on(total) and not preview and not start_pos
                                                       and probe is None) else None
    SPF_ = [None]
    by_obj = ai_by_obj(work)
    if not by_obj and probe is None:
        raise RuntimeError("Нет разметки ИИ по объектам (Kim по каждому объекту) — без неё режим «Дубляж в объекты» "
                           "собирать нельзя: английский останется в объектах, отголосков не будет. Нажмите «Начать "
                           "заново» — разметка по каналам возьмётся готовой, досчитаются только объекты.")
    try:
        upath = A["audio"] + ".undo"
        with open(A["audio"], "rb" if preview else "r+b") as fh:
            if not preview:
                _undo_restore(fh, upath, off, nch, start_pos, log)
            for ci, a in enumerate(range(0, total, L)):
                R.check()
                b = min(total, a + L)
                a0, b0 = max(0, a - P), min(total, b + P)
                n0, n = b0 - a0, b - a
                if preview and a >= preview[1]:
                    break
                if preview and ci < ci0:
                    continue
                t_rd = time.time()
                CKT[0] = t_rd
                dsig = dub.read(a0, b0)
                TIM["read"] += time.time() - t_rd
                if a < start_pos or (preview and b <= preview[0]):
                    continue
                c0, c1 = a0, b0
                ca0, cn = a0, n0
                a0, b0, n0 = c0, c1, c1 - c0
                t_rd = time.time()
                xp = av_read_caf32(fh, off, nch, a0, n0)
                TIM["read"] += time.time() - t_rd
                sl = slice(a - a0, a - a0 + n)
                if not preview:
                    if a > a0:
                        tl_ = XT_.pop(a, None)
                        if tl_ is None:
                            tl_ = _undo_tail(upath, nch, a, a - a0)
                        if tl_ is not None and len(tl_) >= a - a0:
                            xp[:a - a0] = tl_[len(tl_) - (a - a0):]
                        tl_ = None
                    XT_.clear()
                    XT_[b] = xp[sl][-min(n, P):].copy()
                ln, ww, _ = _ai_lanes(A, xp, a0, n0, lanes)
                RUA = {}

                CK("начало куска (мастер, места)")
                STC = {}
                if SPF_[0] is not None:
                    SPF_[0].close()
                SPF_[0] = _StemPrefetch(sdir, ci, cn, tools, R, _stem_order(sdir, ci, lanes))

                def st_(nm, _ci=ci, _o=a0 - ca0, _n=n0, _cn=cn):
                    if nm in STC:
                        v_ = STC[nm]
                        return None if v_ is None else np.asarray(v_, np.float64)
                    t_s = time.time()
                    v_ = SPF_[0].get(nm) if SPF_[0] is not None and SPF_[0].a[1] == _ci else _stem(sdir, _ci, nm, _cn, tools, R)
                    v_ = None if v_ is None else v_[_o:_o + _n]
                    STC[nm] = None if v_ is None else np.asarray(v_, np.float32)
                    TIM["stems"] += time.time() - t_s
                    return v_
                if preview and ci0 > 0 and not no_ru:
                    if "sync" not in RSY_:
                        try:
                            RSY_["sync"] = _ru_sync(dsig, st_, lanes, n0)
                        except Exception:
                            RSY_["sync"] = None
                        if os.environ.get("ATMOSDUB_DBG"):
                            print(f"DBGSYNC {RSY_['sync']}", flush=True)
                    if RSY_["sync"]:
                        dsig = [_vdelay(d_, np.full(len(d_), RSY_["sync"])) if np.any(d_) else d_ for d_ in dsig]
                for j_, b_ in ([] if SV_IN_PLAN else
                               _same_voice_blocks(st_, lanes, a - a0, a, n, act.shape[1])):
                    if act[j_, b_] != AI_KEEP:
                        act[j_, b_] = AI_KEEP
                        SAME_N[0] += 1
                W = {g: _act_w(act[j], AI_DUB, a, n) for j, g in enumerate(lanes)}
                x = xp[sl].copy()
                if steps and preview:
                    STP["sub"] = False
                    STP["lo"], STP["hi"] = max(0, preview[0] - a), max(0, min(b, preview[1]) - a)
                    rem = np.zeros((n, nch), np.float32)
                    CK("оригинал")
                rem = np.zeros((n, nch), np.float32)
                xb_ = None
                if AI_DUBOBJ_ALIGN and not no_ru:
                    try:
                        LAG_, lp_ = _dub_lag(ln, dsig, st_, lanes, a0, n0)
                    except Exception as e_:
                        LAG_, lp_ = None, []
                        log(f"  Дубляж в объекты: сдвиг дубляжа не найден ({e_})")
                    if LAG_ is not None:
                        dsig = [_vdelay(d_, LAG_) if np.any(d_) else d_ for d_ in dsig]
                        for g_ in lanes:
                            v_ = st_(f"ru{g_}")
                            if v_ is not None:
                                STC[f"ru{g_}"] = _vdelay(v_, LAG_).astype(np.float32)
                        v_ = None
                        ls_ = LAG_[sl] / 48.0
                        ALN_N.append((float(ls_.min()), float(ls_.max()), float(np.median(ls_)), len(lp_)))
                        if os.environ.get("ATMOSDUB_DBG"):
                            print("DBGLAG " + " ".join(f"{t_ / 48000:.0f}:{l_ / 48:+.1f}/{c_:.2f}" for t_, l_, c_ in lp_),
                                  flush=True)
                    LAG_ = None
                RUV = {}
                DEC = 480
                nd_ = (n + DEC - 1) // DEC
                CHG = set()
                MK = {}
                RUV = {}
                FLL_ = {}
                RUAF = {} if probe is not None else None
                o_ = a - a0
                nb0 = n0 // AI_BLK
                ENB = {}
                for j, g in enumerate(lanes):
                    if j >= len(dsig) or not np.any(dsig[j]):
                        continue
                    try:
                        e_ = st_(f"en{g}")
                    except Exception:
                        e_ = None
                    if e_ is None or len(e_) < n0 or not np.any(e_):
                        continue
                    eb_ = np.asarray(e_[:nb0 * AI_BLK], np.float64).reshape(nb0, AI_BLK)
                    ENB[g] = (j, eb_)
                if "C" in lanes and "C" not in ENB and AI_DUBONLY is not None and not no_ru and not STEREO_UP_:
                    j = lanes.index("C")
                    r_ = st_("ruC") if j < len(dsig) and np.any(dsig[j]) else None
                    if r_ is not None and np.any(r_):
                        ENB["C"] = (j, np.zeros((nb0, AI_BLK)))
                    r_ = None
                u_ = np.zeros(n0)
                for g in lanes:
                    if W[g] is not None:
                        u_[sl] = np.maximum(u_[sl], np.minimum(1.0, np.broadcast_to(np.asarray(W[g]), (n,))))
                if AI_SAME_MIX and u_.any():
                    try:
                        mx_ = _same_mix_blocks(st_, lanes, n0)
                    except Cancelled:
                        raise
                    except Exception as e_:
                        mx_ = None
                        log(f"  ! Общий звук оригинала и дубляжа не посчитан ({e_})")
                    if mx_ is not None and mx_.any():
                        km_ = np.repeat(1.0 - mx_.astype(np.float64), AI_BLK)
                        km_ = np.concatenate([km_, np.ones(n0 - len(km_))])[:n0]
                        u_ *= _box_same(km_, 4800)
                        MIX_N[0] += float(np.count_nonzero(mx_[o_ // AI_BLK:(o_ + n) // AI_BLK])) * AI_BLK / 48000
                DSJ = {}

                def _lin_(cv_, c0, c1):
                    tq_ = np.arange(c0, c1, DEC, dtype=np.float64) + DEC / 2
                    return np.repeat(np.interp(tq_, cv_[0], cv_[1]), DEC)[:c1 - c0]

                RUS0 = {}
                if not no_ru:
                    for g_ in lanes:
                        try:
                            r_s = st_(f"ru{g_}")
                        except Exception:
                            r_s = None
                        if r_s is not None and len(r_s) >= n0 and np.any(r_s):
                            RUS0[g_] = np.asarray(r_s[:n0], np.float32)
                    r_s = None
                    if AI_RU_TAIL and "C" in RUS0 and "C" in lanes and lanes.index("C") < len(dsig):
                        try:
                            RUS0["C"], tl_ = _ru_tail(RUS0["C"], dsig[lanes.index("C")], n0)
                            TAIL_N[0] += tl_
                        except Exception:
                            pass

                def _dseg_(g, j, i0, i1):
                    if j not in DSJ:
                        sh_ = _sh_at(g, a0, n0)
                        d0_ = np.asarray(dsig[j], np.float64)
                        if sh_ is not None:
                            d0_ = _shift_mix(d0_, 0, n0, sh_)
                        DSJ[j] = _warp_apply(d0_, a0, WARPS) if WARPS else d0_
                    d_ = DSJ[j][i0:i1]
                    if g in VUP and np.any(VUP[g][max(0, (a0 + i0) // AI_BLK - 1):(a0 + i1) // AI_BLK + 2]):
                        d_ = d_ * _blk_w(VUP[g], a0 + i0, i1 - i0)
                    return d_
                if ENB and nb0 >= 2:
                    tcb_ = (np.arange(nb0) + 0.5) * AI_BLK
                    ok_k = [k for k in range(nch) if names[k] != "LFE" and np.any(xp[:, k])]
                    if AI_DUBONLY is not None and not no_ru and not STEREO_UP_ and "C" in ENB and "C" in RUS0:
                        def _cen_(k):
                            oid_ = A["ids"][k] if k < len(A["ids"]) else None
                            if k == kc:
                                return True
                            if oid_ not in A["mpos"]:
                                return False
                            sq_, pq_ = A["mpos"][oid_]
                            jq_ = np.clip(np.searchsorted(sq_, a0 + tcb_, side="right") - 1, 0, len(sq_) - 1)
                            return bool(np.any(ao_pan71(np.asarray(pq_, np.float64)[jq_, :3])[:, 2] > 0.7))
                        if not any(_cen_(k) for k in ok_k):
                            ok_k = sorted(ok_k + [k for k in range(nch) if names[k] != "LFE" and k not in ok_k and _cen_(k)])
                    Wk_ = {}
                    for k in ok_k:
                        oid_ = A["ids"][k] if k < len(A["ids"]) else None
                        if k == kc or oid_ not in A["mpos"]:
                            if k == kc:
                                Wk_[k] = {"C": np.ones(nb0)}
                            continue
                        sp_, ps_ = A["mpos"][oid_]
                        ps_ = np.asarray(ps_, np.float64)[:, :3]
                        jq_ = np.clip(np.searchsorted(sp_, a0 + tcb_, side="right") - 1, 0, len(sp_) - 1)
                        G8_ = ao_pan71(ps_[jq_])
                        pw_ = {"FL": G8_[:, 0], "FR": G8_[:, 1], "C": G8_[:, 2],
                               "SL": np.sqrt(G8_[:, 6] ** 2 + G8_[:, 4] ** 2),
                               "SR": np.sqrt(G8_[:, 7] ** 2 + G8_[:, 5] ** 2)}
                        nrm_ = np.sqrt(sum(v_ ** 2 for v_ in pw_.values())) + 1e-12
                        Wk_[k] = {g2: v_ / nrm_ for g2, v_ in pw_.items() if g2 in ENB}
                    def _msb(e_, hw2):
                        c_ = np.concatenate([[0.0], np.cumsum(e_)])
                        ix_ = np.arange(len(e_))
                        return c_[np.minimum(len(e_), ix_ + hw2 + 1)] - c_[np.maximum(0, ix_ - hw2)]
                    gl_ = list(ENB.keys())
                    EBs_ = [ENB[g2][1] for g2 in gl_]
                    EE_ = np.zeros((nb0, len(gl_), len(gl_)))
                    for p_ in range(len(gl_)):
                        for q_ in range(p_, len(gl_)):
                            EE_[:, p_, q_] = EE_[:, q_, p_] = (EBs_[p_] * EBs_[q_]).sum(1)
                    lam_ = 1e-6 * np.trace(EE_, axis1=1, axis2=2)[:, None, None] * np.eye(len(gl_))[None] + 1e-20 * np.eye(len(gl_))[None]
                    EEi_ = np.linalg.inv(EE_ + lam_)
                    Ek_, Vk_, Fk_ = {}, {}, {}
                    VB_ = {}
                    CK_ = {}
                    for k in Wk_:
                        xb_ = np.asarray(xp[:nb0 * AI_BLK, k], np.float64).reshape(nb0, AI_BLK)
                        e_ = (xb_ ** 2).sum(1)
                        XE_ = np.stack([(xb_ * eb_).sum(1) for eb_ in EBs_], 1)
                        v_ = np.clip(np.einsum("bi,bij,bj->b", XE_, EEi_, XE_), 0.0, e_)
                        if AI_DUBOBJ_TFK:
                            CK_[k] = np.einsum("bij,bj->bi", EEi_, XE_)
                        Ek_[k] = _msb(e_, int(AI_DUBOBJ_SPV))
                        hf_ = int(AI_DUBOBJ_SPF)
                        Fk_[k] = np.lib.stride_tricks.sliding_window_view(
                            np.pad(e_, hf_, mode="edge"), 2 * hf_ + 1).min(1) * (2 * int(AI_DUBOBJ_SPV) + 1)
                        Vk_[k] = {"_": _msb(v_, int(AI_DUBOBJ_SPV))}
                        VB_[k] = (v_, e_)
                        xb_ = XE_ = None
                    EE_ = EEi_ = EBs_ = None
                    VB7_ = {}
                    if AI_X71:
                        try:
                            VB7_ = _x71_proj(A, xp, a0, nb0, tcb_, Wk_, st_)
                        except Cancelled:
                            raise
                        except Exception as e_:
                            VB7_ = {}
                            log(f"  ! Сверка с голосом 7.1 не посчитана ({e_}) — без неё, как в 1.51.77")
                        X71_N[1 if VB7_ else 2] += 1
                        for c7_ in AI_71_CH:
                            STC.pop(f"e7{c7_}", None)
                    GL_ = {g2: 10 ** ((DLGC.get(g2, 0.0) + AI_DUBOBJ_UP) / 20) for g2 in ENB}
                    GV_ = {g2: 10 ** ((DLGV.get(g2, 0.0) + AI_DUBOBJ_UP) / 20) for g2 in ENB}
                    a_s, a_e = o_, o_ + n
                    uu_ = u_[a_s:a_e]
                    if uu_.any():
                        OUT_ = {k: np.zeros(n, np.float32) for k in Wk_}
                        FILL_ = {k: np.zeros(n, np.float32) for k in Wk_ if k != kc} if AI_FLOOR and not POOR_ else None
                        DBV_ = {}
                        RV_ = {k: np.zeros(n, np.float32) for k in Wk_}
                        Vt_ = {k: sum(Vk_[k].values()) for k in Wk_}
                        Mk_ = {}
                        for k in Wk_:
                            m0_ = np.maximum(Ek_[k] - Vt_[k], 0.0)
                            fv_ = np.clip(Vt_[k] / (Ek_[k] + 1e-30), 0.0, 1.0)
                            Mk_[k] = (1 - fv_) * m0_ + fv_ * np.minimum(m0_, Fk_[k])
                        VW_ = {}
                        PAUSE_ = None
                        if "C" in RUS0 and (AI_DUBOBJ_SIDEV or AI_DUBOBJ_PCAP is not None):
                            cb_ = np.asarray(RUS0["C"][:nb0 * AI_BLK], np.float64).reshape(nb0, AI_BLK)
                            ecb_ = (cb_ ** 2).sum(1)
                            hw_ = int(AI_DUBOBJ_SPV)
                            mxc_ = np.lib.stride_tricks.sliding_window_view(
                                np.pad(ecb_, hw_, mode="edge"), 2 * hw_ + 1).max(1)
                            gate_ = (ecb_ > mxc_ * 10 ** (-AI_DUBOBJ_REVDB / 10)).astype(np.float64)
                            PAUSE_ = (gate_ < 0.5) & (mxc_ > 0)
                            for g2 in ENB:
                                if g2 == "C" or g2 not in RUS0:
                                    continue
                                xb2_ = np.asarray(RUS0[g2][:nb0 * AI_BLK], np.float64).reshape(nb0, AI_BLK)
                                w8_ = np.zeros(nb0)
                                if AI_DUBOBJ_SIDEV:
                                    es_ = (xb2_ ** 2).sum(1)
                                    cc_ = (cb_ * xb2_).sum(1) / (np.sqrt(ecb_ * es_) + 1e-20)
                                    q_ = int(AI_DUBOBJ_SIDEQ)
                                    cmx_ = np.lib.stride_tricks.sliding_window_view(
                                        np.pad(ecb_, q_, mode="edge"), 2 * q_ + 1).max(1)
                                    emx_ = np.max(es_) + 1e-30
                                    sd_ = ((es_ > ecb_ * 10 ** (AI_DUBOBJ_SIDEDB / 10)) & (cc_ < 0.3)
                                           & (cmx_ < es_ * 0.01) & (es_ > emx_ * 1e-4)).astype(np.float64)
                                    if sd_.any():
                                        sd_ = np.convolve(np.pad(sd_, 1, mode="edge"), np.ones(3) / 3, "valid")
                                        w8_ = np.maximum(w8_, np.clip(sd_ * 1.5, 0.0, 1.0))
                                        SIDEV_N[0] += float((sd_ > 0.5).sum()) * AI_BLK / 48000
                                if w8_.any():
                                    VW_[g2] = w8_
                                xb2_ = None
                            cb_ = None
                            if os.environ.get("ATMOSDUB_DBG"):
                                print("DBG8 доли голоса каналов: " + ", ".join(
                                    f"{g2} {float(np.mean(v_)):.2f}" for g2, v_ in VW_.items()), flush=True)
                        SV_ = sum(Vt_.values()) + 1e-30
                        emax_ = max(float(np.max(Ek_[k])) for k in Wk_) + 1e-30
                        hasv_ = np.clip(SV_ / (1e-4 * emax_), 0.0, 1.0)
                        QK_ = {}
                        if AI_QK and "C" in RUS0 and not no_ru:
                            VO_ = {}
                            for k9_ in Wk_:
                                if k9_ == kc:
                                    continue
                                vo9_ = st_(f"ch{k9_:03d}") if k9_ in ww else st_(f"ob{k9_:03d}")
                                if vo9_ is None:
                                    vo9_ = st_(f"ch{k9_:03d}")
                                if vo9_ is not None:
                                    VO_[k9_] = vo9_
                            QK_ = _quiet_keep(VO_, lambda k9_: True, RUS0["C"], nb0)
                            VO_ = None
                        KVO_ = {}
                        def _kdv_(k):
                            l1_, h1_, l2_, h2_ = AI_DUBOBJ_KEEPO
                            sh_ = Vt_[k] / SV_
                            fr_ = Vt_[k] / (Ek_[k] + 1e-30)
                            dv_ = np.clip((sh_ - l1_) / (h1_ - l1_), 0.0, 1.0)
                            if l2_ is not None:
                                dv_ = np.maximum(dv_, np.clip((fr_ - l2_) / (h2_ - l2_), 0.0, 1.0))
                            vo_ = None
                            if AI_DUBOBJ_KEEPO_OBJ is not None:
                                vo_ = st_(f"ch{k:03d}") if (k in ww or k == kc) else st_(f"ob{k:03d}")
                                if vo_ is None and not (k in ww or k == kc):
                                    vo_ = st_(f"ch{k:03d}")
                            if vo_ is not None and len(vo_) >= nb0 * AI_BLK:
                                ev_ = _msb((np.asarray(vo_[:nb0 * AI_BLK], np.float64) ** 2).reshape(nb0, AI_BLK).sum(1), 0 if AI_DUBOBJ_KEEPO_TIGHT else 1)
                                ex_ = _msb((np.asarray(xp[:nb0 * AI_BLK, k], np.float64) ** 2).reshape(nb0, AI_BLK).sum(1), 0 if AI_DUBOBJ_KEEPO_TIGHT else 1)
                                rdb_ = 10 * np.log10(ev_ / (ex_ + 1e-30) + 1e-12)
                                lo_o, hi_o = AI_DUBOBJ_KEEPO_OBJ
                                on_o = ex_ > AI_BLK * 1e-6
                                if AI_DUBOBJ_KEEPO_FLOOR and int(np.count_nonzero(on_o)) >= 4:
                                    fl_o = float(np.percentile(rdb_[on_o], AI_DUBOBJ_KEEPO_FLOOR[0]))
                                    wd_o = hi_o - lo_o
                                    lo_o = min(max(lo_o, fl_o + AI_DUBOBJ_KEEPO_FLOOR[1]), AI_DUBOBJ_KEEPO_FLOOR[2])
                                    hi_o = min(lo_o + wd_o, AI_DUBOBJ_KEEPO_FLOOR[3])
                                dv_ = np.clip((rdb_ - lo_o) / (hi_o - lo_o), 0.0, 1.0)
                                KVO_[k] = (ev_, ex_)
                                dv_[ex_ <= 1e-12] = 1.0
                                KEEPO_N[2] += 1
                            if AI_X71 and k in VB7_:
                                vb_, eb_ = VB7_[k]
                                fx_ = np.clip((vb_ / (eb_ + 1e-30) - AI_X71_F[0]) / (AI_X71_F[1] - AI_X71_F[0]), 0.0, 1.0) * \
                                      np.clip((10 * np.log10(vb_ / AI_BLK + 1e-30) - AI_X71_A[0]) / (AI_X71_A[1] - AI_X71_A[0]), 0.0, 1.0)
                                X71_N[0] += float(np.sum(np.maximum(fx_ - dv_, 0.0)[a_s // AI_BLK:-(-a_e // AI_BLK)])) * AI_BLK / 48000
                                dv_ = np.maximum(dv_, fx_)
                            if k in QK_:
                                QK_N[0] += float(np.sum(np.minimum(dv_, QK_[k]))) * AI_BLK / 48000
                                dv_ = dv_ * (1.0 - QK_[k])
                            if AI_DUBOBJ_KEEPO_HOLD and not AI_DUBOBJ_KEEPO_TIGHT:
                                hh_ = int(AI_DUBOBJ_KEEPO_HOLD)
                                dv_ = np.lib.stride_tricks.sliding_window_view(
                                    np.pad(dv_, hh_, mode="edge"), 2 * hh_ + 1).max(1)
                            return dv_
                        DVK_ = {k: _kdv_(k) for k in Wk_ if AI_DUBOBJ_KEEPO is not None and k != kc}
                        if MISS_ is not None and DVK_:
                            bi_m = a0 // AI_BLK + np.arange(nb0)
                            mm_ = np.zeros(nb0, bool)
                            okm_ = (bi_m >= 0) & (bi_m < len(MISS_))
                            mm_[okm_] = MISS_[bi_m[okm_]]
                            if mm_.any():
                                for k in DVK_:
                                    wc_ = Wk_.get(k, {}).get("C")
                                    if wc_ is not None:
                                        DVK_[k] = np.where(mm_, np.maximum(DVK_[k], np.clip((np.asarray(wc_) - 0.3) / 0.4, 0.0, 1.0)), DVK_[k])
                        SPO_ = {}
                        if AI_SAME_PLACE and DVK_:
                            try:
                                def _spd_(g2, j2):
                                    if j2 >= len(dsig) or not np.any(dsig[j2]):
                                        return None
                                    return _dseg_(g2, j2, 0, nb0 * AI_BLK)
                                spo_, _ = _same_place_objs(A, xp, nb0, a0, lanes, _spd_, DVK_)
                            except Cancelled:
                                raise
                            except Exception as e_:
                                spo_ = {}
                                if not SPL_N[1]:
                                    log(f"  ! Места без перевода в дубляже не посчитаны ({e_})")
                                SPL_N[1] = 1
                            bw0_, bw1_ = a_s // AI_BLK, -(-a_e // AI_BLK)
                            SPO_ = spo_
                            for k, sm_ in spo_.items():
                                if k in DVK_:
                                    ch_ = sm_ & (DVK_[k] > 0)
                                    SPL_N[0] += float(np.count_nonzero(ch_[bw0_:bw1_])) * AI_BLK / 48000
                                    DVK_[k] = np.where(sm_, 0.0, DVK_[k])
                        if AI_GONE and DVK_ and ENB and (RUS0 or not STEREO_UP_) and not no_ru:
                            gd0_, gd1_, gd2_, gd3_, gd4_ = AI_GONE
                            GR_ = {}
                            for g2 in ENB:
                                if g2 == "C" or g2 not in ln:
                                    continue
                                eo_ = 10 * np.log10((ENB[g2][1] ** 2).mean(1) + 1e-30)
                                if not np.any(eo_ > gd0_):
                                    continue
                                if STEREO_UP_:
                                    if g2 not in RUS0 or len(RUS0[g2]) < nb0 * AI_BLK:
                                        continue
                                    er_ = (np.asarray(RUS0[g2][:nb0 * AI_BLK], np.float64).reshape(nb0, AI_BLK) ** 2).mean(1)
                                    er_ = 10 * np.log10(np.lib.stride_tricks.sliding_window_view(np.pad(er_, 1, mode="edge"), 3).max(1) + 1e-30)
                                    gm_ = (eo_ > gd0_) & (er_ < eo_ - AI_GONE_UP)
                                    if SVM_ is not None and g2 in lanes and lanes.index(g2) < SVM_.shape[0]:
                                        bi_g = a0 // AI_BLK + np.arange(nb0)
                                        sv_g = np.zeros(nb0, bool)
                                        okg_ = (bi_g >= 0) & (bi_g < SVM_.shape[1])
                                        sv_g[okg_] = SVM_[lanes.index(g2)][bi_g[okg_]]
                                        sv_g[1:] |= sv_g[:-1].copy()
                                        sv_g[:-1] |= sv_g[1:].copy()
                                        gm_ = (eo_ > gd0_) & (gm_ | ~sv_g)
                                else:
                                    sg_ = _voice_gone(ln[g2], dsig[ENB[g2][0]][:nb0 * AI_BLK], ENB[g2][1].ravel())
                                    gm_ = (eo_ > gd0_) & (sg_ >= gd1_)
                                if gm_.any():
                                    GR_[g2] = gm_
                            if GR_:
                                for k in DVK_:
                                    if k not in KVO_ or k not in Wk_:
                                        continue
                                    ev_, ex_ = KVO_[k]
                                    okv_ = (10 * np.log10(ev_ / AI_BLK + 1e-30) > gd2_) & (10 * np.log10(ev_ / (ex_ + 1e-30) + 1e-30) > gd3_)
                                    gk_ = np.zeros(nb0, bool)
                                    for g2, gm_ in GR_.items():
                                        w_ = Wk_[k].get(g2)
                                        if w_ is not None:
                                            gk_ |= gm_ & (np.asarray(w_[:nb0], np.float64) ** 2 >= gd4_)
                                    add_ = okv_[:nb0] & gk_ & (np.asarray(DVK_[k]) < 1.0)
                                    if add_.any():
                                        X71_N[5] += float(np.sum((1.0 - np.asarray(DVK_[k]))[add_][(np.where(add_)[0] >= a_s // AI_BLK) & (np.where(add_)[0] < -(-a_e // AI_BLK))])) * AI_BLK / 48000
                                        DVK_[k] = np.where(add_, 1.0, DVK_[k])
                        if AI_GAPF and DVK_ and ENB:
                            sp_ = sum((ENB[g2][1] ** 2).sum(1) for g2 in ENB) / AI_BLK
                            sp_ = np.lib.stride_tricks.sliding_window_view(np.pad(sp_, 2, mode="edge"), 5).max(1)
                            talk_ = 10 * np.log10(sp_ + 1e-30) > AI_GAPF_DB
                            for k in DVK_:
                                dv_ = np.asarray(DVK_[k], np.float64)
                                on_ = dv_ >= 0.5
                                new_ = on_.copy()
                                ix_ = np.where(on_)[0]
                                for a_, b_ in zip(ix_[:-1], ix_[1:]):
                                    if 1 < b_ - a_ <= AI_GAPF + 1:
                                        new_[a_ + 1:b_] = True
                                for d_ in range(1, int(AI_GAPF_N) + 1):
                                    new_[:-d_] |= on_[d_:]
                                    new_[d_:] |= on_[:-d_]
                                add_ = new_ & ~on_ & talk_
                                if add_.any():
                                    X71_N[3] += float(np.sum((1.0 - dv_)[add_][(np.where(add_)[0] >= a_s // AI_BLK) & (np.where(add_)[0] < -(-a_e // AI_BLK))])) * AI_BLK / 48000
                                    dv_ = np.where(add_, 1.0, dv_)
                                    DVK_[k] = dv_
                        def dofr_():
                            F_ = 480
                            nf_ = n0 // F_
                            en2_, ru2_, x2_, svf_ = {}, {}, {}, {}
                            bif_ = (a0 + np.arange(nf_) * F_ + F_ // 2) // AI_BLK
                            for g2 in lanes:
                                r_ = RUS0.get(g2)
                                r_ = None if r_ is None or len(r_) < nf_ * F_ else np.asarray(r_[:nf_ * F_], np.float64).reshape(nf_, F_)
                                e_ = st_(f"en{g2}") if g2 in GL_ else None
                                e_ = None if e_ is None or len(e_) < nf_ * F_ else np.asarray(e_[:nf_ * F_], np.float64).reshape(nf_, F_)
                                if r_ is not None:
                                    ru2_[g2] = (r_ ** 2).mean(1)
                                if e_ is not None:
                                    en2_[g2] = (e_ ** 2).mean(1)
                                if r_ is not None and e_ is not None:
                                    x2_[g2] = (r_ * e_).mean(1)
                                if SVM_ is not None and lanes.index(g2) < SVM_.shape[0]:
                                    okf_ = (bif_ >= 0) & (bif_ < SVM_.shape[1])
                                    svf_[g2] = np.zeros(nf_, bool)
                                    svf_[g2][okf_] = SVM_[lanes.index(g2)][bif_[okf_]]
                                r_ = e_ = None
                            ban_ = None
                            if MISS_ is not None:
                                okf_ = (bif_ >= 0) & (bif_ < len(MISS_))
                                ban_ = np.zeros(nf_, bool)
                                ban_[okf_] = MISS_[bif_[okf_]]
                            return _dubonly_frames(en2_, ru2_, x2_, svf_, ban_, nf_, quiet=not STEREO_UP_)
                        DOFR_ = []
                        OTH_ = None
                        if AI_OTHER_MIX and DVK_ and "C" in RUS0 and not STEREO_UP_ and not no_ru:
                            mb_ = lambda v_: (np.asarray(v_[:nb0 * AI_BLK], np.float64).reshape(nb0, AI_BLK) ** 2).mean(1)
                            rc_ = np.asarray(RUS0["C"][:nb0 * AI_BLK], np.float64)
                            if AI_DUBONLY is not None:
                                try:
                                    DOFR_.append(dofr_())
                                    if DOFR_[0] is not None:
                                        rc_ = rc_ * (1.0 - np.interp(np.arange(len(rc_)), (np.arange(n0 // 480) + 0.5) * 480, DOFR_[0][0]))
                                except Cancelled:
                                    raise
                                except Exception:
                                    DOFR_.clear()
                            rn_ = mb_(rc_) > sum(mb_(dsig[ENB[g2][0]]) for g2 in ENB) * 10 ** (AI_OTHER_MIX[2] / 10) + 1e-12
                            rc_ = None
                            hw_ = int(AI_OTHER_MIX[3])
                            need_ = np.lib.stride_tricks.sliding_window_view(np.pad(rn_, hw_, mode="edge"), 2 * hw_ + 1).max(1) < 1
                            need_ &= np.max([np.asarray(v_)[:nb0] for v_ in DVK_.values()], 0) > 0
                            gs_ = [g2 for g2 in ENB if g2 != "C" and g2 in ln and g2 in RUS0]
                            if need_.any() and gs_:
                                oth_ = _other_mix({g2: np.asarray(ln[g2][:nb0 * AI_BLK], np.float32) - ENB[g2][1].ravel().astype(np.float32) for g2 in gs_},
                                                  {g2: np.asarray(dsig[ENB[g2][0]][:nb0 * AI_BLK], np.float32) - RUS0[g2][:nb0 * AI_BLK] for g2 in gs_}, need_)
                                if os.environ.get("ATMOSDUB_DBG"):
                                    print(f"DBGOMX {a0 / 48000:.0f}с: без русской речи рядом {int(need_.sum())} блоков, дубляж — другой звук {int(oth_.sum())}", flush=True)
                                if oth_.any():
                                    OTH_ = np.repeat(oth_.astype(np.float64), AI_BLK)
                                    OTH_ = np.concatenate([OTH_, np.full(max(0, n0 - len(OTH_)), OTH_[-1])])[:n0]
                                    OTH_ = 1.0 - np.clip(2.0 * _box_same(np.pad(OTH_, 12000, mode="edge"), 24000)[12000:-12000] - 1.0, 0.0, 1.0)[a_s:a_e]
                                for k in DVK_:
                                    OMX_N[0] += float(np.sum((np.asarray(DVK_[k])[:nb0] * oth_)[a_s // AI_BLK:-(-a_e // AI_BLK)])) * AI_BLK / 48000
                                    DVK_[k] = np.where(oth_, 0.0, DVK_[k])
                        SPR_ = {}
                        if SPO_ and not STEREO_UP_:
                            for k, m_ in list(SPO_.items()):
                                if k in DVK_:
                                    m_ = np.asarray(m_, bool)
                                    bk_ = m_ & (np.asarray(DVK_[k])[:len(m_)] >= 0.5)
                                    if bk_.any():
                                        SPR_[k] = bk_
                                        SPO_[k] = m_ & ~bk_
                        if AI_DUB_STEREO_SIDE is not None and STEREO_UP_ and DVK_:
                            f0_, f1_ = AI_DUB_STEREO_SIDE
                            for k in DVK_:
                                fk_ = sum(np.asarray(Wk_[k][g2], np.float64) for g2 in ("SL", "SR") if g2 in Wk_.get(k, {}))
                                if np.any(fk_):
                                    DVK_[k] = DVK_[k] * (1.0 - np.clip((fk_ - f0_) / (f1_ - f0_), 0.0, 1.0))
                        def _rv_(g2, c0, c1):
                            if not (g2 in RUS0 and (g2 == "C" or not AI_DUBOBJ_RVC
                                                    or "C" not in RUS0 or g2 in VW_)):
                                return None
                            v_ = np.asarray(RUS0[g2][c0:c1], np.float64) * GV_[g2]
                            if g2 in VW_:
                                v_ = v_ * _lin_((tcb_, VW_[g2]), c0, c1)
                            if g2 in VUP and np.any(VUP[g2]):
                                v_ = v_ * _blk_w(VUP[g2], a0 + c0, c1 - c0)
                            return v_
                        R_ = np.zeros(n)
                        RP_ = [np.zeros(c1_ - c0_) if c1_ > c0_ else None
                               for c0_, c1_ in ((0, a_s), (a_e, nb0 * AI_BLK))]
                        for g2 in ENB:
                            for i_, (c0_, c1_) in enumerate(((0, a_s), (a_e, nb0 * AI_BLK))):
                                if RP_[i_] is not None:
                                    v_ = _rv_(g2, c0_, c1_)
                                    if v_ is not None:
                                        RP_[i_] += v_
                                    v_ = None
                            j2 = ENB[g2][0]
                            gl_g = GL_[g2]
                            if g2 in DLGS:
                                tq_ = np.arange(a0 + a_s, a0 + a_e, DEC, dtype=np.float64) + DEC / 2
                                gl_g = np.interp(tq_, (np.arange(len(DLGS[g2])) + 0.5) * AI_BLK, DLGS[g2])
                                gl_g = np.repeat(10 ** ((gl_g + AI_DUBOBJ_UP) / 20), DEC)[:a_e - a_s]
                            D_ = _dseg_(g2, j2, a_s, a_e) * gl_g
                            Rv_ = _rv_(g2, a_s, a_e)
                            Mx_ = D_ if Rv_ is None else D_ - Rv_ if gl_g is GL_[g2] and GV_[g2] == GL_[g2] else D_ - Rv_ * (gl_g / GV_[g2])
                            if FILL_ is not None and g2 != "C":
                                for k9_ in FILL_:
                                    if g2 in Wk_.get(k9_, {}) and np.any(Wk_[k9_][g2]):
                                        FILL_[k9_] += (_lin_((tcb_, Wk_[k9_][g2]), a_s, a_e) * Mx_).astype(np.float32)
                            ks_ = [k for k in Wk_ if g2 in Wk_[k] and Wk_[k][g2].any()]
                            if Rv_ is not None:
                                R_ += Rv_
                            if not ks_:
                                continue
                            sm_ = sum(Wk_[k][g2] ** 2 * Mk_[k] for k in ks_) + 1e-30
                            se_ = sum(Wk_[k][g2] ** 2 * Ek_[k] for k in ks_) + 1e-30
                            if os.environ.get("ATMOSDUB_DBG"):
                                print(f"DBG6 {g2}: дубляж×GL {10*np.log10(np.mean(D_**2)+1e-30):.1f} "
                                      f"остальное {10*np.log10(np.mean(Mx_**2)+1e-30):.1f} | ориг. канал (Σw²E) "
                                      f"{10*np.log10(np.sum(se_)/(len(se_)*AI_BLK*3)+1e-30):.1f} "
                                      f"его остальное (Σw²M) {10*np.log10(np.sum(sm_)/(len(sm_)*AI_BLK*3)+1e-30):.1f} "
                                      f"GL {20*np.log10(GL_[g2]):+.1f}", flush=True)
                            for k in ks_:
                                w2_ = Wk_[k][g2]
                                am_ = np.where(sm_ > 1e-20, w2_ * Mk_[k] / sm_,
                                               w2_ * Ek_[k] / se_)
                                am_ = np.minimum(am_, AI_DUBOBJ_SPMAX)
                                if not POOR_:
                                    OUT_[k] += (Mx_ * _lin_((tcb_, am_), a_s, a_e)).astype(np.float32)
                                if os.environ.get("ATMOSDUB_DBGV"):
                                    nbm_ = n // AI_BLK
                                    mxe_ = np.zeros(nb0)
                                    mxe_[o_ // AI_BLK:o_ // AI_BLK + nbm_] = (np.asarray(Mx_[:nbm_ * AI_BLK], np.float64).reshape(nbm_, AI_BLK) ** 2).mean(1)
                                    DBV_.setdefault(k, {})[g2] = (np.asarray(am_).copy(), mxe_)
                                if Rv_ is not None:
                                    ae_ = np.minimum(w2_ * Ek_[k] / se_, AI_DUBOBJ_SPMAX) * (1 - hasv_)
                                    if ae_.any():
                                        pv_ = (Rv_ * _lin_((tcb_, ae_), a_s, a_e)).astype(np.float32)
                                        OUT_[k] += pv_
                                        RV_[k] += pv_
                                        pv_ = None
                            D_ = Rv_ = Mx_ = None
                        ER_ = np.zeros(nb0)
                        nbs_ = n // AI_BLK
                        ER_[o_ // AI_BLK:o_ // AI_BLK + nbs_] = (R_[:nbs_ * AI_BLK].reshape(nbs_, AI_BLK) ** 2).sum(1)
                        if RP_[0] is not None and a_s % AI_BLK == 0:
                            ER_[:a_s // AI_BLK] = (RP_[0].reshape(-1, AI_BLK) ** 2).sum(1)
                        if RP_[1] is not None and a_e % AI_BLK == 0:
                            ER_[a_e // AI_BLK:] = (RP_[1].reshape(-1, AI_BLK) ** 2).sum(1)
                        ERF_ = None
                        if AI_DUBOBJ_PUNCH and a_s % DEC == 0 and (RP_[1] is None or a_e % DEC == 0):
                            ERF_ = np.concatenate([(v_[:len(v_) // DEC * DEC].reshape(-1, DEC) ** 2).sum(1)
                                                   for v_ in (RP_[0], R_, RP_[1]) if v_ is not None])
                        RP2_ = RP_ if AI_DUBOBJ_V2 else None
                        RP_ = None
                        swv_ = SV_ + 1e-30
                        swr_ = _msb(ER_, int(AI_DUBOBJ_SPV)) + 1e-30
                        gR_ = np.clip(np.sqrt(swv_ / swr_), 10 ** (-24 / 20), 10 ** (AI_DUBOBJ_GMAX / 20)) * 10 ** (AI_DUBOBJ_UP / 20)
                        if os.environ.get("ATMOSDUB_DBGV"):
                            t0v_, t1v_ = (float(x_) for x_ in os.environ["ATMOSDUB_DBGV"].split(","))
                            for b_ in range(nb0):
                                tb_ = (a0 + tcb_[b_]) / 48000
                                if t0v_ <= tb_ <= t1v_:
                                    kk_ = max(Wk_, key=lambda k: Vt_[k][b_])
                                    if kk_ in DBV_:
                                        i0_ = int(tcb_[b_] - AI_BLK / 2) - a_s
                                        i1_ = i0_ + AI_BLK
                                        if 0 <= i0_ and i1_ <= n:
                                            print(f"DBGV2 {tb_:6.2f} объект {kk_}: " + " ".join(
                                                f"{g3}:{10*np.log10(v3[1][b_]*v3[0][b_]**2+1e-30):.0f}(доля {v3[0][b_]:.2f})"
                                                for g3, v3 in DBV_[kk_].items()) +
                                                f" | голос {10*np.log10(np.mean((R_[i0_:i1_]*Vt_[kk_][b_]/SV_[b_]*hasv_[b_]*gR_[b_])**2)+1e-30):.0f}"
                                                f" | итог {10*np.log10(np.mean(OUT_[kk_][i0_:i1_].astype(np.float64)**2)+1e-30):.0f}", flush=True)
                                    print(f"DBGV {tb_:6.2f} англ {10*np.log10(SV_[b_]+1e-30):6.1f} рус {10*np.log10(ER_[b_]+1e-30):6.1f} "
                                          f"gR {20*np.log10(gR_[b_]):+5.1f} hasv {hasv_[b_]:.2f} гл.объект {kk_} {Vt_[kk_][b_]/SV_[b_]:.2f}", flush=True)
                        EW_, EV_ = {}, {}
                        PV_, PW_ = {}, {}
                        EEN_ = None
                        STO2_ = None
                        if (AI_DUBOBJ_ECHO or AI_DUBOBJ_ROOM or AI_DUBOBJ_PUNCH) and by_obj and "C" in RUS0:
                            def _ost_(k):
                                for nm_ in ((f"ch{k:03d}", f"ob{k:03d}") if k in ww else (f"ob{k:03d}", f"ch{k:03d}")):
                                    if nm_ not in STC:
                                        st_(nm_)
                                    if STC.get(nm_) is not None:
                                        return STC[nm_]
                                return None
                            sto_ = {k: _ost_(k) for k in Wk_ if k != kc}
                            if AI_DUBOBJ_PUNCH and ERF_ is not None:
                                EEN_ = np.zeros(len(ERF_))
                                for k in Wk_:
                                    v_ = sto_[k] if k in sto_ else _ost_(k)
                                    if v_ is not None and len(v_) >= len(ERF_) * DEC:
                                        EEN_ += (np.asarray(v_[:len(ERF_) * DEC], np.float64).reshape(-1, DEC) ** 2).sum(1)
                                v_ = None
                            SH_ = {}
                            if AI_DUBOBJ_ECHO:
                                try:
                                    EW_, EV_ = _dubobj_echo(sto_, RUS0["C"], R.check, share=SH_, plan=AI_DUBOBJ_ROOM)
                                except Cancelled:
                                    raise
                                except Exception as e_:
                                    EW_, EV_ = {}, {}
                                    if not ECHO_N[1]:
                                        ECHO_N[1] = 1
                                        log(f"  ! Отголоски голоса посчитать не удалось ({e_}) — голос разложен без них")
                            if AI_DUBOBJ_ROOM:
                                try:
                                    sm_ = ([(0, o_ + min(P, total - a), o_)] if o_ > 0 else []) + \
                                          ([(o_ + n - P, n0, o_ + n)] if b < total and o_ + n >= P else [])
                                    PV_, PW_ = _dubobj_room(sto_, RUS0["C"], R.check, sm_, EW_, orig={k: xp[:, k] for k in sto_},
                                                            share=SH_ if SH_.get("W") is not None else None)
                                except Cancelled:
                                    raise
                                except Exception as e_:
                                    PV_, PW_ = {}, {}
                                    if not ROOM_N[1]:
                                        ROOM_N[1] = 1
                                        log(f"  ! «Комнату» голоса посчитать не удалось ({e_}) — голос разложен без неё")
                            if AI_DUBOBJ_ECHO and SH_.get("W") is not None:
                                try:
                                    EW_, EV_ = _dubobj_echo(sto_, RUS0["C"], R.check, share=SH_)
                                except Cancelled:
                                    raise
                                except Exception as e_:
                                    EW_, EV_ = {}, {}
                                    if not ECHO_N[1]:
                                        ECHO_N[1] = 1
                                        log(f"  ! Отголоски голоса посчитать не удалось ({e_}) — голос разложен без них")
                            SH_ = None
                            if AI_DUBOBJ_V2:
                                STO2_ = {k: (sto_[k] if k in sto_ else _ost_(k)) for k in Wk_}
                            sto_ = None
                        if EW_ or PV_:
                            erc_ = (np.asarray(RUS0["C"][:nb0 * AI_BLK], np.float64).reshape(nb0, AI_BLK) ** 2).sum(1)
                            efl_ = _msb(erc_, int(AI_DUBOBJ_SPV)) * 10 ** (AI_DUBOBJ_ECHO_FLOOR / 10)
                            VM_ = np.maximum.reduce([Vt_[k] for k in Wk_])
                        bo_ = o_ // AI_BLK
                        if PV_ and AI_DUBOBJ_ROOM_LEVEL:
                            rl_ = np.zeros(nb0)
                            for k in Wk_:
                                vl_ = PW_[k][:nb0] if k in PW_ else np.zeros(nb0)
                                if k in EW_:
                                    vl_ = np.maximum(vl_, EW_[k][:nb0])
                                rl_ += vl_ * Vt_[k] * (1.0 - Vt_[k] / (VM_ + 1e-30))
                            kl_ = np.sqrt(np.minimum(1.0 + rl_ / (VM_ + 1e-30), 10 ** (AI_DUBOBJ_GMAX / 10)))
                            gR_ = gR_ * kl_
                            kl_ = 20 * np.log10(kl_[bo_:bo_ + nbs_][hasv_[bo_:bo_ + nbs_] > 0.5])
                            if len(kl_):
                                LEV_N[0] += float(kl_.sum())
                                LEV_N[1] += len(kl_)
                                LEV_N[2] = max(LEV_N[2], float(kl_.max()))
                            rl_ = vl_ = kl_ = None
                        PBs_ = None
                        if EEN_ is not None and ERF_ is not None and nbs_ >= 1:
                            try:
                                vm_ = np.maximum.reduce([Vt_[k] for k in Wk_])
                                g2_ = np.zeros(nb0)
                                for k in Wk_:
                                    vl_ = PW_[k][:nb0] if k in PW_ else np.zeros(nb0)
                                    if k in EW_:
                                        vl_ = np.maximum(vl_, EW_[k][:nb0])
                                    g2_ += ((1.0 - vl_) * Vt_[k] + vl_ * vm_) * Vt_[k]
                                g2_ = (gR_ * hasv_) ** 2 * g2_ / SV_ ** 2 * (hasv_ > 0.9)
                                jc_ = lanes.index("C")
                                pb_, pst_ = _dubobj_punch(RUS0["C"][:n0], dsig[jc_] if jc_ < len(dsig) else None,
                                                          EEN_, ERF_, g2_, o_, o_ + n, a > 0, b < total)
                                if pb_ is not None:
                                    pb_ = np.repeat(pb_, DEC)[a_s:a_e]
                                    if len(pb_) < n:
                                        pb_ = np.concatenate([pb_, np.ones(n - len(pb_))])
                                    if pb_.max() > 1.0001:
                                        PBs_ = pb_
                                        for i_ in range(4):
                                            PUNCH_N[i_] = max(PUNCH_N[i_], pst_[i_]) if i_ == 3 else PUNCH_N[i_] + pst_[i_]
                                pb_ = vm_ = g2_ = vl_ = None
                            except Cancelled:
                                raise
                            except Exception as e_:
                                PBs_ = None
                                if not PUNCH_N[4]:
                                    PUNCH_N[4] = 1
                                    log(f"  ! «Напор» посчитать не удалось ({e_}) — громкость голоса без него")
                        EEN_ = ERF_ = None
                        for k in Wk_:
                            av_ = Vt_[k] / SV_ * hasv_ * gR_
                            pe_ = None
                            gec_ = None
                            if k in EW_:
                                qe_ = _msb((np.asarray(EV_[k][:nb0 * AI_BLK], np.float64).reshape(nb0, AI_BLK) ** 2).sum(1),
                                           int(AI_DUBOBJ_SPV))
                                we_ = EW_[k][:nb0] * (qe_ > efl_)
                                if we_.any():
                                    ge_ = gR_ * hasv_ * we_ * np.sqrt(VM_ / SV_ * Vt_[k] / SV_ * swr_ / (qe_ + 1e-30))
                                    pe_ = np.asarray((PV_[k] if k in PV_ else EV_[k])[a_s:a_e], np.float64) * _lin_((tcb_, ge_), a_s, a_e)
                                    av_ = av_ * (1.0 - we_)
                                    ECHO_N[0] += float(we_[o_ // AI_BLK:o_ // AI_BLK + nbs_].sum()) * AI_BLK / 48000
                                    gec_ = ge_
                            pr_ = None
                            if k in PV_ and nbs_ >= 1:
                                pk_ = np.asarray(PV_[k][:nb0 * AI_BLK], np.float64).reshape(nb0, AI_BLK)
                                qp_ = _msb((pk_ ** 2).sum(1), int(AI_DUBOBJ_SPV))
                                xr_ = np.zeros(nb0)
                                xr_[bo_:bo_ + nbs_] = (R_[:nbs_ * AI_BLK].reshape(nbs_, AI_BLK) * pk_[bo_:bo_ + nbs_]).sum(1)
                                xr_ = np.maximum(_msb(xr_, int(AI_DUBOBJ_SPV)), 0.0) * av_
                                tg_ = (gR_ * hasv_) ** 2 * VM_ / SV_ * Vt_[k] / SV_ * swr_
                                gp_ = (np.sqrt(xr_ ** 2 + qp_ * PW_[k][:nb0] * np.maximum(tg_ - av_ ** 2 * swr_, 0.0)) - xr_) / (qp_ + 1e-30)
                                if gec_ is not None:
                                    gp_ = gp_ - gec_
                                gp_ = np.where(qp_ > efl_, np.maximum(gp_, 0.0), 0.0)
                                pk_ = None
                                if gp_[bo_:bo_ + nbs_].any():
                                    pr_ = np.asarray(PV_[k][a_s:a_e], np.float64) * _lin_((tcb_, gp_), a_s, a_e)
                                    ROOM_N[0] += float(np.count_nonzero(gp_[bo_:bo_ + nbs_])) * AI_BLK / 48000
                            if av_.any() or pe_ is not None or pr_ is not None:
                                pv_ = R_ * _lin_((tcb_, av_), a_s, a_e)
                                if pe_ is not None:
                                    pv_ = pv_ + pe_
                                if pr_ is not None:
                                    pv_ = pv_ + pr_
                                if PBs_ is not None:
                                    pv_ = pv_ * PBs_
                                pv_ = pv_.astype(np.float32)
                                OUT_[k] += pv_
                                RV_[k] += pv_
                                pv_ = pe_ = pr_ = None
                        RV2_ = None
                        if AI_DUBOBJ_V2 and STO2_ is not None and not no_ru:
                            try:
                                RV2_ = _dubobj_voice2(STO2_, np.concatenate([v_ for v_ in (RP2_[0], R_, RP2_[1]) if v_ is not None]),
                                                      {**{k: EV_[k] for k in EW_ if k in EV_}, **PV_}, PW_, EW_, a_s, n,
                                                      10 ** (AI_DUBOBJ_UP / 20), V2_N,
                                                      (RUS0["C"], dsig[lanes.index("C")])
                                                      if "C" in RUS0 and "C" in lanes and lanes.index("C") < len(dsig) else None,
                                                      vg=_blk_w(VUP["C"], a0, n0) if "C" in VUP and np.any(VUP["C"]) else None,
                                                      st98=STEREO_UP_ and not POOR_, poor=POOR_)
                            except Cancelled:
                                raise
                            except Exception as e_:
                                RV2_ = None
                                if not V2_N[6]:
                                    V2_N[6] = 1
                                    log(f"  ! Единую модель голоса посчитать не удалось ({e_}) — голос разложен по-старому")
                        STO2_ = RP2_ = None
                        R_ = EW_ = EV_ = PV_ = PW_ = PBs_ = None
                        DO_ = None
                        if AI_DUBONLY is not None and RUS0 and not no_ru:
                            try:
                                F_ = 480
                                nf_ = n0 // F_
                                fr_ = DOFR_[0] if DOFR_ else dofr_()
                                if fr_ is not None:
                                    wf_, shf_ = fr_
                                    tcf_ = (np.arange(nf_) + 0.5) * F_
                                    wd_ = np.interp(np.arange(a_s, a_e, dtype=np.float64), tcf_, wf_)
                                    ix_ = np.flatnonzero(wd_ > 1e-4)
                                    if len(ix_):
                                        r0_, r1_ = int(ix_[0]), int(ix_[-1]) + 1
                                        wd_ = wd_[r0_:r1_]
                                        tq_ = np.arange(a_s + r0_, a_s + r1_, dtype=np.float64)
                                        VDL_ = {}
                                        for g2 in GL_:
                                            if g2 not in RUS0 or g2 not in shf_ or not np.any(shf_[g2]):
                                                continue
                                            v_ = np.asarray(RUS0[g2][a_s + r0_:a_s + r1_], np.float64) * GV_[g2] * wd_ * np.interp(tq_, tcf_, shf_[g2])
                                            if DOLV is not None:
                                                v_ = v_ * 10 ** (np.interp(a0 + tq_, (np.arange(len(DOLV)) + 0.5) * AI_BLK, DOLV) / 20)
                                            if g2 in VUP and np.any(VUP[g2]):
                                                v_ = v_ * _blk_w(VUP[g2], a0 + a_s + r0_, r1_ - r0_)
                                            if g2 == "C" or not AI_DUBOBJ_RVC or "C" not in RUS0:
                                                vs_ = 1.0
                                            elif g2 in VW_:
                                                vs_ = _lin_((tcb_, VW_[g2]), a_s + r0_, a_s + r1_)
                                            else:
                                                vs_ = 0.0
                                            VDL_[g2] = (v_.astype(np.float32), vs_)
                                            v_ = None
                                        AK_ = {}
                                        efl2_ = AI_BLK * (2 * int(AI_DUBOBJ_SPV) + 1) * 1e-10
                                        for g2 in VDL_:
                                            ks2_ = [k for k in Wk_ if g2 in Wk_[k] and np.any(Wk_[k][g2])]
                                            den_ = sum(np.asarray(Wk_[k][g2], np.float64) ** 2 * (Ek_[k] > efl2_) for k in ks2_) + 0.0
                                            dp_ = sum(np.asarray(Wk_[k][g2], np.float64) ** 2 for k in ks2_) + 0.0
                                            for k in ks2_:
                                                wk_ = np.asarray(Wk_[k][g2], np.float64)
                                                ak_ = np.where(den_ > 1e-9, wk_ * (Ek_[k] > efl2_) / np.maximum(den_, 1e-9),
                                                               np.where((dp_ > 1e-9) & (not STEREO_UP_), wk_ / np.maximum(dp_, 1e-9), 0.0))
                                                ak_ = np.minimum(ak_, AI_DUBOBJ_SPMAX)
                                                if ak_.any():
                                                    AK_.setdefault(k, {})[g2] = ak_
                                        wb_ = np.zeros(nb0)
                                        nfb_ = AI_BLK // F_
                                        wb_[:min(nb0, nf_ // nfb_)] = wf_[:min(nb0, nf_ // nfb_) * nfb_].reshape(-1, nfb_).mean(1)
                                        DO_ = (r0_, r1_, wd_, VDL_, AK_, wb_)
                                        DON_N[0] += float(wd_.sum()) / 48000
                                    tq_ = None
                                fr_ = None
                            except Cancelled:
                                raise
                            except Exception as e_:
                                DO_ = None
                                if not DON_N[1]:
                                    DON_N[1] = 1
                                    log(f"  ! Речь, добавленную дубляжом, найти не удалось ({e_}) — голос разложен как в 1.51.83")
                        nbs_ = n // AI_BLK
                        if nbs_ >= 1:
                            for k in Wk_:
                                eo_ = np.zeros(nb0)
                                eu_ = np.zeros(nb0)
                                eo_[o_ // AI_BLK:o_ // AI_BLK + nbs_] = (np.asarray(xp[a_s:a_s + nbs_ * AI_BLK, k], np.float64)
                                                                       .reshape(nbs_, AI_BLK) ** 2).sum(1)
                                eu_[o_ // AI_BLK:o_ // AI_BLK + nbs_] = (OUT_[k][:nbs_ * AI_BLK].astype(np.float64)
                                                                       .reshape(nbs_, AI_BLK) ** 2).sum(1)
                                cg_ = np.minimum(1.0, np.sqrt(_msb(eo_, 1) * 10 ** (AI_DUBOBJ_CAP / 10) / (_msb(eu_, 1) + 1e-30)))
                                if PAUSE_ is not None and AI_DUBOBJ_PCAP is not None:
                                    cp_ = np.minimum(1.0, np.sqrt(eo_ * 10 ** (AI_DUBOBJ_PCAP / 10) / (eu_ + 1e-30)))
                                    cg_ = np.where(PAUSE_ & (eu_ > 0), np.minimum(cg_, cp_), cg_)
                                if cg_.min() < 0.999:
                                    gk_ = _lin_((tcb_, cg_), a_s, a_e).astype(np.float32)
                                    OUT_[k] *= gk_
                                    RV_[k] *= gk_
                        for k in Wk_:
                            xo_ = np.asarray(xp[a_s:a_e, k], np.float64)
                            ue_ = uu_
                            if AI_DUBOBJ_KEEPO is not None and k != kc:
                                dv_ = DVK_[k]
                                if os.environ.get("ATMOSDUB_DBG_KEEPO"):
                                    log(f"DBG8 KEEPO k={k} доля голоса {float(np.sum(Vt_[k]) / np.sum(SV_)):.3f} голос/объект {float(np.sum(Vt_[k]) / np.sum(Ek_[k])):.3f} "
                                        f"дубляж {np.mean(dv_):.2f}")
                                if dv_.min() < 0.999:
                                    lk_ = _lin_((tcb_, dv_), a_s, a_e)
                                    if AI_DUBOBJ_KEEPO_EDGE:
                                        sk_ = np.repeat(dv_, AI_BLK)
                                        sk_ = np.concatenate([sk_, np.full(max(0, n0 - len(sk_)), dv_[-1])])[:n0]
                                        sk_ = _box_same(sk_, 4800)[a_s:a_e]
                                        lk_ = np.maximum(lk_, sk_[:len(lk_)])
                                    ue_ = uu_ * lk_
                                    KEEPO_N[0] += float(np.sum(1 - dv_)) * AI_BLK / 48000
                                    KEEPO_N[1] += float(len(dv_)) * AI_BLK / 48000
                            rst_ = OUT_[k] - RV_[k]
                            ven_ = None
                            if POOR_:

                                for nm_ in ((f"ch{k:03d}", f"ob{k:03d}") if (k in ww or k == kc) else (f"ob{k:03d}", f"ch{k:03d}")):
                                    vo_ = st_(nm_)
                                    if vo_ is not None and len(vo_) >= a_e:
                                        ven_ = np.asarray(vo_[a_s:a_e], np.float64)
                                        break
                                vo_ = None
                                rst_ = xo_ - ven_ if ven_ is not None else xo_
                                POOR_N[0] += float(np.sum(ue_)) / 48000
                            if RV2_ is not None:
                                v2_ = RV2_[0].get(k)
                                if RV2_[1] is None:
                                    RV_[k] = v2_ if v2_ is not None else np.zeros(n, np.float32)
                                else:
                                    RV_[k] = (RV_[k] * RV2_[1] + (v2_ * (1.0 - RV2_[1]) if v2_ is not None else 0.0)).astype(np.float32)
                            if AI_DUBOBJ_V2_PLACE and not no_ru and k in SPO_ and np.any(SPO_[k]):
                                smf_ = np.asarray(SPO_[k], np.float64)
                                bw0_, bw1_ = a_s // AI_BLK, -(-a_e // AI_BLK)
                                if DO_ is not None:
                                    V2P_N[0] += float(np.count_nonzero((smf_ * (DO_[5] < 0.5))[bw0_:bw1_])) * AI_BLK / 48000
                                else:
                                    V2P_N[0] += float(np.count_nonzero(smf_[bw0_:bw1_])) * AI_BLK / 48000
                                RV_[k] = (RV_[k] * _lin_((tcb_, 1.0 - smf_), a_s, a_e)).astype(np.float32)
                            if k in SPR_ and not no_ru and n >= AI_BLK:
                                nb_, b0_ = n // AI_BLK, a_s // AI_BLK
                                hw_ = int(AI_DUBOBJ_SPV)
                                eg_ = KVO_[k][0] if k in KVO_ else np.zeros(nb0)
                                eg_ = _msb(np.asarray(eg_[b0_:b0_ + nb_], np.float64), hw_)
                                er_ = _msb((RV_[k][:nb_ * AI_BLK].astype(np.float64).reshape(nb_, AI_BLK) ** 2).sum(1), hw_)
                                gb_ = np.minimum(1.0, np.sqrt(eg_ * 10 ** (AI_V2_BACK / 10) / (er_ + 1e-30)))
                                gb_ = np.where(SPR_[k][b0_:b0_ + nb_], gb_, 1.0)
                                if gb_.min() < 0.999:
                                    RV_[k] = (RV_[k] * _lin_((a_s + (np.arange(nb_) + 0.5) * AI_BLK, gb_), a_s, a_e)).astype(np.float32)
                            if OTH_ is not None and k in DVK_:
                                RV_[k] = (RV_[k] * OTH_[:n]).astype(np.float32)
                            if DO_ is not None:
                                r0_, r1_, wd_, VDL_, AK_ = DO_[:5]
                                vd_ = np.zeros(r1_ - r0_)
                                for g2, ak_ in AK_.get(k, {}).items():
                                    v_, vs_ = VDL_[g2]
                                    m_ = _lin_((tcb_, ak_), a_s + r0_, a_s + r1_) * v_
                                    if POOR_:
                                        if not (np.isscalar(vs_) and vs_ == 1.0):
                                            m_ = m_ * vs_
                                    elif not (np.isscalar(vs_) and vs_ == 1.0):
                                        m_ = m_ * (vs_ + (1.0 - vs_) * (1.0 - np.broadcast_to(ue_, (n,))[r0_:r1_]))
                                    vd_ += m_
                                    m_ = None
                                RV_[k][r0_:r1_] = (RV_[k][r0_:r1_] * (1.0 - wd_) + vd_).astype(np.float32)
                                vd_ = None
                            if RGE:
                                rg_ = _obj_rgain(RGE, k, a, n)
                                if rg_ is not None:
                                    RV_[k] = (RV_[k] * rg_).astype(np.float32)
                                    RG_N[0] += float(np.count_nonzero((np.abs(rg_ - 1.0) > 1e-6) & (uu_ > 0))) / 48000
                                    rg_ = None
                            if AI_DUBOBJ_TFK and k in CK_ and ue_.max() > 1e-3:
                                vk_ = np.zeros(n)
                                for p_, g2 in enumerate(gl_):
                                    eb_ = ENB[g2][1].ravel()
                                    cf_ = np.repeat(CK_[k][:, p_], AI_BLK)
                                    m_ = max(0, min(n, len(eb_) - a_s, len(cf_) - a_s))
                                    vk_[:m_] += eb_[a_s:a_s + m_] * cf_[a_s:a_s + m_]
                                rst_, em_, ea_ = _tf_mix(xo_, vk_, rst_, AI_DUBOBJ_TFK, AI_DUBOBJ_TFTAIL)
                                TFM_N[0] += em_
                                TFM_N[1] += ea_
                                vk_ = None
                            if FILL_ is not None and k in FILL_ and not no_ru and float(np.max(ue_)) > 0.5 and n >= AI_BLK:
                                nb_ = n // AI_BLK
                                cur_ = xo_ * (1 - ue_) + rst_ * ue_ + RV_[k] * uu_
                                hw_ = int(AI_FLOOR_W)
                                eo_ = _msb((xo_[:nb_ * AI_BLK] ** 2).reshape(nb_, AI_BLK).sum(1), hw_)
                                ec_ = _msb((np.asarray(cur_[:nb_ * AI_BLK], np.float64) ** 2).reshape(nb_, AI_BLK).sum(1), hw_)
                                ef_ = _msb((np.asarray(FILL_[k][:nb_ * AI_BLK], np.float64) ** 2).reshape(nb_, AI_BLK).sum(1), hw_)
                                ub_ = np.asarray(ue_[:nb_ * AI_BLK], np.float64).reshape(nb_, AI_BLK).mean(1)
                                ub_ = _msb(ub_, hw_) / np.maximum(_msb(np.ones(nb_), hw_), 1.0)
                                tg_ = eo_ * 10 ** (-AI_FLOOR / 10)
                                gb_ = np.where((ub_ > 0.5) & (eo_ > AI_BLK * 1e-10) & (ec_ < tg_) & (ef_ > 0),
                                               np.sqrt(np.maximum(tg_ - ec_, 0.0) / (ef_ + 1e-30)), 0.0)
                                gb_ = np.minimum(gb_, 10 ** (AI_FLOOR_MAX / 20))
                                gb_ = _msb(gb_, hw_) / np.maximum(_msb(np.ones(nb_), hw_), 1.0)
                                if np.any(gb_ > 0):
                                    gk_ = _lin_((a_s + (np.arange(nb_) + 0.5) * AI_BLK, gb_), a_s, a_e)
                                    rst_ = rst_ + FILL_[k] * gk_
                                    FLL_[k] = (FILL_[k] * gk_ * ue_).astype(np.float32)
                                    X71_N[4] += float(np.count_nonzero(gb_ > 0)) * AI_BLK / 48000
                                cur_ = None
                            if no_ru:
                                x[:, k] = xo_ * (1 - ue_)
                            else:
                                x[:, k] = xo_ * (1 - ue_) + rst_ * ue_ + RV_[k] * uu_
                            rem[:, k] = xo_ * ue_ if not POOR_ else (ven_ * ue_ if ven_ is not None else 0.0)
                            ven_ = None
                            if not no_ru:
                                RUV[k] = RV_[k] * uu_.astype(np.float32)
                            if RUAF is not None:
                                RUAF[k] = (rst_ * ue_ + RV_[k] * uu_).astype(np.float32)
                            MK[k] = np.asarray(ue_[::DEC], np.float32)[:nd_]
                            CHG.add(k)
                            PO_N[0] += 1
                            PO_N[1] += float(ue_.sum()) / 48000
                        OUT_ = RV_ = FILL_ = DO_ = None
                    Wk_ = Ek_ = Vk_ = Fk_ = CK_ = None
                ENB = u_ = RUS0 = None
                if AI_DUBOBJ_LOWORIG:
                    lw_ = _LowBand(n0, AI_DUB_BAND)
                    ENL = {}
                    if AI_DUBOBJ_LOWVOICE and not no_ru:
                        for g in lanes:
                            try:
                                e_ = st_(f"en{g}")
                            except Exception:
                                e_ = None
                            if e_ is not None and len(e_) >= n0 and np.any(e_):
                                ENL[g] = lw_.low(e_[:n0])
                    ts_ = (np.arange(lw_.M, dtype=np.float64) * lw_.D - (a - a0)) / DEC
                    for k in sorted(CHG):
                        v0_ = np.zeros(n0)
                        v0_[sl] = xp[sl, k]
                        ol_ = lw_.low(v0_)
                        v0_[sl] -= x[:, k]
                        if k in RUV:
                            v0_[sl] += RUV[k]
                            RUV[k] = None
                        if k in FLL_:
                            v0_[sl] += FLL_[k]
                            FLL_[k] = None
                        r_ = lw_.low(v0_)
                        v0_ = None
                        if ENL and k in MK:
                            mk_ = np.interp(ts_, np.arange(len(MK[k]), dtype=np.float64), MK[k], left=0.0, right=0.0)
                            v_ = _low_voice(ol_, ENL, mk_, VB=AI_DUBOBJ_LVB // lw_.D)
                            r_ -= v_
                            LOWV_N[0] += float(np.sum(v_ ** 2))
                            LOWV_N[1] += float(np.sum((ol_ * mk_) ** 2))
                            mk_ = v_ = None
                        x[:, k] += lw_.up(r_)[sl].astype(x.dtype)
                        ol_ = r_ = None
                    ENL = lw_ = None
                for k in sorted(CHG):
                    e_all[k] += float(np.sum(np.asarray(xp[sl, k], np.float64) ** 2))
                    e_rem[k] += float(np.sum(np.asarray(rem[:, k], np.float64) ** 2))
                    if not no_ru:
                        _ru_noclip(x[:, k:k + 1], (xp[sl, k] - rem[:, k])[:, None], CLIP_N)
                CHG = None
                if RUAF:
                    RUA.update(RUAF)
                RUAF = DSJ = MK = RUV = None
                OBJ_N[0] += _obj_edits(x, xp[sl], a, n, OED)
                CK("дубляж в объекты")
                if AI_UNTOUCH and n > 0:
                    b0_ = a // AI_BLK
                    nbk_ = (n + AI_BLK - 1) // AI_BLK + 1
                    chg_ = np.zeros(nbk_ + 1, bool)
                    for i_ in range(nbk_ + 1):
                        bi_ = b0_ + i_
                        if 0 <= bi_ < act.shape[1]:
                            chg_[i_] = bool(np.any(act[:, bi_] != AI_KEEP))
                    pst_ = max(0, int(round(AI_UNTOUCH_POST * 48000 / AI_BLK)))
                    near_ = chg_.copy()
                    for d_ in range(1, pst_ + 1):
                        near_[d_:] |= chg_[:-d_]
                        bi_ = b0_ - d_
                        if 0 <= bi_ < act.shape[1] and np.any(act[:, bi_] != AI_KEEP):
                            near_[:pst_ - d_ + 1] = True
                    near_[:-1] |= chg_[1:]
                    keep_ = np.repeat(~near_, AI_BLK)[(a - b0_ * AI_BLK):(a - b0_ * AI_BLK) + n].astype(np.float64)
                    for e_ in OED:
                        try:
                            s0_, s1_ = int(float(e_["t0"]) * 48000) - a, int(float(e_["t1"]) * 48000) - a
                        except Exception:
                            continue
                        if s1_ > 0 and s0_ < n:
                            keep_[max(0, s0_ - 24000):max(0, min(n, s1_ + 24000))] = 0.0
                    if keep_.any():
                        keep_ = np.clip(_box_same(keep_, 960), 0.0, 1.0)
                        for k_ in range(nch):
                            x[:, k_] += keep_ * (xp[sl, k_] - x[:, k_])
                        UNT_S[0] += float(np.sum(keep_)) / 48000
                CK("оригинал вне замены")
                if AI_SEAM_DECLICK and a > 0 and n > 2 and a - a0 >= 2:
                    pz_ = None
                    if preview:
                        pz_ = SEAM_.get(a)
                    else:
                        try:
                            pz_ = av_read_caf(fh, off, nch, a - 2, 2).astype(np.float64)
                        except Exception:
                            pz_ = None
                    if pz_ is not None and len(pz_) == 2:
                        o_ = np.asarray(xp[a - a0 - 2:a - a0 + 1], np.float64)
                        x3_ = np.asarray(x[:2], np.float64)
                        d_ = pz_[1] + 0.5 * ((pz_[1] - pz_[0]) + (x3_[1] - x3_[0])) - x3_[0]
                        same_ = (np.abs(x3_ - np.asarray(xp[sl][:2], np.float64)).max(0) < 1e-7) & \
                                (np.abs(pz_ - o_[:2]).max(0) < 1.5 / 8388608.0)
                        d_[same_] = 0.0
                        m_ = min(n, max(1, int(AI_SEAM_DECLICK_MS * 48)))
                        w_ = 0.5 * (1.0 + np.cos(np.pi * np.arange(m_) / m_))
                        x[:m_] = (np.asarray(x[:m_], np.float64) + w_[:, None] * d_[None, :]).astype(x.dtype)
                    pz_ = None
                if xb_ is not None:
                    _ru_noclip(x, xb_, CLIP_N)
                clipped += int(np.count_nonzero(np.abs(x) >= 0.99999))
                if preview and AI_SEAM_DECLICK and n >= 2:
                    SEAM_[b] = np.clip(np.round(np.asarray(x[n - 2:n], np.float64) * 8388608.0), -8388608, 8388607) / 8388608.0
                if any(os.path.basename(p_).startswith(f"{ci:05d}_") and os.path.dirname(p_) == sdir
                       for p_ in list(_STEM_SHORT)):
                    raise StemShort("обрезанный стем")
                if probe is not None:
                    _probe_add(probe, A, lanes, a, n, xp[sl], x, rem, RUA, ln, sl)
                if preview:
                    lo, hi = max(a, preview[0]), min(b, preview[1])
                    pv.append(np.asarray(x[lo - a:hi - a], np.float32))
                    continue
                _undo_save(fh, upath, off, nch, a, n)
                if stw is not None:
                    for k in range(nch):
                        stw.add(f"{names[k]} — 4 итог (с русским)", x[:, k])
                av_write_caf(fh, off, nch, a, x)
                fh.flush(); os.fsync(fh.fileno())
                if cdec is not None:
                    cw_c = {k: w[sl] for k, w in ww.items()}
                    cen = sum((x[:, k] * w for k, w in cw_c.items()), np.zeros(n))
                    if kc is not None:
                        cen = cen + x[:, kc] * np.clip(1 - sum(cw_c.values(), np.zeros(n)), 0, 1)
                    cw_c = None
                    cdec.push(cen)
                save_pos(b)
                el = time.time() - t0
                prog(b / total, f"сборка по плану {fmt_time(b / 48000)} из {fmt_time(total / 48000)}"
                                + (f", осталось ≈{fmt_dur_short(el / max(1, b - start_pos) * (total - b))}"
                                   if b - start_pos > L else ""))
    except StemShort as ex_:
        ai_chunk_redo(work, ci)
        raise RuntimeError(f"Файл разметки ИИ повреждён (место {fmt_time(a / 48000)} – {fmt_time(b / 48000)}). "
                           "Нажмите «Начать заново»: заново посчитается только этот кусок, остальная "
                           "разметка и правки плана сохранятся.") from ex_
    finally:
        dub.close()
        if SPF_[0] is not None:
            SPF_[0].close()
        if stw is not None:
            stw.close()
            try: log(f"  Звук по шагам ИИ сохранён: {os.path.join(work, 'Шаги ИИ')}")
            except Exception: pass
        if cdec is not None:
            cdec.close(); cfo.close()
    try:
        TIM["all"] = time.time() - T_ALL0
        if TIM["all"] > 1:
            f_ = lambda v: fmt_dur_short(v) if v >= 1 else f"{v:.1f} с"
            parts_ = []
            for nm_, k_ in (("чтение дубляжа и мастера", "read"), ("чтение речи ИИ", "stems")):
                if TIM[k_]:
                    parts_.append(f"{nm_} — процессор {f_(TIM[k_])}")
            rest_ = TIM["all"] - sum(TIM[k_] for k_ in TIM if k_ != "all" and not k_.startswith("ck:"))
            parts_.append(f"остальное (маски, громкость, запись) — процессор {f_(rest_)}")
            log(f"  Время сборки {f_(TIM['all'])}: " + "; ".join(parts_))
            ck_ = sorted(((v_, k_[3:]) for k_, v_ in TIM.items() if k_.startswith("ck:")), reverse=True)
            if ck_:
                log("  По шагам: " + "; ".join(f"{nm_} {f_(v_)}" for v_, nm_ in ck_[:9]))
    except Exception:
        pass
    if preview:
        if steps and STP["v"]:
            try:
                os.makedirs(steps["dir"], exist_ok=True)
                for i_, nm_ in enumerate(STP["ord"]):
                    for k_ in steps["ks"]:
                        parts = STP["v"].get((nm_, k_))
                        if parts:
                            fn_ = f"{i_ + 1:02d} {nm_} — {names[k_]} — {steps.get('tag', '')}"
                            fn_ = "".join(c_ for c_ in fn_ if c_ not in '\\/*?"<>|:«»')
                            _bandit_wav(os.path.join(steps["dir"], fn_ + ".wav"), np.concatenate(parts))
            except Exception:
                pass
        return np.concatenate(pv) if pv else np.zeros((0, nch))
    if POOR_ and not preview:
        log(f"  Озвучка плохого качества — из неё только голос (ИИ): фон объектов — оригинал без английского голоса "
            f"({POOR_N[0]:.0f} с объект × время), музыка, эффекты и шум озвучки не берутся; голос — к громкости английского "
            f"(подъём до +{AI_POOR_VUP:g} дБ)")
    if PO_N[0] and not preview:
        log(f"  Дубляж в объекты: каждый объект сам по себе — фраз с английской речью {PO_N[0]}, {PO_N[1]:.0f} с "
            f"(объект × время); громкость дубляжа — как у объекта во фразе, +{AI_DUBOBJ_UP:g} дБ")
    if ALN_N:
        log(f"  Дубляж в объекты: дубляж подстроен по времени под оригинал — сдвиг от "
            f"{min(v_[0] for v_ in ALN_N):+.1f} до {max(v_[1] for v_ in ALN_N):+.1f} мс "
            f"(обычно {np.median([v_[2] for v_ in ALN_N]):+.1f} мс; плюс — дубляж был позже)")
    if LOWV_N[1] > 0 and not preview:
        log(f"  Дубляж в объекты: бас — оригинал без низа английского голоса (убрано "
            f"{10 * np.log10(max(LOWV_N[0], 1e-30) / LOWV_N[1]):+.1f} дБ к низу оригинала под дубляжом)")
    if UNT_S[0] > 0:
        log(f"  Там, где план ничего не меняет (и в 1 с после замены), звук остаётся точной копией оригинала: {UNT_S[0]:.1f} с")
    if OED:
        log(f"  Правки по каналам / объектам руками: {len(OED)}")
    if RGE and not preview:
        log(f"  Русский голос в объектах громче / тише руками: правок {len(RGE)}, изменено {RG_N[0]:.1f} с звука "
            f"объектов" + ("" if RG_N[0] > 0 else " — на это время в этих объектах дубляж не ставится, менять нечего"))
    if CLIP_N[0] > 0:
        log(f"  Без перегрузки: там, где с русским голосом объект превысил бы 0 дБFS, русский голос приглушён "
            f"(оригинал не тронут) — {CLIP_N[0]:.2f} с, до {CLIP_N[1]:.1f} дБ")
    if SAME_N[0]:
        log(f"  Голос в озвучке тот же, что в оригинале (крики, вздохи — дубляж взял их из оригинала): оставлен "
            f"оригинал — {SAME_N[0] * AI_BLK / 48000:.1f} с (по местам; в центре — только почти один в один)")
    if SIDEV_N[0]:
        log(f"  Русские реплики только сбоку дубляжа (в центре их нет) — в объекты говорящих: {SIDEV_N[0]:.1f} с")
    if AI_SAME_MIX and MIX_N[0] > 0:
        log(f"  Общий звук оригинала и дубляжа (музыка, хор в «голосе» обеих дорожек): {MIX_N[0]:.0f} с — там оригинал целиком")
    if AI_SAME_PLACE and SPL_N[0] > 0:
        log(f"  Места без перевода в дубляже (тот же звук, что в оригинале): {SPL_N[0]:.0f} с объектов — там оригинал")
    if AI_DUBOBJ_V2_PLACE and V2P_N[0] > 0:
        log(f"  Русского голоса нет в объектах мест без перевода: {V2P_N[0]:.0f} с объектов")
    if AI_DUBOBJ_V2 and V2_N[2] > 0:
        log(f"  Единая модель голоса: фраз {V2_N[0]}, смен говорящего {V2_N[1]}, речи {V2_N[2]:.0f} с "
            f"(без английского рядом — {V2_N[3]:.0f} с, там голос разложен по-старому); громкость голоса к дубляжу "
            f"в среднем {V2_N[4] / max(V2_N[2] * 100, 1):+.1f} дБ, наибольшая {V2_N[5]:+.1f} дБ")
    if AI_DUBONLY is not None and DON_N[0] > 0:
        log(f"  Речь, добавленная дубляжом (в оригинале её нет: письмо, надпись, рассказ за кадром): {DON_N[0]:.1f} с — "
            f"чистый русский голос встал туда же, где он звучит в дубляже, фон объектов — как был (обычно оригинал)")
    if ECHO_N[0]:
        log(f"  Отголоски голоса: русский голос с задержкой и отражениями оригинала — {ECHO_N[0]:.1f} с (по объектам)")
    if ROOM_N[0]:
        log(f"  Комната голоса: русский голос в объектах вокруг говорящего — с отзвуком и громкостью, как у английского: "
            f"{ROOM_N[0]:.1f} с (по объектам)")
    if PUNCH_N[0]:
        log(f"  Напор: фразы, которые в оригинале звучат заметно громче, чем вышли бы у нас (выкрики), подняты до "
            f"громкости оригинала — {PUNCH_N[0]} ({PUNCH_N[1]:.1f} с), в среднем +{PUNCH_N[2] / max(PUNCH_N[1], 1e-9):.1f} дБ, "
            f"до +{PUNCH_N[3]:.1f} дБ")
    if LEV_N[1] and LEV_N[2] >= 0.05:
        log(f"  Комната голоса: прямой голос не теряет громкость там, где в оригинале голос звучит и в других объектах, — "
            f"в среднем +{LEV_N[0] / LEV_N[1]:.1f} дБ, до +{LEV_N[2]:.1f} дБ")
    if TFM_N[1]:
        log(f"  Объекты с речью: дубляж только в частотах речи — заменено {100 * TFM_N[0] / TFM_N[1]:.0f} % их звука")
    if TAIL_N[0]:
        log(f"  Окончания русских фраз, срезанные моделью, — из центра дубляжа (до {AI_RU_TAIL:g} с, с затуханием): "
            f"{TAIL_N[0]} фраз")
    if KEEPO_N[1]:
        log(f"  Объекты без английской речи — оригинал: {100 * KEEPO_N[0] / KEEPO_N[1]:.0f} % времени дубляжа в объектах"
            + (" (по речи в самих объектах)" if KEEPO_N[2] else " (по местам — «ИИ по объектам» не было)"))
    if QK_N[0] > 0:
        log(f"  Тихие объекты — оригинал (английский в них не слышен): {QK_N[0]:.0f} с объектов")
    if X71_N[3] > 0 or X71_N[4] > 0:
        log(f"  Дырки в голосе объектов закрыты дубляжом: {X71_N[3]:.1f} с объектов; добор звука дубляжа в тихие "
            f"объекты: {X71_N[4]:.1f} с" + (" (плохая озвучка: там из неё только голос, фон — оригинал)" if POOR_ else ""))
    if X71_N[5] > 0:
        log(f"  Голос места пропал в дубляже — объекты из дубляжа: {X71_N[5]:.1f} с объектов"
            + (" (плохая озвучка: только русский голос, фон — оригинал без английского голоса)" if POOR_ else ""))
    if OMX_N[0] > 0:
        log(f"  Дубляж — другой звук, русской речи рядом нет — объекты оставлены оригиналом: {OMX_N[0]:.1f} с объектов")
    if AI_X71 and (X71_N[1] or X71_N[2]):
        log(f"  Сверка объектов с голосом оригинала 7.1: из дубляжа {X71_N[0]:.1f} с объектов (до правил места без "
            "перевода)" + (f"; кусков без разметки 7.1 — сверки нет, как в 1.51.77: {X71_N[2]}" if X71_N[2] else ""))
    sec = {g: {v: float(np.sum(act[j] == v)) * AI_BLK / 48000 for v in (AI_SWAP, AI_DUB)}
           for j, g in enumerate(lanes)}
    return {"removed": {names[k]: 10 * math.log10(e_rem[k] / e_all[k]) for k in range(nch)
                        if e_all[k] > 0 and e_rem[k] > 0},
            "sec": sec, "clipped": clipped, "frames": total, "none_sec": 0.0, "multi_sec": 0.0, "ramp_sec": 0.0,
            "none_ranges": [], "kept_sec": 0.0}


def ai_preview(atmos, tools, ru_src, ru_idx, pans, delays, work, act, lanes, t0, t1, out_wav, gain_db=0.0,
               fixes=None, only=None, raw=False, stats=None, no_ru=False,
               x_pre=None, cancel=None, log=None, x_out=None, steps=None, use_gpu=None):
    import wave

    A = _ai_setup(atmos)
    s0, s1 = int(t0 * 48000), int(t1 * 48000)
    if x_pre is not None:
        x = x_pre
    elif raw:
        with open(A["audio"], "rb") as fh_:
            x = av_read_caf(fh_, A["off"], A["nch"], s0, max(0, min(s1, A["total"]) - s0))
    else:
        x = ai_render(atmos, tools, ru_src, ru_idx, pans, delays, work, act, lanes, _QuietRunner(cancel),
                      log or (lambda *a: None), lambda *a: None, gain_db=gain_db, preview=(s0, s1), fixes=fixes,
                      no_ru=no_ru, steps=steps)
    if x_out is not None:
        x_out["x"] = np.asarray(x, np.float32)
    if only is not None and stats is not None and len(x) <= 75 * 48000:
        try:
            with open(A["audio"], "rb") as fh_:
                xo_ = av_read_caf(fh_, A["off"], A["nch"], s0, len(x))
            def _hf(v):
                F_ = np.fft.rfft(np.asarray(v, np.float32))
                f_ = np.fft.rfftfreq(len(v), 1 / 48000)
                m_ = (f_ >= 3000) & (f_ <= 16000)
                return 10 * np.log10(2.0 * float(np.sum(np.abs(F_[m_]) ** 2)) / len(v) ** 2 + 1e-14)
            for k in only:
                k = int(k)
                if 0 <= k < x.shape[1]:
                    stats[k] = (10 * np.log10(float(np.mean(xo_[:, k] ** 2)) + 1e-14),
                                10 * np.log10(float(np.mean(x[:, k] ** 2)) + 1e-14))
                    stats.setdefault("hf", {})[k] = (_hf(xo_[:, k]), _hf(x[:, k]))
        except Exception:
            pass
    keep_ = None if only is None else {int(k) for k in only}
    m = len(x)
    out = np.zeros((m, 8), np.float32)
    B = 480
    nb_ = -(-m // B)
    tmid = s0 + np.arange(nb_) * B + B / 2
    for k in range(A["nch"]):
        if keep_ is not None and k not in keep_:
            continue
        if k < A["beds"]:
            nm = A["bnames"][k] if k < len(A["bnames"]) else ""
            if nm in AO_BED_TO:
                out[:, AO_71.index(AO_BED_TO[nm])] += x[:, k]
            elif nm in BED_POS:
                out += x[:, k:k + 1] * (ao_pan71(np.array([BED_POS[nm]], float))[0] * AO_RENDER_GAIN)
            continue
        oid = A["ids"][k] if k < len(A["ids"]) else None
        if oid not in A["mpos"]:
            continue
        sp, pp = A["mpos"][oid]
        P_ = np.stack([np.interp(tmid, sp, np.asarray(pp)[:, j]) for j in range(3)], 1)
        out += x[:, k:k + 1] * np.repeat(ao_pan71(P_) * AO_RENDER_GAIN, B, axis=0)[:m]
    q_ = np.clip(np.round(out * 8388607.0), -8388608, 8388607).astype("<i4")
    os.makedirs(os.path.dirname(os.path.abspath(out_wav)), exist_ok=True)
    w = wave.open(out_wav, "wb")
    w.setnchannels(8); w.setsampwidth(3); w.setframerate(48000)
    w.writeframes(q_.view(np.uint8).reshape(m, 8, 4)[:, :, :3].tobytes())
    w.close()
    return out_wav


def ai_wav_stereo(src, dst, solo=None):
    import wave
    w = wave.open(src, "rb")
    ch, sw, n = w.getnchannels(), w.getsampwidth(), w.getnframes()
    raw = w.readframes(n)
    w.close()
    if sw == 3:
        u = np.frombuffer(raw, np.uint8)
        u = u[:len(u) // 3 * 3].reshape(-1, 3).astype(np.int32)
        v = u[:, 0] | (u[:, 1] << 8) | (u[:, 2] << 16)
        a = (v - ((v & 0x800000) << 1)) / 8388608.0
    elif sw == 2:
        a = np.frombuffer(raw, "<i2") / 32768.0
    else:
        a = np.frombuffer(raw, "<i4") / 2147483648.0
    a = a[:len(a) // ch * ch].reshape(-1, ch)
    if ch == 8 and solo in ("C", "FL", "FR", "SL", "SR"):
        ix_ = {"C": [2], "FL": [0], "FR": [1], "SL": [4, 6], "SR": [5, 7]}[solo]
        mo_ = a[:, ix_].sum(1) * (0.7071 if len(ix_) > 1 else 1.0)
        st = np.stack([mo_, mo_], 1)
    elif ch == 8:
        c_ = 0.7071
        L = a[:, 0] + c_ * a[:, 2] + c_ * a[:, 4] + c_ * a[:, 6]
        R = a[:, 1] + c_ * a[:, 2] + c_ * a[:, 5] + c_ * a[:, 7]
        st = np.stack([L, R], 1)
    elif ch == 1:
        st = np.repeat(a, 2, axis=1)
    else:
        st = a[:, :2]
    pk = float(np.max(np.abs(st))) if len(st) else 0.0
    if pk > 0.999:
        st = st * (0.999 / pk)
    q = np.round(st * 32767).astype("<i2")
    w = wave.open(dst, "wb")
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(48000)
    w.writeframes(q.tobytes())
    w.close()
    return dst



KIM_TRT_DIR = os.path.join(BANDIT_DIR, "trt")
KIM_TRT_LIB_PTR = os.path.join(KIM_TRT_DIR, "lib.txt")


def kim_trt_lib():
    try:
        d = open(KIM_TRT_LIB_PTR, encoding="utf-8").read().strip()
        if d and os.path.isdir(os.path.join(KIM_TRT_DIR, d)):
            return os.path.join(KIM_TRT_DIR, d)
    except Exception:
        pass
    return os.path.join(KIM_TRT_DIR, "lib")
KIM_TRT_ENGINE = os.path.join(KIM_TRT_DIR, "kim_amp.engine")
KIM_TRT_META = os.path.join(KIM_TRT_DIR, "kim_amp.json")
KIM_TRT_GB = 2.0

KIM_TRT_COMMON = r'''
import os, sys
LIB = os.environ.get("ATMOSDUB_TRT_LIB", "")

def trt_preload_so(p):
    """Linux: библиотеки TensorRT (.so) из папки p — заранее, с RTLD_GLOBAL, чтобы модуль tensorrt и сам TensorRT
    (он подгружает свои части по имени) нашли их без LD_LIBRARY_PATH. Порядок зависимостей не важен: повтор,
    пока загружается хоть что-то; что не загрузилось — покажет import tensorrt."""
    import ctypes
    todo = sorted(os.path.join(p, f) for f in os.listdir(p) if ".so" in f and os.path.isfile(os.path.join(p, f)))
    while todo:
        rest = []
        for f in todo:
            try:
                ctypes.CDLL(f, mode=ctypes.RTLD_GLOBAL)
            except OSError:
                rest.append(f)
        if len(rest) == len(todo):
            break
        todo = rest
    os.environ["LD_LIBRARY_PATH"] = p + os.pathsep + os.environ.get("LD_LIBRARY_PATH", "")


def trt_import():
    """TensorRT из папки LIB (установка из «Инструментов»): Windows — папки DLL, Linux — заранее загруженные .so."""
    sys.path.insert(0, LIB)
    for d in sorted(os.listdir(LIB)) if os.path.isdir(LIB) else []:
        p = os.path.join(LIB, d)
        if d.startswith("tensorrt") and d.endswith("libs") and os.path.isdir(p):
            if hasattr(os, "add_dll_directory"):      # только Windows
                try:
                    os.add_dll_directory(p)
                except Exception:
                    pass
                os.environ["PATH"] = p + os.pathsep + os.environ.get("PATH", "")
            else:
                trt_preload_so(p)
    import tensorrt as trt
    return trt

def kim_parts(M, torch):
    """Kim (MelBandRoformer) на три части: STFT → ядро (трансформер, маски) → маска и iSTFT."""
    from einops import rearrange, pack, unpack, repeat
    def pre(raw):
        b, s, L = raw.shape
        r = raw.reshape(b * s, L)
        st = torch.stft(r, **M.stft_kwargs, window=M.stft_window_fn(device=r.device), return_complex=True)
        st = torch.view_as_real(st).reshape(b, s, *st.shape[1:], 2)
        st = rearrange(st, "b s f t c -> b (f s) t c")
        xx = st[torch.arange(b, device=r.device)[..., None], M.freq_indices]
        return st, rearrange(xx, "b f t c -> b t (f c)")
    class Core(torch.nn.Module):
        def __init__(s, m):
            super().__init__(); s.m = m
        def forward(s, x):
            m = s.m
            x = m.band_split(x)
            store = [None] * len(m.layers)
            for i, blk in enumerate(m.layers):
                if len(blk) == 3:
                    lin, tt, ft = blk
                    x, ps0 = pack([x], "b * d"); x = lin(x); x, = unpack(x, ps0, "b * d")
                else:
                    tt, ft = blk
                if m.skip_connection:
                    for j in range(i):
                        x = x + store[j]
                x = rearrange(x, "b t f d -> b f t d"); x, ps = pack([x], "* t d"); x = tt(x)
                x, = unpack(x, ps, "* t d"); x = rearrange(x, "b f t d -> b t f d")
                x, ps = pack([x], "* f d"); x = ft(x); x, = unpack(x, ps, "* f d")
                if m.skip_connection:
                    store[i] = x
            return torch.stack([fn(x) for fn in m.mask_estimators], dim=1)
    def post(st, masks, L):
        b = st.shape[0]; nst = masks.shape[1]; s_ = M.audio_channels
        masks = rearrange(masks.float(), "b n t (f c) -> b n f t c", c=2)
        st = torch.view_as_complex(rearrange(st.float(), "b f t c -> b 1 f t c").contiguous())
        mk = torch.view_as_complex(masks.contiguous())
        idx = repeat(M.freq_indices, "f -> b n f t", b=b, n=nst, t=st.shape[-1])
        ms = torch.zeros_like(repeat(st, "b 1 ... -> b n ...", n=nst)).scatter_add_(2, idx, mk)
        den = repeat(M.num_bands_per_freq, "f -> (f r) 1", r=s_)
        st = st * (ms / den.clamp(min=1e-8))
        st = rearrange(st, "b n (f s) t -> (b n s) f t", s=s_)
        if M.zero_dc:
            st[:, 0] = 0.
        y = torch.istft(st, **M.stft_kwargs, window=M.stft_window_fn(device=st.device), return_complex=False,
                        length=L if M.match_input_audio_length else None)
        y = rearrange(y, "(b n s) t -> b n s t", b=b, s=s_, n=nst)
        return y[:, 0] if nst == 1 else y
    return pre, Core(M).eval(), post

class Engine:
    def __init__(s, trt, path, torch):
        s.trt, s.torch = trt, torch
        lg = trt.Logger(trt.Logger.ERROR)
        s.rt = trt.Runtime(lg)
        s.eng = s.rt.deserialize_cuda_engine(open(path, "rb").read())
        if s.eng is None:
            raise RuntimeError("движок TensorRT не загрузился (другая карта или версия)")
        s.ctx = s.eng.create_execution_context()
        names = [s.eng.get_tensor_name(i) for i in range(s.eng.num_io_tensors)]
        s.iname = [n for n in names if s.eng.get_tensor_mode(n) == trt.TensorIOMode.INPUT][0]
        s.oname = [n for n in names if s.eng.get_tensor_mode(n) == trt.TensorIOMode.OUTPUT][0]
        s.idt = torch.float16 if s.eng.get_tensor_dtype(s.iname) == trt.DataType.HALF else torch.float32
        s.odt = torch.float16 if s.eng.get_tensor_dtype(s.oname) == trt.DataType.HALF else torch.float32
        s.strm = torch.cuda.Stream()
        s.maxb = int(s.eng.get_tensor_profile_shape(s.iname, 0)[2][0])
    def __call__(s, x):
        torch = s.torch
        outs = []
        for a in range(0, x.shape[0], s.maxb):
            xi = x[a:a + s.maxb].to(s.idt).contiguous()
            s.ctx.set_input_shape(s.iname, tuple(xi.shape))
            o = torch.full(tuple(s.ctx.get_tensor_shape(s.oname)), 12345.0, device=x.device, dtype=s.odt)
            s.ctx.set_tensor_address(s.iname, xi.data_ptr()); s.ctx.set_tensor_address(s.oname, o.data_ptr())
            s.strm.wait_stream(torch.cuda.current_stream())
            with torch.cuda.stream(s.strm):
                if not s.ctx.execute_async_v3(s.strm.cuda_stream):
                    raise RuntimeError("запуск TensorRT не прошёл")
            s.strm.synchronize()
            if bool((o == 12345.0).any()) or not bool(torch.isfinite(o).all()):
                raise FloatingPointError("TensorRT: пустой результат или переполнение")
            outs.append(o)
        return torch.cat(outs, 0)
'''

KIM_SERVER = KIM_TRT_COMMON + r'''
# 1.40: Kim (или другая модель MSST) загружается ОДИН раз на всю разметку: задания «JOB вход<TAB>выход» из stdin,
# ответ «DONE» / «ERR …». TensorRT — если задан ATMOSDUB_KIM_TRT (веса PyTorch тогда в памяти компьютера —
# видеопамять нужна только движку; при отказе движка веса возвращаются на видеокарту).
import importlib.util, traceback
inf = sys.argv[1]
sys.argv = [inf] + sys.argv[2:]
sys.path.insert(0, os.path.dirname(inf))
spec = importlib.util.spec_from_file_location("msst_inference", inf)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
import torch
args = mod.parse_args_inference(None)
device = "cpu"
if not args.force_cpu and torch.cuda.is_available():
    device = f"cuda:{args.device_ids[0]}" if isinstance(args.device_ids, list) else f"cuda:{args.device_ids}"
torch.backends.cudnn.benchmark = True
model, config = mod.get_model_from_config(args.model_type, args.config_path)
if "model_type" in config.training:
    args.model_type = config.training.model_type
ck = torch.load(args.start_check_point, weights_only=False, map_location="cpu")
mod.load_start_checkpoint(args, model, ck, type_="inference")
del ck
model = model.to(device).eval()
eng_p = os.environ.get("ATMOSDUB_KIM_TRT", "")
if eng_p and os.path.exists(eng_p) and args.model_type == "mel_band_roformer" and device.startswith("cuda"):
    try:
        trt = trt_import()
        eng = Engine(trt, eng_p, torch)
        pre, core, post = kim_parts(model, torch)
        orig_fwd = model.forward
        state = {"on": True, "w_gpu": True}
        def weights(to_gpu):
            if state["w_gpu"] != to_gpu:
                for p_ in model.parameters():
                    p_.data = p_.data.to(device if to_gpu else "cpu")
                state["w_gpu"] = to_gpu
                torch.cuda.empty_cache()
        weights(False)                                 # веса PyTorch не нужны, пока работает движок
        def fwd(raw_audio, *a, **k):
            if state["on"] and raw_audio.is_cuda and raw_audio.ndim == 3 and not a and not k:
                try:
                    with torch.autocast("cuda", enabled=False):
                        st, x = pre(raw_audio.float())
                        return post(st, eng(x.float()), raw_audio.shape[-1])
                except FloatingPointError as ex:
                    print("ATMOSDUB_TRT batch→torch:", ex, flush=True)
                except Exception as ex:
                    state["on"] = False
                    print("ATMOSDUB_TRT off:", ex, flush=True)
            weights(True)
            return orig_fwd(raw_audio, *a, **k)
        model.forward = fwd
        print("ATMOSDUB_TRT on", flush=True)
    except Exception as ex:
        print("ATMOSDUB_TRT off:", ex, flush=True)
try:
    fr, tot = torch.cuda.mem_get_info() if device.startswith("cuda") else (0, 0)
    print(f"READY {tot / 2**30:.1f}", flush=True)
except Exception:
    print("READY 0", flush=True)
for line in sys.stdin:
    line = line.rstrip("\n")
    if not line.startswith("JOB "):
        if line == "QUIT":
            break
        continue
    a_, b_ = line[4:].split("\t")
    try:
        args.input_folder, args.store_dir = a_, b_
        mod.run_folder(model, args, config, device, verbose=False)
        print("DONE", flush=True)
    except Exception as ex:
        traceback.print_exc()
        print("ERR " + str(ex).replace("\n", " ")[:500], flush=True)
    finally:
        if device.startswith("cuda"):
            torch.cuda.empty_cache()
'''

KIM_TRT_RUN = KIM_TRT_COMMON + r'''
# Запуск MSST inference.py, но «мозг» Kim — через TensorRT (движок ATMOSDUB_KIM_TRT); любой сбой — PyTorch.
import importlib.util
inf = sys.argv[1]
sys.argv = [inf] + sys.argv[2:]
sys.path.insert(0, os.path.dirname(inf))
spec = importlib.util.spec_from_file_location("msst_inference", inf)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
import torch
orig_get = mod.get_model_from_config

def patched(model_type, config_path):
    model, config = orig_get(model_type, config_path)
    if model_type != "mel_band_roformer" or not torch.cuda.is_available():
        return model, config
    try:
        trt = trt_import()
        eng = Engine(trt, os.environ["ATMOSDUB_KIM_TRT"], torch)
    except Exception as ex:
        print("ATMOSDUB_TRT off:", ex, flush=True)
        return model, config
    pre, core, post = kim_parts(model, torch)
    orig_fwd = model.forward
    state = {"on": True}

    def fwd(raw_audio, *a, **k):
        if state["on"] and raw_audio.is_cuda and raw_audio.ndim == 3 and not a and not k:
            try:
                with torch.autocast("cuda", enabled=False):
                    st, x = pre(raw_audio.float())
                    return post(st, eng(x.float()), raw_audio.shape[-1])
            except FloatingPointError as ex:
                print("ATMOSDUB_TRT batch→torch:", ex, flush=True)
            except Exception as ex:
                state["on"] = False
                print("ATMOSDUB_TRT off:", ex, flush=True)
        return orig_fwd(raw_audio, *a, **k)
    model.forward = fwd
    print("ATMOSDUB_TRT on", flush=True)
    return model, config

mod.get_model_from_config = patched
mod.proc_folder(None)
'''

KIM_TRT_BUILD = KIM_TRT_COMMON + r'''
# Сборка движка TensorRT для Kim на этой видеокарте + проверка против PyTorch. Печатает «TRT_OK …» или «TRT_FAIL …».
import json, time, traceback
msst, cfg_p, ck, out_dir = sys.argv[1:5]
try:
    import numpy as np, torch, yaml
    sys.path.insert(0, msst)
    from models.bs_roformer.mel_band_roformer import MelBandRoformer
    trt = trt_import()
    print("TensorRT", trt.__version__, "·", torch.cuda.get_device_name(0), flush=True)
    cfg = yaml.load(open(cfg_p, encoding="utf-8"), Loader=yaml.FullLoader)
    M = MelBandRoformer(**cfg["model"])
    sd = torch.load(ck, map_location="cpu", weights_only=False)
    M.load_state_dict(sd.get("state_dict", sd) if isinstance(sd, dict) else sd)
    M = M.cuda().eval()
    CH = int(cfg["audio"]["chunk_size"]); BS = int(cfg.get("inference", {}).get("batch_size", 4) or 4)
    pre, core, post = kim_parts(M, torch)
    g = torch.Generator(device="cuda").manual_seed(1)
    t_ = torch.arange(CH, device="cuda") / 44100
    tone = 0.1 * torch.sin(2 * 3.14159 * 220 * t_) * (1 + torch.sin(2 * 3.14159 * 3 * t_))
    audio = (torch.randn(BS, 2, CH, device="cuda", generator=g) * 0.03 + tone).contiguous()
    with torch.inference_mode():
        st, xin = pre(audio)
        xin = xin.float().contiguous()
        # прогон до перевода: rotary-кодировки кэшируются и попадают в модель числами (иначе torch.arange
        # в fp16 — TensorRT такого не принимает); заодно эталон для проверки
        with torch.autocast("cuda", dtype=torch.float16):
            ref = M(audio)
            mref = core(xin)
    for m_ in M.modules():
        if m_.__class__.__name__ == "Attend":
            m_.flash = False
    onnx_p = os.path.join(out_dir, "kim_core_amp.onnx")
    print("Перевожу модель (ONNX)…", flush=True)
    with torch.no_grad(), torch.autocast("cuda", dtype=torch.float16):
        torch.onnx.export(core, (xin[:1].clone(),), onnx_p, input_names=["x"], output_names=["masks"],
                          opset_version=17, dynamic_axes={"x": {0: "b"}, "masks": {0: "b"}}, dynamo=False)
    for m_ in M.modules():
        if m_.__class__.__name__ == "Attend":
            m_.flash = True
    torch.cuda.empty_cache()
    print("Собираю движок TensorRT (несколько минут)…", flush=True)
    lg = trt.Logger(trt.Logger.ERROR)
    bld = trt.Builder(lg)
    fl = getattr(trt.NetworkDefinitionCreationFlag, "STRONGLY_TYPED", None)
    net = bld.create_network((1 << int(fl)) if fl is not None else 0)
    par = trt.OnnxParser(net, lg)
    if not par.parse_from_file(onnx_p):
        raise RuntimeError("; ".join(str(par.get_error(i)) for i in range(par.num_errors)))
    c = bld.create_builder_config()
    c.set_memory_pool_limit(trt.MemoryPoolType.WORKSPACE, 4 << 30)
    pf = bld.create_optimization_profile()
    sh = tuple(xin.shape)
    pf.set_shape("x", (1,) + sh[1:], sh, sh)
    c.add_optimization_profile(pf)
    t0 = time.time()
    ser = bld.build_serialized_network(net, c)
    if ser is None:
        raise RuntimeError("TensorRT не собрал движок")
    eng_p = os.path.join(out_dir, "kim_amp.engine")
    open(eng_p + ".tmp", "wb").write(bytes(ser))
    os.replace(eng_p + ".tmp", eng_p)
    try:
        os.remove(onnx_p)
    except Exception:
        pass
    print(f"  собран за {time.time() - t0:.0f} с", flush=True)
    E = Engine(trt, eng_p, torch)
    snr = lambda a, b: 10 * np.log10(float((a.float() ** 2).sum()) / max(1e-20, float(((a.float() - b.float()) ** 2).sum())))
    with torch.inference_mode():
        mt = E(xin)
        y = post(st, mt, CH)
        s_m, s_y = snr(mref, mt), snr(ref, y)
        # проверочный звук — шум и тон без речи: «голос» на выходе почти тишина, и сравнение с ним строже
        # нужного; на слух решает, насколько ошибка тише самого звука
        s_a = 10 * np.log10(float((audio.float() ** 2).sum()) / max(1e-20, float(((ref.float() - y.float()) ** 2).sum())))
        def bench(fn, n=5):
            fn(); torch.cuda.synchronize(); t = time.time()
            for _ in range(n):
                fn()
            torch.cuda.synchronize(); return (time.time() - t) / n
        with torch.autocast("cuda", dtype=torch.float16):
            t_pt = bench(lambda: M(audio))
        def trt_full():
            st_, x_ = pre(audio)
            return post(st_, E(x_.float()), CH)
        t_tr = bench(trt_full)
    print(f"  проверка: маски {s_m:.0f} дБ, голос {s_y:.0f} дБ, ошибка тише звука на {s_a:.0f} дБ", flush=True)
    if s_a < 40 or s_m < 25:
        os.remove(eng_p)
        raise RuntimeError(f"результат расходится с PyTorch (маски {s_m:.0f} дБ, ошибка тише звука лишь на "
                           f"{s_a:.0f} дБ) — движок не годится")
    json.dump({"gpu": torch.cuda.get_device_name(0), "trt": trt.__version__, "torch": torch.__version__,
               "snr": round(s_a, 1), "snr_mask": round(s_m, 1), "snr_voice": round(s_y, 1),
               "speed": round(t_pt / t_tr, 2), "built": time.strftime("%Y.%m.%d")},
              open(os.path.join(out_dir, "kim_amp.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print(f"TRT_OK скорость ×{t_pt / t_tr:.2f}, ошибка тише звука на {s_a:.0f} дБ", flush=True)
except Exception as ex:
    traceback.print_exc()
    print("TRT_FAIL", ex, flush=True)
'''


def _trt_gpu_ok():
    g = (_bstate().get("gpu") or "")
    return bool(bandit_ready("kim") and re.search(r"(?i)\bRTX\b", g) and "ZLUDA" not in g)


def kim_trt_ready():
    try:
        m = json.load(open(KIM_TRT_META, encoding="utf-8"))
        if os.path.exists(KIM_TRT_ENGINE) and os.path.exists(KIM_TRT_LIB_PTR) and m.get("gpu") and \
                m["gpu"] == (_bstate().get("gpu") or m["gpu"]):
            return m
    except Exception:
        pass
    return None


def kim_trt_state_text():
    m = kim_trt_ready()
    return (f"{KIM_TRT_DIR}   движок под {m['gpu']}, TensorRT {m['trt']}: разметка ×{m['speed']:g}, "
            f"расхождение с обычным расчётом −{m['snr']:g} дБ") if m else None


def kim_trt_install(progress, log):
    R = Runner(log)
    _bandit_env()
    py = bandit_python()
    ti = bandit_torch_info(R)
    if not (py and ti and ti[1]):
        raise RuntimeError("нужен установленный ИИ (BandIt и Kim) на видеокарте NVIDIA")
    code, o = R.run([py, "-c", "import torch;print('CU', torch.version.cuda)"], quiet=True)
    m = re.search(r"CU (\d+)", o)
    if not m:
        raise RuntimeError("PyTorch без CUDA — TensorRT не нужен")
    cu = m.group(1)
    os.makedirs(KIM_TRT_DIR, exist_ok=True)
    uv = os.path.join(BANDIT_DIR, "uv", "uv.exe" if IS_WIN else "uv")
    pk = [f"tensorrt-cu{cu}", f"tensorrt-cu{cu}-libs", f"tensorrt-cu{cu}-bindings", "onnx==1.17.0",
          "onnxscript", "onnx-ir", "ml_dtypes"]
    progress(0.05)
    log("  TensorRT: установка " + ", ".join(pk))
    old = [d for d in os.listdir(KIM_TRT_DIR) if d == "lib" or d.startswith("lib_")]
    lib = os.path.join(KIM_TRT_DIR, time.strftime("lib_%Y%m%d_%H%M%S"))
    code, o = R.run([uv, "pip", "install", "--python", py, "--target", lib, "--no-deps"] + pk)
    if code:
        shutil.rmtree(lib, ignore_errors=True)
        raise RuntimeError("TensorRT не установился:\n" + o[-800:])
    prev = os.environ.get("ATMOSDUB_TRT_LIB")
    os.environ["ATMOSDUB_TRT_LIB"] = lib
    try:
        code, o = R.run([py, "-c", KIM_TRT_COMMON + "\ntrt = trt_import()\nprint('TRTVER', trt.__version__)\n"],
                        quiet=True)
    finally:
        if prev is None:
            os.environ.pop("ATMOSDUB_TRT_LIB", None)
        else:
            os.environ["ATMOSDUB_TRT_LIB"] = prev
    if "TRTVER" not in o:
        shutil.rmtree(lib, ignore_errors=True)
        raise RuntimeError("TensorRT установился, но не запускается:\n" + o[-600:])
    with open(KIM_TRT_LIB_PTR, "w", encoding="utf-8") as f:
        f.write(os.path.basename(lib))
    for d in old:
        shutil.rmtree(os.path.join(KIM_TRT_DIR, d), ignore_errors=True)
    progress(0.5)
    bp = os.path.join(KIM_TRT_DIR, "kim_trt_build.py")
    with open(bp, "w", encoding="utf-8") as f:
        f.write(KIM_TRT_BUILD)
    cfg, ck = bandit_model_files("kim")
    if bandit_model_verify("kim", log):
        os.environ.pop("TORCH_FORCE_WEIGHTS_ONLY_LOAD", None)
    else:
        os.environ["TORCH_FORCE_WEIGHTS_ONLY_LOAD"] = "1"
    os.environ["ATMOSDUB_TRT_LIB"] = kim_trt_lib()
    for f_ in (KIM_TRT_ENGINE, KIM_TRT_META):
        try: os.remove(f_)
        except Exception: pass
    code, o = R.run([py, "-u", bp, os.path.dirname(bandit_inference()), cfg, ck, KIM_TRT_DIR],
                    on_line=lambda ln: log("  " + ln.strip()) if ln.strip() else None, quiet=True)
    mm = re.search(r"TRT_OK (.+)", o)
    if not mm:
        f_ = re.search(r"TRT_FAIL (.+)", o)
        raise RuntimeError("движок TensorRT не собрался: " + (f_.group(1) if f_ else o[-600:]))
    progress(1.0)
    log("  TensorRT для Kim готов: " + mm.group(1))
    return True


def kim_trt_cmd(cmd, mid):
    if mid != "kim" or not kim_trt_ready() or "--force_cpu" in cmd:
        return cmd
    rp = os.path.join(KIM_TRT_DIR, "kim_trt_run.py")
    try:
        if not os.path.exists(rp) or open(rp, encoding="utf-8").read() != KIM_TRT_RUN:
            with open(rp, "w", encoding="utf-8") as f:
                f.write(KIM_TRT_RUN)
    except Exception:
        return cmd
    os.environ["ATMOSDUB_TRT_LIB"] = kim_trt_lib()
    os.environ["ATMOSDUB_KIM_TRT"] = KIM_TRT_ENGINE
    return [cmd[0], "-u", rp] + cmd[1:]


DBS_INFER_SRC = r'''# -*- coding: utf-8 -*-
# AtmosDub: запуск DBS-TIGER (Dynamic Band Splitting, JusperLee/Dynamic-Band-Splitting) с теми же ключами, что
# inference.py из MSST, и с тем же видом результата: <store_dir>/<имя файла>/speech.flac и other.flac.
# Модель моно, 44,1 кГц, три источника: музыка, эффекты, речь; куски по 6 с с шагом 3 с, усреднение поровну
# (как dbs.engine.inference.chunked — протокол авторов для DnR v2). «other» = музыка + эффекты.
# Код модели берётся из скачанного архива репозитория (DBS_CODE); пакет dbs.models подменяется пустым, чтобы
# не грузить модели RoFormer (им нужен rotary-embedding-torch новее, чем в окружении MSST); без huggingface_hub
# вместо PyTorchModelHubMixin — пустая заглушка (веса и настройки читаются здесь напрямую).
import argparse
import inspect
import json
import math
import os
import sys
import types

import numpy as np
import soundfile as sf

SR = 44100
CHUNK_S, HOP_S = 6.0, 3.0


def find_code(start):
    for d, _, fs in os.walk(start):
        if "tiger.py" in fs and os.path.basename(d) == "models" and \
                os.path.basename(os.path.dirname(d)) == "dbs":
            return os.path.dirname(os.path.dirname(d))
    return None


def load_model_class(code_root):
    sys.path.insert(0, code_root)
    import dbs                                                      # noqa: F401 (только версия)
    try:
        import dbs.hub                                              # noqa: F401
    except Exception:
        hub = types.ModuleType("dbs.hub")

        class PyTorchModelHubMixin:
            def __init_subclass__(cls, **kw):
                super().__init_subclass__()
        hub.PyTorchModelHubMixin = PyTorchModelHubMixin
        hub.HUB_KWARGS = {}
        sys.modules["dbs.hub"] = hub
    pkg = types.ModuleType("dbs.models")
    pkg.__path__ = [os.path.join(code_root, "dbs", "models")]
    sys.modules["dbs.models"] = pkg
    from dbs.models.tiger import DBSTIGER
    return DBSTIGER


def build(cls, model_dir, ckpt, torch):
    cfg = {}
    cp = os.path.join(model_dir, "config.json")
    if os.path.isfile(cp):
        with open(cp, encoding="utf-8") as f:
            cfg = json.load(f)
        if isinstance(cfg.get("init_kwargs"), dict):
            cfg = cfg["init_kwargs"]
    ok_ = set(inspect.signature(cls.__init__).parameters) - {"self"}
    model = cls(**{k: v for k, v in cfg.items() if k in ok_})
    if ckpt.endswith(".safetensors"):
        try:
            from safetensors.torch import load_model
            load_model(model, ckpt, strict=True)
        except ImportError:
            from safetensors.torch import load_file
            model.load_state_dict(load_file(ckpt), strict=True)
    else:
        sd = torch.load(ckpt, map_location="cpu", weights_only=True)
        sd = sd.get("state_dict", sd) if isinstance(sd, dict) else sd
        sd = {k[6:] if k.startswith("model.") else k: v for k, v in sd.items()}
        model.load_state_dict(sd, strict=True)
    return model.eval()


def resample(x, sr_in, sr_out):
    if sr_in == sr_out:
        return x
    g = math.gcd(int(sr_in), int(sr_out))
    try:
        from scipy.signal import resample_poly
        return resample_poly(x, sr_out // g, sr_in // g).astype(np.float32)
    except Exception:
        n = int(round(len(x) * sr_out / sr_in))
        return np.interp(np.arange(n) * (sr_in / sr_out), np.arange(len(x)), x).astype(np.float32)


def separate(model, x, torch, dev, on_prog):
    """x: моно float32 44,1 кГц → [3, n] (музыка, эффекты, речь). Как dbs.engine.inference.chunked."""
    chunk, hop = int(round(SR * CHUNK_S)), int(round(SR * HOP_S))
    n = len(x)
    mix = torch.from_numpy(np.ascontiguousarray(x, np.float32)).view(1, 1, -1)

    def run(piece):
        out = model(piece.to(dev))
        out = out[0] if isinstance(out, (tuple, list)) else out
        return out[0].float().cpu()                                 # [3, len]
    with torch.inference_mode():
        if n <= chunk:
            on_prog(1.0)
            if n > chunk // 2:
                return run(mix).numpy()
            return run(torch.nn.functional.pad(mix, (0, chunk - n)))[:, :n].numpy()
        out = np.zeros((3, n), np.float64)
        w = np.zeros(n, np.float64)
        starts = []
        s = 0
        while s < n:
            starts.append(s)
            if s + chunk >= n:
                break
            s += hop
        for i, s in enumerate(starts):
            valid = min(chunk, n - s)
            piece = mix[..., s:s + valid]
            if valid < chunk:
                piece = torch.nn.functional.pad(piece, (0, chunk - valid))
            out[:, s:s + valid] += run(piece)[:, :valid].numpy()
            w[s:s + valid] += 1.0
            on_prog((i + 1) / len(starts))
        return (out / w).astype(np.float32)


def save(path_no_ext, v, flac):
    pk = float(np.max(np.abs(v))) if len(v) else 0.0
    if flac and pk <= 0.999:                                        # FLAC 24 бит — без перегруза
        sf.write(path_no_ext + ".flac", v, SR, subtype="PCM_24")
    else:
        sf.write(path_no_ext + ".wav", v, SR, subtype="FLOAT")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model_type", default="dbs_tiger")
    ap.add_argument("--config_path", default="")
    ap.add_argument("--start_check_point", required=True)
    ap.add_argument("--input_folder", required=True)
    ap.add_argument("--store_dir", required=True)
    ap.add_argument("--flac_file", action="store_true")
    ap.add_argument("--pcm_type", default="PCM_24")
    ap.add_argument("--force_cpu", action="store_true")
    a, _ = ap.parse_known_args()
    import torch
    code_root = os.environ.get("ATMOSDUB_DBS_CODE") or ""
    code_root = find_code(code_root) if code_root else None
    if not code_root:
        print("ERROR: код DBS не найден (ATMOSDUB_DBS_CODE)", flush=True)
        sys.exit(2)
    dev = "cuda" if (not a.force_cpu and torch.cuda.is_available()) else "cpu"
    if dev == "cpu":
        try:
            torch.set_num_threads(max(1, os.cpu_count() or 4))
        except Exception:
            pass
    cls = load_model_class(code_root)
    model = build(cls, os.path.dirname(os.path.abspath(a.start_check_point)), a.start_check_point, torch).to(dev)
    print(f"DBS-TIGER: {dev}, {sum(p.numel() for p in model.parameters()) / 1e6:.2f} млн параметров", flush=True)
    names = sorted(f for f in os.listdir(a.input_folder) if f.lower().endswith(".wav"))
    os.makedirs(a.store_dir, exist_ok=True)
    for k, fn in enumerate(names):
        print(f"Processing {fn}", flush=True)
        data, sr = sf.read(os.path.join(a.input_folder, fn), dtype="float32", always_2d=True)
        x = resample(data.mean(1).astype(np.float32), sr, SR)
        last = {"p": -1}

        def on_prog(f, k=k):
            p = int(100 * (k + f) / len(names))
            if p != last["p"]:
                last["p"] = p
                print(f"{p:3d}%|", flush=True)
        est = separate(model, x, torch, dev, on_prog)
        od = os.path.join(a.store_dir, fn[:-4])
        os.makedirs(od, exist_ok=True)
        save(os.path.join(od, "speech"), est[2], a.flac_file)
        save(os.path.join(od, "other"), est[0] + est[1], a.flac_file)
    print("DBS-TIGER: готово", flush=True)


if __name__ == "__main__":
    main()
'''


try:
    ai_models_cfg()
except Exception:
    pass
