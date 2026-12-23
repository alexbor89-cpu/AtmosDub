    ALL_GROUPS = (("ffmpeg", "ffprobe"), ("mkvmerge", "mkvextract"), ("truehdd",), ("numpy",), ("mpv",), ("bandit",))
    TOOL_CORE = {n for n, (d, need) in TOOL_INFO.items() if need} | {"python", "numpy"}
    TOOL_MAIN = {n for g in ALL_GROUPS for n in g} | {"python"}
    TOOL_DME = ("dme", "wine", "uiautomation")
    TOOL_ORDER = ("ffmpeg", "ffprobe", "mkvmerge", "mkvextract", "truehdd", "mpv", "bandit", "python", "numpy",
                  "dovi_tool", "argos", "whisper", "hrtf", "cavern", "dtsx", "trt", "zluda", "libtorrent", "dme", "wine",
                  "uiautomation")
    TOOL_SECTIONS = (("need", "Нужно для работы"), ("opt", "По желанию"), ("dme", "Кодирование Dolby (своя лицензия)"))
    ALL_SHORT = "ffmpeg, MKVToolNix, truehdd, NumPy, плеер mpv и ИИ"


    DME_HINT = ("Dolby Media Encoder устанавливается отдельно, нужна своя лицензия Dolby; программа найдёт его сама "
                "или укажите вручную («Указать…»)")
    MISS_TIP = {
        "dovi_tool": "Подробности Dolby Vision в «Информации о файле»; ставится кнопкой «Скачать» в этой строке.",
        "argos": "Перевод английских субтитров для дополнения форсов, когда полных русских нет; ставится кнопкой "
                 "«Скачать» в этой строке.",
        "whisper": "Поиск иностранной речи в боковых каналах, когда нет и английских субтитров; ставится кнопкой "
                   "«Скачать» в этой строке.",
        "hrtf": "Объёмный звук в наушниках в «Карте Atmos» («Наушники 3D»); ставится кнопкой «Скачать» в этой строке.",
        "cavern": "Замена речи в DD+ Atmos (сериалы, WEB-DL) с сохранением Atmos; ставится кнопкой «Скачать» в этой "
                  "строке.",

        "dtsx": "Нужен для фильмов с английским DTS:X: замена речи в объектах с сохранением Atmos (на выходе — "
                "TrueHD Atmos через DME); ставится кнопкой «Скачать» в этой строке.",
        "trt": "Более быстрая разметка Kim на NVIDIA RTX; ставится кнопкой «Скачать» в этой строке после "
               "«ИИ: Kim и BandIt».",
        "zluda": "ИИ на видеокарте AMD Radeon, которую не берут сборки PyTorch ROCm (RX 6000 и более ранние); нужен "
                 "AMD HIP SDK. Ставится кнопкой «Скачать» в этой строке или сама при установке ИИ.",
        "libtorrent": "Часть фильма из торрента без скачивания целиком («Фрагмент из торрента»); ставится кнопкой "
                      "«Скачать» в этой строке.",
        "dme": DME_HINT + ".",
    }
    have_cache = {}
    np_note = {"batch": False, "note": ""}

    def tool_level(n):
        return "core" if n in TOOL_CORE else "main" if n in TOOL_MAIN else "dme" if n in TOOL_DME else "opt"

    def tool_section(level):
        return "need" if level in ("core", "main") else level

    def all_names():
        return {"ffmpeg": "ffmpeg и ffprobe", "mkvmerge": "MKVToolNix (mkvmerge, mkvextract)", "truehdd": "truehdd",
                "numpy": "NumPy", "mpv": "плеер mpv",
                "bandit": f"ИИ: Kim и BandIt (~{BANDIT_SIZE_GB:g} ГБ" +
                          ("" if IS_WIN or not has_amd() else ", для AMD до 20 ГБ") + ", 10–30 минут)"}

    def tool_status(n, level, present, dme_present):
        if present:
            return "✓", OKC, None, ""
        if level in ("core", "main"):
            pkg_ = not IS_WIN and n in LINUX_PKG
            tip_ = (("Без него программа не работает. " if level == "core" else "") +
                    ("Ставится как пакет системы: команду для терминала копирует кнопка «Скачать всё нужное»."
                     if pkg_ else "Ставится кнопкой «Скачать всё нужное» вверху окна или «Скачать» в этой строке."))
            return (("✕" if level == "core" else "!"), (ERRC if level == "core" else WARNC),
                    "не установлен — " + ("пакет системы" if pkg_ else "«Скачать всё нужное»"), tip_)
        if level == "dme" and n != "dme":
            if dme_present:
                return ("!", WARNC, "не установлен — нужен для DME",
                        "Без Wine Dolby Media Encoder в Linux не запускается. Ставится как пакет системы: команду "
                        "показывает «Скачать» в этой строке." if n == "wine" else
                        "Нужен для Dolby Media Encoder: без него кодирование не запускается само. Нажмите «Скачать».")
            return ("—", MUT, "не установлен — нужен только для DME",
                    "Нужен только для работы с Dolby Media Encoder.")
        return "—", MUT, "не установлен", MISS_TIP.get(n, "")

    def py_tip():
        v_, ver_ = tuple(sys.version_info[:2]), __import__("platform").python_version()
        rng_ = f"3.10–{TR_PY_MAX[0]}.{TR_PY_MAX[1]}"
        if v_ > TR_PY_MAX:
            return (f"Python {ver_} новее проверенных версий ({rng_}). Программа на нём работает, торренты "
                    f"(«Фрагмент из торрента») идут через свой Python {TR_PY_VER} программы.")
        if v_ < (3, 10):
            return f"Python {ver_} старше проверенных версий ({rng_}): поставьте Python 3.12 или 3.13 с python.org."
        return ""

    def lib_where(n_):
        import importlib.util
        try:
            sp_ = importlib.util.find_spec(n_)
        except Exception:
            sp_ = None
        if sp_ is None or not sp_.origin:
            return None
        return os.path.dirname(os.path.dirname(sp_.origin))

    def lib_version(n_):
        try:
            from importlib import metadata as md
            return md.version(n_)
        except Exception:
            return None

    def tool_items():
        tm = tools_map()
        def pick_exe(n):
            def f(dlg):
                p = filedialog.askopenfilename(parent=dlg, title=f"Где {n}{EXE}?", filetypes=[(n, n + EXE), ("Все файлы", "*.*")])
                if p:
                    settings.setdefault("tools", {})[n] = p; save_settings(settings)
                return bool(p)
            return f
        def dl_exe(n):
            def f(pr, lg):
                install_tool(n, pr, lg)
                group = {"ffmpeg": ("ffmpeg", "ffprobe"), "ffprobe": ("ffmpeg", "ffprobe"),
                         "mkvmerge": ("mkvmerge", "mkvextract"), "mkvextract": ("mkvmerge", "mkvextract")}.get(n, (n,))
                for g in group:
                    settings.setdefault("tools", {}).pop(g, None)
                save_settings(settings)
            return f
        items = []
        for n, (desc, need) in TOOL_INFO.items():
            items.append((n, desc, need, (lambda n=n: tools_map().get(n)), pick_exe(n), dl_exe(n),
                          (lambda n=n: latest_cached(n, lambda: latest_tool(n)[0])),
                          (lambda p, n=n: local_tool_version(n, p))))
        def pick_mpv(dlg):
            p = filedialog.askopenfilename(parent=dlg, title=f"Где mpv{EXE}?", filetypes=[("mpv", "mpv" + EXE), ("Все файлы", "*.*")])
            if p:
                settings.setdefault("tools", {})["mpv"] = p; save_settings(settings)
            return bool(p)
        items.append(("mpv", "mpv — встроенный плеер (сэмпл, «Послушать»)", False, find_mpv, pick_mpv,
                      lambda pr, lg: install_tool("mpv", pr, lg), lambda: latest_cached("mpv", lambda: latest_tool("mpv")[0]),
                      lambda p: local_tool_version("mpv", p)))
        def pick_argos(dlg):
            p = filedialog.askopenfilename(parent=dlg, title="Модель Argos en→ru (.argosmodel)",
                                           filetypes=[("Argos", "*.argosmodel"), ("Все файлы", "*.*")])
            if p:
                import zipfile
                with zipfile.ZipFile(p) as z:
                    z.extractall(os.path.join(AI_DIR, "argos"))
            return bool(p)
        items.append(("argos", "Переводчик Argos (~190 МБ) — речь без русских субтитров", False,
                      lambda: find_mt_model() if translator_ready() else None, pick_argos,
                      lambda pr, lg: download_translator(pr, lg, force=True),
                      lambda: latest_cached("argos", lambda: argos_latest()[0]),
                      lambda p: argos_local()))
        def pick_whisper(dlg):
            p = filedialog.askopenfilename(parent=dlg, title=f"Где whisper-cli{EXE}?",
                                           filetypes=[("whisper", f"whisper-cli{EXE} main{EXE}"), ("Все файлы", "*.*")])
            if p:
                shutil.copytree(os.path.dirname(p), os.path.join(AI_DIR, "whisper"), dirs_exist_ok=True)
            return bool(p)
        items.append(("whisper", "whisper.cpp — распознаёт речь, если нет и английских субтитров (на видеокарте через Vulkan)", False,
                      lambda: find_whisper() if whisper_ready() else None, pick_whisper,
                      download_whisper, lambda: latest_cached("whisper", lambda: latest_tool("whisper")[0]),
                      lambda p: local_tool_version("whisper", p)))
        def pick_hrtf(dlg):
            p = filedialog.askopenfilename(parent=dlg, title="Архив MIT KEMAR (diffuse.zip / full.zip / compact.zip)",
                                           filetypes=[("zip", "*.zip"), ("Все файлы", "*.*")])
            if not p:
                return False
            try:
                av_hrtf_pick(p)
            except Exception as ex:
                messagebox.showerror("HRTF", f"Не подошёл: {ex}", parent=dlg)
                return False
            return True
        items.append(("hrtf", "HRTF MIT KEMAR (~0,2 МБ) — объёмный звук в наушниках («Карта Atmos» → «Наушники 3D»)",
                      False, lambda: (AV_HRTF_NPZ if av_hrtf_ready() else None), pick_hrtf, av_hrtf_download,
                      lambda: "1994", lambda p: ("1994" if p else None)))
        def pick_dme(dlg):
            p = filedialog.askopenfilename(parent=dlg, title="Где Dolby Media Encoder.exe?",
                                           filetypes=[("Dolby Media Encoder", DME_EXE), ("Все файлы", "*.exe")])
            if p:
                settings.setdefault("tools", {})["dme"] = os.path.normpath(p); save_settings(settings)
            return bool(p)
        def pick_bandit(dlg):
            messagebox.showinfo("ИИ", "ИИ: Kim и BandIt устанавливается только кнопкой «Скачать»: свой Python, "
                                      "PyTorch под вашу видеокарту и модели — в tools\\ai\\bandit. Готовую папку с "
                                      "другого компьютера указать нельзя (окружение Python привязано к месту).",
                                parent=dlg)
            return False
        items.append(("bandit", f"ИИ: Kim и BandIt (~{BANDIT_SIZE_GB:g} ГБ) — поиск речи для замены и «Карты Atmos»", False,
                      bandit_state_text, pick_bandit, bandit_install_all, bandit_latest, lambda p: bandit_local()))
        if True:
            def pick_cavern(dlg):
                p = filedialog.askopenfilename(parent=dlg, title="Где CavernizeGUI.exe?",
                                               filetypes=[("Cavernize", "CavernizeGUI.exe"), ("Все файлы", "*.exe")])
                if not p:
                    return False
                try:
                    cavern_pick(p)
                except Exception as ex:
                    messagebox.showerror("Cavernize", f"Не удалось поставить: {ex}", parent=dlg)
                    return False
                return bool(cavern_exe())
            items.append(("cavern", "Cavernize — раскрывает DD+ Atmos (сериалы, WEB-DL) в объекты: Atmos сохраняется, "
                                    "речь заменяется в объектах (© VoidXH)" +
                          ("" if IS_WIN else "; в Linux — без окна, через PowerShell"), False,
                          cavern_state_text, pick_cavern, download_cavern, lambda: latest_cached("cavern", cavern_latest),
                          cavern_version))

        def pick_dtsx(dlg):
            p = filedialog.askopenfilename(parent=dlg, title=f"Где {DTSX_EXE}?",
                                           filetypes=[("dtsx-decode", DTSX_EXE), ("Все файлы", "*.*")])
            if not p:
                return False
            try:
                dtsx_pick(p)
            except Exception as ex:
                messagebox.showerror("dtsx-decode", f"Не удалось поставить: {ex}", parent=dlg)
                return False
            return bool(find_dtsx())
        items.append(("dtsx", "dtsx-decode — раскрывает DTS:X в объекты: нужен для фильмов с английским DTS:X, "
                              "Atmos сохраняется, речь заменяется в объектах (© almirus)", False,
                      dtsx_state_text, pick_dtsx, download_dtsx, lambda: latest_cached("dtsx", dtsx_latest),
                      dtsx_version))
        if _trt_gpu_ok() or kim_trt_ready():
            def pick_trt(dlg):
                messagebox.showinfo("TensorRT", "Ускоритель устанавливается только кнопкой «Скачать»: TensorRT от NVIDIA и "
                                                "движок Kim, собранный под вашу видеокарту.", parent=dlg)
                return False
            items.append(("trt", f"Ускоритель ИИ TensorRT для NVIDIA RTX (~{KIM_TRT_GB:g} ГБ) — разметка Kim примерно "
                                 f"в 2,5 раза быстрее, результат тот же", False,
                          kim_trt_state_text, pick_trt, kim_trt_install, lambda: None,
                          lambda p: (kim_trt_ready() or {}).get("trt")))
        if zluda_where() or ("l" in _GPUS and zluda_applicable()):
            def pick_zluda(dlg):
                d_ = filedialog.askdirectory(parent=dlg, title="Папка, где уже есть ZLUDA (nvcuda.dll, cublas.dll)")
                if not d_:
                    return False
                try:
                    ok_ = zluda_pick(d_)
                except Exception as ex:
                    messagebox.showerror("ZLUDA", f"Не удалось скопировать: {ex}", parent=dlg)
                    return False
                if not ok_:
                    messagebox.showwarning("ZLUDA", "В этой папке нет ZLUDA для PyTorch (нужны nvcuda.dll, cublas.dll, "
                                                    "cusparse.dll, nvrtc.dll).", parent=dlg)
                return ok_
            items.append(("zluda", "ZLUDA (~6 МБ) — ИИ на видеокартах AMD Radeon RX 6000 и более ранних (нужен AMD "
                                   "HIP SDK)", False, zluda_where, pick_zluda,
                          zluda_update, lambda: latest_cached("zluda", lambda: zluda_latest()[0]),
                          zluda_local_version))
        def py_state():
            v_ = tuple(sys.version_info[:2])
            note_ = ("" if (3, 10) <= v_ <= TR_PY_MAX else
                     " — новее проверенных" if v_ > TR_PY_MAX else " — старая версия")
            if own_py_running():
                note_ = " — свой Python программы"
            return f"{sys.executable}   v{__import__('platform').python_version()}{note_}"
        def pick_py(dlg):
            if not IS_WIN:
                messagebox.showinfo("Python", "AtmosDub работает на том Python, которым запущен. Сам себя он не "
                                              "обновляет: при обновлении Python у пакетов (NumPy, libtorrent) может ещё "
                                              "не быть сборок под новую версию. Проверенные версии — "
                                              f"3.10–{TR_PY_MAX[0]}.{TR_PY_MAX[1]}. Кнопка «Скачать» в этой строке "
                                              "«Инструментов» откроет страницу python.org.", parent=dlg)
                return False
            d_, fr_, bb_ = dlg_make(dlg, "Python")
            ttk.Label(fr_, text="Python", style="H1.TLabel").pack(anchor="w")
            now_ = ("свой Python программы " + sys.version.split()[0] if own_py_running() else
                    f"Python компьютера {sys.version.split()[0]} ({sys.executable})")
            dlg_wrap(ttk.Label(fr_, text=f"Сейчас программа работает на: {now_}.\n\n"
                                         "Свой Python программы: при первом запуске программа сама, в фоне, ставит "
                                         f"собственный Python {OWN_PY_VER} в папку tools\\python ({OWN_PY_SIZE}) и "
                                         "со следующего запуска работает на нём — тогда версия Python на компьютере "
                                         "не важна, и пакеты (NumPy, libtorrent) ставятся под него.\n\n"
                                         "Python на компьютере удалять нельзя: через него программа запускается "
                                         "(двойной клик, ярлык) и уже потом переходит на свой.\n\n"
                                         "Без своего Python (галочка снята) программа работает на Python компьютера; "
                                         f"проверенные версии — 3.10–{TR_PY_MAX[0]}.{TR_PY_MAX[1]}. Кнопка "
                                         "«Скачать» в строке Python окна «Инструменты» открывает страницу python.org.",
                               style="Card.TLabel", wraplength=sp(480), justify="left")).pack(fill="x", anchor="w",
                                                                                           pady=(sp(8), sp(8)))
            v_own = tk.BooleanVar(value=not own_py_off_get())

            def set_own():
                try:
                    own_py_off_set(not v_own.get(), settings)
                except Exception as ex:
                    messagebox.showerror("Python", f"Не удалось сохранить: {ex}", parent=d_)
            dlg_check(fr_, "Свой Python программы (ставить его и запускаться им; изменение — со следующего запуска)",
                      v_own, command=set_own).box.pack(fill="x", anchor="w")
            b_ = bb_.add(Btn(bb_, text="Закрыть", kind="primary", command=d_.destroy), right=True)
            dlg_keys(d_, ok=d_.destroy, cancel=d_.destroy)
            dlg_show(d_, dlg, grab=True, focus=b_)
            dlg.wait_window(d_)
            return False
        def dl_py(pr, lg):
            open_system("https://www.python.org/downloads/")
            lg("открыта страница python.org — установщик качается и ставится вручную")
        items.append(("python", f"Python — на нём работает AtmosDub (проверены 3.10–{TR_PY_MAX[0]}.{TR_PY_MAX[1]})", True,
                      py_state, pick_py, dl_py, lambda: None, lambda p: __import__("platform").python_version()))
        def pick_lt(dlg):
            messagebox.showinfo("libtorrent", "libtorrent ставится кнопкой «Скачать»: пакет Python в папку lib, а если "
                                              f"ваш Python для него слишком новый — свой Python {TR_PY_VER} программы "
                                              f"в {os.path.join('tools', 'torrent_py')}.", parent=dlg)
            return False
        items.append(("libtorrent", "libtorrent — часть фильма из торрента без скачивания целиком («Фрагмент из торрента»)",
                      False, tr_where, pick_lt, tr_update, lambda: latest_cached("libtorrent", tr_latest),
                      tr_tool_version))
        items.append(("dme", "Dolby Media Encoder — кодирование Dolby TrueHD Atmos (своя лицензия)" +
                      ("" if IS_WIN else "; в Linux — из префикса Wine (PortProton и др.)"), False,
                      find_dme, pick_dme, None, lambda: None, dme_version))
        if not IS_WIN:
            def pick_wine(dlg):
                p = filedialog.askopenfilename(parent=dlg, title="Где программа wine?")
                if not p:
                    return False
                if not wine_version(p):
                    messagebox.showerror("Wine", f"Этот файл не запускается как Wine: {p}", parent=dlg)
                    return False
                settings.setdefault("tools", {})["wine"] = p; save_settings(settings)
                return True
            items.append(("wine", "Wine — запускает кодировщик DME в Linux без окна DME (системный или из "
                                  "PortProton / Lutris / Bottles)", False,
                          find_wine, pick_wine, None, lambda: None, wine_version))
        def pick_lib(n_, title_):
            def f(dlg):
                d_ = filedialog.askdirectory(parent=dlg, title=f"Папка, в которой лежит {title_}")
                if not d_:
                    return False
                pre_ = (n_,) + (("comtypes",) if n_ == "uiautomation" else ())
                os.makedirs(LIB, exist_ok=True)
                k_ = 0
                for name_ in os.listdir(d_):
                    src_ = os.path.join(d_, name_)
                    if name_.lower().startswith(pre_) and os.path.isdir(src_):
                        shutil.copytree(src_, os.path.join(LIB, name_), dirs_exist_ok=True); k_ += 1
                if not k_:
                    messagebox.showwarning("Инструменты", f"В этой папке нет {title_}.", parent=dlg)
                    return False
                messagebox.showinfo("Инструменты", "Пакет скопирован. Перезапустите программу, чтобы он подключился.",
                                    parent=dlg)
                return True
            return f

        def dl_lib(n_):
            def f(pr, lg):
                later_ = n_ == "numpy" and IS_WIN and np is not None
                if later_:
                    shutil.rmtree(LIB_NEW, ignore_errors=True)
                rc_, out_ = pip_target([n_], upgrade=True, target=LIB_NEW if later_ else None)
                if rc_ != 0:
                    raise RuntimeError(f"не удалось установить {n_}: " + str(out_)[-300:])
                if n_ == "numpy" and np_note["batch"]:
                    lg(str(out_)[-300:])
                    np_note["note"] = ("Новая версия NumPy будет подключена" if later_ else "NumPy подключится") + \
                        " после перезапуска программы."
                elif n_ == "numpy":
                    q.put(("np_installed", rc_, "LATER" if later_ else out_))
                else:
                    import importlib
                    importlib.invalidate_caches()
            return f
        items.append(("numpy", "NumPy — расчёты звука", True, lambda: lib_where("numpy"),
                      pick_lib("numpy", "NumPy"), dl_lib("numpy"), lambda: None, lambda p: lib_version("numpy")))
        if IS_WIN:
            items.append(("uiautomation", "uiautomation — запуск кодирования в окне Dolby Media Encoder без участия "
                                          "пользователя", False, lambda: lib_where("uiautomation"),
                          pick_lib("uiautomation", "uiautomation"), dl_lib("uiautomation"), lambda: None,
                          lambda p: lib_version("uiautomation")))
        rank_ = {n_: i_ for i_, n_ in enumerate(TOOL_ORDER)}
        sec_ = {s_: i_ for i_, (s_, t_) in enumerate(TOOL_SECTIONS)}
        items = [(it[0], it[1], tool_level(it[0])) + tuple(it[3:]) for it in items]
        items.sort(key=lambda it: (sec_[tool_section(it[2])], rank_.get(it[0], len(rank_))))
        return items

    upd_cache = {}

    def check_updates(items, cb):
        def work():
            for it_ in items:
                try:
                    have_cache[it_[0]] = (it_[2], bool(it_[3]()))
                except Exception:
                    pass
            for n, desc, need, where, pick, dl, latest, local in items:
                err = None
                loc = lat = None
                try:
                    p = where()
                    have_cache[n] = (need, bool(p))
                    loc = local(p) if p else None
                    lat = latest() if p else None
                except Exception as ex:
                    err = _net_reason(ex) if hasattr(ex, "code") or "urlopen" in str(ex) else str(ex)[:200]
                    act_log("инструменты", f"{n}: новую версию проверить не удалось — {err}")
                upd_cache[n] = (loc, lat, err)
                if n == "mpv":
                    ytdlp_check()
                cb(n, loc, lat)
        threading.Thread(target=work, daemon=True).start()

    def ytdlp_check():
        yl_ = ylat_ = yerr_ = None
        try:
            yp_ = ytdlp_path()
            yl_ = ytdlp_version(yp_) if yp_ else None
            if yp_ and yp_ == ytdlp_own():
                ylat_ = latest_cached("yt-dlp", lambda: latest_tool("yt-dlp")[0])
        except Exception as ex:
            yerr_ = _net_reason(ex) if hasattr(ex, "code") or "urlopen" in str(ex) else str(ex)[:200]
            act_log("инструменты", f"yt-dlp: новую версию проверить не удалось — {yerr_}")
        upd_cache["yt-dlp"] = (yl_, ylat_, yerr_)

    def tools_dialog(first_run=False):
        dlg = tk.Toplevel(root)
        dlg.title("Инструменты")
        dlg.configure(bg=CARD)
        dlg.transient(root)
        sw_ = screen_of(root)[2]
        PATH_LIM = 56 if sw_ >= 1700 else 38
        tb = ttk.Frame(dlg, style="Card.TFrame", padding=(sp(16), sp(16), sp(16), sp(8)))
        tb.pack(side="top", fill="x")
        tb.columnconfigure(1, weight=1)
        bbar, bb, bbr = ui_bar(dlg)
        fr = scroll_area(dlg, CARD, padding=(sp(16), sp(8), sp(16), sp(8)))
        fr.columnconfigure(1, weight=1, minsize=sp(160))
        fr.columnconfigure(2, weight=1)
        ttk.Label(fr, text="Компоненты AtmosDub", style="H.TLabel").grid(
            row=0, column=0, columnspan=6, sticky="w")
        ttk.Label(fr, text=("«Скачать» — свежая версия с GitHub (MKVToolNix — с его сайта) в папку tools. "
                            if IS_WIN else "ffmpeg, MKVToolNix и mpv — пакеты системы; остальное «Скачать» кладёт "
                                           "в папку tools. ") +
                           "Справа жёлтый «!» — вышла новая версия, серый «?» — сайт не ответил (наведите — причина).",
                  style="Muted.TLabel", wraplength=sp(600), justify="left").grid(
            row=1, column=0, columnspan=6, sticky="w", pady=(sp(4), sp(8)))
        dq = queue.Queue()

        def tip_bind(w_):
            w_._tip = ""
            w_.bind("<Enter>", lambda e: TIP_HOOK["show"] and TIP_HOOK["show"](e), add="+")
            w_.bind("<Leave>", lambda e: TIP_HOOK["hide"] and TIP_HOOK["hide"](e), add="+")
            w_.bind("<ButtonPress>", lambda e: TIP_HOOK["hide"] and TIP_HOOK["hide"](), add="+")
            return w_

        class FitLabel(ttk.Label):

            def __init__(self, master, mates=(), **kw):
                self.box = tk.Frame(master, bg=CARD, bd=0, highlightthickness=0)
                super().__init__(self.box, style="Muted.TLabel", **kw)
                self.box.pack_propagate(False)
                self.pack(side="left", fill="both", expand=True)
                self._full, self._nat, self._base = "", "", (lambda cut: "")
                self._mates = list(mates)
                tip_bind(self)
                self.box.bind("<Configure>", lambda e: self._fit(e.width), add="+")

            def grid(self, **kw):
                self.box.grid(**dict(kw, sticky="ew"))

            def configure(self, cnf=None, **kw):
                if isinstance(cnf, dict):
                    kw, cnf = dict(cnf, **kw), None
                if "text" in kw:
                    return self.set(kw.pop("text"), **kw)
                return ttk.Label.configure(self, cnf, **kw)
            config = configure

            def set(self, text, nat=None, tip_=None, **kw):
                self._full = str(text)
                self._nat = self._full if nat is None else str(nat)
                if tip_ is not None:
                    self._base = tip_
                if kw:
                    ttk.Label.configure(self, **kw)
                ttk.Label.configure(self, text=self._nat)
                self.box.configure(width=self.winfo_reqwidth(), height=self.winfo_reqheight())
                self._fit(self.box.winfo_width() if self.box.winfo_ismapped() else None)

            def _font(self):
                try:
                    return ui_named_font(ttk.Style(self).lookup("Muted.TLabel", "font") or "TkDefaultFont", self)
                except Exception:
                    return ui_named_font("TkDefaultFont", self)

            def _fit(self, w=None):
                full_ = self._full
                disp = rel_text(full_)
                if w and w > 1:
                    f_ = self._font()
                    ttk.Label.configure(self, text=disp)
                    ov_ = max(0, self.winfo_reqwidth() - f_.measure(disp))
                    disp = ellipsize(disp, max(sp(8), w - ov_), f_.measure)
                ttk.Label.configure(self, text=disp)
                t_ = self._base(disp != full_)
                for m_ in [self] + self._mates:
                    m_._tip = t_

        def ellipsize(t_, avail, meas):
            if meas(t_) <= avail:
                return t_
            head, sep_, tail = t_.partition("   ")
            if not sep_:
                head, tail = t_, ""
            is_path = os.sep in head or "/" in head

            def best(n_max, make):
                lo, hi = 0, n_max
                while lo < hi:
                    mid_ = (lo + hi + 1) // 2
                    if meas(make(mid_)) <= avail:
                        lo = mid_
                    else:
                        hi = mid_ - 1
                return lo
            if sep_ and is_path and meas("…" + sep_ + tail) <= avail:
                def mk(n):
                    a_ = (n + 1) // 2
                    return head[:a_] + "…" + head[len(head) - (n - a_):] + sep_ + tail
                k_ = best(len(head) - 1, mk)
                return mk(k_ if k_ >= 10 else 0)
            if sep_ and is_path:
                t_ = tail

            def mk_end(n):
                return t_[:n].rstrip() + "…"
            return mk_end(best(len(t_) - 1, mk_end))

        rows = {}
        items = tool_items()

        def rel_text(t_):
            try:
                if t_.startswith(HERE):
                    t_ = "…" + os.sep + os.path.relpath(t_.split("   ")[0], HERE) + \
                        (("   " + t_.split("   ", 1)[1]) if "   " in t_ else "")
            except Exception:
                pass
            return t_

        def short_text(t_, lim=None):
            lim = lim or PATH_LIM
            t_ = rel_text(t_)
            return t_ if len(t_) <= lim else t_[:lim // 2 - 1] + "…" + t_[-(lim // 2 - 2):]
        busy = {}
        mates = {g_[0]: g_ for g_ in ALL_GROUPS}

        def where_safe(it_):
            try:
                return it_[3]()
            except Exception as ex_:
                act_log("инструменты", f"{it_[0]}: проверка не удалась — {str(ex_)[:200]}")
                return None

        def refresh():
            where_ = {it[0]: where_safe(it) for it in items}
            for n, desc, need, where, pick, dl, latest, local in items:
                st_l, path_l, warn_l, info = rows[n]
                p = where_[n]
                have_cache[n] = (need, bool(p))
                sym_, col_, miss_, why_ = tool_status(n, need, p, bool(where_.get("dme")))
                st_l.configure(text=sym_, foreground=col_)
                loc, lat, err_ = (tuple(upd_cache.get(n, ())) + (None, None, None))[:3]
                if p and loc is None and n in ("numpy", "uiautomation"):
                    loc = local(p)
                full_ = (p or miss_) \
                    + (f"   v{loc}" if p and loc and not loc.startswith("b") and len(loc) < 12 and n != "python"
                       else "")
                newer = bool(p) and is_newer(lat, loc)
                yt_ = None
                ymiss_ = False
                if n == "mpv" and p:
                    yl_, ylat_, yerr_ = (tuple(upd_cache.get("yt-dlp", ())) + (None, None, None))[:3]
                    ynew_ = is_newer(ylat_, yl_)
                    yhave_ = bool(ytdlp_path())
                    ybusy_ = not yhave_ and ytdlp_fetching()
                    ymiss_ = not yhave_ and not ybusy_
                    sep_ = "   " if not loc else " "
                    full_ += (sep_ + "+ yt-dlp" + (f" {yl_}" if yl_ else "") if yhave_ else
                              sep_ + "+ yt-dlp: загрузка…" if ybusy_ else "   без yt-dlp — «Скачать»")
                    yt_ = (f"Вышла новая версия yt-dlp {ylat_} (у вас {yl_}).\nНажмите «Скачать», чтобы обновить "
                           "mpv и yt-dlp." if ynew_ and yhave_ else
                           "yt-dlp скачивается в фоне (ссылки из интернета в плеере)." if ybusy_ else
                           "yt-dlp не установлен: ссылки из интернета в плеере не откроются. Ставится кнопкой "
                           "«Скачать» в этой строке." if ymiss_ else
                           f"Не удалось проверить новую версию yt-dlp: {yerr_}" if yerr_ else "")
                    newer = newer or (ynew_ and yhave_)
                nomod_ = n == "bandit" and not p and bool(bandit_python() and bandit_inference())
                if nomod_:
                    full_ = "установлен без модели"
                zhip_ = n == "zluda" and bool(p) and not hip_sdk_find(wait=False)
                cbad_ = n == "cavern" and bool(p) and not cavern_files_ok()
                dbad_ = n == "dtsx" and bool(p) and not dtsx_files_ok()
                cbad_ = cbad_ or dbad_
                warn_l.configure(text="!" if newer or nomod_ or ymiss_ or zhip_ or cbad_ else ("?" if p and err_ else ""),
                                 fg=WARNC if newer or nomod_ or ymiss_ or zhip_ or cbad_ else MUT)
                bt_ = bandit_state_tip() if n == "bandit" else None
                up_ = bandit_update_tip(newer) if n == "bandit" and p else None
                if nomod_:
                    up_ = ("Нажмите «Скачать», чтобы скачать модель " +
                           ", ".join(m_["title"].split(" — ")[0] for k_, m_ in BANDIT_MODELS.items()
                                     if not m_.get("custom") and (not AI_BETA or k_ in AI_BETA_MODELS)) +
                           ". Остальное не скачивается заново.")

                if nomod_:
                    why_ = ""
                if n == "python" and p:
                    why_ = py_tip()
                if n == "zluda" and p:
                    why_ = zluda_tip()
                if cbad_:
                    why_ = ("dtsx-decode установлен не полностью (файлы изменились после установки) — нажмите "
                            "«Скачать»." if dbad_ else
                            "Cavernize установлен не полностью или смешаны версии — нажмите «Скачать».")

                def tip_(cut, n=n, full_=full_, newer=newer, err_=err_, lat=lat, loc=loc, bt_=bt_, up_=up_,
                         info=info, why_=why_, yt_=yt_):
                    more_ = "\n\n".join(x_ for x_ in ((full_ if cut else ""), why_, (bt_ if n == "bandit" else ""),
                                                      yt_) if x_)
                    t_ = ((f"Вышла новая версия {lat} (у вас {loc}).\nНажмите «Скачать», чтобы обновить."
                           if newer and is_newer(lat, loc) else "") +
                          ("\n\n" if newer and is_newer(lat, loc) and more_ else "") + more_)
                    if err_ and not newer:
                        t_ = f"Не удалось проверить новую версию: {err_}" + ("\n\n" + more_ if more_ else "")
                    if up_ is not None and (up_ or newer):
                        t_ = (f"Не удалось проверить новую версию: {err_}\n\n" if err_ and not newer else "") + \
                            up_ + ("\n\n" + more_ if more_ else "")
                    info["tip"] = t_
                    return t_
                path_l.set(full_, nat=short_text(full_) if p else full_, tip_=tip_)
                if n in busy:
                    path_l.configure(text=busy[n])
        r = 2
        sec_names = dict(TOOL_SECTIONS)
        last_sec = None
        for it in items:
            n, desc, need, where, pick, dl, latest, local = it
            if tool_section(need) != last_sec:
                last_sec = tool_section(need)
                hd_ = ttk.Frame(fr, style="Head.TFrame", padding=(sp(8), sp(3)))
                hd_.grid(row=r, column=0, columnspan=6, sticky="ew", pady=(sp(4) if r > 2 else 0, sp(4)))
                ttk.Label(hd_, text=sec_names[last_sec].upper(), style="Head.TLabel").pack(side="left")
                r += 1
            st_l = tip_bind(ttk.Label(fr, text="", style="Card.TLabel", width=2, font="AD.Label"))
            st_l.grid(row=r, column=0, sticky="w")
            ttk.Label(fr, text=desc, style="Card.TLabel", wraplength=sp(360), justify="left").grid(
                row=r, column=1, sticky="w", pady=sp(2))
            path_l = FitLabel(fr)
            path_l.grid(row=r, column=2, padx=(sp(8), sp(8)))
            def do_pick(pick=pick):
                if pick(dlg):
                    upd_cache.clear(); refresh(); check_updates(items, lambda *a: dq.put(("ver",)))
            tip(Btn(fr, text="Указать…", command=do_pick),
                (f"Указать папку, где уже есть {desc.split(' — ')[0]}." if n in ("numpy", "uiautomation") else
                 "Указать папку, где уже есть ZLUDA (например, от SD.Next или ComfyUI-Zluda): она скопируется в "
                 "tools\\zluda." if n == "zluda" else
                 f"{desc}: указать, где программа уже установлена.")).grid(
                row=r, column=3, padx=(0, sp(8)), pady=sp(2))
            def do_dl(n=n, dl=dl, path_l=path_l):
                if n == "bandit":
                    os.makedirs(TOOLS, exist_ok=True)
                    free_ = shutil.disk_usage(TOOLS).free / 2 ** 30
                    gb_ = f"~{BANDIT_SIZE_GB:g} ГБ" if IS_WIN or not has_amd() else "до 20 ГБ: PyTorch для AMD большой"
                    miss_ = [m_["title"].split(" — ")[0] for k_, m_ in BANDIT_MODELS.items()
                             if not m_.get("custom") and (not AI_BETA or k_ in AI_BETA_MODELS) and not bandit_ready(k_)]
                    if bandit_python() and bandit_inference():
                        if not messagebox.askyesno(
                                "Инструменты",
                                (f"Скачать модель {', '.join(miss_)}? Python, PyTorch и код MSST уже установлены и не "
                                 f"скачиваются заново.\n\nСвободно на диске: {free_:.0f}\u00a0ГБ. Нужен интернет."
                                 if miss_ else
                                 "ИИ уже установлен. Проверить установку и скачать то, чего не хватает? Установленные "
                                 "PyTorch и модели не заменяются."), parent=dlg):
                            return
                    elif not messagebox.askyesno(
                            "Инструменты", f"Скачать и установить «ИИ: Kim и BandIt» в {os.path.join('tools', 'ai', 'bandit')} ({gb_}): "
                                      f"свой Python 3.12, PyTorch ({gpu_text()}), код MSST и модели "
                                      f"({', '.join(m_['title'].split(' — ')[0] for k_, m_ in BANDIT_MODELS.items() if not AI_BETA or k_ in AI_BETA_MODELS)})?\n\nСвободно на диске: {free_:.0f} ГБ. Нужен "
                                      "интернет, 10–30 минут. Уже установленное не скачивается заново.", parent=dlg):
                        return
                for x_ in mates.get(n, (n,)):
                    if x_ in rows:
                        busy[x_] = "Установка…" if n in ("numpy", "uiautomation") else "Загрузка…"
                        rows[x_][1].configure(text=busy[x_])
                def work():
                    try:
                        dl(lambda f: dq.put(("prog", n, f)), lambda t: q.put(("log", "  " + t)))
                        dq.put(("done", n, None))
                    except Exception as ex:
                        dq.put(("done", n, str(ex)))
                threading.Thread(target=work, daemon=True).start()
            if n == "dme":
                pass
            elif n == "wine":
                Btn(fr, text="Скачать", command=lambda: messagebox.showinfo(
                    "Wine", "Wine ставится как пакет системы: в Ubuntu и distrobox программы — "
                            "sudo apt install wine64 (или wine). Подойдёт и Wine из PortProton (папка "
                            "dist/WINE_LG…): программа находит его сама.", parent=dlg)).grid(
                    row=r, column=4, pady=sp(2))
            else:
                Btn(fr, text="Скачать", command=do_dl).grid(row=r, column=4, pady=sp(2))
            warn_l = tip_bind(tk.Label(fr, text="", bg=CARD, fg=WARNC, font="AD.H1", width=2, cursor="hand2"))
            warn_l.grid(row=r, column=5)
            info = {"tip": ""}
            path_l._mates += [warn_l, st_l]
            rows[n] = (st_l, path_l, warn_l, info)
            r += 1
            if n == "dme":
                ttk.Label(fr, text=DME_HINT + ".", style="Muted.TLabel", wraplength=sp(560), justify="left").grid(
                    row=r, column=1, columnspan=4, sticky="w", pady=(0, sp(2)))
                r += 1
        def poll_dq():
            if not dlg.winfo_exists():
                return
            changed = False
            try:
                while True:
                    m = dq.get_nowait()
                    if m[0] in ("prog", "start"):
                        t_ = (f"Загрузка… {m[2] * 100:.0f} %" if m[0] == "prog" else
                              "Установка…" if m[1] in ("numpy", "uiautomation") else "Загрузка…")
                        for x_ in mates.get(m[1], (m[1],)):
                            if x_ in rows:
                                busy[x_] = t_
                                rows[x_][1].configure(text=t_)
                    elif m[0] == "fail":
                        for x_ in mates.get(m[1], (m[1],)):
                            busy.pop(x_, None)
                        changed = True
                    elif m[0] == "all":
                        errs_, cmd_ = m[1], m[2]
                        busy.clear()
                        note_ = ("\n\n" + m[3]) if len(m) > 3 and m[3] else ""
                        if errs_:
                            messagebox.showerror("Скачать всё нужное", "Не удалось загрузить:\n\n" + "\n\n".join(errs_) +
                                                 "\n\nОстальное установлено. Нажмите «Скачать всё нужное» ещё раз — "
                                                 "загрузится только недостающее." + note_, parent=dlg)
                        else:
                            messagebox.showinfo("Скачать всё нужное", "Готово." + note_ + (
                                "\n\nОсталось поставить пакеты системы (команда в буфере обмена):\n" + cmd_
                                if cmd_ else ""), parent=dlg)
                        changed = True
                    elif m[0] == "done":
                        for x_ in mates.get(m[1], (m[1],)):
                            busy.pop(x_, None)
                        if m[2]:
                            messagebox.showerror("Не удалось скачать", f"{m[1]}: {m[2]}", parent=dlg)
                        else:
                            upd_cache.pop(m[1], None)
                            if m[1] == "mpv":
                                upd_cache.pop("yt-dlp", None)
                            if m[1] in ("ffmpeg", "ffprobe", "mkvmerge", "mkvextract"):
                                for g in ("ffmpeg", "ffprobe", "mkvmerge", "mkvextract"):
                                    upd_cache.pop(g, None)
                            check_updates([it for it in items if it[0] not in upd_cache],
                                          lambda *a: dq.put(("ver",)))
                        changed = True
                    else:
                        changed = True
            except queue.Empty:
                pass
            yf_ = ytdlp_fetching()
            if ytf_ and not yf_:
                changed = True
            ytf_[:] = [True] if yf_ else []
            if changed:
                refresh(); update_tools_mark()
            dlg.after(300, poll_dq)
        ytf_ = [True] if ytdlp_fetching() else []
        if not upd_cache:
            check_updates(items, lambda *a: dq.put(("ver",)))
        poll_dq()
        def collect():
            os.makedirs(TOOLS, exist_ok=True)
            n_ok = 0
            for n, p in tools_map().items():
                if p and os.path.dirname(os.path.abspath(p)) != os.path.abspath(TOOLS):
                    try:
                        shutil.copy2(p, os.path.join(TOOLS, n + EXE)); n_ok += 1
                        if n in ("mkvmerge", "mkvextract"):
                            d = os.path.dirname(p)
                            for fn in os.listdir(d):
                                if fn.lower().endswith(".dll"):
                                    shutil.copy2(os.path.join(d, fn), os.path.join(TOOLS, fn))
                        settings.setdefault("tools", {}).pop(n, None)
                    except Exception as ex:
                        messagebox.showerror("Копирование", f"{n}: {ex}", parent=dlg)
            save_settings(settings)
            refresh()
            messagebox.showinfo("Готово", f"Скопировано в tools: {n_ok}", parent=dlg)
        def get_all():
            by_ = {it[0]: it for it in items}
            names_ = all_names()
            todo_, pkgs_ = [], []
            for g_ in ALL_GROUPS:
                g2_ = [x for x in g_ if x in by_]
                if not g2_ or all(where_safe(by_[x]) for x in g2_):
                    continue
                if not IS_WIN and g2_[0] in LINUX_PKG:
                    pkgs_.append(LINUX_PKG[g2_[0]])
                else:
                    todo_.append(g2_[0])
            cmd_ = linux_pkg_hint(" ".join(dict.fromkeys(pkgs_))) if pkgs_ else ""
            if not todo_:
                if cmd_:
                    try:
                        dlg.clipboard_clear(); dlg.clipboard_append(cmd_)
                    except Exception:
                        pass
                    messagebox.showinfo("Скачать всё нужное", "Всё, что программа качает сама, уже есть.\n\n"
                                        "Осталось поставить пакеты системы (команда скопирована — вставьте в "
                                        "терминал):\n\n" + cmd_, parent=dlg)
                else:
                    messagebox.showinfo("Скачать всё нужное", "Все нужные компоненты уже установлены.", parent=dlg)
                return
            os.makedirs(TOOLS, exist_ok=True)
            free_ = shutil.disk_usage(TOOLS).free / 2 ** 30
            txt_ = ("Скачать и поставить:\n• " + "\n• ".join(
                [names_[n_] for n_ in todo_])
                + f"\n\nСвободно на диске: {free_:.0f}\u00a0ГБ. Нужен интернет. Уже установленное не скачивается.")
            if cmd_:
                txt_ += ("\n\nПакеты системы ставятся отдельно (команда будет скопирована — вставьте в "
                         "терминал):\n" + cmd_)
            txt_ += ("\n\nDolby Media Encoder не качается: он устанавливается отдельно, нужна своя лицензия "
                     "Dolby (строка «Dolby Media Encoder» — «Указать…»).")
            if not messagebox.askyesno("Скачать всё нужное", txt_, parent=dlg):
                return
            if cmd_:
                try:
                    dlg.clipboard_clear(); dlg.clipboard_append(cmd_)
                except Exception:
                    pass
            for n_ in todo_:
                for x_ in mates.get(n_, (n_,)):
                    if x_ in rows:
                        busy[x_] = "В очереди…"
                        rows[x_][1].configure(text="В очереди…")
            act_log("инструменты", "скачать всё нужное: " + ", ".join(todo_) + (f"; пакеты системы: {cmd_}" if cmd_ else ""))

            def work():
                errs_ = []
                np_note["batch"], np_note["note"] = True, ""
                for n_ in todo_:
                    dq.put(("start", n_))
                    try:
                        by_[n_][5](lambda f, n_=n_: dq.put(("prog", n_, f)), lambda t: q.put(("log", "  " + t)))
                        dq.put(("done", n_, None))
                    except Exception as ex:
                        errs_.append(f"{names_.get(n_, n_)}: {str(ex)[:300]}")
                        dq.put(("fail", n_))
                np_note["batch"] = False
                dq.put(("all", errs_, cmd_, np_note["note"]))
            threading.Thread(target=work, daemon=True).start()

        tip(Btn(tb, text="Скачать всё нужное", kind="primary", command=get_all),
            f"Установить всё из раздела «Нужно для работы»: {ALL_SHORT}. Уже установленное "
            "пропускается." + ("" if IS_WIN else " В Linux ffmpeg, MKVToolNix и mpv — пакеты системы: команда "
                                                 "копируется для терминала.")).grid(row=0, column=0, sticky="nw")
        ui_wrap(ttk.Label(tb, text=f"{ALL_SHORT} — одной кнопкой; уже установленное пропускается",
                          style="Muted.TLabel"), first=sp(480)).grid(
            row=0, column=1, sticky="ew", padx=(sp(12), 0))
        bb.add(tip(Btn(bb, text="Скопировать в папку программы", command=collect),
                   "Скопировать найденные компоненты в папку программы."))
        def make_archive():
            import zipfile
            out = filedialog.asksaveasfilename(title="Архив программы для передачи", defaultextension=".zip",
                                               initialfile="AtmosDub.zip", filetypes=[("ZIP", "*.zip")], parent=dlg)
            if not out:
                return
            skip_dirs = {"__pycache__", "dme_slim", "dme_slim_removed", "dolby media encoder", "ai"}
            skip_files = {"settings.json", "settings.bad.json", "settings_test.json", "settings_test.bad.json", "license.lic"}
            def work():
                files = []
                for d, ds, fs in os.walk(HERE):
                    ds[:] = [x for x in ds if x.lower() not in skip_dirs and not x.lower().endswith("_atmosdub")]
                    for f in fs:
                        fl = f.lower()
                        if fl in skip_files or fl.startswith(("dme_", "make_sample")) or fl.endswith((".log", ".lic")):
                            continue
                        files.append(os.path.join(d, f))
                total = sum(os.path.getsize(f) for f in files) or 1
                done = 0
                with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
                    for f in files:
                        z.write(f, os.path.join("AtmosDub", os.path.relpath(f, HERE)))
                        done += os.path.getsize(f)
                        q.put(("progress", done / total, "архив"))
                q.put(("msg", "Архив", f"Готово: {out}\n{fmt_size(os.path.getsize(out))}, файлов: {len(files)}.\n\n"
                                       "Без Dolby Media Encoder, лицензии и ваших настроек — для Atmos получателю "
                                       "нужен свой DME."))
            threading.Thread(target=work, daemon=True).start()
        bb.add(tip(Btn(bb, text="Создать архив для переноса", command=make_archive),
                   "Упаковать программу со всеми компонентами в архив для переноса на другой компьютер."))
        if IS_WIN:
            bb.add(tip(Btn(bb, text="Создать ярлык на рабочем столе", command=lambda: make_shortcut(dlg)),
                       "Создать на рабочем столе ярлык AtmosDub; фильм можно перетаскивать прямо на него."))
        bb.add(tip(Btn(bb, text="Проверить обновления", command=lambda: app_update(True, dlg)),
                   "Проверить, вышла ли новая версия AtmosDub."))
        bb.add(ttk.Label(bb, text=f"Размер окон: {round(UI_K * 100)}\u00a0%", style="Muted.TLabel"), gap=sp(16))
        bb.add(tip(Btn(bb, text="−", width=2, command=lambda: ui_zoom(-0.1)), "Уменьшить (после перезапуска)"),
               keep=True)
        bb.add(tip(Btn(bb, text="+", width=2, command=lambda: ui_zoom(0.1)), "Увеличить (после перезапуска)"),
               gap=sp(4), keep=True)
        bb.add(tip(Btn(bb, text="По размеру экрана", command=lambda: ui_zoom(0)),
                   "Подобрать размер по экрану (после перезапуска)"), gap=sp(4), keep=True)
        if IS_WIN:
            v_sharp = tk.BooleanVar(value=bool(settings.get("ui_sharp")))

            def set_sharp():
                settings["ui_sharp"] = bool(v_sharp.get())
                if not settings["ui_sharp"]:
                    settings.pop("ui_sharp", None)
                save_settings(settings)
                messagebox.showinfo(APP, "Изменение вступит в силу после перезапуска программы.", parent=dlg)
            bb.add(tip(ttk.Checkbutton(bb, text="Чёткий текст", variable=v_sharp, command=set_sharp),
                       "Выключено: при масштабе Windows 125–300\u00a0% окна программы увеличивает сама Windows, текст "
                       "чуть мягче.\nВключено: окна и текст в масштабе Windows рисует сама программа, текст "
                       "чёткий."), gap=sp(12))
        Btn(bbr, text="Закрыть", command=dlg.destroy).pack(side="right")
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        dlg._refresh = refresh
        root._tools_dlg = dlg
        refresh()
        ui_fit(dlg, root, size=lambda: (max(sp(960), fr.winfo_reqwidth() + sp(UI_SB_THIN) + sp(4)),
                                        tb.winfo_reqheight() + fr.winfo_reqheight() + bbar.winfo_reqheight() + sp(4)),
               min_size=(sp(640), sp(440)))
        dlg.grab_set()

    def make_shortcut(parent=None):
        if not IS_WIN:
            return
        desk = os.path.join(os.path.expanduser("~"), "Desktop")
        if not os.path.isdir(desk):
            desk = os.path.join(os.path.expanduser("~"), "OneDrive", "Desktop")
        lnk = os.path.join(desk, "AtmosDub.lnk")
        pyw = sys.executable if sys.executable.lower().endswith("pythonw.exe") else \
            os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        sys_ = os.environ.get("ATMOSDUB_SYS_PY", "")
        if own_py_running() and sys_ and not own_py_running(sys_):
            w_ = sys_ if sys_.lower().endswith("pythonw.exe") else os.path.join(os.path.dirname(sys_), "pythonw.exe")
            if os.path.isfile(w_):
                pyw = w_
        script = os.path.abspath(__file__)
        q_, arg_ = ps_quote, ps_quote('"' + script + '"')
        ps = (f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut({q_(lnk)});"
              f"$s.TargetPath={q_(pyw)};$s.Arguments={arg_};$s.WorkingDirectory={q_(HERE)};"
              f"$s.IconLocation={q_(pyw + ',0')};$s.Description='AtmosDub';$s.Save()")
        r = subprocess.run([win_exe("powershell"), "-NoProfile", "-Command", ps], creationflags=NOWIN,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if r.returncode == 0:
            messagebox.showinfo("Ярлык", "На рабочем столе создан ярлык AtmosDub. Фильмы можно перетаскивать прямо "
                                         "на него.", parent=parent or root)
        else:
            messagebox.showerror("Ярлык", "Ярлык не создан:\n" + r.stdout.decode("utf-8", "replace")[-500:],
                                 parent=parent or root)

    b_tools = Btn(bar, text="Инструменты", command=tools_dialog)
    b_tools.pack(side="left")
    tools_mark = tk.Label(bar, text="", bg=BG, fg=WARNC, font="AD.H1", width=1)
    tools_mark.pack(side="left", padx=(sp(2), sp(4)))
    tools_mark._tip = ""
    tools_mark.bind("<Enter>", lambda e: TIP_HOOK["show"] and TIP_HOOK["show"](e), add="+")
    tools_mark.bind("<Leave>", lambda e: TIP_HOOK["hide"] and TIP_HOOK["hide"](e), add="+")
    TOOLS_TIP = ("Компоненты, нужные AtmosDub: что установлено, версии, обновления и установка всего нужного одной "
                 "кнопкой.")
    MARK_NAMES = {"bandit": "ИИ", "numpy": "NumPy", "mkvmerge": "MKVToolNix", "mkvextract": "MKVToolNix", "ffprobe": "ffmpeg",
                  "wine": "Wine", "dme": "Dolby Media Encoder", "python": "Python",
                  "dtsx": "dtsx-decode"}

    def update_tools_mark():
        hv_ = dict(have_cache)
        dme_ = bool(hv_.get("dme", (None, False))[1])
        marks_ = [tool_status(n_, lv_, ok_, dme_)[0] for n_, (lv_, ok_) in hv_.items()]
        newer = [k for k, v in list(upd_cache.items()) if is_newer(v[1], v[0])]
        ymiss_ = bool(_YTDLP_BG["tried"]) and ytdlp_missing()
        try:
            cbad_ = bool(hv_.get("cavern", (None, False))[1]) and not cavern_files_ok()
        except Exception:
            cbad_ = False
        err_ = "✕" in marks_
        tools_mark.configure(text="!" if err_ or newer or ymiss_ or cbad_ or "!" in marks_ else "",
                             fg=ERRC if err_ else WARNC)
        nm_ = lambda ks: ", ".join(dict.fromkeys(MARK_NAMES.get(k_, k_) for k_ in ks))
        by_ = {}
        for n_, (lv_, ok_) in hv_.items():
            by_.setdefault((tool_status(n_, lv_, ok_, dme_)[0], lv_), []).append(n_)
        core_, main_, dmeo_ = by_.get(("✕", "core"), []), by_.get(("!", "main"), []), by_.get(("!", "dme"), [])
        main_ = [k_ for k_ in main_ if MARK_NAMES.get(k_, k_) not in {MARK_NAMES.get(c_, c_) for c_ in core_}]
        why_ = [x_ for x_ in (
            (f"Не установлено то, без чего программа не работает: {nm_(core_)}." if core_ else ""),
            (f"Не установлено нужное: {nm_(main_)}." if main_ else ""),
            (f"Для Dolby Media Encoder не установлено: {nm_(dmeo_)}." if dmeo_ else ""),
            (f"Вышла новая версия: {nm_(newer)}." if newer else ""),
            ("Не установлен yt-dlp — ссылки из интернета в плеере не откроются («Скачать» в строке mpv)."
             if ymiss_ else ""),
            ("Cavernize установлен не полностью или смешаны версии — «Скачать» в его строке окна «Инструменты»."
             if cbad_ else "")) if x_]
        if core_ or main_:
            why_.append("Поставить — «Скачать всё нужное» в окне «Инструменты».")
        tools_mark._tip = " ".join(why_)
        b_tools._tip = TOOLS_TIP + ("\n\n" + " ".join(why_) if why_ else "")

    def mark_loop(k=0):
        update_tools_mark()
        if k < 90 or ytdlp_fetching():
            root.after(2000, mark_loop, k + 1)
    if IS_WIN:
        threading.Thread(target=gpu_list, daemon=True).start()
    root.after(4000, lambda: (check_updates(tool_items(), lambda *a: None), mark_loop()))
    root.after(8000, lambda: ytdlp_autofetch(settings, done=ytdlp_check))

    def show_about():
        dlg = tk.Toplevel(root)
        dlg.title("О программе")
        dlg.configure(bg=BG)
        dlg.transient(root)
        hd = ttk.Frame(dlg, padding=(sp(16), sp(12), sp(16), sp(8)))
        hd.pack(side="top", fill="x")
        ttk.Label(hd, text="◆ ", style="Logo.TLabel").pack(side="left")
        ttk.Label(hd, text=f"{APP} {VERSION_LABEL}", style="Title.TLabel").pack(side="left")
        ft = ttk.Frame(dlg, padding=(sp(16), sp(8), sp(16), sp(12)))
        ft.pack(side="bottom", fill="x")
        ft.columnconfigure(1, weight=1)
        Btn(ft, text="Закрыть", command=dlg.destroy).grid(row=0, column=2, sticky="e", padx=(sp(8), 0))
        mid = ttk.Frame(dlg, padding=(sp(16), 0, sp(16), 0))
        mid.pack(fill="both", expand=True)
        t = tk.Text(mid, wrap="word", bg=BG, fg=TXT, font="AD.Body", relief="flat", bd=0, highlightthickness=0,
                    cursor="arrow", width=1, height=1, padx=0, pady=0, takefocus=0)
        sb = ttk.Scrollbar(mid, orient="vertical", command=t.yview, style="Thin.Vertical.TScrollbar")
        t.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        t.pack(side="left", fill="both", expand=True)
        m_ = sp(12)
        t.tag_configure("g", background=HEAD, foreground=PAL["TXT_HEAD"], font="AD.H2", lmargin1=m_, lmargin2=m_,
                        spacing1=sp(6), spacing3=sp(6))
        t.tag_configure("gap", font="AD.Caption", spacing1=0, spacing3=0)
        t.tag_configure("n", font="AD.Label", lmargin1=m_, lmargin2=m_, rmargin=m_, spacing1=sp(6))
        t.tag_configure("d", lmargin1=m_, lmargin2=m_, rmargin=m_, spacing1=sp(2), spacing3=sp(6))
        t.tag_configure("p", spacing1=sp(6))
        t.tag_configure("odd", background=PANEL)
        t.tag_configure("even", background=PAL["PANEL_ALT"])
        about_rows = (USER_FEATURES +
                      [("Сторонние компоненты",
                        [(n_, f"{what} {who}.") for n_, what, who in CREDITS if n_ != "AtmosDub"]),
                       ("Условия использования", [("", p_) for p_ in USER_TERMS.split("\n")]),
                       ("Авторы", [(f"{APP} {VERSION_LABEL}", "Samick и Claude")])])
        for gi_, (group, rows) in enumerate(about_rows):
            if gi_:
                t.insert("end", "\n", "gap")
            t.insert("end", group.upper() + "\n", "g")
            for n, (name, desc) in enumerate(rows):
                bg_ = "odd" if n % 2 == 0 or not name else "even"
                if name:
                    t.insert("end", name + "\n", ("n", bg_))
                t.insert("end", desc + ("\n" if (gi_, n) != (len(about_rows) - 1, len(rows) - 1) else ""),
                         ("d", bg_) if name else ("d", "p", bg_))
        t.configure(state="disabled")
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        dlg.protocol("WM_DELETE_WINDOW", dlg.destroy)
        ui_fit(dlg, root, size=(sp(900), sp(720)), min_size=(sp(520), sp(320)))

    Btn(bar, text="О программе", command=show_about).pack(side="left")

    def missing_tools():
        tm = tools_map()
        return [n for n, (d, need) in TOOL_INFO.items() if need and not tm.get(n)], tm
