


















DTSX_DIR = os.path.join(TOOLS, "dtsx")
DTSX_REPO = "almirus/DTSX_decoder"
DTSX_PAGE = f"https://github.com/{DTSX_REPO}/releases"
DTSX_EXE = "dtsx-decode" + EXE
DTSX_MANIFEST = "atmosdub_dtsx.json"

DTSX_ASSETS = (("dtsx-decode-windows-x64.zip",) if IS_WIN else
               ("dtsx-decode-linux-x64-gcc.tar.gz", "dtsx-decode-linux-x64-clang.tar.gz"))
DTSX_HINT = "нужен для фильмов с английским DTS:X"
DTSX_RATE = 48000


class _DtsxBad(RuntimeError):
    pass


class _DtsxBusy(RuntimeError):
    pass


def _dtsx_manifest(root=None):
    try:
        with open(os.path.join(root or DTSX_DIR, DTSX_MANIFEST), encoding="utf-8") as f:
            m = json.load(f)
        return m if isinstance(m, dict) and isinstance(m.get("exe"), str) and m["exe"] and \
            isinstance(m.get("files"), dict) else None
    except Exception:
        return None


def _dtsx_pick(root):
    if not os.path.isdir(root):
        return None
    for dp, dn, fn in sorted(os.walk(root), key=lambda x: (x[0].count(os.sep), x[0])):
        low = {f.lower(): f for f in fn}
        if DTSX_EXE.lower() in low:
            return os.path.join(dp, low[DTSX_EXE.lower()])
    return None


def find_dtsx():
    m = _dtsx_manifest()
    if m:
        p = os.path.normpath(os.path.join(DTSX_DIR, m["exe"]))
        if os.path.isfile(p):
            return p
    return _dtsx_pick(DTSX_DIR)


def dtsx_files_ok():
    exe = find_dtsx()
    m = _dtsx_manifest()
    if not exe or not m:
        return True
    for rel, sz in m["files"].items():
        try:
            if os.path.getsize(os.path.join(DTSX_DIR, rel)) != sz:
                return False
        except (OSError, TypeError):
            return False
    return True


def dtsx_state_text():
    p = find_dtsx()
    return p and os.path.dirname(p)


