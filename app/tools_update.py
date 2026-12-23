# -*- coding: utf-8 -*-


VERSIONS_FILE = os.path.join(TOOLS, "versions.json")


def _vers_load():
    try:
        return json.load(open(VERSIONS_FILE, encoding="utf-8"))
    except Exception:
        return {}


def _vers_save(name, ver):
    d = _vers_load()
    d[name] = ver
    try:
        os.makedirs(TOOLS, exist_ok=True)
        json.dump(d, open(VERSIONS_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    except Exception:
        pass


def _gh(path):
    import urllib.request
    return json.loads(urllib.request.urlopen(urllib.request.Request(
        "https://api.github.com/repos/" + path, headers={"User-Agent": "AtmosDub"}), timeout=30).read().decode())


def _gh_releases(repo, n=15):
    import urllib.request, urllib.error
    try:
        return _gh(f"{repo}/releases?per_page={n}")
    except Exception as ex:
        api_err = ex
    try:
        hd = {"User-Agent": "Mozilla/5.0 AtmosDub", "Accept": "text/html"}
        r = urllib.request.urlopen(urllib.request.Request(f"https://github.com/{repo}/releases/latest", headers=hd),
                                   timeout=30)
        tag = r.geturl().rstrip("/").rsplit("/tag/", 1)[-1]
        if "/" in tag or not tag:
            raise RuntimeError("страница выпусков без тега")
        html = urllib.request.urlopen(urllib.request.Request(
            f"https://github.com/{repo}/releases/expanded_assets/{tag}", headers=hd), timeout=30).read().decode(
            "utf-8", "replace")
        assets = []
        for href in dict.fromkeys(re.findall(r'href="(/[^"]+?/releases/download/[^"]+)"', html)):
            assets.append({"name": href.rsplit("/", 1)[-1].replace("%2B", "+"),
                           "browser_download_url": "https://github.com" + href})
        act_log("инструменты", f"{repo}: API GitHub не ответил ({api_err}) — взял страницу выпуска {tag}")
        return [{"tag_name": tag, "prerelease": False, "assets": assets}]
    except Exception as ex2:
        raise RuntimeError(f"GitHub не ответил: {_net_reason(api_err)}; страница выпусков — {_net_reason(ex2)}")


def _net_reason(ex):
    t = str(ex)
    code = getattr(ex, "code", None)
    if code == 403 or code == 429:
        return f"сайт отказал ({code}: ограничение запросов или доступ закрыт — попробуйте позже)"
    if code == 404:
        return "нет такой страницы (404)"
    if code:
        return f"ошибка сайта {code}"
    if "timed out" in t.lower():
        return "сайт не ответил вовремя"
    if "CERTIFICATE" in t.upper():
        return "ошибка сертификата (проверьте дату и время на компьютере; если верно — возможно, антивирус " \
               "проверяет HTTPS-соединения: отключите в нём эту проверку)"
    if "Name or service not known" in t or "getaddrinfo" in t or "nodename" in t:
        return "нет интернета или сайт не найден"
    return t[:160]


_LATEST_TTL = 6 * 3600
_LATEST_KEY = {"ffprobe": "ffmpeg", "mkvextract": "mkvmerge"}


def latest_cached(name, fn):
    k = _LATEST_KEY.get(name, name)
    d = _vers_load()
    c = (d.get("_latest") or {}).get(k)
    if c and time.time() - c[1] < _LATEST_TTL:
        return c[0]
    v = fn()
    try:
        d = _vers_load()
        d.setdefault("_latest", {})[k] = [v, time.time()]
        os.makedirs(TOOLS, exist_ok=True)
        json.dump(d, open(VERSIONS_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    except Exception:
        pass
    return v


def linux_pkg_hint(pkg):
    if shutil.which("pacman"):
        arch = " ".join({"mkvtoolnix": "mkvtoolnix-cli"}.get(p_, p_) for p_ in pkg.split())
        so = os.path.isfile("/etc/os-release") and "steamos" in open("/etc/os-release", encoding="utf-8",
                                                                      errors="replace").read().lower()
        return ("sudo steamos-readonly disable && " if so else "") + f"sudo pacman -S {arch}"
    if shutil.which("dnf"):
        return f"sudo dnf install {pkg}"
    return f"sudo apt install {pkg}"


def _vtuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v or "")[:4])


def _gh_asset(repo, pattern, prerelease=False):
    rels = _gh_releases(repo)
    best = None
    for r in rels:
        if r.get("prerelease") and not prerelease:
            continue
        for a in r.get("assets", []):
            m = re.match(pattern, a["name"], re.I)
            if m:
                ver = m.group(1) if m.groups() else r.get("tag_name", "")
                cand = (ver, a["browser_download_url"], a["name"])
                if best is None or _vtuple(cand[0]) > _vtuple(best[0]):
                    best = cand
        if best and not re.search(r"\d+\.\d+", best[0]):
            break
    if not best:
        raise RuntimeError(f"в выпусках {repo} нет нужного архива")
    return best


TOOL_SOURCES = {
    "ffmpeg": ("BtbN/FFmpeg-Builds", r"^ffmpeg-n(\d+\.\d+(?:\.\d+)?)-(?:\d+-g[0-9a-f]+|latest)-win64-gpl-\d+\.\d+\.zip$"),
    "ffprobe": ("BtbN/FFmpeg-Builds", r"^ffmpeg-n(\d+\.\d+(?:\.\d+)?)-(?:\d+-g[0-9a-f]+|latest)-win64-gpl-\d+\.\d+\.zip$"),
    "truehdd": ("truehdd/truehdd", r"^truehdd-(\d+\.\d+\.\d+)-x86_64-pc-windows-msvc\.zip$"),
    "dovi_tool": ("quietvoid/dovi_tool", r"^dovi_tool-(\d+\.\d+\.\d+)-x86_64-pc-windows-msvc\.zip$"),
    "mkvmerge": ("mkvtoolnix", None),
    "mkvextract": ("mkvtoolnix", None),
    "mpv": ("zhongfly/mpv-winbuild", r"^mpv-x86_64-(\d{8})-git-[0-9a-f]+\.7z$"),
    "whisper": ("lemonade-sdk/whisper.cpp-rocm", None),
    "yt-dlp": ("yt-dlp/yt-dlp", r"^yt-dlp\.exe$" if IS_WIN else r"^yt-dlp$"),
}
if not IS_WIN:
    TOOL_SOURCES.update({
        "truehdd": ("truehdd/truehdd", r"^truehdd-(\d+\.\d+\.\d+)-x86_64-unknown-linux-musl\.tar\.gz$"),
        "dovi_tool": ("quietvoid/dovi_tool", r"^dovi_tool-(\d+\.\d+\.\d+)-x86_64-unknown-linux-musl\.tar\.gz$"),
    })
LINUX_PKG = {"ffmpeg": "ffmpeg", "ffprobe": "ffmpeg", "mkvmerge": "mkvtoolnix", "mkvextract": "mkvtoolnix",
             "mpv": "mpv"}


CREDITS = [
    ("AtmosDub", "Сама программа: русская озвучка в оригинальную дорожку.", f"Авторы: Samick и Claude (ИИ-помощник Anthropic). AtmosDub {VERSION_LABEL}, © 2026"),
    ("Dolby Media Encoder (DME)", "Кодирование Dolby TrueHD с Dolby Atmos. Нужна своя лицензия Dolby.",
     "© Dolby Laboratories, Inc. Коммерческая программа. Dolby, Dolby Atmos, Dolby TrueHD и символ двойного D — "
     "товарные знаки Dolby Laboratories"),
    ("FFmpeg / ffprobe", "Декодирование, сведение, кодирование DD/DD+/FLAC, чтение дорожек.",
     "© разработчики FFmpeg (проект основан Фабрисом Белларом), LGPL/GPL; сборки для Windows — BtbN (GitHub)"),
    ("truehdd", "Разбор TrueHD Atmos на объекты, проверка потока.", "© авторы проекта truehdd (github.com/truehdd)"),
    ("MKVToolNix (mkvmerge, mkvextract)", "Сборка и разбор MKV.", "© Мориц Бункус (Moritz Bunkus) и соавторы, GPL v2"),
    ("dovi_tool", "Подробности Dolby Vision.", "© quietvoid, MIT"),
    ("mpv", "Встроенный плеер.", "© разработчики mpv, GPL v2+ / LGPL; сборки для Windows — zhongfly (GitHub)"),
    ("7-Zip (7zr.exe)", "Распаковка архивов .7z (mpv, MKVToolNix, Cavernize), если не справился tar Windows"
                        + ("; скачивается в tools\\7zip." if IS_WIN else "."),
     "© Игорь Павлов (Igor Pavlov): общественное достояние (LZMA SDK) / GNU LGPL; github.com/ip7z/7zip"),
    ("yt-dlp", "Видео по ссылкам из интернета во встроенном плеере.", "© разработчики yt-dlp (yt-dlp contributors), "
                                                                     "Unlicense (общественное достояние)"),
    ("whisper.cpp", "Распознавание речи без интернета.", "© Георгий Герганов (Georgi Gerganov) и ggml-org, MIT; "
                                                          "модели Whisper — © OpenAI, MIT; сборки с Vulkan — проект Lemonade (github.com/lemonade-sdk)"),
    ("MIT KEMAR HRTF", "Объёмный звук в наушниках («Карта Atmos» → «Наушники 3D»): как звучит колонка с каждого "
                       "направления для левого и правого уха.",
     "© 1994 MIT Media Laboratory — Bill Gardner, Keith Martin; бесплатно, с указанием авторов"),
    ("Argos Translate", "Офлайн-перевод английский → русский.", "© Argos Open Technologies (P. J. Finlay), MIT"),
    ("CTranslate2", "Движок офлайн-перевода.", "© OpenNMT / SYSTRAN, MIT"),
    ("SentencePiece", "Формат словарей перевода (читается своим кодом AtmosDub).", "© Google, Apache 2.0"),
    ("NumPy", "Расчёты по звуку: сдвиг, речь, громкость.", "© разработчики NumPy, BSD"),
    ("BandIt / BandIt v2", "ИИ: делит звук кино на речь, музыку и эффекты — эхо английской речи, «Карта Atmos».",
     "© Karn N. Watcharasupat и соавторы, Apache 2.0; набор данных Divide and Remaster"),
    ("MelBand-Roformer Kim", "ИИ: находит голос даже под громкой музыкой и эффектами — разметка речи по "
                             "центру и бокам, план замены (модель, известная по Ultimate Vocal Remover).",
     "Модель — © Kimberley Jensen (KimberleyJSN, Hugging Face), MIT; архитектура Mel-Band RoFormer — "
     "Ju-Chiang Wang, Wei-Tsung Lu, Minz Won (ByteDance, 2023)"),
    ("Music-Source-Separation-Training", "Запуск моделей BandIt и Kim.", "© Роман Соловьёв (ZFTurbo) и соавторы, MIT"),
    ("DBS-TIGER (Dynamic Band Splitting)", "ИИ: делит звук кино на речь, музыку и эффекты — одна из моделей "
                                           "разметки речи.",
     "© Бинчжэ Чжан (Bingzhe Zhang), Кай Ли (Kai Li), Сяолинь Ху (Xiaolin Hu), Apache 2.0; архитектура TIGER — "
     "Mohan Xu, Kai Li и соавторы; набор данных Divide and Remaster v2"),
    ("Cavern / Cavernize", "Раскрывает DD+ Atmos (E-AC-3 JOC) в объекты — мастер Atmos для замены речи; "
                           "скачивается отдельно в tools\\cavern.",
     "© VoidXH (sbence.hu), github.com/VoidXH/Cavern; лицензия Cavern — бесплатно с указанием автора и ссылки, "
     "продавать нельзя"),

    ("dtsx-decode (DTSX_decoder)", "Раскрывает DTS:X в объекты — мастер Atmos для замены речи в фильмах с "
                                   "английским DTS:X; скачивается отдельно в tools\\dtsx.",
     "© almirus, github.com/almirus/DTSX_decoder; лицензия PolyForm Noncommercial 1.0.0 — бесплатно, только для "
     "некоммерческого использования; внутри — dcadec (© foo86, LGPL 2.1) и QR Code generator (© Project Nayuki, MIT)"),
    ("ZLUDA", "ИИ на видеокартах AMD Radeon в Windows, которые не поддерживает PyTorch ROCm (RX 6000 и более ранние): "
              "PyTorch для CUDA работает через неё.",
     "© Анджей Яник (Andrzej Janik, vosen) и соавторы, MIT / Apache 2.0; сборки для PyTorch — lshqqytiger "
     "(github.com/lshqqytiger/ZLUDA); ставится отдельно в tools\\zluda"),
    ("AMD HIP SDK", "Библиотеки AMD (rocBLAS, hipFFT и др.), через которые работает ZLUDA; ставится с сайта AMD.",
     "© Advanced Micro Devices, Inc., бесплатно (лицензия AMD); программой не распространяется"),
    ("NVIDIA TensorRT", "Ускоритель ИИ на видеокартах NVIDIA RTX (разметка Kim).",
     "© NVIDIA Corporation, NVIDIA TensorRT License; ставится отдельно в tools\\ai\\bandit\\trt"),
    ("ONNX / onnxscript", "Перевод модели Kim для TensorRT.", "© ONNX Project Contributors (Linux Foundation AI), "
                                                              "Apache 2.0; onnxscript — © Microsoft, MIT"),
    ("PyTorch", "Движок ИИ: разметка и сборка речи на видеокарте NVIDIA (CUDA) или AMD (ROCm, ZLUDA).", "© Meta Platforms и соавторы, BSD"),
    ("uv", "Установка Python и пакетов для ИИ.", "© Astral Software, MIT / Apache 2.0"),
    ("uiautomation", "Управление окном DME.", "© yinkaisheng, Apache 2.0"),
    ("comtypes", "Связь с Windows (COM) для uiautomation.", "© Томас Хеллер (Thomas Heller) и соавторы, MIT"),
    ("Python, Tcl/Tk", "Язык программы и окна.", "© Python Software Foundation (PSF License); Tcl/Tk — © Tcl Core Team, BSD"),
]


def latest_tool(name):
    src, pat = TOOL_SOURCES[name]
    if not IS_WIN and name in LINUX_PKG:
        return None, None, None
    if src == "mkvtoolnix":
        import urllib.request
        x = urllib.request.urlopen(urllib.request.Request("https://mkvtoolnix.download/latest-release.xml",
                                                          headers={"User-Agent": "AtmosDub"}), timeout=30).read().decode()
        v = re.search(r"<latest-source>.*?<version>([\d.]+)</version>", x, re.S).group(1)
        fn = f"mkvtoolnix-64-bit-{v}.7z"
        return v, f"https://mkvtoolnix.download/windows/releases/{v}/{fn}", fn
    if name == "whisper":
        tag, A = whisper_latest()
        return tag, A["vulkan"][0], A["vulkan"][1]
    return _gh_asset(src, pat)


def local_tool_version(name, path=None):
    stored = _vers_load().get(name)
    if name == "mpv" and not stored and path and os.path.isfile(path):
        return time.strftime("%Y%m%d", time.localtime(os.path.getmtime(path)))
    if name == "whisper":
        m = find_whisper_model()
        if not (find_whisper() or find_whisper_cpu()):
            return stored
        if stored and not stored.startswith("v") or not find_whisper_cpu():
            return "старая сборка (без видеокарты)"
        if m and os.path.basename(m) != WHISPER_MODEL_NAME:
            return f"{stored or ''} (старая модель)".strip()
        return stored
    if name == "mpv":
        return stored
    if not path:
        return None
    arg = {"ffmpeg": "-version", "ffprobe": "-version"}.get(name, "--version")
    try:
        r = subprocess.run([path, arg], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=15,
                           creationflags=NOWIN)
        first = r.stdout.decode("utf-8", "replace").strip().splitlines()[0]
    except Exception:
        return stored
    if name in ("ffmpeg", "ffprobe"):
        m = re.search(r"version n?(\d+\.\d+(?:\.\d+)?)", first)
        return m.group(1) if m else stored
    m = re.search(r"v?(\d+\.\d+(?:\.\d+)?)", first)
    return m.group(1) if m else stored


def is_newer(latest, local):
    if not latest or not local:
        return False
    if latest.startswith("rel."):
        return latest != local
    if re.fullmatch(r"b\d+", latest or ""):
        return latest != local
    a, b = _vtuple(latest), _vtuple(local)
    n = max(len(a), len(b))
    return a + (0,) * (n - len(a)) > b + (0,) * (n - len(b))


def _extract(arc, dst, log=None, progress=None):
    os.makedirs(dst, exist_ok=True)
    if arc.lower().endswith(".zip"):
        import zipfile
        with zipfile.ZipFile(arc) as z:
            z.extractall(dst)
        return
    if re.search(r"\.(tar\.gz|tgz|tar\.xz|tar\.bz2|tar)$", arc.lower()):
        import tarfile
        with tarfile.open(arc) as t:
            try:
                t.extractall(dst, filter="data")
            except TypeError:
                t.extractall(dst)
        return
    extract_7z(arc, dst, log=log, progress=progress)


SEVENZR_VER = "26.06"
SEVENZR_URL = f"https://github.com/ip7z/7zip/releases/download/{SEVENZR_VER}/7zr.exe"
SEVENZR_SHA256 = "e80db2dad715a6c5adabe292d31ed54e11f4e9b99ca349827b50573b175891bc"
SEVENZR_DIR = os.path.join(TOOLS, "7zip")


def _file_sha256(path):
    import hashlib
    h_ = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h_.update(b)
    return h_.hexdigest()


_SEVENZR_LOCK = threading.Lock()


def sevenzr_exe(log=None, progress=None):
    with _SEVENZR_LOCK:
        return _sevenzr_exe(log, progress)


def _sevenzr_exe(log=None, progress=None):
    p_ = os.path.join(SEVENZR_DIR, "7zr.exe")
    try:
        if os.path.isfile(p_) and _file_sha256(p_) == SEVENZR_SHA256:
            return p_
    except OSError:
        pass
    os.makedirs(SEVENZR_DIR, exist_ok=True)
    tmp = p_ + ".dl"
    try:
        http_download(SEVENZR_URL, tmp, progress or (lambda f: None), log or (lambda t: None),
                      f"распаковщик 7-Zip {SEVENZR_VER} (7zr.exe)")
        got = _file_sha256(tmp)
        if got != SEVENZR_SHA256:
            raise RuntimeError(f"скачанный 7zr.exe не совпал с проверенным (sha256 {got[:16]}…) — не взят")
        os.replace(tmp, p_)
    finally:
        for f_ in (tmp, tmp + ".part"):
            try:
                os.remove(f_)
            except OSError:
                pass
    _vers_save("7zr", SEVENZR_VER)
    return p_


def extract_7z(arc, dst, log=None, progress=None, check=None):
    os.makedirs(dst, exist_ok=True)
    check = check or (lambda d_: any(os.scandir(d_)))
    fresh = not any(os.scandir(dst))
    why = []
    name = os.path.basename(arc)

    def clean():
        if fresh:
            shutil.rmtree(dst, ignore_errors=True)
            os.makedirs(dst, exist_ok=True)

    def run_(how, cmd):
        try:
            r = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               creationflags=NOWIN, timeout=1800)
        except Exception as ex:
            why.append(f"{how}: {ex}")
            clean()
            return False
        if r.returncode == 0 and check(dst):
            act_log("распаковка", f"{name}: {how}" + (f" (до этого: {'; '.join(why)})" if why else ""))
            return True
        tail = r.stdout.decode("utf-8", "replace").strip().splitlines()[-1:] or [""]
        why.append(f"{how}: код {r.returncode} {tail[0][:120]}".rstrip())
        clean()
        return False

    if IS_WIN:
        if run_("tar Windows", [win_exe("tar"), "-xf", arc, "-C", dst]):
            return
        for base in program_files_dirs():
            p_ = os.path.join(base, "7-Zip", "7z.exe")
            if os.path.isfile(p_) and run_("7-Zip из Program Files", [p_, "x", "-y", "-o" + dst, arc]):
                return
        try:
            z_ = sevenzr_exe(log, progress)
        except Cancelled:
            raise
        except Exception as ex:
            z_ = None
            why.append(f"7zr.exe: {ex}")
        if z_ and run_(f"7zr.exe {SEVENZR_VER}", [z_, "x", "-y", "-o" + dst, arc]):
            return
    else:
        for n_ in ("7zz", "7z", "7za"):
            p_ = shutil.which(n_)
            if p_ and run_(f"{n_} системы", [p_, "x", "-y", "-o" + dst, arc]):
                return
    try:
        import py7zr
    except ImportError:
        py7zr = None
        if not IS_WIN:
            rc_, out_ = pip_target(["py7zr"])
            try:
                import py7zr
            except ImportError:
                why.append(f"py7zr не поставился (код {rc_})")
        else:
            why.append("py7zr не установлен")
    if py7zr is not None:
        try:
            with py7zr.SevenZipFile(arc) as z:
                z.extractall(dst)
            if check(dst):
                act_log("распаковка", f"{name}: py7zr" + (f" (до этого: {'; '.join(why)})" if why else ""))
                return
            why.append("py7zr: распаковалось не то")
        except Exception as ex:
            why.append(f"py7zr: {ex}")
        clean()
    act_log("распаковка", f"{name}: не распаковано — {'; '.join(why)}")
    if IS_WIN:
        what = ("Проверьте интернет и нажмите «Скачать» ещё раз (распаковщик 7zr.exe скачивается с GitHub один "
                "раз). Не помогло — поставьте 7-Zip с сайта 7-zip.org: программа возьмёт его сама.")
    else:
        what = f"Поставьте 7-Zip пакетом системы: {linux_pkg_hint('7zip')} — и нажмите «Скачать» ещё раз."
    raise RuntimeError(f"Не удалось распаковать архив {name}.\n" + "\n".join("  " + w_ for w_ in why) + "\n" + what)


def install_tool(name, progress, log, dest=None):
    dest = dest or TOOLS
    if name == "mpv" and not IS_WIN and find_mpv():
        return ytdlp_with_mpv(progress, log)
    if name == "yt-dlp":
        return download_ytdlp(progress, log)
    if not IS_WIN and name in LINUX_PKG:
        raise RuntimeError(f"В Linux {name} ставится пакетом системы:\n{linux_pkg_hint(LINUX_PKG[name])}")
    if name == "mpv":
        p = download_mpv(progress, log)
        try:
            _vers_save("mpv", latest_tool("mpv")[0])
        except Exception:
            pass
        return p
    if name == "whisper":
        return download_whisper(progress, log)
    ver, url, fn = latest_tool(name)
    tmpd = os.path.join(TOOLS, "_download")
    shutil.rmtree(tmpd, ignore_errors=True)
    os.makedirs(tmpd, exist_ok=True)
    try:
        arc = http_download(url, os.path.join(tmpd, fn), progress, log, f"{name} {ver}")
        log("Распаковываю…")
        ex = os.path.join(tmpd, "x")
        _extract(arc, ex, log=log, progress=progress)
        group = {"ffmpeg": ("ffmpeg", "ffprobe"), "ffprobe": ("ffmpeg", "ffprobe"),
                 "mkvmerge": ("mkvmerge", "mkvextract"), "mkvextract": ("mkvmerge", "mkvextract")}.get(name, (name,))
        got, put_ = [], {}
        for n in group:
            exe = _find_file(ex, names=(n + EXE,))
            if not exe:
                raise RuntimeError(f"в архиве нет {n}{EXE}")
            if not IS_WIN:
                os.chmod(exe, 0o755)
            put_[os.path.join(dest, n + EXE)] = exe
            for f in os.listdir(os.path.dirname(exe)):
                if f.lower().endswith(".dll"):
                    put_[os.path.join(dest, f)] = os.path.join(os.path.dirname(exe), f)
            got.append(n)
        files_swap([(s_, d_) for d_, s_ in put_.items()])
        if dest == TOOLS:
            for n in got:
                _vers_save(n, ver)
        log(f"Готово: {', '.join(got)} {ver} → {dest}")
        return got, ver
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)


