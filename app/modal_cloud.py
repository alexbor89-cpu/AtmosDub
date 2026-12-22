# -*- coding: utf-8 -*-

MODAL_DIR = os.path.join(TOOLS, "modal")
MODAL_VENV = os.path.join(MODAL_DIR, "venv")
MODAL_GPUS = {"T4": 0.000164, "L4": 0.000222, "A10": 0.000306}
MODAL_GPU_TEXT = {"T4": "T4 — самая дешёвая, медленнее", "L4": "L4 — быстрее T4, дороже на треть",
                  "A10": "A10 — самая быстрая из трёх, почти вдвое дороже T4"}
MODAL_CPU_N, MODAL_MEM_GB = 4, 16
MODAL_CPU_S = MODAL_CPU_N * 0.0000131 + MODAL_MEM_GB * 0.00000222
MODAL_GPU_HOST_S = 2 * 0.0000131 + 8 * 0.00000222
MODAL_FREE = 30.0
MODAL_WARN = 25.0
MODAL_STOP = 29.0
MODAL_RUN_CAP = 3.0
MODAL_RATE = 0.19
MODAL_MAX_GPU = 10
MODAL_MIN_PER_GPU = 1.25
MODAL_DL_TAG = "ATMOSDUB_MODAL_DL"
MODAL_USAGE_URL = "https://modal.com/settings/usage"
MODAL_MAX_ZIP_MB = 400
MODAL_ANSWER_TAG = "ATMOSDUB_MODAL_ANSWER"
MODAL_COST_TAG = "ATMOSDUB_MODAL_COST"

