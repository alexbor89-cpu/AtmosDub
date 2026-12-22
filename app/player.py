# -*- coding: utf-8 -*-


MPV_DIR = os.path.join(TOOLS, "mpv")


def find_mpv():
    sp = (load_settings().get("tools") or {}).get("mpv")
    if sp and os.path.isfile(sp):
        return sp
    for p in (os.path.join(MPV_DIR, "mpv.exe"), os.path.join(TOOLS, "mpv.exe")):
        if os.path.isfile(p):
            return p
    return shutil.which("mpv")


YTDLP_NAME = "yt-dlp.exe" if IS_WIN else "yt-dlp"
YTDLP_URL = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/" + YTDLP_NAME
YTDLP_DAY = 24 * 3600
_YTDLP_LOCK = threading.Lock()
_YTDLP_BG = {"t": None, "tried": False}


def ytdlp_own():
    p = os.path.join(MPV_DIR, YTDLP_NAME)
    return p if os.path.isfile(p) else None


def ytdlp_path():
    p = ytdlp_own()
    if p:
        return p
    sp = (load_settings().get("tools") or {}).get("mpv")
    if sp and os.path.isfile(sp):
        p = os.path.join(os.path.dirname(sp), YTDLP_NAME)
        if os.path.isfile(p):
            return p
    return shutil.which("yt-dlp")


def ytdlp_system():
    if IS_WIN:
        return None
    p = shutil.which("yt-dlp")
    return p if p and os.path.dirname(os.path.abspath(p)) != os.path.abspath(MPV_DIR) else None


