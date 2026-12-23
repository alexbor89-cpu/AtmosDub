# -*- coding: utf-8 -*-
import os
import re
import sys
import json
import time
import shutil
import socket
import threading
import subprocess
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import quote, unquote

TR_AUDIO_EXT = (".mka", ".ac3", ".eac3", ".ec3", ".dts", ".thd", ".flac", ".wav", ".m4a")


def tr_fmt_size(n):
    for u, k in (("ГБ", 2 ** 30), ("МБ", 2 ** 20), ("КБ", 2 ** 10)):
        if n >= k:
            return f"{n / k:.1f} {u}".replace(".", ",")
    return f"{n} Б"


def tr_parse_time(s):
    s = (s or "").strip().replace(",", ".")
    if not s:
        return None
    try:
        parts = [float(x) for x in s.split(":")]
    except ValueError:
        return None
    if len(parts) > 3 or any(p < 0 for p in parts):
        return None
    sec = 0.0
    for p in parts:
        sec = sec * 60 + p
    return sec


def tr_fmt_time(sec):
    sec = max(0.0, float(sec))
    h, r = divmod(sec, 3600)
    m, s = divmod(r, 60)
    return f"{int(h)}:{int(m):02d}:{s:06.3f}".rstrip("0").rstrip(".")


TR_PY_VER = "3.13"
TR_PY_MAX = (3, 13)
TR_PY_DIR = os.path.join(TOOLS, "torrent_py")
TR_PKGS = ["libtorrent"] + (["libtorrent-windows-dll"] if IS_WIN else [])


def tr_py_exe():
    return os.path.join(TR_PY_DIR, "Scripts", "python.exe") if IS_WIN else os.path.join(TR_PY_DIR, "bin", "python")


def _tr_run(cmd, timeout=1800):
    try:
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=NOWIN, timeout=timeout)
        return r.returncode, r.stdout.decode("utf-8", "replace")
    except Exception as ex:
        return -1, str(ex)


TR_DLL_SNIPPET = ("import os, sys\n"
                  "if os.name == 'nt':\n"
                  "    for _r, _d, _f in os.walk(sys.prefix):\n"
                  "        if any(x.lower().startswith(('libssl', 'libcrypto')) and x.lower().endswith('.dll') for x in _f):\n"
                  "            try:\n"
                  "                os.add_dll_directory(_r)\n"
                  "            except Exception:\n"
                  "                pass\n"
                  "            os.environ['PATH'] = _r + os.pathsep + os.environ.get('PATH', '')\n")


def tr_py_version(exe=None):
    exe = exe or tr_py_exe()
    if not os.path.isfile(exe):
        return None
    rc, out = _tr_run([exe, "-c", TR_DLL_SNIPPET + "import libtorrent; print(libtorrent.__version__)"],
                      timeout=60)
    return out.strip().splitlines()[-1] if rc == 0 and out.strip() else None


def tr_py_install(log=None, upgrade=False):
    uv = _uv_for_pip(log)
    if not uv:
        if log:
            log("не удалось получить установщик uv — свой Python для торрентов не поставить")
        return False
    if upgrade:
        _tr_run([uv, "python", "install", "--reinstall", TR_PY_VER])
    new = None
    exe = tr_py_exe()
    if upgrade or not os.path.isfile(exe):
        if log:
            log(f"ставлю свой Python {TR_PY_VER} для торрентов (один раз, ~30 МБ)…")
        new = TR_PY_DIR + "_new"
        shutil.rmtree(new, ignore_errors=True)
        exe = os.path.join(new, os.path.relpath(tr_py_exe(), TR_PY_DIR))
        rc, out = _tr_run([uv, "venv", "--python", TR_PY_VER, new])
        if rc != 0 or not os.path.isfile(exe):
            shutil.rmtree(new, ignore_errors=True)
            if log:
                log("Python для торрентов не встал: " + (out.strip().splitlines() or ["?"])[-1][:300])
            return False
    rc, out = _tr_run([uv, "pip", "install", "--python", exe] + (["--upgrade"] if upgrade else []) + TR_PKGS)
    try:
        act_log("пакеты", f"libtorrent → {TR_PY_DIR}: код {rc}" + ("" if not rc else "\n" + out[-800:]))
    except Exception:
        pass
    v = tr_py_version(exe)
    if new:
        try:
            if v:
                dir_swap(new, TR_PY_DIR)
                v = tr_py_version()
        except Exception as ex:
            v, out = None, f"прежний не заменился ({ex}) — закройте окно торрента и повторите"
        finally:
            shutil.rmtree(new, ignore_errors=True)
    if log:
        log(f"libtorrent {v} — в своём Python {TR_PY_VER} программы" if v else
            "libtorrent в своём Python не встал: " + (out.strip().splitlines() or ["?"])[-1][:300])
    return bool(v)


