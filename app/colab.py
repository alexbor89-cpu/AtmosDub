# -*- coding: utf-8 -*-

COLAB_NOTEBOOK_URL = ""
COLAB_HOME = "https://colab.research.google.com/"
COLAB_ZIP = "AtmosDub_Colab_{id}.zip"
COLAB_ANSWER = "AtmosDub_Colab_otvet_{id}"
COLAB_FLAGS = "colab_flags.json"
COLAB_NOTEBOOK = "AtmosDub_Colab.ipynb"
COLAB_FLAG_KEYS = ("ai_model_used", "kim_check_ok", "dom_refind_ok", "risk_refind_ok", "ai_clean2_ok",
                   "ai_full_skip_logged")
COLAB_FLAG_PREFIX = ("ai_full_", "ru2_")




COLAB_CARRY_FILE = "carry.json"
COLAB_CARRY_VER = 1


COLAB_CARRY_DONE = ("srccheck", "verify", "offsets", "qa_refs")






COLAB_CARRY_KEYS = ("duration", "branches", "delays", "ru_voice", "pres", "bal_en", "bal_ru", "dtsx_mode", "sync_stat",
                    "ru_poor")
COLAB_CARRY_RAW = ("qa_ru.raw", "qa_en.raw")

COLAB_CARRY_UPMIX = ("offsets", "delays", "sync_stat", "bal_ru", "qa_refs", "qa_ru.raw")
COLAB_CARRY_QA_WAIT = 600



COLAB_CARRY_PATH = ("verify", "offsets", "duration", "branches", "delays", "sync_stat", "pres", "dtsx_mode")



COLAB_CARRY_SKIP = ("pres",)

COLAB_CELL = r'''#@title AtmosDub — ИИ сэмпла на видеокарте Google Colab
#@markdown 1. Нажмите ▶ слева. 2. «Выбрать файлы» → архив **AtmosDub_Colab_….zip** (его подготовила AtmosDub).
#@markdown 3. Дождитесь конца — ответ скачается сам, AtmosDub найдёт его в «Загрузках» и продолжит.
import os, sys, glob, shutil, zipfile, subprocess
from google.colab import files
if subprocess.run("nvidia-smi", shell=True, capture_output=True).returncode != 0:
    raise SystemExit("Нет видеокарты: «Среда выполнения» → «Сменить среду выполнения» → T4 GPU → «Сохранить», "
                     "затем ▶ ещё раз.")
os.makedirs("/content/in", exist_ok=True)
os.chdir("/content/in")
for f in glob.glob("/content/in/*"):
    os.remove(f)
print("Выберите архив AtmosDub_Colab_….zip:")
up = files.upload()
z = [k for k in up if k.startswith("AtmosDub_Colab_") and k.endswith(".zip")]
if not z:
    raise SystemExit("Это не архив AtmosDub_Colab_….zip — нажмите ▶ ещё раз и выберите его.")
del up
shutil.rmtree("/content/job", ignore_errors=True)
with zipfile.ZipFile(z[0]) as a:
    a.extractall("/content/job")
os.remove(z[0])
p = subprocess.Popen([sys.executable, "-u", "/content/job/colab_run.py"], stdout=subprocess.PIPE,
                     stderr=subprocess.STDOUT, text=True, bufsize=1)
for ln in p.stdout:
    print(ln, end="")
p.wait()
out = glob.glob("/content/job/AtmosDub_Colab_otvet_*.zip")
if p.returncode == 0 and out:
    files.download(out[0])
    print("Готово: ответ скачивается — вернитесь в AtmosDub.")
else:
    raise SystemExit("Не получилось — журнал выше.")
'''

