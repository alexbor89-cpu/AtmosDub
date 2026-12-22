    def ui_fit(win, parent=None, size=None, min_size=None):
        par = parent if parent is not None else win.master

        def want():
            win.update_idletasks()
            win.update_idletasks()
            try:
                w_, h_ = size() if callable(size) else (size or (None, None))
            except Exception:
                w_ = h_ = None
            return (int(w_ if w_ else win.winfo_reqwidth()), int(h_ if h_ else win.winfo_reqheight()))
        try:
            X0, Y0, W_, H_ = screen_of(par if par is not None else win)
            try:
                pad_ = int(UI_PAD_H * float(globals().get("UI_PXK", 1.0) or 1.0))
            except Exception:
                pad_ = UI_PAD_H
            mw, mh = W_ - sp(16), H_ - pad_ - sp(8)
            w0, h0 = want()
            ww, hh = max(sp(240), min(mw, w0)), max(sp(160), min(mh, h0))
            try:
                vis = par is not None and par.winfo_viewable()
            except Exception:
                vis = False
            px, py, pw, ph = ((par.winfo_rootx(), par.winfo_rooty(), par.winfo_width(), par.winfo_height())
                              if vis else (X0, Y0, W_, H_))
            x = max(X0, min(px + (pw - ww) // 2, X0 + W_ - ww - sp(8)))
            y = max(Y0, min(py + (ph - hh) // 3, Y0 + H_ - hh - pad_))
            win.geometry(f"{ww}x{hh}+{x}+{y}")
            mn = min_size or (sp(480), sp(300))
            win.minsize(min(ww, mn[0]), min(hh, mn[1]))
            win.resizable(True, True)
            st_ = {"g": (ww, hh)}

            def refine():
                try:
                    if not win.winfo_exists() or (win.winfo_width(), win.winfo_height()) != st_["g"]:
                        return
                    nh = max(sp(160), min(mh, want()[1]))
                    if abs(nh - hh) > sp(2):
                        ny = max(Y0, min(win.winfo_y(), Y0 + H_ - nh - pad_))
                        win.geometry(f"{ww}x{nh}+{win.winfo_x()}+{ny}")
                except Exception:
                    pass
            win.after(150, refine)
        except Exception:
            pass

    def ui_wrap(w_, pad=0, first=None):
        cls = w_.winfo_class()
        if cls in ("TCheckbutton", "TRadiobutton"):
            sty = f"W{id(w_)}." + (str(w_.cget("style")) or cls)
            w_.configure(style=sty)
            ind = sp(28)

            def setw(n):
                ttk.Style(w_).configure(sty, wraplength=n, justify="left")
        else:
            ind = 0

            def setw(n):
                w_.configure(wraplength=n, justify="left")
        st_ = {"n": first or sp(560)}
        setw(st_["n"])

        def conf(e):
            n = max(sp(80), e.width - pad - ind - sp(4))
            if abs(n - st_["n"]) > sp(2):
                st_["n"] = n
                setw(n)
        w_.bind("<Configure>", conf, add="+")
        return w_

    def ui_flow_show(row, widgets):
        if not hasattr(row, "_adub_all"):
            row._adub_all = list(row._flow)
        row._flow[:] = [it for it in row._adub_all if it[0] in widgets]
        for it in row._adub_all:
            if it[0] not in widgets:
                try:
                    it[0].place_forget()
                except Exception:
                    pass
        row._last = None
        try:
            row.relayout()
        except Exception:
            pass

    def ui_bar(win, style="Card.TFrame"):
        bar_ = ttk.Frame(win, style=style, padding=(sp(16), sp(8), sp(16), sp(12)))
        bar_.pack(side="bottom", fill="x")
        bar_.columnconfigure(0, weight=1)
        left_ = flow_row(bar_, style=style, gap=sp(8), rowgap=sp(8))
        left_.grid(row=0, column=0, sticky="ew")
        right_ = ttk.Frame(bar_, style=style)
        right_.grid(row=0, column=1, sticky="se", padx=(sp(8), 0))
        return bar_, left_, right_

    AI_KIND_TEXT = {"server": "свой сервер (SSH)", "colab": "Google Colab — бесплатная видеокарта Google",
                    "modal": "Modal — несколько видеокарт"}
    AI_STD = {"colab": "Google Colab", "modal": "Modal — несколько видеокарт"}

    def ai_places():
        pl_ = settings.get("ai_places")
        if not isinstance(pl_, list):
            pl_ = [{"id": "colab", "kind": "colab", "name": AI_STD["colab"]},
                   {"id": "modal", "kind": "modal", "name": AI_STD["modal"]}]
            old_ = settings.get("server") or {}
            if old_.get("host"):
                pl_.insert(0, {"id": "srv1", "kind": "server", "name": "Сервер " + str(old_["host"]),
                               "host": old_.get("host"), "port": old_.get("port") or 22, "user": old_.get("user", "")})
            settings["ai_places"] = pl_
            save_settings(settings)
        return [p_ for p_ in pl_ if isinstance(p_, dict) and p_.get("kind") in AI_KIND_TEXT]

    def ai_places_save(pl_):
        settings["ai_places"] = pl_
        save_settings(settings)

    def ai_place(pid):
        return next((p_ for p_ in ai_places() if p_.get("id") == pid), None)

    def ai_where_values(kinds):
        m_ = {"этот компьютер": "local"}
        for p_ in ai_places():
            if p_["kind"] in kinds:
                m_[p_["name"]] = p_["id"]
        return list(m_), m_

    def ai_place_store(place):
        pl_ = ai_places()
        if place.get("kind") == "server" and not place.get("host") and not any(p_["id"] == place["id"] for p_ in pl_):
            return False
        names_ = {p_["name"] for p_ in pl_ if p_["id"] != place["id"]}
        n_, base_ = 2, place["name"]
        while place["name"] in names_ or place["name"] == "этот компьютер" or place["name"] == AI_ADD_ITEM:
            place["name"] = f"{base_} ({n_})"
            n_ += 1
        for i_, p_ in enumerate(pl_):
            if p_["id"] == place["id"]:
                pl_[i_] = place
                break
        else:
            pl_.insert(0, place)
        ai_places_save(pl_)
        return True

    AI_ADD_ITEM = "Добавить или удалить…"

    def where_selector(box, owner, kinds, tag, modal_setup=None, tip_text=""):
        var_ = tk.StringVar(value="local")
        cb_ = ttk.Combobox(box, state="readonly", width=30)

        def refresh():
            vals_, m_ = ai_where_values(kinds)
            cb_._map = m_
            cb_.configure(values=vals_ + [AI_ADD_ITEM])
            if var_.get() not in m_.values():
                var_.set("local")
            cb_.set(next(k_ for k_, v_ in m_.items() if v_ == var_.get()))

        def on_sel(_e=None):
            t_ = cb_.get()
            if t_ == AI_ADD_ITEM:
                refresh()
                places_dialog(owner, refresh, modal_setup)
                return
            var_.set(cb_._map.get(t_, "local"))
            act_log(tag, "ИИ считает: " + t_)

        def setup():
            pid_ = var_.get()
            p_ = ai_place(pid_) if pid_ != "local" else None
            if p_ is None:
                places_dialog(owner, refresh, modal_setup)
            elif p_["kind"] == "server":
                server_edit_dialog(owner, dict(p_), lambda q_: (ai_place_store(q_), refresh()))
            elif p_["kind"] == "modal" and modal_setup:
                modal_setup()
            else:
                messagebox.showinfo(p_["name"], "У Google Colab настроек нет: при запуске программа готовит архив "
                                                "задания и открывает Colab в браузере, дальше всё по подсказкам.",
                                    parent=owner)
        cb_.bind("<<ComboboxSelected>>", on_sel)
        refresh()
        ttk.Label(box, text="Где считать ИИ:").pack(side="left", padx=(sp(24), sp(8)))
        cb_.pack(side="left")
        b_ = Btn(box, text="Настроить…", command=setup)
        b_.pack(side="left", padx=(sp(8), 0))
        cb_._tip = tip_text
        b_._tip = ("Настройки выбранного места. При «этот компьютер» — список мест: добавить сервер, удалить, вернуть "
                   "удалённое.")
        return var_, cb_, b_

    def server_cmd():
        pub = server_pubkey()
        return ("mkdir -p ~/.ssh && chmod 700 ~/.ssh && echo '" + pub + "' >> ~/.ssh/authorized_keys && "
                "chmod 600 ~/.ssh/authorized_keys") if pub else None

    def server_text(place):
        pub = server_pubkey()
        if not pub:
            return "Ключа программы ещё нет — нажмите «Создать ключ»."
        who = str(place.get("user") or "").strip() or "<пользователь>"
        return ("Что сделать (один раз). Владелец сервера под пользователем " + who + " выполняет команду:\n\n"
                "mkdir -p ~/.ssh && chmod 700 ~/.ssh && echo '" + pub + "' >> ~/.ssh/authorized_keys && "
                "chmod 600 ~/.ssh/authorized_keys\n\n"
                "Затем — «Проверить связь». Программа работает только в папке ~/AtmosDub_server (Python, ffmpeg, "
                "модель Kim — около 8 ГБ), прав администратора не просит и вне этой папки ничего не трогает; после "
                "задания его файлы удаляются. Пароль не нужен и нигде не хранится.")

    def server_edit_dialog(parent, place, on_save):
        d_ = tk.Toplevel(parent)
        d_.title("Свой сервер")
        d_.configure(bg=CARD)
        d_.transient(parent)
        bar_, left_, right_ = ui_bar(d_)
        f_ = ttk.Frame(d_, style="Card.TFrame", padding=(sp(16), sp(16), sp(16), 0))
        f_.pack(fill="both", expand=True)
        ui_wrap(ttk.Label(f_, text="Свой сервер с видеокартой NVIDIA (подключение по SSH)", style="H1.TLabel")).pack(
            anchor="w", fill="x")
        form_ = ttk.Frame(f_, style="Card.TFrame")
        form_.pack(fill="x", pady=(sp(12), 0))
        form_.columnconfigure(1, weight=1)
        vs_ = {}
        for i_, (k_, lab_, w_) in enumerate((("name", "Название в списке", 34), ("host", "Адрес сервера (IP или имя)", 34),
                                             ("port", "Порт SSH", 8), ("user", "Пользователь", 20))):
            ttk.Label(form_, text=lab_, style="Field.TLabel").grid(row=i_, column=0, sticky="w", padx=(0, sp(12)),
                                                                  pady=sp(2))
            vs_[k_] = tk.StringVar(value=str(place.get(k_) or ("22" if k_ == "port" else "")))
            ttk.Entry(form_, textvariable=vs_[k_], width=w_).grid(row=i_, column=1, pady=sp(2),
                                                                 sticky="ew" if w_ > 30 else "w")
        GPU_AUTO = "авто — та, что меньше занята"
        ttk.Label(form_, text="Видеокарта на сервере", style="Field.TLabel").grid(row=4, column=0, sticky="w",
                                                                                padx=(0, sp(12)), pady=sp(2))
        g0_ = str(place.get("gpu") or "")
        gcb_ = ttk.Combobox(form_, state="readonly", width=24,
                            values=[GPU_AUTO] + ([f"№{g0_}"] if g0_ else []))
        gcb_.set(f"№{g0_}" if g0_ else GPU_AUTO)
        gcb_.grid(row=4, column=1, sticky="ew", pady=sp(2))
        gcb_._tip = "Номер видеокарты на сервере. Список карт с занятостью появится после «Проверить связь»."

        def gpu_sel():
            m_ = re.match(r"№(\d+)", gcb_.get())
            return m_.group(1) if m_ else ""

        def gpu_fill(cards):
            vals_ = [GPU_AUTO] + [f"№{c__['index']}: {c__['name']} — занято {c__['used_gb']:.0f} из "
                                  f"{c__['total_gb']:.0f} ГБ, нагрузка {c__['load']} %" for c__ in cards]
            cur__ = gpu_sel()
            gcb_.configure(values=vals_)
            gcb_.set(next((v__ for v__ in vals_ if cur__ and v__.startswith(f"№{cur__}:")), GPU_AUTO if not cur__
                          else f"№{cur__}"))
        st_ = tk.StringVar(value="")
        b1 = flow_row(f_, gap=sp(8), rowgap=sp(8))
        b1.pack(side="bottom", fill="x", pady=(sp(8), 0))
        ui_wrap(ttk.Label(f_, textvariable=st_, style="Card.TLabel"), first=sp(600)).pack(
            side="bottom", anchor="w", fill="x", pady=(sp(8), 0))
        ttk.Label(f_, text="Ключ доступа и команда для владельца сервера:", style="Card.TLabel").pack(
            anchor="w", pady=(sp(12), sp(4)))
        kf_ = ttk.Frame(f_, style="Card.TFrame")
        kf_.pack(fill="both", expand=True)
        key_t = tk.Text(kf_, height=10, width=72, wrap="word", bg=FIELD, fg=TXT, relief="flat", font="AD.Mono",
                        padx=sp(8), pady=sp(6), highlightthickness=0)
        key_sb = ttk.Scrollbar(kf_, orient="vertical", command=key_t.yview, style="Thin.Vertical.TScrollbar")
        key_t.configure(yscrollcommand=key_sb.set)
        key_sb.pack(side="right", fill="y")
        key_t.pack(side="left", fill="both", expand=True)

        def cur_():
            p_ = dict(place)
            p_.update(name=vs_["name"].get().strip() or ("Сервер " + vs_["host"].get().strip()),
                      host=vs_["host"].get().strip(), port=vs_["port"].get().strip() or "22",
                      user=vs_["user"].get().strip(), gpu=gpu_sel())
            return p_

        def show_key(*_a):
            key_t.configure(state="normal")
            key_t.delete("1.0", "end")
            key_t.insert("1.0", server_text(cur_()))
            key_t.configure(state="disabled")
        show_key()
        vs_["user"].trace_add("write", show_key)

        def save_():
            p_ = cur_()
            place.update(p_)
            on_save(place)

        def mk_key():
            try:
                server_pubkey(create=True)
                show_key()
                st_.set("Ключ готов — передайте владельцу сервера команду из поля выше («Скопировать команду»).")
            except Exception as ex:
                st_.set("✗ " + str(ex))

        def copy_():
            try:
                d_.clipboard_clear()
                c__ = server_cmd()
                if not c__:
                    st_.set("Ключа ещё нет — нажмите «Создать ключ».")
                    return
                d_.clipboard_append(c__)
                st_.set("Команда скопирована — отправьте её владельцу сервера.")
            except Exception as ex:
                st_.set("✗ " + str(ex))

        def bg_(title, fn):
            save_()
            st_.set(title)

            def w_():
                try:
                    r_ = fn()
                except Exception as ex:
                    r_ = "✗ " + str(ex)
                try:
                    d_.after(0, st_.set, r_)
                except Exception:
                    pass
            threading.Thread(target=w_, daemon=True).start()
        ss_ = {"server": place}

        def check_():
            if not vs_["host"].get().strip() or not vs_["user"].get().strip():
                st_.set("Укажите адрес и пользователя.")
                return
            if not server_pubkey():
                st_.set("Сначала создайте ключ и передайте команду владельцу сервера.")
                return

            def f__():
                res = server_check(ss_)
                act_log("сервер", f"проверка связи {place.get('name')}: " + res[1])
                if res[0] and res[2].get("cards"):
                    d_.after(0, gpu_fill, res[2]["cards"])
                return ("✓ " if res[0] else "✗ ") + res[1]
            bg_("Проверка связи…", f__)

        def stop_job():
            if messagebox.askyesno("Свой сервер", "Остановить задание AtmosDub на сервере и удалить его файлы "
                                                  "(посчитанное пропадёт, продолжить будет нельзя)?",
                                   parent=d_):
                bg_("Остановка задания на сервере…",
                    lambda: (server_clean(ss_), "Задание на сервере остановлено, его файлы убраны.")[1])

        def uninst_():
            if messagebox.askyesno("Свой сервер", "Удалить с сервера всю папку ~/AtmosDub_server (Python, ffmpeg, "
                                                  "модель Kim)? При следующем задании всё поставится заново.",
                                   parent=d_):
                bg_("Удаление AtmosDub с сервера…",
                    lambda: "AtmosDub с сервера удалён." if "UNINSTALL_OK" in server_uninstall(ss_)[1]
                    else "✗ не удалось удалить — проверьте связь")
        if not server_pubkey():
            b1.add(tip(Btn(b1, text="Создать ключ", command=mk_key),
                       "Создать ключ SSH программы (один раз на компьютер)."))
        b1.add(tip(Btn(b1, text="Скопировать команду", command=copy_),
                   "Скопировать только команду для владельца сервера."))
        b1.add(tip(Btn(b1, text="Проверить связь", command=check_),
                   "Подключиться к серверу: видеокарты, свободное место, установлен ли AtmosDub."))
        left_.add(tip(Btn(left_, text="Остановить задание на сервере", command=stop_job),
                      "Если программа закрылась посреди задания — остановить его на сервере."))
        left_.add(tip(Btn(left_, text="Удалить AtmosDub с сервера", kind="danger", command=uninst_),
                      "Удалить с сервера всё, что поставила программа."))

        def close_():
            save_()
            d_.destroy()
        Btn(right_, text="Готово", kind="primary", command=close_).pack(side="right")
        d_.protocol("WM_DELETE_WINDOW", close_)
        d_.bind("<Escape>", lambda e: close_())
        try:
            import tkinter.font as _tkf
            lh_ = _tkf.nametofont("AD.Mono").metrics("linespace")
        except Exception:
            lh_ = sp(15)
        d_.update_idletasks()
        ui_fit(d_, parent, size=lambda: (max(sp(640), d_.winfo_reqwidth()), None),
               min_size=(sp(520), d_.winfo_reqheight() - 7 * lh_))

    def places_dialog(parent, on_change=lambda: None, modal_setup=None):
        d_ = tk.Toplevel(parent)
        d_.title("Где считать ИИ")
        d_.configure(bg=CARD)
        d_.transient(parent)
        bar_, left_, right_ = ui_bar(d_)
        f_ = ttk.Frame(d_, style="Card.TFrame", padding=(sp(16), sp(16), sp(16), 0))
        f_.pack(fill="both", expand=True)
        ttk.Label(f_, text="Где считать ИИ", style="H1.TLabel").pack(anchor="w")
        ui_wrap(ttk.Label(f_, text="«Этот компьютер» доступен всегда и выбран по умолчанию. Свои серверы доступны в "
                                   "главном окне и в сэмпле, Google Colab и Modal — только в сэмпле.",
                          style="Muted.TLabel"), first=sp(520)).pack(anchor="w", fill="x", pady=(sp(4), sp(8)))
        bb_ = flow_row(f_, gap=sp(8), rowgap=sp(8))
        bb_.pack(side="bottom", fill="x", pady=(sp(8), 0))
        st_ = tk.StringVar(value="")
        ui_wrap(ttk.Label(f_, textvariable=st_, style="Card.TLabel"), first=sp(520)).pack(
            side="bottom", anchor="w", fill="x", pady=(sp(6), 0))
        lb_ = tk.Listbox(f_, height=8, width=56, bg=FIELD, fg=TXT, selectbackground=ACC, relief="flat",
                         highlightthickness=0, activestyle="none", exportselection=False, font="AD.Body")
        lb_.pack(fill="both", expand=True)
        btn_ = {}

        def fill_(sel=None):
            lb_.delete(0, "end")
            for p_ in ai_places():
                lb_.insert("end", p_["name"] + ("" if p_["name"] == AI_STD.get(p_["kind"]) else
                                                "   (" + AI_KIND_TEXT[p_["kind"]] + ")") +
                           ("   — " + str(p_.get("user")) + "@" + str(p_.get("host")) if p_["kind"] == "server" else ""))
            if sel is not None and 0 <= sel < lb_.size():
                lb_.selection_set(sel)
            have_ = {p_["kind"] for p_ in ai_places()}
            ui_flow_show(bb_, [btn_["add"], btn_["edit"], btn_["del"]] +
                         [btn_[k_] for k_ in ("colab", "modal") if k_ not in have_])
            on_change()

        def sel_():
            s_ = lb_.curselection()
            pl_ = ai_places()
            return (s_[0], pl_[s_[0]]) if s_ and s_[0] < len(pl_) else (None, None)

        def saved_(place):
            if ai_place_store(place):
                fill_()

        def add_server():
            import uuid
            server_edit_dialog(d_, {"id": "srv_" + uuid.uuid4().hex[:6], "kind": "server", "name": "", "host": "",
                                    "port": "22", "user": ""}, saved_)

        def add_std(kind):
            pl_ = ai_places()
            if any(p_["kind"] == kind for p_ in pl_):
                return
            pl_.append({"id": kind, "kind": kind, "name": AI_STD[kind]})
            ai_places_save(pl_)
            act_log("окно", "Где считать ИИ: добавлен " + AI_STD[kind])
            fill_()

        def edit_():
            i_, p_ = sel_()
            if p_ is None:
                st_.set("Выберите место в списке.")
                return
            if p_["kind"] == "server":
                server_edit_dialog(d_, dict(p_), saved_)
            elif p_["kind"] == "modal":
                if modal_setup:
                    modal_setup()
                else:
                    st_.set("Modal настраивается в окне сэмпла: «Где считать ИИ» → Modal → «Настроить…».")
            else:
                st_.set("У Google Colab настроек нет: при запуске программа готовит архив и открывает Colab в браузере.")

        def del_():
            i_, p_ = sel_()
            if p_ is None:
                st_.set("Выберите место в списке.")
                return
            extra_ = ("\n\nНа самом сервере ничего не удаляется (для этого — «Настроить…» → «Удалить AtmosDub с "
                      "сервера»)." if p_["kind"] == "server" else
                      "\n\nВернуть его можно кнопкой «Добавить " + AI_STD[p_["kind"]].split(" —")[0] + "».")
            if not messagebox.askyesno("Удалить", f"Вы точно хотите удалить «{p_['name']}» из списка?" + extra_,
                                       parent=d_):
                return
            ai_places_save([x_ for x_ in ai_places() if x_["id"] != p_["id"]])
            act_log("окно", "Где считать ИИ: удалён " + p_["name"])
            fill_(min(i_, lb_.size() - 2))
        btn_["add"] = bb_.add(tip(Btn(bb_, text="Добавить сервер", command=add_server),
                                  "Свой сервер с видеокартой NVIDIA по SSH (свой, товарища или арендованный)."))
        btn_["edit"] = bb_.add(tip(Btn(bb_, text="Настроить…", command=edit_), "Настройки выбранного места."))
        btn_["del"] = bb_.add(tip(Btn(bb_, text="Удалить", kind="danger", command=del_),
                                  "Убрать выбранное место из списка (с подтверждением)."))
        btn_["colab"] = bb_.add(tip(Btn(bb_, text="Добавить Google Colab", command=lambda: add_std("colab")),
                                    "Вернуть в список Google Colab."))
        btn_["modal"] = bb_.add(tip(Btn(bb_, text="Добавить Modal", command=lambda: add_std("modal")),
                                    "Вернуть в список Modal."))
        Btn(right_, text="Готово", kind="primary", command=d_.destroy).pack(side="right")
        d_.bind("<Escape>", lambda e: d_.destroy())
        lb_.bind("<Double-Button-1>", lambda e: edit_())
        fill_()
        ui_fit(d_, parent, size=lambda: (max(sp(600), d_.winfo_reqwidth()), None), min_size=(sp(420), sp(300)))

    def server_window(parent, place, cfg, tmp_dir, log_fn, on_ok, on_fail, reg=None):
        ss_ = {"server": place}
        if not server_configured(ss_):
            messagebox.showinfo("Свой сервер", "Сервер ещё не настроен: адрес, пользователь и ключ программы, который "
                                               "владелец сервера добавляет один раз.", parent=parent)
            server_edit_dialog(parent, dict(place), lambda p_: ai_places_save(
                [p_ if x_["id"] == p_["id"] else x_ for x_ in ai_places()]))
            on_fail("сервер не настроен")
            return
        d_ = tk.Toplevel(parent)
        d_.title("Расчёт на своём сервере")
        d_.configure(bg=CARD)
        d_.transient(parent)
        _b, _l, bb_ = ui_bar(d_)
        f_ = ttk.Frame(d_, style="Card.TFrame", padding=(sp(16), sp(16), sp(16), 0))
        f_.pack(fill="both", expand=True)
        c_ = server_conf(ss_)
        ui_wrap(ttk.Label(f_, text=f"Разметка ИИ: {place.get('name')} ({c_['host']})", style="H1.TLabel"),
                first=sp(520)).pack(anchor="w", fill="x")
        st_v = tk.StringVar(value="Подготовка…")
        ui_wrap(ttk.Label(f_, textvariable=st_v, style="Card.TLabel"), first=sp(520)).pack(
            anchor="w", fill="x", pady=(sp(8), 0))
        bar_ = ttk.Progressbar(f_, maximum=1000)
        bar_.pack(fill="x", pady=(sp(8), 0))
        M = {"end": False, "stop": False, "procs": [], "t0": time.time(), "mode": None, "th": None}
        mq = queue.Queue()
        log_fn(f"=== ИИ — на своём сервере «{place.get('name')}» ===")
        act_log("сервер", f"задание: {place.get('name')}, {os.path.basename(cfg.get('source') or '')}")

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
            if M["stop"]:
                return
            M["stop"] = True
            for p_ in M["procs"]:
                try:
                    if p_.poll() is None:
                        p_.kill()
                except Exception:
                    pass
            st_v.set("Остановка задания на сервере…")
            M["th"] = threading.Thread(target=lambda: (server_stop(ss_, server_job_key(cfg)), mq.put(("cancelled",))), daemon=True)
            M["th"].start()

        def busy_():
            if M["th"] is not None:
                return M["th"].is_alive()
            return not M["end"]

        def stop_(wait=0):
            if not M["end"]:
                cancel_()
            if wait and M["th"] is not None:
                M["th"].join(wait)
        if reg:
            reg({"busy": busy_, "stop": stop_})
        Btn(bb_, text="Отмена", command=cancel_).pack(side="right")
        d_.protocol("WM_DELETE_WINDOW", cancel_)

        def status_(t_, frac):
            mq.put(("st", t_, frac))

        def ask_(text, part=False):
            ev_, res_ = threading.Event(), {"part": part}
            mq.put(("ask", text, ev_, res_))
            while not ev_.wait(0.3):
                if M["stop"] or M["end"]:
                    return False
            M["no"] = not res_.get("yes")
            return not M["no"]

        def w_():
            try:
                server_job(ss_, cfg, tmp_dir, lambda t__: mq.put(("log", t__)), status_, lambda: M["stop"],
                           M["procs"], ask=ask_)
                mq.put(("ok",))
            except Exception as ex:
                if M.get("no"):
                    mq.put(("refused",))
                elif not M["stop"]:
                    mq.put(("err", str(ex)))
        threading.Thread(target=w_, daemon=True).start()

        def poll_():
            if M["end"]:
                return
            try:
                while True:
                    m = mq.get_nowait()
                    if m[0] == "log":
                        log_fn(m[1])
                    elif m[0] == "st":
                        st_v.set(m[1] + f" — идёт {fmt_dur_short(time.time() - M['t0'])}")
                        if m[2] is None:
                            if M["mode"] != "ind":
                                bar_.configure(mode="indeterminate")
                                bar_.start(60)
                                M["mode"] = "ind"
                        else:
                            if M["mode"] != "det":
                                bar_.stop()
                                bar_.configure(mode="determinate")
                                M["mode"] = "det"
                            bar_.configure(value=int(max(0.0, min(1.0, m[2])) * 1000))
                    elif m[0] == "ask":
                        a_ = dlg_ask(d_, "Свой сервер", m[1], [("yes", "Удалить посчитанное и начать" if m[3]["part"] else
                                                               "Удалить готовый ответ и начать", "danger"),
                                                              ("no", "Отмена", "primary")],
                                     head="На сервере " + ("недосчитанный фильм" if m[3]["part"] else
                                                             "готовый ответ другого фильма"), cancel="no")
                        m[3]["yes"] = a_ == "yes"
                        m[2].set()
                        if M["end"]:
                            return
                    elif m[0] == "refused":
                        log_fn("Свой сервер: задание не запущено — разметка другого фильма на сервере оставлена")
                        act_log("сервер", "отказ: на сервере разметка другого фильма")
                        close_()
                        on_fail("остановлено")
                        return
                    elif m[0] == "ok":
                        log_fn("=== Разметка ИИ с сервера на месте — обработка продолжается здесь ===")
                        close_()
                        on_ok()
                        return
                    elif m[0] == "err":
                        log_fn("✗ Свой сервер: " + m[1])
                        act_log("сервер", "ошибка: " + m[1][:300])
                        close_()
                        messagebox.showerror("Свой сервер", m[1][-800:], parent=parent)
                        on_fail(m[1])
                        return
                    elif m[0] == "cancelled":
                        log_fn("Свой сервер: задание остановлено. Посчитанное осталось на сервере — следующий запуск "
                               "этого фильма на этом сервере продолжит с того же места")
                        act_log("сервер", "отмена")
                        close_()
                        on_fail("остановлено")
                        return
            except queue.Empty:
                pass
            d_.after(400, poll_)
        d_.after(300, poll_)
        ui_fit(d_, parent, size=lambda: (max(sp(560), f_.winfo_reqwidth()), None), min_size=(sp(400), sp(160)))
