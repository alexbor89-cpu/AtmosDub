
# -*- coding: utf-8 -*-

AO_RAW = {"truehd": (".thd", "truehd"), "eac3": (".eac3", "eac3"), "ac3": (".ac3", "ac3"), "dts": (".dts", "dts"),
          "flac": (".flac", "flac"), "mp3": (".mp3", "mp3")}
AO_CH_RU = {"FL": "L левый фронт", "FR": "R правый фронт", "FC": "C центр", "LFE": "LFE сабвуфер",
            "SL": "Ls левый боковой", "SR": "Rs правый боковой", "BL": "Lrs левый тыл", "BR": "Rrs правый тыл",
            "BC": "Cs центральный тыл", "FLC": "Lc левый центр", "FRC": "Rc правый центр"}
AO_ORDER = ["FL", "FR", "FC", "LFE", "SL", "SR", "BL", "BR", "BC", "FLC", "FRC"]
AO_BED_RU = {"L": "L левый фронт", "R": "R правый фронт", "C": "C центр", "LFE": "LFE сабвуфер",
             "Ls": "Ls левый боковой", "Rs": "Rs правый боковой", "Lrs": "Lrs левый тыл", "Rrs": "Rrs правый тыл",
             "Lss": "Ls левый боковой", "Rss": "Rs правый боковой",
             "Ltm": "Ltm левый верх", "Rtm": "Rtm правый верх", "Ltf": "Ltf левый верх-фронт",
             "Rtf": "Rtf правый верх-фронт", "Ltr": "Ltr левый верх-тыл", "Rtr": "Rtr правый верх-тыл",
             "Lts": "Lts левый верх", "Rts": "Rts правый верх"}


def ao_names(t):
    lay = t.get("layout") or DEFAULT_LAYOUT.get(t.get("channels"), "")
    m = {"mono": "FC", "stereo": "FL+FR"}
    m.update(LAYOUT_FALLBACK)
    names = m.get(lay, "").split("+") if m.get(lay) else []
    if len(names) != t.get("channels"):
        names = [f"c{i + 1}" for i in range(t.get("channels") or 0)]
    return names


def ao_lay(t):
    return t.get("layout") or f"{t.get('channels')} кан."


def ao_kind(t):
    if t["codec"] == "truehd":
        return "TrueHD Atmos" if t.get("atmos") else "TrueHD"
    if t["codec"] == "eac3":
        return "DD+ Atmos" if t.get("joc") else "DD+"
    return {"ac3": "Dolby Digital", "flac": "FLAC", "aac": "AAC", "opus": "Opus", "mp3": "MP3"}.get(
        t["codec"], t.get("profile") or t["codec"].upper())


def ao_dtsx(t):
    return track_dtsx(t)


def ao_lossless(t):
    return t["codec"] in ("truehd", "flac") or t["codec"].startswith("pcm") or "MA" in (t.get("profile") or "")


def ao_options(t):
    ext = AO_RAW.get(t["codec"], (".mka",))[0]
    asis = ("asis", f"Как есть — {ext}, без пересжатия")
    lay = ao_lay(t)
    if t.get("atmos"):
        return [("objects", "Каналы и объекты Atmos — WAV на каждый (truehdd)"),
                ("asis", "Как есть — .thd, Atmos целиком"),
                ("wav_split", f"Каналы {lay} — WAV на каждый (объекты сведены в них)"),
                ("master", "Мастер Atmos (.atmos) — для Dolby Media Encoder")]
    if t.get("joc"):
        return [asis, ("wav_split", f"Каналы {lay} — WAV на каждый (объекты не разобрать)")]
    if ao_dtsx(t) and dtsx_objects(t):

        return [("objects", "Каналы и объекты DTS:X — WAV на каждый (dtsx-decode)"),
                ("asis", "Как есть — .dts, DTS:X целиком"),
                ("wav_split", f"Каналы {lay} — WAV на каждый (объекты сведены в них)"),
                ("master", "Мастер Atmos (.atmos) из DTS:X — для Dolby Media Encoder")]
    if ao_dtsx(t):
        return [asis, ("wav_split", f"Каналы {lay} — WAV на каждый (объекты DTS:X не разобрать без dtsx-decode)")]
    if (t.get("channels") or 0) <= 2:
        return [asis, ("wav_one", "WAV")]
    opts = [("wav_split", f"Каналы {lay} — WAV на каждый"), asis, ("wav_one", f"Один многоканальный WAV {lay}")]
    if ao_lossless(t) and t["codec"] != "flac":
        opts.append(("flac", f"FLAC {lay} — без потерь, меньше места"))
    return opts