MODAL_JOB_SRC = r'''# -*- coding: utf-8 -*-
"""AtmosDub → Modal (файл пишет программа перед каждым запуском; править — modal_cloud.py).
Запуск: python modal_job.py <архив задания> <папка для ответа>."""
import os, sys, json, glob, time, uuid, queue, runpy, shutil, zipfile, threading, traceback
import modal

T_BOOT = time.time()          # в контейнере — когда он запустился (счёт денег: Modal берёт всё время контейнера)
CID = uuid.uuid4().hex

GPU = "__GPU__"
NGPU = __NGPU__
GPU_PRICE = __PRICE__
RUN_CAP = __RUNCAP__           # предел этого запуска, $: 3 или остаток до бесплатных 30
HOST_PRICE, CPU_PRICE = __HOSTPRICE__, __CPUPRICE__   # $/с: процессор и память при видеокарте; управляющий
CPU_N, MEM_GB = __CPUN__, __MEMGB__
BATCH = 6                     # дорожек на один вызов видеокарты (вход ≈ 110 МБ)
SCALEDOWN = 20                # видеокарта без работы гаснет через столько секунд (их Modal тоже берёт).
                              # 1.51.13: было 15 — между проходами Kim (объекты, места) до ~17 с, и все видеокарты
                              # гасли и запускались заново на каждый проход (Джокер, 10 мин: 38 контейнеров).
                              # 1.51.14: 45 → 20 — паузы между проходами 5–17 с, а 45 с простоя после последнего
                              # прохода оплачивались у каждой карты (Властелин колец, 4,5 мин: 842 с работы, 2342 с)
TICK = 5                      # с: как часто сверять расход с пределом, пока видеокарты считают
BOOT_EXTRA = 10               # запуск контейнера до старта Python (образ, размещение) — оценка
# 1.51.83: код MSST — та же закреплённая версия, что дома (ai_bandit.MSST_COMMIT); образ Modal соберётся заново
# один раз (несколько минут при первом сэмпле)
MSST_URL = "https://codeload.github.com/ZFTurbo/Music-Source-Separation-Training/zip/2372edbaf05ab34edf3e489f9bc046ab2cc6e047"
KIM_URL = "https://huggingface.co/KimberleyJSN/melbandroformer/resolve/94a0e5de2622a4160198b158e6f8141296da887e/MelBandRoformer.ckpt"
KIM_CFG = "/opt/kim/config_vocals_mel_band_roformer_kj.yaml"
NEED = ["numpy", "scipy", "soundfile", "librosa", "ml_collections", "omegaconf==2.2.3", "pyyaml", "tqdm",
        "matplotlib", "beartype==0.14.1", "rotary_embedding_torch==0.3.5", "einops==0.8.1", "loralib",
        "hyper_connections==0.1.11"]

app = modal.App("atmosdub")
gpu_img = (modal.Image.debian_slim(python_version="3.12")
           .apt_install("wget", "unzip", "ffmpeg")
           .pip_install("torch", "torchaudio", index_url="https://download.pytorch.org/whl/cu128")
           .pip_install(*NEED)
           .run_commands(
               "wget -q -O /tmp/m.zip " + MSST_URL + " && unzip -q /tmp/m.zip -d /opt && "
               "mv /opt/Music-Source-Separation-Training-* /opt/msst && rm /tmp/m.zip",
               # остальные пакеты MSST — без зависимостей (чтобы не заменить PyTorch для видеокарты); не встали — не нужны Kim
               "grep -viE '^[[:space:]]*(torch|wxpython|pyaudio|keyboard|#|$)' /opt/msst/requirements.txt > /tmp/r.txt; "
               "while read -r p; do pip install -q --no-deps \"$p\" || true; done < /tmp/r.txt",
               "mkdir -p /opt/kim && wget -q -O /opt/kim/MelBandRoformer.ckpt " + KIM_URL + " && "
               "echo '87201f4d31afb5bc79993230fc49446918425574db48c01c405e44f365c7559e  "
               "/opt/kim/MelBandRoformer.ckpt' | sha256sum -c - && "
               "cp /opt/msst/configs/KimberleyJensen/config_vocals_mel_band_roformer_kj.yaml /opt/kim/",
               "python -c \"import torch; assert '+cu' in torch.__version__, torch.__version__\"")
           .env({"MPLBACKEND": "Agg", "PYTHONUNBUFFERED": "1"}))
cpu_img = (modal.Image.debian_slim(python_version="3.12")
           .apt_install("ffmpeg", "mkvtoolnix")
           .pip_install("numpy")
           .env({"PYTHONUNBUFFERED": "1"}))


# 1.51.13: Kim загружается в контейнере ОДИН раз (как kim_server на компьютере): процесс с моделью в видеопамяти
# берёт задания «JOB вход<TAB>выход» из stdin; раньше каждый вызов заново запускал Python, PyTorch и грузил веса.
# Сервер не запустился или сбой — как раньше, отдельным запуском inference.py
KIM_SRV = r"""
import os, sys, importlib.util, traceback
inf = sys.argv[1]
sys.argv = [inf] + sys.argv[2:]
sys.path.insert(0, os.path.dirname(inf))
spec = importlib.util.spec_from_file_location("msst_inference", inf)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
import torch
args = mod.parse_args_inference(None)
device = "cuda:0" if torch.cuda.is_available() else "cpu"
torch.backends.cudnn.benchmark = True
model, config = mod.get_model_from_config(args.model_type, args.config_path)
if "model_type" in config.training:
    args.model_type = config.training.model_type
ck = torch.load(args.start_check_point, weights_only=False, map_location="cpu")
mod.load_start_checkpoint(args, model, ck, type_="inference")
del ck
model = model.to(device).eval()
print("READY", flush=True)
for line in sys.stdin:
    line = line.rstrip("\n")
    if line == "QUIT":
        break
    if not line.startswith("JOB "):
        continue
    a_, b_ = line[4:].split("\t")
    try:
        args.input_folder, args.store_dir = a_, b_
        mod.run_folder(model, args, config, device, verbose=False)
        print("DONE", flush=True)
    except Exception as ex:
        traceback.print_exc()
        print("ERR " + str(ex).replace("\n", " ")[:500], flush=True)
    finally:
        if device.startswith("cuda"):
            torch.cuda.empty_cache()
"""
_KIM = {"p": None, "off": False}
KIM_ARGS = ["--model_type", "mel_band_roformer", "--config_path", KIM_CFG,
            "--start_check_point", "/opt/kim/MelBandRoformer.ckpt", "--flac_file", "--pcm_type", "PCM_24"]


def _kim_server():
    import subprocess
    p = _KIM["p"]
    if p is not None and p.poll() is None:
        return p
    _KIM["p"] = None
    with open("/tmp/kim_srv.py", "w", encoding="utf-8") as f:
        f.write(KIM_SRV)
    err = open("/tmp/kim_srv.err", "w")
    p = subprocess.Popen([sys.executable, "-u", "/tmp/kim_srv.py", "/opt/msst/inference.py"] + KIM_ARGS +
                         ["--input_folder", "/tmp", "--store_dir", "/tmp"], cwd="/opt/msst", stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=err, text=True, bufsize=1)
    for line in p.stdout:
        if line.startswith("READY"):
            _KIM["p"] = p
            return p
    raise RuntimeError("модель Kim не загрузилась")


def _kim_job(ind, outd):
    p = _kim_server()
    p.stdin.write("JOB " + ind + "\t" + outd + "\n")
    p.stdin.flush()
    for line in p.stdout:
        if line.startswith("DONE"):
            return
        if line.startswith("ERR"):
            raise RuntimeError(line[4:].strip())
    raise RuntimeError("процесс модели Kim завершился")


@app.function(image=gpu_img, gpu=GPU, timeout=1200, max_containers=NGPU, scaledown_window=SCALEDOWN, retries=2)
def kim_batch(files):
    """{имя: WAV} → {путь стема: FLAC} — Kim (MSST) на этой видеокарте; модель — в памяти контейнера."""
    import re, subprocess, tempfile
    t0 = time.time()
    d = tempfile.mkdtemp()
    ind, outd = os.path.join(d, "in"), os.path.join(d, "out")
    os.makedirs(ind)
    os.makedirs(outd)
    for n, b in files.items():
        with open(os.path.join(ind, n + ".wav"), "wb") as f:
            f.write(b)
    del files
    srv = False
    if not _KIM["off"]:
        try:
            _kim_job(ind, outd)
            srv = True
        except Exception:
            _KIM["off"] = True                    # дальше в этом контейнере — по-старому
            try:
                _KIM["p"].kill()
            except Exception:
                pass
            _KIM["p"] = None
            shutil.rmtree(outd, ignore_errors=True)
            os.makedirs(outd)
    if not srv:
        r = subprocess.run([sys.executable, "/opt/msst/inference.py"] + KIM_ARGS +
                           ["--input_folder", ind, "--store_dir", outd],
                           cwd="/opt/msst", capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError("Kim завершился с ошибкой:\n" + (r.stdout + "\n" + r.stderr)[-1500:])
    out = {}
    for dp, _, fs in os.walk(outd):
        for f in fs:
            rel = os.path.relpath(os.path.join(dp, f), outd)
            if f.lower().endswith((".flac", ".wav")) and re.search(r"speech|dialog|vocal", rel.lower()) and \
                    not re.search(r"instrum|other|music", f.lower()):
                with open(os.path.join(dp, f), "rb") as fi:
                    out[rel] = fi.read()
    shutil.rmtree(d, ignore_errors=True)
    return {"files": out, "secs": time.time() - t0, "cid": CID, "boot": T_BOOT, "end": time.time(), "srv": srv}


@app.function(image=cpu_img, cpu=CPU_N, memory=MEM_GB * 1024, timeout=3 * 3600)
def run_job(job_zip):
    """Обработка сэмпла до плана ИИ (colab_run.py); Kim — kim_batch на NGPU видеокартах. Отдаёт журнал, расход
    и ответ кусками (генератор)."""
    import re
    J = "/tmp/job"
    shutil.rmtree(J, ignore_errors=True)
    os.makedirs(J)
    p = os.path.join(J, "job.zip")
    with open(p, "wb") as f:
        f.write(job_zip)
    del job_zip
    with zipfile.ZipFile(p) as z:
        z.extractall(J)
    os.remove(p)
    os.environ["ATMOSDUB_JOB"] = J
    q = queue.Queue()
    used = {"gpu": 0.0, "cont": {}, "lost": 0.0}
    t0 = time.time()

    def gpu_secs(now):                # видеокарты — всё время каждого контейнера: запуск, работа, простой
        return used["lost"] + sum(max(0.0, e - b) + BOOT_EXTRA + min(SCALEDOWN, max(0.0, now - e))
                                  for b, e in used["cont"].values())

    def usd(now, secs):
        return secs * (GPU_PRICE + HOST_PRICE) + (now - t0) * CPU_PRICE

    def hook(ns, log):
        ns["bandit_ready"] = lambda mid: mid == "kim"
        ns["bandit_install"] = lambda *a, **k: None

        def separate(mid, in_dir, out_dir, R, log2, prog=lambda *a: None):
            if mid != "kim":
                raise RuntimeError("в Modal есть только модель Kim (запрошена " + str(mid) + ")")
            names = sorted(f[:-4] for f in os.listdir(in_dir) if f.lower().endswith(".wav"))
            if not names:
                raise RuntimeError("нет дорожек для Kim")
            # 1.51.99 (аудит): предел — с процессором, памятью и простоем, до прохода и во время него (раньше — только
            # после прохода и только по цене видеокарты)
            if usd(time.time(), gpu_secs(time.time())) >= RUN_CAP:
                raise RuntimeError("достигнут предел расходов этого запуска ($%.2f) — новый проход не начат" % RUN_CAP)
            nb = max(min(NGPU, len(names)), -(-len(names) // BATCH))
            groups = [names[i::nb] for i in range(nb)]
            shutil.rmtree(out_dir, ignore_errors=True)
            os.makedirs(out_dir)
            t = time.time()
            base, act = gpu_secs(t), min(nb, NGPU)

            def payloads():
                for g in groups:
                    yield {n: open(os.path.join(in_dir, n + ".wav"), "rb").read() for n in g}
            rq = queue.Queue()

            def feed():
                try:
                    for r_ in kim_batch.map(payloads()):
                        rq.put(("res", r_))
                    rq.put(("fin", None))
                except BaseException as ex_:
                    rq.put(("err", ex_))
            threading.Thread(target=feed, daemon=True).start()
            i = -1
            while True:
                try:
                    kind, res = rq.get(timeout=TICK)
                except queue.Empty:
                    kind, res = "tick", None
                # не меньше, чем «все карты этого прохода заняты всё его время»: зависшие карты ответов не шлют
                now = time.time()
                high = max(gpu_secs(now), base + act * (now - t + BOOT_EXTRA))
                if kind != "fin" and usd(now, high) >= RUN_CAP:
                    used["lost"] += max(0.0, high - gpu_secs(now))
                    log2("  Modal: достигнут предел расходов этого запуска ($%.2f) — всё останавливается" % RUN_CAP)
                    q.put(("end", 3))            # не ждать остальных: приложение закрывается вместе с видеокартами
                    raise RuntimeError("достигнут предел расходов этого запуска ($%.2f)" % RUN_CAP)
                if kind == "tick":
                    continue
                if kind == "fin":
                    break
                if kind == "err":
                    used["lost"] += max(0.0, high - gpu_secs(now))
                    raise res
                i += 1
                used["gpu"] += float(res["secs"])
                c_ = used["cont"].setdefault(res.get("cid") or str(i), [res.get("boot") or time.time(), 0.0])
                c_[1] = max(c_[1], float(res.get("end") or time.time()))
                for rel, b in res["files"].items():
                    dst = os.path.join(out_dir, "b%d" % i, rel)
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    with open(dst, "wb") as f:
                        f.write(b)
            log2("  Kim в Modal: %d дорожек на %d видеокарт(ах) %s — %.0f с; всего видеокарт %.0f с (≈$%.2f)" %
                 (len(names), min(nb, NGPU), GPU, time.time() - t, used["gpu"], used["gpu"] * GPU_PRICE))
            out = {}
            for d, _, fs in os.walk(out_dir):
                for f in fs:
                    full = os.path.join(d, f)
                    for n in names:
                        if n in os.path.relpath(full, out_dir):
                            if n not in out or len(os.path.basename(full)) < len(os.path.basename(out[n])):
                                out[n] = full
            if not out:
                raise RuntimeError("Kim отработал, но файлов речи не нашлось")
            return out
        ns["bandit_separate"] = separate

    g = {"LOG_SINK": lambda s: q.put(("log", s)), "NS_HOOK": hook, "PLACE": "Modal",
         "GPU_LABEL": "%s ×%d" % (GPU, NGPU)}

    def work():
        try:
            runpy.run_path(os.path.join(J, "colab_run.py"), init_globals=g, run_name="__main__")
            q.put(("end", 0))
        except SystemExit as e:
            q.put(("end", e.code or 0))
        except BaseException:
            q.put(("log", traceback.format_exc()))
            q.put(("end", 1))
    threading.Thread(target=work, daemon=True).start()
    while True:
        m = q.get()
        if m[0] == "log":
            yield ("log", m[1])
        else:
            code = m[1]
            break
    now = time.time()
    bill = gpu_secs(now)
    yield ("cost", bill, now - t0, used["gpu"], len(used["cont"]))
    ans = sorted(glob.glob(os.path.join(J, "AtmosDub_Colab_otvet_*.zip")))
    if code or not ans:
        shutil.rmtree(J, ignore_errors=True)
        yield ("fail", "обработка в Modal не удалась — журнал выше")
        return
    with open(ans[0], "rb") as f:
        while True:
            b = f.read(32 << 20)
            if not b:
                break
            yield ("data", b)
    name = os.path.basename(ans[0])
    shutil.rmtree(J, ignore_errors=True)
    yield ("done", name)


def main():
    zp, outd = sys.argv[1], sys.argv[2]
    with open(zp, "rb") as f:
        data = f.read()
    tmp, fo, ok, got = os.path.join(outd, "modal_otvet.part"), None, False, 0
    t_s, setup = time.time(), None
    with modal.enable_output():
        with app.run():
            for item in run_job.remote_gen(data):
                kind = item[0]
                if setup is None:
                    setup = time.time() - t_s       # сборка образов и запуск управляющего контейнера
                if kind == "log":
                    print(item[1], flush=True)
                elif kind == "cost":
                    print("__COSTTAG__ %s %.1f %.1f %.1f %.1f %d" % (GPU, item[1], item[2], setup or 0.0, item[3],
                                                                    item[4]), flush=True)
                elif kind == "data":
                    fo = fo or open(tmp, "wb")
                    fo.write(item[1])
                    got += len(item[1])
                    print("__DLTAG__ %d" % (got >> 20), flush=True)
                elif kind == "fail":
                    print("✗ " + item[1], flush=True)
                elif kind == "done" and fo:
                    fo.close()
                    fo = None
                    dst = os.path.join(outd, item[1])
                    os.replace(tmp, dst)
                    print("__ANSTAG__ " + dst, flush=True)
                    ok = True
    if fo:
        fo.close()
    if not ok:
        try:
            os.remove(tmp)
        except Exception:
            pass
        sys.exit(1)


if __name__ == "__main__":
    main()
'''