class TrRemoteLt:
    remote = True

    def __init__(self, exe):
        self.exe = exe


def tr_libtorrent(log=None, install=True):
    def _dll_dirs():
        if not IS_WIN or not os.path.isdir(LIB):
            return
        for root_, _dirs, files_ in os.walk(LIB):
            if os.path.normcase(root_) == os.path.normcase(LIB):
                _dirs[:] = [d_ for d_ in _dirs if not re.fullmatch(r"cp3\d+(_new)?", d_)]
            if any(f.lower().startswith(("libssl", "libcrypto")) and f.lower().endswith(".dll") for f in files_):
                try:
                    os.add_dll_directory(root_)
                except Exception:
                    pass
                os.environ["PATH"] = root_ + os.pathsep + os.environ.get("PATH", "")

    def _try():
        _dll_dirs()
        if os.path.isdir(LIB) and LIB not in sys.path:
            sys.path.insert(0, LIB)
        import importlib
        importlib.invalidate_caches()
        import libtorrent
        return libtorrent

    def _remote():
        if tr_py_version():
            return TrRemoteLt(tr_py_exe())
        if install and tr_py_install(log):
            return TrRemoteLt(tr_py_exe())
        return None

    try:
        return _try()
    except Exception as ex:
        first = ex
    if tuple(sys.version_info[:2]) > TR_PY_MAX:
        if log:
            log(f"Python {sys.version_info[0]}.{sys.version_info[1]} новее, чем выходит libtorrent — торренты "
                f"через свой Python {TR_PY_VER} программы")
        return _remote()
    if os.path.isfile(tr_py_exe()):
        r_ = _remote()
        if r_:
            return r_
    if not install:
        return None
    if log:
        log("ставлю libtorrent для Python (один раз, ~10 МБ)…")
    rc_, out_ = pip_target(TR_PKGS, upgrade=True, log=log)
    if rc_ != 0 and log:
        tail_ = (out_ or "").strip().splitlines()
        log("pip: " + (tail_[-1][:300] if tail_ else "ошибка установки"))
    try:
        return _try()
    except Exception as ex:
        if log:
            log(f"libtorrent для этого Python не загрузился ({ex or first}) — пробую свой Python {TR_PY_VER} программы")
        return _remote()


def tr_local_version():
    try:
        from importlib import metadata as md
        for d_ in md.distributions(path=[LIB] + sys.path):
            if (d_.metadata.get("Name") or "").lower() == "libtorrent":
                return d_.version
    except Exception:
        pass
    return None


def tr_latest():
    import urllib.request
    with urllib.request.urlopen(urllib.request.Request("https://pypi.org/pypi/libtorrent/json",
                                                       headers={"User-Agent": "AtmosDub"}), timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))["info"]["version"]


def tr_where():
    if tr_local_version():
        return LIB if os.path.isdir(os.path.join(LIB, "libtorrent")) or any(
            n.lower().startswith("libtorrent") for n in (os.listdir(LIB) if os.path.isdir(LIB) else [])) \
            else "Python программы"
    if os.path.isfile(tr_py_exe()):
        return f"{TR_PY_DIR} (свой Python {TR_PY_VER})"
    return None


def tr_tool_version(p=None):
    return tr_local_version() or tr_py_version()


def tr_update(progress=lambda f: None, log=lambda t: None):
    if tuple(sys.version_info[:2]) <= TR_PY_MAX and not os.path.isfile(tr_py_exe()):
        rc_, out_ = pip_target(TR_PKGS, upgrade=True, log=log)
        if rc_ == 0 and tr_local_version():
            log(f"libtorrent {tr_local_version()} (если окно «Фрагмент из торрента» уже открывалось — новая версия заработает "
                f"после перезапуска программы)")
            return
        log("для этого Python не встал — ставлю свой Python программы")
    if not tr_py_install(log, upgrade=True):
        raise RuntimeError("libtorrent не установился — подробности в журнале")


def _tr_self_source():
    import linecache
    for k_, v_ in list(linecache.cache.items()):
        if str(k_).replace("\\", "/").endswith("/torrent.py") and v_ and v_[2]:
            return "".join(v_[2])
    raise RuntimeError("не найден текст части torrent.py")