_CROP_CACHE = {}
_CROP_LOCK = threading.Lock()
_MPV_OPTS = {}


def _crop_key(path):
    try:
        st_ = os.stat(path)
        return (os.path.abspath(path), st_.st_size, int(st_.st_mtime))
    except Exception:
        return None


def video_crop_detect(path, ffmpeg=None, points=(0.25, 0.5, 0.75), secs=20.0, log_tag="плеер"):
    key_ = _crop_key(path)
    if key_ is None:
        return None
    with _CROP_LOCK:
        if key_ in _CROP_CACHE:
            return _CROP_CACHE[key_]
    ff_ = ffmpeg or find_tool("ffmpeg", load_settings())
    name_ = os.path.basename(path)
    if not ff_:
        act_log(log_tag, f"полосы в кадре: нет ffmpeg — кадр целиком ({name_})")
        return None
    res_ = None
    try:
        r_ = subprocess.run([ff_, "-hide_banner", "-nostdin", "-i", path], stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30, creationflags=NOWIN)
        out_ = r_.stdout.decode("utf-8", "replace")
        md_ = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", out_)
        mv_ = re.search(r"Stream #\d+:\d+[^\n]*?Video:[^\n]*?\b(\d{2,5})x(\d{2,5})\b", out_)
        if not mv_:
            act_log(log_tag, f"полосы в кадре: нет видео — кадр целиком ({name_})")
            return None
        W, H = int(mv_.group(1)), int(mv_.group(2))
        dur_ = (int(md_.group(1)) * 3600 + int(md_.group(2)) * 60 + float(md_.group(3))) if md_ else 0.0
        boxes = []
        for f_ in (points if dur_ > 3 * secs else (0.0,)):
            t_ = max(0.0, dur_ * f_)
            try:
                r_ = subprocess.run([ff_, "-hide_banner", "-nostdin", "-ss", f"{t_:.3f}", "-t", f"{secs:.1f}",
                                     "-skip_frame", "nokey", "-i", path, "-map", "0:v:0", "-an", "-sn", "-dn",
                                     "-vf", "cropdetect=limit=0.094:round=2:reset=0", "-f", "null", "-"],
                                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    timeout=60, creationflags=NOWIN)
                cs_ = re.findall(r"crop=(-?\d+):(-?\d+):(-?\d+):(-?\d+)", r_.stdout.decode("utf-8", "replace"))
            except Exception:
                cs_ = []
            if cs_:
                w_, h_, x_, y_ = (int(v_) for v_ in cs_[-1])
                if w_ >= W // 2 and h_ >= H // 2 and x_ >= 0 and y_ >= 0:
                    boxes.append((x_, y_, x_ + w_, y_ + h_))
        if len(boxes) < min(2, len(points)) and dur_ > 3 * secs:
            act_log(log_tag, f"полосы в кадре: ответили {len(boxes)} точки из {len(points)} — кадр целиком ({name_})")
            boxes = []
        if boxes:
            x0, y0 = min(b_[0] for b_ in boxes), min(b_[1] for b_ in boxes)
            x1, y1 = max(b_[2] for b_ in boxes), max(b_[3] for b_ in boxes)

            def pair(a_, b_, side):
                if min(a_, b_) < 0.02 * side or abs(a_ - b_) > max(8, 0.01 * side):
                    return 0
                return min(a_, b_) // 2 * 2
            bt_ = pair(y0, H - y1, H)
            bl_ = pair(x0, W - x1, W)
            if bt_ or bl_:
                res_ = (W - 2 * bl_, H - 2 * bt_, bl_, bt_, W, H)
            act_log(log_tag, f"полосы в кадре {W}×{H}: точки {len(boxes)}, рамка {x0},{y0}–{x1},{y1} (сверху {y0}, "
                             f"снизу {H - y1}, слева {x0}, справа {W - x1}) → " +
                    (f"убираю: оставляю {res_[0]}×{res_[1]}+{res_[2]}+{res_[3]}" if res_ else
                     "не трогаю (нет парных полос от 2 %)") + f" ({name_})")
    except Exception as ex:
        act_log(log_tag, f"полосы в кадре: разбор не удался ({ex}) — кадр целиком ({name_})")
        res_ = None
    with _CROP_LOCK:
        _CROP_CACHE[key_] = res_
    return res_


