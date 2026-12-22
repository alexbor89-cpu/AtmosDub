# -*- coding: utf-8 -*-


FF_FORMATS = ("matroska,webm,mov,mp4,m4a,mpegts,mpeg,mpegvideo,avi,asf,flv,live_flv,ogg,rm,mxf,gxf,nut,dv,wtv,ivf,obu,"
              "hevc,h264,vc1,m4v,av1,aac,ac3,eac3,ac4,truehd,mlp,dts,dtshd,mp3,flac,wav,w64,caf,aiff,au,amr,ape,tak,tta,"
              "wv,mpc,mpc8,dsf,iff,voc,loas,spdif,oma,codec2,srt,ass,webvtt,sup,vobsub,microdvd,subviewer,subviewer1,"
              "mpl2,mpsub,sami,realtext,jacosub,stl,tedcaptions,vplayer,pjs,aqtitle,scc,ffmetadata,image2,png_pipe,"
              "jpeg_pipe,webp_pipe,bmp_pipe,gif,mjpeg,vvc,iamf,yuv4mpegpipe,tiff_pipe")


def ffprobe_json(ffprobe, path):
    r = subprocess.run([ffprobe, "-v", "error", "-format_whitelist", FF_FORMATS, "-show_format", "-show_streams", "-of", "json", path],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NOWIN)
    if r.returncode != 0:
        e_ = r.stderr.decode("utf-8", "replace")
        if "not on whitelist" in e_.lower():
            raise RuntimeError("Формат файла не поддерживается: это плейлист со ссылками или неизвестный формат, а не "
                               "фильм и не звуковая дорожка.")
        raise RuntimeError("ffprobe не смог прочитать файл:\n" + e_)
    return json.loads(r.stdout.decode("utf-8", "replace"))


def audio_holes(ffprobe, path, streams=None, min_gap=0.03, timeout=1800):
    if os.path.splitext(path)[1].lower() not in (".mkv", ".mka", ".mp4", ".m4a", ".mov", ".webm", ".ts", ".m2ts"):
        return {}
    r = subprocess.run([ffprobe, "-v", "error", "-select_streams", "a", "-show_entries",
                        "packet=stream_index,pts_time,duration_time", "-of", "csv=p=0", path],
                       stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NOWIN, timeout=timeout)
    last, out = {}, {}
    for ln in r.stdout.decode("utf-8", "replace").splitlines():
        f = ln.split(",")
        if len(f) < 3:
            continue
        try:
            si, t, d = int(f[0]), float(f[1]), float(f[2] or 0)
        except ValueError:
            continue
        if streams is not None and si not in streams:
            continue
        if si in last:
            gap = t - last[si]
            if gap > min_gap:
                out.setdefault(si, []).append((t, gap))
        last[si] = max(last.get(si, -1e9), t + d)
    return out


def audio_holes_text(holes, names=None, limit=8):
    lines = []
    for si, hs in sorted(holes.items()):
        nm = (names or {}).get(si, f"дорожка {si}")
        pts = ", ".join(f"{fmt_time(t)} ({g:.2f} с)" for t, g in hs[:limit]) + (f" и ещё {len(hs) - limit}" if len(hs) > limit else "")
        lines.append(f"{nm}: {len(hs)} — {pts}")
    return lines


EXT_FILE_TYPES = [("Звук", "*.mka *.mkv *.mp4 *.m4a *.ac3 *.eac3 *.ec3 *.dts *.thd *.mlp *.flac *.wav "
                           "*.aac *.opus *.mp3"),
                  ("Все файлы", "*.*")]
EXT_SUB_TYPES = [("Субтитры", "*.srt *.ass *.ssa *.sup *.idx *.vtt *.mks *.mkv"), ("Все файлы", "*.*")]


def ext_lang_guess(path):
    n = os.path.basename(path).lower()
    if re.search(r"(^|[^a-zа-я])(rus|ru|russian)([^a-zа-я]|$)|рус", n):
        return "rus"
    if re.search(r"(^|[^a-z])(eng|en|english)([^a-z]|$)", n):
        return "eng"
    return None


