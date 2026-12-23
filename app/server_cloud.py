# -*- coding: utf-8 -*-

SERVER_DIR = "AtmosDub_server"
SERVER_KEY = os.path.join(os.path.expanduser("~"), ".ssh", "atmosdub_server")
SERVER_KNOWN = os.path.join(os.path.expanduser("~"), ".ssh", "atmosdub_known_hosts")
SERVER_RETRIES = 20
SERVER_RETRY_S = 15

SERVER_SETUP = r'''set -e
B="$HOME/AtmosDub_server"
mkdir -p "$B/bin" "$B/dl" "$B/in"
chmod 700 "$B" 2>/dev/null || true
export PATH="$B/bin:$PATH" UV_CACHE_DIR="$B/uv_cache" UV_PYTHON_INSTALL_DIR="$B/uv_python"
dl() { python3 -c 'import sys, urllib.request; urllib.request.urlretrieve(sys.argv[1], sys.argv[2])' "$1" "$2"; }
command -v nvidia-smi >/dev/null 2>&1 || { echo "SETUP_FAIL нет nvidia-smi — на сервере не видно видеокарты NVIDIA"; exit 2; }
command -v python3 >/dev/null 2>&1 || { echo "SETUP_FAIL на сервере нет python3"; exit 2; }
if [ ! -x "$B/bin/uv" ]; then
  echo "Установка uv @UV_VER@…"
  dl @UV_URL_LINUX@ "$B/dl/uv.tgz"
  python3 -c 'import sys, hashlib; sys.exit(hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest() != sys.argv[2])' "$B/dl/uv.tgz" @UV_SHA_LINUX@ || { rm -f "$B/dl/uv.tgz"; echo "SETUP_FAIL uv @UV_VER@: отпечаток архива не совпал"; exit 2; }
  tar -xzf "$B/dl/uv.tgz" -C "$B/dl"
  cp "$B/dl/uv-x86_64-unknown-linux-gnu/uv" "$B/bin/uv"
  chmod +x "$B/bin/uv"
  rm -rf "$B/dl/uv.tgz" "$B/dl/uv-x86_64-unknown-linux-gnu"
fi
if [ ! -x "$B/py/bin/python" ]; then
  echo "Установка Python 3.12 и NumPy…"
  uv venv -q --python 3.12 --seed "$B/py"
  uv pip install -q --python "$B/py/bin/python" numpy
fi
if ! command -v ffmpeg >/dev/null 2>&1 || ! command -v ffprobe >/dev/null 2>&1; then
  echo "Установка ffmpeg…"
  dl https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-linux64-gpl.tar.xz "$B/dl/ff.tar.xz"
  "$B/py/bin/python" - "$B" <<'PY'
import sys, os, tarfile, shutil
b = sys.argv[1]
with tarfile.open(os.path.join(b, "dl", "ff.tar.xz")) as t:
    for m in t.getmembers():
        n = os.path.basename(m.name)
        if m.isfile() and n in ("ffmpeg", "ffprobe") and "/bin/" in m.name:
            with t.extractfile(m) as fi, open(os.path.join(b, "bin", n), "wb") as fo:
                shutil.copyfileobj(fi, fo)
            os.chmod(os.path.join(b, "bin", n), 0o755)
os.remove(os.path.join(b, "dl", "ff.tar.xz"))
PY
fi
if ! command -v mkvmerge >/dev/null 2>&1; then
  echo "Установка MKVToolNix…"
  V=$("$B/py/bin/python" -c 'import re, urllib.request; t = urllib.request.urlopen("https://mkvtoolnix.download/latest-release.xml", timeout=30).read().decode(); print(re.search(r"<version>([0-9.]+)</version>", t).group(1))')
  dl "https://mkvtoolnix.download/appimage/MKVToolNix_GUI-$V-x86_64.AppImage" "$B/dl/mkv.AppImage"
  chmod +x "$B/dl/mkv.AppImage"
  rm -rf "$B/mkvtoolnix"
  mkdir -p "$B/mkvtoolnix"
  (cd "$B/mkvtoolnix" && "$B/dl/mkv.AppImage" --appimage-extract >/dev/null)
  rm -f "$B/dl/mkv.AppImage"
  for t in mkvmerge mkvextract mkvinfo mkvpropedit; do
    printf '#!/bin/sh\nR="%s/mkvtoolnix/squashfs-root"\nexport LD_LIBRARY_PATH="$R/usr/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"\nexec "$R/usr/bin/%s" "$@"\n' "$B" "$t" > "$B/bin/$t"
    chmod +x "$B/bin/$t"
  done
  "$B/bin/mkvmerge" --version >/dev/null 2>&1 || { echo "SETUP_FAIL MKVToolNix не запускается — попросите владельца сервера: sudo apt install mkvtoolnix"; exit 2; }
fi
echo "SETUP_OK"
'''
SERVER_SETUP = (SERVER_SETUP.replace("@UV_VER@", UV_VER)
                .replace("@UV_URL_LINUX@", UV_BASE_URL + "uv-x86_64-unknown-linux-gnu.tar.gz")
                .replace("@UV_SHA_LINUX@", UV_SHA256_ALL["uv-x86_64-unknown-linux-gnu.tar.gz"]))