def video_crop_async(path, done=None, log_tag="плеер"):
    def run_():
        r_ = video_crop_detect(path, log_tag=log_tag)
        if done:
            try:
                done(r_)
            except Exception:
                pass
    threading.Thread(target=run_, daemon=True).start()


def video_crop_cached(path):
    k_ = _crop_key(path)
    with _CROP_LOCK:
        return _CROP_CACHE.get(k_) if k_ else None


def mpv_has_option(exe, opt):
    if (exe, opt) not in _MPV_OPTS:
        try:
            out_ = subprocess.run([exe, "--no-config", "--list-options"], stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=10,
                                  creationflags=NOWIN).stdout.decode("utf-8", "replace")
            _MPV_OPTS[(exe, opt)] = re.search(r"^\s*--" + re.escape(opt) + r"\b", out_, re.M) is not None
        except Exception:
            _MPV_OPTS[(exe, opt)] = False
    return _MPV_OPTS[(exe, opt)]


def mpv_crop_args(exe, path, log_tag="план"):
    k_ = _crop_key(path)
    with _CROP_LOCK:
        known_ = k_ in _CROP_CACHE
    if not known_:
        video_crop_async(path, log_tag=log_tag)
        return []
    c_ = video_crop_cached(path)
    if not c_ or not mpv_has_option(exe, "video-crop"):
        return []
    return [f"--video-crop={c_[0]}x{c_[1]}+{c_[2]}+{c_[3]}"]


