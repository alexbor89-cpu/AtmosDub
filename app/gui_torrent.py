    TRW = {"win": None}

    def torrent_window():
        import queue as _q
        import tempfile as _tf
        if TRW["win"] is not None:
            try:
                TRW["win"].deiconify(); TRW["win"].lift(); return
            except Exception:
                TRW["win"] = None
        tm_ = tools_map()
        ff_, mpv_ = tm_.get("ffmpeg"), tm_.get("mpv")
        if not ff_ or not os.path.exists(ff_):
            messagebox.showerror("Фрагмент из торрента", "Не найден компонент ffmpeg. Установите его в окне "
                                 "«Инструменты».", parent=root)
            return
        d = tk.Toplevel(root)
        TRW["win"] = d
        d.title("Фрагмент из торрента")
        d.configure(bg=CARD)
        S = {"src": None, "srv": None, "files": [], "busy": False, "mpv": None, "ipc": None, "ff": None,
             "ab": {"v": False}, "ff_stopped": False, "out": None}
        Q = _q.Queue()
        log_ = lambda m_: Q.put(("log", m_))
        f_ = ttk.Frame(d, style="Card.TFrame", padding=sp(16))
        f_.pack(fill="both", expand=True)
        ttk.Label(f_, text="Фрагмент из торрента", style="H1.TLabel").pack(anchor="w")
        dlg_wrap(ttk.Label(f_, text="Качается не весь фильм, а только выбранный отрезок со всеми дорожками оригинала — "
                                   "его и открывайте в AtmosDub. Нужное место удобно найти, посмотрев фильм прямо "
                                   "из торрента.", style="Muted.TLabel", wraplength=sp(640), justify="left")).pack(
            fill="x", anchor="w", pady=(sp(4), sp(8)))
        lw_ = ui_label_width(("Торрент", "Папка торрентов", "Сохранить в"), w=d)

        def field_row(par, r_, text):
            par.columnconfigure(0, minsize=lw_)
            par.columnconfigure(1, weight=1)
            ttk.Label(par, text=text, style="Field.TLabel").grid(row=r_, column=0, sticky="w", pady=sp(2))
            bx_ = ttk.Frame(par, style="Card.TFrame")
            bx_.grid(row=r_, column=2, sticky="e", pady=sp(2))
            return bx_

        frm = ttk.Frame(f_, style="Card.TFrame")
        frm.pack(fill="x")
        bx1 = field_row(frm, 0, "Торрент")
        src_v = tk.StringVar(value=settings.get("tr_last_src", ""))
        e_src = ttk.Entry(frm, textvariable=src_v, font="AD.Body")
        e_src.grid(row=0, column=1, sticky="ew", padx=(0, sp(8)), pady=sp(2))
        tip(e_src, "Magnet-ссылка или путь к файлу .torrent.")

        def pick_torrent():
            p_ = filedialog.askopenfilename(parent=d, title="Файл .torrent",
                                            filetypes=[("Торрент", "*.torrent"), ("Все файлы", "*.*")])
            if p_:
                src_v.set(p_)
        tip(Btn(bx1, text="Файл…", command=pick_torrent), "Выбрать файл .torrent на диске.").pack(side="left")
        b_open_ = Btn(bx1, text="Открыть")
        b_open_.pack(side="left", padx=(sp(8), 0))
        tip(b_open_, "Подключиться к торренту и получить список файлов. Сам фильм при этом не качается.")
        bx2 = field_row(frm, 1, "Папка торрентов")
        data_v = tk.StringVar(value=settings.get("tr_data_dir") or os.path.join(HERE, "Торренты"))
        e_data = ttk.Entry(frm, textvariable=data_v, font="AD.Body")
        e_data.grid(row=1, column=1, sticky="ew", padx=(0, sp(8)), pady=sp(2))
        tip(e_data, "Куда торрент пишет скачанные фрагменты. Файл фильма там выглядит полноразмерным, но на диске "
                    "(NTFS, ext4) занимает только скачанное. На флешке или карте с FAT32 / exFAT займёт весь размер.")

        def pick_data():
            p_ = filedialog.askdirectory(parent=d, title="Папка торрентов", initialdir=data_v.get())
            if p_:
                data_v.set(os.path.normpath(p_))
        tip(Btn(bx2, text="Выбрать…", command=pick_data), "Выбрать папку для фрагментов торрента.").pack(side="left")

        bfix = {"w": None}
        split_ = UiSplit(f_, orient="vertical", min_a=lambda: sp(120),
                         min_b=lambda: (bfix["w"].winfo_reqheight() + sp(56)) if bfix["w"] is not None else sp(200),
                         default=lambda: max(sp(120), split_.total() - split_.T - (
                             bfix["w"].winfo_reqheight() + sp(120) if bfix["w"] is not None else sp(300))),
                         frac=settings.get("tr_split"), bg=CARD,
                         on_change=lambda s_: (settings.update(tr_split=s_.frac), save_settings(settings)))
        split_.box.pack(fill="both", expand=True, pady=(sp(8), 0))
        for p_ in (split_.a, split_.b):
            p_.configure(style="Card.TFrame")

        dlg_wrap(ttk.Label(split_.a, text="Файлы торрента — первый выбранный фильм; с Ctrl можно добавить файлы "
                                         "озвучки (.mka, .ac3…)", style="Muted.TLabel", wraplength=sp(640),
                          justify="left")).pack(fill="x", anchor="w", pady=(0, sp(4)))
        mid = ttk.Frame(split_.a, style="Card.TFrame"); mid.pack(fill="both", expand=True)
        st_ = ttk.Style()
        st_.configure("Tr.Treeview", background=FIELD, fieldbackground=FIELD, foreground=TXT, rowheight=sp(26),
                      borderwidth=0, font="AD.Body")
        st_.map("Tr.Treeview", background=[("selected", ACC)], foreground=[("selected", "white")])
        st_.configure("Tr.Treeview.Heading", background=HEAD, foreground=TXT, relief="flat", font="AD.Label")
        tv = ttk.Treeview(mid, columns=("size",), show="tree headings", selectmode="extended", height=5,
                          style="Tr.Treeview")
        tv.heading("#0", text="Файл"); tv.column("#0", width=sp(560), minwidth=sp(160), stretch=True)
        tv.heading("size", text="Размер"); tv.column("size", width=sp(100), anchor="e", stretch=False)
        sb_ = ttk.Scrollbar(mid, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=sb_.set)
        sb_.pack(side="right", fill="y")
        tv.pack(side="left", fill="both", expand=True)

        low = ttk.Frame(split_.b, style="Card.TFrame")
        low.pack(fill="x", pady=(sp(8), 0))
        bfix["w"] = low
        r3 = flow_row(low, gap=sp(8), rowgap=sp(6)); r3.pack(fill="x")
        r3.add(ttk.Label(r3, text="Начало", style="Field.TLabel"))
        t0_v = tk.StringVar(value=settings.get("tr_t0", "0:10:00"))
        r3.add(tip(ttk.Entry(r3, textvariable=t0_v, width=10, font="AD.Body"), "Начало фрагмента: ч:мм:сс, мм:сс или секунды."),
               keep=True)
        r3.add(ttk.Label(r3, text="Конец", style="Field.TLabel"), gap=sp(16))
        t1_v = tk.StringVar(value=settings.get("tr_t1", "0:13:00"))
        r3.add(tip(ttk.Entry(r3, textvariable=t1_v, width=10, font="AD.Body"), "Конец фрагмента, в том же виде."), keep=True)
        b_watch = r3.add(Btn(r3, text="Просмотр"), gap=sp(16))
        tip(b_watch, "Открыть выбранный файл в плеере прямо из торрента (качается то, что смотрится; перемотка "
                     "работает). Здесь удобно искать нужное место.")
        b_t0 = r3.add(Btn(r3, text="Начало здесь"))
        b_t0._tip = "Взять время начала из открытого плеера (где он сейчас стоит)."
        b_t1 = r3.add(Btn(r3, text="Конец здесь"))
        b_t1._tip = "Взять время конца из открытого плеера."
        r4 = ttk.Frame(low, style="Card.TFrame"); r4.pack(fill="x", pady=(sp(8), 0))
        bx4 = field_row(r4, 0, "Сохранить в")
        out_v = tk.StringVar(value=settings.get("tr_out_dir") or os.path.join(HERE, "Части"))
        e_out = ttk.Entry(r4, textvariable=out_v, font="AD.Body")
        e_out.grid(row=0, column=1, sticky="ew", padx=(0, sp(8)), pady=sp(2))
        tip(e_out, "Папка для готовых фрагментов (MKV со всеми дорожками оригинала, без перекодирования).")

        def pick_out():
            p_ = filedialog.askdirectory(parent=d, title="Папка для готовых фрагментов", initialdir=out_v.get())
            if p_:
                out_v.set(os.path.normpath(p_))
        tip(Btn(bx4, text="Выбрать…", command=pick_out), "Выбрать папку для готовых фрагментов.").pack(side="left")

        r5 = dlg_bar(low); r5.pack(fill="x", pady=(sp(8), 0))
        b_cut = r5.add(Btn(r5, text="Скачать фрагмент", kind="primary"))
        tip(b_cut, "Скачать из торрента только нужное (начало файла, оглавление и выбранный отрезок) и сохранить "
                   "фрагмент в оригинале. Начало сдвигается к ближайшему ключевому кадру до указанного времени.")
        b_stop = r5.add(Btn(r5, text="Остановить", state="disabled"))
        b_stop._tip = "Остановить скачивание фрагмента."
        b_use = r5.add(Btn(r5, text="Открыть в AtmosDub", state="disabled"))
        tip(b_use, "Открыть скачанный фрагмент в главном окне — дальше «Старт» или «Сэмпл», как с обычным фильмом.")

        def open_dir():
            p_ = out_v.get()
            os.makedirs(p_, exist_ok=True)
            open_system(p_)
        r5.add(tip(Btn(r5, text="Открыть папку", command=open_dir), "Открыть папку с готовыми фрагментами."),
               right=True)
        pb_ = ttk.Progressbar(low, maximum=1000)
        pb_.pack(fill="x", pady=(sp(8), 0))
        stat_v = tk.StringVar(value="")
        dlg_wrap(ttk.Label(low, textvariable=stat_v, style="Muted.TLabel", wraplength=sp(640), justify="left")).pack(
            fill="x", anchor="w", pady=(sp(4), 0))
        logw = tk.Text(split_.b, height=4, wrap="word", bg=LOGBG, fg=TXT, relief="flat", highlightthickness=0,
                       font="AD.Small", padx=sp(8), pady=sp(4))
        logw.pack(fill="both", expand=True, pady=(sp(4), 0))
        logw.configure(state="disabled")
        dlg_show(d, root, w=sp(1000), h=sp(720), minw=sp(600), minh=sp(440))
        try:
            mh_ = d.winfo_reqheight() + sp(120) + low.winfo_reqheight() + sp(64) + split_.T
            d.minsize(d.minsize()[0], min(mh_, screen_of(d)[3] - UI_PAD_H - sp(8)))
        except Exception:
            pass
        TMIN = {"job": None, "h0": d.minsize()[1]}

        def tr_min_fit():
            TMIN["job"] = None
            try:
                def pady_(w_):
                    v_ = w_.pack_info().get("pady", 0)
                    v_ = [int(float(str(x_))) for x_ in (v_ if isinstance(v_, (tuple, list)) else str(v_).split())]
                    return 2 * v_[0] if len(v_) == 1 else sum(v_)
                need_ = (2 * sp(16) + sum(w_.winfo_reqheight() + pady_(w_) for w_ in f_.pack_slaves()
                                          if w_ is not split_.box)
                         + pady_(split_.box) + split_._call(split_.min_a, 0) + split_.T + split_._call(split_.min_b, 0))
                mh_ = max(TMIN["h0"], min(need_, screen_of(d)[3] - UI_PAD_H - sp(8)))
                if d.minsize()[1] != mh_:
                    d.minsize(d.minsize()[0], mh_)
            except Exception:
                pass

        def tr_min_later(e):
            if e.widget in (d, low, r3, r5) and not TMIN["job"]:
                TMIN["job"] = d.after(60, tr_min_fit)
        d.bind("<Configure>", tr_min_later, add="+")

        def put_log(s_):
            logw.configure(state="normal")
            logw.insert("end", time.strftime("%H:%M:%S ") + s_ + "\n")
            logw.see("end")
            logw.configure(state="disabled")
            try:
                act_log("торрент", s_)
            except Exception:
                pass

        def remember():
            settings.update(tr_last_src=src_v.get(), tr_data_dir=data_v.get(), tr_out_dir=out_v.get(),
                            tr_t0=t0_v.get(), tr_t1=t1_v.get())
            save_settings(settings)

        def stop_mpv():
            p_ = S.get("mpv")
            if p_ is not None and p_.poll() is None:
                try:
                    p_.terminate()
                except Exception:
                    pass
            S["mpv"] = None
            if not IS_WIN and S.get("ipc"):
                try:
                    os.remove(S["ipc"])
                except OSError:
                    pass

        def close_torrent():
            S["ab"]["v"] = True
            stop_mpv()
            if S["srv"]:
                S["srv"].close()
            if S["src"] and S["src"] is not S["srv"]:
                S["src"].close()
            S.update(src=None, srv=None, files=[])

        def do_open():
            s_ = src_v.get().strip()
            if not s_:
                messagebox.showinfo("Фрагмент из торрента", "Вставьте magnet-ссылку или выберите файл .torrent.", parent=d)
                return
            if S["busy"]:
                return
            close_torrent()
            remember()
            S["busy"] = True
            b_open_.configure(state="disabled")
            tv.delete(*tv.get_children())
            ab_ = S["ab"] = {"v": False}

            def work():
                src_ = None
                try:
                    lt_ = tr_libtorrent(log_)
                    if lt_ is None:
                        Q.put(("err", "Не удалось подключить libtorrent (пакет Python для торрентов). Проверьте "
                                      "интернет и запустите ещё раз; подробности — в журнале ниже."))
                        return
                    if ab_["v"]:
                        return
                    remote_ = getattr(lt_, "remote", False)
                    src_ = TrRemote(lt_.exe, data_v.get(), log_) if remote_ else TrSource(lt_, data_v.get(), log_)
                    S["src"] = src_
                    src_.open(s_)
                    log_("получаю список файлов (у magnet-ссылки — от пиров, бывает до минуты)…")
                    files_ = src_.wait_metadata(lambda: ab_["v"])
                    if ab_["v"]:
                        raise TrAborted()
                    S["srv"] = src_ if remote_ else TrServer(src_, log_)
                    Q.put(("files", files_))
                    log_(f"торрент «{src_.name()}»: файлов {len(files_)}")
                except TrAborted:
                    src_.close()
                except Exception as ex:
                    if ab_["v"]:
                        if src_ is not None:
                            src_.close()
                        return
                    Q.put(("err", f"Торрент не открылся: {ex}"))
                finally:
                    Q.put(("idle",))
            threading.Thread(target=work, daemon=True).start()
        b_open_.configure(command=do_open)

        def selected():
            ids_ = list(tv.selection())
            if not ids_ or not S["src"]:
                messagebox.showinfo("Фрагмент из торрента", "Сначала откройте торрент и выберите файл фильма.", parent=d)
                return None
            files_ = {str(i_): (i_, p_, sz_) for i_, p_, sz_ in S["files"]}
            sel_ = [files_[x_] for x_ in ids_ if x_ in files_]
            sel_.sort(key=lambda t_: (-t_[2] if not t_[1].lower().endswith(TR_AUDIO_EXT) else 0))
            return sel_

        def do_watch():
            sel_ = selected()
            if not sel_:
                return
            if not mpv_ or not os.path.exists(mpv_):
                messagebox.showerror("Фрагмент из торрента", "Не найден плеер mpv. Установите его в окне "
                                     "«Инструменты».", parent=d)
                return
            stop_mpv()
            nm_ = f"atmosdub_torrent_{os.getpid()}_{os.urandom(8).hex()}"
            S["ipc"] = rf"\\.\pipe\{nm_}" if IS_WIN else os.path.join(_tf.gettempdir(), nm_ + ".sock")
            i_, p_, _ = sel_[0]
            cmd_ = [mpv_, "--force-window=yes", "--ytdl=no", "--network-timeout=600", "--cache=yes", "--demuxer-max-bytes=64MiB",
                    f"--input-ipc-server={S['ipc']}", f"--title={os.path.basename(p_)}",
                    "--osd-level=3", "--osd-status-msg=${time-pos/full} / ${duration}"]
            t0_ = tr_parse_time(t0_v.get())
            if t0_:
                cmd_.append(f"--start={t0_:.3f}")
            for k_, pp_, _ in sel_[1:]:
                cmd_.append(f"--audio-file={S['srv'].url(k_, pp_)}")
            cmd_.append(S["srv"].url(i_, p_))
            env_ = dict(os.environ)
            if not IS_WIN:
                env_.pop("WAYLAND_DISPLAY", None)
                env_["XDG_SESSION_TYPE"] = "x11"
            S["mpv"] = subprocess.Popen(cmd_, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env_,
                                        creationflags=NOWIN)
            log_(f"плеер: {os.path.basename(p_)}")
        b_watch.configure(command=do_watch)

        def from_player(var_):
            if not S.get("ipc") or S.get("mpv") is None or S["mpv"].poll() is not None:
                messagebox.showinfo("Фрагмент из торрента", "Плеер не открыт — нажмите «Просмотр».", parent=d)
                return
            try:
                t_ = tr_mpv_time(S["ipc"])
            except Exception as ex:
                messagebox.showerror("Фрагмент из торрента", f"Время из плеера не получено: {ex}", parent=d)
                return
            if t_ is None:
                messagebox.showinfo("Фрагмент из торрента", "Плеер ещё не показывает фильм — подождите и повторите.",
                                    parent=d)
                return
            var_.set(tr_fmt_time(t_))
        b_t0.configure(command=lambda: from_player(t0_v))
        b_t1.configure(command=lambda: from_player(t1_v))

        def do_cut():
            sel_ = selected()
            if not sel_ or S["busy"]:
                return
            t0_, t1_ = tr_parse_time(t0_v.get()), tr_parse_time(t1_v.get())
            if t0_ is None or t1_ is None or t1_ <= t0_:
                messagebox.showerror("Фрагмент из торрента", "Начало и конец — время вида ч:мм:сс; конец позже начала.",
                                     parent=d)
                return
            remember()
            od_ = out_v.get()
            os.makedirs(od_, exist_ok=True)
            base_ = os.path.splitext(os.path.basename(sel_[0][1]))[0]
            tag_ = lambda t_: tr_fmt_time(t_).replace(":", "-").replace(".", ",")
            out_ = os.path.join(od_, f"{base_} [{tag_(t0_)} – {tag_(t1_)}].mkv")
            n_ = 2
            while os.path.exists(out_):
                out_ = os.path.join(od_, f"{base_} [{tag_(t0_)} – {tag_(t1_)}] ({n_}).mkv"); n_ += 1
            tmp_ = os.path.splitext(out_)[0] + ".part.mkv"
            urls_ = [S["srv"].url(i_, p_) for i_, p_, _ in sel_]
            S["busy"] = True
            b_cut.configure(state="disabled")
            b_stop.configure(state="normal")
            b_use.configure(state="disabled")
            pb_.configure(value=0)
            log_(f"часть {tr_fmt_time(t0_)} – {tr_fmt_time(t1_)}: качаю начало файла и оглавление…")
            S["cut"] = {"d0": None, "f": 0.0, "hist": []}

            def finish(path_, secs_):
                Q.put(("log", "проверка части: пропуски в звуке…"))
                try:
                    h_ = audio_holes(tm_.get("ffprobe") or "ffprobe", path_)
                except Exception as ex_:
                    h_ = {}
                    Q.put(("log", f"пропуски в звуке не проверены: {ex_}"))
                if not h_:
                    Q.put(("done", path_, secs_))
                    return
                bad_ = os.path.splitext(path_)[0] + " ПОВРЕЖДЁН.mkv"
                try:
                    os.replace(path_, bad_)
                except OSError:
                    bad_ = path_
                Q.put(("holes", bad_, audio_holes_text(h_), (t0_, t1_)))

            def work():
                try:
                    t_start = time.time()
                    inf_ = {}
                    code_, tail_ = tr_ffmpeg_cut(ff_, urls_, t0_, t1_ - t0_, tmp_, lambda f__: Q.put(("prog", f__)),
                                                 on_proc=lambda p_: S.update(ff=p_), info=inf_)
                    have_ = os.path.isfile(tmp_) and os.path.getsize(tmp_) > 0
                    if have_ and code_ == 0 and not S.get("ff_stopped") and not inf_.get("killed"):
                        os.replace(tmp_, out_)
                        finish(out_, time.time() - t_start)
                    elif have_ and (inf_.get("full") or inf_.get("killed") or S.get("ff_stopped")) and \
                            tr_finish_part(ff_, tmp_, out_, t1_ - t0_, tm_.get("ffprobe")):
                        Q.put(("log", "отрезок записан целиком — файл части дописан"))
                        finish(out_, time.time() - t_start)
                    elif S.get("ff_stopped"):
                        Q.put(("log", "остановлено"))
                    else:
                        Q.put(("err", "Не удалось сохранить фрагмент (ffmpeg):\n" + tail_))
                except Exception as ex:
                    Q.put(("err", str(ex)))
                if os.path.exists(tmp_):
                    try:
                        os.remove(tmp_)
                    except Exception:
                        pass
                S.update(ff=None, ff_stopped=False)
                Q.put(("idle",))
            threading.Thread(target=work, daemon=True).start()
        b_cut.configure(command=do_cut)

        def do_stop():
            p_ = S.get("ff")
            if p_ is not None and p_.poll() is None:
                S["ff_stopped"] = True
                p_.kill()
        b_stop.configure(command=do_stop)

        def do_use():
            if S.get("out") and os.path.isfile(S["out"]):
                open_source(S["out"])
                try:
                    root.deiconify(); root.lift()
                except Exception:
                    pass
        b_use.configure(command=do_use)

        def poll():
            if not d.winfo_exists():
                return
            try:
                while True:
                    m_ = Q.get_nowait()
                    if m_[0] == "log":
                        put_log(m_[1])
                    elif m_[0] == "err":
                        put_log(m_[1].splitlines()[0])
                        messagebox.showerror("Фрагмент из торрента", m_[1], parent=d)
                    elif m_[0] == "files":
                        S["files"] = m_[1]
                        big_ = max(m_[1], key=lambda t_: t_[2]) if m_[1] else None
                        for i_, p_, sz_ in m_[1]:
                            tv.insert("", "end", iid=str(i_), text=p_, values=(tr_fmt_size(sz_),))
                        if big_:
                            tv.selection_set(str(big_[0]))
                            tv.see(str(big_[0]))
                    elif m_[0] == "prog":
                        pb_.configure(value=int(m_[1] * 1000))
                        if S.get("cut"):
                            S["cut"]["f"] = m_[1]
                    elif m_[0] == "done":
                        pb_.configure(value=1000)
                        S["out"] = m_[1]
                        b_use.configure(state="normal")
                        put_log(f"готово за {m_[2]:.0f} с: {m_[1]} ({tr_fmt_size(os.path.getsize(m_[1]))})")
                        messagebox.showinfo(
                            "Фрагмент сохранён", f"Фрагмент сохранён:\n{m_[1]}\n\nЭто и есть нужный фрагмент "
                                                 f"фильма. Файл в папке торрентов — недокачанный фильм целиком, для "
                                                 f"работы он не годится.\n\nОткрыть фрагмент: «Открыть в AtmosDub» "
                                                 f"или «Открыть папку».", parent=d)
                        pb_.configure(value=0)
                        t0_v.set(""); t1_v.set("")
                        stat_v.set("")
                    elif m_[0] == "holes":
                        pb_.configure(value=0)
                        put_log(f"часть скачана с повреждениями: {m_[1]}")
                        for l_ in m_[2]:
                            put_log("  пропуски — " + l_)
                        again_ = messagebox.askyesno(
                            "Фрагмент повреждён",
                            "В скачанном фрагменте пропуски в звуке — торрент отдал повреждённые данные:\n\n" + "\n".join(m_[2][:4]) +
                            "\n\nОзвучка и оригинал в таком фрагменте разъезжаются: звук двоится, русская речь не попадает "
                            f"в губы. Файл переименован:\n{os.path.basename(m_[1])}\n\n"
                            "Перепроверить скачанное торрентом и скачать фрагмент заново?", parent=d)
                        if again_:
                            try:
                                S["src"].recheck()
                                put_log("перепроверка скачанного: битые куски скачаются заново")
                            except Exception as ex_:
                                put_log(f"перепроверка не запустилась: {ex_}")
                            t0_v.set(tr_fmt_time(m_[3][0])); t1_v.set(tr_fmt_time(m_[3][1]))
                            S["again"] = True
                    elif m_[0] == "idle":
                        S["busy"] = False
                        S["cut"] = None
                        b_open_.configure(state="normal")
                        b_cut.configure(state="normal")
                        b_stop.configure(state="disabled")
                        if S.pop("again", False):
                            d.after(500, do_cut)
            except _q.Empty:
                pass
            if S["src"] is not None and S["src"].h is not None:
                try:
                    stat_v.set(S["src"].status() + cut_left())
                except Exception:
                    pass
            d.after(300, poll)

        def cut_left():
            c_ = S.get("cut")
            if not c_:
                return ""
            try:
                dn_ = int(S["src"].done_bytes())
            except Exception:
                return ""
            now_ = time.time()
            if c_["d0"] is None:
                c_["d0"] = dn_
            c_["hist"] = [h_ for h_ in c_["hist"] if now_ - h_[0] < 15] + [(now_, dn_)]
            got_, f_ = dn_ - c_["d0"], c_["f"]
            if f_ < 0.03 or got_ < 2 ** 20:
                return ", для части: считаю, сколько осталось…" if f_ < 0.03 else ""
            left_ = got_ * (1 - f_) / f_
            s_ = f", для части осталось ≈{tr_fmt_size(int(left_))}"
            t_, d_ = c_["hist"][0]
            if now_ - t_ > 3 and dn_ > d_:
                eta_ = left_ / ((dn_ - d_) / (now_ - t_))
                s_ += f" (≈{int(eta_ // 3600)}:{int(eta_ % 3600 // 60):02d}:{int(eta_ % 60):02d})" if eta_ >= 3600 \
                    else f" (≈{int(eta_ // 60)}:{int(eta_ % 60):02d})"
            return s_

        def on_close():
            remember()
            do_stop()
            stat_v.set("Сохранение состояния торрента…")
            d.update_idletasks()
            close_torrent()
            TRW["win"] = None
            d.destroy()
        d.protocol("WM_DELETE_WINDOW", on_close)
        poll()