SERVER_LIVE = r'''ad_live() { kill -0 "$1" 2>/dev/null && [ "$(sed 's/.*) //' "/proc/$1/stat" 2>/dev/null | cut -c1)" != Z ]; }; '''

SERVER_START = SERVER_LIVE + r'''
set -e
B="$HOME/AtmosDub_server"; J="$B/job"
# run.code — задание закончилось, даже если процесс ещё числится (в контейнере без init остаётся «зомби»)
if [ -f "$B/run.pid" ] && [ ! -f "$B/run.code" ] && ad_live "$(cat "$B/run.pid")"; then echo "BUSY"; exit 3; fi
mkdir -p "$J"
# готовый, ещё не забранный ответ другого задания не стирается; __DROP__ — имя ответа, который разрешили убрать
if [ "__MODE__" = "new" ]; then
  for f in "$J"/AtmosDub_Colab_otvet_*.zip; do
    if [ -f "$f" ] && [ "$(basename "$f")" != "__DROP__" ]; then echo "HAVE"; exit 4; fi
  done
  # и частичная работа фильма, которой при проверке (__SEEN__ — номер виденного задания) ещё не было
  if [ -f "$J/work/atmosdub_state.json" ] && ! grep -q '"id": "__SEEN__"' "$J/job.json" 2>/dev/null &&
     ! grep -q '"cut": "sample_cut_' "$J/job.json" 2>/dev/null; then echo "HAVE"; exit 4; fi
fi
if [ "__MODE__" = "new" ]; then find "$J" -mindepth 1 -maxdepth 1 ! -name tools -exec rm -rf {} +; fi
rm -f "$J"/AtmosDub_Colab_otvet_*.zip
"$B/py/bin/python" -c 'import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])' "$B/in/job.zip" "$J"
rm -f "$B/in/job.zip" "$B/run.log" "$B/run.code"
cd "$J"
# видеокарта: выбранная в настройках сервера (__GPU__ — её номер) или «авто» — где меньше всего занято памяти
G="__GPU__"
if [ -z "$G" ]; then G=$(nvidia-smi --query-gpu=index,memory.used --format=csv,noheader,nounits 2>/dev/null | sort -t, -k2 -n | head -1 | cut -d, -f1 | tr -d ' '); fi
echo "GPU ${G:-0}"
setsid nohup bash -c 'export PATH="$0/bin:$PATH" ATMOSDUB_JOB="$0/job" ATMOSDUB_PLACE="свой сервер" UV_CACHE_DIR="$0/uv_cache" MPLBACKEND=Agg CUDA_VISIBLE_DEVICES="$1" ATMOSDUB_TRT=1 ATMOSDUB_GPU_LOG=1 ATMOSDUB_KIM_PAR=auto; "$0/py/bin/python" -u "$0/job/colab_run.py" > "$0/run.log" 2>&1; echo $? > "$0/run.code"' "$B" "${G:-0}" < /dev/null > /dev/null 2>&1 &
echo $! > "$B/run.pid"
echo "STARTED"
'''

SERVER_JKEY = r'''"$HOME/AtmosDub_server/py/bin/python" -c 'import json, os, sys; d = json.load(open(sys.argv[1], encoding="utf-8")); c = d["cfg"]; print(d.get("jkey") or "|".join([os.path.basename(str(c.get("source") or "")), str(c.get("source_size")), str((c.get("en") or {}).get("index")), str((c.get("ru") or {}).get("index")), str(c.get("ai_model") or "")]))' "$HOME/AtmosDub_server/job/job.json" 2>/dev/null'''

SERVER_STOP = r'''B="$HOME/AtmosDub_server"
if [ -f "$B/run.pid" ]; then kill -TERM -- "-$(cat "$B/run.pid")" 2>/dev/null; sleep 2; kill -KILL -- "-$(cat "$B/run.pid")" 2>/dev/null; fi
rm -f "$B/run.pid" "$B/in/job.zip" "$B/in/job.zip.part"
echo "STOP_OK"
'''

