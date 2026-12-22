    def models_summary():
        try:
            mc_ = ai_models_cfg(settings)
        except Exception:
            return ""
        nm = lambda m: BANDIT_MODELS[m]["title"].split(" — ")[0] if m in BANDIT_MODELS else m
        try:
            mode_ = "замена речи с ИИ" if aicen_var.get() else "без ИИ"
        except NameError:
            mode_ = None
        parts = ([mode_] if mode_ else []) + [f"основная — {nm(mc_['main'])}"]
        if mc_["full"]:
            parts.append("весь фильм — " + ", ".join(nm(m) for m in mc_["full"]))
        if mc_["spots"]:
            parts.append("трудные места (проба) — " + ", ".join(nm(m) for m in mc_["spots"]))
        parts.append("дубляж в объекты")
        if mc_.get("ru2"):
            parts.append("русская речь двумя моделями (" + nm(mc_["ru2"]) + ")")
        try:
            parts.append("громкость речи — " + voice_text())
        except NameError:
            pass
        return "; ".join(parts)

    MODELS_HELP = [
        ("Как модели ищут речь", [
            "Модель разделяет звук канала или объекта на голос и всё остальное. По найденной английской речи "
            "программа решает, где и в каких объектах менять звук: на время речи туда встают каналы дубляжа и "
            "русский голос. Чем полнее модель находит английский голос, тем меньше мест, где он останется; чем "
            "точнее она отличает голос от музыки и эффектов, тем меньше музыки и эффектов оригинала заменяется "
            "звуком дубляжа.",
        ]),
        ("MelBand-Roformer Kim", [
            "Модель из UVR, разделяет звук на голос и всё остальное (44,1 кГц). Обучена на песнях, но с речью в "
            "фильмах справляется лучше остальных: английская речь находится почти полностью. Рекомендуется "
            "основной.",
            "Слабое место — сцены, где голос звучит вместе с громкой музыкой или пением: модель может принять за "
            "речь почти весь звук канала.",
        ]),
        ("BS-RoFormer viperx 1297", [
            "Разделяет звук на голос и всё остальное (44,1 кГц). Находит английскую речь почти так же полно, как "
            "Kim, но устроена иначе, поэтому ошибается в других местах. Может быть и основной моделью.",
        ]),
        ("BandIt v2", [
            "Создана для кино: делит звук на речь, музыку и эффекты (48 кГц), обучена на многих языках. Реже "
            "принимает музыку и эффекты за речь, но английскую речь находит менее полно, чем Kim.",
            "Подходит как дополнительная модель для всего фильма или трудных мест.",
        ]),
        ("BandIt Plus", [
            "Тоже делит звук на речь, музыку и эффекты (44,1 кГц), обучена на английском. Из встроенных моделей "
            "находит английскую речь хуже всех. Основной моделью её ставить не рекомендуется.",
        ]),
        ("Основная, весь фильм, трудные места", [
            "Основная модель размечает английскую и русскую речь по всему фильму.",
            "«Весь фильм» — модель ещё раз проходит весь фильм и добавляет речь, которую не нашла основная. "
            "«Трудные места» — то же, но только там, где голос звучит под громкой музыкой и эффектами. Найденное "
            "дополнительными моделями учитывается, только если оно достаточно громкое и похоже на речь. Обычно они "
            "добавляют немного, а время работы ИИ заметно растёт.",
            "«Трудные места» — проба: проход может добавить лишнюю замену там, где речи нет, и работает долго.",
        ]),
        ("Речь в каждом объекте отдельно", [
            "Основная модель слушает каждый объект Atmos по отдельности, а затем каналы — то, что в них осталось. "
            "Речь находится точнее, особенно когда голос — отдельный объект (персонаж сбоку, за кадром), но разметка "
            "занимает больше времени. Действует и для сэмпла, и для всего фильма.",
        ]),
        ("Русская речь двумя моделями", [
            "Русский голос из озвучки выделяет основная модель, а с этой галочкой — ещё и вторая. Голосом считается "
            "только то, что слышат обе; музыка и эффекты озвучки, которые одна модель приняла за голос, в русскую "
            "речь не попадают и не повторяют музыку оригинала. Работа ИИ дольше на один проход модели по озвучке.",
        ]),
        ("Своя модель", [
            "Можно добавить модель в формате Music-Source-Separation-Training: файл настроек (.yaml) и файл весов "
            "(.ckpt). Модель должна выделять голос (vocals) или речь (speech, dialog). Поддерживаются типы "
            "моделей MSST: MelBand-Roformer, BS-RoFormer, BandIt, MDX23C, HTDemucs, SCNet и другие.",
        ]),
    ]

    MODELS_HELP_BETA = [
        MODELS_HELP[0],
        ("MelBand-Roformer Kim", [
            "Модель из UVR, разделяет звук на голос и всё остальное (44,1 кГц). Обучена на песнях, но с речью в "
            "фильмах справляется хорошо: английская речь находится почти полностью. Слабое место — голос вместе с "
            "громкой музыкой или пением: модель может принять за речь почти весь звук.",
        ]),
        MODELS_HELP[5],
        MODELS_HELP[7],
    ]

    def models_help(parent):
        w = tk.Toplevel(parent)
        w.title("Описание моделей")
        w.configure(bg=CARD)
        w.transient(parent)
        _b, _l, bb_ = ui_bar(w)
        f_ = ttk.Frame(w, style="Card.TFrame", padding=(sp(16), sp(16), sp(8), 0))
        f_.pack(fill="both", expand=True)
        t = tk.Text(f_, wrap="word", font="AD.Body", relief="flat", bg=CARD, fg=TXT, width=80, height=28,
                    padx=sp(4), pady=sp(4), highlightthickness=0, cursor="arrow")
        sb = ttk.Scrollbar(f_, orient="vertical", command=t.yview, style="Thin.Vertical.TScrollbar")
        t.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        t.pack(side="left", fill="both", expand=True)
        t.tag_configure("h", font="AD.H1", spacing1=sp(12), spacing3=sp(4))
        t.tag_configure("p", spacing3=sp(6))
        for h_, ps_ in (MODELS_HELP_BETA if AI_BETA else MODELS_HELP):
            t.insert("end", h_ + "\n", "h")
            for p_ in ps_:
                t.insert("end", p_ + "\n", "p")
        t.configure(state="disabled")
        Btn(bb_, text="Закрыть", kind="primary", command=w.destroy).pack(side="right")
        w.bind("<Escape>", lambda e: w.destroy())
        ui_fit(w, parent, size=lambda: (max(sp(720), w.winfo_reqwidth()), None), min_size=(sp(420), sp(300)))

    SPOT_TIP = "Проба: может добавить лишнюю замену; долго."

    def models_window(parent, on_change=None):
        import re as _re
        d = tk.Toplevel(parent)
        d.title("Модели ИИ")
        d.configure(bg=CARD)
        d.transient(parent)
        mc_ = ai_models_cfg(settings)
        main_v = tk.StringVar(value=mc_["main"])
        full_v, spot_v = {}, {}
        byobj_v = tk.BooleanVar(value=bool(settings.get("ai_by_obj")))
        ru2_v = tk.BooleanVar(value=bool(settings.get("ai_ru2")))
        ru2_m = tk.StringVar(value=settings.get("ai_ru2_model") or "bsr")
        _bar, bb, bbr = ui_bar(d)
        f_ = scroll_area(d, CARD, padding=sp(16))
        ttk.Label(f_, text="Замена речи", style="H.TLabel").pack(anchor="w")
        mode_v = tk.StringVar(value="cen" if (aicen_var.get() or AI_BETA) else "echo" if aiecho_var.get() else "off")
        if AI_BETA:
            tip(ui_wrap(ttk.Label(f_, text="Дубляж в объекты: на время речи каналы дубляжа звучат в объектах "
                                           "оригинала, в тех долях, в каких объекты составляли каждый канал; русский "
                                           "голос — в тех объектах, где был английский", style="Card.TLabel")),
                "ИИ находит английскую речь, и на время речи каждый канал дубляжа делится между объектами Atmos так, "
                "как эти объекты звучали в нём в оригинале. Объекты движутся как в оригинале; английской речи и её "
                "эха не остаётся. Русский голос встаёт в те объекты, где звучал английский, с его громкостью. Бас — "
                "оригинал без английского голоса и низ русского. Вне речи — оригинал.").pack(anchor="w", fill="x",
                                                                              pady=(sp(4), 0))
        for v_, t_, tp_ in (() if AI_BETA else (
                ("cen", "Дубляж в объекты (замена речи с ИИ)",
                 "ИИ находит английскую речь; на время речи каналы дубляжа делятся между объектами в долях "
                 "оригинала, русский голос встаёт в объекты, где звучал английский. Atmos, 5.1 и 7.1."),
                ("off", "Без ИИ: центр из озвучки, остальные каналы — оригинал",
                 "Модели ИИ не используются."))):
            tip(ui_wrap(ttk.Radiobutton(f_, text=t_, variable=mode_v, value=v_)), tp_).pack(anchor="w", fill="x",
                                                                                         pady=(sp(4), 0))
        vr_ = flow_row(f_, gap=sp(8), rowgap=sp(4))
        vr_.pack(fill="x", pady=(sp(8), 0))
        vsum_ = tk.StringVar(value="Громкость речи: " + voice_text())
        vr_.add(ttk.Label(vr_, textvariable=vsum_, style="Muted.TLabel"))
        vr_.add(tip(Btn(vr_, text="Настроить…", command=lambda: voice_dialog(d, lambda: vsum_.set(
            "Громкость речи: " + voice_text()))),
            "Прибавить или убавить русскую речь по каналам (дБ) и выравнивание под громкость оригинала."))
        ttk.Separator(f_).pack(fill="x", pady=sp(12))
        ttk.Label(f_, text="Модели ИИ", style="H.TLabel").pack(anchor="w")
        ui_wrap(ttk.Label(f_, text=(
            "Основная — размечает английскую и русскую речь по всему фильму; выбирается одна.\n"
            "Весь фильм — модель ещё раз проходит весь фильм и добавляет речь, которую не нашла основная. "
            "Каждая такая модель заметно увеличивает время работы ИИ.\n"
            "Трудные места — модель заново слушает только места, где голос звучит под громкой музыкой или "
            "эффектами либо занимает почти весь звук канала. Модели работают по очереди, каждая — по тому, "
            "что осталось после предыдущих."), style="Muted.TLabel")).pack(anchor="w", fill="x",
                                                                            pady=(sp(4), sp(12)))
        tb = ttk.Frame(f_, style="Card.TFrame")
        tb.pack(fill="x")
        tb.columnconfigure(0, weight=1)

        def render():
            for w_ in tb.winfo_children():
                w_.destroy()
            for c_, t_ in enumerate(("Модель", "Основная", "Весь фильм", "Трудные места (проба)", "")):
                h_ = ttk.Label(tb, text=t_, style="Muted.TLabel")
                h_.grid(row=0, column=c_, sticky="w" if c_ == 0 else "", padx=(0, sp(12)))
                if c_ == 3:
                    h_._tip = SPOT_TIP
                    h_.bind("<Enter>", lambda e: TIP_HOOK["show"] and TIP_HOOK["show"](e), add="+")
                    h_.bind("<Leave>", lambda e: TIP_HOOK["hide"] and TIP_HOOK["hide"](e), add="+")
            for r_, mid in enumerate([m_ for m_ in BANDIT_MODELS if not AI_BETA or beta_ok(m_)], start=1):
                m = BANDIT_MODELS[mid]
                name, _, desc = m["title"].partition(" — ")
                ok_ = bandit_ready(mid)
                st_ = "установлена" if ok_ else ("нет файлов модели" if m.get("custom")
                                                 else "установится при первом запуске")
                cell = ttk.Frame(tb, style="Card.TFrame")
                cell.grid(row=r_, column=0, sticky="ew", pady=sp(4), padx=(0, sp(12)))
                ui_wrap(ttk.Label(cell, text=name, style="Card.TLabel"), first=sp(360)).pack(anchor="w", fill="x")
                ui_wrap(ttk.Label(cell, text=(desc + "; " if desc else "") + st_, style="Muted.TLabel"),
                        first=sp(360)).pack(anchor="w", fill="x")
                ttk.Radiobutton(tb, variable=main_v, value=mid, command=render).grid(row=r_, column=1)
                full_v.setdefault(mid, tk.BooleanVar(value=mid in mc_["full"]))
                spot_v.setdefault(mid, tk.BooleanVar(value=mid in mc_["spots"]))
                cb_f = ttk.Checkbutton(tb, variable=full_v[mid])
                cb_f.grid(row=r_, column=2)
                if mid == main_v.get():
                    full_v[mid].set(False)
                    cb_f.configure(state="disabled")
                cb_s = ttk.Checkbutton(tb, variable=spot_v[mid])
                cb_s._tip = SPOT_TIP
                cb_s.grid(row=r_, column=3)
                if m.get("custom"):
                    tip(Btn(tb, text="Удалить", kind="danger", command=lambda mid=mid: remove(mid)),
                        "Удалить свою модель и её файлы из папки программы.").grid(row=r_, column=4, sticky="w")

        def remove(mid):
            if not messagebox.askyesno("Модели ИИ", f"Удалить свою модель «{BANDIT_MODELS[mid]['title']}»?\n"
                                       "Её файлы в папке программы тоже удалятся.", parent=d):
                return
            settings["ai_custom_models"] = [x for x in settings.get("ai_custom_models") or [] if x.get("id") != mid]
            try:
                shutil.rmtree(os.path.join(BANDIT_DIR, "models", mid), ignore_errors=True)
            except Exception:
                pass
            if main_v.get() == mid:
                main_v.set("kim")
            full_v.pop(mid, None); spot_v.pop(mid, None)
            ai_custom_register(settings)
            act_log("модели ИИ", f"Удалена своя модель {mid}")
            render()

        def add_custom():
            a = tk.Toplevel(d)
            a.title("Своя модель")
            a.configure(bg=CARD)
            a.transient(d)
            _b, _l, abr_ = ui_bar(a)
            g_ = ttk.Frame(a, style="Card.TFrame", padding=(sp(16), sp(16), sp(16), 0))
            g_.pack(fill="both", expand=True)
            g_.columnconfigure(1, weight=1)
            ttk.Label(g_, text="Своя модель (Music-Source-Separation-Training)", style="H1.TLabel").grid(
                row=0, column=0, columnspan=3, sticky="w")
            ui_wrap(ttk.Label(g_, text="Нужны файл настроек (.yaml) и файл модели (.ckpt, .pth, .th или "
                                       ".safetensors). Модель должна выделять голос или речь — дорожку с именем "
                                       "vocals, speech или dialog. Берите модели только из надёжных источников: файл .ckpt, "
                                       ".pth или .th может содержать вредный код; .safetensors безопаснее.",
                              style="Muted.TLabel"), first=sp(520)).grid(
                row=1, column=0, columnspan=3, sticky="ew", pady=(sp(4), sp(12)))
            nm_v, ty_v = tk.StringVar(), tk.StringVar(value=AI_MODEL_TYPES[0])
            cf_v, ck_v = tk.StringVar(), tk.StringVar()
            ttk.Label(g_, text="Название", style="Field.TLabel").grid(row=2, column=0, sticky="w", padx=(0, sp(12)))
            ttk.Entry(g_, textvariable=nm_v, width=46).grid(row=2, column=1, columnspan=2, sticky="we", pady=sp(2))
            ttk.Label(g_, text="Тип модели", style="Field.TLabel").grid(row=3, column=0, sticky="w", padx=(0, sp(12)))
            ttk.Combobox(g_, textvariable=ty_v, values=AI_MODEL_TYPES, width=24).grid(row=3, column=1, sticky="w",
                                                                                        pady=sp(2))

            def pick(var, title, types):
                p_ = filedialog.askopenfilename(parent=a, title=title, filetypes=types)
                if p_:
                    var.set(os.path.normpath(p_))
            for r_, (t_, var, ft) in enumerate((("Файл настроек", cf_v, [("YAML", "*.yaml *.yml")]),
                                                ("Файл модели", ck_v, [("Модель", "*.ckpt *.pth *.th *.safetensors"),
                                                                       ("Все файлы", "*.*")])), start=4):
                ttk.Label(g_, text=t_, style="Field.TLabel").grid(row=r_, column=0, sticky="w", padx=(0, sp(12)))
                ttk.Entry(g_, textvariable=var, width=46).grid(row=r_, column=1, sticky="we", pady=sp(2))
                tip(Btn(g_, text="Выбрать…", command=lambda v=var, t=t_, f=ft: pick(v, t, f)), f"{t_}: выбрать файл.").grid(
                    row=r_, column=2, padx=(sp(8), 0), pady=sp(2))

            def ok_():
                nm, ty = nm_v.get().strip(), ty_v.get().strip()
                cf, ck = cf_v.get().strip(), ck_v.get().strip()
                if not (nm and ty and os.path.isfile(cf) and os.path.isfile(ck)):
                    messagebox.showwarning("Своя модель", "Укажите название, тип модели и оба файла.", parent=a)
                    return
                try:
                    txt = open(cf, encoding="utf-8", errors="replace").read()
                except Exception:
                    txt = ""
                m_ = _re.search(r"model_type:\s*([A-Za-z0-9_]+)", txt)
                if m_ and m_.group(1) != ty and not messagebox.askyesno(
                        "Своя модель", f"В файле настроек указан тип «{m_.group(1)}», а выбран «{ty}». "
                        f"Взять тип из файла?", parent=a):
                    pass
                elif m_:
                    ty = m_.group(1)
                if not _re.search(r"(?i)\b(vocals|speech|dialog)\b", txt) and not messagebox.askyesno(
                        "Своя модель", "В файле настроек нет дорожки vocals, speech или dialog — программа может "
                        "не найти речь в результате модели. Всё равно добавить?", parent=a):
                    return
                mid = "user_" + time.strftime("%Y%m%d%H%M%S")
                dst = os.path.join(BANDIT_DIR, "models", mid)
                try:
                    os.makedirs(dst, exist_ok=True)
                    a.configure(cursor="watch"); a.update()
                    shutil.copyfile(cf, os.path.join(dst, os.path.basename(cf)))
                    shutil.copyfile(ck, os.path.join(dst, os.path.basename(ck)))
                except Exception as ex:
                    shutil.rmtree(dst, ignore_errors=True)
                    messagebox.showerror("Своя модель", f"Не удалось скопировать файлы модели:\n{ex}", parent=a)
                    return
                finally:
                    try: a.configure(cursor="")
                    except Exception: pass
                settings.setdefault("ai_custom_models", []).append(
                    {"id": mid, "title": nm, "type": ty, "cfg": os.path.basename(cf), "ckpt": os.path.basename(ck)})
                ai_custom_register(settings)
                act_log("модели ИИ", f"Добавлена своя модель «{nm}» ({ty}): {cf}, {ck}")
                a.destroy()
                render()
            Btn(abr_, text="Добавить", kind="primary", command=ok_).pack(side="right")
            Btn(abr_, text="Отмена", command=a.destroy).pack(side="right", padx=(0, sp(8)))
            a.bind("<Escape>", lambda e: a.destroy())
            ui_fit(a, d, size=lambda: (max(sp(560), a.winfo_reqwidth()), None), min_size=(sp(960), sp(320)))
            grab_keep(a)

        cb_byobj = ui_wrap(ttk.Checkbutton(f_, text="Искать речь в каждом объекте Atmos отдельно, затем в каналах — "
                                                    "по остатку (точнее, но разметка дольше)", variable=byobj_v))
        if not AI_BETA:
            cb_byobj.pack(anchor="w", fill="x", pady=(sp(12), 0))
        render()
        ui_wrap(ttk.Checkbutton(f_, text="Русская речь двумя моделями: голосом в озвучке считается только то, что "
                                         "слышат основная и вторая модель", variable=ru2_v)).pack(
            anchor="w", fill="x", pady=(sp(8), 0))
        r2b = ttk.Frame(f_, style="Card.TFrame")
        r2b.pack(anchor="w", fill="x", padx=(sp(24), 0), pady=(sp(4), 0))
        ttk.Label(r2b, text="Вторая модель:", style="Muted.TLabel").pack(side="left")
        nm2 = lambda m: BANDIT_MODELS[m]["title"].split(" — ")[0]
        ids2 = [m_ for m_ in BANDIT_MODELS if not AI_BETA or beta_ok(m_)]
        cb2 = ttk.Combobox(r2b, state="readonly", width=28, values=[nm2(m) for m in ids2])
        try:
            cb2.current(ids2.index(ru2_m.get()) if ru2_m.get() in ids2 else 0)
        except Exception:
            pass
        cb2.pack(side="left", padx=(sp(8), 0))
        cb2.bind("<<ComboboxSelected>>", lambda e: ru2_m.set(ids2[cb2.current()]))
        ui_wrap(ttk.Label(f_, text="Меньше музыки озвучки в русском голосе; дольше на один проход модели по озвучке. "
                                   "Вторая модель должна отличаться от основной.", style="Muted.TLabel")).pack(
            anchor="w", fill="x", padx=(sp(24), 0), pady=(sp(4), 0))
        bb.add(tip(Btn(bb, text="Добавить свою модель…", command=add_custom),
                   "Подключить свою модель Music-Source-Separation-Training: файл настроек (.yaml) и файл модели."))
        bb.add(tip(Btn(bb, text="Описание моделей", kind="link", command=lambda: models_help(d)),
                   "Как работает каждая модель ИИ и какую для чего выбрать."))

        def ok_():
            main = main_v.get()
            settings["ai_main_model"] = main
            settings["ai_full_models"] = [m for m, v in full_v.items() if v.get() and m != main and m in BANDIT_MODELS]
            settings["ai_spot_models"] = [m for m, v in spot_v.items() if v.get() and m in BANDIT_MODELS]
            settings["ai_by_obj"] = bool(byobj_v.get()) or AI_BETA
            m_ = mode_v.get()
            aicen_var.set(m_ == "cen"); aiecho_var.set(m_ == "echo")
            if m_ != "off" and not ai_need(aicen_var if m_ == "cen" else aiecho_var, d):
                mode_v.set("off")
            settings["ai_center"], settings["ai_echo"] = aicen_var.get(), aiecho_var.get()
            settings["ai_ru2"] = bool(ru2_v.get())
            settings["ai_ru2_model"] = ru2_m.get()
            if ru2_v.get() and ru2_m.get() == main:
                messagebox.showinfo("Модели ИИ", "Вторая модель для русской речи совпадает с основной — выберите "
                                    "другую, иначе этот проход не выполняется.", parent=d)
            for k_ in ("ai_full_passes", "ai_refind"):
                settings.pop(k_, None)
            try:
                save_settings(settings)
            except Exception:
                pass
            ai_models_cfg(settings)
            act_log("модели ИИ", models_summary())
            d.destroy()
            if on_change:
                on_change()
        Btn(bbr, text="Готово", kind="primary", command=ok_).pack(side="right")
        Btn(bbr, text="Отмена", command=d.destroy).pack(side="right", padx=(0, sp(8)))
        d.bind("<Escape>", lambda e: d.destroy())
        ui_fit(d, parent, size=lambda: (max(sp(720), f_.winfo_reqwidth() + sp(UI_SB_THIN) + sp(4)),
                                        f_.winfo_reqheight() + _bar.winfo_reqheight() + sp(4)),
               min_size=(sp(520), sp(320)))
        d.lift(); d.focus_force()
        d.grab_set()
