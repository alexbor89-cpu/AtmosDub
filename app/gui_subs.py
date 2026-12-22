    def ranges_dialog(rngs, lines, ev, res, parent=None):
        dlg = tk.Toplevel(parent or root)
        dlg.title("Непереведённая речь")
        dlg.configure(bg=BG)
        dlg.geometry(ui_geo_center(parent or root, uipx(860), uipx(560)))
        dlg.minsize(min(uipx(560), screen_of(dlg)[2] - 8), min(uipx(360), screen_of(dlg)[3] - UI_PAD_H))
        dlg.transient(root)
        bb = ttk.Frame(dlg, style="Card.TFrame", padding=(sp(16), sp(8), sp(16), sp(16)))
        bb.pack(side="bottom", fill="x")
        fr = ttk.Frame(dlg, style="Card.TFrame", padding=(sp(16), sp(16), sp(16), 0))
        fr.pack(fill="both", expand=True)
        ttk.Label(fr, text="Где в фильме осталась иностранная речь", style="H1.TLabel").pack(anchor="w")
        ui_wrap_by_width(ttk.Label(fr, text="Строки полных русских субтитров в этих местах станут принудительными. "
                                            "Уберите лишнее, добавьте пропущенное.", style="Muted.TLabel",
                                   wraplength=sp(800), justify="left")).pack(anchor="w", fill="x",
                                                                             pady=(sp(4), sp(8)))
        st.configure("Treeview", background=FIELD, fieldbackground=FIELD, foreground=TXT, rowheight=sp(24),
                     bordercolor=BORDER)
        st.map("Treeview", background=[("selected", ACC)], foreground=[("selected", "white")])
        st.configure("Treeview.Heading", background=HEAD, foreground=TXT, relief="flat")
        tvf = ttk.Frame(fr, style="Card.TFrame")
        tvf.pack(fill="both", expand=True)
        tv = ttk.Treeview(tvf, columns=("a", "b", "txt"), show="headings", selectmode="extended", height=3)
        tv.heading("a", text="Начало"); tv.heading("b", text="Конец"); tv.heading("txt", text="Строки субтитров")
        tv.column("a", width=sp(90), stretch=False, anchor="center")
        tv.column("b", width=sp(90), stretch=False, anchor="center")
        tv.column("txt", width=sp(420), minwidth=sp(120), stretch=True)
        sb = ttk.Scrollbar(tvf, command=tv.yview, style="Thin.Vertical.TScrollbar")
        tv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        tv.pack(fill="both", expand=True)
        data = {}

        def preview(a, b):
            got = [clean_sub_text(t).replace("\n", " ") for x0, x1, t in lines if min(b, x1) - max(a, x0) > 0.2]
            return " | ".join(got)[:200] or "— (строк субтитров здесь нет)"

        def add_row(a, b):
            iid = tv.insert("", "end", values=(fmt_time(a)[:-3], fmt_time(b)[:-3], preview(a, b)))
            data[iid] = (a, b)

        for a, b in rngs:
            add_row(a, b)
        bar_ = flow_row(fr, gap=sp(8), rowgap=sp(4))
        bar_.pack(fill="x", pady=(sp(12), 0))
        bar_.add(ttk.Label(bar_, text="Добавить место с", style="Card.TLabel"))
        e_a = bar_.add(ttk.Entry(bar_, width=10), gap=sp(4), keep=True)
        bar_.add(ttk.Label(bar_, text="по", style="Card.TLabel"), gap=sp(4), keep=True)
        e_b = bar_.add(ttk.Entry(bar_, width=10), gap=sp(4), keep=True)
        bar_.add(ttk.Label(bar_, text="(ч:мм:сс)", style="Muted.TLabel"), gap=sp(4), keep=True)

        def do_add():
            a, b = parse_tc(e_a.get()), parse_tc(e_b.get())
            if a is None or b is None or b <= a:
                messagebox.showwarning("Время", "Укажите начало и конец, например 0:53:30 и 0:53:50", parent=dlg)
                return
            add_row(a, b); e_a.delete(0, "end"); e_b.delete(0, "end")
        bar_.add(Btn(bar_, text="Добавить", command=do_add))
        bar_.add(Btn(bar_, text="Убрать выбранные",
                     command=lambda: [(data.pop(i, None), tv.delete(i)) for i in tv.selection()]))

        def finish(skip=False):
            res["skip"] = skip
            res["ranges"] = sorted(data.values())
            dlg.destroy(); ev.set()
        Btn(bb, text="Готово", kind="primary", command=finish).pack(side="right")
        ui_tip_as(Btn(bb, text="Не добавлять субтитры", command=lambda: finish(True)),
                  "Не дополнять форсы").pack(side="right", padx=(0, sp(8)))
        dlg.protocol("WM_DELETE_WINDOW", finish)
        try:
            dlg.update_idletasks()
            X0_, Y0_, W_, H_ = screen_of(dlg)
            dlg.minsize(min(max(uipx(560), dlg.winfo_reqwidth()), W_ - uipx(8)),
                        min(max(uipx(360), dlg.winfo_reqheight()), H_ - uipx(UI_PAD_H)))
        except Exception:
            pass
        auto_finish(dlg, finish)
        grab_keep(dlg)

    def subs_edit_dialog(items, lines, ev, res, parent=None, media=None):
        dlg = tk.Toplevel(parent or root)
        dlg.title("Субтитры на непереведённую речь")
        dlg.configure(bg=BG)
        dlg.geometry(ui_geo_center(parent or root, uipx(1200), uipx(860)))
        dlg.minsize(min(uipx(640), screen_of(dlg)[2] - 8), min(uipx(560), screen_of(dlg)[3] - UI_PAD_H))
        dlg.transient(parent or root)
        bb = ttk.Frame(dlg, style="Card.TFrame", padding=(sp(16), sp(8), sp(16), sp(16)))
        bb.pack(side="bottom", fill="x")
        fr = ttk.Frame(dlg, style="Card.TFrame", padding=(sp(16), sp(12), sp(16), 0))
        fr.pack(fill="both", expand=True)
        ttk.Label(fr, text="Принудительные субтитры на непереведённую речь", style="H1.TLabel").pack(anchor="w")
        ui_wrap_by_width(ttk.Label(fr, text="Щёлкните строку (или ↑/↓) — видео сыграет это место с субтитром. "
                                            "Лишнее — Delete, текст и время — правьте внизу.", style="Muted.TLabel",
                                   wraplength=sp(900), justify="left")).pack(anchor="w", fill="x",
                                                                             pady=(sp(4), sp(8)))
        ssplit = UiSplit(fr, "vertical", min_a=lambda: ctl.winfo_reqheight() + sp(120),
                         min_b=lambda: ed.winfo_reqheight() + bar_.winfo_reqheight() + sp(110),
                         default=lambda: int((ssplit.total() - ssplit.T) * 0.6), frac=pane_frac("subs_pane_v"),
                         on_change=ui_split_key("subs_pane_v"), bg=PANEL)
        ssplit.box.pack(fill="both", expand=True)
        top_p, low_p = ssplit.a, ssplit.b
        top_p.configure(style="Card.TFrame")
        low_p.configure(style="Card.TFrame")
        dlg._adub_splits = {"v": ssplit}
        ctl = flow_row(top_p, gap=sp(8), rowgap=sp(4))
        ctl.pack(side="bottom", fill="x", pady=(sp(8), sp(4)))
        vid = tk.Frame(top_p, bg="black", height=sp(380))
        vid.pack(side="top", fill="both", expand=True)
        srt_tmp = os.path.join(tempfile.gettempdir(), f"atmosdub_edit_{os.getpid()}_{id(dlg)}.srt")
        pl_ = {"p": None, "until": None, "sub": False}
        def pcmd(*a):
            if pl_["p"]:
                try: return pl_["p"].cmd(*a)
                except Exception: return None
        ctl.add(tip(Btn(ctl, text="", icon="playpause", width=2, command=lambda: pcmd("cycle", "pause")),
                    "Играть / пауза."))
        ui_tip_as(ctl.add(Btn(ctl, text="− 2 с", command=lambda: pcmd("seek", -2, "relative"))), "− 2 с")
        ui_tip_as(ctl.add(Btn(ctl, text="+ 2 с", command=lambda: pcmd("seek", 2, "relative")), gap=sp(4)), "+ 2 с")
        ctl.add(Btn(ctl, text="↻ Ещё раз", command=lambda: play_sel()))
        aids = (media or {}).get("aids") or {}
        aud_v = tk.StringVar(value=next(iter(aids), ""))
        if len(aids) > 1:
            ctl.add(ttk.Label(ctl, text="Звук:", style="Muted.TLabel"), gap=sp(16))
            cb_a = ttk.Combobox(ctl, state="readonly", width=12, values=list(aids), textvariable=aud_v)
            ctl.add(cb_a, gap=sp(4), keep=True)
            cb_a.bind("<<ComboboxSelected>>", lambda e: pcmd("set_property", "aid", int(aids[aud_v.get()])))
        stop_end = tk.BooleanVar(value=True)
        ctl.add(ui_tip_as(ttk.Checkbutton(ctl, text="Останавливать после строки", variable=stop_end),
                          "останавливать после строки"), gap=sp(16))
        pos_l = tk.StringVar()
        ctl.add(ttk.Label(ctl, textvariable=pos_l, style="Muted.TLabel"), gap=sp(16))
        tvf = ttk.Frame(low_p, style="Card.TFrame")
        st.configure("Treeview", background=FIELD, fieldbackground=FIELD, foreground=TXT, rowheight=sp(24),
                     bordercolor=BORDER)
        st.map("Treeview", background=[("selected", ACC)], foreground=[("selected", "white")])
        st.configure("Treeview.Heading", background=HEAD, foreground=TXT, relief="flat")
        tv = ttk.Treeview(tvf, columns=("a", "b", "txt", "src"), show="headings", selectmode="extended", height=8)
        for k, t, w in (("a", "Начало", 90), ("b", "Конец", 90), ("txt", "Текст", 520), ("src", "Откуда", 150)):
            tv.heading(k, text=t); tv.column(k, width=sp(w), minwidth=sp(60), stretch=k == "txt",
                                             anchor="w" if k in ("txt", "src") else "center")
        tv.tag_configure("old", foreground=MUT)
        sb = ttk.Scrollbar(tvf, command=tv.yview, style="Thin.Vertical.TScrollbar")
        tv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        tv.pack(fill="both", expand=True)
        data = {}
        ftime = lambda t: fmt_time(t)[:-1]

        def put(it, at="end"):
            a, b, t, w = it
            iid = tv.insert("", at, values=(ftime(a), ftime(b), t.replace("\n", " / "), w),
                            tags=("old",) if w == "форс" else ())
            data[iid] = [a, b, t, w]
            return iid
        for it in sorted(items, key=lambda x: x[0]):
            put(list(it) + ([""] if len(it) < 4 else []))

        def sync_subs():
            try:
                write_srt([v[:3] for v in sorted(data.values(), key=lambda x: x[0]) if v[2].strip()], srt_tmp)
            except Exception:
                return
            if not pl_["p"]:
                return
            if pl_["sub"]:
                pcmd("sub-reload")
            else:
                pcmd("sub-add", srt_tmp, "select")
                pl_["sub"] = True

        bar_ = flow_row(low_p, gap=sp(8), rowgap=sp(4))
        bar_.pack(side="bottom", fill="x", pady=(sp(8), sp(4)))
        ed = ttk.Frame(low_p, style="Card.TFrame")
        ed.pack(side="bottom", fill="x", pady=(sp(8), 0))
        tvf.pack(side="top", fill="both", expand=True, pady=(sp(8), 0))
        SPL = {"h": None}

        def spl_fit(e=None):
            try:
                h_ = (bar_.winfo_height(), ed.winfo_height(), ctl.winfo_height())
                if h_ != SPL["h"]:
                    SPL["h"] = h_
                    dlg.after_idle(lambda: ssplit.layout())
            except Exception:
                pass
        for w_ in (bar_, ed, ctl):
            w_.bind("<Configure>", spl_fit, add="+")
        ttk.Label(ed, text="с", style="Card.TLabel").grid(row=0, column=0, sticky="w")
        e_a = ttk.Entry(ed, width=12); e_a.grid(row=0, column=1, padx=sp(4), sticky="w")
        ttk.Label(ed, text="по", style="Card.TLabel").grid(row=0, column=2, sticky="w")
        e_b = ttk.Entry(ed, width=12); e_b.grid(row=0, column=3, padx=sp(4), sticky="w")
        ttk.Label(ed, text="(ч:мм:сс)", style="Muted.TLabel").grid(row=0, column=4, sticky="w")
        txt = tk.Text(ed, height=2, bg=FIELD, fg=TXT, insertbackground=TXT, relief="flat", font="AD.Body",
                      wrap="word")
        txt.grid(row=1, column=0, columnspan=8, sticky="ew", pady=(sp(8), 0))
        ed.columnconfigure(7, weight=1)
        for w_ in (e_a, e_b, txt):
            w_.bind("<Button-1>", lambda e: (e.widget.focus_force(), None)[1], add="+")

        def cur():
            sel = tv.selection()
            return sel[0] if len(sel) == 1 else None

        def play_sel():
            i = (tv.selection() or [None])[0]
            if not i or not pl_["p"]:
                return
            a, b = data[i][0], data[i][1]
            pl_["until"] = b + 0.8 if stop_end.get() else None
            pcmd("seek", max(0.0, a - 1.0), "absolute")
            pcmd("set_property", "pause", False)

        def on_sel(e=None):
            i = cur()
            e_a.delete(0, "end"); e_b.delete(0, "end"); txt.delete("1.0", "end")
            if i:
                a, b, t, w = data[i]
                e_a.insert(0, ftime(a)); e_b.insert(0, ftime(b)); txt.insert("1.0", t)
                play_sel()
        tv.bind("<<TreeviewSelect>>", on_sel)

        def read_fields():
            a, b = parse_tc(e_a.get()), parse_tc(e_b.get())
            if a is None or b is None or b <= a:
                messagebox.showwarning("Время", "Укажите начало и конец, например 0:53:30 и 0:53:33", parent=dlg)
                return None
            return a, b, txt.get("1.0", "end").strip()

        def apply_(e=None):
            i = cur()
            f = read_fields()
            if not i or not f:
                return "break"
            a, b, t = f
            w = data[i][3]
            w = w if w.endswith("(правка)") or not w else w + " (правка)"
            idx = tv.index(i); tv.delete(i); data.pop(i)
            n = put([a, b, t, w], idx)
            sync_subs()
            tv.selection_set(n); tv.see(n)
            return "break"

        def add_():
            f = read_fields()
            if not f:
                return
            a, b, t = f
            new = [[a, b, t, "вручную"]] if t else \
                [[x0, x1, clean_sub_text(tt), "вручную (из субтитров)"] for x0, x1, tt in lines
                 if min(b, x1) - max(a, x0) > 0.2]
            if not new:
                messagebox.showinfo("Текст", "Впишите текст строки — в субтитрах фильма на это время ничего нет.",
                                    parent=dlg)
                return
            last = None
            for it in new:
                pos = sum(1 for v in data.values() if v[0] <= it[0])
                last = put(it, pos)
            sync_subs()
            tv.selection_set(last); tv.see(last)

        def del_(e=None):
            sel = list(tv.selection())
            if not sel:
                return
            nxt = tv.next(sel[-1]) or tv.prev(sel[0])
            for i in sel:
                data.pop(i, None); tv.delete(i)
            sync_subs()
            if nxt and tv.exists(nxt):
                tv.selection_set(nxt); tv.see(nxt)
            else:
                on_sel()
        def here(entry):
            t_ = pcmd("get_property", "time-pos")
            if t_ is not None:
                entry.delete(0, "end"); entry.insert(0, ftime(float(t_)))
        tv.bind("<Delete>", del_)
        tv.bind("<Double-1>", lambda e: play_sel())
        txt.bind("<Control-Return>", apply_)

        bar_.add(Btn(bar_, text="Применить к строке", command=apply_))
        bar_.add(Btn(bar_, text="Добавить новой строкой", command=add_))
        bar_.add(Btn(bar_, text="Удалить выбранные", command=del_))
        ui_tip_as(bar_.add(Btn(bar_, text="Начало здесь", command=lambda: here(e_a)), gap=sp(16)), "Начало = сейчас")
        ui_tip_as(bar_.add(Btn(bar_, text="Конец здесь", command=lambda: here(e_b)), gap=sp(4)), "Конец = сейчас")
        bar_.add(ttk.Label(bar_, text="Если текст пустой, строка берётся из полных субтитров", style="Muted.TLabel"),
                 gap=sp(16))

        def finish(skip=False):
            if ev.is_set():
                return
            res["skip"] = skip
            res["items"] = sorted(data.values(), key=lambda x: x[0])
            try:
                if pl_["p"]:
                    pl_["p"].close()
            except Exception:
                pass
            pl_["p"] = None
            try: os.remove(srt_tmp)
            except Exception: pass
            dlg.destroy(); ev.set()
        Btn(bb, text="Готово", kind="primary", command=finish).pack(side="right")
        auto_finish(dlg, finish, "Готово")
        Btn(bb, text="Не добавлять эти субтитры", command=lambda: finish(True)).pack(side="right", padx=(0, sp(8)))
        dlg.protocol("WM_DELETE_WINDOW", finish)

        def start_player():
            path = (media or {}).get("path")
            if not path or not os.path.exists(path):
                tk.Label(vid, text="Видео недоступно", bg="black", fg=MUT, font="AD.Body").place(
                    relx=0.5, rely=0.5, anchor="c")
                return
            try:
                pl_["p"] = MpvPlayer(vid, extra=("--pause=yes", "--sub-auto=no"))
            except Exception as ex:
                tk.Label(vid, text=str(ex), bg="black", fg=MUT, font="AD.Body", wraplength=sp(600)).place(
                    relx=0.5, rely=0.5, anchor="c")
                return
            first = min((v[0] for v in data.values()), default=0.0)
            pl_["p"].load(path, start=max(0.0, first - 1.0), aid=aids.get(aud_v.get()))
            def after_load(n=0):
                if not pl_["p"]:
                    return
                if pcmd("get_property", "duration") is None and n < 40:
                    dlg.after(250, lambda: after_load(n + 1)); return
                sync_subs()
                kids = tv.get_children()
                if kids:
                    tv.selection_set(kids[0]); tv.see(kids[0])
            dlg.after(400, after_load)
            tick()
        def tick():
            if not pl_["p"] or not dlg.winfo_exists():
                return
            t_ = pcmd("get_property", "time-pos")
            if t_ is not None:
                pos_l.set(ftime(float(t_)))
                if pl_["until"] is not None and float(t_) >= pl_["until"]:
                    pl_["until"] = None
                    pcmd("set_property", "pause", True)
            dlg.after(150, tick)
        try:
            dlg.lift(); dlg.focus_force()
        except Exception:
            pass
        dlg.after(200, start_player)

    def subs_dialog(after=None, subs=None, cfg=None, on_apply=None, parent=None, ext=None, plus=None):
        own = subs is None
        pv_, ev_ = plus if plus is not None else (plus_var, subs_edit_var)
        subs = (state.get("subs") or []) if own else subs
        if ext is None:
            ext = state.setdefault("ext_subs", []) if own else []
        cfg0 = (state.get("subs_cfg") if own else cfg) or {"keep": [], "forced": [], "default": None, "all": [],
                                                             "ru_forced": None}
        par = parent or root
        dlg = tk.Toplevel(par)
        dlg.title("Субтитры")
        dlg.configure(bg=CARD)
        dlg.transient(par)
        bb = ttk.Frame(dlg, style="Card.TFrame", padding=(sp(16), sp(8), sp(16), sp(16)))
        bb.pack(side="bottom", fill="x")
        hd_ = ttk.Frame(dlg, style="Card.TFrame", padding=(sp(16), sp(16), sp(16), sp(8)))
        hd_.pack(side="top", fill="x")
        ttk.Label(hd_, text="Какие субтитры оставить в фильме", style="H1.TLabel").pack(anchor="w")
        hint_ = ui_wrap_by_width(ttk.Label(hd_, text="«Принудительно» — плеер покажет их сам, даже если субтитры "
                                                     "выключены (обычно это перевод надписей и иностранной речи).",
                                           style="Muted.TLabel", wraplength=sp(560), justify="left"))
        hint_.pack(anchor="w", fill="x", pady=(sp(4), 0))
        bx_ = ttk.Frame(dlg, style="Card.TFrame", padding=(sp(16), 0, sp(8), 0))
        bx_.pack(fill="both", expand=True)
        fr = scroll_area(bx_, PANEL, padding=(0, 0, sp(8), 0))
        fr.columnconfigure(1, weight=1)
        for col, t in enumerate(("Оставить", "Дорожка", "Принудительно", "По умолчанию")):
            ttk.Label(fr, text=t, style="Muted.TLabel").grid(row=2, column=col, sticky="w", padx=sp(8))
        keep_v, forced_v = {}, {}
        def_v = tk.IntVar(value=cfg0["default"] if cfg0["default"] is not None else -1)
        for r, t in enumerate(subs, start=3):
            i = t["index"]
            keep_v[i] = tk.BooleanVar(value=i in cfg0["keep"])
            forced_v[i] = tk.BooleanVar(value=i in cfg0["forced"])
            ttk.Checkbutton(fr, variable=keep_v[i]).grid(row=r, column=0, padx=sp(8))
            ttk.Label(fr, text=t["label"], style="Card.TLabel").grid(row=r, column=1, sticky="w", padx=sp(8))
            ttk.Checkbutton(fr, variable=forced_v[i]).grid(row=r, column=2, padx=sp(8))
            ttk.Radiobutton(fr, variable=def_v, value=i).grid(row=r, column=3, padx=sp(8))
        if not subs:
            ttk.Label(fr, text="В фильме нет субтитров", style="Muted.TLabel").grid(row=3, column=1, columnspan=3,
                                                                                 sticky="w", padx=sp(8))
        ext_rows = []
        mkv_ = tools_map().get("mkvmerge")
        ext_fr = ttk.Frame(fr, style="Card.TFrame")
        ext_fr.grid(row=len(subs) + 4, column=0, columnspan=4, sticky="ew")
        ext_fr.columnconfigure(1, weight=1)
        b_pre_ = None

        def subs_fit(place=False):
            try:
                dlg.update_idletasks()
                X0, Y0, SW, SH = screen_of(par)
                w_ = max(fr.winfo_reqwidth() + sp(16) + sp(8) + sp(UI_SB_THIN) + sp(8), bb.winfo_reqwidth(), sp(520))
                w_ = min(w_, SW - 8)
                hint_.configure(wraplength=max(sp(200), w_ - 2 * sp(16) - sp(4)))
                dlg.update_idletasks()
                h_ = hd_.winfo_reqheight() + fr.winfo_reqheight() + bb.winfo_reqheight() + sp(4)
                h_ = min(h_, SH - UI_PAD_H)
                bh_ = max(sp(32), b_pre_.winfo_reqheight()) if b_pre_ is not None else sp(32)
                mw_ = min(w_, max(sp(460), (b_pre_.winfo_reqwidth() if b_pre_ is not None else 0) + 2 * sp(16)))
                mh_ = (hd_.winfo_reqheight() + sp(36)) + 4 * sp(30) + (2 * bh_ + sp(8) + sp(24))
                dlg.minsize(mw_, min(mh_, h_))
                if place:
                    dlg.geometry(ui_geo_center(par, w_, h_))
                else:
                    dlg.geometry(f"{w_}x{h_}")
            except Exception:
                pass
        for n_, it in enumerate(ext):
            if it.get("default"):
                def_v.set(-10 - n_)

        def ext_render():
            for w_ in ext_fr.winfo_children():
                w_.destroy()
            if ext_rows:
                ttk.Label(ext_fr, text="Из своих файлов", style="Field.TLabel").grid(row=0, column=0, columnspan=4,
                                                                                    sticky="w", padx=sp(8), pady=(sp(8), 0))
            for n_, it in enumerate(ext_rows):
                ttk.Checkbutton(ext_fr, variable=it["keep"]).grid(row=n_ + 1, column=0, padx=sp(8))
                lbl_ = ext_file_label(mkv_, it["path"], kind="subs") if mkv_ else os.path.basename(it["path"])
                ttk.Label(ext_fr, text=lbl_[:70], style="Card.TLabel").grid(row=n_ + 1, column=1, sticky="w",
                                                                            padx=sp(8))
                ttk.Checkbutton(ext_fr, variable=it["forced"]).grid(row=n_ + 1, column=2, padx=sp(8))
                ttk.Radiobutton(ext_fr, variable=def_v, value=-10 - n_).grid(row=n_ + 1, column=3, padx=sp(8))
            subs_fit()
        for it in ext:
            ext_rows.append({"path": it["path"], "keep": tk.BooleanVar(value=True),
                             "forced": tk.BooleanVar(value=bool(it.get("forced")))})

        def ext_add():
            fs = filedialog.askopenfilenames(parent=dlg, title="Субтитры из файла", filetypes=EXT_SUB_TYPES,
                                             initialdir=os.path.dirname(state.get("source") or "") or None)
            for p_ in fs or ():
                p_ = os.path.normpath(p_)
                if any(os.path.abspath(p_) == os.path.abspath(it["path"]) for it in ext_rows):
                    continue
                if mkv_ and not any(t["type"] == "subtitles" for t in ext_file_tracks(mkv_, p_)):
                    messagebox.showwarning("Субтитры", "В файле нет субтитров:\n" + p_, parent=dlg)
                    continue
                ext_rows.append({"path": p_, "keep": tk.BooleanVar(value=True), "forced": tk.BooleanVar(value=False)})
            ext_render()
        r = len(subs) + 5
        ui_tip_as(ttk.Radiobutton(fr, text="Без субтитров по умолчанию", variable=def_v, value=-1),
                  "без субтитров по умолчанию").grid(row=r, column=1, columnspan=3, sticky="w", padx=sp(8),
                                                     pady=(sp(4), 0))
        def preset_forced_only():
            ru_f = [t for t in subs if t["lang"] in ("rus", "ru") and (t["forced"] or forced_v[t["index"]].get())]
            ru_f.sort(key=lambda t: ("+" not in t["title"], t["index"]))
            if not ru_f:
                messagebox.showinfo("Субтитры", "В фильме нет русских принудительных субтитров.", parent=dlg)
                return
            i0 = ru_f[0]["index"]
            keep_v[i0].set(True); forced_v[i0].set(True); def_v.set(i0)
        def apply():
            keep = [t["index"] for t in subs if keep_v[t["index"]].get()]
            forced = [t["index"] for t in subs if forced_v[t["index"]].get()]
            d = def_v.get()
            new = {"keep": keep, "forced": forced, "default": d if d >= 0 else None,
                   "all": [t["index"] for t in subs], "ru_forced": cfg0.get("ru_forced")}
            ext[:] = [{"path": it["path"], "forced": it["forced"].get(), "default": d == -10 - n_}
                      for n_, it in enumerate(ext_rows) if it["keep"].get()]
            pv_.set(lp_.get()); ev_.set(le_.get())
            dlg.destroy()
            if not own:
                on_apply(new); return
            try:
                upd_edit(); refresh_start()
            except Exception:
                pass
            state["subs_cfg"] = new
            state["subs_touched"] = True
            subs_var.set(subs_summary(subs, state["subs_cfg"]) +
                         (f"; своих файлов: {len(ext)}" if ext else "") +
                         ("; + субтитры на иностранную речь" if pv_.get() else ""))
            if after:
                after()
        ext_render()
        Btn(fr, text="Добавить субтитры из файла…", command=ext_add).grid(row=r + 1, column=0, columnspan=4,
                                                                          sticky="w", padx=sp(8), pady=(sp(8), 0))
        lp_, le_ = tk.BooleanVar(value=pv_.get()), tk.BooleanVar(value=ev_.get())
        pf_ = ttk.Frame(fr, style="Card.TFrame")
        pf_.grid(row=r + 2, column=0, columnspan=4, sticky="w", padx=sp(8), pady=(sp(12), sp(4)))
        cbe_ = None

        def upd_pe():
            if cbe_ is not None:
                cbe_.configure(state="normal" if lp_.get() else "disabled")
        ui_tip_as(ttk.Checkbutton(pf_, text="Добавить субтитры на непереведённую речь", variable=lp_, command=upd_pe),
                  "Добавить субтитры на иностранную речь").pack(anchor="w")
        cbe_ = ui_tip_as(ttk.Checkbutton(pf_, text="Проверить найденные субтитры перед сборкой", variable=le_),
                         "Показать найденные субтитры")
        cbe_.pack(anchor="w", padx=(sp(24), 0), pady=(sp(4), 0))
        upd_pe()
        bbf_ = flow_row(bb, gap=sp(8), rowgap=sp(8))
        bbf_.pack(fill="x")
        b_pre_ = bbf_.add(ui_tip_as(Btn(bbf_, text="Русские принудительные — по умолчанию",
                                        command=preset_forced_only), "Русские forced"))
        bbf_.add(Btn(bbf_, text="Отмена", command=dlg.destroy), gap=sp(24))
        bbf_.add(Btn(bbf_, text="Готово", kind="primary", command=apply), keep=True)
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        subs_fit(True)
        grab_keep(dlg)

    b_subs.configure(command=lambda: subs_dialog())
