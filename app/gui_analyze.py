    AN_COL = {3: ERRC, 2: WARNC, 1: "#60a5fa"}
    AN_LANE_RU = {"C": "центр", "FL": "фронт лев.", "FR": "фронт пр.", "SL": "бок лев.", "SR": "бок пр."}

    def analysis_window(parent, work, seek=None):
        root_dir = os.path.dirname(work.rstrip("\\/"))
        job = {}
        for p_ in (os.path.join(root_dir, "sample_job.json"), os.path.join(work, "job.json")):
            try:
                job = json.load(open(p_, encoding="utf-8"))
                break
            except Exception:
                pass
        try:
            stt = json.load(open(os.path.join(work, "atmosdub_state.json"), encoding="utf-8"))
        except Exception:
            stt = {}
        ru = job.get("ru") or {}
        t_shift = float(((job.get("sync_from") or {}).get("a")) or 0.0)
        fru = os.path.join(work, "film_ru.atmos")
        result = fru if os.path.isfile(fru) and os.path.isfile(fru + ".audio") else None
        turned = bool(result and joc_master_note(fru))
        if turned:
            result = None

        dlg = tk.Toplevel(parent)
        dlg.title("Анализ дорожек")
        dlg.configure(bg=BG)
        st.configure("An.Treeview", background=FIELD, fieldbackground=FIELD, foreground=TXT, rowheight=sp(24),
                     bordercolor=BORDER, font="AD.Body")
        st.map("An.Treeview", background=[("selected", ACC)], foreground=[("selected", "white")])
        st.configure("An.Treeview.Heading", background=HEAD, foreground=TXT, relief="flat", font="AD.Label")
        top_ = ttk.Frame(dlg, style="Card.TFrame", padding=(sp(12), sp(12)))
        top_.pack(fill="x", padx=sp(8), pady=(sp(8), sp(8)))
        ttk.Label(top_, text="Анализ дорожек", style="H1.TLabel").pack(anchor="w")
        info_v = tk.StringVar(value=f"Папка: {work}\n" + (
            "Будет: до сборки (оригинал, дубляж, объекты) и после сборки (мастер film_ru.atmos)." if result else
            "Будет: до сборки (оригинал, дубляж, объекты). «После сборки» недоступно: мастер film_ru.atmos уже "
            "подготовлен для Dolby Media Encoder (места на его копию не было)." if turned else
            "Будет: до сборки (оригинал, дубляж, объекты). «После сборки» — когда в папке есть мастер "
            "film_ru.atmos (сэмпл с «Сохранить временные файлы»)."))
        dlg_wrap(ttk.Label(top_, textvariable=info_v, style="Muted.TLabel", wraplength=sp(720), justify="left")).pack(
            fill="x", anchor="w", pady=(sp(4), sp(8)))
        row_ = flow_row(top_, gap=sp(8), rowgap=sp(6))
        row_.pack(fill="x")
        b_go = row_.add(Btn(row_, text="Начать анализ", kind="primary"))
        b_go._tip = "Найти места, где замена речи может звучать хуже: до сборки — по исходным дорожкам, после — по готовому мастеру."
        b_cancel = row_.add(Btn(row_, text="Остановить"))
        b_cancel._tip = "Остановить анализ."
        prg_ = row_.add(ttk.Progressbar(row_, length=sp(240), mode="determinate", maximum=1.0), gap=sp(12))
        stat_ = tk.StringVar(value="")
        row_.add(ttk.Label(row_, textvariable=stat_, style="Muted.TLabel"), gap=sp(12))
        sum_v = tk.StringVar(value="")
        dlg_wrap(ttk.Label(top_, textvariable=sum_v, style="Card.TLabel", wraplength=sp(720), justify="left")).pack(
            fill="x", anchor="w", pady=(sp(8), 0))

        nb_ = ttk.Notebook(dlg)
        nb_.pack(fill="both", expand=True, padx=sp(8), pady=(0, sp(8)))
        t1_ = ttk.Frame(nb_, style="Card.TFrame", padding=sp(8))
        nb_.add(t1_, text="Места")
        flt = flow_row(t1_, gap=sp(12), rowgap=sp(4))
        flt.pack(fill="x", pady=(0, sp(6)))
        sev_v = {3: tk.BooleanVar(value=True), 2: tk.BooleanVar(value=True), 1: tk.BooleanVar(value=False)}
        for sv_, tx_ in ((3, "важное"), (2, "проверить"), (1, "к сведению")):
            flt.add(ttk.Checkbutton(flt, text=tx_, variable=sev_v[sv_], command=lambda: fill()))
        flt.add(ttk.Label(flt, text="Двойной щелчок — перейти к этому месту", style="Muted.TLabel"), gap=sp(24))
        strip = tk.Canvas(t1_, height=sp(44), bg=LOGBG, highlightthickness=0)
        strip.pack(fill="x", pady=(0, sp(6)))
        sp1 = UiSplit(t1_, orient="vertical", min_a=lambda: sp(96), min_b=lambda: sp(48),
                      default=lambda: max(1, sp1.total() - sp1.T - sp(72)), frac=settings.get("an_split"),
                      bg=PANEL, on_change=lambda s_: (settings.update(an_split=s_.frac), save_settings(settings)))
        sp1.box.pack(fill="both", expand=True)
        for p_ in (sp1.a, sp1.b):
            p_.configure(style="Card.TFrame")
        tvf = ttk.Frame(sp1.a, style="Card.TFrame")
        tvf.pack(fill="both", expand=True)
        tv = ttk.Treeview(tvf, columns=("t", "d", "what", "where", "txt"), show="headings", selectmode="browse",
                          style="An.Treeview")
        for c_, h_, w_, st_ in (("t", "Время", 72, False), ("d", "Длит.", 56, False), ("what", "Что", 200, False),
                                ("where", "Где", 120, False), ("txt", "Подробно", 360, True)):
            tv.heading(c_, text=h_)
            tv.column(c_, width=sp(w_), minwidth=sp(40), stretch=st_, anchor="w")
        for sv_, c_ in AN_COL.items():
            tv.tag_configure(f"s{sv_}", foreground=c_)
        vs_ = ttk.Scrollbar(tvf, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=vs_.set)
        vs_.pack(side="right", fill="y")
        tv.pack(side="left", fill="both", expand=True)
        det_v = tk.StringVar(value="")
        det_box = scroll_area(sp1.b, PANEL)
        dlg_wrap(ttk.Label(det_box, textvariable=det_v, style="Card.TLabel", wraplength=sp(720), justify="left")).pack(
            fill="x", anchor="w", pady=(sp(6), 0))
        t2_ = ttk.Frame(nb_, style="Card.TFrame", padding=sp(8))
        nb_.add(t2_, text="Объекты")
        dlg_wrap(ttk.Label(t2_, text="Где стоит каждый объект, в каких долях он даёт места 5.1 (по положению, с учётом "
                                    "громкости), сколько в нём английской речи фильма; после сборки — громкость к "
                                    "оригиналу, сколько английской речи осталось и русская к английской (дБ).",
                          style="Muted.TLabel", wraplength=sp(720), justify="left")).pack(fill="x", anchor="w",
                                                                                         pady=(0, sp(6)))
        tof = ttk.Frame(t2_, style="Card.TFrame")
        tof.pack(fill="both", expand=True)
        cols = ("name", "place", "lanes", "mv", "en", "lv", "left", "rv")
        to = ttk.Treeview(tof, columns=cols, show="headings", selectmode="browse", style="An.Treeview")
        for c_, h_, w_ in (("name", "Объект", 90), ("place", "Где стоит", 190), ("lanes", "Доли по местам", 300),
                           ("mv", "Движется", 70), ("en", "Англ. речь фильма", 120), ("lv", "Громкость", 80),
                           ("left", "Англ. осталось", 100), ("rv", "Рус. к англ.", 90)):
            to.heading(c_, text=h_)
            to.column(c_, width=sp(w_), minwidth=sp(40), stretch=(c_ == "lanes"), anchor="w")
        vs2 = ttk.Scrollbar(tof, orient="vertical", command=to.yview)
        to.configure(yscrollcommand=vs2.set)
        vs2.pack(side="right", fill="y")
        to.pack(side="left", fill="both", expand=True)

        REP = {"r": None}
        CAN = {"ev": None}
        Q_ = queue.Queue()

        def fmt_(t):
            return fmt_time(max(0.0, t))[:-3]

        def summary(rep):
            s_ = rep["summary"]
            ln_ = rep["lanes"]
            pr = lambda d: ", ".join(f"{AN_LANE_RU.get(g, g)} {d.get(g, 0)} %" for g in ln_ if d.get(g, 0))
            t_ = (f"Фрагмент {fmt_(s_['dur'])}: английская речь {fmt_(s_['en_speech'])}, русская {fmt_(s_['ru_speech'])}. "
                  f"Английская речь по местам оригинала: {pr(s_['lanes_en'])}. Русская в дубляже: {pr(s_['lanes_ru'])}.")
            if s_.get("lag_ms") is not None:
                t_ += f"\nДубляж к оригиналу: сдвиг {s_['lag_ms']:+.1f} мс"
                if s_.get("lag_ok") is not None:
                    t_ += f", совпадение музыки и шумов найдено в {s_['lag_ok']:.0f} % секунд"
                t_ += "."
            if rep.get("post"):
                t_ += (f"\nПосле сборки: английской речи осталось {s_['en_left']:+.1f} дБ от исходной, русская к английской "
                       f"{s_['ru_vs_en']:+.1f} дБ, громкость к оригиналу {s_['level_diff']:+.1f} дБ.")
            cov = s_.get("cover") or {}
            if cov:
                t_ += "\nПод подозрением: " + ", ".join(
                    f"{AN_KINDS[k][0].lower()} {fmt_(v)}" for k, v in sorted(cov.items(), key=lambda kv: -AN_KINDS[kv[0]][1]))
            return t_

        def draw_strip():
            strip.delete("all")
            rep = REP["r"]
            if not rep:
                return
            W = max(10, strip.winfo_width())
            H = strip.winfo_height()
            dur = rep["summary"]["dur"]
            t0s = float(rep.get("t_shift") or 0.0)
            strip.create_rectangle(0, 0, W, H, fill=LOGBG, outline="")
            rows = {3: (2, H / 3), 2: (H / 3 + 1, 2 * H / 3), 1: (2 * H / 3 + 1, H - 2)}
            for m in rep["moments"]:
                if not sev_v[m["sev"]].get():
                    continue
                x0 = (m["t0"] - t0s) / dur * W
                x1 = max(x0 + 2, (m["t1"] - t0s) / dur * W)
                y0, y1 = rows[m["sev"]]
                strip.create_rectangle(x0, y0, x1, y1, fill=AN_COL[m["sev"]], outline="")
            for s_ in range(0, int(dur) + 1, max(10, int(dur / 12) // 10 * 10 or 10)):
                x = s_ / dur * W
                strip.create_line(x, H - 6, x, H, fill=MUT)

        def fill():
            tv.delete(*tv.get_children())
            rep = REP["r"]
            if not rep:
                return
            for i, m in enumerate(rep["moments"]):
                if not sev_v[m["sev"]].get():
                    continue
                tv.insert("", "end", iid=str(i), values=(fmt_(m["t0"]), f"{m['t1'] - m['t0']:.1f} с", m["title"],
                                                         m.get("where") or "", m["text"]), tags=(f"s{m['sev']}",))
            to.delete(*to.get_children())
            for r in rep["objects"]:
                ln_ = ", ".join(f"{AN_LANE_RU.get(g, g)} {v} %" for g, v in r["lanes"].items() if v >= 3)
                to.insert("", "end", values=(r["name"], r["place"], ln_, "да" if r.get("moves") else "",
                                             f"{r['en_share']:.0f} %", "" if r.get("level_diff") is None else
                                             f"{r['level_diff']:+.1f}", "" if r.get("en_left") is None else
                                             f"{r['en_left']:+.0f}", "" if r.get("ru_vs_en") is None else
                                             f"{r['ru_vs_en']:+.0f}"))
            sum_v.set(summary(rep))
            draw_strip()

        def on_sel(e=None):
            s_ = tv.selection()
            if not s_ or not REP["r"]:
                return
            m = REP["r"]["moments"][int(s_[0])]
            det_v.set(f"{fmt_(m['t0'])} – {fmt_(m['t1'])}  {m['title']}" + (f" ({m['where']})" if m.get("where") else "")
                      + f": {m['text']}")

        def on_go(e=None):
            s_ = tv.selection()
            if not s_ or not REP["r"] or not seek:
                return
            m = REP["r"]["moments"][int(s_[0])]
            try:
                seek(max(0.0, m["t0"] - 1.0))
            except Exception as ex:
                act_log("анализ", f"переход плеером: {ex}")
        tv.bind("<<TreeviewSelect>>", on_sel)
        tv.bind("<Double-1>", on_go)
        tv.bind("<Return>", on_go)

        def on_strip(e):
            rep = REP["r"]
            if not rep or not seek:
                return
            t_ = e.x / max(1, strip.winfo_width()) * rep["summary"]["dur"] + float(rep.get("t_shift") or 0.0)
            seek(max(0.0, t_ - 1.0))
        strip.bind("<Button-1>", on_strip)
        strip.bind("<Configure>", lambda e: draw_strip())

        def run():
            if np is None:
                messagebox.showerror("Анализ дорожек", "Не найден компонент NumPy. Установите его в окне «Инструменты».",
                                     parent=dlg); return
            miss = [n_ for n_ in ("film.atmos", "ai_map.npz") if not os.path.isfile(os.path.join(work, n_))]
            if miss or not os.path.isdir(os.path.join(work, "ai_stems")):
                messagebox.showwarning("Анализ дорожек", "В рабочей папке нет разметки ИИ (film.atmos, ai_map.npz, "
                                       "ai_stems). Сначала сделайте сэмпл или фильм с ИИ — до «Разметки ИИ».",
                                       parent=dlg); return
            if not ru or not job.get("ru_src"):
                messagebox.showwarning("Анализ дорожек", "Не найдено задание (какая дорожка — дубляж): "
                                       "sample_job.json рядом с рабочей папкой.", parent=dlg); return
            if not os.path.isfile(job["ru_src"]):
                messagebox.showwarning("Анализ дорожек", "Нет файла с дубляжом:\n" + job["ru_src"], parent=dlg); return
            ev_ = threading.Event()
            CAN["ev"] = ev_
            b_go.configure(state="disabled")
            stat_.set("Анализ…")
            tools_ = tools_map()
            pans_ = side_pans(ru.get("layout") or "5.1(side)")
            delays_ = stt.get("delays") or [[0.0, 0]]
            act_log("анализ", f"начат: {work}" + (" (+ после сборки)" if result else ""))

            def work_():
                try:
                    rep = track_analysis(work, tools_, job["ru_src"], int(ru["index"]), pans_, delays_,
                                         _QuietRunner(ev_), log=lambda t: act_log("анализ", t),
                                         prog=lambda f, m=None: Q_.put(("p", f, m)), result=result, t_shift=t_shift)
                    Q_.put(("done", rep))
                except Cancelled:
                    Q_.put(("stop",))
                except Exception as ex:
                    import traceback
                    act_log("анализ", "ошибка: " + traceback.format_exc()[-1500:])
                    Q_.put(("err", str(ex)))
            threading.Thread(target=work_, daemon=True, name="анализ").start()

        def pump():
            try:
                while True:
                    m = Q_.get_nowait()
                    if m[0] == "p":
                        prg_["value"] = m[1]
                        if m[2]:
                            stat_.set(m[2])
                    elif m[0] == "done":
                        REP["r"] = m[1]
                        prg_["value"] = 1.0
                        n3 = sum(1 for x_ in m[1]["moments"] if x_["sev"] == 3)
                        stat_.set(f"Готово за {m[1].get('took', 0):.0f}\u00a0с: мест {len(m[1]['moments'])}, важных {n3}")
                        b_go.configure(state="normal")
                        act_log("анализ", f"готово: мест {len(m[1]['moments'])}, важных {n3}")
                        fill()
                    elif m[0] == "stop":
                        stat_.set("Остановлено"); b_go.configure(state="normal")
                    elif m[0] == "err":
                        stat_.set("Ошибка"); b_go.configure(state="normal")
                        messagebox.showerror("Анализ дорожек", m[1], parent=dlg)
            except queue.Empty:
                pass
            if dlg.winfo_exists():
                dlg.after(150, pump)
        b_go.configure(command=run)
        b_cancel.configure(command=lambda: CAN["ev"] and CAN["ev"].set())
        dlg.protocol("WM_DELETE_WINDOW", lambda: (CAN["ev"] and CAN["ev"].set(), dlg.destroy()))
        try:
            old_ = json.load(open(os.path.join(work, "analysis.json"), encoding="utf-8"))
            if old_.get("ver") == AN_VER:
                REP["r"] = old_
                stat_.set(f"Прошлый анализ от {old_.get('made', '')}; «Начать анализ» — заново")
                dlg.after(100, fill)
        except Exception:
            pass
        dlg.bind("<Escape>", lambda e: (CAN["ev"] and CAN["ev"].set(), dlg.destroy()))
        dlg_show(dlg, parent, w=sp(1100), h=sp(760), minw=sp(600), minh=sp(420))
        AMIN = {"job": None, "h0": dlg.minsize()[1]}

        def an_min_fit():
            AMIN["job"] = None
            try:
                tab_h = max(0, nb_.winfo_height() - t1_.winfo_height())
                need_ = (top_.winfo_reqheight() + 2 * sp(8) + tab_h + sp(8) + 2 * sp(8) + flt.winfo_reqheight()
                         + sp(6) + strip.winfo_reqheight() + sp(6) + sp1._call(sp1.min_a, 0) + sp1.T
                         + sp1._call(sp1.min_b, 0))
                mh_ = max(AMIN["h0"], min(need_, screen_of(dlg)[3] - UI_PAD_H - sp(8)))
                if dlg.minsize()[1] != mh_:
                    dlg.minsize(dlg.minsize()[0], mh_)
            except Exception:
                pass

        def an_min_later(e):
            if e.widget in (dlg, top_, flt) and not AMIN["job"]:
                AMIN["job"] = dlg.after(60, an_min_fit)
        dlg.bind("<Configure>", an_min_later, add="+")
        dlg.after(150, pump)
        return dlg