def ext_file_tracks(mkvmerge, path):
    try:
        r = subprocess.run([mkvmerge, "-J", path], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           creationflags=NOWIN, timeout=120)
        j = json.loads(r.stdout.decode("utf-8", "replace") or "{}")
    except Exception:
        return []
    out = []
    for t in j.get("tracks") or []:
        if t.get("type") not in ("audio", "subtitles"):
            continue
        pr = t.get("properties") or {}
        lang = pr.get("language") or "und"
        out.append({"id": t.get("id"), "type": t["type"], "codec": t.get("codec") or "",
                    "lang": lang if lang != "und" else (ext_lang_guess(path) or "und"),
                    "lang_set": lang not in ("und", ""), "name": pr.get("track_name") or "",
                    "ch": pr.get("audio_channels")})
    return out


def _is_utf8(path):
    try:
        with open(path, "rb") as fh:
            b = fh.read(4 << 20)
        b.decode("utf-8")
        return True
    except UnicodeDecodeError as ex:
        return ex.start >= len(b) - 3
    except Exception:
        return False


def ext_mkvmerge_args(mkvmerge, path, kind="audio", forced=False, default=False):
    tr = ext_file_tracks(mkvmerge, path)
    if kind == "audio":
        tr = [t for t in tr if t["type"] == "audio"]
    elif kind == "subs":
        tr = [t for t in tr if t["type"] == "subtitles"]
    if not tr:
        return None
    a_ids = [t["id"] for t in tr if t["type"] == "audio"]
    s_ids = [t["id"] for t in tr if t["type"] == "subtitles"]
    args = ["--no-video", "--no-chapters", "--no-attachments", "--no-global-tags", "--no-buttons"]
    args += ["--audio-tracks", ",".join(map(str, a_ids))] if a_ids else ["--no-audio"]
    args += ["--subtitle-tracks", ",".join(map(str, s_ids))] if s_ids else ["--no-subtitles"]
    txt_sub = path.lower().endswith((".srt", ".ass", ".ssa", ".vtt")) and _is_utf8(path)
    for t in tr:
        sub_ = t["type"] == "subtitles"
        args += ["--default-track-flag", f"{t['id']}:{1 if (sub_ and default) else 0}"]
        if sub_:
            args += ["--forced-display-flag", f"{t['id']}:{1 if forced else 0}"]
        if not t["lang_set"] and t["lang"] != "und":
            args += ["--language", f"{t['id']}:{t['lang']}"]
        if t["type"] == "subtitles" and txt_sub:
            args += ["--sub-charset", f"{t['id']}:UTF-8"]
    return args + [path], len(a_ids), len(s_ids), a_ids


def track_order_args(want, keymap, video="0:0"):
    if not want:
        return []
    to_ = [video] if video else []
    for k in list(want) + list(keymap):
        for x in keymap.get(k, []):
            if x not in to_:
                to_.append(x)
    return ["--track-order", ",".join(to_)] if len(to_) > 1 else []


_MKV_FILE_OPTS = {"-o", "--output", "--chapters", "--attach-file", "--attach-file-once", "--global-tags", "--tags",
                  "--timestamps", "--timecodes", "--cue-sheet", "--segmentinfo", "--track-tags"}
TRACK_LANGS = ("rus", "eng", "ukr", "bel", "kaz", "deu", "fra", "spa", "ita", "jpn", "kor", "chi", "und")


def track_meta_apply(cmd, keymap, meta):
    if not meta or not keymap or not (meta.get("default") is not None or meta.get("lang")):
        return list(cmd)
    by_f = {}
    for k, lst in keymap.items():
        for x in lst:
            f_, _, t_ = str(x).partition(":")
            try:
                by_f.setdefault(int(f_), {}).setdefault(int(t_), []).append(str(k))
            except ValueError:
                continue
    dflt = meta.get("default")
    dflt = None if dflt is None else str(dflt)
    langs = {str(k): v for k, v in (meta.get("lang") or {}).items() if v}
    out, fid = [], 0
    for n, tok in enumerate(cmd):
        prev = cmd[n - 1] if n else ""
        is_in = n > 0 and prev not in _MKV_FILE_OPTS and not str(tok).startswith("-") and tok != "+" \
            and os.path.isfile(str(tok))
        if is_in:
            for tid, ks in sorted(by_f.get(fid, {}).items()):
                if dflt is not None:
                    out += ["--default-track-flag", f"{tid}:{1 if dflt in ks else 0}"]
                lg = next((langs[k] for k in ks if k in langs), None)
                if lg:
                    out += ["--language", f"{tid}:{lg}"]
            fid += 1
        out.append(tok)
    return out


