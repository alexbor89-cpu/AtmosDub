# -*- coding: utf-8 -*-


AI_DIR = os.path.join(TOOLS, "ai")
NONE_SEL = "— не выбрано (одна дорожка, без склейки) —"
ARGOS_INDEX = "https://raw.githubusercontent.com/argosopentech/argospm-index/main/index.json"
ARGOS_FALLBACK = "https://argos-net.com/v1/translate-en_ru-1_9.argosmodel"
WHISPER_MODEL_URL = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo-q8_0.bin"
WHISPER_MODEL_NAME = WHISPER_MODEL_URL.rsplit("/", 1)[1]
WHISPER_REPO = "lemonade-sdk/whisper.cpp-rocm"
WHISPER_TAG_FALLBACK = "v1.8.4"
WHISPER_ASSET = (r"^whisper-v\d+\.\d+\.\d+-windows-{kind}-x64\.zip$" if IS_WIN else
                 r"^whisper-v\d+\.\d+\.\d+-linux-{kind}-x86_64\.tar\.gz$")
WHISPER_ASSET_NAME = "whisper-{tag}-windows-{kind}-x64.zip" if IS_WIN else "whisper-{tag}-linux-{kind}-x86_64.tar.gz"


def _find_file(root, names=(), suffix=None):
    if not os.path.isdir(root):
        return None
    best = None
    for d, _, fs in os.walk(root):
        for f in fs:
            fl = f.lower()
            if (names and fl in names) or (suffix and fl.endswith(suffix)):
                p = os.path.join(d, f)
                if best is None or os.path.getsize(p) > os.path.getsize(best):
                    best = p
    return best


def find_mt_model():
    spm = _find_file(os.path.join(AI_DIR, "argos"), names=("sentencepiece.model",))
    if spm and os.path.isdir(os.path.join(os.path.dirname(spm), "model")):
        return os.path.dirname(spm)
    return None


def find_whisper():
    return _find_file(os.path.join(AI_DIR, "whisper"), names=("whisper-cli.exe", "whisper-cli", "main.exe"))


def find_whisper_cpu():
    return _find_file(os.path.join(AI_DIR, "whisper_cpu"), names=("whisper-cli.exe", "whisper-cli"))


_WHISPER_WHOLE = {}


def whisper_model_whole(path):
    try:
        st_ = os.stat(path)
    except OSError:
        return False
    key = (path, st_.st_size, st_.st_mtime_ns)
    if key not in _WHISPER_WHOLE:
        _WHISPER_WHOLE[key] = _ggml_whole(path, st_.st_size)
    return _WHISPER_WHOLE[key]