TR_HELPER_MAIN = r"""
import sys as _sys, json as _json, threading as _th
def _out(o):
    _sys.stdout.write(_json.dumps(o, ensure_ascii=False) + "\n"); _sys.stdout.flush()
def _log(t):
    _out({"log": str(t)})
_AB = {"v": False}
_S = {"src": None, "srv": None}
def _open(s, d):
    try:
        import libtorrent as lt
        src = TrSource(lt, d, _log); _S["src"] = src
        src.open(s)
        files = src.wait_metadata(lambda: _AB["v"])
        srv = TrServer(src, _log); _S["srv"] = srv
        _out({"opened": True, "files": files, "name": src.name(), "port": srv.port})
    except TrAborted:
        _out({"aborted": True})
    except Exception as ex:
        _out({"error": str(ex)})
def _close():
    try:
        if _S["srv"]: _S["srv"].close()
        if _S["src"]: _S["src"].close()
    except Exception:
        pass
for _line in _sys.stdin:
    try:
        _m = _json.loads(_line)
    except Exception:
        continue
    _c = _m.get("cmd")
    if _c == "open":
        _th.Thread(target=_open, args=(_m["src"], _m["dir"]), daemon=True).start()
    elif _c == "status":
        try:
            _ok = _S["src"] is not None and _S["src"].h is not None
            _out({"status": _S["src"].status() if _ok else "", "done": _S["src"].done_bytes() if _ok else 0})
        except Exception:
            _out({"status": ""})
    elif _c == "abort":
        _AB["v"] = True
    elif _c == "recheck":
        try:
            if _S["src"] is not None: _S["src"].recheck()
        except Exception as _ex:
            _log("перепроверка не запустилась: " + str(_ex))
    elif _c == "close":
        _close(); _out({"closed": True}); break
else:
    _close()
os._exit(0)
"""


class TrRemote:

    def __init__(self, exe, data_dir, log):
        import queue
        self.log, self.data_dir = log, data_dir
        self.h, self._name, self.port, self._st, self._closed = None, "", 0, "", False
        self._done = 0
        os.makedirs(TR_PY_DIR, exist_ok=True)
        script = os.path.join(TR_PY_DIR, "atmosdub_torrent_helper.py")
        with open(script, "w", encoding="utf-8") as f:
            f.write("# -*- coding: utf-8 -*-\n# AtmosDub: помощник торрентов (пишется программой при каждом открытии)\n"
                    f"IS_WIN = {IS_WIN!r}\nLIB = {LIB!r}\nTOOLS = {TOOLS!r}\nNOWIN = 0\n")
            f.write(TR_DLL_SNIPPET)
            f.write(_tr_self_source())
            f.write("\n" + TR_HELPER_MAIN)
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
        self.p = subprocess.Popen([exe, "-u", script], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, creationflags=NOWIN, env=env,
                                  text=True, encoding="utf-8", errors="replace", bufsize=1)
        self._q = queue.Queue()
        threading.Thread(target=self._rd, daemon=True).start()
        threading.Thread(target=self._rd_err, daemon=True).start()

    def _rd(self):
        for line in self.p.stdout:
            try:
                m = json.loads(line)
            except Exception:
                if line.strip():
                    self.log(line.rstrip())
                continue
            if "log" in m:
                self.log(m["log"])
            elif "status" in m:
                self._st = m["status"]
                self._done = int(m.get("done") or self._done)
            else:
                self._q.put(m)
        self._q.put({"error": "помощник торрентов завершился"})

    def _rd_err(self):
        for line in self.p.stderr:
            if line.strip():
                try:
                    act_log("торрент", "помощник: " + line.rstrip()[:300])
                except Exception:
                    pass

    def _send(self, o):
        try:
            self.p.stdin.write(json.dumps(o, ensure_ascii=False) + "\n")
            self.p.stdin.flush()
        except Exception:
            pass

    def open(self, src):
        self._send({"cmd": "open", "src": src, "dir": self.data_dir})

    def wait_metadata(self, abort):
        import queue
        sent = False
        while True:
            if abort() and not sent:
                self._send({"cmd": "abort"})
                sent = True
            try:
                m = self._q.get(timeout=0.2)
            except queue.Empty:
                continue
            if m.get("opened"):
                self._files = [tuple(f) for f in m.get("files") or []]
                self._name, self.port, self.h = m.get("name", ""), int(m.get("port") or 0), True
                return self._files
            if m.get("aborted"):
                raise TrAborted()
            if "error" in m:
                raise RuntimeError(m["error"])

    def files(self):
        return list(getattr(self, "_files", []))

    def name(self):
        return self._name

    def status(self):
        self._send({"cmd": "status"})
        return self._st

    def done_bytes(self):
        return self._done

    def recheck(self):
        self._send({"cmd": "recheck"})

    def url(self, i, name=""):
        return f"http://127.0.0.1:{self.port}/f/{i}/" + quote(os.path.basename(name) or "file")

    def close(self):
        if self._closed:
            return
        self._closed = True
        self._send({"cmd": "close"})
        try:
            self.p.wait(timeout=8)
        except Exception:
            try:
                self.p.kill()
            except Exception:
                pass


