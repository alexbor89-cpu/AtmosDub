# -*- coding: utf-8 -*-


STEPS = [
    ("extract", "Извлечение оригинальной дорожки"),
    ("srccheck", "Проверка исходных дорожек"),
    ("verify",  "Проверка потока и поиск склеек"),
    ("decode",  "Разложение Atmos на объекты"),
    ("mix",     "Подготовка к замеру синхронности"),
    ("offsets", "Замер сдвига русской дорожки"),
    ("replace", "Замена русской речи"),
    ("ai_map",  "ИИ BandIt: разметка — где какая речь"),
    ("ai_plan", "План ИИ — проверьте"),
    ("ai_clean", "ИИ BandIt: английская речь и эхо"),
    ("precheck", "Проверка мастера до кодирования"),
    ("dme",     "Кодирование Atmos (Dolby Media Encoder)"),
    ("strip",   "Проверка таймкода"),
    ("qa",      "Проверка закодированной дорожки"),
    ("atmoscheck", "Проверка Atmos по объектам"),
    ("mux",     "Сборка MKV"),
    ("check",   "Проверка готового MKV"),
]


REPLAN_KEEP = ("srccheck", "verify", "mix", "mix_en", "mix_ru", "offsets", "qa_refs", "ai_map")
REPLAN_DROP = ("ai_pos", "ai_res", "ai_spots", "replace", "precheck", "fixed", "encoded", "out_a", "via_dme", "joc_D",
               "joc_phase", "joc_phase_key", "joc_phase_why", "joc_phase_fail", "joc_inplace")
VOICE_ORIG_PLUS = 1.0
VOICE_ORIG_MAX = 6.0
RU_UPMIX = "ru_upmix.mka"
RU_UPMIX_AF = "surround=chl_in=stereo:chl_out=5.1:lfe=0"
RU_UPMIX_TAG = "; начало как у стерео"
REPLAN_FILES = ("film.atmos.audio", "film.atmos.audio.undo", "film_ru.atmos", "film_ru.atmos.audio",
                "master_center.f32", "film_ru.thd", "film_ru_dme.atmos", "film_ru_dme.atmos.audio",
                "film_ru.atmos.audio.phase")
JOC_PHASE_VER = 1





DTSX_OFFSET = 0
DTSX_DIALNORM = -31
DTSX_ELEMENTS = 16


def replan_reset_state(st):
    st["done"] = [k for k in st.get("done", []) if k in REPLAN_KEEP]
    for k in REPLAN_DROP:
        st.pop(k, None)
    st["force_plan"] = True
    return st


def state_head(cfg):
    return {"source": cfg["source"], "source_size": cfg["source_size"], "en_src": cfg.get("en_src") or cfg["source"],
            "en_idx": cfg["en"]["index"], "ru_key": f"{cfg['ru_src']}#{cfg['ru']['index']}",
            "ru_fp": file_fp(cfg["ru_src"]), "done": []}


def ru_upmix_reset_state(st):
    old = set(st.get("done", []))
    keep = {"srccheck", "verify", "mix", "mix_en", "mix_ru", "offsets", "extract"}
    if "ai_pos" not in st and not old & {"ai_plan", "ai_clean", "replacing", "replace"}:
        keep.add("decode")
    st["done"] = [k for k in st.get("done", []) if k in keep]
    for k in list(st):
        if k in REPLAN_DROP or k in ("ai_map_started", "auto_refind", "force_plan") or k in COLAB_FLAG_KEYS \
                or k.startswith(COLAB_FLAG_PREFIX):
            st.pop(k, None)
    return st


def ru_upmix_chain(lag):
    return (f"asplit[o][s];[s]apad=pad_len={int(lag) + 8192},{RU_UPMIX_AF},atrim=start_sample={int(lag)}[u];"
            "[o][u]amerge=inputs=2,pan=5.1|c0=c2|c1=c3|c2=c4|c3=c5|c4=c6|c5=c7")


def ru_upmix_lag_by(a, b, max_lag=16384):
    n = min(len(a), len(b))
    if n < 4 * max_lag:
        return 0, 0.0
    a, b = np.asarray(a[:n], np.float64), np.asarray(b[:n], np.float64)
    Nf = 1 << (2 * n - 1).bit_length()
    cc = np.fft.irfft(np.fft.rfft(b, Nf) * np.conj(np.fft.rfft(a, Nf)), Nf)[:max_lag + 1]
    i = int(np.argmax(cc))
    return i, float(cc[i] / (np.sqrt(np.dot(a, a) * np.dot(b, b)) + 1e-20))


def replan_clean_files(w):
    for n_ in REPLAN_FILES:
        if n_ == JOC_JOURNAL and os.path.exists(os.path.join(w, "film_ru.atmos.audio")):
            continue
        try: os.remove(os.path.join(w, n_))
        except Exception: pass
    for n_ in os.listdir(w):
        if n_.startswith("ai_gpu_job_") and n_.endswith(".npz"):
            try: os.remove(os.path.join(w, n_))
            except Exception: pass


def mux_tags_bad(outp):
    for ln in (outp or "").splitlines():
        if re.search(r"(?i)^\s*(#GUI#error|error|ошибка)", ln):
            if "atmosdub_tags" in ln or re.search(r"(?i)\b(tags?|тег\w*)\b", re.sub(r"'[^']*'|\"[^\"]*\"|«[^»]*»", "", ln)):
                return True
    return False


class NoSleep:
    def __init__(self):
        self.p = None
        try:
            if os.name == "nt":
                import ctypes
                ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
                self.p = "nt"
                return
            import shutil as _sh
            cmd = ["systemd-inhibit", "--what=sleep:idle", "--who=AtmosDub", "--why=Идёт обработка звука",
                   "--mode=block", "sleep", "infinity"]
            if os.path.exists("/run/.containerenv") and _sh.which("distrobox-host-exec"):
                cmd = ["distrobox-host-exec"] + cmd
            elif not _sh.which("systemd-inhibit"):
                return
            self.p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                      stderr=subprocess.DEVNULL, start_new_session=True)
        except Exception:
            self.p = None

    def stop(self):
        try:
            if self.p == "nt":
                import ctypes
                ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
            elif self.p is not None:
                try:
                    os.killpg(self.p.pid, 15)
                except Exception:
                    self.p.terminate()
        except Exception:
            pass
        self.p = None


