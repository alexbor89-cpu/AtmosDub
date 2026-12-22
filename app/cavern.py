
CAVERN_DIR = os.path.join(TOOLS, "cavern")
CAVERN_PAGE = "https://cavern.sbence.hu/cavern/downloads.php"
CAVERN_REPO = "VoidXH/Cavern"


def find_cavernize():
    return cavern_exe()


CAVERN_MANIFEST = "atmosdub_cavern.json"
CAVERN_LIBS = ("cavern.dll", "cavern.format.dll", "cavernize.logic.dll")


class _CavernBad(RuntimeError):
    pass


class _CavernBusy(RuntimeError):
    pass


def _cavern_pick(root):
    best = None
    if not os.path.isdir(root):
        return None
    for dp, dn, fn in os.walk(root):
        dn.sort()
        low = {f.lower(): f for f in fn}
        if "cavernizegui.exe" in low:
            key = (-sum(x in low for x in CAVERN_LIBS), dp.count(os.sep), dp)
            if best is None or key < best[0]:
                best = (key, os.path.join(dp, low["cavernizegui.exe"]))
    return best and best[1]


def _cavern_manifest(root=None):
    try:
        with open(os.path.join(root or CAVERN_DIR, CAVERN_MANIFEST), encoding="utf-8") as f:
            m = json.load(f)
        return m if isinstance(m, dict) and isinstance(m.get("exe"), str) and m["exe"] and \
            isinstance(m.get("files"), dict) else None
    except Exception:
        return None


def cavern_exe():
    m = _cavern_manifest()
    if m:
        p = os.path.normpath(os.path.join(CAVERN_DIR, m["exe"]))
        if os.path.isfile(p):
            return p
    return _cavern_pick(CAVERN_DIR)


def cavern_files_ok():
    exe = cavern_exe()
    if not exe:
        return True
    d_ = os.path.dirname(exe)
    try:
        names = {f.lower() for f in os.listdir(d_)}
    except OSError:
        return False
    m = _cavern_manifest()
    if m:
        if os.path.normcase(os.path.normpath(os.path.join(CAVERN_DIR, m["exe"]))) != os.path.normcase(exe):
            return False
        for rel, sz in m["files"].items():
            try:
                if os.path.getsize(os.path.join(CAVERN_DIR, rel)) != sz:
                    return False
            except (OSError, TypeError):
                return False
        known = {os.path.basename(r).lower() for r in m["files"]}
        return not [f for f in names if f.endswith((".dll", ".exe")) and f not in known]
    exes, libs_ = 0, False
    for dp, dn, fn in os.walk(CAVERN_DIR):
        for f in fn:
            exes += f.lower() == "cavernizegui.exe"
            libs_ = libs_ or f.lower() in CAVERN_LIBS
    if exes > 1:
        return False
    if "cavern.dll" in names:
        return IS_WIN or all(x in names for x in CAVERN_LIBS)
    return IS_WIN and not libs_


def _cavern_new_bad(root, exe):
    names = {f.lower() for f in os.listdir(os.path.dirname(exe))}
    libs_ = any(f.lower() in CAVERN_LIBS for dp, dn, fn in os.walk(root) for f in fn)
    if libs_ and "cavern.dll" not in names:
        return "Cavern.dll лежит не рядом с CavernizeGUI.exe"
    if not IS_WIN and not all(x in names for x in CAVERN_LIBS):
        return ("в Linux нужны библиотеки Cavern рядом с CavernizeGUI.exe (нет " +
                ", ".join(x for x in ("Cavern.dll", "Cavern.Format.dll", "Cavernize.Logic.dll")
                          if x.lower() not in names) + ")")
    return None


def _cavern_install(fill, ver=None):
    new_ = CAVERN_DIR + "_new"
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
        exe = _cavern_pick(root)
        if not exe:
            raise _CavernBad("нет CavernizeGUI.exe")
        why_ = _cavern_new_bad(root, exe)
        if why_:
            raise _CavernBad(why_)
        d_ = os.path.dirname(exe)
        files = {os.path.relpath(os.path.join(d_, f), root).replace(os.sep, "/"): os.path.getsize(os.path.join(d_, f))
                 for f in sorted(os.listdir(d_)) if os.path.isfile(os.path.join(d_, f)) and f != CAVERN_MANIFEST}
        with open(os.path.join(root, CAVERN_MANIFEST), "w", encoding="utf-8") as f:
            json.dump({"exe": os.path.relpath(exe, root).replace(os.sep, "/"), "version": ver or "",
                       "installed": time.strftime("%Y-%m-%d %H:%M:%S"), "files": files}, f, ensure_ascii=False,
                      indent=1)
        rel_exe = os.path.relpath(exe, root)
        for k_ in range(5 if IS_WIN else 1):
            try:
                dir_swap(root, CAVERN_DIR)
                break
            except OSError as ex:
                if k_ == (4 if IS_WIN else 0):
                    raise _CavernBusy(f"папка {CAVERN_DIR} занята (идёт раскрытие DD+ Atmos или открыт Cavernize?) — "
                                      f"закройте его и повторите: {ex}")
                time.sleep(1)
    finally:
        shutil.rmtree(new_, ignore_errors=True)
    if ver is not None:
        _vers_save("cavernize", ver)
    return os.path.join(CAVERN_DIR, rel_exe)


def cavern_pick(exe_path):
    src = os.path.dirname(os.path.abspath(exe_path))

    def fill(d_):
        shutil.copytree(src, os.path.join(d_, os.path.basename(src) or "Cavernize"),
                        ignore=shutil.ignore_patterns(CAVERN_MANIFEST))
    fh, _w = _cavern_lock(lambda m: None, wait=0)
    try:
        p = _cavern_install(fill)
    finally:
        _cavern_unlock(fh)
    _vers_save("cavernize", None)
    return p


def cavern_state_text():
    p = cavern_exe()
    return p and os.path.dirname(p)


def cavern_version(p=None):
    try:
        return _vers_load().get("cavernize")
    except Exception:
        return None


def cavern_latest():
    try:
        r = next((x for x in _gh_releases(CAVERN_REPO, 10) if not x.get("prerelease")), {})
        return (r.get("tag_name") or "").lstrip("v") or None
    except Exception:
        return None