class MpvPlayer:

    def __init__(self, frame, extra=(), autocrop=False):
        self.autocrop = autocrop
        self.crop = None
        self.crop_state = None
        self._crop_path = None
        self.exe = find_mpv()
        if not self.exe:
            raise RuntimeError("Плеер mpv не установлен: откройте «Инструменты» → «Скачать всё нужное»")
        self.pipe = (r"\\.\pipe\atmosdub-mpv-%d-%d" % (os.getpid(), id(self))) if IS_WIN else \
            f"/tmp/atmosdub-mpv-{os.getpid()}-{id(self)}"
        frame.update_idletasks()
        act_log("плеер", f"запуск mpv {self.exe} {' '.join(extra)}")
        self.errf = os.path.join(tempfile.gettempdir(), f"atmosdub-mpv-{os.getpid()}.log")
        tries = [(mpv_x11_args(self.exe), mpv_x11_env()), ([], None)] if not IS_WIN else [([], None)]
        self.f = None
        for k_, (x11, env_) in enumerate(tries):
            try:
                if not IS_WIN and os.path.exists(self.pipe):
                    os.remove(self.pipe)
            except Exception:
                pass
            ef = open(self.errf, "wb")
            self.proc = subprocess.Popen(
                [self.exe, f"--wid={frame.winfo_id()}", f"--input-ipc-server={self.pipe}", "--idle=yes",
                 "--force-window=yes", "--keep-open=yes", "--osc=yes", "--no-terminal", "--hwdec=auto-safe",
                 "--volume=80", "--input-default-bindings=yes", "--input-vo-keyboard=no", "--cursor-autohide=1000",
                 *x11, *extra],
                stdin=subprocess.DEVNULL, stdout=ef, stderr=ef, creationflags=NOWIN, env=env_)
            ef.close()
            for _ in range(100):
                try:
                    if IS_WIN:
                        self.f = open(self.pipe, "r+b", buffering=0)
                    else:
                        import socket
                        so = socket.socket(socket.AF_UNIX); so.connect(self.pipe); self.f = so.makefile("rwb", buffering=0)
                    break
                except Exception:
                    if self.proc.poll() is not None:
                        break
                    time.sleep(0.1)
            if self.f:
                break
            try:
                err_ = open(self.errf, encoding="utf-8", errors="replace").read().strip()[-600:]
            except Exception:
                err_ = ""
            act_log("плеер", f"mpv не запустился (код {self.proc.poll()}): {err_ or 'без сообщения'}")
            try:
                self.proc.kill()
            except Exception:
                pass
            if k_ + 1 < len(tries):
                act_log("плеер", "повторный запуск mpv без ключей вывода X11")
        if not self.f:
            raise RuntimeError("mpv не запустился" + (f": {err_}" if err_ else "") +
                               f"\nПроверьте, что mpv запускается в терминале: {self.exe}")
        self.lock = threading.Lock()
        self.rid = 0
        self.so = None if IS_WIN else so
        self.avail = 65536
        self.buf = b""
        self.dead = False
        self.hung = False

    def _ready(self, sec):
        if self.so is not None:
            import select
            return bool(select.select([self.so], [], [], max(0.0, sec))[0])
        import ctypes, msvcrt
        from ctypes import wintypes
        h, n, t0 = wintypes.HANDLE(msvcrt.get_osfhandle(self.f.fileno())), wintypes.DWORD(0), time.time()
        while True:
            if not ctypes.windll.kernel32.PeekNamedPipe(h, None, 0, None, ctypes.byref(n), None):
                raise OSError("канал mpv закрыт")
            if n.value:
                self.avail = n.value
                return True
            dt = time.time() - t0
            if dt >= sec:
                return False
            time.sleep(0 if dt < 0.005 else 0.001)

    def _readline(self, until):
        try:
            while b"\n" not in self.buf:
                if not self._ready(until - time.time()):
                    return False
                b = self.f.read(self.avail)
                if not b:
                    raise OSError("mpv закрылся")
                self.buf += b
        except (OSError, ValueError) as ex:
            if not self.dead:
                self.dead = True
                act_log("плеер", f"связь с mpv прервалась: {ex}")
            return None
        line, self.buf = self.buf.split(b"\n", 1)
        return line

    def cmd(self, *args, wait=True):
        if args[:1] == ("loadfile",) and len(args) == 5:
            if getattr(self, "old_loadfile", False):
                args = args[:3] + args[4:]
            else:
                self._err = None
                r = self._cmd(*args, wait=wait)
                if self._err == "invalid parameter":
                    self.old_loadfile = True
                    act_log("плеер", "старый mpv: loadfile без номера в списке")
                    return self._cmd(*(args[:3] + args[4:]), wait=wait)
                return r
        return self._cmd(*args, wait=wait)

    def _cmd(self, *args, wait=True):
        if (len(args) >= 3 and args[0] == "seek" and "absolute" in str(args[2])
                and isinstance(args[1], (int, float)) and args[1] < 0):
            args = ("seek", 0.0) + tuple(args[2:])
        quiet_ = args and (args[0] in ("get_property", "osd-overlay") or tuple(args[:2]) == ("set_property", "vf"))
        if not quiet_:
            act_log("плеер", " ".join(str(a) for a in args))
        with self.lock:
            if self.dead:
                return None
            if self.hung and quiet_:
                try:
                    if not self._ready(0):
                        return None
                except Exception:
                    pass
            self.rid += 1
            rid = self.rid
            try:
                self.f.write((json.dumps({"command": list(args), "request_id": rid}) + "\n").encode())
            except Exception:
                return None
            lim_ = 0.3 if self.hung else 1.0 if not wait else 3.0 if quiet_ else 10.0
            t0 = time.time()
            while time.time() - t0 < lim_:
                line = self._readline(t0 + lim_)
                if line is None:
                    return None
                if line is False:
                    break
                self.hung = False
                try:
                    m = json.loads(line.decode("utf-8", "replace"))
                except Exception:
                    continue
                if m.get("request_id") == rid:
                    if m.get("error") != "success":
                        self._err = m.get("error")
                    if m.get("error") != "success" and not quiet_:
                        act_log("плеер", f"  → {m.get('error')}")
                    return m.get("data") if m.get("error") == "success" else None
            if not self.hung:
                self.hung = True
                act_log("плеер", f"  → нет ответа за {lim_:g} с: {' '.join(str(a) for a in args)[:200]}")
            return None

    def seek(self, pos):
        return self.cmd("seek", max(0.0, float(pos)), "absolute+exact")

    def get(self, prop):
        return self.cmd("get_property", prop)

    def set(self, prop, val):
        return self.cmd("set_property", prop, val)

    def load(self, path, start=None, aid=None, af=""):
        opts = []
        if start is not None:
            opts.append(f"start={max(0.0, start):.3f}")
        if aid is not None:
            opts.append(f"aid={aid}")
        opts.append(f"af={af}")
        self.cmd("loadfile", path, "replace", -1, ",".join(opts))
        if self.autocrop:
            self.autocrop_file(path)

    def autocrop_file(self, path):
        self._crop_path = path
        if self.crop is not None:
            self._crop_apply(None)
        self.crop_state = None

        def done_(c_):
            if self._crop_path != path:
                return
            self._crop_apply(c_)
        video_crop_async(path, done=done_, log_tag="плеер")

    def _ok(self, *args):
        self._err = None
        self.cmd(*args)
        return self._err is None

    def _crop_apply(self, c_):
        if c_ is None:
            if self.crop is not None:
                if not self._ok("set_property", "video-crop", "0x0+0+0"):
                    self._ok("set_property", "video-crop", "")
                if getattr(self, "_crop_vf", False):
                    self._ok("vf", "remove", "@adcrop")
                    self._crop_vf = False
            self.crop = None
            self.crop_state = "кадр целиком"
            return
        w_, h_, x_, y_ = c_[:4]
        if self._ok("set_property", "video-crop", f"{w_}x{h_}+{x_}+{y_}"):
            self.crop_state = f"обрезано video-crop {w_}×{h_}+{x_}+{y_}"
        else:
            err1_ = self._err
            if not self._ok("vf", "add", f"@adcrop:lavfi-crop=w={w_}:h={h_}:x={x_}:y={y_}"):
                self.crop_state = "не обрезано (mpv не умеет)"
                act_log("плеер", f"полосы в кадре: mpv не обрезает (video-crop: {err1_}, lavfi-crop: {self._err})"
                                 " — кадр целиком")
                return
            self._crop_vf = True
            self.crop_state = f"обрезано фильтром lavfi-crop {w_}×{h_}+{x_}+{y_}"
        self.crop = c_
        act_log("плеер", "полосы в кадре: " + self.crop_state)

    def close(self):
        try:
            self.cmd("quit", wait=False)
        except Exception:
            pass
        try:
            self.proc.kill() if self.hung else self.proc.terminate()
        except Exception:
            pass
        if not IS_WIN:
            try:
                os.remove(self.pipe)
            except Exception:
                pass