def ao_base(t):
    return f"{t['index']:02d}_{t['lang']}"


def ao_lines(t, key):
    b = ao_base(t)
    if key == "asis":
        ext = AO_RAW.get(t["codec"], (".mka",))[0]
        keep = "DTS:X целиком (объекты, высоты, метаданные)" if ao_dtsx(t) else \
            "Atmos целиком (объекты, высоты, метаданные)" if t.get("atmos") or t.get("joc") \
            else "всё как в фильме, без потерь качества"
        return [f"📄 {b}{ext}", f"   сохраняется: {keep}",
                "   режется по кадрам звука — начало может уйти на доли секунды"]
    if key == "wav_split":
        nm = sorted(ao_names(t), key=lambda c: AO_ORDER.index(c) if c in AO_ORDER else 99)
        L = [f"📁 {b}_каналы/"] + [f"   {i + 1:02d} {AO_CH_RU.get(c, c)}.wav" for i, c in enumerate(nm)]
        if t.get("atmos") or t.get("joc") or ao_dtsx(t):
            L.append("   ⚠ высоты и объекты уже сведены в эти каналы — отдельно их тут нет")
        return L
    if key == "wav_one":
        return [f"📄 {b}.wav — {ao_lay(t)}, все каналы в одном файле, точно до отсчёта"]
    if key == "flac":
        return [f"📄 {b}.flac — {ao_lay(t)}, без потерь"]
    if key == "master":
        return [f"📁 {b}_atmos/", "   .atmos + .atmos.audio + .atmos.metadata",
                "   открывается в Dolby Media Encoder — можно править и кодировать обратно"]
    if key == "wav71":
        return [f"📁 {b}_каналы_7.1/"] + [f"   {i + 1:02d} {AO_CH_RU[c]}.wav" for i, c in enumerate(
                    ["FL", "FR", "FC", "LFE", "SL", "SR", "BL", "BR"])] + \
               ["   объекты сведены в 7.1 по их положению, верх — вниз на то же место (как у Dolby, −1,5 дБ)"]
    if key == "objects":
        return [f"📁 {b}_atmos_каналы/", "   кровать/ — каждый канал кровати отдельным WAV",
                "   объекты/ — «Объект 01.wav», «Объект 02.wav»… сколько их в дорожке",
                "   ⚠ в WAV только звук объектов, их движение — в мастере Atmos (он не сохраняется: это тот же",
                "     звук ещё раз; нужен для Dolby Media Encoder — выберите «Мастер Atmos»)"]
    return []


def ao_master(a):
    return bool(a.get("atmos") or (a.get("joc") and find_cavernize()) or dtsx_objects(a))


def ao_merge_result(a):
    if ao_master(a):
        return {"index": 0, "lang": "rus", "codec": "truehd", "profile": "Dolby TrueHD + Dolby Atmos", "atmos": True,
                "joc": False, "channels": 8, "layout": "7.1", "has_center": True}
    codec = out_format(a, no_dme=True)[0]
    ch = a.get("channels") or 6
    return {"index": 0, "lang": "rus", "codec": codec, "profile": "", "atmos": False, "joc": False,
            "channels": ch, "layout": a.get("layout") or DEFAULT_LAYOUT.get(ch, ""), "has_center": True}