def _cavern_dl_dir():
    return os.path.join(TOOLS, "_download_cavern")


def _cavern_lock(log, wait=1800):
    try:
        os.makedirs(TOOLS, exist_ok=True)
        fh = open(os.path.join(TOOLS, "cavern_install.lock"), "a+b")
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
                raise _CavernBusy("Cavernize сейчас скачивается заново (другое окно AtmosDub) — повторите, когда "
                                  "закончит")
            if not busy_ or time.time() - t0 > wait:
                fh.close()
                return None, waited
            if not waited:
                log("Cavernize сейчас ставит другое окно AtmosDub — жду, пока закончит…")
                waited = True
            time.sleep(0.5)


def _cavern_unlock(fh):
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


def _cavern_mark_time():
    try:
        return os.path.getmtime(os.path.join(CAVERN_DIR, CAVERN_MANIFEST))
    except OSError:
        return None


def download_cavern(progress, log, open_page=True):
    m0 = _cavern_mark_time()
    fh, waited = _cavern_lock(log)
    try:
        m1 = _cavern_mark_time()
        if waited and m1 is not None and m1 != m0 and cavern_files_ok():
            log("Cavernize только что поставлен заново другим окном AtmosDub — второй раз не скачиваю")
            r = True
        else:
            r = _download_cavern_files(progress, log, open_page)
        if not IS_WIN and not find_pwsh():
            try:
                download_pwsh(progress, log)
            except Cancelled:
                raise
            except Exception as ex:
                log(f"PowerShell не скачан ({ex}) — скачается при первом раскрытии DD+ Atmos")
    finally:
        _cavern_unlock(fh)
    return r


def _download_cavern_files(progress, log, open_page=True):
    try:
        rels = _gh_releases(CAVERN_REPO, 10)
    except Exception as ex:
        rels = []
        log(f"GitHub недоступен: {ex}")
    for r in rels:
        if r.get("prerelease"):
            continue
        for a in r.get("assets", []):
            if re.search(r"(?i)cavernize", a["name"]) and a["name"].lower().endswith(".zip"):
                tmpd = _cavern_dl_dir()
                shutil.rmtree(tmpd, ignore_errors=True)
                os.makedirs(tmpd, exist_ok=True)
                try:
                    arc = http_download(a["browser_download_url"], os.path.join(tmpd, a["name"]), progress, log,
                                        f"Cavernize {r.get('tag_name', '')}")

                    def fill(d_):
                        log("Распаковываю…")
                        _extract(arc, d_)
                        os.remove(arc)
                    try:
                        _cavern_install(fill, (r.get("tag_name") or "").lstrip("v"))
                    except _CavernBad as ex:
                        log(f"  архив {a['name']} не подошёл: {ex} — пробую сайт Cavern")
                        break
                    log(f"Готово: Cavernize {r.get('tag_name', '')} → {CAVERN_DIR}")
                    return True
                finally:
                    shutil.rmtree(tmpd, ignore_errors=True)
    try:
        if _download_cavern_site(progress, log):
            return True
    except (_CavernBusy, Cancelled):
        raise
    except Exception as ex:
        log(f"Сайт Cavern: {ex}")
    if not open_page:
        raise RuntimeError("скачать Cavernize не удалось (ни с GitHub, ни с сайта Cavern); страница загрузок "
                           f"Cavern: {CAVERN_PAGE}")
    open_system(CAVERN_PAGE)
    raise RuntimeError("скачать Cavernize не удалось — открыта страница загрузок Cavern: скачайте «Cavernize — "
                       f"Download portable (Windows)» и укажите CavernizeGUI.exe кнопкой «Указать…» в строке Cavernize")


def _http_text(url):
    import urllib.request
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 AtmosDub"}),
                                timeout=60) as r:
        return r.read().decode("utf-8", "replace"), r.geturl()


def _download_cavern_site(progress, log):
    from urllib.parse import urljoin, urlparse, parse_qs
    import urllib.request
    html, base = _http_text(CAVERN_PAGE)
    links = [urljoin(base, h.replace("&amp;", "&")) for h in re.findall(r'href=["\']([^"\']+)["\']', html, re.I)]
    gets = []
    for u in links:
        g_ = (parse_qs(urlparse(u).query).get("get") or [""])[0]
        if "downloading.php" in u and re.search(r"(?i)cavernize", g_) and not re.search(r"(?i)_rt|realtime|split", g_):
            if u not in gets:
                gets.append(u)
    gets.sort(key=lambda u: 0 if re.search(r"(?i)portable|_gui|zip", u) else 1)
    log("Сайт Cavern: страницы загрузки Cavernize — " + (", ".join(gets) or "не найдены"))
    site = "{0.scheme}://{0.netloc}".format(urlparse(base))
    for u in gets:
        g_ = (parse_qs(urlparse(u).query).get("get") or ["cavernize"])[0]
        files = []
        h2, b2 = "", u
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 AtmosDub"}),
                                        timeout=60) as r:
                ct = (r.headers.get("Content-Type") or "").lower()
                b2 = r.geturl()
                if "html" not in ct:
                    files.append(b2)
                else:
                    h2 = r.read().decode("utf-8", "replace")
        except Cancelled:
            raise
        except Exception as ex:
            log(f"  {u}: {ex}")
            continue
        if h2:
            try:
                open(os.path.join(logs_dir(), f"cavern_{g_}.html"), "w", encoding="utf-8").write(
                    f"<!-- {version_line()} — копия страницы {u}, {time.strftime('%Y-%m-%d %H:%M:%S')} -->\n" + h2)
            except Exception:
                pass
            for x in re.findall(r"""(?:href|src|url|location(?:\.href)?)\s*[=:(]\s*["']?([^"'\s<>()]+)""", h2, re.I):
                x = x.replace("&amp;", "&")
                if re.search(r"(?i)content/downloads/|\.(zip|7z|exe)(\?|$)", x) and \
                        not re.search(r"(?i)\.(png|jpe?g|svg|css|js|ico)(\?|$)", x):
                    files.append(urljoin(b2, x))
            for x in re.findall(r"""["'(]([^"'()\s<>]*content/downloads/[^"'()\s<>]+)""", h2, re.I):
                files.append(urljoin(b2, x))
        files += [f"{site}/content/downloads/{g_}.zip", f"{site}/content/downloads/{g_}.7z"]
        seen = []
        for f_ in files:
            if f_ in seen:
                continue
            seen.append(f_)
            if _cavern_try_file(f_, progress, log, html):
                return True
    return False