def _ggml_whole(path, size):
    types = {0: (1, 4), 1: (1, 2), 2: (32, 18), 3: (32, 20), 6: (32, 22), 7: (32, 24), 8: (32, 34)}
    try:
        with open(path, "rb") as f:
            rd = lambda n: struct.unpack(f"<{n}i", f.read(4 * n))
            if f.read(4) != b"lmgg":
                return False
            rd(11)
            n_mel, n_fft = rd(2)
            f.seek(4 * n_mel * n_fft, 1)
            for _ in range(rd(1)[0]):
                f.seek(rd(1)[0], 1)
            k = 0
            while f.tell() < size:
                nd, ln, ty = rd(3)
                dims = rd(nd)
                if ty not in types:
                    return True
                f.seek(ln + math.prod(dims) // types[ty][0] * types[ty][1], 1)
                k += 1
            return k > 0 and f.tell() == size
    except Exception:
        return False


def find_whisper_model():
    d = os.path.join(AI_DIR, "models")
    cur = os.path.join(d, WHISPER_MODEL_NAME)
    if whisper_model_whole(cur):
        return cur
    old = [p for p in (os.path.join(d, f) for f in (os.listdir(d) if os.path.isdir(d) else ()))
           if p != cur and p.lower().endswith(".bin") and whisper_model_whole(p)]
    return max(old, key=os.path.getsize, default=None)


def _has_ct2():
    try:
        import importlib.util
        return importlib.util.find_spec("ctranslate2") is not None
    except Exception:
        return False


def translator_ready():
    return bool(find_mt_model() and _has_ct2())


def whisper_ready():
    return bool((find_whisper() or find_whisper_cpu()) and find_whisper_model())


def dir_swap(new, dst):
    old = dst + ".old"
    if os.path.isdir(old):
        if os.path.isdir(dst):
            shutil.rmtree(old, ignore_errors=True)
        else:
            os.rename(old, dst)
    if os.path.isdir(dst):
        os.rename(dst, old)
    try:
        os.rename(new, dst)
    except Exception:
        if os.path.isdir(old) and not os.path.isdir(dst):
            os.rename(old, dst)
        raise
    shutil.rmtree(old, ignore_errors=True)


def files_swap(pairs):
    done = []
    try:
        for src, dst in pairs:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst + ".new")
        for _, dst in pairs:
            old = dst + ".old"
            if os.path.exists(old) and os.path.exists(dst):
                os.remove(old)
            had = os.path.exists(dst)
            if had:
                os.rename(dst, old)
            done.append((dst, had))
            os.rename(dst + ".new", dst)
    except Exception:
        for dst, had in reversed(done):
            try:
                if had:
                    os.replace(dst + ".old", dst)
                elif os.path.exists(dst):
                    os.remove(dst)
            except Exception:
                pass
        raise
    finally:
        for _, dst in pairs:
            for x in [dst + ".new"] + ([dst + ".old"] if os.path.exists(dst) else []):
                try:
                    os.remove(x)
                except OSError:
                    pass


def http_download(url, dst, progress, log, title=""):
    import urllib.request
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = dst + ".part"
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "AtmosDub"}), timeout=60) as r:
        total = int(r.headers.get("Content-Length") or 0)
        log(f"Скачиваю {title or os.path.basename(dst)}" + (f" ({fmt_size(total)})" if total else "") + "…")
        got = 0
        with open(tmp, "wb") as f:
            while True:
                b = r.read(1 << 20)
                if not b:
                    break
                f.write(b); got += len(b)
                if total:
                    progress(got / total)
    if total and got != total:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise RuntimeError(f"{title or os.path.basename(dst)}: файл скачался не целиком ({fmt_size(got)} из "
                           f"{fmt_size(total)}) — связь оборвалась, повторите")
    os.replace(tmp, dst)
    return dst


def _unzip(arc, dst):
    import zipfile
    import tarfile
    os.makedirs(dst, exist_ok=True)
    if zipfile.is_zipfile(arc):
        with zipfile.ZipFile(arc) as z:
            z.extractall(dst)
    else:
        with tarfile.open(arc) as t:
            try:
                t.extractall(dst, filter="data")
            except TypeError:
                t.extractall(dst)
    try:
        os.remove(arc)
    except Exception:
        pass


def argos_latest():
    import urllib.request
    idx = json.loads(urllib.request.urlopen(urllib.request.Request(ARGOS_INDEX, headers={"User-Agent": "AtmosDub"}),
                                            timeout=30).read().decode())
    cand = [p for p in idx if p.get("from_code") == "en" and p.get("to_code") == "ru" and p.get("links")]
    p = max(cand, key=lambda p: _vtuple(p.get("package_version", "")))
    return p.get("package_version", ""), p["links"][0], "en_ru.argosmodel"


def argos_local():
    d = find_mt_model()
    try:
        return json.load(open(os.path.join(d, "metadata.json"), encoding="utf-8")).get("package_version") if d else None
    except Exception:
        return None