CHAPTER_TYPES = [("Главы", "*.xml *.txt *.mkv *.mka *.mks"), ("Все файлы", "*.*")]
COVER_TYPES = [("Картинка", "*.jpg *.jpeg *.png"), ("Все файлы", "*.*")]


def film_extras(mkvmerge, path):
    out = {"chapters": 0, "cover": [], "attachments": 0}
    try:
        r = subprocess.run([mkvmerge, "-J", path], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           creationflags=NOWIN, timeout=120)
        j = json.loads(r.stdout.decode("utf-8", "replace") or "{}")
    except Exception:
        return out
    out["chapters"] = sum(int(c.get("num_entries") or 0) for c in j.get("chapters") or [])
    att = j.get("attachments") or []
    out["attachments"] = len(att)
    out["cover"] = [a.get("id") for a in att
                    if str(a.get("content_type", "")).startswith("image/")
                    and os.path.splitext(str(a.get("file_name", "")).lower())[0] in ("cover", "small_cover",
                                                                                      "cover_land", "small_cover_land")]
    return out


def extras_args(mkvmerge, src, ex):
    ex = ex or {}
    pre, post = [], []
    ch, cv = ex.get("chapters", "film"), ex.get("cover", "film")
    if ch in ("file", "none"):
        pre += ["--no-chapters"]
        if ch == "file" and ex.get("chapters_file") and os.path.exists(ex["chapters_file"]):
            post += ["--chapters", ex["chapters_file"]]
    if cv in ("file", "none"):
        ids = film_extras(mkvmerge, src)["cover"] if mkvmerge else []
        if ids:
            pre += ["--attachments", "!" + ",".join(str(i) for i in ids)]
        f_ = ex.get("cover_file") or ""
        if cv == "file" and f_ and os.path.exists(f_):
            ext_ = os.path.splitext(f_)[1].lower()
            png = ext_ == ".png"
            post += ["--attachment-name", "cover.png" if png else "cover.jpg",
                     "--attachment-mime-type", "image/png" if png else "image/jpeg", "--attach-file", f_]
    return pre, post


def ext_file_label(mkvmerge, path, tracks=None, kind=None):
    tr = ext_file_tracks(mkvmerge, path) if tracks is None else tracks
    if kind == "audio":
        tr = [t for t in tr if t["type"] == "audio"]
    elif kind == "subs":
        tr = [t for t in tr if t["type"] == "subtitles"]
    if not tr:
        return f"[{os.path.basename(path)}]  — не удалось прочитать"
    parts = []
    for t in tr:
        d = t["codec"] + (f" {t['ch']} кан." if t.get("ch") else "")
        parts.append(("звук " if t["type"] == "audio" else "субтитры ") + d +
                     (f" [{t['lang']}]" if t["lang"] != "und" else "") + (f" «{t['name']}»" if t["name"] else ""))
    return f"[{os.path.basename(path)}]  " + "; ".join(parts)


def tag(st, *names):
    t = {k.lower(): v for k, v in (st.get("tags") or {}).items()}
    for n in names:
        if n.lower() in t:
            return t[n.lower()]
    return None


NO_CENTER = {"mono", "stereo", "2.1", "quad", "quad(side)", "downmix"}


def ru_is_stereo(t):
    return bool(t) and not t.get("has_center") and int(t.get("channels") or 0) == 2


