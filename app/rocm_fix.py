# -*- coding: utf-8 -*-
import functools
import torch


def _cuda(dev):
    try:
        return dev is not None and torch.device(dev).type == "cuda"
    except Exception:
        return False


def _factory(name):
    f = getattr(torch, name, None)
    if f is None or getattr(f, "_atmosdub", False):
        return

    @functools.wraps(f)
    def g(*a, **k):
        dev = k.get("device")
        if _cuda(dev):
            k["device"] = "cpu"
            return f(*a, **k).to(dev)
        return f(*a, **k)
    g._atmosdub = True
    setattr(torch, name, g)


for _n in ("arange", "linspace", "logspace", "hann_window", "hamming_window", "blackman_window",
           "bartlett_window", "kaiser_window"):
    _factory(_n)


def _on_cpu(f):
    if getattr(f, "_atmosdub", False):
        return f

    @functools.wraps(f)
    def g(input, *a, **k):
        if torch.is_tensor(input) and input.is_cuda:
            dev = input.device
            a = [x.cpu() if torch.is_tensor(x) else x for x in a]
            k = {n: (v.cpu() if torch.is_tensor(v) else v) for n, v in k.items()}
            return f(input.cpu(), *a, **k).to(dev)
        return f(input, *a, **k)
    g._atmosdub = True
    return g


torch.stft = _on_cpu(torch.stft)
torch.istft = _on_cpu(torch.istft)
torch.Tensor.stft = _on_cpu(torch.Tensor.stft)
torch.Tensor.istft = _on_cpu(torch.Tensor.istft)