SERVER_CLEAN = r'''B="$HOME/AtmosDub_server"
if [ -f "$B/run.pid" ]; then kill -TERM -- "-$(cat "$B/run.pid")" 2>/dev/null; sleep 2; kill -KILL -- "-$(cat "$B/run.pid")" 2>/dev/null; fi
rm -f "$B/run.pid" "$B/in/job.zip" "$B/in/job.zip.part"
[ -d "$B/job" ] && find "$B/job" -mindepth 1 -maxdepth 1 ! -name tools -exec rm -rf {} +
echo "CLEAN_OK"
'''


def server_conf(s):
    d = (s or {}).get("server") or {}
    try:
        port = int(d.get("port") or 22)
    except Exception:
        port = 22
    g = str(d.get("gpu") or "").strip()
    return {"host": str(d.get("host") or "").strip(), "port": port, "user": str(d.get("user") or "").strip(),
            "gpu": g if g.isdigit() else ""}


def server_configured(s):
    c = server_conf(s)
    return bool(c["host"] and c["user"] and os.path.isfile(SERVER_KEY))


def server_ssh_tool(name):
    p = shutil.which(name)
    if p:
        return p
    if IS_WIN:
        c = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "OpenSSH", name + ".exe")
        if os.path.isfile(c):
            return c
    return None


def server_pubkey(create=False):
    pub = SERVER_KEY + ".pub"
    if create and not os.path.isfile(SERVER_KEY):
        kg = server_ssh_tool("ssh-keygen")
        if not kg:
            raise RuntimeError("не найден ssh-keygen. Windows: «Параметры» → «Приложения» → «Дополнительные компоненты» "
                               "→ «Клиент OpenSSH»; Linux: пакет openssh-client")
        os.makedirs(os.path.dirname(SERVER_KEY), exist_ok=True)
        r = subprocess.run([kg, "-q", "-t", "ed25519", "-N", "", "-C", "AtmosDub", "-f", SERVER_KEY],
                           capture_output=True, text=True, creationflags=NOWIN)
        if r.returncode != 0 or not os.path.isfile(SERVER_KEY):
            raise RuntimeError("ключ не создан: " + (r.stderr or r.stdout or "").strip()[-300:])
        if IS_WIN:
            subprocess.run([win_exe("icacls"), SERVER_KEY, "/inheritance:r", "/grant:r",
                            os.environ.get("USERNAME", "") + ":F"], capture_output=True, creationflags=NOWIN)
        else:
            os.chmod(SERVER_KEY, 0o600)
        act_log("сервер", "создан ключ SSH " + SERVER_KEY)
    try:
        return open(pub, encoding="utf-8").read().strip()
    except Exception:
        return None


def server_friend_text(s):
    pub = server_pubkey() or "<ключ ещё не создан>"
    c = server_conf(s)
    who = c["user"] or "<пользователь>"
    return ("Добавь, пожалуйста, ключ AtmosDub на сервер. Под пользователем " + who + " выполни одну команду:\n\n"
            "mkdir -p ~/.ssh && chmod 700 ~/.ssh && echo '" + pub + "' >> ~/.ssh/authorized_keys && "
            "chmod 600 ~/.ssh/authorized_keys\n\n"
            "Программа работает только в папке ~/AtmosDub_server (Python, ffmpeg, модель Kim — около 8 ГБ), прав "
            "администратора не просит, вне этой папки ничего не трогает. После каждого задания убирает его файлы; "
            "всю папку можно удалить в любой момент.")


def _ssh_cmd(s, remote):
    c = server_conf(s)
    ssh = server_ssh_tool("ssh")
    if not ssh:
        raise RuntimeError("не найден ssh. Windows: «Параметры» → «Приложения» → «Дополнительные компоненты» → "
                           "«Клиент OpenSSH»; Linux: пакет openssh-client")
    if str(c["user"]).startswith("-") or str(c["host"]).startswith("-") or re.search(r"[\s\x00-\x1f]", f"{c['user']}{c['host']}"):
        raise RuntimeError("неверный адрес или имя пользователя сервера")
    return [ssh, "-a", "-x", "-i", SERVER_KEY, "-p", str(c["port"]), "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes",
            "-o", "StrictHostKeyChecking=accept-new", "-o", "UserKnownHostsFile=" + SERVER_KNOWN,
            "-o", "ServerAliveInterval=30", "-o", "ServerAliveCountMax=6", "-o", "ConnectTimeout=20",
            "-T", c["user"] + "@" + c["host"], remote]


