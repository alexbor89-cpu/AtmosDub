# -*- coding: utf-8 -*-


def parse_verify(text):
    dur = None
    m = re.search(r"Duration\s+(\d+):(\d+):([\d.]+)", text)
    if m:
        dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    branches = []
    for m in re.finditer(r"Branch\s+\d+\s+\d+\s+0x[0-9A-Fa-f]+\s+(\d+):(\d+):([\d.]+)\s+\d+\s+(\w+)", text):
        t = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
        branches.append(t)
    return dur, branches


def parse_info(text):
    pres = {}
    cur = None
    for line in text.splitlines():
        s = line.strip()
        m = re.match(r"Presentation (\d+)$", s)
        if m:
            cur = int(m.group(1)); pres[cur] = {}; continue
        if cur is None:
            continue
        for key, rx in (("channels", r"Number of channels\s+(\d+)"), ("elements", r"Number of elements\s+(\d+)"),
                        ("type", r"Presentation type\s+(.+)"), ("drc", r"DRC on by default\s+(\w+)"),
                        ("dialnorm", r"Dialogue Level\s+(-?\d+)"), ("mix", r"Mix Level\s+(\d+)"),
                        ("format", r"Channel format\s+(.+)")):
            m = re.match(rx, s)
            if m:
                pres[cur][key] = m.group(1).strip()
    return pres


def dme_cheatsheet(pres, duration, atmos_path, out_path):
    fps = 24
    frames = int(duration * fps)
    tc = f"{frames // (fps * 3600):02d}:{frames // (fps * 60) % 60:02d}:{frames // fps % 60:02d}:{frames % fps:02d}"
    p3, p2, p1, p0 = (pres.get(i, {}) for i in (3, 2, 1, 0))
    dn = lambda d, dflt: d.get("dialnorm", dflt)
    L = []
    L.append("ШПАРГАЛКА ДЛЯ DOLBY MEDIA ENCODER")
    L.append("=" * 58)
    L.append("")
    L.append("INPUT")
    L.append(f"  [x] Dolby Atmos → Browse → {atmos_path}")
    L.append("  [ ] Channel-based, [ ] Video — выключены")
    L.append("")
    L.append("COMMON SETTINGS")
    L.append("  Content Type:   General")
    L.append(f"  Frame rate:     {fps}")
    L.append("  Start:          00:00:00:00")
    L.append(f"  End:            оставьте значение, которое подставил DME (≈ {tc})")
    L.append("                  — он берёт точную длину мастера; больше ставить нельзя")
    L.append("  Dialogue Intelligence: можно выключить (dialnorm задаём вручную)")
    L.append("")
    L.append("OUTPUT FORMAT SETTINGS")
    L.append("  [x] Dolby TrueHD")
    L.append("    [x] Dolby Atmos presentation (Independent)")
    L.append(f"        Number of elements:  {p3.get('elements', '14')}   (как в оригинале)")
    L.append("        DRC:                 Film Light (действует, только если плеер включит сжатие)")
    L.append("        Legacy authoring tools compatibility: включено")
    L.append("")
    L.append("    8-, 6- и 2-канальные презентации: НЕ ТРОГАЙТЕ, оставьте как по умолчанию.")
    L.append("    DME сам создаёт их сведением из Atmos. 2-канальную не включайте —")
    L.append("    с ней он отказывается кодировать.")
    L.append("    Если у них активен пункт «Surround channel 3 dB attenuation» — выключите его.")
    L.append("")
    L.append("  Generic options")
    L.append(f"    Dialnorm:  вручную  {dn(p3, '-27')} дБ   (Atmos/7.1/5.1 оригинала {dn(p3,'-27')}/"
             f"{dn(p2,'-27')}/{dn(p1,'-27')}, стерео {dn(p0,'-33')})")
    L.append("    Optimize data rate:  выключено")
    L.append("  Embedded timecode")
    L.append("    Mode:  ВЫКЛЮЧИТЬ таймкод (не «Use input timecode»)")
    L.append("           — тогда программа возьмёт файл как есть, без лишней копии")
    L.append("")
    L.append("  Output → Browse →")
    L.append(f"    {out_path}")
    L.append("")
    L.append("Затем Add to queue → Encode.")
    L.append("Энкодеру нужно ещё ~25 ГБ временного места на системном диске.")
    L.append("Программа сама увидит готовый файл и продолжит.")
    L.append("Пока DME кодирует, она уже готовит данные для итоговой проверки.")
    return "\n".join(L)