def ao_merge_options(a):
    if ao_master(a):
        return [("objects", "Каналы и объекты Atmos — WAV на каждый"),
                ("wav71", "Каналы 7.1 — WAV на каждый (объекты сведены программой)"),
                ("master", "Мастер Atmos (.atmos) — для Dolby Media Encoder")]
    return ao_options(ao_merge_result(a))


def ao_steps(a):
    keep = ["extract", "srccheck", "verify", "decode", "mix", "offsets", "replace", "precheck"] if ao_master(a) \
        else ["srccheck", "mix", "offsets", "replace"]
    names = dict(STEPS)
    return [(k, names[k]) for k in keep] + [("ao_out", "Раскладка звука по файлам")]


def ao_merge_lines(a, b, key):
    r = ao_merge_result(a)
    title = "мастер Dolby Atmos (без кодирования)" if r["atmos"] else out_format(a, no_dme=True)[3]
    return ([f"Основа — №{a['index']} {a['lang']} {ao_kind(a)}", f"Озвучка — №{b['index']} {b['lang']} {ao_kind(b)}", "",
             "Склеивает «Сэмпл» со своими настройками (замер сдвига, речь в центр, громкость, эхо, галочки),",
             "но без кодирования в Dolby Media Encoder и без MKV — только звук.",
             f"Получится: {title}.", "",
             "Из него:"] + ao_lines(dict(r, index=0, lang="объединение"), key))


def ao_from_result(tools, out, key, folder, R, log):
    import shutil
    os.makedirs(folder, exist_ok=True)
    if out.lower().endswith(".atmos"):
        mdir = os.path.dirname(os.path.abspath(out))
        text, an, mn, ids, beds = parse_atmos(out)
        keep = {os.path.normcase(os.path.join(mdir, os.path.basename(x))) for x in (out, an, mn)}
        _ao_free_work(mdir, keep, log)
        big = os.path.join(mdir, os.path.basename(an))
        if key in ("wav71", "objects"):
            if key == "wav71":
                ao_render_71(out, os.path.join(folder, "объединение_каналы_7.1"), log, R)
            else:
                _ao_split_master(tools, R, out, os.path.join(folder, "объединение_atmos_каналы"), log)
            try:
                os.remove(big)
                log("  удалён промежуточный мастер Atmos")
            except Exception:
                pass
            return folder
        md = os.path.join(folder, "объединение_atmos")
        os.makedirs(md, exist_ok=True)
        for f_ in (os.path.basename(out), os.path.basename(an), os.path.basename(mn)):
            log(f"  мастер → {f_}")
            shutil.move(os.path.join(mdir, f_), os.path.join(md, f_))
        return folder
    info = ffprobe_json(tools["ffprobe"], out)
    trs = audio_tracks(info)
    if not trs:
        raise RuntimeError("В результате нет звука.")
    t = dict(trs[0], index=0, lang="объединение")
    if key == "asis":
        dst = os.path.join(folder, "объединение" + os.path.splitext(out)[1])
        shutil.copyfile(out, dst)
        log(f"  {dst}")
        return folder
    dur = float(info.get("format", {}).get("duration") or 0) + 1.0
    return ao_extract_job(tools, out, [(dict(trs[0], index=trs[0]["index"], lang="объединение"), key)], 0.0, dur,
                          folder, R, log, lambda f, tx="": None)


def _ao_free_work(mdir, keep, log):
    wd = mdir
    while wd and not is_sample_dir(wd) and os.path.dirname(wd) != wd:
        wd = os.path.dirname(wd)
    if not is_sample_dir(wd):
        return
    freed = 0
    for root, _, files in os.walk(wd):
        for f in files:
            p_ = os.path.join(root, f)
            if os.path.normcase(p_) in keep:
                continue
            try:
                sz = os.path.getsize(p_)
                os.remove(p_)
                freed += sz
            except Exception:
                pass
    if freed:
        log(f"  рабочие файлы сэмпла удалены заранее: освобождено {fmt_size(freed)}")