COLAB_RUN_SRC = r'''# -*- coding: utf-8 -*-
"""AtmosDub в Google Colab: обработка сэмпла до плана ИИ (Kim на видеокарте) → архив ответа для программы."""
import os, sys, json, glob, time, queue, shutil, runpy, zipfile, threading, subprocess, traceback

J = os.environ.get("ATMOSDUB_JOB", "/content/job")
PLACE = globals().get("PLACE") or os.environ.get("ATMOSDUB_PLACE") or "Google Colab"   # где идёт работа (Modal,
                                                     # свой сервер — своё)
SINK = globals().get("LOG_SINK")                     # Modal: строки журнала — в программу, а не на экран
os.chdir(J)
# Colab задаёт графикам свой вывод (module://matplotlib_inline…) — Python модели его не знает и падает на импорте
os.environ["MPLBACKEND"] = "Agg"
job = json.load(open(os.path.join(J, "job.json"), encoding="utf-8"))
T0 = time.time()
LOG = open(os.path.join(J, "colab_log.txt"), "w", encoding="utf-8")


def log(s):
    s = "[" + time.strftime("%H:%M:%S") + "] " + str(s)
    if SINK:
        SINK(s)
    else:
        print(s, flush=True)
    LOG.write(s + "\n")
    LOG.flush()


def gpu_name():
    if globals().get("GPU_LABEL"):
        return GPU_LABEL
    try:
        return subprocess.run(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"], capture_output=True,
                              text=True).stdout.strip().splitlines()[0]
    except Exception:
        return ""


def main():
    log("AtmosDub " + job["version"] + " (" + PLACE + "); видеокарта: " + (gpu_name() or "нет"))
    log("Сэмпл: " + job["cut"])
    if not shutil.which("mkvmerge"):
        log("Установка MKVToolNix…")   # 1.51.89: статусы — без первого лица
        subprocess.run("apt-get -qq update && apt-get -qq install -y mkvtoolnix", shell=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for f in glob.glob(os.path.join(J, "tools", "*")):
        if os.path.isfile(f):
            os.chmod(f, 0o755)
    g = runpy.run_path(os.path.join(J, job["program"]), run_name="atmosdub_colab")
    ns = g["load_program"]()
    ns["SETTINGS"] = os.path.join(J, "settings_test.json")
    ns["TEST_MODE"] = True
    if ns.get("np") is None and "ensure_numpy" in ns:
        ns["ensure_numpy"]()
    if globals().get("NS_HOOK"):                      # Modal: Kim — на нескольких видеокартах сразу
        NS_HOOK(ns, log)
    settings = ns["load_settings"]()
    R = ns["Runner"](log)
    last = {"t": 0.0, "txt": None}

    def prog(f, t=""):
        if t != last["txt"] or time.time() - last["t"] > 30:
            last.update(t=time.time(), txt=t)
            try:
                log("  … " + (t + " " if t else "") + str(int(float(f) * 100)) + " %")
            except Exception:
                pass
    mid = job.get("model") or "kim"
    if not ns["bandit_ready"](mid):
        log("Установка ИИ: PyTorch для видеокарты и модель Kim (несколько минут)…")
        ns["bandit_install"](mid, prog, log, R)
    if not ns["bandit_ready"](mid):
        raise RuntimeError("модель " + mid + " не установилась")
    # 1.51.22: свой сервер — ускоритель TensorRT для Kim (один раз; не встал — Kim считает обычным PyTorch)
    if os.environ.get("ATMOSDUB_TRT") == "1" and mid == "kim" and "kim_trt_ready" in ns and not ns["kim_trt_ready"]():
        log("Установка ускорителя TensorRT для Kim (один раз, несколько минут)…")
        try:
            ns["kim_trt_install"](lambda f: None, log)
            log("TensorRT для Kim готов")
        except Exception as ex:
            log("TensorRT не встал — Kim считает обычным PyTorch: " + str(ex)[-300:])
    # 1.51.22: свой сервер — раз в 2 минуты загрузка видеокарты и процессора (по ней видно, во что упирается скорость)
    if os.environ.get("ATMOSDUB_GPU_LOG") == "1":
        def mon():
            dev = os.environ.get("CUDA_VISIBLE_DEVICES", "0").split(",")[0] or "0"
            ncpu = os.cpu_count() or 1
            while True:
                time.sleep(120)
                try:
                    q = subprocess.run(["nvidia-smi", "-i", dev, "--query-gpu=utilization.gpu,memory.used,memory.total",
                                        "--format=csv,noheader,nounits"], capture_output=True, text=True,
                                       timeout=20).stdout.strip().split(",")
                    g = f"видеокарта: загрузка {int(q[0])} %, память {float(q[1]) / 1024:.0f} из {float(q[2]) / 1024:.0f} ГБ"
                except Exception:
                    g = "видеокарта: нет данных"
                try:
                    la = os.getloadavg()[0]
                    c = f"процессор: занято {la:.1f} из {ncpu} ядер"
                except Exception:
                    c = ""
                log("  [загрузка] " + g + ("; " + c if c else ""))
        threading.Thread(target=mon, daemon=True).start()
    tools = {n: ns["find_tool"](n, settings) for n in ns["TOOL_INFO"]}
    # 1.51.99 (аудит): с Windows программа разбора TrueHD (truehdd.exe) здесь не запускается — ставится сборка для Linux
    en_ = job["cfg"].get("en") or {}
    if not tools.get("truehdd") and en_.get("codec") == "truehd":
        log("Установка truehdd (разбор TrueHD)…")
        why = ""
        try:
            ns["install_tool"]("truehdd", lambda f: None, log)
        except Exception as ex:
            why = ": " + str(ex)[-300:]
        tools["truehdd"] = ns["find_tool"]("truehdd", settings)
        if not tools["truehdd"]:
            if en_.get("atmos"):                    # без него объекты не разобрать
                raise RuntimeError("truehdd для TrueHD Atmos не установился" + why)
            log("! truehdd не установился" + why)
    log("Программы: " + ", ".join(k + (" ✓" if v else " —") for k, v in tools.items()))
    cut = os.path.join(J, job["cut"])
    where = {job["deck_cut"]: cut}                  # 1.51.99: оригинал и озвучка из «Другой файл…» — свои файлы
    for a_ in job.get("media") or []:
        where[a_] = os.path.join(J, *a_.split("/"))
        if not os.path.isfile(where[a_]):
            raise RuntimeError("в задании нет файла " + os.path.basename(a_))

    def fix(v):
        if isinstance(v, str) and v in where:
            return where[v]
        if isinstance(v, list):
            return [fix(x) for x in v]
        if isinstance(v, dict):
            return {k: fix(x) for k, x in v.items()}
        return v
    cfg = fix(job["cfg"])
    work = os.path.join(J, "work")
    cfg.update(work=work, tools=tools, out_mkv=os.path.join(J, "out.mkv"), source_size=os.path.getsize(cut),
               cleanup=False, qa=False, auto_dme=False)
    if isinstance(cfg.get("sync_from"), str) and not os.path.exists(cfg["sync_from"]):
        cfg["sync_from"] = None
    q = queue.Queue()
    p = ns["Pipeline"](cfg, q)
    p.start()
    got = None
    warn = set()                                      # 1.51.107: этапы с замечаниями (сервер ответил на вопрос сам)
    while True:
        try:
            m = q.get(timeout=2)
        except queue.Empty:
            if not p.is_alive():
                break
            continue
        k = m[0]
        if k == "log":
            log(m[1])
        elif k == "step":
            if len(m) > 2 and m[2] == "warn":
                warn.add(m[1])
            log("— " + str(m[1]) + (": " + str(m[3]) if len(m) > 3 and m[3] else ""))
        elif k == "progress":
            prog(m[1], m[2] if len(m) > 2 else "")
        elif k == "ask":
            _, title, text, ev, res, default = m
            log("Вопрос «" + str(title) + "» — ответ по умолчанию: " + ("Да" if default else "Нет"))
            res["answer"] = default
            ev.set()
        elif k == "ai_plan":
            got = m
            break
        elif k == "error":
            raise RuntimeError(m[1])
        elif k in ("cancelled", "finished"):
            break
        else:
            for x in m:                       # неизвестный вопрос окна — дальше как по умолчанию
                if isinstance(x, threading.Event):
                    x.set()
    if not got:
        raise RuntimeError("обработка закончилась, а план ИИ так и не открылся")
    cj = job.get("carry")
    th = getattr(p, "qa_thread", None)
    if cj and th is not None and th.is_alive():
        # 1.51.107 (18.12): образцы центров для проверки речи (qa_refs) идут в фоне — дождаться (не дольше cj["wait"]),
        # иначе остановка ниже их оборвёт и на месте они делались бы заново (~15 мин на целом фильме)
        log("Ожидание образцов центров для проверки речи (не больше " + str(max(1, round(cj["wait"] / 60))) + " мин)…")
        t_ = time.time()
        while th.is_alive() and time.time() - t_ < cj["wait"]:
            th.join(2)
            while True:
                try:
                    m = q.get_nowait()
                except queue.Empty:
                    break
                if m[0] == "log":
                    log(m[1])
        if th.is_alive():
            log("Образцы центров не готовы — в ответ не идут (на месте сделаются заново)")
    p.runner.kill()
    p.join(60)
    st = dict(p.st)
    # 1.51.107 (18.12): замечания прошлых запусков этого задания (свой сервер продолжает старую работу: этап «уже
    # сделан», вопроса в этом запуске не было) — из состояния (Pipeline.warn_mark)
    warn |= set(x_ for x_ in (st.get("srv_warn") or []) if isinstance(x_, str))
    flags = {k: v for k, v in st.items()
             if k in job["flag_keys"] or any(k.startswith(x) for x in job["flag_prefix"])}
    kp = os.path.join(work, ns["AI_MAP_KEY"])
    key = json.load(open(kp, encoding="utf-8"))
    key["en"], key["ru"] = job["deck_key"]["en"], job["deck_key"]["ru"]    # файл сэмпла на компьютере (с видео)
    json.dump(key, open(kp, "w", encoding="utf-8"), ensure_ascii=False)
    secs = int(time.time() - T0)
    json.dump({"id": job["id"], "version": job["version"], "flags": flags, "secs": secs, "gpu": gpu_name(),
               "place": PLACE},
              open(os.path.join(work, job["flags_file"]), "w", encoding="utf-8"), ensure_ascii=False)
    carry = None
    if cj:
        # 1.51.107 (18.12): перенос состояния — по белому списку из задания (COLAB_CARRY_*): этапы и ключи, не
        # зависящие от путей и файлов этого компьютера. Этап с замечанием (вопрос, на который сервер ответил сам) —
        # не переносится: на месте его покажут человеку
        raws = [os.path.join(work, n_) for n_ in cj["raw"]]
        # qa_thread нет — образцы готовы с прошлого запуска на этом сервере (продолжение задания): тоже едут
        qa_ok = bool((th is None or not th.is_alive()) and "qa_refs" in st.get("done", []) and
                     not getattr(p, "qa_err", None) and all(os.path.isfile(f_) and os.path.getsize(f_) for f_ in raws))
        done_ = [k_ for k_ in cj["done"] if k_ in st.get("done", []) and k_ != "qa_refs" and k_ not in warn]
        if qa_ok:
            done_.append("qa_refs")
        en_ = cfg.get("en") or {}
        up_ = st.get("ru_upmix") or {}
        carry = {"ver": cj["ver"], "job": job["id"], "jkey": job.get("jkey"), "version": job["version"],
                 "place": PLACE, "mode": "joc" if getattr(p, "joc", False) else "dtsx" if getattr(p, "dtsx", False)
                 else "atmos" if en_.get("atmos") else "channels",
                 "done": done_, "st": {k_: st[k_] for k_ in cj["keys"] if st.get(k_) is not None},
                 # раскладка стерео озвучки целиком (af, gain, fp, ffmpeg): на месте сверяется по звуку (_ru_up_same) —
                 # тег af у той же версии программы совпадает всегда, а surround в ffmpeg 4.4 и 6.1 громче по-разному
                 "ru_upmix_af": up_.get("af"), "ru_upmix": st.get("ru_upmix") if isinstance(st.get("ru_upmix"), dict)
                 else None,
                 "raw": {os.path.basename(f_): os.path.getsize(f_) for f_ in raws} if qa_ok else {},
                 "warn": sorted(warn)}
        log("Перенос состояния: этапы " + (", ".join(done_) or "—") + "; данные " +
            (", ".join(carry["st"]) or "—") + ("; образцы центров " + str(round(sum(carry["raw"].values()) / 2 ** 20))
                                              + " МБ" if qa_ok else "; образцов центров нет") +
            ("; с замечаниями (на месте заново): " + ", ".join(sorted(warn)) if warn else ""))
    out = os.path.join(J, job["answer"] + ".zip")
    log("Упаковка ответа…")
    with zipfile.ZipFile(out + ".tmp", "w", allowZip64=True) as z:
        for rel in ("ai_map.npz", ns["AI_MAP_KEY"], job["flags_file"]):
            z.write(os.path.join(work, rel), rel, zipfile.ZIP_DEFLATED)
        if carry is not None:
            for n_ in carry["raw"]:
                z.write(os.path.join(work, n_), n_, zipfile.ZIP_DEFLATED)
            z.writestr(cj["file"], json.dumps(carry, ensure_ascii=False, indent=1, default=str), zipfile.ZIP_DEFLATED)
        for d, _, fs in os.walk(os.path.join(work, "ai_stems")):
            for f in fs:
                full = os.path.join(d, f)
                rel = os.path.relpath(full, work).replace(os.sep, "/")
                z.write(full, rel, zipfile.ZIP_STORED if f.lower().endswith((".flac", ".npz")) else
                        zipfile.ZIP_DEFLATED)
        log("Готово за " + str(secs // 60) + " мин " + str(secs % 60) + " с; ответ — " +
            str(round(os.path.getsize(out + ".tmp") / 2 ** 20)) + " МБ")
        LOG.flush()
        z.write(os.path.join(J, "colab_log.txt"), "colab_log.txt")
    os.replace(out + ".tmp", out)


try:
    main()
except Exception:
    log(traceback.format_exc())
    sys.exit(1)
'''


