# -*- coding: utf-8 -*-


DME_PRESET_B64 = "eNrtWW1P4zgQ/itRPi+rvsGy+42+HZUKVE2Xu68mmTQWThw5Dru9Ff/9xk5aSkli5+jpDl0lBKR9ZmxPZh4/Hv9yZ0maS/fbL3fE45gnCyJIDBJEpj6bJD4PaLJebVJQz8SX9An/kyKHT+4TYTk+uB4iGJxR5cmB0sR9fv7kjjl72FzJmGtvowj8xwf+s9aTekCrKWWwIDKqH9FVKDXRJZENE+sNFPAuDDOQ9ahO59v2R8FHw1ktNiQsUzP0SJwyw+CDy45yqDxGJEmADUkGgVUctsPMyYbnr2auv3kZ48vnrg4FFzFpwv1OnsC54Ql398I7bzDYxy0tcSNL3Hw6sUV6tlO0Bc6tkUszsioBK3Bv868CVJ1Rb4CIvKcB8FZpVFVPVet5k0V/q+jc7RxXgviPs6AZOeIB+CbQ+H7KyNq4zvH9QvAQF2v2N2RIdymR9MGE1gVcQY1eLgTPk2AlaHzebQjtVS512V0DXUfSGj7iiYRENjPvb5CAIEyviRLG1znM0IwxukYeBhPReimAH60iAVnEWX0Yuudt+FZvGuBJIuxJt7CZJIHJovvGQrHrGoLh5nsGwpgjKxqDIuKG3YznwgdHIlCNoMZaCEghCTxMraaodhB6ldoivydUZvXT0OHO1OgzBOLLNQR0SkUmnVBZOTx0FIgnmjCKSBVZqzfkMV1TiVnThkMm8QMEAQSrbVjQ4Kb8W5PJ+D6cQhPsx3LfQY3hQW5MF54HDHzJRYORyj21ZU4nc/5jQbIMWU9Cg8VuLy8Ludylv3bGsBYAiwizxItoKFu76AfDK4nFmxP9Dozm401CYuovVR6rsheclUSmbOc0aQoWLjN25opaVKyWU0uoFmc/kpj+vEvVLHV2zOVSjpB0msLmnvXVQAq6XbYZzJfc1i9Crf1iXYYgBAQeugZeLqjBrMDtr/6QXw8MzguBNSaSNO/Ng8FlScIJbqMNHm+AZLnQpaCLcbtYQzHdcunMkoD6OItAq4pcpltt2K8q4+pcQ7CFFIjTgb1LBBtd7g4DJfcsWJ7dJQxT+wYCStqp4lOJn0r8g5R4EXnClDaZJfgLq3c2vs1xN20IVOd45ABtyAH+O+QwZPmSbFrxgvkNdrvnvRdBZAjqApU6ERuH5AHVivzEOyfeOSLvYFvAfZ9kmPxh5IV3y4yPovv3GO+hb884KySS63Gb5qS5pfl6tIaepm1P6QhNzWLHuQsnDGKslvpzZ7dnZI268+c+WcxhTfwN9jIiLrAZvG22UEblpjnCL/3SS7sA77pcpyboR2+Cvj/v3rVdvqTeRbv+6inz/kdZ0qZXXw7Q+0jpdMxXtV2/cUlb9XSMt1vhYQwhyZm8S4wdcetXq7RtTP+EqlNH9fGkQui9XsZZvziJ0ixlZDMJQ9AwlKIZ7tk6OQtBVGbpToVUu0Mdp9vWaOse7KrVBqVuVe1jrXIcPYCT7o3vHnCk0dHlmV/A69z0rNxc1LixVKiv/ZbK+x9TpP3PX79cHKjSmKWmK+2dKJ3F2dVocOSzb+/8Ql1PjAY2BX5L9MfbszIquIoaPLCZxTFeMuA3TrYr5jnWYE7WJi6Z6WsLdXMlnop7iZo1DIwEcdhHsD7e4g2jXBDMMGuLax7DKgIihf0hesGFJHjneJ22NvHSR2F/At9vDw/atIcH/04H6Pn5L1BvvrA="
DME_FLAGS = ["--force-renderer-accessibility", "--disable-features=CalculateNativeWinOcclusion",
             "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding"]


DME_EXE = "Dolby Media Encoder.exe"


def _dme_registry():
    out = []
    if not IS_WIN:
        return out
    try:
        import winreg
    except Exception:
        return out
    keys = [(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall")]
    for hive, path in keys:
        try:
            root_ = winreg.OpenKey(hive, path)
        except OSError:
            continue
        for i in range(4096):
            try:
                sub = winreg.EnumKey(root_, i)
            except OSError:
                break
            try:
                k = winreg.OpenKey(root_, sub)
                name = str(winreg.QueryValueEx(k, "DisplayName")[0])
            except OSError:
                continue
            if "dolby media encoder" not in name.lower():
                continue
            ver = None
            try:
                ver = str(winreg.QueryValueEx(k, "DisplayVersion")[0])
            except OSError:
                pass
            for val in ("InstallLocation", "DisplayIcon"):
                try:
                    v = str(winreg.QueryValueEx(k, val)[0]).strip().strip('"').split(",")[0]
                except OSError:
                    continue
                if v.lower().endswith(".exe"):
                    v = os.path.dirname(v)
                if v:
                    out.append((os.path.join(v, DME_EXE), ver))
    return out


def dme_candidates():
    c = []
    try:
        man = (load_settings().get("tools") or {}).get("dme")
        if man:
            c.append(man)
    except Exception:
        pass
    c += [os.path.join(TOOLS, "DME_slim", DME_EXE), os.path.join(TOOLS, "Dolby Media Encoder", DME_EXE)]
    c += [p for p, v in _dme_registry()]
    if not IS_WIN:
        c += _dme_wine_candidates()
    bases = []
    for env in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)"):
        if os.environ.get(env):
            bases.append(os.environ[env])
    drives = []
    if IS_WIN:
        import string
        drives = [f"{d}:\\" for d in string.ascii_uppercase if os.path.isdir(f"{d}:\\")]
        for d in drives:
            bases += [os.path.join(d, "Program Files"), os.path.join(d, "Program Files (x86)"), d]
    seen = set()
    for b in bases:
        if b.lower() in seen or not os.path.isdir(b):
            continue
        seen.add(b.lower())
        c.append(os.path.join(b, "Dolby Media Encoder", DME_EXE))
        for sub in ("Dolby", "Dolby Laboratories"):
            d_ = os.path.join(b, sub)
            if os.path.isdir(d_):
                try:
                    for x in os.listdir(d_):
                        if "media encoder" in x.lower():
                            c.append(os.path.join(d_, x, DME_EXE))
                except Exception:
                    pass
        try:
            for x in os.listdir(b):
                if x.lower().startswith("dolby media encoder"):
                    c.append(os.path.join(b, x, DME_EXE))
        except Exception:
            pass
    return c


KBD_SECS = 60


def kbd_notice(q, runner, secs=KBD_SECS):
    if q is None:
        return
    ev, res = threading.Event(), {}
    q.put(("kbd", secs, ev, res))
    while not ev.wait(0.3):
        runner.check()


def kbd_done(q):
    if q is not None:
        q.put(("kbd_done",))


def find_dme():
    for p in dme_candidates():
        if p and os.path.isfile(p):
            return p
    return None


def dme_version(path):
    if not path:
        return None
    for p, v in _dme_registry():
        if v and os.path.normcase(os.path.dirname(p)) == os.path.normcase(os.path.dirname(path)):
            return v
    if IS_WIN:
        try:
            import ctypes
            ver = ctypes.windll.version
            n = ver.GetFileVersionInfoSizeW(path, None)
            if n:
                buf = ctypes.create_string_buffer(n)
                ver.GetFileVersionInfoW(path, 0, n, buf)
                pt, ln = ctypes.c_void_p(), ctypes.c_uint()
                if ver.VerQueryValueW(buf, "\\", ctypes.byref(pt), ctypes.byref(ln)) and ln.value:
                    ms, ls = ctypes.cast(pt, ctypes.POINTER(ctypes.c_uint32))[2:4]
                    return f"{ms >> 16}.{ms & 0xFFFF}.{ls >> 16}"
        except Exception:
            pass
    else:
        return dme_dee_version(path)
    return None


DDP_JOC_RATES = (384, 448, 576, 640, 768, 1024)


def dme_preset(pres, fps, end_tc, path, ddp=None, out=None):
    import base64, zlib
    d = json.loads(zlib.decompress(base64.b64decode(DME_PRESET_B64)).decode())
    p3 = pres.get(3, {})
    t = d["Encoders"]["DolbyTrueHD"]
    t["Checkbox"]["value"] = True
    dn = p3.get("dialnorm")
    dn = int(dn) if dn not in (None, "") else -27
    dn = min(-1, max(-31, dn))
    t["Dialnorm"]["value"] = str(dn)
    el = int(p3.get("elements") or 12)
    allowed = (10, 12, 14, 16)
    t["DolbyAtmos"]["NumberOfElements"]["value"] = min(allowed, key=lambda a: (abs(a - el), -a))
    t["EmbeddedTimecode"]["Mode"]["value"] = "Off"
    t["OptimizeDataRate"]["value"] = False
    for k in ("Channel6", "Channel2"):
        t[k]["Checkbox"]["value"] = False
    fps_s = str(fps)
    d["Input"]["DolbyAtmos"]["FrameRate"]["value"] = fps_s
    t["DolbyAtmos"]["FrameRate"]["value"] = fps_s
    cp = d["CommonParameters"]
    cp["FrameRate"]["value"] = fps_s
    cp["EncodeStart"]["value"] = "00:00:00:00"
    if end_tc:
        cp["EncodeEnd"]["value"] = end_tc
    cp["EncodeEndChangedByUser"]["value"] = False
    for k in ("PrependSilence", "AppendSilence"):
        cp[k]["value"] = 0
    if ddp:
        t["Checkbox"]["value"] = False
        e = d["Encoders"]["DolbyDigitalPlusOnlineMedia"]
        e["Checkbox"]["value"] = True
        r_ = int(ddp.get("rate") or 768)
        e["DataRate"].update(active=True, value=min(DDP_JOC_RATES, key=lambda a: (abs(a - r_), -a)))
        e["Dialnorm"].update(active=True, value=str(dn))
        for k_ in ("ec3Checkbox",):
            e["Output"][k_].update(active=True, value=True)
        e["Output"]["ec3Path"].update(active=True, value=out or "")
        ddp["rate"] = e["DataRate"]["value"]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1)
    return dn, t["DolbyAtmos"]["NumberOfElements"]["value"]


