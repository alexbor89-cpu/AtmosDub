# -*- coding: utf-8 -*-

APP = "AtmosDub"
VERSION = "1.52.1"
VERSION_LABEL = "1.52.1"
AI_BETA = True
AI_BETA_MODELS = ("kim",)


def beta_ok(mid):
    return mid in AI_BETA_MODELS or str(mid).startswith("user_")

import os, sys, re, json, struct, shutil, subprocess, threading, queue, time, bisect, math, traceback, tempfile

_LE_ROOTS_PEM = """
-----BEGIN CERTIFICATE-----
MIIFazCCA1OgAwIBAgIRAIIQz7DSQONZRGPgu2OCiwAwDQYJKoZIhvcNAQELBQAw
TzELMAkGA1UEBhMCVVMxKTAnBgNVBAoTIEludGVybmV0IFNlY3VyaXR5IFJlc2Vh
cmNoIEdyb3VwMRUwEwYDVQQDEwxJU1JHIFJvb3QgWDEwHhcNMTUwNjA0MTEwNDM4
WhcNMzUwNjA0MTEwNDM4WjBPMQswCQYDVQQGEwJVUzEpMCcGA1UEChMgSW50ZXJu
ZXQgU2VjdXJpdHkgUmVzZWFyY2ggR3JvdXAxFTATBgNVBAMTDElTUkcgUm9vdCBY
MTCCAiIwDQYJKoZIhvcNAQEBBQADggIPADCCAgoCggIBAK3oJHP0FDfzm54rVygc
h77ct984kIxuPOZXoHj3dcKi/vVqbvYATyjb3miGbESTtrFj/RQSa78f0uoxmyF+
0TM8ukj13Xnfs7j/EvEhmkvBioZxaUpmZmyPfjxwv60pIgbz5MDmgK7iS4+3mX6U
A5/TR5d8mUgjU+g4rk8Kb4Mu0UlXjIB0ttov0DiNewNwIRt18jA8+o+u3dpjq+sW
T8KOEUt+zwvo/7V3LvSye0rgTBIlDHCNAymg4VMk7BPZ7hm/ELNKjD+Jo2FR3qyH
B5T0Y3HsLuJvW5iB4YlcNHlsdu87kGJ55tukmi8mxdAQ4Q7e2RCOFvu396j3x+UC
B5iPNgiV5+I3lg02dZ77DnKxHZu8A/lJBdiB3QW0KtZB6awBdpUKD9jf1b0SHzUv
KBds0pjBqAlkd25HN7rOrFleaJ1/ctaJxQZBKT5ZPt0m9STJEadao0xAH0ahmbWn
OlFuhjuefXKnEgV4We0+UXgVCwOPjdAvBbI+e0ocS3MFEvzG6uBQE3xDk3SzynTn
jh8BCNAw1FtxNrQHusEwMFxIt4I7mKZ9YIqioymCzLq9gwQbooMDQaHWBfEbwrbw
qHyGO0aoSCqI3Haadr8faqU9GY/rOPNk3sgrDQoo//fb4hVC1CLQJ13hef4Y53CI
rU7m2Ys6xt0nUW7/vGT1M0NPAgMBAAGjQjBAMA4GA1UdDwEB/wQEAwIBBjAPBgNV
HRMBAf8EBTADAQH/MB0GA1UdDgQWBBR5tFnme7bl5AFzgAiIyBpY9umbbjANBgkq
hkiG9w0BAQsFAAOCAgEAVR9YqbyyqFDQDLHYGmkgJykIrGF1XIpu+ILlaS/V9lZL
ubhzEFnTIZd+50xx+7LSYK05qAvqFyFWhfFQDlnrzuBZ6brJFe+GnY+EgPbk6ZGQ
3BebYhtF8GaV0nxvwuo77x/Py9auJ/GpsMiu/X1+mvoiBOv/2X/qkSsisRcOj/KK
NFtY2PwByVS5uCbMiogziUwthDyC3+6WVwW6LLv3xLfHTjuCvjHIInNzktHCgKQ5
ORAzI4JMPJ+GslWYHb4phowim57iaztXOoJwTdwJx4nLCgdNbOhdjsnvzqvHu7Ur
TkXWStAmzOVyyghqpZXjFaH3pO3JLF+l+/+sKAIuvtd7u+Nxe5AW0wdeRlN8NwdC
jNPElpzVmbUq4JUagEiuTDkHzsxHpFKVK7q4+63SM1N95R1NbdWhscdCb+ZAJzVc
oyi3B43njTOQ5yOf+1CceWxG1bQVs5ZufpsMljq4Ui0/1lvh+wjChP4kqKOJ2qxq
4RgqsahDYVvTH9w7jXbyLeiNdd8XM2w9U/t7y0Ff/9yi0GE44Za4rF2LN9d11TPA
mRGunUHBcnWEvgJBQl9nJEiU0Zsnvgc/ubhPgXRR4Xq37Z0j4r7g1SgEEzwxA57d
emyPxgcYxn/eR44/KJ4EBs+lVDR3veyJm+kXQ99b21/+jh5Xos1AnX5iItreGCc=
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
MIICGzCCAaGgAwIBAgIQQdKd0XLq7qeAwSxs6S+HUjAKBggqhkjOPQQDAzBPMQsw
CQYDVQQGEwJVUzEpMCcGA1UEChMgSW50ZXJuZXQgU2VjdXJpdHkgUmVzZWFyY2gg
R3JvdXAxFTATBgNVBAMTDElTUkcgUm9vdCBYMjAeFw0yMDA5MDQwMDAwMDBaFw00
MDA5MTcxNjAwMDBaME8xCzAJBgNVBAYTAlVTMSkwJwYDVQQKEyBJbnRlcm5ldCBT
ZWN1cml0eSBSZXNlYXJjaCBHcm91cDEVMBMGA1UEAxMMSVNSRyBSb290IFgyMHYw
EAYHKoZIzj0CAQYFK4EEACIDYgAEzZvVn4CDCuwJSvMWSj5cz3es3mcFDR0HttwW
+1qLFNvicWDEukWVEYmO6gbf9yoWHKS5xcUy4APgHoIYOIvXRdgKam7mAHf7AlF9
ItgKbppbd9/w+kHsOdx1ymgHDB/qo0IwQDAOBgNVHQ8BAf8EBAMCAQYwDwYDVR0T
AQH/BAUwAwEB/zAdBgNVHQ4EFgQUfEKWrt5LSDv6kviejM9ti6lyN5UwCgYIKoZI
zj0EAwMDaAAwZQIwe3lORlCEwkSHRhtFcP9Ymd70/aTSVaYgLXTWNLxBo1BfASdW
tL4ndQavEi51mI38AjEAi/V3bNTIZargCyzuFJ0nN6T5U6VR5CmD1/iQMVtCnwr1
/q4AaOeMSQ+2b1tbFfLn
-----END CERTIFICATE-----
"""


def _le_https_context(*a, **kw):
    import ssl as ssl_
    ctx = ssl_.create_default_context(*a, **kw)
    try:
        ctx.load_verify_locations(cadata=_LE_ROOTS_PEM)
    except Exception:
        pass
    return ctx


_le_https_context._atmosdub_le = True


def le_roots_install():
    try:
        import ssl as ssl_
        if not getattr(ssl_._create_default_https_context, "_atmosdub_le", False):
            ssl_._create_default_https_context = _le_https_context
    except Exception:
        pass


le_roots_install()

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(HERE, "tools")
LIB = os.path.join(HERE, "lib")
SETTINGS = os.path.join(HERE, "settings.json")
TEST_MODE = False
LIB_NEW = LIB + "_new"
if os.path.isdir(LIB_NEW):
    try:
        os.makedirs(LIB, exist_ok=True)
        for n_ in os.listdir(LIB_NEW):
            d_ = os.path.join(LIB, n_)
            if os.path.isdir(d_):
                shutil.rmtree(d_, ignore_errors=True)
            elif os.path.exists(d_):
                os.remove(d_)
            shutil.move(os.path.join(LIB_NEW, n_), d_)
        shutil.rmtree(LIB_NEW, ignore_errors=True)
    except Exception:
        pass
if os.path.isdir(LIB):
    sys.path.insert(0, LIB)
try:
    import numpy as np
except Exception:
    np = None

SHOW_SIDE_ECHO = False

IS_WIN = os.name == "nt"
NOWIN = 0x08000000 if IS_WIN else 0
EXE = ".exe" if IS_WIN else ""
if IS_WIN:
    os.environ["NoDefaultCurrentDirectoryInExePath"] = "1"


def win_exe(name):
    s_ = os.path.join(os.environ.get("SystemRoot") or r"C:\Windows", "System32")
    p_ = os.path.join(s_, "WindowsPowerShell", "v1.0", name + ".exe") if name == "powershell" else \
        os.path.join(s_, name + ".exe")
    return p_ if os.path.isfile(p_) else name

TOOL_INFO = {
    "ffmpeg":     ("ffmpeg — декодирование и сведение",          True),
    "ffprobe":    ("ffprobe — чтение дорожек",                   True),
    "truehdd":    ("truehdd — разбор TrueHD Atmos на объекты",   True),
    "mkvmerge":   ("mkvmerge (MKVToolNix) — сборка MKV",         True),
    "mkvextract": ("mkvextract (MKVToolNix) — извлечение дорожки", False),
    "dovi_tool":  ("dovi_tool — подробности Dolby Vision",       False),
}