APP_UPDATE_URL = "https://cloud.mail.ru/public/V1u4/G2fraLbho"
APP_UPDATE_OLD = ('https://cloud.mail.ru/public/3hJS/sXCqARM66', 'https://drive.google.com/drive/folders/1sSTMP-cxF3i5l9h4bA26yA3PxRdcmZz3')
APP_CHANNEL = "common"
APP_SIGN_PUB = "6e80a20d68b737f16989ccdfb7ec506018edd5d6849b89efd81eb3e74cdeeb82"
APP_SIGN_MARK = b"\n# AtmosDub-Signature: "
_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"


def _http(url, timeout=25):
    import urllib.request
    return urllib.request.urlopen(urllib.request.Request(url, headers={
        "User-Agent": _UA, "Referer": "https://cloud.mail.ru/", "Accept": "*/*"}), timeout=timeout)


def ver_tuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v))) + ((1,) if "beta" in str(v).lower() else (0,))


def app_update_url():
    u = (load_settings().get("app_update_url") or "").strip()
    return APP_UPDATE_URL if (not u or u.rstrip("/") in APP_UPDATE_OLD) else u


def mailru_public_list(public_url):
    from urllib.parse import quote
    m = re.search(r"cloud\.mail\.ru/public/([^?#]+)", public_url)
    if not m:
        raise RuntimeError(f"не похоже на ссылку Облака Mail.ru: {public_url}")
    wl = m.group(1).strip("/")
    items, base, html = [], None, ""
    try:
        j = json.loads(_http(f"https://cloud.mail.ru/api/v2/folder?weblink={quote(wl)}&offset=0&limit=500")
                       .read().decode("utf-8", "replace"))
        body = j.get("body") or {}
        lst = body.get("list") or []
        if lst:
            items = [(it.get("name", ""), it.get("weblink", ""), int(it.get("size") or 0)) for it in lst]
        elif body.get("kind") == "file" or body.get("type") == "file":
            items = [(body.get("name", ""), body.get("weblink", wl), int(body.get("size") or 0))]
        act_log("обновление", f"api/v2/folder: {len(items)} файлов")
    except Exception as ex:
        act_log("обновление", f"api/v2/folder не ответил: {ex}")
    try:
        html = _http(public_url).read().decode("utf-8", "replace")
        m2 = re.search(r'"weblink_get"\s*:\s*\[\s*\{[^\]]*?"url"\s*:\s*"([^"]+)"', html)
        if m2:
            base = m2.group(1).replace("\\/", "/")
        act_log("обновление", f"страница: {len(html)} байт, сервер скачивания: {base}")
    except Exception as ex:
        act_log("обновление", f"страница не открылась: {ex}")
    if not items and html:
        seen = set()
        for w_ in re.findall(r'"weblink"\s*:\s*"([^"]+?)"', html):
            w_ = w_.replace("\\/", "/")
            nm = w_.rsplit("/", 1)[-1]
            if nm.lower().endswith((".pyw", ".txt")) and w_ not in seen:
                seen.add(w_); items.append((nm, w_, 0))
        act_log("обновление", f"из страницы: {len(items)} файлов")
    if not base:
        try:
            j = json.loads(_http("https://cloud.mail.ru/api/v2/dispatcher?api=2").read().decode("utf-8", "replace"))
            base = j["body"]["weblink_get"][0]["url"]
            act_log("обновление", f"dispatcher: {base}")
        except Exception as ex:
            act_log("обновление", f"dispatcher не ответил: {ex}")
    return items, base