def _ao_cut(tools, src, idxs, a, b, out, R, prog):
    cmd = [tools["mkvmerge"], "--gui-mode", "-o", out, "--split", f"parts:{fmt_time(a)}-{fmt_time(b)}",
           "--audio-tracks", ",".join(map(str, idxs)), "--no-video", "--no-subtitles", "--no-chapters",
           "--no-attachments", "--no-global-tags", src]
    def on_line(ln):
        m = re.search(r"#GUI#progress\s+(\d+)%", ln)
        if m:
            prog(int(m.group(1)) / 100, "вырезание отрезка")
    code, outp = R.run(cmd, on_line=on_line)
    if code > 1 or not os.path.exists(out):
        raise RuntimeError("mkvmerge не вырезал отрезок:\n" + outp[-800:])


def _ao_ff(tools, R, args, what):
    code, outp = R.run([tools["ffmpeg"], "-hide_banner", "-loglevel", "error", "-y"] + args)
    if code != 0:
        raise RuntimeError(f"ffmpeg ({what}):\n" + outp[-800:])


def _ao_split_cmd(inp_label, n, names):
    fc = f"{inp_label}asplit={n}" + "".join(f"[s{i}]" for i in range(n)) + ";" + \
         ";".join(f"[s{i}]pan=mono|c0=c{i}[o{i}]" for i in range(n))
    return fc


def _ao_wav_split(tools, R, src, idx, a, dur, folder, names, pre=None):
    os.makedirs(folder, exist_ok=True)
    n = len(names)
    args = (pre if pre else ["-ss", f"{a:.3f}", "-t", f"{dur:.3f}", "-i", src]) + \
        ["-filter_complex", _ao_split_cmd(f"[0:{idx}]" if idx is not None else "[0:a:0]", n, names)]
    order = sorted(range(n), key=lambda i: AO_ORDER.index(names[i]) if names[i] in AO_ORDER else 99)
    for pos, i in enumerate(order):
        args += ["-map", f"[o{i}]", "-c:a", "pcm_s24le",
                 os.path.join(folder, f"{pos + 1:02d} {AO_CH_RU.get(names[i], names[i])}.wav")]
    _ao_ff(tools, R, args, "раскладка по каналам")


def _ao_objects(tools, R, thd, folder, log, keep_wavs=True):
    mdir = os.path.join(os.path.dirname(os.path.abspath(thd)), "мастер") if keep_wavs else os.path.join(folder, "мастер")
    os.makedirs(mdir, exist_ok=True)
    if thd.lower().endswith(".dts"):
        try:
            dtsx_decode(thd, 0, os.path.join(mdir, "atmos.atmos"), R, log)
            code, outp = 0, ""
        except (Cancelled, StopByUser):
            raise
        except RuntimeError as ex:
            code, outp = 1, str(ex)
    else:
        code, outp = R.run([tools["truehdd"], "decode", "--loglevel", "warn", "--presentation", "3",
                            thd, "--output-path", os.path.join(mdir, "atmos")])
    at = [os.path.join(mdir, f) for f in os.listdir(mdir) if f.lower().endswith(".atmos")]
    try:
        os.remove(thd)
        log(f"  удалён промежуточный {os.path.basename(thd)}")
    except Exception:
        pass
    if code != 0 or not at:
        raise RuntimeError(("dtsx-decode не разложил DTS:X:\n" if thd.lower().endswith(".dts") else
                            "truehdd не разложил Atmos:\n") + outp[-800:])
    if not keep_wavs:
        return mdir
    try:
        _ao_split_master(tools, R, at[0], folder, log)
    finally:
        import shutil
        shutil.rmtree(mdir, ignore_errors=True)
        log("  удалён промежуточный мастер Atmos")
    return mdir


