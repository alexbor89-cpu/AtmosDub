# -*- coding: utf-8 -*-

def run_mkvinfo(args):
    path = os.path.join(HERE, "app", "mkvinfo_plus.py")
    emb = globals().get("EMBEDDED_FILES") or {}
    if "mkvinfo_plus.py" in emb:
        code, path = emb["mkvinfo_plus.py"], "mkvinfo_plus.py"
    else:
        code = open(path, encoding="utf-8").read()
    sys.argv = ["mkvinfo_plus"] + list(args)
    exec(compile(code, path, "exec"), {"__name__": "__main__", "__file__": path})
