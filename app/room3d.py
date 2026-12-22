# -*- coding: utf-8 -*-

R3_HW, R3_HD, R3_H = 1.0, 1.25, 0.8
R3_DIST = 10.0
R3_TARGET = (0.0, 0.0, 0.36)
R3_KEEP_ZMAX = 8.0
R3_KEEP_PITCH = 20
R3_SCR_HW, R3_SCR_Z0 = 0.62, 0.06

R3_SPK = {
    "L": (-1, 1, 0), "R": (1, 1, 0), "C": (0, 1, 0), "LFE": (0.45, 1, 0),
    "Lw": (-1, 0.5, 0), "Rw": (1, 0.5, 0), "Ls": (-1, -0.35, 0), "Rs": (1, -0.35, 0),
    "Lss": (-1, 0, 0), "Rss": (1, 0, 0), "Lrs": (-1, -1, 0), "Rrs": (1, -1, 0),
    "Ltf": (-0.55, 0.5, 1), "Rtf": (0.55, 0.5, 1), "Ltm": (-0.55, 0, 1), "Rtm": (0.55, 0, 1),
    "Ltr": (-0.55, -0.5, 1), "Rtr": (0.55, -0.5, 1), "Lts": (-0.55, 0, 1), "Rts": (0.55, 0, 1),
}
R3_SAME = {"Ls": "Lss", "Rs": "Rss", "Lss": "Ls", "Rss": "Rs", "Lts": "Ltm", "Rts": "Rtm", "Ltm": "Lts", "Rtm": "Rts"}
R3_RU = {"Lw": "ЛШ", "Rw": "ПШ"}
_R3_71 = ["L", "R", "C", "LFE", "Lss", "Rss", "Lrs", "Rrs"]
R3_LAYOUTS = [
    ("2.0", ["L", "R"]),
    ("3.1", ["L", "R", "C", "LFE"]),
    ("5.1", ["L", "R", "C", "LFE", "Ls", "Rs"]),
    ("5.1.2", ["L", "R", "C", "LFE", "Ls", "Rs", "Ltm", "Rtm"]),
    ("5.1.4", ["L", "R", "C", "LFE", "Ls", "Rs", "Ltf", "Rtf", "Ltr", "Rtr"]),
    ("7.1", _R3_71),
    ("7.1.2", _R3_71 + ["Ltm", "Rtm"]),
    ("7.1.4", _R3_71 + ["Ltf", "Rtf", "Ltr", "Rtr"]),
    ("9.1.4", _R3_71 + ["Lw", "Rw", "Ltf", "Rtf", "Ltr", "Rtr"]),
    ("9.1.6", _R3_71 + ["Lw", "Rw", "Ltf", "Rtf", "Ltm", "Rtm", "Ltr", "Rtr"]),
]
R3_LAYOUT_DEF = "7.1.4"
R3_C = {
    "bg": "#0c0c12",
    "floor_n": "#1b1b2b", "floor_f": "#101019",
    "floor_lit": "#22223a",
    "grid_n": "#2b2b46", "grid_f": "#18182a",
    "axis": "#3a3a62",
    "wall_side": "#13131e", "wall_front": "#171727", "wall_back": "#11111a",
    "hline": "#1d1d30",
    "edge_n": "#5a5a8e", "edge_f": "#2e2e4c",
    "edge_open": "#262640",
    "bezel": "#050508",
    "scr_line": "#8f86ff",
    "scr_glow": "#5b4fe8",
    "scr_off": "#08080d", "scr_sheen": "#11111b",
    "side_lbl": "#4a4a66",
    "head": "#262636", "head_ol": "#7a7aa0", "seat": "#08080d", "sweet": "#2a2a46",
    "spk_body": "#1a1a26", "spk_ol": "#5c5c80", "spk_cone": "#12121b", "spk_cone_ol": "#6e6e94",
    "spk_warm": "#ffb547", "spk_warm_hi": "#ffd9a0",
    "spk_lbl": "#a8a8c0", "spk_lbl_off": "#45456a",
    "pill": "#101018", "pill_ol": "#2a2a40",
    "tag": "#1c1c22",
    "h0": "#19d3f0", "h5": "#9d7bff", "h1": "#ff5fa8",
    "num": "#0b0b12",
    "ray": "#ffffff",
    "track": "#2a2a30",
    "rib_a": "#0f0f15", "rib_b": "#0c0c12",
    "rib_sep": "#2a2a3a",
    "ruler": "#121219",
    "ph_edge": "#0c0c12",
    "piece": "#4a4a55",
    "row_hover": "#2b2b2e", "row_solo": "#2a2650",
}
R3_VIEWS = [("hall", "Из зала", 0.0, 12.0), ("angle", "Под углом", -34.0, 26.0), ("top", "Сверху", 0.0, 89.0),
            ("side", "Сбоку", 90.0, 8.0), ("front", "От экрана", 180.0, 15.0)]


def r3_layout(name):
    for n_, spk in R3_LAYOUTS:
        if n_ == name:
            return list(spk)
    return r3_layout(R3_LAYOUT_DEF)


class _R3Rec:

    def __init__(self, cv, out):
        self._cv, self._out = cv, out

    def __getattr__(self, n):
        return getattr(self._cv, n)

    def _rec(self, kind, a, k):
        hint = k.pop("_a", None)
        self._out.append((kind, [float(v) for v in a], dict(k), hint))
        return k

    def create_polygon(self, *a, **k):
        return self._cv.create_polygon(*a, **self._rec("poly", a, k))

    def create_line(self, *a, **k):
        return self._cv.create_line(*a, **self._rec("line", a, k))

    def create_oval(self, *a, **k):
        return self._cv.create_oval(*a, **self._rec("oval", a, k))

    def create_rectangle(self, *a, **k):
        return self._cv.create_rectangle(*a, **self._rec("rect", a, k))

    def create_text(self, *a, **k):
        return self._cv.create_text(*a, **self._rec("text", a, k))


def _r3_rgb(c):
    c = str(c or "").lstrip("#")
    if len(c) == 6:
        return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
    if len(c) == 3:
        return tuple(int(ch * 2, 16) for ch in c)
    return None


R3_TEX = (512, 288)


def r3_png(img):
    import zlib
    h, w, c = img.shape
    raw = np.empty((h, w * c + 1), np.uint8)
    raw[:, 0] = 0
    raw[:, 1:] = img.reshape(h, w * c)

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6 if c == 4 else 2, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(raw.tobytes(), 0)) + chunk(b"IEND", b""))


R3_LITE = False
R3_LITE_MS = 22.0
R3_LITE_SPAN, R3_LITE_GRACE = 3.0, 2.0
R3_SPR_MAX = 400
_R3_WHITE = (255, 255, 255)


def r3_sprite(kind, rgb, R, px, a=1.0):
    n = 2 * int(math.ceil(R)) + 3
    c = n / 2.0
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) + np.float32(0.5)
    col = np.array(rgb, np.float32)
    out = np.empty((n, n, 4), np.float32)
    if kind in ("glow", "warm"):
        d = np.hypot(xx - c, yy - c) / np.float32(max(1.0, R))
        out[..., :3] = col
        out[..., 3] = 255.0 * a * np.clip(1.0 - d, 0.0, 1.0) ** 2.2
    else:
        if kind == "ball":
            sd = np.hypot(xx - c, yy - c) - R
        else:
            q = np.maximum(np.abs(xx - c) - R * 0.7, 0) ** 2 + np.maximum(np.abs(yy - c) - R * 0.7, 0) ** 2
            sd = np.sqrt(q) - R * 0.3
        if kind == "plate_top":
            bg = np.array(_r3_rgb(R3_C["bg"]), np.float32)
            body = np.broadcast_to(col + (bg - col) * 0.65, (n, n, 3))
            rc, rim_w = col, 2.0 * px
        else:
            hi = col + (255.0 - col) * 0.55
            g = np.clip(np.hypot(xx - (c - 0.3 * R), yy - (c - 0.3 * R)) / (1.3 * R), 0, 1) ** 1.3
            body = hi * (1 - g[..., None]) + col * g[..., None]
            rc, rim_w = col + (255.0 - col) * 0.30, 1.0 * px
        rim = (np.clip(0.5 - np.abs(sd + rim_w / 2) + rim_w / 2, 0, 1) * (sd > -rim_w - 1))[..., None]
        out[..., :3] = body * (1 - rim) + rc * rim
        out[..., 3] = 255.0 * np.clip(0.5 - sd, 0, 1)
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)


def r3_world(p):
    p = np.asarray(p, np.float64).reshape(-1, 3)
    return np.stack([p[:, 0] * R3_HW, p[:, 1] * R3_HD, np.clip(p[:, 2], 0.0, 1.0) * R3_H], axis=1)


_R3_KEEP = []


def r3_keep_ext():
    if not _R3_KEEP:
        ya, pi_ = np.radians(np.arange(0, 360, 3))[None, :], np.radians(np.arange(0, 91))[:, None]
        sy, cy, sp_, cp = np.sin(ya), np.cos(ya), np.sin(pi_), np.cos(pi_)
        ex = ey = 0.0
        for x, y, z in ((x, y, z) for x in (-R3_HW, R3_HW) for y in (-R3_HD, R3_HD) for z in (0.0, R3_H)):
            z = z - R3_TARGET[2]
            d = -x * sy + y * cy
            zc = R3_DIST + d * cp - z * sp_
            ex = np.maximum(ex, np.abs((x * cy + y * sy) / zc).max(1))
            ey = np.maximum(ey, np.abs((d * sp_ + z * cp) / zc).max(1))
        _R3_KEEP.append((ex, ey))
    return _R3_KEEP[0]


