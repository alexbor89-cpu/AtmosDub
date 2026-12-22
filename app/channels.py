# -*- coding: utf-8 -*-


LAYOUT_FALLBACK = {
    "3.0": "FL+FR+FC", "3.1": "FL+FR+FC+LFE", "4.0": "FL+FR+FC+BC", "4.1": "FL+FR+FC+LFE+BC",
    "5.0": "FL+FR+FC+BL+BR", "5.0(side)": "FL+FR+FC+SL+SR", "5.1": "FL+FR+FC+LFE+BL+BR",
    "5.1(side)": "FL+FR+FC+LFE+SL+SR", "6.0": "FL+FR+FC+BC+SL+SR", "6.1": "FL+FR+FC+LFE+BC+SL+SR",
    "7.0": "FL+FR+FC+BL+BR+SL+SR", "7.1": "FL+FR+FC+LFE+BL+BR+SL+SR", "7.1(wide)": "FL+FR+FC+LFE+BL+BR+FLC+FRC",
    "7.1(wide-side)": "FL+FR+FC+LFE+FLC+FRC+SL+SR",
}
DEFAULT_LAYOUT = {3: "3.0", 4: "4.0", 5: "5.0", 6: "5.1", 7: "6.1", 8: "7.1"}


def layout_channels(ffmpeg, layout, nch):
    layout = layout or DEFAULT_LAYOUT.get(nch, "")
    table = dict(LAYOUT_FALLBACK)
    try:
        r = subprocess.run([ffmpeg, "-hide_banner", "-layouts"], stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, creationflags=NOWIN)
        for line in r.stdout.decode("utf-8", "replace").splitlines():
            m = re.match(r"(\S+)\s+([A-Z]+(?:\+[A-Z]+)+)\s*$", line.strip())
            if m:
                table[m.group(1)] = m.group(2)
    except Exception:
        pass
    names = table.get(layout, "").split("+") if table.get(layout) else []
    if len(names) != nch or "FC" not in names:
        raise RuntimeError(f"Раскладка оригинала «{layout or nch}» без понятного центрального канала — "
                           "заменить речь в ней программа не может.")
    return layout, names


THD_FFMPEG = {"on": True, "dme": False}


def out_format(en, no_dme=False):
    ch, codec = en["channels"], en["codec"]
    lay = {6: "5.1", 5: "5.0", 3: "3.0", 4: "4.0", 8: "7.1"}.get(ch, f"{ch}ch")
    lossless_src = codec in ("dts", "flac") or str(codec).startswith("pcm_")
    if lossless_src and ch in (6, 8) and not no_dme and dme_ch_ready():
        return "truehd_dme", [], ".thd", f"Dolby TrueHD {lay}"
    if codec == "truehd" and ch in (6, 8) and THD_FFMPEG["on"] and THD_FFMPEG["dme"] and not no_dme:
        return "truehd_dme", [], ".thd", f"Dolby TrueHD {lay}"
    if codec == "truehd" and ch <= 6 and THD_FFMPEG["on"]:
        return "truehd", ["-c:a", "truehd", "-strict", "-2"], ".thd", f"Dolby TrueHD {lay}"
    if ch > 6:
        return "flac", ["-c:a", "flac", "-sample_fmt", "s32", "-bits_per_raw_sample", "24"], ".flac", \
               f"FLAC {'7.1' if ch == 8 else str(ch) + 'ch'}"
    if codec == "ac3":
        return "ac3", ["-c:a", "ac3", "-b:a", "640k"], ".ac3", f"Dolby Digital {lay}"
    return "eac3", ["-c:a", "eac3", "-b:a", "1024k"], ".eac3", f"Dolby Digital Plus {lay}"


def track_dtsx(t):
    return bool(t) and bool(t.get("dtsx") or (t.get("codec") == "dts" and "DTS:X" in (t.get("profile") or "")))


def dtsx_objects(t):
    if not track_dtsx(t) or t.get("atmos"):
        return False
    try:
        return bool(find_dtsx())
    except Exception:
        return False


def format_text(en):
    if en.get("atmos"):
        return "Dolby Atmos: замена речи в объектах, кодирование в Dolby Media Encoder"
    if dtsx_objects(en):
        return ("DTS:X: объекты раскроет dtsx-decode, замена речи в объектах, кодирование в Dolby TrueHD Atmos "
                "через Dolby Media Encoder")
    codec, name, ext, title = out_format(en)
    t = f"без Atmos: программа заменит центральный канал и сама закодирует в {title}"
    if en.get("joc"):
        try:
            cav = find_cavernize()
        except Exception:
            cav = None
        t = ("DD+ Atmos: объекты раскроет Cavernize, замена речи в объектах, кодирование в DD+ Atmos через DME"
             if cav else "DD+ Atmos: объекты не сохранятся, будет " + title +
             " (чтобы сохранить Atmos — «Инструменты» → Cavernize)")
    elif track_dtsx(en):
        t = ("DTS:X: объекты не сохранятся, будет " + title +
             " (чтобы сохранить объекты — «Инструменты» → «dtsx-decode» → «Скачать»)")
    return t


def dialnorm_of(path):
    try:
        with open(path, "rb") as f:
            d = f.read(1 << 16)
    except Exception:
        return None
    i = d.find(b"\x0b\x77")
    if i < 0 or i + 8 > len(d):
        return None
    bits = int.from_bytes(d[i + 2:i + 12], "big")
    nb = 80
    def take(n):
        nonlocal nb
        nb -= n
        return (bits >> nb) & ((1 << n) - 1)
    bsid = (d[i + 5] >> 3) & 0x1F
    if bsid <= 10:
        take(16); take(8)
        take(5); take(3)
        acmod = take(3)
        if acmod & 1 and acmod != 1: take(2)
        if acmod & 4: take(2)
        if acmod == 2: take(2)
        take(1)
        dn = take(5)
    else:
        take(2); take(3); take(11)
        fscod = take(2)
        take(2)
        take(3); take(1); take(5)
        dn = take(5)
    return -(dn or 31)