def audio_tracks(info):
    tr = []
    for s in info.get("streams", []):
        if s.get("codec_type") != "audio":
            continue
        codec = s.get("codec_name", "?")
        prof = s.get("profile") or ""
        name = {"truehd": "TrueHD", "eac3": "E-AC-3", "ac3": "AC-3", "dts": "DTS",
                "flac": "FLAC", "aac": "AAC", "opus": "Opus"}.get(codec, codec)
        if "Atmos" in prof:
            name += " Atmos"
        if codec == "dts" and prof:
            name = prof
        ch = s.get("channels", 0)
        lay = s.get("channel_layout") or ""
        lang = re.sub(r"[^A-Za-z0-9-]", "", tag(s, "language") or "")[:16] or "und"
        title = tag(s, "title") or ""
        tr.append({
            "index": s["index"], "codec": codec, "profile": prof, "channels": ch, "layout": lay,
            "lang": lang, "title": title, "atmos": codec == "truehd" and "Atmos" in prof,
            "joc": codec == "eac3" and "Atmos" in prof,

            "dtsx": codec == "dts" and "DTS:X" in prof,
            "has_center": ch >= 3 and lay not in NO_CENTER,
            "default": bool((s.get("disposition") or {}).get("default")),
            "bytes": int(tag(s, "NUMBER_OF_BYTES", "NUMBER_OF_BYTES-eng") or 0),
            "label": f"#{s['index']}  [{lang}]  {name} {lay or str(ch)+'ch'}" + (f"  «{title}»" if title else ""),
        })
    return tr


def sub_tracks(info):
    out = []
    for s in info.get("streams", []):
        if s.get("codec_type") != "subtitle":
            continue
        lang = re.sub(r"[^A-Za-z0-9-]", "", tag(s, "language") or "")[:16] or "und"
        title = tag(s, "title") or ""
        disp = s.get("disposition") or {}
        tl = title.lower()
        forced = bool(disp.get("forced")) or "forced" in tl or "форс" in tl or "принуд" in tl
        codec = {"hdmv_pgs_subtitle": "PGS", "subrip": "SRT", "ass": "ASS", "dvd_subtitle": "VobSub",
                 "mov_text": "MP4 text", "webvtt": "WebVTT"}.get(s.get("codec_name"), s.get("codec_name", "?"))
        out.append({"index": s["index"], "lang": lang, "title": title, "codec": codec, "forced": forced,
                    "default": bool(disp.get("default")),
                    "label": f"#{s['index']}  [{lang}]  {codec}" + (f"  «{title}»" if title else "")})
    return out


def _words(t):
    return {w for w in re.findall(r"[a-zа-яё0-9]+", (t or "").lower())
            if len(w) >= 3 and w not in ("forced", "форсированные", "форс", "принудительные", "rus", "русские",
                                         "русский", "subs", "sub", "full", "полные", "sdh")}


def subs_preset(subs, ru_title=""):
    keep = []
    ru_f = [t for t in subs if t["forced"] and t["lang"] in ("rus", "ru")]
    note = ""
    if len(ru_f) > 1:
        ws = _words(ru_title)
        match = [t for t in ru_f if ws & _words(t["title"])]
        ru_f = match[:1]
        if not match:
            note = f"несколько русских форсов ({len([t for t in subs if t['forced'] and t['lang'] in ('rus', 'ru')])}) — выберите сами"
    return {"keep": keep, "forced": [], "default": None, "all": [t["index"] for t in subs], "note": note,
            "ru_forced": ru_f[0]["index"] if ru_f else None}