def server_run(s, script, timeout=120, on_line=None, procs=None):
    p = subprocess.Popen(_ssh_cmd(s, "bash -s"), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, creationflags=NOWIN)
    if procs is not None:
        procs.append(p)
    try:
        p.stdin.write(script.replace("\r\n", "\n").encode("utf-8"))
        p.stdin.close()
    except Exception:
        pass
    out = []
    t_end = time.time() + timeout

    def rd():
        for ln in p.stdout:
            t_ = ln.decode("utf-8", "replace").rstrip()
            out.append(t_)
            if on_line and t_:
                on_line(t_)
    th = threading.Thread(target=rd, daemon=True)
    th.start()
    while th.is_alive() and time.time() < t_end:
        th.join(0.5)
    if th.is_alive():
        try:
            p.kill()
        except Exception:
            pass
        th.join(5)
        return -1, "\n".join(out + ["(нет ответа сервера за " + str(int(timeout)) + " с)"])
    return p.wait(), "\n".join(out)


def server_check(s):
    code, o = server_run(s, SERVER_LIVE + r'''echo "GPU $(nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null | tr '\n' ';')"
nvidia-smi --query-gpu=index,name,memory.used,memory.total,utilization.gpu --format=csv,noheader,nounits 2>/dev/null | sed 's/^/CARD /'
echo "FREE $(df -Pk "$HOME" | awk 'NR==2{print $4}')"
echo "PY $(python3 --version 2>&1)"
echo "BASE $([ -x "$HOME/AtmosDub_server/py/bin/python" ] && echo yes || echo no)"
echo "BUSY $([ -f "$HOME/AtmosDub_server/run.pid" ] && [ ! -f "$HOME/AtmosDub_server/run.code" ] && ad_live "$(cat "$HOME/AtmosDub_server/run.pid")" && echo yes || echo no)"
echo "JKEY $("$HOME/AtmosDub_server/py/bin/python" -c 'import json, os, sys; d = json.load(open(sys.argv[1], encoding="utf-8")); c = d["cfg"]; print(d.get("jkey") or "|".join([os.path.basename(str(c.get("source") or "")), str(c.get("source_size")), str((c.get("en") or {}).get("index")), str((c.get("ru") or {}).get("index")), str(c.get("ai_model") or "")]))' "$HOME/AtmosDub_server/job/job.json" 2>/dev/null)"
echo "JANS $(ls -1 "$HOME/AtmosDub_server/job" 2>/dev/null | grep '^AtmosDub_Colab_otvet_.*\.zip$' | head -1)"
echo "JCODE $(cat "$HOME/AtmosDub_server/run.code" 2>/dev/null)"
echo "JPART $("$HOME/AtmosDub_server/py/bin/python" -c '
import json, sys
J = sys.argv[1]
print(json.load(open(J + "/job.json", encoding="utf-8")).get("id") or "-", end=" ", flush=True)
import numpy as np
p = []
try:
    c = np.load(J + "/work/ai_map.npz")["cdone"][:-1]
    p.append(float(c.mean()))
    for f in ("_by_obj.json", "_by_71.json"):
        try:
            p.append(min(1.0, len(set(json.load(open(J + "/work/ai_stems/" + f)))) / len(c)))
        except Exception:
            p.append(0.0)
    print(min(99, int(sum(p) / 3 * 100)))
except FileNotFoundError:
    print(0)
' "$HOME/AtmosDub_server/job" 2>/dev/null)"
echo "JID $(grep -o '"id": "[^"]*"' "$HOME/AtmosDub_server/job/job.json" 2>/dev/null | head -1 | cut -d'"' -f4)"
echo "JWORK $([ -f "$HOME/AtmosDub_server/job/work/atmosdub_state.json" ] && echo yes || echo no)"
''', timeout=60)
    if code != 0 or "GPU " not in o:
        low = o.lower()
        why = ("сервер не принял ключ — владелец сервера ещё не выполнил команду из окна настроек сервера"
               if "permission denied" in low else
               "сервер не отвечает — проверьте адрес и порт" if ("timed out" in low or "could not resolve" in low or
                                                                 "connection refused" in low or "no route" in low) else
               "ключ сервера изменился (переустановлен?) — удалите строку сервера из " + SERVER_KNOWN
               if "host identification has changed" in low else o.strip()[-400:])
        return False, why
    v = {ln.split(" ", 1)[0]: (ln.split(" ", 1) + [""])[1].strip() for ln in o.splitlines() if " " in ln}
    cards = []
    for ln in o.splitlines():
        if ln.startswith("CARD "):
            p_ = [x.strip() for x in ln[5:].split(",")]
            try:
                cards.append({"index": p_[0], "name": p_[1], "used_gb": float(p_[2]) / 1024,
                              "total_gb": float(p_[3]) / 1024, "load": int(float(p_[4]))})
            except Exception:
                pass
    try:
        free_gb = int(v.get("FREE") or 0) / 2 ** 20
    except Exception:
        free_gb = 0
    gpu = v.get("GPU", "").strip(";").replace(";", "; ") or "видеокарта NVIDIA не найдена"
    txt = (f"Связь есть. Видеокарты: {gpu}. Свободно в домашней папке: {free_gb:.0f} ГБ. "
           f"{v.get('PY') or 'python3 нет'}. " +
           ("AtmosDub на сервере уже установлен." if v.get("BASE") == "yes" else
            "AtmosDub на сервере ещё не установлен — поставится при первом задании.") +
           (" Сейчас на сервере идёт задание AtmosDub." if v.get("BUSY") == "yes" else ""))
    return True, txt, {"gpu": gpu, "free_gb": free_gb, "base": v.get("BASE") == "yes", "busy": v.get("BUSY") == "yes",
                       "cards": cards, "jkey": v.get("JKEY", ""), "jwork": v.get("JWORK") == "yes",
                       "ans": v.get("JANS", ""), "code": v.get("JCODE", ""),
                       "id": (v.get("JPART", "").split() + [v.get("JID", "")])[0], "pct": (v.get("JPART", "").split() + ["", ""])[1]}