class TrAborted(Exception):
    pass


class TrSource:

    READAHEAD = 16 * 2 ** 20

    def __init__(self, lt, data_dir, log):
        self.lt, self.log, self.data_dir = lt, log, data_dir
        os.makedirs(data_dir, exist_ok=True)
        self.ses = lt.session({"listen_interfaces": "0.0.0.0:6881,[::]:6881", "enable_dht": True,
                               "enable_lsd": True, "enable_upnp": True, "enable_natpmp": True,
                               "alert_mask": lt.alert.category_t.status_notification
                               | lt.alert.category_t.error_notification})
        self.h = None
        self.ti = None
        self.lock = threading.Lock()
        self.resume_path = None
        self._closed = False

    def open(self, src):
        lt = self.lt
        if src.startswith("magnet:"):
            atp = lt.parse_magnet_uri(src)
            key = re.search(r"btih:([0-9a-zA-Z]+)", src)
            key = key.group(1).lower() if key else str(abs(hash(src)))
        else:
            atp = lt.add_torrent_params()
            atp.ti = lt.torrent_info(src)
            key = str(atp.ti.info_hashes().v1) if hasattr(atp.ti, "info_hashes") else str(atp.ti.info_hash())
        self.resume_path = os.path.join(self.data_dir, ".resume", key + ".fastresume")
        if os.path.isfile(self.resume_path):
            try:
                atp2 = lt.read_resume_data(open(self.resume_path, "rb").read())
                if atp.ti is not None and atp2.ti is None:
                    atp2.ti = atp.ti
                try:
                    atp2.renamed_files = {}
                except Exception:
                    raise RuntimeError("состояние с переименованными файлами не берётся")
                atp = atp2
                self.log("продолжение с прошлого раза")
            except Exception as ex:
                self.log(f"прошлое состояние не прочиталось ({ex}) — файлы проверятся заново")
        atp.save_path = self.data_dir
        self.h = self.ses.add_torrent(atp)
        try:
            self.h.unset_flags(lt.torrent_flags.sequential_download)
        except AttributeError:
            try:
                self.h.set_sequential_download(False)
            except AttributeError:
                pass

    def wait_metadata(self, abort):
        while not self.h.status().has_metadata:
            if abort():
                raise TrAborted()
            time.sleep(0.2)
        self.ti = self.h.torrent_file()
        fs = self.ti.files()
        self.h.prioritize_files([1] * fs.num_files())
        self.h.prioritize_pieces([0] * self.ti.num_pieces())
        return self.files()

    def files(self):
        fs = self.ti.files()
        out = []
        for i in range(fs.num_files()):
            if hasattr(fs, "pad_file_at") and fs.pad_file_at(i):
                continue
            out.append((i, fs.file_path(i), fs.file_size(i)))
        return out

    def name(self):
        return self.ti.name() if self.ti else ""

    def size(self, i):
        return self.ti.files().file_size(i)

    def path(self, i):
        return os.path.join(self.data_dir, self.ti.files().file_path(i))

    def _pieces(self, i, off, length):
        fs, pl = self.ti.files(), self.ti.piece_length()
        a = fs.file_offset(i) + off
        b = a + max(1, length) - 1
        return a // pl, min(b // pl, self.ti.num_pieces() - 1)

    def ensure(self, i, off, length, abort):
        p0, p1 = self._pieces(i, off, length)
        r0, r1 = self._pieces(i, off, min(self.size(i) - off, length + self.READAHEAD))
        with self.lock:
            for k, p in enumerate(range(p0, p1 + 1)):
                if not self.h.have_piece(p):
                    self.h.piece_priority(p, 7)
                    self.h.set_piece_deadline(p, 200 * k)
            for p in range(p1 + 1, r1 + 1):
                if not self.h.have_piece(p):
                    self.h.piece_priority(p, 6)
        while True:
            if all(self.h.have_piece(p) for p in range(p0, p1 + 1)):
                return
            if abort():
                raise TrAborted()
            time.sleep(0.05)

    def read(self, i, off, length):
        with open(self.path(i), "rb") as f:
            f.seek(off)
            return f.read(length)

    def status(self):
        s = self.h.status() if self.h else None
        if not s:
            return ""

        def tot(n):
            return f" из {n}" if isinstance(n, int) and n >= 0 else ""
        seeds = s.num_seeds
        peers = max(0, s.num_peers - s.num_seeds)
        self._done = int(s.total_done)
        return (f"сидов {seeds}{tot(getattr(s, 'num_complete', -1))}, пиров {peers}"
                f"{tot(getattr(s, 'num_incomplete', -1))}, приём {tr_fmt_size(int(s.download_rate))}/с, "
                f"скачано {tr_fmt_size(int(s.total_done))}")

    def done_bytes(self):
        return getattr(self, "_done", 0)

    def recheck(self):
        if self.h:
            with self.lock:
                self.h.force_recheck()

    def close(self):
        if self._closed:
            return
        self._closed = True
        try:
            if self.h:
                self._save_resume()
        except Exception:
            pass
        try:
            self.ses.pause()
        except Exception:
            pass
        try:
            self.ses.apply_settings({"enable_dht": False, "enable_lsd": False, "enable_upnp": False,
                                     "enable_natpmp": False, "listen_interfaces": ""})
        except Exception:
            pass

    def _save_resume(self):
        self.h.pause()
        self.h.save_resume_data(self.lt.save_resume_flags_t.save_info_dict)
        t_end = time.time() + 5
        while time.time() < t_end:
            for a in self.ses.pop_alerts():
                if isinstance(a, self.lt.save_resume_data_alert):
                    os.makedirs(os.path.dirname(self.resume_path), exist_ok=True)
                    with open(self.resume_path, "wb") as f:
                        f.write(self.lt.write_resume_data_buf(a.params))
                    return
                if isinstance(a, self.lt.save_resume_data_failed_alert):
                    return
            time.sleep(0.1)