def ui_linux_fonts():
    if IS_WIN or sys.platform == "darwin" or os.environ.get("FONTCONFIG_FILE"):
        return
    try:
        sans = ["Liberation Sans", "Arimo", "Noto Sans", "Open Sans", "Roboto", "Ubuntu", "DejaVu Sans Condensed"]
        mono = ["Liberation Mono", "Cousine", "Noto Sans Mono", "DejaVu Sans Mono"]
        al = lambda src, fams: ('<alias binding="same"><family>%s</family><prefer>%s</prefer></alias>'
                                % (src, "".join("<family>%s</family>" % f_ for f_ in fams)))
        xml = ('<?xml version="1.0"?>\n<!DOCTYPE fontconfig SYSTEM "fonts.dtd">\n<fontconfig>\n'
               '<include ignore_missing="yes">%s</include>\n' % os.environ.get("ATMOSDUB_FONTS_CONF", "/etc/fonts/fonts.conf")
               + '<match target="pattern"><test qual="any" name="family"><string>Segoe UI Semibold</string></test>'
                 '<edit name="weight" mode="assign" binding="strong"><const>bold</const></edit></match>\n'
               + al("Segoe UI", sans) + "\n" + al("Segoe UI Semibold", sans) + "\n" + al("Consolas", mono)
               + "\n</fontconfig>\n")
        path = os.path.join(tempfile.gettempdir(), "atmosdub_fonts_%d.conf" % os.getuid())
        try:
            old = open(path, encoding="utf-8").read()
        except Exception:
            old = None
        if old != xml:
            with open(path, "w", encoding="utf-8") as f_:
                f_.write(xml)
        os.environ["FONTCONFIG_FILE"] = path
    except Exception:
        pass


ui_linux_fonts()


def win_dpi_setup(settings=None):
    if not IS_WIN:
        return 0
    pct = 0
    try:
        import winreg
        for key_, name_ in ((r"Control Panel\Desktop\WindowMetrics", "AppliedDPI"), (r"Control Panel\Desktop", "LogPixels")):
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_) as k_:
                    pct = int(round(int(winreg.QueryValueEx(k_, name_)[0]) * 100 / 96))
                    break
            except Exception:
                pass
    except Exception:
        pass
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1 if (settings or {}).get("ui_sharp") else 0)
    except Exception:
        pass
    return pct


SETTINGS_NOTE = {"t": ""}
SETTINGS_DICTS = ("tools", "voice", "server", "modal_spent", "modal_raw", "modal_cal", "atmosview_room")
SETTINGS_LISTS = ("ai_places", "ai_full_models", "ai_spot_models", "ai_custom_models")


def settings_clean(d):
    bad = [k for k in SETTINGS_DICTS if k in d and not isinstance(d[k], dict)] + \
        [k for k in SETTINGS_LISTS if k in d and not isinstance(d[k], list)]
    out = {k: v for k, v in d.items() if k not in bad}

    def num_(v):
        try:
            return math.isfinite(float(v or 0))
        except Exception:
            return False
    for k, ok in (("voice", num_), ("tools", lambda v: v is None or isinstance(v, str))):
        x = out.get(k)
        if x and not all(ok(v) for v in x.values()):
            out[k] = {a: v for a, v in x.items() if ok(v)}
            bad.append(k)
    return out, bad


def settings_bad(why):
    dst = os.path.splitext(SETTINGS)[0] + ".bad.json"
    try:
        kept = os.path.getsize(SETTINGS) > 0
        if kept:
            shutil.copyfile(SETTINGS, dst)
    except Exception:
        kept = False
    t = f"Файл настроек испорчен ({why}). " + (f"Прежний файл сохранён: {dst}" if kept else "Он пуст.")
    if SETTINGS_NOTE["t"] != t:
        SETTINGS_NOTE["t"] = t
        try:
            act_log("настройки", t)
        except Exception:
            pass


def load_settings():
    for k_ in range(10):
        try:
            with open(SETTINGS, encoding="utf-8-sig") as f:
                d_ = json.load(f)
            if not isinstance(d_, dict):
                settings_bad("в нём не настройки — начаты новые")
                return {}
            d_, bad_ = settings_clean(d_)
            if bad_:
                settings_bad("не те записи: " + ", ".join(bad_) + " — они сброшены, остальные настройки на месте")
            return d_
        except FileNotFoundError:
            return {}
        except Exception as ex:
            if k_ == 9:
                if isinstance(ex, ValueError):
                    settings_bad("не читается — начаты новые настройки")
                return {}
            time.sleep(0.05)
    return {}


def save_settings(s):
    tmp = f"{SETTINGS}.{os.getpid()}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, indent=1)
        for k_ in range(10):
            try:
                os.replace(tmp, SETTINGS)
                return
            except PermissionError:
                if k_ == 9:
                    raise
                time.sleep(0.05)
    except Exception:
        try: os.remove(tmp)
        except Exception: pass
    try:
        json.dumps(s, ensure_ascii=False)
    except Exception:
        return
    try:
        with open(SETTINGS, "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


def candidate_dirs():
    home = os.path.expanduser("~")
    n_ = lambda p: os.path.normcase(os.path.abspath(p))
    common = [home, "C:\\"] + [os.path.join(b_, s_) for b_ in (home, os.path.join(home, "OneDrive"))
                               for s_ in ("Downloads", "Desktop", "Documents", "Music")]
    dirs = [TOOLS] + ([] if n_(HERE) in [n_(c_) for c_ in common] else [HERE])
    for base in program_files_dirs():
        dirs.append(os.path.join(base, "MKVToolNix"))
    return dirs


def program_files_dirs():
    out, seen = [], set()
    for env_, dflt in (("ProgramW6432", r"C:\Program Files"), ("ProgramFiles", r"C:\Program Files"),
                       ("ProgramFiles(x86)", r"C:\Program Files (x86)")):
        v_ = os.environ.get(env_) or ""
        if not (v_ and os.path.isabs(v_)):
            v_ = dflt
        k_ = os.path.normcase(os.path.abspath(v_))
        if k_ not in seen:
            seen.add(k_)
            out.append(v_)
    return out


def find_tool(name, settings=None):
    if settings:
        p = (settings.get("tools") or {}).get(name)
        if p and os.path.isfile(p):
            return p
    for d in candidate_dirs():
        p = os.path.join(d, name + EXE)
        if os.path.isfile(p):
            return p
    p = shutil.which(name)
    return p


def python_console():
    exe = sys.executable
    if IS_WIN and exe.lower().endswith("pythonw.exe"):
        c = exe[:-len("pythonw.exe")] + "python.exe"
        if os.path.isfile(c):
            return c
    return exe


UV_SELF_URL = "https://github.com/astral-sh/uv/releases/latest/download/" + \
    ("uv-x86_64-pc-windows-msvc.zip" if IS_WIN else "uv-x86_64-unknown-linux-gnu.tar.gz")


def _uv_for_pip(log=None):
    for p_ in (globals().get("BANDIT_UV"), os.path.join(TOOLS, "uv", "uv" + EXE)):
        if p_ and os.path.isfile(p_):
            return p_
    try:
        import urllib.request, tarfile, zipfile
        d_ = os.path.join(TOOLS, "uv")
        os.makedirs(d_, exist_ok=True)
        arc = os.path.join(d_, "uv.zip" if IS_WIN else "uv.tar.gz")
        if log:
            log("Скачиваю установщик пакетов uv (Astral)…")
        with urllib.request.urlopen(urllib.request.Request(UV_SELF_URL, headers={"User-Agent": "AtmosDub"}),
                                    timeout=60) as r, open(arc, "wb") as f:
            shutil.copyfileobj(r, f)
        if IS_WIN:
            with zipfile.ZipFile(arc) as z:
                z.extractall(d_)
        else:
            with tarfile.open(arc) as t:
                try:
                    t.extractall(d_, filter="data")
                except TypeError:
                    t.extractall(d_)
        os.remove(arc)
        for dp, _, fs in os.walk(d_):
            if "uv" + EXE in fs:
                src_ = os.path.join(dp, "uv" + EXE)
                dst_ = os.path.join(d_, "uv" + EXE)
                if src_ != dst_:
                    shutil.move(src_, dst_)
                if not IS_WIN:
                    os.chmod(dst_, 0o755)
                return dst_
    except Exception as ex:
        if log:
            log(f"uv не скачался: {ex}")
    return None


def pip_target(pkgs, no_deps=False, upgrade=False, log=None, target=None):
    import importlib
    tgt = target or LIB
    os.makedirs(tgt, exist_ok=True)
    py = python_console()
    ext = (["--no-deps"] if no_deps else []) + (["--upgrade"] if upgrade else [])

    def run_(cmd):
        try:
            r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=NOWIN,
                               timeout=3600)
            return r.returncode, r.stdout.decode("utf-8", "replace")
        except Exception as ex:
            return -1, str(ex)
    base = [py, "-m", "pip", "install", "--disable-pip-version-check", "--target", tgt] + ext + list(pkgs)
    rc, out = run_(base)
    if rc and "externally-managed" in out:
        rc, out = run_(base + ["--break-system-packages"])
    if rc and "No module named pip" in out:
        run_([py, "-m", "ensurepip", "--upgrade"])
        rc, out = run_(base)
        if rc and "externally-managed" in out:
            rc, out = run_(base + ["--break-system-packages"])
    if rc:
        uv = _uv_for_pip(log)
        if uv:
            if log:
                log("pip недоступен — ставлю через uv…")
            rc2, out2 = run_([uv, "pip", "install", "--python", py, "--target", tgt] + ext + list(pkgs))
            out = out[-600:] + "\n— uv —\n" + out2
            rc = rc2
    try:
        act_log("пакеты", f"{' '.join(pkgs)} → {os.path.basename(tgt)}: код {rc}" + ("" if not rc else "\n" + out[-800:]))
    except Exception:
        pass
    importlib.invalidate_caches()
    return rc, out[-1500:]