def colab_notebook_url(s=None):
    return (s or {}).get("colab_url") or COLAB_NOTEBOOK_URL or COLAB_HOME


def colab_notebook_write(path):
    nb = {"nbformat": 4, "nbformat_minor": 0,
          "metadata": {"accelerator": "GPU", "colab": {"provenance": [], "gpuType": "T4", "name": COLAB_NOTEBOOK},
                       "kernelspec": {"name": "python3", "display_name": "Python 3"},
                       "language_info": {"name": "python"}},
          "cells": [{"cell_type": "code", "execution_count": None, "metadata": {"cellView": "form"},
                     "outputs": [], "source": COLAB_CELL.splitlines(True)}]}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)
    return path


def colab_download_dirs(extra=()):
    out = []
    try:
        r = subprocess.run(["xdg-user-dir", "DOWNLOAD"], capture_output=True, text=True, timeout=5)
        if r.returncode == 0 and r.stdout.strip():
            out.append(r.stdout.strip())
    except Exception:
        pass
    h = os.path.expanduser("~")
    out += [os.path.join(h, "Downloads"), os.path.join(h, "Загрузки")] + [e for e in extra if e]
    seen, res = set(), []
    for d in out:
        k = os.path.normcase(os.path.abspath(d))
        if k not in seen and os.path.isdir(d):
            seen.add(k)
            res.append(d)
    return res