class Pipeline(threading.Thread):
    def __init__(self, cfg, q):
        super().__init__(daemon=True)
        self.cfg = cfg
        self.q = q
        self.runner = Runner(self.log)
        self.manual_dme = None
        self.skip_dme_wait = threading.Event()
        self.st_lock = threading.RLock()
        self.qa_thread = None
        self.qa_err = None
        self.newverify_thread = None
        self.newverify = None
        self.joc = False
        self.dtsx = False

    def log(self, s):
        self.q.put(("log", s))

    def step(self, key, status, text=""):
        if status == "run":
            self.cur_step = key
        self.q.put(("step", key, status, text))

    def _disk_watch(self, stop):
        import shutil as _sh
        sysd = (os.environ.get("SystemDrive") or "C:") + os.sep
        disks = {"рабочая папка": self.cfg["work"]}
        try:
            if os.path.splitdrive(os.path.abspath(self.cfg["work"]))[0].upper() != \
               os.path.splitdrive(sysd)[0].upper() and os.path.exists(sysd):
                disks["системный диск " + sysd.rstrip("\\/")] = sysd
        except Exception:
            pass
        self.disk_min = {}
        while True:
            for name, path in disks.items():
                try:
                    free = _sh.disk_usage(path).free
                except Exception:
                    continue
                old = self.disk_min.get(name)
                if old is None:
                    self.disk_min[name] = [free, free, getattr(self, "cur_step", "")]
                elif free < old[1]:
                    old[1], old[2] = free, getattr(self, "cur_step", "")
            if stop.wait(15):
                return

    def _disk_report(self):
        names = dict(STEPS)
        for name, (start, low, stp) in (getattr(self, "disk_min", None) or {}).items():
            self.log(f"  Место ({name}): в начале свободно {fmt_size(start)}, меньше всего {fmt_size(low)} — "
                     f"ушло до {fmt_size(max(0, start - low))} (этап «{names.get(stp, stp or '—')}»)")

    def prog(self, frac, text=""):
        self.q.put(("progress", frac, text))

    def state_path(self):
        return os.path.join(self.cfg["work"], "atmosdub_state.json")

    def load_state(self):
        try:
            s = json.load(open(self.state_path(), encoding="utf-8"))
            if s.get("source") == self.cfg["source"] and s.get("source_size") == self.cfg["source_size"] \
               and s.get("en_idx") == self.cfg["en"]["index"] and s.get("ru_key") == self.ru_key() \
               and s.get("en_src", self.cfg["source"]) == self.en_src():
                fp_ = file_fp(self.cfg["ru_src"])
                if not (fp_ and s.get("ru_fp") and fp_ != s["ru_fp"]):
                    s["ru_fp"] = s.get("ru_fp") or fp_
                    return s
                self.log("  Файл озвучки изменился после прошлого запуска — обработка начинается заново")
        except Exception:
            pass
        return state_head(self.cfg)

    def en_src(self):
        return self.cfg.get("en_src") or self.cfg["source"]

    def dub(self):
        c = self.cfg
        up = self.p(RU_UPMIX)
        if ru_is_stereo(c["ru"]) and self.st.get("ru_upmix") and os.path.isfile(up):
            return up, 0, dict(c["ru"], index=0, codec="flac", channels=6, layout="5.1", has_center=True)
        return c["ru_src"], c["ru"]["index"], c["ru"]

    def ru_upmix_make(self):
        c, T, R = self.cfg, self.cfg["tools"], self.runner
        if not ru_is_stereo(c["ru"]):
            return None
        out = self.p(RU_UPMIX)
        old_ = self.st.get("ru_upmix")
        fresh_ = (old_ or {}).get("af") == RU_UPMIX_AF + RU_UPMIX_TAG
        if fresh_ and os.path.isfile(out):
            return out
        if old_ and not fresh_:
            self.log("  Раскладка стерео озвучки сделана прошлой версией программы (русская речь в ней могла опаздывать "
                     "на 0,04 с) — делаю её заново, а с нею и разметку ИИ, план и сборку. Правки плана сохраняются")
            for n_ in (RU_UPMIX, "qa_ru.raw", "ai_missed.npz"):
                try: os.remove(self.p(n_))
                except FileNotFoundError: pass
            new_ = ru_upmix_reset_state(json.loads(json.dumps(self.st)))
            if "decode" not in new_["done"]:
                replan_clean_files(c["work"])
            try:
                map_ok = (json.load(open(self.p(AI_MAP_KEY), encoding="utf-8")).get("ru_up") or {}).get("af") == \
                    RU_UPMIX_AF + RU_UPMIX_TAG
            except Exception:
                map_ok = False
            if not map_ok:
                for n_ in ("ai_map.npz", AI_MAP_KEY, QA_LISTEN):
                    try: os.remove(self.p(n_))
                    except FileNotFoundError: pass
                shutil.rmtree(self.p("ai_stems"), ignore_errors=True)
                new_["ai_map_started"] = True
            with self.st_lock:
                self.st = new_
                self.st.pop("ru_upmix", None)
                self.save_state()
        src, idx = c["ru_src"], c["ru"]["index"]
        self.step("srccheck", "run", "озвучка в стерео — раскладка на 5.1")
        self.log("  Озвучка в стерео: раскладываю на 5.1 — русский голос будет выделен из центра, как у озвучки 5.1")
        t0 = time.time()
        try:
            info = ffprobe_json(T["ffprobe"], src)
        except Exception:
            info = {}
        s_ = next((x for x in info.get("streams") or [] if x.get("index") == idx), {})
        num = lambda x: float(x) if re.fullmatch(r"-?\d+(\.\d+)?", str(x)) else 0.0
        dur = num(info.get("format", {}).get("duration"))
        sr = int(num(s_.get("sample_rate"))) or 48000
        beg = max(0.0, num(s_.get("start_time")) - num(info.get("format", {}).get("start_time")))
        spans = [(0.0, max(dur, 1.0) + 1.0)] if dur <= 240 else [(dur * f_ - 30.0, 60.0) for f_ in (0.2, 0.5, 0.8)]
        es = eu = pk = 0.0
        lag_m, st_ = (0, 0.0), None
        tmp = self.p("ru_upmix_probe.f32")
        try:
            for a_, w_ in spans:
                for af_ in (None, RU_UPMIX_AF):
                    code, o = R.run([T["ffmpeg"], "-v", "error", "-y", "-ss", f"{a_:.3f}", "-t", f"{w_:.3f}", "-i", src,
                                     "-map", f"0:{idx}"] + (["-af", af_] if af_ else []) +
                                    ["-c:a", "pcm_f32le", "-f", "f32le", tmp], quiet=True)
                    if code != 0:
                        raise RuntimeError("ffmpeg не смог разложить озвучку на 5.1:\n" + o[-800:])
                    x_ = np.fromfile(tmp, dtype="<f4").astype(np.float64)
                    if af_:
                        eu += float(np.dot(x_, x_)); pk = max(pk, float(np.max(np.abs(x_))) if len(x_) else 0.0)
                        m_ = ru_upmix_lag_by(st_, x_[:len(x_) // 6 * 6].reshape(-1, 6).sum(1)[:20 * sr])
                        lag_m = max(lag_m, m_, key=lambda v: v[1])
                    else:
                        es += float(np.dot(x_, x_))
                        st_ = x_[:len(x_) // 2 * 2].reshape(-1, 2).sum(1)[:20 * sr]
        finally:
            try: os.remove(tmp)
            except Exception: pass
        g = float(np.sqrt(es / eu)) if es > 0 and eu > 0 else 1.0
        g = min(4.0, max(0.5, g))
        code, o = R.run([T["ffmpeg"], "-version"], quiet=True)
        m_ = re.search(r"ffmpeg version n?(\d+\.\d+)", o or "") or re.search(r"ffmpeg version (\S+)", o or "")
        af = self.ru_upmix_filter(sr, lag_m)
        tmp_out = out + ".tmp"
        dec = R.spawn([T["ffmpeg"], "-v", "error", "-i", src, "-map", f"0:{idx}", "-ac", "2", "-ar", str(sr),
                       "-c:a", "pcm_f32le", "-f", "f32le", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            self.ffmpeg_progress([T["ffmpeg"], "-y", "-itsoffset", f"{beg:.6f}", "-f", "f32le", "-ar", str(sr),
                                  "-ac", "2", "-i", "pipe:0", "-map_metadata", "-1",
                                  "-af", f"{af},volume={g:.6f}", "-c:a", "flac", "-sample_fmt", "s16",
                                  "-f", "matroska", tmp_out], dur, 0.0, 1.0, stdin=dec.stdout)
            dec.stdout.close()
            rc = dec.wait()
        finally:
            try: dec.kill()
            except Exception: pass
            R.release(dec)
        if R.killed_by_stop(dec):
            raise Cancelled()
        if rc:
            raise RuntimeError(f"ffmpeg оборвался при чтении озвучки (код {rc}) — раскладка на 5.1 неполная")
        os.replace(tmp_out, out)
        fp = self.ru_upmix_fp(out, dur)
        with self.st_lock:
            self.st["ru_upmix"] = {"af": RU_UPMIX_AF + RU_UPMIX_TAG, "gain": round(g, 6), "fp": fp,
                                   "ffmpeg": m_.group(1) if m_ else "?"}
            self.save_state()
        self.log(f"  Озвучка в стерео разложена на 5.1 за {fmt_dur_short(time.time() - t0)}: {fmt_size(os.path.getsize(out))}, "
                 f"громкость {20 * np.log10(g):+.1f} дБ (как у стерео)" +
                 (" — в самых громких местах будет срезано" if pk * g > 1.0 else ""))
        return out

    def carry_upmix_check(self):
        srv_ = self.st.get("carry_upmix")
        if srv_ is None:
            return
        mine = self.st.get("ru_upmix")
        same = not ru_is_stereo(self.cfg["ru"]) or (isinstance(srv_, dict) and isinstance(mine, dict) and
                                                    _ru_up_same(mine, srv_))
        with self.st_lock:
            self.st.pop("carry_upmix", None)
            if not same:
                self.st["done"] = [k for k in self.st.get("done", []) if k not in COLAB_CARRY_UPMIX]
                for k in COLAB_CARRY_UPMIX:
                    self.st.pop(k, None)
            self.save_state()
        if same:
            return
        for n_ in COLAB_CARRY_UPMIX:
            if n_.endswith(".raw"):
                try: os.remove(self.p(n_))
                except FileNotFoundError: pass
        g_ = lambda d: float((d or {}).get("gain") or 0) if isinstance(d, dict) else 0.0
        db_ = f", громкость {20 * np.log10(g_(mine) / g_(srv_)):+.1f} дБ" if g_(mine) > 0 and g_(srv_) > 0 else ""
        self.log(f"  Раскладка стерео озвучки здесь другая, чем на сервере (ffmpeg {(mine or {}).get('ffmpeg', '?')}, "
                 f"на сервере {(srv_ or {}).get('ffmpeg', '?') if isinstance(srv_, dict) else '?'}{db_}) — сдвиг, "
                 "громкость речи озвучки и образец её центра считаются здесь")

    def ru_upmix_lag(self, af, sr):
        T, R = self.cfg["tools"], self.runner
        fi, fo = self.p("ru_upmix_click.f32"), self.p("ru_upmix_probe.f32")
        n, at = sr * 3 + 777, (sr, sr * 2)
        x = np.zeros((n, 2), "<f4")
        x[at[0]] = 0.5
        x[at[1]] = (0.5, -0.5)
        try:
            x.tofile(fi)
            code, _ = R.run([T["ffmpeg"], "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "2", "-i", fi,
                             "-af", af, "-c:a", "pcm_f32le", "-f", "f32le", fo], quiet=True)
            y = np.fromfile(fo, "<f4") if code == 0 else np.zeros(0, "<f4")
        finally:
            for f_ in (fi, fo):
                try: os.remove(f_)
                except Exception: pass
        y = np.abs(y[:len(y) // 6 * 6].reshape(-1, 6))
        lags = []
        for a_, chans in zip(at, ((0, 1, 2), (4, 5))):
            z = y[a_ - sr // 2:a_ + sr // 2]
            if len(z) < sr:
                return None
            for c_ in chans:
                i = int(np.argmax(z[:, c_]))
                if z[i, c_] < 0.02:
                    return None
                lags.append(i - sr // 2)
        return (lags[0], len(y) - n) if len(set(lags)) == 1 and lags[0] >= 0 else None

    def ru_upmix_filter(self, sr, lag_m):
        m_ = self.ru_upmix_lag(RU_UPMIX_AF, sr)
        if m_:
            lag = m_[0]
        elif lag_m[1] >= 0.5:
            lag = lag_m[0]
            self.log(f"  Задержка раскладки щелчком не замерилась — взята по самой озвучке (сходство {lag_m[1]:.2f})")
        else:
            lag = 2048
            self.log("  ! Задержка раскладки не замерилась — принята обычная для ffmpeg. Проверьте на слух, не "
                     "опаздывает ли русская речь")
        af = ru_upmix_chain(lag)
        if self.ru_upmix_lag(af, sr) != (0, 0):
            self.log("  ! Проверка раскладки щелчком: начало или длина не совпали со стерео. Проверьте на слух, не "
                     "опаздывает ли русская речь")
        else:
            self.log(("  Задержка раскладки " + (f"{lag} отсч. ({1000 * lag / sr:.1f} мс) срезана" if lag else "нулевая")) +
                     ": начало и длина — как у самой озвучки")
        return af

    def ru_upmix_fp(self, path, dur, parts=20, blk=30.0):
        T = self.cfg["tools"]
        SR = 8000
        B = int(blk * SR)
        acc = np.zeros((parts + 1, 6)); cnt = np.zeros(parts + 1)
        p = self.runner.spawn([T["ffmpeg"], "-v", "error", "-i", path, "-ar", str(SR), "-c:a", "pcm_f32le", "-f", "f32le",
                               "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=1 << 22)
        pos, rest = 0, b""
        try:
            while True:
                self.runner.check()
                b = p.stdout.read(SR * 6 * 4 * 10)
                if not b:
                    break
                b = rest + b
                k = len(b) // 24 * 24
                rest = b[k:]
                x = np.frombuffer(b[:k], dtype="<f4").reshape(-1, 6).astype(np.float64)
                idx = np.minimum((pos + np.arange(len(x))) // B, parts)
                np.add.at(acc, idx, x * x)
                np.add.at(cnt, idx, 1)
                pos += len(x)
        finally:
            try: p.stdout.close()
            except Exception: pass
            p.wait()
            self.runner.release(p)
        if self.runner.killed_by_stop(p):
            raise Cancelled()
        if p.returncode:
            raise RuntimeError(f"ffmpeg оборвался при чтении раскладки (код {p.returncode})")
        return [[round(float(10 * np.log10(acc[i, c] / cnt[i] + 1e-12)), 2) for c in range(6)]
                for i in range(parts) if cnt[i] >= B]

    def ru_key(self):
        return f"{self.cfg['ru_src']}#{self.cfg['ru']['index']}"

    def save_state(self):
        with self.st_lock:
            f, tmp = self.state_path(), self.state_path() + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self.st, fh, ensure_ascii=False, indent=1)
                fh.flush(); os.fsync(fh.fileno())
            os.replace(tmp, f)
            if not IS_WIN:
                try:
                    d_ = os.open(os.path.dirname(os.path.abspath(f)), os.O_RDONLY)
                    try: os.fsync(d_)
                    finally: os.close(d_)
                except OSError:
                    pass

    def mark(self, key):
        with self.st_lock:
            if key not in self.st["done"]:
                self.st["done"].append(key)
            self.save_state()

    def done(self, key, *files):
        return key in self.st["done"] and all(os.path.exists(f) for f in files)

    def warn_mark(self, key, on):
        with self.st_lock:
            w = [k for k in (self.st.get("srv_warn") or []) if k != key]
            if on:
                w.append(key)
            if w:
                self.st["srv_warn"] = w
            else:
                self.st.pop("srv_warn", None)

    def p(self, name):
        return os.path.join(self.cfg["work"], name)

    def run(self):
        nosl = NoSleep()
        try:
            self._run()
        finally:
            nosl.stop()

    def _run(self):
        stop_w = threading.Event()
        real_q, me = self.q, self

        class _Q:
            def put(self_, m):
                if m and m[0] in ("finished", "error", "cancelled") and not getattr(me, "_disk_done", False):
                    me._disk_done = True
                    stop_w.set()
                    me.q = real_q
                    try:
                        me._disk_report()
                    except Exception:
                        pass
                real_q.put(m)

            def __getattr__(self_, k):
                return getattr(real_q, k)
        self.q = _Q()
        try:
            os.makedirs(self.cfg["work"], exist_ok=True)
            threading.Thread(target=self._disk_watch, args=(stop_w,), daemon=True).start()
            self.cloud_take()
            self.st = self.load_state()
            self.main()
        except Cancelled:
            self.q.put(("cancelled",))
        except StopByUser as ex:
            self.log("  " + str(ex))
            self.q.put(("error", str(ex) + "\n\nПосле исправления нажмите «Продолжить» — сделанное не повторяется."))
        except Exception as ex:
            self.log(traceback.format_exc())
            self.q.put(("error", str(ex)))
        finally:
            DME_STATE.pop("tmp_taken", None)
            stop_w.set()
            self.q = real_q

    def cloud_take(self):
        w = os.path.abspath(self.cfg["work"])
        if not self.cfg.get("ai_center"):
            return
        for d in (w, os.path.dirname(w)):
            if not cloud_kept_same(self.cfg, d):
                continue
            try:
                with open(self.state_path(), encoding="utf-8") as f:
                    if "ai_map" in (json.load(f).get("done") or []):
                        return
            except Exception:
                pass
            self.log("  Есть скачанный ответ с разметкой ИИ этого задания — используется он")
            cloud_kept(self.cfg, d, self.log)
            return

    def main(self):
        c, T = self.cfg, self.cfg["tools"]
        self.ru_upmix_make()
        self.carry_upmix_check()
        self.render_ver_check()
        en0 = c["en"]
        self.joc = bool(en0.get("joc") and not en0.get("atmos") and c.get("joc_cavern", True) and find_cavernize())


        self.dtsx = bool(not en0.get("atmos") and not self.joc and c.get("dtsx_objects", True) and dtsx_objects(en0))
        if self.dtsx and self.st.get("dtsx_fail"):


            self.dtsx = False
            self.log(f"  DTS:X: в прошлый запуск dtsx-decode не раскрыл объекты ({self.st['dtsx_fail']}) — дорожка "
                     "идёт как каналы; попробовать объекты снова (например, после обновления dtsx-decode) — "
                     "«Начать заново»")
        self.dtsx_mode_check(en0)
        if not en0.get("atmos") and not self.joc and not self.dtsx:
            if en0.get("joc") and not find_cavernize():
                self.log("  DD+ Atmos: объекты можно сохранить, если поставить Cavernize («Инструменты» → «Cavernize»)")
            if track_dtsx(en0) and not self.st.get("dtsx_fail"):
                self.log("  DTS:X: " + ("объекты не раскрываются — выключено в настройках" if find_dtsx() else
                                        "объекты можно сохранить, если поставить dtsx-decode («Инструменты» → "
                                        "«dtsx-decode» → «Скачать»)") +
                         f"; сейчас дорожка идёт как каналы {en0.get('layout') or en0.get('channels')}")
            return self.main_channels()
        self.joc_phase_sync()
        if c.get("audio_only") and self.st.get("joc_inplace"):
            self.log("  Мастер Atmos был подготовлен для Dolby Media Encoder — собирается заново")
            replan_reset_state(self.st).pop("force_plan", None)
            replan_clean_files(c["work"])
            self.save_state()
        if "joc_phase_key" not in self.st:
            self.joc_phase_clean()
        if self.joc:
            self.joc_phase_strays()
        self.new_title = "Русский Dolby Digital Plus Atmos" if self.joc else "Русский Dolby Atmos"
        R = self.runner
        eng = self.p("eng.ec3" if self.joc else "eng.dts" if self.dtsx else "eng.thd")
        atmos = self.p("film.atmos")
        if self.joc:
            self.log("  Оригинал — DD+ Atmos: объекты раскроет Cavernize, результат — DD+ Atmos через Dolby Media Encoder")
        if self.dtsx:
            self.log("  Оригинал — DTS:X: объекты раскроет dtsx-decode, результат — Dolby TrueHD Atmos через "
                     "Dolby Media Encoder")

        en_src = self.en_src()
        src_is_thd = en_src.lower().endswith((".thd", ".mlp", ".truehd")) and not self.joc and not self.dtsx

        src_is_dts = self.dtsx and en_src.lower().endswith((".dts", ".dtshd"))
        if src_is_thd or src_is_dts:
            eng = en_src
            self.step("extract", "skip", "исходник уже TrueHD" if src_is_thd else "исходник уже DTS")
        elif self.done("extract", eng):
            self.step("extract", "ok", "уже сделано")
        elif self.done("extract") and "pres" in self.st and self.done("verify") and \
                (self.done("decode", atmos, self.p("film.atmos.audio")) or
                 self.done("replace", self.p("film_ru.atmos"))):
            self.step("extract", "ok", "уже сделано")
        else:
            self.step("extract", "run")
            if os.path.exists(eng):
                os.remove(eng)
            expect = c["en"]["bytes"] or 1
            stop = threading.Event()
            def watch():
                while not stop.is_set():
                    try:
                        sz = os.path.getsize(eng)
                        self.prog(min(sz / expect, 0.999) if c["en"]["bytes"] else None, fmt_size(sz))
                    except Exception:
                        pass
                    time.sleep(1)
            threading.Thread(target=watch, daemon=True).start()
            try:
                if T.get("mkvextract") and en_src.lower().endswith((".mkv", ".mka")):
                    code, out = R.run([T["mkvextract"], en_src, "tracks", f"{c['en']['index']}:{eng}"])
                else:
                    code, out = R.run([T["ffmpeg"], "-v", "error", "-y", "-i", en_src, "-map",
                                       f"0:{c['en']['index']}", "-c", "copy", "-f",
                                       "eac3" if self.joc else "dts" if self.dtsx else "truehd", eng])
            finally:
                stop.set()
            if code != 0 or not os.path.exists(eng):
                raise RuntimeError(("Не удалось извлечь дорожку DD+ Atmos:\n" if self.joc else
                                    "Не удалось извлечь дорожку DTS:X:\n" if self.dtsx else
                                    "Не удалось извлечь дорожку TrueHD:\n") + out[-800:])
            with self.st_lock:
                self.st["eng_size"] = os.path.getsize(eng)
            self.mark("extract")
            self.step("extract", "ok", fmt_size(os.path.getsize(eng)))

        if "pres" not in self.st and self.joc:
            dn_ = dialnorm_of(eng)
            br_ = 0
            try:
                br_ = int((track_meta(c["info"], c["en"]["index"]).get("bitrate") or 0) / 1000)
            except Exception:
                pass
            with self.st_lock:
                self.st["pres"] = {"3": {"dialnorm": str(dn_ if dn_ is not None else -31), "elements": "16",
                                         "rate": br_ or 768}}
                self.save_state()
            self.log(f"  DD+ Atmos: уровень диалога {dn_ if dn_ is not None else '?'}, {br_ or '?'} кбит/с")
        if "pres" not in self.st and self.dtsx:

            with self.st_lock:
                self.st["pres"] = {"3": {"dialnorm": str(DTSX_DIALNORM), "elements": str(DTSX_ELEMENTS)}}
                self.save_state()
            self.log(f"  DTS:X → TrueHD Atmos: уровень диалога {DTSX_DIALNORM} (плеер не приглушает — громкость как у "
                     f"DTS), элементов Atmos {DTSX_ELEMENTS}")
        if "pres" not in self.st:
            self.step("verify", "run", "чтение параметров дорожки")
            head = self.p("head.thd")
            with open(eng, "rb") as fi, open(head, "wb") as fo:
                fo.write(fi.read(30 * 1024 * 1024))
            code, info = R.run([T["truehdd"], "info", head], quiet=True)
            try:
                os.remove(head)
            except Exception:
                pass
            pres = parse_info(info)
            if not pres.get(3):
                raise RuntimeError("В выбранной дорожке нет Dolby Atmos (16-канальной презентации).")
            with self.st_lock:
                self.st["pres"] = {str(k): v for k, v in pres.items()}
                self.save_state()
        pres = {int(k): v for k, v in self.st["pres"].items()}
        dur_est = self.st.get("duration") or float(c["info"].get("format", {}).get("duration") or 0)

        if self.done("srccheck"):
            self.step("srccheck", "ok", "уже сделано")
        else:
            self.source_check(dur_est)

        audio = self.p("film.atmos.audio")
        meta = self.p("film.atmos.metadata")
        enr, rur = self.p("en_mix.f32"), self.p("ru_mix.f32")
        need_mix = not self.done("offsets")
        if need_mix and np is None:
            raise RuntimeError("Нужна библиотека NumPy: «Инструменты» → строка «NumPy» → «Скачать».")
        legacy_mix = self.done("mix", enr, rur)
        en_ok = (not need_mix) or legacy_mix or self.done("mix_en", enr)
        ru_ok = (not need_mix) or legacy_mix or self.done("mix_ru", rur)
        dec_ok = self.done("decode", atmos, audio) or self.done("replace", self.p("film_ru.atmos"))

        tasks = []
        if (self.joc or self.dtsx) and not self.done("verify"):
            d_ = self.track_duration(en_src, c["en"]["index"]) or dur_est
            with self.st_lock:
                self.st.update({"duration": d_, "branches": []})
            self.mark("verify")
            self.log(f"  Длительность {fmt_time(d_)}")
        if self.done("verify"):
            self.step("verify", "ok", f"{fmt_time(self.st['duration'])}, склеек: {len(self.st['branches'])}")
        else:
            self.step("verify", "run", "идёт параллельно с разложением")
            tasks.append(("Проверка потока", lambda: self._verify(eng, R.child())))
        if not ru_ok:
            tasks.append(("Сводка озвучки", lambda: self._mix_ru(rur, dur_est, R.child())))
        if dec_ok:
            self.step("decode", "ok", "уже сделано")
            if self.joc and "lfe_fix" not in self.st and not self.done("mux", c["out_mkv"]):
                self.log("  ! DD+ Atmos разложен прежней версией программы: сабвуфер в нём идёт на ≈12 мс раньше остального "
                         "звука. Чтобы исправить — «Начать заново» (разметка ИИ и правки плана сохранятся)")
        elif self.joc:
            tasks.append(("Разложение DD+ Atmos (Cavernize)", lambda: self._decode_cavern(eng, atmos, dur_est,
                                                                                          R.child())))
        elif self.dtsx:
            tasks.append(("Разложение DTS:X (dtsx-decode)", lambda: self._decode_dtsx_safe(eng, atmos, dur_est,
                                                                                           R.child())))
        else:
            tasks.append(("Разложение Atmos", lambda: self._decode(eng, atmos, audio, meta, enr, pres,
                                                                    dur_est, R.child(),
                                                                    follow=not en_ok or not os.path.exists(enr))))
        if need_mix and not (en_ok and ru_ok):
            self.step("mix", "run", "параллельно с разложением")
        self.dtsx_err = None
        run_parallel(tasks, abort=R.kill)
        if self.dtsx and self.dtsx_err:

            return self.dtsx_fallback(en0, self.dtsx_err)

        if need_mix and not (self.done("mix_en", enr) or legacy_mix):
            self.step("mix", "run", "сводка оригинала")
            build_en_mix(atmos, enr, lambda f, t: self.prog(f, t), R)
            self.mark("mix_en")
        if need_mix:
            self.step("mix", "ok")
        else:
            self.step("mix", "ok", "уже сделано")
        dur = self.st["duration"]
        if "atmos_D" not in self.st and np is not None and os.path.exists(audio):
            try:
                D_ = atmos_start_offset(T["ffmpeg"], self.en_src(), self.en_idx_for(self.en_src()), audio, R, self.log)
                if not self.en_src().lower().endswith((".thd", ".mlp", ".truehd")):
                    D_ += track_start_offset(T["ffmpeg"], self.en_src(), c["en"]["index"], R)
                if self.dtsx and DTSX_OFFSET:
                    D_ += DTSX_OFFSET
                    self.log(f"  DTS:X: поправка на задержку dtsx-decode {DTSX_OFFSET / 48:+.1f} мс (сверх замера)")
                with self.st_lock:
                    self.st["atmos_D"] = D_
                    self.save_state()
                if abs(D_) > 24 and self.dtsx:
                    self.log(f"  Мастер DTS:X сдвинут относительно дорожки на {D_ / 48:+.1f} мс (задержка декодера или "
                             "начало вырезанного куска) — новая дорожка встанет на место оригинала")
                elif abs(D_) > 24:
                    self.log(f"  Звук оригинала в файле начинается с {D_ / 48:+.1f} мс (у вырезанного куска — "
                             "пауза после первого пакета или точка синхронизации) — новая дорожка встанет туда же")
            except Cancelled:
                raise
            except Exception as ex:
                self.log(f"  ! Сдвиг разложенного Atmos не измерен: {ex}")
        if c["cleanup"] and not (src_is_thd or src_is_dts) and self.done("verify") and self.done("decode") and \
                os.path.exists(eng):
            try:
                os.remove(eng)
                self.log(f"  Удалён временный {os.path.basename(eng)}")
            except Exception:
                pass

        if self.done("offsets"):
            self.step("offsets", "ok", self.delays_text(self.st["delays"]))
        else:
            self.step("offsets", "run")
            if np is None:
                raise RuntimeError("Для замера нужна библиотека NumPy: «Инструменты» → строка «NumPy» → «Скачать».")
            vo = self.voice_offsets(enr, rur)
            sync_st = {}
            try:
                if vo:
                    delays, segs, good = vo
                else:
                    delays, segs, good = measure_offsets(enr, rur, self.st["branches"], dur,
                                                         self.prog, R, self.log, self.ru_quiet, sync_st)
            except RuntimeError as ex:
                hint = self.offsets_from_film(str(ex))
                if hint is None:
                    if self.cfg.get("sync_from"):
                        raise RuntimeError(
                            "Не удалось замерить сдвиг русской дорожки: в этом месте фильма почти нет общей музыки "
                            "и эффектов — одни голоса, а голоса у оригинала и озвучки разные, по ним не сверить. "
                            "Программа попробовала и сам сэмпл, и фильм на полторы минуты вокруг него — не "
                            "вышло.\n\nВозьмите сэмпл в другом месте фильма: там, где кроме речи есть музыка, "
                            "шумы или эффекты.") from ex
                    raise
                delays, segs, good = hint
            self.st["delays"] = delays
            self.sync_stat_keep(sync_st)
            self.log("  Сдвиг по отрезкам (сэмплы 48 кГц):")
            for t, d, nwin in segs:
                self.log(f"    с {fmt_time(t)}: {d:+d}  ({d / 48:+.2f} мс), замеров: {nwin}")
            self.mark("offsets")
            self.step("offsets", "ok", self.delays_text(delays))
            self.q.put(("delays", delays))
            if c["cleanup"] and not c["qa"]:
                for f in (enr,):
                    try: os.remove(f)
                    except Exception: pass

        ru_atmos = self.p("film_ru.atmos")
        ru_audio = self.p("film_ru.atmos.audio")
        mc = self.p("master_center.f32")
        if np is not None and not self.done("qa_refs", self.p("qa_ru.raw"), self.p("qa_en.raw")):
            self.qa_thread = threading.Thread(target=self._qa_refs, args=(R.child(), dur), daemon=True)
            self.qa_thread.start()
        if self.done("replace", ru_atmos, ru_audio):
            self.step("replace", "ok", "уже сделано")
        else:
            if "replacing" in self.st["done"]:
                raise RuntimeError("Прошлая замена была прервана посередине, мастер испорчен. "
                                   "Нажмите «Начать заново».")
            self.step("replace", "run")
            t_vp = time.time()
            gain_c, keep_c = self.voice_prep(atmos)
            self.log(f"    ⏱ громкость и места без речи: {fmt_dur_short(time.time() - t_vp)}")
            self.dub_poor()
            ai_ok, ai_center, ai_res = self.ai_stage(atmos, audio, gain_c, mc)
            if ai_center and keep_c:
                keep_c = []
            self.step("replace", "run")
            if os.path.exists(self.p(JOC_JOURNAL)):
                os.remove(self.p(JOC_JOURNAL))
            with self.st_lock:
                self.st["done"].append("replacing"); self.save_state()
            t_rc = time.time()
            if ai_center:
                res = ai_res or {"none_sec": 0.0, "multi_sec": 0.0, "ramp_sec": 0.0, "none_ranges": [],
                                 "clipped": 0, "frames": 0, "kept_sec": 0.0}
                lanes = getattr(self, "ai_lanes", ["C"])
                self.log("  Речь собрана по плану ИИ: центр" + (" и " + ", ".join(lanes[1:]) if lanes[1:] else "")
                         + " — музыка и эффекты оригинала, русская речь из озвучки")
            else:
                self.dub_poor_unused()
                res = replace_center(atmos, T["ffmpeg"], *self.dub()[:2], self.st["delays"],
                                     self.prog, R, self.log, center_out=mc, keep=keep_c, gain_db=gain_c)
            self.log(f"    ⏱ замена центра: {fmt_dur_short(time.time() - t_rc)}")
            os.replace(audio, ru_audio)
            text = open(atmos, encoding="utf-8").read()
            text = re.sub(r"(^\s*audio:\s*)\S+", lambda m: m.group(1) + "film_ru.atmos.audio", text, count=1, flags=re.M)
            open(ru_atmos, "w", encoding="utf-8").write(text)
            with self.st_lock:
                self.st["done"].remove("replacing")
                self.st["replace"] = res
                self.st.pop("joc_inplace", None)
            self.mark("replace")
            if np is not None and os.path.exists(mc):
                self.mark("master_center")
            self.step("replace", "ok", f"без центрального объекта {res['none_sec']:.0f} с" +
                      (f", эффекты оригинала {res['kept_sec']:.0f} с" if res.get("kept_sec") else ""))
            if res.get("kept_sec"):
                self.log(f"  В центре оставлен звук оригинала Atmos (речи нет): {res['kept_sec']:.1f} с "
                         f"из {res['frames'] / 48000:.0f} с")
            self.log(f"  Нет объекта в центре: {res['none_sec']:.1f} с; два и более: {res['multi_sec']:.1f} с; "
                     f"переходы: {res['ramp_sec']:.1f} с")
            for a, b in res["none_ranges"][:15]:
                self.log(f"    без центра (оригинальный звук): {fmt_time(a)} – {fmt_time(b)}")

        if self.done("precheck"):
            self.step("precheck", "ok", "уже сделано")
        elif np is None:
            self.step("precheck", "skip", "нужен numpy")
        else:
            self.precheck(ru_atmos, ru_audio, mc)

        try:
            if not self.st.get("joc_inplace"):
                wm_embed(ru_atmos, self.log)
        except Exception as ex_:
            self.log(f"  ! Метка AtmosDub в звук не поставлена: {ex_}")

        if self.cfg.get("audio_only"):
            self.step("dme", "skip", "только звук — мастер Atmos без кодирования")
            for k_ in ("strip", "qa", "atmoscheck", "mux", "check"):
                self.step(k_, "skip", "только звук")
            self.log("  Только звук: мастер Atmos готов — без Dolby Media Encoder и без MKV")
            self.q.put(("finished", ru_atmos, []))
            return

        out_mkv = self.cfg["out_mkv"]
        for dme_try in range(2):
            if self.joc:
                fixed = self.dme_ddp(ru_atmos, pres, dur)
                break
            out_thd = self.p("film_ru.thd")
            enc = self.st.get("encoded")
            fx = self.st.get("fixed")
            if "dme" in self.st["done"] and enc and (os.path.exists(enc) or
                                                      (self.done("strip") and fx and os.path.exists(fx))):
                self.step("dme", "ok", os.path.basename(enc))
            else:
                sheet = dme_cheatsheet(pres, dur, ru_atmos, out_thd)
                auto_ok = False
                lin = self.dee_linux(ru_atmos, out_thd, pres, dur) if not IS_WIN else None
                win_how = None
                if c.get("auto_dme") and IS_WIN:
                    lin, win_how = self.dee_windows(ru_atmos, out_thd, pres, dur)
                if c.get("auto_dme") and IS_WIN and win_how == "window":
                    try:
                        import uiautomation
                        for f in (out_thd, out_thd + ".log.html", out_thd + ".mll"):
                            if os.path.exists(f):
                                os.remove(f)
                        dme_space_wait(ru_atmos, out_thd, "thd", self.st.get("eng_size"), dur, self.log,
                                       self.step, R)
                        self.step("dme", "wait", "нажмите «ОК» в окне «Не трогайте клавиатуру»")
                        kbd_notice(self.q, R)
                        self.step("dme", "run", f"скрытый запуск DME — {KBD_SECS} секунд не трогайте клавиатуру")
                        try:
                            auto_ok = dme_auto(ru_atmos, out_thd, pres, self.log, R)
                        finally:
                            kbd_done(self.q)
                        self.step("dme", "run", "кодирует DME (в фоне)")
                    except Cancelled:
                        raise
                    except ImportError:
                        self.log("  ! Для автоматического запуска DME нужна библиотека uiautomation («Инструменты» → строка «uiautomation» → «Скачать»)")
                    except Exception as ex:
                        self.log(f"  ! Автоматика DME не сработала: {ex}")
                    if not auto_ok:
                        self.log("  Переход к ручному режиму: шпаргалка на вкладке «Кодирование Atmos»")
                        DME_STATE["show"] = True
                        self.log("  Окно DME показано — можно доделать вручную (или «Скрыть Dolby Media Encoder»)")
                if lin:
                    enc = lin
                else:
                    if not auto_ok:
                        self.step("dme", "wait", "закодируйте мастер — программа ждёт файл")
                    self.q.put(("dme", sheet, ru_atmos, auto_ok))
                    enc = self.wait_encoded(ru_atmos, auto=auto_ok)
                if auto_ok:
                    dme_kill()
                with self.st_lock:
                    self.st["encoded"] = enc
                self.mark("dme")
                self.step("dme", "ok", os.path.basename(enc))

            fixed = self.st.get("fixed")
            if self.done("strip") and fixed and os.path.exists(fixed):
                self.step("strip", "ok", "уже сделано")
            else:
                self.step("strip", "run")
                cut = timecode_prefix(enc)
                if cut == 0:
                    fixed = enc
                    self.step("strip", "ok", "таймкода нет — файл берётся как есть")
                else:
                    fixed = self.p("film_ru_clean.thd")
                    strip_timecode(enc, fixed, self.prog, R)
                    if os.path.getsize(fixed) == os.path.getsize(enc) - cut and timecode_prefix(fixed) == 0:
                        try:
                            os.remove(enc)
                            self.log(f"  Копия сверена, удалён {os.path.basename(enc)} — дальше используется "
                                     f"{os.path.basename(fixed)}")
                        except Exception as ex:
                            self.log(f"  Не удалось удалить {os.path.basename(enc)}: {ex}")
                    else:
                        self.log(f"  Копия не совпала с оригиналом — {os.path.basename(enc)} оставлен")
                    self.step("strip", "warn", f"был таймкод — отрезано {cut} байт (включите в DME Timecode: Off)")
                with self.st_lock:
                    self.st["fixed"] = fixed
                self.mark("strip")

            if self.done("dmecheck"):
                self.step("qa", "ok", "уже сделано")
                self.step("atmoscheck", "ok", "уже сделано")
                break
            if self.dme_check(fixed, retry_ok=(dme_try == 0 and ((IS_WIN and bool(c.get("auto_dme"))) or
                                                             (not IS_WIN and dee_ready()[0])))) != "retry":
                break

        if self.done("mux", out_mkv):
            self.step("mux", "ok", "уже сделано")
        else:
            self.step("mux", "run")
            self.mux(fixed, out_mkv)
            self.mark("mux")
            self.step("mux", "ok", os.path.basename(out_mkv))

        if self.joc:
            self.joc_phase_clean()

        self.step("check", "run")
        problems = self.check_mkv(out_mkv)
        w_ = self.joc_phase_warn()
        if w_:
            self.log("\n  ⚠⚠⚠ " + w_[0].upper() + w_[1:] + "\n")
            problems = list(problems or []) + [w_]

        if c["cleanup"]:
            self.cleanup()
        self.q.put(("finished", out_mkv, problems))

    def ai_stage(self, atmos, audio, gain_c, mc, atmos_track=True):
        c, T, R = self.cfg, self.cfg["tools"], self.runner
        self.voice_mode()
        ai_models_cfg()
        if np is not None and bandit_python():
            bandit_imports_precheck(R, self.log)
        ai_mid = c.get("ai_model") or "v2"
        ai_ok = bool((c.get("ai_echo") or c.get("ai_center")) and np is not None)
        if ai_ok and c.get("ai_center"):
            ai_mid = self.st.get("ai_model_used") or AI_MAP_MODEL
            if not bandit_ready(ai_mid) and bandit_ready("v2") and not bandit_imports_bad(ai_mid):
                try:
                    self.log(f"  Устанавливаю модель голоса {BANDIT_MODELS[ai_mid]['title']} …")
                    bandit_install(ai_mid, lambda f, t="": self.prog(f, t), self.log, R)
                except Cancelled:
                    raise
                except Exception as ex:
                    self.log(f"  ! Не удалось поставить: {ex}")
            if not bandit_ready(ai_mid):
                ai_mid = c.get("ai_model") or "v2"
            with self.st_lock:
                self.st["ai_model_used"] = ai_mid; self.save_state()
            self.log(f"  ИИ: основная модель разметки речи — {BANDIT_MODELS[ai_mid]['title']}")
        if ai_ok and not bandit_ready(ai_mid):
            self.log("  ! Модели ИИ не установлены («Инструменты» → «ИИ») — английская речь и эхо не убраны")
            self.step("ai_clean", "warn", "модели ИИ не установлены")
            ai_ok = False
        ai_center = bool(ai_ok and c.get("ai_center"))
        ru_sp = self.p("ru_speech.wav")
        pans = side_pans(self.dub()[2].get("layout") or "") if ai_center else {}
        side = list(pans)
        def save_pos(p_):
            with self.st_lock:
                self.st["ai_pos"] = int(p_); self.st["ai_ver"] = AI_RENDER_VER; self.save_state()
        if ai_ok and not ai_center:
            self.log("  ! Режим «Убрать эхо английской речи» удалён в 1.51.73 — эта работа продолжается без ИИ "
                     "(центр из озвучки, остальные каналы — оригинал)")
            self.step("ai_clean", "warn", "режим «Убрать эхо» удалён — без ИИ")
            ai_ok = False
        ai_res = None
        if ai_center:
            lanes = ["C"] + [g for g in SIDE_GROUPS if g in pans]
            self.ai_lanes = lanes
            with AI_MAP_LOCK:
                pass
            if self.done("ai_map"):
                self.step("ai_map", "ok", "уже сделано")
            else:
                self.step("ai_map", "run", "центр" + (" и " + ", ".join(lanes[1:]) if lanes[1:] else ""))
                t_ai = time.time()
                self.log("  Разметка ИИ: " + ", ".join({"C": "центр"}.get(g, g) for g in lanes))
                key_ = ai_map_key_make(self.en_src(), self.en_idx_for(self.en_src()), c["ru_src"], c["ru"]["index"],
                                       self.st["delays"], lanes, pans)
                key_["model"] = ai_mid
                if self.st.get("ru_upmix"):
                    key_["ru_up"] = self.st["ru_upmix"]
                if not self.st.get("ai_map_started"):
                    if ai_map_reuse(c["work"], key_, self.log):
                        whole_ = ai_map_whole(c["work"])
                        self.log("  Разметка ИИ уже есть в рабочей папке (этот фильм, те же дорожки) — " +
                                 ("используется её, заново не размечаю" if whole_ else "не до конца: продолжаю её"))
                        self.map_delays_take(key_)
                        self.map_reused = whole_
                        self.colab_flags()
                    else:
                        for n_ in ("ai_map.npz", AI_EDITS, AI_EDITS_OPEN, QA_LISTEN, AI_MAP_KEY):
                            try: os.remove(os.path.join(c["work"], n_))
                            except Exception: pass
                        shutil.rmtree(os.path.join(c["work"], "ai_stems"), ignore_errors=True)
                    with self.st_lock:
                        self.st["ai_map_started"] = True; self.save_state()
                ai_map_key_save(c["work"], key_)
                ai_map(atmos, ai_mid, T, *self.dub()[:2], pans, self.st["delays"], c["work"], R,
                       self.log, self.prog)
                self.map_fresh = not getattr(self, "map_reused", False)
                self.st["need_71"] = self.map_fresh
                self.mark("ai_map")
                self.log(f"  Разметка ИИ готова, {fmt_dur_short(time.time() - t_ai)}")
                self.step("ai_map", "ok", fmt_dur_short(time.time() - t_ai))
            if not self.done("ai_plan") and not self.st.get("kim_check_ok"):
                self.kim_check(atmos, lanes)
            if not self.done("ai_plan") and load_settings().get("ai_by_obj") \
                    and ai_obj_pending(atmos, c["work"]):
                mo_ = self.st.get("ai_model_used") or AI_MAP_MODEL
                if bandit_ready(mo_):
                    t_o = time.time()
                    self.step("ai_map", "run", "ИИ по объектам")
                    self.log(f"  ИИ по объектам: {BANDIT_MODELS[mo_]['title'].split(' — ')[0]} слушает каждый объект "
                             "отдельно (кроме LFE и центральных)")
                    try:
                        db_o = ai_map_objects(atmos, mo_, T, c["work"], lanes, R, self.log, self.prog)
                        self.map_fresh = True
                        with self.st_lock:
                            self.st["need_71"] = True; self.save_state()
                        self.log(f"  ИИ по объектам: готово, {fmt_dur_short(time.time() - t_o)}" +
                                 (f"; речь в объектах {db_o:+.0f} дБ к их звуку" if db_o is not None else ""))
                    except Cancelled:
                        raise
                    except Exception as ex:
                        raise RuntimeError(f"ИИ по объектам не удался: {ex}\nБез разметки по объектам сборка не "
                                           "идёт. «Продолжить» повторит её.")
                else:
                    raise RuntimeError("Модель Kim не установлена — без неё нет разметки ИИ по объектам. "
                                       "«Инструменты» → ИИ → «Скачать».")
            if not self.done("ai_plan") and load_settings().get("ai_by_obj") and AI_X71 \
                    and self.need_71() and ai_71_pending(atmos, c["work"]):
                mo_ = self.st.get("ai_model_used") or AI_MAP_MODEL
                if bandit_ready(mo_):
                    t_7 = time.time()
                    self.step("ai_map", "run", "ИИ по 7.1")
                    self.log(f"  ИИ по 7.1: {BANDIT_MODELS[mo_]['title'].split(' — ')[0]} слушает оригинал, сведённый "
                             "в 7.1 (7 каналов без LFE) — для сверки объектов с голосом оригинала")
                    try:
                        db_7 = ai_map_71(atmos, mo_, T, c["work"], R, self.log, self.prog)
                        self.log(f"  ИИ по 7.1: готово, {fmt_dur_short(time.time() - t_7)}" +
                                 (f"; голос {db_7:+.0f} дБ к звуку" if db_7 is not None else ""))
                    except Cancelled:
                        raise
                    except Exception as ex:
                        self.log(f"  ! ИИ по 7.1 не удался ({ex}) — сборка без сверки объектов с голосом 7.1")
                else:
                    self.log("  ИИ по 7.1 пропущен: модель Kim не установлена — сборка без сверки объектов с голосом 7.1")
            full_ok = False
            if not self.done("ai_plan"):
                full_ok = self.ai_full(atmos, lanes)
            if not self.done("ai_plan"):
                self.ru_agree(atmos, lanes, pans)
            if full_ok:
                with self.st_lock:
                    self.st["dom_refind_ok"] = self.st["risk_refind_ok"] = True; self.save_state()
            if not (self.st.get("dom_refind_ok") and self.st.get("risk_refind_ok")) and not self.done("ai_plan"):
                self.extra_refind(atmos, lanes)
            ar_ = self.st.get("auto_refind")
            if ar_ and "C" in lanes and not self.done("ai_plan"):
                self.auto_refind(atmos, lanes, ar_)
            try:
                mp_ = os.path.join(c["work"], "ai_map.npz")
                with np.load(mp_) as z_:
                    has_sv_ = "SV" in z_.files
                if not has_sv_:
                    t_s = time.time()
                    sec_, secc_ = ai_same_map(atmos, c["tools"], c["work"], lanes, self.runner, self.prog)
                    self.log(f"  Один и тот же звук в оригинале и озвучке (возня, удары, звон — ИИ принял за голос): "
                             f"{sec_:.1f} с по местам, из них центр {secc_:.1f} с — там оригинал, менять нечего "
                             f"({fmt_dur_short(time.time() - t_s)})")
            except Cancelled:
                raise
            except Exception as ex:
                self.log(f"  ! Сравнение звука оригинала и озвучки не удалось: {ex} (решится при сборке)")
            act0, uns = ai_plan(os.path.join(c["work"], "ai_map.npz"), lanes)
            edits = ai_edits_load(c["work"])
            act = ai_edits_apply(act0, lanes, edits)
            try:
                md_ = ai_mix_diff(os.path.join(c["work"], "ai_map.npz"), lanes)
                so_ = ai_speech_only_lanes(os.path.join(c["work"], "ai_map.npz"), lanes)
                self.log("  Озвучка против оригинала там, где речи нет (разница к звуку, дБ): " +
                         ", ".join(f"{({'C': 'центр'}).get(g, g)} {v:+.0f}" if v is not None else
                                   f"{({'C': 'центр'}).get(g, g)} —" for g, v in md_.items()))
                if self.st.get("ru_voice"):
                    self.log("  План: замена только там, где есть русская речь; остальное — оригинал (крики, пение и "
                             "непереведённое остаются)")
                elif so_ == set(lanes):
                    self.log("  План: только замена речи — английская речь и её эхо вырезаются, русская из озвучки "
                             "встаёт в те же объекты; музыка и эффекты — оригинал")
                elif so_:
                    self.log("  Сведение озвучки другое (" + ", ".join(({'C': 'центр'}).get(g, g) for g in lanes
                                                                       if g in so_) +
                             ") — там меняется только речь, музыка и эффекты остаются оригинальными")
            except Exception as ex:
                self.log(f"  ! Сравнение сведения не удалось: {ex}")
            lines = []
            for j_, g in enumerate(lanes):
                nm_ = {"C": "Центр"}.get(g, g)
                lines.append(f"{nm_}: замена речи {np.sum(act[j_] == AI_SWAP) / 2:.0f} с, из озвучки целиком "
                             f"{np.sum(act[j_] == AI_DUB) / 2:.0f} с, ИИ не уверен {np.sum(uns[j_]) / 2:.0f} с")
            for ln_ in lines:
                self.log("  План ИИ — " + ln_)
            spots = self.st.get("ai_spots")
            if spots is not None:
                spots = ai_spots_norm(spots)
            if spots is None:
                try:
                    G_ = ai_duck(os.path.join(c["work"], "ai_map.npz"), lanes, act)
                    spots = ai_check(os.path.join(c["work"], "ai_map.npz"), lanes, act, G_)
                except Exception as ex:
                    self.log(f"  ! Проверка сомнительных мест не удалась: {ex}")
                    spots = []
            if not self.done("ai_plan"):
                open_ = ai_edits_open_load(c["work"])
                if open_ is not None:
                    fx_ = {(x_[0], x_[1]): x_[2] for x_ in open_.get("spots") or [] if isinstance(x_, list) and len(x_) == 3}
                    for s_ in spots:
                        if fx_.get((s_.get("t0"), s_.get("t1"))):
                            s_["fix"] = fx_[(s_.get("t0"), s_.get("t1"))]
                    spots = ai_spots_norm(spots)
                    self.log("  В плане ИИ есть правки, которые ещё не собраны, — проверьте их и нажмите «Собрать по плану»")
                self.step("ai_plan", "run", "проверьте план и нажмите «Собрать по плану»")
                ev, res_ = threading.Event(), {}
                self.q.put(("ai_plan", {"lanes": lanes, "act": act, "act0": act0, "edits": edits, "uns": uns,
                                        "lines": lines, "spots": spots,
                                        "film": self.en_src(), "track": self.en_idx_for(self.en_src()),
                                        "dub": self.dub()[0], "dub_idx": self.dub()[1],
                                        "offset": float(self.st.get("delays", [[0, 0]])[0][1]) / 48000,
                                        "atmos": atmos, "pans": pans, "delays": self.st["delays"],
                                        "work": c["work"], "gain": gain_c, "tools": T,
                                        "atmos_D": int(self.st.get("atmos_D", 0) or 0),
                                        "atmos_track": atmos_track,
                                        "edits_open": open_ is not None, "cancelled": self.runner.cancel.is_set},
                            ev, res_))
                while not ev.wait(0.3):
                    self.runner.check()
                if "edits" in res_:
                    edits = res_["edits"]
                    ai_edits_save(c["work"], edits)
                    act = ai_edits_apply(act0, lanes, edits)
                if not res_.get("go"):
                    self.step("ai_plan", "warn", "остановлено — правки сохранены")
                    raise Cancelled()
                with AI_MAP_LOCK:
                    pass
                spots = ai_spots_norm(res_.get("spots", spots))
                with self.st_lock:
                    self.st["ai_spots"] = spots; self.save_state()
                with self.st_lock:
                    self.st.pop("force_plan", None); self.save_state()
                try:
                    fc_, fd_, fm_ = ai_forecast(os.path.join(c["work"], "ai_map.npz"), lanes, act,
                                                ai_edits_gain(lanes, act.shape[1], edits), gain_c)
                    nm_ = lambda g: ({'C': 'центр'}).get(g, g)
                    self.log("  Прогноз по карте — громкость против оригинала: " + ", ".join(
                        f"{nm_(g)} {fc_[g]:+.1f} дБ" for g in lanes))
                    self.log("  Прогноз — голос к фону против озвучки (обычно): " + ", ".join(
                        f"{nm_(g)} {fm_[g]:+.1f} дБ" if fm_.get(g) is not None else f"{nm_(g)} —" for g in lanes)
                        + f"; тонет / торчит больше {AI_FC_DB:g} дБ: " + ", ".join(
                        f"{nm_(g)} {np.sum(fd_[j_] < -AI_FC_DB) / 2:.0f} / {np.sum(fd_[j_] > AI_FC_DB) / 2:.0f} с"
                        for j_, g in enumerate(lanes)))
                except Exception as ex:
                    self.log(f"  ! Прогноз по карте не удался: {ex}")
                if edits:
                    self.log(f"  Правки плана руками ({len(edits)}):")
                    for t_ in ai_edits_text(edits):
                        self.log("    " + t_)
                    for j_, g in enumerate(lanes):
                        self.log(f"  План с правками — {({'C': 'Центр'}).get(g, g)}: замена речи "
                                 f"{np.sum(act[j_] == AI_SWAP) / 2:.0f} с")
                if spots:
                    self.log(f"  Сомнительные места ({len(spots)}), что с ними сделано:")
                    for sp_ in spots:
                        self.log(f"    {fmt_time(sp_['t0'])} – {fmt_time(sp_['t1'])}  {sp_['text']} → "
                                 f"{AI_FIX.get(sp_.get('fix'), AI_FIX['keep'])}")
                else:
                    self.log("  Сомнительных мест нет")
                try:
                    ld = os.path.join(HERE, "logs")
                    os.makedirs(ld, exist_ok=True)
                    stem_ = os.path.splitext(os.path.basename(self.en_src()))[0][:60]
                    hp = os.path.join(ld, time.strftime("%Y-%m-%d_%H-%M-%S") + f"_план ИИ_{stem_}.html")
                    ai_plan_html(hp, os.path.basename(self.en_src()), lanes, act, uns, lines, spots)
                    olds = sorted(f for f in os.listdir(ld) if f.endswith(".html") and "_план ИИ_" in f)
                    for f in olds[:-15]:
                        try: os.remove(os.path.join(ld, f))
                        except Exception: pass
                    self.log(f"  Карта плана ИИ сохранена: logs\\{os.path.basename(hp)}")
                except Exception as ex:
                    self.log(f"  ! Карту плана сохранить не удалось: {ex}")
                self.mark("ai_plan")
                ai_edits_open_clear(c["work"])
            self.step("ai_plan", "ok", "; ".join(lines[:1]))
            if self.done("ai_clean"):
                self.step("ai_clean", "ok", "уже сделано")
                ai_res = self.st.get("ai_res")
            else:
                self.step("ai_clean", "run", "по плану")
                t_ai = time.time()
                pos0 = int(self.st.get("ai_pos", 0))
                if pos0:
                    self.log(f"  Сборка по плану: продолжение с {fmt_time(pos0 / 48000)}")
                    if mc:
                        try: os.remove(mc)
                        except Exception: pass
                gain_c = gain_c + self.voice_to_orig(lanes, act)
                ai_res = ai_render(atmos, T, *self.dub()[:2], pans, self.st["delays"], c["work"],
                                   act, lanes, R, self.log, self.prog, gain_db=gain_c,
                                   start_pos=pos0, save_pos=save_pos, center_out=(mc if (mc and not pos0) else None),
                                   fixes=ai_fix_all(spots, act.shape[1], lanes, edits),
                                   poor=dub_poor_on(self.st.get("ru_poor")))

                self.log(f"  Сборка по плану готова, {fmt_dur_short(time.time() - t_ai)}; убрано, дБ к звуку "
                         "канала: " + (", ".join(f"{k}: {v:+.0f}" for k, v in
                                                 sorted(ai_res["removed"].items(), key=lambda kv: -kv[1])[:16])
                                       or "ничего"))
                with self.st_lock:
                    self.st["ai_res"] = {k: v for k, v in ai_res.items() if k != "removed"}
                self.mark("ai_clean")
                try: os.remove(audio + ".undo")
                except Exception: pass
                self.step("ai_clean", "ok", fmt_dur_short(time.time() - t_ai))
                try:
                    sd_ = os.path.join(c["work"], "ai_stems")
                    gb_ = sum(os.path.getsize(os.path.join(sd_, f)) for f in os.listdir(sd_)) / 1e9
                    self.log(f"  Разметка ИИ оставлена в рабочей папке (ai_stems, {gb_:.1f} ГБ): «Начать заново» "
                             "возьмёт её готовой — можно поправить план. Не нужна — удалите папку ai_stems")
                except Exception:
                    pass
        return ai_ok, ai_center, ai_res

    def encode_thd_dme(self, src, en, layout, names, master, ruc, ai_center, dur, out_a):
        c, T, R = self.cfg, self.cfg["tools"], self.runner
        if IS_WIN and not c.get("auto_dme"):
            self.log("  TrueHD через DME: нужен автоматический запуск DME (галочка «Кодировать в Dolby Media Encoder "
                     "автоматически», Windows)")
            return False
        if not find_dme():
            self.log("  ! TrueHD через DME: Dolby Media Encoder не найден")
            return False
        lay = "7.1" if len(names) == 8 else "5.1"
        side = any(n in ("SL", "SR") for n in names)
        key = {"FL": "L", "FR": "R", "FC": "C", "LFE": "LFE", "SL": "LS", "SR": "RS",
               "BL": "LRS" if (side and lay == "7.1") else "LS", "BR": "RRS" if (side and lay == "7.1") else "RS"}
        keys = [key.get(n) for n in names]
        if sorted(k_ for k_ in keys if k_) != sorted(DME_CH_KEYS[lay]):
            self.log(f"  ! TrueHD через DME: раскладка {layout} не подходит DME")
            return False
        root = dme_temp_dir(self.cfg["work"]) or self.cfg["work"]
        wd = os.path.join(root, "ch_in")
        shutil.rmtree(wd, ignore_errors=True)
        os.makedirs(wd, exist_ok=True)
        files = {k_: os.path.join(wd, f"{k_}.wav") for k_ in keys}
        if ai_center:
            ins, graph = ["-f", "caf", "-i", master], f"[0:a]aformat=sample_fmts=s32,channelmap=channel_layout={layout}[o]"
        else:
            e_in = ["-f", "caf", "-i", master] if master else ["-i", src]
            e_map = "[0:a]" if master else f"[0:{en['index']}]"
            jmap = "|".join(("1.0-FC" if nm == "FC" else f"0.{k}-{nm}") for k, nm in enumerate(names))
            ins = e_in + ["-f", "f32le", "-ar", "48000", "-ac", "1", "-i", ruc]
            graph = (f"{e_map}aresample=48000,aformat=sample_fmts=fltp[e];"
                     f"[1:a]aformat=sample_fmts=fltp:channel_layouts=mono[r];"
                     f"[e][r]join=inputs=2:channel_layout={layout}:map={jmap}[o]")
        outs = "".join(f"[s{k}]" for k in range(len(names)))
        graph += f";[o]channelsplit=channel_layout={layout}{outs}"
        cmd = [T["ffmpeg"], "-y"] + ins + ["-filter_complex", graph]
        for k, k_ in enumerate(keys):
            cmd += ["-map", f"[s{k}]", "-c:a", "pcm_s24le", files[k_]]
        self.step("replace", "run", f"каналы для Dolby Media Encoder ({lay})")
        self.ffmpeg_progress(cmd, dur, 0.0, 1.0)
        dn = None
        try:
            head = self.p("en_head.thd")
            R.run([T["ffmpeg"], "-v", "error", "-y", "-i", src, "-map", f"0:{en['index']}", "-c", "copy",
                   "-t", "5", "-f", "truehd", head], quiet=True)
            code, info = R.run([T["truehdd"], "info", head], quiet=True)
            os.remove(head)
            dn = next((v.get("dialnorm") for _, v in sorted(parse_info(info).items(), reverse=True)
                       if v.get("dialnorm") not in (None, "")), None)
        except Exception:
            pass
        fr = int(dur * 24)
        end_tc = f"{fr // 86400:02d}:{fr // 1440 % 60:02d}:{fr // 24 % 60:02d}:{fr % 24:02d}"
        ch = {"layout": lay, "files": files, "dialnorm": dn, "end_tc": end_tc}
        out_tmp = os.path.join(wd, "film_ru.thd")
        if not IS_WIN:
            return self._encode_thd_dee(ch, names, lay, dn, out_tmp, out_a, wd)
        r_ = self._encode_thd_dee(ch, names, lay, dn, out_tmp, out_a, wd, win=True)
        if r_ is not None:
            return r_
        ok = False
        try:
            self.step("dme", "wait", "нажмите «ОК» в окне «Не трогайте клавиатуру»")
            import uiautomation
            kbd_notice(self.q, R)
            self.step("dme", "run", f"скрытый запуск DME — {KBD_SECS} секунд не трогайте клавиатуру")
            try:
                ok = dme_auto(files[keys[0]], out_tmp, {}, self.log, R, ch=ch)
            finally:
                kbd_done(self.q)
            if ok:
                self.step("dme", "run", "кодирует DME (в фоне)")
                t0, seen = time.time(), None
                last_fail = 0
                while True:
                    R.check()
                    if time.time() - last_fail > 10:
                        last_fail = time.time()
                        bad = dme_job_failed(t0 - 120)
                        if bad:
                            raise RuntimeError(bad)
                    pct = DME_STATE.get("pct")
                    dme_boost(self.log)
                    self.prog(pct / 100 if pct is not None else None,
                              "DME: TrueHD " + lay + (f" {pct:.0f} %" if pct is not None else ""))
                    sz = os.path.getsize(out_tmp) if os.path.exists(out_tmp) else 0
                    logged = os.path.exists(out_tmp + ".log.html") or \
                        os.path.exists(os.path.splitext(out_tmp)[0] + ".log.html")
                    if sz > 300_000:
                        seen = (sz, time.time()) if not seen or seen[0] != sz else seen
                        stab = time.time() - seen[1]
                        if (logged and stab > 10) or (stab > 6 and not dee_running()) or stab > 180:
                            break
                    if time.time() - t0 > max(3600, dur * 3) and not sz:
                        raise RuntimeError("DME не выдал файл")
                    time.sleep(3)
                dme_kill()
                s_ = (ffprobe_json(T["ffprobe"], out_tmp).get("streams") or [{}])[0]
                if s_.get("codec_name") != "truehd" or int(s_.get("channels") or 0) != len(names):
                    raise RuntimeError(f"от DME не тот файл ({s_.get('codec_name')}, {s_.get('channels')} кан.)")
                cut = timecode_prefix(out_tmp)
                if cut:
                    strip_timecode(out_tmp, out_a, self.prog, R)
                else:
                    shutil.move(out_tmp, out_a)
                self.log(f"  TrueHD {lay} от Dolby Media Encoder готов, dialnorm {dn or -31}")
                with self.st_lock:
                    self.st["via_dme"] = True
                self.step("dme", "ok", f"TrueHD {lay}")
        except Cancelled:
            raise
        except ImportError:
            self.log("  ! Для автоматического запуска DME нужна библиотека uiautomation («Инструменты» → строка «uiautomation» → «Скачать»)")
            ok = False
        except Exception as ex:
            self.log(f"  ! кодирование TrueHD через DME не удалось: {ex}")
            ok = False
        finally:
            try: dme_kill()
            except Exception: pass
            shutil.rmtree(wd, ignore_errors=True)
        if not ok:
            self.step("dme", "warn", "не удалось — кодирование без DME")
        return bool(ok) and os.path.exists(out_a)

    def _encode_thd_dee(self, ch, names, lay, dn, out_tmp, out_a, wd, win=False):
        T, R = self.cfg["tools"], self.runner
        ok = False
        keep = False
        try:
            if win:
                ok_, why = dee_ready()
                if not ok_:
                    self.log(f"  Кодирование без окна DME невозможно: {why}. Кодирую через окно DME, как раньше")
                    keep = True
                    return None
                self.log(f"  Кодирование без окна DME: {why}")
            self.step("dme", "run", f"кодирует DME (без окна{'' if win else ', через Wine'}): TrueHD {lay}")
            if win:
                f_, how, why = dee_win_try(None, out_tmp, None, self.log, R, prog=self.prog, ch=ch)
                if not f_:
                    self.log(f"  ! Без окна DME не получилось: {why}")
                    self.log("  Кодирую через окно DME, как раньше")
                    keep = True
                    return None
            else:
                dee_encode_ch(ch, out_tmp, self.log, R, prog=self.prog)
            s_ = (ffprobe_json(T["ffprobe"], out_tmp).get("streams") or [{}])[0]
            if s_.get("codec_name") != "truehd" or int(s_.get("channels") or 0) != len(names):
                raise RuntimeError(f"от DME не тот файл ({s_.get('codec_name')}, {s_.get('channels')} кан.)")
            cut = timecode_prefix(out_tmp)
            if cut:
                strip_timecode(out_tmp, out_a, self.prog, R)
            else:
                shutil.move(out_tmp, out_a)
            self.log(f"  TrueHD {lay} от Dolby Media Encoder готов, уровень диалога {dn or -31}")
            with self.st_lock:
                self.st["via_dme"] = True
            self.step("dme", "ok", f"TrueHD {lay}")
            ok = True
        except Cancelled:
            raise
        except Exception as ex:
            self.log(f"  ! кодирование TrueHD через DME не удалось: {ex}")
        finally:
            if not keep:
                shutil.rmtree(wd, ignore_errors=True)
        if not ok:
            self.step("dme", "warn", "не удалось — кодирование без DME")
        return ok and os.path.exists(out_a)

    def ch_master(self, src, idx, names, atmos, audio, dur):
        T = self.cfg["tools"]
        sides = [n for n in names if n in ("SL", "SR")]
        bmap = {"FL": "L", "FR": "R", "FC": "C", "LFE": "LFE", "SL": "Ls", "SR": "Rs",
                "BL": "Lrs" if sides else "Ls", "BR": "Rrs" if sides else "Rs", "BC": "Cs"}
        bn = [bmap.get(n, n) for n in names]
        self.ffmpeg_progress([T["ffmpeg"], "-y", "-i", src, "-map", f"0:{idx}", "-af", "aresample=48000",
                              "-c:a", "pcm_s24be", "-f", "caf", audio], dur, 0.0, 1.0)
        meta = os.path.splitext(audio)[0] + ".metadata"
        with open(meta, "w", encoding="utf-8") as f:
            f.write("sampleRate: 48000\nevents:\n")
        bed = "".join(f"          - channel: {n}\n            ID: {k}\n" for k, n in enumerate(bn))
        with open(atmos, "w", encoding="utf-8") as f:
            f.write("version: 0.5.1\npresentations:\n  - type: home\n    simplified: false\n"
                    f"    metadata: {os.path.basename(meta)}\n    audio: {os.path.basename(audio)}\n"
                    "    offset: 0.0\n    fps: 24\n    creationTool: AtmosDub (каналы дорожки)\n"
                    "    bedInstances:\n      - channels:\n" + bed)
        self.log(f"  Мастер для ИИ из каналов дорожки: {', '.join(bn)}")

    def main_channels(self):
        c, T = self.cfg, self.cfg["tools"]
        R = self.runner
        en, src = c["en"], self.en_src()
        ai_req = bool((c.get("ai_echo") or c.get("ai_center")) and np is not None)
        codec, cparams, ext, ftitle = out_format(en)
        self.new_title = "Русский " + ftitle
        if en.get("joc"):
            self.log("  Оригинал — DD+ с Atmos: без Cavernize объекты не раскрыть, используется основа "
                     f"{en['layout'] or en['channels']} (без верхних каналов).")
        layout, names = layout_channels(T["ffmpeg"], en["layout"], en["channels"])
        dur = self.st.get("duration") or self.track_duration(src, en["index"]) \
            or float(c["info"].get("format", {}).get("duration") or 0)
        with self.st_lock:
            self.st["duration"] = dur
            self.st.setdefault("branches", [])
            self.save_state()
        self.step("extract", "skip", "не нужно — дорожка без Atmos читается прямо из файла")

        if self.done("srccheck"):
            self.step("srccheck", "ok", "уже сделано")
        else:
            self.source_check(dur)
        self.step("verify", "skip", "нужно только для TrueHD Atmos")
        if not ai_req:
            self.step("decode", "skip", "без Atmos раскладывать не на что")

        enr, rur = self.p("en_mix.f32"), self.p("ru_mix.f32")
        if not self.done("offsets"):
            if np is None:
                raise RuntimeError("Нужна библиотека NumPy: «Инструменты» → строка «NumPy» → «Скачать».")
            self.step("mix", "run", "оригинал и озвучка без речи")
            tasks = []
            if not self.done("mix_en", enr):
                tasks.append(("Сводка оригинала", lambda: (build_ru_mix(T["ffmpeg"], src, en["index"], en["channels"],
                                                                         enr, dur, self.prog, R.child()),
                                                            self.mark("mix_en"))))
            if not self.done("mix_ru", rur):
                tasks.append(("Сводка озвучки", lambda: (self._mix_ru(rur, dur, R.child()))))
            run_parallel(tasks, abort=R.kill)
            self.step("mix", "ok")
            self.step("offsets", "run")
            vo = self.voice_offsets(enr, rur)
            sync_st = {}
            try:
                if vo:
                    delays, segs, good = vo
                else:
                    delays, segs, good = measure_offsets(enr, rur, [], dur, self.prog, R, self.log, self.ru_quiet,
                                                         sync_st)
            except RuntimeError as ex:
                hint = self.offsets_from_film(str(ex))
                if hint is None:
                    if self.cfg.get("sync_from"):
                        raise RuntimeError(
                            "Не удалось замерить сдвиг русской дорожки: в этом месте фильма почти нет общей музыки "
                            "и эффектов — одни голоса, а голоса у оригинала и озвучки разные, по ним не сверить. "
                            "Программа попробовала и сам сэмпл, и фильм на полторы минуты вокруг него — не "
                            "вышло.\n\nВозьмите сэмпл в другом месте фильма: там, где кроме речи есть музыка, "
                            "шумы или эффекты.") from ex
                    raise
                delays, segs, good = hint
            with self.st_lock:
                self.st["delays"] = delays
            self.sync_stat_keep(sync_st)
            self.log("  Сдвиг (сэмплы 48 кГц):")
            for t, d, nwin in segs:
                self.log(f"    с {fmt_time(t)}: {d:+d}  ({d / 48:+.2f} мс), замеров: {nwin}")
            self.mark("offsets")
            self.q.put(("delays", delays))
        else:
            self.step("mix", "ok", "уже сделано")
        self.step("offsets", "ok", self.delays_text(self.st["delays"]))

        if not self.done("qa_refs", self.p("qa_ru.raw"), self.p("qa_en.raw")):
            self.qa_thread = threading.Thread(target=self._qa_refs, args=(R.child(), dur), daemon=True)
            self.qa_thread.start()

        out_a = self.p("film_ru" + ext)
        if self.st.get("out_a") and "encode_ch" in self.st["done"]:
            out_a, ftitle = self.st["out_a"], self.st.get("ftitle", ftitle)
            self.new_title = "Русский " + ftitle
        if self.done("encode_ch", out_a):
            self.step("replace", "ok", "уже сделано")
        else:
            self.step("replace", "run", "русский центр со сдвигом")
            ruc = self.p("ru_center.f32")
            gain_c, keep_c = self.voice_prep(None)
            self.dub_poor()
            ai_ok = ai_center = False
            audio = self.p("film.atmos.audio")
            if ai_req:
                atmos = self.p("film.atmos")
                if self.done("ch_master", atmos, audio):
                    self.step("decode", "ok", "уже сделано")
                else:
                    self.step("decode", "run", "каналы дорожки → мастер для ИИ")
                    self.ch_master(src, en["index"], names, atmos, audio, dur)
                    self.mark("ch_master")
                    self.step("decode", "ok", f"{len(names)} каналов, {fmt_size(os.path.getsize(audio))}")
                ai_ok, ai_center, _ = self.ai_stage(atmos, audio, gain_c, None, atmos_track=False)
            self.step("replace", "run", "русский центр со сдвигом")
            if not ai_center:
                self.dub_poor_unused()
                self.build_ru_center(ruc, dur, gain_c, keep_c)
            dn = None
            if codec in ("ac3", "eac3"):
                if en["codec"] in ("ac3", "eac3"):
                    head = self.p("en_head" + (".ac3" if en["codec"] == "ac3" else ".eac3"))
                    R.run([T["ffmpeg"], "-v", "error", "-y", "-i", src, "-map", f"0:{en['index']}", "-c", "copy",
                           "-t", "2", "-f", en["codec"], head], quiet=True)
                    dn = dialnorm_of(head)
                    try: os.remove(head)
                    except Exception: pass
                dn = dn or -31
                cparams = cparams + ["-dialnorm", str(dn)]
            jmap = "|".join(("1.0-FC" if nm == "FC" else f"0.{k}-{nm}") for k, nm in enumerate(names))
            self.step("replace", "run", f"кодирование в {ftitle}")
            self.log(f"  Формат результата: {ftitle}" + (f", уровень диалога {dn} dBFS (как в оригинале)" if dn else ""))
            if codec == "truehd_dme":
                if self.encode_thd_dme(src, en, layout, names, audio if ai_ok else None, ruc, ai_center, dur, out_a):
                    codec = None
                else:
                    codec, cparams, ext_, ftitle = out_format(en, no_dme=True)
                    self.new_title = "Русский " + ftitle
                    out_a = os.path.splitext(out_a)[0] + ext_
                    self.log(f"  Кодирование без DME: {ftitle}")
            trim = ",atrim=start_sample=256,asetpts=N/SR/TB" if codec in ("ac3", "eac3") else ""
            if codec == "truehd" and layout in ("5.1", "5.0", "4.0"):
                trim += {"5.1": ",channelmap=channel_layout=5.1(side)", "5.0": ",channelmap=channel_layout=5.0(side)",
                         "4.0": ""}[layout]
            if codec is None:
                pass
            elif ai_center:
                self.ffmpeg_progress([T["ffmpeg"], "-y", "-f", "caf", "-i", audio, "-filter_complex",
                                      f"[0:a]aformat=sample_fmts=fltp,channelmap=channel_layout={layout}{trim}[o]",
                                      "-map", "[o]"] + cparams + [out_a], dur, 0.0, 1.0)
            else:
                e_in = ["-f", "caf", "-i", audio] if ai_ok else ["-i", src]
                e_map = "[0:a]" if ai_ok else f"[0:{en['index']}]"
                self.ffmpeg_progress([T["ffmpeg"], "-y"] + e_in + ["-f", "f32le", "-ar", "48000", "-ac", "1", "-i", ruc,
                                      "-filter_complex",
                                      f"{e_map}aresample=48000,aformat=sample_fmts=fltp[e];"
                                      f"[1:a]aformat=sample_fmts=fltp:channel_layouts=mono[r];"
                                      f"[e][r]join=inputs=2:channel_layout={layout}:map={jmap}{trim}[o]",
                                      "-map", "[o]"] + cparams + [out_a], dur, 0.0, 1.0)
            for f_ in (ruc,) + ((audio, audio + ".undo") if (ai_req and c.get("cleanup")) else ()):
                try: os.remove(f_)
                except Exception: pass
            with self.st_lock:
                self.st["out_a"] = out_a; self.st["ftitle"] = ftitle
            self.mark("encode_ch")
            self.step("replace", "ok", f"{ftitle}, {fmt_size(os.path.getsize(out_a))}")
            if codec == "truehd" and T.get("truehdd"):
                try:
                    code, out = R.run([T["truehdd"], "verify", out_a], quiet=True)
                    m = re.search(r"Verdict\s+(.+)", out)
                    errs, fatal = re.search(r"Errors\s+(\d+)", out), re.search(r"Fatal\s+(\d+)", out)
                    ne, nf = int(errs.group(1)) if errs else 0, int(fatal.group(1)) if fatal else 0
                    self.log(f"  truehdd: {m.group(1).strip() if m else '?'}, ошибок {ne}, фатальных {nf}")
                    if ne or nf:
                        self.log("  ! В TrueHD от ffmpeg есть ошибки потока — возможны щелчки. Снимите галочку "
                                 "«…результат тоже TrueHD» (будет DD+) и нажмите «Начать заново».")
                except Cancelled:
                    raise
                except Exception as ex:
                    self.log(f"  ! truehdd не проверил TrueHD: {ex}")
        self.step("precheck", "skip", "проверка — сразу после кодирования")
        if not self.st.get("via_dme"):
            self.step("dme", "skip", f"не нужен — закодировано программой в {ftitle}")
        self.step("strip", "skip", "не нужна")
        self.step("atmoscheck", "skip", "дорожка без Atmos")

        if c.get("audio_only"):
            for k_ in ("qa", "mux", "check"):
                self.step(k_, "skip", "только звук")
            self.q.put(("finished", out_a, []))
            return

        if self.done("dmecheck"):
            self.step("qa", "ok", "уже сделано")
        else:
            self.channel_check(out_a, dur)

        out_mkv = c["out_mkv"]
        if self.done("mux", out_mkv):
            self.step("mux", "ok", "уже сделано")
        else:
            self.step("mux", "run")
            self.mux(out_a, out_mkv)
            self.mark("mux")
            self.step("mux", "ok", os.path.basename(out_mkv))
        self.step("check", "run")
        problems = self.check_mkv(out_mkv)
        if c["cleanup"]:
            self.cleanup()
            for name in ("film_ru" + ext,):
                f = self.p(name)
                if os.path.exists(f):
                    try: os.remove(f); self.log(f"  Удалён {name}")
                    except Exception: pass
        self.q.put(("finished", out_mkv, problems))

    def track_duration(self, path, idx):
        try:
            info = ffprobe_json(self.cfg["tools"]["ffprobe"], path)
            for s_ in info["streams"]:
                if s_["index"] == idx:
                    d = tag(s_, "DURATION", "DURATION-eng")
                    if d:
                        h_, m_, x_ = d.split(":")
                        return int(h_) * 3600 + int(m_) * 60 + float(x_)
                    return float(s_.get("duration") or info["format"].get("duration") or 0) or None
        except Exception:
            return None

    def map_delays_take(self, key):
        new = [[float(a), int(b)] for a, b in key.get("delays_x") or []]
        old = [[float(a), int(b)] for a, b in self.st["delays"]]
        if not new or new == old:
            return
        with self.st_lock:
            self.st["delays"] = new
            self.save_state()
        dv = max((abs(a[1] - b[1]) for a, b in zip(new, old)), default=0) / 48
        self.log("  Сдвиг озвучки берётся тот, с которым сделана разметка: " + self.delays_text(new) +
                 f" (новый замер отличается не больше чем на {dv:.1f} мс)")
        self.step("offsets", "ok", self.delays_text(new))
        self.q.put(("delays", new))

    def render_ver_check(self):
        st = self.st
        if not st.get("ai_pos") or "ai_clean" in st["done"] or st.get("ai_ver") == AI_RENDER_VER:
            return
        self.log("  Сборка по плану начата другой версией программы — мастер собирается заново с начала, чтобы начало и конец "
                 "фильма звучали одинаково. Разметка ИИ и план прежние")
        with self.st_lock:
            st["done"] = [k for k in st["done"] if k not in ("decode", "ch_master")]
            for k in ("ai_pos", "ai_ver"):
                st.pop(k, None)
            self.save_state()
        for n_ in ("film.atmos.audio", "film.atmos.audio.undo", "master_center.f32"):
            try: os.remove(self.p(n_))
            except Exception: pass

    def voice_offsets(self, enr, rur):
        try:
            vo, why = voice_only_dub(enr, rur)
        except Exception as ex:
            self.log(f"  ! Проверка «озвучка — только голос» не удалась: {ex}")
            return None
        with self.st_lock:
            self.st["ru_voice"] = bool(vo); self.save_state()
        if not vo:
            return None
        self.log(f"  Озвучка — только голос, без музыки и эффектов ({why})")
        self.log("  Сдвиг по общей музыке и эффектам не замерить — их в озвучке нет; принят сдвиг 0 мс (такие дорожки "
                 "делают ровно под фильм). Если голос не попадает в губы — дорожку нужно сдвинуть заранее")
        return [(0.0, 0)], [(0.0, 0, 0)], 0

    def voice_mode(self):
        c = self.cfg
        flag = os.path.join(c["work"], AI_VOICE_FLAG)
        if not self.st.get("ru_voice"):
            try: os.remove(flag)
            except Exception: pass
            return
        try:
            with open(flag, "w") as fh:
                fh.write("1")
        except Exception:
            pass
        if c.get("ai_center"):
            return
        if np is not None and any(bandit_ready(m) for m in BANDIT_MODELS):
            c["ai_center"], c["ai_echo"] = True, False
            self.log("  Озвучка — только голос: включается «Речь в центре и по бокам» — иначе центр был бы из одного "
                     "голоса, без музыки и эффектов оригинала")
            self.q.put(("steps_add", [("ai_map", None), ("ai_plan", None),
                                      ("ai_clean", "ИИ: сборка речи по плану (центр и бока)")]))
        else:
            self.log("  ! Озвучка — только голос, а модели ИИ не установлены: центр будет из одного голоса, без музыки "
                     "и эффектов оригинала. Поставьте ИИ («Инструменты» → «ИИ: Kim и BandIt») и начните заново")
            self.step("replace", "warn", "озвучка — только голос, нужен ИИ")

    def ru_quiet(self, a, b, d):
        c, T, R = self.cfg, self.cfg["tools"], self.runner
        src, idx, t = self.dub()
        nch = int(t.get("channels") or 0)
        try:
            names = layout_channels(T["ffmpeg"], t.get("layout"), nch)[1]
        except RuntimeError:
            names = [f"c{k}" for k in range(nch)]
        mix_ = "FC" if "FC" in names else "+".join(nm for nm in names if nm != "LFE")
        t0 = max(0.0, a - d / 48000 - 0.2)
        info = ffprobe_json(T["ffprobe"], src)
        st = lambda x: float(x.get("start_time") or 0)
        beg = st(next((x for x in info.get("streams") or [] if x.get("index") == idx), {})) - st(info.get("format") or {})
        raw = self.p("sync_quiet.f32")
        try:
            code, o = R.run([T["ffmpeg"], "-v", "error", "-y", "-ss", f"{t0 + beg:.3f}", "-i", src, "-t",
                             f"{b - a + 0.4:.3f}", "-map", f"0:{idx}", "-af",
                             f"pan=mono|c0={mix_},aresample={FS}", "-c:a", "pcm_f32le", "-f", "f32le", raw], quiet=True)
            x = np.fromfile(raw, "<f4").astype(np.float64)
        finally:
            try: os.remove(raw)
            except Exception: pass
        h, w = FS // 100, 30
        e = (x[: len(x) // h * h].reshape(-1, h) ** 2).mean(1)
        if code != 0 or len(e) <= w:
            raise RuntimeError("озвучка не прочиталась")
        m = np.convolve(e, np.ones(w) / w, "valid")
        return min(b, max(a, t0 + (int(np.argmin(m)) + w / 2) / 100 + d / 48000))

    def offsets_from_film(self, why):
        sf = self.cfg.get("sync_from")
        if not sf or not os.path.exists(sf.get("src", "")) or np is None:
            return None
        c, T, R = self.cfg, self.cfg["tools"], self.runner
        self.log("  Сэмпл тихий — сдвиг измеряется по фильму вокруг сэмпла")
        S0 = max(0.0, float(sf["a"]) - 60.0)
        W = float(sf["b"]) - float(sf["a"]) + 120.0
        outs = []
        for key in ("en", "ru"):
            path_ = sf.get(key + "_src") or sf["src"]
            info = ffprobe_json(T["ffprobe"], path_)
            s_ = next((x for x in info["streams"] if x.get("index") == sf[key]), None)
            if not s_:
                return None
            nch = int(s_.get("channels") or 0)
            try:
                _, names = layout_channels(T["ffmpeg"], s_.get("channel_layout"), nch)
            except Exception:
                return None
            keep = [nm for nm in names if nm not in ("FC", "LFE")] or names
            mix_ = "0.5*FL-0.5*FR" if key == "ru" and nch == 2 and "FC" not in names else "+".join(keep)
            out = self.p(f"sync_{key}.f32")
            code, o = R.run([T["ffmpeg"], "-v", "error", "-y", "-ss", f"{S0:.3f}", "-i", path_, "-t", f"{W:.3f}",
                             "-map", f"0:{sf[key]}", "-af", f"pan=mono|c0={mix_},aresample={FS}",
                             "-c:a", "pcm_f32le", "-f", "f32le", out], quiet=True)
            if code != 0:
                return None
            outs.append(out)
        try:
            delays, segs, good = measure_offsets(outs[0], outs[1], [], W, self.prog, R, self.log)
        except RuntimeError:
            return None
        finally:
            for f_ in outs:
                try: os.remove(f_)
                except Exception: pass
        mid = float(sf["a"]) - S0
        d_full = delays[0][1]
        for t_, d_ in delays:
            if t_ <= mid:
                d_full = d_
        p_en = track_start_offset(T["ffmpeg"], self.en_src(), c["en"]["index"], R) / 48000
        p_ru = track_start_offset(T["ffmpeg"], c["ru_src"], c["ru"]["index"], R) / 48000
        adj = 0.0
        if S0 <= 0.0:
            adj = (track_start_offset(T["ffmpeg"], sf["src"], sf["en"], R) -
                   track_start_offset(T["ffmpeg"], sf["src"], sf["ru"], R)) / 48000
        d_cut = int(round(d_full - (p_en - p_ru - adj) * 48000))
        self.log(f"  Сдвиг по фильму: {d_full / 48:+.1f} мс; для сэмпла (начало звука: оригинал {p_en * 1000:.0f} мс, "
                 f"озвучка {p_ru * 1000:.0f} мс): {d_cut / 48:+.1f} мс")
        return [(0.0, d_cut)], [(0.0, d_cut, 1)], 1

    def en_idx_for(self, path):
        return None if path.lower().endswith((".thd", ".mlp")) else self.cfg["en"]["index"]

    def voice_to_orig(self, lanes, act):
        try:
            with np.load(os.path.join(self.cfg["work"], "ai_map.npz")) as z:
                Es, Ds = np.array(z["Es"]).sum(0), np.array(z["Ds"]).sum(0)
        except Exception as ex:
            self.log(f"  ! Громкость речи под оригинал: разметка не прочитана — {ex}")
            return 0.0
        live = 10 ** -5.5 * AI_BLK
        sw = np.any(np.asarray(act) == AI_SWAP, 0)[:len(Es)]
        m = (Es > live) & (Ds > live) & sw
        if np.count_nonzero(m) < 6:
            return 0.0
        d = float(np.median(10 * np.log10(Es[m] / Ds[m])))
        add = round(max(-VOICE_ORIG_MAX, min(VOICE_ORIG_MAX, d + VOICE_ORIG_PLUS)) * 2) / 2
        self.log(f"  Громкость речи под оригинал: русская в озвучке {('тише' if d > 0 else 'громче')} английской на "
                 f"{abs(d):.1f} дБ (медиана {np.count_nonzero(m) / 2:.0f} с речи) → русская речь {add:+g} дБ"
                 + (f" (с запасом +{VOICE_ORIG_PLUS:g} дБ)" if VOICE_ORIG_PLUS else ""))
        return add

    def sync_stat_keep(self, sync_st):
        with self.st_lock:
            if sync_st.get("loud"):
                self.st["sync_stat"] = dict(sync_st)
            else:
                self.st.pop("sync_stat", None)

    def dub_poor(self):
        c = self.cfg
        if np is None or self.st.get("ru_voice"):
            return self.st.get("ru_poor")
        r = self.st.get("ru_poor")
        if not isinstance(r, dict):
            self.step("replace", "run", "качество озвучки")
            t0 = time.time()
            ru = c.get("ru") or {}
            nch = int(ru.get("channels") or 0)
            src_ = "стерео" if ru_is_stereo(ru) else "моно" if nch == 1 else None
            try:
                m = dub_poor_measure(c["tools"], (self.en_src(), self.en_idx_for(self.en_src())),
                                     (c["ru_src"], ru.get("index")), float(self.st.get("duration") or 0),
                                     self.runner, self.prog, speech=not src_)
            except Cancelled:
                raise
            except Exception as ex:
                self.log(f"  ! Качество озвучки не проверено: {ex}")
                return None
            sync = self.st.get("sync_stat")
            poor, why = dub_poor_decide(m, src_, sync, None if src_ else self.st.get("bal_ru"), ru.get("title") or "")
            r = dict(m, poor=poor, why=why, src=src_, sync=sync, sec_t=round(time.time() - t0, 1))
            with self.st_lock:
                self.st["ru_poor"] = r
                self.save_state()
        self.log("  " + dub_poor_text(r))
        self.dub_poor_ask(r)
        return r

    def dub_poor_ask(self, r):
        if not (isinstance(r, dict) and r.get("poor")) or not self.cfg.get("ai_center"):
            return
        names = {"go": "Продолжить — из озвучки только голос (ИИ), музыка и эффекты — оригинал",
                 "asis": "Брать озвучку как есть (как до 1.51.108: на время реплик — звук озвучки целиком)"}
        if r.get("user") in names:
            self.log("  Решение по озвучке (ответ был раньше): " + names[r["user"]])
            return
        ev, res = threading.Event(), {}
        self.q.put(("ask_btn", DUB_POOR_ASK_TITLE, dub_poor_warn(r), ev, res, "go", DUB_POOR_BTNS))
        while not ev.wait(0.3):
            self.runner.check()
        a = res.get("answer")
        if a not in ("go", "asis", "stop"):
            self.log("  Озвучка плохого качества: окна нет — как по умолчанию, из неё только голос (спросится в окне "
                     "программы)")
            return
        if a == "stop":
            self.log("  Озвучка плохого качества: пользователь остановил работу")
            raise StopByUser("Остановлено: озвучка плохого качества. Возьмите другую озвучку или нажмите «Продолжить» "
                             "— окно спросит снова")
        with self.st_lock:
            r["user"] = a
            if res.get("auto"):
                r["user_auto"] = True
            self.st["ru_poor"] = r
            self.save_state()
        self.log(("  ⏱ «" + DUB_POOR_ASK_TITLE + "»: ответа не было минуту — выбрано: " if res.get("auto") else
                  "  Решение по озвучке: ") + names[a])

    def dub_poor_unused(self):
        r = self.st.get("ru_poor")
        if isinstance(r, dict) and r.get("poor"):
            self.log("  ! Озвучка плохого качества, но центр собирается без ИИ — «только голос» к нему не применён: "
                     "русский центр — из озвучки целиком, с её фоном (как в 1.51.107)")

    def voice_prep(self, atmos):
        c, T, R = self.cfg, self.cfg["tools"], self.runner
        gain = voice_gain(c, "C")
        if np is None:
            return gain, []
        voice = bool(self.st.get("ru_voice"))
        if c.get("auto_level", False) or c.get("qa") or voice:
            need = [k for k in ("en", "ru") if self.st.get("bal_" + k) is None]
            if need:
                self.step("replace", "run", "сравнение громкости оригинала и озвучки")
                out = {}
                pk = "ru" if "ru" in need else "en"
                def one(key, src, idx, lbl, r_):
                    try:
                        out[key] = speech_balance(T, src, idx, r_, self.prog if key == pk else (lambda *a: None), lbl)
                    except Cancelled:
                        raise
                    except Exception as ex:
                        self.log(f"  ! Громкость речи{lbl} не измерена: {ex}. В этот раз громкость русской речи "
                                 "по этому замеру не выравнивается; замер не сохранён и будет сделан заново "
                                 "при следующем запуске этого этапа")
                jobs = {"en": ("Громкость оригинала", lambda: one("en", self.en_src(), self.en_idx_for(self.en_src()),
                                                                 " оригинала", R.child())),
                        "ru": ("Громкость озвучки", lambda: one("ru", *self.dub()[:2], " озвучки", R.child()))}
                run_parallel([jobs[k] for k in need], abort=R.kill)
                with self.st_lock:
                    for k in need:
                        if out.get(k) is not None:
                            self.st["bal_" + k] = out[k]
                        else:
                            self.st.pop("bal_" + k, None)
                    self.save_state()
            be, br = self.st.get("bal_en"), self.st.get("bal_ru")
            if be:
                self.log("  Оригинал: " + balance_text(be))
            if br:
                self.log("  Озвучка:  " + balance_text(br))
            if voice:
                if be and br and be.get("center") is not None and br.get("center") is not None:
                    d = max(-12.0, min(12.0, be["center"] - br["center"]))
                    gain += d
                    self.log(f"  Озвучка — только голос: русская речь {d:+.1f} дБ — по громкости английской речи "
                             "оригинала")
                else:
                    self.log("  ! Озвучка — только голос: громкость речи не сравнить — оставляю как в файле")
            elif c.get("auto_level", False) and be and br and be.get("oth") is not None and br.get("oth") is not None:
                d = max(-8.0, min(8.0, be["oth"] - br["oth"]))
                if abs(d) >= 1.0:
                    gain += d
                    self.log(f"  Выравнивание: музыка и эффекты в озвучке {'тише' if d > 0 else 'громче'} оригинала "
                             f"на {abs(d):.1f} дБ — русская речь {'поднята' if d > 0 else 'опущена'} на {abs(d):.1f} дБ, "
                             "чтобы встать в оригинал с тем же соотношением речь/фон, что было в озвучке")
                else:
                    self.log("  Громкость фона в оригинале и озвучке одинаковая — выравнивать не нужно")
        if voice_gain(c, "C"):
            self.log(f"  «Громкость речи…»: центр {voice_gain(c, 'C'):+.1f} дБ")
        be, br = self.st.get("bal_en"), self.st.get("bal_ru")
        if (not voice and be and br and be.get("med") is not None and br.get("med") is not None
                and be.get("oth") is not None and br.get("oth") is not None):
            pred = br["med"] + gain - (be["oth"] - br["oth"])
            self.log(f"  Прогноз: русская речь в результате будет громче фона на {pred:.1f} дБ "
                     f"(английская в оригинале — на {be['med']:.1f} дБ)")
            d2 = be["med"] - pred
            if abs(d2) >= 1.0:
                self.log(f"  (по замеру фона русская речь вышла бы на {abs(d2):.1f} дБ {'тише' if d2 > 0 else 'громче'} "
                         "к фону, чем английская в оригинале" +
                         (" — её громкость подгоняется под английскую по разметке ИИ, перед сборкой)" if c.get("ai_center")
                          else "; поправить — «Громкость речи»)"))
        if abs(gain) >= 0.05:
            self.log(f"  Итог: русский центр {gain:+.1f} дБ")
        keep = []
        return gain, keep

    def speech_check(self, path, idx, problems, notes):
        if np is None:
            return
        self.step("qa", "run", "громкость речи")
        try:
            nb = speech_balance(self.cfg["tools"], path, idx, self.runner, self.prog)
        except Cancelled:
            raise
        except Exception as ex:
            notes.append(f"громкость речи: не удалось проверить ({ex})")
            return
        ref = self.st.get("bal_en")
        notes.append("громкость речи — результат: " + balance_text(nb) +
                     (f"; оригинал: {balance_text(ref)}" if ref else ""))
        msg, add = speech_verdict(nb, ref)
        if msg and self.st.get("voice_declined"):
            notes.append("громкость речи: " + msg + " — оставлено по вашему выбору перед кодированием")
        elif msg:
            problems.append(msg + " (изменённая громкость применится при «Начать заново» / новом сэмпле)")

    def build_ru_center(self, out, dur, gain_db=0.0, keep=None):
        c, T = self.cfg, self.cfg["tools"]
        raw = self.p("ru_c48.f32")
        self.ffmpeg_progress([T["ffmpeg"], "-y", "-i", self.dub()[0], "-map", f"0:{self.dub()[1]}",
                              "-af", "pan=mono|c0=FC,aresample=48000", "-c:a", "pcm_f32le", "-f", "f32le", raw],
                             dur, 0.0, 0.4 if keep else 0.5)
        ru = np.memmap(raw, dtype="<f4", mode="r") if os.path.getsize(raw) else np.zeros(1, "<f4")
        g_lin = 10 ** ((gain_db or 0) / 20)
        en, kstarts, kept = None, [], 0.0
        if keep:
            raw_en = self.p("en_c48.f32")
            self.ffmpeg_progress([T["ffmpeg"], "-y", "-i", self.en_src(), "-map", f"0:{c['en']['index']}",
                                  "-af", "pan=mono|c0=FC,aresample=48000", "-c:a", "pcm_f32le", "-f", "f32le",
                                  raw_en], dur, 0.4, 0.2)
            en = np.memmap(raw_en, dtype="<f4", mode="r") if os.path.getsize(raw_en) else None
            kstarts = [a for a, b in keep]
        total = int((dur + 2) * 48000)
        bounds = [(int(round(t * 48000)), int(d)) for t, d in self.st["delays"]] or [(0, 0)]
        CH = 48000 * 30
        with open(out, "wb") as fo:
            pos = 0
            while pos < total:
                self.runner.check()
                n = min(CH, total - pos)
                seg_d = bounds[0][1]
                for b, d in bounds:
                    if b <= pos:
                        seg_d = d
                nxt = min([b for b, d in bounds if b > pos] or [total])
                n = min(n, nxt - pos)
                a, z = pos - seg_d, pos - seg_d + n
                buf = np.zeros(n, "<f4")
                lo, hi = max(a, 0), min(z, len(ru))
                if hi > lo:
                    buf[lo - a:hi - a] = ru[lo:hi]
                if g_lin != 1.0:
                    buf = buf * np.float32(g_lin)
                if en is not None:
                    wk = keep_weights(keep, kstarts, pos, pos + n)
                    if wk.any():
                        e_ = np.zeros(n, "<f4")
                        hi_ = min(pos + n, len(en))
                        if hi_ > pos:
                            e_[:hi_ - pos] = en[pos:hi_]
                        buf = (e_ * wk + buf * (1 - wk)).astype("<f4")
                        kept += float(wk.sum()) / 48000
                fo.write(np.asarray(buf, "<f4").tobytes())
                pos += n
                self.prog((0.6 if keep else 0.5) + (0.4 if keep else 0.5) * pos / total,
                          f"русский центр {fmt_time(pos / 48000)}")
        del ru
        if en is not None:
            del en
            try: os.remove(self.p("en_c48.f32"))
            except Exception: pass
        if kept:
            self.log(f"  В центре оставлен звук оригинала (речи нет): {kept:.1f} с")
        try: os.remove(raw)
        except Exception: pass

    def channel_check(self, out_a, dur):
        c = self.cfg
        self.step("qa", "run", "длина и громкость")
        problems, notes = [], []
        d_new = self.track_duration(out_a, 0)
        if d_new and dur:
            notes.append(f"длина {fmt_time(d_new)}, у оригинала {fmt_time(dur)}")
            if abs(d_new - dur) > 0.2:
                problems.append(f"длина новой дорожки отличается от оригинала на {abs(d_new - dur):.2f} с")
        en_src = self.en_src()
        self.compare_levels((en_src, c["en"]["index"]), (out_a, None), dur, problems, notes)
        if c["qa"]:
            self.step("qa", "run", "русская речь в центре")
            if self.qa_thread:
                self.qa_thread.join()
            pr, nt = self.qa(out_a)
            problems += pr; notes += nt
            self.speech_check(out_a, None, problems, notes)
        for n_ in notes:
            self.log("  " + n_)
        for p_ in problems:
            self.log("  ⚠ " + p_)
        if problems:
            self.step("qa", "warn", problems[0][:80])
            if not self.ask("Новая дорожка с замечаниями",
                            "Проверка закодированной дорожки нашла:\n\n• " + "\n• ".join(problems) +
                            "\n\nСобрать MKV всё равно?"):
                raise StopByUser("остановлено после проверки новой дорожки")
        else:
            self.step("qa", "ok", "длина, громкость и речь в порядке")
        self.mark("dmecheck")

    def dom_refind(self, atmos, lanes, collect=None):
        c = self.cfg
        mp_ = os.path.join(c["work"], "ai_map.npz")
        try:
            with np.load(mp_) as z:
                E, Es, D, Ds = (np.array(z[k]) for k in ("E", "Es", "D", "Ds"))
        except Exception as ex:
            self.log(f"  ! Повторный поиск речи: карта разметки не прочитана — {ex}")
            return
        B = AI_BLK
        live = 10 ** -5.5 * B
        nb = E.shape[1]
        jc = lanes.index("C") if "C" in lanes else None
        ru_c = (Ds[jc] > live) & (Ds[jc] > D[jc] * 10 ** -2.5) if jc is not None else np.zeros(nb, bool)
        dom = {}
        for j, g in enumerate(lanes):
            if g == "C":
                continue
            ru_ = ((Ds[j] > live) & (Ds[j] > D[j] * 10 ** -2.5)) | ru_c
            m_ = (Es[j] > live) & (Es[j] > E[j] * 10 ** -0.6) & ru_
            if m_.any():
                dom[g] = m_
        if not dom:
            with self.st_lock:
                self.st["dom_refind_ok"] = True; self.save_state()
            return
        anym = np.zeros(nb, bool)
        for m_ in dom.values():
            anym |= m_
        segs, i, n_long = [], 0, 0
        while i < nb:
            if not anym[i]:
                i += 1; continue
            k = i
            while k < nb and (anym[k] or (k + 2 < nb and anym[k + 1:k + 3].any())):
                k += 1
            a, b = max(0.0, i * 0.5 - 0.5), min(nb * 0.5, k * 0.5 + 0.5)
            if b - a > AI_DOM_MAX + 1.0:
                n_long += 1
            elif b - a >= 1.0:
                segs.append((a, b))
            i = k
        if n_long:
            self.log(f"  Повторный поиск речи: длинные места (> {AI_DOM_MAX:g} с) пропущены — {n_long}; обычно там "
                     "тихая музыка, а не голос")
        if not segs:
            with self.st_lock:
                self.st["dom_refind_ok"] = True; self.save_state()
            return
        tot = sum(b - a for a, b in segs)
        self.step("ai_plan", "run", f"Повторный поиск речи: голос занимает почти весь звук канала ({len(segs)})")
        self.log(f"  Голос вне центра занимает почти весь звук канала ({len(segs)} мест, {tot:.0f} с): повторный "
                 "поиск речи в остатке")
        n_ok = n_err = 0
        jobs = [([g for g, m_ in dom.items() if m_[int(a * 2):int(np.ceil(b * 2))].any()], a, b) for a, b in segs]
        if collect is not None:
            collect.extend(jobs)
            return
        try:
            res = ai_refind_multi(atmos, c["tools"], c["work"], lanes, jobs, self.log, self.prog, R=self.runner,
                                  min_db=AI_AUTO_MIN_DB)
        except Cancelled:
            raise
        except Exception as ex:
            n_err = len(segs)
            self.log(f"    не удалось — {ex}")
            res = []
        for (gl, a, b), r in zip(jobs, res):
            got = [f"{g} {r[g]:+.0f} дБ" for g in gl if r.get(g) is not None and r[g] >= AI_AUTO_MIN_DB]
            if got:
                n_ok += 1
            self.log(f"    {fmt_time(a)[:-3]} – {fmt_time(b)[:-3]} ({', '.join(gl)}): " +
                     ("найдена ещё речь — " + ", ".join(got) if got else f"больше речи не найдено (громче {AI_AUTO_MIN_DB:g} дБ)"))
        if n_err < len(segs):
            with self.st_lock:
                self.st["dom_refind_ok"] = True; self.save_state()
        self.log(f"  Повторный поиск: речь добавлена в {n_ok} из {len(segs)} мест" + (f", не удалось — {n_err}" if n_err else ""))
        self.prog(1.0, "Повторный поиск речи — готово")

    def risk_refind(self, atmos, lanes, collect=None):
        c = self.cfg
        mp_ = os.path.join(c["work"], "ai_map.npz")
        try:
            rk, rj = ai_risk_map(mp_, lanes)
        except Exception as ex:
            self.log(f"  ! Голос в громком звуке: карта не прочитана — {ex}")
            return
        segs, i, nb = [], 0, len(rk)
        while i < nb:
            if rk[i] <= AI_RISK_DB:
                i += 1; continue
            k = i
            while k < nb and (rk[k] > AI_RISK_DB or (k + 1 < nb and rk[k + 1] > AI_RISK_DB)):
                k += 1
            if k - i >= 2:
                a = max(0.0, i * 0.5 - 0.25)
                while a < k * 0.5:
                    b = min(k * 0.5 + 0.25, a + AI_REFIND_MAX)
                    g = lanes[int(np.bincount(rj[int(a * 2):max(int(a * 2) + 1, int(b * 2))]).argmax())]
                    segs.append(([g] if g == "C" else ["C", g], a, b))
                    a = b
            i = k
        if collect is not None:
            collect.extend(segs)
            return
        if not segs:
            with self.st_lock:
                self.st["risk_refind_ok"] = True; self.save_state()
            return
        tot = sum(b - a for _, a, b in segs)
        ms_ = [BANDIT_MODELS[m]["title"].split(" — ")[0] for m in dict.fromkeys((AI_MAP_MODEL,) + AI_REFIND_MODELS)
               if bandit_ready(m)]
        self.step("ai_plan", "run", f"Повторный поиск речи: голос под громким звуком ({len(segs)})")
        self.log(f"  Голос под громким звуком ({len(segs)} мест, {tot:.0f} с): повторный поиск речи в остатке — "
                 + ", затем ".join(ms_))
        try:
            res = ai_refind_multi(atmos, c["tools"], c["work"], lanes, segs, self.log, self.prog, R=self.runner,
                                  min_db=AI_AUTO_MIN_DB)
        except Cancelled:
            raise
        except Exception as ex:
            self.log(f"    не удалось — {ex}")
            return
        n_ok = 0
        for (gl, a, b), r in zip(segs, res):
            got = [f"{g} {r[g]:+.0f} дБ" for g in gl if r.get(g) is not None and r[g] >= AI_AUTO_MIN_DB]
            if got:
                n_ok += 1
                self.log(f"    {fmt_time(a)[:-3]} – {fmt_time(b)[:-3]}: найдена ещё речь — " + ", ".join(got))
        with self.st_lock:
            self.st["risk_refind_ok"] = True; self.save_state()
        self.log(f"  Голос под громким звуком: речь добавлена в {n_ok} из {len(segs)} мест")
        self.prog(1.0, "Повторный поиск речи — готово")

    def ai_full(self, atmos, lanes):
        c = self.cfg
        mc_ = ai_models_cfg()
        if not mc_["full"]:
            if not self.st.get("ai_full_skip_logged"):
                self.log("  Дополнительные проходы моделей ИИ по фильму не выбраны («Модели ИИ»)")
                with self.st_lock:
                    self.st["ai_full_skip_logged"] = True; self.save_state()
            return False
        need_ = set(mc_["full"])
        for m in sorted(need_):
            if not bandit_ready(m) and bandit_python() and not BANDIT_MODELS.get(m, {}).get("custom") and \
                    not bandit_imports_bad(m):
                try:
                    self.log(f"  Устанавливаю модель {BANDIT_MODELS[m]['title']} …")
                    bandit_install(m, lambda f, t="": self.prog(f, t), self.log, self.runner)
                except Cancelled:
                    raise
                except Exception as ex:
                    self.log(f"  ! Модель {BANDIT_MODELS[m]['title']} не установилась: {ex}")
        ok = True
        mapm = self.st.get("ai_model_used") or AI_MAP_MODEL
        for m in AI_FULL_MODELS:
            if m == mapm:
                continue
            if not bandit_ready(m):
                ok = False
                continue
            if self.st.get(f"ai_full_{m}") and os.path.isfile(os.path.join(c["work"], "ai_stems", f"_full_{m}.json")):
                continue
            t_ = time.time()
            nm = BANDIT_MODELS[m]["title"].split(" — ")[0]
            self.step("ai_plan", "run", f"{nm}: проход по всему фильму")
            self.log(f"  {nm}: проход по всему фильму — поиск английской речи, которую не нашла основная модель")
            try:
                db, gst = ai_map_full(atmos, m, c["tools"], c["work"], lanes, self.runner, self.log, self.prog)
            except Cancelled:
                raise
            except Exception as ex:
                self.log(f"  ! {nm}: полный проход не вышел — {ex}")
                ok = False
                continue
            with self.st_lock:
                self.st[f"ai_full_{m}"] = True; self.save_state()
            self.log(f"  {nm}: готово, {fmt_dur_short(time.time() - t_)}" +
                     (f"; добавлено речи {db:+.0f} дБ к звуку" if db is not None else "; больше речи не найдено"))
            if ai_gate_text(gst):
                self.log(f"    проверка найденного {nm} (по местам и центральным объектам вместе): "
                         + ai_gate_text(gst))
        return ok

    def ru_agree(self, atmos, lanes, pans):
        c = self.cfg
        m = ai_models_cfg()["ru2"]
        if not m:
            return
        if self.st.get(f"ru2_{m}_ok") and os.path.isfile(os.path.join(c["work"], "ai_stems", f"_ru2_{m}.json")):
            return
        nm = BANDIT_MODELS[m]["title"].split(" — ")[0]
        if not bandit_ready(m) and bandit_python() and not BANDIT_MODELS[m].get("custom") and not bandit_imports_bad(m):
            try:
                self.log(f"  Устанавливаю модель {BANDIT_MODELS[m]['title']} …")
                bandit_install(m, lambda f, t="": self.prog(f, t), self.log, self.runner)
            except Cancelled:
                raise
            except Exception as ex:
                self.log(f"  ! Модель {BANDIT_MODELS[m]['title']} не установилась: {ex}")
        if not bandit_ready(m):
            self.log(f"  ! Русская речь двумя моделями: модель {nm} не установлена — пропущено")
            return
        t_ = time.time()
        self.step("ai_plan", "run", f"{nm}: русская речь второй моделью")
        self.log(f"  {nm}: русская речь озвучки — голосом остаётся то, что слышат обе модели")
        try:
            db_ = ai_map_ru2(atmos, c["tools"], *self.dub()[:2], pans, self.st["delays"], c["work"],
                             lanes, self.runner, self.log, self.prog, m)
        except Cancelled:
            raise
        except Exception as ex:
            self.log(f"  ! {nm}: русская речь второй моделью не получилась — {ex}")
            return
        with self.st_lock:
            self.st[f"ru2_{m}_ok"] = True; self.save_state()
        self.log(f"  {nm}: готово, {fmt_dur_short(time.time() - t_)}" +
                 (f"; русская речь {db_:+.1f} дБ (ушло то, что слышала только одна модель)" if db_ is not None else ""))

    def kim_check(self, atmos, lanes):
        c = self.cfg
        mp = os.path.join(c["work"], "ai_map.npz")
        mapm = self.st.get("ai_model_used") or AI_MAP_MODEL

        def done_():
            with self.st_lock:
                self.st["kim_check_ok"] = True; self.save_state()
        if mapm != "kim" or not bandit_ready("v2"):
            done_(); return
        try:
            sus = ai_kim_suspects(mp, lanes)
        except Exception as ex:
            self.log(f"  ! Проверка Kim не удалась: {ex}")
            done_(); return
        if not sus:
            self.log("  Проверка Kim: везде, где Kim слышит английскую речь, в озвучке рядом есть русская — "
                     "проверять нечего")
            done_(); return
        tot = sum(b - a for _, a, b in sus)
        nm_ = lambda g: {"C": "центр"}.get(g, g)
        self.step("ai_plan", "run", f"проверка Kim: {len(sus)} мест")
        self.log(f"  Проверка Kim: {len(sus)} мест ({tot:.0f} с), где Kim слышит английскую речь, а в озвучке рядом "
                 "русской речи нет — BandIt v2 слушает тот же звук оригинала, речь ли это")
        t_ = time.time()
        try:
            res = ai_kim_verify(atmos, c["tools"], c["work"], lanes, sus, "v2", R=self.runner, log=self.log,
                                prog=self.prog)
        except Cancelled:
            raise
        except Exception as ex:
            self.log(f"    не удалось — {ex}")
            return
        edits = ai_edits_load(c["work"])
        n_no, t_no = 0, 0.0
        for (g, a, b), db in zip(sus, res):
            if db is None or db >= AI_KIM_CHECK_DB:
                continue
            n_no += 1; t_no += b - a
            e_ = {"lane": g, "t0": round(a, 2), "t1": round(b, 2), "a": 0, "auto": "kim"}
            if e_ not in edits:
                edits.append(e_)
            self.log(f"    {fmt_time(a)[:-3]} – {fmt_time(b)[:-3]} {nm_(g)}: BandIt v2 речи почти не слышит "
                     f"({db:+.0f} дБ к Kim) — оригинал (похоже на пение / музыку)")
        ai_edits_save(c["work"], edits)
        done_()
        self.log(f"  Проверка Kim: не подтвердилось {n_no} из {len(sus)} мест ({t_no:.0f} с) — там оригинал; "
                 f"{fmt_dur_short(time.time() - t_)}")
        self.prog(1.0, "Проверка Kim — готово")

    def extra_refind(self, atmos, lanes):
        c = self.cfg
        spots_ = ai_models_cfg()["spots"]
        if not spots_:
            self.log("  Повторный поиск речи в трудных местах не выбран («Модели ИИ»)")
            with self.st_lock:
                self.st.update(dom_refind_ok=True, risk_refind_ok=True); self.save_state()
            return
        self.log("  Трудные места включены в «Модели ИИ» — проба: может добавить лишнюю замену; долго")
        jobs = []
        if not self.st.get("dom_refind_ok") and len(lanes) > 1:
            self.dom_refind(atmos, lanes, collect=jobs)
        if not self.st.get("risk_refind_ok"):
            self.risk_refind(atmos, lanes, collect=jobs)
        jobs = sorted(((list(gl), float(a), float(b)) for gl, a, b in jobs if gl), key=lambda j_: j_[1])
        merged = []
        for gl, a, b in jobs:
            if merged and a <= merged[-1][2] and max(b, merged[-1][2]) - merged[-1][1] <= AI_REFIND_MAX:
                merged[-1][2] = max(merged[-1][2], b)
                merged[-1][0] = list(dict.fromkeys(merged[-1][0] + gl))
            else:
                merged.append([gl, a, b])
        done_ = lambda: (self.st.update(dom_refind_ok=True, risk_refind_ok=True), self.save_state())
        if not merged:
            with self.st_lock:
                done_()
            return
        for m in spots_:
            if not bandit_ready(m) and bandit_python() and not BANDIT_MODELS[m].get("custom") and \
                    not bandit_imports_bad(m):
                try:
                    self.log(f"  Устанавливаю модель {BANDIT_MODELS[m]['title']} …")
                    bandit_install(m, lambda f, t="": self.prog(f, t), self.log, self.runner)
                except Cancelled:
                    raise
                except Exception as ex:
                    self.log(f"  ! Модель {BANDIT_MODELS[m]['title']} не установилась: {ex}")
        models = [m for m in spots_ if bandit_ready(m)]
        if not models:
            self.log("  ! Ни одна из моделей для трудных мест не установлена — повторный поиск пропущен")
            with self.st_lock:
                done_()
            return
        tot = sum(b - a for _, a, b in merged)
        self.step("ai_plan", "run", f"Трудные места: повторный поиск речи ({len(merged)})")
        self.log(f"  Трудные места — {len(merged)} ({tot:.0f} с; голос под громким звуком или голос занимает почти "
                 "весь звук места): повторный поиск речи в остатке — "
                 + ", затем ".join(BANDIT_MODELS[m]["title"].split(" — ")[0] for m in models))
        try:
            res = ai_refind_multi(atmos, c["tools"], c["work"], lanes, [tuple(m_) for m_ in merged], self.log,
                                  self.prog, R=self.runner, min_db=AI_AUTO_MIN_DB, models=models)
        except Cancelled:
            raise
        except Exception as ex:
            self.log(f"    не удалось — {ex}")
            return
        n_ok = 0
        gall = {}
        for (gl, a, b), r in zip(merged, res):
            _gate_add(gall, r.get("_gate") or {})
            got = [f"{g} {r[g]:+.0f} дБ" for g in gl if r.get(g) is not None and r[g] >= AI_AUTO_MIN_DB]
            if got:
                n_ok += 1
                self.log(f"    {fmt_time(a)[:-3]} – {fmt_time(b)[:-3]}: найдена ещё речь — " + ", ".join(got))
        if ai_gate_text(gall):
            self.log("    проверка найденного: " + ai_gate_text(gall))
        with self.st_lock:
            done_()
        self.log(f"  Трудные места: речь добавлена в {n_ok} из {len(merged)}")
        self.prog(1.0, "Повторный поиск речи — готово")

    def auto_refind(self, atmos, lanes, times):
        c = self.cfg
        segs = []
        for t in sorted(times):
            a, b = max(0.0, t - 0.5), t + 5.5
            if segs and a <= segs[-1][1] and b - segs[-1][0] <= AI_REFIND_MAX:
                segs[-1][1] = max(segs[-1][1], b)
            else:
                segs.append([a, b])
        self.step("ai_plan", "run", f"Повторный поиск речи в местах, отмеченных проверкой ({len(segs)})")
        self.log(f"  Повторный поиск английской речи центра там, где её услышала проверка ({len(segs)} мест):")
        edits = ai_edits_load(c["work"])
        n_ok = 0
        try:
            res = ai_refind_multi(atmos, c["tools"], c["work"], lanes, [(["C"], a, b) for a, b in segs],
                                  self.log, self.prog, R=self.runner, min_db=AI_AUTO_MIN_DB)
        except Cancelled:
            raise
        except Exception as ex:
            self.log(f"    не удалось — {ex}")
            res = []
        for (a, b), r in zip(segs, res):
            v = r.get("C")
            if v is not None and v >= AI_AUTO_MIN_DB:
                n_ok += 1
                edits.append({"lane": "C", "t0": round(a, 2), "t1": round(b, 2), "a": 1})
                self.log(f"    {fmt_time(a)[:-3]} – {fmt_time(b)[:-3]}: найдена ещё речь ({v:+.0f} дБ к звуку центра)")
            else:
                self.log(f"    {fmt_time(a)[:-3]} – {fmt_time(b)[:-3]}: речи не нашёл")
        ai_edits_save(c["work"], edits)
        with self.st_lock:
            self.st.pop("auto_refind", None); self.save_state()
        self.log(f"  Повторный поиск: речь найдена в {n_ok} из {len(segs)} мест")
        self.prog(1.0, "Повторный поиск речи — готово")

    def need_71(self):
        if os.path.isfile(os.path.join(self.cfg["work"], "ai_stems", AI_71_MARK)):
            return True
        n_ = self.st.get("need_71")
        return bool(n_) if n_ is not None else not self.st.get("dom_refind_ok")

    def colab_flags(self):
        fp = os.path.join(self.cfg["work"], COLAB_FLAGS)
        if not os.path.isfile(fp):
            return
        try:
            info = json.load(open(fp, encoding="utf-8"))
            with self.st_lock:
                self.st.update({k: v for k, v in (info.get("flags") or {}).items()
                                if k in COLAB_FLAG_KEYS or k.startswith(COLAB_FLAG_PREFIX)})
                self.save_state()
            os.replace(fp, fp + ".used")
            place_ = info.get("place") or ("Modal" if "×" in str(info.get("gpu") or "") else "Google Colab")
            self.log(f"  Разметка ИИ посчитана: {place_} ({info.get('gpu') or 'видеокарта'}, "
                     f"{fmt_dur_short(info.get('secs') or 0)}) — здесь Kim её не повторяет")
        except Exception as ex:
            self.log(f"  ! Отметки этапов из облака не прочитались ({ex}) — этапы ИИ после разметки пройдут здесь")

    def ask(self, title, text, default=True):
        ev, res = threading.Event(), {}
        self.q.put(("ask", title, text, ev, res, default))
        while not ev.wait(0.3):
            self.runner.check()
        if res.get("auto"):
            self.log(f"  ⏱ «{title}»: ответа не было минуту — выбрано «{'Да' if res.get('answer') else 'Нет'}»")
        return res.get("answer", default)

    def precheck(self, ru_atmos, ru_audio, mc):
        self.step("precheck", "run")
        problems, notes = [], []
        try:
            text, an, mn, ids, beds = parse_atmos(ru_atmos)
            off, size, nch = caf_data(ru_audio)
            frames = size // (nch * 3)
            if os.path.basename(an) != "film_ru.atmos.audio":
                problems.append("заголовок мастера ссылается не на тот аудиофайл")
            if not os.path.exists(os.path.join(self.cfg["work"], mn)):
                problems.append("нет файла метаданных мастера")
            dur = self.st["duration"]
            if abs(frames / 48000 - dur) > 1.0:
                problems.append(f"длина мастера {fmt_time(frames / 48000)}, а у оригинала {fmt_time(dur)}")
            notes.append(f"мастер: {nch} каналов, {fmt_time(frames / 48000)}")
        except Exception as ex:
            problems.append(f"мастер не читается: {ex}")
        if not self.done("master_center", mc):
            self.prog(None, "центр мастера")
            build_en_mix(ru_atmos, mc, lambda f, t: self.prog(f, t), self.runner, center=True)
            self.mark("master_center")
        if self.qa_thread:
            self.prog(None, "ожидание образцов для сравнения")
            self.qa_thread.join()
        if self.qa_err:
            problems.append("не удалось подготовить образцы для сравнения: " + self.qa_err[:200])
        elif self.done("qa_refs", self.p("qa_ru.raw"), self.p("qa_en.raw")):
            rows = qa_compare(f32(mc), pcm16(self.p("qa_ru.raw")), pcm16(self.p("qa_en.raw")),
                              self.st["delays"], self.prog, self.runner)
            rows, n_ns = qa_rows_ai(rows, self.cfg["work"], getattr(self, "ai_lanes", None) or ["C"]) \
                if (self.cfg.get("ai_center") or self.cfg.get("ai_echo")) else (rows, 0)
            if n_ns:
                notes.append(f"окон без речи по разметке ИИ (ни английской в оригинале, ни русской в озвучке): {n_ns} — "
                             "не считаются (там озвучка лишь сведена иначе)")
            sm = summarize_qa(rows)
            if not sm:
                notes.append("мест с речью для сравнения не нашлось")
            else:
                notes.append(f"окон с речью {sm['n']}: центр похож на русский {sm['ru']:.2f}" +
                             (f", расхождение по времени {sm['sync_ms']:.2f} мс" if sm["sync_ms"] is not None else ""))
                if sm["ru"] < 0.9:
                    problems.append(f"в центре мастера русская речь узнаётся слабо ({sm['ru']:.2f})")
                if sm["sync_ms"] is not None and sm["sync_ms"] > 2:
                    problems.append(f"русская речь сдвинута на {sm['sync_ms']:.1f} мс")
                if sm["vs_orig_ms"] is not None:
                    notes.append(f"фон русской дорожки относительно оригинала: {sm['vs_orig_ms']:+.1f} мс "
                                 f"(по {sm['n_me']} местам без речи)")
                    if abs(sm["vs_orig_ms"]) > 15:
                        problems.append(f"русская дорожка сдвинута относительно оригинала на "
                                        f"{sm['vs_orig_ms']:+.0f} мс — замер синхронности мог ошибиться")
                else:
                    notes.append("мест без речи для независимой сверки синхронности мало")
                with self.st_lock:
                    self.st["precheck"] = {k: v for k, v in sm.items() if k != "sus"}
        res = self.st.get("replace") or {}
        if res.get("clipped", 0) > 48000 * 0.01:
            problems.append(f"в русской дорожке {res['clipped']} перегруженных сэмплов")
        elif res.get("clipped", 0) > 0:
            notes.append(f"перегруженных сэмплов в мастере: {res['clipped']} (сам оригинал на 0 дБFS или правки руками)")
        long_none = [r for r in res.get("none_ranges", []) if r[1] - r[0] > 10]
        if long_none:
            notes.append("долгие места без центрального объекта (там остался оригинал): " +
                         ", ".join(f"{fmt_time(a)}–{fmt_time(b)}" for a, b in long_none[:5]))
        for n_ in notes:
            self.log("  " + n_)
        for p_ in problems:
            self.log("  ⚠ " + p_)
        if problems:
            self.step("precheck", "warn", problems[0])
            go = self.ask("Проверка мастера нашла проблемы",
                          "До кодирования в Dolby Media Encoder проверка нашла:\n\n• " + "\n• ".join(problems) +
                          "\n\nПодробности — в журнале.\n\nВсё равно перейти к кодированию?")
            if not go:
                raise RuntimeError("Остановлено после проверки мастера. Подробности — в журнале.")
        else:
            self.step("precheck", "ok", "русская речь на месте, синхронно")
        self.mark("precheck")

    def source_check(self, dur_en):
        c, T = self.cfg, self.cfg["tools"]
        self.step("srccheck", "run", "русская дорожка")
        problems = []
        last = {"t": 0.0}
        def on_line(line):
            m = re.match(r"out_time_us=(\d+)", line)
            if m:
                last["t"] = int(m.group(1)) / 1e6
                if dur_en:
                    self.prog(min(last["t"] / dur_en, 1.0), f"русская дорожка {fmt_time(last['t'])}")
        code, out = self.runner.run(
            [T["ffmpeg"], "-hide_banner", "-loglevel", "level+info", "-nostats", "-progress", "pipe:1",
             "-i", c["ru_src"], "-map", f"0:{c['ru']['index']}",
             "-af", f"pan=mono|c0={'0.5*FL+0.5*FR' if ru_is_stereo(c['ru']) else 'FC'},volumedetect", "-f", "null",
             "-"], on_line=on_line, quiet=True)
        errs = [l for l in out.splitlines() if "[error]" in l or "[fatal]" in l]
        ns = re.search(r"n_samples:\s*(\d+)", out)
        mv = re.search(r"mean_volume:\s*(-?[\d.]+|-inf)", out)
        if code != 0 and not ns:
            raise RuntimeError("ffmpeg не смог прочитать русскую дорожку:\n" + "\n".join(out.splitlines()[-15:]))
        ru_len = last["t"]
        self.log(f"  Русская дорожка: длина {fmt_time(ru_len)}, ошибок декодера {len(errs)}"
                 + (f", громкость центра {mv.group(1)} дБ" if mv else ""))
        if errs:
            self.log("    " + "\n    ".join(errs[:5]))
            problems.append(f"в русской дорожке {len(errs)} ошибок декодирования (битые кадры — будут щелчки/пропуски)")
        if mv and (mv.group(1) == "-inf" or float(mv.group(1)) < -60):
            problems.append("центральный канал русской дорожки почти пустой — речь, похоже, не в центре "
                            "(не та дорожка или нестандартная раскладка)")
        if dur_en and ru_len and abs(ru_len - dur_en) > 5:
            problems.append(f"русская дорожка {fmt_time(ru_len)}, а оригинал {fmt_time(dur_en)} — "
                            f"разница {abs(ru_len - dur_en):.0f} с (другая версия фильма или другая частота кадров?)")
        holes = self._holes_check()
        if holes:
            problems.append("в звуке пропуски — похоже, файл повреждён (часть данных не скачалась или испорчена):\n    "
                            + "\n    ".join(holes) + "\n  На каждом пропуске дорожки теряют разное, дубляж и оригинал "
                            "разъезжаются — звук будет двоиться, русская речь уйдёт с губ. Перекачайте файл "
                            "(«Фрагмент из торрента» — скачайте часть заново)")
        if problems:
            self.step("srccheck", "warn", "есть замечания")
            self.warn_mark("srccheck", True)
            for pr in problems:
                self.log("  ! " + pr)
            if not self.ask("Проблема с исходными дорожками",
                            "До разложения Atmos найдено:\n\n• " + "\n• ".join(problems) +
                            "\n\nПродолжить всё равно?", default=not holes):
                raise StopByUser("остановлено после проверки исходных дорожек")
        else:
            self.step("srccheck", "ok", f"русская {fmt_time(ru_len)}, без ошибок")
            self.warn_mark("srccheck", False)
        self.mark("srccheck")

    HOLES_MAX_SIZE = 40 * 2 ** 30

    def _holes_check(self):
        c, T = self.cfg, self.cfg["tools"]
        if not T.get("ffprobe"):
            return []
        want = {}
        for nm, path, idx in (("английская", self.en_src(), c["en"]["index"]), ("русская", c["ru_src"], c["ru"]["index"])):
            want.setdefault(path, {})[idx] = nm
        lines = []
        for path, names in want.items():
            try:
                if os.path.getsize(path) > self.HOLES_MAX_SIZE:
                    continue
                self.step("srccheck", "run", "пропуски в звуке")
                h = audio_holes(T["ffprobe"], path, set(names))
            except Exception as ex:
                self.log(f"  ! Пропуски в звуке не проверены ({ex})")
                continue
            lines += audio_holes_text(h, {i: f"{n} дорожка" for i, n in names.items()})
        if lines:
            self.log("  ! Пропуски в звуке: " + "; ".join(lines))
        else:
            self.log("  Пропусков в звуке нет")
        return lines

    def _verify(self, eng, runner):
        code, out = runner.run([self.cfg["tools"]["truehdd"], "verify", eng])
        dur, br = parse_verify(out)
        if not dur:
            raise RuntimeError("truehdd не смог проверить поток:\n" + out[-1500:])
        m = re.search(r"Verdict\s+(.+)", out)
        verdict = m.group(1).strip() if m else ""
        ne = re.search(r"Errors\s+(\d+)", out)
        nf = re.search(r"Fatal\s+(\d+)", out)
        ne, nf = (int(ne.group(1)) if ne else 0), (int(nf.group(1)) if nf else 0)
        self.warn_mark("verify", bool(ne or nf or "NON" in verdict.upper()))
        if ne or nf or "NON" in verdict.upper():
            self.step("verify", "warn", f"ошибки в потоке: {ne + nf}")
            self.log(f"  ! truehdd: {verdict or '?'}, ошибок {ne}, фатальных {nf}")
            if not self.ask("Оригинальная дорожка повреждена",
                            f"truehdd обнаружил ошибки в английской дорожке Atmos ({verdict or '?'}, ошибок {ne + nf}).\n\n"
                            "Обычно это повреждённый файл (недокачанный или битый кусок) или плохой рип: в этих местах "
                            "будут щелчки или пропуски звука, дубляж может разъехаться с оригиналом (звук двоится), "
                            "а DME может отказаться кодировать. Лучше перекачать файл.\n\nПродолжить всё равно?",
                            default=not nf):
                raise StopByUser("остановлено: оригинальная дорожка с ошибками")
        with self.st_lock:
            self.st.update({"duration": dur, "branches": br})
        self.mark("verify")
        self.step("verify", "ok", f"{fmt_time(dur)}, склеек: {len(br)}")
        self.log(f"  Длительность {fmt_time(dur)}, склейки: " + (", ".join(fmt_time(b) for b in br) or "нет"))

    def _mix_ru(self, rur, dur, runner):
        c = self.cfg
        if ru_is_stereo(c["ru"]):
            build_ru_mix(c["tools"]["ffmpeg"], c["ru_src"], c["ru"]["index"], 2, rur, dur, lambda f, t: None, runner,
                         pan="0.5*c0-0.5*c1")
        else:
            d_ = self.dub()
            build_ru_mix(c["tools"]["ffmpeg"], d_[0], d_[1], d_[2]["channels"], rur, dur, lambda f, t: None, runner)
        self.mark("mix_ru")
        self.log("  Сводка русской озвучки готова")

    def dme_ddp(self, ru_atmos, pres, dur):
        c, R = self.cfg, self.runner
        self.joc_phase_old(ru_atmos)
        enc = self.st.get("encoded")
        if "dme" in self.st["done"] and enc and os.path.exists(enc):
            self.joc_phase_clean()
            self.step("dme", "ok", os.path.basename(enc))
        else:
            out = self.p("film_ru.ec3")
            for f in (out, out + ".log.html", os.path.splitext(out)[0] + ".log.html"):
                try: os.remove(f)
                except Exception: pass
            ddp = {"rate": int(pres.get(3, {}).get("rate") or 768)}
            auto_ok = False
            DME_STATE["tmp_taken"] = {_drive_of(c["work"]): dme_space_need("ddp", None, dur, ru_atmos)[1]}
            master = self.joc_phase_prep(ru_atmos, dur)
            lin = self.dee_linux(master, out, pres, dur, ddp=ddp) if not IS_WIN else None
            win_how = None
            if c.get("auto_dme") and IS_WIN:
                lin, win_how = self.dee_windows(master, out, pres, dur, ddp=ddp)
            if lin:
                auto_ok = True
            elif c.get("auto_dme") and IS_WIN and win_how == "window":
                try:
                    import uiautomation
                    dme_space_wait(master, out, "ddp", None, dur, self.log, self.step, R)
                    self.step("dme", "wait", "нажмите «ОК» в окне «Не трогайте клавиатуру»")
                    kbd_notice(self.q, R)
                    self.step("dme", "run", f"скрытый запуск DME — {KBD_SECS} секунд не трогайте клавиатуру")
                    try:
                        auto_ok = dme_auto(master, out, pres, self.log, R, ddp=ddp)
                    finally:
                        kbd_done(self.q)
                except Cancelled:
                    raise
                except ImportError:
                    self.log("  ! Для автоматического запуска DME нужна библиотека uiautomation («Инструменты» → строка «uiautomation» → «Скачать»)")
                except Exception as ex:
                    self.log(f"  ! Автоматика DME не сработала: {ex}")
            if lin:
                self.step("dme", "run", "DME закончил — проверка файла")
            elif not auto_ok:
                DME_STATE["show"] = True
                self.log(f"  Закодируйте в DME вручную: вход — {master}; Dolby Digital Plus (Online media) "
                         f"{ddp['rate']} кбит/с, Dialnorm {pres.get(3, {}).get('dialnorm')}, выход — {out}")
                self.step("dme", "wait", "закодируйте мастер в DD+ (Online media) — программа ждёт .ec3")
            else:
                self.step("dme", "run", "кодирует DME: Dolby Digital Plus с Atmos (в фоне)")
            t0, seen = time.time(), None
            mt0 = os.path.getmtime(master)
            last_fail = 0
            while True:
                R.check()
                if auto_ok and time.time() - last_fail > 10:
                    last_fail = time.time()
                    bad = dme_job_failed(t0 - 120)
                    if bad:
                        dme_kill()
                        raise StopByUser(bad)
                pct = DME_STATE.get("pct")
                dme_boost(self.log)
                self.prog(pct / 100 if pct is not None else None,
                          "DME: DD+ Atmos" + (f" {pct:.0f} %" if pct is not None else ""))
                cand = [os.path.join(c["work"], n) for n in os.listdir(c["work"])
                        if n.lower().endswith((".ec3", ".eac3")) and not n.startswith("eng")]
                cand = [f for f in cand if os.path.getmtime(f) >= mt0]
                f = max(cand, key=os.path.getmtime) if cand else None
                if f:
                    sz = os.path.getsize(f)
                    seen = (f, sz, time.time()) if not seen or seen[:2] != (f, sz) else seen
                    logged = os.path.exists(f + ".log.html") or os.path.exists(os.path.splitext(f)[0] + ".log.html")
                    stab = time.time() - seen[2]
                    if sz > 300_000 and ((lin and f == lin) or (logged and stab > 10) or
                                         (stab > 6 and not dee_running()) or stab > 180):
                        try:
                            d_ = float((ffprobe_json(c["tools"]["ffprobe"], f).get("format") or {}).get("duration") or 0)
                        except Exception:
                            d_ = 0
                        if d_ and dur and d_ < dur - 2 and stab < 180:
                            seen = (f, sz, time.time())
                        else:
                            enc = f
                            break
                time.sleep(3)
            if auto_ok and not lin:
                dme_kill()
            s_ = next((x for x in (ffprobe_json(c["tools"]["ffprobe"], enc).get("streams") or [])
                       if x.get("codec_type") == "audio"), {})
            if s_.get("codec_name") != "eac3":
                raise RuntimeError(f"от DME не DD+ ({s_.get('codec_name')})")
            if "atmos" not in (s_.get("profile") or "").lower():
                self.log("  ! В файле от DME DD+ без Atmos — проверьте, что в DME был вход Atmos (мастер)")
            with self.st_lock:
                self.st["encoded"] = enc
                self.st["joc_phase"] = JOC_PHASE_VER if self.joc_phase_ready(ru_atmos, master) else 0
                self.st.pop("joc_D", None)
            self.mark("dme")
            self.joc_phase_clean()
            self.step("dme", "ok", f"{os.path.basename(enc)} — {s_.get('profile') or 'DD+'}")
        if "joc_D" not in self.st:
            try:
                D_ = self.joc_offset(enc)
                if D_ is not None:
                    with self.st_lock:
                        self.st["joc_D"] = D_
                        self.st["atmos_D"] = D_
                        self.save_state()
                    self.log(f"  DD+ Atmos от DME: сдвиг к оригиналу {D_ / 48:+.1f} мс — поправка при сборке MKV")
                else:
                    self.log("  ! Сдвиг файла DME к оригиналу не измерен — оставлен прежний")
            except Cancelled:
                raise
            except Exception as ex:
                self.log(f"  ! Сдвиг файла DME не измерен: {ex}")
        self.step("strip", "skip", "у DD+ таймкода нет")
        self.step("qa", "skip", "проверка звука — в готовом MKV")
        self.step("atmoscheck", "skip", "Atmos проверяется в готовом MKV")
        return enc

    def joc_phase_key(self, ru_atmos):
        base = os.path.dirname(os.path.abspath(ru_atmos))
        text, an, mn, ids, beds = parse_atmos(ru_atmos)
        k = [JOC_PHASE_VER]
        for n_ in (an, mn):
            s_ = os.stat(os.path.join(base, os.path.basename(n_)))
            k += [s_.st_size, s_.st_mtime_ns]
        return k

    def joc_phase_clean(self):
        if self.st.pop("joc_phase_key", None) is not None:
            self.save_state()
        files = [self.p(JOC_DME), self.p(JOC_DME) + ".audio"]
        pf = self.p(JOC_DME_PATH)
        try:
            d_ = open(pf, encoding="utf-8").read().strip()
            if os.path.basename(d_).startswith("film_ru_dme_") and d_.endswith(".atmos"):
                files += [d_, d_ + ".audio", d_ + ".metadata", d_[:-6] + ".work"]
        except Exception:
            pass
        h = joc_journal_state(self.p(JOC_JOURNAL))
        if not (h and h["begun"]) and not self.st.get("joc_inplace"):
            files.append(self.p(JOC_JOURNAL))
        left = False
        for f in files:
            for k in range(5):
                if not os.path.exists(f):
                    break
                try:
                    os.remove(f)
                except Exception as ex:
                    if k == 4 or not IS_WIN:
                        self.log(f"  Не удалось удалить временный {f}: {ex}")
                        left = True
                        break
                    time.sleep(1)
        if not left:
            try:
                os.remove(pf)
                os.rmdir(os.path.dirname(files[2]))
            except Exception:
                pass

    def joc_phase_sync(self):
        jp = self.p(JOC_JOURNAL)
        h = joc_journal_state(jp)
        if not (h and h["begun"]):
            return
        if "replace" not in self.st["done"]:
            self.st.pop("joc_inplace", None)
            for n_ in ("film_ru.atmos", "film_ru.atmos.audio", JOC_JOURNAL):
                try:
                    os.remove(self.p(n_))
                except FileNotFoundError:
                    pass
                except Exception as ex:
                    self.log(f"  Не удалось удалить мастер прошлой работы ({n_}): {ex}")
                    break
            return
        ip = {"id": h["id"], "ver": JOC_PHASE_VER, "done": h["done"], "upto": h["upto"]}
        old = self.st.get("joc_inplace") or {}
        if any(old.get(k) != ip[k] for k in ("id", "done", "upto")):
            with self.st_lock:
                self.st["joc_inplace"] = ip
                self.save_state()

    def joc_copy_dirs(self):
        work, out = self.cfg["work"], []
        if not IS_WIN:
            d_ = os.path.join(os.path.expanduser("~"), ".cache", "AtmosDub", "dme_master")
            return [d_] if _is_ascii(d_) else []
        sysd = (os.environ.get("SystemDrive") or "C:").upper()
        other = [d_.upper() for d_ in _fixed_drives() if d_.upper() != _drive_of(work)]
        other.sort(key=lambda d_: -(_free_bytes(d_ + "\\") or 0))
        for d_ in other:
            out.append(d_ + "\\AtmosDub_temp\\master")
            if d_ == sysd:
                out.append(d_ + "\\Users\\Public\\AtmosDub_temp\\master")
        return out

    def joc_phase_strays(self):
        for d_ in self.joc_copy_dirs():
            try:
                for n_ in os.listdir(d_):
                    if not re.fullmatch(r"film_ru_dme_[0-9a-f]{8}\.work", n_):
                        continue
                    b_ = os.path.join(d_, n_[:-5])
                    with open(b_ + ".work", encoding="utf-8") as fh:
                        w_ = fh.read()
                    if not w_ or os.path.exists(w_) or n_[12:20] != "%08x" % zlib.crc32(w_.encode("utf-8")):
                        continue
                    for e_ in (".atmos", ".atmos.audio", ".atmos.metadata", ".work"):
                        if os.path.exists(b_ + e_):
                            os.remove(b_ + e_)
                    self.log(f"  Удалена брошенная копия мастера для DME в {d_}: её рабочей папки уже нет")
            except Exception:
                continue

    def joc_phase_old(self, ru_atmos):
        if "dme" not in self.st["done"] or self.done("mux", self.cfg["out_mkv"]) or \
                (self.st.get("joc_phase", 0) != 0 or "joc_phase_why" in self.st):
            return
        enc = self.st.get("encoded")
        if not enc or not os.path.exists(enc):
            return
        auto = bool(self.cfg.get("auto_dme")) if IS_WIN else dee_ready()[0]
        if not (JOC_PHASE and auto and np is not None and os.path.exists(ru_atmos) and os.path.exists(ru_atmos + ".audio")):
            self.log("  Готовый DD+ сделан прежней версией программы: звук сбоку, сзади и сверху в нём немного "
                     "отличается от оригинала. Чтобы исправить — «Начать заново»")
            return
        self.log("  Готовый DD+ сделан прежней версией программы — кодирую заново, чтобы звук сбоку, сзади и сверху "
                 "был как в оригинале")
        with self.st_lock:
            self.st["done"].remove("dme")
            self.st.pop("encoded", None)
            self.save_state()

    def joc_phase_place(self, ru_atmos, dur, skip=()):
        work = self.cfg["work"]
        text, an, mn, ids, beds = parse_atmos(ru_atmos)
        audio = ru_atmos + ".audio"
        copy = os.path.getsize(audio)
        meta = os.path.getsize(os.path.join(work, os.path.basename(mn)))
        need_tmp, need_out = dme_space_need("ddp", None, dur, ru_atmos)

        def disk(p_):
            if IS_WIN:
                return _drive_of(p_)
            p_ = os.path.abspath(p_)
            while not os.path.exists(p_):
                p_ = os.path.dirname(p_)
            return os.stat(p_).st_dev

        def lack(d_, extra):
            use = {}
            def add(p_, n_):
                x_ = use.setdefault(disk(p_), [p_, 0]); x_[1] += n_
            add(work, need_out); add(d_, extra)
            root = dme_temp_dir(d_ if IS_WIN else work, need_tmp, {k_: v_[1] for k_, v_ in use.items()}) or work
            add(root, need_tmp)
            out_ = []
            for p_, n_ in use.values():
                f_ = _free_bytes(p_)
                if f_ is not None and f_ < n_:
                    out_.append((_drive_of(p_) if IS_WIN else "диске с папкой " + p_, n_ - f_))
            return out_

        cands = [(work, copy + 2 ** 28)]
        cands += [(d_, copy + meta + 2 ** 31) for d_ in self.joc_copy_dirs() if disk(d_) != disk(work)]
        for d_, n_ in cands:
            if d_ in skip or lack(d_, n_):
                continue
            if d_ != work:
                try:
                    os.makedirs(d_, exist_ok=True)
                    t_ = os.path.join(d_, "test.tmp")
                    with open(t_, "w", encoding="utf-8") as fh:
                        fh.write("x")
                    os.remove(t_)
                except Exception:
                    continue
            return "copy", d_
        bad = lack(work, joc_journal_size(caf_data(audio)[2]) + 2 ** 26)
        return ("wait", bad) if bad else ("inplace", None)

    def joc_phase_make(self, ru_atmos, dur, plain_rest=False, avoid=None):
        self.joc_phase_sync()
        ip = self.st.get("joc_inplace")
        if ip and ip.get("done"):
            self.joc_phase_clean()
            self.log("  Мастер для DME уже подготовлен (поправка фазы — в самом film_ru.atmos)")
            return ru_atmos
        if ip:
            return self.joc_phase_here(ru_atmos, plain_rest)
        key = self.joc_phase_key(ru_atmos)
        src_size = os.path.getsize(ru_atmos + ".audio")
        dst = joc_dme_master(self.cfg["work"])
        if self.st.get("joc_phase_key") == key and dst != ru_atmos and os.path.isfile(dst + ".audio") and \
                os.path.getsize(dst + ".audio") == src_size:
            self.log("  Мастер для DME уже подготовлен — беру готовый")
            return dst
        if IS_WIN and self.cfg.get("auto_dme") and dst != ru_atmos:
            dme_kill()
        self.joc_phase_clean()
        self.step("dme", "run", "подготовка мастера для DME")
        skip, told, fails = set(), False, {}
        while True:
            what, arg = self.joc_phase_place(ru_atmos, dur, skip | ({avoid} if avoid else set()))
            if avoid and what != "copy":
                what, arg = self.joc_phase_place(ru_atmos, dur, skip)
            if what == "wait":
                txt = "; ".join(f"на {d_} освободите ещё ≈ {fmt_size(n_ + 2 ** 30)}" for d_, n_ in arg)
                if not told:
                    told = True
                    self.log(f"  ! Мало места для Dolby Media Encoder: {txt}. Программа ждёт: освободите место, работа "
                             "продолжится сама")
                self.step("dme", "wait", "мало места на диске: " + txt)
                for _ in range(10):
                    self.runner.check()
                    time.sleep(1)
                continue
            if told:
                self.log("  Места достаточно — работа продолжается")
                self.step("dme", "run", "подготовка мастера для DME")
            if what == "inplace":
                return self.joc_phase_here(ru_atmos, plain_rest)
            t0 = time.time()
            self.joc_dir = arg
            if arg == self.cfg["work"]:
                dst = self.p(JOC_DME)
            else:
                dst = os.path.join(arg, "film_ru_dme_%08x.atmos" % zlib.crc32(
                    os.path.abspath(self.cfg["work"]).encode("utf-8")))
                self.log(("  Копия" if avoid else "  В рабочей папке мало места — копия") +
                         f" мастера для DME временно кладётся в {arg}")
            try:
                if arg != self.cfg["work"]:
                    with open(self.p(JOC_DME_PATH), "w", encoding="utf-8") as fh:
                        fh.write(dst)
                    with open(dst[:-6] + ".work", "w", encoding="utf-8") as fh:
                        fh.write(os.path.abspath(self.cfg["work"]))
                joc_phase_master(ru_atmos, dst, self.runner, self.log, self.prog)
                if os.path.getsize(dst + ".audio") != src_size:
                    raise OSError("копия мастера записана не полностью")
            except OSError as ex:
                self.joc_phase_clean()
                self.runner.check()
                full = ex.errno in (28, 122) or getattr(ex, "winerror", None) in (39, 112)
                if not full and arg == self.cfg["work"]:
                    raise
                fails[arg] = fails.get(arg, 0) + 1
                if full or fails[arg] > 1:
                    skip.add(arg)
                self.log(f"  ! Копия мастера для DME не записалась в {arg}: " +
                         ("закончилось место" if full else str(ex)) +
                         (" — делаю по-другому" if arg in skip else " — пробую ещё раз"))
                continue
            except BaseException:
                self.joc_phase_clean()
                raise
            with self.st_lock:
                self.st["joc_phase_key"] = key
                self.save_state()
            self.log(f"    ⏱ подготовка мастера для DME: {fmt_dur_short(time.time() - t0)}")
            return dst

    def joc_phase_here(self, ru_atmos, plain_rest=False):
        jp = self.p(JOC_JOURNAL)
        t0 = time.time()
        self.step("dme", "run", "подготовка мастера для DME")
        if IS_WIN and self.cfg.get("auto_dme"):
            dme_kill()
        ip = self.st.get("joc_inplace")
        if not ip:
            self.log("  Копию мастера положить некуда — поправка фазы делается в самом film_ru.atmos. "
                     "Обрыв не страшен: рядом ведётся журнал отката, «Продолжить» доделает с того же места")
            ip = {"id": os.urandom(16).hex(), "ver": JOC_PHASE_VER, "done": False}
            try:
                joc_journal_new(jp, ip["id"], ru_atmos)
                with self.st_lock:
                    self.st["joc_inplace"] = ip
                    self.save_state()
                    with open(self.state_path(), encoding="utf-8") as fh:
                        if (json.load(fh).get("joc_inplace") or {}).get("id") != ip["id"]:
                            raise OSError("состояние работы не записалось на диск")
            except BaseException:
                self.st.pop("joc_inplace", None)
                try: os.remove(jp)
                except Exception: pass
                raise
        n, total = joc_phase_inplace(ru_atmos, jp, ip["id"], self.runner, self.log, self.prog, plain_rest)
        if n:
            os.utime(ru_atmos)
            joc_journal_done(jp, n)
        else:
            os.remove(jp)
        with self.st_lock:
            if n:
                self.st["joc_inplace"] = dict(ip, done=True, upto=n / 48000 if n < total else None)
            else:
                self.st.pop("joc_inplace", None)
            self.save_state()
        self.joc_phase_clean()
        self.log(f"    ⏱ подготовка мастера для DME: {fmt_dur_short(time.time() - t0)}")
        return ru_atmos

    def joc_phase_ready(self, ru_atmos, master):
        ip = self.st.get("joc_inplace") or {}
        return master != ru_atmos or bool(ip.get("done") and not ip.get("upto"))

    def joc_phase_prep(self, ru_atmos, dur):
        if not JOC_PHASE:
            self.joc_phase_clean()
            return ru_atmos
        fail = self.st.get("joc_phase_fail")
        if fail:
            self.log(f"  В прошлый раз поправка фазы не удалась ({fail}) — пробую снова")
        plain, tried = False, False
        while True:
            try:
                r_ = self.joc_phase_make(ru_atmos, dur, plain, avoid=getattr(self, "joc_dir", None) if tried else None)
                if self.joc_phase_ready(ru_atmos, r_):
                    self.st.pop("joc_phase_why", None)
                self.st.pop("joc_phase_fail", None)
                self.save_state()
                return r_
            except (Cancelled, JocPhaseBroken):
                raise
            except Exception as ex:
                self.runner.check()
                self.log(traceback.format_exc())
                why = "не хватило оперативной памяти" if isinstance(ex, MemoryError) else \
                    "на диске закончилось место" if getattr(ex, "errno", None) in (28, 122) or \
                    getattr(ex, "winerror", None) in (39, 112) else str(ex) or type(ex).__name__
                if not tried and not plain:
                    tried = True
                    self.log(f"  ! Поправка фазы не удалась: {why} — пробую ещё раз")
                    for _ in range(10):
                        self.runner.check()
                        time.sleep(1)
                    continue
                with self.st_lock:
                    self.st["joc_phase_fail"] = why
                    self.save_state()
                stop = (f"Поправка фазы для DD+ не удалась: {why}.\n\nМастер с русской речью готов и сохранён, без поправки "
                        "фильм не кодировался.")
                if plain or not self.ask(
                        "Поправка фазы не удалась",
                        f"Не удалось подготовить мастер для Dolby Media Encoder (две попытки):\n{why}\n\n"
                        "Без этой поправки звук сбоку, сзади и сверху в готовом DD+ будет отличаться от оригинала."
                        "\n\n«Да» — кодировать без поправки" + (" остаток фильма" if self.st.get("joc_inplace") else "") +
                        ".\n«Нет» — остановиться. Потом нажмите «Продолжить»: программа попробует ещё раз, остальное не "
                        "повторяется.", default=False):
                    raise StopByUser(stop)
                self.st["joc_phase_why"] = why
                h = joc_journal_state(self.p(JOC_JOURNAL))
                if h and not h["begun"]:
                    self.st.pop("joc_inplace", None)
                if not self.st.get("joc_inplace"):
                    self.st.pop("joc_phase_fail", None)
                    self.joc_phase_clean()
                    self.save_state()
                    return ru_atmos
                plain = True

    def joc_phase_warn(self):
        if not self.joc or not JOC_PHASE or self.st.get("joc_phase") != 0:
            return None
        ip = self.st.get("joc_inplace") or {}
        why = self.st.get("joc_phase_why")
        return (("звук сбоку, сзади и сверху поправлен только до " + fmt_time(ip["upto"])[:-3] + ", дальше он — "
                 "БЕЗ ПОПРАВКИ фазы и отличается от оригинала" if ip.get("upto") else
                 "звук сбоку, сзади и сверху — БЕЗ ПОПРАВКИ фазы, он отличается от оригинала") +
                (f" (причина: {why})" if why else "") + ". Чтобы исправить — «Начать заново»")

    def joc_offset(self, enc):
        c, T, R = self.cfg, self.cfg["tools"], self.runner
        total = self.st.get("duration") or 0
        lags = []
        for frac in (0.1, 0.5, 0.9):
            t0 = max(0.0, total * frac - 12)
            raws = []
            try:
                for src, idx, nm in ((self.en_src(), c["en"]["index"], "jo_a"), (enc, None, "jo_b")):
                    out = self.p(nm + ".raw")
                    code, o = R.run([T["ffmpeg"], "-v", "error", "-y", "-ss", f"{t0:.3f}", "-i", src] +
                                    (["-map", f"0:{idx}"] if idx is not None else []) +
                                    ["-t", "25", "-ac", "6", "-af", f"aresample={FS}", "-c:a", "pcm_s16le",
                                     "-f", "s16le", out], quiet=True)
                    if code != 0:
                        raise RuntimeError(o[-300:])
                    raws.append(out)
                A_ = pcm16(raws[0]).astype(np.float64); B_ = pcm16(raws[1]).astype(np.float64)
                A_ = A_[:len(A_) // 6 * 6].reshape(-1, 6); B_ = B_[:len(B_) // 6 * 6].reshape(-1, 6)
                M = int(0.5 * FS)
                W = min(len(A_), len(B_)) - 2 * M
                best = None
                if W > FS * 5:
                    for k in (0, 1, 4, 5):
                        aa = bandfilt(A_[M:M + W, k]); bb = bandfilt(B_[:W + 2 * M, k])
                        if float(np.dot(aa, aa)) <= 0:
                            continue
                        sft, cc, _ = xlag(aa, bb, M)
                        if cc > 0.5 and (best is None or cc > best[1]):
                            best = (sft, cc)
                if best:
                    lags.append((best[0] - M) / FS)
            finally:
                for r in raws:
                    try: os.remove(r)
                    except Exception: pass
        if not lags:
            return None
        lag = float(np.median(lags))
        D_ = -lag * 48000
        self.log("  сдвиг файла DME к оригиналу: " + ", ".join(f"{l * 1000:+.1f} мс" for l in lags))
        return int(round(D_))

    def _decode_cavern(self, eng, atmos, dur, runner):
        self.step("decode", "run", "Cavernize: DD+ Atmos → объекты")
        cavern_decode(eng, atmos, runner, self.log, self.prog, dur)
        try: os.remove(atmos + ".audio.undo")
        except Exception: pass
        with self.st_lock:
            self.st["lfe_fix"] = 1
        self.mark("decode")
        self.step("decode", "ok", fmt_size(os.path.getsize(atmos + ".audio")))

    def _decode_dtsx(self, eng, atmos, dur, runner):
        self.step("decode", "run", "dtsx-decode: DTS:X → объекты")
        audio = atmos + ".audio"
        for f_ in (atmos, audio, atmos + ".metadata", audio + ".undo"):
            try: os.remove(f_)
            except Exception: pass
        t0 = time.time()
        dtsx_decode(eng, 0, atmos, runner, self.log, self.prog)
        if not (os.path.isfile(atmos) and os.path.isfile(audio)):
            raise RuntimeError("dtsx-decode закончил работу, но мастер Atmos не записан (" +
                               os.path.basename(atmos) + ", " + os.path.basename(audio) + ")")
        try:
            text, an, mn, ids, beds = parse_atmos(atmos)
            off, size, nch = caf_data(audio)
        except Exception as ex:
            raise RuntimeError(f"Мастер от dtsx-decode не читается: {ex}") from None
        if not nch or len(ids) != nch or beds < 3:
            raise RuntimeError(f"Мастер от dtsx-decode не сходится: в звуке {nch} каналов, в описании {len(ids)} "
                               f"(кровать {beds})")
        sec = size // (nch * 3) / 48000
        self.log(f"  dtsx-decode: кровать {beds} каналов, объектов {nch - beds}, длина {fmt_time(sec)}, "
                 f"за {fmt_dur_short(time.time() - t0)}")
        d0 = self.st.get("duration") or dur
        if d0 and abs(sec - d0) > 0.2:
            if abs(sec - d0) <= 1.0:


                with self.st_lock:
                    self.st["duration"] = sec
                self.log(f"  Длина дорожки по мастеру: {fmt_time(sec)} (по данным файла было {fmt_time(d0)})")
            else:
                self.log(f"  ! Мастер DTS:X {fmt_time(sec)}, а дорожка {fmt_time(d0)} — разница {abs(sec - d0):.1f} с: "
                         "dtsx-decode мог пропустить часть потока (битые кадры?)")
        self.mark("decode")
        self.step("decode", "ok", fmt_size(os.path.getsize(audio)))

    def _decode_dtsx_safe(self, eng, atmos, dur, runner):
        try:
            self._decode_dtsx(eng, atmos, dur, runner)
        except (Cancelled, StopByUser):
            raise
        except Exception as ex:
            if runner.cancel.is_set():
                raise Cancelled() from None
            why = re.sub(r"^dtsx-decode не раскрыл DTS:X:\s*", "", " ".join(str(ex).split())) or type(ex).__name__
            why = why if len(why) <= 400 else why[:400] + "…"
            self.dtsx_err = why
            with self.st_lock:
                self.st["dtsx_fail"] = why
                self.save_state()
            self.step("decode", "warn", "dtsx-decode не справился — дорожка пойдёт как каналы")

    def dtsx_fallback(self, en, why):
        self.log(f"  ! DTS:X: dtsx-decode не раскрыл объекты этого фильма — {why}")
        self.log(f"  Обработка продолжается без объектов: дорожка идёт как каналы {en.get('layout') or en.get('channels')}"
                 " (как без dtsx-decode)")
        self.dtsx = False
        w = self.cfg["work"]
        with self.st_lock:
            self.st["done"] = [k for k in self.st.get("done", []) if k in ("srccheck", "mix_ru")]
            for k in ("pres", "duration", "branches", "eng_size", "atmos_D"):
                self.st.pop(k, None)
            self.st["dtsx_mode"] = "channels"
            self.st["dtsx_fail"] = why
            self.save_state()
        for n_ in ("film.atmos", "film.atmos.audio", "film.atmos.metadata", "eng.dts"):
            try: os.remove(os.path.join(w, n_))
            except Exception: pass
        return self.main_channels()

    def dtsx_mode_check(self, en):
        if not track_dtsx(en) or en.get("atmos"):
            return
        mode = "objects" if self.dtsx else "channels"
        old = self.st.get("dtsx_mode")
        if old and old != mode and self.st.get("done"):
            name = {"objects": "через объекты (dtsx-decode)", "channels": "как каналы"}
            self.log(f"  Прошлый запуск вёл DTS:X {name[old]}, сейчас — {name[mode]}: разложение, замер сдвига, "
                     "разметка ИИ и сборка будут заново (проверка исходных дорожек и сводка озвучки остаются)")
            w = self.cfg["work"]
            with self.st_lock:
                self.st["done"] = [k for k in self.st["done"] if k in ("srccheck", "mix_ru")]
                for k in REPLAN_DROP + ("pres", "delays", "atmos_D", "duration", "branches", "eng_size", "lfe_fix",
                                        "ai_ver", "ai_map_started", "force_plan", "ftitle", "need_71"):
                    self.st.pop(k, None)
            replan_clean_files(w)
            for n_ in ("film.atmos", "film.atmos.metadata", "en_mix.f32", "eng.dts", "ai_map.npz", AI_EDITS,
                       AI_EDITS_OPEN, QA_LISTEN, AI_MAP_KEY):
                try: os.remove(os.path.join(w, n_))
                except Exception: pass
            shutil.rmtree(os.path.join(w, "ai_stems"), ignore_errors=True)
        with self.st_lock:
            self.st["dtsx_mode"] = mode
            self.save_state()

    def _decode(self, eng, atmos, audio, meta, enr, pres, dur, runner, follow):
        T = self.cfg["tools"]
        self.step("decode", "run")
        for f in (atmos, audio, meta):
            if os.path.exists(f):
                os.remove(f)
        nel = int(pres[3].get("elements", 14))
        expect = max(dur, 1) * 48000 * nel * 3
        stop = threading.Event()
        def watch():
            while not stop.is_set():
                try:
                    sz = os.path.getsize(audio)
                    self.prog(min(sz / expect, 0.999), f"разложение {fmt_size(sz)} из ~{fmt_size(expect)}")
                except Exception:
                    pass
                time.sleep(1)
        threading.Thread(target=watch, daemon=True).start()
        fol = {"res": None, "err": None}
        finished = threading.Event()
        def follower():
            try:
                fol["res"] = follow_en_mix(audio, meta, enr, finished, runner.child(), self.log)
            except Cancelled:
                fol["err"] = "отменено"
            except Exception as ex:
                fol["err"] = str(ex)
        ft = None
        if follow:
            ft = threading.Thread(target=follower, daemon=True)
            ft.start()
        try:
            code, out = runner.run([T["truehdd"], "decode", "--loglevel", "warn", "--presentation", "3",
                                    eng, "--output-path", self.p("film")])
        finally:
            finished.set()
            stop.set()
        if code != 0 or not os.path.exists(atmos):
            raise RuntimeError("truehdd не разложил Atmos:\n" + out[-1500:])
        try: os.remove(self.p("film.atmos.audio") + ".undo")
        except Exception: pass
        self.mark("decode")
        self.step("decode", "ok", fmt_size(os.path.getsize(audio)))
        if ft:
            self.prog(None, "дополнение сводки оригинала")
            ft.join()
            res = fol["res"]
            ok = False
            if res and not fol["err"]:
                try:
                    text, an, mn, ids, beds = parse_atmos(atmos)
                    off, size, nch = caf_data(audio)
                    want = sorted(i for i in ids[:beds]) + list(range(10, 10 + nch - beds))
                    ok = (res["beds"] == sorted(ids[:beds]) and ids == want and res["nch"] == nch
                          and res["frames"] == size // (nch * 3))
                except Exception as ex:
                    self.log(f"  (сверка сводки: {ex})")
            if ok:
                self.mark("mix_en")
                self.log("  Сводка оригинала построена во время разложения")
            else:
                self.log("  Сводка оригинала будет построена обычным проходом"
                         + (f" ({fol['err']})" if fol["err"] else ""))
                try:
                    os.remove(enr)
                except Exception:
                    pass

    def _qa_refs(self, runner, dur):
        T, c = self.cfg["tools"], self.cfg
        try:
            for src, idx, out in ((*self.dub()[:2], self.p("qa_ru.raw")),
                                  (self.en_src(), c["en"]["index"], self.p("qa_en.raw"))):
                code, o = runner.run([T["ffmpeg"], "-v", "error", "-y", "-i", src, "-map", f"0:{idx}",
                                      "-af", f"pan=mono|c0=FC,aresample={FS}", "-c:a", "pcm_s16le",
                                      "-f", "s16le", out], quiet=True)
                if code != 0:
                    raise RuntimeError(o[-500:])
            self.mark("qa_refs")
            self.log("  Параллельно подготовлены данные для проверки речи")
        except Cancelled:
            pass
        except Exception as ex:
            self.qa_err = str(ex)

    def _verify_new(self, thd, runner):
        try:
            code, out = runner.run([self.cfg["tools"]["truehdd"], "verify", thd], quiet=True)
            dur, br = parse_verify(out)
            m = re.search(r"Verdict\s+(.+)", out)
            errs = re.search(r"Errors\s+(\d+)", out)
            fatal = re.search(r"Fatal\s+(\d+)", out)
            self.newverify = {"duration": dur, "branches": len(br), "verdict": m.group(1).strip() if m else "?",
                              "errors": int(errs.group(1)) if errs else None,
                              "fatal": int(fatal.group(1)) if fatal else None}
            try:
                head = self.p("newhead.thd")
                with open(thd, "rb") as fi, open(head, "wb") as fo:
                    fo.write(fi.read(30 * 1024 * 1024))
                code, info = runner.run([self.cfg["tools"]["truehdd"], "info", head], quiet=True)
                os.remove(head)
                pr = parse_info(info)
                if pr.get(3):
                    self.newverify["dialnorm"] = pr[3].get("dialnorm")
                else:
                    self.newverify["no_atmos"] = True
            except Cancelled:
                raise
            except Exception:
                pass
            self.mark("newverify")
        except Cancelled:
            pass
        except Exception as ex:
            self.newverify = {"error": str(ex)}

    def check_mkv(self, out_mkv):
        c, T = self.cfg, self.cfg["tools"]
        problems, notes = [], []
        info = ffprobe_json(T["ffprobe"], out_mkv)
        st = info["streams"]
        def dur_of(s):
            d = tag(s, "DURATION", "DURATION-eng")
            if d:
                m = re.match(r"(\d+):(\d+):([\d.]+)", d)
                if m:
                    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
            try:
                return float(s.get("duration"))
            except Exception:
                return None
        auds = [s for s in st if s.get("codec_type") == "audio"]
        title_new = getattr(self, "new_title", "Русский Dolby Atmos")
        atmos_mode = bool(c["en"].get("atmos") or getattr(self, "joc", False) or getattr(self, "dtsx", False))
        new = [s for s in auds if (tag(s, "title") or "") == title_new]
        orig = [s for s in auds if s.get("codec_name") == c["en"]["codec"] and s not in new
                and s.get("channels") == c["en"]["channels"]]
        vids = [s for s in st if s.get("codec_type") == "video" and not (s.get("disposition") or {}).get("attached_pic")]
        if c.get("add_en") and not orig:
            problems.append("в MKV нет исходной дорожки, а вы просили её добавить")
        if not new:
            problems.append("в MKV не найдена новая русская дорожка")
        else:
            n = new[0]
            if atmos_mode and "Atmos" not in (n.get("profile") or ""):
                problems.append("русская дорожка в MKV не определяется как Atmos")
            if (tag(n, "language") or "") not in ("rus", "ru"):
                problems.append("у русской дорожки не стоит язык «русский»")
            if not (n.get("disposition") or {}).get("default"):
                problems.append("русская дорожка не отмечена «по умолчанию»")
            others_def = [s for s in auds if s is not n and (s.get("disposition") or {}).get("default")]
            if others_def:
                problems.append("кроме русской, «по умолчанию» отмечена ещё дорожка #" + str(others_def[0]["index"]))
        sc = c.get("subs") or {}
        if sc.get("keep") or getattr(self, "ext_subs_added", 0):
            sc = {"keep": sc.get("keep") or [], **{k: v for k, v in sc.items() if k != "keep"}}
            subs = [s for s in st if s.get("codec_type") == "subtitle"]
            nf = sum(1 for s in subs if (s.get("disposition") or {}).get("forced"))
            notes.append(f"субтитров {len(subs)}, принудительных {nf}")
            want = len(sc["keep"]) + (1 if getattr(self, "plus_added", False) else 0) + \
                getattr(self, "ext_subs_added", 0)
            if len(subs) != want:
                problems.append(f"субтитров в MKV {len(subs)}, а должно быть {want}")
        dn = dur_of(new[0]) if new else None
        do = dur_of(orig[0]) if orig else self.st.get("duration")
        dv = dur_of(vids[0]) if vids else None
        if dn and do:
            diff = abs(dn - do)
            notes.append(f"длина русской {fmt_time(dn)}, оригинала {fmt_time(do)}")
            if diff > 0.2:
                problems.append(f"длина русской дорожки отличается от оригинала на {diff:.2f} с")
        if dn and dv and abs(dn - dv) > 2.0 and not (do and abs(dn - dv) <= abs(do - dv) + 0.5):
            problems.append(f"длина русской дорожки отличается от видео на {abs(dn - dv):.1f} с")
        if new and orig and np is not None:
            lags = []
            total = do or dn or 0
            for frac in (0.1, 0.5, 0.9):
                t0 = max(0.0, total * frac)
                raws = []
                ch = int(orig[0].get("channels", 8))
                for s in (orig[0], new[0]):
                    out = self.p(f"chk_{s['index']}.raw")
                    code, o = self.runner.run([T["ffmpeg"], "-v", "error", "-y", "-ss", f"{t0:.3f}", "-i", out_mkv,
                                               "-map", f"0:{s['index']}", "-t", "25", "-af", f"aresample={FS}",
                                               "-c:a", "pcm_s16le", "-f", "s16le", out], quiet=True)
                    raws.append(out)
                try:
                    A_ = pcm16(raws[0]).astype(np.float64)
                    B_ = pcm16(raws[1]).astype(np.float64)
                    A_ = A_[:len(A_) // ch * ch].reshape(-1, ch); B_ = B_[:len(B_) // ch * ch].reshape(-1, ch)
                    M = int(0.25 * FS)
                    W = min(len(A_), len(B_)) - 2 * M
                    best = None
                    if W > FS * 5:
                        for k in [0, 1] + list(range(4, ch)):
                            aa = bandfilt(A_[M:M + W, k]); bb = bandfilt(B_[:W + 2 * M, k])
                            if float(np.dot(aa, aa)) <= 0:
                                continue
                            sft, cc, _ = xlag(aa, bb, M)
                            if cc > 0.5 and (best is None or cc > best[1]):
                                best = (sft, cc)
                    if best:
                        lags.append((t0, (best[0] - M) / FS * 1000, best[1]))
                finally:
                    for r in raws:
                        try: os.remove(r)
                        except Exception: pass
            if lags:
                notes.append("сдвиг русской относительно оригинала в MKV: " +
                             ", ".join(f"{fmt_time(t)} {l:+.1f} мс" for t, l, _ in lags))
                big = sorted(abs(l) for _, l, _ in lags if abs(l) > 40)
                if len(big) * 2 > len(lags):
                    problems.append(f"русская дорожка сдвинута относительно оригинала на {big[len(big) // 2]:.0f} мс")
                elif big:
                    notes.append(f"один замер синхронности выпал ({big[-1]:.0f} мс) — остальные в норме, это не сдвиг")
            else:
                notes.append("синхронность внутри MKV проверить не удалось (мало общего звука в пробах)")
        if self.newverify_thread:
            self.prog(None, "truehdd проверяет новую дорожку")
            self.newverify_thread.join()
        nv = self.newverify or {}
        if nv.get("error"):
            notes.append("truehdd verify: " + nv["error"])
        elif nv:
            notes.append(f"truehdd: {nv.get('verdict')}, ошибок {nv.get('errors')}")
            if (nv.get("errors") or 0) > 0 or (nv.get("fatal") or 0) > 0 or "NON" in (nv.get("verdict") or "").upper():
                problems.append(f"truehdd обнаружил ошибки в новой дорожке ({nv.get('verdict')})")
            if nv.get("no_atmos"):
                problems.append("в новой дорожке нет 16-канальной презентации Atmos")
        for n_ in notes:
            self.log("  " + n_)
        for p_ in problems:
            self.log("  ⚠ " + p_)
        self.step("check", "warn" if problems else "ok",
                  ("; ".join(problems[:2]) if problems else "всё в порядке"))
        return problems

    def delays_text(self, delays):
        if not delays:
            return ""
        a, b = delays[0][1], delays[-1][1]
        return f"{a / 48:+.1f} мс" + (f" … {b / 48:+.1f} мс, ступеней {len(delays) - 1}" if len(delays) > 1 else "")

    def ffmpeg_progress(self, cmd, dur, base, part, stdin=None):
        cmd = [cmd[0], "-v", "error", "-nostats", "-progress", "pipe:1"] + cmd[1:]
        def on(line):
            m = re.match(r"out_time_us=(\d+)", line)
            if m and dur:
                t = int(m.group(1)) / 1e6
                self.prog(base + part * min(t / dur, 1), fmt_time(t))
        code, out = self.runner.run(cmd, on_line=on, stdin=stdin)
        if code != 0:
            raise RuntimeError("ffmpeg завершился с ошибкой:\n" + out[-1500:])

    def dee_linux(self, master, out, pres, dur, ddp=None):
        ok, why = dee_ready()
        if not ok:
            self.log(f"  ! DME без окна (Linux) невозможен: {why}")
            self.log("  Переход к ручному режиму: закодируйте мастер в DME сами — программа ждёт файл")
            return None
        self.log(f"  DME без окна (Linux): {why}")
        try:
            dme_space_wait(master, out, "ddp" if ddp else "thd", self.st.get("eng_size"), dur, self.log,
                           self.step, self.runner, near=out)
            self.step("dme", "run", "кодирует DME (без окна, через Wine)")
            t0 = time.time()
            f = dee_encode(master, out, pres, self.log, self.runner, prog=self.prog, ddp=ddp)
        except Cancelled:
            raise
        except Exception as ex:
            self.log(f"  ! DME без окна не сработал: {ex}")
            self.log("  Переход к ручному режиму: закодируйте мастер в DME сами — программа ждёт файл")
            return None
        if not ddp:
            if not self.validate_encoded(f):
                return None
            dme_learn_speed(time.time() - t0, dur)
        return f

    def dee_windows(self, master, out, pres, dur, ddp=None):
        ok, why = dee_ready(bool(ddp))
        if not ok:
            self.log(f"  Кодирование без окна DME невозможно: {why}. Кодирую через окно DME, как раньше")
            return None, "window"
        self.log(f"  Кодирование без окна DME: {why}")
        dme_space_wait(master, out, "ddp" if ddp else "thd", None if ddp else self.st.get("eng_size"), dur,
                       self.log, self.step, self.runner)
        self.step("dme", "run", "кодирует DME (без окна)")
        t0 = time.time()
        f, mode, why = dee_win_try(master, out, pres, self.log, self.runner, prog=self.prog, ddp=ddp)
        if f and not ddp and not self.validate_encoded(f):
            f, mode, why = None, "window", "кодировщик выдал не TrueHD Atmos"
        if f:
            if not ddp:
                dme_learn_speed(time.time() - t0, dur)
            return f, None
        if mode == "manual":
            self.log(f"  ! Кодировщик DME отверг мастер: {why}")
            self.log("  В окне DME с этим мастером была бы та же ошибка — автоматический запуск окна пропущен. "
                     "Переход к ручному режиму: можно закодировать в DME самому, программа ждёт файл")
            return None, "manual"
        self.log(f"  ! Без окна DME не получилось: {why}")
        self.log("  Кодирую через окно DME, как раньше")
        return None, "window"

    def wait_encoded(self, ru_atmos, auto=False):
        t0 = os.path.getmtime(ru_atmos)
        t_start = time.time()
        dur_ = self.st.get("duration") or 0
        cur_f = None
        seen = {}
        self.rejected = set()
        expected = self.st.get("eng_size")
        if not expected:
            try:
                m_ = track_meta(self.cfg["info"], self.cfg["en"]["index"])
                expected = (m_["bitrate"] or 0) * (self.st.get("duration") or m_["dur"] or 0) / 8 or None
            except Exception:
                expected = None
        last_boost, last_fail = 0, 0
        while True:
            self.runner.check()
            if auto and time.time() - last_fail > 10:
                last_fail = time.time()
                bad = dme_job_failed(t_start - 120)
                if bad:
                    dme_kill()
                    self.step("dme", "err", "DME остановился — см. журнал")
                    raise StopByUser(bad)
            if time.time() - last_boost > 5:
                last_boost = time.time()
                dme_boost(self.log)
            f_, t_ = dme_frac(cur_f, expected, t_start if auto else None, dur_)
            if f_ is not None or auto:
                self.prog(f_, t_)
            if self.manual_dme and os.path.exists(self.manual_dme):
                f = self.manual_dme
                self.manual_dme = None
                if self.validate_encoded(f):
                    return f
            for name in os.listdir(self.cfg["work"]):
                if not name.lower().endswith((".thd", ".mlp")) or name.startswith(("eng", "film_ru_clean", "head")):
                    continue
                f = os.path.join(self.cfg["work"], name)
                try:
                    st = os.stat(f)
                except Exception:
                    continue
                if st.st_mtime < t0:
                    continue
                prev = seen.get(f)
                seen[f] = (st.st_size, time.time() if not prev or prev[0] != st.st_size else prev[1])
                stable = time.time() - seen[f][1]
                logged = os.path.exists(f + ".log.html") or os.path.exists(os.path.splitext(f)[0] + ".log.html")
                min_size = max(300_000, min(10_000_000, int((self.st.get("duration") or 0) * 100_000)))
                if st.st_size > min_size and ((logged and stable > 10) or stable > 180):
                    key = (f, st.st_size, st.st_mtime)
                    if key in self.rejected:
                        continue
                    if self.validate_encoded(f):
                        if auto:
                            dme_learn_speed(time.time() - t_start, dur_)
                        return f
                    self.rejected.add(key)
                    self.step("dme", "wait", f"{name} — не Atmos, перекодируйте (см. журнал)")
                else:
                    cur_f = f
            time.sleep(3)

    def validate_encoded(self, f):
        try:
            info = ffprobe_json(self.cfg["tools"]["ffprobe"], f)
            s = info["streams"][0]
            if s.get("codec_name") == "truehd" and "Atmos" in (s.get("profile") or ""):
                self.log(f"  Готовый файл: {f}")
                return True
            if s.get("codec_name") == "truehd":
                head = self.p("dmehead.thd")
                with open(f, "rb") as fi, open(head, "wb") as fo:
                    fo.write(fi.read(30 * 1024 * 1024))
                try:
                    code, info = self.runner.run([self.cfg["tools"]["truehdd"], "info", head], quiet=True)
                finally:
                    try: os.remove(head)
                    except Exception: pass
                if parse_info(info).get(3):
                    self.log(f"  Готовый файл: {f}")
                    return True
            self.log(f"  {os.path.basename(f)}: это не TrueHD Atmos ({s.get('codec_name')}, {s.get('profile')}). "
                     "Скорее всего, в DME выбран канальный вход/выход вместо Atmos (.atmos) — "
                     "откройте film_ru.atmos и закодируйте заново.")
        except Exception as ex:
            self.log(f"  {os.path.basename(f)} пока не читается: {ex}")
        return False

    def forced_plus(self):
        c, T = self.cfg, self.cfg["tools"]
        if not c.get("forced_plus") or np is None:
            return None
        subs = [s for s in c["info"]["streams"] if s.get("codec_type") == "subtitle"]
        def lang(s): return (tag(s, "language") or "").lower()
        def forced(s):
            tl = (tag(s, "title") or "").lower()
            return bool((s.get("disposition") or {}).get("forced")) or "forced" in tl or "форс" in tl or "принуд" in tl
        def n_items(s):
            try: return int(tag(s, "NUMBER_OF_FRAMES", "NUMBER_OF_FRAMES-eng") or 0)
            except Exception: return 0
        def text_full(langs):
            ss = [s for s in subs if lang(s) in langs and not forced(s) and s.get("codec_name") in TEXT_SUBS]
            return max(ss, key=n_items) if ss else None
        full = text_full(("rus", "ru"))
        eng = text_full(("eng", "en"))
        if not full and any(lang(s) in ("rus", "ru") and not forced(s) for s in subs):
            self.log("  Дополнение форсов: полные русские субтитры в PGS (картинки) — строки из них получить нельзя")
        ai = c.get("ai_translate", True) and translator_ready()
        if not full and not ai:
            self.log("  Дополнение форсов: нет полных русских текстовых субтитров и не установлен переводчик — пропущено")
            return None
        sc = c.get("subs") or {}
        fsel = [s for s in subs if s["index"] in (sc.get("forced") or []) and s.get("codec_name") in TEXT_SUBS]
        if not fsel:
            ruf = [s for s in subs if lang(s) in ("rus", "ru") and forced(s) and s.get("codec_name") in TEXT_SUBS]
            pick_ = [s for s in ruf if s["index"] == sc.get("ru_forced")] or ruf[:1]
            fsel = pick_
            if fsel:
                self.log(f"  Основа форсов: #{fsel[0]['index']} {tag(fsel[0], 'title') or ''} — к ним добавятся строки "
                         f"на иностранную речь")
        got_subs = {}
        def extract(s, name):
            outp = got_subs.get(s["index"]) or self.p(name)
            if s["index"] not in got_subs:
                code, o = self.runner.run([T["ffmpeg"], "-v", "error", "-y", "-i", c["source"], "-map",
                                           f"0:{s['index']}", "-c:s", "srt", outp], quiet=True)
                if code != 0:
                    return []
            return parse_srt(open(outp, encoding="utf-8", errors="replace").read()) if os.path.exists(outp) else []
        need_s = {x["index"]: x for x in [eng, full] + fsel if x}
        if need_s:
            self.step("mux", "run", "извлечение субтитров (один проход по файлу)")
            cmd_s = [T["ffmpeg"], "-v", "error", "-y", "-i", c["source"]]
            outs = {}
            for i_ in need_s:
                outs[i_] = self.p(f"subs_{i_}.srt")
                cmd_s += ["-map", f"0:{i_}", "-c:s", "srt", outs[i_]]
            code_s, _ = self.runner.run(cmd_s, quiet=True)
            if code_s == 0:
                got_subs.update({i_: f for i_, f in outs.items() if os.path.exists(f)})
        self.step("mux", "run", "поиск непереведённой речи")
        ranges = []
        enr, rur = self.p("en_mix.f32"), self.p("ru_mix.f32")
        if os.path.exists(enr) and os.path.exists(rur):
            ranges = foreign_speech(enr, rur, self.st.get("delays") or [], self.prog, self.runner)
        ranges += [tuple(r) for r in (self.st.get("replace") or {}).get("none_ranges", [])]
        en_lines = extract(eng, "subs_eng.srt") if eng else []
        heard = []
        if en_lines:
            th = getattr(self, "qa_thread", None)
            if th is not None:
                th.join()
            qe, qr = self.p("qa_en.raw"), self.p("qa_ru.raw")
            if os.path.exists(qe) and os.path.exists(qr):
                self.step("mux", "run", "поиск иностранных реплик, слышных в озвучке")
                heard = heard_lines(pcm16(qe), pcm16(qr), en_lines, self.st.get("delays") or [])
                if heard:
                    self.log(f"  В озвучке слышны английские реплики без перевода: {len(heard)}")
                    for a, b, t, cc in heard[:10]:
                        self.log(f"    {fmt_time(a)}  {clean_sub_text(t)[:60]}  ({cc:.2f})")
                ranges += [(a, b) for a, b, _, _ in heard]
        lines = extract(full, "subs_full.srt") if full else []
        side_items, side_regions = [], []
        if en_lines or whisper_ready():
            self.step("mux", "run", "поиск иностранной речи в боковых каналах")
            try:
                side_items, side_regions = side_forced_items(T["ffmpeg"], self.en_src(), c["en"]["index"], en_lines,
                                                             lines, self.runner, self.log, self.prog, work=c["work"])
            except Cancelled:
                raise
            except Exception as ex:
                self.log(f"  ! Поиск речи в боковых каналах не удался: {ex}")
            ranges += [(a, b) for a, b, _ in side_regions]
        if not ranges:
            self.log("  Непереведённой речи не найдено — форсы не дополняются")
            return None
        base = []
        for s in fsel:
            base += extract(s, f"subs_forced_{s['index']}.srt")
        ranges = sorted(ranges)
        self.log("  Места с непереведённой речью: " + ", ".join(f"{fmt_time(a)}–{fmt_time(b)}" for a, b in ranges[:20]))
        picked = []
        for a, b, t in lines:
            dur_l = max(0.01, b - a)
            ov = sum(max(0.0, min(b, r1) - max(a, r0)) for r0, r1 in ranges)
            italic = "<i>" in t or "{\\i1}" in t
            if ov / dur_l >= (0.25 if italic else 0.4):
                picked.append([a, b, t])
        def covered(r0, r1):
            return any(min(r1, x1) - max(r0, x0) > 0.3 * min(r1 - r0, x1 - x0) for x0, x1, _ in lines)
        side_items = [x for x in side_items if any(min(x[1], r1) - max(x[0], r0) > 0 for r0, r1 in ranges)]
        gaps = [(a, b) for a, b in ranges if not covered(a, b)
                and not any(min(b, r1) - max(a, r0) > 0 for r0, r1, _ in side_regions)]
        ai_lines = []
        if gaps:
            if not ai:
                self.log(f"  Мест без русских субтитров: {len(gaps)} — пропущены (перевести их может бесплатный "
                         f"офлайн-переводчик: «Инструменты» → строка «Переводчик Argos» → «Скачать»)")
            else:
                try:
                    ai_lines = self.ai_translate_gaps(gaps, en_lines)
                except Cancelled:
                    raise
                except Exception as ex:
                    self.log(f"  ! Перевод не удался: {ex} — места без субтитров пропущены")
        def dup(x):
            return any(min(x[1], y[1]) - max(x[0], y[0]) > 0.5 * (x[1] - x[0]) for y in base)
        def dup2(x, lst):
            return any(min(x[1], y[1]) - max(x[0], y[0]) > 0.5 * (x[1] - x[0]) for y in lst)
        add_p = [x for x in picked if not dup(x)]
        add_a = [x for x in ai_lines if not dup(x) and not dup2(x, add_p)]
        add_s = [x for x in side_items if not dup(x) and not dup2(x, add_p + add_a)]
        add = add_p + add_a + add_s
        if not add:
            self.log("  Строк для дополнения форсов не нашлось")
            return None
        items = sorted([[a, b, clean_sub_text(t), w] for lst, w in ((base, "форс"), (add_p, "полные субтитры"),
                                                                   (add_a, "перевод"), (add_s, "боковые каналы"))
                        for a, b, t in lst], key=lambda x: x[0])
        items = [x for x in items if x[2]]
        if c.get("subs_edit", True):
            self.step("mux", "wait", "проверьте и поправьте субтитры")
            self.log("  Ожидание проверки субтитров (окно «Субтитры на непереведённую речь»)")
            same = lambda x: os.path.abspath(x or "") == os.path.abspath(c["source"])
            aids = {}
            if same(c.get("ru_src")):
                aids["озвучка"] = stream_order(T["ffprobe"], c["source"], c["ru"]["index"])
            if same(self.en_src()):
                aids["оригинал"] = stream_order(T["ffprobe"], c["source"], c["en"]["index"])
            ed = wait_subs_edit(self.q, self.runner, items, lines or [[a, b, t] for a, b, t in en_lines],
                                {"path": c["source"], "aids": aids})
            self.step("mux", "run")
            if ed is None:
                self.log("  Дополнение форсов пропущено по вашему выбору")
                return None
            if [x[:3] for x in items] != ed:
                self.log(f"  Субтитры поправлены вручную: было {len(items)} строк, стало {len(ed)}")
            items = ed
        else:
            items = [x[:3] for x in items]
        if not items:
            return None
        path = self.p("forced_plus.srt")
        write_srt(items, path)
        src_txt = []
        if picked:
            src_txt.append(f"+{len([x for x in picked if not dup(x)])} строк из полных субтитров "
                           f"«{tag(full, 'title') or '#' + str(full['index'])}»")
        if ai_lines:
            src_txt.append(f"+{len(ai_lines)} строк переведено офлайн-моделью")
        self.log("  Форсы дополнены: " + ", ".join(src_txt) + f" (мест с непереведённой речью: {len(ranges)})")
        for a, b, t in add[:12]:
            self.log(f"    {fmt_time(a)}  {clean_sub_text(t)[:70]!s}")
        return path

    def ai_translate_gaps(self, gaps, en_lines):
        c, T = self.cfg, self.cfg["tools"]
        src = []
        for a, b in gaps:
            ls = [x for x in en_lines if min(b, x[1]) - max(a, x[0]) >= 0.4 * (x[1] - x[0])]
            if ls:
                src += [(x[0], x[1], clean_sub_text(x[2]).replace("\n", " ")) for x in ls]
            elif 1.0 <= b - a <= 20 and whisper_ready():
                wav = self.p(f"asr_{int(a * 10)}.wav")
                t0 = max(0.0, a - 0.3)
                code, o = self.runner.run([T["ffmpeg"], "-v", "error", "-y", "-ss", f"{t0:.3f}", "-i", self.en_src(),
                                           "-map", f"0:{c['en']['index']}", "-t", f"{b - a + 0.6:.3f}",
                                           "-af", "pan=mono|c0=FC,aresample=16000", "-c:a", "pcm_s16le", wav], quiet=True)
                if code == 0:
                    src += [(t0 + x0, t0 + x1, t) for x0, x1, t in whisper_transcribe(wav, self.runner)]
        src = [x for x in src if x[2]]
        if not src:
            self.log(f"  Мест без русских субтитров: {len(gaps)} — текста для перевода нет (ни английских "
                     f"субтитров, ни распознавания речи), пропущены")
            return []
        self.step("mux", "run", f"перевожу {len(src)} строк офлайн-моделью")
        self.log(f"  Перевод офлайн-моделью (Argos Translate en→ru): {len(src)} строк")
        tr = LocalTranslator(self.runner, self.log)
        try:
            ru = tr.translate([t for _, _, t in src])
        finally:
            tr.close()
        out = [[a, b, r] for (a, b, _), r in zip(src, ru) if r]
        for (a, b, e), r in list(zip(src, ru))[:8]:
            self.log(f"    {fmt_time(a)}  {e[:40]}  →  {r[:50]}")
        return out

    def mux(self, thd, out):
        c, T = self.cfg, self.cfg["tools"]
        mk = T["mkvmerge"]
        part = os.path.splitext(out)[0] + ".part" + (os.path.splitext(out)[1] or ".mkv")
        key, mp_ = self.mux_key(thd), self.st.get("mux_part") or {}
        if mp_.get("key") == key and os.path.isfile(part) and os.path.getsize(part) == mp_.get("size"):
            self.plus_added, self.ext_subs_added = bool(mp_.get("plus")), int(mp_.get("ext") or 0)
            self.log("  Фильм уже собран в прошлый раз — осталось поставить его на место")
            self.mux_put(part, out)
            return
        self.st.pop("mux_part", None)
        if os.path.exists(part):
            self.mux_part_drop(part)
        cmd = [mk, "--gui-mode", "-o", part]
        plus = None
        try:
            plus = self.forced_plus()
        except Cancelled:
            raise
        except Exception as ex:
            self.log(f"  ! Дополнение форсов не удалось: {ex}")
        self.step("mux", "run")
        info = c["info"]
        auds = [s["index"] for s in info["streams"] if s.get("codec_type") == "audio"]
        ext_en = self.en_src() != c["source"]
        ext_ru = c["ru_src"] != c["source"]
        add_en, add_ru = c.get("add_en", True), c.get("add_ru", False)
        src_aud = []
        if c["keep_all"]:
            ks = c.get("keep_sel")
            src_aud = [a for a in auds
                       if not (a == c["en"]["index"] and not ext_en and not add_en)
                       and not (a == c["ru"]["index"] and not ext_ru and not add_ru)
                       and (ks is None or a in ks
                            or (a == c["en"]["index"] and not ext_en) or (a == c["ru"]["index"] and not ext_ru))]
        else:
            if add_en and not ext_en:
                src_aud.append(c["en"]["index"])
            if add_ru and not ext_ru:
                src_aud.append(c["ru"]["index"])
        order = ["0:0", "1:0"]
        for i in ((c["en"]["index"] if add_en and not ext_en else None),
                  (c["ru"]["index"] if add_ru and not ext_ru else None)):
            if i is not None and i in src_aud:
                order.append(f"0:{i}")
        keymap, fid = {}, 0
        src_in = c["source"].lower().endswith((".mkv", ".mka", ".mp4", ".m2ts", ".ts", ".mpls"))
        if src_in:
            for a in src_aud:
                keymap[a] = [f"0:{a}"]
            if add_en and not ext_en:
                keymap["en"] = [f"0:{c['en']['index']}"]
            if add_ru and not ext_ru:
                keymap["ru"] = [f"0:{c['ru']['index']}"]
            fid = 1
        keymap["new"] = [f"{fid}:0"]
        fid += 1
        if src_in:
            if not src_aud:
                cmd += ["--no-audio"]
            else:
                if len(src_aud) != len(auds):
                    cmd += ["--audio-tracks", ",".join(str(a) for a in src_aud)]
                for a in src_aud:
                    cmd += ["--default-track-flag", f"{a}:0"]
            sc = c.get("subs")
            if sc and sc.get("all"):
                keep = [i for i in sc["all"] if i in sc["keep"]]
                if not keep:
                    cmd += ["--no-subtitles"]
                else:
                    if len(keep) != len(sc["all"]):
                        cmd += ["--subtitle-tracks", ",".join(str(i) for i in keep)]
                    for i in keep:
                        cmd += ["--forced-display-flag", f"{i}:{1 if i in sc['forced'] else 0}",
                                "--default-track-flag", f"{i}:{1 if (i == sc.get('default') and not plus) else 0}"]
            ex_pre, ex_post = extras_args(mk, c["source"], c.get("extras"))
            cmd += ex_pre + [c["source"]]
        else:
            ex_pre, ex_post = [], []
        if c["en"].get("atmos") or getattr(self, "joc", False):
            D_ = self.st.get("atmos_D") or 0
        elif getattr(self, "dtsx", False):
            D_ = self.st["atmos_D"] if self.st.get("atmos_D") is not None else DTSX_OFFSET
        else:
            D_ = 0
            if not self.en_src().lower().endswith((".thd", ".mlp", ".truehd", ".ac3", ".eac3", ".dts", ".flac")):
                try:
                    D_ = track_start_offset(T["ffmpeg"], self.en_src(), c["en"]["index"], self.runner)
                except Cancelled:
                    raise
                except Exception:
                    D_ = 0
        sync_ms = D_ / 48
        if abs(sync_ms) >= 0.5:
            cmd += ["--sync", f"0:{sync_ms:.0f}"]
        cmd += ["--language", "0:rus", "--track-name", "0:" + getattr(self, "new_title", "Русский Dolby Atmos"),
                "--tags", "0:" + wm_tags_xml(self.cfg["work"]),
                "--default-track-flag", "0:1", thd]
        def add_ext(path, idx, lang):
            nonlocal cmd
            if path.lower().endswith((".thd", ".mlp", ".truehd", ".ac3", ".eac3", ".ec3", ".dts", ".flac", ".wav")):
                cmd += ["--language", f"0:{lang}", "--default-track-flag", "0:0", path]
            else:
                cmd += ["--audio-tracks", str(idx), "--no-video", "--no-subtitles", "--no-chapters",
                        "--no-attachments", "--no-global-tags", "--default-track-flag", f"{idx}:0", path]
        if ext_ru and add_ru:
            pass
        if ext_en and add_en:
            es = self.en_src()
            if es.lower().endswith((".thd", ".mlp", ".truehd")):
                cmd += ["--language", "0:eng", "--default-track-flag", "0:0", es]
                keymap["en"] = [f"{fid}:0"]
            else:
                ei = c["en"]["index"]
                cmd += ["--audio-tracks", str(ei), "--no-video", "--no-subtitles", "--no-chapters",
                        "--no-attachments", "--no-global-tags", "--default-track-flag", f"{ei}:0", es]
                keymap["en"] = [f"{fid}:{ei}"]
            fid += 1
        if ext_ru and add_ru:
            add_ext(c["ru_src"], c["ru"]["index"], "rus")
            raw_ = c["ru_src"].lower().endswith((".thd", ".mlp", ".truehd", ".ac3", ".eac3", ".dts", ".flac", ".wav", ".ec3"))
            keymap["ru"] = [f"{fid}:{0 if raw_ else c['ru']['index']}"]
            fid += 1
        self.ext_subs_added = 0
        for ef in c.get("ext_files") or []:
            if not os.path.exists(ef):
                self.log(f"  ! Нет файла, его не добавить: {ef}")
                continue
            ea = ext_mkvmerge_args(mk, ef)
            if not ea:
                self.log(f"  ! Не удалось прочитать, не добавлен: {ef}")
                continue
            args_, na_, ns_, aid_ = ea
            cmd += args_
            keymap["ext:" + ef] = [f"{fid}:{i}" for i in aid_]
            fid += 1
            self.ext_subs_added += ns_
            self.log(f"  + сторонний файл: {os.path.basename(ef)} — звук {na_}, субтитры {ns_}")
        for es_ in c.get("ext_subs") or []:
            ef = es_.get("path", "")
            ea = ext_mkvmerge_args(mk, ef, "subs", es_.get("forced"), es_.get("default")) if os.path.exists(ef) else None
            if not ea:
                self.log(f"  ! Субтитры не добавлены (нет файла или не прочитать): {ef}")
                continue
            cmd += ea[0]
            fid += 1
            self.ext_subs_added += ea[2]
            self.log(f"  + субтитры из файла: {os.path.basename(ef)}" + (" — принудительные" if es_.get("forced") else "")
                     + (" — по умолчанию" if es_.get("default") else ""))
        self.plus_added = bool(plus)
        if plus:
            cmd += ["--language", "0:rus", "--track-name", "0:Русские (принудительные+)",
                    "--forced-display-flag", "0:1", "--default-track-flag", "0:1", "--sub-charset", "0:UTF-8", plus]
        cmd += ex_post
        if ex_post or ex_pre:
            ex_ = c.get("extras") or {}
            self.log("  Главы: " + {"film": "из фильма", "file": "из файла " + os.path.basename(ex_.get("chapters_file") or ""),
                                    "none": "без глав"}[ex_.get("chapters", "film")] +
                     ";  обложка: " + {"film": "из фильма", "file": os.path.basename(ex_.get("cover_file") or ""),
                                       "none": "без обложки"}[ex_.get("cover", "film")])
        want = c.get("track_order") or []
        if want:
            to_ = ["0:0"] if src_in else []
            for k in list(want) + ["new", "en", "ru"] + list(keymap):
                for x in keymap.get(k, []):
                    if x not in to_:
                        to_.append(x)
            if src_in:
                for a in src_aud:
                    if f"0:{a}" not in to_:
                        to_.append(f"0:{a}")
            cmd += ["--track-order", ",".join(to_)]
        elif src_in:
            cmd += ["--track-order", ",".join(order)]
        cmd = track_meta_apply(cmd, keymap, c.get("track_meta"))

        def on(line):
            m = re.search(r"#GUI#progress\s+(\d+)%", line)
            if m:
                self.prog(int(m.group(1)) / 100, f"{m.group(1)}%")
        try:
            code, outp = self.runner.run(cmd, on_line=on)
            if (code not in (0, 1) or not os.path.exists(part)) and "--tags" in cmd and mux_tags_bad(outp):
                self.log("  ! mkvmerge не принял метку AtmosDub в тегах — собираю без неё (метка в звуке остаётся)")
                code, outp = self.runner.run(wm_strip_tags(cmd), on_line=on)
            if code not in (0, 1) or not os.path.exists(part):
                raise RuntimeError(self.mux_error(part, out, outp))
        except BaseException:
            self.mux_part_drop(part)
            raise
        if code == 1:
            self.log("  mkvmerge: есть предупреждения (обычно безвредны)")
        with self.st_lock:
            self.st["mux_part"] = {"key": key, "size": os.path.getsize(part), "plus": self.plus_added,
                                   "ext": self.ext_subs_added}
            self.save_state()
        self.mux_put(part, out)

    def mux_key(self, thd):
        c, s_ = self.cfg, os.stat(thd)
        k = [thd, s_.st_size, s_.st_mtime_ns, self.st.get("atmos_D"), getattr(self, "new_title", "")] + \
            [c.get(x) for x in ("source", "source_size", "en_src", "ru_src", "out_mkv", "keep_all", "keep_sel", "add_en", "add_ru",
                                "subs", "ext_subs", "ext_files", "extras", "track_order", "track_meta", "forced_plus")]
        return "%08x" % zlib.crc32(json.dumps(k, ensure_ascii=False, default=str, sort_keys=True).encode("utf-8"))

    def mux_put(self, part, out):
        for k in range(6):
            try:
                os.replace(part, out)
                break
            except OSError as ex:
                if k < 5:
                    self.runner.check()
                    time.sleep(1)
                    continue
                raise StopByUser(f"Фильм собран, но на место прежнего не встал: файл занят — скорее всего, открыт в плеере "
                                 f"({ex.strerror or ex}).\n{out}\n\nЗакройте его и нажмите «Продолжить». "
                                 f"Собранный фильм пока здесь:\n{part}")
        self.st.pop("mux_part", None)

    def mux_part_drop(self, part):
        for k in range(10):
            try:
                os.remove(part)
                return
            except FileNotFoundError:
                return
            except OSError as ex:
                if k == 9:
                    self.log(f"  Не удалось удалить недособранный {part}: {ex}")
                time.sleep(0.3)

    def mux_error(self, part, out, outp):
        tail = "\n".join(ln for ln in outp.splitlines() if "#GUI#progress" not in ln)[-1500:]
        free = _free_bytes(os.path.dirname(os.path.abspath(part)))
        if re.search(r"(?i)no space left|not enough space|disk (is )?full|недостаточно места|нет места|не хватает места", tail) or \
                (free is not None and free < 2 ** 26):
            return ("Не хватило места для готового фильма на диске, куда он записывается. Освободите место и нажмите "
                    "«Продолжить» — сделанное не повторяется." +
                    (f"\nНа том же диске лежит прежний фильм ({fmt_size(os.path.getsize(out))}) — он не тронут:\n{out}"
                     if os.path.isfile(out) else "") + "\n\nmkvmerge:\n" + tail[-500:])
        return "mkvmerge не собрал файл:\n" + tail

    def qa(self, fixed):
        T, c = self.cfg["tools"], self.cfg
        dur = self.st["duration"]
        nc, rc, ec = self.p("qa_new.raw"), self.p("qa_ru.raw"), self.p("qa_en.raw")
        refs = self.done("qa_refs", rc, ec)
        self.ffmpeg_progress([T["ffmpeg"], "-y", "-i", fixed, "-af", f"pan=mono|c0=FC,aresample={FS}",
                              "-c:a", "pcm_s16le", "-f", "s16le", nc], dur, 0.0, 0.75 if refs else 0.3)
        if not refs:
            self.ffmpeg_progress([T["ffmpeg"], "-y", "-i", self.dub()[0], "-map", f"0:{self.dub()[1]}",
                                  "-af", f"pan=mono|c0=FC,aresample={FS}", "-c:a", "pcm_s16le", "-f", "s16le", rc],
                                 dur, 0.3, 0.15)
            self.ffmpeg_progress([T["ffmpeg"], "-y", "-i", self.en_src(), "-map", f"0:{c['en']['index']}",
                                  "-af", f"pan=mono|c0=FC,aresample={FS}", "-c:a", "pcm_s16le", "-f", "s16le", ec],
                                 dur, 0.45, 0.3)
        rows = qa_compare(pcm16(nc), pcm16(rc), pcm16(ec), self.st["delays"],
                          lambda f, t: self.prog(0.75 + 0.25 * f, t), self.runner)
        rows, n_ns = qa_rows_ai(rows, c["work"], getattr(self, "ai_lanes", None) or ["C"]) \
            if (c.get("ai_center") or c.get("ai_echo")) else (rows, 0)
        if n_ns:
            self.log(f"  Проверка после DME: окон без речи по разметке ИИ (ни английской, ни русской): {n_ns} — "
                     "не считаются")
        sm = summarize_qa(rows)
        try:
            os.remove(nc)
        except Exception:
            pass
        if not sm:
            return [], ["не нашлось мест с речью для сравнения"]
        med_ru = sm["ru"]
        self.log(f"  Проверка после DME: окон с речью {sm['n']}; центр похож на русский {med_ru:.2f}")
        pr = []
        if med_ru < 0.9:
            pr.append(f"русская речь в центре узнаётся слабо ({med_ru:.2f})")
        return pr, [f"русская речь узнаётся: {med_ru:.2f}"]

    def compare_levels(self, a, b, total, problems, notes):
        T = self.cfg["tools"]
        names = ["FL", "FR", "FC", "LFE", "BL", "BR", "SL", "SR"]
        diffs = {}
        for frac in (0.2, 0.5, 0.8):
            t0 = max(0.0, total * frac)
            lv = []
            for n_, (src, idx) in enumerate((a, b)):
                out = self.p(f"lvl_{n_}.raw")
                try:
                    cmd = [T["ffmpeg"], "-v", "error", "-y", "-ss", f"{t0:.3f}", "-i", src]
                    if idx is not None:
                        cmd += ["-map", f"0:{idx}"]
                    self.runner.run(cmd + ["-t", "30", "-c:a", "pcm_f32le", "-f", "f32le", out], quiet=True)
                    x = np.fromfile(out, dtype="<f4")
                    lv.append(x)
                finally:
                    try: os.remove(out)
                    except Exception: pass
            ch = int(self.cfg["en"].get("channels") or 8)
            if len(lv) == 2 and len(lv[0]) >= ch * 48000 and len(lv[1]) >= ch * 48000:
                L = []
                for x in lv:
                    x = x[:len(x) // ch * ch].reshape(-1, ch).astype(np.float64)
                    L.append(10 * np.log10(np.mean(x * x, axis=0) + 1e-12))
                for k in range(ch):
                    if k == 2 or L[0][k] < -70:
                        continue
                    diffs.setdefault(k, []).append(L[1][k] - L[0][k])
        if not diffs:
            notes.append("громкость каналов сравнить не удалось")
            return
        med = {k: float(np.median(v)) for k, v in diffs.items()}
        notes.append("громкость относительно оригинала: " +
                     ", ".join(f"{names[k]} {d:+.1f} дБ" for k, d in sorted(med.items())))
        bad = {k: d for k, d in med.items() if abs(d) > 1.5}
        changed_here = bool(self.cfg.get("ai_echo") or self.cfg.get("ai_center"))
        if bad and changed_here:
            big = {k: d for k, d in bad.items() if abs(d) > 8}
            what = "ИИ убрал английскую речь и эхо" + (" и вставил русскую" if self.cfg.get("ai_center") else "")
            notes.append(f"громкость этих каналов изменилась ожидаемо — {what}: " +
                         ", ".join(f"{names[k]} {d:+.1f} дБ" for k, d in sorted(bad.items())))
            bad = big
        if bad:
            sur = [k for k in range(4, int(self.cfg["en"].get("channels") or 8)) if k in med]
            att = bool(sur) and all(-4 < med[k] < -2 for k in sur) and not changed_here
            hint = " — похоже, в DME включено «Surround 3 dB attenuation», его надо выключить" if att else ""
            problems.append("громкость каналов отличается от оригинала: " +
                            ", ".join(f"{names[k]} {d:+.1f} дБ" for k, d in sorted(bad.items())) + hint)

    def dme_check(self, fixed, retry_ok=False):
        c = self.cfg
        self.step("qa", "run", "целостность потока")
        problems, notes = [], []
        self._verify_new(fixed, self.runner)
        nv = self.newverify or {}
        if nv.get("error"):
            problems.append("truehdd не смог проверить файл: " + nv["error"][:200])
        else:
            notes.append(f"truehdd: {nv.get('verdict')}, ошибок {nv.get('errors')}")
            if (nv.get("errors") or 0) > 0 or (nv.get("fatal") or 0) > 0 or "NON" in (nv.get("verdict") or "").upper():
                problems.append(f"truehdd обнаружил ошибки в файле DME ({nv.get('verdict')})")
            if nv.get("no_atmos"):
                problems.append("в файле DME нет Atmos (16-канальной презентации)")
            dur = self.st.get("duration")
            if nv.get("duration") and dur:
                notes.append(f"длина {fmt_time(nv['duration'])}, у оригинала {fmt_time(dur)}")
                if abs(nv["duration"] - dur) > 0.2:
                    problems.append(f"длина файла DME отличается от оригинала на {abs(nv['duration'] - dur):.2f} с "
                                    "(проверьте Start/End в DME)")
            want = (self.st.get("pres", {}).get("3") or {}).get("dialnorm")
            if nv.get("dialnorm") is not None and want is not None:
                notes.append(f"уровень диалога {nv['dialnorm']} dBFS (в оригинале {want})")
                if int(nv["dialnorm"]) != int(want):
                    problems.append(f"уровень диалога (Dialogue normalization) {nv['dialnorm']} вместо {want} — "
                                    "громкость будет другой")
        if np is not None:
            self.step("qa", "run", "громкость каналов")
            self.compare_levels((self.en_src(), None if self.en_src().lower().endswith((".thd", ".mlp")) else c["en"]["index"]), (fixed, None),
                                self.st.get("duration") or 0, problems, notes)
            if c["qa"]:
                self.step("qa", "run", "русская речь в центре")
                if self.qa_thread:
                    self.qa_thread.join()
                pr, nt = self.qa(fixed)
                problems += pr; notes += nt
                self.speech_check(fixed, None, problems, notes)
        for n_ in notes:
            self.log("  " + n_)
        for p_ in problems:
            self.log("  ⚠ " + p_)
        a_pr = []
        ra_ = self.p("film_ru.atmos")
        if not c["qa"]:
            self.step("atmoscheck", "skip", "проверка выключена")
        elif not (os.path.exists(ra_) and os.path.exists(self.p("film_ru.atmos.audio"))):
            self.step("atmoscheck", "skip", "мастера уже нет")
        else:
            self.step("atmoscheck", "run", "разбор готовой дорожки")
            chk = self.p("atmos_check")
            os.makedirs(chk, exist_ok=True)
            a_nt = []
            try:
                a_pr, a_nt = atmos_identity(c["tools"], ra_, fixed, chk, self.runner, self.log, self.prog,
                                            locate16=self.p("en_mix.f32"))
            except Cancelled:
                raise
            except Exception as ex:
                a_nt = [f"Atmos по объектам: не проверено ({ex})"]
            finally:
                shutil.rmtree(chk, ignore_errors=True)
            for n_ in a_nt:
                self.log("  " + n_)
            for p_ in a_pr:
                self.log("  ⚠ " + p_)
            if a_pr:
                self.step("atmoscheck", "warn", a_pr[0][:80])
            else:
                sm_ = next((x for x in a_nt if "худшее" in x or "перераспредел" in x), "")
                m_ = re.search(r"худшее ([\d.,-]+)", sm_)
                self.step("atmoscheck", "ok", (f"объекты совпадают, сходство от {m_.group(1)}" if m_ else
                                               ("сравнено суммарно" if "перераспредел" in sm_ else "не проверено")))
        only_dn = bool(problems) and all(p_.startswith("уровень диалога") for p_ in problems)
        if only_dn and retry_ok:
            self.log("  ⟳ DME закодировал дорожку с неверным уровнем диалога (пресет не применился) — "
                     "повторное кодирование")
            self.step("qa", "warn", "неверный уровень диалога — повторное кодирование")
            with self.st_lock:
                for k in ("dme", "strip", "newverify"):
                    if k in self.st["done"]:
                        self.st["done"].remove(k)
                self.st.pop("fixed", None); self.st.pop("encoded", None)
                self.save_state()
            if fixed and os.path.exists(fixed):
                try: os.remove(fixed)
                except Exception: pass
            return "retry"
        if problems or a_pr:
            if problems:
                self.step("qa", "warn", problems[0][:80])
            else:
                self.step("qa", "ok", "целый, Atmos, громкость и речь в порядке")
            problems = problems + a_pr
            if not self.ask("Файл из DME с замечаниями",
                            "Проверка файла из Dolby Media Encoder нашла:\n\n• " + "\n• ".join(problems) +
                            "\n\nСобрать MKV всё равно?\n\n«Да» — собрать как есть.\n"
                            "«Нет» — остановиться. Продолжить потом: кнопка «Продолжить» в главном окне "
                            "(и в окне сэмпла), DME закодирует заново."):
                with self.st_lock:
                    for k in ("dme", "strip", "newverify"):
                        if k in self.st["done"]:
                            self.st["done"].remove(k)
                    self.st.pop("fixed", None); self.st.pop("encoded", None)
                    self.save_state()
                raise StopByUser("остановлено после проверки файла из DME")
        else:
            self.step("qa", "ok", "целый, Atmos, громкость и речь в порядке")
        self.mark("dmecheck")

    def cleanup(self):
        smp_ = is_sample_dir(os.path.dirname(os.path.abspath(self.cfg["work"])))
        for name in (JOC_DME, JOC_DME + ".audio", "film_ru.atmos.audio", JOC_JOURNAL, "film.atmos.audio", "en_mix.f32", "ru_mix.f32", "eng.thd",
                     "film_ru_clean.thd", "qa_new.raw", "qa_ru.raw", "qa_en.raw", "master_center.f32",
                     "subs_full.srt", "forced_plus.srt", "dme_preset.json", RU_UPMIX):
            if smp_ and name in ("film_ru.atmos.audio", JOC_JOURNAL, RU_UPMIX):
                continue
            f = self.p(name)
            if os.path.exists(f) and f not in (self.cfg["source"], self.en_src()):
                try:
                    os.remove(f)
                    self.log(f"  Удалён {name}")
                except Exception:
                    pass
        cloud_kept_drop(self.cfg["work"])
        if smp_:
            cloud_kept_drop(os.path.dirname(os.path.abspath(self.cfg["work"])))
        import glob as _glob
        for f in _glob.glob(os.path.join(self.cfg["work"], "subs_*.srt")):
            try: os.remove(f)
            except Exception: pass
        enc = self.st.get("encoded")
        if enc and os.path.exists(enc) and os.path.dirname(enc) == self.cfg["work"]:
            try:
                os.remove(enc); self.log(f"  Удалён {os.path.basename(enc)}")
            except Exception:
                pass


def timecode_prefix(path):
    with open(path, "rb") as f:
        head = f.read(65536)
    i = head.find(b"\xf8\x72\x6f\xba")
    if i < 4:
        raise RuntimeError("В файле от энкодера не найдено начало потока TrueHD")
    return i - 4


def strip_timecode(src, dst, progress, runner):
    with open(src, "rb") as f:
        head = f.read(65536)
    i = head.find(b"\xf8\x72\x6f\xba")
    if i < 4:
        raise RuntimeError("В файле от энкодера не найдено начало потока TrueHD")
    cut = i - 4
    total = os.path.getsize(src) - cut
    with open(src, "rb") as fi, open(dst, "wb") as fo:
        fi.seek(cut)
        done = 0
        while True:
            runner.check()
            b = fi.read(16 << 20)
            if not b:
                break
            fo.write(b)
            done += len(b)
            progress(done / total, fmt_size(done))
    return cut
