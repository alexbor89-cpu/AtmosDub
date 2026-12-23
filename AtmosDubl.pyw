# -*- coding: utf-8 -*-
import sys, os
_d = os.path.normcase(os.path.dirname(os.path.realpath(__file__)))
sys.path[:] = [p for p in sys.path if p and os.path.normcase(os.path.realpath(p)) != _d]

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.join(HERE, "app")

PARTS = [
    "settings.py", "runner.py", "tracks.py", "channels.py", "truehdd.py", "dme.py", "bluray.py",
    "player.py", "ai_models.py", "tools_update.py", "kim_vk_src.py", "mdx_vk_src.py", "ai_bandit.py", "zluda.py", "moments.py", "atmos.py", "cavern.py", "dtsx.py", "mixes.py", "follow.py", "torrent.py",
    "side_speech.py", "single_track.py", "duck.py", "audio_only.py", "speech.py", "sync.py", "qa.py", "joc_phase.py", "pipeline.py", "colab.py", "modal_cloud.py", "server_cloud.py", "analyze.py",
    "about.py", "gui.py", "mkvinfo.py", "room3d.py", "atmos_view.py", "compare.py", "trackinfo.py",
]


INCLUDE_RE = r"^[ \t]*#@include[ \t]+(\S+).*$"


def expand_includes(text, read):
    import re
    def one(m):
        t = expand_includes(read(m.group(1)), read)
        return t[:-1] if t.endswith("\n") else t
    return re.sub(INCLUDE_RE, one, text, flags=re.M)


def load_program():
    ns = {"__name__": "atmosdub", "__file__": os.path.abspath(__file__), "__builtins__": __builtins__}
    for name in PARTS:
        path = os.path.join(APP_DIR, name)
        with open(path, encoding="utf-8") as f:
            src = expand_includes(f.read(), lambda n: open(os.path.join(APP_DIR, n), encoding="utf-8").read())
        import linecache
        linecache.cache[path] = (len(src), None, src.splitlines(True), path)
        code = compile(src, path, "exec")
        exec(code, ns)
    return ns


def show_start_error(text):
    try:
        import tkinter as tk
        from tkinter import messagebox
        r = tk.Tk()
        r.withdraw()
        messagebox.showerror("AtmosDub не запустился", text[-3000:])
        r.destroy()
    except Exception:
        print(text, file=sys.stderr)


BUNDLE_HEAD = '''# -*- coding: utf-8 -*-
"""
AtmosDub {ver} — вся программа одним файлом (части из папки app сжаты внутри: lzma + base85, без комментариев и
пояснений;
номера строк те же, что в исходниках).
Авторы: Samick и Claude (ИИ-помощник Anthropic).
Запуск: двойной клик (нужен Python 3 для Windows). Рядом можно положить папки tools и lib —
иначе нужные программы найдутся на компьютере или скачаются в «Инструментах».
Собран из AtmosDubl.pyw командой «AtmosDubl.pyw --bundle»; править — исходники в папке app.
"""
# модули Python — только свои: файл json.py, оказавшийся рядом с программой, не должен исполниться
import sys, os
_d = os.path.normcase(os.path.dirname(os.path.realpath(__file__)))
sys.path[:] = [p for p in sys.path if p and os.path.normcase(os.path.realpath(p)) != _d]
import json

PARTS = {parts!r}
# _DATA — только номер версии в прежней упаковке (zlib + base64): по нему версии до 1.46.0 проверяют скачанное
# обновление. Сама программа — в _PACK.
_DATA = (
{stub}
)
_PACK = (
{data}
)


INCLUDE_RE = r"^[ \\t]*#@include[ \\t]+(\\S+).*$"


def expand_includes(text, read):
    import re
    def one(m):
        t = expand_includes(read(m.group(1)), read)
        return t[:-1] if t.endswith("\\n") else t
    return re.sub(INCLUDE_RE, one, text, flags=re.M)


def load_program():
    import linecache, lzma, base64
    files = json.loads(lzma.decompress(base64.b85decode(_PACK)).decode("utf-8"))
    ns = {{"__name__": "atmosdub", "__file__": os.path.abspath(__file__), "__builtins__": __builtins__,
          "EMBEDDED_FILES": files}}
    for name in PARTS:
        src = expand_includes(files[name], files.__getitem__)
        fn = "AtmosDub{ver}/" + name
        linecache.cache[fn] = (len(src), None, src.splitlines(True), fn)
        exec(compile(src, fn, "exec"), ns)
    return ns
'''


