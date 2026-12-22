#!/usr/bin/env python3
import argparse, json, os, shutil, subprocess, sys, tempfile
from fractions import Fraction

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


PRIMARIES = {"bt709": "BT.709 (SDR)", "bt2020": "BT.2020 (широкий охват)",
             "smpte432": "Display P3", "smpte431": "DCI-P3", "bt470bg": "BT.601 PAL",
             "smpte170m": "BT.601 NTSC"}
TRANSFER = {"smpte2084": "PQ (SMPTE ST 2084) — HDR10/Dolby Vision",
            "arib-std-b67": "HLG — HDR",
            "bt709": "BT.709 гамма (SDR)", "bt2020-10": "BT.2020 10-bit (SDR)",
            "bt2020-12": "BT.2020 12-bit (SDR)", "smpte170m": "BT.601 (SDR)",
            "iec61966-2-1": "sRGB"}
MATRIX = {"bt2020nc": "BT.2020 non-constant", "bt2020c": "BT.2020 constant",
          "bt709": "BT.709", "smpte170m": "BT.601", "bt470bg": "BT.601",
          "ictcp": "ICtCp"}

DV_PROFILES = {
    4: "профиль 4 (BL SDR + EL, устаревший)",
    5: "профиль 5 (только DV, IPTPQc2; без совместимого HDR10-слоя)",
    7: "профиль 7 (Blu-ray: BL HDR10 + EL + RPU, двойной слой)",
    8: "профиль 8 (одиночный слой с RPU)",
    9: "профиль 9 (AVC, SDR-совместимый)",
    10: "профиль 10 (AV1)",
}
DV_COMPAT = {0: "нет совместимости (только DV)", 1: "совместим с HDR10",
             2: "совместим с SDR", 4: "совместим с HLG", 6: "совместим с Blu-ray HDR10"}


def run(cmd, timeout=None):
    try:
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
        return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")
    except Exception as e:
        return -1, "", str(e)


def find_tool(name, explicit=None, near=None):
    if explicit:
        return explicit if (os.path.exists(explicit) or shutil.which(explicit)) else None
    p = shutil.which(name)
    if p:
        return p
    for d in filter(None, [near, os.path.isfile(sys.argv[0]) and os.path.dirname(os.path.abspath(sys.argv[0]))]):
        for cand in (name + ".exe", name):
            c = os.path.join(d, cand)
            if os.path.exists(c):
                return c
    return None


def fmt_dur(sec):
    if sec is None:
        return "?"
    sec = float(sec)
    return f"{int(sec//3600)}:{int(sec%3600//60):02d}:{sec%60:06.3f}"


def fmt_size(b):
    b = float(b)
    for u in ("Б", "КБ", "МБ", "ГБ", "ТБ"):
        if b < 1024 or u == "ТБ":
            return f"{b:.2f} {u}"
        b /= 1024


def fmt_rate(bps):
    if not bps:
        return "нет данных (в файле не записан)"
    bps = float(bps)
    return f"{bps/1e6:.2f} Мбит/с" if bps >= 1e6 else f"{bps/1e3:.0f} кбит/с"


def frac(s):
    try:
        f = Fraction(s)
        return float(f) if f else None
    except Exception:
        return None


def tag(st, *names):
    t = {k.lower(): v for k, v in (st.get("tags") or {}).items()}
    for n in names:
        if n.lower() in t:
            return t[n.lower()]
    return None


def lum(v):
    f = frac(v) if isinstance(v, str) else v
    return f



def scan_video_frames(ffprobe, path, index, nframes):
    cmd = [ffprobe, "-v", "error", "-select_streams", str(index), "-read_intervals", f"%+#{nframes}",
           "-show_frames", "-show_entries",
           "frame=pict_type,pix_fmt,color_range,color_primaries,color_transfer,color_space:frame_side_data",
           "-of", "json", path]
    code, out, err = run(cmd, timeout=600)
    if code != 0:
        return None
    try:
        return json.loads(out).get("frames", [])
    except Exception:
        return None