def _cavern_try_file(url, progress, log, page_html):
    tmpd = _cavern_dl_dir()
    shutil.rmtree(tmpd, ignore_errors=True)
    os.makedirs(tmpd, exist_ok=True)
    try:
        dst = os.path.join(tmpd, "cavernize.bin")
        try:
            http_download(url, dst, progress, log, "Cavernize")
        except Cancelled:
            raise
        except Exception as ex:
            log(f"  {url}: {ex}")
            return False
        head = open(dst, "rb").read(8)
        name = os.path.basename(url.split("?")[0]).lower()
        if head[:2] == b"PK":
            arc = dst[:-4] + ".zip"
        elif head[:6] == b"7z\xbc\xaf\x27\x1c":
            arc = dst[:-4] + ".7z"
        elif head[:2] == b"MZ":
            if re.search(r"setup|install", name):
                log(f"  {url}: это установщик Windows — нужен переносной вариант")
                return False
            if not IS_WIN:
                log(f"  {url}: одна программа CavernizeGUI.exe без библиотек — в Linux нужен архив с ними")
                return False
            arc = None
        else:
            log(f"  {url}: не архив и не программа (скачалась страница)")
            return False

        def fill(d_):
            if arc:
                os.replace(dst, arc)
                log("Распаковываю…")
                _extract(arc, d_)
                os.remove(arc)
            else:
                shutil.move(dst, os.path.join(d_, "CavernizeGUI.exe"))
        m = re.search(r"Cavernize\s+(\d+(?:\.\d+)+)", page_html)
        try:
            _cavern_install(fill, m.group(1) if m else "")
        except _CavernBad as ex:
            log(f"  {url}: {ex}")
            return False
        log(f"Готово: Cavernize{' ' + m.group(1) if m else ''} → {CAVERN_DIR}")
        return True
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)


CAVERN_LFE_LAG = 577


def _lfe_index(atmos):
    try:
        t_ = open(atmos, encoding="utf-8").read()
        bed = re.search(r"bedInstances:(.*?)(?:^\s*objects:|\Z)", t_, re.M | re.S)
        ch = re.findall(r"channel:\s*(\w+)", bed.group(1)) if bed else []
        return ch.index("LFE") if "LFE" in ch else None
    except Exception:
        return None