def mailru_download(base, weblink, out, progress=lambda f: None, size=0):
    from urllib.parse import quote
    if not base:
        raise RuntimeError("Облако Mail.ru не дало адрес для скачивания")
    url = base.rstrip("/") + "/" + quote(weblink, safe="/")
    act_log("обновление", f"скачиваю {url}")
    with _http(url, timeout=60) as r, open(out, "wb") as f:
        total = int(r.headers.get("Content-Length") or size or 0)
        got = 0
        while True:
            b = r.read(1 << 16)
            if not b:
                break
            f.write(b); got += len(b)
            if total:
                progress(got / total)
    return out


def gdrive_public_list(public_url):
    import html as _h
    m = re.search(r"/folders/([A-Za-z0-9_-]+)", public_url) or re.search(r"[?&]id=([A-Za-z0-9_-]+)", public_url)
    if not m:
        raise RuntimeError(f"не похоже на ссылку на папку Google Диска: {public_url}")
    fid = m.group(1)
    items = []
    try:
        page = _http(f"https://drive.google.com/embeddedfolderview?id={fid}").read().decode("utf-8", "replace")
        for i_, nm in re.findall(r'id="entry-([A-Za-z0-9_-]+)".*?class="flip-entry-title">([^<]+)<', page, re.S):
            items.append((_h.unescape(nm).strip(), i_, 0))
        act_log("обновление", f"Google Диск (встраиваемый вид): {len(items)} файлов")
    except Exception as ex:
        act_log("обновление", f"Google Диск, встраиваемый вид не открылся: {ex}")
    if not items:
        try:
            page = _http(f"https://drive.google.com/drive/folders/{fid}").read().decode("utf-8", "replace")
            pg = page.replace("\\x22", '"').replace('\\"', '"')
            seen = set()
            for i_, nm in re.findall(r'"([A-Za-z0-9_-]{20,})",\[\s*"' + re.escape(fid) + r'"\s*\],\s*"([^"]+)"', pg):
                if i_ not in seen:
                    seen.add(i_); items.append((_h.unescape(nm).strip(), i_, 0))
            act_log("обновление", f"Google Диск (страница папки): {len(items)} файлов")
        except Exception as ex:
            act_log("обновление", f"Google Диск, страница папки не открылась: {ex}")
    return items, "gdrive"