def describe_video(st, frames, args):
    lines = []
    codec = st.get("codec_name", "?")
    prof = st.get("profile")
    lvl = st.get("level")
    lvl_s = ""
    if lvl not in (None, -99):
        lvl_s = f", уровень {lvl/30:.1f}" if codec in ("hevc",) else f", уровень {lvl}"
    lines.append(f"Кодек:            {st.get('codec_long_name', codec)} [{codec}]"
                 + (f", профиль {prof}" if prof else "") + lvl_s)
    w, h = st.get("width"), st.get("height")
    cw, ch = st.get("coded_width"), st.get("coded_height")
    res = f"{w}×{h}"
    if cw and ch and (cw, ch) != (w, h):
        res += f" (кодированное {cw}×{ch})"
    sar, dar = st.get("sample_aspect_ratio"), st.get("display_aspect_ratio")
    if dar and dar != "0:1":
        res += f", DAR {dar}"
    if sar and sar not in ("1:1", "0:1"):
        res += f", SAR {sar}"
    lines.append(f"Разрешение:       {res}")

    rfr, afr = frac(st.get("r_frame_rate", "0")), frac(st.get("avg_frame_rate", "0"))
    fps = afr or rfr
    fr_s = f"{fps:.3f} к/с" if fps else "?"
    if rfr and afr and abs(rfr - afr) > 0.01:
        fr_s += f" (базовая {rfr:.3f}; возможен VFR)"
    lines.append(f"Частота кадров:   {fr_s}" + (f"  [{st.get('avg_frame_rate')}]" if fps else ""))

    pix = st.get("pix_fmt") or (frames[0].get("pix_fmt") if frames else None) or "?"
    bits = st.get("bits_per_raw_sample")
    if not bits or bits == "0":
        bits = "12" if "p12" in pix else "10" if "p10" in pix else "8" if pix != "?" else "?"
    sub = ("4:2:0" if "420" in pix else "4:2:2" if "422" in pix else "4:4:4" if "444" in pix
           else "?")
    lines.append(f"Битность цвета:   {bits} бит, субдискретизация {sub}  [pix_fmt {pix}]")

    cr = st.get("color_range") or (frames[0].get("color_range") if frames else None)
    cp = st.get("color_primaries") or (frames[0].get("color_primaries") if frames else None)
    ct = st.get("color_transfer") or (frames[0].get("color_transfer") if frames else None)
    cs = st.get("color_space") or (frames[0].get("color_space") if frames else None)
    lines.append(f"Диапазон:         {'ограниченный (TV, 16–235)' if cr == 'tv' else 'полный (PC, 0–255)' if cr == 'pc' else cr or 'не указан'}")
    lines.append(f"Цветовой охват:   {PRIMARIES.get(cp, cp or 'не указан')}")
    lines.append(f"Передаточная ф-я: {TRANSFER.get(ct, ct or 'не указана')}")
    lines.append(f"Матрица:          {MATRIX.get(cs, cs or 'не указана')}")

    hdr_formats = []
    dv = None
    for sd in st.get("side_data_list") or []:
        if "DOVI" in sd.get("side_data_type", "") or "dv_profile" in sd:
            dv = sd
    mastering = cll = None
    hdr10p = False
    dv_rpu_frames = 0
    for fr in frames or []:
        for sd in fr.get("side_data_list") or []:
            t = sd.get("side_data_type", "")
            if "Mastering display" in t and mastering is None:
                mastering = sd
            elif "Content light level" in t and cll is None:
                cll = sd
            elif "2094-40" in t or "HDR10+" in t:
                hdr10p = True
            elif "Dolby Vision RPU" in t or "DOVI" in t:
                dv_rpu_frames += 1
    for sd in st.get("side_data_list") or []:
        t = sd.get("side_data_type", "")
        if "Mastering display" in t and mastering is None:
            mastering = sd
        if "Content light level" in t and cll is None:
            cll = sd

    if ct == "smpte2084":
        hdr_formats.append("HDR10" if (mastering or cll) else "PQ HDR (без статических метаданных HDR10)")
    elif ct == "arib-std-b67":
        hdr_formats.append("HLG")
    if hdr10p:
        hdr_formats.append("HDR10+")
    if dv:
        hdr_formats.append(f"Dolby Vision")

    lines.append(f"HDR:              {', '.join(hdr_formats) if hdr_formats else 'нет (SDR)'}")

    if mastering:
        try:
            mx, mn = lum(mastering.get("max_luminance")), lum(mastering.get("min_luminance"))
            rx = lum(mastering.get("red_x")); gx = lum(mastering.get("green_x"))
            prim = "?"
            if rx and gx:
                if abs(rx - 0.708) < 0.005 and abs(gx - 0.170) < 0.005:
                    prim = "BT.2020"
                elif abs(rx - 0.680) < 0.005 and abs(gx - 0.265) < 0.005:
                    prim = "Display P3"
                elif abs(rx - 0.640) < 0.005:
                    prim = "BT.709"
            lines.append(f"  Мастеринг-дисплей: {prim}, яркость {mn:.4f} – {mx:.0f} нит")
        except Exception:
            lines.append(f"  Мастеринг-дисплей: {mastering}")
    if cll:
        lines.append(f"  MaxCLL / MaxFALL:  {cll.get('max_content')} / {cll.get('max_average')} нит")

    if dv:
        p = dv.get("dv_profile")
        lv = dv.get("dv_level")
        comp = dv.get("dv_bl_signal_compatibility_id")
        layers = []
        if dv.get("bl_present_flag"): layers.append("BL")
        if dv.get("el_present_flag"): layers.append("EL")
        if dv.get("rpu_present_flag"): layers.append("RPU")
        name = DV_PROFILES.get(p, f"профиль {p}")
        pfull = f"{p}.{comp}" if p in (8, 9, 10) and comp is not None else str(p)
        lines.append(f"  Dolby Vision:      профиль {pfull}, уровень {lv} — {name}")
        lines.append(f"                     слои: {' + '.join(layers) or '?'}; "
                     f"базовый слой: {DV_COMPAT.get(comp, comp)}")
        if p == 7:
            lines.append("                     EL у профиля 7 бывает FEL (полный, до 12 бит) или MEL (минимальный);")
            lines.append("                     ffprobe их не различает — смотрите строку «Профиль» от dovi_tool ниже")
        if p == 5:
            lines.append("                     Внимание: без DV-дисплея цвета будут неправильными (зелёно-фиолетовые)")
        if p == 7 and dv.get("el_present_flag") and bits == "10":
            lines.append("                     Итоговая битность с FEL может быть 12 бит (BL 10 бит + EL)")
    if frames is not None:
        lines.append(f"  Проверено кадров:  {len(frames)}"
                     + (f", DV RPU найден в {dv_rpu_frames}" if dv_rpu_frames else "")
                     + (", HDR10+ найден" if hdr10p else ""))
        if not hdr10p and ct == "smpte2084":
            lines.append("                     (HDR10+ ищется только в первых кадрах; можно увеличить --frames)")
    return lines



