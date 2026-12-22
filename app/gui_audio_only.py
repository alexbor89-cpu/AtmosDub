    def audio_only_dialog(parent, src, info, seg, out_hint=None, on_open=None, merge_run=None):
        a0_, b0_ = seg()
        seg_ok = not (a0_ is None or b0_ is None or b0_ <= a0_)
        full_ = float((info or {}).get("format", {}).get("duration") or 0)
        if not seg_ok and full_ <= 0:
            messagebox.showwarning("Только звук", "Сначала отметьте в плеере начало и конец отрезка.", parent=parent)
            return
        whole_v = tk.BooleanVar(value=(not seg_ok) or (full_ > 0 and a0_ <= 0.5 and b0_ >= full_ - 0.5))
        def rng():
            return (0.0, full_, True) if whole_v.get() else (a0_, b0_, False)
        if on_open:
            on_open()
        tr = audio_tracks(info)
        if not tr:
            messagebox.showwarning("Только звук", "В фильме нет звуковых дорожек.", parent=parent); return
        d, f_, bb = dlg_make(parent, "Только звук — " + os.path.basename(src), scroll=False)
        W = {"run": None, "busy": False}
        q_ = queue.Queue()
        hd = flow_row(f_, gap=sp(16), rowgap=sp(4))
        hd.pack(fill="x")
        hd.add(ttk.Label(hd, text="Только звук", style="H1.TLabel"))
        rb_seg = hd.add(ttk.Radiobutton(hd, text=(f"Отрезок из плеера: {fmt_time(a0_)}–{fmt_time(b0_)} "
                                                  f"({f'{b0_ - a0_:.1f}'.replace('.', ',')}\u00a0с)"
                                                  if seg_ok else "Отрезок из плеера: не отмечен"),
                                        value=False, variable=whole_v, command=lambda: (upd1(), upd2())))
        if not seg_ok:
            rb_seg.configure(state="disabled")
        hd.add(ttk.Radiobutton(hd, text=f"Весь фильм ({fmt_time(full_)[:-3]}) — без вырезания отрезка", value=True,
                               variable=whole_v, command=lambda: (upd1(), upd2())))
        nb_ = ttk.Notebook(f_)
        nb_.pack(fill="both", expand=True, pady=(sp(8), 0))

        def text_box(par):
            t = tk.Text(par, wrap="word", font="AD.Small", relief="flat", bg=LOGBG, fg=TXT, height=8, width=36,
                        padx=sp(8), pady=sp(6), highlightthickness=0)
            t.configure(state="disabled")
            return t
        def put(t, lines):
            t.configure(state="normal"); t.delete("1.0", "end"); t.insert("end", "\n".join(lines))
            t.configure(state="disabled")

        stem = os.path.splitext(os.path.basename(src))[0][:50]
        dest = {"dir": os.path.dirname(out_hint or src)}
        def out_dir():
            a_, b_, wh_ = rng()
            if wh_:
                return os.path.join(dest["dir"], f"{stem} [звук]")
            return os.path.join(dest["dir"], f"{stem} [звук {fmt_time(a_)[:-3]}-{fmt_time(b_)[:-3]}]".replace(":", "-"))

        p1 = ttk.Frame(nb_, style="Card.TFrame", padding=sp(12))
        nb_.add(p1, text="Извлечь дорожки")
        p1.columnconfigure(0, weight=3); p1.columnconfigure(1, weight=2); p1.rowconfigure(1, weight=1)
        ttk.Label(p1, text="Дорожки фильма", style="H.TLabel").grid(row=0, column=0, sticky="w", pady=(0, sp(4)))
        ttk.Label(p1, text="Результат", style="H.TLabel").grid(row=0, column=1, sticky="w", padx=(sp(12), 0),
                                                               pady=(0, sp(4)))
        tbl_box = ttk.Frame(p1, style="Card.TFrame", width=sp(360), height=sp(160))
        tbl_box.grid(row=1, column=0, sticky="nsew")
        tbl_box.pack_propagate(False)
        tbl = scroll_area(tbl_box, CARD)
        tbl.columnconfigure(1, weight=1)
        res1 = text_box(p1)
        res1.grid(row=1, column=1, sticky="nsew", padx=(sp(12), 0))
        rows = []
        for r, t in enumerate(tr):
            v = tk.BooleanVar(value=(r == 0))
            opts = ao_options(t)
            ttk.Checkbutton(tbl, variable=v, command=lambda: upd1()).grid(row=2 * r, column=0, sticky="nw",
                                                                         pady=(sp(6), 0))
            dlg_wrap(ttk.Label(tbl, text=t["label"][:90], style="Card.TLabel", wraplength=sp(320))).grid(
                row=2 * r, column=1, sticky="ew", pady=(sp(6), 0))
            cb = ttk.Combobox(tbl, state="readonly", values=[o[1] for o in opts], width=30)
            cb.current(0)
            cb.grid(row=2 * r + 1, column=1, sticky="ew", padx=(0, sp(4)))
            cb.bind("<<ComboboxSelected>>", lambda e: upd1())
            rows.append((t, v, cb, opts))
        def sel1():
            return [(t, opts[cb.current()][0]) for t, v, cb, opts in rows if v.get()]
        def upd1():
            s_ = sel1()
            if not s_:
                put(res1, ["Отметьте хотя бы одну дорожку."]); return
            L = [f"Папка: {os.path.basename(out_dir())}", ""]
            for t, k in s_:
                L += ao_lines(t, k) + [""]
            if any(k == "objects" for _, k in s_):
                L += ["Объекты раскладываются за секунды, но WAV-файлов выйдет много: каждый объект — отдельный "
                      "файл на всю длину отрезка."]
            put(res1, L)

        p2 = ttk.Frame(nb_, style="Card.TFrame", padding=sp(12))
        nb_.add(p2, text="Объединить")
        p2.columnconfigure(0, weight=3); p2.columnconfigure(1, weight=2); p2.rowconfigure(0, weight=1)
        lf = ttk.Frame(p2, style="Card.TFrame")
        lf.grid(row=0, column=0, sticky="nsew")
        res2 = text_box(p2)
        res2.grid(row=0, column=1, sticky="nsew", padx=(sp(12), 0))
        labels = [t["label"][:90] for t in tr]
        ttk.Label(lf, text="Основная дорожка", style="H.TLabel").pack(anchor="w")
        cb_a = ttk.Combobox(lf, state="readonly", values=labels, width=36)
        cb_a.pack(fill="x", pady=(sp(4), sp(8)))
        ttk.Label(lf, text="Вторая дорожка", style="H.TLabel").pack(anchor="w")
        cb_b = ttk.Combobox(lf, state="readonly", values=labels, width=36)
        cb_b.pack(fill="x", pady=(sp(4), sp(8)))
        ia = next((i for i, t in enumerate(tr) if t["lang"] in ("eng", "en")), 0)
        ib = next((i for i, t in enumerate(tr) if i != ia and t["lang"] in ("rus", "ru") and t["has_center"]),
                  1 if len(tr) > 1 else 0)
        cb_a.current(ia); cb_b.current(ib)
        ttk.Label(lf, text="Способ извлечения", style="H.TLabel").pack(anchor="w")
        cb_f = ttk.Combobox(lf, state="readonly", width=36)
        cb_f.pack(fill="x", pady=(sp(4), 0))
        dlg_wrap(ttk.Label(lf, text="Остальные настройки — из окна «Сэмпл».", style="Muted.TLabel",
                          wraplength=sp(320))).pack(fill="x", anchor="w", pady=(sp(12), 0))
        M = {"fmts": []}
        def pair2():
            return tr[cb_a.current()], tr[cb_b.current()]
        def build_fmts():
            A, _ = pair2()
            cur = cb_f.get()
            M["fmts"] = ao_merge_options(A)
            names = [x[1] for x in M["fmts"]]
            cb_f.configure(values=names)
            cb_f.current(names.index(cur) if cur in names else 0)
        def upd2():
            A, B = pair2()
            if A["index"] == B["index"]:
                put(res2, ["Выберите две разные дорожки."]); return
            put(res2, [f"Папка: {os.path.basename(out_dir())}", ""] + ao_merge_lines(A, B, M["fmts"][cb_f.current()][0]))
        for cb in (cb_a, cb_b):
            cb.bind("<<ComboboxSelected>>", lambda e: (build_fmts(), upd2()))
        cb_f.bind("<<ComboboxSelected>>", lambda e: upd2())

        bot = ttk.Frame(f_, style="Card.TFrame")
        bot.pack(side="bottom", fill="x", pady=(sp(12), 0), before=nb_)
        bot.columnconfigure(1, weight=1)
        where_v = tk.StringVar(value=dest["dir"])
        ttk.Label(bot, text="Сохранить в:", style="Field.TLabel").grid(row=0, column=0, sticky="w")
        dlg_wrap(ttk.Label(bot, textvariable=where_v, style="Card.TLabel", wraplength=sp(480))).grid(
            row=0, column=1, sticky="ew", padx=sp(8))

        def pick_dir():
            p = filedialog.askdirectory(parent=d, title="Куда сохранить звук", initialdir=dest["dir"])
            if p:
                dest["dir"] = os.path.normpath(p); where_v.set(dest["dir"]); upd1(); upd2()
        tip(Btn(bot, text="Изменить…", command=pick_dir), "Выбрать папку, куда сохранить звук.").grid(
            row=0, column=2, sticky="e")
        pr = ttk.Frame(f_, style="Card.TFrame")
        pr.pack(side="bottom", fill="x", pady=(sp(8), 0), before=bot)
        pb_ = ttk.Progressbar(pr, mode="determinate", maximum=1000)
        pb_.pack(fill="x")
        st_v = tk.StringVar(value="")
        ttk.Label(pr, textvariable=st_v, style="Muted.TLabel").pack(anchor="w")
        lg = tk.Text(f_, wrap="word", font="AD.Mono", relief="flat", bg=LOGBG, fg=TXT, height=4, width=40,
                     padx=sp(8), pady=sp(4), highlightthickness=0)
        lg.pack(side="bottom", fill="x", pady=(sp(4), 0), before=pr)
        b_st = bb.add(Btn(bb, text="Остановить", state="disabled", command=lambda: W["run"] and W["run"].kill()))
        b_st._tip = "Остановить извлечение звука."

        b_go = tip(Btn(bb, text="Извлечь", kind="primary"), "Сохранить звук с выбранными настройками.")

        def need(tools_, names):
            miss = [n for n in names if not tools_.get(n)]
            if miss:
                messagebox.showwarning("Только звук", "Не найдены компоненты: " + ", ".join(miss) +
                                       ".\nУстановите их в окне «Инструменты».", parent=d)
            return not miss
        def go():
            if W["busy"]:
                return
            tm = tools_map()
            if nb_.index(nb_.select()) == 1:
                A, B = pair2()
                if A["index"] == B["index"]:
                    messagebox.showwarning("Только звук", "Выберите две разные дорожки.", parent=d); return
                key = M["fmts"][cb_f.current()][0]
                if not need(tm, ["ffmpeg", "ffprobe", "mkvmerge"] + (["truehdd"] if key in ("objects", "master") else [])):
                    return
                folder = out_dir()
                a_, b_, wh_ = rng()
                d.destroy()
                merge_run(A, B, key, folder, (a_, b_) if wh_ else None)
                return
            s_ = sel1()
            if not s_:
                messagebox.showwarning("Только звук", "Отметьте хотя бы одну дорожку.", parent=d); return
            keys = {k for _, k in s_}
            if not need(tm, ["ffmpeg"] + (["mkvmerge"] if keys & {"asis", "objects", "master"} else []) +
                        (["truehdd"] if keys & {"objects", "master"} else [])):
                return
            a_, b_, wh_ = rng()
            job = lambda R, log, prog: ao_extract_job(tm, src, s_, a_, b_, out_dir(), R, log, prog, whole=wh_)
            R = Runner(lambda t: q_.put(("log", t)))
            W["run"], W["busy"] = R, True
            b_go.configure(state="disabled"); b_st.configure(state="normal")
            lg.delete("1.0", "end"); pb_["value"] = 0; st_v.set("Обработка…")
            def work():
                try:
                    res = job(R, lambda t: q_.put(("log", t)), lambda f, tx="": q_.put(("prog", f, tx)))
                    q_.put(("done", res, None))
                except Cancelled:
                    q_.put(("done", None, "Остановлено"))
                except Exception as ex:
                    q_.put(("done", None, str(ex)))
            threading.Thread(target=work, daemon=True).start()
        b_go.configure(command=go)
        def tab_changed(_e=None):
            b_go.configure(text="Объединить в «Сэмпле»" if nb_.index(nb_.select()) == 1 else "Извлечь")
            if nb_.index(nb_.select()) == 1 and merge_run is None:
                b_go.configure(state="disabled")
            elif not W["busy"]:
                b_go.configure(state="normal")
        nb_.bind("<<NotebookTabChanged>>", tab_changed)

        def poll():
            try:
                while True:
                    m = q_.get_nowait()
                    if m[0] == "log":
                        lg.insert("end", m[1] + "\n"); lg.see("end")
                    elif m[0] == "prog":
                        if m[1] is not None:
                            pb_["value"] = int(max(0, min(1, m[1])) * 1000)
                        if m[2]:
                            st_v.set(m[2])
                    elif m[0] == "done":
                        W["busy"] = False
                        b_go.configure(state="normal"); b_st.configure(state="disabled")
                        res, err = m[1], m[2]
                        if err:
                            pb_["value"] = 0
                            st_v.set("Остановлено" if err == "Остановлено" else "Ошибка")
                            if err != "Остановлено":
                                lg.insert("end", "✕ " + err + "\n"); lg.see("end")
                                messagebox.showerror("Только звук", err[-1500:], parent=d)
                        else:
                            pb_["value"] = 1000; st_v.set("Готово")
                            if messagebox.askyesno("Только звук", f"Готово:\n{res}\n\nОткрыть папку?", parent=d):
                                open_folder(res if os.path.isdir(res) else os.path.dirname(res))
            except queue.Empty:
                pass
            if d.winfo_exists():
                d.after(150, poll)
        poll()

        def close():
            if W["busy"]:
                if not messagebox.askyesno("Только звук", "Работа ещё идёт. Остановить и закрыть окно?", parent=d):
                    return
                W["run"].kill()
            d.destroy()
        bb.add(Btn(bb, text="Закрыть", command=close), right=True)
        bb.add(b_go, right=True)
        dlg_keys(d, ok=lambda: b_go.invoke(), cancel=close)
        d.protocol("WM_DELETE_WINDOW", close)
        build_fmts(); upd1(); upd2()
        dlg_show(d, parent, w=sp(1000), h=sp(660), minw=sp(600), minh=sp(420))

        LG_N = 4
        mn_ = {"job": None, "h": None, "n": LG_N}

        def min_fit():
            mn_["job"] = None
            try:
                if not d.winfo_exists():
                    return
                d.update_idletasks()
                cap = screen_of(d)[3] - uipx(UI_PAD_H) - sp(8)
                ls = max(1, int(d.tk.call("font", "metrics", "AD.Mono", "-displayof", lg, "-linespace")))
                need = d.winfo_reqheight() + (LG_N - mn_["n"]) * ls
                n_ = LG_N if need <= cap else max(1, LG_N - -(-(need - cap) // ls))
                if n_ != mn_["n"]:
                    mn_["n"] = n_
                    lg.configure(height=n_)
                h_ = min(cap, need - (LG_N - n_) * ls)
                if h_ != mn_["h"]:
                    mn_["h"] = h_
                    d.minsize(d.minsize()[0], h_)
            except Exception:
                pass

        def min_later(e=None):
            if e is not None and e.widget is not d:
                return
            if mn_["job"] is None:
                mn_["job"] = d.after(60, min_fit)
        d.bind("<Configure>", min_later, add="+")
        min_fit()
        d.after(300, min_later)
        d.focus_force()