def _lfe_lag(ec3, caf, k_lfe, check=lambda: None):
    ff = find_tool("ffmpeg", load_settings())
    if not ff or not ec3 or not os.path.isfile(ec3):
        return None
    with open(ec3, "rb") as f:
        h = f.read(8)
    if h[:2] != b"\x0b\x77":
        return None
    fr = (((h[2] & 7) << 8 | h[3]) + 1) * 2
    nfr = os.path.getsize(ec3) // fr
    size = os.path.getsize(caf)
    with open(caf, "rb") as f:
        head = f.read(4096)
        off = head.index(b"data") + 16
        ch = struct.unpack(">I", head[head.index(b"desc") + 12 + 24:][:4])[0]
        be = not struct.unpack(">I", head[head.index(b"desc") + 12 + 12:][:4])[0] & 2

        def rd(a, m):
            f.seek(off + a * 3 * ch)
            b_ = np.frombuffer(f.read(m * 3 * ch), np.uint8).reshape(-1, ch, 3)
            b_ = b_[:, :, ::-1] if be else b_
            return (b_[:, :, 2].astype(np.int8).astype(np.int32) * 65536 + b_[:, :, 1].astype(np.int32) * 256
                    + b_[:, :, 0]).astype(np.float64) / 8388608
        W = 400
        tot = min(nfr, (size - off) // (3 * ch) // 1536)
        W = min(W, tot - 8)
        if W < 60:
            return None
        pos = sorted({int(p) for p in np.linspace(2, tot - W - 4, 12)})
        en = []
        for p in pos:
            check()
            en.append((float((rd(p * 1536, W * 1536)[:, k_lfe] ** 2).mean()), p))
        en = sorted(en, reverse=True)[:3]
        res = []
        N = 1 << 20
        fq = np.fft.rfftfreq(N, 1 / 48000)
        sub = (fq >= 20) & (fq <= 110)
        for e_, p in en:
            if e_ < 1e-7:
                continue
            x = rd(p * 1536, W * 1536)
            with open(ec3, "rb") as g:
                g.seek((p - 2) * fr)
                raw = g.read((W + 4) * fr)
            o = subprocess.run([ff, "-v", "error", "-drc_scale", "0", "-f", "eac3", "-i", "-", "-f", "f32le", "-"], input=raw,
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, **({"creationflags": 0x08000000} if IS_WIN else {})).stdout
            c = np.frombuffer(o, "<f4")
            if len(c) % 6 or len(c) < W * 1536 * 6:
                continue
            c = c.reshape(-1, 6).astype(np.float64)[:W * 1536]

            def lag(A, B):
                t_ = np.fft.irfft(A * np.conj(B), N)
                i_ = int(np.argmax(t_))
                return (i_ if i_ < N // 2 else i_ - N), \
                    float(t_[i_] * N / 2 / np.sqrt(np.sum(np.abs(A) ** 2) * np.sum(np.abs(B) ** 2) + 1e-30))
            l0, q0 = lag(np.fft.rfft(x[:, k_lfe], N) * sub, np.fft.rfft(c[:, 3], N) * sub)
            C_ = [np.fft.rfft(c[:, j], N) for j in (0, 1, 2)]
            e = (x ** 2).mean(0)
            e[k_lfe] = 0
            best = (0, 0.0)
            for k in np.argsort(-e)[:5]:
                check()
                if e[k] > 1e-9:
                    X_ = np.fft.rfft(x[:, k], N)
                    best = max(best, *(lag(X_, v) for v in C_), key=lambda v: v[1])
            if q0 > 0.8 and best[1] > 0.6:
                res.append(best[0] - l0)
    return int(np.median(res)) if res and max(res) - min(res) <= 96 else None


def _cavern_finish(src, atmos, log, check=lambda: None):
    k = _lfe_index(atmos)
    lag = 0
    if k is not None:
        try:
            lag = _lfe_lag(src, atmos + ".audio", k, check)
        except Cancelled:
            raise
        except Exception:
            lag = None
        if lag is None:
            lag = CAVERN_LFE_LAG
        if not 0 < lag < 4800:
            lag = 0
    if _caf_le_to_be(atmos + ".audio", k, lag, check):
        log("  Мастер Cavernize: звук переведён в big-endian (как у truehdd)")
        if lag:
            log(f"  Мастер Cavernize: сабвуфер шёл раньше остального звука на {lag / 48:.1f} мс — выровнен")


def _caf_le_to_be(path, k_lfe=None, lag=0, check=lambda: None):
    size = os.path.getsize(path)
    with open(path, "r+b") as f:
        p, desc, off, n, flags, ch = 8, None, None, 0, 0, 0
        while p < size:
            f.seek(p)
            t = f.read(4)
            sz = struct.unpack(">q", f.read(8))[0]
            if t == b"desc":
                desc = p + 12
                f.seek(desc)
                rate, fmt, flags, bpp, fpp, ch, bpc = struct.unpack(">d4sIIIII", f.read(32))
                if fmt != b"lpcm" or bpc != 24:
                    raise RuntimeError(f"Cavernize записал не тот формат ({fmt}, {bpc} бит)")
            if t == b"data":
                if sz < 0:
                    sz = size - p - 12
                off, n = p + 12 + 4, sz - 4
                break
            p += 12 + sz
        if desc is None or off is None:
            raise RuntimeError("Cavernize: в CAF нет описания или данных")
        if not flags & 2:
            return False
        blk = 3 * ch * 48000 * 8
        tail = np.zeros((lag, 3), np.uint8)
        a, end = off, off + n - (n % (3 * ch))
        while a < end:
            check()
            m = min(blk, end - a)
            f.seek(a)
            b = np.frombuffer(f.read(m), np.uint8).reshape(-1, 3)[:, ::-1].copy()
            if lag and k_lfe is not None:
                v = b.reshape(-1, ch, 3)
                z = np.concatenate([tail, v[:, k_lfe]])
                v[:, k_lfe] = z[:len(v)]
                tail = z[len(v):].copy()
            f.seek(a)
            f.write(b.tobytes())
            a += m
        f.seek(desc + 12)
        f.write(struct.pack(">I", flags & ~2))
        f.flush()
        os.fsync(f.fileno())
    return True


def _meta_fill_samplepos(path, check=lambda: None):
    tmp = path + ".tmp"
    cur = None
    with open(path, encoding="utf-8") as fi, open(tmp, "w", encoding="utf-8", newline="\n") as fo:
        pend = None
        for n_, line in enumerate(fi):
            if n_ % 50000 == 0:
                check()
            m = re.match(r"(\s*)-\s*ID:\s*\d+", line)
            if m:
                if pend is not None:
                    fo.write(pend[0])
                    if cur is not None:
                        fo.write(pend[1] + f"  samplePos: {cur}\n")
                pend = (line, m.group(1))
                continue
            if pend is not None:
                ms = re.match(r"\s*samplePos:\s*(\d+)", line)
                fo.write(pend[0])
                if ms:
                    cur = int(ms.group(1))
                elif cur is not None:
                    fo.write(pend[1] + f"  samplePos: {cur}\n")
                pend = None
            fo.write(line)
        if pend is not None:
            fo.write(pend[0])
            if cur is not None:
                fo.write(pend[1] + f"  samplePos: {cur}\n")
        fo.flush()
        os.fsync(fo.fileno())
    os.replace(tmp, path)


def _cavern_log_save(atmos, text):
    d_ = os.path.dirname(os.path.abspath(atmos))
    if os.path.basename(d_) == "мастер":
        d_ = logs_dir()
    lg_ = os.path.join(d_, "cavern_log.txt")
    try:
        os.makedirs(d_, exist_ok=True)
        with open(lg_, "w", encoding="utf-8") as f:
            f.write(f"{version_line()} — вывод Cavernize\n\n" + text)
    except Exception:
        return ""
    return f"\n(полный вывод — {lg_})"


def _hide_windows_of(pid, stop):
    try:
        import ctypes
        from ctypes import wintypes
        u32 = ctypes.windll.user32
        proto = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def cb(h, _):
            p_ = wintypes.DWORD()
            u32.GetWindowThreadProcessId(h, ctypes.byref(p_))
            if p_.value == pid and u32.IsWindowVisible(h):
                u32.ShowWindow(h, 0)
            return True
        f = proto(cb)
        t0 = time.time()
        while not stop.is_set():
            u32.EnumWindows(f, 0)
            stop.wait(0.02 if time.time() - t0 < 10 else 0.2)
    except Exception:
        pass



_CAV_EXC = re.compile(r"TypeLoadException|FileNotFoundException|FileLoadException|MissingMethodException|"
                      r"MissingFieldException|BadImageFormatException|ReflectionTypeLoadException|"
                      r"Could not load (?:type|file or assembly)|Method not found|Field not found")
_CAV_ASM = re.compile(r"(?i)assembly '(?:Cavern|VoidX)|'(?:[\w`.<>\[\], ]*\s)?(?:Cavern|VoidX)[\w`]*\.")


def _cavern_broken_line(txt):
    for ln in (txt or "").splitlines():
        if re.search(r"Could not find (?:file|a part of the path)", ln):
            continue
        if _CAV_EXC.search(ln) and _CAV_ASM.search(ln):
            ln = re.sub(r"^\s*(?:ATMOSDUB_ERROR\s+|Unhandled exception\.\s*)+", "", ln.strip())
            ln = re.sub(r'^(?:System\.Management\.Automation\.)?MethodInvocationException: Exception calling "[^"]*" '
                        r'with "\d+" argument\(s\): "(.*)"$', r"\1", ln).rstrip(".")
            return ln[:300] + ("…" if len(ln) > 300 else "")
    return None


class _CavernBroken(RuntimeError):
    def __init__(self, msg, head, lg):
        super().__init__(msg)
        self.head, self.lg = head, lg


_CAV_FIX = {"state": None, "err": "", "gen": 0, "th": None, "frac": None, "log": []}
_CAV_FIX_LOCK = threading.Lock()


def _cavern_broken_text(ex, why):
    return (f"Cavernize не раскрыл DD+ Atmos: Cavernize установлен с ошибкой — в папке {CAVERN_DIR} похоже "
            f"смешаны файлы разных версий (ошибка .NET: {ex.head}).\n{why}\n\nЧто сделать: основная программа → "
            "«Инструменты» → «Cavernize» → «Скачать». Если не поможет — закройте AtmosDub, удалите папку "
            f"{CAVERN_DIR} и скачайте Cavernize снова.{ex.lg}")


def _cavern_reinstall_job():
    def lg(m):
        _CAV_FIX["log"].append(str(m))
    try:
        download_cavern(lambda f: _CAV_FIX.__setitem__("frac", f), lg, open_page=False)
        if not find_cavernize():
            raise RuntimeError("после скачивания CavernizeGUI.exe не найден")
        with _CAV_FIX_LOCK:
            _CAV_FIX.update(state="ok", gen=_CAV_FIX["gen"] + 1)
        res = "Cavernize скачан заново"
    except BaseException as ex:
        with _CAV_FIX_LOCK:
            _CAV_FIX.update(state="fail", err=str(ex).strip() or type(ex).__name__)
        res = f"Cavernize заново не скачан: {_CAV_FIX['err']}"
    try:
        act_log("Cavernize", res)
    except Exception:
        pass


def _cavern_reinstall(ex, gen0, R, log, prog):
    with _CAV_FIX_LOCK:
        st = _CAV_FIX["state"]
        if st is None:
            log("  ! Cavernize был установлен с ошибкой (смешаны файлы разных версий) — скачиваю заново…")
            log(f"    ({ex.head})")
            _CAV_FIX.update(state="run", frac=None, log=[])
            _CAV_FIX["th"] = threading.Thread(target=_cavern_reinstall_job, daemon=True, name="переустановка Cavernize")
            _CAV_FIX["th"].start()
        elif st == "run":
            log("  ! Cavernize установлен с ошибкой — он уже скачивается заново (для другой дорожки или окна), жду…")
        elif st == "ok" and _CAV_FIX["gen"] != gen0:
            log("  Cavernize уже скачан заново — повторяю раскрытие DD+ Atmos")
            return
        elif st == "ok":
            raise RuntimeError(_cavern_broken_text(ex, "Cavernize уже скачивался заново в этом запуске AtmosDub, "
                                                       "но ошибка осталась.")) from None
        else:
            raise RuntimeError(_cavern_broken_text(ex, "Скачать его заново в этом запуске AtmosDub не удалось: "
                                                       f"{_CAV_FIX['err']}")) from None
        th = _CAV_FIX["th"]
    k_ = len(_CAV_FIX["log"]) if st == "run" else 0
    while th.is_alive():
        R.check()
        while k_ < len(_CAV_FIX["log"]):
            log("    " + _CAV_FIX["log"][k_])
            k_ += 1
        f_ = _CAV_FIX["frac"]
        prog(f_, "Cavernize установлен с ошибкой — скачиваю заново" + (f", {int(f_ * 100)} %" if f_ else "…"))
        th.join(0.3)
    while k_ < len(_CAV_FIX["log"]):
        log("    " + _CAV_FIX["log"][k_])
        k_ += 1
    R.check()
    if _CAV_FIX["state"] != "ok":
        raise RuntimeError(_cavern_broken_text(ex, f"Скачать его заново не удалось: {_CAV_FIX['err']}")) from None
    log("  Cavernize скачан заново — повторяю раскрытие DD+ Atmos")


def cavern_decode(src_ec3, atmos, R, log, prog=lambda *a: None, dur=0):
    gen0 = _CAV_FIX["gen"]
    try:
        return _cavern_decode_once(src_ec3, atmos, R, log, prog, dur)
    except _CavernBroken as ex:
        _cavern_reinstall(ex, gen0, R, log, prog)
    try:
        return _cavern_decode_once(src_ec3, atmos, R, log, prog, dur)
    except _CavernBroken as ex:
        raise RuntimeError(_cavern_broken_text(ex, "Скачанный заново Cavernize выдал ту же ошибку.")) from None


def _cavern_decode_once(src_ec3, atmos, R, log, prog, dur):
    exe = find_cavernize()
    if not exe:
        raise RuntimeError("Cavernize не установлен («Инструменты» → «Cavernize»)")
    for f_ in (atmos, atmos + ".audio", atmos + ".metadata"):
        try:
            os.remove(f_)
        except Exception:
            pass
    if not IS_WIN:
        return _cavern_decode_native(exe, src_ec3, atmos, R, log, prog, dur)
    cmd = [exe, "-i", src_ec3, "-format", "DAMF", "-f24", "-o", atmos]
    log("  $ " + " ".join(f'"{x}"' if " " in x else x for x in cmd))
    si = None
    if IS_WIN:
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0
    p = R.spawn(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=os.path.dirname(exe),
                **({"startupinfo": si} if si else {}))
    out = []
    t0 = time.time()
    hide_stop = threading.Event()
    if IS_WIN:
        threading.Thread(target=_hide_windows_of, args=(p.pid, hide_stop), daemon=True).start()
    try:
        def rd():
            for b in iter(p.stdout.readline, b""):
                out.append(b.decode("utf-8", "replace"))
        th = threading.Thread(target=rd, daemon=True)
        th.start()
        audio = atmos + ".audio"
        while p.poll() is None:
            R.check()
            try:
                if dur:
                    prog(min(0.99, os.path.getsize(audio) / (dur * 48000 * 48)), "Cavernize: DD+ Atmos → объекты")
            except Exception:
                prog(None, "Cavernize: DD+ Atmos → объекты")
            time.sleep(1)
        th.join(5)
    finally:
        hide_stop.set()
        R.release(p)
    if R.killed_by_stop(p):
        raise Cancelled()
    txt = "".join(out)
    if p.returncode != 0 or not os.path.exists(atmos + ".audio") or not os.path.exists(atmos + ".metadata"):
        lg_ = _cavern_log_save(atmos, txt)
        bad_ = _cavern_broken_line(txt)
        if bad_:
            raise _CavernBroken("Cavernize не раскрыл DD+ Atmos:\n" + txt[-800:] + lg_, bad_, lg_)
        raise RuntimeError("Cavernize не раскрыл DD+ Atmos:\n" + txt[-800:] + lg_)
    log(f"  Cavernize: объекты раскрыты за {fmt_dur_short(time.time() - t0)}")
    _cavern_finish(src_ec3, atmos, log, R.check)
    _meta_fill_samplepos(atmos + ".metadata", R.check)
    return True



def _cavern_net_major(exe):
    d_ = os.path.dirname(exe)
    if os.path.exists(os.path.join(d_, "coreclr.dll")) or os.path.exists(os.path.join(d_, "hostfxr.dll")):
        return None
    try:
        rc = json.load(open(os.path.splitext(exe)[0] + ".runtimeconfig.json", encoding="utf-8-sig"))
        ro = rc.get("runtimeOptions") or {}
        fws = ro.get("frameworks") or [ro.get("framework") or {}]
        for fw in fws:
            if fw.get("name") == "Microsoft.WindowsDesktop.App":
                return int(str(fw.get("version", "8")).split(".")[0])
        if fws and fws[0].get("version"):
            return int(str(fws[0]["version"]).split(".")[0])
    except Exception:
        pass
    return 8


def _cavern_env(wine):
    prefix = _wine_prefix(wine) + "-cavern"
    os.makedirs(prefix, exist_ok=True)
    env = dict(os.environ, WINEPREFIX=prefix, WINEDEBUG="-all",
               WINEDLLOVERRIDES="mshtml=;winemenubuilder.exe=d")
    env.pop("WINEARCH", None)
    return prefix, env


def _cavern_dotnet(wine, exe, R, log, prog):
    import glob as _g
    major = _cavern_net_major(exe)
    prefix, env = _cavern_env(wine)
    if major is None:
        return env
    have = _g.glob(os.path.join(_g.escape(prefix), "drive_c", "Program Files", "dotnet", "shared",
                                "Microsoft.WindowsDesktop.App", f"{major}.*"))
    if have:
        return env
    url = f"https://aka.ms/dotnet/{major}.0/windowsdesktop-runtime-win-x64.exe"
    inst = os.path.join(TOOLS, "_download", f"windowsdesktop-runtime-{major}-win-x64.exe")
    log(f"  Cavernize в Linux: нужна среда Microsoft .NET {major} Desktop — ставлю в папку Wine {prefix} "
        "(один раз, ≈ 60 МБ)")
    prog(None, f"Cavernize: скачиваю .NET {major} для Wine")
    http_download(url, inst, lambda f: prog(f, f"Cavernize: скачиваю .NET {major}"), log, f".NET {major} Desktop")
    try:
        prog(None, f"Cavernize: ставлю .NET {major} в Wine (несколько минут)")
        p = R.spawn([wine, inst, "/install", "/quiet", "/norestart"], env=env, stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT)
        out = []
        th = threading.Thread(target=lambda: out.extend(iter(p.stdout.readline, b"")), daemon=True)
        th.start()
        try:
            while p.poll() is None:
                R.check()
                time.sleep(1)
        finally:
            R.release(p)
        th.join(5)
        txt = b"".join(out).decode("utf-8", "replace")
    finally:
        try:
            os.remove(inst)
        except Exception:
            pass
    if not _g.glob(os.path.join(_g.escape(prefix), "drive_c", "Program Files", "dotnet", "shared",
                                "Microsoft.WindowsDesktop.App", f"{major}.*")):
        if "ld-linux" in txt or "could not load" in txt or "cannot execute" in txt:
            raise _WineBroken(txt.strip()[-300:])
        raise RuntimeError(f"среда .NET {major} в Wine не встала (код {p.returncode}): {txt.strip()[-400:]}")
    log(f"  .NET {major} Desktop в Wine установлен")
    return env


def _cavern_decode_wine(exe, src_ec3, atmos, R, log, prog, dur):
    wines = find_wines()
    if not wines:
        raise RuntimeError("для Cavernize в Linux нужен Wine — поставьте его (sudo apt install wine64) или "
                           "укажите в «Инструментах»")
    last = None
    for k_, wine in enumerate(wines):
        try:
            env = _cavern_dotnet(wine, exe, R, log, prog)
            return _cavern_run_wine(wine, env, exe, src_ec3, atmos, R, log, prog, dur)
        except _WineBroken as ex:
            last = ex
            log(f"  ! Wine {wine} не запускает программы Windows: {ex}")
            if k_ + 1 < len(wines):
                log("  Пробую другой Wine…")
    raise RuntimeError(f"ни один найденный Wine не запустил Cavernize: {last}")


def _cavern_run_wine(wine, env, exe, src_ec3, atmos, R, log, prog, dur, invariant=False):
    env = dict(env, DOTNET_SYSTEM_GLOBALIZATION_USENLS="1")
    if invariant:
        env["DOTNET_SYSTEM_GLOBALIZATION_INVARIANT"] = "1"
    for f_ in (atmos, atmos + ".audio", atmos + ".metadata"):
        try:
            os.remove(f_)
        except Exception:
            pass
    _cavern_wpf_soft(wine, env)
    cmd = [wine, exe, "-i", wine_path(src_ec3), "-format", "DAMF", "-f24", "-o", wine_path(atmos)]
    log(f"  Cavernize через {wine_version(wine)} (окно Cavernize в Linux видно — его не закрывайте)")
    log("  $ " + " ".join(f'"{x}"' if " " in x else x for x in cmd))
    p = R.spawn(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=os.path.dirname(exe), env=env)
    out = []
    t0 = time.time()
    th = threading.Thread(target=lambda: [out.append(b.decode("utf-8", "replace"))
                                          for b in iter(p.stdout.readline, b"")], daemon=True)
    th.start()
    audio = atmos + ".audio"
    try:
        while p.poll() is None:
            try:
                R.check()
            except BaseException:
                p.kill()
                _wineserver_kill(wine, env)
                raise
            try:
                if dur:
                    prog(min(0.99, os.path.getsize(audio) / (dur * 48000 * 48)), "Cavernize: DD+ Atmos → объекты")
            except Exception:
                prog(None, "Cavernize: DD+ Atmos → объекты")
            time.sleep(1)
        th.join(5)
    finally:
        R.release(p)
    if R.killed_by_stop(p):
        _wineserver_kill(wine, env)
        raise Cancelled()
    txt = "".join(out)
    if not os.path.exists(atmos + ".audio") or not os.path.exists(atmos + ".metadata"):
        bad_ = _cavern_broken_line(txt)
        if bad_:
            _wineserver_kill(wine, env)
            lg_ = _cavern_log_save(atmos, txt)
            raise _CavernBroken(f"Cavernize не раскрыл DD+ Atmos:\n{bad_}{lg_}", bad_, lg_)
        if not txt.strip() or "ld-linux" in txt or "could not load" in txt:
            raise _WineBroken(txt.strip()[-300:] or f"код {p.returncode}")
        if not invariant and re.search(r"(?i)libicu|u_charsToUChars|ICU", txt):
            _wineserver_kill(wine, env)
            log("  .NET в Wine не работает с ICU — повтор Cavernize без языковых данных (invariant)")
            return _cavern_run_wine(wine, env, exe, src_ec3, atmos, R, log, prog, dur, invariant=True)
        lg_ = _cavern_log_save(atmos, txt)
        lines_ = [ln for ln in txt.splitlines() if ln.strip() and not ln.strip().startswith("at ")
                  and "wineserver:" not in ln]
        head_ = "\n".join(lines_[:8])[:900]
        raise RuntimeError(f"Cavernize не раскрыл DD+ Atmos:\n{head_}{lg_}")
    _wineserver_kill(wine, env)
    log(f"  Cavernize: объекты раскрыты за {fmt_dur_short(time.time() - t0)}")
    _cavern_finish(src_ec3, atmos, log, R.check)
    _meta_fill_samplepos(atmos + ".metadata", R.check)
    try:
        s_ = load_settings()
        if s_.get("wine_ok") != wine:
            s_["wine_ok"] = wine
            save_settings(s_)
    except Exception:
        pass
    return True


def _cavern_wpf_soft(wine, env):
    mark = os.path.join(env["WINEPREFIX"], ".atmosdub_wpf_soft")
    if os.path.exists(mark):
        return
    try:
        subprocess.run([wine, "reg", "add", r"HKCU\Software\Microsoft\Avalon.Graphics", "/v",
                        "DisableHWAcceleration", "/t", "REG_DWORD", "/d", "1", "/f"], env=env, timeout=120,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        open(mark, "w").write("1")
    except Exception:
        pass



PWSH_DIR = os.path.join(TOOLS, "pwsh")
PWSH_REPO = "PowerShell/PowerShell"
PWSH_FALLBACK = ("v7.4.6", "powershell-7.4.6-linux-x64.tar.gz")

CAVERN_NATIVE_CS = r"""
using System;
using Cavern;
using Cavern.CavernSettings;
using Cavern.Channels;
using Cavern.Format;
using Cavern.Format.Common;
using Cavern.Format.Environment;
using Cavernize.Logic.Models;
using Cavernize.Logic.Models.RenderTargets;

public static class AtmosDubCavern {
    public static int Run(string input, string output) {
        AudioFile file = new AudioFile(input);
        CavernizeTrack track = null;
        foreach (CavernizeTrack t in file.Tracks) {
            if (t.Supported) { track = t; break; }
        }
        if (track == null) {
            System.Console.WriteLine("ATMOSDUB_ERROR no supported audio track in the file");
            return 2;
        }
        System.Console.WriteLine("ATMOSDUB_TRACK " + track.Codec + ", objects: " + track.Renderer.HasObjects +
                          ", " + track.SampleRate + " Hz, " + track.Length + " samples");
        Listener listener = new Listener();
        listener.UpdateRate = 64;
        listener.AudioQuality = QualityModes.Perfect;
        RenderTarget target = new RenderTarget("5.1.2", ChannelPrototype.ref512);
        target.Apply(false);
        listener.Volume = track.Renderer.HasObjects ? target.GetSafeGain() : 1f;
        listener.SampleRate = track.SampleRate;
        listener.DetachAllSources();
        track.Attach(listener, new UpmixingSettings(true));
        EnvironmentWriter writer = EnvironmentWriter.Create(output, Codec.DAMF, listener, track.Length,
                                                            BitDepth.Int24, track.Renderer);
        long done = 0;
        int last = -1;
        while (done < track.Length) {
            writer.WriteNextFrame();
            done += listener.UpdateRate;
            int pct = (int)(System.Math.Min(done, track.Length) * 100 / track.Length);
            if (pct != last) {
                last = pct;
                System.Console.WriteLine("ATMOSDUB_PROGRESS " + pct);
            }
        }
        writer.Dispose();
        file.Dispose();
        System.Console.WriteLine("ATMOSDUB_DONE");
        return 0;
    }
}
"""

CAVERN_NATIVE_PS1 = r"""
param([string]$CavernDir, [string]$In, [string]$Out, [string]$Src)
$ErrorActionPreference = 'Stop'
try {
    $dlls = @('Cavern.dll', 'Cavern.Format.dll', 'Cavern.QuickEQ.dll', 'Cavern.QuickEQ.Format.dll', 'Cavernize.Logic.dll') |
        ForEach-Object { Join-Path $CavernDir $_ } | Where-Object { Test-Path -LiteralPath $_ }
    foreach ($d in $dlls) { Add-Type -LiteralPath $d }
    # 1.51.50: библиотеки Cavernize собраны под .NET 8, PowerShell может быть новее (7.7 — .NET 11): сборщик даёт
    # предупреждение CS1701 «Assuming assembly reference … matches identity …» — безвредно, но без -IgnoreWarnings
    # Add-Type считает его ошибкой. Со своим списком ссылок Add-Type не берёт стандартные — System.Console и др.
    # добавлены явно (проверено на Деке: pwsh 7.7.1, сэмпл «IT Welcome to Derry», 1 мин за 20 с)
    Add-Type -TypeDefinition (Get-Content -LiteralPath $Src -Raw) -ReferencedAssemblies ($dlls + @('System.Console', 'System.Runtime', 'netstandard')) -IgnoreWarnings
    $code = [AtmosDubCavern]::Run($In, $Out)
    exit $code
} catch {
    Write-Output ("ATMOSDUB_ERROR " + $_.Exception.ToString())
    exit 1
}
"""


def find_pwsh():
    p = os.path.join(PWSH_DIR, "pwsh")
    if os.path.isfile(p):
        return p
    return shutil.which("pwsh")


def download_pwsh(progress, log):
    try:
        rels = _gh_releases(PWSH_REPO, 10)
    except Exception as ex:
        log(f"Список выпусков PowerShell недоступен ({ex}) — беру проверенную версию")
        rels = []
    if not any(re.match(r"^powershell-[\d.]+-linux-x64\.tar\.gz$", a.get("name", ""))
               for r in rels if not r.get("prerelease") for a in r.get("assets", [])):
        rels = [{"tag_name": PWSH_FALLBACK[0], "assets": [{"name": PWSH_FALLBACK[1], "browser_download_url":
                 f"https://github.com/{PWSH_REPO}/releases/download/{PWSH_FALLBACK[0]}/{PWSH_FALLBACK[1]}"}]}]
    for r in rels:
        if r.get("prerelease"):
            continue
        for a in r.get("assets", []):
            if re.match(r"^powershell-[\d.]+-linux-x64\.tar\.gz$", a["name"]):
                tmpd = os.path.join(TOOLS, "_download")
                shutil.rmtree(tmpd, ignore_errors=True)
                os.makedirs(tmpd, exist_ok=True)
                try:
                    arc = http_download(a["browser_download_url"], os.path.join(tmpd, a["name"]), progress, log,
                                        f"PowerShell {r.get('tag_name', '')}")
                    log("Распаковываю…")
                    shutil.rmtree(PWSH_DIR, ignore_errors=True)
                    _extract(arc, PWSH_DIR)
                finally:
                    shutil.rmtree(tmpd, ignore_errors=True)
                p = os.path.join(PWSH_DIR, "pwsh")
                if not os.path.isfile(p):
                    raise RuntimeError("в архиве PowerShell нет программы pwsh")
                os.chmod(p, 0o755)
                log(f"Готово: PowerShell {r.get('tag_name', '')} → {PWSH_DIR}")
                return p
    raise RuntimeError("в выпусках GitHub нет PowerShell для Linux (powershell-…-linux-x64.tar.gz)")


def _cavern_decode_native(exe, src_ec3, atmos, R, log, prog, dur):
    pw = find_pwsh()
    if not pw:
        log("  Cavernize в Linux: нужен PowerShell для Linux (≈ 70 МБ, один раз) — скачиваю")
        pw = download_pwsh(lambda f: prog(f, "Cavernize: скачиваю PowerShell"), log)
    d_ = os.path.join(TOOLS, "cavern_linux")
    os.makedirs(d_, exist_ok=True)
    cs, ps1 = os.path.join(d_, "AtmosDubCavern.cs"), os.path.join(d_, "AtmosDubCavern.ps1")
    open(cs, "w", encoding="utf-8").write(CAVERN_NATIVE_CS)
    open(ps1, "w", encoding="utf-8").write(CAVERN_NATIVE_PS1)
    for f_ in (atmos, atmos + ".audio", atmos + ".metadata"):
        try:
            os.remove(f_)
        except Exception:
            pass
    env = dict(os.environ, DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1", POWERSHELL_TELEMETRY_OPTOUT="1",
               POWERSHELL_UPDATECHECK="Off", DOTNET_CLI_TELEMETRY_OPTOUT="1")
    cmd = [pw, "-NoLogo", "-NoProfile", "-NonInteractive", "-File", ps1,
           "-CavernDir", os.path.dirname(exe), "-In", src_ec3, "-Out", atmos, "-Src", cs]
    log("  Cavernize в Linux (библиотеки Cavern, без окна): " + " ".join(f'"{x}"' if " " in x else x for x in cmd))
    p = R.spawn(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=d_, env=env)
    out = []
    st = {"pct": None}
    t0 = time.time()

    def rd():
        for b in iter(p.stdout.readline, b""):
            ln = b.decode("utf-8", "replace").rstrip()
            out.append(ln)
            m = re.match(r"ATMOSDUB_PROGRESS (\d+)", ln)
            if m:
                st["pct"] = int(m.group(1))
            elif ln.startswith("ATMOSDUB_TRACK"):
                log("  Cavernize: " + ln[15:])
    th = threading.Thread(target=rd, daemon=True)
    th.start()
    try:
        while p.poll() is None:
            R.check()
            if st["pct"] is not None:
                prog(st["pct"] / 100, f"Cavernize: DD+ Atmos → объекты, {st['pct']} %")
            else:
                prog(None, f"Cavernize: подготовка, {int(time.time() - t0)} с")
            time.sleep(1)
        th.join(5)
    finally:
        R.release(p)
    if R.killed_by_stop(p):
        raise Cancelled()
    ok = p.returncode == 0 and os.path.exists(atmos + ".audio") and os.path.exists(atmos + ".metadata")
    if not ok:
        lg_ = _cavern_log_save(atmos, "\n".join(out))
        err = [ln for ln in out if ln.startswith("ATMOSDUB_ERROR")] or \
              [ln for ln in out if ln.strip() and not ln.strip().startswith("at ")]
        bad_ = _cavern_broken_line("\n".join(out))
        if bad_:
            raise _CavernBroken("Cavernize (Linux) не раскрыл DD+ Atmos:\n" + "\n".join(err[:8])[:900] + lg_, bad_, lg_)
        raise RuntimeError("Cavernize (Linux) не раскрыл DD+ Atmos:\n" + "\n".join(err[:8])[:900] + lg_)
    log(f"  Cavernize: объекты раскрыты за {fmt_dur_short(time.time() - t0)}")
    _cavern_finish(src_ec3, atmos, log, R.check)
    _meta_fill_samplepos(atmos + ".metadata", R.check)
    return True