def np_preload():
    for n_ in ("numpy.ma", "numpy.fft", "numpy.random", "numpy.polynomial", "numpy.linalg", "numpy.lib.stride_tricks"):
        try:
            __import__(n_)
        except Exception:
            pass


def ensure_numpy():
    global np
    if np is not None:
        np_preload()
        return np
    os.makedirs(LIB, exist_ok=True)
    if LIB not in sys.path:
        sys.path.insert(0, LIB)
    res = {"rc": None, "out": ""}

    def work():
        try:
            res["rc"], res["out"] = pip_target(["numpy"], upgrade=True)
        except Exception as ex:
            res["rc"], res["out"] = -1, str(ex)

    win = None
    try:
        import tkinter as tk
        win = tk.Tk()
        win.title(APP + " — первый запуск")
        tk.Label(win, text="Первый запуск: устанавливаю NumPy (нужен для расчётов звука).\n"
                           "Это один раз, около минуты, нужен интернет.", padx=24, pady=18,
                 justify="left").pack()
        win.resizable(False, False)
        win.update()
    except Exception:
        win = None
    t = threading.Thread(target=work, daemon=True)
    t.start()
    while t.is_alive():
        t.join(0.1)
        if win is not None:
            try:
                win.update()
            except Exception:
                win = None
    if win is not None:
        try:
            win.destroy()
        except Exception:
            pass
    import importlib
    importlib.invalidate_caches()
    try:
        import numpy as np_
        np = np_
        np_preload()
        return np
    except Exception as ex:
        msg = ("Для работы AtmosDub нужен NumPy, а установить его автоматически не получилось.\n\n"
               "Что сделать: подключите интернет и запустите программу ещё раз. Или откройте командную строку и "
               "выполните:\n    py -m pip install numpy\nзатем запустите AtmosDub снова.\n\n"
               "Подробности:\n" + (res["out"] or str(ex))[-700:])
        try:
            import tkinter as tk
            from tkinter import messagebox
            r_ = tk.Tk(); r_.withdraw()
            messagebox.showerror(APP + " — нет NumPy", msg)
            r_.destroy()
        except Exception:
            print(msg)
        raise SystemExit(1)


ensure_numpy()


KEY_V, KEY_C, KEY_X, KEY_A = (86, 67, 88, 65) if os.name == "nt" else (55, 54, 53, 38)


def app_icon(root):
    try:
        import tkinter as tk
        imgs = []
        for n in (64, 32, 16):
            im = tk.PhotoImage(master=root, width=n, height=n)
            c = (n - 1) / 2.0
            rows = []
            for y in range(n):
                row = []
                for x in range(n):
                    d = (abs(x - c) + abs(y - c)) / c
                    if d <= 0.96:
                        k = min(1.0, max(0.0, (y / (n - 1)) * 0.8 + d * 0.2))
                        r_, g_, b_ = (int(a + (b - a) * k) for a, b in ((0xa8, 0x7c), (0x92, 0x5c), (0xff, 0xff)))
                        row.append(f"#{r_:02x}{g_:02x}{b_:02x}")
                    else:
                        row.append(None)
                rows.append(row)
            for y, row in enumerate(rows):
                x = 0
                while x < n:
                    if row[x] is None:
                        x += 1; continue
                    x0 = x
                    while x < n and row[x] is not None:
                        x += 1
                    im.put("{" + " ".join(row[x0:x]) + "}", to=(x0, y))
            imgs.append(im)
        root.iconphoto(True, *imgs)
        root._atmosdub_icon = imgs
    except Exception:
        pass


def fix_clipboard_keys(root):
    import tkinter as tk
    codes = {KEY_V: "<<Paste>>", KEY_C: "<<Copy>>", KEY_X: "<<Cut>>"}

    def on_key(e):
        w = e.widget
        if not isinstance(w, (tk.Entry, tk.Text, tk.Spinbox)) and w.winfo_class() not in ("TEntry", "TCombobox",
                                                                                           "TSpinbox"):
            return None
        if e.keysym.lower() in ("v", "c", "x", "a"):
            return None
        if e.keycode in codes:
            w.event_generate(codes[e.keycode])
            return "break"
        if e.keycode == KEY_A:
            try:
                w.select_range(0, "end"); w.icursor("end")
            except Exception:
                try: w.tag_add("sel", "1.0", "end")
                except Exception: pass
            return "break"
        return None

    def on_menu(e):
        w = e.widget
        m = tk.Menu(w, tearoff=0)
        for lbl, ev in (("Вырезать", "<<Cut>>"), ("Копировать", "<<Copy>>"), ("Вставить", "<<Paste>>")):
            m.add_command(label=lbl, command=lambda ev=ev: w.event_generate(ev))
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()

    for cls in ("Entry", "TEntry", "Text", "Spinbox", "TCombobox"):
        root.bind_class(cls, "<Control-KeyPress>", on_key, add="+")
        root.bind_class(cls, "<Button-3>", on_menu, add="+")
    if not IS_WIN:
        linux_wheel(root)


def file_incomplete(path):
    try:
        if not os.path.isfile(path) or not hasattr(os, "SEEK_HOLE"):
            return False
        size = os.path.getsize(path)
        if size < 2 ** 30:
            return False
        fd = os.open(path, os.O_RDONLY)
        try:
            pos = 0
            while pos < size:
                h = os.lseek(fd, pos, os.SEEK_HOLE)
                if h >= size:
                    return False
                try:
                    d = os.lseek(fd, h, os.SEEK_DATA)
                except OSError:
                    d = size
                if d - h > 64 * 2 ** 20:
                    return True
                pos = d
        finally:
            os.close(fd)
    except Exception:
        return False
    return False


def win_zoomed(w):
    try:
        if w.state() == "zoomed":
            return True
        return (not IS_WIN) and bool(int(w.attributes("-zoomed")))
    except Exception:
        return False


_MONS = {}


def screen_monitors(w):
    try:
        sw, sh = int(w.winfo_screenwidth()), int(w.winfo_screenheight())
    except Exception:
        sw, sh = 1920, 1080
    key = (sw, sh)
    if key in _MONS:
        return _MONS[key]
    one = [(0, 0, sw, sh, True)]
    mons = []
    try:
        if IS_WIN:
            import ctypes
            from ctypes import wintypes
            class _MI(ctypes.Structure):
                _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                            ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]
            u32 = ctypes.windll.user32
            def _one(hm, hdc, rc, lp):
                mi = _MI()
                mi.cbSize = ctypes.sizeof(_MI)
                if u32.GetMonitorInfoW(hm, ctypes.byref(mi)):
                    r = mi.rcMonitor
                    mons.append((int(r.left), int(r.top), int(r.right - r.left), int(r.bottom - r.top),
                                 bool(mi.dwFlags & 1)))
                return 1
            cb = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                                    ctypes.c_void_p)(_one)
            u32.EnumDisplayMonitors(None, None, cb, 0)
            pr = [m for m in mons if m[4]]
            if len(pr) != 1 or pr[0][:2] != (0, 0) or abs(pr[0][2] - sw) > 2 or abs(pr[0][3] - sh) > 2:
                mons = []
        else:
            r = subprocess.run(["xrandr", "--listactivemonitors"], stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, timeout=3)
            for ln in r.stdout.decode("utf-8", "replace").splitlines():
                m = re.match(r"\s*\d+:\s*\+?(\*?)\S*\s+(\d+)/\d+x(\d+)/\d+([+-]\d+)([+-]\d+)", ln)
                if m:
                    mons.append((int(m.group(4)), int(m.group(5)), int(m.group(2)), int(m.group(3)),
                                 m.group(1) == "*"))
            if any(x < 0 or y < 0 or x + mw > sw + 2 or y + mh > sh + 2 or mw < 200 or mh < 200
                   for x, y, mw, mh, _ in mons):
                mons = []
            if mons and not any(m[4] for m in mons):
                mons[0] = mons[0][:4] + (True,)
    except Exception:
        mons = []
    if len(mons) < 2:
        mons = one
    _MONS[key] = mons
    return mons


def screen_primary(w):
    for m in screen_monitors(w):
        if m[4]:
            return m[:4]
    return screen_monitors(w)[0][:4]


def screen_at(w, x, y):
    best, bd = None, None
    for m in screen_monitors(w):
        dx = max(m[0] - x, 0, x - (m[0] + m[2] - 1))
        dy = max(m[1] - y, 0, y - (m[1] + m[3] - 1))
        d = dx * dx + dy * dy
        if bd is None or d < bd:
            best, bd = m[:4], d
    return best