def describe_audio(st):
    lines = []
    codec = st.get("codec_name", "?")
    prof = st.get("profile") or ""
    name = {"truehd": "Dolby TrueHD", "eac3": "Dolby Digital Plus (E-AC-3)", "ac3": "Dolby Digital (AC-3)",
            "dts": "DTS", "flac": "FLAC", "pcm_s24le": "PCM 24 бит", "pcm_s16le": "PCM 16 бит",
            "aac": "AAC", "opus": "Opus", "mlp": "MLP"}.get(codec, st.get("codec_long_name", codec))
    immersive = []
    if "Atmos" in prof:
        immersive.append("Dolby Atmos")
    if "DTS:X" in prof or "DTS-X" in prof:
        immersive.append("DTS:X" + (" IMAX Enhanced" if "IMAX" in prof else ""))
    if codec == "dts" and prof:
        name = {"DTS-HD MA": "DTS-HD Master Audio", "DTS-HD HRA": "DTS-HD High Resolution",
                "DTS-ES": "DTS-ES", "DTS 96/24": "DTS 96/24", "DTS": "DTS (core)",
                "DTS-HD MA + DTS:X": "DTS-HD Master Audio + DTS:X",
                "DTS-HD MA + DTS:X IMAX": "DTS-HD Master Audio + DTS:X IMAX"}.get(prof, f"DTS ({prof})")
    lossless = codec in ("truehd", "mlp", "flac", "alac") or codec.startswith("pcm") or "MA" in prof
    lines.append(f"Кодек:            {name}" + (f"  [{prof}]" if prof and codec != "dts" else "")
                 + ("  — без потерь" if lossless else "  — с потерями"))
    lines.append(f"Объёмный формат:  {', '.join(immersive) if immersive else 'нет (канальный звук)'}")
    ch = st.get("channels")
    lay = st.get("channel_layout") or "?"
    lines.append(f"Каналы:           {ch} ({lay})" + ("  — у Atmos это канальная основа/совместимый слой, объекты сверх неё"
                                                    if immersive else ""))
    sr = st.get("sample_rate")
    bits = st.get("bits_per_raw_sample") or st.get("bits_per_sample")
    if bits in (None, 0, "0"):
        sf = st.get("sample_fmt", "")
        bits = None
    lines.append(f"Дискретизация:    {int(sr)/1000:g} кГц" + (f", {bits} бит" if bits else "") if sr else "Дискретизация:    ?")
    br = st.get("bit_rate") or tag(st, "BPS", "BPS-eng")
    lines.append(f"Битрейт:          {fmt_rate(br)}" + ("  (переменный, средний)" if lossless and br else ""))
    return lines