class TrServer:

    CHUNK = 256 * 1024

    def __init__(self, src, log):
        self.src, self.log = src, log
        self.stop = False
        srv_self = self

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def do_HEAD(self):
                self._serve(head=True)

            def do_GET(self):
                self._serve(head=False)

            def _serve(self, head):
                m = re.match(r"^/f/(\d+)(/|$)", self.path)
                if not m:
                    self.send_error(404)
                    return
                i = int(m.group(1))
                try:
                    size = srv_self.src.size(i)
                except Exception:
                    self.send_error(404)
                    return
                a, b = 0, size - 1
                rng = self.headers.get("Range")
                part = False
                if rng:
                    mm = re.match(r"bytes=(\d*)-(\d*)", rng.strip())
                    if mm:
                        if mm.group(1):
                            a = int(mm.group(1))
                            b = int(mm.group(2)) if mm.group(2) else size - 1
                        elif mm.group(2):
                            a, b = max(0, size - int(mm.group(2))), size - 1
                        part = True
                if a >= size:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                b = min(b, size - 1)
                self.send_response(206 if part else 200)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(b - a + 1))
                if part:
                    self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
                self.end_headers()
                if head:
                    return
                pos = a
                try:
                    while pos <= b and not srv_self.stop:
                        n = min(srv_self.CHUNK, b - pos + 1)
                        srv_self.src.ensure(i, pos, n, lambda: srv_self.stop)
                        data = srv_self.src.read(i, pos, n)
                        k_ = 0
                        while len(data) < n and k_ < 40 and not srv_self.stop:
                            time.sleep(0.05); k_ += 1
                            data = srv_self.src.read(i, pos, n)
                        if len(data) < n:
                            srv_self.log(f"файл торрента на диске короче нужного (байт {pos}) — соединение закрыто")
                            raise TrAborted()
                        self.wfile.write(data)
                        pos += n
                except (BrokenPipeError, ConnectionResetError, TrAborted, socket.timeout):
                    pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.httpd.daemon_threads = True
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def url(self, i, name=""):
        return f"http://127.0.0.1:{self.port}/f/{i}/" + quote(os.path.basename(name) or "file")

    def close(self):
        self.stop = True
        try:
            self.httpd.shutdown()
            self.httpd.server_close()
        except Exception:
            pass