def gdrive_download(file_id, out, progress=lambda f: None, size=0):
    import html as _h
    from urllib.parse import urlencode
    url = f"https://drive.usercontent.google.com/download?id={file_id}&export=download&confirm=t"
    for _ in range(2):
        act_log("обновление", f"скачиваю {url}")
        with _http(url, timeout=60) as r:
            ctype = (r.headers.get("Content-Type") or "").lower()
            if "text/html" in ctype:
                page = r.read().decode("utf-8", "replace")
                form = re.search(r'<form[^>]+action="([^"]+)"', page)
                inp = dict(re.findall(r'<input[^>]+name="([^"]+)"[^>]+value="([^"]*)"', page))
                if not form or not inp:
                    raise RuntimeError("Google Диск вместо файла отдал страницу (файл закрыт или превышен лимит скачиваний)")
                url = _h.unescape(form.group(1)) + "?" + urlencode(inp)
                continue
            total = int(r.headers.get("Content-Length") or size or 0)
            got = 0
            with open(out, "wb") as f:
                while True:
                    b = r.read(1 << 16)
                    if not b:
                        break
                    f.write(b); got += len(b)
                    if total:
                        progress(got / total)
            return out
    raise RuntimeError("Google Диск не отдал файл")


def upd_list(url):
    return gdrive_public_list(url) if "drive.google.com" in url else mailru_public_list(url)


def upd_download(base, ref, out, progress=lambda f: None, size=0):
    if base == "gdrive":
        return gdrive_download(ref, out, progress, size)
    return mailru_download(base, ref, out, progress, size)


def app_update_check():
    items, base = upd_list(app_update_url())
    best = None
    for nm, w_, sz in items:
        m = re.match(r"^AtmosDub(\d+(?:\.\d+)+(?: beta)?)\.pyw$", nm, re.I)
        if m and (best is None or ver_tuple(m.group(1)) > ver_tuple(best["ver"])):
            best = dict(ver=m.group(1), name=nm, weblink=w_, size=sz, base=base, notes="")
    act_log("обновление", f"у меня {VERSION}, в облаке: {best['ver'] if best else 'нет файлов AtmosDub*.pyw'}")
    if not best or ver_tuple(best["ver"]) <= ver_tuple(VERSION):
        return None
    nt = next(((nm, w_) for nm, w_, _ in items if nm.lower() in ("что нового.txt", "что_нового.txt",
                                                                  "whatsnew.txt", "changes.txt")), None)
    if nt and base:
        try:
            fd_, tmp = tempfile.mkstemp(prefix="atmosdub_", suffix=".txt")
            os.close(fd_)
            upd_download(base, nt[1], tmp)
            best["notes"] = open(tmp, encoding="utf-8", errors="replace").read().strip()
            os.remove(tmp)
        except Exception as ex:
            act_log("обновление", f"«что нового» не скачалось: {ex}")
    return best