def _colab_key_file(p):
    try:
        return [os.path.basename(p), os.path.getsize(p)]
    except Exception:
        return [os.path.basename(str(p)), None]


def _colab_tag_dur(st):
    t = (st.get("tags") or {})
    v = t.get("DURATION") or t.get("duration") or next((t[k] for k in t if k.upper().startswith("DURATION")), None)
    if not v:
        try:
            return float(st.get("duration")) or None
        except (TypeError, ValueError):
            return None
    try:
        h, m, sec = str(v).split(":")
        return int(h) * 3600 + int(m) * 60 + float(sec)
    except Exception:
        return None


def _colab_light(cut, tools, tmp_dir, log):
    ff, fp = tools.get("ffmpeg"), tools.get("ffprobe")

    def no(why):
        log(f"  Colab: копия сэмпла без видео не получилась ({why}) — в архив идёт сэмпл целиком")
        return None
    if not (ff and fp):
        return no("нет ffmpeg или ffprobe")
    light = None
    try:
        ci = ffprobe_json(fp, cut)
        ss = ci.get("streams") or []
        if not any(s.get("codec_type") == "video" for s in ss):
            return None
        maps = []
        for s in ss:
            maps += ["-map", "0:v:0" if s.get("codec_type") == "video" else f"1:{s['index']}"]
        dur = float(ci.get("format", {}).get("duration") or 0)
        if dur <= 0:
            return no("неизвестна длина")
        os.makedirs(tmp_dir, exist_ok=True)
        light = os.path.join(tmp_dir, os.path.basename(cut))
        r = subprocess.run([ff, "-v", "error", "-y", "-f", "lavfi", "-i",
                            f"color=c=black:s=16x16:r=1:d={dur:.3f}", "-i", cut,
                            *maps, "-c", "copy", "-c:v", "ffv1",
                            "-map_metadata", "1", "-map_chapters", "-1",
                            "-copyts", light],
                           capture_output=True, creationflags=NOWIN, timeout=1800)
        if r.returncode != 0 or not os.path.isfile(light):
            return no((r.stderr or b"").decode("utf-8", "replace").strip()[-200:] or f"код {r.returncode}")
        ls = ffprobe_json(fp, light).get("streams") or []
        ok = len(ls) == len(ss)
        for a, b in zip(ss, ls):
            if ok and a.get("codec_type") == "video":
                ok = b.get("codec_type") == "video"
                continue
            if not ok:
                break
            ok = all(a.get(k) == b.get(k) for k in ("index", "codec_type", "codec_name", "channels", "sample_rate"))
            if ok and a.get("codec_type") == "audio":
                ok = abs(float(a.get("start_time") or 0) - float(b.get("start_time") or 0)) < 0.0005
                da, db = _colab_tag_dur(a), _colab_tag_dur(b)
                if ok and da and db and abs(da - db) > 0.1:
                    ok = False
                    log(f"  Colab: в копии дорожка {a.get('index')} — {fmt_time(db)}, в исходнике {fmt_time(da)}")
        if not ok:
            os.remove(light)
            return no("дорожки не совпали с сэмплом")
        return light
    except Exception as ex:
        try:
            if light:
                os.remove(light)
        except Exception:
            pass
        return no(ex)


CLOUD_SETTINGS = ("ai_by_obj", "ai_main_model", "ai_full_models", "ai_spot_models", "ai_ru2", "ai_ru2_model",
                  "ai_steps_wav")


def cloud_settings(s):
    out = {k: s[k] for k in CLOUD_SETTINGS if k in s}
    own = []
    for m in s.get("ai_custom_models") or []:
        try:
            own.append({"id": m["id"], "title": m.get("title"), "type": m["type"],
                        "cfg": re.split(r"[\\/]", str(m["cfg"]))[-1], "ckpt": re.split(r"[\\/]", str(m["ckpt"]))[-1]})
        except Exception:
            continue
    if own:
        out["ai_custom_models"] = own
    return out


