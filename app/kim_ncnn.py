# -*- coding: utf-8 -*-
import os, sys, time
import torch
from torch import nn
import torch.nn.functional as F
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


class PartBand(nn.Module):
    def __init__(self, m):
        super().__init__()
        self.m = m

    def forward(self, x):
        return self.m.band_split(x)


class PartLayer(nn.Module):

    def __init__(self, m, i):
        super().__init__()
        self.blk = m.layers[i]

    def forward(self, x):
        blk = self.blk
        if len(blk) == 3:
            lt, tt, ft = blk
            x, ps = pack([x], "b * d")
            x = lt(x)
            x, = unpack(x, ps, "b * d")
        else:
            tt, ft = blk
        x = rearrange(x, "b t f d -> b f t d")
        x, ps = pack([x], "* t d")
        x = tt(x)
        x, = unpack(x, ps, "* t d")
        x = rearrange(x, "b f t d -> b t f d")
        x, ps = pack([x], "* f d")
        x = ft(x)
        x, = unpack(x, ps, "* f d")
        return x


class PartMask(nn.Module):
    def __init__(self, m):
        super().__init__()
        self.m = m

    def forward(self, x):
        return torch.stack([fn(x) for fn in self.m.mask_estimators], dim=1)


class NTransformer(nn.Module):

    def __init__(self, tr, N):
        super().__init__()
        assert len(tr.layers) == 1
        attn, ff = tr.layers[0]
        H, Dh = attn.heads, attn.to_qkv.weight.shape[0] // 3 // attn.heads
        D = attn.to_qkv.weight.shape[1]
        self.H, self.Dh, self.N = H, Dh, N
        W = attn.to_qkv.weight.detach()
        Wq, Wk, Wv = W[:H * Dh], W[H * Dh:2 * H * Dh], W[2 * H * Dh:]
        P = torch.zeros(Dh, Dh)
        for i in range(Dh // 2):
            P[2 * i + 1, 2 * i] = -1.
            P[2 * i, 2 * i + 1] = 1.

        def rot_w(Wx):
            Wh = Wx.reshape(H, Dh, D)
            return torch.einsum("ed,hdk->hek", P.t(), Wh).reshape(H * Dh, D)
        sc = attn.scale
        self.q = nn.Linear(D, H * Dh, bias=False); self.q.weight.data = Wq * sc
        self.q2 = nn.Linear(D, H * Dh, bias=False); self.q2.weight.data = rot_w(Wq) * sc
        self.k = nn.Linear(D, H * Dh, bias=False); self.k.weight.data = Wk.clone()
        self.k2 = nn.Linear(D, H * Dh, bias=False); self.k2.weight.data = rot_w(Wk)
        self.v = nn.Linear(D, H * Dh, bias=False); self.v.weight.data = Wv.clone()
        self.g = attn.to_gates
        self.o = attn.to_out[0]
        self.n1, self.n2, self.n3 = attn.norm, ff.net[0], tr.norm
        self.f1, self.f2 = ff.net[1], ff.net[4]
        re_ = attn.rotary_embed
        with torch.no_grad():
            e = torch.zeros(1, 1, N, Dh); e[..., 0::2] = 1.
            o = torch.zeros(1, 1, N, Dh); o[..., 1::2] = 1.
            r2, r3 = re_.rotate_queries_or_keys(e), re_.rotate_queries_or_keys(o)
        cos = torch.zeros(N, Dh); sin = torch.zeros(N, Dh)
        cos[:, 0::2], cos[:, 1::2] = r2[0, 0, :, 0::2], r3[0, 0, :, 1::2]
        sin[:, 0::2], sin[:, 1::2] = -r3[0, 0, :, 0::2], r2[0, 0, :, 1::2]
        self.register_buffer("cos", cos[None, None].contiguous())
        self.register_buffer("sin", sin[None, None].contiguous())

    @staticmethod
    def rms(norm, x):
        return F.normalize(x, dim=-1) * (norm.scale * norm.gamma)

    def forward(self, x):
        _, B, N, D = x.shape
        H, Dh = self.H, self.Dh
        h = self.rms(self.n1, x)

        def heads(t):
            return t.reshape(1, B * N, H, Dh).permute(0, 2, 1, 3).reshape(1, H * B, N, Dh)
        q = heads(self.q(h)) * self.cos + heads(self.q2(h)) * self.sin
        k = heads(self.k(h)) * self.cos + heads(self.k2(h)) * self.sin
        v = heads(self.v(h))
        a = torch.softmax(torch.matmul(q, k.transpose(-1, -2)), dim=-1)
        out = torch.matmul(a, v)
        g = torch.sigmoid(self.g(h)).reshape(1, B * N, H).permute(0, 2, 1).reshape(1, H * B, N, 1)
        out = (out * g).reshape(1, H, B * N, Dh).permute(0, 2, 1, 3).reshape(1, B, N, H * Dh)
        x = self.o(out) + x
        x = self.f2(F.gelu(self.f1(self.rms(self.n2, x)))) + x
        return self.rms(self.n3, x)


TB = 20


def parts(m, x_band):
    assert not m.skip_connection, "skip_connection не поддержан"
    t_, f_, d_ = x_band.shape[1], x_band.shape[2], x_band.shape[3]
    out = []
    for i, blk in enumerate(m.layers):
        assert len(blk) == 2, "linear_transformer не поддержан"
        out.append((f"t{i}", NTransformer(blk[0], t_), torch.randn(1, TB, t_, d_), blk[0]))
        out.append((f"f{i}", NTransformer(blk[1], f_), torch.randn(1, t_, f_, d_), blk[1]))
    return out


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



def _say_to(log_path):
    out = open(log_path, "a", encoding="utf-8")

    def say(s):
        print(s, flush=True)
        out.write(s + "\n")
        out.flush()
    return say


def step_convert(B, log_path):
    say = _say_to(log_path)
    torch.manual_seed(0)
    m, conf = load_kim(B)
    T = int(conf.audio.chunk_size)
    raw = torch.randn(1, 2, T) * 0.1
    raw += 0.3 * torch.sin(torch.arange(T) * 2 * 3.14159 * 220 / 44100)
    torch.set_num_threads(8)
    W = os.path.join(B, "work", "ncnn")
    os.makedirs(W, exist_ok=True)
    with torch.inference_mode():
        t = time.time()
        ref = m(raw)
        t_pt = time.time() - t
        st, x, win = pre(m, raw)
        masks_ref = Core(m)(x)
    say(f"PyTorch: {t_pt:.1f} с на кусок; вход ядра {tuple(x.shape)}, выход {tuple(masks_ref.shape)}; память {mem()}")
    torch.save({"raw": raw, "ref": ref, "t_pt": t_pt, "x": x, "masks": masks_ref}, os.path.join(W, "ref.pt"))
    Light.save(m, os.path.join(W, "light.pt"))
    import onnxruntime as ort
    shapes = []
    with torch.no_grad():
        xb = m.band_split(x)
        for name, part, ex, orig in parts(m, xb):
            part.eval()
            o_ = orig(ex[0])
            e_ = (part(ex)[0] - o_).pow(2).mean().sqrt() / o_.pow(2).mean().sqrt() * 100
            say(f"  {name}: своя форма против MSST — расхождение {e_.item():.5f} %")
            for p_ in part.parameters():
                p_.requires_grad_(False)
            f = os.path.join(W, f"{name}.onnx")
            if not os.path.isfile(f.replace(".onnx", "_opt.onnx")):
                t = time.time()
                torch.onnx.export(part, (ex,), f, opset_version=17, input_names=["x"], output_names=["y"],
                                  dynamo=False)
                so = ort.SessionOptions()
                so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
                so.optimized_model_filepath = f.replace(".onnx", "_opt.onnx")
                so.enable_mem_pattern = False
                so.enable_cpu_mem_arena = False
                ort.InferenceSession(f, so, providers=["CPUExecutionProvider"])
                os.remove(f)
                say(f"  {name}: вход {list(ex.shape)}, {time.time() - t:.0f} с")
            shapes.append((name, list(ex.shape)))
        xl0 = PartLayer(m, 0)(xb)
        torch.save({"band": xb[0], "l0": xl0[0]}, os.path.join(W, "ref_parts.pt"))
        torch.save({k: v for k, v in m.state_dict().items() if k.startswith(("band_split.", "mask_estimators."))},
                   os.path.join(W, "band_mask.pt"))
    open(os.path.join(W, "parts.txt"), "w").write(
        "\n".join(f"{n} [{','.join(map(str, sh))}]f32" for n, sh in shapes) + "\n")
    say("части: " + ", ".join(n for n, _ in shapes))


def fix_param(src, dst):
    L = open(src).read().splitlines()
    head, body = L[:2], L[2:]
    nl, nb = map(int, head[1].split())
    out = []
    for ln in body:
        f = ln.split()
        if not f or f[0] != "F.linear":
            out.append(ln)
            continue
        name, ni, no = f[1], int(f[2]), int(f[3])
        ins, outs = f[4:4 + ni], f[4 + ni:4 + ni + no]
        if ni == 2:
            out.append(f"MatMul {name} 2 1 {ins[0]} {ins[1]} {outs[0]} 0=1")
        else:
            tmp = f"{name}_mm"
            out.append(f"MatMul {name} 2 1 {ins[0]} {ins[1]} {tmp} 0=1")
            out.append(f"BinaryOp {name}_bias 2 1 {tmp} {ins[2]} {outs[0]} 0=0")
            nl += 1
            nb += 1
    open(dst, "w").write("\n".join([head[0], f"{nl} {nb}"] + out) + "\n")


def step_run(B, log_path, gpu="1", fp16="1"):
    say = _say_to(log_path)
    import numpy as np
    import ncnn
    W = os.path.join(B, "work", "ncnn")
    r = torch.load(os.path.join(W, "ref.pt"), weights_only=False)
    m = Light.load(os.path.join(W, "light.pt"))
    if gpu == "1":
        say(f"Vulkan: видеокарт {ncnn.get_gpu_count()}" +
            (f", «{ncnn.get_gpu_info(0).device_name()}»" if ncnn.get_gpu_count() else ""))
    names = [l.split()[0] for l in open(os.path.join(W, "parts.txt")).read().splitlines() if l.strip()]
    if os.environ.get("ATMOSDUB_F_CPU") == "1":
        names = [n for n in names if not n.startswith("f")]
        say("  (полосы — PyTorch на процессоре, по времени — ncnn)")
    nets = []
    for n in names:
        net = ncnn.Net()
        net.opt.use_vulkan_compute = gpu == "1"
        net.opt.use_fp16_packed = net.opt.use_fp16_storage = net.opt.use_fp16_arithmetic = fp16 == "1"
        net.opt.num_threads = 8
        fix_param(os.path.join(W, f"{n}.ncnn.param"), os.path.join(W, f"{n}.fix.param"))
        if net.load_param(os.path.join(W, f"{n}.fix.param")) != 0:
            raise RuntimeError(f"ncnn: часть {n} не загрузилась (param)")
        net.load_model(os.path.join(W, f"{n}.ncnn.bin"))
        nets.append(net)
    x = r["x"][0].numpy().astype(np.float32)

    nets = dict(zip(names, nets))

    def run(n, a):
        ex = nets[n].create_extractor()
        ex.input("in0", ncnn.Mat(np.ascontiguousarray(a, dtype=np.float32)))
        ret, o = ex.extract("out0")
        if ret != 0:
            raise RuntimeError(f"ncnn: часть {n}, extract вернул {ret}")
        return np.array(o)

    rp = torch.load(os.path.join(W, "ref_parts.pt"), weights_only=False)
    relp = lambda a, b: float(np.sqrt(((a - b) ** 2).mean() / (b ** 2).mean()) * 100)
    dbg = {}

    mf = load_kim(B)[0]
    torch.set_num_threads(8)

    def core(xn):
        t0_ = time.time()
        with torch.inference_mode():
            h = mf.band_split(torch.from_numpy(xn)[None])[0].numpy()
        dbg["cpu"] = time.time() - t0_
        dbg["band"] = relp(h, rp["band"].numpy())
        L = sum(1 for n in names if n.startswith("t"))
        for i in range(L):
            ht = np.ascontiguousarray(h.transpose(1, 0, 2))
            ht = np.concatenate([run(f"t{i}", ht[k:k + TB]).reshape(-1, ht.shape[1], ht.shape[2])
                                 for k in range(0, ht.shape[0], TB)], 0)
            h = ht.transpose(1, 0, 2)
            if os.environ.get("ATMOSDUB_F_CPU") == "1":
                with torch.inference_mode():
                    h = mf.layers[i][1](torch.from_numpy(np.ascontiguousarray(h, dtype=np.float32))).numpy()
            else:
                h = run(f"f{i}", h).reshape(h.shape)
            if i == 0:
                dbg["l0"] = relp(h, rp["l0"].numpy())
        t0_ = time.time()
        with torch.inference_mode():
            mk = PartMask(mf)(torch.from_numpy(np.ascontiguousarray(h, dtype=np.float32))[None])
        dbg["cpu"] += time.time() - t0_
        return mk

    tag = f"ncnn {'Vulkan' if gpu == '1' else 'процессор'}{', float16' if fp16 == '1' else ', float32'}"
    t = time.time()
    mk = core(x)
    say(f"{tag}: первый расчёт ядра {time.time() - t:.1f} с; выход {tuple(mk.shape)}; память {mem()}; "
        f"расхождение после полос {dbg.get('band', -1):.3f} %, после слоя 1 {dbg.get('l0', -1):.3f} %; "
        f"из них процессор (полосы+маски) {dbg.get('cpu', 0):.1f} с")
    t = time.time()
    mk = core(x)
    dt = time.time() - t
    mr = r["masks"]
    mk = mk.reshape(mr.shape)
    e_core = ((mk - mr).pow(2).mean() / mr.pow(2).mean()).sqrt().item() * 100
    raw, ref = r["raw"], r["ref"]
    with torch.inference_mode():
        st, _, win = pre(m, raw)
        t2 = time.time()
        y = post(m, st, mk, win, raw.shape[-1])
        t_post = time.time() - t2
    e = ((y - ref).pow(2).mean() / ref.pow(2).mean()).sqrt().item() * 100
    say(f"  ядро {dt:.1f} с (+ STFT/маски/ISTFT {t_post:.1f} с); PyTorch {r['t_pt']:.1f} с → в "
        f"{r['t_pt'] / (dt + t_post):.2f} раза быстрее; расхождение: ядро {e_core:.3f} %, звук {e:.3f} %")


def step_prep(B, log_path):
    say = _say_to(log_path)
    import onnxruntime as ort
    W = os.path.join(B, "work", "ncnn")
    tiny = nn.Sequential(nn.Linear(16, 32), nn.GELU(), nn.Linear(32, 8)).eval()
    with torch.no_grad():
        torch.onnx.export(tiny, (torch.randn(1, 4, 16),), os.path.join(W, "tiny.onnx"), opset_version=17,
                          dynamo=False)
    so = ort.SessionOptions()
    so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
    so.optimized_model_filepath = os.path.join(W, "core_opt.onnx")
    so.enable_mem_pattern = False
    so.enable_cpu_mem_arena = False
    t = time.time()
    ort.InferenceSession(os.path.join(W, "core.onnx"), so, providers=["CPUExecutionProvider"])
    say(f"core_opt.onnx (константы свёрнуты): {time.time() - t:.0f} с, "
        f"{os.path.getsize(os.path.join(W, 'core_opt.onnx')) / 2 ** 20:.0f} МБ")


def step_dbg(B, log_path, part="t0"):
    say = _say_to(log_path)
    import numpy as np
    import ncnn
    W = os.path.join(B, "work", "ncnn")
    fix_param(os.path.join(W, f"{part}.ncnn.param"), os.path.join(W, f"{part}.fix.param"))
    lines = open(os.path.join(W, f"{part}.fix.param")).read().splitlines()[2:]
    blobs = []
    for ln in lines:
        f = ln.split()
        ni, no = int(f[2]), int(f[3])
        for b_ in f[4 + ni:4 + ni + no]:
            blobs.append((b_, f[0], f[1]))
    shp = [int(v) for v in open(os.path.join(W, "parts.txt")).read().split(part + " [")[1].split("]")[0].split(",")]
    x = np.random.randn(*shp[1:]).astype(np.float32) * 0.5
    for gpu in (False, True):
        net = ncnn.Net()
        net.opt.use_vulkan_compute = gpu
        net.opt.num_threads = 8
        r1 = net.load_param(os.path.join(W, f"{part}.fix.param"))
        r2 = net.load_model(os.path.join(W, f"{part}.ncnn.bin"))
        say(f"{part} {'Vulkan' if gpu else 'процессор'}: load_param {r1}, load_model {r2}")
        bad = None
        prog = open(log_path + ".dbg", "w")
        for b_, typ, name in blobs:
            prog.write(f"{part} {'gpu' if gpu else 'cpu'}: {typ} {name} → {b_}\n"); prog.flush()
            ex = net.create_extractor()
            ex.input("in0", ncnn.Mat(x))
            ret, o = ex.extract(b_)
            if ret != 0:
                bad = (b_, typ, name)
                break
            sh = (o.c, o.d, o.h, o.w) if hasattr(o, "d") else (o.c, o.h, o.w)
            if typ in ("MatMul", "Permute", "Reshape", "Softmax", "Normalize", "BinaryOp"):
                pass
        say(f"  первый неудачный: {bad}" if bad else "  все блобы достаются")
        if bad:
            i = [b for b, _, _ in blobs].index(bad[0])
            for b_, typ, name in blobs[max(0, i - 4):i]:
                ex = net.create_extractor(); ex.input("in0", ncnn.Mat(x)); ret, o = ex.extract(b_)
                say(f"    до него: {typ} {name} → {b_}: dims {o.dims} c{o.c} d{getattr(o, 'd', 1)} h{o.h} w{o.w}")
            say("    сам слой: " + next(l for l in lines if l.split()[1] == bad[2]))


if __name__ == "__main__":
    if sys.argv[1] == "prep":
        step_prep(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == "convert":
        step_convert(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == "dbg":
        step_dbg(sys.argv[2], sys.argv[3], *sys.argv[4:5])
    elif sys.argv[1] == "run":
        step_run(sys.argv[2], sys.argv[3], *sys.argv[4:6])
