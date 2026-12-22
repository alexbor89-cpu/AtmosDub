# -*- coding: utf-8 -*-
import os, sys, time
import torch
from torch import nn
from einops import rearrange, pack, unpack, repeat


class Core(nn.Module):

    def __init__(self, m):
        super().__init__()
        self.m = m

    def forward(self, x):
        m = self.m
        x = m.band_split(x)
        store = [None] * len(m.layers)
        for i, blk in enumerate(m.layers):
            if len(blk) == 3:
                lt, tt, ft = blk
                x, ps = pack([x], "b * d")
                x = lt(x)
                x, = unpack(x, ps, "b * d")
            else:
                tt, ft = blk
            if m.skip_connection:
                for j in range(i):
                    x = x + store[j]
            x = rearrange(x, "b t f d -> b f t d")
            x, ps = pack([x], "* t d")
            x = tt(x)
            x, = unpack(x, ps, "* t d")
            x = rearrange(x, "b f t d -> b t f d")
            x, ps = pack([x], "* f d")
            x = ft(x)
            x, = unpack(x, ps, "* f d")
            if m.skip_connection:
                store[i] = x
        return torch.stack([fn(x) for fn in m.mask_estimators], dim=1)


def pre(m, raw):
    b, s, T = raw.shape
    win = m.stft_window_fn(device="cpu")
    st = torch.stft(raw.reshape(b * s, T), **m.stft_kwargs, window=win, return_complex=True)
    st = torch.view_as_real(st)
    st = st.reshape(b, s, *st.shape[1:])
    st = rearrange(st, "b s f t c -> b (f s) t c")
    x = st[torch.arange(b)[..., None], m.freq_indices]
    x = rearrange(x, "b f t c -> b t (f c)")
    return st, x, win


def post(m, st, masks, win, T):
    b, n = st.shape[0], masks.shape[1]
    masks = rearrange(masks, "b n t (f c) -> b n f t c", c=2)
    st = rearrange(st, "b f t c -> b 1 f t c")
    st = torch.view_as_complex(st.contiguous())
    masks = torch.view_as_complex(masks.contiguous()).type(st.dtype)
    idx = repeat(m.freq_indices, "f -> b n f t", b=b, n=n, t=st.shape[-1])
    sx = repeat(st, "b 1 ... -> b n ...", n=n)
    ms = torch.zeros_like(sx).scatter_add_(2, idx, masks)
    denom = repeat(m.num_bands_per_freq, "f -> (f r) 1", r=m.audio_channels)
    st = st * (ms / denom.clamp(min=1e-8))
    st = rearrange(st, "b n (f s) t -> (b n s) f t", s=m.audio_channels)
    if m.zero_dc:
        st[:, 0] = 0.
    y = torch.istft(st, **m.stft_kwargs, window=win, return_complex=False,
                    length=T if m.match_input_audio_length else None)
    y = rearrange(y, "(b n s) t -> b n s t", b=b, s=m.audio_channels, n=n)
    if n == 1:
        y = rearrange(y, "b 1 s t -> b s t")
    return y


def export(m, path, T):
    core = Core(m).eval()
    for p in core.parameters():
        p.requires_grad_(False)
    _, x, _ = pre(m, torch.zeros(1, m.audio_channels, T))
    t = time.time()
    with torch.no_grad():
        try:
            torch.onnx.export(core, (x,), path, opset_version=17, input_names=["x"], output_names=["masks"],
                              dynamo=False, do_constant_folding=True)
        except TypeError:
            torch.onnx.export(core, (x,), path, opset_version=17, input_names=["x"], output_names=["masks"])
    return time.time() - t


def mem():
    try:
        import resource
        return f"{resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2 ** 20:.1f} ГБ"
    except Exception:
        return "?"


LIGHT_KEYS = ("stft_kwargs", "freq_indices", "num_bands_per_freq", "audio_channels", "zero_dc",
              "match_input_audio_length")


class Light:

    def __init__(self, d):
        for k in LIGHT_KEYS:
            setattr(self, k, d[k])
        wl = d["win_length"]
        self.stft_window_fn = lambda device="cpu": torch.hann_window(wl, device=device)

    @staticmethod
    def save(m, path):
        d = {k: getattr(m, k) for k in LIGHT_KEYS}
        d["win_length"] = m.stft_kwargs.get("win_length") or m.stft_kwargs["n_fft"]
        torch.save(d, path)

    @staticmethod
    def load(path):
        return Light(torch.load(path, weights_only=False))


def session(path, threads):
    import onnxruntime as ort
    so = ort.SessionOptions()
    so.intra_op_num_threads = threads
    so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    so.enable_mem_pattern = False
    so.enable_cpu_mem_arena = False
    return ort.InferenceSession(path, so, providers=["CPUExecutionProvider"])


def run_ort(m, sess, raw):
    st, x, win = pre(m, raw)
    outs = [torch.from_numpy(sess.run(None, {"x": x[i:i + 1].numpy()})[0]) for i in range(x.shape[0])]
    return post(m, st, torch.cat(outs, 0), win, raw.shape[-1])