def colab_sources(cfg):
    same = lambda p: os.path.normcase(os.path.realpath(p))
    cut = cfg["source"]
    srcs, arcs, seen = [(cut, os.path.basename(cut))], {cut: os.path.basename(cut)}, {same(cut): os.path.basename(cut)}
    for p in (cfg.get("en_src"), cfg.get("ru_src")):
        if not p:
            continue
        if same(p) not in seen:
            seen[same(p)] = f"media{len(srcs)}/{os.path.basename(p)}"
            srcs.append((p, seen[same(p)]))
        arcs[p] = seen[same(p)]
    return srcs, arcs


def colab_prepare(cfg, tools, out_dir, prog=lambda f, t="": None, log=lambda t: None, place="Colab", no_media=False,
                  extra=None):
    import uuid
    import zipfile
    jid = uuid.uuid4().hex[:8]
    cut = cfg["source"]
    srcs, arcs = colab_sources(cfg)
    for p_, a_ in srcs[1:]:
        if not os.path.isfile(p_):
            raise RuntimeError(f"нет файла с оригиналом или озвучкой: {p_}")
        log(f"  {place}: в задание идёт и отдельный файл {os.path.basename(p_)}")
    os.makedirs(out_dir, exist_ok=True)
    tmp = os.path.join(out_dir, "colab_tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    me = os.path.abspath(__file__)
    files = [(me, os.path.basename(me))]
    app_ = os.path.join(os.path.dirname(me), "app")
    if os.path.basename(me).lower() == "atmosdubl.pyw" and os.path.isdir(app_):
        files += [(os.path.join(app_, f), "app/" + f) for f in sorted(os.listdir(app_)) if f.endswith((".py", ".pyw"))]
    td = tools.get("truehdd")
    if td and os.path.isfile(td) and not td.lower().endswith(".exe"):
        files.append((td, "tools/" + os.path.basename(td)))
    try:
        ce_ = cavern_exe()
    except Exception:
        ce_ = None
    if ce_:
        cd_ = os.path.dirname(ce_)
        for f_ in sorted(os.listdir(cd_)):
            if (f_.lower().endswith(".dll") and f_.lower().startswith(("cavern.", "cavernize."))) or \
                    f_.lower() == "cavernizegui.exe":
                files.append((os.path.join(cd_, f_), "tools/cavern/" + f_))
    name_ = os.path.basename(cut)

    def hide(v):
        if isinstance(v, str):
            return arcs[v] if v in arcs else os.path.basename(v) if os.path.isabs(v) else v
        if isinstance(v, (list, tuple)):
            return [hide(x) for x in v]
        return {k: hide(x) for k, x in v.items()} if isinstance(v, dict) else v
    job_cfg = {k: ("" if k in ("work", "out_mkv") else hide(v)) for k, v in cfg.items() if k != "tools"}
    job = {"id": jid, "version": VERSION_LABEL, "program": os.path.basename(me), "cut": os.path.basename(cut),
           "deck_cut": name_, "media": [a_ for _, a_ in srcs[1:]], "jkey": server_job_key(cfg), "model": "kim", "answer": COLAB_ANSWER.format(id=jid), "flags_file": COLAB_FLAGS,
           "flag_keys": list(COLAB_FLAG_KEYS), "flag_prefix": list(COLAB_FLAG_PREFIX),
           "carry": {"file": COLAB_CARRY_FILE, "ver": COLAB_CARRY_VER, "done": list(COLAB_CARRY_DONE),
                     "keys": list(COLAB_CARRY_KEYS), "raw": list(COLAB_CARRY_RAW), "wait": COLAB_CARRY_QA_WAIT},
           "deck_key": {"en": _colab_key_file(cfg.get("en_src") or cut), "ru": _colab_key_file(cfg.get("ru_src") or cut)},
           "made": time.strftime("%Y-%m-%d %H:%M:%S"), "cfg": job_cfg}
    sets_ = json.dumps(cloud_settings(load_settings()), ensure_ascii=False)
    zp = os.path.join(out_dir, COLAB_ZIP.format(id=jid))
    whole = False
    try:
        with zipfile.ZipFile(zp + ".tmp", "w", allowZip64=True) as z:
            z.writestr("job.json", json.dumps(job, ensure_ascii=False, indent=1, default=str), zipfile.ZIP_DEFLATED)
            z.writestr("colab_run.py", COLAB_RUN_SRC, zipfile.ZIP_DEFLATED)
            z.writestr("settings_test.json", sets_, zipfile.ZIP_DEFLATED)
            for src_, arc in files:
                z.write(src_, arc, zipfile.ZIP_DEFLATED)
            for n_, t_ in (extra or {}).items():
                z.writestr(n_, t_, zipfile.ZIP_DEFLATED)
            for k_, (src_, arc) in enumerate([] if no_media else srcs):
                what_ = "" if len(srcs) == 1 else f" ({k_ + 1} из {len(srcs)})"
                prog((k_ + 0.02) / len(srcs), "удаление видео (нужен только звук)" + what_)
                light = _colab_light(src_, tools, tmp, log)
                if not light:
                    try:
                        whole = whole or any(s_.get("codec_type") == "video" for s_ in
                                             ffprobe_json(tools.get("ffprobe"), src_).get("streams") or [])
                    except Exception:
                        whole = True
                media = light or src_
                total, done = max(1, os.path.getsize(media)), 0
                free_ = shutil.disk_usage(out_dir).free
                if free_ < total + (64 << 20):
                    raise RuntimeError(f"мало места для архива задания: нужно ещё {fmt_size(total)}, свободно "
                                       f"{fmt_size(free_)} ({out_dir})")
                zi = zipfile.ZipInfo(arc, time.localtime()[:6])
                zi.compress_type = zipfile.ZIP_STORED
                with open(media, "rb") as fi, z.open(zi, "w", force_zip64=True) as fo:
                    while True:
                        b = fi.read(8 << 20)
                        if not b:
                            break
                        fo.write(b)
                        done += len(b)
                        prog((k_ + 0.1 + 0.9 * done / total) / len(srcs), "упаковка звука" + what_)
                shutil.rmtree(tmp, ignore_errors=True)
        os.replace(zp + ".tmp", zp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        try:
            os.remove(zp + ".tmp")
        except Exception:
            pass
    colab_notebook_write(os.path.join(out_dir, COLAB_NOTEBOOK))
    log(f"  {place}: архив задания {os.path.basename(zp)} — {os.path.getsize(zp) / 2 ** 20:.0f} МБ" +
        (" (с видео)" if whole else ""))
    return zp, jid


def colab_find_answer(jid, dirs):
    import zipfile
    pref = COLAB_ANSWER.format(id=jid)
    for d in dirs:
        try:
            names = os.listdir(d)
        except Exception:
            continue
        for n in sorted(names):
            if not (n.startswith(pref) and n.lower().endswith(".zip")):
                continue
            p = os.path.join(d, n)
            try:
                with zipfile.ZipFile(p) as z:
                    info = json.loads(z.read(COLAB_FLAGS).decode("utf-8"))
                if info.get("id") == jid:
                    return p
            except Exception:
                continue
    return None


CLOUD_KEPT = "server_otvet.zip"


def cloud_kept_path(tmp_dir):
    return os.path.join(tmp_dir, CLOUD_KEPT)


def cloud_kept_drop(tmp_dir):
    for x in (cloud_kept_path(tmp_dir), cloud_kept_path(tmp_dir) + ".key"):
        try:
            os.remove(x)
        except OSError:
            pass


def cloud_keep(zp, cfg, tmp_dir):
    dst = cloud_kept_path(tmp_dir)
    if os.path.abspath(zp) != os.path.abspath(dst):
        os.replace(zp, dst)
    with open(dst + ".key", "w", encoding="utf-8") as f:
        f.write(server_job_key(cfg))


def cloud_kept_same(cfg, tmp_dir):
    try:
        with open(cloud_kept_path(tmp_dir) + ".key", encoding="utf-8") as f:
            return os.path.isfile(cloud_kept_path(tmp_dir)) and f.read() == server_job_key(cfg)
    except Exception:
        return False


def _answer_bad(ex):
    import zipfile
    import zlib
    return isinstance(ex, (zipfile.BadZipFile, zlib.error, KeyError, ValueError, EOFError)) or \
        "недопустимые пути" in str(ex) or "нет разметки ИИ" in str(ex)


def cloud_kept(cfg, tmp_dir, log=lambda t: None):
    p = cloud_kept_path(tmp_dir)
    if not os.path.isfile(p):
        return None
    info = None
    if cloud_kept_same(cfg, tmp_dir):
        try:
            info = colab_import(p, cfg, log)
        except Exception as ex:
            if not _answer_bad(ex):
                raise RuntimeError(f"разметка не записалась: {ex}\nОтвет сохранён ({p}): устраните причину и нажмите "
                                   "«Продолжить» или запустите ещё раз — он возьмётся готовым. Чтобы считать заново, "
                                   "удалите этот файл.")
            log(f"  Скачанный ответ негоден: {ex}")
    cloud_kept_drop(tmp_dir)
    return info


def cloud_room(dur_s):
    d_ = max(0.0, float(dur_s or 0))
    return int(d_ / 60 * 2 * 100 * 2 ** 20) + int(d_ * 2 * 32000 * 2) + (200 << 20)


def colab_carry_mode(cfg):
    en = cfg.get("en") or {}
    if en.get("atmos"):
        return "atmos"
    if en.get("joc") and cfg.get("joc_cavern", True) and find_cavernize():
        return "joc"
    if cfg.get("dtsx_objects", True) and dtsx_objects(en):
        return "dtsx"
    return "channels"


def colab_carry_plan(carry, info, cfg, infos, srv_log=""):
    if not isinstance(carry, dict) or carry.get("ver") != COLAB_CARRY_VER or carry.get("job") != info.get("id") or \
            not isinstance(carry.get("done"), list) or not isinstance(carry.get("st"), dict):
        return None
    if carry.get("jkey") and carry["jkey"] != server_job_key(cfg):
        return None
    done = [k for k in COLAB_CARRY_DONE if k in carry["done"]]
    st = {k: v for k, v in carry["st"].items() if k in COLAB_CARRY_KEYS and k not in COLAB_CARRY_SKIP and v is not None}
    why = []

    def drop(items, reason):
        hit = [k for k in items if k in done or k in st]
        for k in items:
            if k in done:
                done.remove(k)
            st.pop(k, None)
        if hit and reason not in why:
            why.append(reason)


    warn = set(carry.get("warn") or [])
    if "srccheck" in warn or "Вопрос «Проблема с исходными дорожками»" in srv_log:
        drop(("srccheck",), "проверка исходных дорожек — на сервере были замечания")
    if "verify" in warn or "Вопрос «Оригинальная дорожка повреждена»" in srv_log:
        drop(("verify", "duration", "branches"), "проверка потока — на сервере были ошибки в дорожке")
    if "verify" in done and not ("duration" in st and isinstance(st.get("branches"), list)):
        drop(("verify", "duration", "branches"), "проверка потока — неполная")
    if "offsets" in done and not isinstance(st.get("delays"), list):
        drop(("offsets", "delays", "sync_stat"), "сдвиг — без замера")
    if "offsets" not in done:
        st.pop("delays", None)
        st.pop("sync_stat", None)
    en, ru = cfg.get("en") or {}, cfg.get("ru") or {}


    mode = carry.get("mode")
    if mode and mode != colab_carry_mode(cfg):
        drop(COLAB_CARRY_PATH, "длина и сдвиг — на сервере дорожка шла другим путём")
    elif not mode and track_dtsx(en) and not en.get("atmos") and st.get("dtsx_mode") not in ("objects", "channels"):
        drop(COLAB_CARRY_PATH, "длина и сдвиг DTS:X — неизвестно, каким путём шла дорожка на сервере")
    if not track_dtsx(en):
        st.pop("dtsx_mode", None)




    up_ = carry.get("ru_upmix") if isinstance(carry.get("ru_upmix"), dict) else None
    if ru_is_stereo(ru) and (up_ is None or up_.get("af") != RU_UPMIX_AF + RU_UPMIX_TAG):
        drop(COLAB_CARRY_UPMIX, "сдвиг и образцы озвучки — раскладка стерео на сервере другая" if up_ else
             "сдвиг и образцы озвучки — раскладка стерео на сервере неизвестна")
        up_ = None



    if cfg.get("forced_plus") and (colab_carry_mode(cfg) == "channels" or cfg.get("qa") or not cfg.get("cleanup")):
        drop(("offsets", "delays", "sync_stat"), "сдвиг — сводки нужны для дополнения форсов")

    sz = {i_.filename: i_.file_size for i_ in infos}
    want = carry.get("raw") if isinstance(carry.get("raw"), dict) else {}
    raw = "qa_refs" in done and all(sz.get(n, 0) > 0 and want.get(n) in (None, sz[n]) for n in COLAB_CARRY_RAW)
    if "qa_refs" in done and not raw:
        drop(("qa_refs",), "образцы речи — их нет в ответе или они не того размера")
    if not done and not st:
        return None
    return {"done": done, "st": st, "raw": raw, "why": why, "upmix": up_ if ru_is_stereo(ru) else None}


def colab_carry_noraw(plan):
    done = [k for k in plan["done"] if k != "qa_refs"]
    if not done and not plan["st"]:
        return None
    return dict(plan, done=done, raw=False)


def colab_carry_apply(cfg, plan, log=lambda t: None):
    sp = os.path.join(cfg["work"], "atmosdub_state.json")
    head = state_head(cfg)
    st = None
    try:
        with open(sp, encoding="utf-8") as f:
            st = json.load(f)
        same = all(st.get(k) == head[k] for k in ("source", "source_size", "en_idx", "ru_key")) and \
            st.get("en_src", cfg["source"]) == head["en_src"] and \
            not (head["ru_fp"] and st.get("ru_fp") and head["ru_fp"] != st["ru_fp"])
        if not same or not isinstance(st.get("done"), list):
            st = None
    except Exception:
        st = None
    if st is None:
        st = head
    if st.get("dtsx_fail") or (st.get("dtsx_mode") and st.get("dtsx_mode") != plan["st"].get("dtsx_mode", st["dtsx_mode"])):

        plan = dict(plan, done=[k for k in plan["done"] if k not in ("verify", "offsets")],
                    st={k: v for k, v in plan["st"].items()
                        if k not in ("duration", "branches", "delays", "pres", "dtsx_mode")})
    dirty = False
    up_ = plan.get("upmix")
    if up_ and (any(k in plan["done"] or k in plan["st"] for k in COLAB_CARRY_UPMIX) or plan.get("raw")):


        mine = st.get("ru_upmix")
        if isinstance(mine, dict) and not _ru_up_same(mine, up_):
            plan = dict(plan, done=[k for k in plan["done"] if k not in COLAB_CARRY_UPMIX],
                        st={k: v for k, v in plan["st"].items() if k not in COLAB_CARRY_UPMIX},
                        why=list(plan.get("why") or []) + [
                            f"сдвиг и образцы озвучки — раскладка стерео здесь другая (ffmpeg {mine.get('ffmpeg', '?')}, "
                            f"на сервере {up_.get('ffmpeg', '?')})"])
            if plan.get("raw"):
                st["done"] = [k for k in st["done"] if k != "qa_refs"]
                for n_ in COLAB_CARRY_UPMIX:
                    if n_.endswith(".raw"):
                        try:
                            os.remove(os.path.join(cfg["work"], n_))
                        except OSError:
                            pass
                dirty = True
        elif not isinstance(mine, dict):
            st["carry_upmix"] = up_
            dirty = True
    got = []
    for k in plan["done"]:
        if k not in st["done"]:
            st["done"].append(k)
            got.append(k)
    for k, v in plan["st"].items():
        if k not in st:
            st[k] = v
            got.append(k)
    if not got and not dirty:
        return False
    tmp = sp + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)
    os.replace(tmp, sp)
    names = {"srccheck": "проверка исходных дорожек", "verify": "проверка потока и длина",
             "offsets": "сводки и сдвиг озвучки", "qa_refs": "образцы речи для проверки"}
    what = [names[k] for k in COLAB_CARRY_DONE if k in got]
    if "bal_en" in got or "bal_ru" in got:
        what.append("громкость речи")
    if not got:
        if plan.get("why"):
            log("  С сервера готовым ничего не взято: " + "; ".join(plan["why"]))
        return True
    log("  С сервера взято готовым (здесь не повторяется): " + (", ".join(what) or "сведения о дорожках") +
        (" — не взято: " + "; ".join(plan["why"]) if plan.get("why") else ""))
    return True


def colab_import(zp, cfg, log=lambda t: None):
    import zipfile
    work = cfg["work"]
    os.makedirs(work, exist_ok=True)
    with zipfile.ZipFile(zp) as z:
        names = z.namelist()
        if any(n.startswith("/") or ".." in n.replace("\\", "/").split("/") for n in names):
            raise RuntimeError("в ответе Colab недопустимые пути")
        if "ai_map.npz" not in names:
            raise RuntimeError("в ответе Colab нет разметки ИИ")
        if any(z.getinfo(n_).file_size > 64 << 20 for n_ in (COLAB_FLAGS, COLAB_CARRY_FILE, "colab_log.txt")
               if n_ in names):
            raise RuntimeError("в ответе Colab недопустимые пути или размеры")
        info = json.loads(z.read(COLAB_FLAGS).decode("utf-8"))
        plan = None
        if COLAB_CARRY_FILE in names:
            try:
                srv_log = z.read("colab_log.txt").decode("utf-8", "replace") if "colab_log.txt" in names else ""
                plan = colab_carry_plan(json.loads(z.read(COLAB_CARRY_FILE).decode("utf-8")), info, cfg,
                                        z.infolist(), srv_log)
            except Exception as ex:
                log(f"  ! Перенос состояния с сервера не прочитан ({ex}) — проверки и замеры будут сделаны здесь")
                plan = None

        need = sum(i_.file_size for i_ in z.infolist() if i_.filename != COLAB_CARRY_FILE and
                   i_.filename not in COLAB_CARRY_RAW)
        old_ = sum(os.path.getsize(os.path.join(dp_, f_)) for dp_, _, fs_ in os.walk(os.path.join(work, "ai_stems"))
                   for f_ in fs_)
        try:
            free = shutil.disk_usage(work).free + old_
        except Exception:
            free = None
        if plan and plan["raw"] and free is not None:


            raw_need = sum(i_.file_size for i_ in z.infolist() if i_.filename in COLAB_CARRY_RAW)
            raw_old = sum(os.path.getsize(os.path.join(work, n_)) for n_ in COLAB_CARRY_RAW
                          if os.path.isfile(os.path.join(work, n_)))
            if free + raw_old < need + raw_need + (64 << 20):
                plan = colab_carry_noraw(plan)
                log(f"  Образцы речи с сервера не взяты: мало места ({fmt_size(raw_need)}) — посчитаются здесь")
        if free is not None and free < need + (64 << 20):
            raise RuntimeError(f"мало места для разметки ИИ: нужно {fmt_size(need)}, свободно {fmt_size(free)} — "
                               f"освободите место на диске ({work}) и запустите ещё раз")
        shutil.rmtree(os.path.join(work, "ai_stems"), ignore_errors=True)
        for n_ in ("ai_map.npz", AI_MAP_KEY, COLAB_FLAGS + ".used"):
            try:
                os.remove(os.path.join(work, n_))
            except Exception:
                pass
        for n in names:
            if n == "colab_log.txt":
                try:
                    with open(os.path.join(logs_dir(), time.strftime("%Y-%m-%d_%H-%M-%S") + "_colab.txt"), "wb") as f:
                        f.write(f"{version_line()} — журнал облачной обработки (Colab, Modal или свой сервер), принят "
                                f"{time.strftime('%Y-%m-%d %H:%M:%S')}\n\n".encode("utf-8"))
                        f.write(z.read(n))
                except Exception:
                    pass
                continue
            if n == COLAB_CARRY_FILE or n in COLAB_CARRY_RAW or n.endswith("/"):
                continue
            if n not in ("ai_map.npz", AI_MAP_KEY, COLAB_FLAGS) and not n.startswith("ai_stems/"):
                log(f"  ! Лишний файл в ответе пропущен: {n}")
                continue
            try:
                z.extract(n, work)
            except Exception:
                shutil.rmtree(os.path.join(work, "ai_stems"), ignore_errors=True)
                for n_ in ("ai_map.npz", AI_MAP_KEY, COLAB_FLAGS):
                    try:
                        os.remove(os.path.join(work, n_))
                    except OSError:
                        pass
                raise
        if plan and plan["raw"]:


            tmps, moved = [], []
            try:
                for n in COLAB_CARRY_RAW:
                    tmps.append(os.path.join(work, n + ".tmp"))
                    with z.open(n) as fi, open(tmps[-1], "wb") as fo:
                        shutil.copyfileobj(fi, fo, 8 << 20)
                for n in COLAB_CARRY_RAW:
                    os.replace(os.path.join(work, n + ".tmp"), os.path.join(work, n))
                    moved.append(n)
            except Exception as ex:

                for f_ in tmps + ([os.path.join(work, n_) for n_ in COLAB_CARRY_RAW] if moved else []):
                    try:
                        os.remove(f_)
                    except OSError:
                        pass
                plan = colab_carry_noraw(plan)
                log(f"  Образцы речи с сервера не взяты: не записались ({ex}) — посчитаются здесь")
    sp = os.path.join(work, "atmosdub_state.json")
    if os.path.isfile(sp):
        try:
            st = json.load(open(sp, encoding="utf-8"))
            if "ai_map" in (st.get("done") or []):
                os.replace(sp, sp + ".old")
            else:
                for k in list(st):
                    if k in ("ai_map_started", "ai_pos") or k in COLAB_FLAG_KEYS or k.startswith(COLAB_FLAG_PREFIX):
                        st.pop(k, None)
                with open(sp, "w", encoding="utf-8") as f:
                    json.dump(st, f, ensure_ascii=False, indent=1)
        except Exception:
            try:
                os.replace(sp, sp + ".old")
            except Exception:
                pass
    log(f"  Разметка ИИ получена из облака ({info.get('gpu') or 'видеокарта'}, {fmt_dur_short(info.get('secs') or 0)})")
    if plan:
        try:
            colab_carry_apply(cfg, plan, log)
        except Exception as ex:
            log(f"  ! Перенос состояния с сервера не записан ({ex}) — проверки и замеры будут сделаны здесь")
    return info