def truehd_atmos_details(ffmpeg, truehdd, path, idx):
    tmp = os.path.join(tempfile.gettempdir(), f"mkvinfo_plus_{os.getpid()}_{idx}.thd")
    try:
        code, _, err = run([ffmpeg, "-v", "error", "-y", "-i", path, "-map", f"0:{idx}", "-t", "20",
                            "-c", "copy", "-f", "truehd", tmp], timeout=300)
        if code != 0 or not os.path.exists(tmp):
            return [f"  (не удалось извлечь дорожку для truehdd: {err.strip()[:200]})"]
        code, out, err = run([truehdd, "info", tmp], timeout=300)
        txt = (out or err).strip()
        if not txt:
            return []
        keep = []
        for l in txt.splitlines():
            ls = l.strip()
            if not ls:
                continue
            if any(k in ls.lower() for k in ("presentation", "channel", "object", "dialogue", "atmos",
                                              "16-ch", "8-ch", "6-ch", "2-ch", "substream", "dynamic",
                                              "bed", "element", "drc", "mix level", "sampling")):
                keep.append("  │ " + ls)
        return ["  truehdd (первые 20 с):"] + (keep[:40] if keep else ["  │ " + l for l in txt.splitlines()[:40]])
    finally:
        try:
            os.remove(tmp)
        except Exception:
            pass



DOVI_TR = [
    ("Frames:", "Кадров разобрано:"),
    ("Profiles:", "Профили:"),
    ("Profile:", "Профиль:"),
    ("DM version:", "Версия метаданных DM:"),
    ("v2.9 count:", "кадров с CM v2.9:"),
    ("v4.0 count:", "кадров с CM v4.0:"),
    ("Scene/shot count:", "Сцен/планов:"),
    ("RPU mastering display:", "Мастеринг-дисплей (RPU):"),
    ("RPU content light level (L1):", "Яркость по L1 (в разобранных кадрах):"),
    ("L6 metadata", "L6 (метаданные HDR10 внутри DV)"),
    ("L5 offsets:", "L5 (границы активной картинки):"),
    ("L2 trims:", "L2 трим-пассы (CM v2.9) для дисплеев:"),
    ("L8 trims:", "L8 трим-пассы (CM v4.0) для дисплеев:"),
    ("L9 MDP:", "L9 исходный дисплей:"),
]