def strip_comments(text):
    import io, re, tokenize
    lines = text.split("\n")
    for head in ("", "if 1:\n"):
        try:
            toks = list(tokenize.generate_tokens(io.StringIO(head + text).readline))
            break
        except Exception:
            toks = None
    if toks is None:
        return text
    for t in toks:
        r = t.start[0] - (1 if head else 0)
        if t.type == tokenize.COMMENT and r >= 1 and not re.match(INCLUDE_RE, lines[r - 1]):
            lines[r - 1] = lines[r - 1][:t.start[1]].rstrip()
    return "\n".join(lines)


def _is_doc(node):
    import ast
    return isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)


def strip_docs(text):
    import ast
    for head in ("", "if 1:\n"):
        try:
            tree = ast.parse(head + text)
            break
        except SyntaxError:
            tree = None
    if tree is None:
        return text
    k = 1 if head else 0
    lines = text.split("\n")
    for node in ast.walk(tree):
        for field in ("body", "orelse", "finalbody"):
            body = getattr(node, field, None)
            if not isinstance(body, list):
                continue
            docs = [x for x in body if _is_doc(x)]
            for x in docs:
                a, b = x.lineno - 1 - k, x.end_lineno - 1 - k
                raw_a, raw_b = lines[a].encode("utf-8"), lines[b].encode("utf-8")
                if raw_a[:x.col_offset].strip() or raw_b[x.end_col_offset:].strip():
                    continue
                lines[a:b + 1] = [""] * (b + 1 - a)
                if len(docs) == len(body) and x is docs[0]:
                    lines[a] = " " * x.col_offset + "pass"
    return "\n".join(lines)


def code_tree(text):
    import ast
    tree = ast.parse(text)
    for node in ast.walk(tree):
        for field in ("body", "orelse", "finalbody"):
            body = getattr(node, field, None)
            if isinstance(body, list) and body:
                setattr(node, field, [x for x in body if not _is_doc(x)] or [ast.Pass()])
    return ast.dump(tree)


def build_bundle(out_dir=None):
    import json, zlib, lzma, base64, re, ast
    files = {}
    names = PARTS + ["mkvinfo_plus.py"]
    while names:
        name = names.pop(0)
        if name in files:
            continue
        with open(os.path.join(APP_DIR, name), encoding="utf-8") as f:
            files[name] = f.read()
        names += re.findall(INCLUDE_RE, files[name], re.M)
    ver = re.search(r'^VERSION = "([^"]+)"', files["settings.py"], re.M).group(1)
    small = {n: strip_docs(strip_comments(t)) for n, t in files.items()}
    for name in PARTS + ["mkvinfo_plus.py"]:
        try:
            same = code_tree(expand_includes(files[name], files.__getitem__)) == \
                code_tree(expand_includes(small[name], small.__getitem__))
        except Exception:
            same = False
        if not same:
            for n in [name] + re.findall(INCLUDE_RE, files[name], re.M):
                small[n] = files[n]
    lines = lambda b: "\n".join(f'    "{b[i:i + 100]}"' for i in range(0, len(b), 100))
    pack = lzma.compress(json.dumps(small, ensure_ascii=False).encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)
    data = lines(base64.b85encode(pack).decode())
    stub = lines(base64.b64encode(zlib.compress(json.dumps({"settings.py": f'VERSION = "{ver}"\n'}).encode(), 9)).decode())
    me = open(os.path.abspath(__file__), encoding="utf-8").read()
    tail = me[me.index("def show_start_error"):]
    main_ = "\nif __name__ == " + '"__main__":\n'
    tail = tail[:tail.index("BUNDLE_HEAD = ")] + tail[tail.rindex(main_) + 1:]
    tail = tail.replace('    elif sys.argv[1:2] == ["--bundle"]:\n        print(build_bundle())\n', "")
    tail = tail.replace("части программы из папки app", "программу")
    lab = re.search(r'^VERSION_LABEL = "([^"]+)"', files["settings.py"], re.M)
    text = BUNDLE_HEAD.format(ver=(f"{lab.group(1)} ({ver})" if lab and lab.group(1) != ver else ver), parts=PARTS, data=data, stub=stub) + "\n\n" + tail
    out = os.path.join(out_dir or HERE, f"AtmosDub{ver}.pyw")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return out


APP_SUM = "92bf06e9c9cd437119c305e9d69f3f783d945629fce3268c9b4e8d2e2f9058ab"


def app_sum(folder):
    import hashlib
    h = hashlib.sha256()
    for n in sorted(os.listdir(folder)):
        p = os.path.join(folder, n)
        if n == "__pycache__":
            continue
        h.update(n.encode("utf-8") + b"\0")
        if os.path.isfile(p):
            with open(p, "rb") as f:
                h.update(f.read().replace(b"\r\n", b"\n") + b"\0")
    return h.hexdigest()