def download_translator(progress, log, force=False):
    if not _has_ct2():
        log("Установка движка перевода CTranslate2…")
        rc_, out_ = pip_target(["ctranslate2"], no_deps=True, log=log)
        if not _has_ct2():
            raise RuntimeError("не удалось поставить ctranslate2:\n" + out_[-600:])
    if not find_mt_model() or (force and is_newer(argos_latest()[0], argos_local())):
        url = ARGOS_FALLBACK
        try:
            import urllib.request
            idx = json.loads(urllib.request.urlopen(urllib.request.Request(ARGOS_INDEX, headers={"User-Agent": "AtmosDub"}),
                                                    timeout=30).read().decode())
            cand = [p for p in idx if p.get("from_code") == "en" and p.get("to_code") == "ru" and p.get("links")]
            if cand:
                url = max(cand, key=lambda p: p.get("package_version", ""))["links"][0]
        except Exception:
            pass
        arc = http_download(url, os.path.join(AI_DIR, "en_ru.argosmodel"), progress, log, "модель перевода en→ru")
        new_ = os.path.join(AI_DIR, "argos_new")
        shutil.rmtree(new_, ignore_errors=True)
        try:
            _unzip(arc, new_)
            spm_ = _find_file(new_, names=("sentencepiece.model",))
            if not spm_ or not os.path.isdir(os.path.join(os.path.dirname(spm_), "model")):
                raise RuntimeError("в скачанной модели нет sentencepiece.model / model")
            dir_swap(new_, os.path.join(AI_DIR, "argos"))
        finally:
            shutil.rmtree(new_, ignore_errors=True)
    log("Переводчик готов: " + find_mt_model())
    return find_mt_model()


def whisper_latest():
    pats = {k: re.compile(WHISPER_ASSET.format(kind=k)) for k in ("vulkan", "cpu")}
    try:
        rels = _gh_releases(WHISPER_REPO)
    except Exception:
        rels = []
    for r in rels:
        found = {}
        for a in r.get("assets", []):
            for k, p in pats.items():
                if p.match(a["name"]):
                    found[k] = (a["browser_download_url"], a["name"])
        if len(found) == 2:
            return r["tag_name"], found
    tag = WHISPER_TAG_FALLBACK
    names = {k: WHISPER_ASSET_NAME.format(tag=tag, kind=k) for k in pats}
    return tag, {k: (f"https://github.com/{WHISPER_REPO}/releases/download/{tag}/{n}", n) for k, n in names.items()}


def download_whisper(progress, log):
    ver, A = whisper_latest()
    st = _vers_load().get("whisper") or ""
    if not find_whisper() or not find_whisper_cpu() or not st.startswith("v") or is_newer(ver, st):
        pairs_ = [(os.path.join(AI_DIR, sub + "_new"), os.path.join(AI_DIR, sub), kind)
                  for kind, sub in (("vulkan", "whisper"), ("cpu", "whisper_cpu"))]
        try:
            for new_, _, kind in pairs_:
                url, fn = A[kind]
                shutil.rmtree(new_, ignore_errors=True)
                arc = os.path.join(AI_DIR, fn)
                try:
                    http_download(url, arc, progress, log,
                                  f"whisper.cpp {ver} ({'видеокарта, Vulkan' if kind == 'vulkan' else 'процессор'})")
                    _unzip(arc, new_)
                finally:
                    try:
                        os.remove(arc)
                    except OSError:
                        pass
                if not _find_file(new_, names=("whisper-cli.exe", "whisper-cli")):
                    raise RuntimeError(f"в архивах whisper.cpp нет whisper-cli{EXE}")
            for new_, dst_dir, _ in pairs_:
                dir_swap(new_, dst_dir)
        finally:
            for new_, _, _ in pairs_:
                shutil.rmtree(new_, ignore_errors=True)
        if not IS_WIN:
            for e in (find_whisper(), find_whisper_cpu()):
                try:
                    os.chmod(e, os.stat(e).st_mode | 0o755)
                except OSError:
                    pass
        _vers_save("whisper", ver)
        _WHISPER_GPU_BAD[0] = False
    dst = os.path.join(AI_DIR, "models", WHISPER_MODEL_NAME)
    if not whisper_model_whole(dst):
        http_download(WHISPER_MODEL_URL, dst, progress, log, "модель распознавания речи large-v3-turbo (~870 МБ)")
        if not whisper_model_whole(dst):
            try:
                os.remove(dst)
            except OSError:
                pass
            raise RuntimeError("модель распознавания речи скачалась не целиком — повторите")
    for f in os.listdir(os.path.dirname(dst)):
        p = os.path.join(os.path.dirname(dst), f)
        if f != WHISPER_MODEL_NAME and f.lower().endswith(".bin") and os.path.isfile(p):
            try:
                os.remove(p)
                log(f"Удалена прежняя модель распознавания: {f}")
            except OSError:
                pass
    log("Распознавание речи готово")
    return dst