def dovi_details(dovi, path, nframes):
    tmp = os.path.join(tempfile.gettempdir(), f"mkvinfo_plus_{os.getpid()}.rpu")
    try:
        cmd = [dovi, "extract-rpu", "-i", path, "-o", tmp]
        if nframes > 0:
            cmd += ["-l", str(nframes)]
        code, out, err = run(cmd, timeout=3600)
        if code != 0 or not os.path.exists(tmp) or os.path.getsize(tmp) == 0:
            msg = (err or out).strip().splitlines()
            return ["  dovi_tool: не удалось извлечь RPU" + (f" — {msg[-1]}" if msg else "")]
        code, out, err = run([dovi, "info", "-i", tmp, "-s"], timeout=600)
        txt = out.split("Summary:", 1)[-1] if "Summary:" in out else ""
        if not txt.strip():
            return ["  dovi_tool: сводка пуста" + (f" ({err.strip()[:200]})" if err.strip() else "")]
        res = ["  dovi_tool" + (f" (первые {nframes} кадров):" if nframes > 0 else " (весь фильм):")]
        for l in txt.strip("\n").splitlines():
            ind = len(l) - len(l.lstrip())
            ls = l.strip()
            for en, ru in DOVI_TR:
                if ls.startswith(en):
                    ls = ru + ls[len(en):]
                    break
            if "(FEL)" in ls:
                ls = ls.replace("(FEL)", "(FEL — полный слой улучшения: настоящие 12 бит)")
            if "(MEL)" in ls:
                ls = ls.replace("(MEL)", "(MEL — минимальный слой: по сути 10 бит, EL почти пустой)")
            res.append("  │ " + " " * max(ind - 2, 0) + ls)
        return res
    finally:
        try:
            os.remove(tmp)
        except Exception:
            pass


def flags_line(st, mkv_track=None):
    d = st.get("disposition") or {}
    f = []
    if d.get("default"): f.append("по умолчанию")
    if d.get("forced"): f.append("принудительная")
    if d.get("hearing_impaired"): f.append("для слабослышащих")
    if d.get("visual_impaired"): f.append("для слабовидящих")
    if d.get("comment"): f.append("комментарий")
    if d.get("original"): f.append("оригинал")
    if d.get("attached_pic"): f.append("обложка")
    return ", ".join(f) if f else "—"