def first_run():
    import json, lzma, base64, shutil, subprocess, traceback
    me = os.path.abspath(__file__)
    if sys.argv[1:] or os.path.basename(HERE).startswith("Исходники") or os.path.exists(os.path.join(HERE, ".git")) \
            or os.path.exists(os.path.join(HERE, "ПРОЕКТ.md")):
        return False
    tmp = os.path.join(HERE, "сборка.tmp")
    moved = []
    win = None
    try:
        import tkinter as tk
        win = tk.Tk()
        win.title("AtmosDub — первый запуск")
        win.resizable(False, False)
        tk.Label(win, text="Собираю программу в один файл. Это делается один раз и займёт до минуты…",
                 padx=30, pady=25).pack()
        win.update()
    except Exception:
        pass
    try:
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(tmp)
        built = build_bundle(tmp)
        text = open(built, encoding="utf-8").read()
        compile(text, built, "exec")
        pack = {}
        exec(text[text.index("_PACK = ("):text.index("\n)\n", text.index("_PACK = (")) + 3], pack)
        files = json.loads(lzma.decompress(base64.b85decode(pack["_PACK"])).decode("utf-8"))
        for name in PARTS:
            compile(expand_includes(files[name], files.__getitem__), name, "exec")
        out = os.path.join(HERE, os.path.basename(built))
        same = app_sum(APP_DIR) == APP_SUM
        keep, n = os.path.join(tmp, "исходники") if same else os.path.join(HERE, "Исходники"), 1
        while os.path.exists(keep):
            n += 1
            keep = os.path.join(HERE, f"Исходники {n}")
        os.replace(built, out)
        os.makedirs(keep)
        for src in (APP_DIR, me):
            dst = os.path.join(keep, os.path.basename(src))
            os.rename(src, dst)
            moved.append((dst, src))
    except Exception:
        for dst, src in reversed(moved):
            try:
                os.rename(dst, src)
            except OSError:
                pass
        try:
            os.makedirs(os.path.join(HERE, "logs"), exist_ok=True)
            with open(os.path.join(HERE, "logs", "сборка_не_удалась.txt"), "w", encoding="utf-8") as f:
                f.write(traceback.format_exc())
        except OSError:
            pass
        return False
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        try:
            win.destroy()
        except Exception:
            pass
    try:
        import tkinter as tk
        from tkinter import messagebox
        r = tk.Tk()
        r.withdraw()
        messagebox.showinfo("AtmosDub", f"Программа собрана в один файл: {os.path.basename(out)}\n\nДальше запускайте "
                            "его. " + ("Исходники удалены: для работы они не нужны, скачать их можно снова." if same else
                                       f"Исходники изменены, поэтому не удалены: они в папке «{os.path.basename(keep)}»."))
        r.destroy()
    except Exception:
        print("Программа собрана:", out)
    subprocess.Popen([sys.executable, out], cwd=HERE)
    return True


if __name__ == "__main__" and first_run():
    sys.exit(0)


if __name__ == "__main__":
    try:
        program = load_program()
    except Exception:
        import traceback
        show_start_error("Не удалось загрузить части программы из папки app:\n\n" + traceback.format_exc())
        sys.exit(1)
    if sys.argv[1:2] == ["--mkvinfo"]:
        program["run_mkvinfo"](sys.argv[2:])
    elif sys.argv[1:2] == ["--atmosview"]:
        program["run_atmos_view"](sys.argv[2:])
    elif sys.argv[1:2] == ["--compare"]:
        program["run_compare"](sys.argv[2:])
    elif sys.argv[1:2] == ["--trackinfo"]:
        program["run_trackinfo"](sys.argv[2:])
    elif sys.argv[1:2] == ["--bundle"]:
        print(build_bundle())
    else:
        try:
            program["main_gui"](sys.argv[1:])
        except Exception:
            import traceback
            tb = traceback.format_exc()
            try:
                os.makedirs(os.path.join(HERE, "logs"), exist_ok=True)
                with open(os.path.join(HERE, "logs", "сбой_запуска.txt"), "w", encoding="utf-8") as f:
                    try:
                        f.write(f"{program['time'].strftime('%Y-%m-%d %H:%M:%S')} — {program['version_line']()}; "
                                f"{program['version_env']()}\n")
                    except Exception:
                        pass
                    f.write(tb)
            except Exception:
                pass
            show_start_error("Сбой в окне программы:\n\n" + tb)
            sys.exit(1)