def server_put(s, local, remote_name, prog=lambda done, total: None, stop=lambda: False, procs=None):
    total = os.path.getsize(local)
    p = subprocess.Popen(_ssh_cmd(s, 'mkdir -p "$HOME/AtmosDub_server/in" && cat > "$HOME/AtmosDub_server/in/' +
                                  remote_name + '.part"'), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, creationflags=NOWIN)
    if procs is not None:
        procs.append(p)
    done = 0
    try:
        with open(local, "rb") as f:
            while True:
                if stop():
                    p.kill()
                    raise RuntimeError("остановлено")
                b = f.read(4 << 20)
                if not b:
                    break
                p.stdin.write(b)
                done += len(b)
                prog(done, total)
        p.stdin.close()
    except (BrokenPipeError, OSError) as ex:
        raise RuntimeError("связь оборвалась при отправке задания: " + p.stdout.read().decode("utf-8", "replace")[-300:]
                           if p.poll() is not None else str(ex))
    code = p.wait()
    if code != 0:
        raise RuntimeError("задание не отправилось: " + p.stdout.read().decode("utf-8", "replace")[-300:])
    c2, o2 = server_run(s, 'f="$HOME/AtmosDub_server/in/' + remote_name + '"; s=$(stat -c %s "$f.part"); '
                           'if [ "$s" = "' + str(total) + '" ]; then mv -f "$f.part" "$f"; echo PUT_OK; '
                           'else echo "PUT_BAD $s"; fi')
    if "PUT_OK" not in o2:
        raise RuntimeError("задание дошло до сервера не целиком (" + o2.strip()[-120:] + ")")


def server_get(s, remote_path, local, prog=lambda done, total: None, stop=lambda: False, procs=None):
    c0, o0 = server_run(s, 'stat -c %s "' + remote_path + '"')
    try:
        total = int(o0.strip().splitlines()[-1])
    except Exception:
        raise RuntimeError("ответ на сервере не найден: " + o0.strip()[-200:])
    p = subprocess.Popen(_ssh_cmd(s, 'cat "' + remote_path + '"'), stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, creationflags=NOWIN)
    if procs is not None:
        procs.append(p)
    done = 0
    with open(local + ".part", "wb") as f:
        while True:
            if stop():
                p.kill()
                raise RuntimeError("остановлено")
            b = p.stdout.read(4 << 20)
            if not b:
                break
            f.write(b)
            done += len(b)
            if done > total:
                p.kill()
                break
            prog(done, total)
    p.wait()
    if done != total:
        try:
            os.remove(local + ".part")
        except Exception:
            pass
        raise RuntimeError(f"ответ скачался не целиком ({done} из {total} байт) — связь оборвалась")
    os.replace(local + ".part", local)
    return local


