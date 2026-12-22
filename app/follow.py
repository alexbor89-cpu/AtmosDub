# -*- coding: utf-8 -*-


def caf_layout_partial(path):
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as f:
            h = f.read(min(size, 1 << 16))
    except Exception:
        return None
    if len(h) < 8 or h[:4] != b"caff":
        return None
    p, nch = 8, None
    while p + 12 <= len(h):
        t = h[p:p + 4]
        sz = struct.unpack(">q", h[p + 4:p + 12])[0]
        if t == b"desc" and p + 12 + 32 <= len(h):
            rate, fmt, flags, bpp, fpp, ch, bpc = struct.unpack(">d4sIIIII", h[p + 12:p + 44])
            if fmt != b"lpcm" or bpc != 24 or flags & 2:
                return None
            nch = ch
        if t == b"data":
            return (p + 12 + 4, nch) if nch else None
        if sz < 0:
            return None
        p += 12 + sz
    return None


class MetaFollow:

    def __init__(self, path):
        self.path = path
        self.pos = 0
        self.buf = b""
        self.cur = None
        self.cur_sp = None
        self.ramp = {}
        self.trans = {}
        self.max_sp = -1
        self.first_sp = None
        self.first_ids = set()
        self.bad = False
        self.processed = 0

    def feed(self):
        try:
            with open(self.path, "rb") as f:
                f.seek(self.pos)
                data = f.read()
        except Exception:
            return
        if not data:
            return
        self.pos += len(data)
        self.buf += data
        lines = self.buf.split(b"\n")
        self.buf = lines.pop()
        for raw in lines:
            line = raw.decode("utf-8", "replace")
            m = re.match(r"\s*-\s*ID:\s*(\d+)", line)
            if m:
                self.cur = int(m.group(1)); self.cur_sp = None; continue
            if self.cur is None:
                continue
            m = re.match(r"\s*samplePos:\s*(\d+)", line)
            if m:
                sp = int(m.group(1))
                self.cur_sp = sp
                if sp < self.processed:
                    self.bad = True
                if self.first_sp is None:
                    self.first_sp = sp
                if sp == self.first_sp:
                    self.first_ids.add(self.cur)
                self.max_sp = max(self.max_sp, sp)
                continue
            m = re.match(r"\s*rampLength:\s*(\d+)", line)
            if m:
                self.ramp[self.cur] = int(m.group(1)); continue
            m = re.match(r"\s*pos:\s*\[([^\]]*)\]", line)
            if m and self.cur_sp is not None:
                p = [float(v) for v in m.group(1).split(",")]
                c = 1 if is_center(p) else 0
                lst = self.trans.setdefault(self.cur, [])
                if not lst or lst[-1][2] != c:
                    lst.append((self.cur_sp, self.ramp.get(self.cur, 0), c))

    def safe_until(self):
        return max(self.max_sp, 0)

    def beds(self):
        return sorted(i for i in self.first_ids if i < 10)


def follow_en_mix(audio, meta_path, out_path, finished, runner, log):
    CH = 48000 * 10
    mf = MetaFollow(meta_path)
    lay = None
    while lay is None:
        runner.check()
        lay = caf_layout_partial(audio)
        if lay is None:
            if finished.is_set():
                return None
            time.sleep(0.5)
    off, nch = lay
    fb = nch * 3
    pos = 0
    beds = None
    with open(audio, "rb") as f, open(out_path, "wb") as fo:
        dec = Decim3(fo)
        while True:
            runner.check()
            fin = finished.is_set()
            mf.feed()
            if mf.bad:
                log("  (сводка во время записи: необычный порядок метаданных — будет обычный проход)")
                return None
            if beds is None and mf.max_sp > (mf.first_sp if mf.first_sp is not None else 0):
                beds = mf.beds()
            try:
                avail = (os.path.getsize(audio) - off) // fb
            except Exception:
                avail = pos
            limit = avail if fin else min(avail, mf.safe_until())
            if beds is None:
                if fin:
                    beds = mf.beds()
                else:
                    time.sleep(0.3); continue
            if limit - pos >= CH or (fin and limit > pos):
                n = min(CH, limit - pos)
                f.seek(off + pos * fb)
                raw = np.frombuffer(f.read(n * fb), dtype=np.uint8)
                n = len(raw) // fb
                if n == 0:
                    if fin:
                        break
                    time.sleep(0.3); continue
                b = raw[:n * fb].reshape(n, nch, 3).astype(np.int32)
                x = ((b[:, :, 0] << 24) | (b[:, :, 1] << 16) | (b[:, :, 2] << 8)) >> 8
                x = x.astype(np.float64) / 8388608.0
                mix = np.zeros(n)
                nb = len(beds)
                for k in range(nb, nch):
                    oid = 10 + (k - nb)
                    tr = mf.trans.get(oid)
                    if tr and any(t[2] for t in tr):
                        w = center_weights_chunk(weight_segments(tr, pos + n), pos, pos + n)
                        mix += x[:, k] * (1.0 - w)
                    else:
                        mix += x[:, k]
                dec.push(mix)
                pos += n
                mf.processed = pos
            elif fin:
                break
            else:
                time.sleep(0.5)
        dec.close()
    return {"beds": beds, "nch": nch, "frames": pos}