def ytdlp_version(p=None):
    p = p or ytdlp_path()
    if not p:
        return None
    if p == ytdlp_own():
        v = _vers_load().get("yt-dlp")
        if v:
            return v
    try:
        out = subprocess.run([p, "--version"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, timeout=60, creationflags=NOWIN).stdout.decode("utf-8", "replace")
        m = re.search(r"\b(\d{4}\.\d{2}\.\d{2}(?:\.\d+)?)\b", out)
        return m.group(1) if m else None
    except Exception:
        return None


def download_ytdlp(progress, log):
    with _YTDLP_LOCK:
        dst = os.path.join(MPV_DIR, YTDLP_NAME)
        os.makedirs(MPV_DIR, exist_ok=True)
        tmp = dst + ".new"
        try:
            http_download(YTDLP_URL, tmp, progress, log, "yt-dlp")
            with open(tmp, "rb") as f:
                head = f.read(2)
            if head != (b"MZ" if IS_WIN else b"#!") or os.path.getsize(tmp) < 500_000:
                raise RuntimeError("скачан не yt-dlp (вместо программы пришла страница или обрезанный файл)")
            if not IS_WIN:
                os.chmod(tmp, 0o755)
            os.replace(tmp, dst)
        finally:
            for x in (tmp, tmp + ".part"):
                try:
                    os.remove(x)
                except Exception:
                    pass
        try:
            _vers_save("yt-dlp", None)
            v = ytdlp_version(dst)
            if v:
                _vers_save("yt-dlp", v)
        except Exception:
            v = None
        log(f"yt-dlp готов: {dst}" + (f" ({v})" if v else ""))
        act_log("инструменты", f"yt-dlp {v or '(версия не определилась)'} → {dst}")
        return dst


def ytdlp_with_mpv(progress, log):
    sys_ = ytdlp_system()
    if sys_:
        log(f"yt-dlp — из системы: {sys_}")
        return sys_
    try:
        return download_ytdlp(progress, log)
    except Exception as ex:
        why = _net_reason(ex) if hasattr(ex, "code") or "urlopen" in str(ex) else str(ex)[:200]
        log(f"yt-dlp не скачался ({why}) — плеер работает, ссылки из интернета не откроются")
        act_log("инструменты", f"yt-dlp: не скачался вместе с mpv — {why}")
        return None


def ytdlp_fetching():
    t = _YTDLP_BG.get("t")
    return bool(t is not None and t.is_alive()) or _YTDLP_LOCK.locked()


def ytdlp_missing():
    try:
        return bool(find_mpv()) and not ytdlp_path() and not ytdlp_fetching()
    except Exception:
        return False


def mpv_flatpak():
    if IS_WIN:
        return None
    app_ = "io.mpv.Mpv"
    box_ = os.path.exists("/run/.containerenv") and shutil.which("distrobox-host-exec")
    roots_ = [os.path.expanduser("~/.local/share/flatpak"), "/var/lib/flatpak"] + \
        (["/run/host/var/lib/flatpak"] if box_ else [])
    if not any(os.path.exists(os.path.join(r_, *x_)) for r_ in roots_
               for x_ in (("exports", "bin", app_), ("app", app_, "current"))):
        return None
    if box_:
        return ["distrobox-host-exec", "flatpak", "run", app_]
    fp_ = shutil.which("flatpak")
    return [fp_, "run", app_] if fp_ else None


def ytdlp_autofetch(settings, save=None, force=False, done=None, own=False):
    _YTDLP_BG["tried"] = True
    if ytdlp_fetching():
        act_log("инструменты", "yt-dlp: уже скачивается")
        return True
    try:
        last_ = float(settings.get("ytdlp_try") or 0)
        if not force and time.time() - last_ < YTDLP_DAY:
            act_log("инструменты", "yt-dlp: проверка пропущена — прошлая попытка загрузки " +
                    time.strftime("%d.%m %H:%M", time.localtime(last_)) + ", следующая — через сутки после неё")
            return False
    except Exception:
        pass
    try:
        have_ = ytdlp_own() if own else ytdlp_path()
        mpv_ = find_mpv() or mpv_flatpak()
    except Exception as ex:
        act_log("инструменты", f"yt-dlp: проверка не удалась — {str(ex)[:200]}")
        return False
    if have_ or not mpv_:
        act_log("инструменты", f"yt-dlp: загрузка не нужна — есть {have_}" if have_ else
                "yt-dlp: загрузка не нужна — mpv не найден (ни в программе, ни в системе, ни из Flathub)")
        return False
    settings["ytdlp_try"] = int(time.time())
    try:
        (save or save_settings)(settings)
    except Exception:
        pass
    mpv_ = mpv_ if isinstance(mpv_, str) else " ".join(mpv_)
    act_log("инструменты", f"yt-dlp: mpv есть ({mpv_}), " + ("своего yt-dlp нет" if own else "yt-dlp нет") +
            f" — загрузка в фоне в {MPV_DIR}")

    def work():
        try:
            download_ytdlp(lambda f: None, lambda t: None)
        except Exception as ex:
            why = _net_reason(ex) if hasattr(ex, "code") or "urlopen" in str(ex) else str(ex)[:200]
            act_log("инструменты", f"yt-dlp: фоновая загрузка не удалась — {why}; следующая попытка — через сутки")
            return
        if done:
            try:
                done()
            except Exception:
                pass
    th = threading.Thread(target=work, daemon=True, name="ytdlp-autofetch")
    _YTDLP_BG["t"] = th
    th.start()
    return True


_MPV_X11 = {}


def mpv_x11_env():
    env = dict(os.environ)
    env["WAYLAND_DISPLAY"] = "atmosdub-x11"
    env["XDG_SESSION_TYPE"] = "x11"
    return env


def mpv_x11_args(exe):
    if exe not in _MPV_X11:
        def names(opt):
            try:
                out = subprocess.run([exe, "--no-config", f"--{opt}=help"], stdin=subprocess.DEVNULL,
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=10,
                                     env=mpv_x11_env()).stdout.decode("utf-8", "replace")
            except Exception:
                out = ""
            return set(re.findall(r"^\s+([\w-]+)", out, re.M))
        ctx = next((c for c in ("x11egl", "x11vk", "x11") if c in names("gpu-context")), None)
        vos = names("vo")
        vo = [v for v in (("gpu",) if ctx else ()) + ("xv", "x11") if v in vos]
        _MPV_X11[exe] = ([f"--gpu-context={ctx}"] if ctx and vo[:1] == ["gpu"] else []) + \
            (["--vo=" + ",".join(vo)] if vo else [])
        act_log("плеер", f"вывод через X11: {' '.join(_MPV_X11[exe]) or 'способы вывода не определены'}")
    return _MPV_X11[exe]


def download_mpv(progress, log):
    rel = next((r_ for r_ in _gh_releases("zhongfly/mpv-winbuild", 5) if not r_.get("prerelease")), None) or {}
    assets = [a for a in rel.get("assets", []) if re.match(r"^mpv-x86_64-\d{8}-git-[0-9a-f]+\.7z$", a["name"])]
    if not assets:
        assets = [a for a in rel.get("assets", []) if re.match(r"^mpv-x86_64-.*\.7z$", a["name"])
                  and "v3" not in a["name"] and "dev" not in a["name"]]
    if not assets:
        raise RuntimeError("в последнем выпуске mpv-winbuild не найден архив mpv-x86_64-*.7z")
    a = assets[0]
    os.makedirs(MPV_DIR, exist_ok=True)
    arc = os.path.join(TOOLS, a["name"])
    new_ = MPV_DIR + "_new"
    shutil.rmtree(new_, ignore_errors=True)
    try:
        http_download(a["browser_download_url"], arc, progress, log, a["name"])
        log("Распаковываю…")
        os.makedirs(new_, exist_ok=True)
        ok = False
        if IS_WIN:
            r = subprocess.run([win_exe("tar"), "-xf", arc, "-C", new_], creationflags=NOWIN,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            ok = r.returncode == 0 and os.path.isfile(os.path.join(new_, "mpv.exe"))
        if not ok:
            shutil.rmtree(new_, ignore_errors=True)
            os.makedirs(new_, exist_ok=True)
            try:
                import py7zr
            except ImportError:
                pip_target(["py7zr"])
                import py7zr
            with py7zr.SevenZipFile(arc) as z:
                z.extractall(new_)
        if not os.path.isfile(os.path.join(new_, "mpv.exe")):
            raise RuntimeError("после распаковки mpv.exe не найден")
        files_swap([(os.path.join(dp_, f_), os.path.join(MPV_DIR, os.path.relpath(os.path.join(dp_, f_), new_)))
                    for dp_, _, fs_ in os.walk(new_) for f_ in fs_])
    finally:
        shutil.rmtree(new_, ignore_errors=True)
        for x_ in (arc, arc + ".part"):
            try:
                os.remove(x_)
            except OSError:
                pass
    p = find_mpv()
    if not p:
        raise RuntimeError("после распаковки mpv.exe не найден")
    log(f"Плеер готов: {p}")
    ytdlp_with_mpv(progress, log)
    return p