def modal_python():
    p = os.path.join(MODAL_VENV, "Scripts", "python.exe") if IS_WIN else os.path.join(MODAL_VENV, "bin", "python")
    return p if os.path.isfile(p) else None


def modal_cli():
    p = os.path.join(MODAL_VENV, "Scripts", "modal.exe") if IS_WIN else os.path.join(MODAL_VENV, "bin", "modal")
    return p if os.path.isfile(p) else None


def modal_env():
    e = dict(os.environ)
    e.update(PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    return e


def modal_install(log=lambda t: None):
    if modal_python() and modal_cli():
        return True
    uv = _uv_for_pip(log)
    if not uv:
        raise RuntimeError("нет установщика uv — нужен интернет")
    os.makedirs(MODAL_DIR, exist_ok=True)
    e = modal_env()
    e["UV_PYTHON_INSTALL_DIR"] = os.path.join(MODAL_DIR, "python")
    e["UV_CACHE_DIR"] = os.path.join(MODAL_DIR, "uv_cache")
    log("  Modal: установка клиента (Python 3.12 и пакет modal, ~100 МБ)…")
    for cmd in ([uv, "venv", "--python", "3.12", MODAL_VENV],
                [uv, "pip", "install", "--python", os.path.join(MODAL_VENV, "Scripts" if IS_WIN else "bin",
                                                                 "python" + EXE), "--upgrade", "modal"]):
        r = subprocess.run(cmd, capture_output=True, text=True, env=e, creationflags=NOWIN)
        if r.returncode != 0:
            raise RuntimeError("клиент Modal не установился:\n" + (r.stdout + r.stderr)[-800:])
    shutil.rmtree(e["UV_CACHE_DIR"], ignore_errors=True)
    return bool(modal_python() and modal_cli())


def modal_logged_in():
    return bool(os.environ.get("MODAL_TOKEN_ID") or os.path.isfile(os.path.join(os.path.expanduser("~"),
                                                                                ".modal.toml")))


def modal_login_start(log=lambda t: None):
    p = subprocess.Popen([modal_cli(), "token", "new"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, env=modal_env(), creationflags=NOWIN)

    def read():
        opened = False
        for ln in p.stdout:
            m = re.search(r"https://modal\.com/\S+", ln)
            if m and not opened:
                opened = True
                open_system(m.group(0).rstrip(".,)"))
                log("  Modal: вход на сайте — " + m.group(0))
            elif ln.strip() and "token" in ln.lower():
                log("  Modal: " + ln.strip()[:200])
    threading.Thread(target=read, daemon=True).start()
    return p


def modal_month():
    return time.strftime("%Y-%m")


def modal_spent(s):
    m = modal_month()
    return float((s.get("modal_spent") or {}).get(m, 0.0)) + \
        float((s.get("modal_hold") or {}).get(m, 0.0)) * modal_factor(s)


def modal_run_cap(s, est=0.0):
    return round(max(0.0, min(max(MODAL_RUN_CAP, 1.5 * est), MODAL_FREE - modal_spent(s))) /
                 max(1.0, modal_factor(s)), 4)


def modal_estimate(s, gpu, dur_s):
    try:
        own = float((s.get("modal_rate") or {}).get(gpu) or 0.0)
    except Exception:
        own = 0.0
    return max(0.0, float(dur_s or 0)) / 60.0 * (own or MODAL_RATE) * modal_factor(s), own > 0


def modal_rate_add(s, gpu, raw, dur_s):
    if not dur_s or dur_s < 60 or raw <= 0:
        return
    d = dict(s.get("modal_rate") or {})
    new = raw / (dur_s / 60.0)
    d[gpu] = round((float(d[gpu]) + new) / 2 if d.get(gpu) else new, 4)
    s["modal_rate"] = d
    try:
        save_settings(s)
    except Exception:
        pass


_MODAL_LIVE = [False]


def modal_hold(s, raw):
    _MODAL_LIVE[0] = True
    s["modal_hold"] = {modal_month(): round(max(0.0, float(raw)), 4)}
    try:
        save_settings(s)
    except Exception:
        pass


def modal_hold_settle(s):
    h = s.get("modal_hold") or {}
    raw = float(h.get(modal_month(), 0.0))
    if not h:
        return 0.0
    return modal_add_spent(s, raw, guess=True)


def modal_factor(s):
    try:
        return max(0.5, min(5.0, float(s.get("modal_factor") or 1.0)))
    except Exception:
        return 1.0


def modal_add_spent(s, raw, guess=False):
    m = modal_month()
    _MODAL_LIVE[0] = False
    if guess and raw > 0:
        s["modal_guess"] = {m: True}
    s.pop("modal_hold", None)
    for key, add in (("modal_spent", raw * modal_factor(s)), ("modal_raw", raw)):
        d = {k: v for k, v in (s.get(key) or {}).items() if k >= time.strftime("%Y-")}
        d[m] = round(float(d.get(m, 0.0)) + float(add), 4)
        s[key] = d
    try:
        save_settings(s)
    except Exception:
        pass
    return raw * modal_factor(s)


def modal_calibrate(s, site_usd):
    m, live = modal_month(), _MODAL_LIVE[0]
    if s.get("modal_hold") and not live:
        modal_hold_settle(s)
    guess = live or bool((s.get("modal_guess") or {}).get(m))
    raw = float((s.get("modal_raw") or {}).get(m, 0.0))
    site0, raw0 = ((s.get("modal_cal") or {}).get(m) or [0.0, 0.0])
    if not guess and raw - raw0 > 0.02 and site_usd > site0:
        s["modal_factor"] = round(max(0.5, min(5.0, (site_usd - site0) / (raw - raw0))), 3)
    s["modal_cal"] = {m: [round(float(site_usd), 4), round(raw, 4)]}
    d = dict(s.get("modal_spent") or {})
    d[m] = round(float(site_usd), 4)
    s["modal_spent"] = d
    s.pop("modal_guess", None)
    if live:
        s["modal_guess"] = {m: True}
    try:
        save_settings(s)
    except Exception:
        pass
    return modal_factor(s)


def modal_gpu(s):
    g = s.get("modal_gpu") or "L4"
    return g if g in MODAL_GPUS else "L4"


def modal_ngpu(s):
    try:
        return max(1, min(MODAL_MAX_GPU, int(s.get("modal_n") or 4)))
    except Exception:
        return 4


def modal_auto_n(n_max, dur_s):
    import math
    try:
        need = math.ceil(float(dur_s) / 60.0 / MODAL_MIN_PER_GPU)
    except Exception:
        return n_max
    return max(1, min(n_max, max(2, need)))


def modal_cost(gpu, bill_s, wall_s, setup_s=0.0):
    return (bill_s * (MODAL_GPUS.get(gpu, MODAL_GPUS["A10"]) + MODAL_GPU_HOST_S) +
            (wall_s + setup_s) * MODAL_CPU_S)


def modal_cost_max(gpu, n, wall_s):
    return wall_s * (n * (MODAL_GPUS.get(gpu, MODAL_GPUS["A10"]) + MODAL_GPU_HOST_S) + MODAL_CPU_S)


def modal_kill(p):
    if p is None or p.poll() is not None:
        return
    try:
        if IS_WIN:
            p.kill()
            return
        import signal
        p.send_signal(signal.SIGINT)

        def hard():
            try:
                p.wait(timeout=8)
            except Exception:
                try:
                    p.kill()
                except Exception:
                    pass
        threading.Thread(target=hard, daemon=True).start()
    except Exception:
        pass


def modal_script_write(path, gpu, n, cap=None):
    t = (MODAL_JOB_SRC.replace("__GPU__", gpu).replace("__NGPU__", str(int(n)))
         .replace("__PRICE__", repr(MODAL_GPUS[gpu])).replace("__RUNCAP__", repr(float(MODAL_RUN_CAP if cap is None else cap)))
         .replace("__HOSTPRICE__", repr(MODAL_GPU_HOST_S)).replace("__CPUPRICE__", repr(MODAL_CPU_S))
         .replace("__CPUN__", str(MODAL_CPU_N)).replace("__MEMGB__", str(MODAL_MEM_GB))
         .replace("__COSTTAG__", MODAL_COST_TAG).replace("__ANSTAG__", MODAL_ANSWER_TAG)
         .replace("__DLTAG__", MODAL_DL_TAG))
    with open(path, "w", encoding="utf-8") as f:
        f.write(t)
    return path
