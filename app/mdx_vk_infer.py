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
import mdx_vk
import inference as _inf

_orig_run_folder = _inf.run_folder
ST = {"mg": None, "g": None}


def _attach(model):
    ST["g"] = kim_vk.GPU(print)
    orig = model.forward
    hop = int(model.config.audio.hop_length)

    def fwd(raw, *a, **k):
        if a or k or raw.dim() != 3:
            return orig(raw, *a, **k)
        T = raw.shape[-1] // hop + 1
        if ST["mg"] is None or ST["mg"].T != T:
            ST["mg"] = mdx_vk.MDXGPU(ST["g"], model, T)
        return mdx_vk.mdx_forward_gpu(ST["mg"], model, raw).to(raw.device, raw.dtype)
    model.forward = fwd
    print("ATMOSDUB_VK: MDX23C на видеокарте через Vulkan", flush=True)


def run_folder(model, args, config, device, verbose=False):
    if getattr(args, "model_type", "") == "mdx23c":
        _attach(model)
    return _orig_run_folder(model, args, config, device, verbose)


_inf.run_folder = run_folder
_inf.proc_folder(None)