def server_follow(s, on_line, stop=lambda: False, procs=None):
    off, fails = 0, 0
    while not stop():
        cmd = (SERVER_LIVE + 'B="$HOME/AtmosDub_server"; P=$(cat "$B/run.pid" 2>/dev/null); '
               'if [ -n "$P" ] && [ ! -f "$B/run.code" ] && ad_live "$P"; then tail -c +' + str(off + 1) +
               ' --pid="$P" -F "$B/run.log" 2>/dev/null & T=$!; while [ ! -f "$B/run.code" ] && ad_live "$P"; do '
               'sleep 1; done; sleep 2; kill "$T" 2>/dev/null; wait "$T" 2>/dev/null; else tail -c +' + str(off + 1) +
               ' "$B/run.log" 2>/dev/null; fi; echo; echo "__AD_END__ $(cat "$B/run.code" 2>/dev/null)"')
        p = subprocess.Popen(_ssh_cmd(s, cmd), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             creationflags=NOWIN)
        if procs is not None:
            procs.append(p)
        end = None
        for raw in p.stdout:
            t_ = raw.decode("utf-8", "replace").rstrip("\r\n")
            if t_.startswith("__AD_END__"):
                end = t_[len("__AD_END__"):].strip()
                break
            off += len(raw)
            fails = 0
            if t_.strip():
                on_line(t_)
            if stop():
                break
        try:
            p.kill()
        except Exception:
            pass
        if stop():
            return None
        if end is not None:
            if end == "":
                return None
            try:
                return int(end)
            except Exception:
                return None
        fails += 1
        if fails > SERVER_RETRIES:
            raise RuntimeError("связь с сервером потеряна (задание на сервере продолжает идти: «Сервер…» → "
                               "«Остановить задание на сервере», если оно больше не нужно)")
        on_line(f"(связь с сервером оборвалась — повторное подключение через {SERVER_RETRY_S} с)")
        for _ in range(SERVER_RETRY_S * 2):
            if stop():
                return None
            time.sleep(0.5)
    return None


def server_answer_path(s):
    code, o = server_run(s, 'ls -1 "$HOME/AtmosDub_server/job"/AtmosDub_Colab_otvet_*.zip 2>/dev/null | head -1')
    p = o.strip().splitlines()[-1].strip() if o.strip() else ""
    return p if p.endswith(".zip") else None


def server_clean(s):
    try:
        server_run(s, SERVER_CLEAN, timeout=60)
    except Exception:
        pass


def server_stop(s, only=None):
    pre = ""
    if only:
        import shlex
        pre = ('K="$(' + SERVER_JKEY + ')"\nif [ -f "$HOME/AtmosDub_server/run.pid" ] && [ -n "$K" ] && [ "$K" != ' +
               shlex.quote(only) + ' ]; then rm -f "$HOME/AtmosDub_server/in/job.zip" "$HOME/AtmosDub_server/in/job.zip.part"; '
               'echo "STOP_OTHER"; exit 0; fi\n')
    try:
        server_run(s, pre + SERVER_STOP, timeout=60)
    except Exception:
        pass


