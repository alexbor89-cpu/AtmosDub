# -*- coding: utf-8 -*-


def bd_playlist_dir(path):
    p = os.path.abspath(path)
    cands = []
    if os.path.isdir(p):
        cands += [os.path.join(p, "BDMV", "PLAYLIST"), os.path.join(p, "PLAYLIST")]
    else:
        d = os.path.dirname(p)
        if os.path.basename(d).upper() in ("STREAM", "PLAYLIST"):
            cands.append(os.path.join(os.path.dirname(d), "PLAYLIST"))
    for c in cands:
        if os.path.isdir(c):
            return c
    return None


def bd_main_playlist(mkvmerge, pl_dir):
    best = None
    for f in sorted(os.listdir(pl_dir)):
        if not f.lower().endswith(".mpls"):
            continue
        fp = os.path.join(pl_dir, f)
        try:
            r = subprocess.run([mkvmerge, "-J", fp], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                               creationflags=NOWIN, timeout=60)
            j = json.loads(r.stdout.decode("utf-8", "replace"))
            props = j.get("container", {}).get("properties", {})
            dur = (props.get("playlist_duration") or 0) / 1e9
            parts = len(props.get("playlist_file") or [])
        except Exception:
            continue
        if dur and (best is None or dur > best[1]):
            best = (fp, dur, parts)
    return best



def _ps_quote(p):
    return ps_quote(p)


def _ps_run(script, timeout):
    import base64 as _b64
    enc = _b64.b64encode(script.encode("utf-16-le")).decode("ascii")
    return subprocess.run([win_exe("powershell"), "-NoProfile", "-NonInteractive", "-EncodedCommand", enc],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NOWIN, timeout=timeout)


def iso_is_sparse(path):
    try:
        return bool(getattr(os.stat(path), "st_file_attributes", 0) & 0x200)
    except OSError:
        return False


def iso_unsparse(path, timeout=120):
    if not IS_WIN:
        return False
    q_ = _ps_quote(os.path.abspath(path))
    ps = (f"$p = {q_}; Start-Process -FilePath ($env:SystemRoot + '\\System32\\fsutil.exe') -Verb RunAs -Wait -WindowStyle Hidden "
          "-ArgumentList ('sparse setflag \"' + $p + '\" 0')")
    try:
        _ps_run(ps, timeout)
    except Exception:
        return False
    return not iso_is_sparse(path)


def iso_mount(path, timeout=90):
    if not IS_WIN:
        raise RuntimeError("подключение образов .iso поддерживается только в Windows")
    q_ = _ps_quote(os.path.abspath(path))
    ps = ("[Console]::OutputEncoding = [Text.Encoding]::UTF8; $ErrorActionPreference = 'Stop'; try { "
          f"$i = Get-DiskImage -ImagePath {q_}; "
          f"if (-not $i.Attached) {{ $i = Mount-DiskImage -ImagePath {q_} -PassThru }}; "
          "Start-Sleep -Milliseconds 700; "
          f"$l = (Get-DiskImage -ImagePath {q_} | Get-Volume).DriveLetter; Write-Output ('DRIVE:' + $l) "
          "} catch { Write-Output ('ERR:' + $_.Exception.Message); exit 3 }")
    r = _ps_run(ps, timeout)
    out = r.stdout.decode("utf-8", "replace")
    for ln in out.splitlines():
        ln = ln.strip()
        if ln.startswith("DRIVE:") and len(ln) >= 7 and ln[6].isalpha():
            return ln[6].upper() + ":\\"
    msg = "\n".join(ln.strip()[4:] for ln in out.splitlines() if ln.strip().startswith("ERR:")).strip()
    if not msg:
        msg = (r.stderr.decode("utf-8", "replace") or out).strip()[-400:] or "Windows не вернула букву диска"
    raise RuntimeError(msg)


def iso_dismount(path):
    if not IS_WIN:
        return
    try:
        _ps_run(f"Dismount-DiskImage -ImagePath {_ps_quote(os.path.abspath(path))} | Out-Null", 60)
    except Exception:
        pass