class Room3D:

    def __init__(self, cv, on_change=None, on_pick=None, font="Segoe UI", px=1.0):
        self.cv, self.on_change, self.on_pick, self.font = cv, on_change, on_pick, font
        self.px = max(1.0, float(px or 1.0))
        self.yaw, self.pitch, self.zoom = R3_VIEWS[0][2], R3_VIEWS[0][3], 1.0
        self.pan = (0.0, 0.0)
        self.keep, self._keep_a, self._keep_r, self._keep_zoom = False, 0.0, 1.0, 1.0
        self._keep_tab = None
        self.layout = r3_layout(R3_LAYOUT_DEF)
        self.show_screen = self.show_spk = self.show_height = self.show_trail = True
        self.show_phase = False
        self.w = self.h = 10
        self.hits, self._drag, self._anim, self._b = [], None, None, None
        self.film_geo = None
        self.film_img = None
        self.film_item = None
        self._film_key = None
        self.on_film_wheel = None
        self.on_film_error = None
        self.spk_sel = None
        from tkinter import font as _tkf
        try:
            self.f_capb = _tkf.Font(root=cv, name="AD.CapB", exists=True)
        except Exception:
            try:
                cap = _tkf.Font(root=cv, name="AD.Caption", exists=True).configure()
                fam, size = cap.get("family"), cap.get("size")
            except Exception:
                fam, size = font, 8
            self.f_capb = _tkf.Font(root=cv, name="AD.CapB", exists=False, family=fam, size=size, weight="bold")
        try:
            self.f_small = _tkf.Font(root=cv, name="AD.Small", exists=True)
        except Exception:
            self.f_small = self.f_capb
        self._tw = {}
        self._spr, self._spr_keep, self._spr_last, self._spr_budget = {}, [], {}, 4
        self.spr_made = self.spr_clears = 0
        self.lite, self.lite_ms = bool(R3_LITE), R3_LITE_MS
        self._dyn_ms = []
        self._dyn_t = 0.0
        import time as _time
        self._lite_why = "cfg" if self.lite else None
        self._lite_grace = _time.perf_counter() + R3_LITE_GRACE
        self._lite_retry, self._lite_wait = 0.0, 10.0
        self._lite_full_ms, self._lite_block = 0.0, 0.0
        self.dyn_last_ms = 0.0
        self._hov = None
        self._hinfo = {}
        try:
            self.f_cap = _tkf.Font(root=cv, name="AD.Caption", exists=True)
        except Exception:
            self.f_cap = self.f_capb
        for fn_ in ("AD.CapB", "AD.Caption", "AD.Small"):
            try:
                cv.create_text(-50, -50, text="", font=fn_, state="hidden", tags="r3font")
            except Exception:
                pass
        self._c3 = {k_: _r3_rgb(v_) for k_, v_ in R3_C.items()}
        self._tkc, self._W = cv.tk.call, cv._w
        cv.bind("<Motion>", self._hover, add="+")
        cv.bind("<Leave>", lambda e: self._hover_off(), add="+")
        cv.bind("<ButtonPress-1>", lambda e: self._hover_off(), add="+")
        cv.bind("<Configure>", self._on_size, add="+")
        cv.bind("<ButtonPress-1>", self._press, add="+")
        cv.bind("<B1-Motion>", self._move, add="+")
        cv.bind("<ButtonRelease-1>", lambda e: setattr(self, "_drag", None), add="+")
        cv.bind("<Double-Button-1>", self._double, add="+")
        cv.bind("<MouseWheel>", lambda e: self._wheel(e.x, e.y, e.delta > 0), add="+")
        cv.bind("<Button-4>", lambda e: self._wheel(e.x, e.y, True), add="+")
        cv.bind("<Button-5>", lambda e: self._wheel(e.x, e.y, False), add="+")

    def _basis(self):
        ya, pi_ = math.radians(self.yaw), math.radians(max(-20.0, min(89.0, self.pitch)))
        T = np.array(R3_TARGET)
        C = T + R3_DIST * np.array([math.sin(ya) * math.cos(pi_), -math.cos(ya) * math.cos(pi_), math.sin(pi_)])
        f = (T - C) / R3_DIST
        r = np.cross(f, (0.0, 0.0, 1.0))
        r /= np.linalg.norm(r)
        u = np.cross(r, f)
        cn = np.array([(sx * R3_HW, sy * R3_HD, z * R3_H) for sx in (-1, 1) for sy in (-1, 1) for z in (0, 1)])
        v = cn - C
        zc = v @ f
        xs, ys = (v @ r) / zc, (v @ u) / zc
        bw, bh = xs.max() - xs.min(), ys.max() - ys.min()
        q_ = self.px
        P_x, P_y = [xs], [ys]
        pad = [np.tile([24 * q_, 24 * q_, 28 * q_, 16 * q_], (8, 1))]
        if self.show_spk and self.layout:
            v2 = r3_world([R3_SPK[n_] for n_ in self.layout]) - C
            z2 = np.maximum(v2 @ f, 0.05)
            P_x.append((v2 @ r) / z2)
            P_y.append((v2 @ u) / z2)
            ks = max(0.9, min(1.8, min(self.w, self.h * 1.6) / (620.0 * q_))) * q_
            dk = (R3_DIST / z2) ** 0.8
            sz = np.clip(6.5 * ks * dk, 5.0 * q_, 13.0 * q_)
            ext = np.maximum.reduce([sz * np.array([1.1 if n_ == "LFE" else 1.0 for n_ in self.layout]),
                                     10.0 * ks * dk, 1.15 * sz, sz + 3 * q_]) + 6 * q_
            th = self._lh(self.f_capb) + 2 * q_
            tw = np.array([self._tw_of(self.f_capb, R3_RU.get(n_, AV_BED_RU.get(n_, n_))) + 8 * q_
                           for n_ in self.layout])
            m_ = 4 * q_
            pad.append(np.stack([np.maximum(ext, tw / 2) + m_, np.maximum(ext, tw / 2) + m_, ext + m_,
                                 ext + 2 * q_ + th + m_], axis=1))
        X_, Y_, pd = np.concatenate(P_x), np.concatenate(P_y), np.concatenate(pad)

        def fit(a_, lo_, hi_, size):
            d_ = a_[:, None] - a_[None, :]
            room_ = size - hi_[:, None] - lo_[None, :]
            ok_ = d_ > 1e-9
            return float((room_[ok_] / d_[ok_]).min()) if ok_.any() else 1e9
        F1 = min(fit(X_, pd[:, 0], pd[:, 1], self.w), fit(Y_, pd[:, 3], pd[:, 2], self.h))
        F1 = max(F1, 0.8 * min((self.w - 48 * q_) / bw, (self.h - 44 * q_) / bh), 0.2 * min(self.w / bw, self.h / bh))
        nx = (float((F1 * X_ - pd[:, 0]).min()) + float((F1 * X_ + pd[:, 1]).max())) / (2 * F1)
        ny = -(float((-F1 * Y_ - pd[:, 2]).min()) + float((-F1 * Y_ + pd[:, 3]).max())) / (2 * F1)
        F = self.zoom * F1
        ox = self.w / 2 - F * nx + self.pan[0]
        oy = self.h / 2 + F * ny + self.pan[1]
        if self._keep_a > 0:
            Fk = self._keep_fit()
            a_ = self._keep_a
            self._keep_r = F1 / Fk
            F = self.zoom * (F1 + (Fk - F1) * a_)
            ox = self.w / 2 - self.zoom * F1 * nx * (1 - a_) + self.pan[0]
            oy = self.h / 2 + self.zoom * F1 * ny * (1 - a_) + self.pan[1]
        self._b = (C, r, u, f, F, ox, oy)
        self._zr = (float(zc.min()), float(zc.max()))
        return self._b

    def _keep_fit(self):
        key = (self.w, self.h, self.px)
        if self._keep_tab is None or self._keep_tab[0] != key:
            ex, ey = r3_keep_ext()
            q_ = self.px
            ks = max(0.9, min(1.8, min(self.w, self.h * 1.6) / (620.0 * q_))) * q_
            pad = max(16 * q_, 11.6 * ks) + 8 * q_
            F = np.minimum((self.w / 2 - pad) / ex, (self.h / 2 - pad) / ey)
            F = np.maximum(F, 0.85 * np.minimum(self.w / 2 / ex, self.h / 2 / ey))
            g = np.maximum.accumulate(1.0 / F)
            g0 = g[R3_KEEP_PITCH]
            k = 0.15 * g0
            self._keep_tab = (key, 1.0 / (np.maximum(g, g0) + np.maximum(0.0, k - np.abs(g - g0)) ** 2 / (4 * k)))
        return float(np.interp(self.pitch, np.arange(91), self._keep_tab[1]))

    def set_keep(self, on, smooth=True):
        on = bool(on)
        if on == self.keep:
            return
        y_, p_, z_ = self.goal()
        if not on:
            self._keep_zoom = z_
        self.keep = on
        self.set_view(y_, p_, self._keep_zoom if on else 1.0, smooth=smooth)

    def goal(self):
        return self._goal if self._anim else (self.yaw, self.pitch, self.zoom)

    def _fog(self, Z):
        z0, z1 = getattr(self, "_zr", None) or (R3_DIST - 2.0, R3_DIST + 2.0)
        v = np.clip((np.asarray(Z, np.float64) - z0) / max(1e-6, z1 - z0), 0.0, 1.0)
        return float(v) if v.ndim == 0 else v

    def proj(self, P):
        C, r, u, f, F, ox, oy = self._b or self._basis()
        v = np.asarray(P, np.float64).reshape(-1, 3) - C
        zc = np.maximum(v @ f, 0.05)
        return ox + F * (v @ r) / zc, oy - F * (v @ u) / zc, zc

    def set_view(self, yaw=None, pitch=None, zoom=None, smooth=True):
        ty = self.yaw if yaw is None else yaw
        tp = self.pitch if pitch is None else pitch
        tz = self.zoom if zoom is None else zoom
        if self._anim:
            try: self.cv.after_cancel(self._anim)
            except Exception: pass
            self._anim = None
        if not smooth:
            self.yaw, self.pitch, self.zoom = ty, tp, tz
            self._keep_a = 1.0 if self.keep else 0.0
            if zoom is not None:
                self.pan = (0.0, 0.0)
            self.refresh()
            return
        self._goal = (ty, tp, tz)
        y0, p0, z0, pn0 = self.yaw, self.pitch, self.zoom, self.pan
        pn1 = (0.0, 0.0) if zoom is not None else pn0
        dy = (ty - y0 + 180.0) % 360.0 - 180.0
        ka0, ka1 = self._keep_a, 1.0 if self.keep else 0.0
        N = 9

        def step(i=1):
            a = i / N
            a = a * a * (3 - 2 * a)
            self.yaw, self.pitch, self.zoom = y0 + dy * a, p0 + (tp - p0) * a, z0 + (tz - z0) * a
            self.pan = (pn0[0] + (pn1[0] - pn0[0]) * a, pn0[1] + (pn1[1] - pn0[1]) * a)
            self._keep_a = ka0 + (ka1 - ka0) * a if i < N else ka1
            self.refresh()
            self._anim = self.cv.after(28, step, i + 1) if i < N else None
        step()

    def _wheel(self, x, y, up):
        if self.on_film_wheel and self.in_film(x, y):
            self.on_film_wheel(up)
        else:
            self.zoom_by(1.1 if up else 1 / 1.1, x, y)

    def in_film(self, x, y):
        g = self.film_geo
        if not g or self.film_item is None:
            return False
        x0, y0, w, h, dst, _src = g
        i = int(y - y0) * w + int(x - x0)
        return 0 <= x - x0 < w and 0 <= y - y0 < h and bool(np.isin(i, dst))

    def zoom_by(self, k, mx=None, my=None):
        z1 = max(0.5, min(R3_KEEP_ZMAX if self.keep else 4.0, self.zoom * k))
        k_ = z1 / self.zoom
        px, py = self.pan
        if mx is not None and my is not None:
            cx, cy = self.w / 2.0, self.h / 2.0
            px = (mx - cx) - k_ * (mx - cx - px)
            py = (my - cy) - k_ * (my - cy - py)
        else:
            px, py = px * k_, py * k_
        lim = max(0.0, (z1 / self._keep_r if self.keep else z1) - 1.0)
        self.pan = (max(-lim * self.w / 2, min(lim * self.w / 2, px)), max(-lim * self.h / 2, min(lim * self.h / 2, py)))
        self.zoom = z1
        self.refresh()

    def refresh(self):
        self._b = None
        self.draw_static()
        if getattr(self, "_film_tex", None) is not None:
            try:
                self.draw_film(self._film_tex, self._film_tag)
            except Exception as ex:
                if self.on_film_error:
                    self.on_film_error(f"кадр не показан: {ex}")
        if self.on_change:
            self.on_change()

    def _on_size(self, e):
        if e.width != self.w or e.height != self.h:
            self.w, self.h = max(10, e.width), max(10, e.height)
            import time as _time
            self._lite_grace = _time.perf_counter() + R3_LITE_GRACE
            self._dyn_ms = []
            self._lite_retry = 0.0
            self.refresh()

    def _press(self, e):
        self._drag = (e.x, e.y, self.yaw, self.pitch)

    def _move(self, e):
        if not self._drag:
            return
        x0, y0, ya, pi_ = self._drag
        self.yaw = (ya - (e.x - x0) * 0.45 / self.px + 180.0) % 360.0 - 180.0
        self.pitch = max(2.0, min(89.0, pi_ + (e.y - y0) * 0.35 / self.px))
        self.refresh()

    def _double(self, e):
        self._drag = None
        if self.on_pick:
            self.on_pick(self.pick(e.x, e.y))

    def pick(self, x, y):
        best, bd = None, None
        for X, Y, r, key in self.hits:
            d = (X - x) ** 2 + (Y - y) ** 2
            if d <= (r + 8 * self.px) ** 2 and (bd is None or d < bd):
                best, bd = key, d
        return best

    def _screen_pts(self):
        hw = R3_SCR_HW * R3_HW
        z0, z1 = R3_SCR_Z0, R3_SCR_Z0 + 2 * hw * 9 / 16
        return np.array([(-hw, R3_HD, z1), (hw, R3_HD, z1), (hw, R3_HD, z0), (-hw, R3_HD, z0)])

    def _film_place(self):
        self.film_geo = None
        self._film_gen = getattr(self, "_film_gen", 0) + 1
        C = self._b[0]
        if not self.show_screen or C[1] >= R3_HD - 0.05:
            return
        X, Y, _ = self.proj(self._screen_pts())
        area = 0.5 * abs(sum(X[i] * Y[(i + 1) % 4] - X[(i + 1) % 4] * Y[i] for i in range(4)))
        if area < 300 * self.px ** 2:
            return
        W_, H_ = int(self.w), int(self.h)
        x0, y0 = max(0, int(math.floor(X.min()))), max(0, int(math.floor(Y.min())))
        x1, y1 = min(W_, int(math.ceil(X.max())) + 1), min(H_, int(math.ceil(Y.max())) + 1)
        w, h = x1 - x0, y1 - y0
        if w < 4 * self.px or h < 4 * self.px:
            return
        TW, TH = R3_TEX
        src = [(0, 0), (TW, 0), (TW, TH), (0, TH)]
        A, b = [], []
        for (x, y), (u, v) in zip(src, zip(X.tolist(), Y.tolist())):
            A.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); b.append(u)
            A.append([0, 0, 0, x, y, 1, -v * x, -v * y]); b.append(v)
        try:
            Hm = np.append(np.linalg.solve(np.array(A, np.float64), np.array(b, np.float64)), 1.0).reshape(3, 3)
            Hi = np.linalg.inv(Hm)
        except Exception:
            return
        py, px = np.mgrid[y0:y1, x0:x1].astype(np.float64)
        px += 0.5
        py += 0.5
        q = Hi[2, 0] * px + Hi[2, 1] * py + Hi[2, 2]
        u = (Hi[0, 0] * px + Hi[0, 1] * py + Hi[0, 2]) / q
        v = (Hi[1, 0] * px + Hi[1, 1] * py + Hi[1, 2]) / q
        m = (u >= 0) & (u < TW) & (v >= 0) & (v < TH)
        dst = np.flatnonzero(m)
        if len(dst) < 16:
            return
        srci = (v.ravel()[dst].astype(np.int32) * TW + u.ravel()[dst].astype(np.int32))
        self.film_geo = (x0, y0, w, h, dst, srci)

    def draw_film(self, tex, tag=None):
        if getattr(self, "_film_dead", False):
            tex = None
        on_was = getattr(self, "_film_drawn_on", False)
        self._film_tex, self._film_tag = tex, tag
        if tex is not None:
            now_ = time.monotonic()
            if now_ - getattr(self, "_favg_t", -9.0) >= 0.5:
                self._favg_t = now_
                try:
                    a_ = tuple(float(v) for v in np.asarray(tex)[::8, ::8].reshape(-1, 3).mean(0))
                except Exception:
                    a_ = None
                o_ = getattr(self, "_favg", None)
                if a_ is not None and (o_ is None or max(abs(a_[i] - o_[i]) for i in range(3)) > 6):
                    self._favg = a_
                    for it_, opt_, base_, t_, post_ in (getattr(self, "_glow_items", ()) if
                                                        getattr(self, "_glow_film", False) else ()):
                        c_ = _mix(base_, a_, t_)
                        if post_ is not None:
                            c_ = _mix(c_, post_[0], post_[1])
                        try:
                            self.cv.itemconfigure(it_, **{opt_: _hx(c_)})
                        except Exception:
                            pass
        if (tex is not None and self.film_geo is not None) != on_was:
            self.draw_static()
            self._film_key = None
        g = self.film_geo
        key = (tag if tex is not None else None, getattr(self, "_film_gen", 0), g is None)
        if key == self._film_key:
            return
        self._film_key = key
        cv = self.cv
        if tex is None or g is None:
            if self.film_item is not None:
                cv.itemconfigure(self.film_item, state="hidden")
            return
        import base64
        import tkinter as _tk
        x0, y0, w, h, dst, srci = g
        try:
            bg = _r3_rgb(cv.cget("bg")) or _r3_rgb(R3_C["bg"])
        except Exception:
            bg = _r3_rgb(R3_C["bg"])
        out = np.empty((h * w, 3), np.uint8)
        out[:] = bg
        out[dst] = tex.reshape(-1, 3)[srci]
        if self.film_img is None:
            self.film_img = _tk.PhotoImage(master=cv)
        fmt = getattr(self, "_film_fmt", "ppm")
        try:
            if fmt == "ppm":
                self.film_img.configure(data=b"P6\n%d %d\n255\n" % (w, h) + out.tobytes(), format="ppm")
            else:
                self.film_img.configure(data=base64.b64encode(r3_png(out.reshape(h, w, 3))), format="png")
        except Exception as ex:
            if fmt == "ppm":
                self._film_fmt = "png"
                self._film_key = None
                if self.on_film_error:
                    self.on_film_error(f"кадр PPM не принят ({ex}) — дальше PNG")
                return self.draw_film(tex, tag)
            if self.on_film_error:
                self.on_film_error(f"кадр не показан: {ex} — фильм на экране выключен")
            self._film_dead = True
            self._film_tex = None
            if self.film_item is not None:
                cv.itemconfigure(self.film_item, state="hidden")
            self.draw_static()
            return
        if self.film_item is None:
            self.film_item = cv.create_image(x0, y0, anchor="nw", image=self.film_img, tags="film")
        else:
            cv.coords(self.film_item, x0, y0)
            cv.itemconfigure(self.film_item, state="normal")
        cv.tag_lower(self.film_item)
        self.film_shown = getattr(self, "film_shown", 0) + 1

    def draw_static(self):
        self.cv.delete("st")
        self._st = []
        cv = _R3Rec(self.cv, self._st)
        C, r, u, f, F, ox, oy = self._basis()
        q_ = self.px
        lw = lambda n: max(1, int(round(n * q_)))
        dsh = lambda *a: tuple(max(1, min(255, int(round(v * q_)))) for v in a)
        c3 = getattr(self, "_c3", None)
        if c3 is None:
            c3 = self._c3 = {k_: _r3_rgb(v_) for k_, v_ in R3_C.items()}
        pal = getattr(self, "_st_pal", None)
        if pal is None:
            pal = self._st_pal = set()

        def keep(col):
            if col not in pal:
                if len(pal) >= 400:
                    self.cv.delete("st_pal")
                    pal.clear()
                pal.add(col)
                self.cv.create_line(0, 0, 0, 0, fill=col, state="hidden", tags="st_pal")
            return col
        self._keep = keep
        if not pal:
            for k_ in ("bg", "sweet", "hline", "edge_open", "bezel", "scr_off", "scr_sheen", "side_lbl", "head",
                       "head_ol", "seat", "pill", "pill_ol"):
                keep(R3_C[k_])
            keep(PAL["MUT"])
        hm = lambda a, b, t: keep(_hx(_mix(a, b, t)))
        fog = lambda Z: round(self._fog(Z) * 16) / 16
        self._film_place()
        film_on = self.film_geo is not None and getattr(self, "_film_tex", None) is not None
        self._film_drawn_on = film_on
        self._glow_film = bool(getattr(self, "_film_tex", None) is not None and self.show_screen and
                               getattr(self, "_favg", None) is not None)
        favg = self._favg if self._glow_film else c3["scr_glow"]
        self._glow_items = []
        hw_ = R3_SCR_HW * R3_HW
        sz0, sz1 = R3_SCR_Z0, R3_SCR_Z0 + 2 * hw_ * 9 / 16

        def prj(p):
            X, Y, Z = self.proj(np.asarray(p, np.float64))
            return X.tolist(), Y.tolist(), Z

        def flat(X, Y, idx):
            return [c for i in idx for c in (X[i], Y[i])]

        W, D, H = R3_HW, R3_HD, R3_H
        walls = [
            ([(-W, -D, 0), (W, -D, 0), (W, D, 0), (-W, D, 0)], (0, 0, 1), (0, 0, 0), None),
            ([(-W, D, 0), (W, D, 0), (W, D, H), (-W, D, H)], (0, -1, 0), (0, D, 0), "wall_front"),
            ([(-W, -D, 0), (W, -D, 0), (W, -D, H), (-W, -D, H)], (0, 1, 0), (0, -D, 0), "wall_back"),
            ([(-W, -D, 0), (-W, D, 0), (-W, D, H), (-W, -D, H)], (1, 0, 0), (-W, 0, 0), "wall_side"),
            ([(W, -D, 0), (W, D, 0), (W, D, H), (W, -D, H)], (-1, 0, 0), (W, 0, 0), "wall_side"),
            ([(-W, -D, H), (W, -D, H), (W, D, H), (-W, D, H)], (0, 0, -1), (0, 0, H), None),
        ]
        seen = [float(np.dot(C - np.array(c0), n)) > 0.02 for _p, n, c0, _c in walls]
        gx = [-W + i * W / 2 for i in range(5)]
        gy = [-D + j * D / 2 for j in range(5)]
        la = [-1 + i / 4 for i in range(1, 8)]
        fp = ([(x, y, 0) for y in gy for x in gx] + [(a * W, y, 0) for a in la for y in (-D, 0, D)] +
              [(x, a * D, 0) for a in la for x in (-W, 0, W)])
        FX, FY, FZ = prj(fp)
        FZ = FZ.tolist()
        fl_n, fl_f, fl_lit = c3["floor_n"], c3["floor_f"], c3["floor_lit"]
        for j in range(4):
            for i in range(4):
                k0 = j * 5 + i
                ids = (k0, k0 + 1, k0 + 6, k0 + 5)
                fg = fog(sum(FZ[k] for k in ids) / 4)
                cx_, cy_ = (gx[i] + gx[i + 1]) / 2, (gy[j] + gy[j + 1]) / 2
                lit = max(0.0, 1 - math.hypot(cx_ / W, cy_ / D) / 0.9)
                cv.create_polygon(*flat(FX, FY, ids), fill=hm(_mix(fl_n, fl_f, fg), fl_lit, 0.6 * lit), outline="",
                                  tags="st")
        wp = [p for wi in (1, 2, 3, 4) for p in walls[wi][0]]
        wp += [(-W, D, sz1), (W, D, sz1), (-W, D, sz0), (W, D, sz0), (-hw_, D, sz0), (-hw_, D, sz1),
               (hw_, D, sz0), (hw_, D, sz1)]
        WX, WY, WZ = prj(wp)
        wcol = {}
        for n_, wi in enumerate((1, 2, 3, 4)):
            if not seen[wi]:
                continue
            col = hm(c3[walls[wi][3]], c3["bg"], 0.35 * fog(float(WZ[4 * n_:4 * n_ + 4].mean())))
            wcol[wi] = col
            if wi == 1 and film_on:
                for strip in ((16, 17, 2, 3), (0, 1, 19, 18), (18, 20, 21, 16), (22, 19, 17, 23)):
                    cv.create_polygon(*flat(WX, WY, strip), fill=col, outline=col, tags="st")
            else:
                cv.create_polygon(*flat(WX, WY, range(4 * n_, 4 * n_ + 4)), fill=col, outline="", tags="st")
        if seen[0]:
            sx_, sy_, _ = prj([(-hw_, D, 0), (hw_, D, 0), (hw_ * 1.35, D * 0.35, 0), (-hw_ * 1.35, D * 0.35, 0)])
            it = cv.create_polygon(*flat(sx_, sy_, range(4)), outline="",
                                   fill=_hx(_mix(_mix(fl_n, favg, 0.16), fl_f, 0.15)), tags=("st", "glow"))
            self._glow_items.append((it, "fill", fl_n, 0.16, (fl_f, 0.15)))
            for li in range(14):
                ax = la[li % 7] == 0
                for k in (0, 1):
                    a_, b_ = 25 + 3 * li + k, 26 + 3 * li + k
                    fg = fog((FZ[a_] + FZ[b_]) / 2)
                    col = hm(c3["axis"], c3["grid_f"], 0.8 * fg) if ax else hm(c3["grid_n"], c3["grid_f"], fg)
                    cv.create_line(FX[a_], FY[a_], FX[b_], FY[b_], fill=col, width=lw(1), tags="st")
            ang = np.linspace(0.0, 2 * math.pi, 49)
            rX, rY, _ = prj(np.stack([0.34 * W * np.cos(ang), -0.12 * D + 0.34 * W * np.sin(ang), 0 * ang], axis=1))
            cv.create_line(*[c for xy in zip(rX, rY) for c in xy], fill=R3_C["sweet"], width=lw(1), dash=dsh(3, 4),
                           tags="st")
        hp, gap = [], hw_ + 0.04
        for wi in (1, 2, 3, 4):
            if seen[wi]:
                p4 = walls[wi][0]
                for z in (H / 3, 2 * H / 3):
                    if wi == 1 and sz0 < z < sz1:
                        hp += [(-W, D, z), (-gap, D, z), (gap, D, z), (W, D, z)]
                    else:
                        hp += [(p4[0][0], p4[0][1], z), (p4[1][0], p4[1][1], z)]
        if hp:
            hX, hY, _ = prj(hp)
            for k in range(0, len(hp), 2):
                cv.create_line(hX[k], hY[k], hX[k + 1], hY[k + 1], fill=R3_C["hline"], width=lw(1), tags="st")
        spt = self._screen_pts()
        sX, sY, _ = prj(spt)
        q = flat(sX, sY, range(4))
        front = C[1] < R3_HD - 0.3
        if front:
            wf = c3["wall_front"]
            cx0, cy0 = sum(sX) / 4, sum(sY) / 4

            def grow(d):
                out = []
                for i in range(4):
                    nn = []
                    for a, b in ((i - 1, i), (i, (i + 1) % 4)):
                        dx, dy = sX[b] - sX[a], sY[b] - sY[a]
                        L = math.hypot(dx, dy) or 1.0
                        nx, ny = dy / L, -dx / L
                        if nx * ((sX[a] + sX[b]) / 2 - cx0) + ny * ((sY[a] + sY[b]) / 2 - cy0) < 0:
                            nx, ny = -nx, -ny
                        nn.append((nx, ny))
                    k = d / max(0.5, 1.0 + nn[0][0] * nn[1][0] + nn[0][1] * nn[1][1])
                    out += [sX[i] + (nn[0][0] + nn[1][0]) * k, sY[i] + (nn[0][1] + nn[1][1]) * k]
                return out
            for w_, t_ in ((14, 0.10), (8, 0.20)):
                it = cv.create_polygon(*grow(w_ * q_ / 2), fill="", outline=_hx(_mix(wf, favg, t_)), width=lw(w_),
                                       tags=("st", "glow"))
                self._glow_items.append((it, "outline", wf, t_, None))
            cv.create_polygon(*grow(1.5 * q_), fill="", outline=R3_C["bezel"], width=lw(3), tags="st")
            if not film_on:
                cv.create_polygon(*q, fill=R3_C["scr_off"], outline="", tags="st")
                cv.create_polygon(*flat(sX, sY, (0, 1, 3)), fill=R3_C["scr_sheen"], outline="", tags="st")
            cv.create_polygon(*q, fill="", outline=hm(c3["scr_line"], wf, 0.35), width=lw(1), tags="st")
            if not film_on:
                cv.create_text((sX[2] + sX[3]) / 2, max(sY[2], sY[3]) + 6 * q_, anchor="n", text="экран",
                               fill=R3_C["side_lbl"], font="AD.Caption", tags="st")
        else:
            cv.create_polygon(*q, fill="", outline=R3_C["edge_open"], width=lw(2), dash=dsh(5, 3), tags="st")
        edges = {}
        for wi, (p4, _n, _c0, _c) in enumerate(walls):
            for a, b in zip(p4, p4[1:] + p4[:1]):
                k_ = tuple(sorted((a, b)))
                edges[k_] = edges.get(k_, False) or seen[wi]
        el = sorted(edges.items(), key=lambda kv: kv[1])
        eX, eY, eZ = prj([p for (a, b), _v in el for p in (a, b)])
        eZ = eZ.tolist()
        for k, ((_a, _b), vis) in enumerate(el):
            x0_, y0_, x1_, y1_ = eX[2 * k], eY[2 * k], eX[2 * k + 1], eY[2 * k + 1]
            if vis:
                fg = fog((eZ[2 * k] + eZ[2 * k + 1]) / 2)
                cv.create_line(x0_, y0_, x1_, y1_, fill=hm(c3["edge_n"], c3["edge_f"], fg),
                               width=lw(2 if fg < 0.5 else 1), tags="st")
            else:
                cv.create_line(x0_, y0_, x1_, y1_, fill=R3_C["edge_open"], width=lw(1), dash=dsh(2, 4), tags="st")
        hx, hy, hz = prj([(0, -0.12 * D, 0.13 * H), (0, 0.02 * D, 0.13 * H), (0, -0.12 * D, 0),
                          (-0.0735, -0.12 * D, 0.13 * H), (0.0735, -0.12 * D, 0.13 * H)])
        rr = max(5.0 * q_, F * 0.075 / float(hz[0]))
        k_fl = max(0.2, abs(math.sin(math.radians(self.pitch))))
        cv.create_oval(hx[2] - rr * 1.3, hy[2] - rr * 1.3 * k_fl, hx[2] + rr * 1.3, hy[2] + rr * 1.3 * k_fl,
                       fill=R3_C["seat"], outline="", tags="st")
        cv.create_line(hx[0], hy[0], hx[1], hy[1], fill=R3_C["head_ol"], width=lw(2), tags="st")
        for e_ in (3, 4):
            cv.create_oval(hx[e_] - rr * 0.28, hy[e_] - rr * 0.42, hx[e_] + rr * 0.28, hy[e_] + rr * 0.42,
                           fill=R3_C["head_ol"], outline="", tags="st")
        cv.create_oval(hx[0] - rr, hy[0] - rr, hx[0] + rr, hy[0] + rr, fill=R3_C["head"], outline=R3_C["head_ol"],
                       width=lw(1.5), tags="st")
        self._legend(cv)
        self._seen_floor = bool(seen[0])
        cv.tag_lower("st")
        if self.film_item is not None:
            self.cv.tag_lower(self.film_item)

    def _legend(self, cv):
        q_ = self.px
        if self.h < 260 * q_:
            return
        mode = getattr(self, "legend_mode", "level")
        c3 = self._c3
        try:
            fo = ui_named_font("AD.Caption", self.cv)
            tw, lh = fo.measure, fo.metrics("linespace")
        except Exception:
            tw, lh = (lambda t: len(t) * 6 * q_), 12 * q_
        mut = PAL["MUT"]
        keep = getattr(self, "_keep", None) or str
        pad, bw, bh = 8 * q_, 6 * q_, 64 * q_
        x0 = 12 * q_ + pad
        if getattr(self, "show_phase", False):
            self._legend_phase(cv, tw, lh, mode)
        if mode == "ai":
            rows = [(av_rgb_ai(0, -30), "эхо речи"), (av_rgb_ai(-30, 0), "своя речь")]
            step = max(lh, 12 * q_) + 4 * q_
            inner_w = 8 * q_ + 6 * q_ + max(tw(t) for _c, t in rows)
            inner_h = step * (len(rows) - 1) + max(lh, 8 * q_)
        else:
            if mode == "sim":
                cols = [av_rgb_sim(1 - (i + 0.5) / 8) for i in range(8)]
                lbl = [(0.0, "похоже"), (1.0, "нет")]
            else:
                def hcol(z):
                    return _mix(c3["h0"], c3["h5"], z * 2) if z < 0.5 else _mix(c3["h5"], c3["h1"], (z - 0.5) * 2)
                cols = [hcol(1 - (i + 0.5) / 8) for i in range(8)]
                lbl = [(0.0, "потолок"), (0.5, "середина"), (1.0, "пол")]
            inner_w = bw + 6 * q_ + max(tw(t) for _y, t in lbl)
            inner_h = bh
        y1 = self.h - 12 * q_ - pad
        y0 = y1 - inner_h
        bx0, by0, bx1, by1 = 12 * q_, y0 - pad - (lh / 2 if mode != "ai" else 0), x0 + inner_w + pad, \
            y1 + pad + (lh / 2 if mode != "ai" else 0)
        if by0 < 0:
            return
        rad = 4 * q_
        rp = [bx0 + rad, by0, bx1 - rad, by0, bx1, by0, bx1, by0 + rad, bx1, by1 - rad, bx1, by1, bx1 - rad, by1,
              bx0 + rad, by1, bx0, by1, bx0, by1 - rad, bx0, by0 + rad, bx0, by0]
        cv.create_polygon(*rp, smooth=True, fill=R3_C["pill"], outline=R3_C["pill_ol"], width=max(1, int(round(q_))),
                          tags="st")
        if mode == "ai":
            for i, (c_, t_) in enumerate(rows):
                yc = y0 + max(lh, 8 * q_) / 2 + i * step
                cv.create_rectangle(x0, yc - 4 * q_, x0 + 8 * q_, yc + 4 * q_, fill=keep(_hx(c_)), outline="",
                                    tags="st")
                cv.create_text(x0 + 14 * q_, yc, anchor="w", text=t_, fill=mut, font="AD.Caption", tags="st")
            return
        for i, c_ in enumerate(cols):
            cv.create_rectangle(x0, y0 + i * bh / 8, x0 + bw, y0 + (i + 1) * bh / 8, fill=keep(_hx(c_)), outline="",
                                tags="st")
        for fy, t_ in lbl:
            cv.create_text(x0 + bw + 6 * q_, y0 + fy * bh, anchor="w", text=t_, fill=mut, font="AD.Caption",
                           tags="st")

    def _legend_phase(self, cv, tw, lh, mode):
        q_ = self.px
        rows = [(None, "Фаза к фронту"), (AV_PH_RGB["in"], "в фазе"), (AV_PH_RGB["rot"], "повёрнута ~90°"),
                (AV_PH_RGB["inv"], "противофаза"), (None, "без отметки — не определить")]
        pad = 8 * q_
        step = max(lh, 12 * q_) + 4 * q_
        inner_w = max(16 * q_ + tw(t) if c is not None else tw(t) for c, t in rows)
        inner_h = step * (len(rows) - 1) + max(lh, 10 * q_)
        col_h = (step + max(lh, 8 * q_)) if mode == "ai" else 64 * q_ + lh
        y1 = self.h - 12 * q_ - 2 * pad - col_h - 6 * q_ - pad
        y0 = y1 - inner_h
        bx0, by0, bx1, by1 = 12 * q_, y0 - pad, 12 * q_ + 2 * pad + inner_w, y1 + pad
        if by0 < 0:
            return
        rad = 4 * q_
        rp = [bx0 + rad, by0, bx1 - rad, by0, bx1, by0, bx1, by0 + rad, bx1, by1 - rad, bx1, by1, bx1 - rad, by1,
              bx0 + rad, by1, bx0, by1, bx0, by1 - rad, bx0, by0 + rad, bx0, by0]
        cv.create_polygon(*rp, smooth=True, fill=R3_C["pill"], outline=R3_C["pill_ol"], width=max(1, int(round(q_))),
                          tags="st")
        x0 = bx0 + pad
        for i, (c_, t_) in enumerate(rows):
            yc = y0 + max(lh, 10 * q_) / 2 + i * step
            if c_ is None:
                cv.create_text(x0, yc, anchor="w", text=t_, fill=PAL["MUT"], font="AD.Caption", tags="st")
                continue
            cv.create_oval(x0, yc - 5 * q_, x0 + 10 * q_, yc + 5 * q_, outline=(getattr(self, "_keep", None) or str)(_hx(c_)),
                           width=max(1, int(round(2 * q_))),
                           tags="st")
            cv.create_text(x0 + 16 * q_, yc, anchor="w", text=t_, fill=PAL["MUT"], font="AD.Caption", tags="st")

    def _cr(self, kind, *a):
        return self._tkc(self._W, "create", kind, *a)

    def _lite_on(self, why, kind="png", full_ms=0.0):
        if self.lite:
            if kind == "png":
                self._lite_why = "png"
            return
        import time as _time
        self.lite, self._lite_why = True, kind
        if kind == "slow":
            self._lite_full_ms = float(full_ms)
            self._lite_retry = _time.perf_counter() + self._lite_wait
            self._lite_wait = min(160.0, self._lite_wait * 2)
        self._log_lite(f"карта: упрощённое свечение ({why})")

    def _lite_off(self, why):
        import time as _time
        self.lite, self._lite_why = False, None
        self._lite_grace = _time.perf_counter() + R3_LITE_GRACE
        self._log_lite(f"карта: снова обычное свечение ({why})")

    def _log_lite(self, text):
        lg = globals().get("act_log")
        if lg:
            try:
                lg("карта Atmos", text)
            except Exception:
                pass

    def _spr_get(self, kind, rgb, R, a=1.0, sid=None):
        R = max(1.0, float(R))
        rb = int(round(R)) if R <= 24 else 2 * int(round(R / 2.0))
        cq = tuple(int(max(0, min(255, v))) // 8 for v in rgb)
        ab = int(round(max(0.0, min(1.0, a)) * 20))
        key = (kind, cq, rb, ab)
        last = self._spr_last.get((sid, kind)) if sid is not None else None
        near = False
        if last is not None:
            k0 = last[0]
            if k0 == key:
                return last[1]
            dc, dr, da = max(abs(x - y) for x, y in zip(k0[1], cq)), abs(k0[2] - rb), abs(k0[3] - ab)
            if dr <= max(1, rb // 8) and da <= 1 and dc <= (3 if kind in ("glow", "warm") else 2):
                return last[1]
            near = dc <= 6 and dr <= max(2, rb // 4) and da <= 3
        im = self._spr.get(key)
        if im is None:
            if near and self._spr_budget <= 0:
                return last[1]
            if len(self._spr) >= R3_SPR_MAX:
                self._spr_keep = list(self._spr.values())
                self._spr.clear()
                self.spr_clears += 1
            self._spr_budget -= 1
            import base64
            import tkinter as _tk
            try:
                k_ = int(self.px) if kind in ("glow", "warm") and self.px >= 2 else 1
                arr = r3_sprite(kind, tuple(v * 8 + 4 for v in cq), rb / k_, self.px / k_, ab / 20.0)
                im = _tk.PhotoImage(master=self.cv, data=base64.b64encode(r3_png(arr)), format="png")
                if k_ > 1:
                    big = _tk.PhotoImage(master=self.cv)
                    big.tk.call(big, "copy", im, "-zoom", k_, k_)
                    im = big
            except Exception as ex:
                self._lite_on(f"картинка PNG с прозрачностью не принята: {ex}")
                return None
            self._spr[key] = im
            self.spr_made += 1
        if sid is not None:
            self._spr_last[(sid, kind)] = (key, im)
        return im

    def _glow(self, X, Y, R, rgb, a, kind="glow", sid=None):
        if a <= 0.01 or R < 1:
            return
        im = None if self.lite else self._spr_get(kind, rgb, R, a, sid)
        if im is not None:
            self._cr("image", X, Y, "-image", im, "-tags", "dyn")
            return
        bg = self._c3["bg"]
        for k_, m_ in (((0.85, 0.10), (0.58, 0.22)) if kind != "warm" else ((0.7, 0.5 * a),)):
            R_ = R * k_
            self._cr("oval", X - R_, Y - R_, X + R_, Y + R_, "-fill", _hx(_mix(bg, rgb, m_)), "-outline", "",
                     "-tags", "dyn")

    def _ball(self, X, Y, r, c, kind="ball", sid=None):
        im = None if self.lite else self._spr_get(kind, c, r, 1.0, sid)
        if im is not None:
            self._cr("image", X, Y, "-image", im, "-tags", "dyn")
            return
        lw = max(1, int(round(self.px)))
        if kind == "plate_top":
            fill, ol, lw = _hx(_mix(c, self._c3["bg"], 0.65)), _hx(c), 2 * lw
        else:
            fill, ol = _hx(c), _hx(_mix(c, _R3_WHITE, 0.3))
        self._cr("oval" if kind == "ball" else "rectangle", X - r, Y - r, X + r, Y + r, "-fill", fill, "-outline", ol,
                 "-width", lw, "-tags", "dyn")

    def _tw_of(self, f, text):
        k_ = (f.name, text)
        w_ = self._tw.get(k_)
        if w_ is None:
            w_ = self._tw[k_] = f.measure(text)
        return w_

    def _lh(self, f):
        k_ = (f.name, None)
        h_ = self._tw.get(k_)
        if h_ is None:
            h_ = self._tw[k_] = f.metrics("linespace")
        return h_

    def _pill_wh(self, f, text):
        return self._tw_of(f, text) + 8 * self.px, self._lh(f) + 2 * self.px

    def _pill(self, b, text, fg, f=None, fill=None, ol=None, tags="dyn"):
        f = f or self.f_capb
        self._cr("rectangle", *b, "-fill", fill or R3_C["pill"], "-outline", ol or R3_C["pill_ol"],
                 "-width", max(1, int(round(self.px))), "-tags", tags)
        self._cr("text", (b[0] + b[2]) / 2, (b[1] + b[3]) / 2, "-text", text, "-fill", fg, "-font", f.name,
                 "-tags", tags)

    @staticmethod
    def _rr(x0, y0, x1, y1, rad):
        rad = min(rad, (x1 - x0) / 2, (y1 - y0) / 2)
        return (x0 + rad, y0, x1 - rad, y0, x1, y0, x1, y0 + rad, x1, y1 - rad, x1, y1, x1 - rad, y1, x0 + rad, y1,
                x0, y1, x0, y1 - rad, x0, y0 + rad, x0, y0)

    def _spk_draw(self, X, Y, sz, kind, t, st, sid):
        C3, cr = self._c3, self._cr
        q_ = self.px
        lw1 = max(1, int(round(q_)))
        off = st == "off"
        bg = C3["bg"]
        fd = (lambda c: _hx(_mix(c, bg, 0.65))) if off else _hx
        ol = fd(_mix(C3["spk_ol"], C3["spk_warm_hi"], t))
        cone = fd(_mix(C3["spk_cone"], C3["spk_warm"], t))
        body, cone_ol = fd(C3["spk_body"]), fd(C3["spk_cone_ol"])
        if t > 0.02 and not off:
            self._glow(X, Y, sz * (1.4 + 0.9 * t) * 1.35, C3["spk_warm"], 0.55 * t, kind="warm", sid=sid)
        if kind == "top":
            hw = hh = sz
        elif kind == "lfe":
            hw, hh = 1.1 * sz, 0.75 * sz
        else:
            hw, hh = 0.8 * sz, sz
        if st == "sel":
            g_ = 4 * q_
            cr("oval" if kind == "top" else "rectangle", X - hw - g_, Y - hh - g_, X + hw + g_, Y + hh + g_,
               "-outline", _hx(_R3_WHITE), "-width", max(1, int(round(2 * q_))), "-tags", "dyn")
        if kind == "top":
            cr("oval", X - sz, Y - sz, X + sz, Y + sz, "-fill", body, "-outline", ol, "-width", lw1, "-tags", "dyn")
            r2 = sz * 0.62
            cr("oval", X - r2, Y - r2, X + r2, Y + r2, "-fill", cone, "-outline", cone_ol, "-width", lw1,
               "-tags", "dyn")
            r3 = max(1.0, 1.6 * q_)
            cr("oval", X - r3, Y - r3, X + r3, Y + r3, "-fill", cone_ol, "-outline", "", "-tags", "dyn")
            return
        if sz >= 7 * q_:
            cr("polygon", *self._rr(X - hw, Y - hh, X + hw, Y + hh, 6 * q_), "-smooth", 1, "-fill", body,
               "-outline", ol, "-width", lw1, "-tags", "dyn")
        else:
            cr("rectangle", X - hw, Y - hh, X + hw, Y + hh, "-fill", body, "-outline", ol, "-width", lw1,
               "-tags", "dyn")
        if kind == "lfe":
            r2, cy = sz * 0.55, Y
        else:
            r2, cy = sz * 0.48, Y + 0.22 * sz
        cr("oval", X - r2, cy - r2, X + r2, cy + r2, "-fill", cone, "-outline", cone_ol, "-width", lw1, "-tags", "dyn")
        if kind != "lfe":
            r3, cy = max(1.0, sz * 0.16), Y - 0.58 * sz
            cr("oval", X - r3, cy - r3, X + r3, cy + r3, "-fill", cone_ol, "-outline", "", "-tags", "dyn")

    def _labels(self, cv, labels, boxes):
        taken = list(boxes)
        q_ = self.px

        def free(b):
            return all(b[2] <= o[0] or b[0] >= o[2] or b[3] <= o[1] or b[1] >= o[3] for o in taken)

        def box(x, y, anc, tw, th):
            if anc == "n":
                return (x - tw / 2, y, x + tw / 2, y + th)
            if anc == "s":
                return (x - tw / 2, y - th, x + tw / 2, y)
            if anc == "w":
                return (x, y - th / 2, x + tw, y + th / 2)
            if anc == "e":
                return (x - tw, y - th / 2, x, y + th / 2)
            return (x - tw / 2, y - th / 2, x + tw / 2, y + th / 2)
        def inside(b):
            return b[0] >= 0 and b[1] >= 0 and b[2] <= self.w and b[3] <= self.h
        for tx, X, Y, b_, col in labels:
            tw, th = self._pill_wh(self.f_capb, tx)
            cands = [(X, Y + b_ + 2 * q_, "n"), (X + b_ + 3 * q_, Y, "w"), (X, Y - b_ - 2 * q_, "s"),
                     (X - b_ - 3 * q_, Y, "e")]
            bs = [box(*c_, tw, th) for c_ in cands]
            bx = next((b2 for b2 in bs if free(b2) and inside(b2)), None) or next((b2 for b2 in bs if inside(b2)),
                                                                                  bs[0])
            taken.append(bx)
            self._pill(bx, tx, col)
        if getattr(self, "_seen_floor", False):
            W, D = R3_HW, R3_HD
            th = self._lh(self.f_cap)
            for tx, dirs in (("лево", [(-W * k, 0, 0) for k in (1.07, 1.18, 1.3)]),
                             ("право", [(W * k, 0, 0) for k in (1.07, 1.18, 1.3)]),
                             ("зад", [(0, -D * k, 0) for k in (1.06, 1.15, 1.25)])):
                tw = self._tw_of(self.f_cap, tx) + 2 * q_
                X, Y, _ = self.proj(np.array(dirs))
                for x_, y_ in zip(X.tolist(), Y.tolist()):
                    b = box(x_, y_, "center", tw, th)
                    if free(b) and inside(b):
                        taken.append(b)
                        self._cr("text", x_, y_, "-text", tx, "-fill", R3_C["side_lbl"], "-font", self.f_cap.name,
                                 "-tags", "dyn")
                        break

    def spk_power(self, srcs):
        names = self.layout
        pw = {n_: 0.0 for n_ in names}
        shares = {}
        full = [n_ for n_ in names if n_ != "LFE"]
        if not full:
            return pw, shares
        SP = np.array([R3_SPK[n_] for n_ in full], np.float64)
        for s in srcs:
            a2 = 10.0 ** (s["db"] / 10.0)
            nm = s["name"]
            if s["bed"]:
                if nm == "LFE":
                    if "LFE" in pw:
                        pw["LFE"] += a2
                    continue
                tgt = nm if nm in pw else (R3_SAME.get(nm) if R3_SAME.get(nm) in pw else None)
                if tgt:
                    pw[tgt] += a2
                    shares[s["key"]] = {tgt: 1.0}
                    continue
            p = np.asarray(s["p"], np.float64)
            d2 = ((SP - p) ** 2 * (1.0, 1.0, 1.6)).sum(1)
            g = 1.0 / (d2 + 0.03) ** 2
            g /= g.sum()
            sh = {}
            for n_, gi in zip(full, g):
                if gi > 0.02:
                    pw[n_] += a2 * gi
                    sh[n_] = float(gi)
            shares[s["key"]] = sh
        return pw, shares

    def draw_dyn(self, srcs):
        import time as _time
        t_0 = _time.perf_counter()
        cv, cr = self.cv, self._cr
        cv.delete("dyn")
        self._spr_keep = []
        self._spr_budget = 2 if self.px < 2 else 1
        self.hits = []
        hinfo = {}
        if self._b is None:
            self._basis()
        C3 = self._c3
        bg = C3["bg"]
        q_ = self.px
        lw = lambda n: max(1, int(round(n * q_)))
        ks = max(0.9, min(1.8, min(self.w, self.h * 1.6) / (620.0 * q_))) * q_
        k_fl = max(0.22, abs(math.sin(math.radians(self.pitch))))
        zr = getattr(self, "_zr", None)
        if not zr:
            _cx, _cy, Zc = self.proj(np.array([(sx * R3_HW, sy * R3_HD, z * R3_H) for sx in (-1, 1)
                                               for sy in (-1, 1) for z in (0, 1)]))
            zr = (float(Zc.min()), float(Zc.max()))
        z0_, zd_ = float(zr[0]), max(1e-6, float(zr[1]) - float(zr[0]))

        def fog(Z):
            return min(1.0, max(0.0, (Z - z0_) / zd_))

        def db_t(db):
            return f"{int(round(db))}".replace("-", "−") + " дБ"
        shadow = _hx(_mix(C3["floor_n"], (0, 0, 0), 0.55))
        items = []
        labels, spk_box = [], []
        pw, shares = self.spk_power(srcs) if self.show_spk else ({}, {})
        spk_xy, spk_geo = {}, {}
        sel = self.spk_sel
        if self.show_spk and self.layout:
            SX, SY, SZ = self.proj(r3_world([R3_SPK[n_] for n_ in self.layout]))
            for n_, X, Y, Z in zip(self.layout, SX.tolist(), SY.tolist(), SZ.tolist()):
                spk_xy[n_] = (X, Y)
                on = sel is None or n_ in sel
                p_ = pw.get(n_, 0.0) if on else 0.0
                t = _lev_t(10 * math.log10(p_ + 1e-12))
                sz = max(5.0 * q_, min(13.0 * q_, 6.5 * ks * (R3_DIST / Z) ** 0.8))
                kind = "lfe" if n_ == "LFE" else ("top" if R3_SPK[n_][2] > 0.5 else "wall")
                st = "off" if not on else ("sel" if sel is not None else "on")
                self.hits.append((X, Y, sz, ("spk", n_)))
                hw, hh = (sz, sz) if kind == "top" else ((1.1 * sz, 0.75 * sz) if kind == "lfe" else (0.8 * sz, sz))
                spk_geo[n_] = {"X": X, "Y": Y, "Z": Z, "sz": sz, "t": t, "st": st, "ext": max(hw, hh)}
                items.append((Z + 0.02, lambda X=X, Y=Y, sz=sz, kind=kind, t=t, st=st, n_=n_:
                              self._spk_draw(X, Y, sz, kind, t, st, ("spk", n_))))
                hinfo[("spk", n_)] = {"X": X, "Y": Y, "hw": hw, "hh": hh, "shape": "top" if kind == "top" else "rect",
                                      "text": R3_RU.get(n_, AV_BED_RU.get(n_, n_))}
        solo_k = next((s["key"] for s in srcs if s.get("solo")), None)
        nglow = 12 if q_ >= 2 else 16
        glow_ok = {s["key"] for s in sorted(srcs, key=lambda s: -s["db"])[:nglow]}
        hosts, P = [], []
        for s in srcs:
            p = s["p"]
            host = None
            if s["bed"]:
                nm = s["name"]
                if nm in R3_SPK:
                    p = R3_SPK[nm]
                host = nm if nm in spk_geo else (R3_SAME.get(nm) if R3_SAME.get(nm) in spk_geo else None)
            hosts.append(host)
            P.append(p)
        if srcs:
            Pa = np.array(P, np.float64).reshape(-1, 3)
            Pw = r3_world(Pa)
            OX, OY, OZ = (v.tolist() for v in self.proj(Pw))
            Pf = Pw.copy()
            Pf[:, 2] = 0.0
            GX, GY, _gz = (v.tolist() for v in self.proj(Pf))
        trs, tr_n = [], []
        for s in srcs:
            tr = s.get("trail") if (self.show_trail and not s["bed"] and
                                    (solo_k is None or s["key"] == solo_k)) else None
            if tr is not None and len(tr) > 1:
                trs.append(np.asarray(tr, np.float64).reshape(-1, 3))
                tr_n.append(len(trs[-1]))
            else:
                tr_n.append(0)
        if trs:
            TX, TY, _tz = (v.tolist() for v in self.proj(r3_world(np.concatenate(trs))))
        tr_i = 0
        for i, s in enumerate(srcs):
            bed, key, host = s["bed"], s["key"], hosts[i]
            if host:
                g_ = spk_geo[host]
                X, Y, Z = g_["X"], g_["Y"], g_["Z"]
            else:
                X, Y, Z = OX[i], OY[i], OZ[i]
            lt = _lev_t(s["db"])
            dk = (R3_DIST / Z) ** 0.8
            r = ((4 + 6 * lt ** 1.4) if bed else (6 + 15 * lt ** 1.25)) * ks * dk
            self.hits.append((X, Y, r, key))
            fg = fog(Z)
            dim = solo_k is not None and key != solo_k
            c = _mix(s["rgb"], bg, 0.40 * fg)
            if dim:
                c = _mix(c, bg, 0.6)
            gl = (not dim) and key in glow_ok
            if bed:
                sz_h = spk_geo[host]["sz"] if host else max(5.0 * q_, min(13.0 * q_, 6.5 * ks * dk))
                R_ = max(r, 1.15 * sz_h, sz_h + 3 * q_)
                top = float(Pa[i, 2]) > 0.5

                prc = s.get("ph_rgb")
                if prc is not None:
                    prc = _hx(_mix(_mix(prc, bg, 0.30 * fg), bg, 0.6 if dim else 0.0))

                def d_bed(X=X, Y=Y, R_=R_, c=c, gl=gl, top=top, fg=fg, key=key, prc=prc):
                    if gl:
                        self._glow(X, Y, min(2.0 * R_, 60 * q_), c, 0.35 * (1 - 0.5 * fg), sid=key)
                    self._ball(X, Y, R_, c, kind="plate_top" if top else "plate", sid=key)
                    if prc is not None:
                        g_ = R_ + 2.5 * q_
                        cr("rectangle", X - g_, Y - g_, X + g_, Y + g_, "-outline", prc, "-width", lw(2),
                           "-tags", "dyn")
                items.append((Z + 0.03 if host else Z, d_bed))
                if host:
                    spk_geo[host]["ext"] = max(spk_geo[host]["ext"], R_)
                else:
                    spk_box.append((X - R_, Y - R_, X + R_, Y + R_))
                    labels.append((s["label"], X, Y, R_, _hx(_mix(_mix(C3["spk_lbl"], bg, 0.35 * fg), bg,
                                                                  0.6 if dim else 0.0))))
                hinfo[key] = {"X": X, "Y": Y, "hw": R_, "hh": R_, "shape": "rect",
                              "text": f"{s['label']}  {db_t(s['db'])}" + (f"  · {s['note']}" if s.get("note") else "")}
                continue
            tr = None
            if tr_n[i]:
                tr = [v for j in range(tr_i, tr_i + tr_n[i]) for v in (TX[j], TY[j])]
                tr_i += tr_n[i]
            z_ = float(Pa[i, 2])
            fl = (GX[i], GY[i], min(1.0, max(0.0, z_))) if self.show_height and z_ > 0.04 else None
            peak = (0.35 + 0.30 * lt) * (1 - 0.5 * fg)

            prc = s.get("ph_rgb")
            if prc is not None:
                prc = _hx(_mix(_mix(prc, bg, 0.30 * fg), bg, 0.6 if dim else 0.0))

            def d_src(X=X, Y=Y, r=r, c=c, s=s, tr=tr, fl=fl, gl=gl, dim=dim, peak=peak, key=key, prc=prc):
                if fl:
                    gx, gy, z_ = fl
                    a_ = 0.8 * r * (1 + 0.5 * z_)
                    cr("oval", gx - a_, gy - a_ * k_fl, gx + a_, gy + a_ * k_fl, "-fill", shadow, "-outline", "",
                       "-tags", "dyn")
                    m_ = 0.32 * r
                    cr("oval", gx - m_, gy - m_ * k_fl, gx + m_, gy + m_ * k_fl, "-outline",
                       _hx(_mix(c, C3["floor_n"], 0.45)), "-width", lw(1), "-tags", "dyn")
                    cr("line", gx, gy, X, Y, "-fill", _hx(_mix(c, C3["floor_n"], 0.55)), "-width", lw(1),
                       "-dash", (lw(2), lw(3)), "-tags", "dyn")
                if tr:
                    n = len(tr) // 2
                    i1, i2 = n // 3, 2 * n // 3
                    for a_, b_, w_, m_ in ((0, i1 + 1, q_, 0.80), (i1, i2 + 1, max(q_, 0.18 * r), 0.55),
                                           (i2, n, max(q_, 0.32 * r), 0.25)):
                        if b_ - a_ > 1:
                            cr("line", *tr[2 * a_:2 * b_], "-fill", _hx(_mix(c, C3["floor_n"], m_)), "-width", w_,
                               "-smooth", 1, "-capstyle", "round", "-joinstyle", "round", "-tags", "dyn")
                if s.get("solo"):
                    for n_, g in (shares.get(key) or {}).items():
                        if n_ in spk_xy and g > 0.04:
                            col_ = _hx(_mix(bg, C3["ray"], 0.25 + 0.6 * g))
                            sx_, sy_ = spk_xy[n_]
                            cr("line", X, Y, sx_, sy_, "-fill", col_, "-width", (1 + 2.5 * g) * q_, "-tags", "dyn")
                            d_ = 2 * q_
                            cr("oval", sx_ - d_, sy_ - d_, sx_ + d_, sy_ + d_, "-fill", col_, "-outline", "",
                               "-tags", "dyn")
                if gl:
                    self._glow(X, Y, min(2.6 * r, 60 * q_), c, peak, sid=key)
                self._ball(X, Y, r, c, sid=key)
                if prc is not None:
                    g0 = r + 2 * q_
                    cr("oval", X - g0, Y - g0, X + g0, Y + g0, "-outline", prc, "-width", lw(2), "-tags", "dyn")
                if s.get("solo"):
                    g1, g2 = r + 4 * q_, r + 8 * q_
                    cr("oval", X - g1, Y - g1, X + g1, Y + g1, "-outline", _hx(_R3_WHITE), "-width", lw(2),
                       "-tags", "dyn")
                    cr("oval", X - g2, Y - g2, X + g2, Y + g2, "-outline", PAL["ACC_H"], "-width", lw(1),
                       "-tags", "dyn")
                xr = X + r + 2 * q_
                if r >= 8 * q_:
                    cr("text", X, Y, "-text", s["label"], "-fill", PAL["DIS"] if dim else R3_C["num"],
                       "-font", "AD.CapB", "-tags", "dyn")
                else:
                    tw_, th_ = self._pill_wh(self.f_capb, s["label"])
                    b_ = (xr, Y - r - th_ / 2, xr + tw_, Y - r + th_ / 2)
                    self._pill(b_, s["label"], PAL["DIS"] if dim else PAL["TXT"])
                    xr = b_[2] + 2 * q_
                if s.get("cen"):
                    tw_, th_ = self._pill_wh(self.f_capb, "ц")
                    y_ = Y - r - 2 * q_
                    self._pill((xr, y_ - th_ / 2, xr + tw_, y_ + th_ / 2), "ц", _hx(_R3_WHITE),
                               fill=PAL["ACC_P"], ol=PAL["ACC_H"])
            items.append((Z, d_src))
            hinfo[key] = {"X": X, "Y": Y, "r": r, "shape": "obj", "text": f"Объект {s['label']}  {db_t(s['db'])}" +
                          (f"  · {s['note']}" if s.get("note") else "")}
        for _z, fn in sorted(items, key=lambda it: -it[0]):
            fn()
        for n_, g_ in spk_geo.items():
            st, b_ = g_["st"], g_["ext"] + (6 * q_ if g_["st"] == "sel" else 0)
            X, Y = g_["X"], g_["Y"]
            spk_box.append((X - b_, Y - b_, X + b_, Y + b_))
            if st == "off":
                col = C3["spk_lbl_off"]
            else:
                col = _R3_WHITE if st == "sel" else _mix(C3["spk_lbl"], C3["spk_warm_hi"], g_["t"])
                col = _mix(col, bg, 0.35 * fog(g_["Z"]))
            labels.append((R3_RU.get(n_, AV_BED_RU.get(n_, n_)), X, Y, b_, _hx(col)))
        self._labels(cv, labels, spk_box)
        self._hinfo = hinfo
        if self._hov is not None:
            self._hover_draw()
        now = _time.perf_counter()
        ms = (now - t_0) * 1000.0
        self.dyn_last_ms = ms
        if now - self._dyn_t > 0.25:
            self._dyn_ms = []
        self._dyn_t = now
        if now < self._lite_grace:
            return
        self._dyn_ms.append((now, ms))
        if now - self._dyn_ms[0][0] >= R3_LITE_SPAN and len(self._dyn_ms) >= 10:
            m_ = sum(v_ for _t, v_ in self._dyn_ms) / len(self._dyn_ms)
            self._dyn_ms = []
            if not self.lite:
                if m_ > self.lite_ms and now >= self._lite_block:
                    self._lite_on(f"кадр комнаты рисуется в среднем {m_:.0f} мс {R3_LITE_SPAN:.0f} с подряд",
                                  "slow", m_)
            elif self._lite_why == "slow":
                if m_ > 0.8 * self._lite_full_ms:
                    self._lite_block = now + self._lite_wait
                    self._lite_off(f"упрощённый кадр не быстрее: {m_:.0f} мс против {self._lite_full_ms:.0f}")
                elif now >= self._lite_retry and m_ < 0.5 * self.lite_ms:
                    self._lite_off(f"упрощённый кадр — {m_:.0f} мс, пробуем спрайты")

    def _hover(self, e):
        if self._drag:
            return
        k_ = self.pick(e.x, e.y)
        if k_ != self._hov:
            self._hov = k_
            self._hover_draw()

    def _hover_off(self):
        self._hov = None
        self.cv.delete("hov")

    def _hover_draw(self):
        cv = self.cv
        cv.delete("hov")
        h = self._hinfo.get(self._hov) if self._hov is not None else None
        if h is None:
            self._hov = None
            return
        q_ = self.px
        X, Y = h["X"], h["Y"]
        col = PAL["TXT_HEAD"]
        if h["shape"] == "obj":
            ex = ey = h["r"]
            g_ = h["r"] + 3 * q_
            self._cr("oval", X - g_, Y - g_, X + g_, Y + g_, "-outline", col, "-width", max(1, int(round(1.5 * q_))),
                     "-tags", "hov")
        else:
            ex, ey = h["hw"] + 2 * q_, h["hh"] + 2 * q_
            self._cr("oval" if h["shape"] == "top" else "rectangle", X - ex, Y - ey, X + ex, Y + ey, "-outline", col,
                     "-width", max(1, int(round(q_))), "-tags", "hov")
        tw, th = self._pill_wh(self.f_small, h["text"])
        x0, yc = X + ex + 6 * q_, Y - ey - 12 * q_
        if x0 + tw > self.w - 2 * q_:
            x0 = X - ex - 6 * q_ - tw
        x0 = max(2 * q_, min(self.w - 2 * q_ - tw, x0))
        yc = max(2 * q_ + th / 2, min(self.h - 2 * q_ - th / 2, yc))
        self._pill((x0, yc - th / 2, x0 + tw, yc + th / 2), h["text"], PAL["TXT"], f=self.f_small, fill=R3_C["tag"],
                   ol=PAL["BORDER"], tags="hov")
        cv.tag_raise("hov")


def r3_demo_data(dur=40.0):
    nf = int(dur / AV_FR)
    t = np.arange(nf) * AV_FR
    beds = ["L", "R", "C", "LFE", "Lss", "Rss", "Lrs", "Rrs", "Lts", "Rts"]
    nob = 11
    nch = len(beds) + nob
    names = beds + [str(i + 1) for i in range(nob)]
    kinds = ["bed"] * len(beds) + ["obj"] * nob
    P = np.full((nf, nch, 3), np.nan, np.float32)
    lev = np.full((nf, nch), -120.0, np.float32)
    rng = np.random.RandomState(7)
    for k, nm in enumerate(beds):
        P[:, k] = (0.0, 1.0, -0.15) if nm == "LFE" else BED_POS[nm]
        lev[:, k] = -34 + 10 * np.sin(t * (0.5 + 0.13 * k) + k) + rng.randn(nf) * 1.5
    lev[:, 2] = -22 + 6 * np.sin(t * 2.1)
    for j in range(nob):
        k = len(beds) + j
        w = 0.25 + 0.11 * j
        ph = j * 0.9
        if j == 0:
            P[:, k] = (0.0, 1.0, 0.0)
        elif j % 3 == 1:
            P[:, k, 0] = 0.85 * np.cos(t * w + ph); P[:, k, 1] = 0.85 * np.sin(t * w + ph)
            P[:, k, 2] = 0.75 + 0.25 * np.sin(t * w * 0.7)
        elif j % 3 == 2:
            P[:, k, 0] = 0.9 * np.sin(t * w * 0.6 + ph); P[:, k, 1] = 1.0 - 2.0 * ((t * w * 0.35 + ph) % 1.0)
            P[:, k, 2] = 0.5 + 0.45 * np.sin(t * w + ph)
        else:
            P[:, k, 0] = np.clip(1.3 * np.cos(t * w + ph), -1, 1); P[:, k, 1] = np.clip(1.3 * np.sin(t * w + ph), -1, 1)
            P[:, k, 2] = 0.12 + 0.1 * np.sin(t * 0.8 + ph)
        lev[:, k] = -30 + 12 * np.sin(t * (0.35 + 0.07 * j) + ph * 2) + rng.randn(nf)
    cen = np.zeros((nf, nch), bool)
    cen[:, 2] = True
    cen[:, len(beds)] = True
    nwin = max(1, int((dur - AV_WIN - AV_MAXLAG) / AV_STEP))
    sim = np.clip(rng.rand(nwin, nch).astype(np.float32) * 0.6, 0, 1)
    return {"names": names, "kinds": kinds, "nch": nch, "beds": len(beds), "nf": nf, "lev": lev, "pos": P,
            "cen": cen, "sim": sim, "lag": np.zeros((nwin, nch), np.float32), "dur": nf * AV_FR,
            "start": 0.0, "idx": -1, "master": None}
