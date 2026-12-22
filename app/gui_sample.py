    def sample_window():
        if not state.get("source"):
            return
        if not find_mpv():
            if messagebox.askyesno("Плеер", "Для сэмпла нужен плеер mpv. Открыть окно «Инструменты», "
                                            "чтобы установить его?", parent=root):
                tools_dialog()
            return
        info, src = state["info"], state["source"]
        dur = float(info.get("format", {}).get("duration") or 0)
        dlg = player_window("Сэмпл — " + os.path.basename(src), uipx(1280), uipx(860))
        S = {"pipe": None, "moments": [], "drag": False, "plan": None, "subs_touched": True}
        q2 = queue.Queue()
        s_shut = tk.BooleanVar(value=False)
        top2 = ttk.Frame(dlg)
        top2.pack(fill="x", padx=sp(12), pady=(sp(8), 0))
        ttk.Checkbutton(top2, text="Выключить компьютер по окончании", variable=s_shut).pack(side="right")
        s_where, cb_where, _b_where = where_selector(
            top2, dlg, {"server", "colab", "modal"}, "сэмпл", lambda: modal_settings_dialog(),
            tip_text="Где модель Kim размечает речь сэмпла. Свой сервер — по SSH, всё делает программа. Google Colab — "
                     "бесплатная видеокарта Google: архив нужно выбрать в браузере самому. Modal — несколько "
                     "видеокарт сразу в пределах бесплатных $30 в месяц. Дальше сэмпл продолжается здесь.")
        for w_ in top2.winfo_children():
            if w_.winfo_class() == "TLabel" and str(w_.cget("text")).startswith("Где считать"):
                w_.pack_configure(padx=(0, sp(8)))

        def modal_settings_dialog():
            d_ = tk.Toplevel(dlg)
            d_.title("Modal")
            d_.configure(bg=CARD)
            d_.transient(dlg)
            f_ = ttk.Frame(d_, style="Card.TFrame", padding=sp(16))
            f_.pack(fill="both", expand=True)
            ttk.Label(f_, text="Modal — ИИ сэмпла на нескольких видеокартах", style="H.TLabel").pack(anchor="w")
            sp_ = modal_spent(settings)
            ttk.Label(f_, text=f"Потрачено в этом месяце (по подсчёту программы): ${sp_:.2f} из ${MODAL_FREE:.0f} "
                               f"бесплатных. При ${MODAL_STOP:.0f} программа Modal не запускает; один запуск — не "
                               f"больше ${MODAL_RUN_CAP:.0f}.\nФайлы в Modal не хранятся: задание живёт только в "
                               "контейнерах, пока они работают.", style="Muted.TLabel", wraplength=sp(600),
                      justify="left").pack(anchor="w", pady=(sp(4), sp(12)))
            r1 = ttk.Frame(f_, style="Card.TFrame")
            r1.pack(fill="x")
            ttk.Label(r1, text="Видеокарта:").pack(side="left")
            gv_ = ttk.Combobox(r1, state="readonly", width=52, values=[MODAL_GPU_TEXT[g] for g in MODAL_GPUS])
            gv_.set(MODAL_GPU_TEXT[modal_gpu(settings)])
            gv_.pack(side="left", padx=sp(8))
            r2 = ttk.Frame(f_, style="Card.TFrame")
            r2.pack(fill="x", pady=(sp(8), 0))
            ttk.Label(r2, text="Сколько видеокарт сразу (не больше):").pack(side="left")
            nv_ = tk.StringVar(value=str(modal_ngpu(settings)))
            ttk.Combobox(r2, state="readonly", width=4, textvariable=nv_,
                         values=[str(i) for i in range(1, MODAL_MAX_GPU + 1)]).pack(side="left", padx=sp(8))
            ttk.Label(r2, text="(короткому сэмплу программа берёт меньше — по карте на 1¼ мин)",
                      style="Muted.TLabel").pack(side="left")
            st_ = tk.StringVar(value="Вход выполнен" if modal_logged_in() else "Вход в Modal ещё не выполнен")
            ttk.Label(f_, textvariable=st_).pack(anchor="w", pady=(sp(12), 0))
            bb_ = ttk.Frame(f_, style="Card.TFrame")
            bb_.pack(fill="x", pady=(sp(12), 0))

            def login_():
                st_.set("Установка клиента Modal и открытие страницы входа…")

                def w_():
                    try:
                        modal_install(lambda t__: dlg.after(0, view.log, t__))
                        p_ = modal_login_start(lambda t__: dlg.after(0, view.log, t__))
                        p_.wait(timeout=900)
                        dlg.after(0, st_.set, "Вход выполнен" if modal_logged_in() else "Вход не завершён")
                    except Exception as ex:
                        dlg.after(0, st_.set, f"Не получилось: {ex}"[:300])
                threading.Thread(target=w_, daemon=True).start()
            tip(Btn(bb_, text="Войти в Modal", command=login_),
                "Откроется сайт Modal: войдите (или зарегистрируйтесь) — программа получит ключ сама.").pack(
                side="left")
            tip(Btn(bb_, text="Расходы на сайте", command=lambda: open_system(MODAL_USAGE_URL)),
                "Страница Usage & Billing в Modal: настоящие расходы и предел трат.").pack(side="left", padx=sp(8))
            rc_ = ttk.Frame(f_, style="Card.TFrame")
            rc_.pack(fill="x", pady=(sp(12), 0), before=bb_)
            ttk.Label(rc_, text="На сайте Modal за этот месяц, $:").pack(side="left")
            site_v = tk.StringVar()
            ttk.Entry(rc_, textvariable=site_v, width=8).pack(side="left", padx=sp(8))

            def calib_():
                try:
                    v_ = float(site_v.get().replace(",", ".").replace("$", "").strip())
                except ValueError:
                    messagebox.showwarning("Modal", "Введите сумму числом, например 0.52.", parent=d_)
                    return
                f0_ = modal_factor(settings)
                f1_ = modal_calibrate(settings, v_)
                act_log("сэмпл", f"Modal: сверка с сайтом ${v_:.2f}, поправка ×{f0_:.2f} → ×{f1_:.2f}")
                view.log(f"  Modal: сверено с сайтом — за месяц ${v_:.2f}; дальше подсчёт с поправкой ×{f1_:.2f}")
                d_.destroy()
                modal_settings_dialog()
            tip(Btn(rc_, text="Сверить", command=calib_),
                "Введите, сколько Modal показывает в Usage & Billing за этот месяц (до вычета бесплатных $30): счёт "
                "месяца станет таким, а дальше подсчёт программы будет поправлен во столько же раз.").pack(side="left")
            ttk.Label(rc_, text=f"поправка ×{modal_factor(settings):.2f}", style="Muted.TLabel").pack(side="left",
                                                                                                     padx=sp(8))

            def ok_():
                settings["modal_gpu"] = next(g for g in MODAL_GPUS if MODAL_GPU_TEXT[g] == gv_.get())
                settings["modal_n"] = int(nv_.get())
                try:
                    save_settings(settings)
                except Exception:
                    pass
                act_log("сэмпл", f"Modal: {settings['modal_gpu']} ×{settings['modal_n']}")
                d_.destroy()
            Btn(bb_, text="Готово", style="Accent.TButton", command=ok_).pack(side="right")
            Btn(bb_, text="Отмена", command=d_.destroy).pack(side="right", padx=sp(8))
            d_.update_idletasks()
            try:
                d_.geometry(f"+{dlg.winfo_rootx() + uipx(180)}+{dlg.winfo_rooty() + uipx(120)}")
            except Exception:
                pass

        tabs = ttk.Notebook(dlg)
        tabs.pack(fill="both", expand=True, padx=sp(8), pady=sp(8))
        t1 = ttk.Frame(tabs, style="Card.TFrame", padding=sp(8))
        t2 = ttk.Frame(tabs, style="Card.TFrame", padding=sp(8))
        tabs.add(t1, text="Фрагмент")
        tabs.add(t2, text="Обработка")
        def smp_save(split_):
            key_ = getattr(split_, "_adub_key", None)
            if not key_:
                return
            try:
                if split_.frac is None:
                    settings.pop(key_, None)
                else:
                    settings[key_] = round(split_.frac, 4)
                save_settings(settings)
            except Exception:
                pass
        SW = {"combo": [], "rows": [], "ao": [], "heads": [], "bb": [], "vals": []}
        SMN = {"fn": None}

        def smp_min_soon():
            try:
                if SMN["fn"] is not None:
                    dlg.after(50, SMN["fn"])
            except Exception:
                pass

        def smp_side_pad():
            return 2 * sp(12) + sp(UI_SB_THIN) + sp(4)

        def smp_side_min():
            try:
                w_ = [sp(120) + sum(b_.winfo_reqwidth() + sp(4) for b_ in bs_) for _cb, *bs_ in SW["combo"]]
                vw_ = sp(100)
                for v_ in SW["vals"]:
                    f_ = ttk.Style(v_).lookup(str(v_.cget("style")) or "TLabel", "font") or "TkDefaultFont"
                    tv_ = str(v_.cget("textvariable"))
                    vw_ = max([vw_] + [int(v_.tk.call("font", "measure", f_, x_)) + sp(6)
                                       for x_ in str(v_.getvar(tv_) if tv_ else v_.cget("text")).split()])
                w_ += [S_LBL_W + 2 * sp(8) + vw_ + b_.winfo_reqwidth() for b_ in SW["rows"]]
                w_ += [l_.winfo_reqwidth() + sp(8) + b_.winfo_reqwidth() for l_, b_ in SW["heads"]]
                w_ += [b_.winfo_reqwidth() for b_ in SW["ao"] + SW["bb"]]
                return max(w_ or [sp(300)]) + smp_side_pad()
            except Exception:
                return sp(360)

        def smp_side_nat():
            try:
                w_ = [sum(w__.winfo_reqwidth() for w__ in ws_) + sp(4) * (len(ws_) - 1) for ws_ in SW["combo"]]
                w_ += [S_LBL_W + 2 * sp(8) + sp(232) + b_.winfo_reqwidth() for b_ in SW["rows"]]
                w_.append(sum(b_.winfo_reqwidth() for b_ in SW["ao"]) + sp(8) * max(0, len(SW["ao"]) - 1))
                w_.append(sum(b_.winfo_reqwidth() for b_ in SW["bb"][:2]) + sp(8))
                return max(max(w_ or [0]) + smp_side_pad(), smp_side_min())
            except Exception:
                return sp(440)

        def smp_left_min():
            try:
                return max(ctl_l.winfo_reqwidth(), sum(ctl_parts())) + sp(4)
            except Exception:
                return sp(440)

        def smp_left_def():
            room_ = hs.total() - hs.T
            lo_, hi_ = hs.limits(hs.total())
            return max(lo_, min(hi_, room_ - min(smp_side_nat(), int(room_ * 0.4))))

        def smp_top_min():
            try:
                return sp(120) + tl.winfo_reqheight() + ctl.winfo_reqheight() + 2 * sp(8)
            except Exception:
                return sp(220)

        def side_top_nat():
            try:
                return side_in.winfo_reqheight() + side_out.master.winfo_reqheight()
            except Exception:
                return sp(480)

        def bm_need():
            try:
                h_ = bm.winfo_reqheight()
                box_ = cards.master.master
                if box_.winfo_manager():
                    h_ -= box_.winfo_reqheight() + sp(8)
                return h_
            except Exception:
                return sp(120)

        def card_pitch():
            try:
                kids_ = cards.winfo_children()
                if kids_:
                    return max(w_.winfo_reqheight() for w_ in kids_) + 2 * sp(4)
            except Exception:
                pass
            return C_ROW["h"] - sp(4)

        def cards_rows():
            try:
                n_ = len(cards.winfo_children())
                return (n_ + max(1, C_ROW["n"]) - 1) // max(1, C_ROW["n"]) if n_ else 0
            except Exception:
                return 0

        def one_row():
            return sp(8) + card_pitch()

        def rows_all():
            return sp(8) + max(1, cards_rows()) * card_pitch()

        def band_vid_min():
            try:
                return sp(80) + tl.winfo_reqheight() + ctl.winfo_reqheight() + 2 * sp(8)
            except Exception:
                return sp(180)

        def band_top_min():
            try:
                nat_ = side_top_nat()
                ends_ = side_row_ends()
                row1_ = ends_[0] if ends_ else sp(120)
                lo_ = max(band_vid_min(), min(nat_, side_out.master.winfo_reqheight() + row1_))
                if S["moments"]:
                    lo_ = max(lo_, min(nat_, bv.total() - bv.T - bm_need() - rows_all()))
                return lo_
            except Exception:
                return sp(260)

        def band_bot_min():
            try:
                return bm_need()
            except Exception:
                return sp(120)

        def side_row_ends():
            ends_ = []
            for w_ in side.pack_slaves():
                try:
                    if getattr(w_, "_adub_keep_next", False):
                        continue
                    y_, m_ = w_.winfo_y(), w_.master
                    while m_ is not None and str(m_) != str(side_in):
                        y_ += m_.winfo_y()
                        m_ = m_.master
                    h_ = w_.winfo_height() if w_.winfo_height() > 1 else w_.winfo_reqheight()
                    ends_.append(y_ + h_)
                except Exception:
                    pass
            return sorted(ends_)

        def band_cands(total):
            room_ = total - bv.T
            nat_ = max(side_top_nat(), smp_top_min())
            so_ = side_out.master.winfo_reqheight()
            need_ = bm_need() + one_row()
            rows_ = sorted({x_ for x_ in [so_ + e_ for e_ in side_row_ends()] + [nat_]
                            if x_ <= nat_ and room_ - x_ >= need_})
            head_ = room_ - bm_need()
            if rows_:
                head_ = None
            return rows_, head_

        def band_top_def():
            nat_ = max(side_top_nat(), smp_top_min())
            try:
                if bv.total() <= 1:
                    return nat_
                room_ = bv.total() - bv.T
                rows_, head_ = band_cands(bv.total())
                if nat_ in rows_:
                    return nat_
                lo_ = band_hard_min()
                rows_ = [x_ for x_ in rows_ if x_ >= lo_]
                return max(rows_) if rows_ else (head_ if head_ is not None else nat_)
            except Exception:
                return nat_

        def band_hard_min():
            try:
                ends_ = side_row_ends()
                return max(sp(40) + tl.winfo_reqheight() + ctl.winfo_reqheight() + 2 * sp(8),
                           min(side_top_nat(), side_out.master.winfo_reqheight() + (ends_[0] if ends_ else sp(120))))
            except Exception:
                return sp(200)

        def band_snap(pos, total):
            try:
                lo_, hi_ = bv.limits(total)
                rows_, head_ = band_cands(total)
                in_ = [x_ for x_ in rows_ if lo_ <= x_ <= hi_]
                if not in_:
                    in_ = [x_ for x_ in rows_ if band_hard_min() <= x_ <= hi_][-1:]
                pool_ = in_ + ([head_] if head_ is not None else [])
                if not pool_:
                    return max(lo_, min(hi_, pos))
                return min(pool_, key=lambda x_: (abs(x_ - pos), -x_))
            except Exception:
                return pos

        class BandSplit(UiSplit):

            def place(self, pos, total):
                UiSplit.place(self, band_snap(pos, total), total)
                cards_box_later()

            def layout(self, force=False):
                try:
                    total = self.total()
                    if total <= 1 or self.solo:
                        return
                    if not S.get("bm_open"):
                        pos = max(1, total - self.T - bm_need())
                    else:
                        lo, hi = self.limits(total)
                        pos = band_snap(max(lo, min(hi, self.want(total))), total)
                    if force or pos != self.pos or total != self.tot:
                        UiSplit.place(self, pos, total)
                        cards_box_later()
                except Exception:
                    pass

            def _press(self, e):
                if not S.get("bm_open"):
                    return "break"
                return UiSplit._press(self, e)

            def reset(self, e=None):
                if not S.get("bm_open"):
                    return "break"
                return UiSplit.reset(self, e)

        def band_frac():
            f_ = pane_frac("smp_band_v")
            return f_ if f_ is not None and 0.15 <= f_ <= 0.95 else None

        settings.pop("smp_pane_v", None)
        settings.pop("smp_side_v", None)
        bv = BandSplit(t1, "vertical", min_a=band_top_min, min_b=band_bot_min, default=band_top_def,
                       frac=band_frac(), on_change=smp_save, bg=CARD)
        bv._adub_key = "smp_band_v"
        bv.box.pack(fill="both", expand=True)
        S["bm_open"] = False
        bv.sash.configure(cursor="")
        hs = UiSplit(bv.a, "horizontal", min_a=smp_left_min, min_b=smp_side_min, default=smp_left_def,
                     frac=pane_frac("smp_pane_h"), on_change=lambda s_: (smp_save(s_), band_later()), bg=CARD)
        hs._adub_key = "smp_pane_h"
        hs.box.pack(fill="both", expand=True)

        def rv_fit(e=None):
            smp_min_later()
            if bv.drag is None:
                bv.layout()

        def band_later():
            for ms_ in (50, 300):
                try:
                    dlg.after(ms_, rv_fit)
                except Exception:
                    pass
        for p_ in (bv.a, bv.b, hs.a, hs.b):
            p_.configure(style="Card.TFrame")
        s_top = hs.a
        s_top.columnconfigure(0, weight=1)
        s_top.rowconfigure(0, weight=1)
        vid = tk.Frame(s_top, bg="black")
        vid.grid(row=0, column=0, sticky="nsew")
        side_in = scroll_area(hs.b, CARD, on_req=lambda: side_out_later())

        def pad_lr(w_):
            try:
                p_ = [int(float(str(x).rstrip("p"))) for x in w_.tk.splitlist(w_.cget("padding"))]
                return (p_[0] + p_[2]) if len(p_) >= 3 else (2 * p_[0] if p_ else 0)
            except Exception:
                pass
            try:
                return 2 * int(float(str(w_.cget("padx"))))
            except Exception:
                return 0

        def wrap_live(w_, min_w=None):
            m_ = w_.master

            def fit(e=None):
                try:
                    W = m_.winfo_width()
                    if W <= 1:
                        return
                    oth = 0
                    if str(w_.pack_info().get("side")) in ("left", "right"):
                        oth = sum(c_.winfo_reqwidth() + _ui_pad_sum(c_.pack_info().get("padx", 0))
                                  for c_ in m_.winfo_children() if str(c_) != str(w_) and c_.winfo_manager() == "pack"
                                  and str(c_.pack_info().get("side")) in ("left", "right"))
                    wl = max(min_w or sp(120), W - pad_lr(m_) - oth - _ui_pad_sum(w_.pack_info().get("padx", 0))
                             - sp(4))
                    s_ = str(w_.cget("wraplength")).strip()
                    if abs(wl - (int(float(s_)) if s_ else 0)) > 2:
                        w_.configure(wraplength=wl)
                except Exception:
                    pass
            m_.bind("<Configure>", fit, add="+")
            return w_
        dlg._adub_splits = {"h": hs, "band": bv}
        dlg._adub_band = {"ends": lambda: side_row_ends(), "snap": lambda p_: band_snap(p_, bv.total()),
                          "so": lambda: side_out.master.winfo_reqheight(), "head": lambda: bm_need(),
                          "row": lambda: one_row()}
        try:
            pl = MpvPlayer(vid, extra=("--pause=yes",), autocrop=True)
        except Exception as ex:
            dlg.destroy(); messagebox.showerror("Плеер", str(ex), parent=root); return
        o_tr = selected_en() if state.get("en_src") == src and selected_en() else \
            next((t for t in audio_tracks(info) if t["lang"] in ("eng", "en")), None)
        pl.load(src, aid=audio_order(info, o_tr["index"]) if o_tr else None)

        TLK = {"h": sp(32), "m": sp(10), "y": sp(16), "lw": max(2, sp(6)), "r": sp(7), "tri": sp(5)}
        tl = tk.Canvas(s_top, height=TLK["h"], bg=PANEL, highlightthickness=0, cursor="hand2")
        tl.grid(row=1, column=0, sticky="ew", pady=(sp(8), 0))
        a_v, b_v, pos_v = tk.StringVar(), tk.StringVar(), tk.StringVar(value="0:00:00 / " + fmt_time(dur)[:-3])
        def now():
            v = pl.get("time-pos")
            return float(v) if v is not None else None
        def x_of(t_):
            m_ = TLK["m"]
            w = max(10, tl.winfo_width() - 2 * m_)
            return m_ + w * (t_ / dur if dur else 0)
        def t_of(x):
            m_ = TLK["m"]
            w = max(10, tl.winfo_width() - 2 * m_)
            return max(0.0, min(dur, (x - m_) / w * dur)) if dur else 0.0
        def draw_tl(cur=None):
            tl.delete("all")
            W = tl.winfo_width()
            m_, y, lw, r, tri, h = TLK["m"], TLK["y"], TLK["lw"], TLK["r"], TLK["tri"], TLK["h"]
            tl.create_line(m_, y, W - m_, y, fill=FIELD, width=lw, capstyle="round")
            a_, b_ = parse_tc(a_v.get() or ""), parse_tc(b_v.get() or "")
            if a_ is not None and b_ is not None and b_ > a_:
                tl.create_rectangle(x_of(a_), sp(4), x_of(b_), h - sp(4), fill="#3b3570", outline=ACC)
            for t_, sc_, *_ in S["moments"]:
                x = x_of(t_)
                tl.create_polygon(x - tri, sp(2), x + tri, sp(2), x, sp(9), fill=WARNC, outline="")
            if cur is not None:
                x = x_of(cur)
                tl.create_line(m_, y, x, y, fill=ACC, width=lw, capstyle="round")
                tl.create_oval(x - r, y - r, x + r, y + r, fill=TXT, outline=ACC, width=max(2, sp(2)))
        def drag(e):
            S["drag"] = True
            t_ = t_of(e.x)
            draw_tl(t_)
            pos_v.set(fmt_ms(t_) + " / " + fmt_time(dur)[:-3])
        def release(e):
            t_ = t_of(e.x)
            pl.cmd("seek", t_, "absolute")
            S["drag"] = False
        tl.bind("<Button-1>", drag)
        tl.bind("<B1-Motion>", drag)
        tl.bind("<ButtonRelease-1>", release)
        tl.bind("<Configure>", lambda e: draw_tl(now()))

        ctl = ttk.Frame(s_top, style="Card.TFrame")
        ctl.grid(row=2, column=0, sticky="ew", pady=(sp(8), 0))
        ctl.columnconfigure(1, weight=1)
        ctl_l = ttk.Frame(ctl, style="Card.TFrame")
        ctl_r = ttk.Frame(ctl, style="Card.TFrame")
        ctl_l.grid(row=0, column=0, sticky="w")
        ctl_r.grid(row=0, column=2, sticky="e")

        def ctl_parts():
            base_ = sum(w_.winfo_reqwidth() for w_ in (b_a, e_a, b_b, e_b)) + 2 * (sp(4) + sp(12))
            return base_, len_l.winfo_reqwidth(), ctl_hint.winfo_reqwidth() + sp(8)

        def ctl_fit(e=None):
            try:
                W = ctl.winfo_width()
                base_, lw_, hw_ = ctl_parts()
                rw_ = base_ + lw_ + hw_
                two = W > 1 and W < ctl_l.winfo_reqwidth() + sp(12) + rw_
                if two != S.get("ctl_two"):
                    S["ctl_two"] = two
                    if two:
                        ctl_r.grid_configure(row=1, column=0, columnspan=3, sticky="w", pady=(sp(8), 0))
                    else:
                        ctl_r.grid_configure(row=0, column=2, columnspan=1, sticky="e", pady=0)
                if W > 1:
                    hint_ = not two or W >= rw_
                    if hint_ and not ctl_hint.winfo_manager():
                        ctl_hint.pack(side="right", padx=(0, sp(8)))
                    elif not hint_ and ctl_hint.winfo_manager():
                        ctl_hint.pack_forget()
                    low_ = two and W < base_ + lw_
                    if low_ and len_l.winfo_manager() != "grid":
                        len_l.pack_forget()
                        len_l.grid(row=2, column=0, columnspan=3, sticky="e", pady=(sp(4), 0))
                    elif not low_ and len_l.winfo_manager() != "pack":
                        len_l.grid_forget()
                        len_l.pack(in_=ctl_r, side="right", before=e_b)
            except Exception:
                pass
        for w_ in (ctl, ctl_l, ctl_r):
            w_.bind("<Configure>", ctl_fit, add="+")
        ctl.bind("<Configure>", lambda e: rv_fit(), add="+")
        tip(Btn(ctl_l, text="", icon="playpause", width=2, command=lambda: pl.cmd("cycle", "pause")),
            "Играть / пауза.").pack(side="left")
        ttk.Label(ctl_l, textvariable=pos_v, style="Card.TLabel", width=21).pack(side="left", padx=(sp(8), sp(8)))
        step_v = tk.StringVar(value="5 с")
        def step_sec():
            t = (step_v.get() or "").strip().lower().replace(",", ".")
            if ":" in t:
                v = parse_tc(re.sub(r"[^\d:.]", "", t))
                return v if v and v > 0 else 5.0
            m_ = re.search(r"(\d+(?:\.\d+)?)\s*([a-zа-яё]*)", t)
            if not m_:
                return 5.0
            v, u = float(m_.group(1)), m_.group(2)
            if u.startswith(("ч", "h")):
                v *= 3600
            elif u.startswith(("м", "m")) and not u.startswith(("мс", "ms")):
                v *= 60
            return v if v > 0 else 5.0
        tip(Btn(ctl_l, text="− ", width=2, command=lambda: pl.cmd("seek", -step_sec(), "relative+exact")),
            "Назад на выбранный шаг.").pack(side="left")
        cb_step = ttk.Combobox(ctl_l, textvariable=step_v, width=4, values=[f"{i} с" for i in range(1, 11)] + ["30 с", "1 мин", "5 мин", "10 мин", "1 ч"],
                               justify="center")
        cb_step.pack(side="left", padx=sp(4))
        step_v.trace_add("write", lambda *_: cb_step.configure(width=max(3, len(step_v.get().strip()) + 1)))
        cb_step.bind("<Button-1>", lambda e: (e.widget.focus_force(), None)[1], add="+")
        tip(Btn(ctl_l, text=" +", width=2, command=lambda: pl.cmd("seek", step_sec(), "relative+exact")),
            "Вперёд на выбранный шаг.").pack(side="left")

        def smp_fill_set(on):
            try:
                settings["smp_fill"] = bool(on)
                save_settings(settings)
            except Exception:
                pass
            try:
                pl.set("panscan", 1.0 if on else 0.0)
                b_fill.configure(text="Весь кадр" if on else "Заполнить")
                vid.after(800, smp_vid_log)
            except Exception:
                pass

        def smp_vid_log():
            try:
                od_ = pl.get("osd-dimensions") or {}
                vp_ = pl.get("video-params") or {}
                act_log("сэмпл", f"видео: панель {vid.winfo_width()}×{vid.winfo_height()}, mpv "
                                 f"{od_.get('w')}×{od_.get('h')} поля л{od_.get('ml')} п{od_.get('mr')} "
                                 f"в{od_.get('mt')} н{od_.get('mb')}, кадр {vp_.get('dw')}×{vp_.get('dh')} "
                                 f"({vp_.get('aspect')}), полосы: {pl.crop_state or 'ищутся'}, "
                                 f"panscan {pl.get('panscan')}")
            except Exception:
                pass

        def smp_crop_wait(n=0):
            try:
                if pl.crop_state is None and n < 120:
                    vid.after(500, lambda: smp_crop_wait(n + 1)); return
                vid.after(500, smp_vid_log)
            except Exception:
                pass
        b_fill = tip(Btn(ctl_l, text="Заполнить", command=lambda: smp_fill_set(not settings.get("smp_fill"))),
                     "Картинка во всю панель видео: края кадра обрезаются (вшитые чёрные полосы\n"
                     "убираются всегда, сами). Ещё раз — «Весь кадр»: кадр целиком, с полями.")
        b_fill.pack(side="left", padx=(sp(8), 0))
        if settings.get("smp_fill"):
            vid.after(300, lambda: smp_fill_set(True))
        smp_crop_wait()
        len_v = tk.StringVar()
        def mark(v):
            t_ = now()
            if t_ is not None:
                v.set(fmt_time(t_)[:-3]); upd_len()
        def upd_len(*_):
            a_, b_ = parse_tc(a_v.get() or ""), parse_tc(b_v.get() or "")
            len_v.set(f"длина {fmt_time(b_ - a_)[:-3]}" if a_ is not None and b_ is not None and b_ > a_ else "")
            draw_tl(now())
        len_l = ttk.Label(ctl, textvariable=len_v, style="Muted.TLabel")
        len_l.pack(in_=ctl_r, side="right")
        e_b = ttk.Entry(ctl_r, textvariable=b_v, width=10); e_b.pack(side="right", padx=(sp(4), sp(12)))
        b_b = Btn(ctl_r, text="Конец здесь", command=lambda: mark(b_v)); b_b.pack(side="right")
        e_a = ttk.Entry(ctl_r, textvariable=a_v, width=10); e_a.pack(side="right", padx=(sp(4), sp(12)))
        b_a = Btn(ctl_r, text="Начало здесь", command=lambda: mark(a_v)); b_a.pack(side="right")
        ctl_hint = ttk.Label(ctl_r, text="ч:мм:сс", style="Muted.TLabel")
        ctl_hint.pack(side="right", padx=(0, sp(8)))
        len_v.trace_add("write", lambda *_: ctl.after_idle(ctl_fit))
        len_v.trace_add("write", lambda *_: smp_min_soon())
        def go_to(v):
            t_ = parse_tc(v.get() or "")
            if t_ is not None:
                v.set(fmt_time(t_)[:-3]); pl.cmd("seek", t_, "absolute")
            upd_len()
        for e_, v_ in ((e_a, a_v), (e_b, b_v)):
            e_.bind("<Button-1>", lambda e: (e.widget.focus_force(), None)[1], add="+")
            e_.bind("<FocusOut>", upd_len)
            e_.bind("<Return>", lambda e, v_=v_: go_to(v_))

        bm_body, _bm_hd = section(bv.b, "Зрелищные моменты", pad=(sp(12), sp(8)), fill="both", expand=True, pady=0)
        bm = bm_body.master
        hdr = ttk.Frame(bm_body, style="Card.TFrame")
        hdr.pack(fill="x")
        bm_v = tk.StringVar(value="Выберите, что искать")
        hdr2 = ttk.Frame(bm_body, style="Card.TFrame")
        bm_bar = ttk.Progressbar(hdr2, mode="determinate", maximum=1000, length=sp(160))
        BM = {m_: {"state": {}, "moments": [], "removed": set(), "pct": 0.0, "done": False, "key": None,
                   "args": None, "aid": None, "gen": 0, "err": None, "opts": {"fx": True, "mv": True}}
              for m_ in ("atmos", "check")}
        S["moments"] = []
        b_mode = {"atmos": Btn(hdr, text="Эффекты", command=lambda: fx_click()),
                  "check": Btn(hdr, text="Озвучка", command=lambda: analyse("check"))}
        tip(b_mode["atmos"], "Найти зрелищные моменты оригинала: звук сверху, бас, тыловые каналы, движение объектов "
                             "Atmos.")
        b_mode["atmos"].pack(side="left", padx=(0, sp(8))); b_mode["check"].pack(side="left")
        def fx_click():
            e_ = s_en()
            if not (e_ and e_.get("atmos")):
                analyse("atmos"); return
            M = BM["atmos"]
            pop = tk.Toplevel(dlg)
            pop.overrideredirect(True)
            pop.configure(bg=BORDER)
            f_ = tk.Frame(pop, bg=PANEL, padx=sp(12), pady=sp(12))
            f_.pack(padx=1, pady=1)
            v_fx = tk.BooleanVar(value=M["opts"]["fx"]); v_mv = tk.BooleanVar(value=M["opts"]["mv"])
            def keep_one(other):
                if not (v_fx.get() or v_mv.get()):
                    other.set(True)
            ttk.Checkbutton(f_, text="Эффекты — звук сверху, бас, тылы", variable=v_fx,
                            command=lambda: keep_one(v_mv)).pack(anchor="w")
            ttk.Checkbutton(f_, text="Движение — объекты Atmos летают", variable=v_mv,
                            command=lambda: keep_one(v_fx)).pack(anchor="w", pady=(sp(4), 0))
            def go_():
                new = {"fx": v_fx.get(), "mv": v_mv.get()}
                changed = new != M["opts"]
                M["opts"].clear(); M["opts"].update(new)
                pop.destroy()
                if changed and M["state"].get("rows"):
                    e0, r0, ex0 = M["args"]
                    res_ = _moments_rank(M["state"]["rows"], [], "atmos", ex0, 8, 5, M["opts"])
                    M["moments"] = [x for x in res_ if not any(abs(x[0] - r_) < 45 for r_ in M["removed"])]
                analyse("atmos")
            Btn(f_, text="Искать", style="Accent.TButton", command=go_).pack(anchor="e", pady=(sp(12), 0))
            b_ = b_mode["atmos"]
            pop.update_idletasks()
            pop.geometry(f"+{b_.winfo_rootx()}+{b_.winfo_rooty() + b_.winfo_height() + 2}")
            pop.bind("<Escape>", lambda e: pop.destroy())
            def lost(e=None):
                def chk():
                    if not pop.winfo_exists():
                        return
                    w = pop.focus_get()
                    if w is None or not str(w).startswith(str(pop)):
                        pop.destroy()
                pop.after(150, chk)
            pop.bind("<FocusOut>", lost)
            pop.focus_force()

        def mode_menu(e, m_):
            mm = tk.Menu(dlg, tearoff=0, bg=PANEL, fg=TXT, activebackground=ACC, activeforeground="white")
            mm.add_command(label="Искать заново", command=lambda: analyse(m_, fresh=True))
            try: mm.tk_popup(e.x_root, e.y_root)
            finally: mm.grab_release()
        for m_, b_ in b_mode.items():
            b_.bind("<Button-3>", lambda e, m_=m_: mode_menu(e, m_))
        def bm_stop_():
            if S.get("bm_stop") and S.get("bm_running"):
                S["bm_stop"].set()
                bm_v.set("Остановка…")
        b_bm_stop = Btn(hdr2, text="Остановить", command=bm_stop_)
        b_bm_cont = Btn(hdr2, text="Продолжить", command=lambda: analyse(S.get("bm_mode", "atmos"), go=True))
        tip(b_bm_stop, "Остановить поиск зрелищных мест — найденное остаётся.")
        tip(b_bm_cont, "Продолжить остановленный поиск зрелищных мест.")
        bm_lbl = wrap_live(ttk.Label(bm_body, textvariable=bm_v, style="Muted.TLabel", justify="left",
                                     wraplength=sp(360)), min_w=sp(160))
        bm_lbl.pack(anchor="w", pady=(sp(4), 0))
        bm_lbl.bind("<Configure>", rv_fit, add="+")
        BL = {"job": None}

        def bm_lbl_place():
            BL["job"] = None
            try:
                W = hdr.winfo_width()
                if W <= 1:
                    return
                f_ = ttk.Style(bm_lbl).lookup("Muted.TLabel", "font") or "TkDefaultFont"
                tw_ = int(bm_lbl.tk.call("font", "measure", f_, bm_v.get() or " "))
                oth_ = sum(c_.winfo_reqwidth() + _ui_pad_sum(c_.pack_info().get("padx", 0))
                           for c_ in hdr.pack_slaves() if str(c_) != str(bm_lbl))
                inl_ = W >= oth_ + tw_ + sp(16) + sp(8)
                now_ = bool(bm_lbl.winfo_manager()) and str(bm_lbl.pack_info().get("in")) == str(hdr)
                if inl_ and not now_:
                    bm_lbl.pack_forget()
                    if hdr2.winfo_manager():
                        bm_lbl.pack(in_=hdr, side="left", padx=(sp(16), 0), before=hdr2)
                    else:
                        bm_lbl.pack(in_=hdr, side="left", padx=(sp(16), 0))
                elif not inl_ and (now_ or not bm_lbl.winfo_manager()) and S.get("bm_open"):
                    bm_lbl.pack_forget()
                    bm_lbl.pack(anchor="w", pady=(sp(4), 0), after=hdr)
                elif not inl_ and not S.get("bm_open") and bm_lbl.winfo_manager():
                    bm_lbl.pack_forget()
                rv_fit()
            except Exception:
                pass

        def bm_lbl_later(*_):
            if BL["job"] is None:
                try:
                    BL["job"] = dlg.after_idle(bm_lbl_place)
                except Exception:
                    pass
        bm_v.trace_add("write", bm_lbl_later)
        hdr.bind("<Configure>", lambda e: bm_lbl_later(), add="+")
        cards = scroll_area(bm_body, PANEL)
        cards.master.master.pack_configure(pady=(sp(8), 0))
        CB = {"job": None}

        def cards_box_fit():
            CB["job"] = None
            try:
                box_ = cards.master.master
                r_ = bv.b.winfo_height() - bm_need()
                show_ = bool(S.get("bm_open")) and r_ >= one_row() - 2
                if show_ and not box_.winfo_manager():
                    box_.pack(fill="both", expand=True, pady=(sp(8), 0))
                elif not show_ and box_.winfo_manager():
                    box_.pack_forget()
            except Exception:
                pass

        def cards_box_later(*_):
            if CB["job"] is None:
                try:
                    CB["job"] = dlg.after_idle(cards_box_fit)
                except Exception:
                    pass
        bv.b.bind("<Configure>", cards_box_later, add="+")
        CF = {"job": None}

        def cards_fill():
            CF["job"] = None
            try:
                cv_ = cards.master
                H_ = cv_.winfo_height()
                n_ = cards_rows()
                pitch_ = card_pitch()
                rh_ = {}
                for w_ in cards.winfo_children():
                    if w_.winfo_manager() == "grid":
                        r_ = int(w_.grid_info().get("row", 0))
                        rh_[r_] = max(rh_.get(r_, 0), w_.winfo_reqheight() + 2 * sp(4))
                k_, used_ = 0, 0
                for h_ in [rh_[r_] for r_ in sorted(rh_)]:
                    if H_ > 1 and used_ + h_ <= H_:
                        k_, used_ = k_ + 1, used_ + h_
                    else:
                        break
                ex_ = 0
                if k_ >= 1 and (k_ < n_ or H_ - used_ < pitch_):
                    ex_ = max(0, (H_ - used_) // (k_ + 1))
                for w_ in cards.winfo_children():
                    if w_.winfo_manager() == "grid" and getattr(w_, "_adub_ex", 0) != ex_:
                        w_.grid_configure(pady=(sp(4) + ex_, sp(4)))
                        w_._adub_ex = ex_
                for r_ in range(C_MAX + 1):
                    if int(cards.rowconfigure(r_).get("minsize", 0) or 0):
                        cards.rowconfigure(r_, minsize=0)
                cv_.configure(yscrollincrement=pitch_ + ex_ if ex_ else max(4, sp(20)))
            except Exception:
                pass

        def cards_fill_later(*_):
            if CF["job"] is None:
                try:
                    CF["job"] = dlg.after_idle(cards_fill)
                except Exception:
                    pass
        cards.master.bind("<Configure>", cards_fill_later, add="+")
        cards_box_fit()

        def bm_expand():
            if S.get("bm_open"):
                return
            S["bm_open"] = True
            try:
                bv.sash.configure(cursor="sb_v_double_arrow")
                bm_lbl_place()
                cards_box_fit()
                smp_natural()
                dlg.update_idletasks()
                if not win_zoomed(dlg):
                    sx, sy, sw, sh = screen_of(dlg)
                    H = sh - uipx(UI_PAD_H) - sp(8)
                    h_ = max(dlg.winfo_height(), S.get("user_h") or (dlg.winfo_reqheight() + sp(8)))
                    h_ = min(H, h_)
                    if h_ > dlg.winfo_height():
                        y_ = max(sy, min(dlg.winfo_y(), sy + H - h_))
                        dlg.geometry(f"{dlg.winfo_width()}x{h_}+{dlg.winfo_x()}+{y_}")
                        dlg.update_idletasks()
                bv.layout(force=True)
            except Exception:
                pass
        C_MAX = 8
        C_ROW = {"h": sp(140), "n": 4}

        def cards_cols():
            try:
                kids = cards.winfo_children()
                cw = max([w.winfo_reqwidth() for w in kids] or [0]) + 2 * sp(4)
                W = cards.master.winfo_width()
                return max(1, min(C_MAX, W // cw)) if (kids and W > 1) else C_ROW["n"]
            except Exception:
                return C_ROW["n"]

        def cards_regrid(e=None, force=False):
            n_ = cards_cols()
            if n_ == C_ROW["n"] and not force:
                return
            C_ROW["n"] = n_
            kids = cards.winfo_children()
            for c_ in range(C_MAX):
                cards.columnconfigure(c_, weight=1 if c_ < min(n_, max(1, len(kids))) else 0)
            for i_, w in enumerate(kids):
                w.grid_configure(row=i_ // n_, column=i_ % n_)
            rv_fit()
            cards_fill_later()
        cards.master.bind("<Configure>", cards_regrid, add="+")
        sel_card = {"w": None, "t": None}

        def track_note(mode_, aid):
            key = "hide_bm_note_" + mode_
            if mode_ in warned_once or settings.get(key):
                return
            warned_once.add(mode_)
            e_, r_, _ = BM[mode_]["args"] or (None, None, None)
            on_ = next((t for t in tr_all if audio_order(info, t["index"]) == int(aid)), None)
            if mode_ == "atmos":
                txt_ = (f"Оценки на карточках (движение, верх, бас, тылы) посчитаны по дорожке\n"
                        f"«{e_['label'] if e_ else '?'}».\n\nСейчас включена «{on_['label'] if on_ else '?'}» — "
                        f"к ней эти оценки не относятся: в ней Atmos может звучать иначе или его нет вовсе.")
            else:
                txt_ = (f"Оценки на карточках (речь, эффекты) посчитаны по озвучке\n"
                        f"«{r_['label'] if r_ else '?'}» вместе с эффектами оригинала.\n\n"
                        f"Сейчас включена «{on_['label'] if on_ else '?'}» — к ней эти оценки не относятся.")
            w = tk.Toplevel(dlg)
            w.title("Оценки по другой дорожке")
            w.configure(bg=CARD)
            w.transient(dlg)
            w.resizable(False, False)
            f_ = ttk.Frame(w, style="Card.TFrame", padding=sp(16))
            f_.pack(fill="both", expand=True)
            ttk.Label(f_, text=txt_, style="Card.TLabel", wraplength=sp(460), justify="left").pack(anchor="w")
            nv = tk.BooleanVar(value=False)
            ttk.Checkbutton(f_, text="Больше не показывать", variable=nv).pack(anchor="w", pady=(sp(12), 0))
            def ok_():
                if nv.get():
                    settings[key] = True
                    save_settings(settings)
                w.destroy()
            Btn(f_, text="Понятно", style="Accent.TButton", command=ok_).pack(anchor="e", pady=(sp(12), 0))
            w.protocol("WM_DELETE_WINDOW", ok_)
            w.update_idletasks()
            try:
                x = dlg.winfo_rootx() + (dlg.winfo_width() - w.winfo_width()) // 2
                y = dlg.winfo_rooty() + (dlg.winfo_height() - w.winfo_height()) // 2
                w.geometry(f"+{max(0, x)}+{max(0, y)}")
            except Exception:
                pass

        def drop_card(t_):
            M = BM[S.get("bm_mode", "atmos")]
            M["removed"].add(t_)
            M["moments"] = S["moments"] = [x for x in M["moments"] if x[0] != t_]
            if sel_card["t"] == t_:
                sel_card["t"] = None
            show_cards(keep=sel_card["t"])

        def show_cards(keep=None):
            for w in cards.winfo_children():
                w.destroy()
            sel_card["w"] = None
            for n, item in enumerate(S["moments"]):
                t_, sc_, d_, mets, flag = item[:5]
                t_end = item[5] if len(item) > 5 else t_ + 60
                hm = lambda v: (f"{int(v // 3600)}:{int(v % 3600 // 60):02d}:{int(v % 60):02d}" if v >= 3600
                                else f"{int(v // 60):02d}:{int(v % 60):02d}")
                c = tk.Frame(cards, bg=HEAD, highlightthickness=max(2, sp(2)), highlightbackground=HEAD,
                             cursor="hand2", padx=sp(12), pady=sp(8))
                c.grid(row=n // C_ROW["n"], column=n % C_ROW["n"], sticky="nsew", padx=sp(4), pady=sp(4))
                tk.Label(c, text=f"{hm(t_)} – {hm(t_end)}", bg=HEAD, fg=TXT,
                         font="AD.H1").grid(row=0, column=0, sticky="w")
                tk.Label(c, text=f"{sc_:.1f}", bg=HEAD, fg=ACC_H, font="AD.H1").grid(
                    row=0, column=1, sticky="e")
                c.columnconfigure(1, weight=1)
                bw_, mw_ = sp(168), sp(88)
                cv = tk.Canvas(c, height=sp(6), bg=HEAD, highlightthickness=0, width=bw_)
                cv.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(sp(4), sp(8)))
                cv.create_rectangle(0, 0, bw_, sp(6), fill=FIELD, outline="")
                cv.create_rectangle(0, 0, bw_ * min(1, sc_ / 10), sp(6), fill=ACC, outline="")
                for r_, (nm, v) in enumerate(mets, start=2):
                    tk.Label(c, text=nm, bg=HEAD, fg=MUT, font="AD.Caption").grid(row=r_, column=0, sticky="w")
                    mv = tk.Canvas(c, height=sp(4), width=mw_, bg=HEAD, highlightthickness=0)
                    mv.grid(row=r_, column=1, sticky="e")
                    mv.create_rectangle(0, 0, mw_, sp(4), fill=FIELD, outline="")
                    mv.create_rectangle(0, 0, mw_ * min(1, v / 10), sp(4), fill=ACC_H, outline="")
                if flag:
                    tk.Label(c, text="! " + flag, bg=HEAD, fg=WARNC, font="AD.Caption").grid(
                        row=10, column=0, columnspan=2, sticky="w")
                def pick(e=None, t_=t_, c=c, aid=None, t_end=t_end):
                    mode_ = S.get("bm_mode", "atmos")
                    if aid and BM[mode_]["aid"] and int(aid) != int(BM[mode_]["aid"]):
                        dlg.after(50, lambda: track_note(mode_, aid))
                    aid = aid or BM[mode_]["aid"]
                    if aid:
                        pl.set("aid", int(aid))
                    pl.cmd("seek", t_, "absolute")
                    a_v.set(fmt_time(t_)[:-3]); b_v.set(fmt_time(min(dur or t_end, t_end))[:-3]); upd_len()
                    if sel_card["w"] is not None and sel_card["w"].winfo_exists():
                        sel_card["w"].configure(highlightbackground=HEAD)
                    c.configure(highlightbackground=ACC); sel_card["w"] = c; sel_card["t"] = t_
                def menu_(e, t_=t_, pick_=pick):
                    m_ = tk.Menu(dlg, tearoff=0, bg=PANEL, fg=TXT, activebackground=ACC, activeforeground="white")
                    try:
                        now_aid = int(pl.get("aid"))
                    except Exception:
                        now_aid = None
                    for nm_, tr_ in (("Открыть с озвучкой", s_ru()), ("Открыть с оригиналом", s_en())):
                        if tr_ and not tr_.get("src"):
                            a_ = audio_order(info, tr_["index"])
                            m_.add_command(label=("✓  " if a_ == now_aid else "     ") + f"{nm_}: {tr_['label'][:50]}",
                                           command=lambda a_=a_: pick_(aid=a_))
                    m_.add_separator()
                    m_.add_command(label="Удалить", command=lambda: drop_card(t_))
                    try:
                        m_.tk_popup(e.x_root, e.y_root)
                    finally:
                        m_.grab_release()
                for w in [c] + list(c.winfo_children()):
                    w.bind("<Button-1>", pick)
                    w.bind("<Button-3>", menu_)
                if keep is not None and t_ == keep:
                    c.configure(highlightbackground=ACC); sel_card["w"] = c
            cards.update_idletasks()
            cards_regrid(force=True)
            row1 = [w for w in cards.winfo_children() if int(w.grid_info().get("row", 0)) == 0]
            if row1:
                C_ROW["h"] = max(w.winfo_reqheight() for w in row1) + 2 * sp(4) + sp(4)
                rv_fit()
            if not S["moments"]:
                cards.master.yview_moveto(0)
            draw_tl(now())

        def bm_show_state():
            mode = S.get("bm_mode")
            for m_, b_ in b_mode.items():
                b_.select(m_ == mode)
            if not mode:
                return
            M = BM[mode]
            running = S.get("bm_running") == mode
            b_bm_stop.pack_forget(); b_bm_cont.pack_forget(); bm_bar.pack_forget()
            row2 = False
            if running:
                b_bm_stop.pack(side="left", padx=(0, sp(8)))
                bm_bar.pack(side="left", fill="x", expand=True); bm_bar["value"] = int(M["pct"] * 1000)
                row2 = True
                bm_v.set(f"Поиск… {M['pct'] * 100:.0f}\u00a0%" +
                         (" — пока лучшие из просмотренного, список уточняется" if M["moments"] else ""))
            elif M["err"]:
                bm_v.set("Ошибка: " + M["err"])
            elif M["done"]:
                bm_v.set(f"Найдено: {len(M['moments'])} — нажмите на карточку")
            elif M["state"].get("rows"):
                b_bm_cont.pack(side="left")
                row2 = True
                bm_v.set(f"Остановлено на {M['pct'] * 100:.0f}% — найдено: {len(M['moments'])} — нажмите на карточку")
            else:
                bm_v.set("")
            if row2 and not hdr2.winfo_manager():
                hdr2.pack(in_=hdr, side="left", fill="x", expand=True, padx=(sp(16), 0))
            elif not row2 and hdr2.winfo_manager():
                hdr2.pack_forget()
            bm_lbl_later()
            rv_fit()

        def analyse(mode, go=False, fresh=False):
            bm_expand()
            e_, r_ = s_en(), s_ru()
            M = BM[mode]
            key = (e_ and (e_.get("src"), e_["index"]), r_ and (r_.get("src"), r_["index"]))
            if S.get("bm_running") and (S["bm_running"] != mode or fresh):
                S["bm_stop"].set()
            if fresh or (M["key"] != key and e_):
                if not e_:
                    return
                extra = None
                try:
                    stf = json.load(open(os.path.join(work_var.get(), "atmosdub_state.json"), encoding="utf-8"))
                    extra = [tuple(r) for r in (stf.get("replace") or {}).get("none_ranges", [])]
                except Exception:
                    pass
                tr_ = r_ if (mode == "check" and r_ and not r_.get("src")) else e_
                M.update(state={}, moments=[], removed=set(), pct=0.0, done=False, key=key, err=None,
                         args=(e_, r_, extra),
                         aid=audio_order(info, tr_["index"]) if (tr_ and not tr_.get("src")) else 1)
                go = True
            S["bm_mode"] = mode
            S["moments"] = M["moments"]
            show_cards(keep=sel_card["t"])
            if M["args"] is None:
                bm_show_state(); return
            if not M["state"].get("rows") and not M["done"]:
                go = True
            if not go or M["done"] or S.get("bm_running") == mode:
                bm_show_state(); return
            e_, r_, extra = M["args"]
            prev = S.get("bm_thread")
            M["gen"] += 1
            gen = M["gen"]
            M["err"] = None
            S["bm_run"] = run_ = Runner(lambda t: None)
            S["bm_stop"] = stop_ = threading.Event()
            S["bm_running"] = mode
            bm_show_state()
            thd_ = tools_map().get("truehdd") if (mode == "atmos" and e_.get("atmos")) else None
            tmp_ = os.path.join(work_var.get() or os.path.dirname(src), "_moments_tmp")
            def work():
                if prev is not None:
                    prev.join()
                stopped = False
                try:
                    res_ = best_moments(tools_map()["ffmpeg"], e_.get("src") or src, e_["index"], e_["layout"], e_["channels"],
                                        (r_.get("src") or src) if r_ else None, r_["index"] if r_ else None, dur, mode,
                                        lambda f, t: q2.put(("bm_prog", mode, gen, f)), run_, extra,
                                        partial=lambda res: q2.put(("bm_part", mode, gen, res)), stop=stop_,
                                        state=M["state"], truehdd=thd_, tmp=tmp_, opts=M["opts"],
                                        ru_mid="0.5*FL+0.5*FR" if ru_is_stereo(r_) else "FC")
                    stopped = stop_.is_set()
                    q2.put(("bm_done", mode, gen, res_, None, stopped))
                except Cancelled:
                    q2.put(("bm_done", mode, gen, None, None, True))
                except Exception as ex:
                    q2.put(("bm_done", mode, gen, [], str(ex), False))
            th = threading.Thread(target=work, daemon=True)
            S["bm_thread"] = th
            th.start()

        tr_all = audio_tracks(info)
        side, _side_hd = section(side_in, "Дорожки", pad=(sp(12), sp(8)))
        sp_ = {}
        def combo(title, k):
            l_ = ttk.Label(side, text=title, style="Card.TLabel")
            l_.pack(anchor="w", pady=(sp(8), 0))
            l_._adub_keep_next = True
            row_ = ttk.Frame(side, style="Card.TFrame")
            row_.pack(fill="x")
            cb = ttk.Combobox(row_, state="readonly", width=40)
            b_ = tip(Btn(row_, text="", icon="play", width=1, command=lambda: s_play(sp_["p"].get(k))),
                     "Слушать эту дорожку в плеере сэмпла.")
            sp_.setdefault("btn", {})[k] = b_
            bf_ = tip(Btn(row_, text="Файл…", command=lambda: s_track_file(k)),
                      ("Взять оригинал" if k == 0 else "Взять озвучку") + " из отдельного файла — он режется тем же "
                      "отрезком, что и фильм.")
            bf_.pack(side="right", padx=(sp(4), 0))
            b_.pack(side="right", padx=(sp(4), 0))
            cb.pack(side="left", fill="x", expand=True)
            SW["combo"].append((cb, b_, bf_))
            return cb

        def s_play(t_):
            if not t_:
                return
            if t_.get("src"):
                def ext_id():
                    src_n = os.path.normcase(os.path.abspath(t_["src"]))
                    for tr_ in pl.get("track-list") or []:
                        if tr_.get("type") == "audio" and tr_.get("external") and \
                                os.path.normcase(os.path.abspath(tr_.get("external-filename") or "")) == src_n and \
                                tr_.get("ff-index") == t_.get("index"):
                            return tr_.get("id")
                    return None
                try:
                    id_ = ext_id()
                    if id_ is None:
                        pl.cmd("audio-add", t_["src"], "auto")
                        id_ = ext_id()
                    if id_ is not None:
                        pl.set("aid", id_)
                    else:
                        pl.cmd("audio-add", t_["src"], "select")
                except Exception:
                    pass
            else:
                pl.set("aid", audio_order(info, t_["index"]))
        cb_en = combo("Оригинал", 0)
        cb_ru = combo("Озвучка", 1)
        fmt_s = lambda t: t["label"] + ("" if t["has_center"] else " (стерео)" if ru_is_stereo(t) else
                                        " (без центра)")
        spair = sp_["p"] = TrackPair(cb_en, cb_ru, fmt_s, fmt_s)
        def same_idx(t):
            return next((x for x in tr_all if t and x["index"] == t["index"]), None)
        spair.set_tracks(0, tr_all, src, pick=same_idx(selected_en()) if state.get("en_src") == src else None)
        spair.set_tracks(1, tr_all, src, pick=same_idx(selected_ru()) if state.get("ru_src") == src else None)
        if state.get("en_src") == src and not selected_en():
            spair.set(0, None)
        if state.get("ru_src") == src and not selected_ru():
            spair.set(1, None)
        s_en = lambda: spair.get(0)
        s_ru = lambda: spair.get(1)

        def s_track_file(k, f=None, pick_idx=None):
            if not f:
                f = filedialog.askopenfilename(parent=dlg, title=("Оригинал" if k == 0 else "Озвучка") + " из файла",
                                               initialdir=os.path.dirname(src),
                                               filetypes=[("Аудио и видео", "*.mka *.mkv *.thd *.mlp *.m2ts *.ac3 *.eac3 "
                                                           "*.ec3 *.dts *.dtshd *.flac *.wav *.mp4 *.m4a"), ("Все файлы", "*.*")])
            if not f:
                return
            f = os.path.normpath(f)
            try:
                inf = ffprobe_json(tools_map()["ffprobe"], f)
            except Exception as ex:
                messagebox.showerror("Озвучка из файла", str(ex), parent=dlg); return
            ft = audio_tracks(inf)
            if not ft:
                messagebox.showwarning("Озвучка из файла", "В файле нет звуковых дорожек.", parent=dlg); return
            for t in ft:
                t["src"], t["_info"] = f, inf
                t["label"] = f"[{os.path.basename(f)}]  " + t["label"]
            keep_ = [x for x in spair.tracks[k] if os.path.abspath(x.get("src") or "") != os.path.abspath(f)]
            pk = next((t for t in ft if t["index"] == pick_idx), ft[0])
            spair.set_tracks(k, keep_ + ft, src, pick=pk)
            try: s_trk_sum()
            except Exception: pass
        s_ru_file = lambda f=None: s_track_file(1, f)
        S["s_ru_file"] = s_ru_file
        for k_, sk_, sel_ in ((0, "en_src", selected_en), (1, "ru_src", selected_ru)):
            try:
                f_ = state.get(sk_)
                t_ = sel_()
                if f_ and t_ and os.path.abspath(f_) != os.path.abspath(src) and os.path.exists(f_):
                    s_track_file(k_, f_, pick_idx=t_["index"])
            except Exception:
                pass
        subs_all = sub_tracks(info)
        S["subs_cfg"] = subs_preset(subs_all, (s_ru() or {}).get("title", "")) if subs_all else \
            {"keep": [], "forced": [], "default": None, "all": [], "ru_forced": None}
        s_sub_fr = ttk.Frame(side, style="Card.TFrame")
        s_sub_fr.pack(fill="x", pady=(sp(12), 0))
        s_sub_lb = ttk.Label(s_sub_fr, text="Субтитры", style="Card.TLabel")
        s_sub_lb.pack(side="left")
        s_subs_v = tk.StringVar(value=subs_summary(subs_all, S["subs_cfg"]))
        S["ext_subs"] = [dict(x) for x in state.get("ext_subs") or []]

        s_plus = tk.BooleanVar(value=plus_var.get())
        s_edit = tk.BooleanVar(value=subs_edit_var.get())

        def s_subs_apply(new):
            S["subs_cfg"] = new
            s_subs_v.set(subs_summary(subs_all, new) + (f"; своих файлов: {len(S['ext_subs'])}"
                                                        if S["ext_subs"] else "") +
                         ("; + субтитры на иностранную речь" if s_plus.get() else ""))
        s_sub_b = tip(Btn(s_sub_fr, text="Настроить…",
                          command=lambda: subs_dialog(subs=subs_all, cfg=S["subs_cfg"], on_apply=s_subs_apply,
                                                      parent=dlg, ext=S["ext_subs"], plus=(s_plus, s_edit))),
                      "Субтитры сэмпла: какие оставить, принудительные, по умолчанию; свои из файлов. Не меняет выбор "
                      "в главном окне.")
        s_sub_b.pack(side="right")
        SW["heads"].append((s_sub_lb, s_sub_b))
        s_subs_l = wrap_live(ttk.Label(side, textvariable=s_subs_v, style="Muted.TLabel", wraplength=sp(360)))
        s_subs_l.pack(anchor="w", pady=(sp(4), 0))
        ttk.Separator(side).pack(fill="x", pady=sp(12))
        s_add_en, s_add_ru = tk.BooleanVar(value=False), tk.BooleanVar(value=False)
        S["keep"] = []
        S["ext"] = list(state.get("ext_files") or [])
        s_trk = ttk.Frame(side, style="Card.TFrame")
        s_trk.pack(fill="x")
        s_trk_v = tk.StringVar()
        s_trk_lb = ttk.Label(s_trk, text="Дорожки сэмпла", style="Card.TLabel")
        s_trk_lb.pack(side="left")
        s_b_trk = tip(Btn(s_trk, text="Выбрать…", command=lambda: s_tracks()),
                      "Какие дорожки положить в сэмпл вместе с новой русской; звук из своих файлов; ▲▼ — порядок.")
        s_b_trk.pack(side="right")
        SW["heads"].append((s_trk_lb, s_b_trk))
        s_trk_l = wrap_live(ttk.Label(side, textvariable=s_trk_v, style="Muted.TLabel", wraplength=sp(360)))
        s_trk_l.pack(anchor="w", pady=(sp(4), 0))
        s_trk.pack_configure(before=s_sub_fr, pady=(sp(12), 0))
        s_trk_l.pack_configure(before=s_sub_fr)
        s_ao = flow_row(side, gap=sp(8), rowgap=sp(8))
        s_ao.pack(fill="x", pady=(sp(8), 0), before=s_trk_l)
        b_ao_only = Btn(s_ao, text="Только звук…", command=lambda: audio_only_dialog(
            dlg, src, info, lambda: (parse_tc(a_v.get() or ""), parse_tc(b_v.get() or "")), out_v.get() or None,
            on_open=lambda: pl.cmd("set_property", "pause", True), merge_run=lambda *a: ao_merge_run(*a)))
        def open_atmos_map():
            pl.cmd("set_property", "pause", True)
            e_, r_ = s_en(), s_ru()
            film = (e_ or {}).get("src") or src
            a_, b_ = parse_tc(a_v.get() or ""), parse_tc(b_v.get() or "")
            if a_ is None:
                a_ = now() or 0.0
            ln_ = (b_ - a_) if (b_ is not None and b_ > a_) else 60.0
            args = [film, "--start", f"{a_:.3f}", "--len", f"{min(600.0, max(5.0, ln_)):.1f}", "--auto", "1"]
            if e_:
                args += ["--track", str(e_["index"])]
            if r_:
                args += ["--dub", r_.get("src") or src, "--dub-idx", str(r_["index"])]
            run_window("--atmosview", args, "Карта Atmos", dlg)
        b_ao_map = Btn(s_ao, text="Карта Atmos", command=open_atmos_map)

        def open_compare():
            pl.cmd("set_property", "pause", True)
            f_ = out_v.get()
            f_ = sample_file_path(f_) if (f_ and os.path.isfile(sample_file_path(f_))) else \
                f_ if (f_ and os.path.isfile(f_)) else src
            args_ = [f_, "--len", "600"]
            import glob as _g
            wr_ = S.get("work") or (sample_dir_of(out_v.get()) if out_v.get() else os.path.join(os.path.dirname(src), "AtmosDub_sample"))
            cuts_ = sorted(_g.glob(os.path.join(wr_, "sample_cut*.mkv")), key=os.path.getmtime)
            fm_ = os.path.join(wr_, "work", "film_ru.atmos")
            if not (os.path.isfile(fm_) and os.path.isfile(os.path.join(wr_, "work", "film_ru.atmos.audio"))):
                fm_ = os.path.join(wr_, "work", "film.atmos")
            if not os.path.isfile(fm_[:-6] + ".atmos.audio"):
                fm_ = ""
            if fm_ and f_ != src and joc_master_note(fm_):
                fm_ = ""
            if cuts_ and fm_ and os.path.isfile(fm_):
                args_ = [cuts_[-1], "--b", fm_, "--len", "600"]
            run_window("--compare", args_, "Сравнение дорожек", dlg)
        b_ao_cmp = Btn(s_ao, text="Сравнить дорожки", command=open_compare)

        def open_analysis():
            pl.cmd("set_property", "pause", True)
            wr_ = S.get("work") or (sample_dir_of(out_v.get()) if out_v.get() else os.path.join(os.path.dirname(src), "AtmosDub_sample"))
            w_ = os.path.join(wr_, "work")
            if not os.path.isdir(w_):
                messagebox.showinfo("Анализ дорожек", "Сначала сделайте сэмпл — хотя бы до этапа поиска речи.",
                                    parent=dlg); return

            def seek_(t_):
                pl.cmd("seek", float(t_), "absolute")
            analysis_window(dlg, w_, seek=seek_)
        b_ao_an = tip(Btn(s_ao, text="Анализ…", command=open_analysis),
            "Анализ дорожек: где у этого отрезка риски (голос дубляжа сбоку, двое говорят, другой монтаж, сдвиг) "
            "и — после сборки — английские отголоски, провалы и задвоения голоса, громкость; объекты и доли по "
            "местам в процентах.")

        def s_voice():
            pl.cmd("set_property", "pause", True)
            r_ = s_ru()
            if not r_:
                messagebox.showwarning("Голос озвучки", "Выберите озвучку.", parent=dlg); return
            for p_ in (state.get("pipe"), S.get("pipe")):
                if p_ is not None and getattr(p_, "is_alive", lambda: False)():
                    messagebox.showwarning("Голос озвучки", "Идёт обработка, модель ИИ занята. Дождитесь окончания.",
                                           parent=dlg); return
            if np is None or not ai_need(tk.BooleanVar(value=True), dlg):
                return
            mid = next((m for m in ("v2", settings.get("bandit_model", "v2"), *BANDIT_MODELS)
                        if m in BANDIT_MODELS and bandit_ready(m)), None)
            if not mid:
                return
            a_, b_ = parse_tc(a_v.get() or ""), parse_tc(b_v.get() or "")
            if a_ is None:
                a_ = now() or 0.0
            if b_ is None or b_ <= a_:
                b_ = a_ + 60.0
            b_ = min(b_, a_ + 300.0, dur or b_)
            dsrc, didx = r_.get("src") or src, r_["index"]
            dinfo = r_.get("_info") or info
            st_ = next((x for x in dinfo["streams"] if x.get("index") == didx), {})
            nch = int(st_.get("channels") or 0)
            if nch < 1:
                messagebox.showerror("Голос озвучки", "Не удалось прочитать дорожку озвучки.", parent=dlg); return
            tm = tools_map()
            try:
                lay_, names = layout_channels(tm["ffmpeg"], st_.get("channel_layout"), nch)
            except Exception:
                lay_, names = st_.get("channel_layout") or "", [f"c{i}" for i in range(nch)]
            lay_ = st_.get("channel_layout") or lay_ or DEFAULT_LAYOUT.get(nch, "")
            stem_ = os.path.splitext(os.path.basename(src))[0][:50]
            hh = lambda t: fmt_time(t)[:-3].replace(":", "-")
            out = os.path.join(os.path.dirname(out_v.get() or src),
                               f"{stem_} — голос озвучки {hh(a_)}–{hh(b_)}.mka")
            w = tk.Toplevel(dlg); w.title("Голос озвучки"); w.configure(bg=CARD); w.transient(dlg)
            fr_ = ttk.Frame(w, style="Card.TFrame", padding=sp(16)); fr_.pack(fill="both", expand=True)
            ttk.Label(fr_, text=f"Выделение голоса из озвучки: {fmt_time(a_)[:-3]}–{fmt_time(b_)[:-3]}",
                      style="H.TLabel").pack(anchor="w")
            msg_v = tk.StringVar(value="Подготовка…")
            ttk.Label(fr_, textvariable=msg_v, style="Muted.TLabel", wraplength=sp(460)).pack(anchor="w", pady=(sp(8), sp(8)))
            pb_ = ttk.Progressbar(fr_, mode="determinate", maximum=1000, length=sp(460)); pb_.pack(fill="x")
            q3 = queue.Queue()
            R3 = Runner(lambda t: q3.put(("log", t)))
            Btn(fr_, text="Остановить", command=R3.kill).pack(anchor="e", pady=(sp(12), 0))
            center_on(w, dlg)

            def work():
                tmp_d = os.path.join(os.path.dirname(out), "AtmosDub_voice_tmp")
                try:
                    os.makedirs(tmp_d, exist_ok=True)
                    raw = os.path.join(tmp_d, "dub.f32")
                    q3.put(("st", 0.02, "извлечение озвучки"))
                    code, o = R3.run([tm["ffmpeg"], "-v", "error", "-y", "-ss", f"{a_:.3f}", "-i", dsrc, "-t",
                                      f"{b_ - a_:.3f}", "-map", f"0:{didx}", "-af", "aresample=48000:first_pts=0",
                                      "-c:a", "pcm_f32le",
                                      "-f", "f32le", raw], quiet=True)
                    if code != 0:
                        raise RuntimeError("ffmpeg:\n" + o[-400:])
                    x = np.fromfile(raw, "<f4")
                    x = x[: len(x) // nch * nch].reshape(-1, nch)
                    os.remove(raw)
                    y = np.zeros_like(x)
                    todo = [k for k, nm in enumerate(names) if nm != "LFE"]
                    for j, k in enumerate(todo):
                        R3.check()
                        q3.put(("st", 0.05 + 0.85 * j / len(todo), f"нейросеть: канал {names[k]} "
                                                                    f"({j + 1} из {len(todo)})"))
                        if float(np.max(np.abs(x[:, k]))) < 1e-6:
                            continue
                        sp = _bandit_chunk(mid, tm, {"c": x[:, k].astype(np.float64)}, R3, lambda t: None)
                        y[:, k] = np.asarray(sp.get("c", np.zeros(len(x))), np.float32)[:len(x)]
                    W_ = 12000
                    n_ = len(y) // W_ * W_
                    blk_ = lambda v: 10 * np.log10((v[:n_].astype(np.float64).reshape(-1, W_) ** 2).mean(1) + 1e-20)
                    refs_ = {}
                    for k in range(nch):
                        lv_ = blk_(y[:, k])
                        if np.count_nonzero(lv_ > -70) >= 4:
                            refs_[k] = float(np.percentile(lv_[lv_ > -70], 75))
                    top_ = max(refs_.values()) if refs_ else None
                    for k in range(nch):
                        if n_ < W_ * 4 or top_ is None:
                            break
                        lv_, dl_ = blk_(y[:, k]), blk_(x[:, k])
                        ref_ = max(refs_.get(k, -999.0), top_ - 10)
                        drop_ = (lv_ < ref_ - 16) & (lv_ - dl_ < -20)
                        keep_ = (~drop_).astype(np.float64)
                        g_ = np.convolve(np.repeat(keep_, W_), np.ones(960) / 960, mode="same")
                        y[:n_, k] *= g_.astype(np.float32)
                    del x
                    q3.put(("st", 0.92, "сохранение"))
                    raw2 = os.path.join(tmp_d, "voice.f32")
                    y.astype("<f4").tofile(raw2)
                    del y
                    fl = os.path.join(tmp_d, "voice.flac")
                    cmap = "|".join(str(i) for i in range(nch))
                    af = [f"channelmap=map={cmap}:channel_layout={lay_}"] if lay_ else []
                    code, o = R3.run([tm["ffmpeg"], "-v", "error", "-y", "-f", "f32le", "-ar", "48000", "-ac", str(nch),
                                      "-i", raw2] + (["-af", af[0]] if af else []) +
                                     ["-c:a", "flac", "-sample_fmt", "s32", "-bits_per_raw_sample", "24", fl],
                                     quiet=True)
                    os.remove(raw2)
                    if code != 0:
                        raise RuntimeError("ffmpeg (FLAC):\n" + o[-400:])
                    code, o = R3.run([tm["mkvmerge"], "-o", out, "--language", "0:rus", "--track-name",
                                      "0:Голос озвучки (ИИ)", "--sync", f"0:{int(round(a_ * 1000))}", fl], quiet=True)
                    if code not in (0, 1) or not os.path.exists(out):
                        raise RuntimeError("mkvmerge:\n" + o[-400:])
                    q3.put(("done", out, None))
                except Cancelled:
                    q3.put(("done", None, "остановлено"))
                except Exception as ex:
                    q3.put(("done", None, str(ex)))
                finally:
                    shutil.rmtree(tmp_d, ignore_errors=True)

            def poll3():
                try:
                    while True:
                        m = q3.get_nowait()
                        if m[0] == "st":
                            pb_["value"] = int(m[1] * 1000); msg_v.set(m[2])
                        elif m[0] == "done":
                            try: w.destroy()
                            except Exception: pass
                            if m[1]:
                                if messagebox.askyesno("Голос озвучки", f"Готово:\n{m[1]}\n\nВыбрать этот файл "
                                                       "озвучкой сэмпла (для проверки «только голос»)?", parent=dlg):
                                    s_ru_file(m[1])
                            elif m[2] != "остановлено":
                                messagebox.showerror("Голос озвучки", m[2][-1500:], parent=dlg)
                            return
                except queue.Empty:
                    pass
                try:
                    w.after(300, poll3)
                except Exception:
                    pass
            w.protocol("WM_DELETE_WINDOW", R3.kill)
            threading.Thread(target=work, daemon=True).start()
            poll3()
        SW["ao"] = [b_ao_an, b_ao_cmp, b_ao_map, b_ao_only]
        if SHOW_VOICE_BTN:
            SW["ao"].insert(0, Btn(s_ao, text="Голос озвучки…", command=s_voice))
        for b_ in SW["ao"]:
            s_ao.add(b_)
        def s_others():
            sel_ = {t["index"] for t in (s_en(), s_ru()) if t and not t.get("src")}
            return [t for t in tr_all if t["index"] not in sel_]
        def s_trk_sum():
            e_, r_ = s_en(), s_ru()
            if not (e_ or r_):
                s_trk_v.set("—"); return
            parts = ["новая русская"] if (e_ and r_) else [(e_ or r_)["label"][:40]]
            if e_ and r_ and s_add_en.get():
                parts.append("оригинал")
            if e_ and r_ and s_add_ru.get():
                parts.append("исходная озвучка")
            if not (e_ and r_) and s_add_en.get():
                parts.append("она же без приглушения")
            ko = [i for i in S["keep"] if i in {t["index"] for t in s_others()}]
            if ko:
                parts.append(f"ещё {len(ko)} из {len(s_others())}")
            if S.get("ext"):
                parts.append(f"сторонних файлов {len(S['ext'])}")
            s_trk_v.set(" + ".join(parts))
        def s_tracks():
            e_, r_ = s_en(), s_ru()
            if not (e_ or r_):
                return
            one_ = e_ or r_
            changes = False
            def ok_(keep):
                S["keep"] = keep
                s_trk_sum()
            pick_tracks_dialog(dlg, e_, r_, (e_ or {}).get("src") or src, (r_ or {}).get("src") or src, src, s_others(),
                               changes, s_add_en,
                               s_add_ru, True,
                               S["keep"], ok_, title="Дорожки сэмпла", ext=S.setdefault("ext", []),
                               order=S.setdefault("order", list(state.get("track_order") or [])),
                               meta=S.setdefault("meta", json.loads(json.dumps(state.get("track_meta") or {}))))
        s_aiecho, s_aicen = aiecho_var, aicen_var
        s_keep = tk.BooleanVar(value=bool(settings.get("keep_tmp")))
        s_steps = tk.BooleanVar(value=bool(settings.get("ai_steps_wav")))

        def s_dbg_text():
            p_ = []
            if s_keep.get():
                p_.append("временные файлы сохраняются")
            if s_steps.get():
                p_.append("звук после каждого шага ИИ")
            return "; ".join(p_) if p_ else "ничего не сохраняется"

        def s_debug():
            d_ = tk.Toplevel(dlg)
            d_.title("Для анализа")
            d_.configure(bg=CARD)
            d_.transient(dlg)
            f2 = ttk.Frame(d_, style="Card.TFrame", padding=sp(16))
            f2.pack(fill="both", expand=True)
            ttk.Label(f2, text="Файлы для разбора сэмпла", style="H.TLabel").pack(anchor="w")
            ttk.Label(f2, text="Нужны, чтобы разобрать сложное место: сравнить, послушать, прислать.",
                      style="Muted.TLabel").pack(anchor="w", pady=(sp(4), sp(8)))
            k_ = tk.BooleanVar(value=s_keep.get()); st_ = tk.BooleanVar(value=s_steps.get())
            ttk.Checkbutton(f2, text="Сохранить временные файлы (мастер, дорожки, звук плана «Как будет» и «Без "
                                     "русского»)", variable=k_).pack(anchor="w")
            ttk.Checkbutton(f2, text="Сохранить звук после каждого шага ИИ (папка «Шаги ИИ»; сэмпл до 10 минут, около "
                                     "0,6 ГБ)", variable=st_).pack(anchor="w", pady=(sp(4), 0))
            wd_ = S.get("work") or (sample_dir_of(out_v.get()) if out_v.get() else os.path.join(os.path.dirname(src), "AtmosDub_sample"))
            ttk.Label(f2, text="Где лежат: " + wd_ + " (рабочая папка; «Шаги ИИ» — в её подпапке work)",
                      style="Muted.TLabel", wraplength=sp(560), justify="left").pack(anchor="w", pady=(sp(8), 0))
            bb2 = ttk.Frame(f2, style="Card.TFrame")
            bb2.pack(fill="x", pady=(sp(12), 0))
            tip(Btn(bb2, text="Открыть папку", command=lambda: open_folder(wd_)
                    if os.path.isdir(wd_) else messagebox.showinfo(
                        "Для анализа", "Папки пока нет: она появится, когда начнётся сэмпл.", parent=d_)),
                "Открыть рабочую папку сэмпла: временные файлы и папку «Шаги ИИ».").pack(side="left")

            def ok2():
                s_keep.set(k_.get()); s_steps.set(st_.get())
                settings["keep_tmp"], settings["ai_steps_wav"] = bool(k_.get()), bool(st_.get())
                try:
                    save_settings(settings)
                except Exception:
                    pass
                act_log("сэмпл", f"Для разбора: {s_dbg_text()}")
                s_dbg_v.set(s_dbg_text())
                d_.destroy()
            Btn(bb2, text="Готово", style="Accent.TButton", command=ok2).pack(side="right")
            Btn(bb2, text="Отмена", command=d_.destroy).pack(side="right", padx=sp(8))
            d_.update_idletasks()
            try:
                d_.geometry(f"+{dlg.winfo_rootx() + uipx(200)}+{dlg.winfo_rooty() + uipx(200)}")
            except Exception:
                pass
            d_.grab_set()

        S_LBL_W = ui_label_width(["Замена речи", "TrueHD без Atmos", "Для анализа"], font="AD.Body", w=dlg)

        def s_row(title, var_, btn_text, cmd, tip_text):
            r_ = ttk.Frame(side, style="Card.TFrame")
            r_.pack(fill="x", pady=(sp(8), 0))
            r_.columnconfigure(0, minsize=S_LBL_W)
            r_.columnconfigure(1, weight=1)
            l_ = ttk.Label(r_, text=title, style="Card.TLabel")
            l_.grid(row=0, column=0, sticky="nw")
            v_ = ttk.Label(r_, textvariable=var_, style="Muted.TLabel", wraplength=sp(232), justify="left")
            v_.grid(row=0, column=1, sticky="ew", padx=(sp(8), sp(8)))
            v_.bind("<Configure>", lambda e, v_=v_: (
                abs(int(float(str(v_.cget("wraplength")) or 0)) - max(sp(24), e.width - sp(4))) > 2
                and v_.configure(wraplength=max(sp(24), e.width - sp(4)))), add="+")
            var_.trace_add("write", lambda *_: smp_min_soon())
            b_ = tip(Btn(r_, text=btn_text, command=cmd), tip_text)
            b_.grid(row=0, column=2, sticky="ne")
            SW["rows"].append(b_)
            SW["vals"].append(v_)
            return b_
        s_models = tk.StringVar(value=models_summary())
        s_row("Замена речи", s_models, "Настроить…",
              lambda: models_window(dlg, lambda: (s_models.set(models_summary()), models_changed())),
              "Как менять речь (с ИИ или без), громкость русской речи и какие модели ИИ ищут речь. Общее с "
              "главным окном.")
        s_thd_v = tk.StringVar()

        def s_thd_state():
            e_ = s_en()
            ok_ = bool(e_ and e_.get("codec") == "truehd" and not e_.get("atmos"))
            s_thd_v.set(thd_text() if ok_ else "Не применяется: оригинал — не TrueHD без Atmos")
        s_thd_b = s_row("TrueHD без Atmos", s_thd_v, "Настроить…", lambda: thd_dialog(dlg, s_thd_state, en_fn=s_en),
              "Оригинал Dolby TrueHD без Atmos: результат тоже TrueHD без потерь (ffmpeg или Dolby Media Encoder) "
              "или Dolby Digital Plus.")
        s_dbg_v = tk.StringVar(value=s_dbg_text())
        s_row("Для анализа", s_dbg_v, "Настроить…", s_debug,
              "Сохранить временные файлы сэмпла и звук после каждого шага ИИ; где они лежат — там же, кнопка "
              "«Открыть папку».")
        def upd_adds():
            two = bool(s_en() and s_ru())
            one = s_en() or s_ru()
            if not two:
                s_add_en.set(False)
            if not two:
                s_add_ru.set(False)
            s_trk_sum()
            try:
                s_thd_state()
            except Exception:
                pass
        spair.on_change = upd_adds
        upd_adds()
        side_out, _out_hd = section(hs.b, "Сохранить как", pad=(sp(12), sp(8)), pady=0, side="top",
                                    after=side_in._area["box"])
        SO = {"fit": None, "job": None}

        def side_out_fit():
            SO["job"] = None
            try:
                ar_ = side_in._area
                rh_ = side_in.winfo_reqheight()
                H_ = hs.b.winfo_height()
                if H_ <= 1:
                    return
                fit_ = H_ >= rh_ + side_out.master.winfo_reqheight()
                pin_ = False
                if fit_ and not TEST_MODE and S.get("bm_open"):
                    pin_ = bv.b.winfo_height() - bm_need() < one_row() - 2 and H_ > rh_ + side_out.master.winfo_reqheight()
                if pin_:
                    hp_ = H_ - side_out.master.winfo_reqheight()
                    if int(float(str(ar_["cv"].cget("height")))) != hp_:
                        ar_["cv"].configure(height=hp_)
                        ar_["box"].pack_configure(expand=False, pady=0)
                        SO["pad"] = 0
                elif fit_:
                    if SO["fit"] is not True or int(float(str(ar_["cv"].cget("height")))) != rh_:
                        ar_["cv"].configure(height=rh_)
                        ar_["box"].pack_configure(expand=False, pady=0)
                        SO["pad"] = 0
                elif not TEST_MODE:
                    av_ = H_ - side_out.master.winfo_reqheight()
                    v_ = max([e_ for e_ in side_row_ends() if e_ <= av_] or [max(1, av_)])
                    if SO["fit"] is not False or int(float(str(ar_["cv"].cget("height")))) != v_ \
                            or SO.get("pad") != max(0, av_ - v_):
                        SO["pad"] = max(0, av_ - v_)
                        ar_["cv"].configure(height=v_)
                        ar_["box"].pack_configure(expand=False, pady=(0, SO["pad"]))
                        dlg.after(150, side_out_later)
                else:
                    av_ = H_ - side_out.master.winfo_reqheight()
                    v_ = max([e_ for e_ in side_row_ends() if e_ <= av_] or [max(1, av_)])
                    if SO["fit"] is not False or int(float(str(ar_["cv"].cget("height")))) != v_:
                        ar_["cv"].configure(height=v_)
                        ar_["box"].pack_configure(expand=False)
                        dlg.after(150, side_out_later)
                SO["fit"] = fit_
                rv_fit()
            except Exception:
                pass

        def side_out_later(e=None):
            if SO["job"] is None:
                try:
                    SO["job"] = dlg.after_idle(side_out_fit)
                except Exception:
                    pass
        for w_ in (hs.b, side_in, side_out.master):
            w_.bind("<Configure>", side_out_later, add="+")
        out_v = tk.StringVar(value="")
        out_lbl = tip(wrap_live(ttk.Label(side_out, textvariable=out_v, style="Card.TLabel",
                                          wraplength=sp(360), cursor="hand2")),
                      "Щелчок — выбрать другое имя или папку для сэмпла.")
        def out_show(*_):
            try:
                has_ = bool(out_v.get())
                if has_ and not out_lbl.winfo_manager():
                    out_lbl.pack(anchor="w", side="top", before=bb_)
                    bb_.pack_configure(pady=(sp(12), 0))
                elif not has_ and out_lbl.winfo_manager():
                    out_lbl.pack_forget()
                    bb_.pack_configure(pady=0)
            except Exception:
                pass
        def out_stem():
            stem = os.path.splitext(os.path.basename(src))[0]
            if len(stem) > 90:
                stem = stem[:90]
                if stem.rfind("[") > stem.rfind("]"):
                    stem = stem[:stem.rfind("[")]
            return stem.rstrip()

        def choose_out():
            a_ = (a_v.get() or "0:00:00").replace(":", "-")
            f = filedialog.asksaveasfilename(title="Сохранить сэмпл", defaultextension=".mkv",
                                             initialdir=os.path.dirname(out_v.get() or src),
                                             initialfile=f"{out_stem()} [sample {a_}] AtmosDub{VERSION}.mkv",
                                             filetypes=[("MKV", "*.mkv")], parent=dlg)
            if f:
                out_v.set(os.path.normpath(f))

        def out_for_start():
            import re as _re
            cur = out_v.get()
            if not cur:
                return True
            a_ = (a_v.get() or "0:00:00").replace(":", "-")
            b_ = os.path.basename(cur)
            tags = list(_re.finditer(r"\[sample (\d+-\d\d-\d\d)\]", b_))
            if tags and tags[-1].group(1) != a_:
                t_ = tags[-1]
                nb = b_[:t_.start()] + f"[sample {a_}]" + b_[t_.end():]
                out_v.set(os.path.join(os.path.dirname(cur), nb))
                act_log("сэмпл", f"Новый отрезок — новое имя: {nb}")
            cur = out_v.get()
            stem_, ext_ = os.path.splitext(os.path.basename(cur))
            stem2_ = _re.sub(r"\s*AtmosDub\d+(?:\.\d+)+\s*$", "", stem_).rstrip()
            nv_ = f"{stem2_} AtmosDub{VERSION}{ext_ or '.mkv'}"
            if nv_ != os.path.basename(cur):
                d_ = os.path.dirname(cur)
                if os.path.basename(os.path.normpath(d_)) == sample_dir_name(cur):
                    d_ = os.path.dirname(os.path.normpath(d_))
                out_v.set(os.path.join(d_, nv_))
                act_log("сэмпл", f"Имя сэмпла с версией программы: {nv_}")
            if os.path.exists(sample_file_path(out_v.get())):
                r_ = messagebox.askyesnocancel(
                    "Сэмпл", "Файл уже существует:\n" + sample_file_path(out_v.get()) +
                    "\n\nЗаменить его? Чтобы выбрать другое имя, нажмите «Нет».",
                    parent=dlg)
                if r_ is None:
                    return False
                if r_ is False:
                    was = out_v.get()
                    choose_out()
                    if out_v.get() == was:
                        return False
            return True
        out_lbl.bind("<Button-1>", lambda e: choose_out())
        out_lbl.bind("<Enter>", lambda e: TIP_HOOK["show"] and TIP_HOOK["show"](e), add="+")
        out_lbl.bind("<Leave>", lambda e: TIP_HOOK["hide"] and TIP_HOOK["hide"](e), add="+")
        bb_ = flow_row(side_out, gap=sp(8), rowgap=sp(8))
        bb_.pack(side="top", fill="x", pady=0)
        out_v.trace_add("write", out_show)
        out_show()
        b_make = tip(Btn(bb_, text="Сделать сэмпл", style="Accent.TButton"),
                     "Сделать отрезок от «Начало здесь» до «Конец здесь» так же, как будет сделан весь фильм.")
        b_splice = tip(Btn(bb_, text="Сэмпл для склейки"),
                       "Сэмпл для склейки с соседними фрагментами («Объединить фрагменты»). Отрезок обрабатывается с "
                       f"запасом {SPLICE_PAD:g} с до и после, затем обрезается точно по ключевым кадрам видео: края "
                       "звучат так же, как в целом фильме, а следующий фрагмент, начатый с конца этого, встаёт без шва.")
        b_cut = tip(Btn(bb_, text="Только вырезать"),
                    "Просто вырезать отрезок от «Начало здесь» до «Конец здесь»: видео, выбранные звуковые дорожки и "
                    "субтитры — как есть, без обработки, ИИ и перекодирования (быстро). Например, чтобы прислать "
                    "фрагмент фильма или проверить его в другой программе.")
        SW["bb"] = [b_make, b_splice, b_cut]
        for b_ in SW["bb"] if not TEST_MODE else [b_make]:
            bb_.add(b_)

        if TEST_MODE:
            for w_ in (top2, s_sub_fr, s_subs_l, s_trk, s_trk_l, s_ao, s_thd_b.master):
                try:
                    w_.pack_forget() if w_.winfo_manager() == "pack" else w_.grid_forget()
                except Exception:
                    pass
            bv.only_a()
            b_make.configure(text="Найти речь и открыть план ИИ")
            if not out_v.get():
                out_v.set(os.path.join(os.path.dirname(src), f"{out_stem()} [sample "
                                                             f"{(a_v.get() or '0:00:00').replace(':', '-')}] "
                                                             f"AtmosDub{VERSION}.mkv"))
        def smp_natural():
            try:
                lw_ = max(smp_left_min(), ctl_l.winfo_reqwidth() + sp(12) + sum(ctl_parts()))
                th_ = max(smp_top_min() + sp(200), side_top_nat())
                bv.box.configure(width=max(lw_ + hs.T + smp_side_nat(), hdr.winfo_reqwidth() + 2 * sp(12)),
                                 height=th_ + (0 if TEST_MODE else bv.T + bm_need()
                                               + (2 * C_ROW["h"] if S.get("bm_open") else 0)))
            except Exception:
                pass

        def s_fit(again=True):
            try:
                dlg.update_idletasks()
                smp_natural()
                dlg.update_idletasks()
                sx, sy, sw, sh = screen_of(dlg)
                H = sh - uipx(UI_PAD_H) - sp(8)
                w = min(sw - sp(16), max(uipx(1280), dlg.winfo_width(), dlg.winfo_reqwidth()))
                h = min(H, max(dlg.winfo_height(), dlg.winfo_reqheight() + sp(8)))
                if not again and not S.get("bm_open") and not TEST_MODE:
                    h = min(H, max(uipx(500), dlg.winfo_reqheight()))
                hy = h
                if not S.get("bm_open") and not TEST_MODE:
                    hy = min(H, max(h, dlg.winfo_reqheight() + 2 * C_ROW["h"] + 2 * sp(8) + 1))
                if (w, h) != (dlg.winfo_width(), dlg.winfo_height()) and not win_zoomed(dlg):
                    x = sx + max(0, (sw - w) // 2)
                    S["fit_h"] = h
                    dlg.geometry(f"{w}x{h}+{x}+{sy + max(0, (H - hy) // 2)}")
                S["min0"] = (min(w, uipx(960)), min(h, uipx(500)))
                dlg.minsize(*S["min0"])
                smp_min_fit()
                dlg.update_idletasks()
                for s_ in (bv, hs, rs):
                    s_.layout(force=True)
            except Exception:
                pass
            if again:
                try:
                    dlg.after(500, lambda: dlg.winfo_exists() and s_fit(False))
                except Exception:
                    pass
            elif not TEST_MODE:
                dlg.bind("<Configure>", s_user_h, add="+")

        def s_user_h(e=None):
            if (e is not None and e.widget is not dlg) or S.get("bm_open"):
                return
            try:
                if S.get("uh_job"):
                    dlg.after_cancel(S["uh_job"])
                S["uh_job"] = dlg.after(400, s_user_fit)
            except Exception:
                pass

        def s_user_fit():
            S["uh_job"] = None
            try:
                if S.get("bm_open") or not dlg.winfo_exists() or win_zoomed(dlg):
                    return
                h0_ = dlg.winfo_height()
                if h0_ == S.get("fit_h"):
                    return
                smp_natural()
                dlg.update_idletasks()
                sx, sy, sw, sh = screen_of(dlg)
                need_ = min(sh - uipx(UI_PAD_H) - sp(8), max(uipx(500), dlg.winfo_reqheight()))
                if h0_ > need_ + sp(4):
                    S["user_h"] = h0_
                    S["fit_h"] = need_
                    dlg.geometry(f"{dlg.winfo_width()}x{need_}")
                else:
                    S["user_h"] = None
                    S["fit_h"] = h0_
            except Exception:
                pass
        MN = {"job": None}

        def smp_min_h():
            if TEST_MODE or not S.get("min0") or bv.total() <= 1:
                return None
            h0_ = S["min0"][1]
            sx, sy, sw, sh = screen_of(dlg)
            cap_ = sh - uipx(UI_PAD_H) - sp(8)
            hb_ = smp_chrome_h()
            if hb_ < 0:
                return None
            so_ = side_out.master.winfo_reqheight()
            nat_ = side_top_nat()
            xs_ = sorted({x_ for x_ in [so_ + e_ for e_ in side_row_ends()] if x_ < nat_} | {nat_})
            if S.get("bm_open"):
                lo_ = band_hard_min()
                x_ = min([x_ for x_ in xs_ if x_ >= lo_] or [nat_])
                return min(cap_, max(h0_, hb_ + x_ + bv.T + bm_need() + one_row()))
            top0_ = h0_ - hb_ - bv.T - bm_need()
            up_ = [x_ for x_ in xs_ if x_ >= top0_ and h0_ + x_ - top0_ <= cap_]
            dn_ = [x_ for x_ in xs_ if x_ <= top0_ and x_ >= band_vid_min()]
            near_ = [min(up_)] if up_ else []
            near_ += [max(dn_)] if dn_ else []
            x_ = min(near_, key=lambda v_: (abs(v_ - top0_), -v_)) if near_ else top0_
            return min(cap_, h0_ + x_ - top0_)

        def smp_min_w():
            if not S.get("min0") or hs.total() <= 1 or dlg.winfo_width() <= 1:
                return None
            sx, sy, sw, sh = screen_of(dlg)
            need_ = smp_left_min() + hs.T + smp_side_min() + max(0, dlg.winfo_width() - hs.total())
            return max(S["min0"][0], min(sw - sp(16), need_))

        def smp_chrome_h():
            return dlg.winfo_reqheight() - bv.box.winfo_reqheight()

        def smp_snap_h(h):
            hb_ = smp_chrome_h()
            so_ = side_out.master.winfo_reqheight()
            nat_ = side_top_nat()
            top_ = h - hb_ - bv.T - bm_need()
            if top_ >= nat_:
                return h
            xs_ = [so_ + e_ for e_ in side_row_ends()]
            xs_ = [x_ for x_ in xs_ if band_vid_min() <= x_ <= top_]
            return h - (top_ - max(xs_)) if xs_ else h

        def smp_min_fit():
            MN["job"] = None
            try:
                w0_ = smp_min_w() or S["min0"][0]
                h_ = smp_min_h()
                if h_ is None or h_ < 1:
                    if w0_ != dlg.minsize()[0]:
                        dlg.minsize(w0_, dlg.minsize()[1])
                    return
                old_ = S.get("min_h") or S["min0"][1]
                if (w0_, h_) != tuple(dlg.minsize()):
                    dlg.minsize(w0_, h_)
                S["min_h"] = h_
                if win_zoomed(dlg):
                    return
                if S.get("bm_open"):
                    return
                H_ = dlg.winfo_height()
                if H_ < h_ or (H_ != h_ and abs(H_ - old_) <= 1):
                    dlg.geometry(f"{dlg.winfo_width()}x{h_}")
                    return
                if not S.get("bm_open") and H_ == S.get("fit_h") and H_ > h_:
                    hs_ = smp_snap_h(H_)
                    if h_ <= hs_ < H_:
                        S["fit_h"] = hs_
                        dlg.geometry(f"{dlg.winfo_width()}x{hs_}")
            except Exception:
                pass

        def smp_min_later(*_):
            if MN["job"] is None:
                try:
                    MN["job"] = dlg.after_idle(smp_min_fit)
                except Exception:
                    pass
        SMN["fn"] = smp_min_later
        dlg.after(150, s_fit)

        b_same = Btn(bb_, text="Обработать весь фильм так же", state="disabled")


        def run_left_min():
            try:
                return max(sbb.winfo_reqwidth(), sbb2.winfo_reqwidth(), sp(240))
            except Exception:
                return sp(240)

        def run_left_def():
            room_ = rs.total() - rs.T
            return min(max(run_left_min(), sp(480)), int(room_ * 0.6))

        t2.columnconfigure(0, weight=1); t2.rowconfigure(0, weight=1)
        rs = UiSplit(t2, "horizontal", min_a=run_left_min, min_b=lambda: sp(320), default=run_left_def,
                     frac=pane_frac("smp_run_h"), on_change=smp_save, bg=CARD)
        rs._adub_key = "smp_run_h"
        rs.box.grid(row=0, column=0, sticky="nsew")
        for p_ in (rs.a, rs.b):
            p_.configure(style="Card.TFrame")
        lft, rgt = rs.a, rs.b
        dlg._adub_splits["run"] = rs
        sbb2 = ttk.Frame(lft, style="Card.TFrame")
        sbb2.pack(side="bottom", fill="x", pady=(sp(8), 0))
        sbb = ttk.Frame(lft, style="Card.TFrame")
        sbb.pack(side="bottom", fill="x", pady=(sp(12), 0))
        pb2 = ttk.Progressbar(t2, mode="determinate", maximum=1000)
        pb2_var, st2 = tk.StringVar(), tk.StringVar()
        view = RunView(dlg, lft, rgt, pb2, pb2_var, st2)
        view.name = "сэмпл"
        _st = [lft]
        while _st:
            _w = _st.pop()
            _st.extend(_w.winfo_children())
            try:
                if _w.winfo_class() == "TLabel" and _w.winfo_manager() == "pack" and \
                        int(float(str(_w.cget("wraplength")).strip() or 0)) > 0:
                    wrap_live(_w)
            except Exception:
                pass
        b_stop = Btn(sbb, text="Остановить", state="disabled")
        b_stop.pack(side="left")
        b_sresume = Btn(sbb, text="Продолжить", icon="play", state="disabled")
        b_sresume.pack(side="left", padx=sp(8))
        b_sreplan = Btn(sbb2, text="Поправить план ИИ", state="disabled")
        b_sreplan.pack(side="left")

        def s_replan_ok():
            c_ = S.get("last_cfg")
            return bool(c_ and c_.get("ai_center") and os.path.exists(c_["source"])
                        and replan_ready(c_["work"], c_["source"]))

        def s_replan_state():
            busy_ = bool(S.get("pipe") and S["pipe"].is_alive())
            b_sreplan.configure(state="normal" if (not busy_ and s_replan_ok()) else "disabled")
        view.b_dme_folder.configure(command=lambda: S.get("work") and open_folder(S["work"]))
        s_work = lambda: (S.get("last_cfg") or {}).get("work") or os.path.join(S.get("work") or "", "work")
        view.b_dme_copy.configure(command=lambda: master_to_clip(s_work(), dlg) and st2.set("Путь к мастеру скопирован"))
        view.b_dme_manual.configure(command=lambda: dme_manual(dlg, s_work(), S.get("pipe")))

        def splice_trim(out, problems):
            sp_ = (S.get("last_cfg") or {}).get("splice") or {}
            dst = sp_.get("out")
            st2.set("Обрезка запаса…")
            view.log(f"Обрезка запаса: {fmt_ms(sp_.get('film_a') or 0)} – " +
                     (fmt_ms(sp_['film_b']) if sp_.get("film_b") is not None else "конец фильма") + f" → {dst}")
            ka = float(sp_.get("ka") or 0.0)
            kb = sp_.get("kb")
            end_ = f"{float(kb) - 0.001:.3f}s" if kb is not None else f"{ka + 360000:.3f}s"
            cmd_ = [tools_map()["mkvmerge"], "--gui-mode", "-o", dst, "--split", f"parts:{ka:.3f}s-{end_}", out]
            keep_full = s_keep.get()
            R_ = Runner(lambda t: q2.put(("log", t)))
            done_ = threading.Event()
            import types as _t4
            S["pipe"] = _t4.SimpleNamespace(runner=R_, is_alive=lambda: not done_.is_set())

            def work():
                try:
                    work__()
                finally:
                    done_.set()

            def work__():
                try:
                    code, o_ = R_.run(cmd_, on_line=lambda ln: (lambda m_: m_ and q2.put(
                        ("progress", int(m_.group(1)) / 100, "обрезка запаса")))(re.search(r"#GUI#progress\s+(\d+)%", ln)))
                except Cancelled:
                    time.sleep(0.3)
                    try: os.remove(dst)
                    except Exception: pass
                    done_.set(); q2.put(("cancelled",)); return
                except Exception as ex:
                    done_.set(); q2.put(("splice_done", False, dst, problems, str(ex))); return
                done_.set()
                if code not in (0, 1) or not os.path.isfile(dst):
                    q2.put(("splice_done", False, dst, problems, o_[-800:])); return
                if not keep_full:
                    try: os.remove(out)
                    except Exception: pass
                q2.put(("splice_done", True, dst, problems, ""))
            threading.Thread(target=work, daemon=True).start()

        def finished(out, problems, trimmed=False):
            if not trimmed and (S.get("last_cfg") or {}).get("splice") and os.path.isfile(out) and \
                    os.path.abspath(out) != os.path.abspath(S["last_cfg"]["splice"].get("out") or out):
                splice_trim(out, problems)
                return
            b_make.configure(state="normal"); b_stop.configure(state="disabled"); b_same.configure(state="normal")
            dlg.after(300, s_replan_state)
            state["sample_of"] = S["plan"]
            if S.get("ao_after"):
                ao_extract_after(out, problems)
                return
            if maybe_shutdown(s_shut, dlg):
                return
            if problems:
                messagebox.showwarning("Готово, есть замечания", f"{out}\n\n• " + "\n• ".join(problems),
                                       parent=dlg)
            elif messagebox.askyesno("Сэмпл готов", f"Сэмпл собран и проверен:\n{out}\n\nОткрыть папку с сэмплом?", parent=dlg):
                open_folder(os.path.dirname(out))
        def failed(text):
            ao_restore()
            b_make.configure(state="normal"); b_stop.configure(state="disabled")
            b_sresume.configure(state="normal" if S.get("last_cfg") else "disabled")
            dlg.after(300, s_replan_state)
            if maybe_shutdown(s_shut, dlg, str(text)):
                return
            text = "\n".join(ln for ln in str(text).splitlines()
                              if "#GUI#progress" not in ln and not re.match(r"^\s*UI#progress", ln))
            messagebox.showerror("Сэмпл", text[:1500], parent=dlg)
        view.on_finished, view.on_error = finished, failed
        view.can_resume, view.again = (lambda: bool(S.get("last_cfg"))), "Сделать сэмпл"
        view.on_cancelled = lambda: (b_make.configure(state="normal"), b_stop.configure(state="disabled"),
                                     b_sresume.configure(state="normal" if S.get("last_cfg") else "disabled"),
                                     dlg.after(300, s_replan_state))
        def s_resume():
            cfg_ = S.get("last_cfg")
            if not cfg_ or (S["pipe"] and S["pipe"].is_alive()):
                return
            view.log("\n⏵ Продолжение сэмпла с прерванного этапа")
            st2.set("Обработка…")
            b_make.configure(state="disabled"); b_stop.configure(state="normal"); b_sresume.configure(state="disabled")
            b_sreplan.configure(state="disabled")
            p_ = Pipeline(cfg_, q2)
            S["pipe"] = p_
            view.pipe = p_
            p_.start()
        b_sresume.configure(command=s_resume)

        def s_replan():
            if S.get("pipe") and S["pipe"].is_alive():
                return
            cfg_ = S.get("last_cfg")
            if not s_replan_ok():
                messagebox.showinfo("Поправить план ИИ", "Для этого сэмпла нет готовой разметки ИИ: сначала соберите "
                                    "сэмпл с «Дубляж в объекты». Поправить план можно у последнего собранного сэмпла, "
                                    "пока окно «Сэмпл» открыто.", parent=dlg)
                return
            if not messagebox.askyesno("Поправить план ИИ",
                                       "Откроется план ИИ — можно поправить места и собрать сэмпл заново.\n\n"
                                       "Заново: разложение Atmos, сборка по плану, DME, MKV.\n"
                                       "Не повторяются: разметка ИИ, склейки, сдвиг, громкость.\n\n"
                                       "Готовый сэмпл с прошлого раза будет заменён новым. Продолжить?", parent=dlg):
                return
            err_ = replan_prepare(cfg_["work"])
            if err_:
                messagebox.showerror("Поправить план ИИ", f"Не удалось открыть план ИИ: {err_}", parent=dlg)
                return
            try:
                import re as _re2
                o_ = cfg_.get("out_mkv") or ""
                st_, ex_ = os.path.splitext(os.path.basename(o_))
                if o_ and _re2.search(r"AtmosDub\d+(?:\.\d+)+\s*$", st_):
                    nv_ = _re2.sub(r"\s*AtmosDub\d+(?:\.\d+)+\s*$", "", st_).rstrip() + f" AtmosDub{VERSION}"
                    if nv_ != st_:
                        cfg_ = dict(cfg_, out_mkv=os.path.join(os.path.dirname(o_), nv_ + (ex_ or ".mkv")))
                        S["last_cfg"] = cfg_
                        sample_job_save(cfg_)
            except Exception:
                pass
            tabs.select(t2)
            view.set_steps(run_steps(cfg_.get("ai_echo", False), cfg_.get("ai_center", False)))
            view.reset()
            view.log("⏵ Поправить план ИИ (сэмпл): разложение Atmos заново, разметка ИИ и замеры — прежние")
            st2.set("Обработка…")
            b_make.configure(state="disabled"); b_stop.configure(state="normal")
            b_sresume.configure(state="disabled"); b_sreplan.configure(state="disabled")
            p_ = Pipeline(cfg_, q2)
            S["pipe"] = p_
            view.pipe = p_
            p_.start()
        b_sreplan.configure(command=s_replan)

        def sample_job_save(cfg_):
            try:
                p_ = os.path.join(os.path.dirname(cfg_["work"]), "sample_job.json")
                with open(p_ + ".tmp", "w", encoding="utf-8") as fo:
                    json.dump(cfg_, fo, ensure_ascii=False, default=str)
                os.replace(p_ + ".tmp", p_)
                settings["last_sample_job"] = p_
                save_settings(settings)
            except Exception as ex:
                act_log("сэмпл", f"задание сэмпла не сохранилось: {ex}")

        def sample_job_rebuild(wroot):
            try:
                wk = os.path.join(wroot, "work")
                st_ = json.load(open(os.path.join(wk, "atmosdub_state.json"), encoding="utf-8"))
                cut = str(st_.get("source") or "")
                if cut.startswith(("\\\\", "//")) and not wroot.startswith(("\\\\", "//")):
                    return None
                if not os.path.isfile(cut):
                    return None
                ci = ffprobe_json(tools_map()["ffprobe"], cut)
                trs = {t["index"]: t for t in audio_tracks(ci)}
                ru_src, _, ru_i = (st_.get("ru_key") or "").rpartition("#")
                en_c, ru_c = trs.get(st_.get("en_idx")), trs.get(int(ru_i)) if ru_i.isdigit() else None
                if not (en_c and ru_c):
                    return None
                out_ = None
                ld = logs_dir()
                for f_ in sorted((x for x in os.listdir(ld) if x.endswith("_сэмпл.txt")), reverse=True):
                    try:
                        t_ = open(os.path.join(ld, f_), encoding="utf-8", errors="replace").read(4000)
                    except Exception:
                        continue
                    if cut in t_ or cut.replace("\\", "/") in t_:
                        m_ = re.search(r"^=== Сэмпл .*? → (.+?) ===", t_, re.M)
                        if m_:
                            out_ = m_.group(1).strip()
                        break
                if not out_:
                    out_ = os.path.join(os.path.dirname(wroot), os.path.splitext(os.path.basename(cut))[0] + " [сэмпл].mkv")
                cfg_ = {"source": cut, "source_size": os.path.getsize(cut), "info": ci, "en": en_c,
                        "en_src": st_.get("en_src") or cut, "ru": ru_c, "ru_src": ru_src or cut, "work": wk,
                        "tools": tools_map(), "keep_all": False, "keep_sel": [], "track_order": [],
                        "cleanup": clean_var.get() and not s_keep.get(), "qa": qa_var.get(), "auto_dme": auto_var.get(),
                        "forced_plus": s_plus.get(), "add_en": s_add_en.get(), "add_ru": s_add_ru.get(),
                        "subs_edit": s_plus.get() and s_edit.get(), "auto_level": autolvl_var.get(), "sync_from": None,
                        "ai_echo": False, "ai_center": "ai_map" in (st_.get("done") or []) or bool(st_.get("ai_map_started")),
                        "ai_model": settings.get("bandit_model", "v2"), "voice": dict(settings.get("voice") or {}),
                        "out_mkv": out_, "subs": None, "audio_only": False}
                act_log("сэмпл", f"задание прошлого сэмпла восстановлено по рабочей папке {wroot} → {out_}")
                return cfg_
            except Exception as ex:
                act_log("сэмпл", f"задание по рабочей папке {wroot} не восстановилось: {ex}")
                return None

        def sample_job_restore():
            p_ = settings.get("last_sample_job")
            if not p_ or not os.path.isfile(p_):
                cands = [os.path.join(os.path.expanduser("~"), "Downloads", "AtmosDub_sample"),
                         os.path.join(os.path.dirname(src), "AtmosDub_sample")]
                if out_v.get():
                    cands.insert(0, sample_dir_of(out_v.get()))
                if p_:
                    cands.insert(0, os.path.dirname(p_))
                for wr_ in cands:
                    if os.path.isfile(os.path.join(wr_, "work", "atmosdub_state.json")):
                        c_ = sample_job_rebuild(wr_)
                        if c_:
                            sample_job_save(c_)
                            p_ = settings.get("last_sample_job")
                            break
                if not p_ or not os.path.isfile(p_):
                    return
            try:
                c_ = json.load(open(p_, encoding="utf-8"))
                if not os.path.exists(c_.get("source") or ""):
                    act_log("сэмпл", f"прошлый сэмпл: отрезка уже нет ({c_.get('source')})")
                    return
                stf = os.path.join(c_["work"], "atmosdub_state.json")
                st_ = json.load(open(stf, encoding="utf-8")) if os.path.isfile(stf) else {}
                if st_.get("source") != c_["source"]:
                    act_log("сэмпл", "прошлый сэмпл: в рабочей папке другая работа")
                    return
            except Exception as ex:
                act_log("сэмпл", f"прошлый сэмпл не прочитан: {ex}")
                return
            c_["tools"] = tools_map()
            S["last_cfg"] = c_
            S["work"] = os.path.dirname(c_["work"])
            done_all = "mux" in (st_.get("done") or [])
            view.set_steps(run_steps(c_.get("ai_echo", False), c_.get("ai_center", False)))
            view.log(f"Прошлый сэмпл: {c_.get('out_mkv')}")
            if done_all:
                view.log("Он готов." + (" Можно «Поправить план ИИ» — изменить места и собрать заново."
                                        if s_replan_ok() else ""))
                st2.set("Прошлый сэмпл готов")
            else:
                view.log("Он не доделан — «Продолжить» завершит его с места остановки."
                         + (" Или «Поправить план ИИ»." if s_replan_ok() else ""))
                st2.set("Прошлый сэмпл не завершён — нажмите «Продолжить»")
            b_sresume.configure(state="disabled" if done_all else "normal")
            s_replan_state()
            act_log("сэмпл", f"прошлый сэмпл подхвачен: {c_.get('out_mkv')}, готов={done_all}, "
                             f"поправить план={s_replan_ok()}")
        dlg.after(200, sample_job_restore)
        b_stop.configure(command=lambda: S["pipe"] and S["pipe"].runner.kill())

        def marks_ok(title):
            for v_ in (a_v, b_v):
                t_ = (v_.get() or "").strip()
                if t_ and (parse_tc(t_) is None or parse_tc(t_) < 0):
                    messagebox.showwarning(title, f"Время «{t_}» не понято. Пишите так: 1:02:03 (ч:мм:сс) или 2:03 "
                                           "(мм:сс).", parent=dlg)
                    return False
            return True

        def make(splice=False):
            if not marks_ok("Сэмпл"):
                return
            a_, b_ = parse_tc(a_v.get() or ""), parse_tc(b_v.get() or "")
            if a_ is None or b_ is None:
                full_d = float((info or {}).get("format", {}).get("duration") or 0)
                if b_ is None and full_d <= 0:
                    messagebox.showwarning("Сэмпл", "Не удалось узнать длину фильма — отметьте конец отрезка.",
                                           parent=dlg); return
                a_ = 0.0 if a_ is None else a_
                b_ = full_d if b_ is None else b_
            if b_ <= a_:
                messagebox.showwarning("Сэмпл", "Конец фрагмента должен быть позже начала.", parent=dlg); return
            e_, r_ = s_en(), s_ru()
            if not e_ and not r_:
                messagebox.showwarning("Сэмпл", "Выберите хотя бы одну дорожку.", parent=dlg); return
            if e_ and r_ and e_["index"] == r_["index"] and os.path.abspath(e_.get("src") or src) == \
                    os.path.abspath(r_.get("src") or src):
                messagebox.showwarning("Сэмпл", "«Оригинал» и «Озвучка» — одна и та же дорожка. Чтобы просто "
                                       "вырезать фрагмент с одной дорожкой, во второй выберите «не выбрано».",
                                       parent=dlg); return
            if not out_v.get():
                choose_out()
                if not out_v.get():
                    return
            elif not out_for_start():
                return
            for f_ in dict.fromkeys([src] + [x_["src"] for x_ in (e_, r_) if x_ and x_.get("src")]):
                if not os.path.isfile(f_):
                    messagebox.showwarning("Сэмпл", f"Файл недоступен:\n{f_}\n\nПодключите диск, на котором он лежит.",
                                           parent=dlg); return
            why_ = dir_problem(os.path.dirname(sample_file_path(out_v.get())))
            if why_:
                messagebox.showwarning("Сэмпл", f"Сохранить сэмпл сюда нельзя — {why_}:\n{out_v.get()}\n\nВыберите другую "
                                       "папку: щёлкните по имени файла.", parent=dlg); return
            r_ext = bool(r_ and r_.get("src"))
            e_ext = bool(e_ and e_.get("src"))
            if (r_ext or e_ext) and (not (e_ and r_) or S.get("ao_after")):
                messagebox.showwarning("Сэмпл", "Дорожка из отдельного файла работает в обычном сэмпле (оригинал + "
                                       "озвучка). Для одной дорожки или «Только звук» выберите дорожку самого фильма.",
                                       parent=dlg); return
            if splice and (not e_ or not r_ or S.get("ao_after")):
                splice = False
            if not e_ or not r_:
                t_ = e_ or r_
                user_subs = list(S["subs_cfg"]["keep"])
                auto_sub = None
                rf = [t for t in subs_all if t["forced"] and t["lang"] in ("rus", "ru")]
                rf.sort(key=lambda t: ("+" not in t["title"], t["index"]))
                if s_plus.get() and rf:
                    auto_sub = rf[0]["index"]
                S["plan"] = {"src": src, "en_label": e_["label"] if e_ else None,
                             "ru_label": r_["label"] if r_ else None, "add_en": False, "add_ru": False,
                             "plus": s_plus.get(), "ai_echo": s_aiecho.get(), "ai_center": s_aicen.get()}
                try:
                    pl.cmd("set_property", "pause", True)
                except Exception:
                    pass
                tabs.select(t2)
                gain_ = voice_gain(settings, "C") if (t_.get("atmos") or dtsx_objects(t_)) else 0.0
                view.set_steps([("cut", "Вырезание отрезка (одна дорожка)")] +
                               ([("side", "Английская речь в боковых каналах → принудительные субтитры")] if s_plus.get() else []) +
                               ([("duck", "Изменение звука Atmos (громкость речи)"),
                                 ("dme", "Кодирование Atmos (Dolby Media Encoder)")] if gain_ else []) +
                               [("mux", "Сборка файла"), ("speech", "Проверка громкости речи")])
                view.reset()
                view.log(f"=== Сэмпл {fmt_time(a_)[:-3]} – {fmt_time(b_)[:-3]}: одна дорожка ({t_['label']}) — " +
                         (f"речь в центре {gain_:+g} дБ" if gain_ else "без склейки и перекодирования") +
                         f" ===\n→ {sample_file_path(out_v.get())}")
                st2.set("Обработка…")
                b_make.configure(state="disabled"); b_stop.configure(state="normal")
                out_ = sample_file_path(out_v.get())
                os.makedirs(os.path.dirname(out_), exist_ok=True)
                plus_ = s_plus.get()
                edit_ = plus_ and s_edit.get()
                keep_ = [i for i in S["keep"] if i != t_["index"]]
                wdir = os.path.dirname(out_)
                S["last_cfg"] = None
                R_ = Runner(lambda t: q2.put(("log", t)))
                done_ = threading.Event()
                import types
                S["pipe"] = types.SimpleNamespace(runner=R_, is_alive=lambda: not done_.is_set())
                def work1():
                    try:
                        ok_, o_, tail = single_track_job(
                            tools_map(), src, t_["index"], out_, user_subs, auto_sub, plus_,
                            f"parts:{fmt_time(a_)[:-3]}-{fmt_time(b_)[:-3]}", R_,
                            lambda t: q2.put(("log", t)), lambda k, st_, tx: q2.put(("step", k, st_, tx)),
                            lambda f, tx="": q2.put(("progress", f, tx)), wdir,
                            keep_orig=s_add_en.get() and bool(gain_), other_audio=keep_, c_gain=gain_, q=q2,
                            edit=(lambda it, ln, md: wait_subs_edit(q2, R_, it, ln, md)) if edit_ else None,
                            ext_files=list(S.get("ext") or []), track_order=list(S.get("order") or []),
                            ext_subs=[dict(x) for x in S.get("ext_subs") or []],
                            track_meta=json.loads(json.dumps(S.get("meta") or {})))
                    except Cancelled:
                        done_.set()
                        q2.put(("cancelled",))
                        return
                    except Exception as ex:
                        ok_, o_, tail = False, out_, str(ex)
                    done_.set()
                    q2.put(("single_done", ok_, o_, tail))
                threading.Thread(target=work1, daemon=True).start()
                return
            subs_sel = list(S["subs_cfg"]["keep"])
            user_subs = list(subs_sel)
            rf_ = S["subs_cfg"].get("ru_forced")
            if s_plus.get() and rf_ is not None and rf_ not in subs_sel:
                subs_sel.append(rf_)
            if s_plus.get():
                for lg in (("rus", "ru"), ("eng", "en")):
                    cand = [t for t in subs_all if t["lang"] in lg and not t["forced"]
                            and t["codec"] in ("SRT", "ASS", "WebVTT", "MP4 text")]
                    if cand and not any(t["index"] in subs_sel for t in cand):
                        subs_sel.append(cand[0]["index"])
                subs_sel.sort()
            if not prestart(e_, r_, en_info=e_.get("_info") or info, ru_info=r_.get("_info") or info, a_en=s_add_en,
                            a_ru=s_add_ru,
                            sub_st={"subs": [], "subs_touched": True}, parent=dlg, audio_only=bool(S.get("ao_after"))):
                return
            keep_o = [i for i in S["keep"] if (e_ext or i != e_["index"]) and (r_ext or i != r_["index"])]
            ao_ = bool(S.get("ao_after"))
            if ao_:
                keep_o = []
            auds = sorted(({e_["index"]} if not e_ext else set()) | ({r_["index"]} if not r_ext else set()) | set(keep_o))
            out_real = sample_file_path(out_v.get())
            work = os.path.dirname(out_real)
            os.makedirs(work, exist_ok=True)
            try:
                open(os.path.join(work, SAMPLE_MARK), "a").close()
            except Exception:
                pass
            S["work"] = work
            mp_ = state.get("pipe")
            if not (mp_ is not None and getattr(mp_, "is_alive", lambda: False)()):
                try: dme_kill()
                except Exception: pass
            import glob as _glob
            for f_ in _glob.glob(os.path.join(work, "sample_cut*.mkv")):
                try: os.remove(f_)
                except Exception: pass
            cut = os.path.join(work, time.strftime("sample_cut_%H%M%S.mkv"))
            cmd = [tools_map()["mkvmerge"], "--gui-mode", "-o", cut, "--split",
                   f"parts:{fmt_time(a_)[:-3]}-{fmt_time(b_)[:-3]}"] + \
                (["--audio-tracks", ",".join(map(str, auds))] if auds else ["--no-audio"])
            cmd += ["--subtitle-tracks", ",".join(map(str, subs_sel))] if subs_sel else ["--no-subtitles"]
            cmd += [src]
            for x_ext, x_ in ((e_ext, e_), (r_ext, r_)):
                if not x_ext:
                    continue
                da_ = ext_dub_args(x_)
                if not da_:
                    messagebox.showerror("Сэмпл", "Не удалось прочитать файл:\n" + x_["src"], parent=dlg)
                    return
                cmd += da_
            ext_n = {"a": 0, "s": 0, "files": []}
            for ef in ([] if ao_ else (S.get("ext") or [])):
                ea = ext_mkvmerge_args(tools_map()["mkvmerge"], ef) if os.path.exists(ef) else None
                if ea:
                    cmd += ea[0]; ext_n["a"] += ea[1]; ext_n["s"] += ea[2]
                    ext_n["files"].append((ef, ea[1]))
            ext_n["sitems"] = []
            for es_ in ([] if ao_ else (S.get("ext_subs") or [])):
                ea = ext_mkvmerge_args(tools_map()["mkvmerge"], es_["path"], "subs", es_.get("forced"),
                                       es_.get("default")) if os.path.exists(es_.get("path", "")) else None
                if ea:
                    cmd += ea[0]; ext_n["s"] += ea[2]
                    ext_n["sitems"].append((dict(es_), ea[2]))
            S["plan"] = {"src": src, "en_label": e_["label"], "ru_label": r_["label"], "add_en": s_add_en.get(),
                         "add_ru": s_add_ru.get(), "plus": s_plus.get(),
                         "ai_echo": s_aiecho.get(), "ai_center": s_aicen.get()}
            plan = {"auds": auds, "en": e_["index"], "ru": r_["index"], "ru_ext": r_ext, "en_ext": e_ext,
                    "out": out_real, "work": work,
                    "add_en": s_add_en.get() and not ao_, "add_ru": s_add_ru.get() and not ao_, "plus": s_plus.get(),
                    "ru_title": r_["title"], "subs_sel": subs_sel, "user_subs": user_subs,
                    "ai_echo": s_aiecho.get(), "ai_center": s_aicen.get(),
                    "edit": s_plus.get() and s_edit.get(), "keep": keep_o, "subs_cfg": dict(S["subs_cfg"]),
                    "sync_from": {"src": src, "en": e_["index"], "ru": r_["index"], "a": a_, "b": b_,
                                  "ru_src": r_.get("src") or src, "en_src": e_.get("src") or src},
                    "audio_only": bool(S.get("ao_after")), "ext_n": ext_n, "order": list(S.get("order") or []),
                    "meta": json.loads(json.dumps(S.get("meta") or {}))}
            if splice:
                plan["splice"] = {"a": a_, "b": b_, "out": out_real}
                plan["out"] = os.path.join(work, "сэмпл с запасом.mkv")
            try:
                pl.cmd("set_property", "pause", True)
            except Exception:
                pass
            tabs.select(t2)
            view.set_steps(ao_steps(e_) if ao_ else run_steps(s_aiecho.get(), s_aicen.get()))
            view.reset()
            view.log(f"=== Сэмпл {fmt_time(a_)[:-3]} – {fmt_time(b_)[:-3]}" + (" со склейкой" if splice else "") +
                     f" → {out_real} ===")
            st2.set("Вырезание фрагмента…")
            b_make.configure(state="disabled"); b_stop.configure(state="normal"); b_sresume.configure(state="disabled")
            b_sreplan.configure(state="disabled")
            S["last_cfg"] = None
            R_cut = Runner(lambda t: q2.put(("log", t)))
            cut_done_ = threading.Event()
            import types as _types
            S["pipe"] = _types.SimpleNamespace(runner=R_cut, is_alive=lambda: not cut_done_.is_set())
            def work_():
                try:
                    if plan.get("splice"):
                        sp_ = plan["splice"]
                        try:
                            kf_ = splice_bounds(R_cut, sp_["a"], sp_["b"])
                        except Cancelled:
                            raise
                        except Exception as ex:
                            cut_done_.set()
                            q2.put(("cut_done", 2, cut, plan, f"Ключевые кадры видео не прочитаны: {ex}"))
                            return
                        k0_, ka_, kb_, k1_ = kf_
                        cmd[cmd.index("--split") + 1] = f"parts:{k0_:.3f}s-{k1_:.3f}s"
                        sp_["ka"], sp_["kb"] = ka_ - k0_, (None if kb_ is None else kb_ - k0_)
                        sp_["film_a"], sp_["film_b"] = ka_, kb_
                        plan["sync_from"]["a"], plan["sync_from"]["b"] = k0_, k1_
                        q2.put(("log", f"  Отрезок с запасом: {fmt_ms(k0_)} – {fmt_ms(k1_)}; готовый сэмпл — "
                                       f"{fmt_ms(ka_)} – " + (fmt_ms(kb_) if kb_ is not None else "конец фильма") +
                                       " (по ключевым кадрам видео)"))
                    cmd_run = list(cmd)
                    pre_ = fast_precut(R_cut, tools_map(), src, cmd, lambda t: q2.put(("log", t)),
                                       lambda f, t="": q2.put(("progress", f, t or "быстрая нарезка")))
                    if pre_:
                        cmd_run[cmd_run.index(src)] = pre_
                    def mk_line(ln):
                        m_ = re.search(r"#GUI#progress\s+(\d+)%", ln)
                        if m_:
                            q2.put(("progress", int(m_.group(1)) / 100, "вырезание отрезка"))
                    try:
                        code, outp = R_cut.run(cmd_run, on_line=mk_line)
                        if pre_ and code not in (0, 1) and not R_cut.cancel.is_set():
                            q2.put(("log", "  mkvmerge не разрезал быстрый кусок — вырезание из всего фильма"))
                            code, outp = R_cut.run(cmd, on_line=mk_line)
                    finally:
                        if pre_:
                            try: os.remove(pre_)
                            except Exception: pass
                except Cancelled:
                    cut_done_.set()
                    q2.put(("cancelled",))
                    return
                cut_done_.set()
                if R_cut.cancel.is_set():
                    q2.put(("cancelled",)); return
                q2.put(("cut_done", code, cut, plan, outp[-800:]))
            threading.Thread(target=work_, daemon=True).start()
        b_make.configure(command=lambda: (ao_restore(), make()))

        def cut_only():
            if not marks_ok("Только вырезать"):
                return
            a_, b_ = parse_tc(a_v.get() or ""), parse_tc(b_v.get() or "")
            if a_ is None or b_ is None:
                messagebox.showwarning("Только вырезать", "Отметьте начало и конец фрагмента кнопками «Начало "
                                       "здесь» и «Конец здесь».", parent=dlg); return
            if b_ <= a_:
                messagebox.showwarning("Только вырезать", "Конец фрагмента должен быть позже начала.", parent=dlg); return
            if S.get("pipe") is not None and S["pipe"].is_alive():
                messagebox.showinfo("Только вырезать", "Выполняется другая операция. Дождитесь её окончания или остановите её.",
                                    parent=dlg); return
            e_, r_ = s_en(), s_ru()
            auds = sorted({t["index"] for t in (e_, r_) if t and not t.get("src")} | set(S.get("keep") or []))
            if not auds:
                messagebox.showwarning("Только вырезать", "Выберите хотя бы одну дорожку фильма.", parent=dlg); return
            stem_ = os.path.splitext(os.path.basename(src))[0]
            out_ = filedialog.asksaveasfilename(
                title="Сохранить фрагмент", parent=dlg, defaultextension=".mkv",
                initialdir=os.path.dirname(out_v.get() or src),
                initialfile=f"{stem_} [cut {fmt_time(a_)[:-3].replace(':', '-')}].mkv",
                filetypes=[("Matroska", "*.mkv")])
            if not out_:
                return
            out_ = os.path.normpath(out_)
            if os.path.abspath(out_) == os.path.abspath(src):
                messagebox.showwarning("Только вырезать", "Нельзя сохранить фрагмент поверх исходного фильма.", parent=dlg); return
            subs_ = list(S["subs_cfg"]["keep"])
            cmd = [tools_map()["mkvmerge"], "--gui-mode", "-o", out_, "--split",
                   f"parts:{fmt_time(a_)[:-3]}-{fmt_time(b_)[:-3]}", "--audio-tracks", ",".join(map(str, auds))]
            cmd += ["--subtitle-tracks", ",".join(map(str, subs_))] if subs_ else ["--no-subtitles"]
            cmd.append(src)
            S["plan"] = {"src": src, "cut_only": True}
            S["last_cfg"] = None
            try:
                pl.cmd("set_property", "pause", True)
            except Exception:
                pass
            tabs.select(t2)
            view.set_steps([("cut", "Вырезание отрезка (без обработки)")])
            view.reset()
            view.log(f"=== Только вырезать {fmt_time(a_)[:-3]} – {fmt_time(b_)[:-3]}: дорожки "
                     + ", ".join(str(i) for i in auds) + f" — без обработки ===\n→ {out_}")
            st2.set("Вырезание…")
            b_make.configure(state="disabled"); b_stop.configure(state="normal")
            R_ = Runner(lambda t: q2.put(("log", t)))
            done_ = threading.Event()
            import types
            S["pipe"] = types.SimpleNamespace(runner=R_, is_alive=lambda: not done_.is_set())

            def work_():
                try:
                    q2.put(("step", "cut", "run", ""))
                    code_, o_ = R_.run(cmd, on_line=lambda ln: (lambda m_: m_ and q2.put(
                        ("progress", int(m_.group(1)) / 100, "вырезание отрезка")))(
                        re.search(r"#GUI#progress\s+(\d+)%", ln)))
                    ok_ = code_ in (0, 1) and os.path.isfile(out_)
                    q2.put(("step", "cut", "ok" if ok_ else "err", ""))
                    done_.set()
                    q2.put(("single_done", ok_, out_, "" if ok_ else o_[-800:]))
                except Cancelled:
                    done_.set()
                    q2.put(("cancelled",))
                except Exception as ex:
                    done_.set()
                    q2.put(("single_done", False, out_, str(ex)))
            threading.Thread(target=work_, daemon=True).start()
        b_cut.configure(command=cut_only)
        b_splice.configure(command=lambda: (ao_restore(), make(splice=True)))

        def keyframes(R_, t0, t1):
            code, o_ = R_.run([tools_map()["ffprobe"], "-v", "error", "-select_streams", "v:0", "-show_entries",
                               "packet=pts_time,flags", "-of", "csv=p=0", "-read_intervals",
                               f"{max(0.0, t0):.3f}%{t1:.3f}", src], quiet=True)
            ks = []
            for ln in (o_ or "").splitlines():
                p_ = ln.strip().split(",")
                if len(p_) >= 2 and "K" in p_[1]:
                    try:
                        ks.append(float(p_[0]))
                    except ValueError:
                        pass
            return sorted(set(ks))

        def splice_bounds(R_, a_, b_):
            full_d = float((info or {}).get("format", {}).get("duration") or 0) or (b_ + SPLICE_PAD)
            ka = 0.0
            if a_ > 0.05:
                ks = [k for k in keyframes(R_, a_ - 1, a_ + 15) if k >= a_ - 0.0005]
                ka = ks[0] if ks else a_
            kb = None
            if b_ < full_d - 0.5:
                ks = [k for k in keyframes(R_, b_ - 1, b_ + 15) if k >= b_ - 0.0005]
                kb = ks[0] if ks else None
            k0 = 0.0
            if ka - SPLICE_PAD > 0.05:
                ks = [k for k in keyframes(R_, ka - SPLICE_PAD - 15, ka - SPLICE_PAD + 0.001) if k <= ka - SPLICE_PAD + 0.0005]
                k0 = ks[-1] if ks else 0.0
            k1 = min(full_d + 1.0, (kb if kb is not None else full_d) + SPLICE_PAD)
            return k0, ka, kb, k1

        def ao_merge_run(A, B, key, folder, whole=None):
            spair.set(0, next((t for t in tr_all if t["index"] == A["index"]), None))
            spair.set(1, next((t for t in tr_all if t["index"] == B["index"]), None))
            s_trk_sum()
            os.makedirs(folder, exist_ok=True)
            tmp_mkv = os.path.join(folder, "_временный сэмпл.mkv")
            S["ao_after"] = {"key": key, "dir": folder, "tmp": tmp_mkv, "out_was": out_v.get(),
                             "ab_was": (a_v.get(), b_v.get()) if whole else None}
            out_v.set(tmp_mkv)
            if whole:
                a_v.set(fmt_time(whole[0])); b_v.set(fmt_time(whole[1]))
            make()
            if not (S["pipe"] and S["pipe"].is_alive()):
                ao_restore()

        def ao_restore():
            j_ = S.pop("ao_after", None) or S.pop("ao_job", None)
            if j_:
                out_v.set(j_.get("out_was") or "")
                if j_.get("ab_was"):
                    a_v.set(j_["ab_was"][0]); b_v.set(j_["ab_was"][1])

        def ao_extract_after(out, problems):
            job_ = S.pop("ao_after")
            out_v.set(job_.get("out_was") or "")
            if job_.get("ab_was"):
                a_v.set(job_["ab_was"][0]); b_v.set(job_["ab_was"][1])
            tm = tools_map()
            R_ = Runner(lambda t: q2.put(("log", t)))
            done_ = threading.Event()
            import types as _t3
            S["pipe"] = _t3.SimpleNamespace(runner=R_, is_alive=lambda: not done_.is_set())
            b_make.configure(state="disabled"); b_stop.configure(state="normal")
            st2.set("Разбор звука…")
            q2.put(("step", "ao_out", "run", "разложение звука по файлам"))
            view.log("\n=== Только звук: разложение результата ===")
            work_dir = os.path.dirname(os.path.abspath(out))
            def work():
                try:
                    res = ao_from_result(tm, out, job_["key"], job_["dir"], R_, lambda t: q2.put(("log", t)))
                    import shutil as _sh
                    wd = work_dir
                    while wd and not is_sample_dir(wd) and os.path.dirname(wd) != wd:
                        wd = os.path.dirname(wd)
                    if is_sample_dir(wd) and not load_settings().get("keep_tmp"):
                        _sh.rmtree(wd, ignore_errors=True)
                    q2.put(("step", "ao_out", "ok", os.path.basename(res)))
                    done_.set(); q2.put(("ao_done", res, None, problems))
                except Cancelled:
                    done_.set(); q2.put(("ao_done", None, "остановлено", problems))
                except Exception as ex:
                    done_.set(); q2.put(("ao_done", None, str(ex), problems))
            threading.Thread(target=work, daemon=True).start()

        def sample_order(plan, at, ext_aud):
            out_, it_ = [], iter(ext_aud)
            ext_map = {}
            for ef, na in (plan.get("ext_n") or {}).get("files", []):
                ext_map["ext:" + ef] = [next(it_, None) for _ in range(na)]
            for k in plan.get("order") or []:
                if isinstance(k, int):
                    if k in plan["auds"]:
                        out_.append(at[plan["auds"].index(k)]["index"])
                elif isinstance(k, str) and k.startswith("ext:"):
                    out_ += [i for i in ext_map.get(k, []) if i is not None]
                else:
                    out_.append(k)
            return out_

        def sample_meta(plan, at, ext_aud):
            m_ = plan.get("meta") or {}
            if not m_:
                return {}
            it_ = iter(ext_aud)
            ext_map = {}
            for ef, na in (plan.get("ext_n") or {}).get("files", []):
                ext_map["ext:" + ef] = [next(it_, None) for _ in range(na)]

            def keys_(k):
                try:
                    k_i = int(k)
                except (TypeError, ValueError):
                    k_i = None
                if k_i is not None and k_i in plan["auds"]:
                    return [str(at[plan["auds"].index(k_i)]["index"])]
                if str(k).startswith("ext:"):
                    return [str(i) for i in ext_map.get(str(k), []) if i is not None]
                return [str(k)]
            out_ = {"lang": {}}
            for k, v in (m_.get("lang") or {}).items():
                for k2 in keys_(k):
                    out_["lang"][k2] = v
            if m_.get("default") is not None:
                ks_ = keys_(m_["default"])
                out_["default"] = ks_[0] if ks_ else None
            return out_

        def start_pipeline(code, cut, plan, outp):
            if code not in (0, 1) or not os.path.exists(cut):
                failed("Не удалось вырезать отрезок:\n" + outp); return
            ci = ffprobe_json(tools_map()["ffprobe"], cut)
            at = [x for x in ci["streams"] if x.get("codec_type") == "audio"]
            ctr = {t["index"]: t for t in audio_tracks(ci)}
            n_film = len(plan["auds"])
            e1_ = 1 if plan.get("en_ext") else 0
            en_c = ctr[at[n_film]["index"]] if plan.get("en_ext") else ctr[at[plan["auds"].index(plan["en"])]["index"]]
            ru_c = ctr[at[n_film + e1_]["index"]] if plan.get("ru_ext") else \
                ctr[at[plan["auds"].index(plan["ru"])]["index"]]
            subs_c = sub_tracks(ci)
            en_n = plan.get("ext_n") or {}
            a0_ = len(plan["auds"]) + (1 if plan.get("en_ext") else 0) + (1 if plan.get("ru_ext") else 0)
            ext_aud = [t["index"] for t in at[a0_:]][:en_n.get("a", 0)] if en_n.get("a") else []
            ext_sub = [t["index"] for t in subs_c[len(subs_c) - en_n.get("s", 0):]] if en_n.get("s") else []
            subs_film = [t for t in subs_c if t["index"] not in ext_sub]
            scfg = subs_preset(subs_c, plan["ru_title"]) if subs_c else None
            if scfg:
                scfg["keep"] = scfg["all"][:]
            if scfg and len(subs_film) == len(plan.get("subs_sel") or []):
                keep_c = [t["index"] for t, o in zip(subs_film, plan["subs_sel"]) if o in plan["user_subs"]]
                scfg["keep"] = keep_c + ext_sub
                sc_ = plan.get("subs_cfg") or {}
                cmap = {o: t["index"] for t, o in zip(subs_film, plan["subs_sel"])}
                scfg["forced"] = [cmap[o] for o in sc_.get("forced", []) if o in cmap]
                scfg["default"] = cmap.get(sc_.get("default"))
                scfg["ru_forced"] = cmap.get(sc_.get("ru_forced"))
                if scfg["default"] not in keep_c:
                    scfg["default"] = None
            if scfg and ext_sub:
                scfg["forced"] = [i for i in scfg.get("forced", []) if i not in ext_sub]
                if scfg.get("default") in ext_sub:
                    scfg["default"] = None
                it_ = iter(ext_sub)
                for es_, ns_ in en_n.get("sitems", []):
                    for _ in range(ns_):
                        i_ = next(it_, None)
                        if i_ is None:
                            break
                        if es_.get("forced"):
                            scfg["forced"].append(i_)
                        if es_.get("default"):
                            scfg["default"] = i_
            cfg = {"source": cut, "source_size": os.path.getsize(cut), "info": ci, "en": en_c, "en_src": cut,
                   "ru": ru_c, "ru_src": cut, "work": os.path.join(plan["work"], "work"), "tools": tools_map(),
                   "keep_all": bool(plan.get("keep") or ext_aud),
                   "keep_sel": [at[plan["auds"].index(i)]["index"] for i in plan.get("keep", [])] + ext_aud,
                   "track_order": sample_order(plan, at, ext_aud),
                   "track_meta": sample_meta(plan, at, ext_aud),
                   "cleanup": clean_var.get() and not s_keep.get(), "qa": qa_var.get(), "auto_dme": auto_var.get(),
                   "forced_plus": plan["plus"], "add_en": plan["add_en"], "add_ru": plan["add_ru"],
                   "subs_edit": plan.get("edit", True),
                   "auto_level": autolvl_var.get(), "sync_from": plan.get("sync_from"),
                   "ai_echo": plan.get("ai_echo", False), "ai_center": plan.get("ai_center", False),
                   "ai_model": settings.get("bandit_model", "v2"),
                   "voice": dict(settings.get("voice") or {}),
                   "out_mkv": plan["out"], "subs": scfg, "audio_only": plan.get("audio_only", False)}
            if plan.get("splice"):
                cfg["splice"] = dict(plan["splice"])
            view.log(f"Оригинал: {en_c['label']}\nОзвучка:  {ru_c['label']}")
            S["last_cfg"] = cfg
            sample_job_save(cfg)
            wp_ = ai_place(s_where.get()) if s_where.get() != "local" else None
            wk_ = wp_["kind"] if wp_ else "local"
            if wk_ == "server":
                def srv_fail_(t_):
                    st2.set("Остановлено" if t_ == "остановлено" else "Ошибка")
                    view.log("«Продолжить» возьмёт сохранённый ответ." if "Ответ сохранён" in t_ else
                             "«Продолжить» досчитает сэмпл здесь.")
                    view.on_cancelled()
                st2.set("Свой сервер")
                server_window(dlg, wp_, cfg, os.path.dirname(cfg["work"]), view.log, lambda: run_local(cfg), srv_fail_,
                              reg=lambda c_: S.__setitem__("cloud", c_))
            elif wk_ == "colab":
                colab_window(cfg)
            elif wk_ == "modal":
                modal_window(cfg)
            else:
                run_local(cfg)

        def modal_window(cfg):
            gpu_, nmax_ = modal_gpu(settings), modal_ngpu(settings)
            try:
                dur_ = float(((cfg.get("info") or {}).get("format") or {}).get("duration") or 0)
            except Exception:
                dur_ = 0.0
            n_ = modal_auto_n(nmax_, dur_) if dur_ > 0 else nmax_
            if n_ < nmax_:
                view.log(f"  Modal: сэмпл {fmt_time(dur_)[:-3]} — видеокарт {n_} из {nmax_} (короткому сэмплу больше "
                         "не нужно: запуск каждой карты стоит почти как её работа)")
            if settings.get("modal_hold"):
                view.log(f"  Modal: прошлый запуск не завершён здесь — в счёт месяца по оценке "
                         f"${modal_hold_settle(settings):.2f}")
            sp_ = modal_spent(settings)
            if sp_ >= MODAL_STOP:
                messagebox.showwarning("Modal", f"В этом месяце на Modal уже потрачено ≈${sp_:.2f} из бесплатных "
                                       f"${MODAL_FREE:.0f} — чтобы не платить, Modal до следующего месяца не "
                                       "запускается. Выберите «этот компьютер» или Google Colab.", parent=dlg)
                view.on_cancelled()
                return
            if sp_ >= MODAL_WARN and not messagebox.askyesno(
                    "Modal", f"В этом месяце потрачено ≈${sp_:.2f} из ${MODAL_FREE:.0f} бесплатных. Запустить ещё?",
                    parent=dlg):
                view.on_cancelled()
                return
            est_, own_ = modal_estimate(settings, gpu_, dur_)
            k_ = max(1.0, modal_factor(settings))
            cap_ = modal_run_cap(settings)
            if est_ * 1.5 > MODAL_RUN_CAP or est_ > cap_ * k_:
                big_ = modal_run_cap(settings, est_)
                lim_ = big_ * k_
                q_ = (f"Сэмпл {fmt_time(dur_)[:-3]}.\nОценка: ≈${est_:.2f}" + ("" if own_ else " (грубая)") +
                      f".\nНаибольшая сумма (предел этого запуска): ${lim_:.2f}, обычно ${MODAL_RUN_CAP:.0f}.\n"
                      f"До бесплатных ${MODAL_FREE:.0f} осталось ${max(0.0, MODAL_FREE - sp_):.2f}.\n\n" +
                      (f"Скорее всего, не хватит: на ${lim_:.2f} Modal остановится без ответа, а деньги уйдут. Лучше "
                       "сделать сэмпл короче или считать на этом компьютере.\n\nВсё равно запустить?"
                       if est_ > lim_ else
                       f"Если расход дойдёт до ${lim_:.2f}, Modal остановится без ответа.\n\nЗапустить с этим пределом?"))
                if messagebox.askyesno("Modal", q_, parent=dlg, default="no") is not True:
                    view.on_cancelled()
                    return
                cap_ = big_
            view.log(f"  Modal: оценка ≈${est_:.2f} ({'по прошлым запускам' if own_ else 'грубая, своих замеров ещё нет'}); "
                     f"предел этого запуска ${cap_ * k_:.2f}")
            d_ = tk.Toplevel(dlg)
            d_.title("Расчёт в Modal")
            d_.configure(bg=CARD)
            d_.transient(dlg)
            f_ = ttk.Frame(d_, style="Card.TFrame", padding=sp(16))
            f_.pack(fill="both", expand=True)
            ttk.Label(f_, text=f"ИИ сэмпла в Modal: {gpu_} ×{n_}", style="H.TLabel").pack(anchor="w")
            st_v = tk.StringVar(value="Подготовка…")
            ttk.Label(f_, textvariable=st_v, wraplength=sp(620), justify="left").pack(anchor="w", pady=(sp(8), 0))
            bar_ = ttk.Progressbar(f_, mode="indeterminate")
            bar_.pack(fill="x", pady=(sp(8), 0))
            bar_.start(60)
            bb_ = ttk.Frame(f_, style="Card.TFrame")
            bb_.pack(fill="x", pady=(sp(12), 0))
            M = {"p": None, "end": False, "t0": None, "cost": None, "ans": None, "zip": None, "script": None,
                 "hold": 0.0}
            mq = queue.Queue()
            st2.set("Modal")
            view.log(f"=== ИИ сэмпла — в Modal ({gpu_} ×{n_}); в этом месяце потрачено ≈${sp_:.2f} ===")

            def tidy():
                part_ = os.path.join(os.path.dirname(cfg["work"]), "modal_otvet.part")
                for p_ in (M["zip"], M["script"], M["ans"], part_):
                    try:
                        if p_:
                            os.remove(p_)
                    except Exception:
                        pass

            def hold_():
                if M["t0"] is None or time.time() - M["hold"] < 30:
                    return
                M["hold"] = time.time()
                w__ = time.time() - M["t0"] + 120
                modal_hold(settings, min(cap_, modal_cost_max(gpu_, n_, w__) if M.get("remote") else
                                         modal_cost(gpu_, 0.0, w__)))

            def tally():
                if M["t0"] is None:
                    return
                wall_ = time.time() - M["t0"]
                c_ = M["cost"]
                if c_:
                    raw_ = modal_cost(gpu_, c_[0], c_[1], c_[2])
                elif M.get("remote"):
                    raw_ = min(cap_, modal_cost_max(gpu_, n_, wall_))
                else:
                    raw_ = 0.0
                M["t0"] = None
                usd_ = modal_add_spent(settings, raw_, guess=not c_)
                if c_ and M.get("good"):
                    modal_rate_add(settings, gpu_, raw_, dur_)
                det_ = (f" (видеокарты {c_[3]:.0f} с работы, {c_[0]:.0f} с с запуском и простоем, контейнеров "
                        f"{c_[4]:.0f}; подготовка {c_[2]:.0f} с)" if c_ and len(c_) > 4 else
                        "" if c_ else " (верхняя оценка — расход не пришёл)" if M.get("remote") else
                        " — до Modal задание не дошло")
                view.log(f"  Modal: этот запуск ≈${usd_:.2f}{det_}; за месяц ≈${modal_spent(settings):.2f} из "
                         f"${MODAL_FREE:.0f}" + (f" (поправка по сайту ×{modal_factor(settings):.2f})"
                                                if modal_factor(settings) != 1.0 else ""))

            def close_():
                if M["end"]:
                    return
                M["end"] = True
                try:
                    bar_.stop()
                    d_.destroy()
                except Exception:
                    pass

            def cancel_():
                modal_kill(M["p"])
                tally()
                tidy()
                close_()
                view.log("Сэмпл остановлен: Modal отменён («Продолжить» досчитает его здесь)")
                act_log("сэмпл", "Modal: отмена")
                st2.set("Остановлено")
                view.on_cancelled()
            Btn(bb_, text="Отмена", command=cancel_).pack(side="right")
            d_.protocol("WM_DELETE_WINDOW", cancel_)

            def stop_(wait=0):
                if not M["end"]:
                    cancel_()
                if wait and M["p"] is not None:
                    try:
                        M["p"].wait(timeout=wait)
                    except Exception:
                        try:
                            M["p"].kill()
                        except Exception:
                            pass
            S["cloud"] = {"busy": lambda: not M["end"], "stop": stop_}

            def w_():
                try:
                    lg = lambda t__: mq.put(("log", t__))
                    if not (modal_python() and modal_cli()):
                        mq.put(("st", "Установка клиента Modal (один раз)…"))
                        modal_install(lg)
                    if not modal_logged_in():
                        mq.put(("st", "Войдите в Modal в открывшемся браузере (один раз)…"))
                        lp_ = modal_login_start(lg)
                        M["p"] = lp_
                        lp_.wait(timeout=900)
                        if not modal_logged_in():
                            raise RuntimeError("вход в Modal не выполнен")
                    if M["end"]:
                        return
                    mq.put(("st", "Подготовка архива задания…"))
                    out_ = os.path.dirname(cfg["work"])
                    if cloud_kept(cfg, out_, lg):
                        mq.put(("ok",))
                        return
                    room_, free_ = cloud_room(dur_), shutil.disk_usage(out_).free
                    if free_ < room_:
                        raise RuntimeError(f"мало места для ответа Modal: нужно около {fmt_size(room_)}, свободно "
                                           f"{fmt_size(free_)} ({out_})")
                    zp_, _ = colab_prepare(cfg, cfg["tools"], out_, lambda f, t="": None, lg, place="Modal")
                    M["zip"] = zp_
                    mb_ = os.path.getsize(zp_) / 2 ** 20
                    if mb_ > MODAL_MAX_ZIP_MB:
                        raise RuntimeError(f"Архив задания — {mb_:.0f} МБ, а больше {MODAL_MAX_ZIP_MB} МБ клиенту Modal "
                                           "не передать. В архиве только звук, но TrueHD Atmos тяжёлый (около 46 МБ "
                                           "в минуту): сделайте сэмпл короче — примерно до 7–8 минут. Если в журнале "
                                           "выше есть ошибка копии без видео — причина в ней.")
                    M["script"] = modal_script_write(os.path.join(out_, "modal_job.py"), gpu_, n_,
                                                     cap_)
                    if M["end"]:
                        tidy()
                        return
                    mq.put(("st", f"Работает в Modal ({gpu_} ×{n_}). Первый запуск дольше: Modal собирает образ с "
                                  "PyTorch и Kim (5–15 мин), дальше он берётся готовым."))
                    M["t0"] = time.time()
                    p_ = subprocess.Popen([modal_python(), "-u", M["script"], zp_, out_], stdout=subprocess.PIPE,
                                          stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                                          env=modal_env(), cwd=out_, creationflags=NOWIN)
                    M["p"] = p_
                    if M["end"]:
                        modal_kill(p_)
                    for ln_ in p_.stdout:
                        ln_ = ln_.rstrip()
                        if "Created objects" in ln_ or re.match(r"^\[\d\d:\d\d:\d\d\]", ln_):
                            M["remote"] = True
                        if ln_.startswith(MODAL_COST_TAG):
                            try:
                                v_ = [float(x_) for x_ in ln_.split()[2:]]
                                M["cost"] = tuple(v_ + [0.0] * (5 - len(v_)))[:5] if len(v_) < 5 else tuple(v_[:5])
                            except Exception:
                                pass
                        elif ln_.startswith(MODAL_DL_TAG):
                            mq.put(("st", f"Облако закончило — загрузка ответа: {ln_.split()[-1]} МБ…"))
                        elif ln_.startswith(MODAL_ANSWER_TAG):
                            M["ans"] = ln_[len(MODAL_ANSWER_TAG):].strip()
                        elif ln_.strip() and not re.match(r"^[\s⠀-⣿|/\\-]*$", ln_):
                            mq.put(("log", "  " + ln_[:400]))
                    code_ = p_.wait()
                    if M["end"]:
                        tidy()
                        return
                    M["good"] = code_ == 0 and bool(M["ans"])
                    mq.put(("tally",))
                    if code_ != 0 or not M["ans"] or not os.path.isfile(M["ans"]):
                        raise RuntimeError(f"Modal завершился с ошибкой (код {code_}) — подробности в журнале" +
                                           (": клиент Modal остановила система — скорее всего, не хватило памяти"
                                            if code_ in (-9, -15) else ""))
                    mq.put(("st", "Ответ получен. Обработка разметки…"))
                    cloud_keep(M["ans"], cfg, out_)
                    M["ans"] = None
                    if not cloud_kept(cfg, out_, lg):
                        raise RuntimeError("ответ Modal негоден — причина в журнале")
                    mq.put(("ok",))
                except Exception as ex:
                    if M["end"]:
                        tidy()
                    mq.put(("tally",))
                    mq.put(("err", str(ex)))
            threading.Thread(target=w_, daemon=True).start()

            def poll_():
                if M["end"]:
                    return
                try:
                    while True:
                        m = mq.get_nowait()
                        if m[0] == "log":
                            view.log(m[1])
                        elif m[0] == "st":
                            st_v.set(m[1])
                        elif m[0] == "tally":
                            tally()
                        elif m[0] == "ok":
                            tidy()
                            view.log("=== Разметка ИИ из Modal на месте — сэмпл продолжается здесь ===")
                            close_()
                            run_local(cfg)
                            return
                        elif m[0] == "err":
                            tidy()
                            view.log("✗ Modal: " + m[1])
                            close_()
                            st2.set("Ошибка")
                            view.on_cancelled()
                            messagebox.showerror("Modal", m[1][-800:] + ("" if "Ответ сохранён" in m[1] else
                                                                         "\n\n«Продолжить» досчитает сэмпл здесь."),
                                                 parent=dlg)
                            return
                except queue.Empty:
                    pass
                if M["t0"]:
                    hold_()
                    st_v.set(st_v.get().split(" — идёт ")[0] + f" — идёт {fmt_dur_short(time.time() - M['t0'])}")
                d_.after(500, poll_)
            d_.after(300, poll_)
            d_.update_idletasks()
            try:
                d_.geometry(f"+{dlg.winfo_rootx() + uipx(160)}+{dlg.winfo_rooty() + uipx(140)}")
            except Exception:
                pass

        def run_local(cfg):
            p_ = Pipeline(cfg, q2)
            S["pipe"] = p_
            view.pipe = p_
            p_.start()

        def colab_window(cfg):
            d_ = tk.Toplevel(dlg)
            d_.title("Расчёт в Google Colab")
            d_.configure(bg=CARD)
            d_.transient(dlg)
            f_ = ttk.Frame(d_, style="Card.TFrame", padding=sp(16))
            f_.pack(fill="both", expand=True)
            ttk.Label(f_, text="ИИ сэмпла на видеокарте Google Colab", style="H.TLabel").pack(anchor="w")
            url_ = colab_notebook_url(settings)
            own_ = url_ != COLAB_HOME
            steps_ = ("1. В браузере откроется Google Colab — войдите в Google, если попросит.\n" +
                      ("2. Нажмите ▶ у ячейки (на вопрос о блокноте — «Всё равно запустить»).\n" if own_ else
                       "2. «Файл» → «Загрузить блокнот» → AtmosDub_Colab.ipynb (папка с ним откроется), затем ▶.\n") +
                      "3. «Выбрать файлы» → архив AtmosDub_Colab_….zip (путь к нему скопирован: Ctrl+V в окне "
                      "выбора).\n4. Ждите: ответ скачается сам, программа найдёт его и продолжит сэмпл здесь.")
            ttk.Label(f_, text=steps_, style="Muted.TLabel", wraplength=sp(640), justify="left").pack(anchor="w",
                                                                                                 pady=(sp(4), sp(8)))
            st_v = tk.StringVar(value="Подготовка архива для Google Colab…")
            ttk.Label(f_, textvariable=st_v, wraplength=sp(640), justify="left").pack(anchor="w")
            bar_ = ttk.Progressbar(f_, maximum=1000)
            bar_.pack(fill="x", pady=(sp(8), 0))
            bb_ = ttk.Frame(f_, style="Card.TFrame")
            bb_.pack(fill="x", pady=(sp(12), 0))
            C = {"zip": None, "id": None, "t0": None, "busy": True, "end": False, "seen": 0.0, "dirs": []}
            cq = queue.Queue()
            st2.set("Google Colab")
            view.log("=== ИИ сэмпла — в Google Colab ===")

            def open_colab():
                open_system(url_)
                if C["zip"]:
                    try:
                        d_.clipboard_clear()
                        d_.clipboard_append(C["zip"])
                    except Exception:
                        pass
                    if not own_:
                        open_folder(os.path.dirname(C["zip"]))
                act_log("сэмпл", "Colab: открыт " + url_)

            def take(p_):
                if C["busy"]:
                    return
                C["busy"] = True
                st_v.set("Ответ получен. Обработка разметки…")
                act_log("сэмпл", "Colab: ответ " + p_)

                def w_():
                    try:
                        colab_import(p_, cfg, lambda t_: cq.put(("log", t_)))
                        cq.put(("imported", p_))
                    except Exception as ex:
                        cq.put(("bad", str(ex)))
                threading.Thread(target=w_, daemon=True).start()

            def pick_answer():
                p_ = filedialog.askopenfilename(parent=d_, title="Ответ Google Colab",
                                                initialdir=(C["dirs"] or [os.path.expanduser("~")])[0],
                                                filetypes=[("Ответ Colab", "AtmosDub_Colab_otvet_*.zip"),
                                                           ("ZIP", "*.zip")])
                if p_:
                    take(p_)

            def close_():
                if C["end"]:
                    return
                C["end"] = True
                try:
                    bar_.stop()
                    d_.destroy()
                except Exception:
                    pass

            def here_():
                close_()
                view.log("ИИ сэмпла считается здесь, без Colab")
                act_log("сэмпл", "Colab: «Считать здесь»")
                run_local(cfg)

            def cancel_():
                close_()
                view.log("Сэмпл остановлен: ответ из Google Colab не дождались («Продолжить» досчитает его здесь)")
                act_log("сэмпл", "Colab: отмена")
                st2.set("Остановлено")
                view.on_cancelled()
            b_open = tip(Btn(bb_, text="Открыть Colab", style="Accent.TButton", command=open_colab, state="disabled"),
                         "Открыть блокнот Google Colab ещё раз и скопировать путь к архиву.")
            b_open.pack(side="left")
            b_show = tip(Btn(bb_, text="Показать архив", command=lambda: C["zip"] and open_folder(
                os.path.dirname(C["zip"])), state="disabled"), "Открыть папку с архивом для Colab.")
            b_show.pack(side="left", padx=sp(8))
            b_pick = tip(Btn(bb_, text="Указать ответ…", command=pick_answer, state="disabled"),
                         "Если ответ Colab скачался не в «Загрузки» — выбрать его вручную.")
            b_pick.pack(side="left")
            Btn(bb_, text="Отмена", command=cancel_).pack(side="right")
            tip(Btn(bb_, text="Считать здесь", command=here_),
                "Не ждать Colab: разметку ИИ посчитает этот компьютер (долго на слабой видеокарте).").pack(side="right",
                                                                                                           padx=sp(8))
            d_.protocol("WM_DELETE_WINDOW", cancel_)
            S["cloud"] = {"busy": lambda: not C["end"], "stop": lambda wait=0: C["end"] or cancel_()}

            def prep_():
                try:
                    zp_, jid_ = colab_prepare(cfg, cfg["tools"], os.path.dirname(cfg["work"]),
                                              lambda f, t="": cq.put(("prog", f, t)), lambda t_: cq.put(("log", t_)))
                    cq.put(("ready", zp_, jid_, colab_download_dirs([os.path.dirname(zp_)])))
                except Exception as ex:
                    cq.put(("prep_err", str(ex)))
            threading.Thread(target=prep_, daemon=True).start()

            def poll_():
                if C["end"]:
                    return
                try:
                    while True:
                        m = cq.get_nowait()
                        if m[0] == "log":
                            view.log(m[1])
                        elif m[0] == "prog":
                            bar_["value"] = int(max(0.0, min(1.0, m[1])) * 1000)
                            st_v.set(f"Подготовка архива для Google Colab: {m[2]}…")
                        elif m[0] == "ready":
                            C.update(zip=m[1], id=m[2], dirs=m[3], t0=time.time(), busy=False)
                            bar_.configure(mode="indeterminate")
                            bar_.start(60)
                            for b_ in (b_open, b_show, b_pick):
                                b_.configure(state="normal")
                            st_v.set("Архив готов: " + m[1])
                            open_colab()
                        elif m[0] == "prep_err":
                            view.log("✗ Colab: архив не собрался — " + m[1])
                            messagebox.showerror("Google Colab", "Архив для Colab не собрался:\n" + m[1][-800:],
                                                 parent=d_)
                            cancel_()
                            return
                        elif m[0] == "imported":
                            view.log("=== Разметка ИИ из Colab на месте — сэмпл продолжается здесь ===")
                            close_()
                            run_local(cfg)
                            return
                        elif m[0] == "bad":
                            C["busy"] = False
                            C["seen"] = time.time() + 60
                            view.log("✗ Ответ Colab не подошёл: " + m[1])
                            st_v.set("Ответ Colab не подошёл: " + m[1])
                except queue.Empty:
                    pass
                if C["id"] and not C["busy"] and time.time() - C["seen"] > 3:
                    C["seen"] = time.time()
                    p_ = colab_find_answer(C["id"], C["dirs"])
                    if p_:
                        take(p_)
                    else:
                        st_v.set(f"Ожидание ответа из Colab — {fmt_dur_short(time.time() - C['t0'])}.\nАрхив задания: "
                                 f"{C['zip']}")
                d_.after(500, poll_)
            d_.after(300, poll_)
            d_.update_idletasks()
            try:
                d_.geometry(f"+{dlg.winfo_rootx() + uipx(160)}+{dlg.winfo_rooty() + uipx(140)}")
            except Exception:
                pass

        def poll2():
            if not dlg.winfo_exists():
                return
            try:
                while True:
                    m = q2.get_nowait()
                    if m[0] in ("bm_prog", "bm_part", "bm_done") and m[2] != BM[m[1]]["gen"]:
                        continue
                    if m[0] in ("bm_prog", "bm_part", "bm_done"):
                        M = BM[m[1]]
                        shown = m[1] == S.get("bm_mode")
                    if m[0] == "bm_prog":
                        M["pct"] = max(M["pct"], m[3])
                        if shown and S.get("bm_running") == m[1] and not S["bm_stop"].is_set():
                            bm_bar["value"] = int(M["pct"] * 1000)
                            bm_v.set(f"Поиск… {M['pct'] * 100:.0f}\u00a0%" + (" — пока лучшие из просмотренного, "
                                                                           "список уточняется" if M["moments"] else ""))
                    elif m[0] == "bm_part":
                        new_ = [x for x in m[3] if not any(abs(x[0] - r_) < 45 for r_ in M["removed"])]
                        if [x[0] for x in new_] != [x[0] for x in M["moments"]] or not M["moments"]:
                            M["moments"] = new_
                            if shown:
                                S["moments"] = new_
                                show_cards(keep=sel_card["t"])
                    elif m[0] == "bm_done":
                        _, mode_, _, res_, err_, stopped_ = m
                        if S.get("bm_running") == mode_:
                            S["bm_running"] = None; S["bm_run"] = None
                        if res_ is not None:
                            M["moments"] = [x for x in res_ if not any(abs(x[0] - r_) < 45 for r_ in M["removed"])]
                        M["err"] = err_
                        M["done"] = not err_ and not stopped_
                        if M["done"]:
                            M["pct"] = 1.0
                        if shown:
                            S["moments"] = M["moments"]
                            show_cards(keep=sel_card["t"])
                        bm_show_state()
                    elif m[0] == "cut_done":
                        start_pipeline(*m[1:])
                    elif m[0] == "ao_done":
                        _, res_, err_, probs_ = m
                        b_make.configure(state="normal"); b_stop.configure(state="disabled")
                        st2.set("Готово" if res_ else ("Остановлено" if err_ == "остановлено" else "Ошибка"))
                        if maybe_shutdown(s_shut, dlg):
                            pass
                        elif res_:
                            view.log(f"=== Звук готов: {res_} ===")
                            note_ = ("\n\nЗамечания сэмпла:\n• " + "\n• ".join(probs_)) if probs_ else ""
                            if messagebox.askyesno("Только звук", f"Объединение готово:\n{res_}{note_}\n\n"
                                                   "Открыть папку?", parent=dlg):
                                open_folder(res_)
                        elif err_ != "остановлено":
                            view.log("✗ " + err_)
                            messagebox.showerror("Только звук", "Сэмпл собран, но звук достать не удалось:\n" +
                                                 err_[-1500:], parent=dlg)
                    elif m[0] == "splice_done":
                        _, ok_, dst_, probs_, err_ = m
                        if ok_:
                            view.log(f"=== Готово: {dst_} ===")
                            st2.set("Готово")
                            finished(dst_, probs_, trimmed=True)
                        else:
                            view.log("✗ Обрезка запаса не удалась: " + err_)
                            failed("Сэмпл собран с запасом, но обрезать его не удалось:\n" + err_)
                    elif m[0] == "single_done":
                        st2.set("Готово" if m[1] else "Ошибка")
                        view.allbar["value"] = 1000 if m[1] else 0
                        view.all_v.set("100 %" if m[1] else "")
                        if m[1]:
                            view.log(f"=== Готово: {m[2]} ===")
                            if getattr(view, "run_t0", None):
                                view.log(f"Всего заняло: {fmt_dur_short(time.time() - view.run_t0)}")
                            finished(m[2], [])
                        else:
                            view.log(m[3]); failed("Не удалось вырезать отрезок:\n" + m[3])
                    else:
                        view.handle(m)
                        if m[0] == "dme" and not (len(m) > 3 and m[3]):
                            messagebox.showinfo("Кодирование Atmos", "Закодируйте мастер сэмпла в Dolby Media Encoder "
                                                "по шпаргалке на вкладке «Кодирование Atmos».", parent=dlg)
            except queue.Empty:
                pass
            try:
                st_m = str(b_make.cget("state"))
                if str(b_splice.cget("state")) != st_m:
                    b_splice.configure(state=st_m)
            except Exception:
                pass
            if not S["drag"]:
                t_ = now()
                if t_ is not None:
                    pos_v.set(fmt_ms(t_) + " / " + fmt_time(dur)[:-3])
                    draw_tl(t_)
            try:
                aid_ = pl.get("aid")
                aid_ = int(aid_) if aid_ not in (None, False, "no") else None
            except Exception:
                aid_ = None
            for k_, b_ in sp_.get("btn", {}).items():
                t__ = spair.get(k_)
                on_ = bool(t__ and aid_ is not None and audio_order(info, t__["index"]) == aid_)
                if S.setdefault("play_hl", {}).get(k_) != on_:
                    S["play_hl"][k_] = on_
                    b_.select(on_)
            dlg.after(300, poll2)
        dlg.after(500, poll2)

        def same():
            plan = S.get("plan")
            if not plan:
                return
            pair.set(1, None); pair.set_label(0, plan["en_label"]); pair.set_label(1, plan["ru_label"])
            add_en_var.set(plan["add_en"]); add_ru_var.set(plan["add_ru"]); plus_var.set(plan["plus"])
            for v_, k_ in ((aiecho_var, "ai_echo"), (aicen_var, "ai_center")):
                if k_ in plan:
                    v_.set(plan[k_])
            if aicen_var.get():
                aiecho_var.set(False)
            refresh_start()
            root.lift()
            start()
        b_same.configure(command=same)

        def sample_busy():
            return bool(S["pipe"] and S["pipe"].is_alive()) or bool(S.get("cloud") and S["cloud"]["busy"]())

        def sample_stop(wait=0):
            if S["pipe"] and S["pipe"].is_alive():
                S["pipe"].runner.kill()
            if S.get("cloud"):
                S["cloud"]["stop"](wait)
        state["sample_busy"], state["sample_stop"] = sample_busy, sample_stop

        def close():
            running = sample_busy()
            if not ask_close(dlg, "close_ask_off_sample", "Закрыть окно сэмпла?", running,
                             "Закрыть окно сэмпла?",
                             "Обработка сэмпла ещё идёт. Остановить её и закрыть окно?"):
                return
            if running:
                sample_stop()
            if S.get("bm_run"):
                S["bm_run"].cancel.set()
            pl.close(); dlg.destroy()
        dlg.protocol("WM_DELETE_WINDOW", close)