def _dtsx_run_version(exe, timeout=20):
    try:
        r = subprocess.run([exe, "--version"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, creationflags=NOWIN, timeout=timeout,
                           env=dict(os.environ, NO_COLOR="1"))
    except subprocess.TimeoutExpired:
        return False, f"не ответил за {timeout} с"
    except OSError as ex:
        return False, f"не запускается: {ex}"
    txt = (r.stdout + r.stderr).decode("utf-8", "replace")
    m = re.search(r"dtsx-decode\s+(\d+(?:\.\d+)+)(?:[ -]([A-Za-z][\w.]*))?", txt)
    if r.returncode == 0 and m:
        return True, m.group(1) + (f"-{m.group(2)}" if m.group(2) else "")
    g = re.search(r"GLIBC(?:XX)?_[\d.]+", txt)
    if g:
        return False, f"сборке нужна библиотека {g.group(0).replace('_', ' ')}, а в системе стоит более старая"
    if IS_WIN and r.returncode in (0xC0000135, -1073741515):
        return False, "Windows не нашла нужную библиотеку (код 0xC0000135)"
    return False, f"код {r.returncode}: " + (txt.strip().splitlines() or ["без вывода"])[-1][:200]


def _dtsx_install(fill, ver=None, log=lambda m: None):
    new_ = DTSX_DIR + "_new"
    shutil.rmtree(new_, ignore_errors=True)
    os.makedirs(new_, exist_ok=True)
    try:
        fill(new_)
        root = new_
        while True:
            es_ = os.listdir(root)
            if len(es_) == 1 and os.path.isdir(os.path.join(root, es_[0])):
                root = os.path.join(root, es_[0])
            else:
                break
        exe = _dtsx_pick(root)
        if not exe:
            raise _DtsxBad(f"нет {DTSX_EXE}")
        if not IS_WIN:
            os.chmod(exe, os.stat(exe).st_mode | 0o755)
        ok_, v_ = _dtsx_run_version(exe)
        if not ok_:
            raise _DtsxBad(v_)
        ver = ver or v_
        d_ = os.path.dirname(exe)
        files = {os.path.relpath(os.path.join(d_, f), root).replace(os.sep, "/"): os.path.getsize(os.path.join(d_, f))
                 for f in sorted(os.listdir(d_)) if os.path.isfile(os.path.join(d_, f)) and f != DTSX_MANIFEST}
        with open(os.path.join(root, DTSX_MANIFEST), "w", encoding="utf-8") as f:
            json.dump({"exe": os.path.relpath(exe, root).replace(os.sep, "/"), "version": ver,
                       "installed": time.strftime("%Y-%m-%d %H:%M:%S"), "files": files}, f, ensure_ascii=False,
                      indent=1)
        rel_exe = os.path.relpath(exe, root)
        for k_ in range(5 if IS_WIN else 1):
            try:
                dir_swap(root, DTSX_DIR)
                break
            except OSError as ex:
                if k_ == (4 if IS_WIN else 0):
                    raise _DtsxBusy(f"папка {DTSX_DIR} занята (идёт раскрытие DTS:X?) — дождитесь конца и "
                                    f"повторите: {ex}")
                time.sleep(1)
    finally:
        shutil.rmtree(new_, ignore_errors=True)
    _vers_save("dtsx", ver)
    log(f"  dtsx-decode {ver} проверен запуском")
    return os.path.join(DTSX_DIR, rel_exe)


def dtsx_pick(exe_path):
    src = os.path.dirname(os.path.abspath(exe_path))

    def fill(d_):
        for f in os.listdir(src):
            p_ = os.path.join(src, f)
            if os.path.isfile(p_) and (f.lower() == DTSX_EXE.lower() or
                                       re.match(r"(?i)(license|copying|readme)", f)):
                shutil.copy2(p_, os.path.join(d_, f))
    fh, _w = _dtsx_lock(lambda m: None, wait=0)
    try:
        return _dtsx_install(fill)
    finally:
        _dtsx_unlock(fh)


def dtsx_version(p=None):
    m = _dtsx_manifest()
    v = (m or {}).get("version") or _vers_load().get("dtsx")
    if v or not p:
        return v
    exe = find_dtsx()
    ok_, v = _dtsx_run_version(exe, 10) if exe else (False, "")
    return v if ok_ else None


def _dtsx_releases():
    err = None
    try:
        rels = _gh_releases(DTSX_REPO, 10)
        if any(a.get("name") in DTSX_ASSETS for r in rels for a in r.get("assets", [])):
            return rels
    except Exception as ex:
        err = ex
    import urllib.request
    hd = {"User-Agent": "Mozilla/5.0 AtmosDub", "Accept": "text/html"}
    try:
        html = urllib.request.urlopen(urllib.request.Request(DTSX_PAGE, headers=hd), timeout=30).read().decode(
            "utf-8", "replace")
        tags = list(dict.fromkeys(re.findall(r'/releases/tag/([^"?#/]+)"', html)))
        if not tags:
            raise RuntimeError("на странице выпусков нет ни одного")
        out = []
        for tag in tags[:3]:
            h2 = urllib.request.urlopen(urllib.request.Request(
                f"https://github.com/{DTSX_REPO}/releases/expanded_assets/{tag}", headers=hd), timeout=30).read() \
                .decode("utf-8", "replace")
            assets = [{"name": h.rsplit("/", 1)[-1], "browser_download_url": "https://github.com" + h}
                      for h in dict.fromkeys(re.findall(r'href="(/[^"]+?/releases/download/[^"]+)"', h2))]
            out.append({"tag_name": tag, "prerelease": "-" in tag, "assets": assets})
        return out
    except Exception as ex2:
        raise RuntimeError("GitHub не ответил" + (f": {_net_reason(err)}" if err else "") +
                           f"; страница выпусков — {_net_reason(ex2)}")


def dtsx_latest():
    try:
        r = next((x for x in _dtsx_releases() if any(a["name"] in DTSX_ASSETS for a in x.get("assets", []))), {})
        return (r.get("tag_name") or "").lstrip("v") or None
    except Exception:
        return None


def _dtsx_lock(log, wait=1800):
    try:
        os.makedirs(TOOLS, exist_ok=True)
        fh = open(os.path.join(TOOLS, "dtsx_install.lock"), "a+b")
    except OSError:
        return None, False
    waited, t0 = False, time.time()
    while True:
        try:
            if IS_WIN:
                import msvcrt
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return fh, waited
        except ImportError:
            fh.close()
            return None, False
        except OSError as ex:
            import errno
            busy_ = ex.errno in ((errno.EACCES, errno.EDEADLK) if IS_WIN else (errno.EAGAIN, errno.EWOULDBLOCK))
            if busy_ and wait <= 0:
                fh.close()
                raise _DtsxBusy("dtsx-decode сейчас ставит другое окно AtmosDub — повторите, когда закончит")
            if not busy_ or time.time() - t0 > wait:
                fh.close()
                return None, waited
            if not waited:
                log("dtsx-decode сейчас ставит другое окно AtmosDub — жду, пока закончит…")
                waited = True
            time.sleep(0.5)


def _dtsx_unlock(fh):
    if fh is None:
        return
    try:
        if IS_WIN:
            import msvcrt
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
    except (OSError, ImportError):
        pass
    fh.close()


def _dtsx_mark_time():
    try:
        return os.path.getmtime(os.path.join(DTSX_DIR, DTSX_MANIFEST))
    except OSError:
        return None


def download_dtsx(progress, log):
    m0 = _dtsx_mark_time()
    fh, waited = _dtsx_lock(log)
    try:
        m1 = _dtsx_mark_time()
        if waited and m1 is not None and m1 != m0 and find_dtsx():
            log("dtsx-decode только что поставлен другим окном AtmosDub — второй раз не скачиваю")
            return True
        rels = _dtsx_releases()
        rel = next((r for r in rels if any(a["name"] in DTSX_ASSETS for a in r.get("assets", []))), None)
        if not rel:
            raise RuntimeError(f"в выпусках {DTSX_PAGE} нет сборки " + " / ".join(DTSX_ASSETS))
        tag = rel.get("tag_name") or ""
        ver = tag.lstrip("v") or None
        urls = {a["name"]: a["browser_download_url"] for a in rel["assets"]}
        why = []
        tmpd = os.path.join(TOOLS, "_download_dtsx")
        for name in DTSX_ASSETS:
            if name not in urls:
                continue
            shutil.rmtree(tmpd, ignore_errors=True)
            os.makedirs(tmpd, exist_ok=True)
            try:
                arc = http_download(urls[name], os.path.join(tmpd, name), progress, log, f"dtsx-decode {tag}")

                def fill(d_):
                    log("Распаковываю…")
                    _extract(arc, d_)
                    os.remove(arc)
                try:
                    _dtsx_install(fill, ver, log)
                except _DtsxBad as ex:
                    why.append(f"{name}: {ex}")
                    log(f"  сборка {name} не подошла: {ex}" + (" — пробую следующую" if name != DTSX_ASSETS[-1]
                                                             else ""))
                    continue
                log(f"Готово: dtsx-decode {tag} → {DTSX_DIR}")
                return True
            finally:
                shutil.rmtree(tmpd, ignore_errors=True)
        if not IS_WIN and why and all("GLIBC" in w for w in why):
            raise RuntimeError("dtsx-decode не запускается в этой системе: " + "; ".join(why) + ". Сборки "
                               "автора сделаны на Ubuntu 24.04 — нужна система не старее (glibc 2.39), либо "
                               f"соберите dtsx-decode из исходников ({DTSX_PAGE}) и укажите его кнопкой «Указать…»")
        raise RuntimeError("dtsx-decode не запускается: " + ("; ".join(why) or "подходящей сборки нет") +
                           f". Страница выпусков: {DTSX_PAGE}")
    finally:
        _dtsx_unlock(fh)




def _dtsx_env():
    env = dict(os.environ, NO_COLOR="1")
    st_ = load_settings()
    dirs = []
    for n in ("ffmpeg", "ffprobe"):
        p = find_tool(n, st_)
        if p and os.path.dirname(os.path.abspath(p)) not in dirs:
            dirs.append(os.path.dirname(os.path.abspath(p)))
    env["PATH"] = os.pathsep.join(dirs + [env.get("PATH", "")])
    return env


_DTSX_ERR_RU = (
    (r"DAMF requires a DTS:X or DTS-HD", "в дорожке нет DTS:X (это обычный DTS без расширения DTS-HD) — объектов "
                                         "в ней нет"),
    (r"no DTS:X scene to export", "в дорожке не нашлось сцены DTS:X (объектов и основы для мастера Atmos)"),
    (r"ffmpeg(\.exe)? was not found|cannot resolve ffmpeg", "dtsx-decode не нашёл ffmpeg («Инструменты» → ffmpeg)"),
    (r"no supported DAMF bed role|outside the supported DAMF profile|outside the DAMF export layout",
     "в этом DTS:X есть то, что dtsx-decode пока не переводит в Atmos (раскладка или вид объектов)"),
    (r"no DTS elementary frames", "в выбранной дорожке нет DTS (не та дорожка или DTS:X нового вида — DTS-UHD, "
                                  "его dtsx-decode из контейнера пока не берёт)"),
    (r"DTS-UHD", "это DTS:X нового вида (DTS-UHD) — такой dtsx-decode пока не переводит в Atmos"),
    (r"audio track|stream index|Stream specifier", "нет такой аудиодорожки"),
)


def _dtsx_err_text(txt):
    lines = [x.strip() for x in txt.splitlines() if x.strip()]
    err = next((x[6:].strip() for x in reversed(lines) if x.lower().startswith("error:")), None)
    if err is None:
        err = " / ".join(x for x in lines if not re.search(r"[█▀▄]", x)
                         and not re.match(r"(?i)(author|eth|btc|поддержать|dtsx-decode \d)", x))[-400:] or "без вывода"
    for pat, ru in _DTSX_ERR_RU:
        if re.search(pat, err, re.I):
            return f"{ru} (dtsx-decode: {err})"
    return f"dtsx-decode: {err}"


def _dtsx_log_save(atmos, text):
    d_ = os.path.dirname(os.path.abspath(atmos))
    if os.path.basename(d_) == "мастер":
        d_ = logs_dir()
    lg_ = os.path.join(d_, "dtsx_log.txt")
    try:
        os.makedirs(d_, exist_ok=True)
        with open(lg_, "w", encoding="utf-8") as f:
            f.write(f"{version_line()} — вывод dtsx-decode\n\n" + text)
    except Exception:
        return ""
    return f"\n(полный вывод — {lg_})"


def _dtsx_rm(*paths):
    for p_ in paths:
        try:
            if os.path.isdir(p_):
                shutil.rmtree(p_, ignore_errors=True)
            elif os.path.exists(p_):
                os.remove(p_)
        except OSError:
            pass


def _dtsx_track_dur(src, aidx):
    ffp = find_tool("ffprobe", load_settings())
    if not ffp:
        return None
    try:
        r = subprocess.run([ffp, "-v", "error", "-select_streams", f"a:{aidx}", "-show_entries",
                            "stream=duration:format=duration", "-of", "json", src], stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, creationflags=NOWIN, timeout=60)
        j = json.loads(r.stdout or b"{}")
        for v in [s.get("duration") for s in j.get("streams", [])] + [(j.get("format") or {}).get("duration")]:
            try:
                if v and float(v) > 0:
                    return float(v)
            except ValueError:
                pass
    except Exception:
        pass
    return None


def dtsx_decode(src, aidx, atmos, R, log, prog=lambda *a: None, start=None, dur=None, render_matrix=True):
    exe = find_dtsx()
    if not exe:
        raise RuntimeError(f"dtsx-decode не установлен («Инструменты» → «dtsx-decode» → «Скачать»; он {DTSX_HINT})")
    atmos = os.path.abspath(atmos)
    os.makedirs(os.path.dirname(atmos), exist_ok=True)
    stage = atmos + ".tmp"
    _dtsx_rm(atmos, atmos + ".audio", atmos + ".metadata", stage)
    env = _dtsx_env()
    cut = None
    t0 = time.time()
    try:
        if start or dur:
            ff = find_tool("ffmpeg", load_settings())
            if not ff:
                raise RuntimeError("для куска DTS:X нужен ffmpeg («Инструменты» → ffmpeg)")
            cut = os.path.splitext(atmos)[0] + "_кусок.dts"



            pre = max(0.0, (start or 0) - 10.0)
            cmd = [ff, "-v", "error", "-y"] + (["-ss", f"{pre:.3f}"] if pre > 0 else []) + ["-i", src]
            if start and start > 0:
                cmd += ["-ss", f"{start - pre:.3f}"]
            cmd += ["-map", f"0:a:{int(aidx)}"]
            if dur:
                cmd += ["-t", f"{dur:.3f}"]
            cmd += ["-c", "copy", "-f", "dts", cut]
            prog(None, "DTS:X: вырезаю кусок")
            code, o = R.run(cmd, quiet=True)
            if code != 0 or not os.path.isfile(cut) or os.path.getsize(cut) == 0:
                raise RuntimeError("ffmpeg не вырезал кусок дорожки DTS:X:\n" + o[-600:])
            inp, track = cut, []
        else:
            inp, track = src, ["--audio-track", str(int(aidx))]
        total = dur or _dtsx_track_dur(src, aidx)
        cmd = [exe, "-i", inp] + track + ["--output-format", "damf"] + \
            (["--damf-render-matrix"] if render_matrix else []) + ["-o", atmos, "--overwrite"]
        log("  $ " + " ".join(f'"{x}"' if " " in x else x for x in cmd))
        p = R.spawn(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
                    cwd=os.path.dirname(atmos))
        out = []
        try:
            th = threading.Thread(target=lambda: out.extend(iter(p.stdout.readline, b"")), daemon=True)
            th.start()
            lane0 = os.path.join(stage, "0")
            while p.poll() is None:
                R.check()
                try:
                    if total:
                        prog(min(0.99, os.path.getsize(lane0) / 3 / DTSX_RATE / total), "dtsx-decode: DTS:X → объекты")
                    else:
                        prog(None, "dtsx-decode: DTS:X → объекты")
                except OSError:
                    prog(None, "dtsx-decode: DTS:X → объекты")
                time.sleep(0.5)
            if not R.cancel.is_set():
                th.join(5)
        finally:
            if p.poll() is None:
                try:
                    p.kill()
                    p.wait(10)
                except Exception:
                    pass
            R.release(p)
        if R.killed_by_stop(p):
            raise Cancelled()
        txt = b"".join(out).decode("utf-8", "replace")
        if p.returncode != 0 or not all(os.path.isfile(atmos + x) for x in ("", ".audio", ".metadata")):
            raise RuntimeError("dtsx-decode не раскрыл DTS:X: " + _dtsx_err_text(txt) + _dtsx_log_save(atmos, txt))
        info = _dtsx_finish(atmos, R.check)
    except BaseException:
        _dtsx_rm(atmos, atmos + ".audio", atmos + ".metadata")
        raise
    finally:
        _dtsx_rm(stage)
        if cut:
            _dtsx_rm(cut)
    log(f"  dtsx-decode: DTS:X раскрыт за {fmt_dur_short(time.time() - t0)} — каналов основы {info['beds']}, "
        f"объектов {info['objects']}, {info['frames'] / info['rate']:.1f} с")
    return info


def _dtsx_finish(atmos, check=lambda: None):
    try:
        _caf_le_to_be(atmos + ".audio", None, 0, check)
    except RuntimeError as ex:
        raise RuntimeError("dtsx-decode записал звук мастера не в том виде: " +
                           str(ex).replace("Cavernize: ", "").replace("Cavernize ", "")) from None
    try:
        text, an, mn, ids, beds = parse_atmos(atmos)
        off, size, nch = caf_data(atmos + ".audio")
    except Exception as ex:
        raise RuntimeError(f"мастер dtsx-decode не читается: {ex}") from None
    with open(atmos + ".audio", "rb") as f:
        h = f.read(64)
    rate = int(struct.unpack(">d", h[20:28])[0]) if h[8:12] == b"desc" else 0
    if rate != DTSX_RATE:
        raise RuntimeError(f"DTS:X с частотой {rate / 1000:g} кГц — программа работает только с 48 кГц (такую "
                           "дорожку пока не взять)")
    if not nch or nch != len(ids):
        raise RuntimeError(f"мастер dtsx-decode не сходится: каналов в звуке {nch}, в описании {len(ids)}")
    return {"rate": rate, "channels": nch, "frames": size // (3 * nch), "beds": beds, "objects": len(ids) - beds}
