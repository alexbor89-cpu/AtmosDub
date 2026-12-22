# -*- coding: utf-8 -*-

def single_track_job(T, src, aidx, out, user_subs, auto_forced, plus, split, runner, log, step, progress, work,
                     keep_orig=False, other_audio=(), edit=None, c_gain=0.0, check_speech=True, q=None,
                     ext_files=(), track_order=(), ext_subs=(), extras=None, track_meta=None):
    mk = T["mkvmerge"]
    def gui(ln, what):
        m_ = re.search(r"#GUI#progress\s+(\d+)%", ln)
        if m_:
            progress(int(m_.group(1)) / 100, what)
    info = ffprobe_json(T["ffprobe"], src)
    subs = sub_tracks(info)
    def text_full(langs):
        c_ = [t for t in subs if t["lang"] in langs and not t["forced"] and t["codec"] in ("SRT", "ASS", "WebVTT", "MP4 text")]
        return c_[0]["index"] if c_ else None
    en_s, ru_s = (text_full(("eng", "en")), text_full(("rus", "ru"))) if plus else (None, None)
    need = sorted({i for i in list(user_subs) + [auto_forced, en_s, ru_s] if i is not None})
    base, tmpd = src, None
    try:
        if split or plus or c_gain or check_speech or ext_files:
            os.makedirs(work, exist_ok=True)
            tmpd = tempfile.mkdtemp(prefix="atmosdub_one_", dir=work)
        if split:
            step("cut", "run", "")
            base = os.path.join(tmpd, "cut.mkv")
            cut_auds = sorted({aidx} | set(other_audio))
            cmd = [mk, "--gui-mode", "-o", base, "--split", split, "--audio-tracks", ",".join(map(str, cut_auds))]
            cmd += ["--subtitle-tracks", ",".join(map(str, need))] if need else ["--no-subtitles"]
            code, o = runner.run(cmd + [src], on_line=lambda ln: gui(ln, "вырезание отрезка"))
            if code not in (0, 1) or not os.path.exists(base):
                step("cut", "err", "ошибка"); return False, out, o[-800:]
            step("cut", "ok", "")
            bi = ffprobe_json(T["ffprobe"], base)
            b_subs = [s_["index"] for s_ in bi["streams"] if s_.get("codec_type") == "subtitle"]
            smap = dict(zip(need, b_subs))
            amap = dict(zip(cut_auds, [s_["index"] for s_ in bi["streams"] if s_.get("codec_type") == "audio"]))
            b_aidx = amap[aidx]
        else:
            smap = {i: i for i in need}
            b_aidx = aidx
        plus_srt = None
        if plus:
            step("side", "run", "поиск иностранной речи в боковых каналах")
            def ex(i):
                if i is None or smap.get(i) is None:
                    return []
                f = os.path.join(tmpd, f"s{i}.srt")
                code, o = runner.run([T["ffmpeg"], "-v", "error", "-y", "-i", base, "-map", f"0:{smap[i]}",
                                      "-c:s", "srt", f], quiet=True)
                return parse_srt(open(f, encoding="utf-8", errors="replace").read()) if code == 0 else []
            en_lines, ru_lines = ex(en_s), ex(ru_s)
            if not en_lines:
                log("  Английских текстовых субтитров нет" + (" — распознаю речь" if whisper_ready() else ""))
            items, regions = side_forced_items(T["ffmpeg"], base, b_aidx, en_lines, ru_lines, runner, log,
                                               progress, work=tmpd)
            if items:
                base_forced = ex(auto_forced) if auto_forced is not None else []
                allit = sorted([[a, b, clean_sub_text(t), "форс"] for a, b, t in base_forced] +
                               [[a, b, clean_sub_text(t), "боковые каналы"] for a, b, t in items], key=lambda z: z[0])
                allit = [z for z in allit if z[2]]
                if edit is not None:
                    step("side", "wait", "проверьте и поправьте субтитры")
                    allit = edit(allit, ru_lines or en_lines,
                                 {"path": base, "aids": {"эта дорожка": stream_order(T["ffprobe"], base, b_aidx)}})
                    if allit is None:
                        log("  Дополнение форсов пропущено по вашему выбору")
                if allit:
                    plus_srt = os.path.join(tmpd, "forced_plus.srt")
                    write_srt([z[:3] for z in allit], plus_srt)
                step("side", "ok", f"+{len(items)} строк" if allit else "пропущено")
            else:
                step("side", "ok", "не найдено")
        new_thd, new_D = None, 0
        if c_gain:
            new_thd = gain_single_atmos(T, base, b_aidx, tmpd, runner, log, step, progress, c_gain=c_gain, q=q)
            new_D = getattr(gain_single_atmos, "last_D", 0) if new_thd else 0
        step("mux", "run", "")
        keep = [smap[i] for i in sorted(set(user_subs) | ({auto_forced} if auto_forced is not None and not plus_srt else set()))
                if smap.get(i) is not None]
        others = ([amap[i] for i in other_audio if i != aidx and i in amap] if split
                  else [i for i in other_audio if i != b_aidx])
        a_info = next((s_ for s_ in ffprobe_json(T["ffprobe"], base)["streams"] if s_["index"] == b_aidx), {})
        base_aud = ([] if (new_thd and not keep_orig) else [b_aidx]) + others
        cmd = [mk, "--gui-mode", "-o", out]
        cmd += ["--audio-tracks", ",".join(map(str, base_aud))] if base_aud else ["--no-audio"]
        for i in base_aud:
            cmd += ["--default-track-flag", f"{i}:{1 if (i == b_aidx and not new_thd) else 0}"]
        if new_thd and keep_orig:
            cmd += ["--track-name", f"{b_aidx}:" + (tag(a_info, "title") or "Исходная") + " (без изменений)"]
        cmd += ["--subtitle-tracks", ",".join(map(str, keep))] if keep else ["--no-subtitles"]
        for i in keep:
            af = auto_forced is not None and smap.get(auto_forced) == i
            cmd += ["--default-track-flag", f"{i}:{1 if af else 0}", "--forced-display-flag", f"{i}:{1 if af else 0}"]
        ex_pre, ex_post = extras_args(mk, base, extras) if (extras and not split) else ([], [])
        cmd += ex_pre + [base]
        vids = [s_["index"] for s_ in ffprobe_json(T["ffprobe"], base)["streams"] if s_.get("codec_type") == "video"]
        keymap = {}
        if b_aidx in base_aud:
            keymap["en"] = [f"0:{b_aidx}"]
        for i in other_audio:
            j = (amap.get(i) if split else i)
            if j is not None and j in base_aud and j != b_aidx:
                keymap[i] = [f"0:{j}"]
        fid = 1
        if new_thd:
            keymap["new"] = ["1:0"]
            fid = 2
            order = [f"0:{v}" for v in vids[:1]] + ["1:0"] + [f"0:{i}" for i in base_aud]
            if not track_order:
                cmd += ["--track-order", ",".join(order)]
            sync_ms = new_D / 48
            if abs(sync_ms) >= 0.5:
                cmd += ["--sync", f"0:{sync_ms:.0f}"]

            nm_ = ("Русский Dolby Atmos" if (tag(a_info, "language") or "rus") in ("rus", "ru") else "Dolby Atmos") \
                if getattr(gain_single_atmos, "last_x", False) else (tag(a_info, "title") or "Русский Dolby Atmos")
            cmd += ["--language", "0:" + (tag(a_info, "language") or "rus"),
                    "--track-name", "0:" + nm_,
                    "--tags", "0:" + wm_tags_xml(os.path.dirname(os.path.abspath(new_thd))),
                    "--default-track-flag", "0:1", new_thd]
        for n_, ef in enumerate(ext_files or ()):
            if not os.path.exists(ef):
                log(f"  ! Нет файла, его не добавить: {ef}"); continue
            src_ef = ef
            if split:
                ea = ext_mkvmerge_args(mk, ef)
                if not ea:
                    log(f"  ! Не удалось прочитать, не добавлен: {ef}"); continue
                src_ef = os.path.join(tmpd, f"ext_{n_}.mkv")
                c_, o_ = runner.run([mk, "--gui-mode", "-o", src_ef, "--split", split] + ea[0], quiet=True)
                if c_ not in (0, 1) or not os.path.exists(src_ef):
                    log(f"  ! Не удалось вырезать отрезок из {os.path.basename(ef)}: {o_[-300:]}"); continue
            ea = ext_mkvmerge_args(mk, src_ef)
            if not ea:
                log(f"  ! Не удалось прочитать, не добавлен: {ef}"); continue
            cmd += ea[0]
            keymap["ext:" + ef] = [f"{fid}:{i}" for i in ea[3]]
            fid += 1
            log(f"  + сторонний файл: {os.path.basename(ef)} — звук {ea[1]}, субтитры {ea[2]}")
        for n_, es_ in enumerate(ext_subs or ()):
            ef = es_.get("path", "")
            if not os.path.exists(ef):
                log(f"  ! Нет файла субтитров: {ef}"); continue
            src_ef = ef
            if split:
                ea = ext_mkvmerge_args(mk, ef, "subs", es_.get("forced"), es_.get("default"))
                if not ea:
                    log(f"  ! Субтитры не прочитать: {ef}"); continue
                src_ef = os.path.join(tmpd, f"exts_{n_}.mkv")
                c_, o_ = runner.run([mk, "--gui-mode", "-o", src_ef, "--split", split] + ea[0], quiet=True)
                if c_ not in (0, 1) or not os.path.exists(src_ef):
                    log(f"  ! Не удалось вырезать отрезок субтитров {os.path.basename(ef)}"); continue
            ea = ext_mkvmerge_args(mk, src_ef, "subs", es_.get("forced"), es_.get("default"))
            if not ea:
                log(f"  ! Субтитры не прочитать: {ef}"); continue
            cmd += ea[0]
            fid += 1
            log(f"  + субтитры из файла: {os.path.basename(ef)}")
        cmd += track_order_args(list(track_order or []), keymap, f"0:{vids[0]}" if vids else None) + ex_post
        if plus_srt:
            cmd += ["--language", "0:rus", "--track-name", "0:Русские (принудительные+)", "--forced-display-flag", "0:1",
                    "--default-track-flag", "0:1", "--sub-charset", "0:UTF-8", plus_srt]
        cmd = track_meta_apply(cmd, keymap, track_meta)
        code, o = runner.run(cmd, on_line=lambda ln: gui(ln, "собираю файл"))
        if not (code in (0, 1) and os.path.exists(out)) and "--tags" in cmd:
            log("  ! mkvmerge не принял метку AtmosDub в тегах — собираю без неё (метка в звуке остаётся)")
            code, o = runner.run(wm_strip_tags(cmd), on_line=lambda ln: gui(ln, "собираю файл"))
        ok = code in (0, 1) and os.path.exists(out)
        step("mux", "ok" if ok else "err", "готово" if ok else "ошибка")
        if ok and check_speech and np is not None:
            step("speech", "run", "")
            try:
                nb = speech_balance(T, new_thd or base, None if new_thd else b_aidx, runner, progress)
                log("  Громкость речи: " + balance_text(nb))
                msg, add = speech_verdict(nb)
                if msg:
                    log("  ⚠ " + msg)
                step("speech", "warn" if msg else "ok", (f"тонет — центр +{add:g} дБ" if msg else
                                                         ("в порядке" if nb and nb.get("med") is not None else "нет речи")))
            except Cancelled:
                raise
            except Exception as ex:
                log(f"  ! Громкость речи не проверена: {ex}")
                step("speech", "warn", "не проверено")
        return ok, out, o[-800:]
    finally:
        if tmpd:
            shutil.rmtree(tmpd, ignore_errors=True)


