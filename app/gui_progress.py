    def dlg_wrap(lbl, minw=None, pad=None):
        mw_, pd_ = (sp(120) if minw is None else minw), (sp(4) if pad is None else pad)

        def conf(e=None):
            try:
                if getattr(lbl.winfo_toplevel(), "_dlg_pending", False):
                    return
                W_ = int(e.width if e is not None else lbl.winfo_width())
                w_ = max(mw_, W_ - pd_)
                wl0 = int(float(str(lbl.cget("wraplength") or 0)))
                if 0 < w_ < wl0 and lbl.winfo_reqwidth() <= W_:
                    return
                if abs(wl0 - w_) > 2:
                    lbl.configure(wraplength=w_)
            except Exception:
                pass
        lbl.bind("<Configure>", conf, add="+")
        try:
            lbl.winfo_toplevel().__dict__.setdefault("_dlg_wraps", []).append(conf)
            lbl.winfo_toplevel().__dict__.setdefault("_dlg_texts", []).append(lbl)
        except Exception:
            pass
        return lbl

    def dlg_bar(parent, style="Card.TFrame", gap=None, rowgap=None):
        g_ = sp(8) if gap is None else gap
        rg_ = sp(6) if rowgap is None else rowgap
        fr = ttk.Frame(parent, style=style, height=1)
        fr._items, fr._job, fr._last = [], None, None

        def layout():
            fr._job = None
            try:
                if not fr.winfo_exists():
                    return
                W = fr.winfo_width()
                free = W <= 1
                if free:
                    W = 10 ** 6
                its = [(w_, r_, w_.winfo_reqwidth(), w_.winfo_reqheight()) for w_, r_ in fr._items
                       if w_.winfo_exists() and not getattr(w_, "_bar_hidden", False)]
                for w_, r_ in fr._items:
                    if w_.winfo_exists() and getattr(w_, "_bar_hidden", False):
                        w_.place_forget()
                rows, cur, x = [], [], 0
                for it in its:
                    need = it[2] + ((sp(16) if (it[1] and not cur[-1][1]) else g_) if cur else 0)
                    if cur and x + need > W:
                        rows.append(cur)
                        cur, x, need = [], 0, it[2]
                    cur.append(it)
                    x += need
                if cur:
                    rows.append(cur)
                y, key = 0, []
                for r_ in rows:
                    rh = max(it[3] for it in r_)
                    x = 0
                    for w_, _r, ww, hh in [it for it in r_ if not it[1]]:
                        ww2 = ww if free else max(1, min(ww, W - x))
                        w_.place(x=x, y=y + (rh - hh) // 2, width=ww2 if ww2 < ww else "")
                        key.append((str(w_), x, y, ww2))
                        x += ww + g_
                    right = [it for it in r_ if it[1]]
                    rw = sum(it[2] for it in right) + g_ * max(0, len(right) - 1)
                    x -= g_ if x else 0
                    xr = (x + sp(16) if x else 0) if free else max(x + (sp(16) if x else 0), W - rw)
                    for w_, _r, ww, hh in right:
                        ww2 = ww if free else max(1, min(ww, W - xr))
                        w_.place(x=xr, y=y + (rh - hh) // 2, width=ww2 if ww2 < ww else "")
                        key.append((str(w_), xr, y, ww2))
                        xr += ww + g_
                    y += rh + rg_
                H = max(1, y - rg_)
                nat = sum(it[2] for it in its) + g_ * max(0, len(its) - 1) + \
                    (sp(16) if any(it[1] for it in its) and any(not it[1] for it in its) else 0)
                if (H, nat, tuple(key)) != fr._last:
                    nat0 = fr._last[1] if fr._last else None
                    fr._last = (H, nat, tuple(key))
                    fr.configure(height=H, width=max(1, nat))
                    fix_ = getattr(fr.winfo_toplevel(), "_dlg_minfix", None)
                    if fix_ is not None and nat != nat0:
                        fr.after_idle(fix_)
            except Exception:
                pass

        def later(e=None):
            if fr._job is None:
                try:
                    fr._job = fr.after_idle(layout)
                except Exception:
                    pass

        def add(w_, right=False):
            fr._items.append((w_, bool(right)))
            w_.bind("<Configure>", later, add="+")
            later()
            return w_

        def show(w_, on=True):
            w_._bar_hidden = not on
            later()
        fr.add, fr.show, fr.relayout = add, show, layout
        fr.bind("<Configure>", later, add="+")
        return fr

    class _DlgCheck:
        def __init__(self, cb, lbl, box):
            self.cb, self.lbl, self.box = cb, lbl, box

        def configure(self, cnf=None, **kw):
            if cnf:
                kw = dict(cnf, **kw)
            if "state" in kw:
                try:
                    self.lbl.configure(foreground=PAL["DIS"] if str(kw["state"]) == "disabled" else PAL["TXT"])
                except Exception:
                    pass
            if "text" in kw:
                self.lbl.configure(text=kw.pop("text"))
            return self.cb.configure(**kw) if kw else None
        config = configure

        def __getattr__(self, name):
            return getattr(self.cb, name)

    def dlg_check(parent, text, variable, command=None, style="TCheckbutton", wrap=None, bg=None):
        box = ttk.Frame(parent, style="Card.TFrame" if bg is None else bg)
        box.columnconfigure(1, weight=1)
        cb = ttk.Checkbutton(box, variable=variable, command=command, style=style)
        cb.grid(row=0, column=0, sticky="nw")
        lbl = dlg_wrap(ttk.Label(box, text=text, style="Card.TLabel", wraplength=sp(480) if wrap is None else wrap,
                                justify="left"))
        lbl.grid(row=0, column=1, sticky="ew")
        try:
            t_ = str(text).replace("\n", " ")
            cb._tip = next((v_ for k_, v_ in CHECK_TIPS if t_.startswith(k_)), None)
        except Exception:
            cb._tip = None

        def click(e=None):
            try:
                if str(cb.cget("state")) != "disabled" and "disabled" not in cb.state():
                    cb.invoke()
            except Exception:
                pass
        lbl.bind("<Button-1>", click, add="+")
        try:
            lbl.bind("<Enter>", _tip_show, add="+")
            lbl.bind("<Leave>", _tip_hide, add="+")
            lbl.bind("<ButtonPress>", _tip_hide, add="+")
        except Exception:
            pass
        return _DlgCheck(cb, lbl, box)

    def dlg_make(parent, title, pad=None, scroll=True, bg=None):
        p_ = sp(16) if pad is None else pad
        bg_ = bg or CARD
        d = tk.Toplevel(parent)
        d._dlg_pending = True
        d.title(title)
        d.configure(bg=bg_)
        try:
            d.transient(parent)
        except Exception:
            pass
        bottom = ttk.Frame(d, style="Card.TFrame", padding=(p_, sp(8), p_, p_))
        bottom.pack(side="bottom", fill="x")
        bar = dlg_bar(bottom)
        bar.pack(fill="x")
        if scroll:
            body = scroll_area(d, bg_, padding=(p_, p_, p_, 0))
            d._dlg_nat = lambda: (max(body.winfo_reqwidth(), bottom.winfo_reqwidth()),
                                 body.winfo_reqheight() + bottom.winfo_reqheight())
        else:
            body = ttk.Frame(d, style="Card.TFrame", padding=(p_, p_, p_, 0))
            body.pack(fill="both", expand=True)
        d._dlg_bar = bar
        d._dlg_body = body
        return d, body, bar

    def dlg_min_need(d):
        bar = getattr(d, "_dlg_bar", None)
        if bar is None or not bar.winfo_exists():
            return 0, 0
        bot = bar.master
        try:
            pd_ = [int(float(str(v_))) for v_ in bot.tk.splitlist(bot.cget("padding"))]
        except Exception:
            pd_ = []
        pd_ = (pd_ + [0])[:4] if pd_ else [0]
        l_ = pd_[0]
        t_ = pd_[1] if len(pd_) > 1 else l_
        r_ = pd_[2] if len(pd_) > 2 else l_
        b_ = pd_[3] if len(pd_) > 3 else t_
        try:
            bar.relayout()
        except Exception:
            pass
        its = [w_ for w_, _r in bar._items if w_.winfo_exists() and not getattr(w_, "_bar_hidden", False)]
        nat = bar._last[1] if bar._last else bar.winfo_reqwidth()
        need_w = (nat + l_ + r_) if its else 0
        bot_h = (max(w_.winfo_reqheight() for w_ in its) if its else 0) + t_ + b_
        need_h = 0
        y_ = getattr(d, "_dlg_ytext", None)
        if y_ is not None:
            need_h = y_ + bot_h
        return need_w, need_h

    def dlg_text_y(d):
        body = getattr(d, "_dlg_body", None)
        if body is None or getattr(d, "_dlg_nat", None) is None:
            return None
        for lb_ in getattr(d, "_dlg_texts", ()):
            try:
                if not lb_.winfo_exists() or not str(lb_).startswith(str(body) + ".") or not str(lb_.cget("text")):
                    continue
                f_ = str(lb_.cget("font") or "") or \
                    ttk.Style(lb_).lookup(str(lb_.cget("style") or lb_.winfo_class()), "font") or "TkDefaultFont"
                ls_ = int(lb_.tk.call("font", "metrics", f_, "-linespace"))
                y0 = lb_.winfo_rooty() - body.winfo_rooty()
                yb = body.winfo_rooty() - d.winfo_rooty()
                if y0 < 0 or yb < 0:
                    return None
                stack_ = list(body.winfo_children())
                while stack_:
                    w_ = stack_.pop()
                    stack_.extend(w_.winfo_children())
                    if w_.winfo_class() not in ("TLabel", "Label", "TFrame", "Frame") and \
                            w_.winfo_rooty() < lb_.winfo_rooty():
                        return None
                return yb + y0 + min(lb_.winfo_reqheight(), 2 * ls_ + sp(2))
            except Exception:
                return None
        return None

    def dlg_show(d, parent=None, w=None, h=None, minw=None, minh=None, grab=False, focus=None):
        try:
            d.update_idletasks()
            try:
                par = parent if (parent is not None and parent.winfo_viewable()) else None
            except Exception:
                par = None
            X0, Y0, SW, SH = screen_of(par or d)
            nat = getattr(d, "_dlg_nat", None)
            rw, rh = nat() if nat else (d.winfo_reqwidth(), d.winfo_reqheight())
            ww = max(sp(400), min(SW - sp(16), int(w) if w else rw))
            ww = min(ww, SW - sp(16))
            hh = max(sp(120), min(SH - UI_PAD_H - sp(8), int(h) if h else rh))
            capw, caph = SW - sp(16), SH - UI_PAD_H - sp(8)
            d._dlg_ytext = dlg_text_y(d)
            nw0, nh0 = dlg_min_need(d)
            ww, hh = max(ww, min(capw, nw0)), max(hh, min(caph, nh0))
            if par is not None:
                px, py, pw, ph = par.winfo_rootx(), par.winfo_rooty(), par.winfo_width(), par.winfo_height()
            else:
                px, py, pw, ph = X0, Y0, SW, SH
            x = max(X0, min(px + (pw - ww) // 2, X0 + SW - ww - sp(8)))
            y = max(Y0, min(py + max(0, (ph - hh) // 3), Y0 + SH - hh - UI_PAD_H))
            d.geometry(f"{ww}x{hh}+{x}+{y}")
            mw0, mh0 = min(ww, sp(360) if minw is None else minw), min(hh, sp(200) if minh is None else minh)
            d.minsize(mw0, mh0)
            d.resizable(True, True)

            def minfix(grow=True):
                try:
                    if not d.winfo_exists():
                        return
                    nw_, nh_ = dlg_min_need(d)
                    m2 = (max(mw0, min(capw, nw_)), max(mh0, min(caph, nh_)))
                    if tuple(d.minsize()) != m2:
                        d.minsize(*m2)
                    W_, H_ = d.winfo_width(), d.winfo_height()
                    if grow and W_ > 1 and (W_ < m2[0] or H_ < m2[1]):
                        g2 = __import__("re").findall(r"[+-]+-?\d+", str(d.wm_geometry()))
                        x2, y2 = (int(v_.replace("+", "")) for v_ in g2[:2])
                        W2, H2 = max(W_, m2[0]), max(H_, m2[1])
                        x2 = max(X0, min(x2, X0 + SW - W2 - sp(8)))
                        y2 = max(Y0, min(y2, Y0 + SH - H2 - UI_PAD_H))
                        if abs(H_ - getattr(d, "_dlg_h0", -99)) <= 2:
                            d._dlg_h0 = H2
                        d.geometry(f"{W2}x{H2}+{x2}+{y2}")
                except Exception:
                    pass
            d._dlg_minfix = minfix
            minfix(False)
        except Exception:
            pass
        if getattr(d, "_dlg_pending", False):
            d._dlg_pending = False
            try:
                d.update_idletasks()
                for f_ in getattr(d, "_dlg_wraps", ()):
                    f_()
            except Exception:
                pass
        if not h and getattr(d, "_dlg_nat", None) is not None:
            try:
                d._dlg_h0 = hh

                def regrow():
                    try:
                        if not d.winfo_exists() or abs(d.winfo_height() - d._dlg_h0) > 2:
                            return
                        need_ = d._dlg_nat()[1]
                        if need_ <= d.winfo_height() + 1:
                            return
                        h2 = min(SH - UI_PAD_H - sp(8), need_)
                        g_ = __import__("re").findall(r"[+-]+-?\d+", str(d.wm_geometry()))
                        x2, y2 = (int(v_.replace("+", "")) for v_ in g_[:2])
                        y2 = max(Y0, min(y2, Y0 + SH - h2 - UI_PAD_H))
                        d.geometry(f"{d.winfo_width()}x{h2}+{x2}+{y2}")
                        d._dlg_h0 = h2
                    except Exception:
                        pass
                d.after(120, regrow)
                d.after(450, regrow)
            except Exception:
                pass
        try:
            d.lift()
            if focus is not None:
                focus.focus_set()
            if grab:
                grab_keep(d)
        except Exception:
            pass

    def grab_keep(w):
        try:
            prev = w.grab_current()
        except Exception:
            prev = None
        try:
            w.grab_set()
        except Exception:
            return
        if prev is None or prev is w:
            return

        def back():
            try:
                if prev.winfo_exists() and prev.winfo_viewable() and prev.grab_current() is None:
                    prev.grab_set()
            except Exception:
                pass

        def gone(e):
            if e.widget is w:
                try:
                    prev.after_idle(back)
                except Exception:
                    pass
        w.bind("<Destroy>", gone, add="+")

    def dlg_keys(d, ok=None, cancel=None):
        if ok is not None:
            d.bind("<Return>", lambda e: (ok(), "break")[1] if e.widget.winfo_class() not in ("Text", "TCombobox")
                   else None)
            d.bind("<KP_Enter>", lambda e: (ok(), "break")[1] if e.widget.winfo_class() not in ("Text", "TCombobox")
                   else None)
        if cancel is not None:
            d.bind("<Escape>", lambda e: (cancel(), "break")[1])

    def dlg_ask(parent, title, text, buttons, head=None, cancel=None, wait=True):
        res = {"v": cancel}
        try:
            prev_grab = parent.grab_current() if parent is not None else None
        except Exception:
            prev_grab = None
        d, body, bar = dlg_make(parent, title)
        d.protocol("WM_DELETE_WINDOW", d.destroy)
        if head:
            ttk.Label(body, text=head, style="H1.TLabel").pack(anchor="w", pady=(0, sp(8)))
        dlg_wrap(ttk.Label(body, text=text, style="Card.TLabel", wraplength=sp(440), justify="left")).pack(
            fill="x", anchor="w")

        def pick(v):
            res["v"] = v
            d.destroy()
        first = None
        main_ = None
        for v_, t_, k_ in buttons:
            b_ = bar.add(Btn(bar, text=t_, kind=k_ or "secondary", command=lambda v_=v_: pick(v_)), right=True)
            first = first or b_
            if k_ == "primary":
                main_ = (b_, v_)
        dlg_keys(d, ok=(lambda: pick(main_[1])) if main_ else None, cancel=d.destroy)
        dlg_show(d, parent, grab=True, focus=(main_[0] if main_ else first))
        if wait:
            try:
                (parent or d).wait_window(d)
            except Exception:
                pass
            try:
                if prev_grab is not None and prev_grab.winfo_exists():
                    prev_grab.grab_set()
            except Exception:
                pass
        return res["v"]

    class RunView:
        def __init__(self, win, steps_parent, nb_parent, pb_, pb_var_, status_var_, overall_pb=False):
            self.win, self.pb, self.pb_var, self.status = win, pb_, pb_var_, status_var_
            self.overall_pb = overall_pb
            self.steps = list(STEPS)
            self.state = {k: ("wait0", "") for k, _ in self.steps}
            self.sprog, self.t0, self.t1 = {}, {}, {}
            self.name, self.log_f = "run", None
            self.can_resume, self.again = (lambda: True), "Старт"
            self.cur = None
            self.last_frac, self.last_text = None, ""
            spar = steps_parent if steps_parent is not None else ttk.Frame(win, style="Card.TFrame")
            self.stage_v, self.sub_v, self.pct_v, self.all_v = (tk.StringVar(value=v) for v in
                                                                 ("Готово к запуску", "", "", ""))
            top_ = ttk.Frame(spar, style="Card.TFrame")
            top_.pack(fill="x")
            top_.columnconfigure(0, weight=1)
            dlg_wrap(ttk.Label(top_, textvariable=self.stage_v, style="H.TLabel", wraplength=sp(400))).grid(
                row=0, column=0, sticky="ew")
            ttk.Label(top_, textvariable=self.pct_v, style="Card.TLabel").grid(row=0, column=1, sticky="ne",
                                                                              padx=(sp(8), 0))
            self.bar = ttk.Progressbar(spar, mode="determinate", maximum=1000)
            dlg_wrap(ttk.Label(spar, textvariable=self.sub_v, style="Muted.TLabel", wraplength=sp(400))).pack(
                fill="x", anchor="w")
            row_ = ttk.Frame(spar, style="Card.TFrame")
            row_.pack(fill="x", pady=(sp(8), 0))
            ttk.Label(row_, text="Общий ход", style="Muted.TLabel").pack(side="left")
            ttk.Label(row_, textvariable=self.all_v, style="Muted.TLabel").pack(side="right")
            self.allbar = ttk.Progressbar(spar, mode="determinate", maximum=1000)
            self.allbar.pack(fill="x", pady=(sp(2), sp(6)))
            self.list_btn = Btn(spar, text="Все этапы", icon="down", command=self.toggle_list)
            self.list_fr = ttk.Frame(spar, style="Card.TFrame", height=sp(260))
            self.list_fr.pack_propagate(False)
            inner = scroll_area(self.list_fr, PANEL)
            self.inner = inner
            self.rows = {}
            self._build_rows()
            self.tip = None
            tip_ws = [row_, self.allbar] + list(row_.winfo_children())
            if overall_pb:
                pp = self.pb.master
                tip_ws = [self.pb, pp] + list(pp.winfo_children()) + [w for c_ in pp.winfo_children()
                                                                      for w in c_.winfo_children()]
            for w in tip_ws:
                w.bind("<Enter>", self.show_tip, add="+"); w.bind("<Leave>", self.hide_tip, add="+")
            self.nb = ttk.Notebook(nb_parent)
            self.nb.pack(fill="both", expand=True)
            self.log_frame = ttk.Frame(self.nb, style="Card.TFrame")
            self.log_txt = tk.Text(self.log_frame, wrap="word", font="AD.Mono", relief="flat", bg=LOGBG,
                                   fg=TXT, insertbackground=TXT, selectbackground=ACC, padx=sp(8), pady=sp(8),
                                   highlightthickness=0)
            lsb = ttk.Scrollbar(self.log_frame, command=self.log_txt.yview)
            self.log_txt.configure(yscrollcommand=lsb.set)
            lsb.pack(side="right", fill="y"); self.log_txt.pack(fill="both", expand=True)
            self.nb.add(self.log_frame, text="Журнал")
            self.dme_frame = ttk.Frame(self.nb, style="Card.TFrame", padding=sp(8))
            self.nb.add(self.dme_frame, text="Кодирование Atmos")
            db = flow_row(self.dme_frame, gap=sp(8), rowgap=sp(6))
            db.pack(fill="x")
            self.b_dme_folder = db.add(Btn(db, text="Открыть рабочую папку"))
            self.b_dme_copy = db.add(Btn(db, text="Копировать путь к мастеру"))
            self.b_dme_manual = db.add(Btn(db, text="Указать готовый файл…", state="disabled"))
            dme_t = ("Скрыть Dolby Media Encoder", "Показать Dolby Media Encoder")

            def toggle_dme():
                DME_STATE["show"] = not DME_STATE["show"]
                self.b_dme_show.configure(text=dme_t[0] if DME_STATE["show"] else dme_t[1])
            self.b_dme_show = Btn(db, text=dme_t[1], command=toggle_dme)
            self.b_dme_show._tip = "Показать или скрыть окно Dolby Media Encoder."

            def sync_dme_btn():
                try:
                    if self.b_dme_show.winfo_exists():
                        want = dme_t[0] if DME_STATE.get("show") else dme_t[1]
                        if self.b_dme_show.cget("text") != want:
                            self.b_dme_show.configure(text=want)
                        self.win.after(1000, sync_dme_btn)
                except Exception:
                    pass
            self.win.after(1000, sync_dme_btn)
            db.add(self.b_dme_show)
            dbx = ttk.Frame(self.dme_frame, style="Card.TFrame")
            dbx.pack(fill="both", expand=True, pady=(sp(8), 0))
            self.dme_txt = tk.Text(dbx, wrap="none", font="AD.Mono", relief="flat", bg=LOGBG, fg=TXT,
                                   insertbackground=TXT, selectbackground=ACC, padx=sp(8), pady=sp(8),
                                   highlightthickness=0)
            dsb = ttk.Scrollbar(dbx, command=self.dme_txt.yview)
            self.dme_txt.configure(yscrollcommand=dsb.set)
            dsb.pack(side="right", fill="y"); self.dme_txt.pack(fill="both", expand=True)
            self.dme_txt.insert("end", "Подсказка появится, когда мастер будет готов.\n\n"
                                       "Параметры берутся из оригинальной дорожки фильма.")
            make_readonly(self.log_txt); make_readonly(self.dme_txt)
            self.pipe = None
            self.on_finished = self.on_error = self.on_cancelled = None
            self.ranges_dialog = None

        def _build_rows(self):
            for w in self.inner.winfo_children():
                w.destroy()
            self.rows = {}
            self.bars = {}
            for key, title in self.steps:
                fr_ = tk.Frame(self.inner, bg=PANEL)
                fr_.pack(fill="x", anchor="w")
                ic = tk.Label(fr_, text="○", fg=MUT, bg=PANEL, font=("Segoe UI Symbol", 10), width=2)
                ic.pack(side="left")
                tl = tk.Label(fr_, text=title, fg=TXT, bg=PANEL, font="AD.Small", anchor="w")
                tl.pack(side="left")
                sl = tk.Label(fr_, text="", fg=MUT, bg=PANEL, font="AD.Caption", anchor="w")
                sl.pack(side="left", padx=sp(6))
                self.rows[key] = (ic, tl, sl)
                cvb = tk.Canvas(fr_, width=sp(90), height=max(4, sp(8)), bg=PANEL, highlightthickness=0)
                cvb.pack(side="right", padx=(sp(4), sp(8)))
                self.bars[key] = cvb

        BAR_COL = {"run": ACC_H, "ok": OKC, "warn": WARNC, "err": ERRC, "skip": "#55555c", "wait": WARNC}

        def _frac(self, k):
            stt = self.state[k][0]
            if stt in ("ok", "warn"):
                return 1.0
            return self.sprog.get(k, 0.0) if stt in ("run", "wait", "err") else (1.0 if stt == "skip" else 0.0)

        def _time_txt(self, k):
            stt = self.state[k][0]
            t0 = self.t0.get(k)
            if not t0:
                return ""
            if stt in ("ok", "warn", "err", "skip") and k in self.t1:
                return fmt_dur_short(self.t1[k] - t0)
            el = time.time() - t0
            f_ = self.sprog.get(k, 0.0)
            if stt == "run" and f_ > 0.02:
                return f"≈ {fmt_dur_short(el / f_ * (1 - f_))}"
            return fmt_dur_short(el)

        def _paint(self, cv, k, w=None, h=None):
            w = sp(90) if w is None else w
            h = max(4, sp(8)) if h is None else h
            cv.delete("all")
            cv.create_rectangle(0, 0, w, h, fill=FIELD, outline="")
            f_ = self._frac(k)
            if f_ > 0:
                cv.create_rectangle(0, 0, max(2, int(w * f_)), h, fill=self.BAR_COL.get(self.state[k][0], ACC), outline="")

        def _repaint(self, k=None):
            for k_ in ([k] if k else list(self.bars)):
                if k_ in self.bars:
                    self._paint(self.bars[k_], k_)
            if self.tip is not None:
                try:
                    self._fill_tip()
                except Exception:
                    pass

        def add_steps(self, items):
            order = [k for k, _ in STEPS]
            titles = dict(STEPS)
            steps = list(self.steps)
            for key, title in items:
                title = title or titles.get(key, key)
                if key in dict(steps):
                    steps = [(k, title if k == key else t) for k, t in steps]
                    continue
                pos = order.index(key) if key in order else len(order)
                at = 0
                for i_, (k, _) in enumerate(steps):
                    if k in order and order.index(k) < pos:
                        at = i_ + 1
                steps.insert(at, (key, title))
                self.state[key] = ("wait0", "")
            self.steps = steps
            self._build_rows()
            for k, (stt, text) in self.state.items():
                if k in self.rows:
                    ic, tl, sl = self.rows[k]
                    icon, color = ICON.get(stt, ICON["wait0"])
                    ic.configure(text=icon, fg=color); sl.configure(text=text[:70])
                    try: self._repaint(k)
                    except Exception: pass
            try: self._overall()
            except Exception: pass

        def set_steps(self, steps):
            steps = list(steps)
            if steps == self.steps:
                return
            self.steps = steps
            self.state = {k: ("wait0", "") for k, _ in steps}
            self.sprog, self.t0, self.t1 = {}, {}, {}
            self._build_rows()

        def toggle_list(self):
            if self.list_fr.winfo_ismapped():
                self.list_fr.pack_forget(); self.list_btn.configure(icon="down")
            else:
                self.list_fr.pack(fill="both", expand=True, pady=(sp(6), 0)); self.list_btn.configure(icon="up")

        def tip_text(self):
            out = []
            for n, (k, title) in enumerate(self.steps, 1):
                stt, txt = self.state[k]
                mark = {"ok": "✓", "warn": "!", "err": "✕", "run": "▶", "wait": "‖", "skip": "–"}.get(stt, " ")
                out.append(f"{mark} {n:>2}. {title}" + (f" — {txt}" if txt else ""))
            return "\n".join(out)

        def _make_tip(self, wd, xr, yr):
            t = tk.Toplevel(self.win)
            t.overrideredirect(True)
            t.configure(bg=BORDER)
            self.tip_fr = tk.Frame(t, bg=HEAD, padx=sp(10), pady=sp(8))
            self.tip_fr.pack(padx=max(1, sp(1)), pady=max(1, sp(1)))
            self.tip = t
            self._fill_tip()
            tip_place(t, xr, yr, 16, 12)
            t.bind("<Leave>", self.hide_tip, add="+")
            return t

        def show_tip(self, e):
            if getattr(self, "tipc", None) is None:
                self.tipc = TipCtl(self._make_tip, on_hide=lambda: setattr(self, "tip", None))
            self.tipc.enter(e)

        def _fill_tip(self):
            fr_ = self.tip_fr
            for w in fr_.winfo_children():
                w.destroy()
            for n, (k, title) in enumerate(self.steps):
                stt, txt = self.state[k]
                icon, color = ICON.get(stt, ICON["wait0"])
                tk.Label(fr_, text=icon, fg=color, bg=HEAD, font=("Segoe UI Symbol", 9)).grid(row=n, column=0, sticky="w")
                tk.Label(fr_, text=f"{n + 1}. {title}", fg=TXT if stt != "wait0" else MUT, bg=HEAD,
                         font="AD.Small").grid(row=n, column=1, sticky="w", padx=(sp(4), sp(10)))
                cw_, ch_ = sp(160), max(5, sp(10))
                cv = tk.Canvas(fr_, width=cw_, height=ch_, bg=HEAD, highlightthickness=0)
                cv.grid(row=n, column=2, pady=sp(2))
                self._paint(cv, k, cw_, ch_)
                f_ = self._frac(k)
                info = (f"{f_ * 100:.0f}\u00a0%" if stt in ("run", "ok", "warn", "err") else
                        ("пропущен" if stt == "skip" else ""))
                tt = self._time_txt(k)
                tk.Label(fr_, text=(info + (" · " + tt if (tt and info) else (tt or ""))).strip(), fg=MUT, bg=HEAD,
                         font="AD.Caption").grid(row=n, column=3, sticky="w", padx=(sp(8), 0))

        def hide_tip(self, e=None):
            tc_ = getattr(self, "tipc", None)
            if tc_ is not None:
                if e is not None and "Leave" in str(getattr(e, "type", "")):
                    tc_.leave(e)
                else:
                    tc_.hide()
            elif self.tip:
                try: self.tip.destroy()
                except Exception: pass
                self.tip = None

        def log(self, s_):
            act_log(f"журнал {self.name}", s_)
            if self.log_f is not None:
                try:
                    self.log_f.write(log_hide(s_) + "\n"); self.log_f.flush()
                except Exception:
                    pass
            t = self.log_txt
            t.insert("end", s_ + "\n")
            if int(t.index("end-1c").split(".")[0]) > 5000:
                t.delete("1.0", "1000.0")
            t.see("end")

        def reset(self):
            for k in self.state:
                self.state[k] = ("wait0", "")
                ic, tl, sl = self.rows[k]
                ic.configure(text="○", fg=MUT); sl.configure(text="")
            self.sprog, self.t0, self.t1 = {}, {}, {}
            self._repaint()
            self.cur = None
            self.run_t0 = time.time()
            try:
                if self.log_f is not None:
                    self.log_f.close()
                d = os.path.join(HERE, "logs")
                os.makedirs(d, exist_ok=True)
                self.log_f = open(os.path.join(d, time.strftime(f"%Y-%m-%d_%H-%M-%S_{self.name}.txt")), "w",
                                  encoding="utf-8")
                self.log_f.write(f"{version_line()} — журнал запуска «{self.name}», "
                                 f"{time.strftime('%Y-%m-%d %H:%M:%S')}\n\n")
                self.log_f.flush()
                old = sorted(f for f in os.listdir(d) if f.endswith(".txt") and re.match(r"\d{4}-\d\d-\d\d_", f))
                for f in old[:-15]:
                    os.remove(os.path.join(d, f))
            except Exception:
                self.log_f = None
            self.stage_v.set("Готово к запуску"); self.sub_v.set(""); self.pct_v.set(""); self.all_v.set("")
            self.bar["value"] = 0; self.allbar["value"] = 0
            self.pb["value"] = 0; self.pb_var.set("")
            self.last_frac, self.last_text = None, ""

        def _overall(self, frac=0.0):
            keys = [k for k, _ in self.steps]
            n = len(keys)
            done = sum(1 for k in keys if self.state[k][0] in ("ok", "warn", "skip"))
            run_ = self.cur and self.state[self.cur][0] in ("run", "wait")
            v = min(1.0, (done + (self.sprog.get(self.cur, 0.0) if run_ else 0)) / n)
            self.set_all(v)

        def set_all(self, v, text=None):
            self.allbar["value"] = int(v * 1000); self.all_v.set(f"{v * 100:.0f}\u00a0%" if v else "")
            if not self.overall_pb:
                return
            self.pb["value"] = int(v * 1000)
            if text is not None:
                self.pb_var.set(text); return
            keys = [k for k, _ in self.steps]
            st_ = ""
            if self.cur in keys:
                f_ = self.last_frac
                tt_ = self._time_txt(self.cur)
                st_ = (f"Этап {keys.index(self.cur) + 1} из {len(keys)}" + (f": {f_ * 100:.0f}\u00a0%" if f_ is not None else "")
                       + (f", осталось {tt_[2:]}" if tt_.startswith("≈") else "")
                       + (f" — {self.last_text}" if self.last_text else ""))
            self.pb_var.set(f"Всего {v * 100:.0f}\u00a0%" + (f" · {st_}" if st_ else ""))

        def handle(self, m):
            kind = m[0]
            if kind == "log":
                self.log(m[1])
            elif kind == "step":
                _, key, stt, text = m
                if key not in self.rows:
                    return True
                prev = self.state[key][0]
                self.state[key] = (stt, text)
                if stt == "run" and prev != "run":
                    self.t0.setdefault(key, time.time())
                if stt in ("ok", "warn", "err", "skip"):
                    self.t1[key] = time.time()
                    self.t0.setdefault(key, self.t1[key])
                    if prev not in ("ok", "warn", "err", "skip") and stt != "skip" and self.log_f is not None:
                        try:
                            self.log_f.write(f"  ⏱ Этап «{dict(self.steps).get(key, key)}»: "
                                             f"{fmt_dur_short(self.t1[key] - self.t0[key])}\n")
                            self.log_f.flush()
                        except Exception:
                            pass
                ic, tl, sl = self.rows[key]
                icon, color = ICON.get(stt, ICON["wait0"])
                ic.configure(text=icon, fg=color); sl.configure(text=text[:70])
                keys = [k for k, _ in self.steps]
                if stt in ("run", "wait") or self.cur is None:
                    self.cur = key
                    self.stage_v.set(f"Этап {keys.index(key) + 1} из {len(keys)} — {dict(self.steps)[key]}")
                    if stt == "run":
                        self.bar["value"] = 0; self.pct_v.set("")
                        self.last_frac, self.last_text = None, ""
                        if not self.overall_pb:
                            self.pb["value"] = 0; self.pb_var.set("")
                if key == self.cur:
                    self.sub_v.set(text)
                    if stt in ("ok", "skip"):
                        self.bar["value"] = 1000; self.pct_v.set("100\u00a0%")
                if stt == "run":
                    self.status.set(dict(self.steps)[key] + "…")
                self._overall()
                self._repaint(key)
            elif kind == "progress":
                _, frac, text = m
                self.last_frac = frac if frac is not None else self.last_frac
                if text:
                    self.last_text = text
                for b in ((self.bar,) if self.overall_pb else (self.pb, self.bar)):
                    if frac is None:
                        if str(b["mode"]) != "indeterminate":
                            b.configure(mode="indeterminate"); b.start(12)
                    else:
                        if str(b["mode"]) != "determinate":
                            b.stop(); b.configure(mode="determinate")
                        b["value"] = int(frac * 1000)
                if frac is not None and self.cur:
                    self.sprog[self.cur] = frac
                    self._repaint(self.cur)
                tt_ = self._time_txt(self.cur) if self.cur else ""
                pc_ = f"{frac * 100:.0f}\u00a0%" if frac is not None else ""
                left_ = f"осталось {tt_[2:]}" if tt_.startswith("≈") else ""
                self.pct_v.set(" · ".join(x_ for x_ in (pc_, left_) if x_))
                if not self.overall_pb:
                    self.pb_var.set(" · ".join(x_ for x_ in (pc_, text or "") if x_))
                if text:
                    self.sub_v.set(text)
                self._overall(frac or 0)
            elif kind == "dme":
                sheet, master = m[1], m[2]
                set_text(self.dme_txt, sheet)
                self.nb.select(self.dme_frame)
                self.b_dme_manual.configure(state="normal")
                self.status.set("Кодирование в Dolby Media Encoder…" if len(m) > 3 and m[3] else "Ожидание Dolby Media Encoder…")
                if len(m) > 3 and m[3]:
                    self.nb.select(self.log_frame)
            elif kind == "delays":
                pass
            elif kind == "steps_add":
                self.add_steps(m[1])
            elif kind == "ask":
                title, text, ev, res = m[1], m[2], m[3], m[4]
                timed_ask(self.win, title, text, ev, res, default=m[5] if len(m) > 5 else True)
            elif kind == "ask_btn":
                _, title, text, ev, res, dflt, btns = m[:7]
                timed_ask(self.win, title, text, ev, res, default=dflt, buttons=btns)
            elif kind == "kbd":
                _, secs, ev, res = m
                kbd_dialog(self.win, secs, ev)
            elif kind == "kbd_done":
                kbd_close()
            elif kind == "ranges":
                _, rngs, lines, ev, res = m
                ranges_dialog(rngs, lines, ev, res, parent=self.win)
            elif kind == "ai_plan":
                _, data, ev, res = m
                ai_plan_dialog(data, ev, res, parent=self.win)
            elif kind == "subs_edit":
                _, items, lines, ev, res, media = m
                subs_edit_dialog(items, lines, ev, res, parent=self.win, media=media)
            elif kind in ("finished", "error", "cancelled"):
                kbd_close(now=True)
                for b in (self.pb, self.bar):
                    b.stop(); b.configure(mode="determinate")
                self.b_dme_manual.configure(state="disabled")
                if kind == "finished":
                    self.pb["value"] = 1000; self.bar["value"] = 1000
                    self.set_all(1.0, "Готово")
                    if not self.overall_pb:
                        self.pb_var.set("Готово")
                    problems = m[2] if len(m) > 2 else []
                    self.status.set("Готово" if not problems else "Готово, есть замечания")
                    self.stage_v.set("Готово" if not problems else "Готово, есть замечания")
                    self.log(f"\n=== Готово: {m[1]} ===")
                    if getattr(self, "run_t0", None):
                        self.log(f"Всего заняло: {fmt_dur_short(time.time() - self.run_t0)} "
                                 f"(с {time.strftime('%H:%M', time.localtime(self.run_t0))} до {time.strftime('%H:%M')})")
                    if self.on_finished:
                        self.on_finished(m[1], problems)
                elif kind == "error":
                    for k, (stt, txt) in self.state.items():
                        if stt == "run":
                            self.handle(("step", k, "err", txt))
                    self.status.set("Ошибка"); self.stage_v.set("Ошибка")
                    if self.on_error:
                        self.on_error(m[1])
                else:
                    if self.can_resume():
                        self.status.set("Остановлено. Можно продолжить с того же этапа")
                        self.log("Остановлено. Чтобы продолжить с прерванного этапа, нажмите «Продолжить».")
                    else:
                        self.status.set("Остановлено")
                        self.log(f"Остановлено. Готовых этапов ещё нет — чтобы начать снова, нажмите «{self.again}».")
                    if self.on_cancelled:
                        self.on_cancelled()
            else:
                return False
            return True

    ICON = {"wait0": ("○", MUT), "run": ("◐", ACC_H), "ok": ("✓", OKC), "skip": ("–", MUT),
            "warn": ("!", WARNC), "err": ("✕", ERRC), "wait": ("‖", WARNC)}
    st.configure("Thin.Horizontal.TProgressbar", troughcolor=FIELD, background="#8a8a95", bordercolor=PANEL,
                 lightcolor="#8a8a95", darkcolor="#8a8a95", thickness=max(3, sp(4)))
    main_view = RunView(root, None, right, pb, pb_var, status_var, overall_pb=True)
    main_view.name = "фильм"
    nb, log_frame, dme_frame = main_view.nb, main_view.log_frame, main_view.dme_frame
    log_txt, dme_txt = main_view.log_txt, main_view.dme_txt
    b_dme_folder, b_dme_copy, b_dme_manual = main_view.b_dme_folder, main_view.b_dme_copy, main_view.b_dme_manual
    log = main_view.log

    def set_text(w, s):
        w.configure(state="normal"); w.delete("1.0", "end"); w.insert("end", s)

    def tools_map():
        return {n: find_tool(n, settings) for n in TOOL_INFO}