class TrackPair:

    def __init__(self, cb_a, cb_b, fmt_a, fmt_b, on_change=None):
        self.cb, self.fmt = [cb_a, cb_b], [fmt_a, fmt_b]
        self.tracks, self.src, self.sel, self.view = [[], []], [None, None], [None, None], [[], []]
        self.on_change = on_change
        for k in (0, 1):
            self.cb[k].bind("<<ComboboxSelected>>", lambda e, k=k: self._picked(k))

    @staticmethod
    def _key(t, src):
        return (os.path.abspath(t.get("src") or src or ""), t["index"]) if t else None

    def _conflict(self, k, t):
        o = 1 - k
        return t is not None and self.sel[o] is not None and self._key(t, self.src[k]) == self._key(self.sel[o], self.src[o])

    def set_tracks(self, k, tracks, src, pick=None):
        self.tracks[k], self.src[k] = list(tracks), src
        if pick not in self.tracks[k]:
            pick = self.tracks[k][0] if self.tracks[k] else None
        if self._conflict(k, pick):
            pick = next((t for t in self.tracks[k] if not self._conflict(k, t)), None)
        self.sel[k] = pick
        self.render()

    def render(self):
        for k in (0, 1):
            self.view[k] = list(self.tracks[k])
            self.cb[k]["values"] = [self.fmt[k](t) for t in self.view[k]] + [NONE_SEL]
            if self.sel[k] in self.view[k]:
                self.cb[k].current(self.view[k].index(self.sel[k]))
            elif self.tracks[k]:
                self.sel[k] = None
                self.cb[k].current(len(self.view[k]))
            else:
                self.sel[k] = None
                self.cb[k].set("")

    def _picked(self, k):
        i = self.cb[k].current()
        self.sel[k] = self.view[k][i] if 0 <= i < len(self.view[k]) else None
        if self.sel[k] is not None and self.sel[1 - k] is not None and \
                self._key(self.sel[k], self.src[k]) == self._key(self.sel[1 - k], self.src[1 - k]):
            self.sel[1 - k] = None
        self.render()
        if self.on_change:
            self.on_change()

    def get(self, k):
        return self.sel[k]

    def set(self, k, t):
        self.sel[k] = t if t in self.tracks[k] else None
        if self.sel[k] is not None and self._conflict(k, self.sel[k]):
            self.sel[1 - k] = None
        self.render()

    def set_label(self, k, label):
        self.set(k, next((t for t in self.tracks[k] if t["label"] == label), None) if label else None)


def subs_args(sc):
    if not sc or not sc.get("all"):
        return []
    keep = [i for i in sc["all"] if i in sc["keep"]]
    if not keep:
        return ["--no-subtitles"]
    a = []
    if len(keep) != len(sc["all"]):
        a += ["--subtitle-tracks", ",".join(str(i) for i in keep)]
    for i in keep:
        a += ["--forced-display-flag", f"{i}:{1 if i in sc['forced'] else 0}",
              "--default-track-flag", f"{i}:{1 if i == sc.get('default') else 0}"]
    return a


def subs_summary(subs, cfg):
    if not subs:
        return "в файле нет субтитров"
    by = {t["index"]: t for t in subs}
    k = len(cfg["keep"])
    parts = [f"оставить {k} из {len(subs)}"]
    if cfg["forced"]:
        parts.append("принудительные: " + ", ".join(f"#{i} {by[i]['lang']}" for i in cfg["forced"] if i in cfg["keep"]))
    d = cfg["default"]
    parts.append(f"по умолчанию: #{d} {by[d]['lang']}" if d is not None and d in cfg["keep"] else "по умолчанию: нет")
    if cfg.get("note"):
        parts.append("⚠ " + cfg["note"])
    return ";  ".join(parts)



LOSSLESS = ("truehd", "flac", "pcm_s16le", "pcm_s24le", "pcm_s32le", "pcm_bluray", "alac")
VOICEOVER = re.compile(r"\b(mvo|avo|dvo|vo)\b|многоголос|одноголос|двухголос|закадр|любительск", re.I)


