    def ui_tip_as(w_, old):
        try:
            new_ = str(w_.cget("text")).replace("\n", " ")
        except Exception:
            new_ = ""
        try:
            tbl_ = BTN_TIPS if isinstance(w_, Btn) else CHECK_TIPS
            for lb_ in (old, new_):
                for k_, v_ in tbl_:
                    if lb_ and lb_.startswith(k_):
                        w_._tip = v_
                        return w_
        except Exception:
            pass
        return w_

    def ui_wrap_by_width(lbl_, pad=None):
        p_ = sp(4) if pad is None else pad

        def conf_(e):
            try:
                w_ = max(sp(120), int(e.width) - p_)
                if abs(int(float(str(lbl_.cget("wraplength") or 0))) - w_) > 2:
                    lbl_.configure(wraplength=w_)
            except Exception:
                pass
        lbl_.bind("<Configure>", conf_, add="+")
        return lbl_

    def ui_split_key(key):
        def save_(s_):
            try:
                if s_.frac is None:
                    settings.pop(key, None)
                else:
                    settings[key] = round(s_.frac, 4)
                save_settings(settings)
            except Exception:
                pass
        return save_

    def ui_geo_center(par_, w_, h_):
        try:
            X0, Y0, SW, SH = screen_of(par_ or root)
            cw_, ch_ = min(w_, SW - uipx(8)), min(h_, SH - uipx(UI_PAD_H))
            return f"{w_}x{h_}+{X0 + max(0, (SW - cw_) // 2)}+{Y0 + max(0, (SH - uipx(UI_PAD_H) - ch_) // 2)}"
        except Exception:
            return f"{w_}x{h_}"

    def ui_menu_pal(m_):
        try:
            m_.configure(bg=PANEL, fg=TXT, activebackground=ACC, activeforeground="white",
                         disabledforeground=PAL["DIS"], font="AD.Body", bd=1, relief="solid")
        except Exception:
            pass
        return m_

    def ui_plan_scroll_styles(w_, trough):
        try:
            st_ = ttk.Style(w_)
            grip_ = "#55555c"
            for o_, sx_ in (("Horizontal", "ew"), ("Vertical", "ns")):
                nm_ = f"Plan.{o_}.TScrollbar"
                st_.layout(nm_, [(f"{o_}.Scrollbar.trough", {"sticky": sx_, "children": [
                    (f"{o_}.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})]})])
                st_.configure(nm_, arrowsize=sp(UI_SB_THIN), width=sp(UI_SB_THIN), gripcount=0, background=grip_,
                              lightcolor=grip_, darkcolor=grip_, bordercolor=trough, troughcolor=trough)
                st_.map(nm_, background=[("pressed", ACC), ("active", ACC_H)],
                        lightcolor=[("pressed", ACC), ("active", ACC_H)], darkcolor=[("pressed", ACC), ("active", ACC_H)])
            return "Plan.Horizontal.TScrollbar", "Plan.Vertical.TScrollbar"
        except Exception:
            return "Horizontal.TScrollbar", "Vertical.TScrollbar"

    def ai_plan_dialog(data, ev, res, parent=None):
        lanes, act, uns = data["lanes"], data["act"], data["uns"]
        SEG_LUA = (
            'local a = tonumber(mp.get_opt("seg-a") or "")\n'
            'local b = tonumber(mp.get_opt("seg-b") or "")\n'
            'if a and b then\n'
            '  mp.observe_property("time-pos", "number", function(_, t)\n'
            '    if t and t >= b then\n'
            '      mp.set_property_bool("pause", true)\n'
            '      mp.commandv("seek", tostring(a), "absolute", "exact")\n'
            '      mp.osd_message("Кусок кончился — ▶ ещё раз", 2)\n'
            '    end\n'
            '  end)\n'
            'end\n')
        def back_(fn):
            def run_():
                try:
                    if not dlg.winfo_exists():
                        return
                except Exception:
                    return
                fn()
            dlg.after(0, run_)
        act0 = data.get("act0", act)
        edits = [dict(x_) for x_ in (data.get("edits") or []) if not ai_edit_dead(x_)]
        ACT = {"a": act}
        mp_ = os.path.join(data["work"], "ai_map.npz")
        gain0 = float(data.get("gain", 0.0) or 0.0)
        FCD = {"tot": {}, "d": None, "med": {}, "g": None}
        nb = act.shape[1]
        dur = nb * 0.5
        NL = len(lanes)
        names = {"C": "Центр", "FL": "Фронт лев.", "FR": "Фронт пр.", "SL": "Бок лев.", "SR": "Бок пр."}
        COL = {0: "#3a3a40", 1: "#22c55e", 2: "#3b82f6"}
        ORC, EDC, MBG = "#fb923c", "#fafafa", "#18181b"
        ACTN = {0: "оригинал", 1: "замена речи", 2: "из озвучки целиком"}
        spots = ai_spots_norm(data.get("spots"))
        qsrc, qsp = qa_listen_load(data["work"])
        QAC = "#a855f7"

        def rgb(h_):
            h_ = h_.lstrip("#")
            return np.array([int(h_[i:i + 2], 16) for i in (0, 2, 4)], np.uint8)

        PK = max(0.5, sp(1000) / 1000.0)

        def px(n):
            return max(1, int(round(n * PK)))
        dlg = tk.Toplevel(parent or root)
        dlg.title("План ИИ")
        dlg.configure(bg=BG)
        try:
            _sw, _sh = screen_of(parent or root)[2:]
        except Exception:
            _sw, _sh = dlg.winfo_screenwidth(), dlg.winfo_screenheight()
        dlg.geometry(ui_geo_center(parent or root, min(uipx(1200), _sw - 8),
                                   min(uipx(820 if spots else 660), _sh - UI_PAD_H)))
        dlg.minsize(min(uipx(760), _sw - 8), min(uipx(520), _sh - UI_PAD_H))
        dlg.resizable(True, True)
        dlg.after(150, lambda: (dlg.lift(), dlg.focus_force()))
        bot = ttk.Frame(dlg, style="Head.TFrame", padding=(sp(16), sp(8)))
        bot.pack(side="bottom", fill="x")
        bot.columnconfigure(0, weight=1)
        bb_l = flow_row(bot, style="Head.TFrame", gap=sp(8), rowgap=sp(4))
        bb_l.grid(row=1, column=0, sticky="ew")
        bb = ttk.Frame(bot, style="Head.TFrame")
        bb.grid(row=1, column=1, sticky="se", padx=(sp(16), 0))
        fr = ttk.Frame(dlg, style="Card.TFrame", padding=(sp(16), sp(12), sp(16), sp(8)))
        fr.pack(fill="both", expand=True)
        ttk.Label(fr, text="Что будет с речью в каждом месте", style="H1.TLabel").pack(anchor="w")
        ui_wrap_by_width(ttk.Label(fr, text="Выделите фрагмент, протянув мышью по дорожке, и нажмите правую кнопку — "
                                            "откроется меню действий. Колесо мыши — масштаб, Shift + колесо — прокрутка.",
                                   style="Muted.TLabel", wraplength=sp(900), justify="left")).pack(
            anchor="w", fill="x", pady=(sp(4), 0))
        C0 = lanes.index("C") if "C" in lanes else None

        def legend_build(par_):
            ttk.Label(par_, text="Обозначения", style="Field.TLabel").pack(anchor="w", pady=(sp(12), 0))
            leg = flow_row(par_, gap=sp(12), rowgap=sp(4))
            leg.pack(fill="x", pady=(sp(4), sp(4)))

            def leg_item(sw_, t_, fg_=None):
                leg.add(sw_)
                leg.add(tk.Label(leg, text=t_, bg=PANEL, fg=fg_ or TXT, font="AD.Small"), gap=sp(4), keep=True)
            for i_, (c_, t_) in enumerate(((COL[0], "оригинал"), (COL[1], "замена речи (английская → русская)"),
                           (COL[2], "из озвучки целиком"), (ORC, f"голос тонет / торчит (не как в озвучке, > {AI_FC_DB:g} дБ)"),
                           (EDC, "ваша правка"), ("#93c5fd", "английская речь (верх полосы)"),
                           ("#fbbf24", "русская речь (низ полосы)"), ("#f87171", "красная черта — голос в громком звуке"),
                           ("#f472b6", "английское слово длиннее русского (щёлкнуть — растянуть)"))
                           + (((QAC, "английский по прошлой проверке"),) if qsp else ())):
                leg_item(tk.Frame(leg, bg=c_, width=sp(16), height=sp(11)), t_)
            if C0 is not None and len(lanes) > 1:
                _hw, _hh = sp(16), sp(11)
                hc_ = tk.Canvas(leg, width=_hw, height=_hh, bg=COL[0], highlightthickness=0)
                for i_ in range(-_hh, _hw, px(5)):
                    hc_.create_line(i_, _hh, i_ + _hh, 0, fill=COL[1], width=px(2))
                leg_item(hc_, "эхо центра (меняется вместе с центром)")
            leg.add(tk.Label(leg, text="сравнение: голубое — оригинал, зелёное — без русского, оранжевое — как будет",
                             bg=PANEL, fg=MUT, font="AD.Small"))
        fc_v = tk.StringVar()

        def fc_update():
            try:
                G_ = ai_edits_gain(lanes, nb, edits)
                FCD["tot"], FCD["d"], FCD["med"] = ai_forecast(mp_, lanes, ACT["a"], G_, gain0)
                FCD["g"] = G_
                fc_v.set("Прогноз — громкость против оригинала: " + ", ".join(
                    f"{names.get(g, g)} {FCD['tot'][g]:+.1f}" for g in lanes) + " дБ.   Голос тонет / торчит: "
                    + ", ".join(f"{names.get(g, g)} {np.sum(FCD['d'][j_] < -AI_FC_DB) / 2:.0f} / "
                                f"{np.sum(FCD['d'][j_] > AI_FC_DB) / 2:.0f} с" for j_, g in enumerate(lanes)))
            except Exception as ex:
                FCD["d"] = None
                fc_v.set(f"Прогноз по карте не удался: {ex}")

        LY = AI_PLAN_LAYERS
        LY.setdefault("cmp", True)
        LW, RH = sp(92), px(30)
        try:
            _fl = ui_named_font("AD.Small", dlg)
            LW = min(sp(150), max(sp(92), max(_fl.measure(names.get(g_, g_)) for g_ in lanes) + sp(14),
                                  ui_named_font("AD.H2", dlg).measure("Каналы и объекты ▾") + sp(10)))
        except Exception:
            LW = sp(92)
        TOP = px(24)
        H = TOP + RH * NL + px(4)
        OHD = px(20)
        OBJ = {"rh": px(15), "rh0": px(15), "open": False, "names": None, "db": None, "busy": False, "err": None, "q": None, "pct": 0.0}

        ZM = {"L": [1.0] * NL, "O": {}, "C": {}, "gL": 1.0, "gO": 1.0, "gC": 1.0}
        GEO = {"ly": [], "lh": [], "oy": [], "oh": []}

        def geom():
            nonlocal H
            ly_, lh_, y_ = [], [], TOP
            for j_ in range(NL):
                h_ = max(px(14), int(RH * ZM["gL"] * ZM["L"][j_]))
                ly_.append(y_); lh_.append(h_); y_ += h_
            H = y_ + px(4)
            oy_, oh_ = [], []
            if OBJ["names"]:
                y_ = H + OHD
                for r_ in range(len(OBJ["names"])):
                    h_ = max(px(3), int(OBJ["rh"] * ZM["gO"] * ZM["O"].get(r_, 1.0)))
                    oy_.append(y_); oh_.append(h_); y_ += h_
            GEO.update(ly=ly_, lh=lh_, oy=oy_, oh=oh_)
        geom()

        def obj_h():
            if not OBJ["open"]:
                return 0
            return OHD + (sum(GEO["oh"]) if OBJ["names"] else OBJ["rh"])

        CMP_HD, CRH, CMP_MAX = px(20), px(46), 8
        CM = {"mode": "db", "n": 0, "lines": LY.setdefault("cmp_lines", ["o", "r"])}
        CMP_LN = (("o", "Оригинал (английская дорожка)", "#4fa3ff"),
                  ("c", "Без русского — английский вырезан", "#57d17a"),
                  ("r", "Как будет — с русским", "#ff9a3c"))

        def cmp_rows():
            if not LY.get("cmp", True) or not SEL["on"]:
                return []
            if SEL["lanes"] == [] and SEL.get("objs"):
                return [("o", int(k_)) for k_ in SEL["objs"]][:CMP_MAX]
            return [("L", g_) for g_ in (lanes if SEL["lanes"] is None else SEL["lanes"])][:CMP_MAX]

        def HH():
            r_ = cmp_rows()
            return H + obj_h()

        def in_cmp(y):
            return False

        def oname(k):
            nm_ = (OBJ["names"] or [])[k] if OBJ["names"] and k < len(OBJ["names"]) else f"канал {k + 1}"
            return nm_
        def plan_low_nat():
            try:
                return (info_l.winfo_reqheight() if PLW["info"] else 0) + area.winfo_reqheight() + sp(12)
            except Exception:
                return sp(200)

        def plan_pane_nat():
            try:
                room_ = psplit.total() - psplit.T
                need_ = map_p.winfo_reqheight()
                low_ = plan_low_nat()
                if room_ <= 1:
                    return None
                if need_ + low_ <= room_:
                    return room_ - low_
                return min(need_, int(room_ * 0.6))
            except Exception:
                return None
        PLW = {"info": False}
        def plan_map_min(cmp=True):
            try:
                return (TOP + min(NL, 4) * max(px(14), RH0) + px(4) + hs.winfo_reqheight()
                        + (CC["h"] if cmp and CC["shown"] else 0))
            except Exception:
                return px(170)

        def plan_low_min():
            try:
                return info_l.winfo_reqheight() + sp(48)
            except Exception:
                return sp(96)
        psplit = UiSplit(fr, "vertical", min_a=plan_map_min, min_b=plan_low_min, default=plan_pane_nat,
                         frac=pane_frac("plan_pane_v"), on_change=ui_split_key("plan_pane_v"), bg=PANEL)
        psplit.box.pack(fill="both", expand=True, pady=(sp(4), 0))
        map_p, low_p = psplit.a, psplit.b
        map_p.configure(style="Card.TFrame")
        low_p.configure(style="Card.TFrame")
        dlg._adub_splits = {"v": psplit}
        area = scroll_area(low_p, PANEL, padding=(0, sp(4), sp(4), sp(4)), on_req=lambda: psplit.refresh())
        mf = tk.Frame(map_p, bg=MBG)
        mf.pack(fill="both", expand=True)
        lc = tk.Canvas(mf, width=LW, height=H, bg=MBG, highlightthickness=0)
        lc.pack(side="left", fill="y")

        def lc_lanes():
            lc.delete("lanes")
            for j, g in enumerate(lanes):
                lc.create_text(px(6), GEO["ly"][j] + GEO["lh"][j] / 2 - 1, text=names.get(g, g), fill=TXT, anchor="w",
                               font="AD.Small", tags="lanes")
            lc.create_text(px(6), px(11), text="время ▸", fill=MUT, anchor="w", font="AD.Caption", tags="lanes")
        lc_lanes()
        cv = tk.Canvas(mf, height=H, bg=MBG, highlightthickness=0, cursor="crosshair", yscrollincrement=px(12))
        cv.pack(side="left", fill="both", expand=True)
        lc.configure(yscrollincrement=px(12))
        VS = {"shown": False}

        def yview_both(*a):
            cv.yview(*a)
            lc.yview_moveto(cv.yview()[0])

        SB_H, SB_V = ui_plan_scroll_styles(dlg, MBG)
        vs = ttk.Scrollbar(mf, orient="vertical", command=yview_both, style=SB_V)

        def ysc(f0, f1):
            f0, f1 = float(f0), float(f1)
            vs.set(f0, f1)
            try:
                lc.yview_moveto(f0)
            except Exception:
                pass
            need_ = not (f0 <= 0.0 and f1 >= 1.0)
            if need_ != VS["shown"]:
                VS["shown"] = need_
                if need_:
                    vs.pack(side="right", fill="y", before=cv)
                else:
                    vs.pack_forget()
        cv.configure(yscrollcommand=ysc)
        cf = tk.Frame(map_p, bg=MBG)
        lcc = tk.Canvas(cf, width=LW, height=1, bg=MBG, highlightthickness=0)
        lcc.pack(side="left", fill="y")
        cc = tk.Canvas(cf, height=1, bg=MBG, highlightthickness=0, cursor="arrow", yscrollincrement=px(12))
        cc.pack(side="left", fill="both", expand=True)
        lcc.configure(yscrollincrement=px(12))
        CVS = {"shown": False}

        def cmp_yview(*a):
            cc.yview(*a)
            lcc.yview_moveto(cc.yview()[0])
        vsc = ttk.Scrollbar(cf, orient="vertical", command=cmp_yview, style=SB_V)

        def cmp_ysc(f0, f1):
            f0, f1 = float(f0), float(f1)
            vsc.set(f0, f1)
            try:
                lcc.yview_moveto(f0)
            except Exception:
                pass
            need_ = not (f0 <= 0.0 and f1 >= 1.0)
            if need_ != CVS["shown"]:
                CVS["shown"] = need_
                if need_:
                    vsc.pack(side="right", fill="y", before=cc)
                else:
                    vsc.pack_forget()
        cc.configure(yscrollcommand=cmp_ysc)
        CC = {"img": None, "shown": False, "h": 0}
        hs = ttk.Scrollbar(map_p, orient="horizontal", command=lambda *a: (cv.xview(*a), later()), style=SB_H)
        hs.pack(side="bottom", fill="x", before=mf)
        V = {"z": 1.0, "img": None, "job": None, "ppm": True}
        Z = {"t": None}
        SEL = {"on": False, "lanes": None, "t0": 0.0, "t1": 0.0}
        DR = {"x": None, "t": 0.0, "y": 0, "drag": False}

        def W_():
            return max(px(200), int(max(px(200), cv.winfo_width()) * V["z"]))

        def x2t(x):
            return max(0.0, min(dur, x / W_() * dur))

        def t2x(t):
            return t / dur * W_()

        def y2lane(y):
            if y < TOP:
                return None
            for j_ in range(NL):
                if y < GEO["ly"][j_] + GEO["lh"][j_]:
                    return j_
            return NL - 1

        def edited_mask():
            m_ = np.zeros((NL, nb), bool)
            for e_ in edits:
                if e_.get("lane") in lanes:
                    i_, k_ = max(0, int(float(e_["t0"]) * 2)), min(nb, int(np.ceil(float(e_["t1"]) * 2)))
                    m_[lanes.index(e_["lane"])][i_:k_] = True
            return m_

        EM = {"m": edited_mask()}

        WE = {"coarse": {}, "fine": {}, "done": set(), "busy": False, "nf": int(dur * 50) + 1}
        try:
            with np.load(mp_) as _zm:
                for j_, g_ in enumerate(lanes):
                    WE["coarse"]["en" + g_] = 10 * np.log10(np.maximum(_zm["Es"][j_] / AI_BLK, 1e-14))
                    WE["coarse"]["ru" + g_] = 10 * np.log10(np.maximum(_zm["Ds"][j_] / AI_BLK, 1e-14))
        except Exception:
            pass
        try:
            RK = ai_risk_map(mp_, lanes)
            RKL = ai_risk_lanes(mp_)
        except Exception:
            RK = RKL = None

        def words_need(t0_, t1_):
            if WE["busy"] or t1_ - t0_ > 300:
                return
            L_ = BANDIT_CHUNK
            for ci_ in range(int(t0_ // L_), int(t1_ // L_) + 1):
                if ci_ in WE["done"]:
                    continue
                WE["busy"] = True

                def work_(ci_=ci_):
                    r_ = None
                    try:
                        r_ = ai_word_env(data["work"], data["tools"], lanes, ci_, int(dur * 48000))
                    except Exception:
                        r_ = None

                    def done__():
                        WE["busy"] = False
                        WE["done"].add(ci_)
                        if r_ is not None:
                            f0_, d_ = r_
                            for k_, v_ in d_.items():
                                if k_ not in WE["fine"]:
                                    WE["fine"][k_] = np.full(WE["nf"], np.nan, np.float32)
                                m_ = min(len(v_), WE["nf"] - f0_)
                                if m_ > 0:
                                    WE["fine"][k_][f0_:f0_ + m_] = v_[:m_]
                        later()
                    try:
                        back_(done__)
                    except Exception:
                        pass
                threading.Thread(target=work_, daemon=True).start()
                return

        def we_ingest(r_):
            if r_ is None:
                return
            f0_, d_ = r_
            for k_, v_ in d_.items():
                if k_ not in WE["fine"]:
                    WE["fine"][k_] = np.full(WE["nf"], np.nan, np.float32)
                m_ = min(len(v_), WE["nf"] - f0_)
                if m_ > 0:
                    WE["fine"][k_][f0_:f0_ + m_] = v_[:m_]

        LM = {"marks": [], "done": False, "alive": True}

        def len_scan():
            L_ = BANDIT_CHUNK
            nch_ = int(dur // L_) + 1
            for ci_ in range(nch_):
                if not LM["alive"]:
                    return
                try:
                    r_ = ai_word_env(data["work"], data["tools"], lanes, ci_, int(dur * 48000))
                except Exception:
                    r_ = None
                if r_ is None:
                    continue
                mk_ = ai_len_marks(r_[0], r_[1], lanes)
                wp_ = [(float(e_["t0"]), float(e_["t1"])) for e_ in list(edits) if e_.get("lane") == "warp"]
                mk_ = [m_ for m_ in mk_ if not any(m_[0] < b_ and m_[1] > a_ for a_, b_ in wp_)]

                def done__(r_=r_, mk_=mk_, ci_=ci_):
                    if ci_ not in WE["done"]:
                        we_ingest(r_); WE["done"].add(ci_)
                    LM["marks"].extend(mk_)
                    LM["marks"].sort()
                    later()
                    len_nav()
                try:
                    back_(done__)
                except Exception:
                    return
            LM["done"] = True
            try:
                back_(len_nav)
            except Exception:
                pass

        def len_nav():
            try:
                nav_counts()
                if nav_kind() == "len":
                    nav_refresh(True)
                    it_, i_ = NV["items"], NV["i"] + 1
                    if SEL["on"] and i_ < len(it_) and abs(it_[i_][1] - SEL["t0"]) < 0.01:
                        NV["i"] = i_
                        nav_n.set(f"{i_ + 1} из {len(it_)}")
            except Exception:
                pass
        threading.Thread(target=len_scan, daemon=True).start()
        dlg.bind("<Destroy>", lambda e: LM.update(alive=False) if e.widget is dlg else None, add="+")

        def word_col(key, cols, s_, e_, W):
            co_ = WE["coarse"].get(key)
            v_ = colmax(np.asarray(co_, np.float64), s_, e_) if co_ is not None else None
            fi_ = WE["fine"].get(key)
            if fi_ is not None and len(cols):
                t0c, t1c = cols / W * dur, (cols + 1) / W * dur
                if t1c[-1] - t0c[0] <= 300:
                    f0 = np.clip((t0c * 50).astype(int), 0, WE["nf"] - 1)
                    f1 = np.clip(np.maximum(f0 + 1, (t1c * 50).astype(int)), 1, WE["nf"])
                    seg = fi_[f0[0]:f1[-1]]
                    if len(seg) and not np.all(np.isnan(seg)):
                        segf = np.where(np.isnan(seg), -200.0, seg)
                        fv = np.maximum.reduceat(segf, np.minimum(f0 - f0[0], len(segf) - 1))
                        v_ = np.where(fv > -199, fv, v_ if v_ is not None else -120.0)
            return v_

        def draw_wave(img, v_, ya, yb, col, up):
            hh2_ = yb - ya
            if hh2_ <= 0 or v_ is None:
                return
            hp_ = np.clip((np.asarray(v_, np.float64) + 60.0) / 45.0, 0, 1) * hh2_
            ys_ = np.arange(hh2_)[:, None]
            mk_ = (ys_ >= (hh2_ - hp_)[None, :]) if up else (ys_ < hp_[None, :])
            band_ = img[ya:yb].astype(np.float32)
            c_ = rgb(col).astype(np.float32)
            band_[mk_] = band_[mk_] * 0.3 + c_ * 0.7
            img[ya:yb] = band_.astype(np.uint8)

        PR = {"data": {}, "busy": False, "key": None, "lock": threading.Lock(), "nf": int(dur * 100) + 1, "arr": {}}
        CANCEL = threading.Event()

        def pr_key():
            import hashlib
            h_ = hashlib.md5()
            h_.update(AI_RENDER_VER.encode())
            h_.update(b"obj" if ai_by_obj(data["work"]) else b"lane")
            h_.update(b"dubobj")
            if ai_poor(data["work"]):
                h_.update(b"poor")
            h_.update(np.ascontiguousarray(ACT["a"]).tobytes())
            h_.update(json.dumps(edits, sort_keys=True).encode())
            h_.update(json.dumps([sp_.get("fix") for sp_ in spots]).encode())
            return h_.hexdigest()[:12]

        def probe_need(t0_, t1_):
            if PR["busy"] or t1_ - t0_ > 300 or PV.get("busy"):
                return
            k_ = pr_key()
            if PR["key"] != k_:
                PR.update(key=k_, data={}, arr={})
            L_ = BANDIT_CHUNK
            kinds_ = [False, True]
            for ci_, nr_ in [(c_, k2_) for c_ in range(int(t0_ // L_), int(t1_ // L_) + 1) for k2_ in kinds_]:
                if (ci_, nr_) in PR["data"]:
                    continue
                PR["busy"] = True
                CANCEL.clear()
                act_now, fx_now = ACT["a"].copy(), ai_fix_all(spots, nb, lanes, edits)
                info_v.set("Расчёт слоёв объектов и сравнения для этого места (сборка по плану без записи"
                           + (", без русского" if nr_ else "") + ")…")

                def work_(ci_=ci_, key_=k_, nr_=nr_):
                    r_ = None
                    try:
                        with PR["lock"]:
                            r_ = ai_probe_chunk(data["atmos"], data["tools"], data["dub"], data["dub_idx"], data["pans"],
                                                data["delays"], data["work"], act_now, lanes, ci_, fixes=fx_now,
                                                key=key_, gain_db=data.get("gain", 0.0), no_ru=nr_, cancel=CANCEL)
                    except Cancelled:
                        r_ = "cancel"
                    except Exception:
                        r_ = None

                    def done__():
                        PR["busy"] = False
                        if r_ == "cancel":
                            return
                        if PR["key"] != key_:
                            later(); return
                        PR["data"][(ci_, nr_)] = r_
                        if r_ is not None:
                            f0_, d_ = r_
                            for nm_, v_ in d_.items():
                                if nm_ not in PR["arr"]:
                                    PR["arr"][nm_] = np.full(PR["nf"], np.nan, np.float32)
                                m_ = min(len(v_), PR["nf"] - f0_)
                                if m_ > 0:
                                    PR["arr"][nm_][f0_:f0_ + m_] = v_[:m_]
                        later()
                    try:
                        back_(done__)
                    except Exception:
                        pass
                threading.Thread(target=work_, daemon=True).start()
                return

        def pr_col(nm, cols, W, how="max"):
            ar_ = PR["arr"].get(nm)
            if ar_ is None or not len(cols):
                return None
            t0c, t1c = cols / W * dur, (cols + 1) / W * dur
            if t1c[-1] - t0c[0] > 300:
                return None
            f0 = np.clip((t0c * 100).astype(int), 0, PR["nf"] - 1)
            f1 = np.clip(np.maximum(f0 + 1, (t1c * 100).astype(int)), 1, PR["nf"])
            seg = ar_[f0[0]:f1[-1]]
            if not len(seg) or np.all(np.isnan(seg)):
                return None
            idx_ = np.minimum(f0 - f0[0], len(seg) - 1)
            if how == "min":
                v_ = np.minimum.reduceat(np.where(np.isnan(seg), 9.0, seg), idx_)
                return np.where(v_ > 8, np.nan, v_)
            v_ = np.maximum.reduceat(np.where(np.isnan(seg), -9.0, seg), idx_)
            return np.where(v_ < -8, np.nan, v_)

        def db_(v):
            return None if v is None else np.where(np.isnan(v), -120.0, 20 * np.log10(np.maximum(v, 1e-7)))

        def obj_sel():
            return bool(SEL["on"] and SEL["lanes"] == [] and SEL.get("objs"))

        def y2obj(y, canvas=False):
            if not (OBJ["open"] and OBJ["names"]):
                return None
            yc = y if canvas else cv.canvasy(y)
            if yc < H + OHD:
                return None
            for r_ in range(len(GEO["oy"])):
                if yc < GEO["oy"][r_] + GEO["oh"][r_]:
                    return r_
            return (len(OBJ["names"]) - 1) if canvas else None

        def obj_edit_masks():
            st_ = {}
            for e_ in ai_obj_edits(edits):
                k_ = int(e_["obj"])
                m_ = st_.setdefault(k_, np.zeros(nb, np.int8))
                i_, j_ = max(0, int(float(e_["t0"]) * 2)), min(nb, int(np.ceil(float(e_["t1"]) * 2)))
                m_[i_:j_] = 2 if "gain" in e_ else (3 if "rgain" in e_ else 1)
            return {k_: (m_ == 1, m_ == 2, m_ == 3) for k_, m_ in st_.items()}

        def obj_edit_at(k, t):
            my_ = [e_ for e_ in ai_obj_edits(edits) if int(e_["obj"]) == k and float(e_["t0"]) <= t < float(e_["t1"])]
            return my_[-1] if my_ else None

        def describe_obj(t, k):
            bi = min(nb - 1, int(t * 2))
            s = f"{fmt_time(t)[:-1]}   {oname(k)}: звук оригинала "
            d_ = float(OBJ["db"][k][bi]) if OBJ["db"] is not None else -120.0
            s += f"{d_:.0f} дБ" if d_ > -100 else "— тишина"
            e_ = obj_edit_at(k, t)
            if e_ is not None:
                s += "  · ваша правка: " + (f"весь звук {float(e_['gain']):+g} дБ" if "gain" in e_ else
                                            f"русский голос {float(e_['rgain']):+g} дБ" if "rgain" in e_ else
                                            "оригинал")
            else:
                s += "  · по плану мест"
            return s

        def obj_run(k, t):
            bi = min(nb - 1, int(t * 2))
            d_ = OBJ["db"][k] if OBJ["db"] is not None else None
            if d_ is None or d_[bi] < -55:
                return max(0.0, t - 1.0), min(dur, t + 1.0)
            i_, k_ = bi, bi + 1
            while i_ > 0 and d_[i_ - 1] >= -55 and bi - i_ < 120:
                i_ -= 1
            while k_ < nb and d_[k_] >= -55 and k_ - bi < 120:
                k_ += 1
            return i_ / 2, k_ / 2

        def obj_gain_now(key="gain"):
            if not obj_sel():
                return 0.0
            my_ = [e_ for e_ in ai_obj_edits(edits) if int(e_["obj"]) == SEL["objs"][0] and key in e_
                   and float(e_["t0"]) <= SEL["t0"] < float(e_["t1"])]
            return float(my_[-1][key]) if my_ else 0.0

        def obj_apply(gain, key="gain"):
            if not obj_sel():
                return
            done_ = []
            for k_ in SEL["objs"]:
                e_ = {"lane": "obj", "obj": int(k_), "name": oname(k_), "t0": round(SEL["t0"], 2),
                      "t1": round(SEL["t1"], 2)}
                if gain is None:
                    e_["a"] = 0
                else:
                    e_[key] = float(max(-24.0, min(12.0, gain)))
                edits.append(e_)
                done_.append(oname(k_))
            changed()
            what_ = "русский голос" if key == "rgain" else "весь звук"
            info_v.set(f"{sel_text()[10:]} → " + ("оригинал" if gain is None else
                                                  f"{what_} {max(-24.0, min(12.0, gain)):+g} дБ")
                       + ". Послушайте: правая кнопка → «Как будет» — внизу будет видно, сколько стало.")

        def warp_do(factor=None):
            if not SEL["on"] or PV["busy"]:
                return
            t0_, t1_ = SEL["t0"], SEL["t1"]
            if t1_ - t0_ > 20:
                info_v.set("Выделите короче — одно слово или фразу (до 20 с)."); return
            out_ = {}

            def work_():
                try:
                    out_["r"] = ai_warp_fit(data["atmos"], data["tools"], data["work"], lanes, t0_, t1_, factor)
                except Exception as ex:
                    out_["err"] = str(ex)

                def done__():
                    set_busy(False)
                    if "err" in out_:
                        info_v.set("Не удалось: " + out_["err"][-300:])
                        messagebox.showinfo("Русское слово", out_["err"][-400:], parent=dlg)
                        return
                    R0, R1, E0, E1 = out_["r"]
                    edits.append({"lane": "warp", "t0": round(t0_, 2), "t1": round(t1_, 2),
                                  "r0": int(R0), "r1": int(R1), "e0": int(E0), "e1": int(E1)})
                    changed()
                    info_v.set(f"Русское {fmt_time(R0 / 48000)[:-1]}–{fmt_time(R1 / 48000)[:-1]} → "
                               f"{fmt_time(E0 / 48000)[:-1]}–{fmt_time(E1 / 48000)[:-1]} "
                               f"({(E1 - E0) / max(1, R1 - R0):.2f}×). Послушайте «Как будет».")
                try:
                    back_(done__)
                except Exception:
                    pass
            set_busy(True, "Поиск начала и конца слова")
            threading.Thread(target=work_, daemon=True).start()

        class _LMenu(tk.Menu):
            def __init__(self, *a, **kw):
                super().__init__(*a, **kw)
                ui_menu_pal(self)

            def add_command(self, cnf=None, **kw):
                cmd_ = kw.get("command")
                if cmd_ is not None:
                    lb_ = kw.get("label", "")

                    def _w(c_=cmd_, l_=lb_):
                        try:
                            act_log("меню", f"План ИИ › «{l_}»" + (f" — {sel_text()}" if SEL["on"] else ""))
                        except Exception:
                            pass
                        return c_()
                    kw["command"] = _w
                return super().add_command(cnf or {}, **kw)

        def warp_menu(m):
            m.add_command(label="Русское слово — по длине и месту английского", command=lambda: warp_do(None))
            m.add_command(label="Растянуть русское слово ×1,25", command=lambda: warp_do(1.25))
            m.add_command(label="Растянуть русское слово ×1,5", command=lambda: warp_do(1.5))
            m.add_command(label="Сжать русское слово ×0,8", command=lambda: warp_do(0.8))

        def obj_menu(e):
            m = _LMenu(dlg, tearoff=0)
            m.add_command(label=sel_text(), state="disabled")
            m.add_separator()
            warp_menu(m)
            m.add_separator()
            m.add_command(label="Оставить оригинал", command=lambda: obj_apply(None))
            m.add_command(label="Русский голос в объекте громче на 3 дБ",
                          command=lambda: obj_apply(obj_gain_now("rgain") + 3.0, "rgain"))
            m.add_command(label="Русский голос в объекте громче на 6 дБ",
                          command=lambda: obj_apply(obj_gain_now("rgain") + 6.0, "rgain"))
            m.add_command(label="Русский голос в объекте тише на 3 дБ",
                          command=lambda: obj_apply(obj_gain_now("rgain") - 3.0, "rgain"))
            m.add_separator()
            m.add_command(label="Весь звук объекта громче на 3 дБ", command=lambda: obj_apply(obj_gain_now() + 3.0))
            m.add_command(label="Весь звук объекта тише на 3 дБ", command=lambda: obj_apply(obj_gain_now() - 3.0))
            m.add_command(label="Весь звук объекта громче на 1 дБ", command=lambda: obj_apply(obj_gain_now() + 1.0))
            m.add_command(label="Весь звук объекта тише на 1 дБ", command=lambda: obj_apply(obj_gain_now() - 1.0))
            m.add_separator()
            m.add_command(label="▶ Как будет", command=lambda: play("res"))
            m.add_command(label="▶ Как будет, с запасом 3 с", command=lambda: play("res", 3.0))
            m.add_command(label="▶ Без русского", command=lambda: play("clean"))
            m.add_command(label="▶ Оригинал", command=lambda: play("en"))
            m.add_command(label="▶ Дубляж — ровно выделенное", command=lambda: play("ru"))
            m.add_command(label="■ Стоп", command=stop_here)
            m.add_command(label="Сохранить по объектам…", command=save_objs)
            m.add_command(label="Открыть папку «Прослушка»", command=open_lsn)
            m.add_command(label="Посмотреть с видео", command=lambda: play("res", video=True))
            n_h = len(edits_here())
            if n_h or edits:
                m.add_separator()
                if n_h:
                    m.add_command(label="Удалить правки на выделенном", command=del_here)
                if edits:
                    m.add_command(label="Отменить последнюю правку", command=lambda: undo_())
            try:
                m.tk_popup(e.x_root, e.y_root)
            finally:
                m.grab_release()

        def obj_labels():
            lc.delete("obj")
            cmp_labels()
            if not OBJ["open"]:
                return
            hdr_ = "Каналы и объекты ▾" if not OBJ["busy"] else f"расчёт звука… {OBJ['pct'] * 100:.0f} %"
            if OBJ["err"]:
                hdr_ = "не удалось рассчитать"
            lc.create_text(px(6), H + OHD / 2, text=hdr_, fill=ACC_H if not OBJ["err"] else WARNC, anchor="w",
                           font="AD.H2", tags=("obj", "ohdr"))
            if OBJ["names"] and GEO["oy"]:
                for r_, nm_ in enumerate(OBJ["names"]):
                    if r_ >= len(GEO["oy"]) or GEO["oh"][r_] < px(10):
                        continue
                    lb_ = nm_.replace("объект ", "об. ")
                    lc.create_text(px(10), GEO["oy"][r_] + GEO["oh"][r_] / 2 - 1, text=lb_, fill=TXT, anchor="w",
                                   font="AD.Caption", tags="obj")

        def cmp_crh(nr):
            if CC.get("zoomed"):
                return max(px(14), (3 * CRH0) // max(1, nr)) if nr > 3 else CRH0
            return CRH0

        def cmp_hs(r_):
            b_ = cmp_crh(len(r_))
            return [max(px(14), int(b_ * ZM["gC"] * ZM["C"].get(rw_, 1.0))) for rw_ in r_]

        def cmp_labels():
            lcc.delete("all")
            r_ = cmp_rows()
            if not r_:
                return
            hs_ = cmp_hs(r_)
            lcc.create_text(px(6), CMP_HD / 2, text=("Сравнение ▾ громк." if CM["mode"] == "db" else "Сравнение ▾ волны"),
                            fill=ACC_H, anchor="w", font="AD.H2")
            for i_, (kd_, v_) in enumerate(r_):
                nm_ = oname(v_).replace("объект ", "об. ") if kd_ == "o" else names.get(v_, v_)
                lcc.create_text(px(10), CMP_HD + sum(hs_[:i_]) + hs_[i_] / 2, text=nm_, fill=TXT, anchor="w",
                                font="AD.Caption")

        def cmp_layout():
            try:
                CC["zoomed"] = win_zoomed(dlg)
            except Exception:
                CC["zoomed"] = False
            r_ = cmp_rows()
            need_ = (CMP_HD + sum(cmp_hs(r_))) if r_ else 0
            if CC["zoomed"]:
                h_ = max(CMP_HD + 3 * CRH0, need_) if LY.get("cmp", True) else 0
            else:
                h_ = need_
            try:
                h_ = min(h_, max(CMP_HD + 2 * px(14), int(screen_of(dlg)[3] * 0.33)))
            except Exception:
                pass
            try:
                tot_ = psplit.total() - psplit.T
                if tot_ > 1 and h_ > 0:
                    h_ = min(h_, max(CMP_HD + 2 * px(14), tot_ - plan_low_min() - plan_map_min(False)))
            except Exception:
                pass
            if h_ != CC["h"]:
                CC["h"] = h_
                if h_ > 0:
                    lcc.configure(height=h_); cc.configure(height=h_)
                    if not CC["shown"]:
                        cf.pack(side="bottom", fill="x", before=hs)
                        CC["shown"] = True
                elif CC["shown"]:
                    cf.pack_forget()
                    CC["shown"] = False
                if not CC["zoomed"]:
                    try:
                        dlg.update_idletasks()
                        g0_ = dlg.winfo_height() - CC.get("grow", 0)
                        g1_ = max(uipx(400), min(screen_of(dlg)[3] - UI_PAD_H, g0_ + h_))
                        CC["grow"] = g1_ - g0_
                        dlg.geometry(f"{dlg.winfo_width()}x{g1_}")
                    except Exception:
                        pass
            try:
                psplit.refresh()
            except Exception:
                pass
            cmp_labels()
            render_cmp()

        RH0, CRH0 = RH, CRH
        SC = {"f": 1.0, "job": None}

        def base_need():
            oh_ = 0
            if OBJ["open"]:
                oh_ = OHD + (sum(max(px(3), int(OBJ.get("rh0", px(15)) * ZM["gO"] * ZM["O"].get(r_, 1.0)))
                                 for r_ in range(len(OBJ["names"]))) if OBJ["names"] else px(15))
            return TOP + sum(max(px(14), int(RH0 * ZM["gL"] * z_)) for z_ in ZM["L"]) + px(4) + oh_

        def relayout(*_):
            nonlocal RH, H, CRH
            SC["job"] = None
            try:
                av_ = cv.winfo_height()
            except Exception:
                return
            f_ = max(1.0, min(3.0, av_ / max(1, base_need()))) if av_ > px(50) else 1.0
            SC["f"] = f_
            RH = int(RH0 * f_)
            CRH = int(CRH0 * f_)
            OBJ["rh"] = max(px(3), int(OBJ.get("rh0", px(15)) * f_))
            geom()
            lc_lanes(); obj_labels(); later()
            try:
                z_ = win_zoomed(dlg)
                if z_ != CC.get("zoomed"):
                    cmp_layout()
            except Exception:
                pass

        def relayout_soon(*_):
            if SC["job"] is None:
                SC["job"] = dlg.after(60, relayout)

        def obj_resize():
            need_ = base_need()
            try:
                need_ = min(need_, max(uipx(240), screen_of(dlg)[3] - uipx(430)))
            except Exception:
                pass
            lc.configure(height=need_); cv.configure(height=need_)
            try:
                dlg.update_idletasks()
                cur_ = cv.winfo_height()
                if need_ > cur_ and not win_zoomed(dlg):
                    h_ = min(screen_of(dlg)[3] - UI_PAD_H, dlg.winfo_height() + need_ - cur_)
                    dlg.geometry(f"{dlg.winfo_width()}x{max(uipx(400), h_)}")
            except Exception:
                pass
            try:
                psplit.refresh()
            except Exception:
                pass
            relayout_soon()

        def obj_load():
            OBJ.update(busy=True, err=None, pct=0.0)
            obj_labels()

            def work_():
                out_ = {}
                try:
                    def pr_(f_):
                        OBJ["pct"] = f_
                    r_ = ai_obj_levels(data["atmos"], data["work"], nb, prog=pr_,
                                       stop=lambda: not OBJ.get("alive", True))
                    if r_ is not None:
                        out_["r"] = r_
                except Exception as ex:
                    out_["err"] = str(ex)

                def done__():
                    OBJ["busy"] = False
                    if "err" in out_ or "r" not in out_:
                        OBJ["err"] = out_.get("err", "нет звука")
                        info_v.set("Каналы и объекты: не удалось — " + OBJ["err"][-200:])
                        obj_resize(); return
                    nm_, db_ = out_["r"]
                    OBJ["names"], OBJ["db"] = nm_, db_
                    OBJ["q"] = np.clip((db_ + 70.0) / 60.0 * 255.0, 0, 255).astype(np.uint8)
                    OBJ["rh"] = OBJ["rh0"] = px(15) if len(nm_) <= 24 else max(px(3), px(360) // len(nm_))
                    geom()
                    obj_resize()
                    info_v.set("Каналы и объекты: чем светлее, тем громче звук оригинала. Протяните по строке — "
                               "«Оставить оригинал», русский голос или весь звук громче / тише; белая черта — "
                               "«оригинал», зелёная — русский голос, жёлтая — весь звук.")
                try:
                    back_(done__)
                except Exception:
                    pass
            threading.Thread(target=work_, daemon=True).start()

            def tick_():
                if OBJ["busy"]:
                    obj_labels()
                    try: dlg.after(300, tick_)
                    except Exception: pass
            tick_()

        def obj_toggle(force=None):
            on_ = (not OBJ["open"]) if force is None else bool(force)
            if on_ == OBJ["open"]:
                return
            OBJ["open"] = on_
            try:
                OBV.set(on_)
            except Exception:
                pass
            try:
                ob_b.select(on_)
            except Exception:
                pass
            if not on_ and obj_sel():
                SEL["on"] = False; sel_changed()
            if on_ and OBJ["names"] is None and not OBJ["busy"]:
                obj_load()
            obj_resize()

        dlg.bind("<Destroy>", lambda e: OBJ.update(alive=False) if e.widget is dlg else None, add="+")

        def sel_whole(what, add=False):
            if what is None:
                return
            kd_, v_ = what
            if kd_ == "gL":
                SEL.update(on=True, lanes=None, t0=0.0, t1=dur)
            elif kd_ == "L":
                cur_ = list(SEL["lanes"]) if (add and SEL["on"] and SEL["lanes"]) else []
                if lanes[v_] not in cur_:
                    cur_.append(lanes[v_])
                SEL.update(on=True, lanes=[g_ for g_ in lanes if g_ in cur_], t0=0.0, t1=dur)
            elif kd_ == "O":
                cur_ = list(SEL.get("objs") or []) if (add and obj_sel()) else []
                if v_ not in cur_:
                    cur_.append(v_)
                SEL.update(on=True, lanes=[], objs=sorted(cur_), t0=0.0, t1=dur)
            elif kd_ == "C":
                k2_, v2_ = v_
                sel_whole(("L", lanes.index(v2_)) if k2_ == "L" else ("O", v2_), add)
                return
            else:
                return
            Z["t"] = 0.0; place_cur(); sel_changed()
            info_v.set(sel_text() + " — целиком. Правая кнопка по рамке — что сделать.")

        def lc_click(e):
            if OBJ["open"] and H <= lc.canvasy(e.y) < H + OHD:
                obj_toggle(False)
                return
            sel_whole(row_at(lc, e.y), add=bool(e.state & 0x0001))

        lc.bind("<Button-1>", lc_click)

        def row_at(wg, y):
            if wg is lcc or wg is cc:
                y = wg.canvasy(y)
                r_ = cmp_rows()
                if y < CMP_HD:
                    return ("gC", None)
                hs_ = cmp_hs(r_)
                acc_ = CMP_HD
                for i_, h_ in enumerate(hs_):
                    if y < acc_ + h_:
                        return ("C", r_[i_])
                    acc_ += h_
                return None
            yc_ = cv.canvasy(y) if wg is cv else (lc.canvasy(y) if wg is lc else y)
            if yc_ < TOP:
                return ("gL", None)
            if yc_ < H:
                return ("L", y2lane(yc_))
            if OBJ["open"]:
                if yc_ < H + OHD:
                    return ("gO", None)
                k_ = y2obj(yc_, canvas=True)
                if k_ is not None:
                    return ("O", k_)
            return None

        def zoom_row(what, f_=None, reset=False, group=False):
            if what is None:
                return
            kd_, v_ = what
            if group and kd_ in ("L", "O", "C"):
                kd_ = "g" + kd_
            if kd_.startswith("g"):
                if reset:
                    ZM[kd_] = 1.0 if ZM[kd_] != 1.0 else 2.0
                    if kd_ == "gL":
                        ZM["L"] = [1.0] * NL
                    elif kd_ == "gO":
                        ZM["O"].clear()
                    else:
                        ZM["C"].clear()
                else:
                    ZM[kd_] = max(0.5, min(6.0, ZM[kd_] * f_))
            else:
                if kd_ == "L":
                    cur_ = ZM["L"][v_]
                    ZM["L"][v_] = (1.0 if cur_ != 1.0 else 2.5) if reset else max(0.5, min(8.0, cur_ * f_))
                else:
                    d_ = ZM["O" if kd_ == "O" else "C"]
                    cur_ = d_.get(v_, 1.0)
                    d_[v_] = (1.0 if cur_ != 1.0 else 2.5) if reset else max(0.5, min(8.0, cur_ * f_))
            geom()
            lc_lanes(); obj_labels()
            obj_resize()
            cmp_layout()
            later()

        def zwheel(e, wg):
            if not (e.state & 0x0004):
                return False
            zoom_row(row_at(wg, e.y), 1.25 if e.delta > 0 else 0.8, group=bool(e.state & 0x0001))
            return True

        def zdbl(e, wg):
            zoom_row(row_at(wg, e.y), reset=True)
        def lc_wheel(e):
            if zwheel(e, lc):
                return
            if VS["shown"]:
                yview_both("scroll", -3 if e.delta > 0 else 3, "units")
        lc.bind("<MouseWheel>", lc_wheel)
        lc.bind("<Double-Button-1>", lambda e: zdbl(e, lc))
        lcc.bind("<MouseWheel>", lambda e: cmp_wheel(e, lcc))
        lcc.bind("<Double-Button-1>", lambda e: zdbl(e, lcc))
        def cmp_wheel(e, wg):
            if zwheel(e, wg):
                return
            if CVS["shown"]:
                cmp_yview("scroll", -3 if e.delta > 0 else 3, "units")
        cc.bind("<MouseWheel>", lambda e: cmp_wheel(e, cc))

        def cmp_set(what):
            if what in ("db", "wave"):
                CM["mode"] = what
            else:
                ls_ = CM["lines"]
                if what in ls_:
                    if len(ls_) > 1:
                        ls_.remove(what)
                else:
                    ls_.append(what)
                ls_.sort(key=lambda x_: "ocr".index(x_))
            cmp_labels(); render_cmp(); later()

        def lcc_click(e):
            if lcc.canvasy(e.y) < CMP_HD:
                m_ = ui_menu_pal(tk.Menu(dlg, tearoff=0))
                for c_, t_, _ in CMP_LN:
                    m_.add_command(label=("✓ " if c_ in CM["lines"] else "    ") + t_,
                                   command=lambda c_=c_: cmp_set(c_))
                m_.add_separator()
                m_.add_command(label=("● " if CM["mode"] == "db" else "○ ") + "Громкостью",
                               command=lambda: cmp_set("db"))
                m_.add_command(label=("● " if CM["mode"] == "wave" else "○ ") + "Волнами",
                               command=lambda: cmp_set("wave"))
                try:
                    m_.tk_popup(e.x_root, e.y_root)
                finally:
                    m_.grab_release()
                return
            sel_whole(row_at(lcc, e.y), add=bool(e.state & 0x0001))
        lcc.bind("<Button-1>", lcc_click)

        def cc_hover(e):
            t_ = x2t(cv.canvasx(e.x))
            info_v.set(f"{fmt_time(t_)[:-1]}   сравнение: голубое — оригинал, зелёное — без русского (английский "
                       "вырезан), оранжевое — как будет; щелчок по «Сравнение ▾» слева — какие линии и громкость / "
                       "волны. Видно, когда на экране до 5 мин.")
        cc.bind("<Motion>", cc_hover)

        def colmax(arr, s_, e_):
            if len(s_) == 0:
                return np.zeros(0, arr.dtype)
            if np.all(e_ - s_ <= 1):
                return arr[s_]
            out_ = np.maximum.reduceat(arr[:int(e_[-1])], s_)
            return out_

        def render_cmp():
            rows_ = cmp_rows()
            cc.delete("all")
            if not rows_ or not CC["shown"]:
                return
            try:
                W = W_()
                x0 = int(cv.canvasx(0))
                n = max(1, min(max(1, cv.winfo_width()), W - x0))
                cols = np.arange(x0, x0 + n)
                hs_ = cmp_hs(rows_)
                hh_c = max(CC["h"], CMP_HD + sum(hs_))
                img = np.empty((hh_c, n, 3), np.uint8)
                img[:] = rgb(MBG)
                probe_need(x2t(x0), x2t(x0 + n))
                img[px(2):CMP_HD - px(4), :] = rgb("#26262c")
                for i_, (kd_, v_) in enumerate(rows_):
                    y_ = CMP_HD + sum(hs_[:i_])
                    ya_, yb_ = y_ + px(2), y_ + hs_[i_] - px(2)
                    img[ya_:yb_, :] = rgb("#16161b")
                    pre_ = (f"{v_}" if kd_ == "o" else f"L{v_}")
                    sc_ = 1.0
                    for side_, _, col_ in [l_ for l_ in CMP_LN if l_[0] in CM["lines"]]:
                        if CM["mode"] == "db":
                            draw_wave(img, db_(pr_col(f"{side_}{pre_}rm", cols, W)), ya_, yb_, col_, True)
                        else:
                            mn_ = pr_col(f"{side_}{pre_}mn", cols, W, "min")
                            mx_ = pr_col(f"{side_}{pre_}mx", cols, W)
                            if mn_ is None or mx_ is None:
                                continue
                            if sc_ == 1.0:
                                sc_ = 1.0 / max(1e-4, float(np.nanmax(np.abs(np.concatenate([mn_, mx_])))))
                            hh3_ = yb_ - ya_
                            c_ = (ya_ + yb_) / 2
                            top_ = np.clip(c_ - np.nan_to_num(mx_) * sc_ * hh3_ / 2, ya_, yb_ - 1).astype(int)
                            bot_ = np.clip(c_ - np.nan_to_num(mn_) * sc_ * hh3_ / 2, ya_, yb_ - 1).astype(int)
                            ys_ = np.arange(ya_, yb_)[:, None]
                            mk_ = (ys_ >= top_[None, :]) & (ys_ <= bot_[None, :])
                            band_ = img[ya_:yb_].astype(np.float32)
                            band_[mk_] = band_[mk_] * 0.35 + rgb(col_).astype(np.float32) * 0.65
                            img[ya_:yb_] = band_.astype(np.uint8)
                ph_ = tk.PhotoImage(master=dlg, data=f"P6 {n} {hh_c} 255\n".encode() + img.tobytes(), format="PPM")
                CC["img"] = ph_
                cc.create_image(0, 0, image=ph_, anchor="nw")
                cc.configure(scrollregion=(0, 0, max(1, n), hh_c))
                lcc.configure(scrollregion=(0, 0, LW, hh_c))
                if SEL["on"]:
                    xa_, xb_ = t2x(SEL["t0"]) - x0, t2x(SEL["t1"]) - x0
                    cc.create_rectangle(xa_, 1, max(xb_, xa_ + px(2)), hh_c - 1, outline=EDC, width=px(1))
            except Exception:
                pass

        def render():
            V["job"] = None
            try:
                if not dlg.winfo_exists():
                    return
            except Exception:
                return
            W = W_()
            cw = max(1, cv.winfo_width())
            cv.configure(scrollregion=(0, 0, W, HH()))
            lc.configure(scrollregion=(0, 0, LW, HH()))
            x0 = int(cv.canvasx(0))
            n = max(1, min(cw, W - x0))
            try:
                if x2t(x0 + n) - x2t(x0) <= 300:
                    dlg.after_idle(lambda a_=x2t(x0), b_=x2t(x0 + n): probe_need(a_, b_))
            except Exception:
                pass
            cols = np.arange(x0, x0 + n)
            s_ = np.minimum((cols * nb) // W, nb - 1)
            e_ = np.maximum(s_ + 1, np.minimum(((cols + 1) * nb) // W, nb))
            hh_ = HH()
            img = np.empty((hh_, n, 3), np.uint8)
            img[:] = rgb(MBG)
            pal = np.stack([rgb(COL[0]), rgb(COL[1]), rgb(COL[2])])
            for j in range(NL):
                y0 = GEO["ly"][j] + px(3)
                RHj = GEO["lh"][j]
                a_ = colmax(ACT["a"][j].astype(np.int8), s_, e_)
                img[y0 + px(5):y0 + RHj - px(9), :] = pal[np.clip(a_, 0, 2)][None, :, :]
                if j > 0 and C0 is not None and LY["hatch"]:
                    cm_ = (colmax(ACT["a"][C0].astype(np.int8), s_, e_) > 0) & (a_ == 0)
                    if cm_.any():
                        ys_ = np.arange(y0 + px(5), y0 + RHj - px(9))
                        pat_ = ((cols[None, :] + ys_[:, None]) % px(9)) < px(2)
                        band_ = img[y0 + px(5):y0 + RHj - px(9)]
                        band_[pat_ & cm_[None, :]] = rgb(COL[1])
                if FCD["d"] is not None and LY["fc"]:
                    o_ = colmax((np.abs(FCD["d"][j]) > AI_FC_DB).astype(np.int8), s_, e_) > 0
                    img[y0:y0 + px(4), o_] = rgb(ORC)
                ed_ = colmax(EM["m"][j].astype(np.int8), s_, e_) > 0
                if not LY["edits"]:
                    ed_[:] = False
                img[y0 + RHj - px(8):y0 + RHj - px(6), ed_] = rgb(EDC)
            if OBJ["open"] and OBJ["db"] is not None:
                img[H + px(2):H + OHD - px(4), :] = rgb("#26262c")
                OEM = obj_edit_masks()
                lo_c, hi_c = rgb("#1e2a38").astype(np.float32), rgb("#7dd3fc").astype(np.float32)
                for r_, k_ in enumerate(range(len(OBJ["names"]))):
                    if r_ >= len(GEO["oy"]):
                        break
                    y0 = GEO["oy"][r_]
                    rhj = GEO["oh"][r_]
                    lv_ = colmax(OBJ["q"][k_], s_, e_).astype(np.float32) / 255.0
                    band_ = (lo_c[None, :] + (hi_c - lo_c)[None, :] * lv_[:, None])
                    band_[lv_ <= 0.0] = rgb(MBG)
                    img[y0 + 1:y0 + rhj - px(3), :] = band_.astype(np.uint8)[None, :, :]
                    if k_ in OEM and LY["edits"]:
                        mo_, mg_, mr_ = OEM[k_]
                        o_ = colmax(mo_.astype(np.int8), s_, e_) > 0
                        g_ = colmax(mg_.astype(np.int8), s_, e_) > 0
                        r2_ = colmax(mr_.astype(np.int8), s_, e_) > 0
                        img[y0 + rhj - px(3):y0 + rhj - 1, o_] = rgb(EDC)
                        img[y0 + 1:y0 + px(4), o_] = rgb(COL[0])
                        img[y0 + rhj - px(3):y0 + rhj - 1, g_] = rgb("#facc15")
                        img[y0 + rhj - px(3):y0 + rhj - 1, r2_] = rgb(COL[1])
            try:
                if LY["en"] or LY["ru"]:
                    words_need(x2t(x0), x2t(x0 + n))
                both_ = LY["en"] and LY["ru"]
                for j in range(NL):
                    g = lanes[j]
                    ya_, yb_ = GEO["ly"][j] + px(8), GEO["ly"][j] + GEO["lh"][j] - px(6)
                    mid_ = (ya_ + yb_) // 2 if both_ else yb_
                    if LY["en"]:
                        draw_wave(img, word_col("en" + g, cols, s_, e_, W), ya_, mid_, "#93c5fd", True)
                    if LY["ru"]:
                        draw_wave(img, word_col("ru" + g, cols, s_, e_, W), mid_ if both_ else ya_, yb_, "#fbbf24",
                                  both_)
                    if LY["risk"] and RKL is not None and j < len(RKL):
                        rk_ = colmax(RKL[j], s_, e_) > AI_RISK_DB
                        img[ya_ - px(2):ya_, rk_] = rgb("#f87171")
                if (OBJ["open"] and OBJ["names"]) or cmp_rows():
                    probe_need(x2t(x0), x2t(x0 + n))
                if OBJ["open"] and OBJ["names"] and OBJ["rh"] >= px(6) and (LY["en"] or LY["ru"] or LY["risk"]):
                    for r_ in range(min(len(OBJ["names"]), len(GEO["oy"]))):
                        y0o = GEO["oy"][r_]
                        ya_, yb_ = y0o + 1, y0o + GEO["oh"][r_] - px(3)
                        mid_ = (ya_ + yb_) // 2 if both_ else yb_
                        en_ = pr_col(f"e{r_}", cols, W)
                        if en_ is None and LY["en"]:
                            v_ = word_col(f"ch{r_:03d}", cols, s_, e_, W)
                            if v_ is not None:
                                draw_wave(img, v_, ya_, mid_, "#93c5fd", True)
                            continue
                        if LY["en"]:
                            draw_wave(img, db_(en_), ya_, mid_, "#93c5fd", True)
                        if LY["ru"]:
                            draw_wave(img, db_(pr_col(f"u{r_}", cols, W)), mid_ if both_ else ya_, yb_, "#fbbf24",
                                      both_)
                        if LY["risk"] and en_ is not None:
                            o_ = pr_col(f"o{r_}rm", cols, W)
                            if o_ is not None:
                                e2_ = np.nan_to_num(en_) ** 2
                                bg_ = np.maximum(np.nan_to_num(o_) ** 2 - e2_, 1e-14)
                                rk_ = (e2_ > 1e-6) & (10 * np.log10(bg_ / np.maximum(e2_, 1e-14)) > AI_RISK_DB)
                                img[y0o:y0o + px(1), rk_] = rgb("#f87171")
            except Exception:
                pass
            for q_ in (qsp if LY["marks"] else []):
                a0_, b0_ = int(t2x(q_["t"])) - x0, int(t2x(q_["t"] + 5.0)) - x0
                a0_, b0_ = max(0, a0_), min(n, max(b0_, a0_ + px(4)))
                if b0_ > a0_:
                    img[TOP - px(7):TOP - px(1), a0_:b0_] = rgb(QAC)
                    img[TOP:TOP + px(2), a0_:b0_] = rgb(QAC)
            for lm_ in (LM["marks"] if LY.get("len", True) else []):
                a0_, b0_ = int(t2x(lm_[0])) - x0, int(t2x(lm_[1])) - x0
                a0_, b0_ = max(0, a0_), min(n, max(b0_, a0_ + px(3)))
                if b0_ > a0_:
                    img[TOP - px(13):TOP - px(9), a0_:b0_] = rgb("#f472b6")
            for sp_ in (spots if LY["marks"] else []):
                a0_, b0_ = int(t2x(sp_["t0"])) - x0, int(t2x(max(sp_["t1"], sp_["t0"] + 0.5))) - x0
                a0_, b0_ = max(0, a0_), min(n, max(b0_, a0_ + px(3)))
                if b0_ > a0_:
                    img[TOP - px(6):TOP - px(2), a0_:b0_] = rgb(WARNC)
            ph = None
            if V["ppm"]:
                try:
                    ph = tk.PhotoImage(master=dlg, data=f"P6 {n} {hh_} 255\n".encode() + img.tobytes(), format="PPM")
                except Exception:
                    try:
                        import base64 as _b64
                        ph = tk.PhotoImage(master=dlg, format="PPM",
                                           data=_b64.b64encode(f"P6 {n} {hh_} 255\n".encode() + img.tobytes()))
                    except Exception:
                        V["ppm"] = False
            cv.delete("map")
            if ph is not None:
                V["img"] = ph
                cv.create_image(x0, 0, image=ph, anchor="nw", tags="map")
            else:
                for j in range(NL):
                    y0 = GEO["ly"][j] + px(3)
                    a_ = colmax(ACT["a"][j].astype(np.int8), s_, e_)
                    i = 0
                    while i < n:
                        k = i
                        while k < n and a_[k] == a_[i]:
                            k += 1
                        cv.create_rectangle(x0 + i, y0 + px(5), x0 + k, y0 + GEO["lh"][j] - px(9), fill=COL[int(a_[i])], width=0,
                                            tags="map")
                        i = k
            step = max(0.001, px(90) * dur / max(W, 1))
            for nice in (0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300,
                         600, 900, 1800, 3600):
                if nice >= step:
                    step = nice; break
            dec_ = 3 if step < 0.01 else (2 if step < 0.1 else (1 if step < 1 else 0))
            k_ = int(x2t(x0) // step)
            while k_ * step <= x2t(x0 + n) + step:
                t = k_ * step
                x = t2x(t)
                cv.create_line(x, TOP - px(8), x, hh_, fill="#2a2a30", width=px(1), tags="map")
                if dec_ == 0:
                    lbl = fmt_time(t)[:-3]
                else:
                    tt_ = round(t, dec_)
                    h_, r_ = divmod(tt_, 3600)
                    m_, s_ = divmod(r_, 60)
                    lbl = f"{int(h_)}:{int(m_):02d}:{s_:0{3 + dec_}.{dec_}f}"
                lbl = lbl if dur >= 3600 else lbl[2:]
                try:
                    end_ = x + px(3) + int(cv.tk.call("font", "measure", "AD.Caption", lbl)) > x0 + cw
                except Exception:
                    end_ = False
                cv.create_text(x - px(3) if end_ else x + px(3), px(9), text=lbl, fill=MUT,
                               anchor="e" if end_ else "w", font="AD.Caption", tags="map")
                k_ += 1
            cv.tag_raise("sel"); cv.tag_raise("cur")
            place_sel(); place_cur()
            render_cmp()

        def later(e=None):
            if V["job"] is None:
                V["job"] = dlg.after(15, render)

        def xs(a, b):
            hs.set(a, b)
            if V.get("xv") != (a, b):
                V["xv"] = (a, b); later()
        cv.configure(xscrollcommand=xs)
        cv.bind("<Configure>", lambda e: (relayout_soon(), later()))

        cv.create_rectangle(0, 0, 0, 0, outline=EDC, width=px(2), tags="sel", state="hidden")
        cv.create_line(0, 0, 0, 0, fill=EDC, width=px(1), tags="cur", state="hidden")

        def place_sel():
            if not SEL["on"]:
                cv.itemconfigure("sel", state="hidden"); return
            xa, xb = t2x(SEL["t0"]), t2x(SEL["t1"])
            if obj_sel():
                if not OBJ["open"]:
                    cv.itemconfigure("sel", state="hidden"); return
                rs_ = SEL["objs"]
                if not GEO["oy"] or max(rs_) >= len(GEO["oy"]):
                    cv.itemconfigure("sel", state="hidden"); return
                ya, yb = GEO["oy"][min(rs_)], GEO["oy"][max(rs_)] + GEO["oh"][max(rs_)] - 1
            elif SEL["lanes"] is None:
                ya, yb = TOP + 1, H - px(4)
            else:
                js_ = [lanes.index(g) for g in SEL["lanes"]]
                ya, yb = GEO["ly"][min(js_)] + 1, GEO["ly"][max(js_)] + GEO["lh"][max(js_)] - px(2)
            cv.coords("sel", xa, ya, max(xb, xa + px(2)), yb)
            cv.itemconfigure("sel", state="normal")

        def place_cur():
            if Z["t"] is None:
                cv.itemconfigure("cur", state="hidden"); return
            x = t2x(Z["t"])
            cv.coords("cur", x, TOP - px(8), x, HH())
            cv.itemconfigure("cur", state="normal")

        info_v = tk.StringVar(value="Наведите на дорожку — покажу время и что там будет.")
        info_f = ttk.Frame(low_p, style="Card.TFrame")
        info_f.pack(side="top", fill="x", pady=(sp(4), sp(2)), before=area._area["box"])
        info_s = tk.Frame(info_f, bg=PANEL, width=1, height=1, bd=0, highlightthickness=0)
        info_s.pack(side="left")
        info_l = ui_wrap_by_width(ttk.Label(info_f, textvariable=info_v, style="Card.TLabel", justify="left",
                                            wraplength=sp(900)))
        info_l.pack(side="left", fill="x", expand=True, anchor="n")
        INF = {"w": 0}

        def info_fit(e):
            try:
                if e.width != INF["w"]:
                    INF["w"] = e.width
                    info_s.configure(height=1)
                elif e.height > int(info_s.cget("height")):
                    info_s.configure(height=e.height)
            except Exception:
                pass
        info_l.bind("<Configure>", info_fit, add="+")
        PLW["info"] = True

        def describe(t, j):
            bi = min(nb - 1, int(t * 2))
            g = lanes[j]
            s = f"{fmt_time(t)[:-1]}   {names.get(g, g)}: {ACTN[int(ACT['a'][j][bi])]}"
            if FCD["d"] is not None and FCD["d"][j][bi]:
                d_ = FCD["d"][j][bi]
                s += f"  · голос к фону {d_:+.1f} дБ против озвучки" + (
                    " (тонет)" if d_ < -AI_FC_DB else (" (торчит)" if d_ > AI_FC_DB else ""))
            if FCD["g"] is not None and FCD["g"][j][bi]:
                s += f"  · голос {FCD['g'][j][bi]:+g} дБ (правка)"
            try:
                sh_ = float(ai_edits_shift(lanes, nb, edits)[j][bi]) if edits else 0.0
            except Exception:
                sh_ = 0.0
            if sh_:
                s += f"  · голос {'позже' if sh_ > 0 else 'раньше'} на {abs(sh_):g} мс (правка)"
            return s

        def hit(e):
            xc = cv.canvasx(e.x)
            yc = cv.canvasy(e.y)
            t = x2t(xc)
            tol = px(4) * dur / W_()
            if TOP - px(15) <= yc < TOP - px(8) and LY.get("len", True):
                for i_, lm_ in enumerate(LM["marks"]):
                    if lm_[0] - tol <= t <= lm_[1] + tol:
                        return ("len", i_)
            if TOP - px(9) <= yc <= TOP + px(3):
                for i_, q_ in enumerate(qsp):
                    if q_["t"] - tol <= t <= q_["t"] + 5.0 + tol:
                        return ("qa", i_)
                for i_, sp_ in enumerate(spots):
                    if sp_["t0"] - tol <= t <= max(sp_["t1"], sp_["t0"] + 0.5) + tol:
                        return ("spot", i_)
            j = y2lane(yc)
            if j is not None and FCD["d"] is not None and 0 <= (yc - (GEO["ly"][j] + px(3))) <= px(6):
                dj = np.abs(FCD["d"][j]) > AI_FC_DB
                i0, i1 = max(0, int((t - tol) * 2)), min(nb - 1, int((t + tol) * 2))
                hits_ = np.nonzero(dj[i0:i1 + 1])[0]
                if len(hits_):
                    bi = i0 + int(hits_[np.argmin(np.abs(i0 + hits_ - int(t * 2)))])
                    k0 = bi
                    while k0 > 0 and dj[k0 - 1]:
                        k0 -= 1
                    k1 = bi + 1
                    while k1 < nb and dj[k1]:
                        k1 += 1
                    return ("or", j, k0 / 2, k1 / 2)
            return None

        def hit_open(h_, e, menu=True):
            if h_[0] == "len":
                lm_ = LM["marks"][h_[1]]
                SEL.update(on=True, lanes=None, t0=max(0.0, lm_[0]), t1=min(dur, lm_[1]))
                Z["t"] = SEL["t0"]; place_cur(); sel_changed()
                info_v.set(f"{fmt_time(lm_[0])[:-1]}: английское слово {lm_[2]:.2f} с, русское {lm_[3]:.2f} с — "
                           "правая кнопка — «Русское слово — по длине и месту английского».")
                if menu:
                    menu_at(e)
                return
            if h_[0] == "qa":
                QN["i"] = h_[1] - 1
                q_go(1)
            elif h_[0] == "spot":
                sp_ = spots[h_[1]]
                SEL.update(on=True, lanes=None, t0=sp_["t0"], t1=max(sp_["t1"], sp_["t0"] + 0.5))
                Z["t"] = SEL["t0"]; place_cur(); sel_changed()
                info_v.set(f"{fmt_time(sp_['t0'])[:-3]} – {fmt_time(sp_['t1'])[:-3]}: {sp_['text']}")
            else:
                _, j_, a_, b_ = h_
                SEL.update(on=True, lanes=[lanes[j_]], t0=a_, t1=b_)
                Z["t"] = a_; place_cur(); sel_changed()
                dd = FCD["d"][j_][int(a_ * 2):int(b_ * 2)]
                info_v.set(f"{sel_text()[10:]}: голос к фону {float(np.median(dd)):+.1f} дБ против озвучки — "
                           + ("тонет" if np.median(dd) < 0 else "торчит") + ". Послушайте; «Голос как в озвучке» "
                           "выровняет.")
            if menu:
                menu_at(e)

        def hover(e):
            if DR["x"] is not None or PV["busy"]:
                return
            if in_cmp(e.y):
                t_ = x2t(cv.canvasx(e.x))
                info_v.set(f"{fmt_time(t_)[:-1]}   сравнение: голубое — оригинал, зелёное — без русского, оранжевое — "
                           "как будет; щелчок по «Сравнение ▾» слева — какие линии и громкость / волны. Видно, когда "
                           "на экране до 5 мин.")
                cv.configure(cursor="arrow")
                return
            if hit(e) is not None:
                cv.configure(cursor="hand2")
                return
            near = SEL["on"] and min(abs(cv.canvasx(e.x) - t2x(SEL["t0"])), abs(cv.canvasx(e.x) - t2x(SEL["t1"]))) <= px(6)
            cv.configure(cursor="sb_h_double_arrow" if near else "crosshair")
            t = x2t(cv.canvasx(e.x))
            if y2obj(e.y) is not None:
                info_v.set(describe_obj(t, y2obj(e.y))); return
            if OBJ["open"] and cv.canvasy(e.y) >= H:
                info_v.set(fmt_time(t)[:-1] + "   каналы и объекты: протяните по строке — выделить, правая кнопка — "
                           "звук объекта целиком"); return
            j = y2lane(cv.canvasy(e.y))
            info_v.set(describe(t, j) if j is not None else fmt_time(t)[:-1] + "   шкала времени: протяните — "
                                                                              "выделить все места")

        ui_wrap_by_width(ttk.Label(area, textvariable=fc_v, style="Muted.TLabel", wraplength=sp(900),
                                   justify="left")).pack(anchor="w", fill="x")
        sb = flow_row(area, gap=sp(8), rowgap=sp(4))
        sb.pack(fill="x", pady=(sp(8), 0))
        sel_v = tk.StringVar(value="Ничего не выделено")
        sb.add(ttk.Label(sb, textvariable=sel_v, style="Card.TLabel", width=44))
        acts = []
        for i_, (txt_, fn_) in enumerate((("Оригинал", lambda: apply_(0)), ("Замена речи", lambda: apply_(1)),
                                          ("Из озвучки", lambda: apply_(2)))):
            b_ = sb.add(Btn(sb, text=txt_, command=fn_), gap=sp(8) if i_ == 0 else sp(4))
            ui_tip_as(b_, ("Здесь — оригинал", "Здесь — замена речи", "Здесь — из озвучки")[i_])
            acts.append(b_)
        def whole_film():
            if not SEL["on"]:
                return
            SEL["t0"], SEL["t1"] = 0.0, dur
            Z["t"] = 0.0; place_cur(); sel_changed()
            info_v.set(sel_text() + " — целиком.")
        b_ = ui_tip_as(sb.add(Btn(sb, text="Выделить всё", command=whole_film), gap=sp(16)), "Целиком")
        acts.append(b_)
        b_ = sb.add(Btn(sb, text="На всех дорожках", command=lambda: all_lanes()))
        acts.append(b_)
        b_ = ui_tip_as(sb.add(Btn(sb, text="ИИ: найти речь ещё раз", command=lambda: refind())),
                       "ИИ: повторный поиск речи")
        acts.append(b_)
        sb2 = flow_row(area, gap=sp(8), rowgap=sp(4))
        sb2.pack(fill="x", pady=(sp(8), 0))
        sb2.add(ttk.Label(sb2, text="Громкость русского голоса:", style="Muted.TLabel"))
        gain_v = tk.StringVar(value="0")
        sp_g = ttk.Spinbox(sb2, from_=-12, to=6, increment=0.5, textvariable=gain_v, width=5)
        sb2.add(sp_g, keep=True)
        sb2.add(ttk.Label(sb2, text="дБ", style="Card.TLabel"), gap=sp(4), keep=True)
        b_ = sb2.add(Btn(sb2, text="Поставить", command=lambda: set_gain("value"))); acts.append(b_)
        b_ = sb2.add(Btn(sb2, text="Как в озвучке", command=lambda: set_gain("match")), gap=sp(4))
        acts.append(b_)

        def sel_text():
            if not SEL["on"]:
                return "Ничего не выделено"
            who = ", ".join(oname(k_) for k_ in SEL["objs"]) if obj_sel() else (
                "все места" if SEL["lanes"] is None else ", ".join(names.get(g, g) for g in SEL["lanes"]))
            return (f"Выделено: {who}, {fmt_time(SEL['t0'])[:-1]} – {fmt_time(SEL['t1'])[:-1]} "
                    f"({SEL['t1'] - SEL['t0']:.1f} с)")

        def sel_changed():
            sel_v.set(sel_text())
            CM["n"] = len(cmp_rows())
            try:
                cmp_layout()
            except Exception:
                pass
            for b_ in acts:
                b_.configure(state="normal" if SEL["on"] else "disabled")
            place_sel()
            if SEL["on"] and FCD["g"] is not None and not obj_sel():
                j_ = 0 if SEL["lanes"] is None else lanes.index(SEL["lanes"][0])
                gain_v.set(f"{FCD['g'][j_][min(nb - 1, int(SEL['t0'] * 2))]:g}")

        def sel_lanes():
            return lanes if SEL["lanes"] is None else SEL["lanes"]

        ed_v = tk.StringVar()
        ui_wrap_by_width(ttk.Label(area, textvariable=ed_v, style="Muted.TLabel", wraplength=sp(860),
                                   justify="left")).pack(fill="x", pady=(sp(8), 0))
        eb = flow_row(area, gap=sp(8), rowgap=sp(4))
        eb.pack(fill="x", pady=(sp(4), 0))
        ui_tip_as(eb.add(Btn(eb, text="Отменить последнюю правку", command=lambda: undo_())), "Отменить последнюю")
        eb.add(Btn(eb, text="Удалить правки на выделенном", command=lambda: del_here()))
        eb.add(Btn(eb, text="Убрать все правки", kind="danger", command=lambda: undo_(True)), gap=sp(16))

        def ed_info():
            if edits:
                tx_ = ai_edits_text(edits)
                ed_v.set(("" if EDS["ok"] else "⚠ Не записываются на диск (нет места или папка недоступна). ")
                         + f"Ваши правки ({len(edits)}): " + "; ".join(tx_[-5:]) + (" …" if len(tx_) > 5 else ""))
            else:
                ed_v.set("Правок нет.")

        EDS = {"ok": True}

        def edits_keep():
            ok1_ = ai_edits_save(data["work"], edits)
            EDS["ok"] = ai_edits_open_save(data["work"], spots) and ok1_

        def changed():
            PR["key"] = None
            edits_keep()
            ACT["a"] = ai_edits_apply(act0, lanes, edits)
            EM["m"] = edited_mask()
            fc_update(); ed_info(); sel_changed(); later()
            try: nav_refresh(); nav_counts()
            except Exception: pass

        def apply_(a_val):
            if not SEL["on"]:
                return
            if obj_sel():
                if a_val != 0:
                    info_v.set("Для каналов и объектов — «Оставить оригинал» и громкость; замена речи — по местам "
                               "(строки выше).")
                    return
                obj_apply(None)
                return
            for g in sel_lanes():
                edits.append({"lane": g, "t0": round(SEL["t0"], 2), "t1": round(SEL["t1"], 2), "a": int(a_val)})
            changed()
            info_v.set(f"{sel_text()[10:]} → {ACTN[a_val]}. Послушайте: правая кнопка → «Как будет».")

        def mute_voice():
            if not SEL["on"]:
                return
            t0_, t1_ = round(SEL["t0"], 2), round(SEL["t1"], 2)
            for g in lanes:
                edits.append({"lane": g, "t0": t0_, "t1": t1_, "a": AI_SWAP})
                edits.append({"lane": g, "t0": t0_, "t1": t1_, "gain": AI_MUTE_DB})
            changed()
            info_v.set(f"{fmt_time(t0_)[:-1]} – {fmt_time(t1_)[:-1]}: голос убран без замены на всех местах. "
                       "Послушайте: правая кнопка → «Как будет».")

        def set_gain(how, step=0.0):
            if not SEL["on"]:
                return
            if obj_sel():
                if how == "match":
                    info_v.set("«Как в озвучке» — для мест (строки выше); у объекта — громче / тише.")
                    return
                if how == "step":
                    obj_apply(obj_gain_now("rgain") + step, "rgain")
                    return
                try:
                    obj_apply(float(str(gain_v.get()).replace(",", ".")), "rgain")
                except Exception:
                    messagebox.showwarning("План ИИ", "Громкость — число, например 2 или -3,5.", parent=dlg)
                return
            done_l, none_l = [], []
            for g in sel_lanes():
                j_ = lanes.index(g)
                if how == "match":
                    v_ = ai_match_gain(mp_, lanes, ACT["a"], g, SEL["t0"], SEL["t1"], gain0)
                    if v_ is None:
                        none_l.append(names.get(g, g)); continue
                elif how == "step":
                    cur_ = FCD["g"][j_][min(nb - 1, int(SEL["t0"] * 2))] if FCD["g"] is not None else 0.0
                    v_ = cur_ + step
                else:
                    try:
                        v_ = float(str(gain_v.get()).replace(",", "."))
                    except Exception:
                        messagebox.showwarning("План ИИ", "Громкость голоса — число, например 2 или -3,5.", parent=dlg)
                        return
                v_ = float(max(-12.0, min(6.0, v_)))
                edits.append({"lane": g, "t0": round(SEL["t0"], 2), "t1": round(SEL["t1"], 2), "gain": v_})
                done_l.append(f"{names.get(g, g)} {v_:+g} дБ")
            changed()
            msg_ = ("Голос: " + ", ".join(done_l)) if done_l else ""
            if none_l:
                msg_ += ("; " if msg_ else "") + "здесь нет замены речи: " + ", ".join(none_l)
            info_v.set(msg_)

        def refind(restore=False):
            if not SEL["on"] or PV["busy"]:
                return
            if obj_sel():
                info_v.set("Повторный поиск речи — для мест (строки выше): выделите фрагмент на дорожке места."); return
            t0_, t1_ = SEL["t0"], SEL["t1"]
            if t1_ - t0_ > AI_REFIND_MAX:
                messagebox.showinfo("План ИИ", f"Выделите фрагмент не длиннее {AI_REFIND_MAX:.0f} с — там, где остался "
                                                "английский.", parent=dlg)
                return
            gl_ = list(sel_lanes())
            set_busy(True, ("ИИ возвращает фрагмент, как было" if restore else "ИИ ищет речь ещё раз") +
                     f" {fmt_time(t0_)[:-3]} – {fmt_time(t1_)[:-3]}")
            out_ = {}

            def work_():
                try:
                    out_["r"] = ai_refind(data["atmos"], data["tools"], data["work"], lanes, gl_, t0_, t1_,
                                          restore=restore, cancel=CANCEL)
                except Cancelled:
                    out_["stop"] = True
                except Exception as ex:
                    out_["err"] = str(ex)

                def done__():
                    set_busy(False)
                    if out_.get("stop"):
                        info_v.set("■ Остановлено — разметка не изменена")
                        return
                    PV["keyFalse"] = None
                    if "err" in out_:
                        info_v.set("ИИ: не удалось — " + out_["err"][-300:])
                        messagebox.showerror("Повторный поиск речи", "Не удалось:\n" + out_["err"][-500:], parent=dlg)
                        return
                    if restore:
                        changed()
                        info_v.set("Фрагмент возвращён к состоянию после разметки. Послушайте «Как будет».")
                        messagebox.showinfo("Повторный поиск речи", "Фрагмент возвращён к состоянию после разметки.", parent=dlg)
                        return
                    ok_l = [g for g in gl_ if out_["r"].get(g) is not None and out_["r"][g] >= -40]
                    for g in ok_l:
                        edits.append({"lane": g, "t0": round(t0_, 2), "t1": round(t1_, 2), "a": 1})
                    changed()
                    if not ok_l:
                        gt_ = ai_gate_text(out_["r"].get("_gate"))
                        msg_ = ("Речи здесь ИИ не нашёл — ничего не изменено." + (
                                f"\n\nНайденное не прошло проверку: {gt_}." if gt_ and
                                out_["r"]["_gate"].get("ok", 0) < 0.5 and sum(out_["r"]["_gate"].values()) >= 0.5
                                else "") + "\n\nЕсли английский слышен, для моделей он "
                                "не похож на речь (рация, эффект). Тогда:\n• послушайте «Дубляж» на этом куске — "
                                "может, английский есть в самой озвучке;\n• если в дубляже его нет — «Взять из "
                                "озвучки целиком».")
                        info_v.set("Повторный поиск: речь не найдена — ничего не изменено.")
                        messagebox.showinfo("Повторный поиск речи — " + sel_text()[10:], msg_, parent=dlg)
                        return
                    parts_ = [f"{names.get(g, g)}: " + (f"нашла ещё речь ({out_['r'][g]:+.0f} дБ к звуку)"
                                                         if g in ok_l else "ничего")
                              for g in gl_]
                    if ai_gate_text(out_["r"].get("_gate")):
                        parts_.append("Проверка (по местам и объектам вместе): " + ai_gate_text(out_["r"]["_gate"]))
                    info_v.set("Повторный поиск речи — " + "; ".join(parts_) + ". Там фрагмент — «замена речи». Послушайте "
                               "«Как будет».")
                    messagebox.showinfo("Повторный поиск речи — " + sel_text()[10:],
                                        "\n".join(parts_) + "\n\nТам, где речь найдена, фрагмент стал «замена речи» — найденное "
                                        "вырежется. Послушайте «Как будет».", parent=dlg)
                try:
                    back_(done__)
                except Exception:
                    pass
            threading.Thread(target=work_, daemon=True).start()

        def undo_(all_=False):
            if not edits:
                return
            if all_:
                if not messagebox.askyesno("План ИИ", "Убрать все ваши правки?", parent=dlg):
                    return
                edits.clear()
            else:
                last = edits[-1]
                key_ = lambda e_: (e_["t0"], e_["t1"], "a" in e_, "gain" in e_, "shift" in e_)
                while edits and key_(edits[-1]) == key_(last):
                    edits.pop()
            changed()

        def run_at(j, t):
            a_ = ACT["a"][j]
            bi = min(nb - 1, int(t * 2))
            v_ = a_[bi]
            i_ = bi
            while i_ > 0 and a_[i_ - 1] == v_ and bi - i_ < 7200:
                i_ -= 1
            k_ = bi + 1
            while k_ < nb and a_[k_] == v_ and k_ - bi < 7200:
                k_ += 1
            return i_ / 2, k_ / 2

        def press(e):
            if PV["busy"] or in_cmp(e.y):
                DR["x"] = None
                return
            if TM["on"]:
                keep_()
            DR.update(x=e.x, t=x2t(cv.canvasx(e.x)), y=cv.canvasy(e.y), drag=False, edge=None, obj=y2obj(e.y))
            if SEL["on"]:
                xc = cv.canvasx(e.x)
                for k_ in ("t0", "t1"):
                    if abs(xc - t2x(SEL[k_])) <= px(6):
                        DR["edge"] = k_
                        break

        def autoscroll():
            DR["as"] = None
            if DR["x"] is None or not DR.get("drag"):
                return
            x_, w_ = DR.get("ex", 0), max(1, cv.winfo_width())
            edge_ = px(28)
            if x_ < edge_ or x_ > w_ - edge_:
                v0_, v1_ = cv.xview()
                st_ = (v1_ - v0_) * (0.02 + 0.06 * min(1.0, (edge_ - x_ if x_ < edge_ else x_ - (w_ - edge_)) / edge_))
                cv.xview_moveto(max(0.0, v0_ - st_) if x_ < edge_ else min(1.0 - (v1_ - v0_), v0_ + st_))
                later()
                import types as _ty
                motion(_ty.SimpleNamespace(x=min(max(x_, 0), w_), y=DR.get("ey", 0), auto=True))
                DR["as"] = dlg.after(40, autoscroll)

        def motion(e):
            if DR["x"] is None:
                return
            if not getattr(e, "auto", False):
                DR["ex"], DR["ey"] = e.x, e.y
                if DR.get("drag") and DR.get("as") is None and (e.x < px(28) or e.x > cv.winfo_width() - px(28)):
                    DR["as"] = dlg.after(40, autoscroll)
            if not DR["drag"] and abs(e.x - DR["x"]) < px(4):
                return
            DR["drag"] = True
            t = x2t(cv.canvasx(e.x))
            if DR.get("edge"):
                t = round(t * 2) / 2
                if DR["edge"] == "t0":
                    SEL["t0"] = min(t, SEL["t1"] - 0.5)
                else:
                    SEL["t1"] = max(t, SEL["t0"] + 0.5)
                place_sel(); sel_v.set(sel_text())
                return
            if DR.get("obj") is not None:
                r_ = y2obj(max(cv.canvasy(e.y), H + OHD), canvas=True)
                ra_, rb_ = sorted((DR["obj"], r_ if r_ is not None else DR["obj"]))
                SEL.update(on=True, lanes=[], objs=list(range(ra_, rb_ + 1)), t0=min(DR["t"], t), t1=max(DR["t"], t))
                place_sel(); sel_v.set(sel_text())
                return
            j = y2lane(DR["y"])
            yc_ = cv.canvasy(e.y)
            jc = y2lane(yc_) if yc_ >= TOP else 0
            if j is None:
                ls_ = None
            else:
                ja_, jb_ = sorted((j, jc if jc is not None else j))
                ls_ = lanes[ja_:jb_ + 1]
                if len(ls_) == NL:
                    ls_ = None
            SEL.update(on=True, lanes=ls_, t0=min(DR["t"], t), t1=max(DR["t"], t))
            place_sel()
            sel_v.set(sel_text())

        def release(e):
            if DR.get("as") is not None:
                try: dlg.after_cancel(DR["as"])
                except Exception: pass
                DR["as"] = None
            if DR["x"] is None or PV["busy"]:
                DR["x"] = None
                return
            if DR["drag"] and DR.get("edge"):
                DR["x"] = None
                sel_changed()
                info_v.set(sel_text() + " — край сдвинут; теперь выберите, что сделать (правая кнопка — меню)")
                return
            if DR["drag"]:
                DR["x"] = None
                if SEL["t1"] - SEL["t0"] < 0.25:
                    SEL["t1"] = SEL["t0"] + 0.5
                Z["t"] = SEL["t0"]; place_cur()
                sel_changed()
                info_v.set(sel_text() + " — что сделать: правая кнопка по рамке (или кнопки ниже)")
            else:
                DR["x"] = None
                h_ = hit(e)
                if h_ is not None:
                    hit_open(h_, e, menu=False)
                    return
                Z["t"] = x2t(cv.canvasx(e.x)); place_cur()
                SEL["on"] = False; sel_changed()
                if y2obj(e.y) is not None:
                    info_v.set(describe_obj(Z["t"], y2obj(e.y)) + "   (правая кнопка — выделить звук объекта)")
                    return
                j = y2lane(cv.canvasy(e.y))
                if j is not None:
                    info_v.set(describe(Z["t"], j) + "   (правая кнопка — выделить этот фрагмент)")

        def pick(e, menu=True):
            if PV["busy"]:
                return
            if in_cmp(e.y):
                (menu_at(e) if menu else None); return
            if TM["on"]:
                keep_()
            t = x2t(cv.canvasx(e.x))
            ko_ = y2obj(e.y)
            if ko_ is not None:
                if not (obj_sel() and ko_ in SEL["objs"] and SEL["t0"] <= t <= SEL["t1"]):
                    my_ = [e_ for e_ in ai_obj_edits(edits) if int(e_["obj"]) == ko_
                           and float(e_["t0"]) <= t <= float(e_["t1"])]
                    a_, b_ = (float(my_[-1]["t0"]), float(my_[-1]["t1"])) if my_ else obj_run(ko_, t)
                    SEL.update(on=True, lanes=[], objs=[ko_], t0=a_, t1=b_)
                    Z["t"] = a_; place_cur(); sel_changed()
                (menu_at(e) if menu else None)
                return
            j = y2lane(cv.canvasy(e.y))
            h_ = hit(e)
            if h_ is not None and not (SEL["on"] and SEL["t0"] <= t <= SEL["t1"]):
                hit_open(h_, e, menu)
                return
            inside = SEL["on"] and SEL["t0"] <= t <= SEL["t1"] and (
                SEL["lanes"] is None or (j is not None and lanes[j] in SEL["lanes"]))
            if not inside:
                if j is None:
                    return
                my_ = [e_ for e_ in edits if e_.get("lane") == lanes[j] and float(e_["t0"]) <= t <= float(e_["t1"])]
                if my_:
                    e_ = my_[-1]
                    SEL.update(on=True, lanes=[lanes[j]], t0=float(e_["t0"]), t1=float(e_["t1"]))
                    Z["t"] = SEL["t0"]; place_cur(); sel_changed()
                    (menu_at(e) if menu else None)
                    return
                a_, b_ = run_at(j, t)
                SEL.update(on=True, lanes=[lanes[j]], t0=a_, t1=b_)
                Z["t"] = a_; place_cur()
                sel_changed()
            (menu_at(e) if menu else None)

        def edits_here():
            if not SEL["on"]:
                return []
            wp_ = [e_ for e_ in edits if e_.get("lane") == "warp" and float(e_["t0"]) < SEL["t1"] - 0.01
                   and float(e_["t1"]) > SEL["t0"] + 0.01]
            if obj_sel():
                os_ = set(SEL["objs"])
                return [e_ for e_ in ai_obj_edits(edits) if int(e_["obj"]) in os_
                        and float(e_["t0"]) < SEL["t1"] - 0.01 and float(e_["t1"]) > SEL["t0"] + 0.01] + wp_
            ls_ = set(sel_lanes()) | {"warp"}
            return [e_ for e_ in edits if e_.get("lane") in ls_ and float(e_["t0"]) < SEL["t1"] - 0.01
                    and float(e_["t1"]) > SEL["t0"] + 0.01]

        def del_here():
            here = edits_here()
            if not here:
                info_v.set("Здесь нет ваших правок."); return
            ids_ = {id(e_) for e_ in here}
            edits[:] = [e_ for e_ in edits if id(e_) not in ids_]
            changed()
            info_v.set(f"Удалено правок: {len(here)} — здесь снова как предложил ИИ.")

        def all_lanes(e=None):
            if not SEL["on"]:
                return
            SEL["lanes"] = None
            sel_changed()
            if e is not None:
                menu_at(e)

        def menu_at(e):
            if PV["busy"]:
                return
            if obj_sel():
                obj_menu(e); return
            m = _LMenu(dlg, tearoff=0)
            m.add_command(label=sel_text(), state="disabled")
            if SEL["lanes"] is not None:
                m.add_command(label="На всех дорожках", command=lambda: all_lanes(e))
            m.add_separator()
            m.add_command(label="Оставить оригинал", command=lambda: apply_(0))
            m.add_command(label="Заменить речь", command=lambda: apply_(1))
            m.add_command(label="Взять из озвучки целиком", command=lambda: apply_(2))
            m.add_command(label="Убрать голос без замены", command=mute_voice)
            m.add_separator()
            m.add_command(label="ИИ: найти речь ещё раз", command=lambda: refind())
            m.add_command(label="ИИ: вернуть как было",
                          command=lambda: refind(restore=True))
            m.add_separator()
            warp_menu(m)
            m.add_separator()
            m.add_command(label="Голос как в озвучке", command=lambda: set_gain("match"))
            m.add_command(label="Голос громче на 3 дБ", command=lambda: set_gain("step", 3.0))
            m.add_command(label="Голос тише на 3 дБ", command=lambda: set_gain("step", -3.0))
            m.add_separator()
            m.add_command(label="▶ Как будет", command=lambda: play("res"))
            m.add_command(label="▶ Как будет, с запасом 3 с", command=lambda: play("res", 3.0))
            m.add_command(label="▶ Без русского", command=lambda: play("clean"))
            m.add_command(label="▶ Оригинал", command=lambda: play("en"))
            m.add_command(label="▶ Дубляж — ровно выделенное", command=lambda: play("ru"))
            m.add_command(label="■ Стоп", command=stop_here)
            m.add_command(label="Сохранить по объектам…", command=save_objs)
            m.add_command(label="Открыть папку «Прослушка»", command=open_lsn)
            m.add_command(label="Посмотреть с видео", command=lambda: play("res", video=True))
            if edits:
                m.add_separator()
                n_h = len(edits_here())
                if n_h:
                    m.add_command(label="Удалить правки на выделенном", command=del_here)
                m.add_command(label="Отменить последнюю правку", command=lambda: undo_())
            try:
                m.tk_popup(e.x_root, e.y_root)
            finally:
                m.grab_release()

        def wheel(e):
            if TM["on"]:
                keep_()
            if zwheel(e, cv):
                return
            if e.state & 0x0001:
                cv.xview_scroll(-1 if e.delta > 0 else 1, "pages" if abs(e.delta) >= 240 else "units")
                return
            xm = cv.canvasx(e.x)
            tm = x2t(xm)
            V["z"] = max(1.0, min(512.0, V["z"] * (1.5 if e.delta > 0 else 1 / 1.5)))
            W = W_()
            cv.configure(scrollregion=(0, 0, W, HH()))
            cv.xview_moveto(max(0.0, (t2x(tm) - e.x) / W))
            later()

        cv.bind("<ButtonPress-1>", press)
        cv.bind("<B1-Motion>", motion)
        cv.bind("<ButtonRelease-1>", release)
        cv.bind("<Button-3>", pick)
        cv.bind("<Double-Button-1>", lambda e: pick(e, menu=False))
        cv.bind("<Motion>", hover)
        cv.bind("<MouseWheel>", wheel)

        def zoom(f):
            if TM["on"]:
                keep_()
            tc = Z["t"] if Z["t"] is not None else x2t(cv.canvasx(cv.winfo_width() / 2))
            V["z"] = max(1.0, min(512.0, V["z"] * f))
            W = W_()
            cv.configure(scrollregion=(0, 0, W, HH()))
            cv.xview_moveto(max(0.0, (t2x(tc) - cv.winfo_width() / 2) / W))
            later()

        def goto(t):
            Z["t"] = t
            if V["z"] < 32:
                V["z"] = 32.0
            W = W_()
            cv.configure(scrollregion=(0, 0, W, HH()))
            cv.xview_moveto(max(0.0, (t2x(t) - cv.winfo_width() / 3) / W))
            later()

        if spots:
            sp_fr = ttk.Frame(area, style="Card.TFrame")
            sp_fr.pack(fill="x", pady=(sp(12), 0))
            ui_wrap_by_width(ttk.Label(sp_fr, text="Сомнительные места отмечены на шкале жёлтым. Выберите место и "
                                                   "прослушайте его.", style="Muted.TLabel", wraplength=sp(900),
                                       justify="left")).pack(anchor="w", fill="x")
            st.configure("Treeview", background=FIELD, fieldbackground=FIELD, foreground=TXT, rowheight=sp(24),
                         borderwidth=0)
            tvb_ = ttk.Frame(sp_fr, style="Card.TFrame")
            tvb_.pack(fill="x", pady=(sp(4), 0))
            tv = ttk.Treeview(tvb_, columns=("t", "w", "a"), show="headings", height=min(6, len(spots)))
            for c_, t_, w_, x_ in (("t", "Время", 150, False), ("w", "Что", 360, True), ("a", "Что сделать", 220, False)):
                tv.heading(c_, text=t_); tv.column(c_, width=sp(w_), minwidth=sp(80), stretch=x_, anchor="w")
            if len(spots) > 6:
                tsb_ = ttk.Scrollbar(tvb_, orient="vertical", command=tv.yview, style="Thin.Vertical.TScrollbar")
                tv.configure(yscrollcommand=tsb_.set)
                tsb_.pack(side="right", fill="y")
            for i_, sp_ in enumerate(spots):
                tv.insert("", "end", iid=str(i_), values=(f"{fmt_time(sp_['t0'])[:-3]} – {fmt_time(sp_['t1'])[:-3]}",
                                                         sp_["text"], AI_FIX.get(sp_.get("fix"), AI_FIX["keep"])))
            tv.pack(side="left", fill="x", expand=True)
            arow = flow_row(sp_fr, gap=sp(8), rowgap=sp(4))
            arow.pack(fill="x", pady=(sp(4), 0))
            arow.add(ttk.Label(arow, text="Для выбранного места:", style="Muted.TLabel"))
            fix_v = tk.StringVar()
            fix_keys = list(AI_FIX)
            cb = ttk.Combobox(arow, textvariable=fix_v, values=[AI_FIX[k_] for k_ in fix_keys], state="readonly",
                              width=32)
            arow.add(cb, keep=True)

            def sel_spot(e=None):
                s_ = tv.selection()
                if not s_:
                    return
                sp_ = spots[int(s_[0])]
                if TM["on"]:
                    keep_()
                SEL.update(on=True, lanes=None, t0=sp_["t0"], t1=max(sp_["t1"], sp_["t0"] + 0.5))
                sel_changed()
                fix_v.set(AI_FIX.get(sp_.get("fix"), AI_FIX["keep"]))
                goto(sp_["t0"])
                info_v.set(f"{fmt_time(sp_['t0'])} – {fmt_time(sp_['t1'])}: {sp_['text']}")

            def set_fix(e=None):
                s_ = tv.selection()
                if not s_:
                    return
                k_ = fix_keys[[AI_FIX[x_] for x_ in fix_keys].index(fix_v.get())]
                sp_ = spots[int(s_[0])]
                sp_["fix"] = k_
                edits_keep()
                tv.item(s_[0], values=(tv.item(s_[0], "values")[0], sp_["text"], AI_FIX[k_]))
            tv.bind("<<TreeviewSelect>>", sel_spot)
            cb.bind("<<ComboboxSelected>>", set_fix)

        gb = flow_row(area, gap=sp(8), rowgap=sp(4))
        gb.pack(fill="x", pady=(sp(8), sp(4)))
        legend_build(area)
        gb.add(ttk.Label(gb, text="Время:", style="Muted.TLabel"))
        go_e = ttk.Entry(gb, width=10)
        gb.add(go_e, keep=True)

        def go_():
            t_ = parse_tc(go_e.get())
            if t_ is None:
                messagebox.showwarning("План ИИ", "Время, например 1:11:12", parent=dlg); return
            if TM["on"]:
                keep_()
            goto(max(0.0, min(dur, t_)))
            j_ = 0
            info_v.set(describe(Z["t"], j_) + "   (правая кнопка по фрагменту — выделить его)")
        gb.add(Btn(gb, text="Перейти", command=go_), gap=sp(4), keep=True)
        go_e.bind("<Return>", lambda e: go_())
        gb.add(tip(Btn(gb, text="−", command=lambda: zoom(1 / 2), width=3), "Уменьшить масштаб карты."), gap=sp(16))
        gb.add(tip(Btn(gb, text="+", command=lambda: zoom(2.0), width=3), "Увеличить масштаб карты."), gap=sp(4))
        gb.add(Btn(gb, text="Весь фильм", command=lambda: (V.update(z=1.0), cv.xview_moveto(0), later())), gap=sp(4))
        ob_b = ui_tip_as(Btn(gb, text="Каналы и объекты", kind="toggle", command=lambda: obj_toggle()),
                         "Каналы и объекты")
        gb.add(ob_b, gap=sp(16))
        LY.setdefault("len", True)
        LYV = {k_: tk.BooleanVar(value=bool(LY[k_])) for k_ in ("en", "ru", "risk", "fc", "hatch", "edits", "marks",
                                                                "cmp", "len")}
        CMV = tk.StringVar(value=CM["mode"])
        OBV = tk.BooleanVar(value=False)

        def apply_layers():
            nonlocal TOP, H
            for k_, v_ in LYV.items():
                LY[k_] = bool(v_.get())
            TOP = px(24)
            geom()
            lc_lanes()
            try:
                cmp_layout()
            except Exception:
                pass
            if OBV.get() != OBJ["open"]:
                obj_toggle(OBV.get())
            else:
                obj_resize()

        def layers_menu():
            OBV.set(OBJ["open"])
            CMV.set(CM["mode"])
            m = _LMenu(dlg, tearoff=0)
            for k_, t_ in (("en", "Английская речь — на полосах (голубая, верх)"),
                           ("ru", "Русская речь — на полосах (жёлтая, низ)"),
                           ("risk", "Голос в громком звуке — красная черта над полосой"),
                           ("len", "Английское слово длиннее русского — розовые метки над полосами")):
                m.add_checkbutton(label=t_, variable=LYV[k_], command=apply_layers)
            m.add_checkbutton(label="Каналы и объекты", variable=OBV, command=apply_layers)
            m.add_checkbutton(label="Сравнение дорожек (под объектами — выделенные места / объекты)", variable=LYV["cmp"],
                              command=apply_layers)
            m.add_radiobutton(label="   сравнение — громкостью", value="db", variable=CMV, command=lambda: (
                CM.update(mode=CMV.get()), cmp_labels(), later()))
            m.add_radiobutton(label="   сравнение — волнами", value="wave", variable=CMV, command=lambda: (
                CM.update(mode=CMV.get()), cmp_labels(), later()))
            m.add_separator()
            for k_, t_ in (("fc", "Голос тонет / торчит (оранжевое)"), ("hatch", "Эхо центра (штриховка)"),
                           ("edits", "Ваши правки (черты)"), ("marks", "Метки проверки (фиолетовые, жёлтые)")):
                m.add_checkbutton(label=t_, variable=LYV[k_], command=apply_layers)
            try:
                m.tk_popup(ly_b.winfo_rootx(), ly_b.winfo_rooty() + ly_b.winfo_height())
            finally:
                m.grab_release()
        ly_b = ui_tip_as(Btn(gb, text="Слои", icon="down", command=layers_menu), "Слои")
        gb.add(ly_b)

        NAV_KINDS = []
        if qsp:
            NAV_KINDS.append(("qa", "Английский по прошлой проверке (фиолетовые метки)"))
        NAV_KINDS += [("lowC", "Голос тонет — центр (оранжевое)"), ("low", "Голос тонет — все места"),
                      ("high", "Голос торчит (оранжевое)")]
        if spots:
            NAV_KINDS.append(("spot", "Сомнительные места (жёлтые метки)"))
        NAV_KINDS += [("gap", "Серые дырки в центре, озвучка там другая"),
                      ("risk", "Голос в громком звуке (красное)"),
                      ("len", "Английское слово длиннее русского (розовое)"), ("edit", "Правки (мои и самой программы)")]
        try:
            _z = _npz_read(mp_)
            _jc = lanes.index("C")
            GAPX = {"xr": 10 * np.log10(np.maximum(_z["X"][_jc], 1e-30) /
                                        np.maximum(np.maximum(_z["E"][_jc], _z["D"][_jc]), 1e-30)),
                    "E": np.asarray(_z["E"][_jc], float)}
        except Exception:
            GAPX = None
        NV = {"i": -1, "items": []}

        def runs_of(mask):
            out_, i_ = [], 0
            idx_ = np.flatnonzero(mask)
            if not len(idx_):
                return out_
            br_ = np.flatnonzero(np.diff(idx_) > 1)
            st_ = np.concatenate([[idx_[0]], idx_[br_ + 1]])
            en_ = np.concatenate([idx_[br_], [idx_[-1]]]) + 1
            return list(zip(st_.tolist(), en_.tolist()))

        def nav_items(kind):
            it = []
            if kind == "qa":
                it = [("C" if "C" in lanes else None, q_["t"], min(dur, q_["t"] + 5.0),
                       f"центр похож на английский {q_['en']:.2f}, на русский {q_['ru']:.2f}") for q_ in qsp]
            elif kind in ("low", "lowC", "high") and FCD["d"] is not None:
                for j_, g in enumerate(lanes):
                    if kind == "lowC" and g != "C":
                        continue
                    d_ = FCD["d"][j_]
                    m_ = (d_ > AI_FC_DB) if kind == "high" else (d_ < -AI_FC_DB)
                    for i0, i1 in runs_of(m_):
                        it.append((g, i0 / 2, i1 / 2, f"голос к фону {float(np.median(d_[i0:i1])):+.1f} дБ "
                                                      "против озвучки"))
            elif kind == "spot":
                it = [(None, sp_["t0"], max(sp_["t1"], sp_["t0"] + 0.5), sp_["text"]) for sp_ in spots]
            elif kind == "gap" and "C" in lanes:
                a_ = ACT["a"][lanes.index("C")]
                for i0, i1 in runs_of(a_ == AI_KEEP):
                    if not (i0 > 0 and i1 < nb and i1 - i0 <= 6 and a_[i0 - 1] != AI_KEEP and a_[i1] != AI_KEEP):
                        continue
                    if GAPX is None or np.any((GAPX["xr"][i0:i1] > 2) & (GAPX["E"][i0:i1] > 1e-5 * AI_BLK)):
                        it.append(("C", i0 / 2, i1 / 2, "серое между заменой — если тут слышен английский: "
                                                         "«Замена речи» или «Из озвучки»"))
            elif kind == "risk" and RK is not None:
                for i0, i1 in runs_of(RK[0] > AI_RISK_DB):
                    if i1 - i0 < 2:
                        continue
                    j_ = int(np.bincount(RK[1][i0:i1]).argmax())
                    it.append((lanes[j_], i0 / 2, i1 / 2, f"голос в громком звуке ({names.get(lanes[j_], lanes[j_])}: "
                                                         f"фон {float(np.median(RK[0][i0:i1])):+.0f} дБ к речи) — "
                                                         "послушайте «Без русского»"))
            elif kind == "len":
                it = [(None, max(0.0, lm_[0]), min(dur, lm_[1]),
                       f"английское слово {lm_[2]:.2f} с, русское {lm_[3]:.2f} с — правая кнопка по рамке → "
                       "«Русское слово — по длине и месту английского»") for lm_ in LM["marks"]]
            elif kind == "edit":
                it = [(("obj", int(e_["obj"])) if e_.get("lane") == "obj" else
                       (None if e_.get("lane") == "warp" else e_["lane"]), float(e_["t0"]),
                       float(e_["t1"]), tx_) for e_, tx_ in zip(edits, ai_edits_text(edits))]
            return sorted(it, key=lambda x_: (x_[1], str(x_[0] or "")))

        nf = flow_row(area, gap=sp(8), rowgap=sp(4))
        nf.pack(fill="x", pady=(sp(12), 0), before=gb)
        nf.add(ttk.Label(nf, text="Переход:", style="Card.TLabel"))
        nav_v = tk.StringVar(value=NAV_KINDS[0][1])
        nav_cb = ttk.Combobox(nf, textvariable=nav_v, values=[k_[1] for k_ in NAV_KINDS], state="readonly", width=50)
        nf.add(nav_cb, keep=True)
        nf.add(tip(Btn(nf, text="◀", width=3, command=lambda: nav_go(-1)), "К предыдущему месту выбранного вида."))
        nav_n = tk.StringVar(value="")
        nf.add(ttk.Label(nf, textvariable=nav_n, style="Card.TLabel", width=15, anchor="center"), gap=sp(4), keep=True)
        nf.add(tip(Btn(nf, text="▶", width=3, command=lambda: nav_go(1)), "К следующему месту выбранного вида."),
               gap=sp(4), keep=True)
        auto_play = tk.BooleanVar(value=False)
        nf.add(ui_tip_as(ttk.Checkbutton(nf, text="Сразу воспроизводить «Как будет»", variable=auto_play),
                         "сразу слушать «Как будет»"), gap=sp(16))

        def nav_kind():
            if nav_v.get() in NAV_LBL:
                return NAV_LBL[nav_v.get()]
            return next((k_ for k_, t_ in NAV_KINDS if t_ == nav_v.get()), NAV_KINDS[0][0])

        def nav_refresh(keep_pos=True):
            t_cur = SEL["t0"] if (keep_pos and SEL["on"]) else (Z["t"] if Z["t"] is not None else -1.0)
            NV["items"] = nav_items(nav_kind())
            n_ = len(NV["items"])
            NV["i"] = -1 if n_ == 0 else max(-1, sum(1 for x_ in NV["items"] if x_[1] < t_cur - 0.01) - 1)
            nav_n.set(f"{n_} мест" if n_ else "нет таких мест")

        def nav_go(step_):
            if PV["busy"]:
                return
            if TM["on"]:
                keep_()
            if not NV["items"]:
                nav_refresh()
            n_ = len(NV["items"])
            if not n_:
                info_v.set("Поиск таких мест — подождите немного." if nav_kind() == "len" and not LM["done"]
                           else "Таких мест нет."); return
            NV["i"] = (NV["i"] + step_) % n_
            g, t0_, t1_, txt_ = NV["items"][NV["i"]]
            if isinstance(g, tuple):
                obj_toggle(True)
                SEL.update(on=True, lanes=[], objs=[g[1]], t0=t0_, t1=max(t1_, t0_ + 0.5))
            else:
                SEL.update(on=True, lanes=None if g is None else [g], t0=t0_, t1=max(t1_, t0_ + 0.5))
            sel_changed()
            goto(t0_)
            nav_n.set(f"{NV['i'] + 1} из {n_}")
            info_v.set(f"{sel_text()[10:]}: {txt_}. Что сделать — кнопки ниже или правая кнопка по рамке.")
            if auto_play.get():
                play("res")
        nav_cb.bind("<<ComboboxSelected>>", lambda e: (nav_refresh(False), nav_go(1)))

        def nav_counts():
            cur_ = nav_kind()
            labs = []
            for k_, t_ in NAV_KINDS:
                try:
                    labs.append(f"{t_} — {len(nav_items(k_))}" + (" (поиск…)" if k_ == "len" and not LM["done"]
                                                                   else ""))
                except Exception:
                    labs.append(t_)
            NAV_LBL.clear(); NAV_LBL.update({lb_: k_ for (k_, _), lb_ in zip(NAV_KINDS, labs)})
            nav_cb.configure(values=labs)
            nav_v.set(next(lb_ for lb_, k_ in NAV_LBL.items() if k_ == cur_))
        NAV_LBL = {}

        QN = {"i": -1}

        def q_go(step_):
            if not qsp:
                return
            if TM["on"]:
                keep_()
            QN["i"] = (QN["i"] + step_) % len(qsp)
            q_ = qsp[QN["i"]]
            SEL.update(on=True, lanes=["C"] if "C" in lanes else None, t0=q_["t"], t1=min(dur, q_["t"] + 5.0))
            sel_changed()
            goto(q_["t"])
            info_v.set(f"Место {QN['i'] + 1} из {len(qsp)}: {fmt_time(q_['t'])[:-3]} – {fmt_time(q_['t'] + 5)[:-3]}, "
                       f"центр похож на английский {q_['en']:.2f}, на русский {q_['ru']:.2f} ({qsrc}). Послушайте "
                       "«Как будет» / «Оригинал»; если английский слышен — расширьте замену или «Из озвучки».")

        def listen():
            t = SEL["t0"] if SEL["on"] else Z["t"]
            if t is None:
                messagebox.showinfo("План ИИ", "Сначала нажмите на дорожку — на нужное место.", parent=dlg); return
            a_ = max(0.0, t - 5)
            args = [data["film"], "--start", f"{a_:.3f}", "--len", "20", "--auto", "1", "--track", str(data["track"]),
                    "--dub", data["dub"], "--dub-idx", str(data["dub_idx"])]
            run_window("--atmosview", args, "Карта Atmos", dlg)
        if data.get("atmos_track", True):
            gb.add(Btn(gb, text="Карта Atmos", command=listen), gap=sp(16))

        PV = {"proc": None, "busy": False, "t0": 0.0, "txt": ""}
        if data.get("film") and find_mpv():
            video_crop_async(data["film"], log_tag="план")

        def lane_pan(g, layout):
            l_ = (layout or "").lower()
            if g == "C":
                return "FC"
            if g in ("FL", "FR"):
                return g
            side, back = ("SL", "BL") if g == "SL" else ("SR", "BR")
            if "7.1" in l_:
                return f"0.71*{side}+0.71*{back}"
            if "side" in l_:
                return side
            if l_.startswith(("5.1", "5.0", "quad")):
                return back
            return None

        def stream_layout(inf, idx):
            try:
                st_ = next(x_ for x_ in inf["streams"] if x_.get("index") == idx)
                return st_.get("channel_layout") or {8: "7.1", 6: "5.1(side)"}.get(int(st_.get("channels") or 0), "")
            except Exception:
                return ""
        BUSY_W = []

        def busy_tick():
            if not PV["busy"]:
                return
            try:
                spin_ = "◐◓◑◒"[int(time.time() * 4) % 4]
                busy_v.set(f"{spin_}  {PV['txt']}  {int(time.time() - PV['t0'])} с" +
                           (" — остановка…" if CANCEL.is_set() else
                            " — подождите (прервать — «■ Стоп» или «Остановить работу»)"))
                dlg.after(250, busy_tick)
            except Exception:
                pass

        def set_busy(on, txt=""):
            PV["busy"] = on
            for w_ in BUSY_W + acts:
                try: w_.configure(state="disabled" if on else "normal")
                except Exception: pass
            try:
                dlg.configure(cursor="watch" if on else "")
                cv.configure(cursor="watch" if on else "crosshair")
            except Exception:
                pass
            try:
                b_stop.configure(state="normal" if on or PLAY["on"] else "disabled")
                b_close.configure(text="Остановить работу" if on else "Остановить")
            except Exception:
                pass
            if on:
                CANCEL.clear()
                PV["t0"], PV["txt"] = time.time(), txt
                busy_l.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, sp(6)))
                try: busy_pb.start(12)
                except Exception: pass
                busy_tick()
            else:
                try: busy_pb.stop()
                except Exception: pass
                busy_l.grid_remove()
                if not SEL["on"]:
                    for w_ in acts:
                        try: w_.configure(state="disabled")
                        except Exception: pass

        PLAY = {"on": False, "t0": 0.0, "t1": 0.0, "st": 0.0, "title": ""}

        def stop_here(msg=True):
            if PV.get("busy") and msg:
                CANCEL.set()
                info_v.set("■ Остановка работы…")
                return
            if PLAY["on"]:
                snd_stop()
            was_ = PLAY["on"]
            PLAY["on"] = False
            try:
                b_stop.configure(state="disabled")
            except Exception:
                pass
            if was_ and msg:
                info_v.set(f"■ Остановлено на {fmt_ms(Z['t'] or 0.0)}")

        def fmt_ms(t):
            t = max(0.0, float(t))
            h_, r_ = divmod(t, 3600)
            m_, s_ = divmod(r_, 60)
            return (f"{int(h_)}:" if dur >= 3600 else "") + f"{int(m_):02d}:{s_:06.3f}"

        def save_objs():
            if not SEL["on"]:
                messagebox.showinfo("План ИИ", "Сначала выделите фрагмент на карте.", parent=dlg); return
            if PV["busy"]:
                return
            nk_ = len(OBJ["names"] or [])
            if not nk_:
                messagebox.showinfo("План ИИ", "Каналы и объекты ещё не прочитаны — подождите немного.", parent=dlg)
                return
            d_ = tk.Toplevel(dlg)
            d_.title("Сохранить по объектам")
            d_.configure(bg=CARD)
            d_.transient(dlg)
            f_ = ttk.Frame(d_, style="Card.TFrame", padding=sp(16))
            f_.pack(fill="both", expand=True)
            ttk.Label(f_, text=f"Фрагмент {fmt_time(SEL['t0'])[:-1]} – {fmt_time(SEL['t1'])[:-1]}", style="H1.TLabel").pack(
                anchor="w")
            ttk.Label(f_, text="Каждый отмеченный объект или канал сохраняется отдельным файлом в папку «Прослушка».",
                      style="Muted.TLabel", wraplength=sp(520), justify="left").pack(anchor="w", pady=(sp(4), sp(8)))
            g_ = ttk.Frame(f_, style="Card.TFrame")
            g_.pack(anchor="w")
            pre_ = set(int(k_) for k_ in SEL["objs"]) if obj_sel() else set()
            vs_ = []
            for k_ in range(nk_):
                if (OBJ["names"][k_] or "").upper() == "LFE":
                    continue
                v_ = tk.BooleanVar(value=(k_ in pre_) if pre_ else True)
                ttk.Checkbutton(g_, text=oname(k_), variable=v_).grid(row=len(vs_) // 4, column=len(vs_) % 4,
                                                                     sticky="w", padx=(0, sp(12)), pady=1)
                vs_.append((k_, v_))
            ab_ = ttk.Frame(f_, style="Card.TFrame")
            ab_.pack(anchor="w", pady=(sp(4), 0))
            Btn(ab_, text="Все", command=lambda: [v_.set(True) for _, v_ in vs_]).pack(side="left")
            ui_tip_as(Btn(ab_, text="Снять все", command=lambda: [v_.set(False) for _, v_ in vs_]),
                      "Ничего").pack(side="left", padx=sp(8))
            ttk.Separator(f_).pack(fill="x", pady=sp(8))
            kinds_ = [("en", "Оригинал", tk.BooleanVar(value=True)), ("clean", "Без русского", tk.BooleanVar(value=True)),
                      ("res", "Как будет", tk.BooleanVar(value=False))]
            kf_ = ttk.Frame(f_, style="Card.TFrame")
            kf_.pack(anchor="w")
            for _, t_, v_ in kinds_:
                ttk.Checkbutton(kf_, text=t_, variable=v_).pack(side="left", padx=(0, sp(12)))
            dub_v = tk.BooleanVar(value=False)
            ttk.Checkbutton(f_, text="И дубляж целиком (в озвучке объектов нет)", variable=dub_v).pack(anchor="w",
                                                                                                    pady=(sp(4), 0))
            stp_v = tk.BooleanVar(value=False)
            cb_stp = ttk.Checkbutton(f_, text="И «Без русского» по шагам сборки (каждый шаг — отдельным файлом)",
                                     variable=stp_v)
            cb_stp.pack(anchor="w", pady=(sp(4), 0))
            try:
                cb_stp._tip = ("Для каждого отмеченного объекта сохраняется звук после каждого шага сборки — видно, на "
                            "каком шаге пропадает звук или остаётся английский. Папка «Шаги …» в «Прослушке».")
            except Exception:
                pass
            ttk.Separator(f_).pack(fill="x", pady=sp(8))
            sep_v = tk.StringVar(value="sep")
            ttk.Radiobutton(f_, text="Каждый объект отдельным файлом", variable=sep_v, value="sep").pack(anchor="w")
            ttk.Radiobutton(f_, text="Все отмеченные вместе, одним файлом", variable=sep_v, value="one").pack(
                anchor="w", pady=(sp(4), 0))

            def go_():
                ks_ = [k_ for k_, v_ in vs_ if v_.get()]
                kd_ = [k for k, _, v_ in kinds_ if v_.get()]
                if not ks_ or not (kd_ or dub_v.get() or stp_v.get()):
                    messagebox.showinfo("Сохранить по объектам", "Отметьте хотя бы один объект и что сохранить.",
                                        parent=d_)
                    return
                d_.destroy()
                jobs = ([(kd, [k_]) for kd in kd_ for k_ in ks_] if sep_v.get() == "sep" else
                        [(kd, list(ks_)) for kd in kd_])
                tot_ = len(jobs)
                st_ = {"ok": 0, "bad": 0}

                def next_(res=True):
                    if res is None:
                        info_v.set(f"■ Остановлено: сохранено {st_['ok']} из {tot_}"); return
                    if res is True:
                        st_["ok"] += 1
                    elif res is False:
                        st_["bad"] += 1
                    if not jobs:
                        PV["bx"], PV["bxk"] = None, None
                        info_v.set(f"Сохранено в «Прослушку»: {st_['ok']} из {tot_}" +
                                   (f", не собралось: {st_['bad']}" if st_["bad"] else "") +
                                   ". Правая кнопка → «Открыть папку «Прослушка»».")
                        try:
                            act_log("план ИИ", f"сохранить по объектам: {st_['ok']} из {tot_}")
                        except Exception:
                            pass
                        return
                    kd, only = jobs.pop(0)
                    if kd == "__steps__":
                        steps_job(only, lambda r_: dlg.after(10, lambda: next_(r_)))
                        return
                    info_v.set(f"Сохранение {tot_ - len(jobs)} из {tot_}: «{dict((k, t) for k, t, _ in kinds_)[kd]}» — "
                               + (oname(only[0]) if len(only) == 1 else f"{len(only)} объектов вместе"))
                    dlg.after(10, lambda: play(kd, only_force=only, then=lambda r_: dlg.after(10, lambda: next_(r_))))
                if dub_v.get():
                    play("ru")
                if stp_v.get():
                    if jobs:
                        jobs.append(("__steps__", list(ks_)))
                    else:
                        steps_job(list(ks_), lambda r_: None)
                        return
                next_("start")
            bb_ = ttk.Frame(f_, style="Card.TFrame")
            bb_.pack(fill="x", pady=(sp(16), 0))
            Btn(bb_, text="Сохранить", kind="primary", command=go_).pack(side="right")
            Btn(bb_, text="Отмена", command=d_.destroy).pack(side="right", padx=(0, sp(8)))
            d_.bind("<Escape>", lambda e: d_.destroy())
            d_.update_idletasks()
            try:
                center_on(d_, dlg)
            except Exception:
                try:
                    d_.geometry(f"+{dlg.winfo_rootx() + sp(160)}+{dlg.winfo_rooty() + sp(120)}")
                except Exception:
                    pass

        def steps_job(ks_, then_):
            t0, t1 = float(SEL["t0"]), float(SEL["t1"])
            tag_ = f"{fmt_time(t0)[:-1]} – {fmt_time(t1)[:-1]}".replace(":", "-")
            out_ = os.path.join(data["work"], "Прослушка", f"Шаги {tag_}")
            set_busy(True, f"Сборка «Без русского» по шагам {fmt_time(t0)[:-3]} – {fmt_time(t1)[:-3]}")
            t_st = time.time()
            try:
                act_log("план ИИ", f"по шагам: {fmt_time(t0)} – {fmt_time(t1)}, объекты {', '.join(oname(k_) for k_ in ks_)}")
            except Exception:
                pass

            def work_():
                err = None
                tmp_ = os.path.join(out_, "_tmp.wav")
                try:
                    os.makedirs(out_, exist_ok=True)
                    ai_preview(data["atmos"], data["tools"], data["dub"], data["dub_idx"], data["pans"], data["delays"],
                               data["work"], ACT["a"].copy(), lanes, t0, t1, tmp_, gain_db=data.get("gain", 0.0),
                               fixes=ai_fix_all(spots, nb, lanes, edits), only=list(ks_), no_ru=True,
                               cancel=CANCEL, steps={"dir": out_, "ks": [int(k_) for k_ in ks_], "tag": tag_})
                except Cancelled:
                    err = "__cancel__"
                except Exception as ex:
                    import traceback as _tb
                    err = str(ex) or type(ex).__name__
                    try:
                        act_log("план ИИ", f"по шагам не собралось: {_tb.format_exc()[-2000:]}")
                    except Exception:
                        pass
                for f_ in (tmp_, os.path.splitext(tmp_)[0] + " — стерео.wav"):
                    try: os.remove(f_)
                    except Exception: pass

                def done__():
                    set_busy(False)
                    if err == "__cancel__":
                        info_v.set("■ Остановлено — по шагам не собрано"); then_(None); return
                    if err:
                        info_v.set("По шагам не собралось: " + err[-300:]); then_(False); return
                    try:
                        act_log("план ИИ", f"по шагам: готово за {time.time() - t_st:.0f} с")
                    except Exception:
                        pass
                    info_v.set(f"По шагам сохранено в «Прослушка» → «Шаги {tag_}».")
                    then_(True)
                try:
                    back_(done__)
                except Exception:
                    pass
            threading.Thread(target=work_, daemon=True).start()

        def open_lsn():
            d_ = os.path.join(data["work"], "Прослушка")
            if os.path.isdir(d_):
                open_folder(d_)
            else:
                info_v.set("«Прослушка» пока пуста: файлы появятся после первого прослушивания.")

        def play_here(wav_, t0_, t1_, title):
            stop_here(False)
            try:
                snd_play(wav_)
            except Exception as ex_:
                messagebox.showerror("План ИИ", str(ex_), parent=dlg); return
            PLAY.update(on=True, t0=t0_, t1=t1_, st=time.time(), title=title)
            try:
                b_stop.configure(state="normal")
            except Exception:
                pass
            play_tick()

        def play_tick():
            if not PLAY["on"]:
                return
            try:
                if not dlg.winfo_exists():
                    return
            except Exception:
                return
            t_ = PLAY["t0"] + (time.time() - PLAY["st"])
            if t_ >= PLAY["t1"]:
                PLAY["on"] = False
                Z["t"] = PLAY["t0"]; place_cur()
                try:
                    b_stop.configure(state="disabled")
                except Exception:
                    pass
                info_v.set(f"▶ {PLAY['title']}: {fmt_ms(PLAY['t0'])} – {fmt_ms(PLAY['t1'])} — сыграно. Ещё раз — "
                           "та же кнопка (уже собрано, сразу).")
                return
            Z["t"] = t_
            place_cur()
            try:
                x_ = t2x(t_) - cv.canvasx(0)
                if x_ < 0 or x_ > cv.winfo_width() - px(20):
                    cv.xview_moveto(max(0.0, (t2x(t_) - cv.winfo_width() * 0.1) / W_()))
                    later()
            except Exception:
                pass
            info_v.set(f"▶ {PLAY['title']}   {fmt_ms(t_)}   ({fmt_ms(PLAY['t0'])} – {fmt_ms(PLAY['t1'])})")
            dlg.after(30, play_tick)

        def ask_pieces(len_s):
            import math as _m
            n_ = int(_m.ceil(len_s / AI_PV_PIECE))
            rate_ = PV.get("rate")
            w_ = tk.Toplevel(dlg)
            w_.title("Собрать выделенное")
            w_.transient(dlg)
            w_.resizable(False, False)
            fr_ = ttk.Frame(w_, padding=sp(16), style="Card.TFrame")
            fr_.pack(fill="both", expand=True)
            v_ = tk.IntVar(value=n_)
            est_ = tk.StringVar()

            def upd(*_a):
                try:
                    k_ = max(1, min(n_, int(v_.get())))
                except Exception:
                    k_ = n_
                est_.set(f"Будет собрано {fmt_time(min(len_s, k_ * AI_PV_PIECE))[:-3]}"
                         + (f", примерно {fmt_dur_short(rate_ * min(len_s, k_ * AI_PV_PIECE))}" if rate_ else ""))
            frw_ = ("фрагмент" if n_ % 10 == 1 and n_ % 100 != 11 else
                    "фрагмента" if 2 <= n_ % 10 <= 4 and not 12 <= n_ % 100 <= 14 else "фрагментов")
            ttk.Label(fr_, text=f"Выделено {fmt_time(len_s)[:-3]} — это {n_} {frw_} по 1 минуте.\n"
                                "Сколько собрать подряд с начала выделенного (сразу, одним заходом)?",
                      style="Card.TLabel", justify="left").pack(anchor="w")
            rw_ = ttk.Frame(fr_, style="Card.TFrame")
            rw_.pack(anchor="w", pady=(sp(12), sp(4)))
            sb_ = ttk.Spinbox(rw_, from_=1, to=n_, textvariable=v_, width=6, command=upd)
            sb_.pack(side="left")
            ttk.Label(rw_, text=f"из {n_}", style="Card.TLabel").pack(side="left", padx=(sp(8), 0))
            ttk.Label(fr_, textvariable=est_, style="Muted.TLabel").pack(anchor="w")
            v_.trace_add("write", upd)
            upd()
            res_ = {"k": 0}

            def ok_(k_=None):
                try:
                    res_["k"] = max(1, min(n_, int(v_.get() if k_ is None else k_)))
                except Exception:
                    res_["k"] = 0
                w_.destroy()
            bb_ = ttk.Frame(fr_, style="Card.TFrame")
            bb_.pack(fill="x", pady=(sp(16), 0))
            Btn(bb_, text="Всё", command=lambda: ok_(n_)).pack(side="left")
            tip(Btn(bb_, text="Собрать", kind="primary", command=ok_),
                "Собрать столько фрагментов, сколько указано.").pack(side="right")
            Btn(bb_, text="Отмена", command=w_.destroy).pack(side="right", padx=(0, sp(8)))
            w_.bind("<Return>", lambda e: ok_())
            w_.bind("<Escape>", lambda e: w_.destroy())
            try:
                w_.grab_set()
            except Exception:
                pass
            sb_.focus_set()
            dlg.wait_window(w_)
            return res_["k"]

        def play(kind, pad=0.0, video=False, only_force=None, then=None):
            if PV["busy"]:
                return
            if SEL["on"]:
                t0 = max(0.0, SEL["t0"] - pad)
                t1 = min(dur, SEL["t1"] + pad)
                if t1 - t0 > AI_PV_PIECE + 0.5 and kind in ("res", "clean") and then is None:
                    k_ = ask_pieces(t1 - t0)
                    if not k_:
                        return
                    t1 = min(t1, t0 + k_ * AI_PV_PIECE)
            elif Z["t"] is not None:
                t0, t1 = max(0.0, Z["t"] - 3.0), min(dur, Z["t"] + 7.0)
            else:
                messagebox.showinfo("План ИИ", "Сначала нажмите на дорожку — на нужное место.", parent=dlg); return
            if "inf" not in PV:
                try:
                    PV["inf"] = ffprobe_json(data["tools"]["ffprobe"], data["film"])
                except Exception:
                    PV["inf"] = None
            inf = PV["inf"]
            n_a = sum(1 for x_ in inf["streams"] if x_.get("codec_type") == "audio") if inf else 1
            base = None
            if video:
                mpv = find_mpv()
                if not mpv:
                    messagebox.showinfo("План ИИ", "Нужен плеер mpv: откройте «Инструменты» → «Скачать всё нужное».",
                                        parent=dlg)
                    return
                seg_lua = os.path.join(data["work"], "ai_segment.lua")
                try:
                    with open(seg_lua, "w", encoding="utf-8") as fl_:
                        fl_.write(SEG_LUA)
                except Exception:
                    seg_lua = None
                base = [mpv, data["film"], f"--start={t0:.3f}", "--pause",
                        "--force-window=yes", "--keep-open=yes", "--osd-level=1",
                        f"--osd-playing-msg={fmt_time(t0)[:-1]} – {fmt_time(t1)[:-1]}: нажмите ▶ или пробел — "
                        "в конце вернётся в начало фрагмента", "--osd-duration=4000"]
                base += mpv_crop_args(mpv, data["film"])
                if seg_lua:
                    base += [f"--script={seg_lua}", f"--script-opts=seg-a={t0:.3f},seg-b={t1:.3f}"]
                else:
                    base += [f"--end={t1:.3f}"]

            solo = None
            if SEL["on"] and SEL["lanes"] is not None and len(SEL["lanes"]) == 1 and solo_v.get():
                solo = SEL["lanes"][0]
            only_ = sorted(int(k_) for k_ in SEL["objs"]) if (obj_sel() and solo_v.get()) else None
            if only_force is not None:
                only_ = list(only_force) or None
                solo = None

            def run_(extra, title, layout=""):
                stop_here(False)
                try:
                    if PV.get("proc") is not None and PV["proc"].poll() is None:
                        PV["proc"].kill()
                except Exception:
                    pass
                af_ = []
                if solo:
                    e_ = lane_pan(solo, layout)
                    if e_:
                        af_ = [f"--af=lavfi=[pan=stereo|c0={e_}|c1={e_}]"]
                        title = f"{title} — только {names.get(solo, solo)}"
                try:
                    PV["proc"] = subprocess.Popen(base + extra + af_ + [f"--title={title}"], creationflags=NOWIN)
                except Exception as ex:
                    messagebox.showerror("План ИИ", str(ex), parent=dlg)

            lsn_ = os.path.join(data["work"], "Прослушка")
            os.makedirs(lsn_, exist_ok=True)

            def lsn_name(kw, who):
                nm_ = f"{kw} — {who} — {fmt_time(t0)[:-1]} – {fmt_time(t1)[:-1]}".replace(":", "-")
                nm_ = "".join(c_ for c_ in nm_ if c_ not in '\\/*?"<>|')
                return os.path.join(lsn_, nm_)

            who_obj = ("все" if not only_ else ", ".join(oname(k_) for k_ in only_) if len(only_) <= 4
                       else f"{len(only_)} объектов")
            who_solo = (f"только {names.get(solo, solo)}" if solo else "")

            def run_wav(wav_, title):
                if video:
                    run_([f"--audio-file={wav_}", f"--aid={n_a + 1}",
                          f"--audio-delay={t0 + data.get('atmos_D', 0) / 48000:.4f}"], title, "7.1")
                    return
                try:
                    st_ = os.path.splitext(wav_)[0] + (f" — {who_solo}" if who_solo else "") + " — стерео.wav"
                    if not wav_.endswith("стерео.wav"):
                        ai_wav_stereo(wav_, st_, solo=solo)
                    else:
                        st_ = wav_
                    play_here(st_, t0, t1, title + (f" — только {names.get(solo, solo)}" if solo else ""))
                except Exception as ex:
                    messagebox.showerror("План ИИ", f"Не удалось сыграть: {ex}", parent=dlg)

            onm_ = (" — только " + ", ".join(oname(k_) for k_ in only_)) if only_ else ""
            if kind == "ru" and only_:
                info_v.set("В дубляже нет объектов (он 7.1 или 5.1) — дубляж воспроизводится целиком.")
            if video and kind == "en" and not only_:
                run_([f"--aid={audio_order(inf, data['track']) if inf else 1}"], "Оригинал",
                     stream_layout(inf, data["track"]) if inf else "7.1")
                return
            if video and kind == "ru":
                if data["dub"] == data["film"] and inf:
                    run_([f"--aid={audio_order(inf, data['dub_idx'])}"], "Дубляж", stream_layout(inf, data["dub_idx"]))
                else:
                    if "inf_dub" not in PV:
                        try:
                            PV["inf_dub"] = ffprobe_json(data["tools"]["ffprobe"], data["dub"])
                        except Exception:
                            PV["inf_dub"] = None
                    run_([f"--audio-file={data['dub']}", f"--aid={n_a + 1}"], "Дубляж",
                         stream_layout(PV["inf_dub"], data["dub_idx"]) if PV["inf_dub"] else "")
                return
            if kind == "ru":
                if "inf_dub" not in PV:
                    try:
                        PV["inf_dub"] = (inf if data["dub"] == data["film"] else
                                         ffprobe_json(data["tools"]["ffprobe"], data["dub"]))
                    except Exception:
                        PV["inf_dub"] = None
                lay_ = stream_layout(PV["inf_dub"], data["dub_idx"]) if PV["inf_dub"] else ""
                e_ = lane_pan(solo, lay_) if solo else None
                rw_ = lsn_name("Дубляж", (names.get(solo, solo) if e_ else "все")) + " — стерео.wav"
                cmd_ = [data["tools"]["ffmpeg"], "-v", "error", "-y", "-ss", f"{t0:.3f}", "-t", f"{t1 - t0:.3f}",
                        "-i", data["dub"], "-map", f"0:{int(data['dub_idx'])}"]
                cmd_ += (["-af", f"pan=stereo|c0={e_}|c1={e_}"] if e_ else ["-ac", "2"])
                cmd_ += ["-ar", "48000", "-c:a", "pcm_s16le", rw_]
                try:
                    subprocess.run(cmd_, capture_output=True, creationflags=NOWIN, timeout=60, check=True)
                    play_here(rw_, t0, t1, "Дубляж" + (f" — только {names.get(solo, solo)}" if e_ else ""))
                except Exception as ex:
                    messagebox.showerror("План ИИ", f"Не удалось вырезать дубляж: {ex}", parent=dlg)
                return
            if PV["busy"]:
                return
            raw_ = kind == "en"
            clean_ = kind == "clean"
            ttl_ = ("Оригинал" if raw_ else "Без русского (что осталось от английского)" if clean_ else
                    "Как будет (по плану)") + onm_
            wav = lsn_name("Оригинал" if raw_ else "Без русского" if clean_ else "Как будет", who_obj) + ".wav"
            act_now, fx_now = ACT["a"].copy(), ai_fix_all(spots, nb, lanes, edits)
            key_ = (round(t0, 3), round(t1, 3), json.dumps(edits, sort_keys=True),
                    json.dumps([sp_.get("fix") for sp_ in spots]), only_, raw_, clean_)
            pk_ = "key" + ("True" if raw_ else "Clean" if clean_ else "False")
            if then is not None and PV.get(pk_) == key_ and os.path.exists(wav):
                try:
                    st0_ = os.path.splitext(wav)[0] + " — стерео.wav"
                    if not os.path.exists(st0_):
                        ai_wav_stereo(wav, st0_)
                except Exception:
                    pass
                then(True)
                return
            if PV.get(pk_) == key_ and os.path.exists(wav):
                info_v.set(f"{ttl_} {fmt_time(t0)[:-3]} – {fmt_time(t1)[:-3]} — уже собрано, открываю"
                           + (PV.get("lv", "") if not raw_ else ""))
                run_wav(wav, ttl_)
                return
            set_busy(True, f"Подготовка «{ttl_}» {fmt_time(t0)[:-3]} – {fmt_time(t1)[:-3]}")
            t_pv = time.time()
            try:
                act_log("план ИИ", f"готовлю «{ttl_}» {fmt_time(t0)} – {fmt_time(t1)}, правок {len(edits)}")
            except Exception:
                pass

            ST_ = {}
            key_pr = pr_key()

            bxk_ = (kind, round(t0, 3), round(t1, 3), json.dumps(edits, sort_keys=True),
                    json.dumps([sp_.get("fix") for sp_ in spots]))
            XO_ = {}

            def work_():
                err = None
                try:
                    if then is not None and not raw_ and PV.get("bxk") == bxk_ and PV.get("bx") is not None:
                        ai_preview(data["atmos"], data["tools"], data["dub"], data["dub_idx"], data["pans"],
                                   data["delays"], data["work"], act_now, lanes, t0, t1, wav,
                                   gain_db=data.get("gain", 0.0), fixes=fx_now,
                                   only=only_, raw=False, stats=ST_, no_ru=clean_, x_pre=PV["bx"], cancel=CANCEL)
                        PV["pre"] = True
                        raise StopIteration
                    xp_ = None
                    if not raw_:
                        try:
                            xp_ = ai_probe_audio(data["work"], key_pr, int(t0 * 48000), int(t1 * 48000), clean_)
                        except Exception:
                            xp_ = None
                    if xp_ is not None:
                        ai_preview(data["atmos"], data["tools"], data["dub"], data["dub_idx"], data["pans"],
                                   data["delays"], data["work"], act_now, lanes, t0, t1, wav,
                                   gain_db=data.get("gain", 0.0), fixes=fx_now,
                                   only=only_, raw=False, stats=ST_, no_ru=clean_, x_pre=xp_, cancel=CANCEL)
                        PV["pre"] = True
                        raise StopIteration
                    PV["pre"] = False
                    if PV.get("bx") is not None and PV.get("bxk") != bxk_:
                        PV["bx"], PV["bxk"] = None, None
                        import gc as _gc
                        _gc.collect()
                    if PR["busy"]:
                        PV["txt"] = PV["txt"] + " — сначала досчитываются линии сравнения"
                    import contextlib as _cl
                    with (_cl.nullcontext() if raw_ else PR["lock"]):
                        if not raw_:
                            try:
                                xp_ = ai_probe_audio(data["work"], key_pr, int(t0 * 48000), int(t1 * 48000), clean_)
                            except Exception:
                                xp_ = None
                        if xp_ is not None:
                            ai_preview(data["atmos"], data["tools"], data["dub"], data["dub_idx"], data["pans"],
                                       data["delays"], data["work"], act_now, lanes, t0, t1, wav,
                                       gain_db=data.get("gain", 0.0), fixes=fx_now,
                                       only=only_, raw=False, stats=ST_, no_ru=clean_, x_pre=xp_, cancel=CANCEL)
                            PV["pre"] = True
                            raise StopIteration
                        ai_preview(data["atmos"], data["tools"], data["dub"], data["dub_idx"], data["pans"],
                                   data["delays"], data["work"], act_now, lanes, t0, t1, wav,
                                   gain_db=data.get("gain", 0.0), fixes=fx_now,
                                   only=only_, raw=raw_, stats=ST_, no_ru=clean_, cancel=CANCEL,
                                   log=lambda m_: act_log("план ИИ", str(m_).strip()),
                                   x_out=XO_ if (then is not None and not raw_) else None)
                        if XO_.get("x") is not None:
                            PV["bxk"], PV["bx"] = bxk_, XO_["x"]
                except StopIteration:
                    pass
                except Cancelled:
                    err = "__cancel__"
                except Exception as ex:
                    import traceback as _tb
                    err = str(ex) or type(ex).__name__
                    try:
                        act_log("план ИИ", f"«{ttl_}» не собрался: {_tb.format_exc()[-1500:]}")
                    except Exception:
                        pass

                def done__():
                    set_busy(False)
                    if err == "__cancel__":
                        PV[pk_] = None
                        info_v.set(f"■ Остановлено — «{ttl_}» не собран")
                        if then is not None:
                            then(None)
                        return
                    if err and then is not None:
                        PV[pk_] = None
                        then(False)
                        return
                    if err:
                        PV[pk_] = None
                        info_v.set("Не удалось собрать отрывок: " + err[-300:])
                        try:
                            if dlg.winfo_exists():
                                messagebox.showerror("План ИИ", f"«{ttl_}» не удалось собрать:\n{err[-500:]}"
                                                     "\n\nПодробности — в журнале действий (logs).", parent=dlg)
                        except Exception:
                            pass
                        return
                    try:
                        act_log("план ИИ", f"«{ttl_}» готов за {time.time() - t_pv:.1f} с"
                                + (" (из заранее собранного)" if PV.get("pre") else "") + " — играю")
                    except Exception:
                        pass
                    PV[pk_] = key_
                    if not PV.get("pre") and not raw_ and t1 - t0 > 5:
                        PV["rate"] = (time.time() - t_pv) / (t1 - t0)
                    lv_ = ""
                    if ST_ and not raw_ and not clean_:
                        lv_ = ";  " + ", ".join(f"{oname(k_)}: оригинал {a_:.1f} → как будет {b_:.1f} дБ ({b_ - a_:+.1f})"
                                               for k_, (a_, b_) in sorted((k2_, v2_) for k2_, v2_ in ST_.items()
                                                                          if k2_ != "hf") if a_ > -130)
                    PV["lv"] = lv_
                    try:
                        hf_ = ST_.get("hf") or {}
                        if hf_:
                            act_log("план ИИ", f"«{ttl_}» шипящие 3–16 кГц: " + ", ".join(
                                f"{oname(k_)} оригинал {a_:.1f} → играется {b_:.1f} дБ ({b_ - a_:+.1f})"
                                for k_, (a_, b_) in sorted(hf_.items())))
                    except Exception:
                        pass
                    if then is not None:
                        try:
                            ai_wav_stereo(wav, os.path.splitext(wav)[0] + " — стерео.wav")
                        except Exception:
                            pass
                        then(True)
                        return
                    info_v.set(f"Играю «{ttl_}» {fmt_time(t0)[:-3]} – {fmt_time(t1)[:-3]}" + lv_)
                    run_wav(wav, ttl_)
                try:
                    back_(done__)
                except Exception:
                    pass
            threading.Thread(target=work_, daemon=True).start()

        bb_l.add(ttk.Label(bb_l, text="Прослушать выделенное:", style="Bar.TLabel"))
        b1_ = bb_l.add(Btn(bb_l, text="Как будет", command=lambda: play("res")))
        b4_ = bb_l.add(Btn(bb_l, text="Без русского", command=lambda: play("clean")), gap=sp(4))
        BUSY_W.append(b4_)
        b2_ = bb_l.add(Btn(bb_l, text="Оригинал", command=lambda: play("en")), gap=sp(4))
        b3_ = bb_l.add(Btn(bb_l, text="Дубляж", command=lambda: play("ru")), gap=sp(4))
        b_stop = bb_l.add(Btn(bb_l, text="■ Стоп", command=stop_here, state="disabled"), gap=sp(4))
        b_vid = bb_l.add(Btn(bb_l, text="Посмотреть с видео", command=lambda: play("res", video=True)), gap=sp(16))
        BUSY_W.append(b_vid)
        BUSY_W.extend([b1_, b2_, b3_])
        solo_v = tk.BooleanVar(value=True)
        bb_l.add(ui_tip_as(ttk.Checkbutton(bb_l, text="Только выделенные дорожки", variable=solo_v,
                                           style="Bar.TCheckbutton"), "только выделенная дорожка"), gap=sp(16))
        busy_l = ttk.Frame(bot, style="Head.TFrame")
        busy_v = tk.StringVar()
        ttk.Label(busy_l, textvariable=busy_v, style="Bar.TLabel").pack(side="left")
        busy_pb = ttk.Progressbar(busy_l, mode="indeterminate", length=sp(220))
        busy_pb.pack(side="right")

        def done_(go):
            CANCEL.set()
            TM["on"] = False
            try:
                stop_here(False)
            except Exception:
                pass
            try:
                if load_settings().get("keep_tmp"):
                    raise StopIteration
                for n_ in os.listdir(data["work"]):
                    if (n_ in ("ai_segment.lua",) or (n_.startswith("ai_preview") and n_.endswith(".wav"))
                            or (n_.startswith("ai_gpu_job_") and n_.endswith(".npz"))):
                        try: os.remove(os.path.join(data["work"], n_))
                        except Exception: pass
                ld_ = os.path.join(data["work"], "Прослушка")
                for n_ in (os.listdir(ld_) if os.path.isdir(ld_) else []):
                    if n_.endswith(".wav") and not n_.endswith("стерео.wav"):
                        try: os.remove(os.path.join(ld_, n_))
                        except Exception: pass
                pd_ = os.path.join(data["work"], "ai_probe")
                for n_ in (os.listdir(pd_) if os.path.isdir(pd_) else []):
                    if n_.endswith(".f16.npy"):
                        try: os.remove(os.path.join(pd_, n_))
                        except Exception: pass
            except Exception:
                pass
            res["go"] = go
            res["spots"] = spots
            res["edits"] = edits
            ev.set()
            try: dlg.destroy()
            except Exception: pass
        if not TEST_MODE:
            Btn(bb, text="Собрать по плану", kind="primary", command=lambda: done_(True)).pack(side="right")

        def master_dme():
            if PV.get("busy"):
                return
            sd_ = os.path.dirname(os.path.abspath(data["work"]))
            out_dir = os.path.join(os.path.dirname(sd_), "Мастер для DME — " + time.strftime("%d.%m %H-%M"))
            set_busy(True, "Сборка мастера для DME — все объекты, весь сэмпл")
            act_log("план ИИ", f"мастер для DME → {out_dir}")
            t_m = time.time()

            def work_m():
                err = None
                try:
                    with PR["lock"]:
                        act_m, fx_m = ACT["a"].copy(), ai_fix_all(spots, nb, lanes, edits)
                        at_ = ai_master_copy(data["atmos"], out_dir, "AtmosDub")
                        ai_render(at_, data["tools"], data["dub"], data["dub_idx"], data["pans"], data["delays"],
                                  data["work"], act_m, lanes, _QuietRunner(CANCEL),
                                  lambda m_: act_log("план ИИ", str(m_).strip()), lambda *a_: None,
                                  gain_db=data.get("gain", 0.0), fixes=fx_m)
                    for f_ in os.listdir(out_dir):
                        if f_.endswith(".undo") or f_.endswith(".undo.tmp"):
                            try: os.remove(os.path.join(out_dir, f_))
                            except Exception: pass
                    try:
                        st_ = json.load(open(os.path.join(data["work"], "atmosdub_state.json"), encoding="utf-8"))
                        pres_ = {int(k): v for k, v in (st_.get("pres") or {}).items()}
                        dur_ = float(st_.get("duration") or 0)
                        sh_ = dme_cheatsheet(pres_, dur_, at_, os.path.join(out_dir, "AtmosDub.thd"))
                        with open(os.path.join(out_dir, "Шпаргалка DME.txt"), "w", encoding="utf-8") as f_:
                            f_.write(sh_ if isinstance(sh_, str) else "\n".join(sh_))
                    except Exception as ex_:
                        act_log("план ИИ", f"шпаргалка DME не записана: {ex_}")
                except Cancelled:
                    err = "остановлено"
                except Exception as ex:
                    import traceback as _tb
                    err = str(ex) or type(ex).__name__
                    act_log("план ИИ", f"мастер для DME не собран: {_tb.format_exc()[-1500:]}")

                def done_m():
                    set_busy(False)
                    if err:
                        info_v.set("Мастер для DME не собран: " + err[-200:])
                        return
                    act_log("план ИИ", f"мастер для DME готов за {time.time() - t_m:.0f} с")
                    info_v.set(f"Мастер для DME готов: {out_dir}")
                    try:
                        messagebox.showinfo("Мастер для DME",
                                            "Готово. В папке\n" + out_dir + "\n\nтри файла AtmosDub.atmos, .atmos.audio, "
                                            ".atmos.metadata — их открывает Dolby Media Encoder (Input → Dolby Atmos), "
                                            "и «Шпаргалка DME.txt» с настройками. Передавайте все файлы вместе.",
                                            parent=dlg)
                    except Exception:
                        pass
                try:
                    back_(done_m)
                except Exception:
                    pass
            threading.Thread(target=work_m, daemon=True).start()
        if TEST_MODE:
            b_mdme = Btn(bb, text="Мастер для DME…", kind="primary", command=master_dme)
            b_mdme.pack(side="right")
            tip(b_mdme, "Собрать весь сэмпл по плану в мастер Atmos (отдельная папка «Мастер для DME — дата время» "
                        "рядом с папкой сэмпла, новый сэмпл её не тронет) и положить шпаргалку настроек. Эти файлы кодирует Dolby Media Encoder на любом ПК с "
                        "Windows; мастер самого сэмпла не меняется.")
            BUSY_W.append(b_mdme)
        def close_or_cancel():
            if PV.get("busy"):
                CANCEL.set()
                info_v.set("■ Остановка работы… (повторное «Остановить» закроет окно)")
                return
            done_(False)
        b_close = Btn(bb, text="Остановить", command=close_or_cancel)
        b_close.pack(side="right", padx=(0, sp(8)))
        tip(b_close, "Закрыть план без сборки. Пока идёт расчёт — прервать его.")
        TM = {"left": 60, "on": not TEST_MODE, "w": None, "b": None}

        def keep_():
            TM["on"] = False
            w_, TM["w"] = TM["w"], None
            if w_ is not None:
                try: w_.destroy()
                except Exception: pass

        def go_now():
            if not TM["on"]:
                return
            TM["on"] = False
            w_, TM["w"] = TM["w"], None
            if w_ is not None:
                try: w_.destroy()
                except Exception: pass
            done_(True)

        def tm_popup():
            if not TM["on"]:
                return
            try:
                if not dlg.winfo_exists():
                    return
            except Exception:
                return
            w_ = tk.Toplevel(dlg)
            w_.title("План ИИ готов")
            w_.configure(bg=CARD)
            w_.transient(dlg)
            w_.resizable(False, False)
            fr_ = ttk.Frame(w_, style="Card.TFrame", padding=sp(16))
            fr_.pack(fill="both", expand=True)
            ttk.Label(fr_, text="План ИИ готов", style="H1.TLabel").pack(anchor="w")
            hold_ = bool(data.get("edits_open"))
            ttk.Label(fr_, text="В плане — ваши прошлые правки, по ним фильм ещё не собран. Сборка сама не начнётся: "
                                "посмотрите план («Оставить окно») или сразу нажмите «Собрать по плану»." if hold_ else
                                "Через 60 секунд сборка по плану начнётся автоматически. Чтобы посмотреть и поправить "
                                "план — «Оставить окно»; собрать можно потом кнопкой «Собрать по плану» внизу "
                                "плана.", style="Muted.TLabel", wraplength=sp(420), justify="left").pack(
                anchor="w", pady=(sp(8), sp(16)))
            bf_ = ttk.Frame(fr_, style="Card.TFrame")
            bf_.pack(fill="x")
            TM["b"] = Btn(bf_, text="Собрать по плану" if hold_ else f"Собрать по плану ({TM['left']})", kind="primary",
                          command=go_now, width=22)
            TM["b"].pack(side="right")
            Btn(bf_, text="Оставить окно", command=keep_).pack(side="right", padx=(0, sp(8)))
            w_.bind("<Return>", lambda e: go_now())
            w_.bind("<Escape>", lambda e: keep_())
            w_.protocol("WM_DELETE_WINDOW", keep_)
            TM["w"] = w_
            try:
                center_on(w_, dlg)
            except Exception:
                pass
            try: w_.lift(); w_.focus_force()
            except Exception: pass
            if not hold_:
                tick()

        def tick():
            if not TM["on"]:
                return
            try:
                if not dlg.winfo_exists():
                    return
            except Exception:
                return
            if TM["left"] <= 0:
                go_now(); return
            try:
                if TM["b"] is not None:
                    TM["b"].configure(text=f"Собрать по плану ({TM['left']})")
            except Exception:
                pass
            TM["left"] -= 1
            dlg.after(1000, tick)
        dlg.protocol("WM_DELETE_WINDOW", lambda: done_(False))

        def stop_watch():
            if data["cancelled"]():
                done_(False)
                return
            dlg.after(300, stop_watch)
        if data.get("cancelled"):
            dlg.after(300, stop_watch)
        fc_update(); ed_info(); sel_changed(); nav_counts(); nav_refresh(False)
        dlg.after(60, render)
        dlg.after(400, tm_popup)
