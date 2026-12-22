# -*- coding: utf-8 -*-

MDX_VK_SRC = r'''# -*- coding: utf-8 -*-
"""AtmosDub: MDX23C (MSST, TFC_TDF_net) на видеокарте через Vulkan — свои шейдеры WGSL (wgpu), как Kim (kim_vk).

На видеокарте — вся сеть: первая свёртка, 5 ступеней кодировщика, середина, 5 ступеней декодировщика, выход.
На процессоре (PyTorch) — STFT, перестановка полос, ISTFT. Слои сводятся к одному умножению матриц с разной
выборкой второго множителя (свёртка 3×3 — «на лету», без развёрнутой матрицы), нормировка (InstanceNorm + GELU) —
своим ядром. Раскладка признаков на видеокарте: [канал][кадр][частота] (частота — подряд).
Каждый блок — отдельной отправкой (одна длинная отправка на Steam Deck кончалась сбросом видеокарты).

  python mdx_vk.py test <папка bandit> <журнал> [звук]   — сверка с PyTorch и замер скорости"""
import os, sys, time
import numpy as np

# ─────────────── умножение матриц C[m][n] = Σ_k A[m][k]·B(n, k) ───────────────
# A — строки подряд (веса свёрток / признаки для слоя по частоте). B(n, k) — по способу выборки:
#   rows  — B[boff + n·ldb + k]              (веса nn.Linear: слой по частоте)
#   cols  — B[boff + k·ldb + n]              (признаки [канал][позиция]: свёртка 1×1)
#   conv3 — признаки [ci][t][f], k = ci·9 + kt·3 + kf, n = t·F + f, края — нули (свёртка 3×3, шаг 1)
#   down2 — признаки [ci][2t'+dt][2f'+df], k = ci·4 + dt·2 + df, n = t'·(F/2) + f'   (свёртка 2×2, шаг 2)
# Запись: plain — C[coff + m·ldc + n]; up2 — C[co][2t+dt][2f+df] (обратная свёртка 2×2, шаг 2: по одному (dt, df)).
# Флаги: 1 — прибавить к тому, что в C; 2 — GELU. Плитка 64×64, шаг по K 16, 16×16 потоков, 4×4 на поток.
def wgsl_gemm(bmode, smode, ht="f32"):
    L = []
    w = L.append
    if ht == "f16":
        w("enable f16;")
    w("struct P { M: u32, N: u32, K: u32, aoff: u32, lda: u32, boff: u32, ldb: u32, coff: u32,"
      " ldc: u32, T: u32, F: u32, fl: u32, dt: u32, df: u32, _a: u32, _b: u32 }")
    w("@group(0) @binding(0) var<storage, read> A: array<f32>;")
    w("@group(0) @binding(1) var<storage, read> B: array<f32>;")
    w("@group(0) @binding(2) var<storage, read_write> C: array<f32>;")
    w("@group(0) @binding(3) var<uniform> p: P;")
    w(f"var<workgroup> As: array<{ht}, 1024>;")
    w(f"var<workgroup> Bs: array<{ht}, 1024>;")
    w("fn erf_(x: f32) -> f32 {")
    w("  let t = 1.0 / (1.0 + 0.3275911 * abs(x));")
    w("  let y = 1.0 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t"
      " + 0.254829592) * t * exp(-x * x);")
    w("  return select(-y, y, x >= 0.0);")
    w("}")
    w("fn ldB(n: u32, k: u32) -> f32 {")
    if bmode == "rows":
        w("  return B[p.boff + n * p.ldb + k];")
    elif bmode == "cols":
        w("  return B[p.boff + k * p.ldb + n];")
    elif bmode == "conv3":
        w("  let t = i32(n / p.F); let f = i32(n % p.F); let ci = k / 9u; let r = k % 9u;")
        w("  let tt = t + i32(r / 3u) - 1; let ff = f + i32(r % 3u) - 1;")
        w("  if (tt < 0 || ff < 0 || tt >= i32(p.T) || ff >= i32(p.F)) { return 0.0; }")
        w("  return B[p.boff + ci * p.T * p.F + u32(tt) * p.F + u32(ff)];")
    elif bmode == "down2":
        w("  let Fo = p.F / 2u; let t = n / Fo; let f = n % Fo; let ci = k / 4u; let r = k % 4u;")
        w("  return B[p.boff + ci * p.T * p.F + (2u * t + r / 2u) * p.F + 2u * f + r % 2u];")
    w("}")
    w("fn ix(m: u32, n: u32) -> u32 {")
    if smode == "plain":
        w("  return p.coff + m * p.ldc + n;")
    else:
        w("  let t = n / p.F; let f = n % p.F;")
        w("  return p.coff + m * (4u * p.T * p.F) + (2u * t + p.dt) * (2u * p.F) + 2u * f + p.df;")
    w("}")
    w("@compute @workgroup_size(16, 16, 1)")
    w("fn main(@builtin(local_invocation_id) l: vec3<u32>, @builtin(workgroup_id) w: vec3<u32>) {")
    w("  let row0 = w.y * 64u; let col0 = w.x * 64u + w.z * 4194240u; let tid = l.y * 16u + l.x;")
    w("  var c0 = vec4<f32>(0.0); var c1 = vec4<f32>(0.0); var c2 = vec4<f32>(0.0); var c3 = vec4<f32>(0.0);")
    w("  for (var k0 = 0u; k0 < p.K; k0 += 16u) {")
    w("    for (var e = 0u; e < 4u; e++) {")
    w("      let idx = tid + e * 256u;")
    w("      { let r = idx / 16u; let kk = idx % 16u; let gm = row0 + r; let gk = k0 + kk; var v = 0.0;")
    w("        if (gm < p.M && gk < p.K) { v = A[p.aoff + gm * p.lda + gk]; }")
    w(f"        As[kk * 64u + r] = {ht}(v); }}")
    if bmode == "rows":
        w("      { let r = idx / 16u; let kk = idx % 16u;")
    else:
        w("      { let r = idx % 64u; let kk = idx / 64u;")
    w("        let gn = col0 + r; let gk = k0 + kk; var v = 0.0;")
    w("        if (gn < p.N && gk < p.K) { v = ldB(gn, gk); }")
    w(f"        Bs[kk * 64u + r] = {ht}(v); }}")
    w("    }")
    w("    workgroupBarrier();")
    w("    for (var kk = 0u; kk < 16u; kk++) {")
    w("      let ab = kk * 64u + l.y * 4u; let bb = kk * 64u + l.x * 4u;")
    w("      let b = vec4<f32>(f32(Bs[bb]), f32(Bs[bb + 1u]), f32(Bs[bb + 2u]), f32(Bs[bb + 3u]));")
    w("      c0 += f32(As[ab]) * b; c1 += f32(As[ab + 1u]) * b; c2 += f32(As[ab + 2u]) * b; c3 += f32(As[ab + 3u]) * b;")
    w("    }")
    w("    workgroupBarrier();")
    w("  }")
    w("  let gn0 = col0 + l.x * 4u;")
    w("  for (var i = 0u; i < 4u; i++) {")
    w("    let gm = row0 + l.y * 4u + i;")
    w("    if (gm >= p.M) { continue; }")
    w("    var a = c0; if (i == 1u) { a = c1; } if (i == 2u) { a = c2; } if (i == 3u) { a = c3; }")
    w("    for (var j = 0u; j < 4u; j++) {")
    w("      let gn = gn0 + j;")
    w("      if (gn >= p.N) { continue; }")
    w("      var r = a[j]; let q = ix(gm, gn);")
    w("      if ((p.fl & 1u) != 0u) { r += C[q]; }")
    w("      if ((p.fl & 2u) != 0u) { r = 0.5 * r * (1.0 + erf_(r * 0.70710678)); }")
    w("      C[q] = r;")
    w("    }")
    w("  }")
    w("}")
    return "\n".join(L)


# InstanceNorm2d (affine, eps 1e-5, смещённая дисперсия) по каналу: среднее и 1/σ — одна группа на канал
WGSL_STAT = """
struct Q { P: u32, off: u32, _a: u32, _b: u32 }
@group(0) @binding(0) var<storage, read> X: array<f32>;
@group(0) @binding(1) var<storage, read_write> S: array<f32>;
@group(0) @binding(2) var<uniform> q: Q;
var<workgroup> red: array<f32, 256>;
@compute @workgroup_size(256, 1, 1)
fn main(@builtin(local_invocation_id) l: vec3<u32>, @builtin(workgroup_id) w: vec3<u32>) {
    let c = w.x;
    let b = q.off + c * q.P;
    var s = 0.0;
    for (var i = l.x; i < q.P; i += 256u) { s += X[b + i]; }
    red[l.x] = s;
    workgroupBarrier();
    for (var k = 128u; k > 0u; k >>= 1u) { if (l.x < k) { red[l.x] += red[l.x + k]; } workgroupBarrier(); }
    let mean = red[0] / f32(q.P);
    workgroupBarrier();
    var s2 = 0.0;
    for (var i = l.x; i < q.P; i += 256u) { let d = X[b + i] - mean; s2 += d * d; }
    red[l.x] = s2;
    workgroupBarrier();
    for (var k = 128u; k > 0u; k >>= 1u) { if (l.x < k) { red[l.x] += red[l.x + k]; } workgroupBarrier(); }
    if (l.x == 0u) { S[2u * c] = mean; S[2u * c + 1u] = inverseSqrt(red[0] / f32(q.P) + 1e-5); }
}
"""

# нормировка + GELU: Y = gelu((X − μ)·(1/σ)·γ + β), сетка (позиции/256, каналы)
WGSL_NORM = """
struct Q { P: u32, xoff: u32, yoff: u32, _b: u32 }
@group(0) @binding(0) var<storage, read> X: array<f32>;
@group(0) @binding(1) var<storage, read> S: array<f32>;
@group(0) @binding(2) var<storage, read> G: array<f32>;
@group(0) @binding(3) var<storage, read> Bb: array<f32>;
@group(0) @binding(4) var<storage, read_write> Y: array<f32>;
@group(0) @binding(5) var<uniform> q: Q;
fn erf_(x: f32) -> f32 {
  let t = 1.0 / (1.0 + 0.3275911 * abs(x));
  let y = 1.0 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * exp(-x * x);
  return select(-y, y, x >= 0.0);
}
@compute @workgroup_size(256, 1, 1)
fn main(@builtin(local_invocation_id) l: vec3<u32>, @builtin(workgroup_id) w: vec3<u32>) {
    let i = w.x * 256u + l.x;
    let c = w.y;
    if (i >= q.P) { return; }
    let v = (X[q.xoff + c * q.P + i] - S[2u * c]) * S[2u * c + 1u] * G[c] + Bb[c];
    Y[q.yoff + c * q.P + i] = 0.5 * v * (1.0 + erf_(v * 0.70710678));
}
"""

# поэлементное умножение Y *= X (n чисел), сетка 2D (по 1024 группы)
WGSL_MUL = """
struct Q { n: u32, _a: u32, _b: u32, _c: u32 }
@group(0) @binding(0) var<storage, read> X: array<f32>;
@group(0) @binding(1) var<storage, read_write> Y: array<f32>;
@group(0) @binding(2) var<uniform> q: Q;
@compute @workgroup_size(256, 1, 1)
fn main(@builtin(local_invocation_id) l: vec3<u32>, @builtin(workgroup_id) w: vec3<u32>) {
    let i = (w.y * 1024u + w.x) * 256u + l.x;
    if (i < q.n) { Y[i] = Y[i] * X[i]; }
}
"""

NCOL = 65535 * 64          # столбцов на одну «полосу» сетки (w.z): сетка по x не больше 65535 групп
ZSTEP = 4194240            # = 65535·64 (то же число — в шейдере)


class MDXGPU:
    """Сеть TFC_TDF_net (MSST mdx23c) на видеокарте для кусков с T кадрами. Вход — признаки после cac2cws в
    раскладке [канал][кадр][частота] (16 × T × 1024), выход — (2·16) × T × 1024, до cws2cac."""

    def __init__(self, g, model, T, say=print):
        import torch
        self.g, self.T, self.say = g, T, say
        m = model
        cfg = m.config
        self.k_sub = cfg.model.num_subbands
        self.dim_c = self.k_sub * cfg.audio.num_channels * 2
        self.F0 = cfg.audio.dim_f // self.k_sub
        self.n = cfg.model.num_scales
        self.c0 = cfg.model.num_channels
        self.gr = cfg.model.growth
        self.bn = cfg.model.bottleneck_factor
        self.n_out = m.num_target_instruments * self.dim_c
        assert tuple(cfg.model.scale) == (2, 2) and cfg.model.norm == "InstanceNorm" and cfg.model.act == "gelu"
        assert T % (2 ** self.n) == 0, f"кадров {T}: должно делиться на {2 ** self.n}"
        f32 = lambda t: g.buf(np.ascontiguousarray(t.detach().float().numpy().astype(np.float32)))
        self.f32 = f32

        def norm_(mod):
            assert isinstance(mod, torch.nn.InstanceNorm2d) and mod.affine
            return f32(mod.weight), f32(mod.bias), mod.weight.shape[0]

        def tt_(tt):
            bl = []
            for b in tt.blocks:
                c, ci = b.tfc1[2].weight.shape[:2]
                bl.append(dict(ci=ci, c=c,
                               n1=norm_(b.tfc1[0]), w1=f32(b.tfc1[2].weight.reshape(c, -1)),
                               n2=norm_(b.tdf[0]), l1=f32(b.tdf[2].weight), n3=norm_(b.tdf[3]), l2=f32(b.tdf[5].weight),
                               n4=norm_(b.tfc2[0]), w2=f32(b.tfc2[2].weight.reshape(c, -1)),
                               sc=f32(b.shortcut.weight.reshape(c, -1)),
                               fi=b.tdf[2].weight.shape[1], fo=b.tdf[2].weight.shape[0]))
            return bl
        self.first = f32(m.first_conv.weight.reshape(self.c0, -1))
        self.enc = []
        for blk in m.encoder_blocks:
            co, ci = blk.downscale.conv[2].weight.shape[:2]
            self.enc.append(dict(tt=tt_(blk.tfc_tdf), dn=norm_(blk.downscale.conv[0]),
                                 dw=f32(blk.downscale.conv[2].weight.reshape(co, -1)), co=co))
        self.mid = tt_(m.bottleneck_block)
        self.dec = []
        for blk in m.decoder_blocks:
            wt = blk.upscale.conv[2].weight.detach().float()       # (ci, co, 2, 2)
            ci, co = wt.shape[:2]
            ups = [g.buf(np.ascontiguousarray(wt[:, :, dt, df].T.numpy().astype(np.float32)))
                   for dt in range(2) for df in range(2)]
            self.dec.append(dict(tt=tt_(blk.tfc_tdf), un=norm_(blk.upscale.conv[0]), uw=ups, co=co, ci=ci))
        self.fc1 = f32(m.final_conv[0].weight.reshape(m.final_conv[0].weight.shape[0], -1))
        self.fc2 = f32(m.final_conv[2].weight.reshape(self.n_out, -1))
        assert m.final_conv[0].weight.shape[1] == self.c0 + self.dim_c
        # буферы (раскладка [канал][кадр][частота]); 2·128 каналов — только вход декодера ступени 0 и его нормировка
        P0 = T * self.F0
        fb = 4
        self.P0 = P0
        one, two = self.c0 * P0 * fb, 2 * self.c0 * P0 * fb
        self.MIX = g.buf(size=self.dim_c * P0 * fb)
        self.FCO = g.buf(size=one)                 # выход первой свёртки (для x·first_conv_out)
        self.B1, self.B4, self.B5 = g.buf(size=one), g.buf(size=one), g.buf(size=one)
        self.B2, self.B3 = g.buf(size=two), g.buf(size=two)
        self.V1, self.V2 = g.buf(size=one // self.bn), g.buf(size=one // self.bn)
        self.ST = g.buf(size=2 * 1024 * fb)
        self.ENC = []
        c, Tn, Fn = self.c0, T, self.F0
        for i in range(self.n):
            self.ENC.append(g.buf(size=c * Tn * Fn * fb))
            c += self.gr; Tn //= 2; Fn //= 2
        self.OUT = g.buf(size=self.n_out * P0 * fb)
        self.n_disp = 0

    # ── ядра ──
    def gemm(self, enc, A, B, C, M, N, K, bmode, smode="plain", aoff=0, lda=None, boff=0, ldb=0, coff=0, ldc=None,
             T=0, F=0, resid=False, gelu=False, dt=0, df=0):
        lda = K if lda is None else lda
        ldc = N if ldc is None else ldc
        fl = (1 if resid else 0) | (2 if gelu else 0)
        gx = (N + 63) // 64
        gz = 1
        if gx > 65535:
            gz = (N + NCOL - 1) // NCOL
            gx = 65535
        self.g.run(("mdxg", bmode, smode), wgsl_gemm(bmode, smode), [A, B, C, None],
                   [M, N, K, aoff, lda, boff, ldb, coff, ldc, T, F, fl, dt, df, 0, 0],
                   (gx, (M + 63) // 64, gz), enc)
        self.n_disp += 1

    def norm_gelu(self, enc, X, Y, C, P, nrm, xoff=0, yoff=0):
        G_, Bb, c_ = nrm
        assert c_ == C
        self.g.run(("mdx_stat",), WGSL_STAT, [X, self.ST, None], [P, xoff, 0, 0], (C, 1, 1), enc)
        self.g.run(("mdx_norm",), WGSL_NORM, [X, self.ST, G_, Bb, Y, None], [P, xoff, yoff, 0],
                   ((P + 255) // 256, C, 1), enc)
        self.n_disp += 2

    def mul(self, enc, X, Y, n):
        gr = (n + 255) // 256
        self.g.run(("mdx_mul",), WGSL_MUL, [X, Y, None], [n, 0, 0, 0], (min(gr, 1024), (gr + 1023) // 1024, 1), enc)

    def submit(self, enc):
        self.g.dev.queue.submit([enc.finish()])
        return self.g.dev.create_command_encoder()

    def tfc_tdf(self, enc, blocks, IN, OUT, Xb, Hb, Tb, Tn, Fn):
        """Блоки TFC_TDF: IN (ci × P) → OUT (c × P). Xb — промежуточный выход блока, Hb — нормировка, Tb — свёртка;
        все пять буферов разные."""
        assert len({id(v) for v in (IN, OUT, Xb, Hb, Tb)}) == 5
        P = Tn * Fn
        cur = IN
        nb = len(blocks)
        for j, b in enumerate(blocks):
            out = OUT if (nb - 1 - j) % 2 == 0 else Xb
            ci, c = b["ci"], b["c"]
            assert b["fi"] == Fn
            fo = b["fo"]
            self.gemm(enc, b["sc"], cur, out, c, P, ci, "cols", ldb=P)                  # shortcut 1×1
            self.norm_gelu(enc, cur, Hb, ci, P, b["n1"])                                # tfc1
            self.gemm(enc, b["w1"], Hb, Tb, c, P, ci * 9, "conv3", T=Tn, F=Fn)
            enc = self.submit(enc)
            self.norm_gelu(enc, Tb, Hb, c, P, b["n2"])                                  # tdf, + к Tb
            self.gemm(enc, Hb, b["l1"], self.V1, c * Tn, fo, Fn, "rows", ldb=Fn)
            self.norm_gelu(enc, self.V1, self.V2, c, Tn * fo, b["n3"])
            self.gemm(enc, self.V2, b["l2"], Tb, c * Tn, Fn, fo, "rows", ldb=fo, resid=True)
            self.norm_gelu(enc, Tb, Hb, c, P, b["n4"])                                  # tfc2, + shortcut
            self.gemm(enc, b["w2"], Hb, out, c, P, c * 9, "conv3", T=Tn, F=Fn, resid=True)
            enc = self.submit(enc)
            cur = out
        return enc

    def forward(self, mix):
        """mix: (dim_c, T, F0) float32 → (n_out, T, F0)."""
        g = self.g
        T, F0, P0 = self.T, self.F0, self.P0
        g.dev.queue.write_buffer(self.MIX, 0, np.ascontiguousarray(mix, np.float32).tobytes())
        enc = g.dev.create_command_encoder()
        self.gemm(enc, self.first, self.MIX, self.FCO, self.c0, P0, self.dim_c, "cols", ldb=P0)
        cur = self.FCO
        c, Tn, Fn = self.c0, T, F0
        for i, e in enumerate(self.enc):                                    # кодировщик
            enc = self.tfc_tdf(enc, e["tt"], cur, self.ENC[i], self.B1, self.B2, self.B3, Tn, Fn)
            self.norm_gelu(enc, self.ENC[i], self.B2, c, Tn * Fn, e["dn"])
            Tn2, Fn2 = Tn // 2, Fn // 2
            self.gemm(enc, e["dw"], self.B2, self.B4, e["co"], Tn2 * Fn2, c * 4, "down2", T=Tn, F=Fn)
            enc = self.submit(enc)
            cur = self.B4
            c, Tn, Fn = e["co"], Tn2, Fn2
        enc = self.tfc_tdf(enc, self.mid, self.B4, self.B1, self.B3, self.B2, self.B5, Tn, Fn)    # середина
        cur = self.B1
        for i, d in enumerate(self.dec):                                    # декодировщик
            s_ = self.n - 1 - i
            self.norm_gelu(enc, cur, self.B2, c, Tn * Fn, d["un"])
            co = d["co"]
            for q, (dt, df) in enumerate([(0, 0), (0, 1), (1, 0), (1, 1)]):
                self.gemm(enc, d["uw"][q], self.B2, self.B3, co, Tn * Fn, c, "cols", "up2", ldb=Tn * Fn,
                          T=Tn, F=Fn, dt=dt, df=df)
            Tn, Fn = Tn * 2, Fn * 2
            P = Tn * Fn
            enc.copy_buffer_to_buffer(self.ENC[s_], 0, self.B3, co * P * 4, co * P * 4)   # [x, вход ступени]
            enc = self.submit(enc)
            enc = self.tfc_tdf(enc, d["tt"], self.B3, self.B1, self.B4, self.B2, self.B5, Tn, Fn)
            cur = self.B1
            c = co
        self.mul(enc, self.FCO, cur, self.c0 * P0)                         # x · first_conv_out
        enc.copy_buffer_to_buffer(self.MIX, 0, self.B3, 0, self.dim_c * P0 * 4)          # [mix, x]
        enc.copy_buffer_to_buffer(cur, 0, self.B3, self.dim_c * P0 * 4, self.c0 * P0 * 4)
        self.gemm(enc, self.fc1, self.B3, self.B2, self.c0, P0, self.c0 + self.dim_c, "cols", ldb=P0, gelu=True)
        self.gemm(enc, self.fc2, self.B2, self.OUT, self.n_out, P0, self.c0, "cols", ldb=P0)
        g.dev.queue.submit([enc.finish()])
        return g.read(self.OUT, self.n_out * P0).reshape(self.n_out, T, F0)


def mdx_forward_gpu(mg, model, raw):
    """Замена TFC_TDF_net.forward(raw (b, 2, L)): STFT и полосы — процессор, сеть — видеокарта, ISTFT — процессор."""
    import torch
    with torch.inference_mode():
        x = model.stft(raw.float().cpu())
        mix = model.cac2cws(x)                                  # (b, 16, F0, T)
        outs = []
        for i in range(mix.shape[0]):
            y = mg.forward(mix[i].transpose(-1, -2).contiguous().numpy())     # (32, T, F0)
            outs.append(torch.from_numpy(np.ascontiguousarray(y.transpose(0, 2, 1)))[None])
        y = torch.cat(outs, 0)
        y = model.cws2cac(y)
        b, c, f, t = y.shape
        y = y.reshape(b, model.num_target_instruments, -1, f, t)
        return model.stft.inverse(y)


def load_mdx(B):
    import torch
    M = os.path.join(B, "msst", "Music-Source-Separation-Training-main")
    if M not in sys.path:
        sys.path.insert(0, M)
    cwd = os.getcwd()
    os.chdir(M)
    try:
        from utils.settings import get_model_from_config
        model, config = get_model_from_config("mdx23c", os.path.join(B, "models", "mdx", "config_vocals_mdx23c.yaml"))
    finally:
        os.chdir(cwd)
    sd = torch.load(os.path.join(B, "models", "mdx", "model_vocals_mdx23c_sdr_10.17.ckpt"), map_location="cpu",
                    weights_only=False)
    if isinstance(sd, dict) and "state_dict" in sd:
        sd = sd["state_dict"]
    model.load_state_dict(sd)
    model.eval()
    return model, config


def test(B, log_path, wav=None):
    import torch, subprocess
    sys.path.insert(0, B)
    import kim_vk
    out = open(log_path, "a", encoding="utf-8")

    def say(s):
        print(s, flush=True)
        out.write(s + "\n")
        out.flush()
    torch.set_num_threads(8)
    model, conf = load_mdx(B)
    L = int(conf.audio.chunk_size)
    if wav and os.path.isfile(wav):
        r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-ss", "20", "-t", str(L / 44100 + 0.1), "-i", wav,
                            "-ac", "2", "-ar", "44100", "-f", "f32le", "-"], capture_output=True)
        a = np.frombuffer(r.stdout, np.float32).reshape(-1, 2).T[:, :L]
        raw = torch.from_numpy(np.ascontiguousarray(a))[None]
        say(f"звук для проверки: {os.path.basename(wav)}, 20 с, {L / 44100:.1f} с")
    else:
        raw = torch.randn(1, 2, L) * 0.1 + 0.3 * torch.sin(torch.arange(L) * 2 * 3.14159 * 220 / 44100)
        say("звук для проверки: шум + тон 220 Гц")
    rel = lambda a, b: float(np.sqrt(((a - b) ** 2).mean() / ((b ** 2).mean() + 1e-20)) * 100)
    with torch.inference_mode():
        t = time.time()
        ref = model(raw).numpy()
        t_pt = time.time() - t
    say(f"PyTorch (процессор): {t_pt:.1f} с на кусок {L / 44100:.1f} с")
    g = kim_vk.GPU(say)
    T = L // int(conf.audio.hop_length) + 1
    t = time.time()
    mg = MDXGPU(g, model, T, say)
    say(f"подготовка видеокарты: {time.time() - t:.1f} с, кадров {T}")
    for rep in range(3):
        t = time.time()
        y = mdx_forward_gpu(mg, model, raw).numpy()
        dt_ = time.time() - t
        names = list(conf.training.instruments)
        er = ", ".join(f"{nm} {rel(y[0, i], ref[0, i]):.4f} %" for i, nm in enumerate(names))
        say(f"видеокарта, проход {rep + 1}: {dt_:.2f} с на кусок (в {t_pt / max(dt_, 1e-6):.1f} раза быстрее); "
            f"расхождение с PyTorch: {er}")
    say("ГОТОВО")


def check(B):
    """1.51.100 (17.12): первая проверка из программы на новой видеокарте (Windows): кусок шума с тоном — PyTorch на
    процессоре против видеокарты; допуск 0,01 % (на Steam Deck расхождение 0,0000 %) и видеокарта быстрее
    процессора. Итог — строкой «ATMOSDUB_VK_CHECK: ok|fail …» для программы."""
    import torch
    sys.path.insert(0, B)
    import kim_vk
    torch.manual_seed(0)
    model, conf = load_mdx(B)
    L = int(conf.audio.chunk_size)
    raw = torch.randn(1, 2, L) * 0.1 + 0.3 * torch.sin(torch.arange(L) * 2 * 3.14159 * 220 / 44100)
    rel = lambda a, b: float(np.sqrt(((a - b) ** 2).mean() / ((b ** 2).mean() + 1e-20)) * 100)
    with torch.inference_mode():
        t = time.time()
        ref = model(raw).numpy()
        t_pt = time.time() - t
    g = kim_vk.GPU(print)
    g.alive = lambda t_: print(f"  … проверка идёт: {t_}", flush=True)     # 1.51.100: см. kim_vk.GPU.ping
    mg = MDXGPU(g, model, L // int(conf.audio.hop_length) + 1)
    dts = []
    for _ in range(2):
        t = time.time()
        y = mdx_forward_gpu(mg, model, raw).numpy()
        dts.append(time.time() - t)
    e = max(rel(y[0, i], ref[0, i]) for i in range(ref.shape[1]))
    print(f"MDX23C: видеокарта {min(dts):.2f} с на кусок, процессор {t_pt:.1f} с; расхождение {e:.4f} %", flush=True)
    if not e <= 0.01:
        print(f"ATMOSDUB_VK_CHECK: fail расхождение с PyTorch {e:.4f} % (допуск 0,01 %)", flush=True)
    elif min(dts) >= t_pt:
        print(f"ATMOSDUB_VK_CHECK: fail видеокарта не быстрее процессора ({min(dts):.2f} с на кусок против "
              f"{t_pt:.1f} с)", flush=True)
    else:
        print(f"ATMOSDUB_VK_CHECK: ok f {min(dts):.2f} {t_pt:.1f} {e:.4f}", flush=True)


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "test":
        test(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else None)
    elif len(sys.argv) >= 3 and sys.argv[1] == "check":
        check(sys.argv[2])
'''

MDX_VK_INFER_SRC = r'''# -*- coding: utf-8 -*-
"""AtmosDub: MSST inference.py, но сеть MDX23C (TFC_TDF_net) считает видеокарта через Vulkan (mdx_vk.MDXGPU, свои
шейдеры); STFT и ISTFT — процессор. Куски, окна и сложение — как у MSST. Запуск — с теми же ключами, что
inference.py (и --force_cpu)."""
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
'''