DME_CH_KEYS = {"5.1": ["L", "R", "C", "LFE", "LS", "RS"], "7.1": ["L", "R", "C", "LFE", "LS", "RS", "LRS", "RRS"]}


def dme_preset_ch(ch, fps, end_tc, path):
    import base64, zlib
    d = json.loads(zlib.decompress(base64.b64decode(DME_PRESET_B64)).decode())
    lay = ch["layout"]
    inp = d["Input"]
    inp["DolbyAtmos"]["Checkbox"]["value"] = False
    cb = inp["ChannelBased"]
    cb["Checkbox"].update(active=True, value=True)
    cb["Layout"].update(active=True, value=lay)
    cb["Format"].update(active=True, value="Wave Mono")
    for k in ("L", "R", "C", "LFE", "LS", "RS", "LRS", "RRS"):
        on = k in DME_CH_KEYS[lay]
        cb["FilePath" + k].update(active=on, value=ch["files"].get(k, "") if on else "")
    cb["FrameRate"].update(active=True, value=str(fps))
    cb["Offset"].update(active=True, value="00:00:00:00")
    cb["SampleRate"].update(active=True, value="48000")
    t = d["Encoders"]["DolbyTrueHD"]
    t["Checkbox"]["value"] = True
    t["DolbyAtmos"]["Checkbox"]["value"] = False
    t["Channel8"]["Checkbox"].update(active=True, value=(lay == "7.1"))
    t["Channel6"]["Checkbox"].update(active=True, value=True)
    t["Channel2"]["Checkbox"]["value"] = False
    sel = t.get("DisplayEffectivePresentationSelection") or {}
    if lay == "7.1" and "Channel8" in sel:
        sel["Channel8"]["value"] = "Independent"
    elif "Channel6" in sel:
        sel["Channel6"]["value"] = "Independent"
    dn = ch.get("dialnorm")
    dn = min(-1, max(-31, int(dn))) if dn not in (None, "") else -31
    t["Dialnorm"]["value"] = str(dn)
    t["EmbeddedTimecode"]["Mode"]["value"] = "Off"
    t["OptimizeDataRate"]["value"] = False
    cp = d["CommonParameters"]
    cp["FrameRate"]["value"] = str(fps)
    cp["EncodeStart"]["value"] = "00:00:00:00"
    if end_tc:
        cp["EncodeEnd"]["value"] = end_tc
    cp["EncodeEndChangedByUser"]["value"] = bool(end_tc)
    for k in ("PrependSilence", "AppendSilence"):
        cp[k]["value"] = 0
    with open(path, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1)
    return dn


def dme_dump_controls(win, auto, log):
    try:
        seen = []
        for c, d in auto.WalkControl(win, maxDepth=40):
            if c.ControlTypeName in ("EditControl", "CheckBoxControl", "RadioButtonControl", "ComboBoxControl",
                                     "ButtonControl", "TabItemControl"):
                seen.append(f"{c.ControlTypeName[:-7]}:{c.AutomationId or '-'}:{(c.Name or '')[:30]}")
        log("  DME, элементы окна: " + " | ".join(seen[:120]))
    except Exception as ex:
        log(f"  DME: элементы окна не прочитать: {ex}")


def dme_hide_window(h, auto):
    import ctypes
    u32 = ctypes.windll.user32
    GWL_EXSTYLE = -20
    LAYERED, TRANSPARENT, TOOL, APP_ = 0x00080000, 0x00000020, 0x00000080, 0x00040000
    if u32.IsZoomed(h) or u32.IsIconic(h):
        u32.ShowWindow(h, 4)
    ex = u32.GetWindowLongW(h, GWL_EXSTYLE)
    u32.SetWindowLongW(h, GWL_EXSTYLE, ((ex | LAYERED | TRANSPARENT | TOOL) & ~APP_))
    u32.SetLayeredWindowAttributes(h, 0, 0, 2)
    u32.SetWindowPos(h, 0, -4000, 50, 1600, 1000, 0x0004 | 0x0010 | 0x0020)


DME_STATE = {"show": False, "pct": None, "shown": False}


def dme_show_window(h):
    import ctypes
    u32 = ctypes.windll.user32
    ex = u32.GetWindowLongW(h, -20)
    u32.SetWindowLongW(h, -20, (ex & ~(0x00080000 | 0x00000020 | 0x00000080)) | 0x00040000)
    u32.SetWindowPos(h, 0, 120, 80, 1400, 900, 0x0004 | 0x0020)
    u32.ShowWindow(h, 1)


def dme_read_progress(win, auto):
    bars, texts = [], []
    for c, d in auto.WalkControl(win, maxDepth=60):
        try:
            tn = c.ControlTypeName
            if tn == "ProgressBarControl":
                v = None
                try:
                    rv = c.GetRangeValuePattern()
                    mx, mn = float(rv.Maximum or 100), float(rv.Minimum or 0)
                    if mx > mn:
                        v = (float(rv.Value) - mn) / (mx - mn) * 100
                except Exception:
                    v = None
                if v is None:
                    try:
                        m = re.search(r"(\d{1,3}(?:[.,]\d+)?)", c.GetValuePattern().Value or "")
                        v = float(m.group(1).replace(",", ".")) if m else None
                    except Exception:
                        v = None
                if v is None:
                    m = re.search(r"(\d{1,3}(?:[.,]\d+)?)\s*%", c.Name or "")
                    v = float(m.group(1).replace(",", ".")) if m else None
                if v is not None and 0 <= v <= 100:
                    bars.append(v)
            elif tn in ("TextControl", "TextBlockControl", "CustomControl", "GroupControl", "ListItemControl"):
                nm = c.Name or ""
                if len(nm) <= 60:
                    m = re.search(r"(\d{1,3}(?:[.,]\d+)?)\s*%", nm)
                    if m:
                        v = float(m.group(1).replace(",", "."))
                        if 0 <= v <= 100:
                            texts.append(v)
        except Exception:
            pass
    if bars:
        return max(bars)
    mid = [v for v in texts if 0 < v < 100]
    return max(mid) if mid else None


def dme_estimate(path, expected):
    try:
        if expected and expected > 0 and os.path.exists(path):
            return min(0.99, os.path.getsize(path) / float(expected))
    except Exception:
        pass
    return None


DME_SPEED_DEFAULT = 0.55


def dme_speed():
    try:
        v = float(load_settings().get("dme_speed") or 0)
        return v if 0.05 < v < 20 else DME_SPEED_DEFAULT
    except Exception:
        return DME_SPEED_DEFAULT


def dme_learn_speed(elapsed, dur):
    try:
        if dur and dur > 20 and elapsed > 5:
            s = load_settings()
            old = float(s.get("dme_speed") or 0)
            new = elapsed / dur
            s["dme_speed"] = round(new if not old else old * 0.5 + new * 0.5, 3)
            save_settings(s)
    except Exception:
        pass


def dme_frac(path, expected, t0=None, dur=None):
    pct = DME_STATE.get("pct")
    if pct is not None and 0 < pct < 100 and time.time() - DME_STATE.get("pct_t", 0) < 120:
        return pct / 100, f"кодирует DME: {pct:.0f} %"
    f_ = dme_estimate(path, expected) if path else None
    if f_ is not None and f_ > 0.02:
        return f_, f"кодирует DME: ≈{f_ * 100:.0f} % (по размеру файла {fmt_size(os.path.getsize(path))})"
    if t0 and dur:
        el = time.time() - t0
        tot = max(10.0, dur * dme_speed())
        f_ = min(0.97, el / tot)
        left = max(0.0, tot - el)
        if left > 1:
            return f_, f"кодирует DME: ≈{f_ * 100:.0f} %, осталось ≈{fmt_dur_short(left)}"
        return f_, "кодирует DME: почти готово"
    return None, "кодирует DME"