def track_meta(info, idx):
    s = next((x for x in info.get("streams", []) if x.get("index") == idx), {}) if info else {}
    codec, prof = s.get("codec_name", "?"), s.get("profile") or ""
    lossless = codec in LOSSLESS or "MA" in prof or "Lossless" in prof
    br = 0
    for v in (s.get("bit_rate"), tag(s, "BPS", "BPS-eng")):
        try:
            br = int(v); break
        except Exception:
            pass
    d = tag(s, "DURATION", "DURATION-eng")
    dur = None
    if d:
        try:
            h_, m_, x_ = d.split(":"); dur = int(h_) * 3600 + int(m_) * 60 + float(x_)
        except Exception:
            pass
    if dur is None:
        try:
            dur = float(s.get("duration") or (info or {}).get("format", {}).get("duration") or 0) or None
        except Exception:
            dur = None
    name = {"truehd": "Dolby TrueHD", "eac3": "Dolby Digital Plus", "ac3": "Dolby Digital", "dts": prof or "DTS",
            "flac": "FLAC", "aac": "AAC", "opus": "Opus"}.get(codec, codec.upper())
    return {"codec": codec, "name": name, "lossless": lossless, "atmos": "Atmos" in prof,
            "channels": s.get("channels", 0), "layout": s.get("channel_layout") or "",
            "bitrate": br, "rate": int(s.get("sample_rate") or 0),
            "bits": int(s.get("bits_per_raw_sample") or 0) or {"s32": 24, "s32p": 24, "s16": 16, "s16p": 16}.get(
                s.get("sample_fmt", ""), 0),
            "dur": dur, "lang": tag(s, "language") or "und", "title": tag(s, "title") or ""}


def merge_verdict(en, ru, me, mr):
    why, level = [], "good"
    def worse(l):
        nonlocal level
        order = ["good", "little", "none", "impossible"]
        if order.index(l) > order.index(level):
            level = l
    if not en.get("has_center"):
        worse("impossible"); why.append("У оригинала нет центрального канала — некуда вставлять русскую речь.")
    if not ru.get("has_center"):
        if ru_is_stereo(ru):
            why.append("Озвучка в стерео: программа разложит её на 5.1 и выделит русский голос сама. Из стерео голос "
                       "выделяется чуть хуже, чем из центра 5.1.")
        else:
            worse("impossible"); why.append("У озвучки нет центрального канала и это не стерео — неоткуда взять "
                                            "русскую речь.")
    if me["lang"] in ("rus", "ru") and mr["lang"] in ("eng", "en"):
        worse("none"); why.append("Похоже, языки перепутаны: в «Оригинале» русская дорожка, а в «Озвучке» английская.")
    if VOICEOVER.search(mr["title"]):
        worse("none"); why.append("Озвучка похожа на закадровый перевод — под русским голосом в центре слышен "
                                  "оригинал, он попадёт в результат.")
    made_here = bool(re.search(r"\bv\d+\b|AtmosDub", mr["title"] or "")) or (mr["title"] or "") == "Русский Dolby Atmos"
    if me["atmos"] and en.get("atmos") and mr["atmos"]:
        worse("none")
        why.append("Озвучка уже в Dolby Atmos" + (" (похоже, сделана AtmosDub)" if made_here else "") +
                   " — объекты, верхние каналы и эффекты в ней уже есть. Повторная склейка ничего не добавит, "
                   "а звук ещё раз пройдёт через разложение и Dolby Media Encoder.")
    elif me["atmos"] and en.get("atmos"):
        why.append("Оригинал в Dolby Atmos — объекты, верхние каналы и эффекты сохранятся, русская речь встанет в центр.")
    elif en.get("joc"):
        worse("little"); why.append("Оригинал — DD+ с Atmos: объекты из него взять нельзя, останется основа "
                                    f"{me['layout'] or me['channels']}, без верхних каналов.")
    elif dtsx_objects(en):

        why.append("Оригинал в DTS:X — объекты раскроет dtsx-decode: объекты, верхние каналы и эффекты сохранятся, "
                   "русская речь встанет в центр; результат — Dolby TrueHD Atmos.")
    else:
        if track_dtsx(en):
            why.append("Оригинал в DTS:X: без dtsx-decode объекты не сохранятся, останется основа "
                       f"{me['layout'] or me['channels']} («Инструменты» → «dtsx-decode» → «Скачать»).")
        if mr["lossless"] and not me["lossless"]:
            worse("none"); why.append(f"Озвучка лучше оригинала: {mr['name']} без потерь против {me['name']} со сжатием. "
                                      "Музыка и эффекты возьмутся из худшей дорожки.")
        elif not me["lossless"] and not mr["lossless"] and me["bitrate"] and mr["bitrate"]:
            r_ = me["bitrate"] / mr["bitrate"]
            if r_ < 0.8 and me["channels"] <= mr["channels"]:
                worse("none"); why.append(f"Оригинал хуже озвучки по битрейту ({me['bitrate'] // 1000} против "
                                          f"{mr['bitrate'] // 1000} кбит/с).")
            elif r_ < 1.3 and me["channels"] <= mr["channels"]:
                worse("little"); why.append("Дорожки почти одинаковые по качеству — разницы на слух не будет, "
                                            "а звук пережмётся ещё раз.")
        if me["channels"] > mr["channels"]:
            why.append(f"Оригинал {me['layout'] or me['channels']} против {mr['layout'] or mr['channels']} у озвучки — "
                       "больше каналов.")
        if me["lossless"] and not mr["lossless"]:
            why.append(f"Оригинал без потерь ({me['name']}) — фон будет чище, чем в озвучке.")
    if me["dur"] and mr["dur"] and abs(me["dur"] - mr["dur"]) > 5:
        ratio = max(me["dur"], mr["dur"]) / min(me["dur"], mr["dur"])
        if abs(ratio - 25 / 23.976) < 0.004:
            worse("none"); why.append("Озвучка, похоже, с PAL-версии (25 к/с): длина отличается на ~4 %, "
                                      "речь будет уплывать.")
        else:
            worse("little"); why.append(f"Длина отличается на {abs(me['dur'] - mr['dur']):.0f} с — другая версия "
                                        "фильма (монтаж, заставки), речь может разъехаться.")
    if en.get("atmos") or dtsx_objects(en):
        res = "Dolby TrueHD Atmos (кодирование в Dolby Media Encoder)"
        size = None
    else:
        codec, _, _, ftitle = out_format(en)
        res = ftitle + {"ac3": ", 640 кбит/с", "eac3": ", 1024 кбит/с", "flac": ", без потерь", "truehd_dme": ", без потерь (DME)"}.get(codec, "")
        br = {"ac3": 640000, "eac3": 1024000}.get(codec, 48000 * 24 * me["channels"] * 0.6)
        size = (me["dur"] or 0) * br / 8
    if me["atmos"] and en.get("atmos"):
        size = None
    result = res + (f", около {fmt_size(size)}" if size else "")
    advice = {"good": "Склеивайте — выигрыш заметный.",
              "little": "Можно, но выигрыш небольшой.",
              "none": "Склеивать не стоит — лучше оставить озвучку как есть.",
              "impossible": "Выберите другие дорожки."}[level]
    if not why:
        why.append("Обе дорожки подходят.")
    return level, why, result, advice