class SentencePiece:

    def __init__(self, path):
        data = open(path, "rb").read()
        self.pieces, self.scores, self.types = [], [], []
        self.model_type, self.add_prefix, self.unk = 1, True, "<unk>"
        for fn, wt, val in self._fields(data):
            if fn == 1 and wt == 2:
                p, sc, ty = "", 0.0, 1
                for f2, w2, v2 in self._fields(val):
                    if f2 == 1:
                        p = v2.decode("utf-8", "replace")
                    elif f2 == 2 and w2 == 5:
                        sc = struct.unpack("<f", v2)[0]
                    elif f2 == 3:
                        ty = v2
                self.pieces.append(p); self.scores.append(sc); self.types.append(ty)
            elif fn == 2 and wt == 2:
                for f2, w2, v2 in self._fields(val):
                    if f2 == 3 and w2 == 0:
                        self.model_type = v2
            elif fn == 3 and wt == 2:
                for f2, w2, v2 in self._fields(val):
                    if f2 == 3 and w2 == 0:
                        self.add_prefix = bool(v2)
        self.vocab = {}
        for i, (p, t) in enumerate(zip(self.pieces, self.types)):
            if t in (1, 4) and p not in self.vocab:
                self.vocab[p] = i
            if t == 2:
                self.unk = p
        self.maxlen = max((len(p) for p in self.vocab), default=1)
        self.min_score = min(self.scores) if self.scores else -10.0

    @staticmethod
    def _fields(b):
        i, n = 0, len(b)
        while i < n:
            key, i = SentencePiece._varint(b, i)
            fn, wt = key >> 3, key & 7
            if wt == 0:
                v, i = SentencePiece._varint(b, i)
            elif wt == 1:
                v, i = b[i:i + 8], i + 8
            elif wt == 2:
                ln, i = SentencePiece._varint(b, i)
                v, i = b[i:i + ln], i + ln
            elif wt == 5:
                v, i = b[i:i + 4], i + 4
            else:
                raise ValueError("неизвестный формат sentencepiece.model")
            yield fn, wt, v

    @staticmethod
    def _varint(b, i):
        r = s = 0
        while True:
            c = b[i]; i += 1
            r |= (c & 0x7F) << s; s += 7
            if not c & 0x80:
                return r, i

    def normalize(self, text):
        import unicodedata
        t = unicodedata.normalize("NFKC", text)
        t = " ".join(t.split())
        if self.add_prefix:
            t = " " + t
        return t.replace(" ", "▁")

    def encode(self, text):
        s = self.normalize(text)
        if self.model_type == 2:
            return self._bpe(s)
        n = len(s)
        best = [(-1e18, -1)] * (n + 1)
        best[0] = (0.0, 0)
        for i in range(n):
            if best[i][0] <= -1e18:
                continue
            got = False
            for j in range(i + 1, min(n, i + self.maxlen) + 1):
                k = self.vocab.get(s[i:j])
                if k is not None:
                    got = True
                    sc = best[i][0] + self.scores[k]
                    if sc > best[j][0]:
                        best[j] = (sc, i)
            if not got or best[i + 1][0] <= -1e18:
                sc = best[i][0] + self.min_score - 10
                if sc > best[i + 1][0]:
                    best[i + 1] = (sc, i)
        out, j = [], n
        while j > 0:
            i = best[j][1]
            p = s[i:j]
            out.append(p if p in self.vocab else self.unk)
            j = i
        return out[::-1]

    def _bpe(self, s):
        parts = list(s)
        while len(parts) > 1:
            bi, bs = -1, -1e18
            for i in range(len(parts) - 1):
                k = self.vocab.get(parts[i] + parts[i + 1])
                if k is not None and self.scores[k] > bs:
                    bi, bs = i, self.scores[k]
            if bi < 0:
                break
            parts[bi:bi + 2] = [parts[bi] + parts[bi + 1]]
        return [p if p in self.vocab else self.unk for p in parts]

    @staticmethod
    def decode(tokens):
        return "".join(tokens).replace("▁", " ").strip()


