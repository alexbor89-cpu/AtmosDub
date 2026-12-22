# -*- coding: utf-8 -*-

KIM_VK_SRC = r'''# -*- coding: utf-8 -*-
"""AtmosDub: Kim (MelBand-Roformer, MSST) на видеокарте через Vulkan — свои шейдеры WGSL (wgpu).

На видеокарте: 12 трансформеров (6 слоёв × время/полосы) и оценка масок (60 MLP). На процессоре (PyTorch): STFT,
разбиение на полосы, наложение масок, ISTFT — и они идут параллельно с видеокартой (конвейер по кускам пачки).
Умножение матриц — несколько вариантов плиток; лучший для каждой формы подбирается замером один раз и
запоминается (kim_vk_tune.json рядом). Каждый трансформер — отдельной отправкой: одна длинная отправка на
Steam Deck кончалась «Parent device is lost» (драйвер сбрасывает видеокарту при долгом задании).

  python kim_vk.py test <папка bandit> <журнал>   — сверка с PyTorch и замер скорости"""
import os, sys, time, json
import numpy as np

TUNE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kim_vk_tune.json")
IS_WIN = os.name == "nt"
# 1.51.100 (17.12): адаптер для расчёта. Linux — как было (request_adapter_sync, «high-performance»). Windows: wgpu
# видит одну карту через несколько интерфейсов (Vulkan, D3D12, OpenGL) и ещё программный WARP (тип «CPU»). Берётся
# настоящая видеокарта (сначала отдельная, потом встроенная), из интерфейсов — сначала Vulkan: в D3D12 wgpu собирает
# шейдеры компилятором FXC (без dxcompiler.dll) — float16 в шейдерах там нет; потом D3D12. Заданы переменные wgpu
# (WGPU_BACKEND_TYPE, WGPUPY_WGPU_ADAPTER_NAME) — выбирает сама wgpu, как ей сказали.
ADAPTER_TYPES = ("DiscreteGPU", "IntegratedGPU")
ADAPTER_BACKENDS = ("Vulkan", "D3D12")


def pick_adapter(wgpu):
    hp = lambda: wgpu.gpu.request_adapter_sync(power_preference="high-performance")
    if not IS_WIN or os.environ.get("WGPU_BACKEND_TYPE") or os.environ.get("WGPUPY_WGPU_ADAPTER_NAME") or \
            not hasattr(wgpu.gpu, "enumerate_adapters_sync"):
        return hp()
    best = None
    for a in wgpu.gpu.enumerate_adapters_sync():
        inf = dict(a.info)
        t_, b_ = inf.get("adapter_type", ""), inf.get("backend_type", "")
        if t_ not in ADAPTER_TYPES or b_ not in ADAPTER_BACKENDS:
            continue
        r_ = (ADAPTER_TYPES.index(t_), ADAPTER_BACKENDS.index(b_))
        if best is None or r_ < best[0]:
            best = (r_, a)
    return best[1] if best else hp()


def adapter_id(info):
    """Имя видеокарты и интерфейс: по нему подбор (kim_vk_tune.json) и проверка в программе — для этой карты."""
    return f"{info.get('device', '') or '?'} ({info.get('backend_type', '') or '?'})"


# ─────────────── умножение матриц: C[z] = A[z]·B[z]ᵀ (+ смещение, GELU/tanh, + C) ───────────────
# A: строки по lda (в vec4), B: строки подряд (N×K, как веса nn.Linear), C: строки по ldc.
# Плитка BM×BN, шаг по K — TK, 16×16 потоков, на поток TM=BM/16 строк × TN=BN/16 столбцов.
# Точность (prec): "f" — всё во float32; "s" — плитки в общей памяти во float16 (как у Kim на ПК: use_amp,
# входы умножений во float16), умножение и сумма — float32; "h" — и умножение во float16 (у видеокарты AMD вдвое
# быстрее: две операции float16 за одну float32), но сумма каждой плитки TK переносится во float32 — ошибка
# не копится по всей длине K. ht — тип половинной точности ("f16"; "f32" — проверка той же логики без f16).
def wgsl_mm(BM, BN, TK, prec="f", ht="f16"):
    TM, TN = BM // 16, BN // 16
    TMv, TNv, TKv = TM // 4, TN // 4, TK // 4
    nA, nB = BM * TKv // 256, BN * TKv // 256          # загрузок vec4 на поток
    st = "f32" if prec == "f" else ht                   # тип плиток в общей памяти
    L = []
    w = L.append
    if st == "f16":
        w("enable f16;")
    w("struct P { M: u32, N: u32, K: u32, sa: u32, sb: u32, sc: u32, oa: u32, ob: u32,"
      " oc: u32, fl: u32, lda: u32, ldc: u32, boff: u32, _a: u32, _b: u32, _c: u32 }")
    w("@group(0) @binding(0) var<storage, read> A: array<vec4<f32>>;")
    w("@group(0) @binding(1) var<storage, read> B: array<vec4<f32>>;")
    w("@group(0) @binding(2) var<storage, read_write> C: array<f32>;")
    w("@group(0) @binding(3) var<uniform> p: P;")
    w("@group(0) @binding(4) var<storage, read> bias: array<f32>;")
    w(f"var<workgroup> As: array<vec4<{st}>, {BM * TK // 4}>;")
    w(f"var<workgroup> Bs: array<vec4<{st}>, {BN * TK // 4}>;")
    w("fn erf_(x: f32) -> f32 {")
    w("  let t = 1.0 / (1.0 + 0.3275911 * abs(x));")
    w("  let y = 1.0 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t"
      " + 0.254829592) * t * exp(-x * x);")
    w("  return select(-y, y, x >= 0.0);")
    w("}")
    w("@compute @workgroup_size(16, 16, 1)")
    w("fn main(@builtin(local_invocation_id) l: vec3<u32>, @builtin(workgroup_id) w: vec3<u32>) {")
    w(f"  let row0 = w.y * {BM}u;")
    w(f"  let col0 = w.x * {BN}u;")
    w("  let K4 = p.K / 4u;")
    w("  let a0 = (p.oa + w.z * p.sa) / 4u;")
    w("  let b0 = (p.ob + w.z * p.sb) / 4u;")
    w("  let c0 = p.oc + w.z * p.sc;")
    w("  let tid = l.y * 16u + l.x;")
    for i in range(TM):
        for j in range(TNv):
            w(f"  var acc{i}_{j} = vec4<f32>(0.0);")
    w(f"  for (var k0 = 0u; k0 < K4; k0 += {TKv}u) {{")
    cv = (lambda x: x) if st == "f32" else (lambda x: f"{st}({x})")
    for e in range(nA):
        w(f"    {{ let idx = tid + {e * 256}u; let r = idx / {TKv}u; let kv = idx % {TKv}u;")
        w("      var v = vec4<f32>(0.0); let gr = row0 + r;")
        w("      if (gr < p.M && k0 + kv < K4) { v = A[a0 + gr * p.lda + k0 + kv]; }")
        w(f"      let kb = kv * 4u * {BM // 4}u + r / 4u; let rc = r % 4u;")
        w(f"      As[kb][rc] = {cv('v.x')}; As[kb + {BM // 4}u][rc] = {cv('v.y')};"
          f" As[kb + {2 * BM // 4}u][rc] = {cv('v.z')}; As[kb + {3 * BM // 4}u][rc] = {cv('v.w')}; }}")
    for e in range(nB):
        w(f"    {{ let idx = tid + {e * 256}u; let r = idx / {TKv}u; let kv = idx % {TKv}u;")
        w("      var v = vec4<f32>(0.0); let gn = col0 + r;")
        w("      if (gn < p.N && k0 + kv < K4) { v = B[b0 + gn * K4 + k0 + kv]; }")
        w(f"      let kb = kv * 4u * {BN // 4}u + r / 4u; let rc = r % 4u;")
        w(f"      Bs[kb][rc] = {cv('v.x')}; Bs[kb + {BN // 4}u][rc] = {cv('v.y')};"
          f" Bs[kb + {2 * BN // 4}u][rc] = {cv('v.z')}; Bs[kb + {3 * BN // 4}u][rc] = {cv('v.w')}; }}")
    w("    workgroupBarrier();")
    if prec == "h":
        for i in range(TM):
            for j in range(TNv):
                w(f"    var hc{i}_{j} = vec4<{st}>(0.0);")
    w(f"    for (var kk = 0u; kk < {TK}u; kk++) {{")
    ld = (lambda x: x) if prec != "s" or st == "f32" else (lambda x: f"vec4<f32>({x})")
    for i in range(TMv):
        w(f"      let av{i} = {ld(f'As[kk * {BM // 4}u + l.y * {TMv}u + {i}u]')};")
    for j in range(TNv):
        w(f"      let bv{j} = {ld(f'Bs[kk * {BN // 4}u + l.x * {TNv}u + {j}u]')};")
    comp = "xyzw"
    ac = "hc" if prec == "h" else "acc"
    for i in range(TM):
        for j in range(TNv):
            w(f"      {ac}{i}_{j} += av{i // 4}.{comp[i % 4]} * bv{j};")
    w("    }")
    if prec == "h":
        for i in range(TM):
            for j in range(TNv):
                w(f"    acc{i}_{j} += vec4<f32>(hc{i}_{j});")
    w("    workgroupBarrier();")
    w("  }")
    w("  let bz = select(0u, w.z * p.N, (p.fl & 16u) != 0u);")
    for i in range(TM):
        w(f"  {{ let gr = row0 + l.y * {TM}u + {i}u;")
        w("    if (gr < p.M) {")
        for j in range(TNv):
            for c in range(4):
                w(f"      {{ let gc = col0 + l.x * {TN}u + {j * 4 + c}u;")
                w(f"        if (gc < p.N) {{ var r = acc{i}_{j}.{comp[c]}; let ix = c0 + gr * p.ldc + gc;")
                w("          if ((p.fl & 1u) != 0u) { r += bias[p.boff + bz + gc]; }")
                w("          if ((p.fl & 2u) != 0u) { r = 0.5 * r * (1.0 + erf_(r * 0.70710678)); }")
                w("          if ((p.fl & 8u) != 0u) { r = tanh(r); }")
                w("          if ((p.fl & 4u) != 0u) { r += C[ix]; }")
                w("          C[ix] = r; } }")
        w("    }")
        w("  }")
    w("}")
    return "\n".join(L)


MM_VARIANTS = [(128, 128, 16), (128, 128, 32), (128, 64, 16), (128, 64, 32), (64, 64, 16), (64, 64, 32)]
# float16 в общей памяти — вдвое меньше места: можно длиннее шаг по K; у "h" шаг не длиннее 32 (точность суммы)
MM_VARIANTS_H = {"s": MM_VARIANTS + [(128, 128, 64), (128, 64, 64)], "h": MM_VARIANTS}

WGSL_RMS = """
struct P { rows: u32, D: u32, _a: u32, _b: u32 }
@group(0) @binding(0) var<storage, read> X: array<f32>;
@group(0) @binding(1) var<storage, read_write> Y: array<f32>;
@group(0) @binding(2) var<storage, read> G: array<f32>;
@group(0) @binding(3) var<uniform> p: P;
var<workgroup> red: array<f32, 64>;
@compute @workgroup_size(64, 1, 1)
fn main(@builtin(local_invocation_id) l: vec3<u32>, @builtin(workgroup_id) w: vec3<u32>) {
    let row = w.x + w.y * 1024u;
    if (row >= p.rows) { return; }
    let b = row * p.D;
    var s = 0.0;
    for (var i = l.x; i < p.D; i += 64u) { let v = X[b + i]; s += v * v; }
    red[l.x] = s;
    workgroupBarrier();
    for (var k = 32u; k > 0u; k >>= 1u) {
        if (l.x < k) { red[l.x] += red[l.x + k]; }
        workgroupBarrier();
    }
    let inv = 1.0 / max(sqrt(red[0]), 1e-12);
    for (var i = l.x; i < p.D; i += 64u) { Y[b + i] = X[b + i] * inv * G[i]; }
}
"""

# QKVG (строка = токен: [q (×1/8) 512 | k 512 | v 512 | ворота 8]) → Qr (z,N,64), Kr (z,Np,64), Vt (z,64,Np);
# rotary: x·cos + rotate_half(x)·sin, rotate_half: [2i] = −x[2i+1], [2i+1] = x[2i] — прямо здесь, без умножения.
# z = b·H + h; токен (b, n) — строка b·sb + n·sn (время: b = полоса; полосы: b = кадр).
WGSL_QKV = """
struct P { N: u32, Np: u32, H: u32, sb: u32, sn: u32, W: u32, vrow: u32, _b: u32 }
@group(0) @binding(0) var<storage, read> Q: array<f32>;
@group(0) @binding(1) var<storage, read> CO: array<f32>;
@group(0) @binding(2) var<storage, read> SI: array<f32>;
@group(0) @binding(3) var<storage, read_write> Qr: array<f32>;
@group(0) @binding(4) var<storage, read_write> Kr: array<f32>;
@group(0) @binding(5) var<storage, read_write> Vt: array<f32>;
@group(0) @binding(6) var<uniform> p: P;
@compute @workgroup_size(64, 1, 1)
fn main(@builtin(local_invocation_id) l: vec3<u32>, @builtin(workgroup_id) w: vec3<u32>) {
    let n = w.x;
    let z = w.y;
    let d = l.x;
    let b = z / p.H;
    let h = z % p.H;
    let row = b * p.sb + n * p.sn;
    let base = row * p.W + h * 64u;
    let odd = (d & 1u) == 1u;
    let dp = select(d + 1u, d - 1u, odd);
    let sg = select(-1.0, 1.0, odd);
    let c = CO[n * 64u + d];
    let s = SI[n * 64u + d];
    Qr[(z * p.N + n) * 64u + d] = Q[base + d] * c + sg * Q[base + dp] * s;
    Kr[(z * p.Np + n) * 64u + d] = Q[base + 512u + d] * c + sg * Q[base + 512u + dp] * s;
    if (p.vrow != 0u) { Vt[(z * p.Np + n) * 64u + d] = Q[base + 1024u + d]; }
    else { Vt[(z * 64u + d) * p.Np + n] = Q[base + 1024u + d]; }
}
"""


# Внимание целиком в одном ядре (как flash attention): S = Q·Kᵀ, softmax и P·V — по блокам ключей в общей памяти,
# с «бегущим» максимумом и суммой; матрица S (у трансформера по времени — 480×801×804, 1,2 ГБ) в память не пишется
# (было ~50 ГБ обмена с памятью на кусок 8 с). Сразу и ворота голов (sigmoid) — запись в OC, как WGSL_MERGE.
# Группа 16×16 потоков: BQ запросов (RQ = BQ/16 на поток), блок ключей BK (CK = BK/16 на поток), на поток 4 из 64
# измерений выхода. Общая память: Qs [d][r], Ks [d][c] (потом P [c][r]), Vs [c][d] (сначала — для максимумов).
def wgsl_flash(BQ, BK):
    RQ, CK = BQ // 16, BK // 16
    KP = max(64 * BK, BK * BQ)
    L = []
    w = L.append
    w("struct P { N: u32, Np: u32, H: u32, sb: u32, sn: u32, W: u32, _a: u32, _b: u32 }")
    w("@group(0) @binding(0) var<storage, read> Q: array<vec4<f32>>;")
    w("@group(0) @binding(1) var<storage, read> K: array<vec4<f32>>;")
    w("@group(0) @binding(2) var<storage, read> V: array<vec4<f32>>;")
    w("@group(0) @binding(3) var<storage, read> G: array<f32>;")
    w("@group(0) @binding(4) var<storage, read_write> OC: array<f32>;")
    w("@group(0) @binding(5) var<uniform> p: P;")
    w(f"var<workgroup> Qs: array<f32, {64 * BQ}>;")
    w(f"var<workgroup> Ks: array<f32, {KP}>;")
    w(f"var<workgroup> Vs: array<f32, {max(BK * 64, BQ * 16)}>;")
    w("@compute @workgroup_size(16, 16, 1)")
    w("fn main(@builtin(local_invocation_id) l: vec3<u32>, @builtin(workgroup_id) wg: vec3<u32>) {")
    w(f"  let q0 = wg.x * {BQ}u;")
    w("  let z = wg.y;")
    w("  let tid = l.y * 16u + l.x;")
    w("  let tx = l.x;")
    w("  let ty = l.y;")
    # Q блока → Qs[d][r]
    w(f"  for (var e = tid; e < {BQ * 16}u; e += 256u) {{")
    w("    let r = e / 16u; let d4 = e % 16u;")
    w("    var v = vec4<f32>(0.0);")
    w("    if (q0 + r < p.N) { v = Q[(z * p.N + q0 + r) * 16u + d4]; }")
    w(f"    Qs[(d4 * 4u) * {BQ}u + r] = v.x; Qs[(d4 * 4u + 1u) * {BQ}u + r] = v.y;")
    w(f"    Qs[(d4 * 4u + 2u) * {BQ}u + r] = v.z; Qs[(d4 * 4u + 3u) * {BQ}u + r] = v.w;")
    w("  }")
    for i in range(RQ):
        w(f"  var m{i} = -1.0e30; var ls{i} = 0.0; var o{i} = vec4<f32>(0.0);")
    w(f"  for (var k0 = 0u; k0 < p.N; k0 += {BK}u) {{")
    w(f"    for (var e = tid; e < {BK * 16}u; e += 256u) {{")
    w("      let c = e / 16u; let d4 = e % 16u;")
    w("      var v = vec4<f32>(0.0);")
    w("      if (k0 + c < p.N) { v = K[(z * p.Np + k0 + c) * 16u + d4]; }")
    w(f"      Ks[(d4 * 4u) * {BK}u + c] = v.x; Ks[(d4 * 4u + 1u) * {BK}u + c] = v.y;")
    w(f"      Ks[(d4 * 4u + 2u) * {BK}u + c] = v.z; Ks[(d4 * 4u + 3u) * {BK}u + c] = v.w;")
    w("    }")
    w("    workgroupBarrier();")
    for i in range(RQ):
        for j in range(CK):
            w(f"    var s{i}_{j} = 0.0;")
    w("    for (var d = 0u; d < 64u; d++) {")
    for i in range(RQ):
        w(f"      let qa{i} = Qs[d * {BQ}u + ty * {RQ}u + {i}u];")
    for j in range(CK):
        w(f"      let kb{j} = Ks[d * {BK}u + tx * {CK}u + {j}u];")
    for i in range(RQ):
        for j in range(CK):
            w(f"      s{i}_{j} += qa{i} * kb{j};")
    w("    }")
    for j in range(CK):
        w(f"    let ok{j} = k0 + tx * {CK}u + {j}u < p.N;")
    for i in range(RQ):
        for j in range(CK):
            w(f"    s{i}_{j} = select(-1.0e30, s{i}_{j}, ok{j});")
        mx = f"s{i}_0"
        for j in range(1, CK):
            mx = f"max({mx}, s{i}_{j})"
        w(f"    Vs[(ty * {RQ}u + {i}u) * 16u + tx] = {mx};")
    w("    workgroupBarrier();")
    for i in range(RQ):
        w(f"    {{ var mr = m{i};")
        w(f"      for (var t = 0u; t < 16u; t++) {{ mr = max(mr, Vs[(ty * {RQ}u + {i}u) * 16u + t]); }}")
        w(f"      let sc = exp(m{i} - mr); m{i} = mr; o{i} = o{i} * sc; ls{i} = ls{i} * sc;")
        for j in range(CK):
            w(f"      s{i}_{j} = select(0.0, exp(s{i}_{j} - mr), ok{j}); ls{i} += s{i}_{j};")
        w("    }")
    w("    workgroupBarrier();")
    for i in range(RQ):
        for j in range(CK):
            w(f"    Ks[(tx * {CK}u + {j}u) * {BQ}u + ty * {RQ}u + {i}u] = s{i}_{j};")
    w(f"    for (var e = tid; e < {BK * 16}u; e += 256u) {{")
    w("      let c = e / 16u; let d4 = e % 16u;")
    w("      var v = vec4<f32>(0.0);")
    w("      if (k0 + c < p.N) { v = V[(z * p.Np + k0 + c) * 16u + d4]; }")
    w("      Vs[c * 64u + d4 * 4u] = v.x; Vs[c * 64u + d4 * 4u + 1u] = v.y;")
    w("      Vs[c * 64u + d4 * 4u + 2u] = v.z; Vs[c * 64u + d4 * 4u + 3u] = v.w;")
    w("    }")
    w("    workgroupBarrier();")
    w(f"    for (var c = 0u; c < {BK}u; c++) {{")
    w("      let vv = vec4<f32>(Vs[c * 64u + tx * 4u], Vs[c * 64u + tx * 4u + 1u], Vs[c * 64u + tx * 4u + 2u],"
      " Vs[c * 64u + tx * 4u + 3u]);")
    for i in range(RQ):
        w(f"      o{i} += Ks[c * {BQ}u + ty * {RQ}u + {i}u] * vv;")
    w("    }")
    w("    workgroupBarrier();")
    w("  }")
    for i in range(RQ):
        w(f"  Vs[(ty * {RQ}u + {i}u) * 16u + tx] = ls{i};")
    w("  workgroupBarrier();")
    w("  let b = z / p.H;")
    w("  let h = z % p.H;")
    for i in range(RQ):
        w(f"  {{ let r = q0 + ty * {RQ}u + {i}u;")
        w("    if (r < p.N) {")
        w("      var sm = 0.0;")
        w(f"      for (var t = 0u; t < 16u; t++) {{ sm += Vs[(ty * {RQ}u + {i}u) * 16u + t]; }}")
        w("      let row = b * p.sb + r * p.sn;")
        w("      let g = 1.0 / (1.0 + exp(-G[row * p.W + 1536u + h]));")
        w(f"      let o = o{i} * (g / sm);")
        w("      let ix = row * 512u + h * 64u + tx * 4u;")
        w("      OC[ix] = o.x; OC[ix + 1u] = o.y; OC[ix + 2u] = o.z; OC[ix + 3u] = o.w;")
        w("    }")
        w("  }")
    w("}")
    return "\n".join(L)


FLASH_VARIANTS = [(64, 64), (64, 32), (128, 32)]


def flash_smem(BQ, BK):
    return (64 * BQ + max(64 * BK, BK * BQ) + max(BK * 64, BQ * 16)) * 4

WGSL_SOFTMAX = """
struct P { rows: u32, Np: u32, Nv: u32, _a: u32 }
@group(0) @binding(0) var<storage, read_write> S: array<f32>;
@group(0) @binding(1) var<uniform> p: P;
var<workgroup> red: array<f32, 256>;
@compute @workgroup_size(256, 1, 1)
fn main(@builtin(local_invocation_id) l: vec3<u32>, @builtin(workgroup_id) w: vec3<u32>) {
    let row = w.x + w.y * 1024u;
    if (row >= p.rows) { return; }
    let b = row * p.Np;
    var m = -3.0e38;
    for (var i = l.x; i < p.Nv; i += 256u) { m = max(m, S[b + i]); }
    red[l.x] = m;
    workgroupBarrier();
    for (var k = 128u; k > 0u; k >>= 1u) {
        if (l.x < k) { red[l.x] = max(red[l.x], red[l.x + k]); }
        workgroupBarrier();
    }
    let mx = red[0];
    workgroupBarrier();
    var s = 0.0;
    for (var i = l.x; i < p.Nv; i += 256u) { let e = exp(S[b + i] - mx); S[b + i] = e; s += e; }
    red[l.x] = s;
    workgroupBarrier();
    for (var k = 128u; k > 0u; k >>= 1u) {
        if (l.x < k) { red[l.x] += red[l.x + k]; }
        workgroupBarrier();
    }
    let inv = 1.0 / red[0];
    for (var i = l.x; i < p.Np; i += 256u) {
        if (i < p.Nv) { S[b + i] = S[b + i] * inv; } else { S[b + i] = 0.0; }
    }
}
"""

WGSL_MERGE = """
struct P { N: u32, H: u32, sb: u32, sn: u32, W: u32, z0: u32, _a: u32, _b: u32 }
@group(0) @binding(0) var<storage, read> O: array<f32>;
@group(0) @binding(1) var<storage, read> Q: array<f32>;
@group(0) @binding(2) var<storage, read_write> OC: array<f32>;
@group(0) @binding(3) var<uniform> p: P;
@compute @workgroup_size(64, 1, 1)
fn main(@builtin(local_invocation_id) l: vec3<u32>, @builtin(workgroup_id) w: vec3<u32>) {
    let n = w.x;
    let zl = w.y;
    let z = zl + p.z0;
    let d = l.x;
    let b = z / p.H;
    let h = z % p.H;
    let row = b * p.sb + n * p.sn;
    let g = 1.0 / (1.0 + exp(-Q[row * p.W + 1536u + h]));
    OC[row * 512u + h * 64u + d] = O[(zl * p.N + n) * 64u + d] * g;
}
"""

# маски: Y (T, ΣY) — выходы последних Linear всех полос подряд; mask[t, j] = Y[t, ia[j]]·sigmoid(Y[t, ig[j]]) (GLU)
WGSL_GLU = """
struct P { T: u32, NM: u32, NY: u32, _a: u32 }
@group(0) @binding(0) var<storage, read> Y: array<f32>;
@group(0) @binding(1) var<storage, read> IA: array<u32>;
@group(0) @binding(2) var<storage, read> IG: array<u32>;
@group(0) @binding(3) var<storage, read_write> M: array<f32>;
@group(0) @binding(4) var<uniform> p: P;
@compute @workgroup_size(256, 1, 1)
fn main(@builtin(global_invocation_id) gid: vec3<u32>, @builtin(workgroup_id) w: vec3<u32>) {
    let j = gid.x;
    let t = w.y;
    if (j >= p.NM) { return; }
    let a = Y[t * p.NY + IA[j]];
    let g = Y[t * p.NY + IG[j]];
    M[t * p.NM + j] = a / (1.0 + exp(-g));
}
"""


MASK_ZG = 15             # 1.51.100 (17.12): полос масок за одно ядро в Windows (см. GPU.split)


class GPU:
    def __init__(self, say=print):
        import wgpu
        self.wgpu = wgpu
        self.say = say
        ad = pick_adapter(wgpu)
        info = dict(ad.info)
        self.name = f"{info.get('device', '')} {info.get('driver', '')}".strip()
        self.id, self.kind = adapter_id(info), info.get("adapter_type", "")
        # 1.51.100 (17.12): Windows сбрасывает видеокарту, если задание идёт дольше ~2 с (TDR; карта рисует и экран) —
        # отправки мельче: трансформер — двумя (внимание, затем слои), маски — по 15 полос за раз. Linux — как было
        self.split = IS_WIN
        lim = ad.limits
        need = {k: lim[k] for k in ("max-storage-buffer-binding-size", "max-buffer-size",
                                     "max-compute-workgroups-per-dimension", "max-compute-workgroup-storage-size")
                if k in lim}
        self.smem = int(lim.get("max-compute-workgroup-storage-size", 16384))
        self.f16 = "shader-f16" in set(ad.features)
        self.dev = ad.request_device_sync(required_limits=need, required_features=["shader-f16"] if self.f16 else [])
        # ht: тип «половинной» точности в шейдерах; без f16 (проверка в OpenGL) — та же логика во float32
        self.ht = "f16" if self.f16 else "f32"
        say(f"видеокарта: {info.get('device', '?')} ({info.get('backend_type', '')}); общая память группы "
            f"{self.smem // 1024} КБ, буфер до {lim.get('max-buffer-size', 0) // 2 ** 20} МБ; float16: "
            f"{'есть' if self.f16 else 'нет'}")
        self.pipes = {}
        U = wgpu.BufferUsage
        self.dummy = self.dev.create_buffer_with_data(data=np.zeros(4, np.float32), usage=U.STORAGE)
        self.tiny = self.dev.create_buffer(size=16, usage=U.STORAGE | U.COPY_SRC)
        hb = 2 if self.f16 else 4
        self.variants = [v for v in MM_VARIANTS if (v[0] + v[1]) * v[2] * 4 <= self.smem]
        self.pvariants = {"f": self.variants}
        for pr, vs in MM_VARIANTS_H.items():
            self.pvariants[pr] = [v for v in vs if (v[0] + v[1]) * v[2] * hb <= self.smem]
        self.fvariants = [v for v in FLASH_VARIANTS if flash_smem(*v) <= self.smem]
        try:
            self.tune = json.load(open(TUNE_PATH))
        except Exception:
            self.tune = {}
        # 1.51.100 (17.12): подбор — для своей видеокарты; записан для другой (сменили карту, папку перенесли на
        # другой ПК) — подбирается заново. Файл без «gpu» (до 1.51.100, Steam Deck) остаётся как есть
        if self.tune.get("gpu") not in (None, self.id):
            self.tune = {}
        self.tune_changed = False
        # 1.51.100 (17.12): первая проверка из программы (test … auto, mdx_vk check) ждёт вывода не дольше 10 мин —
        # alive(текст) печатает «жив» не чаще раза в 30 с (подбор на слабой карте долгий и молчит); в работе — None
        self.alive, self._alive_t = None, time.time()

    def ping(self, what):
        if self.alive and time.time() - self._alive_t >= 30:
            self._alive_t = time.time()
            self.alive(what)

    def buf(self, arr=None, size=None):
        U = self.wgpu.BufferUsage
        if arr is not None:
            return self.dev.create_buffer_with_data(data=np.ascontiguousarray(arr),
                                                    usage=U.STORAGE | U.COPY_SRC | U.COPY_DST)
        return self.dev.create_buffer(size=max(16, int(size)), usage=U.STORAGE | U.COPY_SRC | U.COPY_DST)

    def pipe(self, key, code):
        if key not in self.pipes:
            sm = self.dev.create_shader_module(code=code)
            self.pipes[key] = self.dev.create_compute_pipeline(layout="auto",
                                                               compute={"module": sm, "entry_point": "main"})
        return self.pipes[key]

    def run(self, key, code, bufs, par, groups, enc):
        """Ядро: буферы по порядку привязок, None — место для параметров (uniform)."""
        U = self.wgpu.BufferUsage
        pl = self.pipe(key, code)
        pb = self.dev.create_buffer_with_data(data=np.asarray(par, np.uint32), usage=U.UNIFORM)
        ent = []
        for i, b_ in enumerate(bufs):
            b_ = pb if b_ is None else b_
            ent.append({"binding": i, "resource": {"buffer": b_, "offset": 0, "size": b_.size}})
        bg = self.dev.create_bind_group(layout=pl.get_bind_group_layout(0), entries=ent)
        cp = enc.begin_compute_pass()
        cp.set_pipeline(pl)
        cp.set_bind_group(0, bg)
        cp.dispatch_workgroups(*groups)
        cp.end()

    def mm(self, enc, A, B, C, M, N, K, batch=1, sa=0, sb=0, sc=0, oa=0, ob=0, oc=0, lda=None, ldc=None,
           bias=None, boff=0, bias_z=False, gelu=False, tanh_=False, resid=False, variant=None, key=None,
           prec="f"):
        assert K % 4 == 0 and oa % 4 == 0 and ob % 4 == 0 and sa % 4 == 0 and sb % 4 == 0
        lda = K // 4 if lda is None else lda
        ldc = N if ldc is None else ldc
        key = key or f"{M}x{N}x{K}x{batch}"
        v = variant or self.tune.get(key if prec == "f" else prec + ":" + key) or self.pvariants[prec][0]
        v = tuple(v)
        BM, BN, TK = v
        fl = (1 if bias is not None else 0) | (2 if gelu else 0) | (4 if resid else 0) | (8 if tanh_ else 0) | \
            (16 if bias_z else 0)
        self.run(("mm", prec) + v, wgsl_mm(*v, prec=prec, ht=self.ht),
                 [A, B, C, None, bias if bias is not None else self.dummy],
                 [M, N, K, sa, sb, sc, oa, ob, oc, fl, lda, ldc, boff, 0, 0, 0],
                 ((N + BN - 1) // BN, (M + BM - 1) // BM, batch), enc)

    def autotune(self, key, fn, variants=None):
        """fn(enc, variant) — записать умножение; лучший вариант по времени — в self.tune[key] (и в файл)."""
        if key in self.tune:
            return
        best = None
        for v in (variants or self.variants):
            self.ping(f"подбор {key}")
            try:
                for rep in range(2):
                    enc = self.dev.create_command_encoder()
                    fn(enc, v)
                    t = time.time()
                    self.dev.queue.submit([enc.finish()])
                    self.sync()
                    dt = time.time() - t
            except Exception as ex:
                self.say(f"  вариант {v}: {ex}")
                continue
            if best is None or dt < best[0]:
                best = (dt, v)
        if best:
            self.tune[key] = list(best[1])
            self.tune_changed = True

    def save_tune(self):
        if self.tune_changed:
            self.tune["gpu"] = self.id
            try:
                json.dump(self.tune, open(TUNE_PATH, "w"), indent=0)
            except Exception:
                pass
            self.tune_changed = False

    def read(self, b, n_floats=None):
        if n_floats is None:
            return np.frombuffer(self.dev.queue.read_buffer(b), np.float32).copy()
        return np.frombuffer(self.dev.queue.read_buffer(b, 0, n_floats * 4), np.float32).copy()

    def sync(self):
        self.dev.queue.read_buffer(self.tiny)

    def cut(self, enc):
        """1.51.100 (17.12): в Windows — отправить записанное и начать новую отправку (см. split); иначе — та же."""
        if not self.split:
            return enc
        self.dev.queue.submit([enc.finish()])
        return self.dev.create_command_encoder()
# ─────────────── модель Kim (MSST) на процессоре: загрузка, STFT, полосы, маски ───────────────
import torch
from torch import nn
import torch.nn.functional as F
from einops import rearrange, pack, unpack, repeat


class NTransformer(nn.Module):
    """Тот же Transformer MSST (depth 1, RMSNorm, внимание с rotary, ворота, FeedForward), но только из действий,
    которые pnnx переводит в ncnn: тензоры не больше 4D (у MSST — 5D), поворот rotary (пары соседних измерений)
    свёрнут в веса (q·P → отдельный Linear), масштаб 1/8 — в веса q, cos/sin — константы (1, 1, N, 64)."""

    def __init__(self, tr, N):
        super().__init__()
        assert len(tr.layers) == 1
        attn, ff = tr.layers[0]
        H, Dh = attn.heads, attn.to_qkv.weight.shape[0] // 3 // attn.heads
        D = attn.to_qkv.weight.shape[1]
        self.H, self.Dh, self.N = H, Dh, N
        W = attn.to_qkv.weight.detach()                         # (3·H·Dh, D), порядок (qkv h d)
        Wq, Wk, Wv = W[:H * Dh], W[H * Dh:2 * H * Dh], W[2 * H * Dh:]
        P = torch.zeros(Dh, Dh)                                 # rotate_half: out[2i]=−x[2i+1], out[2i+1]=x[2i]
        for i in range(Dh // 2):
            P[2 * i + 1, 2 * i] = -1.
            P[2 * i, 2 * i + 1] = 1.

        def rot_w(Wx):                                          # веса, дающие rotate_half(x·Wᵀ) для каждой головы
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
        # cos/sin rotary: из самого rotary_embed на трёх пробных входах (он линеен по входу)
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
        """x: (1, B, N, D). Пакет pnnx всегда считает первым измерением и для ncnn отбрасывает — поэтому он = 1,
        а головы с пакетом слиты в одно измерение (H·B): все тензоры не больше 4D, без пятимерных."""
        _, B, N, D = x.shape
        H, Dh = self.H, self.Dh
        h = self.rms(self.n1, x)

        def heads(t):                       # (1, B, N, H·Dh) → (1, H·B, N, Dh), индекс h·B + b
            return t.reshape(1, B * N, H, Dh).permute(0, 2, 1, 3).reshape(1, H * B, N, Dh)
        q = heads(self.q(h)) * self.cos + heads(self.q2(h)) * self.sin
        k = heads(self.k(h)) * self.cos + heads(self.k2(h)) * self.sin
        v = heads(self.v(h))
        a = torch.softmax(torch.matmul(q, k.transpose(-1, -2)), dim=-1)
        out = torch.matmul(a, v)                                        # (1, H·B, N, Dh)
        g = torch.sigmoid(self.g(h)).reshape(1, B * N, H).permute(0, 2, 1).reshape(1, H * B, N, 1)
        out = (out * g).reshape(1, H, B * N, Dh).permute(0, 2, 1, 3).reshape(1, B, N, H * Dh)
        x = self.o(out) + x
        x = self.f2(F.gelu(self.f1(self.rms(self.n2, x)))) + x
        return self.rms(self.n3, x)


class PartMask(nn.Module):
    def __init__(self, m):
        super().__init__()
        self.m = m

    def forward(self, x):
        return torch.stack([fn(x) for fn in self.m.mask_estimators], dim=1)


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
    try:
        os.remove(cfg2)                 # 1.51.100 (17.12): промежуточный файл — сразу прочь
    except OSError:
        pass
    sd = torch.load(os.path.join(B, "models", "kim", "MelBandRoformer.ckpt"), map_location="cpu", weights_only=False)
    if isinstance(sd, dict) and "state_dict" in sd:
        sd = sd["state_dict"]
    model.load_state_dict(sd)
    return model.eval(), conf





# ─────────────── Kim на видеокарте ───────────────

# Режим → точность (слои, внимание, маски): "hs" — слои во float16 целиком, внимание — float16 только в общей
# памяти (у "h" целиком на Steam Deck 1,06 % — не прошёл допуск), "hss" — и маски как внимание
MODE_ROLES = {"f": ("f", "f", "f"), "s": ("s", "s", "s"), "h": ("h", "h", "h"), "hs": ("h", "s", "h"),
              "hss": ("h", "s", "s")}


def _with_prec(g, prec, fn, e, v):
    """Запустить fn(e, v) — запись умножений для подбора — так, чтобы g.mm считал с точностью prec."""
    orig = g.mm
    g.mm = lambda *a, **k: orig(*a, **dict(k, prec=prec))
    try:
        fn(e, v)
    finally:
        del g.mm


class KimGPU:
    """Трансформеры и маски Kim на видеокарте. X — токены (кадр, полоса) по строкам: строка t·Fb + f."""
    H, D, W = 8, 384, 1544          # W: q 512 | k 512 | v 512 | ворота 8

    def __init__(self, g, m, T, Fb, Zs_t=160, prec=None, flash=None):
        self.g, self.T, self.Fb, self.R = g, T, Fb, T * Fb
        mode = g.tune.get("mode") or {}
        # точность умножений и внимание одним ядром — как выбрала проверка (kim_vk.py test), иначе float32
        mp = mode.get("prec", "f")
        if mp not in MODE_ROLES or (mp != "f" and not g.f16):
            mp = "f"
        self.prec = prec or mp
        self.flash = bool(mode.get("flash")) if flash is None else flash
        if self.flash and not g.fvariants:
            self.flash = False
        self.Np_t, self.Np_f = (T + 3) // 4 * 4, (Fb + 3) // 4 * 4
        self.Zs_t = Zs_t
        H, D, R, T_ = self.H, self.D, self.R, T
        self.layers = [(self._tr(blk[0], T), self._tr(blk[1], Fb)) for blk in m.layers]
        f4 = 4
        self.X, self.X2, self.Hn = (g.buf(size=R * D * f4) for _ in range(3))
        self.QKVG = g.buf(size=max(R * self.W, R * 1536) * f4)
        self.U = g.buf(size=R * 1536 * f4)
        self.OC = g.buf(size=R * 512 * f4)
        Zt, Zf = Fb * H, T * H
        self.Qr = g.buf(size=max(Zt * T, Zf * Fb) * 64 * f4)
        self.Kr_t, self.Vt_t = g.buf(size=Zt * self.Np_t * 64 * f4), g.buf(size=Zt * self.Np_t * 64 * f4)
        self.Kr_f, self.Vt_f = g.buf(size=Zf * self.Np_f * 64 * f4), g.buf(size=Zf * self.Np_f * 64 * f4)
        self._S = None                  # матрица внимания — только без внимания одним ядром (до 0,4 ГБ)
        self.O = g.buf(size=max(Zs_t * T, Zf * Fb) * 64 * f4)
        self._masks_init(m)
        self._tune()

    @property
    def S(self):
        if self._S is None:
            self._S = self.g.buf(size=max(self.Zs_t * self.T * self.Np_t, self.T * self.H * self.Fb * self.Np_f) * 4)
        return self._S

    def set_mode(self, prec, flash):
        self.prec, self.flash = prec, bool(flash) and bool(self.g.fvariants)

    @property
    def roles(self):
        return MODE_ROLES[self.prec]

    # веса трансформера
    def _tr(self, tr, N):
        nt = NTransformer(tr, N)
        g = self.g
        f = lambda t: g.buf(t.detach().float().contiguous().numpy())
        Wall = torch.cat([nt.q.weight, nt.k.weight, nt.v.weight, nt.g.weight], 0)
        assert Wall.shape == (self.W, self.D)
        bW = torch.cat([torch.zeros(self.W - nt.g.bias.shape[0]), nt.g.bias.detach()])
        gm = lambda n: n.gamma.detach() * n.scale
        return dict(W=f(Wall), bW=f(bW), Wo=f(nt.o.weight), W1=f(nt.f1.weight), b1=f(nt.f1.bias),
                    W2=f(nt.f2.weight), b2=f(nt.f2.bias), g1=f(gm(nt.n1)), g2=f(gm(nt.n2)), g3=f(gm(nt.n3)),
                    cos=f(nt.cos.reshape(-1)), sin=f(nt.sin.reshape(-1)), N=N)

    # веса масок: 60 MLP (Linear 384→1536, tanh, Linear 1536→1536, tanh, Linear 1536→2·d, GLU)
    def _masks_init(self, m):
        assert len(m.mask_estimators) == 1, "несколько стемов не поддержаны"
        est = m.mask_estimators[0]
        g = self.g
        L1, L2, L3 = [], [], []
        for seq in est.to_freqs:
            mlp = seq[0]
            lins = [x for x in mlp if isinstance(x, nn.Linear)]
            acts = [x for x in mlp if not isinstance(x, nn.Linear)]
            assert len(lins) == 3 and all(isinstance(a, nn.Tanh) for a in acts) and isinstance(seq[1], nn.GLU)
            L1.append(lins[0]); L2.append(lins[1]); L3.append(lins[2])
        dims = [int(d) for d in est.dim_inputs]
        assert self.Fb == len(dims)
        self.mdims = dims
        self.NM = sum(dims)
        self.NY = 2 * self.NM
        f = lambda t: g.buf(t.detach().float().contiguous().numpy())
        self.mW1 = f(torch.stack([l.weight for l in L1]))            # (Fb, 1536, 384)
        self.mb1 = f(torch.cat([l.bias for l in L1]))
        self.mW2 = f(torch.stack([l.weight for l in L2]))            # (Fb, 1536, 1536)
        self.mb2 = f(torch.cat([l.bias for l in L2]))
        self.mW3 = f(torch.cat([l.weight for l in L3], 0))           # (Σ2d, 1536)
        self.mb3 = f(torch.cat([l.bias for l in L3]))
        ia, ig, off = [], [], 0
        self.moff = []
        for d in dims:
            self.moff.append(off)
            ia += list(range(2 * off, 2 * off + d))
            ig += list(range(2 * off + d, 2 * off + 2 * d))
            off += d
        self.IA, self.IG = g.buf(np.array(ia, np.uint32)), g.buf(np.array(ig, np.uint32))
        self.Ybuf = g.buf(size=self.T * self.NY * 4)
        self.Mbuf = g.buf(size=self.T * self.NM * 4)
        self.H1, self.H2 = self.U, self.QKVG            # (Fb·T·1536) — тот же объём, что U; QKVG — не меньше

    # ── шаги ──
    def _rms(self, X, Y, G, enc):
        R = self.R
        self.g.run(("rms",), WGSL_RMS, [X, Y, G, None], [R, self.D, 0, 0], (1024, (R + 1023) // 1024, 1), enc)

    def _mm_list(self, P, time_):
        """Все умножения одного трансформера: (ключ, kwargs) — для настройки и для работы."""
        H, R, W, D = self.H, self.R, self.W, self.D
        if time_:
            B, N, Np, Kr, Vt, Zs = self.Fb, self.T, self.Np_t, self.Kr_t, self.Vt_t, self.Zs_t
        else:
            B, N, Np, Kr, Vt = self.T, self.Fb, self.Np_f, self.Kr_f, self.Vt_f
            Zs = B * H
        return B, N, Np, Kr, Vt, Zs

    def _one(self, P, time_, enc):
        g, H, R, W, D = self.g, self.H, self.R, self.W, self.D
        pr, pa, _ = self.roles
        B, N, Np, Kr, Vt, Zs = self._mm_list(P, time_)
        sb, sn = (1, self.Fb) if time_ else (self.Fb, 1)
        Z = B * H
        tg = "t" if time_ else "f"
        self._rms(self.X, self.Hn, P["g1"], enc)
        g.mm(enc, self.Hn, P["W"], self.QKVG, R, W, D, bias=P["bW"], key="qkv", prec=pr)
        g.run(("qkv",), WGSL_QKV, [self.QKVG, P["cos"], P["sin"], self.Qr, Kr, Vt, None],
              [N, Np, H, sb, sn, W, 1 if self.flash else 0, 0], (N, Z, 1), enc)
        if self.flash:
            fv = tuple(g.tune.get("fl_" + tg) or g.fvariants[0])
            g.run(("flash",) + fv, wgsl_flash(*fv), [self.Qr, Kr, Vt, self.QKVG, self.OC, None],
                  [N, Np, H, sb, sn, W, 0, 0], ((N + fv[0] - 1) // fv[0], Z, 1), enc)
        else:
            for z0 in range(0, Z, Zs):
                zs = min(Zs, Z - z0)
                g.mm(enc, self.Qr, Kr, self.S, N, Np, 64, zs, N * 64, Np * 64, N * Np, oa=z0 * N * 64,
                     ob=z0 * Np * 64, key="s" + tg, prec=pa)
                rows = zs * N
                g.run(("softmax",), WGSL_SOFTMAX, [self.S, None], [rows, Np, N, 0], (1024, (rows + 1023) // 1024, 1),
                      enc)
                g.mm(enc, self.S, Vt, self.O, N, 64, Np, zs, N * Np, 64 * Np, N * 64, ob=z0 * 64 * Np, key="pv" + tg,
                     prec=pa)
                g.run(("merge",), WGSL_MERGE, [self.O, self.QKVG, self.OC, None], [N, H, sb, sn, W, z0, 0, 0],
                      (N, zs, 1), enc)
        enc = g.cut(enc)
        g.mm(enc, self.OC, P["Wo"], self.X, R, D, 512, resid=True, key="out", prec=pr)
        self._rms(self.X, self.Hn, P["g2"], enc)
        g.mm(enc, self.Hn, P["W1"], self.U, R, 1536, D, bias=P["b1"], gelu=True, key="ff1", prec=pr)
        g.mm(enc, self.U, P["W2"], self.X, R, D, 1536, bias=P["b2"], resid=True, key="ff2", prec=pr)
        self._rms(self.X, self.X2, P["g3"], enc)
        self.X, self.X2 = self.X2, self.X
        return enc

    def _masks(self, enc):
        g, T, Fb, D = self.g, self.T, self.Fb, self.D
        pr = self.roles[2]
        # слой 1: A — токены своей полосы (строки через Fb·D), все полосы пачкой (в Windows — по zg полос, см. split:
        # 1.51.100 (17.12): слой 2 всех полос — одно ядро ≈230 млрд умножений, у слабой карты дольше 2 с)
        zg = MASK_ZG if g.split else Fb
        for z0 in range(0, Fb, zg):
            g.mm(enc, self.X, self.mW1, self.H1, T, 1536, D, min(zg, Fb - z0), sa=D, sb=1536 * D, sc=T * 1536,
                 oa=z0 * D, ob=z0 * 1536 * D, oc=z0 * T * 1536, lda=Fb * D // 4, bias=self.mb1, boff=z0 * 1536,
                 bias_z=True, tanh_=True, key="m1", prec=pr)
        enc = g.cut(enc)
        for z0 in range(0, Fb, zg):
            g.mm(enc, self.H1, self.mW2, self.H2, T, 1536, 1536, min(zg, Fb - z0), sa=T * 1536, sb=1536 * 1536,
                 sc=T * 1536, oa=z0 * T * 1536, ob=z0 * 1536 * 1536, oc=z0 * T * 1536, bias=self.mb2,
                 boff=z0 * 1536, bias_z=True, tanh_=True, key="m2", prec=pr)
            enc = g.cut(enc)
        for b, d in enumerate(self.mdims):
            o = self.moff[b]
            g.mm(enc, self.H2, self.mW3, self.Ybuf, T, 2 * d, 1536, oa=b * T * 1536, ob=2 * o * 1536, oc=2 * o,
                 ldc=self.NY, bias=self.mb3, boff=2 * o, key=f"m3_{d}" if pr == "f" else "m3", prec=pr)
        g.run(("glu",), WGSL_GLU, [self.Ybuf, self.IA, self.IG, self.Mbuf, None], [T, self.NM, self.NY, 0],
              ((self.NM + 255) // 256, T, 1), enc)
        return enc

    def _tune(self):
        """Подбор варианта умножения для каждой формы (один раз на точность; запоминается в kim_vk_tune.json)."""
        g = self.g
        P = self.layers[0][0]
        R, D, W, T, Fb = self.R, self.D, self.W, self.T, self.Fb
        pl, pa, pm = self.roles
        role = {k: pl for k in ("qkv", "out", "ff1", "ff2")}
        role.update({k: pm for k in ("m1", "m2", "m3")})
        if not self.flash:
            role.update({k: pa for k in ("st", "pvt", "sf", "pvf")})
        tk = lambda k: (k if role.get(k, pm) == "f" else role.get(k, pm) + ":" + k)
        todo = [k for k in role if k != "m3" and tk(k) not in g.tune]
        if pm == "f":
            todo += [f"m3_{d}" for d in sorted(set(self.mdims)) if f"m3_{d}" not in g.tune]
        elif tk("m3") not in g.tune:
            todo.append("m3")
        ftodo = [k for k in ("fl_t", "fl_f") if self.flash and k not in g.tune]
        if not todo and not ftodo:
            return
        t0 = time.time()
        Zs, Np = self.Zs_t, self.Np_t
        Zf, Npf = T * self.H, self.Np_f
        # 1.51.100 (17.12): маски в Windows считаются по MASK_ZG полос за ядро (см. _masks) — и подбор на том же
        # размере: все полосы одним ядром у слабой карты дольше 2 с — Windows сбросил бы её (TDR) ещё при подборе
        zt = min(MASK_ZG, Fb) if g.split else Fb
        mm = lambda *a, **k: g.mm(*a, **k)
        specs = {
            "qkv": lambda e, v: mm(e, self.Hn, P["W"], self.QKVG, R, W, D, variant=v),
            "out": lambda e, v: mm(e, self.OC, P["Wo"], self.U, R, D, 512, variant=v),
            "ff1": lambda e, v: mm(e, self.Hn, P["W1"], self.U, R, 1536, D, variant=v),
            "ff2": lambda e, v: mm(e, self.U, P["W2"], self.QKVG, R, D, 1536, variant=v),
            "st": lambda e, v: mm(e, self.Qr, self.Kr_t, self.S, T, Np, 64, Zs, T * 64, Np * 64, T * Np, variant=v),
            "pvt": lambda e, v: mm(e, self.S, self.Vt_t, self.O, T, 64, Np, Zs, T * Np, 64 * Np, T * 64, variant=v),
            "sf": lambda e, v: mm(e, self.Qr, self.Kr_f, self.S, Fb, Npf, 64, Zf, Fb * 64, Npf * 64, Fb * Npf,
                                  variant=v),
            "pvf": lambda e, v: mm(e, self.S, self.Vt_f, self.O, Fb, 64, Npf, Zf, Fb * Npf, 64 * Npf, Fb * 64,
                                   variant=v),
            "m1": lambda e, v: mm(e, self.X, self.mW1, self.H1, T, 1536, D, zt, sa=D, sb=1536 * D, sc=T * 1536,
                                  lda=Fb * D // 4, variant=v),
            "m2": lambda e, v: mm(e, self.H1, self.mW2, self.H2, T, 1536, 1536, zt, sa=T * 1536, sb=1536 * 1536,
                                  sc=T * 1536, variant=v),
            "m3": lambda e, v: mm(e, self.H2, self.mW3, self.Ybuf, T, 2 * 64, 1536, ldc=self.NY, variant=v),
        }
        for d in sorted(set(self.mdims)):
            specs[f"m3_{d}"] = (lambda d_: lambda e, v: mm(e, self.H2, self.mW3, self.Ybuf, T, 2 * d_, 1536,
                                                            ldc=self.NY, variant=v))(d)
        for k in todo:
            pk = role.get(k, pm)
            sp_ = specs[k]
            g.autotune(tk(k) if not k.startswith("m3_") else k,
                       (lambda sp__, p_: lambda e, v: _with_prec(g, p_, sp__, e, v))(sp_, pk), g.pvariants[pk])

        def fl(tg):
            time_ = tg == "t"
            B, N, Np_, Kr, Vt, _ = self._mm_list(P, time_)
            sb, sn = (1, Fb) if time_ else (Fb, 1)
            return lambda e, v: g.run(("flash",) + tuple(v), wgsl_flash(*v), [self.Qr, Kr, Vt, self.QKVG, self.OC, None],
                                      [N, Np_, self.H, sb, sn, W, 0, 0], ((N + v[0] - 1) // v[0], B * self.H, 1), e)
        for k in ftodo:
            g.autotune(k, fl(k[-1]), g.fvariants)
        g.save_tune()
        g.say(f"подбор ({self.prec}{', внимание одним ядром' if self.flash else ''}): " +
              ", ".join(f"{k}={tuple(g.tune[tk(k) if not k.startswith('m3_') else k])}" for k in todo
                        if (tk(k) if not k.startswith('m3_') else k) in g.tune) +
              "".join(f", {k}={tuple(g.tune[k])}" for k in ftodo if k in g.tune) +
              f" ({time.time() - t0:.0f} с, один раз)")

    # ── работа ──
    def submit(self, xb, n_tr=None, masks=True):
        """Отправить кусок: xb (T, Fb, D) после разбиения на полосы → трансформеры (+ маски). Не ждёт."""
        g = self.g
        g.dev.queue.write_buffer(self.X, 0, np.ascontiguousarray(xb, np.float32))
        k = 0
        for tp, fp in self.layers:
            for P, tm in ((tp, True), (fp, False)):
                if n_tr is not None and k >= n_tr:
                    break
                enc = self._one(P, tm, g.dev.create_command_encoder())
                g.dev.queue.submit([enc.finish()])
                k += 1
        if masks and n_tr is None:
            enc = self._masks(g.dev.create_command_encoder())
            g.dev.queue.submit([enc.finish()])

    def read_x(self):
        return self.g.read(self.X).reshape(self.T, self.Fb, self.D)

    def read_masks(self):
        return self.g.read(self.Mbuf, self.T * self.NM).reshape(self.T, self.NM)


def kim_forward_gpu(kg, model, raw):
    """Замена MelBandRoformer.forward(raw (b, 2, L)): STFT и полосы — процессор; трансформеры и маски — видеокарта;
    наложение масок и ISTFT куска i — процессор, пока видеокарта считает кусок i+1."""
    with torch.inference_mode():
        rc = raw.float().cpu()
        st, x, win = pre(model, rc)
        xb = model.band_split(x).numpy()                # (b, T, F, D)
        b = xb.shape[0]
        ys = []
        kg.submit(xb[0])
        for i in range(b):
            kg.g.ping("сверка кусков")
            mk = kg.read_masks()
            if i + 1 < b:
                kg.submit(xb[i + 1])
            mk = torch.from_numpy(mk)[None, None]
            ys.append(post(model, st[i:i + 1], mk, win, raw.shape[-1]))
        return torch.cat(ys, 0)


SILENT_PEAK = 1e-6       # −120 дБ: на таком куске Kim даёт тишину (маска × STFT тишины), считать не нужно


def demix_vk(kg_get, model, config, mix, instruments, stat=None, skip=True):
    """MSST demix (обычный режим) для Kim на видеокарте — те же куски, окна и сложение, но:
    1) кусок целиком в отрезаемом запасе конца не считается (его вклад MSST всё равно отрезает);
    2) тихий кусок (пик не выше −120 дБ) — тишина без счёта (окно в делитель — как у MSST);
    3) куски идут подряд без пачек: видеокарта не ждёт, пока процессор соберёт следующую пачку
       (STFT следующего куска и ISTFT предыдущего — пока видеокарта считает текущий).
    kg_get(model, part (1, C, chunk)) → KimGPU. Возвращает {инструмент: (C, L)}, как MSST."""
    from utils.model_utils import _getWindowingArray
    mix = torch.tensor(mix, dtype=torch.float32)
    chunk = int(config.inference.chunk_size) if "chunk_size" in config.inference else int(config.audio.chunk_size)
    nov = int(config.inference.num_overlap)
    fade, step = chunk // 10, chunk // nov
    border = chunk - step
    L0 = mix.shape[-1]
    win = _getWindowingArray(chunk, fade)
    padded = L0 > 2 * border and border > 0
    if padded:
        mix = nn.functional.pad(mix, (border, border), mode="reflect")
    Lp = mix.shape[1]
    keep_hi = Lp - border if padded else Lp
    result = torch.zeros((len(instruments),) + tuple(mix.shape), dtype=torch.float32)
    counter = torch.zeros(Lp, dtype=torch.float32)
    jobs, n_all, n_sil, n_tail = [], 0, 0, 0
    i = 0
    while i < Lp:
        part = mix[:, i:i + chunk]
        cl = part.shape[-1]
        part = nn.functional.pad(part, (0, chunk - cl), mode="reflect" if cl > chunk // 2 else "constant", value=0)
        first, last = i == 0, i + step >= Lp
        w = win.clone() if fade and (first or last) else win
        if fade and first:
            w[:fade] = 1
        if fade and last:
            w[-fade:] = 1
        counter[i:i + cl] += w[:cl]
        n_all += 1
        if skip and padded and i >= keep_hi:
            n_tail += 1
        elif skip and float(part.abs().max()) <= SILENT_PEAK:
            n_sil += 1
        else:
            jobs.append((i, cl, w, part))
        i += step
    with torch.inference_mode():
        kg = kg_get(model, jobs[0][3][None]) if jobs else None
        pend = None

        def fin(job, st, wst, mk):
            a, cl, w, _ = job
            y = post(model, st, torch.from_numpy(mk)[None, None], wst, chunk)
            result[..., a:a + cl] += y[0, ..., :cl] * w[:cl]
        for job in jobs:
            st, x, wst = pre(model, job[3][None])
            xb = model.band_split(x)[0].numpy()
            if pend is not None:
                mk = kg.read_masks()
                kg.submit(xb)
                fin(*pend, mk)
            else:
                kg.submit(xb)
            pend = (job, st, wst)
        if pend is not None:
            fin(*pend, kg.read_masks())
    est = result.div_(counter)
    if padded:
        est = est[..., border:-border]
    est = est.cpu().numpy()
    np.nan_to_num(est, copy=False, nan=0.0)
    if stat is not None:
        for k_, v_ in (("all", n_all), ("silent", n_sil), ("tail", n_tail)):
            stat[k_] = stat.get(k_, 0) + v_
    return {k: v for k, v in zip(instruments, est)}


def amp_like(m, raw):
    """Kim «как на ПК» (MSST use_amp, float16): входы, веса и выходы всех Linear — с точностью float16, сумма
    float32. Внимание тут остаётся float32 — на ПК и оно во float16, так что настоящая ошибка ПК не меньше этой."""
    import copy
    mh = copy.deepcopy(m)
    r16 = lambda t: t.half().float()
    for mod in mh.modules():
        if isinstance(mod, nn.Linear):
            mod.weight.data = r16(mod.weight.data)
            mod.register_forward_pre_hook(lambda mo, a: tuple(r16(x) if torch.is_tensor(x) else x for x in a))
            mod.register_forward_hook(lambda mo, a, o: r16(o))
    with torch.inference_mode():
        return mh(raw)


class ClockWatch:
    """Частота видеокарты (sysfs amdgpu) во время замера — видно, не сбрасывает ли она частоту (нагрев, питание)."""
    def __init__(self):
        import glob, threading
        self.f = [p for p in glob.glob("/sys/class/drm/card*/device/pp_dpm_sclk")]
        self.v, self.run_ = [], False
        self.th = threading.Thread(target=self._loop, daemon=True)

    def _loop(self):
        while self.run_:
            for p in self.f[:1]:
                try:
                    for ln in open(p):
                        if "*" in ln:
                            self.v.append(int("".join(ch for ch in ln.split(":")[1] if ch.isdigit())))
                except Exception:
                    pass
            time.sleep(0.25)

    def __enter__(self):
        self.run_ = True
        self.th.start()
        return self

    def __exit__(self, *a):
        self.run_ = False

    def text(self):
        if not self.v:
            return "частота видеокарты: не видна"
        v = sorted(self.v)
        return f"частота видеокарты: обычно {v[len(v) // 2]} МГц (от {v[0]} до {v[-1]})"


def test(B, log_path, auto=False):
    """auto (1.51.100, 17.12): первая проверка из программы на новой видеокарте — без замера минуты звука; PyTorch на
    процессоре — со всеми его потоками, как в работе. Итог — строкой «ATMOSDUB_VK_CHECK: ok|fail …» для программы."""
    out = open(log_path, "a", encoding="utf-8")

    def say(s):
        print(s, flush=True)
        out.write(s + "\n")
        out.flush()
    torch.manual_seed(0)
    if not auto:
        torch.set_num_threads(8)
    m, conf = load_kim(B)
    T = int(conf.audio.chunk_size)
    nb = int(conf.inference.batch_size)
    raw = torch.randn(nb, 2, T) * 0.1 + 0.3 * torch.sin(torch.arange(T) * 2 * 3.14159 * 220 / 44100)
    rel = lambda a, b: float(np.sqrt(((a - b) ** 2).mean() / (b ** 2).mean()) * 100)
    with torch.inference_mode():
        t = time.time()
        ref = m(raw[:1])
        t_pt = time.time() - t
        st, x, win = pre(m, raw[:1])
        xb = m.band_split(x)
    e_amp = rel(amp_like(m, raw[:1]).numpy(), ref.numpy())
    say(f"PyTorch (процессор): {t_pt:.1f} с на кусок {T / 44100:.1f} с; Kim как на ПК (float16) отличается от "
        f"float32 на {e_amp:.3f} %")
    g = GPU(say)
    if auto:
        g.alive = lambda t_: print(f"  … проверка идёт: {t_}", flush=True)
    t = time.time()
    kg = KimGPU(g, m, xb.shape[1], xb.shape[2], prec="f", flash=False)
    say(f"подготовка видеокарты: {time.time() - t:.1f} с")
    xb0 = xb[0].numpy()
    kg.submit(xb0, n_tr=1)
    say(f"после 1 трансформера (float32): расхождение {rel(kg.read_x(), _ref_tr1(m, xb)):.4f} %")
    names = {("f", False): "float32", ("f", True): "float32, внимание одним ядром",
             ("s", False): "float16 в общей памяти", ("h", False): "float16 и в умножении",
             ("hs", False): "float16 в слоях, внимание точнее", ("hss", False): "float16 в слоях, внимание и маски точнее",
             ("s", True): "float16 в общей памяти, внимание одним ядром",
             ("h", True): "float16 и в умножении, внимание одним ядром"}
    # 24.11: на Steam Deck внимание одним ядром медленнее (5,15 с против 4,57) — float16 и без него
    modes = [("f", False)] + ([("s", False), ("h", False), ("hs", False), ("hss", False)] if g.f16 else [])
    res, errs = [], []
    for pr, fl in modes:
        try:
            kg.set_mode(pr, fl)
            kg._tune()
            kg.submit(xb0)
            kg.read_masks()
            dts = []
            for _ in range(2):
                t = time.time()
                kg.submit(xb0)
                mk = kg.read_masks()
                dts.append(time.time() - t)
            with torch.inference_mode():
                y = post(m, st, torch.from_numpy(mk)[None, None], win, T)
            e = rel(y.numpy(), ref.numpy())
            res.append((pr, fl, min(dts), e))
            say(f"  {names[(pr, fl)]}: {min(dts):.2f} с на кусок, расхождение звука с float32 {e:.4f} %")
        except Exception as ex:
            say(f"  {names[(pr, fl)]}: не работает — {str(ex).splitlines()[0][:300]}")
            errs.append(" ".join(str(ex).split())[:200])
    gate = max(1.5 * e_amp, 0.01)
    ok = [r for r in res if r[3] <= gate or (r[0] == "f" and r[3] < 0.01)]
    if not ok:
        say("ни один режим не прошёл проверку точности — остаётся прежний")
        print("ATMOSDUB_VK_CHECK: fail " + (f"ни один режим не прошёл проверку точности (допуск {gate:.3f} %)" if res
                                            else "расчёт на этой видеокарте не работает: " + (errs or ["?"])[0]),
              flush=True)
        return
    # 1.51.100 (17.12): видеокарта, которая считает кусок не быстрее процессора (слабая встроенная), — не нужна
    fast = min(r[2] for r in ok)
    if fast >= t_pt:
        say(f"видеокарта не быстрее процессора ({fast:.2f} с на кусок против {t_pt:.1f} с) — режим не выбран")
        print(f"ATMOSDUB_VK_CHECK: fail видеокарта не быстрее процессора ({fast:.2f} с на кусок против "
              f"{t_pt:.1f} с)", flush=True)
        return
    best = min((r for r in ok if r[2] <= fast * 1.05), key=lambda r: r[3])   # почти так же быстро — точнее
    g.tune["mode"] = {"prec": best[0], "flash": best[1]}
    g.tune_changed = True
    g.save_tune()
    kg.set_mode(best[0], best[1])
    say(f"выбран режим: {names[best[:2]]} — {best[2]:.2f} с на кусок, расхождение {best[3]:.4f} % "
        f"(допуск {gate:.3f} %: полторы ошибки Kim на ПК; из почти равных по скорости — точнейший)")
    # свои куски против MSST demix: 20 с звука, середина — тишина
    from utils.model_utils import demix as msst_demix
    sr = 44100
    L = 20 * sr
    tt = torch.arange(L) / sr
    mix = (0.2 * torch.sin(2 * 3.14159 * 330 * tt) * (1 + torch.sin(2 * 3.14159 * 0.5 * tt)))[None].repeat(2, 1) + \
        0.05 * torch.randn(2, L)
    mix[:, 8 * sr:16 * sr] = 0
    mix = mix.numpy()
    inst = ["vocals"]
    get = lambda mo, part: kg
    orig_fwd = m.forward
    m.forward = lambda arr: kim_forward_gpu(kg, m, arr)
    try:
        t = time.time()
        r_ms = msst_demix(conf, m, mix, "cpu", "mel_band_roformer")
        t_ms = time.time() - t
    finally:
        m.forward = orig_fwd
    t = time.time()
    r_all = demix_vk(get, m, conf, mix, inst, skip=False)
    t_all = time.time() - t
    stat = {}
    t = time.time()
    r_sk = demix_vk(get, m, conf, mix, inst, stat=stat)
    t_sk = time.time() - t
    a_, b_, c_ = r_ms["vocals"], r_all["vocals"], r_sk["vocals"]
    e_all, e_sk = rel(b_, a_), rel(c_, a_)
    g.tune["demix_ok"] = bool(e_all < 1e-4 and e_sk < 1e-3)        # свои куски — только если совпали с MSST
    g.tune_changed = True
    g.save_tune()
    say(f"куски AtmosDub против MSST (20 с, из них 8 с тишины): без пропусков расхождение {e_all:.5f} %, "
        f"с пропусками {rel(c_, a_):.5f} %; кусков {stat['all']}, тихих пропущено {stat['silent']}, "
        f"лишних в конце {stat['tail']}; время MSST {t_ms:.1f} с → {t_all:.1f} с → {t_sk:.1f} с; "
        f"{'свои куски включены' if g.tune['demix_ok'] else 'свои куски НЕ включены — не совпали'}")
    if auto:
        print(f"ATMOSDUB_VK_CHECK: ok {best[0]} {best[2]:.2f} {t_pt:.1f} {best[3]:.4f}", flush=True)
        return
    # минута звука без тишины — как одна дорожка сэмпла
    L = 60 * sr
    mix = (0.1 * torch.randn(2, L)).numpy()
    stat = {}
    with ClockWatch() as cw:
        t = time.time()
        demix_vk(get, m, conf, mix, inst, stat=stat)
        t_m = time.time() - t
    n_c = stat["all"] - stat["silent"] - stat["tail"]
    say(f"минута звука: {t_m:.1f} с ({n_c} кусков по {t_m / max(1, n_c):.2f} с, было {stat['all']} кусков по 4.69 с "
        f"= {stat['all'] * 4.69:.0f} с) — в {stat['all'] * 4.69 / t_m:.1f} раза быстрее прежнего; {cw.text()}")
    say("готово")


def _ref_tr1(m, xb):
    with torch.inference_mode():
        hh = rearrange(xb, "b t f d -> b f t d")
        hh, ps = pack([hh], "* t d")
        hh = m.layers[0][0](hh)
        hh, = unpack(hh, ps, "* t d")
        return rearrange(hh, "b f t d -> b t f d")[0].numpy()


if __name__ == "__main__":
    if sys.argv[1] == "test":
        test(sys.argv[2], sys.argv[3], auto=sys.argv[4:5] == ["auto"])
    elif sys.argv[1] == "probe":                 # 1.51.100 (17.12): какой адаптер возьмёт расчёт (для программы)
        import wgpu
        inf_ = dict(pick_adapter(wgpu).info)
        print("VK", inf_.get("adapter_type", "") or "?", adapter_id(inf_), flush=True)
'''

KIM_VK_INFER_SRC = r'''# -*- coding: utf-8 -*-
"""AtmosDub: MSST inference.py, но у Kim (mel_band_roformer) 12 трансформеров и маски считает видеокарта через
Vulkan (kim_vk.KimGPU, свои шейдеры); STFT, полосы, ISTFT — процессор, параллельно с видеокартой. Куски — свои
(kim_vk.demix_vk: те же окна и сложение, что у MSST, без лишних и тихих кусков и без пауз между пачками).
Запуск — с теми же ключами, что inference.py (и --force_cpu)."""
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
    except Exception as ex:                      # свои куски не вышли — дальше как у MSST (тоже на видеокарте)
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
'''