RANK = {"truehd": 6, "dts": 5, "flac": 5, "pcm_s24le": 5, "pcm_s16le": 4, "eac3": 3, "ac3": 2}


def pick_defaults(tracks):
    atm = [t for t in tracks if t["atmos"]]
    en = next((t for t in atm if t["lang"] in ("eng", "en")), atm[0] if atm else None)
    if not en:
        ch = [t for t in tracks if t["has_center"] and t["lang"] not in ("rus", "ru")]
        ch.sort(key=lambda t: (t["lang"] in ("eng", "en"), RANK.get(t["codec"], 1), t["channels"]), reverse=True)
        en = ch[0] if ch else None
    ru_c = [t for t in tracks if t["has_center"] and not t["atmos"] and t["lang"] in ("rus", "ru")]
    if not ru_c:
        ru_c = [t for t in tracks if ru_is_stereo(t) and t["lang"] in ("rus", "ru")]
    ru = (next((t for t in ru_c if "dub" in t["title"].lower() or "дубл" in t["title"].lower()), None)
          or next((t for t in ru_c if t["default"]), None)
          or (ru_c[0] if ru_c else None))
    return en, ru


def fmt_time(sec):
    sec = max(0, float(sec))
    return f"{int(sec // 3600)}:{int(sec % 3600 // 60):02d}:{sec % 60:05.2f}"


SPLICE_PAD = 10.0


def fmt_ms(sec):
    ms = int(round(max(0.0, float(sec)) * 1000))
    return f"{ms // 3600000}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d}.{ms % 1000:03d}"