class LocalTranslator:

    def __init__(self, runner, log):
        import ctranslate2
        d = find_mt_model()
        self.sp = SentencePiece(os.path.join(d, "sentencepiece.model"))
        self.tr = ctranslate2.Translator(os.path.join(d, "model"), device="cpu",
                                         intra_threads=max(1, min(8, (os.cpu_count() or 4))))

    def translate(self, lines):
        out = []
        for k in range(0, len(lines), 16):
            chunk = [self.sp.encode(t.replace("\n", " ")) for t in lines[k:k + 16]]
            res = self.tr.translate_batch(chunk, beam_size=4, max_decoding_length=256)
            out += [self.sp.decode(r.hypotheses[0]) for r in res]
        return out

    def close(self):
        self.tr = None


_WHISPER_GPU_BAD = [False]
_WHISPER_LD0 = [None]


def _whisper_env(exe):
    if IS_WIN:
        return
    if _WHISPER_LD0[0] is None:
        _WHISPER_LD0[0] = os.environ.get("LD_LIBRARY_PATH", "")
    root = exe
    while os.path.dirname(root) != AI_DIR and os.path.dirname(root) != root:
        root = os.path.dirname(root)
    dirs = sorted({d for d, _, fs in os.walk(root) for f in fs if ".so" in f} | {os.path.dirname(exe)})
    old = [x for x in _WHISPER_LD0[0].split(os.pathsep) if x and x not in dirs]
    os.environ["LD_LIBRARY_PATH"] = os.pathsep.join(dirs + old)


def whisper_transcribe(wav, runner):
    model = find_whisper_model()
    base = os.path.splitext(wav)[0]
    srt = base + ".srt"
    thr = str(max(1, min(16, os.cpu_count() or 4)))
    gpu, cpu = find_whisper(), find_whisper_cpu()
    tries = ([(gpu, [])] if gpu and not _WHISPER_GPU_BAD[0] else []) + \
            [(e, ["-ng"]) for e in dict.fromkeys(x for x in (cpu, gpu) if x)]
    o = ""
    for exe, extra in tries:
        try:
            os.remove(srt)
        except OSError:
            pass
        _whisper_env(exe)
        code, o = runner.run([exe, "-m", model, "-f", wav, "-l", "en", "-osrt", "-of", base, "-np", "-t", thr] + extra,
                             quiet=True)
        if code == 0 and os.path.exists(srt):
            break
        if not extra:
            _WHISPER_GPU_BAD[0] = True
            runner.log("  whisper: видеокарта не запустилась — распознавание на процессоре")
    else:
        raise RuntimeError("whisper: " + o[-300:])
    return [(a, b, t.strip()) for a, b, t in parse_srt(open(srt, encoding="utf-8", errors="replace").read()) if t.strip()]


def heard_lines(en_c, ru_c, en_lines, delays, thr=0.45):
    bounds = [(t, int(round(d / 3))) for t, d in delays] or [(0, 0)]
    def lag_at(t):
        L = bounds[0][1]
        for b, d in bounds:
            if b <= t:
                L = d
        return L
    M = int(0.08 * FS)
    res = []
    for a, b, txt in en_lines:
        if b - a < 0.8:
            continue
        L = lag_at(a)
        i0, i1 = int(a * FS), int(b * FS)
        j0, j1 = i0 - L - M, i1 - L + M
        if j0 < 0 or j1 > len(ru_c) or i1 > len(en_c):
            continue
        x = bandfilt(en_c[i0:i1].astype(np.float64), 300, 3400)
        if float(np.sqrt(np.mean(x ** 2))) < 30:
            continue
        y = bandfilt(ru_c[j0:j1].astype(np.float64), 300, 3400)
        s, cc, _ = xlag(x, y, M)
        if cc >= thr:
            res.append((a, b, txt, cc))
    return res