def _ao_split_master(tools, R, atmos, folder, log):
    text, audio, meta, ids, beds = parse_atmos(atmos)
    caf = os.path.join(os.path.dirname(os.path.abspath(atmos)), os.path.basename(audio))
    n = caf_channels(caf) or len(ids)
    bed = re.search(r"bedInstances:(.*?)(?:^\s*objects:|\Z)", text, re.M | re.S)
    bed_names = re.findall(r"channel:\s*(\w+)", bed.group(1)) if bed else []
    log(f"  мастер: каналов {n}, в кровати {beds}, объектов {max(0, n - beds)}")
    os.makedirs(os.path.join(folder, "кровать"), exist_ok=True)
    os.makedirs(os.path.join(folder, "объекты"), exist_ok=True)
    args = ["-i", caf, "-filter_complex", _ao_split_cmd("[0:a:0]", n, None)]
    for i in range(n):
        if i < beds:
            nm = bed_names[i] if i < len(bed_names) else f"канал {i + 1}"
            path = os.path.join(folder, "кровать", f"{i + 1:02d} {AO_BED_RU.get(nm, nm)}.wav")
        else:
            path = os.path.join(folder, "объекты", f"Объект {i - beds + 1:02d}.wav")
        args += ["-map", f"[o{i}]", "-c:a", "pcm_s24le", path]
    _ao_ff(tools, R, args, "объекты Atmos по файлам")