def ed25519_ok(pub, msg, sig):
    import hashlib
    q = 2 ** 255 - 19
    L = 2 ** 252 + 27742317777372353535851937790883648493
    d = -121665 * pow(121666, q - 2, q) % q

    def dec(b):
        y = int.from_bytes(b, "little")
        sgn, y = y >> 255, y & (1 << 255) - 1
        if y >= q:
            return None
        x2 = (y * y - 1) * pow(d * y * y + 1, q - 2, q) % q
        x = pow(x2, (q + 3) // 8, q)
        if (x * x - x2) % q:
            x = x * pow(2, (q - 1) // 4, q) % q
        if (x * x - x2) % q or (x == 0 and sgn):
            return None
        if x & 1 != sgn:
            x = q - x
        return x, y, 1, x * y % q

    def add(a, b):
        A, B = (a[1] - a[0]) * (b[1] - b[0]) % q, (a[1] + a[0]) * (b[1] + b[0]) % q
        C, D = 2 * a[3] * b[3] * d % q, 2 * a[2] * b[2] % q
        E, F, G, H = B - A, D - C, D + C, B + A
        return E * F % q, G * H % q, F * G % q, E * H % q

    def mul(p, n):
        r_ = (0, 1, 1, 0)
        while n:
            if n & 1:
                r_ = add(r_, p)
            p, n = add(p, p), n >> 1
        return r_
    if len(pub) != 32 or len(sig) != 64:
        return False
    A, R, s = dec(pub), dec(sig[:32]), int.from_bytes(sig[32:], "little")
    if A is None or R is None or s >= L:
        return False
    h = int.from_bytes(hashlib.sha512(sig[:32] + pub + msg).digest(), "little") % L
    base = dec((4 * pow(5, q - 2, q) % q).to_bytes(32, "little"))
    a, b = mul(base, s), add(R, mul(A, h))
    return (a[0] * b[2] - b[0] * a[2]) % q == 0 and (a[1] * b[2] - b[1] * a[2]) % q == 0


def app_signed_ok(raw, channel=None, pub=None):
    import base64
    i = raw.rfind(APP_SIGN_MARK)
    if i < 0:
        return False
    try:
        tail = raw[i + len(APP_SIGN_MARK):]
        if not tail.endswith(b"\n") or b"\n" in tail[:-1] or b"\r" in tail:
            return False
        sig = base64.b64decode(tail[:-1], validate=True)
        msg = b"AtmosDub " + (channel or APP_CHANNEL).encode("ascii") + b"\n" + raw[:i]
        return ed25519_ok(bytes.fromhex(pub or APP_SIGN_PUB), msg, sig)
    except Exception:
        return False


def app_update_compile(txt, files):
    import ast

    def inc(t, deep=0):
        def one(m):
            x = inc(files[m.group(1)], deep + 1)
            return x[:-1] if x.endswith("\n") else x
        return t if deep > 8 else re.sub(r"^[ \t]*#@include[ \t]+(\S+).*$", one, t, flags=re.M)
    m = re.search(r"^PARTS = (\[.*?\])", txt, re.M | re.S)
    if not m:
        raise RuntimeError("это не файл программы AtmosDub (нет списка частей)")
    for n in ast.literal_eval(m.group(1)):
        try:
            compile(inc(files[n]), n, "exec")
        except KeyError as ex:
            raise RuntimeError(f"в новой версии нет части {ex}")
        except SyntaxError as ex:
            raise RuntimeError(f"новая версия не запустится на этом Python {sys.version.split()[0]}: {n}, строка "
                               f"{ex.lineno}: {ex.msg}")


def app_update_install(info, progress=lambda f: None):
    me = os.path.abspath(globals().get("__file__") or sys.argv[0])
    d = os.path.dirname(me)
    out = os.path.join(d, info["name"])
    part = out + ".part"
    try:
        upd_download(info["base"], info["weblink"], part, progress, info.get("size") or 0)
        with open(part, "rb") as f_:
            raw_ = f_.read()
        if not app_signed_ok(raw_):
            raise RuntimeError("подпись файла не подтверждена: это не выпуск авторов AtmosDub для вашей версии, либо файл "
                               "повреждён. Обновление не установлено, программа осталась прежней")
        txt = raw_.decode("utf-8").replace("\r\n", "\n")
        compile(txt, out, "exec")
        m = re.search(r'_PACK = \(\n(.*?)\n\)', txt, re.S) or re.search(r'_DATA = \(\n(.*?)\n\)', txt, re.S)
        if not m:
            raise RuntimeError("это не файл программы AtmosDub (нет упакованных частей)")
        import zlib, lzma, base64
        blob = "".join(re.findall(r'"([^"]*)"', m.group(1)))
        raw = lzma.decompress(base64.b85decode(blob)) if m.group(0).startswith("_PACK") else \
            zlib.decompress(base64.b64decode(blob))
        files = json.loads(raw.decode("utf-8"))
        v_ = re.search(r'^VERSION = "([^"]+)"', files.get("settings.py", ""), re.M)
        if not v_ or v_.group(1) != info["ver"]:
            raise RuntimeError(f"внутри файла другая версия ({v_.group(1) if v_ else '?'})")
        app_update_compile(txt, files)
    except Exception:
        try: os.remove(part)
        except Exception: pass
        raise
    if os.path.exists(out):
        os.remove(out)
    with open(part, "wb") as f_:
        f_.write(raw_)
    os.replace(part, out)
    act_log("обновление", f"новая версия сохранена: {out}")
    return out


def ps_quote(v):
    return "'" + re.sub("(['\u2018\u2019\u201a\u201b])", r"\1\1", str(v)) + "'"


APP_UPD_ENV = "ATMOSDUB_UPDATED_FROM"


def app_update_switch(new_path):
    me = os.path.abspath(globals().get("__file__") or sys.argv[0])
    single = "EMBEDDED_FILES" in globals()
    pyw = sys.executable if sys.executable.lower().endswith("pythonw.exe") else \
        os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if not os.path.isfile(pyw):
        pyw = sys.executable
    env = dict(os.environ)
    if single and os.path.normcase(me) != os.path.normcase(os.path.abspath(new_path)):
        env[APP_UPD_ENV] = me
    p = subprocess.Popen([pyw, new_path], cwd=os.path.dirname(new_path), creationflags=0, env=env)
    act_log("обновление", f"запущена {new_path}")
    t_end = time.time() + 3
    while time.time() < t_end:
        if p.poll() is not None:
            if p.returncode:
                raise RuntimeError(f"программа сразу закрылась (код {p.returncode}); прежняя версия осталась")
            break
        time.sleep(0.1)


def app_update_finish():
    old = os.environ.pop(APP_UPD_ENV, "")
    me = os.path.abspath(globals().get("__file__") or sys.argv[0])
    if not old or not os.path.isfile(old) or os.path.normcase(old) == os.path.normcase(me) or \
            os.path.dirname(os.path.normcase(old)) != os.path.dirname(os.path.normcase(me)) or \
            not re.match(r"^AtmosDub(?!l\.pyw$).*\.pyw$", os.path.basename(old), re.I):
        return False
    if IS_WIN:
        for desk in (os.path.join(os.path.expanduser("~"), "Desktop"),
                     os.path.join(os.path.expanduser("~"), "OneDrive", "Desktop")):
            lnk = os.path.join(desk, "AtmosDub.lnk")
            if os.path.isfile(lnk):
                arg_ = ps_quote('"' + me + '"')
                ps = (f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut({ps_quote(lnk)});"
                      f"if($s.Arguments.ToLower().Contains({ps_quote(os.path.basename(old).lower())}))"
                      f"{{$s.Arguments={arg_};$s.Save()}}")
                r = subprocess.run([win_exe("powershell"), "-NoProfile", "-Command", ps], creationflags=NOWIN,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                if r.returncode:
                    act_log("обновление", "ярлык не изменился: " + r.stdout.decode("utf-8", "replace")[-300:])
                    return False
    try:
        os.remove(old)
        act_log("обновление", f"старая версия удалена: {old}")
    except Exception as ex:
        act_log("обновление", f"старую версию удалить не удалось: {ex}")
    return True
