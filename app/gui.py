# -*- coding: utf-8 -*-


UI_K = 1.0
UI_PX = 1.0
UI_PXK = 1.0
UI_PAD_H = 56 if IS_WIN else 76
UI_FIT_H = 800.0


def uipx(n):
    return int(round(n * UI_PX))


def ui_fit_screen(root, settings=None):
    import tkinter as tk
    global UI_K
    try:
        sw, sh = screen_primary(root)[2:]
    except Exception:
        return
    try:
        if settings is not None and not settings.get("ui_scale_146"):
            settings.pop("ui_scale", None)
            settings["ui_scale_146"] = True
            save_settings(settings)
    except Exception:
        pass
    sys_k, font_k = 1.0, 1.0
    if IS_WIN:
        try:
            sys_k = float(root.tk.call("tk", "scaling")) / (96.0 / 72.0)
            sys_k = 1.0 if sys_k < 1.15 else min(sys_k, 4.0)
        except Exception:
            sys_k = 1.0
    else:
        try:
            from tkinter import font as _tkfont
            sys_k = float(root.tk.call("tk", "scaling")) / (96.0 / 72.0)
            sys_k = 1.0 if sys_k < 1.15 else min(sys_k, 3.0)
            frac = _tkfont.Font(root=root, family="Segoe UI", size=-200).measure("0" * 10) / 2000.0
            font_k = max(0.88, min(1.0, 0.539 / frac)) if frac > 0 else 1.0
        except Exception:
            pass
    pad_h = UI_PAD_H
    k = 1.0
    ew, eh = sw / sys_k, sh / sys_k
    if eh < 900 or ew < 1240:
        k = max(0.7, min(1.0, (eh - pad_h) / UI_FIT_H, (ew - 16) / 1200.0))
    try:
        u = float((settings or {}).get("ui_scale") or 0)
        if 0.6 <= u <= 1.6:
            k = u
    except Exception:
        pass
    UI_K = k
    global UI_PX, UI_PXK
    UI_PX = UI_PXK = sys_k
    try:
        if IS_WIN:
            if abs(k - 1.0) > 1e-3:
                root.tk.call("tk", "scaling", float(root.tk.call("tk", "scaling")) * k)
        else:
            root.tk.call("tk", "scaling", (96.0 / 72.0) * sys_k * font_k * k)
    except Exception:
        pass
    if getattr(tk.Wm, "_adub_fit", False):
        return
    import re as _re
    g0, m0 = tk.Wm.wm_geometry, tk.Wm.wm_minsize
    PAD_W, PAD_H = int(8 * sys_k), int(UI_PAD_H * sys_k)

    def _geo(self, newGeometry=None):
        if not newGeometry:
            return g0(self, newGeometry)
        try:
            m = _re.fullmatch(r"\s*(?:(\d+)x(\d+))?([+-]-?\d+)?([+-]-?\d+)?\s*", str(newGeometry))
            if m:
                w, h, x, y = m.groups()
                X0, Y0, W_, H_ = screen_of(self)
                xi = yi = None
                if x is not None and y is not None:
                    cw = int(w) if w is not None else max(self.winfo_width(), self.winfo_reqwidth())
                    ch = int(h) if h is not None else max(self.winfo_height(), self.winfo_reqheight())
                    xi, yi = int(x.replace("+-", "-").lstrip("+") or 0), int(y.replace("+-", "-").lstrip("+") or 0)
                    mc_ = screen_at(self, xi + cw // 2, yi + ch // 2)
                    if (xi >= mc_[0] - 2 and yi >= mc_[1] - 2 and xi + min(cw, mc_[2]) <= mc_[0] + mc_[2] + 2
                            and yi + min(ch, mc_[3]) <= mc_[1] + mc_[3] + 2):
                        X0, Y0, W_, H_ = mc_
                    elif (len(screen_monitors(self)) > 1 and not self.winfo_ismapped()
                          and isinstance(self, tk.Tk)):
                        xi = X0 + (W_ - min(cw, W_ - PAD_W)) // 2
                if w is not None:
                    w = min(int(w), W_ - PAD_W)
                    h = min(int(h), H_ - PAD_H)
                out = f"{max(w, 100)}x{max(h, 80)}" if w is not None else ""
                if xi is not None:
                    cw = int(w) if w is not None else cw
                    ch = int(h) if h is not None else ch
                    xi = max(X0, min(xi, X0 + W_ - min(cw, W_ - PAD_W) - PAD_W))
                    yi = max(Y0, min(yi, Y0 + H_ - min(ch, H_ - PAD_H) - PAD_H))
                    out += f"+{xi}+{yi}"
                newGeometry = out or newGeometry
        except Exception:
            pass
        return g0(self, newGeometry)

    def _min(self, width=None, height=None):
        if width is None and height is None:
            return m0(self)
        try:
            W_, H_ = screen_of(self)[2:]
            width = min(int(width), W_ - PAD_W)
            height = min(int(height), H_ - PAD_H)
        except Exception:
            pass
        return m0(self, width, height)
    tk.Wm.wm_geometry = tk.Wm.geometry = _geo
    tk.Wm.wm_minsize = tk.Wm.minsize = _min
    tk.Wm._adub_fit = True
    ui_autoscroll_install()

    def _on_map(ev):
        w_ = ev.widget
        if not isinstance(w_, (tk.Tk, tk.Toplevel)):
            return
        try:
            if w_.wm_overrideredirect():
                return
            if not getattr(w_, "_adub_fitted", False):
                X0, Y0, W_, H_ = screen_of(w_)
                ww_, hh_ = w_.winfo_width(), w_.winfo_height()
                if ww_ > W_ - PAD_W or hh_ > H_ - PAD_H or w_.winfo_rooty() - Y0 + min(hh_, H_) > H_ - PAD_H + 30:
                    w_._adub_fitted = True
                    nw, nh = min(ww_, W_ - PAD_W), min(hh_, H_ - PAD_H)
                    g0(w_, f"{nw}x{nh}+{X0 + max(0, (W_ - nw) // 2)}+{Y0}")
            if not getattr(w_, "_adub_watch", False):
                w_._adub_watch = True
                w_.after(250, lambda: ui_autoscroll_check(w_))
        except Exception:
            pass
    try:
        root.bind_all("<Map>", _on_map, add="+")
    except Exception:
        pass


UI_CTRL = ("TButton", "Button", "TCheckbutton", "Checkbutton", "TRadiobutton", "Radiobutton", "TEntry", "Entry",
           "TCombobox", "Spinbox", "TSpinbox", "TMenubutton")
UI_OWN_WHEEL = ("Text", "Listbox", "Treeview", "Canvas", "TCombobox", "Spinbox", "TSpinbox", "TScale", "Scale")


def ui_autoscroll_install():
    import tkinter as tk
    if getattr(tk.Misc, "_adub_scroll", False):
        return
    tk.Misc._adub_scroll = True

    def redirect(orig):
        def f(self, cnf={}, **kw):
            try:
                inner = getattr(getattr(self, "master", None), "_adub_inner", None)
                if (inner is not None and self is not inner and not getattr(self, "_adub_bar", False)
                        and "in_" not in kw and "in" not in kw and not (isinstance(cnf, dict) and
                                                                      ("in" in cnf or "in_" in cnf))):
                    kw["in_"] = inner
            except Exception:
                pass
            return orig(self, cnf, **kw)
        return f
    for cls_, names in ((tk.Pack, ("pack_configure", "pack")), (tk.Grid, ("grid_configure", "grid")),
                        (tk.Place, ("place_configure", "place"))):
        fn = redirect(getattr(cls_, names[0]))
        for n_ in names:
            setattr(cls_, n_, fn)

    def redirect_cfg(orig):
        def f(self, index, cnf={}, **kw):
            inner = getattr(self, "_adub_inner", None)
            return orig(inner if inner is not None else self, index, cnf, **kw)
        return f
    c0, r0 = redirect_cfg(tk.Misc.grid_columnconfigure), redirect_cfg(tk.Misc.grid_rowconfigure)
    tk.Misc.grid_columnconfigure = tk.Misc.columnconfigure = c0
    tk.Misc.grid_rowconfigure = tk.Misc.rowconfigure = r0


def ui_cut_controls(top):
    import tkinter as tk
    try:
        bottom = top.winfo_rooty() + top.winfo_height()
        stack = [c for c in top.winfo_children() if not isinstance(c, (tk.Toplevel, tk.Menu))]
        while stack:
            w = stack.pop()
            if not w.winfo_manager():
                continue
            cls = w.winfo_class()
            if cls in UI_CTRL:
                if not w.winfo_ismapped():
                    if w.master.winfo_ismapped() and (w.winfo_manager() == "grid" or (
                            w.winfo_manager() == "pack" and w.pack_info().get("side") in ("top", "bottom"))):
                        return True
                elif w.winfo_height() < w.winfo_reqheight() - 2 or w.winfo_rooty() + w.winfo_height() > bottom + 1:
                    return True
            if cls in ("Canvas", "Text") or not w.winfo_ismapped():
                continue
            stack.extend(c for c in w.winfo_children() if not isinstance(c, (tk.Toplevel, tk.Menu)))
    except Exception:
        pass
    return False


UI_FLOW_NO = ("Text", "Treeview", "Listbox", "TNotebook", "TScrollbar", "Scrollbar", "TPanedwindow", "Panedwindow")


def ui_autoflow_scan(top):
    import tkinter as tk
    try:
        stack = [top]
        while stack:
            fr = stack.pop()
            kids = [c for c in fr.winfo_children() if not isinstance(c, (tk.Toplevel, tk.Menu))]
            if getattr(fr, "_adub_flow", None) is not None:
                ui_autoflow_layout(fr)
            elif fr is not top and fr.winfo_class() in ("Frame", "TFrame") and fr.winfo_ismapped():
                sl = fr.pack_slaves()
                if len(sl) >= 2 and len(sl) == len([c for c in kids if c.winfo_manager()]):
                    infos = [c.pack_info() for c in sl]
                    if (all(i_["side"] in ("left", "right") for i_ in infos)
                            and any(not c.winfo_ismapped() for c in sl)
                            and all(ui_flow_item_ok(c, i_) for c, i_ in zip(sl, infos))):
                        if getattr(fr, "_adub_flow_seen", False):
                            ui_autoflow_make(fr, sl, infos)
                        else:
                            fr._adub_flow_seen = True
                    else:
                        fr._adub_flow_seen = False
            for c in kids:
                if c.winfo_class() in ("Frame", "TFrame", "Labelframe", "TLabelframe", "Canvas", "TNotebook") \
                        and c.winfo_ismapped():
                    stack.append(c)
    except Exception:
        pass


def ui_flow_item_ok(c, info):
    cls = c.winfo_class()
    if cls in UI_FLOW_NO or c.winfo_reqheight() > 90:
        return False
    if cls == "Canvas":
        return c.winfo_reqwidth() <= 48
    if cls in ("Frame", "TFrame", "Labelframe", "TLabelframe"):
        if info.get("fill") in ("y", "both") and str(info.get("expand")) in ("1", "True"):
            return False
        return not any(k.winfo_class() in UI_FLOW_NO or k.winfo_class() in ("Canvas", "Frame", "TFrame")
                       and k.winfo_reqheight() > 60 for k in c.winfo_children())
    return True


def ui_autoflow_make(fr, sl, infos):
    def gaps(i_):
        p_ = i_.get("padx", 0)
        try:
            a_, b_ = (p_ if isinstance(p_, (tuple, list)) else (p_, p_))
            return int(str(a_).rstrip("p")), int(str(b_).rstrip("p"))
        except Exception:
            return 0, 0
    left = [(c, i_) for c, i_ in zip(sl, infos) if i_["side"] == "left"]
    right = [(c, i_) for c, i_ in zip(sl, infos) if i_["side"] == "right"][::-1]
    items = []
    for c, i_ in left + right:
        g0_, g1_ = gaps(i_)
        items.append({"w": c, "g0": g0_, "g1": g1_, "right": i_["side"] == "right",
                      "grow": str(i_.get("expand")) in ("1", "True") and i_.get("fill") in ("x", "both")})
    for c in sl:
        c.pack_forget()
    fr._adub_flow = items
    fr._adub_flow_key = None
    ui_autoflow_layout(fr)
    try:
        act_log("окно", f"строка «{' | '.join(str(c.cget('text'))[:14] for c in sl if 'text' in c.keys())[:90]}» — "
                        "перенос на вторую строку")
    except Exception:
        pass


def ui_autoflow_layout(fr):
    try:
        W = max(60, fr.winfo_width())
        px0 = py0 = px1 = py1 = 0
        try:
            if fr.winfo_class() == "TFrame":
                pd = [int(float(str(v_).rstrip("p"))) for v_ in fr.tk.splitlist(fr.cget("padding"))]
                if len(pd) == 1:
                    px0 = py0 = px1 = py1 = pd[0]
                elif len(pd) == 2:
                    px0, py0, px1, py1 = pd[0], pd[1], pd[0], pd[1]
                elif len(pd) == 3:
                    px0, py0, px1, py1 = pd[0], pd[1], pd[2], pd[1]
                elif len(pd) >= 4:
                    px0, py0, px1, py1 = pd[:4]
            else:
                px0 = px1 = int(fr.winfo_pixels(fr.cget("padx")))
                py0 = py1 = int(fr.winfo_pixels(fr.cget("pady")))
        except Exception:
            pass
        W_full, W = W, max(40, W - px0 - px1)
        items = [it for it in fr._adub_flow if it["w"].winfo_exists()]
        for it in items:
            w_ = it["w"]
            if w_.winfo_class() in ("Label", "TLabel") and w_.winfo_reqwidth() > W:
                try:
                    w_.configure(wraplength=max(40, W - 4))
                except Exception:
                    pass
        rows, cur, x = [], [], 0
        for n_, it in enumerate(items):
            ww = min(it["w"].winfo_reqwidth(), W)
            keep = bool(cur) and items[n_ - 1]["w"].winfo_reqwidth() <= 28 and \
                items[n_ - 1]["w"].winfo_class() in ("Frame", "Canvas", "TFrame")
            if cur and x + it["g0"] + ww > W and not keep:
                if cur[-1][0]["w"].winfo_reqwidth() <= 28 and cur[-1][0]["w"].winfo_class() in ("Frame", "Canvas", "TFrame") \
                        and len(cur) > 1:
                    last = cur.pop()
                    rows.append(cur)
                    cur, x = [(last[0], 0, last[2])], last[2] + last[0]["g1"]
                else:
                    rows.append(cur)
                    cur, x = [], 0
            x += it["g0"]
            cur.append((it, x, ww))
            x += ww + it["g1"]
        if cur:
            rows.append(cur)
        y, key = 0, []
        for r_ in rows:
            rh = max(it["w"].winfo_reqheight() for it, _x, _w in r_)
            used = r_[-1][1] + r_[-1][2]
            free = max(0, W - used)
            shift = 0
            for it, x_, ww in r_:
                if it["right"] and not shift:
                    shift = free
                grow = free if (it["grow"] and not shift) else 0
                if grow:
                    free = 0
                yy = y + (rh - it["w"].winfo_reqheight()) // 2
                key.append((x_ + shift, yy, ww + grow))
                it["w"].place(in_=fr, x=px0 + x_ + shift, y=py0 + yy, width=ww + grow)
                if grow:
                    shift += grow
            y += rh + 4
        key = (W, y, tuple(key))
        if key != fr._adub_flow_key:
            fr._adub_flow_key = key
            fr.configure(width=W_full, height=max(1, y - 4) + py0 + py1)
    except Exception:
        pass


def ui_autoscroll_check(top):
    import tkinter as tk
    try:
        if not top.winfo_exists():
            return
        if top.winfo_viewable():
            ui_autoflow_scan(top)
        if getattr(top, "_adub_inner", None) is None and isinstance(top, tk.Toplevel):
            if top.winfo_viewable() and ui_cut_controls(top):
                H_ = top.winfo_screenheight() - uipx(UI_PAD_H)
                h_ = top.winfo_height()
                nh = min(H_, top.winfo_reqheight())
                if nh > h_ + 2:
                    top.wm_geometry(f"{top.winfo_width()}x{nh}+{max(0, top.winfo_rootx())}+0")
                    top.after(200, lambda: ui_autoscroll_check(top))
                    return
                ui_autoscroll_make(top)
        top.after(500, lambda: ui_autoscroll_check(top))
    except Exception:
        pass


def ui_autoscroll_make(top):
    import tkinter as tk
    from tkinter import ttk
    packs = [(w, w.pack_info()) for w in top.pack_slaves()]
    grids = [(w, w.grid_info()) for w in top.grid_slaves()]
    places = [(w, w.place_info()) for w in top.place_slaves()]
    try:
        bg = top.cget("bg")
    except Exception:
        bg = "#262628"
    inner = tk.Frame(top, bg=bg, bd=0, highlightthickness=0)
    inner.lower()
    cols, rows = top.grid_size()
    try:
        for c in range(cols):
            tk.Grid.grid_columnconfigure(inner, c, **{k: v for k, v in (tk.Grid.grid_columnconfigure(top, c) or {}).items()
                                                      if v not in (None, "")})
        for r in range(rows):
            tk.Grid.grid_rowconfigure(inner, r, **{k: v for k, v in (tk.Grid.grid_rowconfigure(top, r) or {}).items()
                                                   if v not in (None, "")})
    except Exception:
        pass
    top._adub_inner = inner
    for w, info in packs:
        info.pop("in", None)
        w.pack_forget()
        w.pack(in_=inner, **info)
    for w, info in reversed(grids):
        info.pop("in", None)
        w.grid_forget()
        w.grid(in_=inner, **info)
    for w, info in places:
        info.pop("in", None)
        w.place_forget()
        w.place(in_=inner, **info)
    sb = ttk.Scrollbar(top, orient="vertical")
    sb._adub_bar = True
    st = {"off": 0, "on": False, "key": None}

    def layout(e=None):
        try:
            W, H = top.winfo_width(), top.winfo_height()
            rh = inner.winfo_reqheight()
            need = rh > H + 1
            sw = sb.winfo_reqwidth() if need else 0
            st["off"] = max(0, min(st["off"], rh - H)) if need else 0
            key = (W, H, rh, st["off"], need)
            if key == st["key"]:
                return
            st["key"] = key
            tk.Place.place_configure(inner, {}, x=0, y=-st["off"], width=max(1, W - sw), height=max(H, rh))
            if need:
                tk.Place.place_configure(sb, {}, relx=1.0, y=0, anchor="ne", relheight=1.0)
                sb.lift()
                sb.set(st["off"] / rh, (st["off"] + H) / rh)
            elif st["on"]:
                sb.place_forget()
            st["on"] = need
        except Exception:
            pass

    def scroll(*a):
        try:
            H, rh = top.winfo_height(), inner.winfo_reqheight()
            if a[0] == "moveto":
                st["off"] = int(float(a[1]) * rh)
            else:
                st["off"] += int(a[1]) * (H - 40 if a[2] == "pages" else 40)
            layout()
        except Exception:
            pass
    sb.configure(command=scroll)

    def wheel(e):
        try:
            if not st["on"] or str(e.widget.winfo_toplevel()) != str(top) or e.widget.winfo_class() in UI_OWN_WHEEL:
                return
            cv_ = e.widget.master
            while cv_ is not None and cv_ is not top:
                if cv_.winfo_class() in ("Canvas", "Text"):
                    return
                cv_ = cv_.master
        except Exception:
            return
        scroll("scroll", -2 if (getattr(e, "num", 0) == 4 or getattr(e, "delta", 0) > 0) else 2, "units")
    for sq_ in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
        top.bind_all(sq_, wheel, add="+")
    top.bind("<Configure>", lambda e: e.widget is top and layout(), add="+")

    def poll():
        try:
            if top.winfo_exists():
                layout()
                top.after(300, poll)
        except Exception:
            pass
    layout()
    poll()
    try:
        act_log("окно", f"«{win_name(top)}» выше экрана — включена прокрутка")
    except Exception:
        pass


def flow_row(parent, style="Card.TFrame", gap=6, rowgap=5):
    from tkinter import ttk
    fr = ttk.Frame(parent, style=style, height=1)
    fr._flow, fr._job, fr._last, fr._gap = [], None, None, gap

    def layout():
        fr._job = None
        try:
            if not fr.winfo_exists():
                return
            W = fr.winfo_width()
            if W <= 1:
                W = 10 ** 6
            units = []
            for w_, g_, keep in fr._flow:
                it = (w_, g_, w_.winfo_reqwidth())
                if keep and units:
                    units[-1].append(it)
                else:
                    units.append([it])
            rows, cur, x = [], [], 0
            for un in units:
                uw = sum(ww for _w, _g, ww in un) + sum(g_ for _w, g_, _ww in un[1:])
                if cur and x + un[0][1] + uw > W:
                    rows.append(cur)
                    cur, x = [], 0
                for i, (w_, g_, ww) in enumerate(un):
                    x += g_ if cur else 0
                    cur.append((w_, x, max(1, min(ww, W - x)) if W < 10 ** 6 else ww, ww))
                    x += ww
            if cur:
                rows.append(cur)
            y, key = 0, []
            for r_ in rows:
                rh = max(w_.winfo_reqheight() for w_, _x, _w, _r in r_)
                for w_, x_, ww, rq in r_:
                    yy = y + (rh - w_.winfo_reqheight()) // 2
                    key.append((str(w_), x_, yy, ww))
                    w_.place(x=x_, y=yy, width=ww if ww < rq else "")
                y += rh + rowgap
            H = max(1, y - rowgap)
            if (H, tuple(key)) != fr._last:
                fr._last = (H, tuple(key))
                fr.configure(height=H, width=max([ww for r_ in rows for _w, _x, ww, _r in r_] or [1]))
        except Exception:
            pass

    def later(e=None):
        if fr._job is None:
            try:
                fr._job = fr.after_idle(layout)
            except Exception:
                pass

    def add(w_, gap=None, keep=False):
        fr._flow.append((w_, fr._gap if gap is None else gap, keep))
        w_.bind("<Configure>", later, add="+")
        later()
        return w_
    fr.add = add
    fr.relayout = layout
    fr.bind("<Configure>", later, add="+")
    return fr


def scroll_body(win, bg, padding=14, style="Card.TFrame"):
    import tkinter as tk
    from tkinter import ttk
    bottom = ttk.Frame(win, style=style, padding=(padding, 0, padding, padding))
    bottom.pack(side="bottom", fill="x")
    outer = tk.Frame(win, bg=bg)
    outer.pack(side="top", fill="both", expand=True)
    cv = tk.Canvas(outer, bg=bg, highlightthickness=0, bd=0)
    sb = ttk.Scrollbar(outer, orient="vertical", command=cv.yview)
    cv.configure(yscrollcommand=sb.set)
    inner = ttk.Frame(cv, style=style, padding=padding)
    wid = cv.create_window(0, 0, window=inner, anchor="nw")
    cv.pack(side="left", fill="both", expand=True)
    st_ = {"sb": False}

    def _cfg(e=None):
        try:
            rw, rh = inner.winfo_reqwidth(), inner.winfo_reqheight()
            H = screen_of(win)[3] - UI_PAD_H - 30 - max(bottom.winfo_reqheight(), 40) - 10
            cv.configure(scrollregion=(0, 0, rw, rh), width=rw, height=max(120, min(rh, H)))
            need = rh > H
            if need != st_["sb"]:
                st_["sb"] = need
                if need:
                    sb.pack(side="right", fill="y")
                else:
                    sb.pack_forget()
        except Exception:
            pass
    inner.bind("<Configure>", _cfg, add="+")
    cv.bind("<Configure>", lambda e: cv.itemconfigure(wid, width=max(e.width, inner.winfo_reqwidth())), add="+")

    def _wheel(e):
        if not st_["sb"]:
            return
        try:
            if str(e.widget.winfo_toplevel()) != str(win):
                return
        except Exception:
            return
        n_ = -1 if (getattr(e, "num", 0) == 4 or getattr(e, "delta", 0) > 0) else 1
        try:
            cv.yview_scroll(n_ * 2, "units")
        except Exception:
            pass
    for sq_ in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
        win.bind_all(sq_, _wheel, add="+")
    return inner, bottom


def _ui_pad_sum(v):
    try:
        if isinstance(v, (tuple, list)):
            return sum(int(float(str(x))) for x in v)
        p_ = [int(float(x)) for x in str(v).replace("{", " ").replace("}", " ").split()]
        return (p_[0] * 2 if len(p_) == 1 else sum(p_[:2])) if p_ else 0
    except Exception:
        return 0


UI_AREA_NOWHEEL = ("Text", "Listbox", "Treeview", "TCombobox", "Spinbox", "TSpinbox", "TScale", "Scale")


def scroll_area(parent, bg, style="Card.TFrame", padding=0, on_req=None):
    import tkinter as tk
    from tkinter import ttk
    box = tk.Frame(parent, bg=bg, bd=0, highlightthickness=0)
    box.pack(fill="both", expand=True)
    box.grid_rowconfigure(0, weight=1)
    box.grid_columnconfigure(0, weight=1)
    cv = tk.Canvas(box, bg=bg, bd=0, highlightthickness=0, width=1, height=1, yscrollincrement=max(4, sp(20)),
                   takefocus=0)
    try:
        sb = ttk.Scrollbar(box, orient="vertical", command=cv.yview, style="Thin.Vertical.TScrollbar")
    except Exception:
        sb = ttk.Scrollbar(box, orient="vertical", command=cv.yview)
    cv.configure(yscrollcommand=sb.set)
    cv.grid(row=0, column=0, sticky="nsew")
    inner = ttk.Frame(cv, style=style, padding=padding)
    wid = cv.create_window(0, 0, window=inner, anchor="nw")
    st_ = {"box": box, "cv": cv, "sb": sb, "need": False, "job": None, "w": 0, "h": -1, "inner": inner,
           "again": False, "passes": 0, "settle": None, "rounds": 0, "bw": -1}
    inner._area = st_
    box._adub_area = st_

    def wrap_labels():
        n_ = 0
        stack = [inner]
        while stack:
            w_ = stack.pop()
            try:
                stack.extend(w_.winfo_children())
                if w_.winfo_class() not in ("TLabel", "Label") or w_.winfo_manager() != "grid" \
                        or w_.bind("<Configure>"):
                    continue
                s_ = str(w_.cget("wraplength")).strip()
                wl = int(float(s_)) if s_ else 0
                if wl <= 0:
                    continue
                gi = w_.grid_info()
                m_ = gi.get("in") or w_.master
                c0, r0 = int(gi.get("column", 0)), int(gi.get("row", 0))
                cs, rs = int(gi.get("columnspan", 1)), int(gi.get("rowspan", 1))
                if not any(int(float(str(m_.grid_columnconfigure(c_).get("weight", 0) or 0))) > 0
                           for c_ in range(c0, c0 + cs)):
                    continue
                bb = m_.grid_bbox(c0, r0, c0 + cs - 1, r0 + rs - 1)
                if not bb or bb[2] <= 1:
                    continue
                avail = bb[2] - _ui_pad_sum(gi.get("padx", 0)) - sp(4)
                if avail >= sp(60) and abs(avail - wl) > 2:
                    w_.configure(wraplength=avail)
                    n_ += 1
            except Exception:
                pass
        return n_

    FIT_PASSES, FIT_ROUNDS = 10, 4

    def arm_settle():
        try:
            if st_["settle"] is not None:
                cv.after_cancel(st_["settle"])
                st_["settle"] = None
            if st_["rounds"] < FIT_ROUNDS:
                st_["settle"] = cv.after(80, settle)
        except Exception:
            pass

    def new_box():
        try:
            bw = box.winfo_width()
        except Exception:
            bw = -1
        if bw != st_["bw"]:
            st_["bw"] = bw
            st_["rounds"] = st_["passes"] = 0

    def settle():
        st_["settle"] = None
        st_["rounds"] += 1
        st_["passes"] = 0
        later()

    def fit():
        st_["job"] = None
        again_, st_["again"] = st_["again"], False
        try:
            if not cv.winfo_exists():
                return
            W, H = cv.winfo_width(), cv.winfo_height()
            if W > 1 and W != st_["w"]:
                st_["w"] = W
                new_box()
                cv.itemconfigure(wid, width=W)
            n_wrap = wrap_labels()
            rh = inner.winfo_reqheight()
            need = H > 1 and rh > H + 1
            cv.configure(scrollregion=(0, 0, max(W, 1), max(rh, H, 1)))
            if need != st_["need"]:
                st_["need"] = need
                if need:
                    sb.grid(row=0, column=1, sticky="ns")
                else:
                    sb.grid_remove()
                    cv.yview_moveto(0)
            if rh != st_["h"]:
                st_["h"] = rh
                if on_req is not None:
                    on_req()
            if (n_wrap or again_) and st_["passes"] < FIT_PASSES:
                st_["passes"] += 1
                if st_["job"] is None:
                    later()
                if n_wrap:
                    arm_settle()
        except Exception:
            pass

    def later(e=None):
        if st_["job"] is None:
            try:
                st_["job"] = cv.after_idle(fit)
            except Exception:
                pass
        else:
            st_["again"] = True

    def cv_conf(e):
        try:
            if e.width > 1 and e.width != st_["w"]:
                st_["w"] = e.width
                cv.itemconfigure(wid, width=e.width)
                new_box()
                arm_settle()
        except Exception:
            pass
        later()
    cv.bind("<Configure>", cv_conf, add="+")
    inner.bind("<Configure>", later, add="+")
    st_["fit"] = later

    top = parent.winfo_toplevel()
    if getattr(top, "_adub_areas", None) is None:
        top._adub_areas = []
        acc = {"d": 0}

        def wheel(e, d45=0, force=False):
            try:
                if int(getattr(e, "state", 0) or 0) & 0x1:
                    return None
                if d45 and not force and getattr(top._root(), "_adub_wheel45", False):
                    return None
                w0 = e.widget
                if isinstance(w0, str) or (not force and w0.winfo_class() in UI_AREA_NOWHEEL):
                    return None
                w_ = top.winfo_containing(*top.winfo_pointerxy()) or w0
                areas = {str(a_["box"]): a_ for a_ in top._adub_areas}
                while w_ is not None and str(w_) not in areas:
                    w_ = w_.master
                if w_ is None:
                    return None
                a_ = areas[str(w_)]
                if not a_["need"]:
                    return None
                acc["d"] += (120 * d45) if d45 else int(getattr(e, "delta", 0) or 0)
                n_ = int(acc["d"] / 40)
                if n_:
                    acc["d"] -= n_ * 40
                    a_["cv"].yview_scroll(-n_, "units")
            except Exception:
                pass
            return None
        top.bind("<MouseWheel>", wheel, add="+")
        top.bind("<Button-4>", lambda e: wheel(e, 1), add="+")
        top.bind("<Button-5>", lambda e: wheel(e, -1), add="+")
        top._adub_wheel = wheel
        root_ = top._root()
        if not getattr(root_, "_adub_cb_wheel", False):
            root_._adub_cb_wheel = True

            def cb_wheel(e, d45):
                try:
                    f_ = getattr(e.widget.winfo_toplevel(), "_adub_wheel", None)
                    if f_ is not None:
                        f_(e, d45, True)
                except Exception:
                    pass
                return "break"
            root_.bind_class("TCombobox", "<MouseWheel>", lambda e: cb_wheel(e, 0))
            root_.bind_class("TCombobox", "<Button-4>", lambda e: cb_wheel(e, 1))
            root_.bind_class("TCombobox", "<Button-5>", lambda e: cb_wheel(e, -1))

        def focus_in(e):
            try:
                w_ = e.widget
                if isinstance(w_, str) or w_.winfo_class() in ("Tk", "Toplevel"):
                    return
                areas = {str(a_["box"]): a_ for a_ in top._adub_areas}
                m_ = w_
                while m_ is not None and str(m_) not in areas:
                    m_ = m_.master
                if m_ is None:
                    return
                a_ = areas[str(m_)]
                if not a_["need"]:
                    return
                cv_, in_ = a_["cv"], a_["inner"]
                y_ = w_.winfo_rooty() - in_.winfo_rooty()
                h_ = w_.winfo_height()
                t_ = cv_.canvasy(0)
                H_ = cv_.winfo_height()
                rh_ = max(1, in_.winfo_height())
                if y_ < t_ or y_ + h_ > t_ + H_:
                    cv_.yview_moveto(max(0, y_ - sp(8)) / float(rh_))
            except Exception:
                pass
        top.bind("<FocusIn>", focus_in, add="+")
    top._adub_areas.append(st_)
    return inner


class UiSplit:

    def __init__(self, parent, orient="horizontal", min_a=None, min_b=None, default=None, frac=None,
                 on_change=None, thick=None, bg=None, grip=None, hot=None):
        import tkinter as tk
        from tkinter import ttk
        self.hor = orient == "horizontal"
        self.T = max(4, thick or sp(8))
        self.bg, self.grip, self.hot = bg or PAL["BG"], grip or "#5a5a60", hot or PAL["ACC_H"]
        self.min_a, self.min_b, self.default, self.on_change = min_a, min_b, default, on_change
        self.frac = frac if isinstance(frac, (int, float)) and 0.0 < frac < 1.0 else None
        self.pos, self.tot, self.drag, self.over, self.solo = None, None, None, False, False
        self.box = tk.Frame(parent, bg=self.bg, bd=0, highlightthickness=0)
        self.a = ttk.Frame(self.box)
        self.b = ttk.Frame(self.box)
        self.sash = tk.Canvas(self.box, bg=self.bg, bd=0, highlightthickness=0, width=self.T, height=self.T,
                              takefocus=0, cursor="sb_h_double_arrow" if self.hor else "sb_v_double_arrow")
        self.sash._adub_split = self
        self.box._adub_split = self
        self.box.bind("<Configure>", lambda e: self.layout(), add="+")
        self.sash.bind("<Configure>", lambda e: self.draw(), add="+")
        self.sash.bind("<Enter>", lambda e: self._hover(True), add="+")
        self.sash.bind("<Leave>", lambda e: self._hover(False), add="+")
        self.sash.bind("<ButtonPress-1>", self._press)
        self.sash.bind("<B1-Motion>", self._motion)
        self.sash.bind("<ButtonRelease-1>", self._release)
        self.sash.bind("<Double-Button-1>", self.reset)

    @staticmethod
    def _call(f_, dflt):
        try:
            v_ = f_() if f_ is not None else None
            return dflt if v_ is None else int(v_)
        except Exception:
            return dflt

    def total(self):
        return self.box.winfo_width() if self.hor else self.box.winfo_height()

    def limits(self, total):
        room = max(0, total - self.T)
        ma, mb = max(0, self._call(self.min_a, 0)), max(0, self._call(self.min_b, 0))
        if ma + mb > room:
            ma = int(room * ma / float(ma + mb)) if ma + mb > 0 else room // 2
            return ma, ma
        return ma, room - mb

    def want(self, total):
        room = max(1, total - self.T)
        if self.frac is not None:
            return int(round(self.frac * room))
        return self._call(self.default, room // 2)

    def layout(self, force=False):
        try:
            total = self.total()
            if total <= 1 or self.solo:
                return
            lo, hi = self.limits(total)
            pos = max(lo, min(hi, self.want(total)))
            if not force and pos == self.pos and total == self.tot:
                return
            self.place(pos, total)
        except Exception:
            pass

    def refresh(self):
        if self.frac is None and self.drag is None:
            self.layout()

    def place(self, pos, total):
        self.pos, self.tot = pos, total
        T, rest = self.T, max(1, total - pos - self.T)
        if self.hor:
            self.a.place(x=0, y=0, width=max(1, pos), relheight=1.0)
            self.sash.place(x=pos, y=0, width=T, relheight=1.0)
            self.b.place(x=pos + T, y=0, width=rest, relheight=1.0)
        else:
            self.a.place(x=0, y=0, height=max(1, pos), relwidth=1.0)
            self.sash.place(x=0, y=pos, height=T, relwidth=1.0)
            self.b.place(x=0, y=pos + T, height=rest, relwidth=1.0)

    def only_a(self):
        self.solo = True
        for w_ in (self.sash, self.b, self.a):
            w_.place_forget()
        self.a.place(x=0, y=0, relwidth=1.0, relheight=1.0)

    def draw(self):
        c_ = self.sash
        try:
            c_.delete("all")
            w, h = c_.winfo_width(), c_.winfo_height()
            if w <= 1 or h <= 1:
                return
            hot = self.over or self.drag is not None
            col = self.hot if hot else self.grip
            if hot:
                lw = max(2, sp(2))
                if self.hor:
                    c_.create_rectangle(w // 2 - lw // 2, 0, w // 2 - lw // 2 + lw - 1, h, fill=col, outline=col)
                else:
                    c_.create_rectangle(0, h // 2 - lw // 2, w, h // 2 - lw // 2 + lw - 1, fill=col, outline=col)
            r, gap = max(1.5, sp(3) / 2.0), max(4, sp(6))
            for k in (-1, 0, 1):
                x, y = (w / 2.0, h / 2.0 + k * gap) if self.hor else (w / 2.0 + k * gap, h / 2.0)
                c_.create_oval(x - r, y - r, x + r, y + r, fill=col, outline=col)
        except Exception:
            pass

    def _hover(self, on):
        self.over = on
        self.draw()

    def _press(self, e):
        if self.solo or self.pos is None:
            return "break"
        self.drag = (e.x_root if self.hor else e.y_root, self.pos)
        self.draw()
        return "break"

    def _motion(self, e):
        if self.drag is None:
            return "break"
        try:
            total = self.total()
            p0, s0 = self.drag
            lo, hi = self.limits(total)
            pos = max(lo, min(hi, s0 + (e.x_root if self.hor else e.y_root) - p0))
            self.frac = pos / float(max(1, total - self.T))
            if pos != self.pos or total != self.tot:
                self.place(pos, total)
        except Exception:
            pass
        return "break"

    def _release(self, e):
        was = self.drag is not None
        self.drag = None
        try:
            self.over = str(self.sash.winfo_containing(e.x_root, e.y_root)) == str(self.sash)
        except Exception:
            self.over = False
        self.draw()
        if was and self.on_change is not None:
            try:
                self.on_change(self)
            except Exception:
                pass
        return "break"

    def reset(self, e=None):
        self.drag = None
        self.frac = None
        self.layout(force=True)
        self.draw()
        if self.on_change is not None:
            try:
                self.on_change(self)
            except Exception:
                pass
        return "break"


def main_gui(argv):
    import shutil
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox

    global TEST_MODE, SETTINGS
    startup_stage("старт главного окна")
    startup_watch()
    if "--test" in (argv or []):
        argv = [a_ for a_ in argv if a_ != "--test"]
        TEST_MODE = True
        main_set = SETTINGS
        SETTINGS = os.path.join(HERE, "settings_test.json")
        if not os.path.exists(SETTINGS) and os.path.exists(main_set):
            try:
                shutil.copyfile(main_set, SETTINGS)
            except Exception:
                pass
    settings = load_settings()
    if settings.get("modal_hold"):
        modal_hold_settle(settings)
    if TEST_MODE:
        settings.update(ai_by_obj=False, ai_full_models=[], ai_spot_models=[], ai_ru2=False)
    for k_ in ("duck_side_exp", "side_replace", "keep_en_fx", "echo_fix"):
        settings.pop(k_, None)
    settings.update(forced_plus=False, ai_echo=False)
    settings.pop("ai_center", None)
    if AI_BETA:
        settings.update(ai_by_obj=True)
        if not beta_ok(settings.get("ai_main_model")):
            settings["ai_main_model"] = AI_BETA_MODELS[0]
        for k_ in ("ai_full_models", "ai_spot_models"):
            if k_ in settings:
                settings[k_] = [m for m in settings.get(k_) or [] if beta_ok(m)]
        if settings.get("ai_ru2_model") not in AI_BETA_MODELS:
            settings["ai_ru2"] = False
        try:
            save_settings(settings)
        except Exception:
            pass
    if not settings.get("auto_level_off_135"):
        settings.update(auto_level=False, auto_level_off_135=True)
    save_settings(settings)
    warned_once = set()
    startup_stage("настройки прочитаны")
    win_scale_pct = win_dpi_setup(settings)
    root = tk.Tk()
    startup_stage("Tk запущен")
    root.title("" if not TEST_MODE else "Проба: сэмпл, Kim, прослушка")
    fix_clipboard_keys(root)
    app_icon(root)
    install_error_log(root, "главное_окно")
    root.withdraw()
    ui_fit_screen(root, settings)
    if IS_WIN:
        try:
            act_log("окно", f"масштаб Windows {win_scale_pct or '?'} %, "
                            + ("чёткий текст (без масштаба)" if settings.get("ui_sharp") else "окна масштабирует Windows")
                            + f"; экран для программы {root.winfo_screenwidth()}×{root.winfo_screenheight()}, "
                              f"размер окон {round(UI_K * 100)} %")
        except Exception:
            pass

    def ui_zoom(d_):
        try:
            base_ = float(settings.get("ui_scale") or 0)
        except Exception:
            base_ = 0.0
        if not 0.6 <= base_ <= 1.6:
            base_ = UI_K
        if d_ == 0:
            k_ = 1.0
        else:
            n_ = base_ / abs(d_)
            n_ = (math.floor(n_ + 1e-6) + 1) if d_ > 0 else (math.ceil(n_ - 1e-6) - 1)
            k_ = max(0.6, min(1.6, round(n_ * abs(d_), 2)))
        settings["ui_scale"] = k_ if d_ != 0 else None
        if d_ == 0:
            settings.pop("ui_scale", None)
        save_settings(settings)
        try:
            messagebox.showinfo("Масштаб окон", (f"Масштаб окон: {round(k_ * 100)}\u00a0%. " if d_ else
                                                 "Масштаб окон: по размеру экрана. ")
                                + "Изменение вступит в силу после перезапуска программы.", parent=root)
        except Exception:
            pass
    for sq_, d_ in (("<Control-minus>", -0.05), ("<Control-KP_Subtract>", -0.05), ("<Control-equal>", 0.05),
                    ("<Control-plus>", 0.05), ("<Control-KP_Add>", 0.05), ("<Control-0>", 0)):
        root.bind_all(sq_, lambda e, d_=d_: ui_zoom(d_), add="+")
    root.geometry(f"{uipx(1200)}x{uipx(860)}")
    root.minsize(uipx(1040), uipx(720))

    BG, PANEL, HEAD, FIELD, BORDER = PAL["BG"], PAL["PANEL"], PAL["HEAD"], PAL["FIELD"], PAL["BORDER"]
    TXT, MUT, ACC, ACC_H = PAL["TXT"], PAL["MUT"], PAL["ACC"], PAL["ACC_H"]
    OKC, WARNC, ERRC = PAL["OK"], PAL["WARN"], PAL["ERR"]
    CARD = PANEL
    LOGBG = PAL["LOG_BG"]
    root.configure(bg=BG)
    st = theme_apply(root)
    base_font = "AD.Body"

    state = {"info": None, "tracks": [], "source": None, "pipe": None, "ru_src": None, "ru_tracks": [],
             "en_src": None, "en_tracks": [], "en_info": None}
    q = queue.Queue()

    import tkinter.font as tkfont
    TIP_HOOK = UI_TIP_HOOK
    Btn = ui_btn_class()
    section = ui_section

    #@include gui_server.py   — где считать ИИ: список мест, свой сервер (до шапки: выбор места — в ней)

    EGG_URL = "https://youtu.be/dQw4w9WgXcQ"
    EGG_ONCE = {"done": False}
    EGG_WATCH = 150

    def egg_log(msg):
        act_log("окно", "пасхалка: " + msg)

    def egg_reap(p_):
        try:
            threading.Thread(target=p_.wait, daemon=True, name="пасхалка-ждёт").start()
        except Exception:
            pass

    def egg_open():
        url_ = EGG_URL
        if IS_WIN:
            ok_ = open_system(url_)
            egg_log("браузер открыт" if ok_ else "браузер системы не открылся")
            if ok_:
                return
        box_ = (["distrobox-host-exec"] if not IS_WIN and os.path.exists("/run/.containerenv")
                and shutil.which("distrobox-host-exec") else [])
        steam_ = box_ + ["steam", "steam://openurl/" + url_] if box_ or (not IS_WIN and shutil.which("steam")) else None
        game_ = os.environ.get("XDG_CURRENT_DESKTOP", "").lower() == "gamescope" or bool(os.environ.get("SteamGamepadUI"))
        cands_ = [] if IS_WIN else (([steam_] if game_ and steam_ else []) + ([box_ + ["xdg-open", url_]] if box_ else [])
                                    + ([["xdg-open", url_]] if shutil.which("xdg-open") else []))
        if not IS_WIN and not shutil.which("xdg-open") and not box_:
            egg_log("xdg-open не найден")

        def try_(c_):
            nm_ = " ".join(c_[:-1])
            try:
                with tempfile.TemporaryFile() as e_:
                    p_ = subprocess.Popen(c_, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=e_)
                    try:
                        rc_ = p_.wait(timeout=8)
                    except subprocess.TimeoutExpired:
                        egg_log(f"{nm_} работает 8 с — браузер, видимо, открыт")
                        egg_reap(p_)
                        return True
                    e_.seek(0)
                    t_ = " ".join(e_.read()[-300:].decode("utf-8", "replace").split())
            except Exception as ex:
                egg_log(f"{nm_} не запустился — {str(ex)[:200]}")
                return False
            egg_log(f"браузер открыт: {nm_}" if rc_ == 0 else f"{nm_} — ошибка, код {rc_}" + (f": {t_}" if t_ else ""))
            return rc_ == 0
        for c_ in cands_:
            if try_(c_):
                return
        try:
            import webbrowser
            ok_ = bool(webbrowser.open(url_))
        except Exception as ex:
            ok_ = False
            egg_log(f"webbrowser: ошибка — {str(ex)[:200]}")
        egg_log("браузер открыт: webbrowser" if ok_ else "webbrowser: браузер не нашёлся")
        if ok_ or (steam_ and steam_ not in cands_ and try_(steam_)):
            return
        egg_log("видео открыть нечем: нет ни mpv с yt-dlp, ни браузера")

    def egg_bind(lbl):
        st_ = {"n": 0, "job": None, "cnt": None, "wait": False}

        def off(_e=None):
            if st_["job"]:
                try:
                    lbl.after_cancel(st_["job"])
                except Exception:
                    pass
            st_["n"], st_["job"], st_["wait"] = 0, None, False
            if st_["cnt"] is not None:
                try:
                    st_["cnt"].destroy()
                except Exception:
                    pass
                st_["cnt"] = None

        def mark(text):
            if st_["cnt"] is None:
                try:
                    dy_ = -tkfont.nametofont("AD.Title").metrics("descent")
                except Exception:
                    dy_ = 0
                st_["cnt"] = ttk.Label(lbl.master, style="Sub.TLabel", font="AD.Small", padding=0, takefocus=0)
                st_["cnt"].place(in_=lbl, relx=1.0, rely=1.0, y=dy_, anchor="ne")
            st_["cnt"].configure(text=text)

        def click(_e=None):
            if EGG_ONCE["done"] or st_["wait"]:
                return
            n_ = st_["n"] + 1
            if n_ >= 10:
                off()
                if EGG_URL:
                    EGG_ONCE["done"] = True
                    try:
                        lbl.configure(cursor="")
                    except Exception:
                        pass
                    egg_log("10 щелчков по версии")
                    play()
                return
            if st_["job"]:
                lbl.after_cancel(st_["job"])
            st_["n"], st_["job"] = n_, lbl.after(3000, off)
            if n_ >= 2:
                mark(f"{n_}/10")

        def browser(why):
            egg_log(f"{why} — открываю в браузере")
            threading.Thread(target=egg_open, daemon=True, name="браузер").start()

        def play():
            try:
                mpv_ = find_mpv()
                cmd_ = [mpv_] if mpv_ else mpv_flatpak()
            except Exception as ex:
                mpv_ = cmd_ = None
                egg_log(f"поиск mpv не удался — {str(ex)[:200]}")
            if not cmd_:
                browser("mpv не найден (ни в программе, ни в системе, ни из Flathub)")
                return
            if not mpv_:
                egg_log(f"mpv из Flathub ({' '.join(cmd_)}) — сначала с его собственным yt-dlp")
                run(cmd_, None, lambda why_: own(cmd_, why_))
                return
            yd_ = egg_ytdlp(mpv_)
            egg_log(f"mpv: {mpv_}; yt-dlp: {yd_ or 'не найден'}")
            if not yd_:
                own(cmd_, "")
            elif yd_ == ytdlp_own():
                run(cmd_, yd_, browser)
            else:
                run(cmd_, yd_, lambda why_: own(cmd_, why_))

        def egg_ytdlp(mpv_):
            exe_ = YTDLP_NAME
            yd_ = [x_ for x_ in (os.path.join(os.path.dirname(mpv_), exe_), os.path.join(MPV_DIR, exe_))
                   if os.path.isfile(x_)]
            return yd_[0] if yd_ else shutil.which("yt-dlp")

        def own(cmd_, why_):
            if why_:
                egg_log(f"{why_} — пробую свой yt-dlp ({MPV_DIR})")
            yd_ = ytdlp_own()
            if yd_:
                run(cmd_, yd_, browser)
            elif ytdlp_autofetch(settings, force=True, own=True):
                egg_log("жду загрузку yt-dlp (до 60 с)")
                st_["wait"] = True
                mark("…")
                wait(cmd_)
            else:
                browser("yt-dlp скачать не удалось")

        def wait(cmd_, k_=0):
            if not st_["wait"]:
                return
            yd_ = ytdlp_own()
            if yd_ or not ytdlp_fetching() or k_ >= 240:
                off()
                if yd_:
                    egg_log(f"yt-dlp скачан: {yd_}")
                    run(cmd_, yd_, browser)
                else:
                    browser("yt-dlp " + ("не скачался" if k_ < 240 else "не скачался за 60 с"))
                return
            try:
                lbl.after(250, wait, cmd_, k_ + 1)
            except Exception:
                pass

        def run(cmd_, yd_, fail):
            args_ = cmd_ + ["--force-window=yes", "--ytdl=yes", f"--title={APP}"] + \
                ([f"--script-opts=ytdl_hook-ytdl_path={yd_}"] if yd_ else []) + [EGG_URL]
            egg_log("запуск: " + subprocess.list2cmdline(args_))
            try:
                err_ = tempfile.TemporaryFile()
            except Exception:
                err_ = subprocess.DEVNULL
            try:
                pr_ = subprocess.Popen(args_, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=err_,
                                       creationflags=NOWIN)
            except Exception as ex:
                fail(f"mpv не запустился — {str(ex)[:200]}")
                return
            t0_ = time.time()

            def tail_():
                try:
                    err_.seek(0)
                    ls_ = [x_.strip() for x_ in err_.read()[-600:].decode("utf-8", "replace").splitlines() if x_.strip()]
                    return " | ".join(ls_[-3:])
                except Exception:
                    return ""

            def done_():
                try:
                    err_.close()
                except Exception:
                    pass

            def watch(k_=0):
                rc_ = pr_.poll()
                if rc_ is not None:
                    msg_ = f"mpv закрылся через {time.time() - t0_:.1f} с, код {rc_}"
                    t_ = tail_() if rc_ else ""
                    done_()
                    if rc_:
                        fail(msg_ + (f" ({t_})" if t_ else ""))
                    else:
                        egg_log(msg_)
                elif k_ < EGG_WATCH:
                    try:
                        root.after(200, watch, k_ + 1)
                    except Exception:
                        done_()
                        egg_reap(pr_)
                else:
                    egg_log(f"mpv работает {EGG_WATCH // 5} с — видео открылось")
                    done_()
                    egg_reap(pr_)
            root.after(200, watch)

        lbl.configure(cursor="hand2")
        lbl.bind("<Button-1>", click, add="+")
        lbl.bind("<Destroy>", off, add="+")
        return lbl

    top = ttk.Frame(root, padding=(sp(16), sp(12), sp(16), sp(8)))
    top.pack(fill="x")
    logo_l = ttk.Label(top, text="◆ ", style="Logo.TLabel")
    logo_l.pack(side="left")
    egg_bind(ttk.Label(top, text=f"{APP} {VERSION_LABEL}", style="Title.TLabel")).pack(side="left")
    shut_var = tk.BooleanVar(value=False)
    main_where, main_where_cb, b_where = where_selector(
        top, root, {"server"}, "окно",
        tip_text="Где модель Kim размечает речь фильма. Свой сервер — сервер с видеокартой NVIDIA по SSH: туда уходит "
                 "звук без видео, оттуда приходит разметка, дальше фильм обрабатывается здесь.")

    def maybe_shutdown(var, parent, fail=""):
        if not var.get():
            return False
        w, fr_, bar_ = dlg_make(parent, "Выключение компьютера")
        try:
            w.wm_transient("")
        except Exception:
            pass
        w.attributes("-topmost", True)
        left = {"n": 60}
        msg = tk.StringVar()
        ttk.Label(fr_, text="Обработка остановлена" if fail else "Обработка завершена", style="H1.TLabel").pack(anchor="w")
        if fail:
            dlg_wrap(ttk.Label(fr_, text=fail[:600], style="Card.TLabel", wraplength=sp(460), justify="left")).pack(
                fill="x", anchor="w", pady=(sp(8), 0))
        ttk.Label(fr_, textvariable=msg, style="Card.TLabel").pack(anchor="w", pady=(sp(8), 0))

        def cancel_():
            left["n"] = -1
            var.set(False)
            w.destroy()
        b_no = bar_.add(Btn(bar_, text="Отменить выключение", kind="primary", command=cancel_), right=True)
        b_no._tip = "Отменить выключение компьютера."
        dlg_keys(w, ok=cancel_, cancel=cancel_)
        w.protocol("WM_DELETE_WINDOW", cancel_)

        def tick():
            if left["n"] < 0 or not w.winfo_exists():
                return
            if left["n"] == 0:
                msg.set("Компьютер выключается…")
                w.update_idletasks()
                why_ = power_off()
                if why_:
                    cancel_()
                    messagebox.showwarning("Выключение компьютера", "Работа закончена, но выключить компьютер не "
                                           f"удалось: {why_.rstrip(chr(46))}.\n\nВыключите его сами.", parent=parent)
                return
            msg.set(f"Компьютер выключится через {left['n']}\u00a0с.")
            left["n"] -= 1
            w.after(1000, tick)
        tick()
        dlg_show(w, parent, focus=b_no)
        return True
    bar = ttk.Frame(top)
    bar.pack(side="right", before=logo_l)

    bottom = ttk.Frame(root, style="Head.TFrame", padding=(sp(16), sp(8)))
    bottom.pack(side="bottom", fill="x")
    b_start = Btn(bottom, text="Старт", icon="play", kind="primary", state="disabled")
    b_resume = Btn(bottom, text="Продолжить", icon="play", state="disabled")
    b_cancel = Btn(bottom, text="Остановить", state="disabled")
    b_reset = Btn(bottom, text="Начать заново", kind="danger", state="disabled")
    b_main = Btn(bottom, text="Старт", icon="play", kind="primary", state="disabled", width=13)
    b_replan = Btn(bottom, text="Поправить план ИИ", state="disabled")
    b_replan.pack(side="right", padx=(sp(8), 0))
    b_main.pack(side="right", padx=(sp(8), 0))
    ttk.Checkbutton(bottom, text="Выключить компьютер по окончании", variable=shut_var,
                    style="Bar.TCheckbutton").pack(side="right", padx=(sp(8), sp(8)))
    MAIN_MODE = {"m": None}
    pcol = ttk.Frame(bottom, style="Head.TFrame")
    pcol.pack(side="left", fill="x", expand=True, padx=(0, sp(16)))
    pb = ttk.Progressbar(pcol, mode="determinate", maximum=1000)
    pb.pack(fill="x", pady=(sp(4), sp(4)))
    prow2 = ttk.Frame(pcol, style="Head.TFrame")
    prow2.pack(fill="x")
    status_var = tk.StringVar(value="")
    ttk.Label(prow2, textvariable=status_var, style="Bar.TLabel").pack(side="left")
    pb_var = tk.StringVar()
    ttk.Label(prow2, textvariable=pb_var, style="Bar.TLabel").pack(side="right")

    main = ttk.Frame(root, padding=(sp(16), 0, sp(16), sp(12)))
    main.pack(fill="both", expand=True)

    def pane_frac(key):
        try:
            v_ = float(settings.get(key))
            return v_ if 0.0 < v_ < 1.0 else None
        except Exception:
            return None

    def panes_save(split_):
        key_ = "pane_h" if split_ is hsplit else "pane_v"
        try:
            if split_.frac is None:
                settings.pop(key_, None)
            else:
                settings[key_] = round(split_.frac, 4)
            save_settings(settings)
        except Exception:
            pass

    def pane_row_w(cb_w):
        return (LBL_W + GAP + cb_w + GAP + b_en_file.winfo_reqwidth() + sp(4) + b_en_play.winfo_reqwidth()
                + 2 * sp(12) + sp(UI_SB_THIN) + sp(4))

    def pane_min_w():
        try:
            chk_ = [c_.winfo_reqwidth() for c_ in opt.winfo_children() if c_.winfo_class() == "TCheckbutton"]
            return max(pane_row_w(sp(120)), max(chk_ or [0]) + 2 * sp(12) + sp(UI_SB_THIN) + sp(4))
        except Exception:
            return sp(440)

    def pane_nat_w():
        try:
            w_ = max(pane_min_w(), pane_row_w(en_cb.winfo_reqwidth()))
            room_ = hsplit.total() - hsplit.T
            return min(w_, int(room_ * 0.6)) if room_ > 1 else w_
        except Exception:
            return sp(560)

    def pane_min_h(hd_):
        try:
            return hd_.winfo_reqheight() + sp(12) + 2 * (b_open.winfo_reqheight() + sp(8))
        except Exception:
            return sp(130)

    def pane_nat_h():
        try:
            return top_hd.winfo_reqheight() + card.winfo_reqheight()
        except Exception:
            return None

    hsplit = UiSplit(main, "horizontal", min_a=pane_min_w, min_b=lambda: sp(340), default=pane_nat_w,
                     frac=pane_frac("pane_h"), on_change=panes_save)
    hsplit.box.pack(fill="both", expand=True)
    left, right = hsplit.a, hsplit.b
    vsplit = UiSplit(left, "vertical", min_a=lambda: pane_min_h(top_hd), min_b=lambda: pane_min_h(opt_hd),
                     default=pane_nat_h, frac=pane_frac("pane_v"), on_change=panes_save)
    vsplit.box.pack(fill="both", expand=True)
    left_top, left_bot = vsplit.a, vsplit.b
    root._adub_splits = {"h": hsplit, "v": vsplit}

    def panes_natural():
        try:
            w_ = max(pane_min_w(), pane_row_w(en_cb.winfo_reqwidth()))
            h_ = (pane_nat_h() or 0) + vsplit.T + pane_min_h(opt_hd)
            hsplit.box.configure(width=w_ + hsplit.T + max(sp(260), right.winfo_reqwidth()),
                                 height=max(h_, right.winfo_reqheight()))
        except Exception:
            pass
    LBL_W = ui_label_width(["Фильм", "Оригинал", "Озвучка", "Дорожки в фильме", "Субтитры", "Главы и обложка",
                            "Замена речи", "TrueHD без Atmos", "Громкость речи", "Рабочая папка"], w=root)
    GAP = sp(8)
    top_box, top_hd = section(left_top, "Фильм и дорожки", pad=0, fill="both", expand=True, pady=0)
    card = scroll_area(top_box, PANEL, padding=sp(12), on_req=lambda: vsplit.refresh())
    card.columnconfigure(0, minsize=LBL_W)
    card.columnconfigure(1, weight=1)
    ttk.Label(card, text="Фильм", style="Field.TLabel").grid(row=0, column=0, sticky="nw")
    src_var = tk.StringVar(value="Откройте фильм или перетащите файл на значок программы")
    src_l = ttk.Label(card, textvariable=src_var, style="Card.TLabel", wraplength=sp(400))
    src_l.grid(row=0, column=1, columnspan=3, sticky="ew", padx=(GAP, 0))
    src_l.bind("<Configure>", lambda e: src_l.configure(wraplength=max(sp(120), e.width - sp(4))), add="+")
    info_var = tk.StringVar()
    ttk.Label(card, textvariable=info_var, style="Muted.TLabel").grid(row=1, column=1, columnspan=3, sticky="w",
                                                                      padx=(GAP, 0))
    btns = flow_row(card, gap=sp(8), rowgap=sp(8))
    btns.grid(row=2, column=1, columnspan=3, sticky="ew", padx=(GAP, 0), pady=(sp(8), 0))
    b_open = Btn(btns, text="Открыть фильм…")
    btns.add(b_open)
    b_info = Btn(btns, text="Информация о файле", state="disabled")
    btns.add(b_info)
    b_sample = Btn(btns, text="Сэмпл", state="disabled")
    btns.add(b_sample)
    b_amap = Btn(btns, text="Карта Atmos")
    btns.add(b_amap)
    b_cmp = Btn(btns, text="Сравнить дорожки")
    btns.add(b_cmp)
    b_tinfo = Btn(btns, text="Информация о дорожке")
    btns.add(b_tinfo)
    b_join = Btn(btns, text="Объединить фрагменты")
    btns.add(b_join)
    b_torr = Btn(btns, text="Фрагмент из торрента")
    btns.add(b_torr)
    ttk.Separator(card).grid(row=3, column=0, columnspan=4, sticky="ew", pady=sp(12))
    ttk.Label(card, text="Оригинал", style="Field.TLabel").grid(row=4, column=0, sticky="w")
    en_cb = ttk.Combobox(card, state="readonly", width=40)
    en_cb.grid(row=4, column=1, sticky="ew", padx=GAP, pady=(0, sp(4)))
    b_en_file = Btn(card, text="Файл…")
    b_en_file.grid(row=4, column=2, sticky="e", pady=(0, sp(4)))
    b_en_play = Btn(card, text="", icon="play", width=1)
    b_en_play.grid(row=4, column=3, sticky="e", padx=(sp(4), 0), pady=(0, sp(4)))
    ttk.Label(card, text="Озвучка", style="Field.TLabel").grid(row=5, column=0, sticky="w")
    ru_cb = ttk.Combobox(card, state="readonly", width=40)
    ru_cb.grid(row=5, column=1, sticky="ew", padx=GAP, pady=(sp(4), 0))
    b_ru_file = Btn(card, text="Файл…")
    b_ru_file.grid(row=5, column=2, sticky="e", pady=(sp(4), 0))
    b_ru_play = Btn(card, text="", icon="play", width=1)
    b_ru_play.grid(row=5, column=3, sticky="e", padx=(sp(4), 0), pady=(sp(4), 0))
    hint_var = tk.StringVar()
    hint_l = ttk.Label(card, textvariable=hint_var, style="Muted.TLabel", wraplength=sp(440))
    hint_l.grid(row=6, column=1, columnspan=3, sticky="ew", padx=(GAP, 0))
    hint_l.bind("<Configure>", lambda e: hint_l.configure(wraplength=max(sp(120), e.width - sp(4))), add="+")

    opt_box, opt_hd = section(left_bot, "Параметры", pad=0, fill="both", expand=True, pady=0)
    opt = scroll_area(opt_box, PANEL, padding=sp(12))
    keep_var = tk.BooleanVar(value=settings.get("keep_all", True))
    clean_var = tk.BooleanVar(value=settings.get("cleanup", True))
    qa_var = tk.BooleanVar(value=settings.get("qa", True))
    trk_fr = ttk.Frame(opt, style="Card.TFrame")
    trk_fr.grid(row=0, column=0, columnspan=3, sticky="ew")
    trk_fr.columnconfigure(0, minsize=LBL_W)
    trk_fr.columnconfigure(1, weight=1)
    trk_sum = tk.StringVar(value="—")
    ttk.Label(trk_fr, text="Дорожки в фильме", style="Field.TLabel").grid(row=0, column=0, sticky="w")
    ttk.Label(trk_fr, textvariable=trk_sum, style="Muted.TLabel", wraplength=sp(330)).grid(row=0, column=1, sticky="w",
                                                                                          padx=GAP)
    b_keep = Btn(trk_fr, text="Выбрать…", state="disabled", command=lambda: tracks_dialog())
    b_keep.grid(row=0, column=2, sticky="e")
    ttk.Label(trk_fr, text="Субтитры", style="Field.TLabel").grid(row=1, column=0, sticky="w", pady=(sp(8), 0))
    subs_var = tk.StringVar(value="—")
    ttk.Label(trk_fr, textvariable=subs_var, style="Muted.TLabel", wraplength=sp(330)).grid(row=1, column=1, sticky="w",
                                                                                           padx=GAP, pady=(sp(8), 0))
    b_subs = Btn(trk_fr, text="Настроить…", state="disabled")
    b_subs.grid(row=1, column=2, sticky="e", pady=(sp(8), 0))
    ttk.Label(trk_fr, text="Главы и обложка", style="Field.TLabel").grid(row=2, column=0, sticky="w", pady=(sp(8), 0))
    extras_var = tk.StringVar(value="—")
    ttk.Label(trk_fr, textvariable=extras_var, style="Muted.TLabel", wraplength=sp(330)).grid(row=2, column=1, sticky="w",
                                                                                             padx=GAP, pady=(sp(8), 0))
    b_extras = Btn(trk_fr, text="Настроить…", state="disabled", command=lambda: extras_dialog())
    b_extras.grid(row=2, column=2, sticky="e", pady=(sp(8), 0))

    def extras_summary():
        ex = state.get("extras") or {}
        fi = state.get("film_extras") or {}
        ch = {"film": (f"главы из фильма ({fi.get('chapters', 0)})" if fi.get("chapters") else "глав в фильме нет"),
              "file": "главы из файла " + os.path.basename(ex.get("chapters_file") or ""),
              "none": "без глав"}[ex.get("chapters", "film")]
        cv = {"film": ("обложка из фильма" if fi.get("cover") else "обложки в фильме нет"),
              "file": "обложка " + os.path.basename(ex.get("cover_file") or ""),
              "none": "без обложки"}[ex.get("cover", "film")]
        extras_var.set(ch + ";  " + cv)

    def extras_dialog():
        if not state.get("source"):
            return
        ex = dict(state.get("extras") or {"chapters": "film", "cover": "film"})
        fi = state.get("film_extras") or {}
        d, f_, bar_ = dlg_make(root, "Главы и обложка")
        ch_v = tk.StringVar(value=ex.get("chapters", "film"))
        cv_v = tk.StringVar(value=ex.get("cover", "film"))
        files = {"chapters_file": tk.StringVar(value=ex.get("chapters_file") or ""),
                 "cover_file": tk.StringVar(value=ex.get("cover_file") or "")}

        def block(title, var, film_txt, none_txt, key, types, what):
            ttk.Label(f_, text=title, style="H.TLabel").pack(anchor="w", pady=(sp(8), sp(4)))
            ttk.Radiobutton(f_, text=film_txt, variable=var, value="film").pack(anchor="w")
            row_ = ttk.Frame(f_, style="Card.TFrame"); row_.pack(fill="x", pady=sp(2))
            row_.columnconfigure(1, weight=1)
            ttk.Radiobutton(row_, text="из файла:", variable=var, value="file").grid(row=0, column=0, sticky="w")
            dlg_wrap(ttk.Label(row_, textvariable=files[key], style="Muted.TLabel", wraplength=sp(320))).grid(
                row=0, column=1, sticky="ew", padx=sp(8))

            def pick():
                p_ = filedialog.askopenfilename(parent=d, title=what, filetypes=types,
                                                initialdir=os.path.dirname(state.get("source") or "") or None)
                if p_:
                    files[key].set(os.path.normpath(p_)); var.set("file")
            tip(Btn(row_, text="Выбрать…", command=pick), f"{what}: выбрать свой файл.").grid(row=0, column=2,
                                                                                            sticky="e")
            ttk.Radiobutton(f_, text=none_txt, variable=var, value="none").pack(anchor="w")
        block("Главы", ch_v, f"из фильма ({fi.get('chapters', 0)})" if fi.get("chapters") else "из фильма (в нём глав нет)",
              "без глав", "chapters_file", CHAPTER_TYPES, "Главы (.xml Matroska, .txt OGM или файл с главами)")
        block("Обложка", cv_v, "из фильма" + ("" if fi.get("cover") else " (в нём обложки нет)"), "без обложки",
              "cover_file", COVER_TYPES, "Обложка (.jpg или .png)")
        dlg_wrap(ttk.Label(f_, text="Шрифты и другие вложения фильма остаются как есть.", style="Muted.TLabel",
                          wraplength=sp(440))).pack(fill="x", anchor="w", pady=(sp(12), 0))

        def ok_():
            new = {"chapters": ch_v.get(), "cover": cv_v.get(),
                   "chapters_file": files["chapters_file"].get(), "cover_file": files["cover_file"].get()}
            for k_, f_k in (("chapters", "chapters_file"), ("cover", "cover_file")):
                if new[k_] == "file" and not (new[f_k] and os.path.exists(new[f_k])):
                    messagebox.showwarning("Главы и обложка", "Выберите файл.", parent=d); return
            state["extras"] = new
            extras_summary()
            d.destroy()
        bar_.add(Btn(bar_, text="Отмена", command=d.destroy), right=True)
        bar_.add(Btn(bar_, text="Готово", kind="primary", command=ok_), right=True)
        dlg_keys(d, ok=ok_, cancel=d.destroy)
        dlg_show(d, root, grab=True)

    def same_src(x):
        return os.path.abspath(x or "") == os.path.abspath(state.get("source") or "")

    def other_tracks():
        if not state.get("info"):
            return []
        skip = {t_["index"] for t_, src_ in ((selected_en(), state.get("en_src")), (selected_ru(), state.get("ru_src")))
                if t_ and same_src(src_)}
        return [t for t in audio_tracks(state["info"]) if t["index"] not in skip]

    def kept_others():
        if not keep_var.get():
            return []
        sel = state.get("keep_sel")
        return [t["index"] for t in other_tracks() if sel is None or t["index"] in sel]

    def keep_summary():
        e_, r_ = selected_en(), selected_ru()
        if not (e_ or r_):
            trk_sum.set("—"); b_keep.configure(state="disabled"); return
        b_keep.configure(state="normal")
        parts, size = [], 0
        if e_ and r_:
            parts.append("новая русская")
            if add_en_var.get():
                parts.append("оригинал"); size += e_.get("bytes") or 0
            if add_ru_var.get():
                parts.append("исходная озвучка"); size += r_.get("bytes") or 0
        else:
            one_ = e_ or r_
            parts.append(one_["label"][:40])
            if add_en_var.get():
                parts.append("она же без приглушения")
        ko = kept_others()
        if ko:
            parts.append(f"ещё {len(ko)} из {len(other_tracks())}")
            size += sum(t.get("bytes") or 0 for t in other_tracks() if t["index"] in ko)
        ef_ = state.get("ext_files") or []
        if ef_:
            parts.append(f"сторонних файлов {len(ef_)}")
            for x in ef_:
                try: size += os.path.getsize(x)
                except Exception: pass
        trk_sum.set(" + ".join(parts) + (f" (добавленные ≈ {fmt_size(size)})" if size else ""))

    def ext_dub_args(t_):
        mk_ = tools_map().get("mkvmerge")
        if not mk_:
            return None
        aud_ = [x["index"] for x in (t_.get("_info") or {}).get("streams", []) if x.get("codec_type") == "audio"]
        tr_ = [x for x in ext_file_tracks(mk_, t_["src"]) if x["type"] == "audio"]
        if t_["index"] not in aud_ or len(tr_) <= aud_.index(t_["index"]):
            return None
        tid = tr_[aud_.index(t_["index"])]["id"]
        return ["--no-video", "--no-subtitles", "--no-chapters", "--no-attachments", "--no-global-tags", "--no-buttons",
                "--audio-tracks", str(tid), "--default-track-flag", f"{tid}:0", t_["src"]]

    SHOW_VOICE_BTN = False

    def pick_tracks_dialog(parent, e_, r_, en_src, ru_src, src, others, changes, a_en, a_ru, keep_on, sel, on_ok,
                           title="Дорожки в фильме", ext=None, order=None, meta=None):
        same_ = lambda x: os.path.abspath(x or "") == os.path.abspath(src or "")
        two = bool(e_ and r_)
        mkv_ = tools_map().get("mkvmerge")
        items = []

        def add(key, text, role, size, enabled, val, lang="und"):
            items.append({"key": key, "text": text, "role": role, "size": size, "enabled": enabled,
                          "var": tk.BooleanVar(value=val), "lang0": lang or "und"})
        if two:
            add("new", "Новая русская дорожка", "результат", None, False, True, "rus")
        elif changes:
            add("new", "Изменённая дорожка", "результат", None, False, True, (e_ or r_ or {}).get("lang"))
        for t_, src_, key, role in ((e_, en_src, "en", "оригинал как есть"), (r_, ru_src, "ru", "озвучка как есть")):
            if not t_:
                continue
            if two:
                lbl = ("" if same_(src_) else f"[{os.path.basename(src_ or '')}]  ") + t_["label"]
                add(key, lbl, role, t_.get("bytes"), True, a_en.get() if key == "en" else a_ru.get(),
                    t_.get("lang") or ("eng" if key == "en" else "rus"))
            else:
                add("en", t_["label"], "как есть" if changes else "основная дорожка", t_.get("bytes"), changes,
                    a_en.get() if changes else True, t_.get("lang"))
        for t in others:
            add(t["index"], t["label"], "дорожка фильма", t.get("bytes"), True,
                keep_on and (sel is None or t["index"] in sel), t.get("lang"))
        lbl_cache = {}

        def ext_item(path_, on_=True):
            if path_ not in lbl_cache:
                lbl_cache[path_] = ext_file_label(mkv_, path_, kind="audio") if mkv_ else f"[{os.path.basename(path_)}]"
            try:
                sz_ = os.path.getsize(path_)
            except Exception:
                sz_ = 0
            lg_ = "und"
            try:
                lg_ = next((t["lang"] for t in ext_file_tracks(mkv_, path_) if t["type"] == "audio"), "und") \
                    if mkv_ else "und"
            except Exception:
                pass
            add("ext:" + path_, lbl_cache[path_], "файл", sz_, True, on_, lg_)
        for p_ in ext or []:
            ext_item(p_)
        if order:
            pos = {k: n for n, k in enumerate(order)}
            dflt = {id(it): n for n, it in enumerate(items)}
            items.sort(key=lambda it: pos.get(it["key"], len(pos) + dflt[id(it)]))

        meta_ = meta if meta is not None else {}
        langs_ = {str(k): v for k, v in (meta_.get("lang") or {}).items()}
        for it in items:
            it["lang"] = tk.StringVar(value=langs_.get(str(it["key"]), it["lang0"]))
        d0_ = meta_.get("default")
        if d0_ is None or not any(str(it["key"]) == str(d0_) for it in items):
            d0_ = items[0]["key"] if items else ""
        def_v = tk.StringVar(value=str(d0_))

        d, f_, bar_ = dlg_make(parent, "Дорожки готового фильма")
        ttk.Label(f_, text=title, style="H1.TLabel").pack(anchor="w")
        dlg_wrap(ttk.Label(f_, text=("Новая русская дорожка будет всегда. " if two else "") +
                          "Отмеченные дорожки добавляются без изменений; чем больше дорожек, тем больше файл. ▲▼ — "
                          "порядок дорожек в готовом фильме (сверху вниз). «Главная» — дорожка, которая включится при "
                          "открытии фильма; язык — как дорожка будет подписана в плеере.", style="Muted.TLabel",
                          wraplength=sp(640), justify="left")).pack(fill="x", anchor="w", pady=(sp(4), sp(8)))
        lst = ttk.Frame(f_, style="Card.TFrame")
        lst.pack(fill="x")
        lst.columnconfigure(1, weight=1)

        def render():
            for w_ in lst.winfo_children():
                w_.destroy()
            for n_, it in enumerate(items):
                cb = ttk.Checkbutton(lst, variable=it["var"])
                cb.grid(row=n_, column=0, sticky="w", pady=sp(2))
                cb._tip = "Добавить эту дорожку в готовый фильм."
                nm_ = dlg_wrap(ttk.Label(lst, text=it["text"][:80], style="Card.TLabel", wraplength=sp(300)),
                              minw=sp(80))
                nm_.grid(row=n_, column=1, sticky="ew", pady=sp(2))
                if not it["enabled"]:
                    cb.configure(state="disabled")
                    nm_.configure(foreground=PAL["DIS"])
                else:
                    nm_.bind("<Button-1>", lambda e, v_=it["var"]: v_.set(not v_.get()), add="+")
                sz_ = it["size"]
                ttk.Label(lst, text=it["role"] + ((" · " + fmt_size(sz_)) if sz_ else ""),
                          style="Muted.TLabel").grid(row=n_, column=2, sticky="w", padx=(sp(12), sp(8)))
                ttk.Radiobutton(lst, text="главная", variable=def_v, value=str(it["key"])).grid(row=n_, column=3,
                                                                                               sticky="w")
                if "lang" not in it:
                    it["lang"] = tk.StringVar(value=langs_.get(str(it["key"]), it["lang0"]))
                ttk.Combobox(lst, textvariable=it["lang"], values=TRACK_LANGS, width=5).grid(row=n_, column=4,
                                                                                             padx=(sp(8), sp(8)))
                b_up = tip(Btn(lst, text="", icon="up", command=lambda n_=n_: move(n_, -1)),
                           "Выше в списке дорожек фильма.")
                b_up.grid(row=n_, column=5, padx=(0, sp(4)))
                b_dn = tip(Btn(lst, text="", icon="down", command=lambda n_=n_: move(n_, 1)),
                           "Ниже в списке дорожек фильма.")
                b_dn.grid(row=n_, column=6)
                if n_ == 0:
                    b_up.configure(state="disabled")
                if n_ == len(items) - 1:
                    b_dn.configure(state="disabled")

        def move(n_, dn):
            m_ = n_ + dn
            if 0 <= m_ < len(items):
                items[n_], items[m_] = items[m_], items[n_]
                render()
        render()

        if ext is not None:
            def ext_add():
                fs = filedialog.askopenfilenames(parent=d, title="Дополнительная звуковая дорожка",
                                                 filetypes=EXT_FILE_TYPES,
                                                 initialdir=os.path.dirname(src or "") or None)
                for p_ in fs or ():
                    p_ = os.path.normpath(p_)
                    if any(it["key"] == "ext:" + p_ for it in items):
                        continue
                    if mkv_ and not any(t["type"] == "audio" for t in ext_file_tracks(mkv_, p_)):
                        messagebox.showwarning("Дополнительная звуковая дорожка", "В файле нет звука (субтитры "
                                               "добавляются в окне «Субтитры»):\n" + p_, parent=d)
                        continue
                    ext_item(p_)
                render()
            Btn(f_, text="Добавить звук из файла… (другой дубляж, комментарий…)",
                command=ext_add).pack(anchor="w", pady=(sp(8), 0))
        bar_.add(Btn(bar_, text="Все", command=lambda: [it["var"].set(True) for it in items if it["enabled"]]))
        bar_.add(Btn(bar_, text="Ничего", command=lambda: [it["var"].set(False) for it in items if it["enabled"]]))

        def ok_():
            by = {it["key"]: it for it in items}
            dk_ = def_v.get()
            dit = next((it for it in items if str(it["key"]) == dk_), None)
            if dit is not None and not dit["var"].get():
                messagebox.showwarning("Дорожки готового фильма", "Главная дорожка не отмечена. Отметьте её или "
                                       "сделайте главной другую дорожку.", parent=d)
                return
            meta_["default"] = dk_ if dit is not None else None
            meta_["lang"] = {str(it["key"]): it["lang"].get().strip().lower() for it in items if "lang" in it
                             and it["lang"].get().strip() and it["lang"].get().strip().lower() != it["lang0"]}
            if "en" in by and by["en"]["enabled"]:
                a_en.set(by["en"]["var"].get())
            if "ru" in by and by["ru"]["enabled"]:
                a_ru.set(by["ru"]["var"].get())
            if ext is not None:
                ext[:] = [it["key"][4:] for it in items
                          if isinstance(it["key"], str) and it["key"].startswith("ext:") and it["var"].get()]
            if order is not None:
                order[:] = [it["key"] for it in items
                            if not (isinstance(it["key"], str) and it["key"].startswith("ext:") and not it["var"].get())]
            d.destroy()
            on_ok([it["key"] for it in items if isinstance(it["key"], int) and it["var"].get()])
        bar_.add(Btn(bar_, text="Отмена", command=d.destroy), right=True)
        bar_.add(Btn(bar_, text="Готово", kind="primary", command=ok_), right=True)
        dlg_keys(d, ok=ok_, cancel=d.destroy)
        dlg_show(d, parent, minw=sp(640), grab=True)
        d.focus_force()

    def tracks_dialog():
        e_, r_ = selected_en(), selected_ru()
        if not (e_ or r_):
            return
        one_ = e_ or r_
        changes = False
        def ok_(keep):
            state["keep_sel"] = keep
            keep_var.set(bool(keep))
            keep_summary(); update_space()
        state.setdefault("ext_files", [])
        pick_tracks_dialog(root, e_, r_, state.get("en_src"), state.get("ru_src"), state.get("source"),
                           other_tracks(), changes, add_en_var, add_ru_var, keep_var.get(), state.get("keep_sel"), ok_,
                           ext=state["ext_files"], order=state.setdefault("track_order", []),
                           meta=state.setdefault("track_meta", {}))

    ttk.Checkbutton(opt, text="Проверить результат", variable=qa_var).grid(row=4, column=0, columnspan=3, sticky="w",
                                                                         pady=sp(2))
    add_en_var, add_ru_var = tk.BooleanVar(value=False), tk.BooleanVar(value=False)
    plus_var = tk.BooleanVar(value=settings.get("forced_plus", False))
    subs_edit_var = tk.BooleanVar(value=settings.get("subs_edit", True))
    plus_fr = ttk.Frame(opt, style="Card.TFrame")
    ttk.Checkbutton(plus_fr, text="Добавить субтитры на иностранную речь без перевода (комментатор, песни, ТВ) "
                                  "(экспериментальная функция)",
                    variable=plus_var, command=lambda: (refresh_start(), upd_edit())).pack(anchor="w")
    cb_edit = ttk.Checkbutton(plus_fr, text="Показать найденные субтитры для правки перед сборкой "
                                            "(иначе — добавить как есть)", variable=subs_edit_var)
    cb_edit.pack(anchor="w", padx=(22, 0))
    def upd_edit():
        cb_edit.configure(state="normal" if plus_var.get() else "disabled")
    upd_edit()
    #@include gui_models.py   — окно «Модели ИИ»
    _ai_inst = any(bandit_ready(m) for m in BANDIT_MODELS if not AI_BETA or m in AI_BETA_MODELS)
    aicen_var = tk.BooleanVar(value=bool(settings.get("ai_center", _ai_inst)) and _ai_inst)
    aiecho_var = tk.BooleanVar(value=bool(settings.get("ai_echo", False)) and not aicen_var.get())

    def ai_need(var, parent=None):
        if var.get() and not any(bandit_ready(m) for m in BANDIT_MODELS if not AI_BETA or m in AI_BETA_MODELS):
            var.set(False)
            if messagebox.askyesno("Модели ИИ", "Для этого нужны модели ИИ (около 6\u00a0ГБ, устанавливаются один "
                                                "раз). Открыть окно «Инструменты», чтобы установить их?",
                                   parent=parent or root):
                tools_dialog()
            return False
        return True

    m_row = ttk.Frame(opt, style="Card.TFrame")
    m_row.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(sp(8), 0))
    m_row.columnconfigure(0, minsize=LBL_W)
    m_row.columnconfigure(1, weight=1)
    models_lbl = tk.StringVar(value=models_summary())

    def models_changed():
        models_lbl.set(models_summary())
        try:
            voice_sum.set(voice_text()); refresh_start(); reset_steps()
        except Exception:
            pass
    ttk.Label(m_row, text="Замена речи", style="Field.TLabel").grid(row=0, column=0, sticky="w")
    ttk.Label(m_row, textvariable=models_lbl, style="Muted.TLabel", wraplength=sp(330)).grid(row=0, column=1, sticky="w",
                                                                                            padx=GAP)
    b_models = Btn(m_row, text="Настроить…", command=lambda: models_window(root, models_changed))
    b_models.grid(row=0, column=2, sticky="e")
    thd_var = tk.BooleanVar(value=settings.get("thd_ffmpeg", True))
    THD_FFMPEG["on"] = thd_var.get()

    thd_dme_var = tk.BooleanVar(value=settings.get("thd_dme", False))
    THD_FFMPEG["dme"] = thd_dme_var.get()

    def thd_toggle():
        THD_FFMPEG["on"] = thd_var.get()
        THD_FFMPEG["dme"] = thd_dme_var.get()
        settings["thd_ffmpeg"] = thd_var.get(); settings["thd_dme"] = thd_dme_var.get(); save_settings(settings)
        try: thd_state()
        except Exception: pass
        try: refresh_start()
        except Exception: pass

    def thd_state():
        def ok_of(e_):
            return bool(e_ and e_.get("codec") == "truehd" and not e_.get("atmos"))
        try:
            e_ = selected_en()
        except Exception:
            e_ = None
        ok_ = ok_of(e_)
        try:
            thd_sum.set(thd_text() if (ok_ or not e_) else "Не применяется: оригинал — не TrueHD без Atmos")
            if THD_W["cb"] is not None:
                if THD_W.get("en"):
                    e_ = THD_W["en"]()
                    ok_ = ok_of(e_)
                THD_W["cb"].configure(state="normal" if ok_ else "disabled")
                THD_W["dme"].configure(state="normal" if (ok_ and thd_var.get() and e_.get("channels") in (6, 8))
                                       else "disabled")
        except Exception:
            pass
    thd_fr = ttk.Frame(opt, style="Card.TFrame")
    thd_fr.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(sp(8), 0))
    thd_fr.columnconfigure(0, minsize=LBL_W)
    thd_fr.columnconfigure(1, weight=1)
    thd_sum = tk.StringVar()
    ttk.Label(thd_fr, text="TrueHD без Atmos", style="Field.TLabel").grid(row=0, column=0, sticky="w")
    ttk.Label(thd_fr, textvariable=thd_sum, style="Muted.TLabel", wraplength=sp(330)).grid(row=0, column=1, sticky="w",
                                                                                          padx=GAP)
    ttk.Separator(opt).grid(row=3, column=0, columnspan=3, sticky="ew", pady=(sp(12), sp(8)))
    b_thd = Btn(thd_fr, text="Настроить…", command=lambda: thd_dialog(root))
    b_thd.grid(row=0, column=2, sticky="e")
    THD_W = {"cb": None, "dme": None, "en": None}

    def thd_text():
        if not thd_var.get():
            return "Результат: Dolby Digital Plus"
        return "Результат: TrueHD без потерь" + (" (Dolby Media Encoder)" if thd_dme_var.get() else " (ffmpeg)")

    def thd_dialog(parent, on_ok=None, en_fn=None):
        d, f_, bar_ = dlg_make(parent, "TrueHD без Atmos")
        ttk.Label(f_, text="Оригинал Dolby TrueHD без Atmos", style="H1.TLabel").pack(anchor="w")
        dlg_wrap(ttk.Label(f_, text="Действует, только если оригинал — Dolby TrueHD 5.1 или 7.1 без Atmos. У Atmos свой "
                                   "путь — Dolby Media Encoder.", style="Muted.TLabel", wraplength=sp(480),
                          justify="left")).pack(fill="x", anchor="w", pady=(sp(4), sp(8)))
        THD_W["cb"] = dlg_check(f_, "Результат тоже TrueHD (кодировщик ffmpeg, без потерь); выключено — "
                                   "Dolby Digital Plus", thd_var, command=thd_toggle)
        THD_W["cb"].box.pack(fill="x", anchor="w")
        THD_W["dme"] = dlg_check(f_, "Кодировать TrueHD через Dolby Media Encoder: надёжнее для саундбаров "
                                    "и ресиверов, поддерживает 7.1, но дольше (нужна лицензия DME)",
                                thd_dme_var, command=thd_toggle)
        THD_W["dme"].box.pack(fill="x", anchor="w", padx=(sp(24), 0), pady=(sp(4), 0))
        THD_W["en"] = en_fn
        thd_state()

        def close_():
            THD_W["cb"] = THD_W["dme"] = THD_W["en"] = None
            d.destroy()
            thd_state()
            if on_ok:
                on_ok()
        d.protocol("WM_DELETE_WINDOW", close_)
        bar_.add(Btn(bar_, text="Готово", kind="primary", command=close_), right=True)
        dlg_keys(d, ok=close_, cancel=close_)
        dlg_show(d, parent, grab=True)
    thd_state()
    autolvl_var = tk.BooleanVar(value=settings.get("auto_level", False))
    voice_sum = tk.StringVar()

    def voice_text(v=None, auto=None):
        v = settings.get("voice") or {} if v is None else v
        auto = autolvl_var.get() if auto is None else auto
        parts = [f"{lbl.split(' — ')[0]} {float(v.get(k, 0)):+g} дБ" for k, lbl in voice_keys_shown() if float(v.get(k, 0) or 0)]
        return ("выравнивание по оригиналу" if auto else "без выравнивания") + \
               ("; " + ", ".join(parts) if parts else "")

    def voice_dialog(parent=None, on_ok=None):
        par = parent or root
        d, fr_, bar_ = dlg_make(par, "Громкость речи")
        fr_.columnconfigure(0, weight=1)
        ttk.Label(fr_, text="Громкость речи по каналам", style="H1.TLabel").grid(row=0, column=0, columnspan=3,
                                                                                  sticky="w")
        dlg_wrap(ttk.Label(fr_, text="Плюс — громче, минус — тише (дБ). «Центр» — русская речь, которую программа ставит в центр "
                            "(и громкость речи у одной дорожки Atmos в «Сэмпле»/«не выбрано»)." +
                            (" «Бока» и «Тыл» — русский голос, вставленный вместо английского из боковых каналов."
                             if SHOW_SIDE_ECHO else ""),
                  style="Muted.TLabel", wraplength=sp(420), justify="left")).grid(row=1, column=0, columnspan=3,
                                                                                  sticky="ew", pady=(sp(4), sp(12)))
        cur = dict(settings.get("voice") or {})
        vs = {}
        for n_, (k, lbl) in enumerate(voice_keys_shown()):
            ttk.Label(fr_, text=lbl, style="Card.TLabel").grid(row=2 + n_, column=0, sticky="w", pady=sp(4))
            v_ = tk.StringVar(value=f"{float(cur.get(k, 0) or 0):g}")
            sp_ = tk.Spinbox(fr_, from_=-12, to=12, increment=0.5, width=6, textvariable=v_, bg=FIELD, fg=TXT,
                             buttonbackground=FIELD, insertbackground=TXT, relief="flat", justify="right",
                             font="AD.Body")
            sp_.grid(row=2 + n_, column=1, sticky="e", padx=(sp(12), sp(4)))
            ttk.Label(fr_, text="дБ", style="Muted.TLabel").grid(row=2 + n_, column=2, sticky="w")
            vs[k] = v_
        a_ = tk.BooleanVar(value=autolvl_var.get())
        r0 = 2 + len(voice_keys_shown())
        dlg_check(fr_, "Выравнивать русскую речь под громкость оригинала (авто)", a_, wrap=sp(400)).box.grid(
            row=r0, column=0, columnspan=3, sticky="ew", pady=(sp(12), 0))
        dlg_wrap(ttk.Label(fr_, text="Если музыка и эффекты в озвучке тише или громче, чем в оригинале, русская речь "
                            "поднимается или опускается на ту же разницу — иначе в Atmos она может утонуть.",
                  style="Muted.TLabel", wraplength=sp(420), justify="left")).grid(row=r0 + 1, column=0, columnspan=3,
                                                                                  sticky="ew")

        def ok_():
            out = {}
            for k, v_ in vs.items():
                try:
                    out[k] = max(-12.0, min(12.0, float(v_.get().replace(",", "."))))
                except Exception:
                    out[k] = 0.0
            settings["voice"] = out
            autolvl_var.set(a_.get())
            settings["auto_level"] = a_.get()
            save_settings(settings)
            voice_sum.set(voice_text())
            d.destroy()
            try:
                refresh_start(); update_space()
            except Exception:
                pass
            if on_ok:
                on_ok()
        def zero_():
            for v_ in vs.values():
                v_.set("0")
        bar_.add(Btn(bar_, text="Сбросить", command=zero_))
        bar_.add(Btn(bar_, text="Отмена", command=d.destroy), right=True)
        bar_.add(Btn(bar_, text="ОК", kind="primary", command=ok_), right=True)
        dlg_keys(d, ok=ok_, cancel=d.destroy)
        dlg_show(d, par, grab=True)

    vfr = ttk.Frame(opt, style="Card.TFrame")
    vfr.columnconfigure(0, minsize=LBL_W)
    vfr.columnconfigure(1, weight=1)
    ttk.Label(vfr, text="Громкость речи", style="Field.TLabel").grid(row=0, column=0, sticky="w")
    ttk.Label(vfr, textvariable=voice_sum, style="Muted.TLabel", wraplength=sp(330)).grid(row=0, column=1, sticky="w",
                                                                                         padx=GAP)
    b_voice = Btn(vfr, text="Настроить…", command=lambda: voice_dialog())
    b_voice.grid(row=0, column=2, sticky="e")
    b_voice._tip = ("Прибавить или убавить русскую речь по каналам (дБ) и выравнивание под громкость "
                    "оригинала.")
    voice_sum.set(voice_text())
    models_lbl.set(models_summary())
    auto_var = tk.BooleanVar(value=settings.get("auto_dme", True))
    if IS_WIN:
        ttk.Checkbutton(opt, text="Кодировать в Dolby Media Encoder автоматически",
                        variable=auto_var).grid(row=6, column=0, columnspan=3, sticky="w", pady=sp(2))
    ttk.Checkbutton(opt, text="Удалять временные файлы после сборки", variable=clean_var).grid(
        row=5, column=0, columnspan=3, sticky="w", pady=sp(2))
    work_var = tk.StringVar()
    space_var = tk.StringVar()
    ttk.Separator(opt).grid(row=7, column=0, columnspan=3, sticky="ew", pady=(sp(8), sp(4)))
    ttk.Label(opt, text="Рабочая папка", style="Field.TLabel").grid(row=8, column=0, sticky="w", pady=(sp(8), 0))
    b_work = Btn(opt, text="Изменить…")
    b_work.grid(row=8, column=2, sticky="e", pady=(sp(8), 0))
    ttk.Label(opt, textvariable=work_var, style="Muted.TLabel", wraplength=sp(440)).grid(row=9, column=0, columnspan=3,
                                                                                        sticky="w")
    work_def_var = tk.BooleanVar(value=bool(settings.get("work_root_default", False)))

    def work_def_changed():
        settings["work_root_default"] = work_def_var.get()
        if work_def_var.get() and work_var.get():
            settings["work_root"] = os.path.dirname(work_var.get())
        save_settings(settings)
        act_log("главное", "рабочая папка по умолчанию: " +
                (settings.get("work_root", "") if work_def_var.get() else "выключено"))
    cb_work_def = ttk.Checkbutton(opt, text="Запомнить", variable=work_def_var, command=work_def_changed)
    cb_work_def.grid(row=8, column=1, sticky="e", padx=(0, GAP), pady=(sp(8), 0))
    cb_work_def._tip = "Создавать рабочие папки фильмов в этой папке, а не рядом с фильмом."
    fo_fr = ttk.Frame(opt, style="Card.TFrame")
    fo_fr.grid(row=10, column=0, columnspan=3, sticky="ew")
    fo_fr.columnconfigure(0, weight=1)
    ttk.Label(fo_fr, textvariable=space_var, style="Muted.TLabel", wraplength=sp(440)).grid(row=0, column=0,
                                                                                            columnspan=3, sticky="w")
    film_def_var = tk.BooleanVar(value=bool(settings.get("film_dir_default", False)))
    if not film_def_var.get() and settings.get("film_dir"):
        settings["film_dir"] = ""; save_settings(settings)
    film_dir_var = tk.StringVar(value=settings.get("film_dir", ""))
    film_dir_txt = tk.StringVar()
    film_space_var = tk.StringVar()
    ttk.Label(fo_fr, text="Папка для готового фильма", style="Field.TLabel").grid(row=1, column=0, sticky="w",
                                                                                  pady=(sp(12), 0))
    b_film_dir = Btn(fo_fr, text="Изменить…")
    b_film_dir.grid(row=1, column=2, sticky="e", pady=(sp(12), 0))

    def film_def_changed():
        settings["film_dir_default"] = film_def_var.get()
        settings["film_dir"] = film_dir_var.get() if film_def_var.get() else ""
        save_settings(settings)
    ttk.Checkbutton(fo_fr, text="Запомнить", variable=film_def_var, command=film_def_changed).grid(
        row=1, column=1, sticky="e", padx=(0, GAP), pady=(sp(12), 0))
    ttk.Label(fo_fr, textvariable=film_dir_txt, style="Muted.TLabel", wraplength=sp(440)).grid(row=2, column=0,
                                                                                              columnspan=3, sticky="w")
    ttk.Label(fo_fr, textvariable=film_space_var, style="Muted.TLabel", wraplength=sp(440)).grid(row=3, column=0,
                                                                                                columnspan=3, sticky="w")
    def upd_film_dir(*_):
        f_ = film_dir_var.get()
        film_dir_txt.set(f_ if f_ else "Не выбрана — программа спросит при старте")
    def ask_film_dir():
        d = filedialog.askdirectory(parent=root, title="Папка для готового фильма",
                                    initialdir=film_dir_var.get() or work_var.get() or None)
        if d:
            film_dir_var.set(os.path.normpath(d))
            settings["film_dir"] = film_dir_var.get() if film_def_var.get() else ""; save_settings(settings)
            upd_film_dir(); update_space()
        return bool(d)
    b_film_dir.configure(command=ask_film_dir)

    def film_dir_used():
        if not film_def_var.get():
            film_dir_var.set(""); upd_film_dir()
    upd_film_dir()
    opt.columnconfigure(1, weight=1)

    def make_readonly(t):
        def on_key(e):
            ctrl = e.state & 0x4
            if ctrl and (e.keycode == KEY_C or e.keysym.lower() in ("c", "insert")):
                t.event_generate("<<Copy>>"); return "break"
            if ctrl and (e.keycode == KEY_A or e.keysym.lower() == "a"):
                t.tag_add("sel", "1.0", "end-1c"); return "break"
            if e.keysym in ("Left", "Right", "Up", "Down", "Home", "End", "Prior", "Next",
                            "Shift_L", "Shift_R", "Control_L", "Control_R"):
                return None
            return "break"
        t.bind("<Key>", on_key)
        t.bind("<<Paste>>", lambda e: "break")
        t.bind("<<Cut>>", lambda e: (t.event_generate("<<Copy>>"), "break")[1])
        menu = tk.Menu(t, tearoff=0)
        menu.add_command(label="Копировать", command=lambda: t.event_generate("<<Copy>>"))
        menu.add_command(label="Выделить всё", command=lambda: t.tag_add("sel", "1.0", "end-1c"))
        def popup(e):
            t.focus_set()
            menu.tk_popup(e.x_root, e.y_root)
        t.bind("<Button-3>", popup)
        t.bind("<Button-1>", lambda e: t.focus_set(), add="+")


    #@include gui_progress.py   — общий блок «ход работы»: этапы, журнал, шпаргалка DME (RunView)
    #@include gui_tools.py   — «Инструменты», обновления инструментов, ярлык, «О программе»
    def update_space():
        w = work_var.get()
        if not w:
            space_var.set(""); film_space_var.set("")
            return
        def free_at(p_):
            d = p_
            while d and not os.path.exists(d):
                nd = os.path.dirname(d)
                if nd == d:
                    break
                d = nd
            return shutil.disk_usage(d).free, d
        try:
            wfree, wd = free_at(w)
            fdir = film_dir_var.get() or w
            ffree, fd = free_at(fdir)
        except Exception:
            space_var.set(""); film_space_var.set("")
            return
        def disk_of(p_):
            try:
                drv = os.path.splitdrive(os.path.abspath(p_))[0]
                return drv.upper() if drv else os.stat(p_).st_dev
            except Exception:
                return p_
        same = disk_of(wd) == disk_of(fd)
        en, ru = selected_en(), selected_ru()
        one = en or ru
        dur = float((state["info"] or {}).get("format", {}).get("duration") or 0)
        if not one:
            space_var.set(f"Свободно {fmt_size(wfree)}")
            film_space_var.set("" if same else f"Свободно {fmt_size(ffree)}")
            return
        tb = one["bytes"] or dur * 600000
        master = dur * 48000 * 16 * 3
        f32 = dur * 48000 * 4 * 3 + dur * 16000 * 4 * 2 + dur * 16000 * 2 * 3
        joc_copy = 0
        if en and ru and (en.get("atmos") or dtsx_objects(en)):
            tmp = max(tb + master, master + f32 + 2.2 * tb)
        elif en and ru and en.get("joc") and find_cavernize():
            tmp = master + max(2 * tb, master) + 2 ** 30 + 1.1 * tb + dur * 16000 * 4 * 4
            joc_copy = master
        elif en and ru:
            tmp = tb + dur * 48000 * 8 * 4 + dur * 16000 * 4 * 2 + tb * 1.1
        elif (one.get("atmos") or dtsx_objects(one)) and voice_gain(settings, "C"):
            tmp = max(tb + master, master + 1.1 * tb)
        else:
            tmp = dur * 16000 * 2 * 2
        try:
            srcp = state["source"]
            film = os.path.getsize(srcp)
            same_src = lambda x: os.path.abspath(x or "") == os.path.abspath(srcp)
            if en and ru:
                for t_ in audio_tracks(state["info"]):
                    is_en = same_src(state.get("en_src")) and t_["index"] == en["index"]
                    is_ru = same_src(state.get("ru_src")) and t_["index"] == ru["index"]
                    keep_ = (add_en_var.get() if is_en else add_ru_var.get() if is_ru
                             else t_["index"] in kept_others())
                    if not keep_:
                        film -= t_.get("bytes") or 0
                film += tb * 1.1
                for x, add_ in ((state.get("en_src"), add_en_var.get()), (state.get("ru_src"), add_ru_var.get())):
                    if x and not same_src(x) and add_ and os.path.exists(x):
                        film += os.path.getsize(x)
        except Exception:
            film = 0
        if joc_copy and wfree >= tmp + joc_copy + (film if same else 0):
            tmp += joc_copy
        warn = "   ⚠ Мало места"
        if same:
            need = tmp + film
            space_var.set(f"Свободно {fmt_size(wfree)}, нужно ≈ {fmt_size(need)} (временные файлы ≈ {fmt_size(tmp)} "
                          f"+ готовый фильм ≈ {fmt_size(film)} — на одном диске)" + (warn if wfree < need else ""))
            film_space_var.set("")
        else:
            space_var.set(f"Свободно {fmt_size(wfree)}, временные файлы ≈ {fmt_size(tmp)} (удаляются после работы)" +
                          (warn if wfree < tmp else ""))
            film_space_var.set(f"Свободно {fmt_size(ffree)}, готовый фильм ≈ {fmt_size(film)}" +
                               (warn if ffree < film else ""))

    def fmt_en(t):
        ext = os.path.abspath(state.get("en_src") or "") != os.path.abspath(state.get("source") or "")
        return (f"[{os.path.basename(state['en_src'])}] " if ext else "") + t["label"] + \
            ("" if t["has_center"] else " (без центра)")

    def fmt_ru(t):
        ext = os.path.abspath(state.get("ru_src") or "") != os.path.abspath(state.get("source") or "")
        return (f"[{os.path.basename(state['ru_src'])}] " if ext else "") + t["label"] + \
            ("" if t["has_center"] else " (стерео)" if ru_is_stereo(t) else " (без центра)")

    pair = TrackPair(en_cb, ru_cb, fmt_en, fmt_ru, on_change=lambda: (keep_summary(), update_space(), refresh_start()))

    def selected_en():
        return pair.get(0)

    def load_en_tracks(path, info):
        tr = audio_tracks(info)
        at = [t for t in tr if t["atmos"]] + \
             sorted([t for t in tr if not t["atmos"] and t["has_center"]],
                    key=lambda t: (t["lang"] in ("rus", "ru"), -RANK.get(t["codec"], 1), -t["channels"])) + \
             [t for t in tr if not t["atmos"] and not t["has_center"]]
        state["en_tracks"] = at
        state["en_src"] = path
        state["en_info"] = info
        en, _ = pick_defaults(audio_tracks(info))
        pair.set_tracks(0, at, path, pick=en)
        return at

    def refresh_start():
        e_, r_ = selected_en(), selected_ru()
        one_ = e_ or r_
        if not (e_ and r_):
            add_en_var.set(False)
        if not (e_ and r_):
            add_ru_var.set(False)
        keep_summary()
        if state.get("subs") and not state.get("subs_touched"):
            state["subs_cfg"] = subs_preset(state["subs"], r_["title"] if r_ else "")
            subs_var.set(subs_summary(state["subs"], state["subs_cfg"]))
        ok = bool(e_ or r_)
        b_start.configure(state="normal" if ok else "disabled")
        try:
            thd_state()
        except Exception:
            pass
        try:
            upd_resume()
        except Exception:
            pass
        en = selected_en()
        if not state.get("en_tracks") and state.get("source"):
            hint_var.set("Нет многоканальной дорожки оригинала — укажите её: «Файл…» в строке «Оригинал»")
        elif (e_ is None) != (r_ is None):
            one = e_ or r_
            atm_ = one.get("atmos") or dtsx_objects(one)
            hint_var.set("Одна дорожка: без склейки" +
                         (f"; речь в центре {voice_gain(settings, 'C'):+g} дБ (Atmos заново через DME)"
                          if voice_gain(settings, "C") and atm_ else "") +
                         ("; её перевод — в форсы" if plus_var.get() else "") +
                         ("" if (voice_gain(settings, "C") and atm_) or plus_var.get()
                          else " и перекодирования — файл как есть"))
        elif en:
            hint_var.set(("⚠ " if en.get("joc") or (track_dtsx(en) and not dtsx_objects(en)) else "") +
                         format_text(en))

    def selected_ru():
        return pair.get(1)

    def load_ru_tracks(path, info):
        allt = audio_tracks(info)
        tr = [t for t in allt if t["has_center"] and not t["atmos"]] + [t for t in allt if t["atmos"]] + \
             [t for t in allt if not t["has_center"] and not t["atmos"]]
        state["ru_tracks"] = tr
        state["ru_src"] = path
        _, ru = pick_defaults(audio_tracks(info))
        pair.set_tracks(1, tr, path, pick=ru)
        hint_var.set("" if any(t["has_center"] or ru_is_stereo(t) for t in tr) else
                     "В этом файле нет подходящей озвучки (нужна 5.1, 7.1 или стерео).")

    def open_bd(path, iso=None):
        tm = tools_map()
        pl_dir = bd_playlist_dir(path)
        if not pl_dir or not tm.get("mkvmerge"):
            return False
        if path.lower().endswith(".mpls"):
            try:
                r = subprocess.run([tm["mkvmerge"], "-J", path], stdout=subprocess.PIPE, creationflags=NOWIN)
                pr = json.loads(r.stdout.decode("utf-8", "replace")).get("container", {}).get("properties", {})
                best = (path, (pr.get("playlist_duration") or 0) / 1e9, len(pr.get("playlist_file") or []))
            except Exception:
                best = (path, 0, 0)
        else:
            status_var.set("Поиск главного плейлиста диска…"); root.update()
            best = bd_main_playlist(tm["mkvmerge"], pl_dir)
            status_var.set("")
        if not best:
            return False
        fp, dur, parts = best
        disc = os.path.dirname(os.path.dirname(pl_dir))
        if iso:
            name_, dir_ = os.path.splitext(os.path.basename(iso))[0], os.path.dirname(iso)
        else:
            name_, dir_ = os.path.basename(disc) or "BluRay", os.path.dirname(disc)
        if not messagebox.askyesno(
                "Диск Blu-ray",
                ("Это образ диска Blu-ray. " if iso else "Это диск Blu-ray. ")
                + f"Главный плейлист: {os.path.basename(fp)}, {fmt_time(dur)[:-3]}"
                + (f", частей: {parts}" if parts else "") + ".\n\n"
                "Собрать фильм в MKV без перекодирования? Языки дорожек будут взяты из плейлиста диска, части "
                "склеятся автоматически. Нужно свободное место размером с фильм."
                + ("" if iso else "\n\n«Нет» — открыть файл как есть (без языков дорожек)."), parent=root):
            return False
        out = filedialog.asksaveasfilename(parent=root, title="Сохранить фильм с диска Blu-ray", defaultextension=".mkv",
                                           initialdir=dir_, initialfile=name_ + ".mkv",
                                           filetypes=[("MKV", "*.mkv")])
        if not out:
            return True
        state["iso_mounted"] = iso
        set_running(True)
        status_var.set("Сборка фильма с диска Blu-ray…")
        log(f"\n=== Блю-рей: {fp} → {out} ===")
        R_ = job_start(out)

        def work():
            code, o = R_.run([tm["mkvmerge"], "--gui-mode", "-o", out, fp],
                             on_line=lambda ln: (lambda m_: m_ and q.put(("progress", int(m_.group(1)) / 100,
                                                                         "сборка с диска")))(
                                 re.search(r"#GUI#progress\s+(\d+)%", ln)))
            q.put(("bd_done", code, out, o[-800:]))
        job_run(work)
        return True

    def open_iso(path):
        if iso_is_sparse(path):
            if not messagebox.askyesno(
                    "Образ диска", "Файл образа помечен как «разреженный» (так его часто оставляют торрент-клиенты), "
                    "и Windows не может его подключить.\n\nСнять эту пометку? Windows попросит разрешение "
                    "администратора; содержимое файла не меняется.", parent=root):
                return
            status_var.set("Снятие пометки «разреженный»…"); root.update()
            ok_ = iso_unsparse(path)
            status_var.set("")
            act_log("файл", f"Пометка «разреженный» с {path}: {'снята' if ok_ else 'не снята'}")
            if not ok_:
                messagebox.showerror("Образ диска", "Не удалось снять пометку. Выполните в командной строке от имени "
                                     f"администратора:\n\nfsutil sparse setflag \"{os.path.normpath(path)}\" 0",
                                     parent=root)
                return
        status_var.set("Подключение образа диска…"); root.update()
        try:
            drv = iso_mount(path)
        except Exception as ex:
            status_var.set("")
            messagebox.showerror("Образ диска", f"Не удалось подключить образ:\n{os.path.normpath(path)}\n\n"
                                 f"Windows: {ex}", parent=root)
            return
        status_var.set("")
        act_log("файл", f"Образ {path} подключён как {drv}")
        if not bd_playlist_dir(drv):
            iso_dismount(path)
            dvd_ = os.path.isdir(os.path.join(drv, "VIDEO_TS"))
            messagebox.showwarning("Образ диска", "В образе нет диска Blu-ray (папки BDMV\\PLAYLIST)." +
                                   (" Это DVD — DVD программа не поддерживает: на DVD нет Dolby Atmos." if dvd_ else ""),
                                   parent=root)
            return
        started = False
        try:
            started = open_bd(drv, iso=path) and bool(state.get("iso_mounted"))
        finally:
            if not started:
                state.pop("iso_mounted", None)
                iso_dismount(path)

    def open_source(path):
        if file_incomplete(path):
            messagebox.showwarning(
                "Файл скачан не полностью",
                "Файл скачан из торрента не полностью: в нём есть только отдельные фрагменты.\n\n"
                "Откройте готовый фрагмент из папки «Части» — туда его сохраняет «Фрагмент из торрента».",
                parent=root)
            return
        if path.lower().endswith(".iso") and os.path.isfile(path):
            open_iso(path)
            return
        if (os.path.isdir(path) or path.lower().endswith((".m2ts", ".mpls"))) and bd_playlist_dir(path):
            if open_bd(path):
                return
        if os.path.isdir(path):
            messagebox.showwarning("Открыть папку диска", "В этой папке нет диска Blu-ray.", parent=root); return
        miss, tm = missing_tools()
        if not tm.get("ffprobe"):
            messagebox.showwarning("Не хватает компонента", "Не найден ffprobe. Установите его в окне «Инструменты» кнопкой «Скачать» или укажите путь. Из «Загрузок» и с рабочего стола программы больше не берутся: туда могут попасть чужие файлы.",
                                   parent=root)
            tools_dialog(); return
        try:
            info = ffprobe_json(tm["ffprobe"], path)
        except Exception as ex:
            messagebox.showerror("Открыть фильм", f"Не удалось прочитать файл:\n{path}\n\n{ex}", parent=root); return
        state.update(info=info, source=path, tracks=audio_tracks(info), keep_sel=None if keep_var.get() else [],
                     ext_files=[], track_order=[], track_meta={})
        root.after(100, keep_summary)
        fmt = info.get("format", {})
        src_var.set(os.path.basename(path))
        nv = sum(1 for s in info["streams"] if s.get("codec_type") == "video")
        info_var.set(f"{fmt_time(float(fmt.get('duration') or 0))}   •   {fmt_size(fmt.get('size') or 0)}   •   "
                     f"видео: {nv}, аудио: {len(state['tracks'])}")
        atm = load_en_tracks(path, info)
        load_ru_tracks(path, info)
        stem = os.path.splitext(os.path.basename(path))[0]
        root_ = settings.get("work_root") if settings.get("work_root_default") else None
        if not (root_ and os.path.isdir(root_)):
            root_ = os.path.dirname(path)
        work_var.set(os.path.normpath(os.path.join(root_, stem[:60] + "_AtmosDub")))
        b_info.configure(state="normal")
        b_sample.configure(state="normal")
        refresh_start()
        b_reset.configure(state="normal")
        state["subs"] = sub_tracks(info)
        state["subs_touched"] = False
        r_ = selected_ru()
        state["subs_cfg"] = subs_preset(state["subs"], r_["title"] if r_ else "")
        subs_var.set(subs_summary(state["subs"], state["subs_cfg"]))
        refresh_start()
        b_subs.configure(state="normal")
        state["ext_subs"] = []
        state["extras"] = {"chapters": "film", "cover": "film"}
        try:
            state["film_extras"] = film_extras(tools_map().get("mkvmerge"), path) if tools_map().get("mkvmerge") \
                else {}
        except Exception:
            state["film_extras"] = {}
        b_extras.configure(state="normal")
        extras_summary()
        update_space()
        settings["last_dir"] = os.path.dirname(path); save_settings(settings)

    def ask_open():
        f = filedialog.askopenfilename(parent=root, title="Открыть фильм",
                                       initialdir=settings.get("last_dir"),
                                       filetypes=[("Видео и диски", "*.mkv *.mka *.m2ts *.ts *.mp4 *.mpls *.iso"),
                                                  ("Образ диска Blu-ray", "*.iso"),
                                                  ("TrueHD", "*.thd *.mlp"), ("Все файлы", "*.*")])
        if f:
            open_source(f)

    def ask_ru():
        f = filedialog.askopenfilename(parent=root, title="Файл с озвучкой", initialdir=settings.get("last_dir"),
                                       filetypes=[("Аудио и видео", "*.ac3 *.eac3 *.ec3 *.dts *.mka *.mkv *.flac *.wav *.thd"),
                                                  ("Все файлы", "*.*")])
        if not f:
            return
        try:
            info = ffprobe_json(tools_map()["ffprobe"], f)
        except Exception as ex:
            messagebox.showerror("Файл с озвучкой", f"Не удалось прочитать файл:\n{f}\n\n{ex}", parent=root); return
        load_ru_tracks(f, info)
        refresh_start()

    def ask_en():
        if not state.get("source"):
            messagebox.showinfo("Откройте фильм", "Сначала откройте фильм (видео), потом выберите к нему Atmos.",
                                parent=root); return
        f = filedialog.askopenfilename(parent=root, title="Файл с оригинальной дорожкой", initialdir=settings.get("last_dir"),
                                       filetypes=[("Аудио и видео", "*.thd *.mlp *.mka *.mkv *.m2ts *.ac3 *.eac3 *.ec3 "
                                                   "*.dts *.dtshd *.flac *.wav"), ("Все файлы", "*.*")])
        if not f:
            return
        try:
            info = ffprobe_json(tools_map()["ffprobe"], f)
        except Exception as ex:
            messagebox.showerror("Файл с оригинальной дорожкой", f"Не удалось прочитать файл:\n{f}\n\n{ex}",
                                 parent=root); return
        if not load_en_tracks(f, info):
            messagebox.showwarning("Нет подходящей дорожки", "В этом файле нет многоканальной дорожки с центральным "
                                   "каналом.", parent=root)
            load_en_tracks(state["source"], state["info"])
        else:
            refresh_start()
            hint_var.set(hint_var.get() + "   •   отдельный файл должен быть от этой же версии фильма")
            update_space(); return
        refresh_start(); update_space()

    def ask_work():
        d = filedialog.askdirectory(parent=root, title="Рабочая папка (нужны десятки гигабайт)",
                                    initialdir=work_var.get())
        if d:
            work_var.set(os.path.normpath(os.path.join(d, os.path.basename(work_var.get()))))
            if work_def_var.get():
                settings["work_root"] = os.path.normpath(d); save_settings(settings)
            update_space()

    def show_info():
        if not state["source"]:
            return
        tm = tools_map()
        win = tk.Toplevel(root)
        win.title("Информация о файле — " + os.path.basename(state["source"]))
        win.configure(bg=LOGBG)
        t = tk.Text(win, wrap="none", font="AD.Mono", bg=LOGBG, fg=TXT, insertbackground=TXT,
                    selectbackground=ACC, padx=sp(8), pady=sp(8), relief="flat", highlightthickness=0)
        sb = ttk.Scrollbar(win, command=t.yview)
        sbx = ttk.Scrollbar(win, orient="horizontal", command=t.xview)
        t.configure(yscrollcommand=sb.set, xscrollcommand=sbx.set)
        sbx.pack(side="bottom", fill="x")
        sb.pack(side="right", fill="y")
        t.pack(fill="both", expand=True)
        win.bind("<Escape>", lambda e: win.destroy())
        dlg_show(win, root, w=sp(900), h=sp(700), minw=sp(480), minh=sp(300))
        t.insert("end", "Сбор сведений о файле… Разбор Dolby Vision и Atmos может занять до минуты.\n")
        make_readonly(t)
        def work():
            cmd = [python_console(), os.path.abspath(__file__), "--mkvinfo", state["source"]]
            for n, flag in (("ffprobe", "--ffprobe"), ("ffmpeg", "--ffmpeg"), ("truehdd", "--truehdd"),
                            ("dovi_tool", "--dovi-tool")):
                if tm.get(n):
                    cmd += [flag, tm[n]]
            env = dict(os.environ, PYTHONIOENCODING="utf-8")
            r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=NOWIN, env=env)
            txt = r.stdout.decode("utf-8", "replace").translate({0x2550: "=", 0x2500: "-"})
            q.put(("info_text", t, txt))
        threading.Thread(target=work, daemon=True).start()

    b_open.configure(command=ask_open)
    b_ru_file.configure(command=ask_ru)
    b_en_file.configure(command=ask_en)
    b_work.configure(command=ask_work)
    b_info.configure(command=show_info)

    def resume_ok():
        try:
            f = os.path.join(work_var.get(), "atmosdub_state.json")
            if not os.path.exists(f):
                return False
            st_ = json.load(open(f, encoding="utf-8"))
            return bool(st_.get("done")) and st_.get("source") == state.get("source") and "mux" not in st_["done"]
        except Exception:
            return False

    def upd_resume():
        if str(b_cancel.cget("state")) == "normal":
            b_resume.configure(state="disabled"); b_replan.configure(state="disabled"); return
        b_resume.configure(state="normal" if (state.get("source") and resume_ok()) else "disabled")
        b_replan.configure(state="normal" if state.get("source") else "disabled")


    def replan_ready(w, src):
        try:
            f = os.path.join(w, "atmosdub_state.json")
            if not os.path.exists(f):
                return False
            st_ = json.load(open(f, encoding="utf-8"))
            return (st_.get("source") == src and "ai_map" in (st_.get("done") or [])
                    and os.path.isfile(os.path.join(w, "ai_map.npz")) and os.path.isdir(os.path.join(w, "ai_stems")))
        except Exception:
            return False

    def replan_prepare(w):
        f = os.path.join(w, "atmosdub_state.json")
        try:
            st_ = replan_reset_state(json.load(open(f, encoding="utf-8")))
            ql_ = qa_listen_load(w)[1]
            if ql_:
                st_["auto_refind"] = [float(x["t"]) for x in ql_]
            replan_clean_files(w)
            with open(f + ".tmp", "w", encoding="utf-8") as fo:
                json.dump(st_, fo, ensure_ascii=False)
            os.replace(f + ".tmp", f)
        except Exception as ex:
            return str(ex)
        return None

    def replan_ok():
        return replan_ready(work_var.get(), state.get("source"))

    def replan():
        w = work_var.get()
        if not replan_ok():
            messagebox.showinfo("Поправить план ИИ", "Для этого фильма нет сохранённой разметки речи. План ИИ можно "
                                                    "изменить только у фильма, уже обработанного с заменой речи ИИ."
                                                    "\n\nЕсли вы переносили рабочую папку, верните в неё файлы "
                                                    "разметки (ai_map.npz и папку ai_stems):\n" + w, parent=root)
            return
        if not messagebox.askyesno(
                "Поправить план ИИ",
                "Откроется план ИИ: можно изменить места и собрать фильм заново.\n\n"
                "Разметка речи, синхронность и громкость сохранятся; заново выполнятся разбор Atmos (около 10\u00a0мин), "
                "сборка по плану и кодирование.\n\n"
                "Готовый фильм с прошлого раза будет заменён новым. Продолжить?", parent=root):
            return
        err_ = replan_prepare(w)
        if err_:
            messagebox.showerror("Поправить план ИИ", f"Не удалось открыть план ИИ: {err_}", parent=root)
            return
        reset_steps()
        log("\n▶ Поправить план ИИ: разложение Atmos заново, разметка ИИ и замеры — прежние")
        start()

    locked_opts = {}

    def lock_options(on):
        if on:
            if locked_opts:
                return
            stack = [opt]
            while stack:
                w = stack.pop()
                stack.extend(w.winfo_children())
                if isinstance(w, (ttk.Checkbutton, ttk.Radiobutton, ttk.Combobox, ttk.Spinbox, ttk.Button,
                                  tk.Checkbutton, tk.Radiobutton, tk.Button)):
                    try:
                        locked_opts[w] = str(w.cget("state"))
                        w.configure(state="disabled")
                    except Exception:
                        pass
        else:
            for w, st_ in list(locked_opts.items()):
                try:
                    w.configure(state=st_ or "normal")
                except Exception:
                    pass
            locked_opts.clear()
            try:
                thd_state()
            except Exception:
                pass

    def set_running(on):
        lock_options(on)
        for w in (b_open, b_ru_file, b_en_file, b_work, b_start, b_reset, b_subs, b_sample, en_cb, ru_cb):
            w.configure(state="disabled" if on else ("readonly" if w in (en_cb, ru_cb) else "normal"))
        b_film_dir.configure(state="disabled" if on else "normal")
        main_where_cb.configure(state="disabled" if on else "readonly")
        b_where.configure(state="disabled" if on else "normal")
        b_cancel.configure(state="normal" if on else "disabled")
        if on:
            b_resume.configure(state="disabled"); b_replan.configure(state="disabled")
        else:
            root.after(300, upd_resume)

    def run_steps(ai_echo, ai_center):
        out = []
        for k, t in STEPS:
            if k == "ai_clean" and not (ai_echo or ai_center):
                continue
            if k in ("ai_map", "ai_plan") and not ai_center:
                continue
            if k == "ai_clean" and ai_center:
                t = "ИИ: сборка речи по плану (центр и бока)"
            elif k == "ai_clean":
                t = "ИИ BandIt: эхо английской речи (кроме центра)"
            out.append((k, t))
        return out

    def reset_steps():
        main_view.set_steps(run_steps(aiecho_var.get(), aicen_var.get()))
        main_view.reset()

    def parse_tc(t):
        t = t.strip()
        if re.fullmatch(r"\d+\.\d{1,2}\.\d{1,2}([.,]\d+)?", t):
            t = t.replace(".", ":", 2)
        t = t.replace(",", ".")
        parts = t.split(":")
        try:
            v = 0.0
            for x in parts:
                v = v * 60 + float(x)
            return v if math.isfinite(v) else None
        except Exception:
            return None

    def auto_finish(dlg, fn, what="Готово", secs=60):
        try:
            base_ = dlg.title()
        except Exception:
            base_ = ""
        st_ = {"left": secs, "stop": False}

        def show(t_):
            try:
                dlg.title(f"{base_} — {t_}" if (t_ and base_) else (t_ or base_))
            except Exception:
                pass

        def stop(e=None):
            if not st_["stop"]:
                st_["stop"] = True
                show("")

        def tick():
            if st_["stop"] or not dlg.winfo_exists():
                return
            if st_["left"] <= 0:
                stop(); fn(); return
            show(f"«{what}» нажмётся само через {st_['left']}\u00a0с")
            st_["left"] -= 1
            dlg.after(1000, tick)
        dlg.bind("<Button>", stop, add="+")
        dlg.bind("<Key>", stop, add="+")
        tick()

    #@include gui_plan.py   — окно «План ИИ»
    #@include gui_subs.py   — места без перевода, правка и выбор субтитров
    def prestart(en, ru, en_info=None, ru_info=None, a_en=None, a_ru=None, sub_st=None, parent=None, audio_only=False):
        a_en, a_ru, sub_st = a_en or add_en_var, a_ru or add_ru_var, sub_st if sub_st is not None else state
        if en_info is None:
            en_info = state.get("en_info") or state["info"]
        if ru_info is None:
            ru_info = state["info"] if state["ru_src"] == state["source"] else (
                ffprobe_json(tools_map()["ffprobe"], state["ru_src"]) if state["ru_src"] else None)
        me, mr = track_meta(en_info, en["index"]), track_meta(ru_info, ru["index"])
        level, why, result, advice = merge_verdict(en, ru, me, mr)
        need = (level != "good" or not (a_en.get() or a_ru.get())
                or (sub_st.get("subs") and not sub_st.get("subs_touched")))
        if audio_only:
            need = level != "good"
        if not need:
            return True
        res = {"go": False}
        dlg, fr, bar_ = dlg_make(parent or root, "Перед стартом")
        head = {"good": ("Есть смысл склеивать", OKC), "little": ("Мало смысла склеивать", WARNC),
                "none": ("Нет смысла склеивать", ERRC), "impossible": ("Склеить не получится", ERRC)}[level]
        tk.Label(fr, text=head[0], bg=PANEL, fg=head[1], font="AD.H1").pack(anchor="w")
        tb = tk.Frame(fr, bg=PANEL)
        tb.pack(fill="x", pady=(sp(12), sp(8)))
        tb.columnconfigure(0, minsize=ui_label_width(("Частота / битность",), font="AD.Body", w=dlg))
        tb.columnconfigure(1, weight=1, uniform="pre")
        tb.columnconfigure(2, weight=1, uniform="pre")
        rows = [("", "Оригинал", "Озвучка"),
                ("Формат", me["name"], mr["name"]),
                ("Сжатие", "без потерь" if me["lossless"] else "с потерями", "без потерь" if mr["lossless"] else "с потерями"),
                ("Atmos", "да" if me["atmos"] else "нет", "да" if mr["atmos"] else "нет"),
                ("Каналы", me["layout"] or str(me["channels"]), mr["layout"] or str(mr["channels"])),
                ("Битрейт", f"{me['bitrate'] // 1000} кбит/с" if me["bitrate"] else "—",
                 f"{mr['bitrate'] // 1000} кбит/с" if mr["bitrate"] else "—"),
                ("Частота / битность", f"{me['rate'] // 1000} кГц / {me['bits'] or '—'} бит",
                 f"{mr['rate'] // 1000} кГц / {mr['bits'] or '—'} бит"),
                ("Длина", fmt_time(me["dur"])[:-3] if me["dur"] else "—", fmt_time(mr["dur"])[:-3] if mr["dur"] else "—"),
                ("Язык, название", f"{me['lang']}  {me['title']}"[:34], f"{mr['lang']}  {mr['title']}"[:34])]
        for r_, row in enumerate(rows):
            bg = HEAD if r_ == 0 else (PANEL if r_ % 2 else PAL["PANEL_ALT"])
            for c_, v in enumerate(row):
                l_ = tk.Label(tb, text=v, bg=bg, fg=(MUT if c_ == 0 and r_ else TXT), anchor="w", justify="left",
                              padx=sp(8), pady=sp(4), font="AD.Label" if r_ == 0 else "AD.Body")
                l_.grid(row=r_, column=c_, sticky="nsew")
                if c_:
                    dlg_wrap(l_, minw=sp(60), pad=sp(20))

        def block(title, text, color=TXT):
            ttk.Label(fr, text=title, style="H.TLabel").pack(anchor="w", pady=(sp(12), sp(2)))
            dlg_wrap(tk.Label(fr, text=text, bg=PANEL, fg=color, justify="left", wraplength=sp(600), anchor="w",
                             font="AD.Body")).pack(fill="x", anchor="w")
        block("Почему", "\n".join("• " + w for w in why))
        block("Результат", result)
        block("Совет", advice, head[1])
        if not audio_only:
            ttk.Label(fr, text="Добавить в фильм", style="H.TLabel").pack(anchor="w", pady=(sp(16), sp(2)))
            dlg_check(fr, "Исходную дорожку: " + en["label"], a_en).box.pack(fill="x", anchor="w")
            dlg_check(fr, "Дорожку озвучки: " + ru["label"], a_ru).box.pack(fill="x", anchor="w", pady=(sp(2), 0))
        if sub_st.get("subs") and sub_st is state and not audio_only:
            ttk.Label(fr, text="Субтитры", style="H.TLabel").pack(anchor="w", pady=(sp(16), sp(2)))
            srow = ttk.Frame(fr, style="Card.TFrame")
            srow.pack(fill="x")
            srow.columnconfigure(0, weight=1)
            sv = tk.StringVar(value=subs_summary(state["subs"], state["subs_cfg"]))
            dlg_wrap(ttk.Label(srow, textvariable=sv, style="Card.TLabel", wraplength=sp(480), justify="left")).grid(
                row=0, column=0, sticky="ew", padx=(0, sp(8)))
            tip(Btn(srow, text="Изменить…", command=lambda: subs_dialog(
                after=lambda: sv.set(subs_summary(state["subs"], state["subs_cfg"])))),
                "Какие субтитры оставить, какие сделать принудительными и какие — по умолчанию.").grid(
                row=0, column=1, sticky="e")

        def go():
            res["go"] = True; sub_st["subs_touched"] = True; dlg.destroy()
        bar_.add(Btn(bar_, text="Отмена", command=dlg.destroy), right=True)
        b_go = bar_.add(Btn(bar_, text="Всё верно, начать" if level == "good" else "Всё равно сделать",
                            kind="primary", command=go), right=True)
        if level == "impossible":
            b_go.configure(state="disabled")
        dlg_keys(dlg, ok=lambda: b_go.invoke(), cancel=dlg.destroy)
        pw = parent or root
        dlg_show(dlg, pw, minw=sp(480), grab=True, focus=b_go)
        pw.wait_window(dlg)
        try:
            pw.lift(); pw.focus_force()
        except Exception:
            pass
        return res["go"]

    def out_dir():
        d = film_dir_var.get() or work_var.get() or os.path.dirname(state["source"])
        os.makedirs(d, exist_ok=True)
        return d

    def single_remux(t, tsrc, tm):
        src = state["source"]
        stem = os.path.splitext(os.path.basename(src))[0]
        atm_ = t.get("atmos") or dtsx_objects(t)
        gain_ = voice_gain(settings, "C") if atm_ else 0.0
        if plus_var.get() or gain_:
            tag_ = " [RU Atmos]" if atm_ else " [RU]"
            base_ = stem[:-len(tag_)] if stem.endswith(tag_) else stem
            out = os.path.join(out_dir(), base_ + tag_ + " v2.mkv")
        else:
            out = os.path.join(out_dir(), f"{stem} [{t['lang']} {t['codec']}].mkv")
        if os.path.abspath(out) == os.path.abspath(src):
            out = os.path.join(out_dir(), f"{stem} [одна дорожка].mkv")
        if os.path.exists(out) and not messagebox.askyesno("Файл уже существует", f"Файл уже существует:\n{out}\n\n"
                                                           "Заменить его?", parent=root):
            return
        idx = t["index"]
        if (plus_var.get() or gain_) and os.path.abspath(tsrc) == os.path.abspath(src):
            rf = [x for x in state.get("subs") or [] if x["forced"] and x["lang"] in ("rus", "ru")]
            rf.sort(key=lambda x: ("+" not in x["title"], x["index"]))
            user_subs = list((state.get("subs_cfg") or {}).get("keep", []))
            main_view.set_steps(([("side", "Иностранная речь в боковых каналах → форсы")] if plus_var.get() else []) +
                                ([("duck", "Изменение звука Atmos (громкость речи)"),
                                  ("dme", "Кодирование Atmos (Dolby Media Encoder)")] if gain_ else []) +
                                [("mux", "Сборка файла"), ("speech", "Проверка громкости речи")])
            main_view.reset()
            log(f"\n=== Одна дорожка: {t['label']} — без склейки и перекодирования ===\n→ {out}")
            set_running(True)
            status_var.set("Обработка…")
            subs_edit_ = subs_edit_var.get() and plus_var.get()
            R_ = job_start(out)

            def work_plus():
                try:
                    ok_, o_, tail = single_track_job(
                        tm, src, idx, out, user_subs, rf[0]["index"] if (rf and plus_var.get()) else None,
                        plus_var.get(), None, R_,
                        lambda x: q.put(("log", x)), lambda k, st_, tx: q.put(("step", k, st_, tx)),
                        lambda f, tx="": q.put(("progress", f, tx)), work_var.get() or os.path.dirname(out),
                        keep_orig=add_en_var.get() and bool(gain_),
                        other_audio=kept_others(), c_gain=gain_, q=q,
                        edit=(lambda it, ln, md: wait_subs_edit(q, R_, it, ln, md)) if subs_edit_ else None,
                        ext_files=list(state.get("ext_files") or []),
                        track_order=list(state.get("track_order") or []),
                        ext_subs=[dict(x) for x in state.get("ext_subs") or []],
                        extras=dict(state.get("extras") or {}),
                        track_meta=dict(state.get("track_meta") or {}))
                except Cancelled:
                    raise
                except Exception as ex:
                    ok_, o_, tail = False, out, str(ex)
                if not R_.cancel.is_set():
                    q.put(("single_done", ok_, o_, tail))
            job_run(work_plus)
            return
        sc = dict(state.get("subs_cfg") or {}) or None
        note = ""
        if sc and plus_var.get() and not any(i in sc.get("keep", []) for i in sc.get("forced", [])):
            rf = [x for x in state.get("subs") or [] if x["forced"] and x["lang"] in ("rus", "ru")]
            rf.sort(key=lambda x: ("+" not in x["title"], x["index"]))
            if rf:
                i0 = rf[0]["index"]
                sc["keep"] = sorted(set(sc.get("keep", [])) | {i0})
                sc["forced"] = sorted(set(sc.get("forced", [])) | {i0})
                sc["default"] = i0
                note = f"Принудительные субтитры: {rf[0]['label']} — включены по умолчанию"
            else:
                note = "В файле нет русских принудительных субтитров — непереведённую речь можно найти только при склейке"
        cmd = [tm["mkvmerge"], "--gui-mode", "-o", out]
        ex_pre, ex_post = extras_args(tm["mkvmerge"], src, state.get("extras"))
        keymap1 = {}
        if os.path.abspath(tsrc) == os.path.abspath(src):
            auds_ = [idx] + [i_ for i_ in kept_others() if i_ != idx]
            cmd += ["--audio-tracks", ",".join(map(str, auds_))]
            for i_ in auds_:
                cmd += ["--default-track-flag", f"{i_}:{1 if i_ == idx else 0}"]
                keymap1[i_] = [f"0:{i_}"]
            keymap1["en"] = [f"0:{idx}"]
            cmd += subs_args(sc) + ex_pre + [src]
            fid1 = 1
        else:
            keymap1["en"] = [f"1:{idx}"]
            fid1 = 2
            cmd += ["--no-audio"] + subs_args(sc) + ex_pre + [src, "--audio-tracks", str(idx), "--no-video",
                    "--no-subtitles", "--no-chapters", "--no-attachments", "--no-global-tags",
                    "--default-track-flag", f"{idx}:1", tsrc]
        main_view.set_steps([("remux", "Сборка файла с одной дорожкой (без обработки)")])
        main_view.reset()
        log(f"\n=== Одна дорожка: {t['label']} — без склейки и перекодирования ===\n→ {out}")
        if note:
            log(note)
        main_view.handle(("step", "remux", "run", ""))
        set_running(True)
        status_var.set("Сборка файла…")
        ext_ = list(state.get("ext_files") or [])
        order_ = list(state.get("track_order") or [])
        exts_ = [dict(x) for x in state.get("ext_subs") or []]
        meta_ = dict(state.get("track_meta") or {})

        R_ = job_start(out)

        def work():
            cmd_ = list(cmd)
            fid_ = fid1
            for ef in ext_:
                ea = ext_mkvmerge_args(tm["mkvmerge"], ef) if os.path.exists(ef) else None
                if not ea:
                    q.put(("log", f"  ! Не удалось прочитать, не добавлен: {ef}")); continue
                cmd_ += ea[0]
                keymap1["ext:" + ef] = [f"{fid_}:{i_}" for i_ in ea[3]]
                fid_ += 1
                q.put(("log", f"  + сторонний файл: {os.path.basename(ef)} — звук {ea[1]}, субтитры {ea[2]}"))
            for es_ in exts_:
                ea = ext_mkvmerge_args(tm["mkvmerge"], es_["path"], "subs", es_.get("forced"), es_.get("default")) \
                    if os.path.exists(es_.get("path", "")) else None
                if not ea:
                    q.put(("log", f"  ! Субтитры не добавлены: {es_.get('path')}")); continue
                cmd_ += ea[0]
                q.put(("log", f"  + субтитры из файла: {os.path.basename(es_['path'])}"))
            cmd_ += track_order_args(order_, keymap1) + ex_post
            cmd_ = track_meta_apply(cmd_, keymap1, meta_)
            code, o = R_.run(cmd_)
            ok_ = code in (0, 1) and os.path.exists(out)
            q.put(("single_done", ok_, out, o[-800:]))
        job_run(work)

    def paths_ok(en, ru):
        for f_ in dict.fromkeys(x for x in (state.get("source"), en and state.get("en_src"), ru and state.get("ru_src")) if x):
            if not os.path.isfile(f_):
                messagebox.showwarning("Файл не найден", f"Файл недоступен:\n{f_}\n\nПодключите диск, на котором он "
                                       "лежит, или откройте файл заново.", parent=root)
                return False
        while film_dir_var.get():
            why_ = dir_problem(film_dir_var.get())
            if not why_:
                break
            messagebox.showwarning("Папка для готового фильма", f"В эту папку не записать — {why_}:\n"
                                   f"{film_dir_var.get()}\n\nВыберите другую папку.", parent=root)
            if not ask_film_dir():
                return False
        why_ = dir_problem(work_var.get()) if work_var.get() else ""
        if why_:
            messagebox.showwarning("Рабочая папка", f"В рабочую папку не записать — {why_}:\n{work_var.get()}\n\n"
                                   "Выберите другую: «Рабочая папка» → «Изменить…».", parent=root)
            return False
        return True

    def start():
        miss, tm = missing_tools()
        if miss:
            messagebox.showwarning("Не хватает компонентов",
                                   "Не найдены: " + ", ".join(miss) + ".\nУстановите их в окне «Инструменты».",
                                   parent=root)
            tools_dialog(); return
        if np is None:
            if messagebox.askyesno("Не хватает компонента", "Для замера синхронности нужен пакет NumPy. Открыть окно "
                                   "«Инструменты», чтобы установить его?", parent=root):
                tools_dialog()
            return
        en, ru = selected_en(), selected_ru()
        if not en and not ru:
            messagebox.showwarning("Дорожки", "Выберите хотя бы одну дорожку.", parent=root); return
        if not film_dir_var.get() and not ask_film_dir():
            messagebox.showwarning("Папка для готового фильма", "Выберите, куда сохранить готовый фильм.",
                                   parent=root); return
        if not paths_ok(en, ru):
            return
        if not en or not ru:
            single_remux(en or ru, state["en_src"] if en else state["ru_src"], tm); film_dir_used(); return
        if en is ru or (state["en_src"] == state["ru_src"] and en["index"] == ru["index"]):
            messagebox.showwarning("Дорожки", "Оригинал и озвучка — одна и та же дорожка.", parent=root); return
        if not prestart(en, ru):
            return
        src = state["source"]
        stem = os.path.splitext(os.path.basename(src))[0]
        tag_ = " [RU Atmos]" if (en.get("atmos") or dtsx_objects(en)) else " [RU]"
        if stem.endswith(tag_):
            stem = stem[:-len(tag_)]
            tag_ += " v2"
        out_mkv = os.path.join(out_dir(), stem + tag_ + ".mkv")
        film_dir_used()
        if state.get("out_override"):
            out_mkv = state.pop("out_override")
        cfg = {"source": src, "source_size": os.path.getsize(src), "info": state["info"],
               "en": en, "en_src": state["en_src"], "ru": ru, "ru_src": state["ru_src"], "work": work_var.get(),
               "tools": tm, "keep_all": keep_var.get(), "keep_sel": kept_others(),
               "ext_files": list(state.get("ext_files") or []),
               "track_order": list(state.get("track_order") or []),
               "track_meta": json.loads(json.dumps(state.get("track_meta") or {})),
               "ext_subs": [dict(x) for x in state.get("ext_subs") or []],
               "extras": dict(state.get("extras") or {}), "cleanup": clean_var.get(), "qa": qa_var.get(),
               "auto_dme": auto_var.get(), "forced_plus": plus_var.get(), "auto_level": autolvl_var.get(),
               "ai_echo": aiecho_var.get(), "ai_center": aicen_var.get(),
               "ai_model": settings.get("bandit_model", "v2"),
               "voice": dict(settings.get("voice") or {}),
               "subs_edit": subs_edit_var.get(),
               "add_en": add_en_var.get(), "add_ru": add_ru_var.get(),
               "out_mkv": out_mkv, "subs": state.get("subs_cfg")}
        settings.update(keep_all=keep_var.get(), cleanup=clean_var.get(), qa=qa_var.get(), auto_dme=auto_var.get(),
                        forced_plus=plus_var.get(), auto_level=autolvl_var.get(),
                        ai_echo=aiecho_var.get(), ai_center=aicen_var.get(),
                        subs_edit=subs_edit_var.get())
        save_settings(settings)
        reset_steps()
        log(f"\n=== Старт: {os.path.basename(src)} ===")
        log(f"Оригинал: {en['label']}" + (f"  (из {os.path.basename(state['en_src'])})" if state["en_src"] != src else "")
            + f"\nОзвучка:  {ru['label']}" + (f"  (из {os.path.basename(state['ru_src'])})" if state["ru_src"] != src else "")
            + f"\nРабочая папка: {cfg['work']}")
        def go_():
            p = Pipeline(cfg, q)
            state["pipe"] = p
            set_running(True)
            status_var.set("Обработка…")
            p.start()
        place_ = ai_place(main_where.get()) if main_where.get() != "local" else None
        if place_ and place_["kind"] == "server":
            os.makedirs(cfg["work"], exist_ok=True)
            set_running(True)
            status_var.set("Свой сервер…")

            def srv_fail_(t_):
                set_running(False)
                status_var.set("Остановлено" if t_ == "остановлено" else "Ошибка сервера")
            server_window(root, place_, cfg, cfg["work"], log, go_, srv_fail_,
                          reg=lambda c_: state.__setitem__("cloud", c_))
            return
        go_()

    def job_mark(f):
        try:
            s_ = os.stat(f)
            return s_.st_size, s_.st_mtime_ns
        except OSError:
            return None

    def job_start(out):
        j_ = {"R": Runner(lambda t: q.put(("log", t))), "out": out, "was": job_mark(out), "done": threading.Event()}
        state["job"] = j_
        return j_["R"]

    def job_run(fn):
        j_ = state["job"]

        def run_():
            try:
                try:
                    fn()
                except Cancelled:
                    pass
                if j_["R"].cancel.is_set():
                    cut_ = job_mark(j_["out"]) not in (None, j_["was"])
                    for _ in range(15 if cut_ else 0):
                        try:
                            os.remove(j_["out"])
                            break
                        except FileNotFoundError:
                            break
                        except OSError:
                            time.sleep(0.2)
                    q.put(("job_stopped", cut_))
            finally:
                j_["done"].set()
        threading.Thread(target=run_, daemon=True).start()

    def job_busy():
        return bool(state.get("job")) and not state["job"]["done"].is_set()

    def job_stop(wait=0):
        if job_busy():
            state["job"]["R"].kill()
            state["job"]["done"].wait(wait)

    def cancel():
        p = state.get("pipe")
        if p and p.is_alive():
            p.runner.kill()
        elif job_busy():
            job_stop()
        elif state.get("cloud") and state["cloud"]["busy"]():
            state["cloud"]["stop"]()
        else:
            return
        status_var.set("Остановка…")

    def reset():
        w = work_var.get()
        f = os.path.join(w, "atmosdub_state.json")
        if os.path.exists(f) and messagebox.askyesno("Начать заново",
                                                     "Начать обработку этого фильма с начала?\n\n"
                                                     "Временные файлы будут созданы заново. Разметка речи и ваши "
                                                     "правки плана ИИ сохранятся.", parent=root):
            try:
                os.remove(f)
            except FileNotFoundError:
                pass
            reset_steps()
            log("Состояние сброшено.")
            upd_resume()

    def dme_manual(parent=None, work=None, pipe=None):
        f = filedialog.askopenfilename(parent=parent or root, title="Файл, закодированный в Dolby Media Encoder",
                                       initialdir=work or work_var.get(), filetypes=[("TrueHD", "*.thd *.mlp"),
                                                                                     ("Все файлы", "*.*")])
        p_ = pipe or state.get("pipe")
        if f and p_:
            p_.manual_dme = f

    open_folder = open_system

    def audio_order(info, idx):
        a = [x["index"] for x in info["streams"] if x.get("codec_type") == "audio"]
        return a.index(idx) + 1 if idx in a else 1

    def player_window(title, w=960, h=600):
        dlg = tk.Toplevel(root)
        dlg.title(title)
        dlg.configure(bg=BG)
        dlg.geometry(f"{w}x{h}")
        return dlg

    listening = {}

    LISTEN = {"dlg": None}

    def listen(which):
        t = selected_en() if which == "en" else selected_ru()
        path = state.get("en_src") if which == "en" else state.get("ru_src")
        info = (state.get("en_info") or state["info"]) if which == "en" else (
            state["info"] if path == state["source"] else ffprobe_json(tools_map()["ffprobe"], path))
        if not t or not path:
            return
        d0 = LISTEN.get("dlg")
        if d0 is not None and d0.winfo_exists():
            LISTEN["switch"](which, t, path, info)
            d0.deiconify(); d0.lift(); d0.focus_force()
            return
        if not find_mpv():
            messagebox.showinfo("Послушать", "Плеер mpv не установлен.\nУстановите его в окне «Инструменты» (строка mpv → "
                                "«Скачать»).", parent=root); return
        dlg = player_window("Послушать: " + t["label"], sp(980), sp(660))
        vid = tk.Frame(dlg, bg="black", height=sp(420))
        vid.pack(fill="both", expand=True)
        only_c = tk.BooleanVar(value=True)
        dur = float(info.get("format", {}).get("duration") or 0)
        try:
            pl = MpvPlayer(vid, autocrop=True)
        except Exception as ex:
            dlg.destroy(); messagebox.showerror("Послушать", f"Плеер не запустился:\n{ex}", parent=root); return
        L = {"drag": False, "t": t, "path": path, "which": which}
        af = lambda: ("lavfi=[pan=mono|c0=FC]" if only_c.get() and L["t"].get("has_center") else "")
        pl.load(path, start=dur / 2 if dur else None, aid=audio_order(info, t["index"]), af=af())
        tl = tk.Canvas(dlg, height=sp(30), bg=PANEL, highlightthickness=0, cursor="hand2")
        tl.pack(side="bottom", fill="x", padx=sp(8), pady=(sp(6), 0), before=vid)
        pos_v = tk.StringVar(value="0:00:00 / " + fmt_time(dur)[:-3])
        def now():
            v = pl.get("time-pos")
            return float(v) if v is not None else None
        def x_of(t_):
            w = max(10, tl.winfo_width() - 2 * sp(10))
            return sp(10) + w * (t_ / dur if dur else 0)
        def t_of(x):
            w = max(10, tl.winfo_width() - 2 * sp(10))
            return max(0.0, min(dur, (x - sp(10)) / w * dur)) if dur else 0.0
        def draw_tl(cur=None):
            tl.delete("all")
            W, y, m_ = tl.winfo_width(), tl.winfo_height() // 2, sp(10)
            lw_, r_ = max(2, sp(6)), max(3, sp(7))
            tl.create_line(m_, y, W - m_, y, fill=FIELD, width=lw_, capstyle="round")
            if cur is not None:
                x = x_of(cur)
                tl.create_line(m_, y, x, y, fill=ACC, width=lw_, capstyle="round")
                tl.create_oval(x - r_, y - r_, x + r_, y + r_, fill="#ffffff", outline=ACC, width=max(1, sp(2)))
        def drag(e):
            L["drag"] = True
            t_ = t_of(e.x)
            draw_tl(t_)
            pos_v.set(fmt_ms(t_) + " / " + fmt_time(dur)[:-3])
        def release(e):
            pl.cmd("seek", t_of(e.x), "absolute")
            L["drag"] = False
        tl.bind("<Button-1>", drag)
        tl.bind("<B1-Motion>", drag)
        tl.bind("<ButtonRelease-1>", release)
        tl.bind("<Configure>", lambda e: draw_tl(now()))
        bar0_ = ttk.Frame(dlg, style="Head.TFrame", padding=sp(8))
        bar0_.pack(side="bottom", fill="x", before=tl)
        bar_ = flow_row(bar0_, style="Head.TFrame", gap=sp(6), rowgap=sp(6))
        bar_.pack(fill="x")
        bar_.add(tip(Btn(bar_, text="", icon="playpause", command=lambda: pl.cmd("cycle", "pause")),
                     "Играть / пауза."))
        bar_.add(ttk.Label(bar_, textvariable=pos_v, style="Bar.TLabel", width=21), gap=sp(8))
        step_v = tk.StringVar(value="5\u00a0с")
        def step_sec():
            tt = (step_v.get() or "").strip().lower().replace(",", ".")
            if ":" in tt:
                v = parse_tc(re.sub(r"[^\d:.]", "", tt))
                return v if v and v > 0 else 5.0
            m_ = re.search(r"(\d+(?:\.\d+)?)\s*([a-zа-яё]*)", tt)
            if not m_:
                return 5.0
            v, u = float(m_.group(1)), m_.group(2)
            if u.startswith(("ч", "h")):
                v *= 3600
            elif u.startswith(("м", "m")) and not u.startswith(("мс", "ms")):
                v *= 60
            return v if v > 0 else 5.0
        bar_.add(tip(Btn(bar_, text="−", command=lambda: pl.cmd("seek", -step_sec(), "relative+exact")),
                     "Назад на выбранный шаг."))
        cb_step = ttk.Combobox(bar_, textvariable=step_v, width=4, justify="center",
                               values=[f"{i}\u00a0с" for i in range(1, 11)] + ["30\u00a0с", "1\u00a0мин", "5\u00a0мин",
                                                                              "10\u00a0мин", "1\u00a0ч"])
        bar_.add(cb_step, keep=True)
        step_v.trace_add("write", lambda *_: cb_step.configure(width=max(3, len(step_v.get().strip()) + 1)))
        cb_step.bind("<Button-1>", lambda e: (e.widget.focus_force(), None)[1], add="+")
        bar_.add(tip(Btn(bar_, text="+", command=lambda: pl.cmd("seek", step_sec(), "relative+exact")),
                     "Вперёд на выбранный шаг."), keep=True)
        go_v = tk.StringVar()
        bar_.add(ttk.Label(bar_, text="Перейти к", style="Bar.TLabel"), gap=sp(16))
        e_go = ttk.Entry(bar_, textvariable=go_v, width=10, font="AD.Body")
        bar_.add(e_go, keep=True)
        def go_to(e=None):
            t_ = parse_tc(go_v.get() or "")
            if t_ is not None:
                go_v.set(fmt_time(t_)[:-3]); pl.cmd("seek", t_, "absolute")
        e_go.bind("<Button-1>", lambda e: (e.widget.focus_force(), None)[1], add="+")
        e_go.bind("<Return>", go_to)
        bar_.add(ttk.Checkbutton(bar_, text="Только центр (речь)", variable=only_c, style="Bar.TCheckbutton",
                                 command=lambda: pl.set("af", af())), gap=sp(16))
        def tick_():
            if not dlg.winfo_exists():
                return
            if not L["drag"]:
                c_ = now()
                if c_ is not None:
                    pos_v.set(fmt_ms(c_) + " / " + fmt_time(dur)[:-3])
                    draw_tl(c_)
            dlg.after(250, tick_)
        dlg.after(400, tick_)
        def light():
            b_en_play.select(L["which"] == "en"); b_ru_play.select(L["which"] == "ru")
        light()
        def switch(which_, t_, path_, info_):
            if which_ == L["which"] and path_ == L["path"] and t_["index"] == L["t"]["index"]:
                return
            c_ = now()
            L.update(t=t_, which=which_)
            if path_ == L["path"]:
                pl.set("aid", audio_order(info_, t_["index"]))
                pl.set("af", af())
            else:
                L["path"] = path_
                pl.load(path_, start=c_, aid=audio_order(info_, t_["index"]), af=af())
            dlg.title("Послушать: " + t_["label"])
            light()
        LISTEN.update(dlg=dlg, switch=switch)
        def close_():
            LISTEN["dlg"] = None
            b_en_play.select(False); b_ru_play.select(False)
            pl.close(); dlg.destroy()
        bar_.add(Btn(bar_, text="Закрыть", command=close_), gap=sp(16))
        dlg.protocol("WM_DELETE_WINDOW", close_)
        dlg.bind("<Escape>", lambda e: close_())

        def fit_min_(first=False):
            try:
                if not dlg.winfo_exists():
                    return
                if first:
                    dlg.update_idletasks()
                pad_, gap_r_ = sp(8), sp(6)
                units_ = []
                for w_, g_, keep_ in bar_._flow:
                    it_ = (g_, w_.winfo_reqwidth(), w_.winfo_reqheight())
                    if keep_ and units_:
                        units_[-1].append(it_)
                    else:
                        units_.append([it_])
                uw_ = [sum(i_[1] for i_ in u_) + sum(i_[0] for i_ in u_[1:]) for u_ in units_]
                inner_ = max([sp(420) - 2 * pad_] + uw_)
                rows_h, x_, rh_ = [], 0, 0
                for u_, w0_ in zip(units_, uw_):
                    if x_ and x_ + u_[0][0] + w0_ > inner_:
                        rows_h.append(rh_)
                        x_, rh_ = 0, 0
                    x_ += (u_[0][0] if x_ else 0) + w0_
                    rh_ = max([rh_] + [i_[2] for i_ in u_])
                rows_h.append(rh_)
                bar_h = sum(rows_h) + gap_r_ * (len(rows_h) - 1) + 2 * pad_
                mw_ = inner_ + 2 * pad_
                mh_ = bar_h + tl.winfo_reqheight() + sp(6) + sp(120)
                sw_, sh_ = screen_of(dlg)[2:]
                mw_ = min(mw_, sw_ - sp(16))
                mh_ = min(mh_, sh_ - uipx(UI_PAD_H) - sp(8))
                if tuple(dlg.minsize()) != (mw_, mh_):
                    dlg.minsize(mw_, mh_)
            except Exception:
                pass

        def fit_min_later_(*_):
            try:
                dlg.after(50, fit_min_)
            except Exception:
                pass
        dlg.after(150, lambda: fit_min_(True))
        step_v.trace_add("write", fit_min_later_)

    #@include gui_audio_only.py   — окно «Только звук»
    #@include gui_analyze.py   — окно «Анализ дорожек» (1.45)
    #@include gui_sample.py   — окно «Сэмпл»
    #@include gui_join.py   — окно «Объединить» (склейка готовых кусков)
    #@include gui_torrent.py   — окно «Из торрента» (часть фильма без скачивания целиком)
    b_join.configure(command=join_window)
    b_torr.configure(command=torrent_window)
    b_en_play.configure(command=lambda: listen("en"))
    b_ru_play.configure(command=lambda: listen("ru"))
    b_sample.configure(command=sample_window)

    def open_atmos_map_main():
        args = []
        film = state.get("en_src") or state.get("src")
        if film and os.path.isfile(film):
            args.append(film)
            e_, r_ = selected_en(), selected_ru()
            if e_ and e_.get("atmos"):
                args += ["--track", str(e_["index"])]
            if r_:
                args += ["--dub", r_.get("src") or film, "--dub-idx", str(r_["index"])]
        run_window("--atmosview", args, "Карта Atmos", root)
    b_amap.configure(command=open_atmos_map_main)

    def open_compare_main():
        args = []
        film = state.get("en_src") or state.get("src") or state.get("source")
        if film and os.path.isfile(film):
            args.append(film)
            e_ = selected_en()
            if e_:
                args += ["--a-track", str(e_["index"])]
            try:
                src_ = state.get("source") or film
                stem_ = os.path.splitext(os.path.basename(src_))[0]
                tag_ = " [RU Atmos]" if (e_ and (e_.get("atmos") or dtsx_objects(e_))) else " [RU]"
                out_ = os.path.join(out_dir(), stem_ + tag_ + ".mkv")
                if os.path.isfile(out_):
                    args += ["--b", out_]
            except Exception:
                pass
        run_window("--compare", args, "Сравнение дорожек", root)
    b_cmp.configure(command=open_compare_main)

    def open_trackinfo():
        run_window("--trackinfo", (), "Информация о дорожке", root)
    b_tinfo.configure(command=open_trackinfo)
    b_start.configure(command=start)
    b_resume.configure(command=lambda: (log("\n▶ Продолжение с прерванного этапа"), start()))
    b_cancel.configure(command=cancel)
    b_reset.configure(command=reset)
    b_replan.configure(command=replan)

    def ask_resume():
        d, fr_, bb_ = dlg_make(root, "Продолжить обработку")
        ttk.Label(fr_, text="Продолжить обработку?", style="H1.TLabel").pack(anchor="w")
        dlg_wrap(ttk.Label(fr_, text="Обработка этого фильма уже начата. Можно продолжить с того места, где она "
                                    "остановилась, или начать заново.\nПри новом начале разметка речи и правки плана "
                                    "ИИ сохраняются — заново считать ИИ не придётся.",
                          style="Card.TLabel", wraplength=sp(420), justify="left")).pack(fill="x", anchor="w",
                                                                                        pady=(sp(8), 0))
        res = {"v": None}

        def pick(v):
            res["v"] = v; d.destroy()
        bb_.add(Btn(bb_, text="Начать заново", kind="danger", command=lambda: pick("restart")))
        bb_.add(Btn(bb_, text="Отмена", command=d.destroy), right=True)
        b_ok = bb_.add(Btn(bb_, text="Продолжить", icon="play", kind="primary", command=lambda: pick("resume")),
                       right=True)
        dlg_keys(d, ok=lambda: pick("resume"), cancel=d.destroy)
        dlg_show(d, root, grab=True, focus=b_ok)
        root.wait_window(d)
        return res["v"]

    def restart():
        if not paths_ok(selected_en(), selected_ru()):
            return
        f = os.path.join(work_var.get(), "atmosdub_state.json")
        try:
            os.remove(f)
        except FileNotFoundError:
            pass
        except Exception as ex:
            messagebox.showerror("Начать заново", f"Не удалось сбросить пройденные этапы:\n{ex}", parent=root)
            return
        reset_steps()
        log("\n▶ Начато заново: пройденные этапы сброшены, разметка ИИ и правки плана сохранены")
        upd_resume()
        start()

    def main_click():
        m_ = MAIN_MODE["m"]
        if m_ == "stop":
            cancel()
        elif m_ == "resume":
            v_ = ask_resume()
            if v_ == "resume":
                log("\n▶ Продолжение с прерванного этапа"); start()
            elif v_ == "restart":
                restart()
        elif m_ == "start":
            if finished_here():
                if messagebox.askyesno("Собрать заново",
                                       "Этот фильм уже собран.\n\nСобрать его заново? Готовая разметка ИИ и правки "
                                       "плана сохранятся — заново ИИ считать не придётся.", parent=root):
                    restart()
                return
            start()
    b_main.configure(command=main_click)

    def finished_here():
        try:
            f = os.path.join(work_var.get(), "atmosdub_state.json")
            st_ = json.load(open(f, encoding="utf-8"))
            return st_.get("source") == state.get("source") and "mux" in st_.get("done", [])
        except Exception:
            return False

    def sync_main():
        try:
            if str(b_cancel.cget("state")) == "normal":
                m_, txt_, ic_, kd_, st_ = "stop", "Остановить", "stop", "danger", "normal"
            elif str(b_resume.cget("state")) == "normal" and str(b_start.cget("state")) == "normal":
                m_, txt_, ic_, kd_, st_ = "resume", "Продолжить", "play", "primary", "normal"
            else:
                m_, txt_, ic_, kd_, st_ = "start", "Старт", "play", "primary", str(b_start.cget("state"))
            key_ = (m_, st_)
            if MAIN_MODE.get("k") != key_:
                MAIN_MODE["k"], MAIN_MODE["m"] = key_, m_
                b_main.configure(text=txt_, state=st_)
                try:
                    b_main.configure(icon=ic_, kind=kd_)
                except Exception:
                    pass
        except Exception:
            pass
        root.after(250, sync_main)
    root.after(250, sync_main)
    b_dme_manual.configure(command=dme_manual)
    b_dme_folder.configure(command=lambda: open_folder(work_var.get()))
    def master_to_clip(work, parent):
        f_ = joc_dme_master(work or "")
        f_ = f_ if os.path.isfile(f_) else None
        if not f_:
            nt_ = joc_master_note(os.path.join(work or "", "film_ru.atmos"))
            messagebox.showinfo("Путь к мастеру", nt_ or "Мастера Atmos пока нет: он появится перед кодированием.",
                                parent=parent)
            return False
        root.clipboard_clear()
        root.clipboard_append(f_)
        return True

    def copy_master():
        if master_to_clip(work_var.get(), root):
            status_var.set("Путь к мастеру скопирован")
    b_dme_copy.configure(command=copy_master)

    def main_finished(out, problems):
        set_running(False)
        if maybe_shutdown(shut_var, root):
            return
        if problems:
            messagebox.showwarning("Готово, есть замечания",
                                   f"Фильм собран:\n{out}\n\nЗамечания проверки:\n• " + "\n• ".join(problems) +
                                   "\n\nПодробности — в журнале.", parent=root)
            nb.select(log_frame)
        elif messagebox.askyesno("Готово", f"Фильм собран и проверен:\n{out}\n\nОткрыть папку с фильмом?",
                                 parent=root):
            open_folder(os.path.dirname(out))

    def main_error(text):
        set_running(False)
        if maybe_shutdown(shut_var, root, text):
            return
        messagebox.showerror("Обработка фильма", text[:1500], parent=root)

    main_view.on_finished = main_finished
    main_view.on_error = main_error
    main_view.on_cancelled = lambda: set_running(False)
    main_view.can_resume = resume_ok

    def poll():
        try:
            while True:
                m = q.get_nowait()
                kind = m[0]
                if kind in ("log", "step", "progress", "dme", "delays", "ask", "ask_btn", "ranges", "subs_edit", "ai_plan", "steps_add",
                            "finished", "error", "cancelled", "kbd", "kbd_done"):
                    main_view.handle(m)
                    if kind == "dme" and not (len(m) > 3 and m[3]):
                        root.after(200, lambda: messagebox.showinfo(
                            "Кодирование Atmos",
                            "Мастер Atmos с русской речью готов.\n\nЗакодируйте его в Dolby Media Encoder по подсказке "
                            "на вкладке «Кодирование Atmos». Не закрывайте AtmosDub — программа сама увидит готовый "
                            "файл.", parent=root))
                elif kind == "bd_done":
                    set_running(False); status_var.set("")
                    if state.get("iso_mounted"):
                        iso_dismount(state.pop("iso_mounted"))
                    if m[1] in (0, 1) and os.path.exists(m[2]):
                        log("  Фильм с диска собран")
                        open_source(m[2])
                    else:
                        messagebox.showerror("Диск Blu-ray", "Не удалось собрать фильм с диска:\n" + m[3], parent=root)
                elif kind == "job_stopped":
                    set_running(False)
                    if state.get("iso_mounted"):
                        iso_dismount(state.pop("iso_mounted"))
                    for k_, (s_, _t) in list(main_view.state.items()):
                        if s_ in ("run", "wait"):
                            main_view.handle(("step", k_, "warn", "остановлено"))
                    main_view.set_all(0.0, "")
                    status_var.set("Остановлено")
                    log("Остановлено." + (" Незаконченный файл удалён." if m[1] else ""))
                elif kind == "msg":
                    messagebox.showinfo(m[1], m[2], parent=root)
                elif kind == "single_done":
                    _, ok_, out, tail = m
                    set_running(False)
                    if "remux" in main_view.rows:
                        main_view.handle(("step", "remux", "ok" if ok_ else "err", "готово" if ok_ else "ошибка"))
                    main_view.set_all(1.0 if ok_ else 0.0, "Готово" if ok_ else "")
                    status_var.set("Готово" if ok_ else "Ошибка")
                    if maybe_shutdown(shut_var, root):
                        pass
                    elif ok_:
                        log(f"=== Готово: {out} ===")
                        if messagebox.askyesno("Готово", f"Файл собран без склейки и перекодирования:\n{out}\n\n"
                                                         f"Открыть папку с файлом?", parent=root):
                            open_folder(os.path.dirname(out))
                    else:
                        log(tail)
                        messagebox.showerror("Сборка файла", "Не удалось собрать файл (mkvmerge):\n" + tail[-600:],
                                             parent=root)
                elif kind == "np_installed":
                    _, code, out = m
                    if out == "LATER":
                        messagebox.showinfo("Установка NumPy", "Новая версия NumPy загружена и будет подключена после "
                                                               "перезапуска программы.", parent=root)
                    elif code == 0:
                        log(out)
                        messagebox.showinfo("Установка NumPy", "NumPy установлен. Перезапустите программу, чтобы он "
                                                               "подключился.", parent=root)
                    else:
                        log(out)
                        messagebox.showerror("Установка NumPy", "Не удалось установить NumPy:\n" + out[-800:],
                                             parent=root)
                elif kind == "info_text":
                    _, t, text = m
                    try:
                        if t.winfo_exists():
                            t.delete("1.0", "end"); t.insert("end", text)
                    except tk.TclError:
                        pass
        except queue.Empty:
            pass
        root.after(100, poll)

    root.after(100, poll)

    def ask_close(parent, key, title, running, text_idle, text_run, btn=None):
        if not running and settings.get(key):
            return True
        d, fr_, bb_ = dlg_make(parent, title)
        ttk.Label(fr_, text=title, style="H1.TLabel").pack(anchor="w")
        dlg_wrap(ttk.Label(fr_, text=text_run if running else text_idle, style="Card.TLabel", wraplength=sp(380),
                          justify="left")).pack(fill="x", anchor="w", pady=(sp(8), 0))
        res = {"ok": False}
        off_ = tk.BooleanVar(value=False)
        if not running:
            bb_.add(ttk.Checkbutton(bb_, text="Больше не спрашивать", variable=off_))

        def ok_():
            res["ok"] = True
            if not running and off_.get():
                settings[key] = True; save_settings(settings)
            d.destroy()
        bb_.add(Btn(bb_, text="Отмена", command=d.destroy), right=True)
        b_ok = bb_.add(Btn(bb_, text=(btn or "Остановить и закрыть") if running else "Закрыть",
                           kind="danger" if running else "primary", command=ok_), right=True)
        dlg_keys(d, ok=None if running else ok_, cancel=d.destroy)
        dlg_show(d, parent, grab=True, focus=None if running else b_ok)
        parent.wait_window(d)
        return res["ok"]

    def on_close():
        p = state.get("pipe")
        smp_ = bool(state.get("sample_busy") and state["sample_busy"]())
        running = bool(p and p.is_alive()) or str(b_cancel.cget("state")) == "normal" or smp_
        srv_ = bool(not smp_ and not (p and p.is_alive()) and state.get("cloud") and state["cloud"]["busy"]())
        if not ask_close(root, "close_ask_off_main", "Закрыть AtmosDub?", running,
                         "Закрыть программу?",
                         "Разметка фильма идёт на вашем сервере. Если задание туда уже отправлено, оно продолжится и без "
                         "программы: следующий «Старт» этого фильма подключится к нему. Закрыть программу?\n"
                         "Чтобы остановить его, нажмите «Отмена» в окне «Расчёт на своём сервере»." if srv_ else
                         "Файл ещё собирается. Остановить сборку и закрыть программу?\nНезаконченный файл будет удалён."
                         if job_busy() else "Работа ещё идёт. Остановить её и закрыть программу?\n"
                         "Продолжить можно будет с того же этапа кнопкой «Продолжить».",
                         btn="Закрыть" if srv_ else None):
            return
        if p and p.is_alive():
            p.runner.kill()
        job_stop(4)
        if smp_:
            try:
                state["sample_stop"](6)
            except Exception:
                pass
        root.destroy()
    root.protocol("WM_DELETE_WINDOW", on_close)

    def first_check():
        if SETTINGS_NOTE["t"]:
            log(SETTINGS_NOTE["t"])
        miss, tm = missing_tools()
        if miss or np is None:
            log("Не хватает: " + ", ".join(miss + ([] if np is not None else ["numpy"])) +
                " — откройте «Инструменты».")
            tools_dialog(first_run=True)
        files = [a for a in argv if os.path.isfile(a)]
        if files:
            open_source(files[0])
    root.after(300, first_check)
    ASK_SECS = 60

    def timed_ask(parent, title, text, ev, res, default=True, secs=ASK_SECS, buttons=None):
        d, fr_, bb_ = dlg_make(parent, title)
        d.attributes("-topmost", True)
        ttk.Label(fr_, text=title, style="H1.TLabel").pack(anchor="w")
        dlg_wrap(ttk.Label(fr_, text=text, style="Card.TLabel", wraplength=sp(460), justify="left")).pack(
            fill="x", anchor="w", pady=(sp(8), 0))
        cnt_v = tk.StringVar()
        bb_.add(ttk.Label(bb_, textvariable=cnt_v, style="Muted.TLabel"))
        st_ = {"left": secs, "done": False, "stop": False}
        def answer(v, auto=False):
            if st_["done"]:
                return
            st_["done"] = True
            res["answer"] = v
            res["auto"] = auto
            ev.set()
            try: d.destroy()
            except Exception: pass
        btns_ = buttons or [(False, "Нет", None), (True, "Да", "primary")]
        main_ = None
        for v_, t_, k_ in btns_:
            b_ = bb_.add(Btn(bb_, text=t_, kind=k_ or "secondary", command=lambda v_=v_: answer(v_)), right=True)
            if k_ == "primary":
                main_ = (b_, v_)
        def_t = next((t_ for v_, t_, k_ in btns_ if v_ == default), str(default))
        if buttons and main_:
            dlg_keys(d, ok=lambda: answer(main_[1]))
        def tick():
            if st_["done"] or not d.winfo_exists():
                return
            if st_["stop"]:
                cnt_v.set(""); return
            if st_["left"] <= 0:
                answer(default, auto=True); return
            cnt_v.set(f"Через {st_['left']}\u00a0с будет выбрано «{def_t}»")
            st_["left"] -= 1
            d.after(1000, tick)
        def hold(e=None):
            st_["stop"] = True
            cnt_v.set("")
        d.bind("<Button-1>", hold, add="+")
        d.bind("<Key>", hold, add="+")
        d.protocol("WM_DELETE_WINDOW", lambda: answer(default))
        dlg_show(d, parent)
        tick()

    KBD = {"win": None, "left": 0, "done": False}

    def draw_keyboard(cv, cx, cy, k_=None):
        k_ = (sp(100) / 100.0) if k_ is None else k_
        q_ = lambda v: v * k_
        x0, y0, w, h = cx - q_(66), cy - q_(30), q_(132), q_(60)
        cv.create_rectangle(x0, y0, x0 + w, y0 + h, fill="#3a3a40", outline="#55555c", width=max(1, q_(2)))
        for row, (n, off) in enumerate(((10, 0), (9, 6), (8, 12))):
            for k in range(n):
                kx = x0 + q_(8 + off + k * 12)
                ky = y0 + q_(8 + row * 13)
                cv.create_rectangle(kx, ky, kx + q_(9), ky + q_(9), fill="#9a9aa3", outline="")
        cv.create_rectangle(x0 + q_(34), y0 + q_(47), x0 + w - q_(34), y0 + q_(54), fill="#9a9aa3", outline="")
        cv.create_oval(cx - q_(46), cy - q_(46), cx + q_(46), cy + q_(46), outline=ERRC, width=max(2, q_(7)))
        cv.create_line(cx - q_(32), cy + q_(32), cx + q_(32), cy - q_(32), fill=ERRC, width=max(2, q_(7)))

    def kbd_dialog(parent, secs, ev):
        kbd_close(now=True)
        d = tk.Toplevel(parent)
        d.title("Не трогайте клавиатуру и мышь")
        d.configure(bg=CARD)
        d.attributes("-topmost", True)
        KBD.update(win=d, left=secs, done=False)
        cv = tk.Canvas(d, width=sp(460), height=sp(130), bg=CARD, highlightthickness=0)
        cv.pack(fill="x", pady=(sp(16), 0))
        cv.bind("<Configure>", lambda e: (cv.delete("all"), draw_keyboard(cv, e.width // 2, sp(66))), add="+")
        fr_ = ttk.Frame(d, style="Card.TFrame", padding=(sp(24), sp(8), sp(24), sp(16)))
        fr_.pack(fill="both", expand=True)
        ttk.Label(fr_, text="Не трогайте клавиатуру и мышь", style="H1.TLabel").pack()
        dlg_wrap(ttk.Label(fr_, text=f"Сейчас программа запустит Dolby Media Encoder и введёт в него настройки. "
                                    f"Около {secs}\u00a0секунд не нажимайте клавиши, не двигайте мышь и не "
                                    f"переключайте окна — иначе нажатия уйдут не туда.",
                          style="Card.TLabel", wraplength=sp(400), justify="center", anchor="center")).pack(
            fill="x", pady=(sp(8), sp(12)))
        num_v = tk.StringVar(value="")
        try:
            big_f = tkfont.Font(root=d, family=ui_named_font("AD.Title", d).actual("family"),
                                size=UI_FONTS["AD.Title"][0] * 2, weight="bold")
        except Exception:
            big_f = "AD.Title"
        num_l = tk.Label(fr_, textvariable=num_v, bg=CARD, fg=ACC_H, font=big_f)
        note_v = tk.StringVar(value="")
        note_l = ttk.Label(fr_, textvariable=note_v, style="Muted.TLabel")
        def tick():
            if not d.winfo_exists() or KBD["done"]:
                return
            if KBD["left"] <= 0:
                num_v.set("…"); note_v.set("Ещё немного — Dolby Media Encoder дочитывает настройки; не трогайте "
                                           "клавиатуру и мышь")
                return
            num_v.set(str(KBD["left"]))
            note_v.set("секунд — не трогайте клавиатуру и мышь")
            KBD["left"] -= 1
            d.after(1000, tick)
        def ok_():
            if ev.is_set():
                return
            b_ok.pack_forget()
            num_l.pack(); note_l.pack()
            try:
                d.update_idletasks()
                if d.winfo_reqheight() > d.winfo_height():
                    d.geometry(f"{d.winfo_width()}x{min(d.winfo_reqheight(), screen_of(d)[3] - UI_PAD_H)}")
            except Exception:
                pass
            ev.set()
            tick()
        b_ok = Btn(fr_, text="ОК", kind="primary", width=8, command=ok_)
        b_ok.pack()
        d.bind("<Return>", lambda e: (ok_() if not ev.is_set() else None, "break")[1])
        auto_v = tk.StringVar()
        auto_l = ttk.Label(fr_, textvariable=auto_v, style="Muted.TLabel")
        auto_l.pack(side="bottom", anchor="e", pady=(sp(8), 0))
        wait_ = {"left": ASK_SECS}
        def auto_tick():
            if ev.is_set() or not d.winfo_exists():
                try: auto_l.destroy()
                except Exception: pass
                return
            if wait_["left"] <= 0:
                auto_l.destroy(); ok_(); return
            auto_v.set(f"«ОК» нажмётся само через {wait_['left']}\u00a0с")
            wait_["left"] -= 1
            d.after(1000, auto_tick)
        auto_tick()
        d.protocol("WM_DELETE_WINDOW", lambda: ok_() if not ev.is_set() else kbd_close(now=True))
        dlg_show(d, parent, minw=sp(360), minh=sp(300))
        d.lift(); d.focus_force()

    def kbd_close(now=False):
        d = KBD.get("win")
        KBD["done"] = True
        if d is None:
            return
        KBD["win"] = None
        try:
            if not d.winfo_exists():
                return
            if now:
                d.destroy(); return
            for w in d.winfo_children():
                w.destroy()
            ttk.Label(d, text="✓  Готово — можно пользоваться компьютером", style="H1.TLabel",
                      padding=(sp(32), sp(24))).pack(expand=True)
            d.after(1500, d.destroy)
        except Exception:
            pass

    def center_on(win, parent=None):
        win.update_idletasks()
        w, h = win.winfo_reqwidth(), win.winfo_reqheight()
        par = parent if parent is not None and parent.winfo_viewable() else None
        if par is not None:
            px, py, pw, ph = par.winfo_rootx(), par.winfo_rooty(), par.winfo_width(), par.winfo_height()
        else:
            px, py, pw, ph = screen_primary(win)
        x = px + (pw - w) // 2
        y = py + (ph - h) // 2
        win.geometry(f"+{x}+{y}")



    CHECK_TIPS = [
        ("Выключить компьютер",
         "Когда обработка закончится, компьютер выключится. Перед выключением идёт обратный отсчёт 60 с — его можно "
         "отменить. При каждом запуске программы галочка снята."),
        ("Проверить результат",
         "После кодирования сверяет новую дорожку с оригиналом: целостность и длину, громкость каналов и объектов, "
         "уровень диалога, русскую речь в центре. Занимает несколько минут."),
        ("Удалять временные файлы",
         "После сборки удаляет из рабочей папки разобранный Atmos и промежуточные файлы — десятки гигабайт. Без "
         "галочки файлы остаются: переделать фильм будет быстрее, но место занято."),
        ("Удалить временные файлы",
         "После сборки удаляет из рабочей папки разобранный Atmos и промежуточные файлы — десятки гигабайт. Без "
         "галочки файлы остаются: переделать фильм будет быстрее, но место занято."),
        ("Добавить субтитры на иностранную речь",
         "Находит места, где в озвучке осталась речь без перевода (комментатор, песня, телевизор), и добавляет на "
         "них русские принудительные субтитры. Если готовой строки нет в русских субтитрах, текст переводится без "
         "интернета.\n\nОграничения: песню или шум функция может принять за речь, машинный перевод проще "
         "человеческого. Рекомендуем проверять строки перед сборкой."),
        ("Показать найденные субтитры",
         "Перед сборкой открывает окно с видео и найденными строками: можно прослушать каждое место, исправить текст "
         "и время, удалить лишнее. Без галочки строки добавляются как есть."),
        ("Убрать эхо английской речи",
         "Запасной режим. Центр целиком берётся из русской озвучки (речь вместе с её музыкой и эффектами). Во всех "
         "остальных каналах и объектах Atmos остаётся оригинал, но из них нейросеть убирает отклик английской речи "
         "центра — эхо, «растяжку» голоса. Своя речь каналов (рация, ТВ, голос сбоку), музыка и эффекты остаются. "
         "Без разметки и плана — быстрее. Работает с Atmos и с 5.1 / 7.1.\n\nОтличие от «Речь в центре и по бокам»: "
         "там центр — музыка и эффекты оригинала + русская речь, и речь меняется ещё и во фронте и по бокам. Обе "
         "галочки сразу не ставятся.\n\nОпасения: в центре — музыка и эффекты озвучки, а не оригинала; английская "
         "речь, звучащая сбоку сама по себе (не эхо центра), остаётся."),
        ("Речь в центре и по бокам",
         "Главный режим. Музыка, эффекты и движение объектов — из оригинала, речь — русская. Нейросеть вырезает "
         "английскую речь и её эхо из всех объектов Atmos (центр, фронт, бока) и ставит туда русскую речь, "
         "вырезанную из тех же каналов озвучки, с эхом той же «комнаты», что у английской. Куски озвучки целиком не "
         "берутся.\n\nТри этапа: 1) разметка — нейросеть Kim по всему фильму ищет, где какая речь; 2) план — где "
         "речь заменяется, где остаётся оригинал; окно с картой, «Как будет» (10 с готового звука с видео), через 60 "
         "с работа идёт дальше сама; 3) сборка по плану. Озвучка «только голос» — замена только там, где в ней есть "
         "русская речь. Работает с Atmos и с 5.1 / 7.1. Включена при запуске, если ИИ установлен.\n\nОпасения: где "
         "ИИ не отделит английскую речь — она тихо слышна под русской; пение и крики ИИ тоже считает голосом — в "
         "таких местах они берутся из озвучки. Долго: на фильм — часы; на видеокарте NVIDIA RTX с ускорителем "
         "TensorRT быстрее."),
        ("Оригинал TrueHD 5.1 без Atmos",
         "Если оригинал — Dolby TrueHD 5.1 без Atmos, готовая дорожка тоже будет TrueHD 5.1: без потерь, все каналы, "
         "кроме центра, — точная копия оригинала. Кодирует ffmpeg за минуты, без Dolby Media Encoder; после "
         "кодирования поток проверяет truehdd, ошибки — в журнал. Дорожка в 3–4 раза больше, чем в DD+. Без галочки "
         "— Dolby Digital Plus 5.1 (сжатие с потерями, играет везде). На Atmos не влияет; 7.1 ffmpeg не умеет — там "
         "FLAC, или TrueHD 7.1 через DME (подгалочка ниже).\n\nОпасения: кодировщик TrueHD в ffmpeg "
         "экспериментальный — на компьютере звучит идеально, но отдельные саундбары и ресиверы на его потоке могут "
         "щёлкать или пропадать. Проверьте на своей технике кусок фильма; если щелчки — снимите галочку. Через "
         "обычный ARC телевизора TrueHD не проходит (нужен HDMI напрямую или eARC)."),
        ("Кодировать TrueHD через Dolby Media Encoder",
         "Для оригинала TrueHD без Atmos (5.1 и 7.1) готовую дорожку кодирует не ffmpeg, а Dolby Media Encoder — "
         "официальный кодировщик Dolby: его поток понимают все саундбары и ресиверы, и он умеет TrueHD 7.1 (без него "
         "7.1 — FLAC). Программа сама готовит каналы с русским центром, делает пресет (уровень диалога — как у "
         "оригинала) и запускает кодировщик DME без его окна — как для Atmos. Нужна галочка «Кодировать в Dolby "
         "Media Encoder автоматически».\n\nОпасения: дольше, чем ffmpeg; нужна своя лицензия DME. Если без окна не "
         "получится, программа сама запустит окно DME — тогда 60 секунд нельзя трогать клавиатуру и мышь. Функция "
         "новая: если DME не примет задание, программа закодирует без него (ffmpeg TrueHD, для 7.1 — FLAC) и "
         "запишет в журнал, что не так."),
        ("Кодировать в Dolby Media Encoder автоматически",
         "Программа кодирует сама, без окна Dolby Media Encoder: запускает его кодировщик с параметрами из оригинала "
         "и ждёт готовый файл — клавиатурой и мышью можно пользоваться. Если так не получится (нет кодировщика или "
         "лицензии, кодировщик не запустился), программа скрыто запускает окно DME и сама его настраивает — тогда "
         "попросит 60 секунд не трогать клавиатуру и мышь. Если кодировщик отверг сам файл, окно DME не "
         "запускается — там была бы та же ошибка; причина — в журнале. Без галочки — кодируете сами по шпаргалке."),
        ("Выравнивать русскую речь",
         "Если музыка и эффекты в озвучке тише или громче, чем в оригинале, громкость русской речи меняется на ту же "
         "разницу: речь не тонет и не выделяется. Озвучка без музыки и эффектов всегда выравнивается по английской "
         "речи оригинала."),
        ("Только центр",
         "Воспроизводить только центральный канал, где звучит почти вся речь. Удобно, чтобы понять, чей голос в "
         "дорожке."),
        ("Больше не показывать", "Это окно больше не будет появляться само."),
        ("Больше не спрашивать", "Закрывать без подтверждения. Если идёт обработка, программа всё равно спросит."),
        ("останавливать после строки", "Видео остановится в конце выбранной строки субтитров."),
        ("Эффекты — звук сверху", "Искать места, где больше всего звука сверху, баса и тылов."),
        ("Движение — объекты", "Искать места, где объекты Atmos больше всего движутся."),
        ("Исходную дорожку", "Добавить в готовый фильм и оригинальную дорожку без изменений."),
        ("Дорожку озвучки", "Добавить в готовый фильм и исходную озвучку без изменений."),
        ("Искать речь в каждом объекте Atmos отдельно",
         "Модель ИИ ищет речь в каждом объекте Atmos отдельно, затем в каналах. Точнее, особенно когда голос — "
         "отдельный объект, но разметка идёт дольше."),
        ("Сохранить временные файлы",
         "Не удалять рабочую папку сэмпла: мастер Atmos, дорожки и прослушанные в плане фрагменты. Пригодится, чтобы "
         "разобрать сложное место; занимает несколько гигабайт."),
        ("Сохранить звук после каждого шага ИИ",
         "В рабочей папке появится папка «Шаги ИИ»: звук после каждого шага сборки (вычитание английского, дорисовка "
         "музыки, русская речь и т. д.). Помогает понять, на каком шаге появился изъян. Только для сэмпла до 10 "
         "минут."),
        ("Отделять музыку от речи",
         "Где модель Kim приняла за речь почти весь звук канала или объекта, этот звук заново разделяет BS-RoFormer; "
         "речью остаётся только то, что голосом признают обе модели."),
        ("Русская речь двумя моделями",
         "Русский голос выделяют две модели ИИ; голосом считается только то, что нашли обе. В русской речи меньше "
         "музыки озвучки, но разметка идёт дольше."),
        ("Результат тоже TrueHD",
         "Для оригинала TrueHD без Atmos результат кодируется в TrueHD без потерь. Без галочки — в Dolby Digital "
         "Plus."),
        ("Запомнить", "Сохранять готовые фильмы в эту папку без вопроса."),
        ("Установить по умолчанию", "Сохранять готовые фильмы в эту папку без вопроса."),
        ("сразу слушать «Как будет»",
         "При переходе кнопками ◀ ▶ сразу воспроизводить место так, как оно прозвучит в фильме."),
        ("только выделенная дорожка",
         "«Как будет» и «Оригинал» играют только выделенную дорожку или объекты, а не весь звук."),
        ("главная", "Эта дорожка включается при открытии фильма."),
        ("из файла:", "Взять из своего файла."),
        ("без субтитров по умолчанию", "При открытии фильма субтитры не включаются."),
    ]
    BTN_TIPS = [
        ("Модели ИИ",
         "Какие модели ИИ ищут речь: основная, дополнительные для всего фильма и для трудных мест. Здесь же можно "
         "добавить свою модель."),
        ("Объединить",
         "Склеить готовые фрагменты фильма в один файл без перекодирования. Фрагменты должны идти подряд: конец "
         "одного — начало следующего."),
        ("Открыть фильм",
         "Открыть фильм (MKV, MP4, M2TS), диск Blu-ray или его образ (.iso). Фильм с диска собирается в MKV без "
         "перекодирования. Файл можно также перетащить на значок программы."),
        ("Информация о файле", "Подробные сведения о фильме: HDR, Dolby Vision, Atmos, все дорожки и субтитры."),
        ("Информация о дорожке",
         "Отчёт о готовой русской дорожке Atmos — своей или сторонней: громкость, замена речи, синхронность с "
         "озвучкой и остатки английской речи."),
        ("Сэмпл",
         "Обработать короткий фрагмент фильма, чтобы оценить результат до обработки всего фильма. Там же — поиск "
         "зрелищных моментов, «Карта Atmos» и «Только звук»."),
        ("Старт", "Начать обработку фильма с выбранными дорожками и параметрами."),
        ("Продолжить", "Продолжить обработку с прерванного этапа. Готовые этапы не повторяются."),
        ("Здесь — из озвучки",
         "Взять выделенный фрагмент целиком из озвучки, вместе с её музыкой и эффектами. Для мест, где ИИ не "
         "распознал английскую речь (рация, обработанный голос). Лучше выделять коротко — на пару секунд."),
        ("Здесь — замена речи",
         "На выделенном фрагменте английская речь заменяется русской; музыка и эффекты остаются из оригинала."),
        ("Здесь — оригинал", "Выделенный фрагмент остаётся как в оригинале."),
        ("Как в озвучке",
         "Подобрать громкость русского голоса на выделенном фрагменте так, чтобы соотношение голоса и фона было как "
         "в озвучке."),
        ("Поправить план ИИ",
         "Фильм уже сделан, а послушав, хочется что-то поменять: откроется план ИИ, можно поправить места и собрать "
         "заново. Разметка ИИ, склейки и сдвиг не повторяются — только разложение Atmos (≈ 10 мин), сборка, DME и "
         "MKV."),
        ("Остановить", "Остановить обработку. Сделанное сохранится — позже можно нажать «Продолжить»."),
        ("Начать заново",
         "Начать обработку фильма с начала. Временные файлы создаются заново; разметка речи и правки плана ИИ "
         "сохраняются."),
        ("Инструменты",
         "Компоненты, нужные AtmosDub: что установлено, версии, обновления и установка всего нужного одной кнопкой."),
        ("О программе", "Возможности программы, версия и авторы."),
        ("Начало здесь", "Поставить начало фрагмента в текущую позицию плеера."),
        ("Конец здесь", "Поставить конец фрагмента в текущую позицию плеера."),
        ("Только звук",
         "Тот же отрезок (или весь фильм) — только звук: дорожки как есть, каналы по отдельным WAV, объекты Atmos по "
         "файлам или мастер для DME; «Объединить» — две дорожки сразу в звук."),
        ("Карта Atmos",
         "Объёмная комната с фильмом на экране: где и на какой высоте звучит каждый объект Atmos и как он движется. "
         "Можно выбрать схему колонок, вращать комнату и слушать отдельные объекты."),
        ("Сравнить дорожки",
         "Сравнить две дорожки — например, оригинал (A) и результат (B) — по каждому каналу и объекту Atmos. "
         "Различия подсвечены; Tab переключает A и B при прослушивании."),
        ("Добавить звук из файла",
         "Положить в фильм звук из отдельного файла (другой дубляж, комментарий) — как есть, не «по умолчанию». "
         "Субтитры добавляются в окне «Субтитры»."),
        ("Добавить субтитры из файла", "Добавить субтитры из файла (.srt, .ass, .sup, .idx, .vtt)."),
        ("Русские forced",
         "Отметить русские принудительные субтитры: оставить, принудительные, по умолчанию. Остальные отметки не "
         "меняются."),
        ("Голос озвучки",
         "Выделить из озвучки на фрагменте только голос и сохранить его отдельным файлом — чтобы проверить озвучку "
         "без музыки и эффектов."),
        ("Без русского", "Прослушать выделенное без русской речи — слышно, что осталось от английской."),
        ("Весь фильм", "Показать на карте весь фильм целиком."),
        ("Всё верно, начать", "Параметры проверены — начать обработку."),
        ("Всё равно сделать", "Начать обработку, несмотря на предупреждения."),
        ("Добавить новой строкой", "Добавить исправленный текст отдельной строкой субтитров."),
        ("Добавить свою модель",
         "Подключить свою модель Music-Source-Separation-Training: файл настроек (.yaml) и файл модели."),
        ("Дубляж", "Прослушать выделенное в озвучке."),
        ("ИИ: повторный поиск речи", "Ещё раз найти речь на выделенном фрагменте и добавить то, что не было найдено."),
        ("Как будет", "Послушать выделенное так, как оно будет звучать в готовом фильме."),
        ("Каналы и объекты", "Показать или скрыть строки каждого канала и объекта Atmos."),
        ("Конец = сейчас", "Конец выделения — текущее место плеера."),
        ("Копировать путь к мастеру", "Скопировать путь к мастеру Atmos, чтобы вставить его в Dolby Media Encoder."),
        ("На всех дорожках", "Выделить этот же фрагмент на всех дорожках."),
        ("Начало = сейчас", "Начало выделения — текущее место плеера."),
        ("Не выключать", "Отменить выключение компьютера."),
        ("Не добавлять эти субтитры", "Собрать фильм без найденных субтитров на иностранную речь."),
        ("Не дополнять форсы", "Оставить принудительные субтитры без изменений."),
        ("Описание моделей", "Как работает каждая модель ИИ и какую для чего выбрать."),
        ("Оригинал", "Послушать выделенное в оригинале."),
        ("Оставить окно", "Не собирать сейчас: план останется открытым — посмотреть, поправить и собрать кнопкой "
                          "«Собрать по плану»."),
        ("Открыть рабочую папку", "Открыть рабочую папку: мастер, файлы Dolby Media Encoder, журналы."),
        ("Открыть папку", "Открыть папку с файлами."),
        ("Отменить последнюю", "Отменить последнюю правку плана."),
        ("Перейти", "Перейти к указанному времени."),
        ("Показать окно DME", "Показать окно Dolby Media Encoder."),
        ("Посмотреть с видео", "Посмотреть выделенное с видео так, как будет в готовом фильме."),
        ("Поставить", "Поставить на выделенном указанную громкость русского голоса."),
        ("Применить к строке", "Заменить текст выбранной строки субтитров исправленным."),
        ("Сбросить", "Вернуть значения по умолчанию."),
        ("Скачать", "Загрузить и установить компонент."),
        ("Слои", "Какие слои показывать на карте плана."),
        ("Собрать по плану", "Закрыть план и собрать звук по нему."),
        ("Создать ярлык на рабочем столе",
         "Создать на рабочем столе ярлык AtmosDub; фильм можно перетаскивать прямо на него."),
        ("Убрать все правки", "Удалить все ручные правки плана."),
        ("Убрать выбранные", "Не добавлять выбранные субтитры."),
        ("Удалить выбранные", "Удалить выбранные строки субтитров."),
        ("Удалить правки на выделенном", "Убрать правки плана на выделенном фрагменте."),
        ("Указать готовый файл", "Указать файл, закодированный в Dolby Media Encoder вручную."),
        ("Целиком", "Выделить весь фильм."),
        ("Эффекты (оригинал)", "Найти зрелищные моменты: звук сверху, бас, тыловые каналы, движение объектов Atmos."),
        ("↻ Ещё раз", "Послушать выделенное ещё раз."),
        ("■ Стоп", "Остановить воспроизведение."),
        ("▲ Выше", "Поднять выше в списке."),
        ("▼ Ниже", "Опустить ниже в списке."),
        ("+ 2 с", "Вперёд на 2 секунды."),
        ("− 2 с", "Назад на 2 секунды."),
        ("Все", "Отметить все."),
        ("Ничего", "Снять все отметки."),
    ]
    TIPW = {"w": None}

    def _tip_text(w):
        if getattr(w, "_tip", None):
            return w._tip
        try:
            t_ = str(w.cget("text")).replace("\n", " ")
        except Exception:
            return None
        for k, v in (BTN_TIPS if isinstance(w, Btn) else CHECK_TIPS):
            if t_.startswith(k):
                return v
        return None

    def _tip_make(wd, xr, yr):
        txt = _tip_text(wd)
        if not txt:
            return None
        t_ = tk.Toplevel(wd)
        t_.overrideredirect(True)
        t_.configure(bg=BORDER)
        tk.Label(t_, text=txt, bg=HEAD, fg=TXT, font="AD.Small", justify="left", wraplength=sp(380),
                 padx=sp(10), pady=sp(7)).pack(padx=1, pady=1)
        tip_place(t_, xr, yr)
        t_.bind("<Leave>", TIPC.leave, add="+")
        TIPW["w"] = t_
        return t_

    TIPC = TipCtl(_tip_make, on_hide=lambda: TIPW.update(w=None))

    def _tip_show(e):
        TIPC.enter(e)

    def _tip_hide(e=None):
        if e is not None and "Leave" in str(getattr(e, "type", "")):
            TIPC.leave(e)
        else:
            TIPC.hide()

    TIP_HOOK["show"], TIP_HOOK["hide"] = _tip_show, _tip_hide

    def tip(w, text):
        try:
            w._tip = text
        except Exception:
            pass
        return w
    tip(b_torr, "Скачать из торрента только нужный фрагмент фильма (со всеми дорожками, без перекодирования) — "
                "не качая фильм целиком. Готовый фрагмент открывается здесь же.")
    tip(b_keep, "Какие дорожки положить в готовый фильм вместе с новой русской: оригинал и исходную озвучку как "
                "есть, другие дорожки фильма, звук из своих файлов (другой дубляж, комментарий). ▲▼ — порядок "
                "дорожек в фильме.")
    tip(b_subs, "Какие субтитры оставить, какие сделать принудительными (плеер покажет их сам) и какие — по "
                "умолчанию. Можно добавить свои субтитры из файлов (.srt, .ass, .sup …).")
    tip(b_extras, "Главы — из фильма, из своего файла (.xml, .txt) или без глав. Обложка — из фильма, своя картинка "
                  "(.jpg, .png) или без обложки. Шрифты и другие вложения фильма остаются.")
    tip(b_en_file, "Взять оригинал из отдельного файла (например, Atmos отдельно от видео). Файл должен быть от "
                   "этой же версии фильма.")
    tip(b_ru_file, "Взять озвучку из отдельного файла (.ac3, .mka, .dts …). Подходит и голос без музыки и эффектов "
                   "(«только голос») — программа распознает его сама.")
    tip(b_en_play, "Послушать выбранную дорожку оригинала.")
    tip(b_ru_play, "Послушать выбранную дорожку озвучки.")
    tip(b_models, "Как менять речь (с ИИ или без), громкость русской речи и какие модели ИИ ищут речь. Общее с "
                  "окном «Сэмпл».")
    tip(b_thd, "Оригинал Dolby TrueHD без Atmos: результат тоже TrueHD без потерь (ffmpeg или Dolby Media Encoder) или "
               "Dolby Digital Plus.")
    tip(b_film_dir, "Куда сохранить готовый фильм. Без «Запомнить» — спрашивается для каждого фильма.")
    tip(b_work, "Папка для временных файлов: разложенный Atmos, мастер, файлы DME — это десятки гигабайт. Лучше на "
                "диске, где много места.")
    root.bind_class("TCheckbutton", "<Enter>", _tip_show, add="+")
    root.bind_class("TCheckbutton", "<Leave>", _tip_hide, add="+")
    root.bind_class("TCheckbutton", "<ButtonPress>", _tip_hide, add="+")
    root.bind_class("TRadiobutton", "<Enter>", _tip_show, add="+")
    root.bind_class("TRadiobutton", "<Leave>", _tip_hide, add="+")
    root.bind_class("TRadiobutton", "<ButtonPress>", _tip_hide, add="+")

    def fit_main():
        try:
            root.update_idletasks()
            panes_natural()
            root.update_idletasks()
            sx, sy, sw, sh = screen_primary(root)
            w = min(sw - uipx(8), max(uipx(1200), root.winfo_reqwidth()))
            h = min(sh - uipx(80), max(uipx(860), root.winfo_reqheight() + uipx(8)))
            x, y = sx + max(0, (sw - w) // 2), sy + max(0, (sh - uipx(60) - h) // 2)
            root.geometry(f"{w}x{h}+{x}+{y}")
        except Exception:
            pass
        root.deiconify()
        root.lift()
    fit_main()
    startup_stage("главное окно построено")
    root.after_idle(startup_done)

    def own_py_start():
        try:
            own_py_startup()
        except Exception as ex:
            act_log("python", f"свой Python: {ex}")
    root.after(4000, own_py_start)

    def trt_offer():
        try:
            if settings.get("trt_offer_off") or kim_trt_ready() or not _trt_gpu_ok():
                return
        except Exception:
            return
        if any(isinstance(w_, tk.Toplevel) and w_.winfo_viewable() for w_ in root.winfo_children()):
            root.after(3000, trt_offer)
            return
        g = (_bstate().get("gpu") or "видеокарта NVIDIA")
        a = dlg_ask(root, "Ускорение ИИ на видеокарте NVIDIA",
                   f"Для видеокарты {g} можно установить ускоритель NVIDIA TensorRT (около {KIM_TRT_GB:g}\u00a0ГБ, один "
                   "раз).\n\nРазметка речи — самый долгий этап — пойдёт примерно в 2,5 раза быстрее. Звук от этого "
                   "не меняется.\n\nОткрыть окно «Инструменты», чтобы установить ускоритель?",
                   [("never", "Больше не предлагать", None), ("later", "Не сейчас", None),
                    ("yes", "Открыть «Инструменты»", "primary")],
                   head="Ускорение ИИ на видеокарте NVIDIA", cancel="later")
        if a == "never":
            settings["trt_offer_off"] = True; save_settings(settings)
        elif a == "yes":
            tools_dialog()
    root.after(1500, trt_offer)

    def app_update(manual=False, parent=None, known=None):
        parent = parent or root
        res = {}
        if known is not None:
            res["info"] = known

        def work():
            if known is not None:
                return
            try:
                res["info"] = app_update_check()
            except Exception as ex:
                res["err"] = f"{ex}"
                act_log("обновление", f"ошибка проверки: {ex}")
        th = threading.Thread(target=work, daemon=True, name="обновление")
        th.start()

        def par():
            for w_ in (parent, root):
                try:
                    if w_ is not None and w_.winfo_exists():
                        return w_
                except Exception:
                    pass
            return None

        def wait():
            if th.is_alive():
                root.after(300, wait); return
            pw = par()
            if pw is None:
                return
            if res.get("err"):
                if manual:
                    messagebox.showerror("Обновление", "Не удалось проверить обновления:\n" + res["err"][-600:] +
                                         "\n\nПодробности — в журнале (папка logs).", parent=par())
                return
            info = res.get("info")
            if not info:
                if manual:
                    messagebox.showinfo("Обновление", f"Установлена последняя версия: {VERSION_LABEL}.", parent=par())
                return
            if not manual and settings.get("upd_skip") == info["ver"]:
                return
            if not manual and any(isinstance(w_, tk.Toplevel) and w_.winfo_viewable() for w_ in root.winfo_children()):
                root.after(5000, lambda: app_update(False, known=info)); return
            single = "EMBEDDED_FILES" in globals()
            msg = f"Вышла новая версия AtmosDub {info['ver']} (у вас {VERSION_LABEL}).\n\n"
            if info.get("notes"):
                msg += "Что нового:\n" + info["notes"][:1500] + "\n\n"
            msg += ("Обновить сейчас? Программа скачает новую версию, закроется и откроется уже новой. "
                    "Настройки, инструменты и рабочие папки останутся." if single else
                    "Вы запускаете программу из исходников (AtmosDubl.pyw + app) — они не заменятся. "
                    f"Скачать новую версию одним файлом ({info['name']}) рядом?")
            btns_ = ([] if manual else [("skip", "Пропустить эту версию", None)]) + \
                [("later", "Не сейчас", None), ("yes", "Обновить" if single else "Скачать", "primary")]
            a = dlg_ask(pw, "Обновление AtmosDub", msg, btns_, head=f"Новая версия AtmosDub {info['ver']}",
                       cancel="later")
            if a == "skip":
                settings["upd_skip"] = info["ver"]; save_settings(settings); return
            if a != "yes":
                return
            def busy_():
                p_ = state.get("pipe")
                return bool(p_ and p_.is_alive()) or str(b_cancel.cget("state")) == "normal" or \
                    bool(state.get("sample_busy") and state["sample_busy"]())
            if single and busy_():
                messagebox.showwarning("Обновление", "Идёт обработка. Обновите программу, когда она закончится: "
                                       "«Инструменты» → «Проверить обновления».", parent=par())
                return
            w = tk.Toplevel(root)
            w.title("Обновление AtmosDub"); w.configure(bg=BG)
            w.transient(root)
            lv = tk.StringVar(value=f"Загрузка AtmosDub {info['ver']}…")
            ttk.Label(w, textvariable=lv, style="TLabel").pack(anchor="w", padx=sp(16), pady=(sp(16), sp(8)))
            pb_ = ttk.Progressbar(w, length=sp(360), maximum=1.0)
            pb_.pack(fill="x", padx=sp(16), pady=(0, sp(16)))
            dlg_show(w, root)
            r2 = {}

            def dl():
                try:
                    r2["path"] = app_update_install(info, lambda f: r2.__setitem__("f", f))
                except Exception as ex:
                    r2["err"] = f"{ex}"
                    act_log("обновление", f"ошибка скачивания: {ex}")
            th2 = threading.Thread(target=dl, daemon=True, name="обновление")
            th2.start()

            def wait2():
                if th2.is_alive():
                    try:
                        pb_["value"] = r2.get("f", 0.0)
                    except Exception:
                        pass
                    root.after(150, wait2); return
                try: w.destroy()
                except Exception: pass
                if r2.get("err"):
                    messagebox.showerror("Обновление", "Не удалось загрузить новую версию:\n" + r2["err"][-600:] +
                                         "\n\nПодробности — в журнале (папка logs).", parent=par())
                    return
                if not single:
                    messagebox.showinfo("Обновление", f"Новая версия сохранена:\n{r2['path']}", parent=par())
                    return
                if busy_():
                    messagebox.showinfo("Обновление", f"Новая версия загружена:\n{r2['path']}\n\nИдёт обработка — "
                                        "программа не переключается. Когда она закончится: «Инструменты» → «Проверить "
                                        "обновления».", parent=par())
                    return
                try:
                    app_update_switch(r2["path"])
                except Exception as ex:
                    messagebox.showerror("Обновление", f"Новая версия загружена, но не запустилась: {ex}\n\n"
                                         f"Запустите её вручную:\n{r2['path']}", parent=par())
                    return
                root.destroy()
            wait2()
        wait()
    root.after(3000, lambda: threading.Thread(target=app_update_finish, daemon=True).start())
    if not settings.get("upd_off") and not TEST_MODE:
        root.after(6000, lambda: app_update(False))
    if TEST_MODE:
        for w_ in (b_start, b_resume, b_replan, b_reset, b_main, b_cmp, b_join):
            try:
                w_.pack_forget()
            except Exception:
                pass
        try:
            vsplit.only_a()
        except Exception:
            pass
        hint_var.set("Проба: откройте фильм, выберите оригинал и озвучку, нажмите «Сэмпл».")

    root.mainloop()