def tr_ffmpeg_cut(ff, urls, start, dur, out, on_progress, on_proc=None, info=None):
    info = {} if info is None else info
    info.update(full=False, killed=False)
    if not ff or not os.path.exists(ff):
        raise RuntimeError("Не найден ffmpeg — см. «Инструменты».")
    cmd = [ff, "-hide_banner", "-y"]
    for u in urls:
        cmd += ["-format_whitelist", FF_FORMATS, "-rw_timeout", "900000000", "-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", u]
    cmd += ["-map", "0:V?", "-map", "0:a?"]
    for k in range(1, len(urls)):
        cmd += ["-map", f"{k}:a"]
    cmd += ["-c", "copy", "-progress", "pipe:1", "-nostats", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                         encoding="utf-8", errors="replace", creationflags=NOWIN)
    full = {"t": None, "f": 0.0, "moved": time.time()}

    def watchdog():
        q_sent = False
        while p.poll() is None:
            if full["t"] is None and full["f"] >= 0.97 and time.time() - full["moved"] > 60:
                full["t"] = time.time() - 26
            if full["t"] is not None:
                waited = time.time() - full["t"]
                if waited > 10 and not q_sent:
                    q_sent = True
                    try:
                        p.stdin.write("q")
                        p.stdin.flush()
                    except Exception:
                        pass
                elif waited > 25:
                    info["killed"] = True
                    try:
                        p.kill()
                    except Exception:
                        pass
                    return
            time.sleep(0.5)

    threading.Thread(target=watchdog, daemon=True).start()
    if on_proc:
        on_proc(p)
    err = []
    threading.Thread(target=lambda: err.extend(p.stderr.read().splitlines()), daemon=True).start()
    t_base = None
    for line in p.stdout:
        m = re.match(r"out_time_us=(-?\d+)", line.strip())
        if m and dur > 0:
            t = int(m.group(1)) / 1e6
            if t_base is None:
                t_base = t if t > dur else 0.0
            f_ = max(0.0, min(1.0, (t - t_base) / dur))
            if f_ > full["f"] + 1e-4:
                full["f"], full["moved"] = f_, time.time()
            on_progress(f_)
            if f_ >= 0.999 and full["t"] is None:
                full["t"] = time.time()
                info["full"] = True
    code = p.wait()
    time.sleep(0.1)
    return code, "\n".join(err[-15:])


def tr_part_duration(fp, path):
    try:
        r = subprocess.run([fp, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, creationflags=NOWIN,
                           timeout=120)
        return float(r.stdout.strip().splitlines()[0])
    except Exception:
        return None


def tr_finish_part(ff, tmp, out, need=None, fp=None):
    if not (os.path.isfile(tmp) and os.path.getsize(tmp)):
        return False
    fx = os.path.splitext(out)[0] + ".fix.mkv"
    res = tmp
    try:
        r = subprocess.run([ff, "-hide_banner", "-y", "-i", tmp, "-map", "0", "-c", "copy", fx],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NOWIN, timeout=1800)
        if r.returncode == 0 and os.path.isfile(fx) and os.path.getsize(fx):
            res = fx
    except Exception:
        pass
    ok = True
    if need and fp and os.path.exists(fp):
        d_ = tr_part_duration(fp, res)
        ok = d_ is not None and d_ >= need * 0.97
    if ok:
        os.replace(res, out)
    if os.path.exists(fx):
        try:
            os.remove(fx)
        except Exception:
            pass
    return ok



def tr_mpv_time(ipc):
    req = b'{"command":["get_property","time-pos"],"request_id":7}\n'
    buf = b""
    if IS_WIN:
        with open(ipc, "r+b", buffering=0) as f:
            f.write(req)
            t_end = time.time() + 2
            while b'"request_id":7' not in buf and time.time() < t_end:
                ch = f.read(4096)
                if not ch:
                    break
                buf += ch
    else:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(2)
        s.connect(ipc)
        s.sendall(req)
        while b'"request_id":7' not in buf:
            ch = s.recv(65536)
            if not ch:
                break
            buf += ch
        s.close()
    for line in buf.splitlines():
        try:
            d = json.loads(line)
        except Exception:
            continue
        if d.get("request_id") == 7 and isinstance(d.get("data"), (int, float)):
            return float(d["data"])
    return None