def fmt_dur_short(sec):
    sec = max(0, int(sec))
    h, m, s_ = sec // 3600, sec // 60 % 60, sec % 60
    return f"{h}:{m:02d}:{s_:02d}" if h else f"{m}:{s_:02d}"


def fmt_size(b):
    b = float(b)
    for u in ("Б", "КБ", "МБ", "ГБ", "ТБ"):
        if b < 1024 or u == "ТБ":
            return f"{b:.1f} {u}"
        b /= 1024


PRECUT_MIN_START = 180
PRECUT_PAD_A, PRECUT_PAD_B = 60.0, 15.0


def _split_range(arg):
    try:
        a_s, b_s = arg.split(":", 1)[1].split("-", 1)

        def sec(x):
            x = x.strip()
            if x.endswith("s"):
                return float(x[:-1])
            p = [float(t) for t in x.split(":")]
            while len(p) < 3:
                p.insert(0, 0.0)
            return p[0] * 3600 + p[1] * 60 + p[2]
        return sec(a_s), sec(b_s)
    except Exception:
        return None


def fast_precut(runner, tools, src, cmd, log, prog=lambda f, t="": None):
    try:
        if "--split" not in cmd or not str(src).lower().endswith((".mkv", ".mk3d", ".webm")):
            return None
        ab = _split_range(cmd[cmd.index("--split") + 1])
        if not ab or ab[0] < PRECUT_MIN_START:
            return None
        a, b = ab
        info = ffprobe_json(tools["ffprobe"], src)
        streams = [s for s in info.get("streams") or [] if s.get("codec_type") in ("video", "audio", "subtitle")
                   and not (s.get("disposition") or {}).get("attached_pic")]
        if not streams:
            return None
        tmp = os.path.join(os.path.dirname(cmd[cmd.index("-o") + 1]), "sample_precut.mkv")
        t0 = max(0.0, a - PRECUT_PAD_A)
        fc = [tools["ffmpeg"], "-hide_banner", "-v", "error", "-nostats", "-progress", "pipe:1", "-y",
              "-ss", f"{t0:.3f}", "-copyts", "-i", src]
        for s in streams:
            fc += ["-map", f"0:{s['index']}"]
        fc += ["-c", "copy", "-to", f"{b + PRECUT_PAD_B:.3f}", "-avoid_negative_ts", "disabled", "-f", "matroska", tmp]
        log(f"  Быстрая нарезка: кусок {fmt_time(t0)[:-3]} – {fmt_time(b + PRECUT_PAD_B)[:-3]} (переход по индексу "
            "файла), точно режет mkvmerge")
        span = max(1.0, b + PRECUT_PAD_B - t0)

        def on_line(ln):
            m = re.match(r"out_time_us=(\d+)", ln)
            if m:
                prog(min(0.99, max(0.0, (int(m.group(1)) / 1e6 - t0) / span)), "быстрая нарезка")
        tt = time.time()
        code, _out = runner.run(fc, on_line=on_line, quiet=True)
        if code != 0 or not os.path.isfile(tmp):
            log(f"  Быстрая нарезка не вышла (код {code}) — режу из всего фильма")
            _rm_quiet(tmp)
            return None
        i2 = ffprobe_json(tools["ffprobe"], tmp)
        s2 = [s for s in i2.get("streams") or [] if s.get("codec_type") in ("video", "audio", "subtitle")
              and not (s.get("disposition") or {}).get("attached_pic")]
        if [s.get("codec_name") for s in s2] != [s.get("codec_name") for s in streams]:
            log("  Быстрая нарезка: дорожки не совпали с фильмом — режу из всего фильма")
            _rm_quiet(tmp)
            return None
        log(f"  Быстрая нарезка готова за {fmt_dur_short(time.time() - tt)} ({fmt_size(os.path.getsize(tmp))})")
        return tmp
    except Exception as ex:
        log(f"  Быстрая нарезка не вышла ({ex}) — режу из всего фильма")
        return None


def _rm_quiet(p):
    try:
        os.remove(p)
    except Exception:
        pass
