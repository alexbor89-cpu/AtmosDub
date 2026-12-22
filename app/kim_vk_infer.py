# -*- coding: utf-8 -*-
import os, sys
B = os.path.dirname(os.path.abspath(__file__))
M = os.path.join(B, "msst", "Music-Source-Separation-Training-main")
for p_ in (M, B):
    if p_ not in sys.path:
        sys.path.insert(0, p_)
os.chdir(M)
sys.argv[0] = os.path.join(M, "inference.py")
import torch
import kim_vk
import inference as _inf
import utils.model_utils as _mu

_orig_run_folder = _inf.run_folder
_orig_demix = _mu.demix
ST = {"kg": None, "g": None, "stat": {}, "off": False}


def _kg(model, part):
    if ST["kg"] is None:
        with torch.inference_mode():
            _, x, _ = kim_vk.pre(model, part.float().cpu())
            xb = model.band_split(x)
        ST["kg"] = kim_vk.KimGPU(ST["g"], model, xb.shape[1], xb.shape[2])
        kg = ST["kg"]
        print(f"ATMOSDUB_VK_MODE: {kg.prec} {'flash' if kg.flash else 'gemm'}", flush=True)
    return ST["kg"]


def _attach(model):
    ST["g"] = kim_vk.GPU(print)
    orig = model.forward

    def fwd(raw, *a, **k):
        if a or k or raw.dim() != 3:
            return orig(raw, *a, **k)
        return kim_vk.kim_forward_gpu(_kg(model, raw[:1]), model, raw).to(raw.device, raw.dtype)
    model.forward = fwd
    print("ATMOSDUB_VK: Kim на видеокарте через Vulkan", flush=True)


def demix(config, model, mix, device, model_type, pbar=False):
    if model_type != "mel_band_roformer" or ST["g"] is None or ST["off"] or not ST["g"].tune.get("demix_ok"):
        return _orig_demix(config, model, mix, device, model_type, pbar)
    from utils.model_utils import prefer_target_instrument
    try:
        st = {}
        r = kim_vk.demix_vk(_kg, model, config, mix, prefer_target_instrument(config), stat=st)
    except Exception as ex:
        ST["off"] = True
        print(f"ATMOSDUB_VK_DEMIX_OFF: {str(ex)[:200]}", flush=True)
        return _orig_demix(config, model, mix, device, model_type, pbar)
    print(f"ATMOSDUB_VK_STAT: {st.get('all', 0)} {st.get('silent', 0)} {st.get('tail', 0)}", flush=True)
    return r


def run_folder(model, args, config, device, verbose=False):
    if getattr(args, "model_type", "") == "mel_band_roformer":
        _attach(model)
    return _orig_run_folder(model, args, config, device, verbose)


_mu.demix = demix
_inf.run_folder = run_folder
_inf.proc_folder(None)