def ao_extract_job(tools, src, items, a, b, out_dir, R, log, prog, whole=False):
    import shutil
    dur = b - a
    os.makedirs(out_dir, exist_ok=True)
    tmp = os.path.join(out_dir, "_временное")
    def rm(p_):
        try:
            os.remove(p_)
            log(f"  удалён промежуточный {os.path.basename(p_)}")
        except Exception:
            pass
    cut_idx = sorted(t["index"] for t, k in items if k in ("asis", "objects", "master"))
    span = [] if whole else ["-ss", f"{a:.3f}", "-t", f"{dur:.3f}"]

    def direct(t, out):
        if tools.get("mkvextract") and t["codec"] in AO_RAW:
            code, outp = R.run([tools["mkvextract"], src, "tracks", f"{t['index']}:{out}"])
            if code <= 1 and os.path.exists(out):
                return
            log("  mkvextract не справился — используется ffmpeg")
        ext_, f_ = AO_RAW.get(t["codec"], (".mka", "matroska"))
        _ao_ff(tools, R, ["-i", src, "-map", f"0:{t['index']}", "-c", "copy", "-f", f_, out], "как есть")
    total = len(items) + (1 if cut_idx else 0)
    if whole:
        log(f"• Весь фильм ({fmt_time(b)}) — без вырезания отрезка")
    thds = {}
    try:
        if cut_idx and whole:
            os.makedirs(tmp, exist_ok=True)
            for t, key in items:
                if key == "asis":
                    log(f"• Дорожка {t['label']} — как есть, весь фильм (без вырезания)")
                    direct(t, os.path.join(out_dir, ao_base(t)) + AO_RAW.get(t["codec"], (".mka",))[0])
                elif key in ("objects", "master"):
                    thd = os.path.join(tmp, ao_base(t) + (".dts" if ao_dtsx(t) else ".thd"))
                    log(f"• Дорожка {t['label']} — " + ("DTS:X" if ao_dtsx(t) else "TrueHD") +
                        " берётся прямо из фильма")
                    direct(t, thd)
                    thds[t["index"]] = thd
        elif cut_idx:
            os.makedirs(tmp, exist_ok=True)
            cut = os.path.join(tmp, "отрезок.mka")
            log(f"• Вырезание отрезка {fmt_time(a)} – {fmt_time(b)} (дорожки {', '.join(map(str, cut_idx))})")
            _ao_cut(tools, src, cut_idx, a, b, cut, R, prog)
            for t, key in items:
                if t["index"] not in cut_idx or key not in ("asis", "objects", "master"):
                    continue
                pos = cut_idx.index(t["index"])
                if key == "asis":
                    log(f"• Дорожка {t['label']} — как есть")
                    ext, f_ = AO_RAW.get(t["codec"], (".mka", "matroska"))
                    _ao_ff(tools, R, ["-i", cut, "-map", f"0:a:{pos}", "-c", "copy", "-f", f_,
                                      os.path.join(out_dir, ao_base(t)) + ext], "как есть")
                else:
                    x_ = ao_dtsx(t)
                    thd = os.path.join(tmp, ao_base(t) + (".dts" if x_ else ".thd"))
                    _ao_ff(tools, R, ["-i", cut, "-map", f"0:a:{pos}", "-c", "copy", "-f", "dts" if x_ else "truehd",
                                      thd], "отрезок .dts" if x_ else "отрезок .thd")
                    thds[t["index"]] = thd
            rm(cut)
        for k_, (t, key) in enumerate(items):
            prog((k_ + (1 if cut_idx else 0)) / total, f"дорожка {t['index']}")
            if key == "asis":
                continue
            base = os.path.join(out_dir, ao_base(t))
            log(f"• Дорожка {t['label']} — " + dict(ao_options(t)).get(key, key))
            if key in ("objects", "master"):
                folder = base + ("_atmos_каналы" if key == "objects" else "_atmos")
                log("  dtsx-decode: разложение DTS:X…" if ao_dtsx(t) else "  truehdd: разложение Atmos…")
                try:
                    mdir = _ao_objects(tools, R, thds.pop(t["index"]), folder, log, keep_wavs=(key == "objects"))
                except (Cancelled, StopByUser):
                    raise
                except Exception as ex:
                    if not ao_dtsx(t) or R.cancel.is_set():
                        raise


                    why_ = re.sub(r"^(dtsx-decode не (раз|рас)\w+ DTS:X:\s*)+", "", " ".join(str(ex).split()))
                    log(f"  ! dtsx-decode не раскрыл объекты: {why_[-400:]}")
                    log("  Вместо объектов — каналы дорожки, WAV на каждый (объекты DTS:X сведены в них)")
                    shutil.rmtree(os.path.join(folder, "мастер"), ignore_errors=True)
                    try: os.rmdir(folder)
                    except OSError: pass
                    _ao_wav_split(tools, R, src, t["index"], a, dur, base + "_каналы", ao_names(t),
                                  pre=(["-i", src] if whole else None))
                    log("  готово")
                    continue
                if key == "master":
                    for f_ in os.listdir(mdir):
                        os.replace(os.path.join(mdir, f_), os.path.join(folder, f_))
                    os.rmdir(mdir)
            elif key == "wav_split":
                _ao_wav_split(tools, R, src, t["index"], a, dur, base + "_каналы", ao_names(t),
                              pre=(["-i", src] if whole else None))
            elif key in ("wav_one", "flac"):
                codec = ["-c:a", "pcm_s24le"] if key == "wav_one" else \
                    ["-c:a", "flac", "-sample_fmt", "s32", "-bits_per_raw_sample", "24"]
                _ao_ff(tools, R, span + ["-i", src, "-map", f"0:{t['index']}"] +
                       codec + [base + (".wav" if key == "wav_one" else ".flac")], key)
            log("  готово")
        prog(1, "готово")
        return out_dir
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        for old in ("_отрезок.mka",):
            try: os.remove(os.path.join(out_dir, old))
            except Exception: pass


AO_71 = ["FL", "FR", "FC", "LFE", "BL", "BR", "SL", "SR"]
AO_BED_TO = {"L": "FL", "R": "FR", "C": "FC", "LFE": "LFE", "Ls": "SL", "Rs": "SR", "Lss": "SL", "Rss": "SR",
             "Lrs": "BL", "Rrs": "BR"}
AO_RENDER_GAIN = 0.84