def dme_kill():
    if not IS_WIN:
        return
    subprocess.run([win_exe("powershell"), "-NoProfile", "-Command",
                    "Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -like '*Dolby Media Encoder*' "
                    "-or $_.ExecutablePath -like '*DME_slim*' } | ForEach-Object { Stop-Process -Id $_.ProcessId "
                    "-Force -ErrorAction SilentlyContinue }"], creationflags=NOWIN,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


_BOOSTED, _BOOSTED_N = set(), set()


def dme_boost(log=lambda *a: None):
    if not IS_WIN:
        return 0
    try:
        import ctypes
        from ctypes import wintypes
        r = subprocess.run([win_exe("tasklist"), "/FO", "CSV", "/NH"], stdout=subprocess.PIPE, creationflags=NOWIN)
        pids = []
        for ln in r.stdout.decode("cp866", "replace").splitlines():
            parts = [x.strip('"') for x in ln.split('","')]
            if len(parts) > 1 and (parts[0].lower().startswith("dee_") or "dolby media encoder" in parts[0].lower()):
                try:
                    pids.append((parts[0], int(parts[1])))
                except ValueError:
                    pass
        k32 = ctypes.windll.kernel32

        class PPT(ctypes.Structure):
            _fields_ = [("Version", wintypes.ULONG), ("ControlMask", wintypes.ULONG), ("StateMask", wintypes.ULONG)]
        n = 0
        for name, pid in pids:
            if pid in _BOOSTED:
                continue
            h = k32.OpenProcess(0x0200 | 0x1000, False, pid)
            if not h:
                continue
            try:
                k32.SetPriorityClass(h, 0x8000)
                st = PPT(1, 1, 0)
                k32.SetProcessInformation(h, 4, ctypes.byref(st), ctypes.sizeof(st))
                _BOOSTED.add(pid)
                n += 1
                if name not in _BOOSTED_N:
                    _BOOSTED_N.add(name)
                    log(f"  DME: {name} — без энергосбережения, приоритет выше обычного")
            finally:
                k32.CloseHandle(h)
        return n
    except Exception:
        return 0


def dee_running():
    try:
        r = subprocess.run([win_exe("tasklist"), "/FO", "CSV", "/NH"], stdout=subprocess.PIPE, creationflags=NOWIN)
        return any(ln.lower().lstrip('"').startswith("dee_") for ln in r.stdout.decode("cp866", "replace").splitlines())
    except Exception:
        return False


def dme_why_not_started(win, auto, log):
    import json as _j, glob as _g
    try:
        bad = []
        for c, d in auto.WalkControl(win, maxDepth=60):
            n_ = (c.Name or "").strip()
            if n_ and any(w in n_.lower() for w in ("error", "fail", "utf", "licen", "invalid", "not supported",
                                                    "cannot", "unable", "denied")):
                if n_ not in bad:
                    bad.append(n_)
        if bad:
            log("  DME в окне: " + " | ".join(bad)[:500])
    except Exception:
        pass
    try:
        cfg = _j.load(open(dme_config_path(), encoding="utf-8"))
        wd = cfg.get("work_dir") or ""
        last = dme_job_log()
        if last:
            tail = _read_tail_lines(last, 3000)
            errs = [ln.strip() for ln in tail if any(w in ln.lower() for w in ("error", "fail", "utf", "licen",
                                                                                  "invalid", "warning"))]
            log("  Журнал кодировщика DME (последнее): " + (" | ".join(errs[-6:]) or " | ".join(tail[-4:]))[:700])
        else:
            log(f"  Журнала кодировщика DME нет в {wd} — задание до кодировщика не дошло")
        log(f"  Настройки DME: work_dir = {wd}")
    except Exception as ex:
        log(f"  (журнал DME не прочитать: {ex})")


def _is_ascii(p):
    try:
        p.encode("ascii")
        return True
    except Exception:
        return False


def _free_bytes(p_):
    import shutil
    d = os.path.abspath(p_)
    while d and not os.path.exists(d):
        nd = os.path.dirname(d)
        if nd == d:
            break
        d = nd
    try:
        return shutil.disk_usage(d).free
    except Exception:
        return None


def _drive_of(p_):
    return (os.path.splitdrive(os.path.abspath(p_))[0] or os.path.abspath(p_)).upper()


def _fixed_drives():
    out = []
    if not IS_WIN:
        return out
    try:
        import ctypes, string
        mask = ctypes.windll.kernel32.GetLogicalDrives()
        for i, L in enumerate(string.ascii_uppercase):
            if mask & (1 << i) and ctypes.windll.kernel32.GetDriveTypeW(f"{L}:\\") == 3:
                out.append(f"{L}:")
    except Exception:
        pass
    return out


def dme_temp_dir(near, need=0, taken=None):
    import shutil
    if not IS_WIN:
        base = near if os.path.isdir(near) else os.path.dirname(os.path.abspath(near))
        return dee_temp_dir(base)
    need = need or DME_STATE.get("tmp_need") or 0
    taken = (DME_STATE.get("tmp_taken") if taken is None else taken) or {}
    sysd = os.environ.get("SystemDrive") or "C:"
    drv = os.path.splitdrive(os.path.abspath(near))[0] or sysd
    cands = [drv + "\\AtmosDub_temp", sysd + "\\AtmosDub_temp", sysd + "\\Users\\Public\\AtmosDub_temp"]
    if need:
        for d_ in _fixed_drives():
            if d_ + "\\AtmosDub_temp" not in cands:
                cands.append(d_ + "\\AtmosDub_temp")

    def prep(c):
        try:
            for sub in ("tmp", "dme_work"):
                shutil.rmtree(os.path.join(c, sub), ignore_errors=True)
                os.makedirs(os.path.join(c, sub), exist_ok=True)
            t_ = os.path.join(c, "tmp", "test.tmp")
            with open(t_, "w") as fh:
                fh.write("x")
            os.remove(t_)
            return True
        except Exception:
            return False

    first = None
    for c in cands:
        if not _is_ascii(c):
            continue
        f_ = _free_bytes(c)
        if f_ is not None:
            f_ -= taken.get(_drive_of(c), 0)
        if need and f_ is not None and f_ < need:
            if first is None:
                first = c
            continue
        if prep(c):
            return c
    if first and prep(first):
        return first
    return None


def dme_space_need(kind, expected, dur, master=None):
    dur = dur or 0
    a_sz = 0
    for f_ in ((master + ".audio") if master else None, master):
        try:
            if f_ and os.path.isfile(f_):
                a_sz = max(a_sz, os.path.getsize(f_))
        except Exception:
            pass
    if kind == "ddp":
        out = expected or dur * 1_000_000 / 8
        return int(max(out * 2, a_sz * 1.0) + 2 ** 30), int(out * 1.1)
    out = expected or dur * 600_000
    return int(max(out * 1.2 + dur * 65_000, a_sz * 2.0) + 3 * 2 ** 30), int(out * 1.1)


def dme_space_wait(master, out, kind, expected, dur, log, step, runner, near=None):
    need_tmp, need_out = dme_space_need(kind, expected, dur, master)
    DME_STATE["tmp_need"] = need_tmp
    told = False
    while True:
        root = dme_temp_dir(near or master, need_tmp) or os.path.dirname(os.path.abspath(out))
        free_t, free_o = _free_bytes(root), _free_bytes(out)
        if free_t is None or free_o is None:
            return root
        same = _drive_of(root) == _drive_of(out)
        if same:
            lack = [(_drive_of(out), need_tmp + need_out - free_t)]
        else:
            lack = [(_drive_of(root), need_tmp - free_t), (_drive_of(out), need_out - free_o)]
        lack = [(d_, n_) for d_, n_ in lack if n_ > 0]
        if not lack:
            if told:
                log("  Места достаточно — запуск DME")
            log(f"  Место для DME: временные файлы ≈ {fmt_size(need_tmp)} в {root} (свободно {fmt_size(free_t)}), "
                f"готовая дорожка ≈ {fmt_size(need_out)}" +
                ("" if same else f" (свободно {fmt_size(free_o)})"))
            return root
        txt = "; ".join(f"на {d_} освободите ещё ≈ {fmt_size(n_ + 2 ** 30)}" for d_, n_ in lack)
        if not told:
            told = True
            log(f"  ! Мало места для Dolby Media Encoder: нужно ≈ {fmt_size(need_tmp)} временным файлам DME "
                f"и ≈ {fmt_size(need_out)} готовой дорожке — {txt}. Программа ждёт: освободите место, "
                "DME запустится сам")
        step("dme", "wait", "мало места на диске: " + txt)
        for _ in range(10):
            runner.check()
            time.sleep(1)


def _dme_log_dirs():
    import json as _j
    dirs = []
    try:
        cfg = _j.load(open(dme_config_path(), encoding="utf-8"))
    except Exception:
        cfg = {}
    for d_ in (cfg.get("system_logs_dir"), cfg.get("work_dir"),
               os.path.join(os.environ.get("APPDATA", ""), "Dolby Media Encoder")):
        if d_ and d_ not in dirs:
            dirs.append(d_)
    return dirs


def dme_job_log(since=0):
    import glob as _g
    logs = []
    for d_ in _dme_log_dirs():
        logs += _g.glob(os.path.join(_g.escape(d_), "dme_server_logs", "*", "*", "dee_server_job_*_log"))
    logs = [f for f in logs if os.path.exists(f) and os.path.getmtime(f) >= since]
    return max(logs, key=os.path.getmtime) if logs else None


def _read_tail_lines(path, n=12000):
    with open(path, "rb") as fh:
        fh.seek(0, 2)
        fh.seek(max(0, fh.tell() - n))
        raw = fh.read()
    out = []
    for b in raw.replace(b"\r", b"\n").split(b"\n"):
        try:
            s = b.decode("utf-8")
        except UnicodeDecodeError:
            s = b.decode("cp1251", "replace")
        s = re.sub(r"\[[=> ]*\]\s*\d+\s*%", "", s).strip()
        if s:
            out.append(s)
    return out


def dme_job_failed(since):
    try:
        lg = dme_job_log(since)
        if not lg:
            return None
        lines = _read_tail_lines(lg)
        m = next((re.search(r"Exit code:\s*(-?\d+)", ln) for ln in reversed(lines) if "Exit code" in ln), None)
        if not m or m.group(1) == "0":
            return None
        errs = []
        for ln in lines:
            if ("ERROR" in ln or "ошиб" in ln.lower() or "мест" in ln.lower()) and ln not in errs \
               and not ln.startswith("----"):
                errs.append(re.sub(r"^\[[\d\- :.]+\]\s*", "", ln))
        low = " ".join(errs).lower()
        raw = " | ".join(errs[-4:])[:600]
        if any(w in low for w in ("write error", "недостаточно места", "not enough space", "disk full",
                                  "no space")):
            m2 = re.search(r"\b([A-Za-z]):\\[^:]*: Write error", " ".join(errs))
            where = "диске " + m2.group(1).upper() + ":" if m2 else "диске"
            return (f"Dolby Media Encoder остановился: закончилось место на {where} (его временные файлы). "
                    f"Освободите место и нажмите «Продолжить» — сделанное не повторяется, DME начнёт заново.\n"
                    f"Журнал DME: {raw}")
        if "licen" in low:
            return f"Dolby Media Encoder остановился: проблема с лицензией.\nЖурнал DME: {raw}"
        return f"Dolby Media Encoder остановился с ошибкой (код {m.group(1)}).\nЖурнал DME: {raw}"
    except Exception:
        return None


def dme_config_path():
    return os.path.join(os.environ.get("APPDATA", ""), "Dolby Media Encoder", "config.json")


def dme_fix_config(root, log):
    import json as _j, shutil
    cp = dme_config_path()
    if not root or not os.path.exists(cp):
        return False
    try:
        cfg = _j.load(open(cp, encoding="utf-8"))
    except Exception as ex:
        log(f"  ! Настройки DME не прочитать ({ex}) — оставляю как есть")
        return False
    new = dict(cfg)
    new["work_dir"] = os.path.join(root, "dme_work")
    if not _is_ascii(str(cfg.get("system_logs_dir", ""))):
        os.makedirs(os.path.join(root, "logs"), exist_ok=True)
        new["system_logs_dir"] = os.path.join(root, "logs")
    lic = str(cfg.get("license_file", ""))
    if lic and not _is_ascii(lic) and os.path.exists(lic):
        dst = os.path.join(root, "license.lic")
        shutil.copyfile(lic, dst)
        new["license_file"] = dst
    if new == cfg:
        return False
    bak = cp + ".atmosdub.bak"
    if not os.path.exists(bak):
        shutil.copyfile(cp, bak)
    with open(cp, "w", encoding="utf-8") as fh:
        _j.dump(new, fh, ensure_ascii=False, indent=4)
    log(f"  Настройки DME: временная папка → {new['work_dir']}" +
        (" (было с не латинскими буквами)" if not _is_ascii(str(cfg.get("work_dir", ""))) else ""))
    return True


def dme_auto(master, out, pres, log, runner, hide=True, ch=None, ddp=None):
    try:
        return _dme_auto_once(master, out, pres, log, runner, hide, ch, ddp)
    except RuntimeError as ex:
        if "UTF" not in str(ex):
            raise
        root = dme_temp_dir(master)
        if not dme_fix_config(root, log):
            raise
        log("  Перезапуск DME с исправленной временной папкой…")
        dme_kill()
        time.sleep(2)
        return _dme_auto_once(master, out, pres, log, runner, hide, ch, ddp)


def _dme_auto_once(master, out, pres, log, runner, hide=True, ch=None, ddp=None):
    import uiautomation as auto
    import ctypes
    auto.SetGlobalSearchTimeout(5)
    master, out = os.path.normpath(os.path.abspath(master)), os.path.normpath(os.path.abspath(out))
    exe = find_dme()
    if not exe:
        raise RuntimeError("Dolby Media Encoder не найден (tools\\DME_slim или Program Files)")
    if ch is None:
        text = open(master, encoding="utf-8").read()
        m = re.search(r"^\s*fps:\s*([\d.]+)", text, re.M)
        fps = m.group(1) if m else "24"
    else:
        fps = "24"
    if fps.endswith(".0"):
        fps = fps[:-2]

    def find_win():
        for w in auto.GetRootControl().GetChildren():
            try:
                if w.ClassName == "Chrome_WidgetWin_1" and "dolby media encoder" in (w.Name or "").lower():
                    return w
            except Exception:
                pass
        return None

    dme_kill()
    time.sleep(2)
    si = None
    if IS_WIN and hide:
        si = subprocess.STARTUPINFO()
        si.dwFlags |= 1
        si.wShowWindow = 7
    env = dict(os.environ)
    root_ = dme_temp_dir(master)
    if root_:
        tmp_ = os.path.join(root_, "tmp")
        env.update(TEMP=tmp_, TMP=tmp_)
        log(f"  Временная папка DME: {root_}")
        dme_fix_config(root_, log)
    elif not _is_ascii(os.environ.get("TEMP", "")):
        log("  ! В пути к временной папке Windows есть не латинские буквы, а свою создать не удалось — "
            "DME может отказаться работать")
    for p_, what in ((master, "мастера"), (out, "готовой дорожки")):
        if not _is_ascii(p_):
            log(f"  ! В пути {what} есть не латинские буквы — если DME откажется, выберите рабочую папку "
                f"с путём латиницей: {p_}")
    subprocess.Popen([exe] + DME_FLAGS, cwd=os.path.dirname(exe), stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, creationflags=NOWIN, startupinfo=si, env=env)
    log(f"  Запущен DME: {exe}")
    win = None
    t0 = time.time()
    while time.time() - t0 < 90 and not win:
        runner.check()
        time.sleep(1)
        win = find_win()
    if not win:
        raise RuntimeError("окно DME не появилось")
    u32 = ctypes.windll.user32
    h = win.NativeWindowHandle
    if hide:
        dme_hide_window(h, auto)
        DME_STATE.update(show=False, pct=None, shown=False)
        def keeper():
            from ctypes import wintypes
            rc = wintypes.RECT()
            last_pct = 0.0
            with auto.UIAutomationInitializerInThread():
                w_ = auto.ControlFromHandle(h)
                while u32.IsWindow(h):
                    try:
                        if DME_STATE["show"]:
                            if not DME_STATE["shown"]:
                                dme_show_window(h); DME_STATE["shown"] = True
                        else:
                            DME_STATE["shown"] = False
                            u32.GetWindowRect(h, ctypes.byref(rc))
                            ex = u32.GetWindowLongW(h, -20)
                            if rc.left > -3000 or not (ex & 0x00080000) or u32.IsZoomed(h):
                                dme_hide_window(h, auto)
                        if time.time() - last_pct > 3:
                            last_pct = time.time()
                            v = dme_read_progress(w_, auto)
                            if v is not None:
                                if v != DME_STATE.get("pct"):
                                    DME_STATE["pct_t"] = time.time()
                                DME_STATE["pct"] = v
                    except Exception:
                        pass
                    time.sleep(0.25)
        threading.Thread(target=keeper, daemon=True).start()

    def ctl(kind, wait=8, **kw):
        c = getattr(win, kind)(searchDepth=40, **kw)
        return c if c.Exists(wait) else None

    try:
        old_clip = auto.GetClipboardText()
    except Exception:
        old_clip = None

    def front(hw):
        for _ in range(5):
            if u32.GetForegroundWindow() == hw:
                return True
            u32.keybd_event(0x12, 0, 0, 0)
            u32.keybd_event(0x12, 0, 2, 0)
            fg = u32.GetForegroundWindow()
            t1 = u32.GetWindowThreadProcessId(fg, None)
            t2 = u32.GetWindowThreadProcessId(hw, None)
            me = ctypes.windll.kernel32.GetCurrentThreadId()
            for t in {t1, t2}:
                if t and t != me:
                    u32.AttachThreadInput(me, t, True)
            u32.BringWindowToTop(hw)
            u32.SetForegroundWindow(hw)
            u32.SetFocus(hw)
            for t in {t1, t2}:
                if t and t != me:
                    u32.AttachThreadInput(me, t, False)
            time.sleep(0.3)
        return u32.GetForegroundWindow() == hw

    def value_of(edit):
        try:
            return edit.GetValuePattern().Value or ""
        except Exception:
            return ""

    def paste(edit, value):
        for attempt in range(4):
            front(h)
            edit.SetFocus(); time.sleep(0.2)
            auto.SetClipboardText(value)
            auto.SendKeys("{Ctrl}a", waitTime=0.1)
            auto.SendKeys("{Ctrl}v", waitTime=0.3)
            auto.SendKeys("{Enter}", waitTime=0.5)
            v = value_of(edit).replace("/", "\\").lower()
            want = value.replace("/", "\\").lower()
            if v and (want in v or v.startswith(os.path.splitext(want)[0][:-3])):
                return
            time.sleep(1)
        raise RuntimeError(f"DME: не удалось вписать путь в поле (там: {value_of(edit)[:80]!r})")

    def check(cb):
        try:
            if cb.GetTogglePattern().ToggleState != 1:
                cb.GetTogglePattern().Toggle(); time.sleep(0.8)
        except Exception:
            pass

    def dismiss_ok():
        ow = win.ButtonControl(searchDepth=40, Name="Overwrite")
        if ow.Exists(0.3):
            log("  DME: такое задание уже было в очереди (от прошлой попытки) — перезаписываю (Overwrite)")
            try:
                ow.GetInvokePattern().Invoke()
            except Exception:
                try:
                    ow.Click(simulateMove=False)
                except Exception:
                    pass
            time.sleep(0.5)
            return True
        b = win.ButtonControl(searchDepth=40, Name="OK")
        if b.Exists(1):
            txt = []
            try:
                txt = [c.Name for c, d in auto.WalkControl(b.GetParentControl().GetParentControl(), maxDepth=4)
                       if c.ControlTypeName == "TextControl" and c.Name]
                log("  DME сообщает: " + " | ".join(txt)[:300])
            except Exception:
                pass
            try:
                b.GetInvokePattern().Invoke()
            except Exception:
                pass
            time.sleep(0.5)
            if any("utf characters" in (t_ or "").lower() for t_ in txt):
                raise RuntimeError("DME: UTF characters in temporary directory — в пути временной папки DME есть "
                                   "не латинские (русские) буквы.")
            return True
        return False

    try:
        time.sleep(6)
        preset = os.path.join(os.path.dirname(out), "dme_preset.json")
        if ch is None:
            inp = ctl("EditControl", 30, AutomationId="dolby-atmos__input")
            if not inp:
                raise RuntimeError("DME: не найдено поле входа (интерфейс не загрузился)")
            paste(inp, master)
            cb = None
            t0 = time.time()
            while time.time() - t0 < 120:
                runner.check()
                dismiss_ok()
                cb = ctl("CheckBoxControl", 2, AutomationId="dolby-true-hd__checkbox")
                if cb and cb.IsEnabled:
                    break
                time.sleep(2)
            if not cb or not cb.IsEnabled:
                raise RuntimeError("DME не принял мастер (Dolby TrueHD недоступен)")
            if not ddp:
                check(cb)
            time.sleep(1)
            end_tc = None
            for c, d in auto.WalkControl(win, maxDepth=40):
                if c.ControlTypeName == "EditControl":
                    try:
                        v = c.GetValuePattern().Value or ""
                    except Exception:
                        continue
                    if re.fullmatch(r"\d\d:\d\d:\d\d:\d\d", v) and v != "00:00:00:00":
                        end_tc = v
                        break
            dn, el = dme_preset(pres, fps, end_tc, preset, ddp=ddp, out=out)
            log(f"  Пресет DME{' (Dolby Digital Plus с Atmos, ' + str(ddp['rate']) + ' кбит/с)' if ddp else ''}: "
                f"dialnorm {dn}, элементов {el}, таймкод Off, fps {fps}, End {end_tc or '—'}")
        else:
            if not ctl("EditControl", 30, AutomationId="dolby-atmos__input"):
                log("  ! DME: интерфейс ещё загружается — ожидание")
            end_tc = ch.get("end_tc")
            dn = dme_preset_ch(ch, fps, end_tc, preset)
            log(f"  Пресет DME (каналы {ch['layout']} → TrueHD {ch['layout']}): dialnorm {dn}, таймкод Off, "
                f"End {end_tc or '—'}")
        dme_pid = win.ProcessId
        def find_dlg():
            found = []
            cls = ctypes.create_unicode_buffer(64)
            pid = ctypes.c_ulong()
            @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
            def cb(hw, lp):
                u32.GetClassNameW(ctypes.c_void_p(hw), cls, 64)
                if cls.value == "#32770" and u32.IsWindowVisible(ctypes.c_void_p(hw)):
                    u32.GetWindowThreadProcessId(ctypes.c_void_p(hw), ctypes.byref(pid))
                    if pid.value == dme_pid:
                        found.append(hw)
                return True
            u32.EnumWindows(cb, 0)
            return auto.ControlFromHandle(found[0]) if found else None
        def load_preset():
            dlg = None
            for attempt in range(2):
                front(h)
                time.sleep(0.3)
                auto.SendKeys("{Ctrl}l", waitTime=1.0)
                t0 = time.time()
                while time.time() - t0 < 45 and not dlg:
                    runner.check()
                    dlg = find_dlg()
                    if not dlg:
                        time.sleep(0.3)
                if dlg:
                    break
            if not dlg:
                log("  ! Окно загрузки пресета не открылось")
                return False
            dh = dlg.NativeWindowHandle
            if hide:
                try:
                    ex = u32.GetWindowLongW(dh, -20)
                    u32.SetWindowLongW(dh, -20, ex | 0x00080000)
                    u32.SetLayeredWindowAttributes(dh, 0, 0, 2)
                    u32.SetWindowPos(dh, 0, -4000, 60, 0, 0, 0x0001 | 0x0004)
                except Exception:
                    pass
            done_ = False
            fn = dlg.EditControl(searchDepth=8, AutomationId="1148")
            if fn.Exists(1):
                try:
                    fn.GetValuePattern().SetValue(preset)
                    ob = dlg.ButtonControl(searchDepth=4, AutomationId="1")
                    if ob.Exists(1):
                        ob.GetInvokePattern().Invoke()
                        done_ = True
                except Exception:
                    done_ = False
            if not done_:
                front(dh)
                auto.SetClipboardText(preset)
                if fn.Exists(0):
                    try: fn.SetFocus()
                    except Exception: pass
                auto.SendKeys("{Ctrl}a", waitTime=0.1)
                auto.SendKeys("{Ctrl}v", waitTime=0.3)
                auto.SendKeys("{Enter}", waitTime=1.0)
            t0 = time.time()
            while time.time() - t0 < 15 and u32.IsWindow(dh) and u32.IsWindowVisible(dh):
                time.sleep(0.3)
            if u32.IsWindow(dh) and u32.IsWindowVisible(dh):
                try:
                    dlg.SetActive(); auto.SendKeys("{Esc}", waitTime=0.5)
                except Exception:
                    pass
                log("  ! Окно выбора пресета не закрылось — закрыл его")
            t0 = time.time()
            while time.time() - t0 < 6:
                dismiss_ok()
                if any(c.ControlTypeName == "TextControl" and c.Name == str(dn)
                       for c, d in auto.WalkControl(win, maxDepth=40)):
                    return True
                time.sleep(1)
            return False
        ok_dn = False
        for n_try in range(1, 4):
            runner.check()
            ok_dn = load_preset()
            if ok_dn:
                log("  Пресет загружен" + (f" (с {n_try}-й попытки)" if n_try > 1 else ""))
                break
            log(f"  ! Пресет не применился (попытка {n_try} из 3)")
            time.sleep(1)
        if not ok_dn:
            if ch is not None:
                dme_dump_controls(win, auto, log)
            raise RuntimeError("пресет не загрузился в DME за 3 попытки — уровень диалога был бы неверным")
        if ch is not None:
            cb = None
            t0 = time.time()
            while time.time() - t0 < 120:
                runner.check()
                dismiss_ok()
                cb = ctl("CheckBoxControl", 2, AutomationId="dolby-true-hd__checkbox")
                if cb and cb.IsEnabled:
                    break
                time.sleep(2)
            if not cb or not cb.IsEnabled:
                dme_dump_controls(win, auto, log)
                raise RuntimeError("DME не принял каналы из пресета (Dolby TrueHD недоступен)")
            check(cb)
            time.sleep(1)
        if ddp:
            cd = ctl("CheckBoxControl", 5, Name="Dolby Digital Plus for online media")
            if cd:
                check(cd)
                log("  DME: «Dolby Digital Plus for online media» включён")
            else:
                log("  ! DME: галочка «Dolby Digital Plus for online media» не найдена")
            ct = ctl("CheckBoxControl", 2, Name="Dolby TrueHD")
            try:
                if ct and ct.GetTogglePattern().ToggleState == 1:
                    ct.GetTogglePattern().Toggle(); time.sleep(0.8)
            except Exception:
                pass
            oe = None
            for c_, d_ in auto.WalkControl(win, maxDepth=40):
                if c_.ControlTypeName == "EditControl" and re.search(r"(?i)ec3|ddp|digital-plus|dolby-digital-plus",
                                                                     c_.AutomationId or ""):
                    if re.search(r"(?i)output|ec3", c_.AutomationId or ""):
                        oe = c_
                        break
            if oe:
                paste(oe, out)
                log(f"  DME: выход DD+ — поле {oe.AutomationId}")
            else:
                log("  DME: поле выхода DD+ не найдено — путь берётся из пресета")
                dme_dump_controls(win, auto, log)
        else:
            oe = ctl("EditControl", 5, AutomationId="output-selection-dthd__mlp-output")
            if not oe:
                raise RuntimeError("DME: не найдено поле выхода TrueHD")
            paste(oe, out)
        a = ctl("CheckBoxControl", 3, AutomationId="btn-wrapper__autostart")
        if a:
            check(a)
        b = ctl("ButtonControl", 3, Name="Add to queue")
        if not b or not b.IsEnabled:
            raise RuntimeError("DME: кнопка «Add to queue» недоступна")
        try:
            b.GetInvokePattern().Invoke()
        except Exception:
            b.Click(simulateMove=False)
        time.sleep(2)
        dismiss_ok()
        started = False
        t0 = time.time()
        while time.time() - t0 < 90 and not started:
            runner.check()
            started = os.path.exists(out) or os.path.exists(out + ".mll") or dee_running()
            if not started:
                dismiss_ok()
                time.sleep(2)
        if not started:
            log("  ! DME принял настройки, но кодирование не началось за 90 с")
            dme_why_not_started(win, auto, log)
            return False
        log("  DME кодирует (в фоне)")
        return True
    finally:
        if old_clip is not None:
            try:
                auto.SetClipboardText(old_clip)
            except Exception:
                pass



DEE_THD = "dee_dthd_encoder.exe"
DEE_JOC = "dee_ddpjoc_encoder.exe"
DEE_PREFIX = os.path.join(os.path.expanduser("~"), ".local", "share", "AtmosDub", "wine")
_WINE_OK = {}


def _wine_prefix_roots():
    H = os.path.expanduser("~")
    roots = []
    for base in (".var/app/ru.linux_gaming.PortProton/data/prefixes", "PortProton/data/prefixes",
                 ".var/app/com.usebottles.bottles/data/bottles/bottles", ".local/share/bottles/bottles",
                 "Games", ".local/share/Steam/steamapps/compatdata", ".steam/steam/steamapps/compatdata"):
        d_ = os.path.join(H, base)
        try:
            for x in sorted(os.listdir(d_)):
                for sub in ("", "pfx"):
                    dc = os.path.join(d_, x, sub, "drive_c")
                    if os.path.isdir(dc):
                        roots.append(dc)
        except Exception:
            pass
    dc = os.path.join(H, ".wine", "drive_c")
    if os.path.isdir(dc):
        roots.append(dc)
    return roots


def _dme_wine_candidates():
    out = []
    for dc in _wine_prefix_roots():
        for pf in ("Program Files", "Program Files (x86)"):
            b = os.path.join(dc, pf)
            out.append(os.path.join(b, "Dolby Media Encoder", DME_EXE))
            try:
                for x in os.listdir(b):
                    if x.lower().startswith("dolby media encoder") or x.lower() in ("dolby", "dolby laboratories"):
                        out.append(os.path.join(b, x, DME_EXE))
                        out.append(os.path.join(b, x, "Dolby Media Encoder", DME_EXE))
            except Exception:
                pass
    return out


def dee_dir(exe=None):
    exe = exe or find_dme()
    if not exe:
        return None
    d_ = os.path.join(os.path.dirname(exe), "resources", "dee")
    if IS_WIN and not os.path.isfile(os.path.join(d_, DEE_THD)):
        d2 = os.path.join(os.path.dirname(exe), "resources", "app.asar.unpacked", "resources", "dee")
        if os.path.isfile(os.path.join(d2, DEE_THD)):
            return d2
    return d_ if os.path.isfile(os.path.join(d_, DEE_THD)) else None


def _drive_c_of(p_):
    p_ = os.path.abspath(p_)
    i = p_.find(os.sep + "drive_c" + os.sep)
    return p_[:i + 8] if i > 0 else None


def dee_license(exe=None):
    exe = exe or find_dme()
    cands = []
    if IS_WIN:
        cands += _dee_license_win(exe)
    dc = _drive_c_of(exe) if exe else None
    if dc:
        users = os.path.join(dc, "users")
        try:
            names = sorted(os.listdir(users), key=lambda u: u != "steamuser")
        except Exception:
            names = []
        for u in names:
            ad = os.path.join(users, u, "AppData", "Roaming", "Dolby Media Encoder")
            try:
                lic = str(json.load(open(os.path.join(ad, "config.json"), encoding="utf-8")).get("license_file") or "")
                if re.match(r"^[Cc]:\\", lic):
                    cands.append(os.path.join(dc, *lic[3:].split("\\")))
            except Exception:
                pass
            cands.append(os.path.join(ad, "license.lic"))
    for c in cands:
        if c and os.path.isfile(c) and os.path.getsize(c) > 0:
            return c
    return None


def _dee_license_win(exe):
    import glob as _g
    out = []
    cp = dme_config_path()
    for f_ in (cp, cp + ".atmosdub.bak"):
        try:
            lic = str(json.load(open(f_, encoding="utf-8")).get("license_file") or "")
            if lic:
                out.append(lic)
        except Exception:
            pass
    try:
        cfgs = []
        for d_ in _dme_log_dirs():
            cfgs += _g.glob(os.path.join(_g.escape(d_), "dme_server_logs", "*", "*", "dee_config_*.json"))
        for f_ in sorted(cfgs, key=os.path.getmtime, reverse=True)[:5]:
            txt = open(f_, encoding="utf-8", errors="replace").read()
            m = re.search(r'"--license"\s*,\s*("(?:[^"\\]|\\.)*")', txt) or \
                re.search(r'"license(?:_file|_path)?"\s*:\s*("(?:[^"\\]|\\.)*")', txt)
            if m:
                out.append(json.loads(m.group(1)))
    except Exception:
        pass
    for env in ("APPDATA", "LOCALAPPDATA", "ProgramData"):
        if os.environ.get(env):
            out.append(os.path.join(os.environ[env], "Dolby Media Encoder", "license.lic"))
    dd = dee_dir(exe) if exe else None
    if dd:
        out += [os.path.join(dd, "license.lic"), os.path.join(dd, "dme_license.lic")]
    if exe:
        b = os.path.dirname(exe)
        out += [os.path.join(b, "license.lic"), os.path.join(b, "resources", "license.lic")]
    return out


def wine_candidates():
    c = []
    man_set = False
    try:
        man = (load_settings().get("tools") or {}).get("wine")
        if man:
            c.append(man)
            man_set = True
    except Exception:
        pass
    if os.environ.get("ATMOSDUB_WINE"):
        c.append(os.environ["ATMOSDUB_WINE"])
    for n_ in ("wine", "wine64"):
        w_ = shutil.which(n_)
        if w_:
            c.append(w_)
    H = os.path.expanduser("~")
    head, c = c[:1] if man_set else [], c[1:] if man_set else c
    later, wow = [], []
    for base in (".var/app/ru.linux_gaming.PortProton/data/dist", "PortProton/data/dist",
                 ".local/share/lutris/runners/wine", ".var/app/net.lutris.Lutris/data/lutris/runners/wine",
                 ".var/app/com.usebottles.bottles/data/bottles/runners", ".local/share/bottles/runners"):
        d_ = os.path.join(H, base)
        try:
            for x in sorted(os.listdir(d_), reverse=True):
                for sub in (("bin-wow64", "wine"), ("files", "bin-wow64", "wine")):
                    wow.append(os.path.join(d_, x, *sub))
                for sub in (("bin", "wine"), ("files", "bin", "wine")):
                    (later if "proton" in x.lower() else c).append(os.path.join(d_, x, *sub))
        except Exception:
            pass
    good = []
    try:
        g_ = load_settings().get("wine_ok")
        if g_:
            good.append(g_)
    except Exception:
        pass
    out = []
    for w_ in head + good + wow + c + later:
        if w_ and w_ not in out:
            out.append(w_)
    return out


def wine_version(w_):
    if not w_ or not os.path.isfile(w_):
        return None
    if w_ not in _WINE_OK:
        try:
            r = subprocess.run([w_, "--version"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30)
            s = r.stdout.decode("utf-8", "replace").strip().splitlines()
            _WINE_OK[w_] = s[-1].strip() if r.returncode == 0 and s and "wine" in s[-1].lower() else None
        except Exception:
            _WINE_OK[w_] = None
    return _WINE_OK[w_]


def find_wines():
    return [w_ for w_ in wine_candidates() if w_ and wine_version(w_)]


def find_wine():
    w_ = find_wines()
    return w_[0] if w_ else None


def dme_dee_version(exe):
    try:
        f_ = os.path.join(os.path.dirname(exe), "resources", "app.asar.unpacked", "resources", "dee_versions.txt")
        m = re.match(r"\s*DME\s+([\d.]+)", open(f_, encoding="utf-8", errors="replace").readline())
        return m.group(1) if m else None
    except Exception:
        return None


def dee_ready(ddp=False):
    if IS_WIN:
        return _dee_ready_win(ddp)
    exe = find_dme()
    if not exe:
        return False, ("не найден Dolby Media Encoder — укажите Dolby Media Encoder.exe в «Инструментах» "
                       "(например, в префиксе PortProton)")
    if not dee_dir(exe):
        return False, f"рядом с {exe} нет кодировщиков (resources/dee/{DEE_THD}) — DME установлен не полностью"
    lic = dee_license(exe)
    if not lic:
        return False, ("не найдена лицензия DME (license.lic) — запустите DME один раз и введите лицензию")
    w_ = find_wine()
    if not w_:
        return False, ("не найден Wine — установите его в систему (sudo apt install wine) или укажите "
                       "в «Инструментах»; подойдёт и Wine из PortProton (WINE_LG)")
    return True, f"Wine: {w_} ({wine_version(w_)}); DME: {exe}; лицензия: {lic}"


def _dee_ready_win(ddp=False):
    exe = find_dme()
    if not exe:
        return False, "не найден Dolby Media Encoder"
    dd = dee_dir(exe)
    if not dd:
        return False, (f"в папке DME нет кодировщиков (resources\\dee\\{DEE_THD}) — DME установлен не полностью "
                       "или это другая его версия")
    if ddp and not os.path.isfile(os.path.join(dd, DEE_JOC)):
        return False, f"в папке DME нет кодировщика DD+ Atmos (resources\\dee\\{DEE_JOC})"
    lic = dee_license(exe)
    if not lic:
        return False, "не найдена лицензия DME (license.lic) — запустите DME один раз и введите лицензию"
    return True, f"DME: {exe}; лицензия: {lic}"


def wine_path(p_):
    return "Z:" + os.path.abspath(p_).replace("/", "\\")


def dee_path(p_):
    if not IS_WIN:
        return wine_path(p_)
    p_ = os.path.normpath(os.path.abspath(p_))
    if not _is_ascii(p_):
        p_ = _win_short(p_)
    if len(p_) > 259 and not p_.startswith("\\\\?\\"):
        p_ = ("\\\\?\\UNC\\" + p_[2:]) if p_.startswith("\\\\") else "\\\\?\\" + p_
    return p_


def _win_short(p_):
    try:
        import ctypes
        f_ = ctypes.windll.kernel32.GetShortPathNameW
        tgt, tail = (p_, "") if os.path.exists(p_) else (os.path.dirname(p_), os.path.basename(p_))
        buf = ctypes.create_unicode_buffer(32768)
        n = f_(tgt, buf, 32768)
        if n and _is_ascii(buf.value) and _is_ascii(tail):
            return os.path.join(buf.value, tail) if tail else buf.value
    except Exception:
        pass
    return p_


def _dee_fps(master):
    try:
        m = re.search(r"^\s*fps:\s*([\d.]+)", open(master, encoding="utf-8", errors="replace").read(), re.M)
        fps = m.group(1) if m else "24"
    except Exception:
        fps = "24"
    if fps.endswith(".0"):
        fps = fps[:-2]
    return fps if fps in ("23.976", "24", "25", "29.97", "30") else "24"


def dee_args(master, out, pres, tmp, ddp=None):
    fps = _dee_fps(master)
    pj = os.path.join(os.path.dirname(os.path.abspath(out)), "dme_preset.json")
    dn, el = dme_preset(pres, fps, None, pj, ddp=ddp, out=out)
    if el not in (12, 14, 16):
        el = 12
    common = ["--loudness-management", f"skip:custom_dialnorm={dn}", "--timecode-frame-rate", fps,
              "--start", "00:00:00:00", "--end", "-1", "--time-base", "embedded_timecode", "--add-silence", "0f:0f"]
    if ddp:
        return DEE_JOC, (["--input", dee_path(master), "--input-format", "atmos_mezz"] + common +
                         ["--output", dee_path(out), "--encoder", "", "--data-rate", str(ddp["rate"]),
                          "--overwrite", "1", "--progress", "1", "--loglevel", "info"])
    return DEE_THD, (common + ["--output", dee_path(out),
                               "--presentation", f"atmos:number_of_elements={el}:legacy_authoring=1:drc_profile=film_light",
                               "--input", dee_path(master), "--input-format", "atmos_mezz",
                               "--presentation", "8ch:surround_3dB_attenuation=0:drc_profile=film_light",
                               "--presentation", "6ch:surround_3dB_attenuation=0:drc_profile=film_light",
                               "--presentation", "2ch:drc_default_on=1:drc_profile=film_light",
                               "--optimize-data-rate", "0", "--embed-timecode", "off",
                               "--overwrite", "1", "--progress", "1", "--loglevel", "info",
                               "--temp-dir", dee_path(tmp)])


def dee_temp_dir(work):
    cands = []
    d_ = os.path.abspath(work)
    while True:
        if _is_ascii(d_):
            cands.append(os.path.join(d_, "AtmosDub_dee_temp"))
        nd = os.path.dirname(d_)
        if nd == d_:
            break
        d_ = nd
    cands.append(os.path.join(os.path.expanduser("~"), ".cache", "AtmosDub", "dee_temp"))
    for c in cands:
        if not _is_ascii(c):
            continue
        try:
            shutil.rmtree(c, ignore_errors=True)
            os.makedirs(c, exist_ok=True)
            t_ = os.path.join(c, "test.tmp")
            open(t_, "w").write("x")
            os.remove(t_)
            return c
        except Exception:
            continue
    return None


def _dee_error(lines, code):
    errs = []
    for ln in lines:
        if ("ERROR" in ln or "error" in ln.lower()) and ln not in errs and not ln.startswith("----"):
            errs.append(re.sub(r"^\[[\d\- :.]+\]\s*", "", ln))
    low = " ".join(errs).lower()
    raw = " | ".join(errs[-4:])[:600] or " | ".join(lines[-3:])[:600]
    if any(w in low for w in ("write error", "not enough space", "disk full", "no space")):
        return f"кодировщику DME не хватило места на диске. Журнал: {raw}"
    if "licen" in low:
        return f"проблема с лицензией DME. Журнал: {raw}"
    return f"кодировщик DME закончил с ошибкой (код {code}). Журнал: {raw}"


def dee_encode(master, out, pres, log, runner, prog=None, ddp=None):
    if IS_WIN:
        return _dee_encode_win(master, out, pres, log, runner, prog, ddp)
    ok, why = dee_ready()
    if not ok:
        raise RuntimeError(why)
    exe = find_dme()
    wine, lic, dd = find_wine(), dee_license(exe), dee_dir(exe)
    work = os.path.dirname(os.path.abspath(out))
    tmp = dee_temp_dir(work)
    if not tmp:
        raise RuntimeError("не удалось создать временную папку для кодировщика DME с путём латиницей "
                           "(кодировщик Dolby не принимает в нём другие символы)")
    log(f"  Временная папка кодировщика: {tmp}")
    try:
        os.remove(out)
    except Exception:
        pass
    try:
        tool, args = dee_args(master, out, pres, tmp, ddp)
        wines = find_wines()
        for k_, wine in enumerate(wines):
            try:
                return _dee_run(wine, dd, tool, args, lic, out, tmp, work, log, runner, prog, ddp)
            except _WineBroken as ex:
                log(f"  ! Wine {wine} не запускает программы Windows: {ex}")
                if k_ + 1 < len(wines):
                    log("  Пробую другой Wine…")
        raise RuntimeError("ни один найденный Wine не запустил кодировщик DME. Поставьте Wine в систему "
                           "(sudo apt install wine64) или укажите его в «Инструментах»")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


class _WineBroken(Exception):
    pass


def _wine_prefix(wine):
    n_ = re.sub(r"[^A-Za-z0-9._-]+", "_", os.path.basename(os.path.dirname(os.path.dirname(wine))) + "-" +
                os.path.basename(os.path.dirname(wine)))
    return DEE_PREFIX + "-" + n_ if n_ else DEE_PREFIX


def _dee_run(wine, dd, tool, args, lic, out, tmp, work, log, runner, prog, ddp):
    prefix = _wine_prefix(wine)
    cmd = [wine, os.path.join(dd, tool)] + args + ["--license", wine_path(lic)]
    first = not os.path.isdir(os.path.join(prefix, "drive_c"))
    os.makedirs(prefix, exist_ok=True)
    env = dict(os.environ, WINEPREFIX=prefix, WINEDEBUG="-all",
               WINEDLLOVERRIDES="mscoree=;mshtml=;winemenubuilder.exe=d")
    env.pop("WINEARCH", None)
    log(f"  DME без окна (Linux): {tool} через {wine_version(wine)}")
    log("  Команда: " + " ".join((f'"{a}"' if (" " in a or not a) else a) for a in cmd[1:]))
    if first:
        log(f"  Первый запуск: Wine готовит свою папку {prefix} (около минуты, один раз)")
    lg_path = os.path.join(work, "dee_log.txt")
    lg = open(lg_path, "wb")
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                         env=env, cwd=dd)
    st = {"pct": None, "buf": b""}

    def reader():
        while True:
            b = p.stdout.read1(65536) if hasattr(p.stdout, "read1") else p.stdout.read(4096)
            if not b:
                break
            lg.write(b)
            st["buf"] = (st["buf"] + b)[-400:]
            m_ = re.findall(rb"(\d{1,3})\s*%", st["buf"])
            if m_:
                st["pct"] = min(100, int(m_[-1]))
    th = threading.Thread(target=reader, daemon=True)
    th.start()
    t0 = time.time()
    label = "DD+ Atmos" if ddp else "TrueHD Atmos"
    try:
        while p.poll() is None:
            try:
                runner.check()
            except BaseException:
                p.kill()
                _wineserver_kill(wine, env)
                raise
            pct = st["pct"]
            if pct is not None:
                DME_STATE["pct"], DME_STATE["pct_t"] = float(pct), time.time()
            if prog:
                if pct is not None:
                    prog(pct / 100, f"кодирует DME ({label}): {pct} %")
                else:
                    prog(None, f"кодирует DME ({label}): запуск" + (" — Wine готовит папку" if first else "")
                         + f", {int(time.time() - t0)} с")
            time.sleep(1)
    finally:
        th.join(5)
        lg.close()
    rc = p.returncode
    lines = _read_tail_lines(lg_path)
    for ln in lines[-6:]:
        log("    " + ln)
    if rc != 0 or not os.path.isfile(out) or os.path.getsize(out) < 100_000:
        txt_ = " ".join(lines)
        if not st["pct"] and "ERROR" not in txt_ and "Dolby" not in txt_:
            raise _WineBroken(" | ".join(lines[-3:])[:300] or f"код {rc}")
        raise RuntimeError(_dee_error(lines, rc) + f" (полный журнал — {lg_path})")
    shutil.rmtree(tmp, ignore_errors=True)
    try:
        s_ = load_settings()
        if s_.get("wine_ok") != wine:
            s_["wine_ok"] = wine
            save_settings(s_)
    except Exception:
        pass
    log(f"  DME закончил за {fmt_dur_short(time.time() - t0)}: {os.path.basename(out)} "
        f"({fmt_size(os.path.getsize(out))})")
    return out


def _wineserver_kill(wine, env):
    ws = os.path.join(os.path.dirname(wine), "wineserver")
    try:
        subprocess.run([ws if os.path.isfile(ws) else "wineserver", "-k"], env=env, timeout=20,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass


def dee_encode_ch(ch, out, log, runner, prog=None):
    if IS_WIN:
        return _dee_encode_ch_win(ch, out, log, runner, prog)
    ok, why = dee_ready()
    if not ok:
        raise RuntimeError(why)
    exe = find_dme()
    lic, dd = dee_license(exe), dee_dir(exe)
    work = os.path.dirname(os.path.abspath(out))
    tmp = dee_temp_dir(work)
    if not tmp:
        raise RuntimeError("не удалось создать временную папку кодировщика с путём латиницей")
    lay = ch["layout"]
    dn, cands = _dee_ch_cands(ch, out, tmp)
    log(f"  DME без окна (Linux): TrueHD {lay} из каналов, уровень диалога {dn}")
    wines = find_wines()
    last = None
    for k_, args in enumerate(cands):
        for wine in wines:
            try:
                try:
                    os.remove(out)
                except Exception:
                    pass
                return _dee_run(wine, dd, DEE_THD, args, lic, out, tmp, work, log, runner, prog, None)
            except _WineBroken as ex:
                last = ex
                continue
            except RuntimeError as ex:
                last = ex
                if k_ + 1 < len(cands):
                    log(f"  Кодировщик не принял вариант параметров {k_ + 1} — пробую следующий")
                break
    raise RuntimeError(f"кодировщик DME не принял каналы: {last}")




class DeeUnavailable(RuntimeError):
    pass


class DeeFileError(RuntimeError):
    pass


_DEE_OPT_ERR = ("unrecognized option", "unrecognised option", "unknown option", "unknown argument", "invalid option",
                "unrecognized argument", "usage:", "missing argument", "is not supported by this")
_DEE_TMP_ERR = ("utf characters", "temporary directory")
_DEE_IN_WORDS = ("input", "atmos_mezz", "mezzanine", ".atmos", "metadata", "audio essence")
_DEE_BAD_WORDS = ("corrupt", "malformed", "truncated", "damaged", "parse", "parsing", "unexpected end",
                  "failed to read", "unable to read", "cannot read", "could not read", "invalid data",
                  "invalid file", "not a valid")
_DEE_NOT_FILE = ("output", "temp", "option", "argument", "parameter", "--", "licen", "write", "access", "permission",
                 "space", "memory", "utf")


def _dee_kind(lines, rc, pct):
    txt = " ".join(lines).lower()
    why = _dee_error(lines, rc)
    if rc is not None and (rc < 0 or rc >= 0xC0000000):
        return "window", f"кодировщик DME аварийно завершился (код 0x{rc & 0xFFFFFFFF:08X})"
    if pct is None and "error" not in txt and "dolby" not in txt:
        return "window", "кодировщик DME не начал работу: " + (" | ".join(lines[-3:])[:300] or f"код {rc}")
    if any(w in txt for w in ("write error", "not enough space", "disk full", "no space")):
        return "space", why
    if "licen" in txt:
        return "window", why
    if "access denied" in txt or "permission denied" in txt or "access is denied" in txt:
        return "window", why + " — нет доступа к файлу или папке"
    if any(w in txt for w in _DEE_OPT_ERR + _DEE_TMP_ERR):
        return "window", why + " — параметры не подошли этой версии DME"
    for ln in lines:
        l_ = ln.lower()
        if ("error" in l_ and any(w in l_ for w in _DEE_IN_WORDS) and any(w in l_ for w in _DEE_BAD_WORDS)
                and not any(w in l_ for w in _DEE_NOT_FILE)):
            return "file", why
    return "window", why


def _dee_run_win(dd, tool, args, lic, out, tmp, work, log, runner, prog, ddp, label=None):
    exe = os.path.join(dd, tool)
    cmd = [exe] + args + ["--license", dee_path(lic)]
    label = label or ("DD+ Atmos" if ddp else "TrueHD Atmos")
    log(f"  DME без окна: {tool}")
    log("  Команда: " + " ".join((f'"{a}"' if (" " in a or not a) else a) for a in cmd[1:]))
    lg_path = os.path.join(work, "dee_log.txt")
    env = dict(os.environ, TEMP=tmp, TMP=tmp)
    try:
        lg = open(lg_path, "wb")
    except OSError:
        lg_path = os.path.join(tmp, "dee_log.txt")
        lg = open(lg_path, "wb")
    try:
        runner.check()
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                             env=env, cwd=dd, creationflags=NOWIN | 0x00000200)
        with runner.lock:
            runner.procs.add(p)
    except Cancelled:
        lg.close()
        raise
    except OSError as ex:
        lg.close()
        raise DeeUnavailable(f"кодировщик DME не запустился: {ex}")
    st = {"pct": None, "buf": b""}

    def reader():
        while True:
            b = p.stdout.read1(65536) if hasattr(p.stdout, "read1") else p.stdout.read(4096)
            if not b:
                break
            lg.write(b)
            st["buf"] = (st["buf"] + b)[-400:]
            m_ = re.findall(rb"(\d{1,3})\s*%", st["buf"])
            if m_:
                st["pct"] = min(100, int(m_[-1]))
    th = threading.Thread(target=reader, daemon=True)
    th.start()
    t0, t_boost = time.time(), 0
    try:
        while p.poll() is None:
            try:
                runner.check()
            except BaseException:
                _dee_kill_tree(p)
                _dee_rm(out)
                raise
            if time.time() - t_boost > 10:
                t_boost = time.time()
                dme_boost(log)
            pct = st["pct"]
            if pct is not None:
                DME_STATE["pct"], DME_STATE["pct_t"] = float(pct), time.time()
            if prog:
                if pct is not None:
                    prog(pct / 100, f"кодирует DME без окна ({label}): {pct} %")
                else:
                    prog(None, f"кодирует DME без окна ({label}): запуск, {int(time.time() - t0)} с")
            time.sleep(1)
    finally:
        th.join(5)
        lg.close()
        runner.release(p)
    runner.check()
    rc = p.returncode
    lines = _read_tail_lines(lg_path)
    for ln in lines[-6:]:
        log("    " + ln)
    if rc != 0 or not os.path.isfile(out) or os.path.getsize(out) < 100_000:
        if rc == 0:
            _dee_rm(out)
            raise DeeUnavailable(f"кодировщик DME закончил без ошибки, но файла нет или он пустой: {out}")
        kind, why = _dee_kind(lines, rc, st["pct"])
        why += f" (полный журнал — {lg_path})"
        if kind == "space":
            _dee_rm(out)
            raise StopByUser(f"Кодировщику Dolby Media Encoder не хватило места на диске (его временные файлы). "
                             f"Освободите место и нажмите «Продолжить».\n{why}")
        _dee_rm(out)
        raise (DeeFileError if kind == "file" else DeeUnavailable)(why)
    log(f"  DME закончил за {fmt_dur_short(time.time() - t0)}: {os.path.basename(out)} "
        f"({fmt_size(os.path.getsize(out))})")
    return out


def _dee_rm(f_):
    try:
        os.remove(f_)
    except Exception:
        pass


def _dee_kill_tree(p):
    try:
        if p.poll() is None:
            import signal
            p.send_signal(signal.CTRL_BREAK_EVENT)
            p.wait(10)
    except Exception:
        pass
    try:
        subprocess.run([win_exe("taskkill"), "/T", "/F", "/PID", str(p.pid)], creationflags=NOWIN, timeout=20,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass
    try:
        p.kill()
    except Exception:
        pass


def _dee_win_prep(master, ddp=False):
    ok, why = dee_ready(ddp)
    if not ok:
        raise DeeUnavailable(why)
    exe = find_dme()
    dd, lic = dee_dir(exe), dee_license(exe)
    root = dme_temp_dir(master)
    if not root:
        raise DeeUnavailable("не удалось создать временную папку для кодировщика DME с путём латиницей")
    tmp = os.path.join(root, "tmp")
    if not _is_ascii(lic):
        try:
            dst = os.path.join(root, "license.lic")
            shutil.copyfile(lic, dst)
            lic = dst
        except Exception:
            lic = dee_path(lic)
    return dd, lic, tmp


def _dee_encode_win(master, out, pres, log, runner, prog=None, ddp=None):
    dd, lic, tmp = _dee_win_prep(master, bool(ddp))
    work = os.path.dirname(os.path.abspath(out))
    log(f"  Временная папка кодировщика: {tmp}")
    try:
        os.remove(out)
    except Exception:
        pass
    o_ = os.path.normpath(os.path.abspath(out))
    enc = o_ if (_is_ascii(o_) and len(o_) < 200) else os.path.join(os.path.dirname(tmp), "out", os.path.basename(o_))
    try:
        if enc != o_:
            shutil.rmtree(os.path.dirname(enc), ignore_errors=True)
            os.makedirs(os.path.dirname(enc), exist_ok=True)
            log(f"  В пути готового файла не латиница или он длинный — кодировщик пишет в {enc}, потом файл "
                "переносится на место")
        tool, args = dee_args(master, enc, pres, tmp, ddp)
        _dee_run_win(dd, tool, args, lic, enc, tmp, work, log, runner, prog, ddp)
        if enc != o_:
            shutil.move(enc, o_)
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        if enc != o_:
            shutil.rmtree(os.path.dirname(enc), ignore_errors=True)


def _dee_encode_ch_win(ch, out, log, runner, prog=None):
    dd, lic, tmp = _dee_win_prep(ch["files"][DME_CH_KEYS[ch["layout"]][0]])
    work = os.path.dirname(os.path.abspath(out))
    lay = ch["layout"]
    try:
        dn, cands = _dee_ch_cands(ch, out, tmp)
        log(f"  DME без окна: TrueHD {lay} из каналов, уровень диалога {dn}")
        last = None
        for k_, args in enumerate(cands):
            try:
                os.remove(out)
            except Exception:
                pass
            try:
                return _dee_run_win(dd, DEE_THD, args, lic, out, tmp, work, log, runner, prog, None,
                                    label=f"TrueHD {lay}")
            except DeeUnavailable as ex:
                if "параметры" not in str(ex):
                    raise
                last = ex
            except DeeFileError as ex:
                last = ex
            if k_ + 1 < len(cands):
                log(f"  Кодировщик не принял вариант параметров {k_ + 1} — пробую следующий")
        raise DeeUnavailable(f"кодировщик DME не принял каналы ни в одном варианте параметров: {last}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def dee_win_try(master, out, pres, log, runner, prog=None, ddp=None, ch=None):
    try:
        if ch is not None:
            return _dee_encode_ch_win(ch, out, log, runner, prog), None, None
        return _dee_encode_win(master, out, pres, log, runner, prog, ddp), None, None
    except (Cancelled, StopByUser):
        raise
    except DeeFileError as ex:
        return None, "manual", str(ex)
    except DeeUnavailable as ex:
        return None, "window", str(ex)
    except Exception as ex:
        return None, "window", f"{type(ex).__name__}: {ex}"


def _dee_ch_cands(ch, out, tmp):
    lay = ch["layout"]
    keys = DME_CH_KEYS[lay]
    wl = ":".join(dee_path(ch["files"][k]) for k in keys)
    dn = ch.get("dialnorm")
    dn = min(-1, max(-31, int(dn))) if dn not in (None, "") else -31
    inp = ["--input", wl, "--input-format", "wav_list"]
    p2 = ["--presentation", "2ch:drc_default_on=1:drc_profile=film_light"]
    if lay == "7.1":
        pres = [["--presentation", "8ch:drc_profile=film_light"] + inp +
                ["--presentation", "6ch:surround_3dB_attenuation=0:drc_profile=film_light"] + p2]
    else:
        pres = [["--presentation", "6ch:drc_profile=film_light"] + inp + p2,
                ["--presentation", "8ch:drc_profile=film_light", "--presentation", "6ch:drc_profile=film_light"] +
                inp + p2]
    tail = ["--optimize-data-rate", "0", "--embed-timecode", "off", "--overwrite", "1", "--progress", "1",
            "--loglevel", "info", "--temp-dir", dee_path(tmp)]
    cands = []
    for tb in ("embedded_timecode", "file_position"):
        common = ["--loudness-management", f"skip:custom_dialnorm={dn}", "--timecode-frame-rate", "24",
                  "--start", "00:00:00:00", "--end", "-1", "--time-base", tb, "--add-silence", "0f:0f"]
        for pr in pres:
            cands.append(common + ["--output", dee_path(out)] + pr + tail)
    return dn, cands


def dme_ch_ready():
    try:
        if IS_WIN:
            return bool(load_settings().get("auto_dme", True)) and bool(find_dme())
        return dee_ready()[0]
    except Exception:
        return False