def main():
    ap = argparse.ArgumentParser(description="Подробная информация о видеофайле")
    ap.add_argument("file")
    ap.add_argument("--ffprobe")
    ap.add_argument("--ffmpeg")
    ap.add_argument("--truehdd")
    ap.add_argument("--dovi-tool", dest="dovi_tool")
    ap.add_argument("--dv-frames", type=int, default=1000,
                    help="сколько кадров разобрать dovi_tool (0 = весь фильм, долго)")
    ap.add_argument("--frames", type=int, default=120, help="сколько кадров просмотреть на HDR10+/DV RPU")
    ap.add_argument("--json", action="store_true", help="дополнительно вывести сырой JSON ffprobe")
    a = ap.parse_args()

    path = a.file
    if not os.path.exists(path):
        sys.exit(f"Файл не найден: {path}")
    ffprobe = find_tool("ffprobe", a.ffprobe)
    if not ffprobe:
        sys.exit("Не найден ffprobe. Укажите путь: --ffprobe \"C:\\...\\ffprobe.exe\"")
    near = os.path.dirname(ffprobe)
    ffmpeg = find_tool("ffmpeg", a.ffmpeg, near)
    truehdd = find_tool("truehdd", a.truehdd, near)
    dovi = find_tool("dovi_tool", a.dovi_tool, near)
    mkvmerge = find_tool("mkvmerge", None, r"C:\Program Files\MKVToolNix")

    code, out, err = run([ffprobe, "-v", "error", "-show_format", "-show_streams", "-show_chapters",
                          "-of", "json", path], timeout=600)
    if code != 0:
        sys.exit(f"ffprobe не смог прочитать файл:\n{err}")
    info = json.loads(out)
    fmt = info.get("format", {})
    streams = info.get("streams", [])
    chapters = info.get("chapters", [])

    mkv = None
    if mkvmerge:
        c2, o2, _ = run([mkvmerge, "-J", path], timeout=120)
        if c2 in (0, 1):
            try:
                mkv = json.loads(o2)
            except Exception:
                mkv = None

    W = 78
    print("═" * W)
    print(f" {os.path.basename(path)}")
    print("═" * W)
    print(f"Контейнер:        {fmt.get('format_long_name', fmt.get('format_name'))}")
    print(f"Размер:           {fmt_size(fmt.get('size', os.path.getsize(path)))}")
    print(f"Длительность:     {fmt_dur(fmt.get('duration'))}")
    print(f"Общий битрейт:    {fmt_rate(fmt.get('bit_rate'))}")
    t = (fmt.get("tags") or {})
    for k in ("title", "encoder", "creation_time"):
        for kk, v in t.items():
            if kk.lower() == k:
                print(f"{ {'title':'Название:','encoder':'Создан:','creation_time':'Дата:'}[k]:<18}{v}")
    if mkv and mkv.get("container", {}).get("properties", {}).get("writing_application"):
        print(f"{'Записан:':<18}{mkv['container']['properties']['writing_application']}")
    print(f"Главы:            {len(chapters)}")

    groups = {"video": [], "audio": [], "subtitle": [], "attachment": [], "data": []}
    for s in streams:
        groups.setdefault(s.get("codec_type", "data"), []).append(s)

    for kind, title in (("video", "ВИДЕО"), ("audio", "АУДИО"), ("subtitle", "СУБТИТРЫ")):
        for n, st in enumerate(groups.get(kind, []), 1):
            d = st.get("disposition") or {}
            if kind == "video" and d.get("attached_pic"):
                continue
            print()
            lang = tag(st, "language") or "und"
            ttl = tag(st, "title") or ""
            print("─" * W)
            print(f" {title} #{n}  (поток {st['index']})  язык: {lang}" + (f"  «{ttl}»" if ttl else ""))
            print("─" * W)
            if kind == "video":
                frames = scan_video_frames(ffprobe, path, st["index"], a.frames)
                for l in describe_video(st, frames, a):
                    print(l)
                has_dv = any("DOVI" in sd.get("side_data_type", "") or "dv_profile" in sd
                             for sd in (st.get("side_data_list") or []))
                if has_dv and st.get("codec_name") == "hevc":
                    if dovi:
                        for l in dovi_details(dovi, path, a.dv_frames):
                            print(l)
                    else:
                        print("  dovi_tool не найден — FEL/MEL и подробности DV недоступны "
                              "(положите dovi_tool.exe рядом с ffprobe или укажите --dovi-tool)")
                br = st.get("bit_rate") or tag(st, "BPS", "BPS-eng")
                print(f"Битрейт:          {fmt_rate(br)}")
            elif kind == "audio":
                for l in describe_audio(st):
                    print(l)
                if st.get("codec_name") == "truehd" and truehdd and ffmpeg:
                    for l in truehd_atmos_details(ffmpeg, truehdd, path, st["index"]):
                        print(l)
            else:
                cn = st.get("codec_name", "?")
                nm = {"hdmv_pgs_subtitle": "PGS (картинки Blu-ray)", "subrip": "SRT (текст)",
                      "ass": "ASS/SSA (текст со стилями)", "dvd_subtitle": "VobSub (картинки DVD)",
                      "mov_text": "MP4 text"}.get(cn, cn)
                print(f"Формат:           {nm}")
                nf = tag(st, "NUMBER_OF_FRAMES", "NUMBER_OF_FRAMES-eng")
                if nf:
                    print(f"Элементов:        {nf}")
            print(f"Флаги:            {flags_line(st)}")
            dur = tag(st, "DURATION", "DURATION-eng")
            if dur:
                print(f"Длительность:     {dur}")

    att = groups.get("attachment", [])
    if att:
        print()
        print(f"Вложения: {len(att)} (" + ", ".join(tag(s, 'filename') or '?' for s in att[:6])
              + (", …" if len(att) > 6 else "") + ")")

    print()
    print("Инструменты: ffprobe" + (", mkvmerge" if mkv else "") + (", truehdd" if truehdd else "")
          + (", dovi_tool" if dovi else ""))
    if a.json:
        print(json.dumps(info, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