def ao_pan71(p):
    x, y = np.clip(p[:, 0], -1, 1), np.clip(p[:, 1], -1, 1)
    cs = lambda a: (np.cos(a * np.pi / 2), np.sin(a * np.pi / 2))
    af, ar = np.clip(y, 0, 1), np.clip(-y, 0, 1)
    side = np.where(y >= 0, cs(af)[0], cs(ar)[0])
    front = np.where(y >= 0, cs(af)[1], 0.0)
    rear = np.where(y < 0, cs(ar)[1], 0.0)
    bl, br = np.clip(x + 1, 0, 1), np.clip(x, 0, 1)
    gL = np.where(x < 0, cs(bl)[0], 0.0)
    gC = np.where(x < 0, cs(bl)[1], cs(br)[0])
    gR = np.where(x < 0, 0.0, cs(br)[1])
    l2, r2 = cs(np.clip((x + 1) / 2, 0, 1))
    G = np.zeros((len(p), 8))
    G[:, 0], G[:, 1], G[:, 2] = front * gL, front * gR, front * gC
    G[:, 6], G[:, 7] = side * l2, side * r2
    G[:, 4], G[:, 5] = rear * l2, rear * r2
    return G


def _wav24(path, n_ch=1):
    import wave
    w = wave.open(path, "wb")
    w.setnchannels(n_ch); w.setsampwidth(3); w.setframerate(48000)
    return w


def _le24(v):
    q = np.clip(np.round(v * 8388608.0), -8388608, 8388607).astype("<i4")
    return q.view(np.uint8).reshape(-1, 4)[:, :3].tobytes()


def ao_render_71(atmos, folder, log, R=None, CH_S=10.0):
    base = os.path.dirname(os.path.abspath(atmos))
    text, an, mn, ids, beds = parse_atmos(atmos)
    audio = os.path.join(base, os.path.basename(an))
    off, size, nch = caf_data(audio)
    total = size // (nch * 3)
    bed = re.search(r"bedInstances:(.*?)(?:^\s*objects:|\Z)", text, re.M | re.S)
    bed_names = re.findall(r"channel:\s*(\w+)", bed.group(1)) if bed else []
    pos = parse_meta_pos(os.path.join(base, os.path.basename(mn)))
    os.makedirs(folder, exist_ok=True)
    order = sorted(range(8), key=lambda i: AO_ORDER.index(AO_71[i]))
    ws = [_wav24(os.path.join(folder, f"{k + 1:02d} {AO_CH_RU[AO_71[i]]}.wav")) for k, i in enumerate(order)]
    log(f"  сведение в 7.1: каналов мастера {nch}, кровать {beds}, объектов {nch - beds}")
    B = 480
    CH = int(CH_S * 48000) // B * B
    try:
        with open(audio, "rb") as fh:
            for a0 in range(0, total, CH):
                if R is not None:
                    R.check()
                m = min(CH, total - a0)
                fh.seek(off + a0 * nch * 3)
                u = np.frombuffer(fh.read(m * nch * 3), dtype=np.uint8).reshape(m, nch, 3).astype(np.int32)
                v = (u[..., 0] << 16) | (u[..., 1] << 8) | u[..., 2]
                x = (v - ((v & 0x800000) << 1)).astype(np.float64) / 8388608.0
                out = np.zeros((m, 8))
                nb = -(-m // B)
                tmid = a0 + np.arange(nb) * B + B / 2
                for k in range(nch):
                    if k < beds:
                        nm = bed_names[k] if k < len(bed_names) else ""
                        if nm in AO_BED_TO:
                            out[:, AO_71.index(AO_BED_TO[nm])] += x[:, k]
                        elif nm in BED_POS:
                            out += x[:, k:k + 1] * (ao_pan71(np.array([BED_POS[nm]], float))[0] * AO_RENDER_GAIN)
                        continue
                    oid = ids[k] if k < len(ids) else None
                    if oid not in pos:
                        continue
                    sp, pp = pos[oid]
                    P = np.stack([np.interp(tmid, sp, pp[:, j]) for j in range(3)], 1)
                    G = np.repeat(ao_pan71(P) * AO_RENDER_GAIN, B, axis=0)[:m]
                    out += x[:, k:k + 1] * G
                for kk, i in enumerate(order):
                    ws[kk].writeframes(_le24(out[:, i]))
    finally:
        for w in ws:
            w.close()
    return folder