def screen_of(w):
    try:
        if w.winfo_ismapped():
            return screen_at(w, w.winfo_rootx() + w.winfo_width() // 2, w.winfo_rooty() + w.winfo_height() // 2)
        top = w.winfo_toplevel()
        par = top.master.winfo_toplevel() if top.master is not None else None
        if par is not None and par is not top and par.winfo_ismapped():
            return screen_at(w, par.winfo_rootx() + par.winfo_width() // 2,
                             par.winfo_rooty() + par.winfo_height() // 2)
    except Exception:
        pass
    return screen_primary(w)


def linux_wheel(root):
    own = ("Text", "Listbox", "Treeview", "TCombobox", "Scrollbar", "TScrollbar")

    def on_btn(e, d):
        w = e.widget
        try:
            if isinstance(w, str) or w.winfo_class() in own or w.bind("<Button-4>"):
                return None
            st_ = e.state if isinstance(e.state, int) else 0
            try:
                w.event_generate("<MouseWheel>", delta=d, x=e.x, y=e.y, rootx=e.x_root, rooty=e.y_root, state=st_)
            except Exception:
                w.event_generate("<MouseWheel>", delta=d, x=e.x, y=e.y, rootx=e.x_root, rooty=e.y_root)
        except Exception:
            pass
        return None
    root.bind_all("<Button-4>", lambda e: on_btn(e, 120), add="+")
    root.bind_all("<Button-5>", lambda e: on_btn(e, -120), add="+")
    root._adub_wheel45 = True


_SND = {"p": None}


def snd_play(path):
    snd_stop()
    if IS_WIN:
        import winsound
        winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)
        return
    for cmd in (["pw-play", path], ["paplay", path],
                ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", path], ["aplay", "-q", path]):
        exe = shutil.which(cmd[0]) or (find_tool(cmd[0]) if cmd[0] == "ffplay" else None)
        if exe:
            _SND["p"] = subprocess.Popen([exe] + cmd[1:], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                         stderr=subprocess.DEVNULL)
            return
    raise RuntimeError("Нет программы для звука: нужна одна из pw-play, paplay, ffplay или aplay.")


def snd_stop():
    if IS_WIN:
        try:
            import winsound
            winsound.PlaySound(None, 0)
        except Exception:
            pass
        return
    p = _SND.get("p")
    _SND["p"] = None
    if p is not None and p.poll() is None:
        try:
            p.terminate()
            p.wait(timeout=2)
        except Exception:
            try: p.kill()
            except Exception: pass


import atexit as _atexit
_atexit.register(snd_stop)


def run_window(mode, args=(), title="", parent=None):
    exe = sys.executable
    if IS_WIN and os.path.basename(exe).lower() == "python.exe":
        w_ = os.path.join(os.path.dirname(exe), "pythonw.exe")
        exe = w_ if os.path.isfile(w_) else exe
    me = os.path.abspath(__file__)
    if not os.path.isfile(me):
        import glob as _g
        base_ = os.path.dirname(me)
        def _v(p):
            m = re.search(r"AtmosDub(\d+(?:\.\d+)*)\.pyw$", os.path.basename(p))
            return tuple(int(x) for x in m.group(1).split(".")) if m else ()
        cand = [p for p in _g.glob(os.path.join(base_, "AtmosDub*.pyw")) if _v(p)]
        if cand:
            me = max(cand, key=_v)
        elif os.path.isfile(os.path.join(base_, "AtmosDubl.pyw")):
            me = os.path.join(base_, "AtmosDubl.pyw")
        act_log("окно", f"файла программы {os.path.abspath(__file__)} нет — запускаю {me}")
    lg = None
    try:
        os.makedirs(logs_dir(), exist_ok=True)
        lg_path = os.path.join(logs_dir(), "окно_" + mode.strip("-") + ".txt")
        lg = open(lg_path, "wb")
        try:
            lg.write(f"{version_line()} — вывод окна {mode.strip('-')}, {time.strftime('%Y-%m-%d %H:%M:%S')}\n"
                     f"{version_env()}\n\n".encode("utf-8"))
            lg.flush()
        except Exception:
            pass
    except Exception:
        lg_path = None
    act_log("окно", f"запуск {mode}: {me} " + " ".join(f'"{a}"' if " " in str(a) else str(a) for a in args))
    try:
        kw = {"creationflags": NOWIN} if IS_WIN else {"start_new_session": True}
        p = subprocess.Popen([exe, me, mode] + list(args), cwd=os.path.dirname(me), stdin=subprocess.DEVNULL,
                             stdout=lg or subprocess.DEVNULL, stderr=subprocess.STDOUT if lg else subprocess.DEVNULL,
                             **kw)
    except Exception as ex:
        act_log("окно", f"запуск {mode} не удался: {ex}")
        from tkinter import messagebox
        messagebox.showerror(title, str(ex), parent=parent)
        return
    finally:
        if lg:
            lg.close()

    def watch():
        try:
            code = p.wait(timeout=20)
        except Exception:
            return
        if code == 0:
            return
        try:
            tail = open(lg_path, encoding="utf-8", errors="replace").read().strip()[-1200:] if lg_path else ""
        except Exception:
            tail = ""
        act_log("окно", f"{mode} закрылось с кодом {code}: {tail[-400:]}")
        if parent is not None:
            try:
                from tkinter import messagebox
                parent.after(0, lambda: messagebox.showerror(
                    title or "Окно", f"Окно закрылось с ошибкой (код {code}).\n\n{tail[-800:]}\n\nЖурнал: {lg_path}",
                    parent=parent))
            except Exception:
                pass
    threading.Thread(target=watch, daemon=True).start()


def power_off():
    if IS_WIN:
        cmds = [[win_exe("shutdown"), "/s", "/t", "0"]]
    else:
        box = [p for p in (["distrobox-host-exec"] if os.path.exists("/run/.containerenv") else [],
                           ["flatpak-spawn", "--host"] if os.path.exists("/.flatpak-info") else [])
               if p and shutil.which(p[0])]
        cmds = [p + ["systemctl", "poweroff"] for p in box or [[]]]
    why = ""
    for c in cmds:
        try:
            r_ = subprocess.run(c, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                creationflags=NOWIN, timeout=30)
            why = "" if r_.returncode == 0 else \
                (" ".join(r_.stdout.decode("utf-8", "replace").split())[-300:] or f"код {r_.returncode}")
        except FileNotFoundError:
            why = f"нет команды {c[0]}"
        except Exception as ex:
            why = str(ex)[:300]
        act_log("выключение", " ".join(c) + ": " + (why or "принято"))
        if not why:
            return ""
    return why


def dir_problem(d):
    try:
        new_ = not os.path.isdir(d)
        os.makedirs(d, exist_ok=True)
        with tempfile.TemporaryFile(dir=d):
            pass
        if new_:
            os.rmdir(d)
        return ""
    except OSError as ex:
        return "запись запрещена" if isinstance(ex, PermissionError) else "диск переполнен" if ex.errno == 28 else \
            "диск или папка недоступны"


def open_system(target):
    try:
        if IS_WIN:
            os.startfile(target)
            return True
        for c_ in (["distrobox-host-exec", "xdg-open"], ["xdg-open"]):
            if shutil.which(c_[0]):
                subprocess.Popen(c_ + [target], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
                return True
    except Exception:
        pass
    if "://" in str(target):
        try:
            import webbrowser
            return bool(webbrowser.open(target))
        except Exception:
            pass
    return False


ACT_KEEP = 30
_ACT = {"f": None, "path": None, "lock": threading.Lock()}


def logs_dir():
    return os.path.join(os.path.dirname(HERE) if os.path.basename(HERE) == "app" else HERE, "logs")


def version_line():
    return f"{APP} {VERSION_LABEL}{'' if VERSION_LABEL == VERSION else f' ({VERSION})'}"


_PLAT = {}


def platform_info(timeout=2.0):
    if "s" in _PLAT:
        return _PLAT["s"]
    s = None
    if IS_WIN:
        try:
            v = sys.getwindowsversion()
            ma, mi, bu = tuple(getattr(v, "platform_version", None) or (v.major, v.minor, v.build))[:3]
            rel = ("11" if bu >= 22000 else "10") if (ma, mi) == (10, 0) else f"{ma}.{mi}"
            s = f"Windows-{rel}-{ma}.{mi}.{bu}-SP{v.service_pack_major}"
        except Exception:
            s = None
    else:
        r = {}

        def q_():
            try:
                import platform
                r["s"] = platform.platform()
            except Exception:
                pass
        t_ = threading.Thread(target=q_, daemon=True, name="platform")
        t_.start()
        t_.join(timeout)
        s = r.get("s")
        if not s:
            try:
                u = os.uname()
                s = f"{u.sysname}-{u.release}-{u.machine}"
            except Exception:
                s = None
    _PLAT["s"] = s or sys.platform
    return _PLAT["s"]


def version_env():
    return f"Python {sys.version.split()[0]}, {platform_info()}"


_START = {"ev": threading.Event(), "t0": time.time(), "stage": "", "on": False}


def startup_stage(msg):
    _START["stage"] = msg
    act_log("запуск", f"{msg} ({time.time() - _START['t0']:.1f} с)")


def _thread_stacks():
    names = {t.ident: t.name for t in threading.enumerate()}
    out = []
    for id_, fr in sys._current_frames().items():
        if id_ == threading.get_ident():
            continue
        out.append(f"— поток {names.get(id_, id_)}:\n" + "".join(traceback.format_stack(fr)[-12:]).rstrip())
    return "\n".join(out)


def startup_watch(limit=(20, 60, 180)):
    if _START["on"]:
        return
    _START["on"] = True

    def run():
        t_ = 0
        for lim in limit:
            if _START["ev"].wait(max(0.0, lim - t_)):
                return
            t_ = lim
            try:
                act_log("запуск", f"окно не ответило за {lim} с, последний этап: «{_START['stage']}». "
                                  f"Где стоит программа:\n{_thread_stacks()}")
            except Exception:
                pass
    threading.Thread(target=run, daemon=True, name="сторож запуска").start()


def startup_done():
    if not _START["ev"].is_set():
        _START["ev"].set()
        startup_stage("окно готово")


def tip_place(t_, xr, yr, dx=14, dy=18):
    t_.update_idletasks()
    sw, sh = t_.winfo_screenwidth(), t_.winfo_screenheight()
    tw, th = t_.winfo_reqwidth(), t_.winfo_reqheight()
    if yr + dy + th <= sh - 4:
        x, y = min(xr + dx, sw - tw - 4), yr + dy
    elif yr - dy - th >= 0:
        x, y = min(xr + dx, sw - tw - 4), yr - dy - th
    else:
        y = min(max(0, yr - th // 2), max(0, sh - th - 4))
        x = xr + dx if xr + dx + tw <= sw - 4 else xr - dx - tw
    t_.geometry(f"+{int(max(0, x))}+{int(max(0, y))}")


class TipCtl:
    DELAY = 450

    def __init__(self, make, on_hide=None):
        self.make, self.on_hide = make, on_hide
        self.wd = self.tw = self.job = None

    @staticmethod
    def _over(w_):
        try:
            px, py = w_.winfo_pointerxy()
            x0, y0 = w_.winfo_rootx(), w_.winfo_rooty()
            return w_.winfo_ismapped() and x0 <= px < x0 + w_.winfo_width() and y0 <= py < y0 + w_.winfo_height()
        except Exception:
            return False

    def enter(self, e):
        wd = getattr(e, "widget", None)
        if wd is None:
            return
        if wd is self.wd and (self.tw is not None or self.job is not None):
            return
        self.hide()
        self.wd = wd
        try:
            self.job = wd.after(self.DELAY, self._show)
        except Exception:
            self.job = None

    def _show(self):
        self.job = None
        wd = self.wd
        if wd is None or not self._over(wd):
            self.wd = None
            return
        try:
            px, py = wd.winfo_pointerxy()
            self.tw = self.make(wd, px, py)
        except Exception:
            self.tw = None
        if self.tw is None:
            self.wd = None

    def leave(self, e=None):
        wd = self.wd
        if wd is None:
            return
        try:
            wd.after(40, self._check)
        except Exception:
            self.hide()

    def _check(self):
        if self.wd is None:
            return
        if self._over(self.wd) or (self.tw is not None and self._over(self.tw)):
            return
        self.hide()

    def hide(self, e=None):
        if self.job is not None and self.wd is not None:
            try: self.wd.after_cancel(self.job)
            except Exception: pass
        self.job = None
        tw, self.tw, self.wd = self.tw, None, None
        if tw is not None:
            try: tw.destroy()
            except Exception: pass
            if self.on_hide:
                try: self.on_hide()
                except Exception: pass

    def bind(self, w_):
        w_.bind("<Enter>", self.enter, add="+")
        w_.bind("<Leave>", self.leave, add="+")
        w_.bind("<ButtonPress>", self.hide, add="+")
        return w_


def tip_covers_pointer(t_):
    try:
        px, py = t_.winfo_pointerxy()
        x0, y0 = t_.winfo_rootx(), t_.winfo_rooty()
        return x0 <= px < x0 + t_.winfo_width() and y0 <= py < y0 + t_.winfo_height()
    except Exception:
        return False


PAL = {
    "BG": "#1c1c1e",
    "PANEL": "#262628",
    "PANEL_ALT": "#2b2b2e",
    "HEAD": "#2f2f33",
    "FIELD": "#38383c",
    "BORDER": "#45454a",
    "TXT": "#e6e6ea",
    "TXT_HEAD": "#cfcfd6",
    "MUT": "#9a9aa3",
    "DIS": "#7a7a82",
    "ACC": "#5b4fe8",
    "ACC_H": "#7b70fb",
    "ACC_P": "#4c3fd4",
    "SEL": "#2f68c4",
    "OK": "#4ade80", "WARN": "#fbbf24", "ERR": "#f87171",
    "DANGER": "#b83a33",
    "LOG_BG": "#151517",
}

UI_FONTS = {
    "AD.Title": (14, True),
    "AD.H1": (12, True),
    "AD.H2": (9, True),
    "AD.Label": (10, True),
    "AD.Body": (10, False),
    "AD.Small": (9, False),
    "AD.Caption": (8, False),
    "AD.Mono": (9, False),
}
UI_TIP_HOOK = {"show": None, "hide": None}


UI_SB_THIN = 10


def sp(n):
    try:
        k = float(globals().get("UI_K", 1.0) or 1.0) * float(globals().get("UI_PXK", 1.0) or 1.0)
    except Exception:
        k = 1.0
    return int(round(n * k))


def ui_named_font(name, w):
    from tkinter import font as tkfont
    return tkfont.Font(root=w, name=name, exists=True)


def ui_fonts(w=None):
    from tkinter import font as tkfont
    out = {}
    for name, (size, bold) in UI_FONTS.items():
        fam = "Consolas" if name == "AD.Mono" else "Segoe UI"
        try:
            f_ = tkfont.Font(root=w, name=name, exists=True)
        except Exception:
            f_ = tkfont.Font(root=w, name=name, family=fam, size=size, weight="bold" if bold else "normal")
        out[name] = f_
    try:
        out["AD.Link"] = tkfont.Font(root=w, name="AD.Link", exists=True)
    except Exception:
        out["AD.Link"] = tkfont.Font(root=w, name="AD.Link", family="Segoe UI", size=UI_FONTS["AD.Body"][0],
                                     underline=1)
    try:
        import tkinter as _tk
        root_ = w._root() if w is not None else _tk._default_root
        if root_ is not None:
            keep_ = getattr(root_, "_adub_fonts", None) or {}
            for k_, f_ in out.items():
                keep_.setdefault(k_, f_)
            root_._adub_fonts = keep_
    except Exception:
        pass
    return out


def theme_apply(root):
    from tkinter import ttk
    P = PAL
    BG, PANEL, HEAD, FIELD, BORDER = P["BG"], P["PANEL"], P["HEAD"], P["FIELD"], P["BORDER"]
    TXT, MUT, DIS, ACC, ACC_H = P["TXT"], P["MUT"], P["DIS"], P["ACC"], P["ACC_H"]
    ui_fonts(root)
    try:
        root.configure(bg=BG)
    except Exception:
        pass
    st = ttk.Style(root)
    try:
        st.theme_use("clam")
    except Exception:
        pass
    st.configure(".", font="AD.Body", background=BG, foreground=TXT, fieldbackground=FIELD,
                 bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER, troughcolor=FIELD,
                 selectbackground=ACC, selectforeground="white", insertcolor=TXT, focuscolor=ACC)
    st.configure("TFrame", background=BG)
    st.configure("Card.TFrame", background=PANEL)
    st.configure("Head.TFrame", background=HEAD)
    st.configure("TLabel", background=BG, foreground=TXT)
    st.configure("Card.TLabel", background=PANEL, foreground=TXT)
    st.configure("Muted.TLabel", background=PANEL, foreground=MUT)
    st.configure("Field.TLabel", background=PANEL, foreground=TXT, font="AD.Label")
    st.configure("H.TLabel", background=PANEL, foreground=TXT, font="AD.Label")
    st.configure("H1.TLabel", background=PANEL, foreground=TXT, font="AD.H1")
    st.configure("Head.TLabel", background=HEAD, foreground=P["TXT_HEAD"], font="AD.H2")
    st.configure("Title.TLabel", background=BG, foreground=TXT, font="AD.Title")
    st.configure("Logo.TLabel", background=BG, foreground=ACC_H, font="AD.Title")
    st.configure("Sub.TLabel", background=BG, foreground=MUT)
    st.configure("Bar.TLabel", background=HEAD, foreground=MUT, font="AD.Small")
    st.configure("TButton", background=FIELD, foreground=TXT, bordercolor=BORDER, lightcolor=FIELD,
                 darkcolor=FIELD, padding=(sp(10), sp(4)), relief="flat", focusthickness=0)
    st.map("TButton", background=[("disabled", "#2c2c30"), ("pressed", "#505056"), ("active", "#47474c")],
           foreground=[("disabled", DIS)])
    st.configure("Accent.TButton", font="AD.Label", padding=(sp(20), sp(6)), background=ACC,
                 foreground="white", bordercolor=ACC, lightcolor=ACC, darkcolor=ACC)
    st.map("Accent.TButton", background=[("disabled", "#34305e"), ("pressed", P["ACC_P"]), ("active", ACC_H)],
           foreground=[("disabled", "#8e8ab8")])
    for w in ("TCheckbutton", "TRadiobutton"):
        st.configure(w, background=PANEL, foreground=TXT, indicatorbackground=FIELD, indicatorforeground="white",
                     indicatormargin=(0, 0, sp(6), 0), focusthickness=0, indicatorsize=max(10, sp(10)))
        st.map(w, indicatorbackground=[("selected", ACC), ("active", "#4a4a50")],
               background=[("active", PANEL)], foreground=[("disabled", DIS)])
    st.configure("Bar.TCheckbutton", background=HEAD)
    st.map("Bar.TCheckbutton", background=[("active", HEAD)])
    st.configure("Main.TPanedwindow", background=BG)
    try:
        st.configure("Sash", sashthickness=sp(8), gripcount=0, background=BG, lightcolor=BG, bordercolor=BG)
    except Exception:
        pass
    try:
        st.layout("Thin.Vertical.TScrollbar", [("Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
            ("Vertical.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})]})])
        st.configure("Thin.Vertical.TScrollbar", arrowsize=sp(UI_SB_THIN), width=sp(UI_SB_THIN), gripcount=0,
                     background="#55555c", lightcolor="#55555c", darkcolor="#55555c", bordercolor=PANEL,
                     troughcolor=PANEL)
        st.map("Thin.Vertical.TScrollbar", background=[("pressed", ACC), ("active", ACC_H)],
               lightcolor=[("pressed", ACC), ("active", ACC_H)], darkcolor=[("pressed", ACC), ("active", ACC_H)])
    except Exception:
        pass
    for w in ("TCombobox", "TSpinbox", "Vertical.TScrollbar", "Horizontal.TScrollbar"):
        try:
            st.configure(w, arrowsize=max(14, sp(14)))
        except Exception:
            pass
    try:
        st.configure("TScrollbar", background="#46464c", troughcolor=FIELD, bordercolor=FIELD, lightcolor="#46464c",
                     darkcolor="#46464c", arrowcolor=TXT, gripcount=0)
        st.map("TScrollbar", background=[("pressed", ACC), ("active", ACC_H)],
               lightcolor=[("pressed", ACC), ("active", ACC_H)], darkcolor=[("pressed", ACC), ("active", ACC_H)],
               arrowcolor=[("disabled", DIS)])
    except Exception:
        pass
    st.configure("Bg.TCheckbutton", background=BG)
    st.map("Bg.TCheckbutton", background=[("active", BG)])
    st.configure("TCombobox", fieldbackground=FIELD, background=FIELD, foreground=TXT, arrowcolor=TXT,
                 bordercolor=BORDER, lightcolor=FIELD, darkcolor=FIELD, padding=(sp(6), sp(3)))
    st.map("TCombobox", fieldbackground=[("readonly", FIELD), ("disabled", "#2c2c30")],
           foreground=[("readonly", TXT), ("disabled", DIS)],
           selectbackground=[("readonly", FIELD)], selectforeground=[("readonly", TXT)])
    root.option_add("*TCombobox*Listbox.background", FIELD)
    root.option_add("*TCombobox*Listbox.foreground", TXT)
    root.option_add("*TCombobox*Listbox.selectBackground", ACC)
    root.option_add("*TCombobox*Listbox.selectForeground", "white")
    root.option_add("*TCombobox*Listbox.font", "AD.Body")
    st.configure("TNotebook", background=PANEL, bordercolor=PANEL, tabmargins=(0, 0, 0, 0))
    st.configure("TNotebook.Tab", background=HEAD, foreground=MUT, padding=(sp(16), sp(6)), bordercolor=PANEL,
                 lightcolor=HEAD, darkcolor=HEAD)
    st.map("TNotebook.Tab", background=[("selected", PANEL)], foreground=[("selected", TXT)],
           lightcolor=[("selected", ACC)])
    st.configure("Horizontal.TProgressbar", troughcolor=FIELD, background=ACC, bordercolor=HEAD,
                 lightcolor=ACC, darkcolor=ACC, thickness=max(4, sp(8)))
    st.configure("Vertical.TScrollbar", background=FIELD, troughcolor=PANEL, arrowcolor=MUT,
                 bordercolor=PANEL, lightcolor=FIELD, darkcolor=FIELD, gripcount=0)
    st.map("Vertical.TScrollbar", background=[("active", "#4a4a50")])
    st.configure("Horizontal.TScrollbar", background=FIELD, troughcolor=PANEL, arrowcolor=MUT,
                 bordercolor=PANEL, lightcolor=FIELD, darkcolor=FIELD, gripcount=0)
    st.configure("TSeparator", background=BORDER)
    st.configure("TEntry", fieldbackground=FIELD, foreground=TXT, insertcolor=TXT)
    return st


def ui_section(parent, title, pad=None, **pack):
    from tkinter import ttk
    outer = ttk.Frame(parent, style="Card.TFrame")
    outer.pack(**({"fill": "x", "pady": (0, sp(8))} | pack))
    hd = ttk.Frame(outer, style="Head.TFrame", padding=(sp(12), sp(6)))
    hd.pack(fill="x")
    ttk.Label(hd, text=title.upper(), style="Head.TLabel").pack(side="left")
    body_ = ttk.Frame(outer, style="Card.TFrame", padding=sp(12) if pad is None else pad)
    body_.pack(fill="both", expand=True)
    return body_, hd


def ui_label_width(texts, font="AD.Label", w=None):
    try:
        from tkinter import font as tkfont
        f_ = ui_named_font(font, w) if w is not None else tkfont.nametofont(font)
        return max(f_.measure(t) for t in texts) + sp(12)
    except Exception:
        return sp(150)


UI_BTN_COL = {
    "n": {"normal": ("#505057", "#36363b", "#64646c", "#2a2a2e", PAL["TXT"]),
          "hover": ("#5c5c64", "#3f3f45", "#74747c", "#2a2a2e", "#ffffff"),
          "press": ("#2f2f34", "#3b3b41", "#28282c", "#4a4a50", PAL["TXT"]),
          "disabled": ("#313135", "#2b2b2f", "#38383c", "#26262a", PAL["DIS"])},
    "a": {"normal": ("#7166f2", "#5244de", "#9a92fa", "#3a2fa8", "#ffffff"),
          "hover": ("#8a80fa", "#5f53ee", "#b0a9fd", "#3d32b0", "#ffffff"),
          "press": ("#4537c8", "#4c3fd4", "#33289a", "#6a5ff0", "#e8e6ff"),
          "disabled": ("#3d3870", "#332f5e", "#47427a", "#2a2650", "#9a96c4")},
    "s": {"normal": ("#4f8fe8", "#2f68c4", "#7fb0f5", "#1f4a92", "#ffffff"),
          "hover": ("#5f9cf0", "#3a76d4", "#90bcf8", "#1f4a92", "#ffffff"),
          "press": ("#2a5fb8", "#3468c8", "#1f4a92", "#5f9cf0", "#e8f0ff"),
          "disabled": ("#313135", "#2b2b2f", "#38383c", "#26262a", PAL["DIS"])},
    "d": {"normal": ("#c84a42", "#a8332d", "#de7770", "#6e1f1b", "#ffffff"),
          "hover": ("#d65850", "#b83a33", "#ea8a83", "#6e1f1b", "#ffffff"),
          "press": ("#8f2a25", "#9c2f29", "#6a1d19", "#c84a42", "#ffe8e6"),
          "disabled": ("#313135", "#2b2b2f", "#38383c", "#26262a", PAL["DIS"])},
}
UI_BTN_KIND = {"primary": "a", "secondary": "n", "toggle": "n", "danger": "d", "link": "l", "icon": "n",
               "a": "a", "n": "n", "s": "s", "d": "d", "l": "l"}
_UI_BTN = {"cls": None}


def _ui_rgb(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def ui_btn_image(master, w, h, kind, state_, bg):
    import tkinter as tk
    root = master._root()
    cache = root.__dict__.setdefault("_adub_btn_img", {})
    key = (w, h, kind, state_, bg)
    img = cache.get(key)
    if img is not None:
        return img
    top, bot, hi, lo, _ = UI_BTN_COL[kind][state_]
    t, b_, H, L, B = _ui_rgb(top), _ui_rgb(bot), _ui_rgb(hi), _ui_rgb(lo), _ui_rgb(bg)
    r = max(3, min(sp(6), h // 2 - 1, w // 2 - 1))
    hx = lambda c: "#%02x%02x%02x" % c
    rows = []
    for y in range(h):
        k = y / max(1, h - 1)
        base = tuple(int(t[i] + (b_[i] - t[i]) * k) for i in range(3))
        if y == 1:
            base = tuple(int(base[i] * 0.4 + H[i] * 0.6) for i in range(3))
        elif y == 0 or y == h - 1:
            base = L
        cap = []
        for x in range(r):
            c = L if x == 0 else base
            dx = r - x
            dy = r - y if y < r else (y - (h - 1 - r) if y > h - 1 - r else 0)
            if dx > 0 and dy > 0:
                d = (dx * dx + dy * dy) ** 0.5
                if d > r + 0.5:
                    c = B
                elif d > r - 0.7:
                    c = L
            cap.append(hx(c))
        mid = max(0, w - 2 * r)
        rows.append("{" + " ".join(cap) + (" " + " ".join([hx(base)] * mid) if mid else "") + " "
                    + " ".join(reversed(cap)) + "}")
    img = tk.PhotoImage(master=root, width=w, height=h)
    img.put(" ".join(rows))
    cache[key] = img
    return img


def ui_btn_class():
    if _UI_BTN["cls"] is not None:
        return _UI_BTN["cls"]
    import tkinter as tk
    from tkinter import ttk, font as tkfont

    def bg_of(w):
        try:
            return w.cget("background")
        except Exception:
            pass
        try:
            sty = w.cget("style") or w.winfo_class()
            return ttk.Style(w).lookup(sty, "background") or PAL["BG"]
        except Exception:
            return PAL["BG"]

    def hook(name, e):
        f_ = UI_TIP_HOOK.get(name)
        if f_:
            f_(e)

    class Btn(tk.Canvas):
        def __init__(self, parent, text="", command=None, style=None, state="normal", width=None, icon=None,
                     kind=None, **kw):
            self._icon = icon
            if kind is None:
                kind = "primary" if style and "Accent" in style else ("danger" if style and "Danger" in style
                                                                      else "secondary")
            self._kind = UI_BTN_KIND.get(kind, "n")
            self._text, self._cmd, self._state, self._wch = str(text), command, str(state), width
            self._hover = self._press = self._focus = False
            self._wh = None
            self._shown = None
            self._bg = bg_of(parent)
            super().__init__(parent, highlightthickness=0, bd=0, bg=self._bg, cursor="hand2",
                             takefocus=0 if self._state == "disabled" else 1, **kw)
            self._fonts()
            self.bind("<Enter>", lambda e: self._set(hover=True))
            self.bind("<Leave>", lambda e: self._set(hover=False, press=False))
            self.bind("<Enter>", lambda e: hook("show", e), add="+")
            self.bind("<Leave>", lambda e: hook("hide", e), add="+")
            self.bind("<ButtonPress-1>", lambda e: hook("hide", e), add="+")
            self.bind("<ButtonPress-1>", lambda e: self._set(press=True), add="+")
            self.bind("<ButtonRelease-1>", self._release)
            self.bind("<FocusIn>", lambda e: self._set_focus(True))
            self.bind("<FocusOut>", lambda e: self._set_focus(False))
            for sq_ in ("<KeyPress-space>", "<KeyPress-Return>", "<KeyPress-KP_Enter>"):
                self.bind(sq_, self._key)
            self._build()

        def _fonts(self):
            try:
                ui_fonts(self)
                self._font = ui_named_font("AD.Label" if self._kind == "a" else "AD.Body", self)
                self._lfont = ui_named_font("AD.Link", self)
            except Exception:
                self._font = self._lfont = tkfont.Font(family="Segoe UI", size=10)

        def _size(self):
            h = sp(32)
            if self._kind == "l":
                padx = sp(4)
            elif self._kind == "a":
                padx = sp(20)
            else:
                padx = sp(16)
            ic = sp(16) if self._icon else 0
            tw = self._font.measure(self._text) + (ic + sp(4) if self._icon and self._text else ic)
            if self._wch:
                tw = max(tw, self._font.measure("0") * self._wch)
            if self._icon and not self._text:
                return max(h, tw + 2 * sp(12)), h
            return tw + 2 * padx, h

        def _stt(self):
            if self._state == "disabled":
                return "disabled"
            return "press" if self._press else ("hover" if self._hover else "normal")

        def _build(self):
            w, h = self._size()
            if (w, h) != self._wh:
                self._wh = (w, h)
                tk.Canvas.configure(self, width=w, height=h)
            self.delete("all")
            self._shown = None
            self._img_id = None if self._kind == "l" else self.create_image(0, 0, anchor="nw")
            cx, cy = w // 2, h // 2
            if self._icon:
                tw = self._font.measure(self._text)
                gap = sp(4)
                ic = sp(16)
                ix = (cx - (tw + ic + gap) // 2 + ic // 2) if self._text else cx
                u = max(4, sp(6))
                if self._icon == "play":
                    self.create_polygon(ix - u * 2 // 3, cy - u, ix - u * 2 // 3, cy + u, ix + u, cy, tags=("fg", "fgp"))
                elif self._icon == "stop":
                    self.create_rectangle(ix - u + 1, cy - u + 1, ix + u - 1, cy + u - 1, tags=("fg", "fgp"))
                elif self._icon == "pause":
                    self.create_rectangle(ix - u + 1, cy - u, ix - 2, cy + u, tags=("fg", "fgp"))
                    self.create_rectangle(ix + 2, cy - u, ix + u - 1, cy + u, tags=("fg", "fgp"))
                elif self._icon == "playpause":
                    q = u / 6.0
                    self.create_polygon(ix - 9 * q, cy - u, ix - 9 * q, cy + u, ix - q, cy, tags=("fg", "fgp"))
                    self.create_rectangle(ix + 2 * q, cy - u, ix + 4 * q, cy + u, tags=("fg", "fgp"))
                    self.create_rectangle(ix + 7 * q, cy - u, ix + 9 * q, cy + u, tags=("fg", "fgp"))
                elif self._icon in ("down", "up"):
                    sgn = 1 if self._icon == "down" else -1
                    q = u / 6.0
                    self.create_line(ix - 5 * q, cy - 2 * q * sgn, ix, cy + 3 * q * sgn, ix + 5 * q, cy - 2 * q * sgn,
                                     width=max(2, round(2 * q)), tags=("fg",))
                if self._text:
                    self._txt_id = self.create_text(ix + ic // 2 + gap, cy, text=self._text, font=self._font,
                                                    anchor="w", tags=("fg",))
            else:
                self._txt_id = self.create_text(cx, cy, text=self._text, font=self._font, tags=("fg",))
            r = max(3, sp(6))
            x1, y1, x2, y2 = 1, 1, w - 2, h - 2
            self.create_polygon(x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2,
                                x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1, smooth=True, fill="",
                                outline=PAL["ACC_H"], width=2, tags=("focus",), state="hidden")
            self._dy = 0
            self._paint()

        def _paint(self):
            stt = self._stt()
            key = (stt, self._kind, self._focus)
            if key == self._shown:
                return
            self._shown = key
            w, h = self._wh
            if self._kind == "l":
                col = PAL["DIS"] if stt == "disabled" else (PAL["TXT"] if stt == "press" else PAL["ACC_H"])
                try:
                    self.itemconfigure(self._txt_id, font=self._lfont if stt == "hover" else self._font)
                except Exception:
                    pass
            else:
                self.itemconfigure(self._img_id, image=ui_btn_image(self, w, h, self._kind, stt, self._bg))
                col = UI_BTN_COL[self._kind][stt][4]
            self.itemconfigure("fg", fill=col)
            self.itemconfigure("fgp", outline=col)
            dy = 1 if stt == "press" else 0
            if dy != self._dy:
                self.move("fg", 0, dy - self._dy)
                self._dy = dy
            self.itemconfigure("focus", state="normal" if (self._focus and stt != "disabled") else "hidden")
            self.tag_raise("focus")

        def _set(self, hover=None, press=None):
            if self._state == "disabled":
                return
            if hover is not None: self._hover = hover
            if press is not None: self._press = press
            self._paint()

        def _set_focus(self, on):
            self._focus = on
            self._paint()

        def _release(self, e):
            was = self._press
            self._press = False
            self._paint()
            if was and self._state != "disabled" and 0 <= e.x <= self.winfo_width() and 0 <= e.y <= self.winfo_height():
                self.invoke()

        def _key(self, e):
            try:
                act_log("клавиша", f"{e.keysym}  (фокус: {_act_widget(self)})")
            except Exception:
                pass
            if self._state != "disabled":
                self.invoke()
            return "break"

        def select(self, on=True):
            if self._kind in ("n", "s"):
                self._kind = "s" if on else "n"
                self._paint()

        def invoke(self):
            if self._state != "disabled" and self._cmd:
                return self._cmd()

        def configure(self, cnf=None, **kw):
            if cnf:
                kw = dict(cnf, **kw)
            rebuild = repaint = False
            if "icon" in kw:
                self._icon = kw.pop("icon"); rebuild = True
            if "kind" in kw:
                self._kind = UI_BTN_KIND.get(kw.pop("kind"), "n"); self._fonts(); rebuild = True
            if "style" in kw:
                s_ = str(kw.pop("style") or "")
                self._kind = "a" if "Accent" in s_ else ("d" if "Danger" in s_ else "n"); self._fonts(); rebuild = True
            if "text" in kw:
                t_ = str(kw.pop("text"))
                if t_ != self._text:
                    self._text = t_; rebuild = True
            if "command" in kw:
                self._cmd = kw.pop("command")
            if "state" in kw:
                s_ = str(kw.pop("state"))
                if s_ != self._state:
                    self._state = s_
                    if s_ == "disabled":
                        self._hover = self._press = False
                    tk.Canvas.configure(self, takefocus=0 if s_ == "disabled" else 1)
                    repaint = True
            if "width" in kw and self._wh is not None:
                self._wch = kw.pop("width"); rebuild = True
            if kw:
                tk.Canvas.configure(self, **kw)
                if "bg" in kw or "background" in kw:
                    self._bg = kw.get("bg", kw.get("background")); rebuild = True
            if rebuild:
                self._build()
            elif repaint:
                self._paint()
        config = configure

        def configure_canvas(self, **kw):
            tk.Canvas.configure(self, **kw)

        def cget(self, key):
            if key == "text": return self._text
            if key == "state": return self._state
            if key == "command": return self._cmd
            return tk.Canvas.cget(self, key)

        def __getitem__(self, key):
            return self.cget(key)

        def __setitem__(self, key, value):
            self.configure(**{key: value})

        def winfo_class(self):
            return "TButton"

    _UI_BTN["cls"] = Btn
    return Btn


def win_name(w):
    try:
        t = w.title()
    except Exception:
        t = ""
    if not t:
        try:
            return "главное окно" if w.winfo_class() == "Tk" else "окно без заголовка"
        except Exception:
            return "окно"
    return t


def log_hide(t):
    try:
        h = os.path.expanduser("~")
        if len(h) > 3:
            for v_ in {h, h.replace("\\", "/"), h.replace("\\", "\\\\")}:
                t = re.sub(re.escape(v_) + r"(?![\w.-])", "~", t, flags=re.I)
        t = re.sub(r"(?i)([?&])(tr|xs|ws|as)=[^&\s»\"']+", r"\1\2=…", t)
        return re.sub(r"(?i)\b(passkey|token|authkey|torrent_pass|secret)=[^&\s»\"']+", r"\1=…", t)
    except Exception:
        return t


def act_log(src, msg):
    lk = _ACT["lock"]
    if not lk.acquire(timeout=5):
        return
    try:
        if _ACT["f"] is None:
            d = logs_dir()
            os.makedirs(d, exist_ok=True)
            old = sorted(f for f in os.listdir(d) if f.startswith("действия_") and f.endswith(".txt"))
            for f in old[:-(ACT_KEEP - 1)] if len(old) >= ACT_KEEP else []:
                try: os.remove(os.path.join(d, f))
                except Exception: pass
            _ACT["path"] = os.path.join(d, time.strftime("действия_%Y-%m-%d_%H-%M-%S.txt"))
            _ACT["f"] = open(_ACT["path"], "a", encoding="utf-8", buffering=1)
            _ACT["f"].write(f"{version_line()} — журнал действий, {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            _ACT["f"].write(f"{version_env()}, запуск: {log_hide(str(sys.argv[1:]))}\n\n")
        th = threading.current_thread().name
        th = "" if th == "MainThread" else f" ({th})"
        now = time.time()
        ts = time.strftime("%H:%M:%S", time.localtime(now)) + f".{int(now % 1 * 1000):03d}"
        txt = log_hide(str(msg)).replace("\n", "\n" + " " * 16)
        _ACT["f"].write(f"{ts} [{src}]{th} {txt}\n")
    except Exception:
        pass
    finally:
        lk.release()


def _act_widget(w):
    try:
        cls = w.winfo_class()
    except Exception:
        return "?"
    txt = ""
    try:
        txt = str(w.cget("text"))
    except Exception:
        pass
    if not txt:
        try:
            tv = str(w.cget("textvariable"))
            if tv:
                txt = str(w.getvar(tv))
        except Exception:
            pass
    try:
        top = win_name(w.winfo_toplevel())
    except Exception:
        top = ""
    return f"{top} › {cls}" + (f" «{txt[:70]}»" if txt else "")


def _act_patch_dialogs():
    try:
        from tkinter import messagebox, filedialog
    except Exception:
        return
    if getattr(messagebox, "_act_patched", False):
        return

    def wrap(mod, name, kind):
        f0 = getattr(mod, name, None)
        if not f0:
            return

        def f(*a, **kw):
            title = kw.get("title") or (a[0] if a else "")
            body = kw.get("message") or (a[1] if len(a) > 1 else "")
            if not IS_WIN and kw.get("filetypes"):
                kw["filetypes"] = [(n_, "*" if p_ == "*.*" else p_) for n_, p_ in kw["filetypes"]]
            act_log(kind, f"{name}: «{title}» {str(body)[:400]}")
            r = f0(*a, **kw)
            act_log(kind, f"  → ответ: {r!r}")
            return r
        setattr(mod, name, f)
    for n in ("showinfo", "showwarning", "showerror", "askyesno", "askokcancel", "askyesnocancel",
              "askretrycancel", "askquestion"):
        wrap(messagebox, n, "окно")
    for n in ("askopenfilename", "askopenfilenames", "asksaveasfilename", "askdirectory"):
        wrap(filedialog, n, "файл")
    messagebox._act_patched = True


def install_action_log(root, name="окно"):
    act_log("окно", f"открыто: {name}")
    _act_patch_dialogs()

    def on_click(e, btn=1):
        w = e.widget
        if isinstance(w, str):
            return
        try:
            cls = w.winfo_class()
        except Exception:
            return
        if cls in ("Canvas",):
            try:
                ww, hh = w.winfo_width(), w.winfo_height()
            except Exception:
                ww = hh = 0
            act_log("щелчок" if btn == 1 else "правая", f"{_act_widget(w)} {w} x={e.x}/{ww} y={e.y}/{hh}")
            return

        def later():
            v = ""
            try:
                var = str(w.cget("variable"))
                if var:
                    v = f" = {w.getvar(var)!r}"
            except Exception:
                pass
            try:
                st_ = str(w.cget("state"))
                if st_ == "disabled":
                    v += " (кнопка выключена)"
            except Exception:
                pass
            act_log("щелчок" if btn == 1 else "правая", _act_widget(w) + v)
        try:
            w.after_idle(later)
        except Exception:
            later()

    root.bind_all("<ButtonRelease-1>", lambda e: on_click(e, 1), add="+")
    root.bind_all("<ButtonRelease-3>", lambda e: on_click(e, 3), add="+")

    def on_combo(e):
        try:
            act_log("выбор", f"{_act_widget(e.widget)} → «{e.widget.get()}»")
        except Exception:
            pass
    root.bind_class("TCombobox", "<<ComboboxSelected>>", on_combo, add="+")

    def on_leave(e):
        try:
            v_ = e.widget.get()
            try:
                if "сервер" in str(e.widget.winfo_toplevel().title()).lower():
                    v_ = "…" if v_ else ""
            except Exception:
                pass
            act_log("ввод", f"{_act_widget(e.widget)} = «{v_}»")
        except Exception:
            pass
    for cls in ("Entry", "TEntry", "Spinbox", "TSpinbox"):
        root.bind_class(cls, "<FocusOut>", on_leave, add="+")
        root.bind_class(cls, "<Return>", on_leave, add="+")

    KEYS = {"space", "Left", "Right", "Up", "Down", "Return", "Escape", "Delete", "Home", "End", "Prior", "Next"}

    def on_key(e):
        k = e.keysym
        if k in KEYS or k.startswith("F") and k[1:].isdigit() or (e.state & 0x4 and len(k) == 1):
            try:
                foc = _act_widget(e.widget) if not isinstance(e.widget, str) else ""
            except Exception:
                foc = ""
            act_log("клавиша", f"{'Ctrl+' if e.state & 0x4 else ''}{k}  (фокус: {foc})")
    root.bind_all("<KeyPress>", on_key, add="+")

    def on_map(e):
        try:
            if e.widget.winfo_class() in ("Toplevel", "Tk"):
                act_log("окно", f"показано: «{win_name(e.widget)}»")
        except Exception:
            pass

    def on_destroy(e):
        try:
            if e.widget.winfo_class() in ("Toplevel", "Tk"):
                act_log("окно", f"закрыто: «{win_name(e.widget)}»")
        except Exception:
            pass
    root.bind_class("Toplevel", "<Map>", on_map, add="+")
    root.bind_class("Toplevel", "<Destroy>", on_destroy, add="+")
    root.bind_class("Tk", "<Destroy>", on_destroy, add="+")

    def exc_hook(exc, val, tb):
        act_log("ОШИБКА", "".join(traceback.format_exception(exc, val, tb)))
        sys.__excepthook__(exc, val, tb)
    sys.excepthook = exc_hook

    def th_hook(a):
        act_log("ОШИБКА", f"поток {a.thread.name if a.thread else '?'}:\n" +
                "".join(traceback.format_exception(a.exc_type, a.exc_value, a.exc_traceback)))
    threading.excepthook = th_hook


def tk_after_guard():
    import tkinter as tk
    if getattr(tk.Misc, "_adub_after_guard", False):
        return
    destroy_, after_, idle_ = tk.Misc.destroy, tk.Misc.after, tk.Misc.after_idle

    def keep_(self, id_):
        if id_:
            d_ = self.__dict__
            l_ = d_.get("_adub_afters")
            if l_ is None:
                l_ = d_["_adub_afters"] = []
            l_.append(id_)
            if len(l_) >= d_.get("_adub_afters_cap", 64):
                try:
                    live_ = set(self.tk.splitlist(self.tk.call("after", "info")))
                    l_[:] = [i_ for i_ in l_ if i_ in live_]
                except Exception:
                    pass
                d_["_adub_afters_cap"] = max(64, 2 * len(l_))
        return id_

    def after(self, ms, func=None, *args):
        return keep_(self, after_(self, ms, func, *args))

    def after_idle(self, func, *args):
        return keep_(self, idle_(self, func, *args))

    def destroy(self):
        l_ = self.__dict__.pop("_adub_afters", None)
        if l_:
            for id_ in l_:
                try:
                    self.tk.call("after", "cancel", id_)
                except Exception:
                    pass
        destroy_(self)
    tk.Misc.destroy, tk.Misc.after, tk.Misc.after_idle = destroy, after, after_idle
    tk.Misc._adub_after_guard = True


def install_error_log(root, name="окно"):
    import traceback

    tk_after_guard()
    install_action_log(root, name)

    def report(exc, val, tb):
        txt = "".join(traceback.format_exception(exc, val, tb))
        act_log("ОШИБКА", txt)
        try:
            d = os.path.join(os.path.dirname(HERE) if os.path.basename(HERE) == "app" else HERE, "logs")
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, f"сбой_{name}.txt"), "a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} — {version_line()}; {version_env()}\n" + txt + "\n")
        except Exception:
            pass
        try:
            from tkinter import messagebox
            messagebox.showerror(f"{APP} — ошибка", txt[-2500:], parent=root)
        except Exception:
            pass
    root.report_callback_exception = report


SAMPLE_MARK = ".atmosdub_sample"


def is_sample_dir(d):
    return bool(d) and (os.path.basename(os.path.normpath(d)) == "AtmosDub_sample" or
                        os.path.isfile(os.path.join(d, SAMPLE_MARK)))


def sample_dir_name(out):
    import re as _re
    stem = os.path.splitext(os.path.basename(out))[0].strip()
    if len(stem) <= 80:
        return stem
    m = _re.search(r"\s*(\[sample [^\]]*\](?:\s*AtmosDub\d+(?:\.\d+)+)?|AtmosDub\d+(?:\.\d+)+)\s*$", stem)
    tag = m.group(1) if m else ""
    head = (stem[:m.start()] if m else stem)[:80 - len(tag) - (1 if tag else 0)].rstrip(" .-–—[(")
    return (head + " " + tag).strip() if tag else head


def sample_file_path(out):
    d = os.path.dirname(out)
    name = sample_dir_name(out)
    if os.path.basename(os.path.normpath(d)) == name:
        return out
    return os.path.join(d, name, os.path.basename(out))


def sample_dir_of(out):
    return os.path.dirname(sample_file_path(out))