class KimOrt(nn.Module):

    def __init__(self, m, path, threads=8):
        super().__init__()
        self.m = m
        self.sess = session(path, threads)

    def forward(self, raw):
        with torch.inference_mode():
            return run_ort(self.m, self.sess, raw.float().cpu())


def load_kim(B):
    M = os.path.join(B, "msst", "Music-Source-Separation-Training-main")
    if M not in sys.path:
        sys.path.insert(0, M)
    os.chdir(M)
    from utils.settings import get_model_from_config
    cfg = os.path.join(B, "models", "kim", "config_vocals_mel_band_roformer_kj.yaml")
    txt = open(cfg, encoding="utf-8").read().replace("flash_attn: True", "flash_attn: False")
    cfg2 = os.path.join(B, "work", "kim_onnx_config.yaml")
    os.makedirs(os.path.dirname(cfg2), exist_ok=True)
    open(cfg2, "w", encoding="utf-8").write(txt)
    model, conf = get_model_from_config("mel_band_roformer", cfg2)
    sd = torch.load(os.path.join(B, "models", "kim", "MelBandRoformer.ckpt"), map_location="cpu", weights_only=False)
    if isinstance(sd, dict) and "state_dict" in sd:
        sd = sd["state_dict"]
    model.load_state_dict(sd)
    return model.eval(), conf


def _say_to(log_path):
    out = open(log_path, "a", encoding="utf-8")

    def say(s):
        print(s, flush=True)
        out.write(s + "\n")
        out.flush()
    return say


def test_ref(B, log_path):
    say = _say_to(log_path)
    torch.manual_seed(0)
    say(f"torch {torch.__version__}, потоков процессора: {os.cpu_count()}")
    m, conf = load_kim(B)
    T = int(conf.audio.chunk_size)
    say(f"Kim загружен, кусок {T} отсчётов ({T / 44100:.1f} с)")
    raw = torch.randn(1, 2, T) * 0.1
    raw += 0.3 * torch.sin(torch.arange(T) * 2 * 3.14159 * 220 / 44100)
    torch.set_num_threads(8)
    with torch.inference_mode():
        t = time.time()
        ref = m(raw)
        say(f"PyTorch: {time.time() - t:.1f} с на кусок; память {mem()}")
    d = os.path.join(B, "models", "kim")
    torch.save({"raw": raw, "ref": ref, "t_pt": time.time() - t}, os.path.join(B, "work", "kim_onnx_ref.pt"))
    Light.save(m, os.path.join(d, "kim_core.light.pt"))
    p32 = os.path.join(d, "kim_core.onnx")
    if os.path.isfile(p32) and os.path.getsize(p32) > 10 ** 8:
        say("ONNX уже есть — без нового экспорта")
    else:
        say(f"экспорт в ONNX: {export(m, p32, T):.0f} с, {os.path.getsize(p32) / 2 ** 20:.0f} МБ; память {mem()}")


def test_ort(B, log_path, kind="fp32", prepack=True, threads=8):
    say = _say_to(log_path)
    import onnxruntime as ort
    d = os.path.join(B, "models", "kim")
    m = Light.load(os.path.join(d, "kim_core.light.pt"))
    r = torch.load(os.path.join(B, "work", "kim_onnx_ref.pt"), weights_only=False)
    raw, ref, t_pt = r["raw"], r["ref"], r["t_pt"]
    p = os.path.join(d, "kim_core.onnx")
    if kind == "int8":
        p8 = os.path.join(d, "kim_core_int8.onnx")
        if not os.path.isfile(p8):
            from onnxruntime.quantization import quantize_dynamic, QuantType
            t = time.time()
            quantize_dynamic(p, p8, weight_type=QuantType.QInt8)
            say(f"int8: {time.time() - t:.0f} с, {os.path.getsize(p8) / 2 ** 20:.0f} МБ; память {mem()}")
        p = p8
    so = ort.SessionOptions()
    so.intra_op_num_threads = threads
    so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    if not prepack:
        so.add_session_config_entry("session.disable_prepacking", "1")
    so.enable_mem_pattern = False
    so.enable_cpu_mem_arena = False
    t = time.time()
    sess = ort.InferenceSession(p, so, providers=["CPUExecutionProvider"])
    say(f"ONNX Runtime {kind}{'' if prepack else ' (без prepack)'}, {threads} потоков: загружено за "
        f"{time.time() - t:.0f} с; память {mem()}")
    with torch.inference_mode():
        t = time.time()
        run_ort(m, sess, raw)
        say(f"  первый расчёт: {time.time() - t:.1f} с; память {mem()}")
        t = time.time()
        y = run_ort(m, sess, raw)
        dt = time.time() - t
    rel = ((y - ref).pow(2).mean() / ref.pow(2).mean()).sqrt().item() * 100
    say(f"  {dt:.1f} с на кусок (PyTorch {t_pt:.1f} с → в {t_pt / dt:.2f} раза быстрее); расхождение {rel:.4f} %; "
        f"память {mem()}")


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "ref":
        test_ref(sys.argv[2], sys.argv[3])
    elif len(sys.argv) >= 4 and sys.argv[1] == "ort":
        test_ort(sys.argv[2], sys.argv[3], *(sys.argv[4:5] or ["fp32"]), prepack=(sys.argv[5:6] or ["1"])[0] == "1")