def gain_single_atmos(T, src, aidx, tmpd, runner, log, step, progress, c_gain=0.0, q=None):
    gain_single_atmos.last_x = False
    if not c_gain:
        step("dme", "skip", "не нужно — дорожка остаётся как есть")
        return None
    step("duck", "run", "чтение дорожки")
    try:
        is_x = any(t_["index"] == aidx and dtsx_objects(t_) for t_ in audio_tracks(ffprobe_json(T["ffprobe"], src)))
    except Exception:
        is_x = False
    atmos = os.path.join(tmpd, "film.atmos")
    if is_x:
        raw = os.path.join(tmpd, "in.dts")
        code, o = runner.run([T["ffmpeg"], "-v", "error", "-y", "-i", src, "-map", f"0:{aidx}", "-c", "copy",
                              "-f", "dts", raw], quiet=True)
        if code != 0 or not os.path.exists(raw):
            raise RuntimeError("Не удалось извлечь дорожку DTS:X:\n" + o[-600:])
        size_in = os.path.getsize(raw)
        pres = {3: {"dialnorm": str(DTSX_DIALNORM), "elements": str(DTSX_ELEMENTS)}}
        step("duck", "run", "разложение DTS:X на объекты (dtsx-decode)")
        try:
            dtsx_decode(raw, 0, atmos, runner, log, progress)
            if not os.path.exists(atmos):
                raise RuntimeError("dtsx-decode не записал мастер Atmos")
        except (Cancelled, StopByUser):
            raise
        except Exception as ex:
            if runner.cancel.is_set():
                raise Cancelled() from None


            log("  ! DTS:X: dtsx-decode не раскрыл объекты — " +
                re.sub(r"^dtsx-decode не раскрыл DTS:X:\s*", "", " ".join(str(ex).split())))
            log("  Громкость речи не меняется: без объектов её для одной дорожки не изменить — дорожка остаётся как есть")
            step("duck", "warn", "dtsx-decode не справился — дорожка остаётся как есть")
            step("dme", "skip", "")
            return None
        finally:
            try: os.remove(raw)
            except Exception: pass
        gain_single_atmos.last_x = True
    else:
        thd = os.path.join(tmpd, "in.thd")
        code, o = runner.run([T["ffmpeg"], "-v", "error", "-y", "-i", src, "-map", f"0:{aidx}", "-c", "copy",
                              "-f", "truehd", thd], quiet=True)
        size_in = os.path.getsize(thd) if os.path.exists(thd) else None
        head = os.path.join(tmpd, "head.thd")
        with open(thd, "rb") as fi, open(head, "wb") as fo:
            fo.write(fi.read(30 * 1024 * 1024))
        code, info = runner.run([T["truehdd"], "info", head], quiet=True)
        pres = parse_info(info)
        if not pres.get(3):
            step("duck", "warn", "дорожка не Atmos — громкость речи для одной дорожки только в Atmos")
            step("dme", "skip", "")
            return None
        step("duck", "run", "разложение Atmos на объекты")
        code, o = runner.run([T["truehdd"], "decode", "--loglevel", "warn", "--presentation", "3", thd,
                              "--output-path", os.path.join(tmpd, "film")])
        os.remove(thd)
        if code != 0 or not os.path.exists(atmos):
            raise RuntimeError("truehdd не разложил Atmos:\n" + o[-600:])
    text, an, mn, ids, beds = parse_atmos(atmos)
    audio = os.path.join(tmpd, os.path.basename(an))
    gain_single_atmos.last_D = DTSX_OFFSET if is_x else 0
    try:
        gain_single_atmos.last_D = (atmos_start_offset(T["ffmpeg"], src, aidx, audio, runner, log) +
                                    track_start_offset(T["ffmpeg"], src, aidx, runner) +
                                    (DTSX_OFFSET if is_x else 0))
        if abs(gain_single_atmos.last_D) > 24:
            log(f"  Разложенный Atmos начинается на {gain_single_atmos.last_D / 48:+.1f} мс позже дорожки — "
                "при сборке будет поправлено")
    except Cancelled:
        raise
    except Exception as ex:
        log(f"  ! Сдвиг разложенного Atmos не измерен: {ex}")
    if c_gain:
        step("duck", "run", f"громкость речи в центре {c_gain:+g} дБ")
        r_ = scale_center_atmos(atmos, c_gain, runner, progress)
        log(f"  Речь в центре {c_gain:+g} дБ (объектов в центре: {r_['objects']})" +
            (f"; ⚠ перегрузка в {r_['clipped']} сэмплах — лучше меньше прибавить" if r_["clipped"] else ""))
    step("duck", "ok", f"центр {c_gain:+g} дБ")
    step("dme", "run", "кодирование в Dolby Media Encoder")
    enc = os.path.join(tmpd, "film_new.thd")
    dme_space_wait(atmos, enc, "thd", size_in, None, log, step, runner)
    if IS_WIN:
        ok_, why = dee_ready()
        log(("  Кодирование без окна DME: " if ok_ else "  Кодирование без окна DME невозможно: ") + why)
        if ok_:
            step("dme", "run", "кодирует DME (без окна)")
            t_enc = time.time()
            f_, how, why = dee_win_try(atmos, enc, pres, log, runner, prog=progress)
            if f_:
                try:
                    dme_learn_speed(time.time() - t_enc,
                                    os.path.getsize(audio) / (48000 * 3 * max(1, caf_channels(audio) or 16)))
                except Exception:
                    pass
                step("dme", "ok", fmt_size(os.path.getsize(enc)))
                return enc
            if how == "manual":
                raise RuntimeError(f"Кодировщик DME отверг мастер: {why}")
            log(f"  ! Без окна DME не получилось: {why}")
        log("  Кодирую через окно DME, как раньше")
    step("dme", "wait", "нажмите «ОК» в окне «Не трогайте клавиатуру»")
    kbd_notice(q, runner)
    step("dme", "run", f"запуск DME — {KBD_SECS} секунд не трогайте клавиатуру")
    try:
        ok_ = dme_auto(atmos, enc, pres, log, runner)
    finally:
        kbd_done(q)
    if not ok_:
        raise RuntimeError("Dolby Media Encoder не начал кодирование")
    t_enc = time.time()
    try:
        a_dur = os.path.getsize(audio) / (48000 * 3 * max(1, caf_channels(audio) or 16))
    except Exception:
        a_dur = None
    last_fail = 0
    while not (os.path.exists(enc) and os.path.exists(enc + ".log.html")):
        runner.check()
        if time.time() - last_fail > 10:
            last_fail = time.time()
            bad = dme_job_failed(t_enc - 120)
            if bad:
                dme_kill()
                raise RuntimeError(bad)
        f_, t_ = dme_frac(enc, size_in, t_enc, a_dur)
        progress(f_, t_)
        time.sleep(2)
    dme_learn_speed(time.time() - t_enc, a_dur)
    time.sleep(3)
    dme_kill()
    if os.path.getsize(enc) < 300000:
        raise RuntimeError("DME выдал слишком маленький файл")
    step("dme", "ok", fmt_size(os.path.getsize(enc)))
    return enc