def _file_mark(path):
    import hashlib
    h = hashlib.sha1()
    n = os.path.getsize(path)
    with open(path, "rb") as f:
        for a in (0, max(0, n // 2), max(0, n - (256 << 10))):
            f.seek(a)
            h.update(f.read(256 << 10))
    return h.hexdigest()[:10]


def server_job_key(cfg):
    ext = []
    try:
        for p_, a_ in colab_sources(cfg)[0][1:]:
            who = "+".join(w for w in ("en", "ru") if cfg.get(w + "_src") and colab_sources(cfg)[1][cfg[w + "_src"]] == a_)
            ext.append(f"{who}:{os.path.basename(p_)}:{os.path.getsize(p_)}:{_file_mark(p_)}")
    except Exception:
        ext.append("?")
    return "|".join([os.path.basename(str(cfg.get("source") or "")), str(cfg.get("source_size")),
                     str((cfg.get("en") or {}).get("index")), str((cfg.get("ru") or {}).get("index")),
                     str(cfg.get("ai_model") or "")] + ext)


def server_uninstall(s):
    return server_run(s, SERVER_CLEAN + '\nrm -rf "$HOME/AtmosDub_server" && echo "UNINSTALL_OK"\n', timeout=300)


def server_job(s, cfg, tmp_dir, log, status, stop=lambda: False, procs=None, ask=None):
    t0 = time.time()
    info = cloud_kept(cfg, tmp_dir, log)
    if info:
        _server_clean_own(s, cfg)
        return info
    status("Проверка связи с сервером…", None)
    chk = server_check(s)
    if not chk[0]:
        raise RuntimeError(chk[1])
    log("  " + chk[1])
    key = server_job_key(cfg)
    same = chk[2].get("jkey") == key
    ready = same and not chk[2]["busy"] and bool(chk[2].get("ans")) and chk[2].get("code") == "0"
    attach = (chk[2]["busy"] and same) or ready
    resume = (not attach) and same and chk[2].get("jwork")
    if chk[2]["busy"] and not same:
        there = str(chk[2].get("jkey") or "")
        name = there.split("|")[0] or "без имени"
        mine, age = _server_mine(s)
        if mine != there or not there.startswith("sample_cut_"):
            raise RuntimeError(f"на сервере идёт другое задание AtmosDub («{name}»). Дождитесь его или остановите: "
                               "«Настроить…» → «Остановить задание на сервере»")
        if age < 90:
            raise RuntimeError("на сервере ещё идёт другой сэмпл этого компьютера. Если он уже не нужен — повторите "
                               "через две минуты: он остановится сам")
        log("  На сервере остался прошлый сэмпл этого компьютера, за которым никто не следит, — остановлен")
        server_stop(s)
    drop = ""
    if not chk[2]["busy"] and not same and (chk[2].get("ans") or chk[2].get("jwork")):
        name = str(chk[2].get("jkey") or "").split("|")[0] or "без имени"
        if not name.startswith("sample_cut_"):
            part = not chk[2].get("ans")
            pct = str(chk[2].get("pct") or "")
            txt = (f"На сервере остановлена разметка ИИ фильма «{name}» — " +
                   (f"посчитано {pct} %" if pct.isdigit() else "сколько посчитано, узнать не удалось") +
                   ". Новое задание её сотрёт.\n\n"
                   "Чтобы досчитать её, сначала откройте этот фильм, в «Где считать ИИ» выберите этот сервер и нажмите "
                   "«Старт» («Продолжить», если обработка уже начиналась): счёт продолжится с того же места."
                   if part else
                   f"На сервере лежит готовая разметка ИИ фильма «{name}» — её ещё не забрали. Новое задание её сотрёт.\n\n"
                   "Чтобы забрать её, сначала откройте этот фильм, в «Где считать ИИ» выберите этот сервер и нажмите "
                   "«Старт» («Продолжить», если обработка уже начиналась): ответ скачается, заново считать не нужно.")
            if not (ask and ask(txt, part)):
                raise RuntimeError(txt)
            log(f"  {'Частичная разметка' if part else 'Готовый ответ'} фильма «{name}» на сервере: удаление выбрано в окне")
        drop = chk[2].get("ans") or ""
    if ready:
        log("  На сервере уже готов ответ этого фильма — он скачивается, заново ничего не считается")
    elif attach:
        log("  На сервере уже идёт задание этого фильма — подключение к нему")
    elif resume:
        log("  На сервере есть остановленное задание этого фильма — продолжение с того же места (звук заново не "
            "отправляется)")
    watch, ok = _server_watch(s, key), False
    try:
        if not attach:
            _server_send(s, cfg, tmp_dir, log, status, stop, procs, chk, key, resume, drop)
        info = _server_wait(s, cfg, tmp_dir, log, status, stop, procs, t0)
        ok = True
        return info
    finally:
        watch(ok)


def _server_wait(s, cfg, tmp_dir, log, status, stop, procs, t0):
    status("Работает на сервере…", None)

    def ln_(t_):
        log("  " + t_)
        m = re.search(r"…\s*(.*?)\s*(\d+)\s*%\s*$", t_)
        if m:
            status("На сервере: " + (m.group(1) or "работа") + f" {m.group(2)} %", int(m.group(2)) / 100)
    rc = server_follow(s, ln_, stop, procs)
    return _server_finish(s, cfg, tmp_dir, log, status, stop, procs, rc, t0)


def _server_live_path():
    return os.path.join(TOOLS, "server_job.json")


def _server_mine(s):
    try:
        with open(_server_live_path(), encoding="utf-8") as f:
            d = json.load(f)
        c = server_conf(s)
        if [d["host"], d["port"], d["user"]] == [c["host"], c["port"], c["user"]]:
            return d["key"], max(0.0, time.time() - os.path.getmtime(_server_live_path()))
    except Exception:
        pass
    return None, None


def _server_watch(s, key):
    p, ev, c = _server_live_path(), threading.Event(), server_conf(s)

    def beat():
        while True:
            try:
                os.makedirs(TOOLS, exist_ok=True)
                with open(p, "w", encoding="utf-8") as f:
                    json.dump({"host": c["host"], "port": c["port"], "user": c["user"], "key": key}, f, ensure_ascii=False)
            except Exception:
                pass
            if ev.wait(20):
                return
    th = threading.Thread(target=beat, daemon=True)
    th.start()

    def end(done):
        ev.set()
        th.join(5)
        if done:
            try:
                os.remove(p)
            except OSError:
                pass
    return end


def _server_clean_own(s, cfg):
    try:
        c = server_check(s)
        if c[0] and not c[2]["busy"] and c[2].get("jkey") == server_job_key(cfg):
            server_clean(s)
    except Exception:
        pass


def _server_send(s, cfg, tmp_dir, log, status, stop, procs, chk, key, resume, drop=""):
    status("Подготовка сервера (первый раз — несколько минут)…", None)
    code, o = server_run(s, SERVER_SETUP, timeout=3600, on_line=lambda t_: log("  сервер: " + t_), procs=procs)
    if "SETUP_OK" not in o:
        m = re.search(r"SETUP_FAIL (.+)", o)
        raise RuntimeError("сервер не подготовился: " + (m.group(1) if m else o.strip()[-400:]))
    if stop():
        raise RuntimeError("остановлено")
    status("Подготовка архива задания" + (" (без звука — он уже на сервере)…" if resume else " (звук без видео)…"), None)
    zp, jid = colab_prepare(cfg, cfg["tools"], tmp_dir, lambda f, t="": status("Подготовка архива задания: " + t, f),
                            log, place="Свой сервер", no_media=bool(resume))
    files_ = [zp, os.path.join(tmp_dir, COLAB_NOTEBOOK)]
    try:
        mb = os.path.getsize(zp) / 2 ** 20
        need_gb = (0 if resume else mb * 2 / 1024) + (0 if chk[2]["base"] else 10)
        if chk[2]["free_gb"] and chk[2]["free_gb"] < need_gb:
            raise RuntimeError(f"на сервере мало места: свободно {chk[2]['free_gb']:.0f} ГБ, нужно около {need_gb:.0f} ГБ")
        t_up = time.time()

        def up_prog(done, total):
            sp = done / max(0.1, time.time() - t_up)
            left = (total - done) / sp if sp > 0 else 0
            status(f"Отправка задания на сервер: {done / 2 ** 20:.0f} из {total / 2 ** 20:.0f} МБ, "
                   f"{sp / 2 ** 20:.1f} МБ/с, осталось ≈{fmt_dur_short(left)}", done / max(1, total))
        server_put(s, zp, "job.zip", up_prog, stop, procs)
        log(f"  Задание отправлено: {mb:.0f} МБ за {fmt_dur_short(time.time() - t_up)}")
    finally:
        for f_ in files_:
            try:
                os.remove(f_)
            except Exception:
                pass
    if stop():
        raise RuntimeError("остановлено")
    code, o = server_run(s, SERVER_START.replace("__GPU__", server_conf(s)["gpu"])
                         .replace("__MODE__", "resume" if resume else "new")
                         .replace("__DROP__", drop).replace("__SEEN__", chk[2].get("id") or ""), timeout=1800)
    mg = re.search(r"^GPU (\d+)", o, re.M)
    if mg:
        card = next((c_ for c_ in chk[2].get("cards") or [] if c_["index"] == mg.group(1)), None)
        log(f"  Видеокарта на сервере: №{mg.group(1)}" + (f" — {card['name']}" if card else "") +
            (" (выбрана сама — меньше всего занята)" if not server_conf(s)["gpu"] else ""))
    if "HAVE" in o.split():
        raise RuntimeError("пока отправлялось задание, на сервере появилась разметка другого фильма — она не стёрта, "
                           "новое задание не запущено. Сначала заберите её: откройте тот фильм и запустите с этим "
                           "сервером")
    if "BUSY" in o:
        raise RuntimeError("на сервере уже идёт задание AtmosDub")
    if "STARTED" not in o:
        raise RuntimeError("задание на сервере не запустилось: " + o.strip()[-400:])


def _server_finish(s, cfg, tmp_dir, log, status, stop, procs, rc, t0):
    if stop():
        raise RuntimeError("остановлено")
    if rc is None:
        raise RuntimeError("задание на сервере прервалось (сервер перезагружали или его остановили). Посчитанное "
                           "осталось — следующий запуск этого фильма продолжит с того же места")
    if rc != 0:
        server_clean(s)
        raise RuntimeError(f"обработка на сервере не удалась (код {rc}) — журнал выше")
    ans = server_answer_path(s)
    if not ans:
        server_clean(s)
        raise RuntimeError("на сервере нет ответа — журнал выше")
    local = cloud_kept_path(tmp_dir)
    t_dn = time.time()

    def dn_prog(done, total):
        sp = done / max(0.1, time.time() - t_dn)
        left = (total - done) / sp if sp > 0 else 0
        status(f"Загрузка ответа: {done / 2 ** 20:.0f} из {total / 2 ** 20:.0f} МБ, {sp / 2 ** 20:.1f} МБ/с, "
               f"осталось ≈{fmt_dur_short(left)}", done / max(1, total))
    server_get(s, ans, local, dn_prog, stop, procs)
    cloud_keep(local, cfg, tmp_dir)
    status("Обработка разметки…", None)
    info = cloud_kept(cfg, tmp_dir, log)
    if not info:
        server_run(s, 'rm -f "' + ans + '"')
        raise RuntimeError("ответ сервера негоден (причина — в журнале). Посчитанное на сервере осталось: запустите ещё "
                           "раз — ответ соберётся заново")
    server_clean(s)
    log(f"  Свой сервер: всего {fmt_dur_short(time.time() - t0)}")
    return info
