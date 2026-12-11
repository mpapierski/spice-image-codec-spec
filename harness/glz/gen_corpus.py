#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Generate the GLZ conformance corpus with the reference encoder, and check it with the reference
decoder.

Usage: python3 -I harness/glz/gen_corpus.py <glzref> <out-dir>

A case is a sequence of images encoded through one dictionary (`glzref encode`), so later streams
may copy from earlier images. For image k of a case the script writes <case>/<k>.raw (the
encoder's input, rows in storage order), <case>/<k>.glz (the stream) and, for palette types,
<case>/<k>.pal (little-endian 32-bit entries). GLZ is lossless, so the expected output of every
stream follows from its input: manifest.json records the SHA-256 of the output for each output
type of the pairs of LZ spec §4.3, computed here from the input.

The reference decoder (`glzref decode`) then decodes each case in its arrival order, and its
RGB32 or RGBA output is compared with the expected output wherever it can decode the stream. The
manifest records, per image, "match" or why it was not compared.

The reference encoder does not produce XXXA or A8 streams. Those cases are made from encoder
output: A8 from PLT8 cases with the type changed (the payloads are the same: one-byte units,
stride W), XXXA from RGBA cases by keeping only the alpha payload.
"""
import hashlib
import json
import os
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib

TYPES = {1: "PLT1_LE", 2: "PLT1_BE", 3: "PLT4_LE", 4: "PLT4_BE", 5: "PLT8", 6: "RGB16",
         7: "RGB24", 8: "RGB32", 9: "RGBA", 10: "XXXA", 11: "A8"}
PPB = {1: 8, 2: 8, 3: 2, 4: 2, 5: 1}
BPP = {6: 2, 7: 3, 8: 4, 9: 4, 10: 4, 11: 1}
BITS = {1: 1, 2: 1, 3: 4, 4: 4, 5: 8}
AS_TYPES = {1: [1, 8], 2: [2, 8], 3: [3, 8], 4: [4, 8], 5: [5, 8], 6: [6, 8], 7: [7, 8], 8: [8],
            9: [9], 10: [10], 11: [11, 8]}


def stride_of(t, w):
    return (w + PPB[t] - 1) // PPB[t] if t in PPB else w * BPP[t]


# ------------------------------------------------------------------ content

def field(kind, w, h, rng, top):
    """h rows of w values in [0, top)."""
    if kind == "flat":
        v = rng.randrange(top)
        return [[v] * w for _ in range(h)]
    if kind == "noise":
        return [[rng.randrange(top) for _ in range(w)] for _ in range(h)]
    if kind == "few":
        pal = [rng.randrange(top) for _ in range(3)]
        rows, v = [], pal[0]
        for _ in range(h):
            row = []
            for _ in range(w):
                if rng.random() < 0.08:
                    v = rng.choice(pal)
                row.append(v)
            rows.append(row)
        return rows
    if kind == "periodic":
        px, py = rng.randrange(2, 9), rng.randrange(1, 5)
        tile = [[rng.randrange(top) for _ in range(px)] for _ in range(py)]
        return [[tile[y % py][x % px] for x in range(w)] for y in range(h)]
    if kind == "gradient":
        return [[(x * 3 + y * 5) % top for x in range(w)] for y in range(h)]
    if kind == "text":
        bg, fg = rng.randrange(top), rng.randrange(top)
        rows = [[bg] * w for _ in range(h)]
        for _ in range(max(1, w * h // 60)):
            x0, y0 = rng.randrange(w), rng.randrange(h)
            for dy in range(min(5, h - y0)):
                for dx in range(min(3, w - x0)):
                    if rng.random() < 0.6:
                        rows[y0 + dy][x0 + dx] = fg
        return rows
    if kind == "mixed":
        a, b = field("noise", w, h, rng, top), field("periodic", w, h, rng, top)
        return [[a[y][x] if (x // 8 + y // 8) % 3 == 0 else b[y][x] for x in range(w)]
                for y in range(h)]
    raise ValueError(kind)


def colours(rng, n):
    return [(rng.randrange(256), rng.randrange(256), rng.randrange(256), rng.randrange(256))
            for _ in range(n)]


def render(t, fld, w, h, cols, rng, b15=False):
    """The encoder's input for type t: rows in storage order, stride bytes each."""
    s = stride_of(t, w)
    out = bytearray()
    for y in range(h):
        row = fld[y]
        if t in PPB:
            p, bits = PPB[t], BITS[t]
            idx = list(row) + [rng.randrange(1 << bits) for _ in range(s * p - w)]  # padding
            for i in range(s):
                grp = idx[i * p:(i + 1) * p]
                b = 0
                for j, v in enumerate(grp):
                    v &= (1 << bits) - 1
                    if t in (1, 3):     # low bits first
                        b |= v << (j * bits)
                    else:               # high bits first
                        b |= v << (8 - (j + 1) * bits)
                out.append(b)
        elif t == 6:
            for v in row:
                c = cols[v]
                x = ((c[2] >> 3) << 10) | ((c[1] >> 3) << 5) | (c[0] >> 3)
                if b15 and rng.random() < 0.3:
                    x |= 0x8000
                out += struct.pack("<H", x)
        elif t == 7:
            for v in row:
                out += bytes(cols[v][:3])
        elif t == 8:
            for v in row:
                out += bytes(cols[v][:3]) + bytes([rng.randrange(256)])   # unused byte
        elif t == 9:
            for v in row:
                out += bytes(cols[v])
        else:
            raise ValueError(t)
    return bytes(out)


def palette_for(t, rng, entries=None):
    n = entries or {1: 2, 2: 2, 3: 16, 4: 16, 5: 256}[t]
    return [rng.randrange(1 << 32) for _ in range(n)]


# ------------------------------------------------------------------ expected outputs

def x5(c):
    return (c << 3) | (c >> 2)


def expected(t, w, h, raw, pal):
    """{output type: bytes} for the pairs of LZ spec §4.3, from the encoder's input."""
    s = stride_of(t, w)
    out = {}
    if t in PPB:
        out[t] = raw
        p, bits = PPB[t], BITS[t]
        P = len(pal)
        rgb = bytearray()
        for b in raw:
            for j in range(p):
                if t in (1, 3):
                    i = (b >> (j * bits)) & ((1 << bits) - 1)
                else:
                    i = (b >> (8 - (j + 1) * bits)) & ((1 << bits) - 1)
                e = pal[i] if t in (1, 2) else pal[i % P]
                rgb += bytes([e & 255, (e >> 8) & 255, (e >> 16) & 255, 0])
        out[8] = bytes(rgb)
    elif t == 6:
        out[6] = raw
        rgb = bytearray()
        for i in range(0, len(raw), 2):
            v = raw[i] | raw[i + 1] << 8
            rgb += bytes([x5(v & 31), x5((v >> 5) & 31), x5((v >> 10) & 31), 0])
        out[8] = bytes(rgb)
    elif t == 7:
        out[7] = raw
        out[8] = b"".join(raw[i:i + 3] + b"\0" for i in range(0, len(raw), 3))
    elif t == 8:
        out[8] = b"".join(raw[i:i + 3] + b"\0" for i in range(0, len(raw), 4))
    elif t == 9:
        out[9] = raw
    elif t == 10:
        out[10] = b"".join(b"\0\0\0" + raw[i + 3:i + 4] for i in range(0, len(raw), 4))
    elif t == 11:
        out[11] = raw
        out[8] = b"".join(b"\0\0\0" + bytes([v]) for v in raw)
    return out


# ------------------------------------------------------------------ stream walking

def walk(d):
    """Items of a stream, by the rules as read: returns (passes, stats); a pass is (start, end)."""
    t = d[8] & 15
    w, h, s = struct.unpack(">III", d[9:21])
    N = s * h if t in PPB else w * h
    kinds = [t] if t not in (9, 10) else ([9, "a"] if t == 9 else ["a"])
    p, passes = 33, []
    st = {"literal": 0, "same": 0, "cross": 0, "maxD": 0, "max_o": 0, "max_d": 0, "max_L": 0,
          "F1": 0, "V1": 0, "ext": 0, "dbytes": 0}
    for kind in kinds:
        unit = 1 if (kind == "a" or kind in PPB or kind == 11) else (2 if kind == 6 else 3)
        beta = 2 if unit == 1 else (1 if unit == 2 else 0)
        n, start = 0, p
        while n < N:
            c = d[p]; p += 1
            if c < 32:
                n += c + 1; p += (c + 1) * unit; st["literal"] += 1
                continue
            L, F, o = c >> 5, (c >> 4) & 1, c & 15
            if L == 7:
                while True:
                    b = d[p]; p += 1; L += b; st["ext"] += 1
                    if b != 255:
                        break
            o += d[p] << 4; p += 1
            b2 = d[p]; p += 1
            k = b2 >> 6
            st["dbytes"] = max(st["dbytes"], k)
            if not F:
                D = b2 & 63
                for i in range(k):
                    D += d[p] << (6 + 8 * i); p += 1
            else:
                st["F1"] += 1
                o += (b2 & 31) << 12
                D = 0
                for i in range(k):
                    D += d[p] << (8 * i); p += 1
                if (b2 >> 5) & 1:
                    o += d[p] << 17; p += 1; st["V1"] += 1
            L += beta
            st["max_L"] = max(st["max_L"], L)
            if D:
                st["cross"] += 1; st["maxD"] = max(st["maxD"], D); st["max_o"] = max(st["max_o"], o)
            else:
                st["same"] += 1; st["max_d"] = max(st["max_d"], o + 1)
            n += L
        passes.append((start, p))
    return passes, st


def deps(d):
    """Ids of the images a stream copies from."""
    t = d[8] & 15
    iid = struct.unpack(">Q", d[21:29])[0]
    out = set()
    w, h, s = struct.unpack(">III", d[9:21])
    N = s * h if t in PPB else w * h
    kinds = [t] if t not in (9, 10) else ([9, "a"] if t == 9 else ["a"])
    p = 33
    for kind in kinds:
        unit = 1 if (kind == "a" or kind in PPB or kind == 11) else (2 if kind == 6 else 3)
        beta = 2 if unit == 1 else (1 if unit == 2 else 0)
        n = 0
        while n < N:
            c = d[p]; p += 1
            if c < 32:
                n += c + 1; p += (c + 1) * unit
                continue
            L, F = c >> 5, (c >> 4) & 1
            if L == 7:
                while True:
                    b = d[p]; p += 1; L += b
                    if b != 255:
                        break
            p += 1
            b2 = d[p]; p += 1
            k = b2 >> 6
            if not F:
                D = b2 & 63
                for i in range(k):
                    D += d[p] << (6 + 8 * i); p += 1
            else:
                D = 0
                for i in range(k):
                    D += d[p] << (8 * i); p += 1
                if (b2 >> 5) & 1:
                    p += 1
            if D:
                out.add(iid - D)
            n += L + beta
    return out


# ------------------------------------------------------------------ cases

class Img:
    def __init__(self, t, w, h, td, fld, cols, enc=0, seg=0, pal=None, b15=False):
        self.t, self.w, self.h, self.td, self.fld, self.cols = t, w, h, td, fld, cols
        self.enc, self.seg, self.pal, self.b15 = enc, seg, pal, b15


def shift_rows(fld, dy, rng, top):
    w = len(fld[0])
    new = [[rng.randrange(top) for _ in range(w)] for _ in range(dy)]
    return fld[dy:] + new


def overlay(fld, rng, top):
    h, w = len(fld), len(fld[0])
    out = [list(r) for r in fld]
    x0, y0 = rng.randrange(w), rng.randrange(h)
    v = rng.randrange(top)
    for y in range(y0, min(h, y0 + max(1, h // 4))):
        for x in range(x0, min(w, x0 + max(1, w // 3))):
            out[y][x] = v if rng.random() < 0.7 else rng.randrange(top)
    return out


def top_of(t, pal=None):
    if t in PPB:
        return min(1 << BITS[t], len(pal)) if t >= 3 else 2
    return 64


def build_cases():
    cases = []

    def add(name, imgs, window=1 << 20, encoders=1, order=None, note=None):
        cases.append({"name": name, "imgs": imgs, "window": window, "encoders": encoders,
                      "order": order, "note": note})

    def rng_for(name):
        return random.Random(zlib.crc32(name.encode()))

    sizes = [(1, 1), (3, 1), (7, 5), (17, 13), (64, 48), (130, 9)]
    kinds = ["flat", "noise", "few", "periodic", "gradient", "text", "mixed"]
    # A. one image of every encodable type, size class and both row orders
    for t in range(1, 10):
        for i, (w, h) in enumerate(sizes):
            kind = kinds[(i + t) % len(kinds)]
            for td in (1, 0):
                name = f"single_{TYPES[t].lower()}_{kind}_{w}x{h}_{'td' if td else 'bu'}"
                rng = rng_for(name)
                pal = palette_for(t, rng) if t in PPB else None
                cols = colours(rng, 64)
                add(name, [Img(t, w, h, td, field(kind, w, h, rng, top_of(t, pal)), cols, pal=pal)])
    # B. the same image three times
    for t in range(1, 10):
        for (w, h) in [(17, 13), (64, 48)]:
            name = f"repeat_{TYPES[t].lower()}_{w}x{h}"
            rng = rng_for(name)
            pal = palette_for(t, rng) if t in PPB else None
            cols = colours(rng, 64)
            f = field("mixed", w, h, rng, top_of(t, pal))
            add(name, [Img(t, w, h, 1, f, cols, pal=pal) for _ in range(3)])
    # C. scrolling: each frame moves up by a few rows
    for t, td in [(8, 1), (8, 0), (9, 1), (6, 0), (7, 1), (5, 1), (1, 1), (4, 1)]:
        w, h = 96, 64
        name = f"scroll_{TYPES[t].lower()}_{'td' if td else 'bu'}"
        rng = rng_for(name)
        pal = palette_for(t, rng) if t in PPB else None
        cols, top = colours(rng, 64), top_of(t, pal)
        f, imgs = field("text", w, h, rng, top), []
        for k in range(5):
            imgs.append(Img(t, w, h, td, f, cols, pal=pal, seg=(7 if k % 2 else 0)))
            f = shift_rows(f, rng.randrange(1, 9), rng, top)
        add(name, imgs)
    # D. a base image with a changed rectangle in each frame
    for t in (8, 9, 6, 3, 5):
        w, h = 80, 60
        name = f"overlay_{TYPES[t].lower()}"
        rng = rng_for(name)
        pal = palette_for(t, rng) if t in PPB else None
        cols, top = colours(rng, 64), top_of(t, pal)
        f, imgs = field("few", w, h, rng, top), []
        for k in range(5):
            imgs.append(Img(t, w, h, 1, f, cols, pal=pal))
            f = overlay(f, rng, top)
        add(name, imgs)
    # E. three encoders sharing one dictionary, different types interleaved
    for variant, types in [("rgb32_rgba", (8, 9, 8)), ("rgb16_rgb24", (6, 7, 6)), ("all_rgb", (8, 6, 9))]:
        name = f"encoders_{variant}"
        rng = rng_for(name)
        cols = colours(rng, 64)
        base = field("mixed", 48, 32, rng, 64)
        imgs = []
        for k in range(9):
            e = k % 3
            f = overlay(base, rng, 64) if k >= 3 else base
            imgs.append(Img(types[e], 48, 32, k % 2, f, cols, enc=e))
        add(name, imgs, encoders=3)
        add(name + "_reordered", imgs, encoders=3, order="swap")
    # F. a small window: the head moves on
    for t in (8, 6, 5, 9):
        w, h = 40, 30
        name = f"window_{TYPES[t].lower()}"
        rng = rng_for(name)
        pal = palette_for(t, rng) if t in PPB else None
        cols, top = colours(rng, 64), top_of(t, pal)
        base = field("periodic", w, h, rng, top)
        imgs = [Img(t, w, h, 1, overlay(base, rng, top) if k % 3 else base, cols, pal=pal)
                for k in range(10)]
        units = (stride_of(t, w) * h) if t in PPB else w * h
        add(name, imgs, window=int(units * 2.5) + 1)
    # G. offsets of 2^17 units and more, into another image and within one. Both images are
    # flat but for 8 or 9 rows of noise: a's last rows start at unit 512 * 256 = 2^17; b starts
    # with them and ends with a copy of its own first rows, 513 rows further on.
    for t in (8, 6, 5):
        w, h = 256, 521
        name = f"far_{TYPES[t].lower()}"
        rng = rng_for(name)
        pal = palette_for(t, rng) if t in PPB else None
        cols, top = colours(rng, 64), top_of(t, pal)
        a = field("flat", w, 512, rng, top) + field("noise", w, 9, rng, top)
        b = [list(r) for r in a[512:520]] + field("flat", w, 505, rng, top)
        b += [list(r) for r in b[:8]]
        add(name, [Img(t, w, h, 1, a, cols, pal=pal), Img(t, w, h, 1, b, cols, pal=pal)],
            window=1 << 19)
    # H. many images: matches 300 and 301 images back
    name = "many_rgb32"
    rng = rng_for(name)
    cols = colours(rng, 64)
    big = field("noise", 128, 64, rng, 64)
    imgs = [Img(8, 128, 64, 1, big, cols)]
    imgs += [Img(8, 1, 1, 1, field("noise", 1, 1, rng, 64), cols) for _ in range(299)]
    imgs.append(Img(8, 128, 4, 1, big[60:64], cols))
    imgs.append(Img(8, 128, 1, 1, big[0:1], cols))
    add(name, imgs, window=1 << 16)
    # I. long matches
    for t in (8, 9, 5, 6):
        name = f"long_{TYPES[t].lower()}"
        rng = rng_for(name)
        pal = palette_for(t, rng) if t in PPB else None
        cols, top = colours(rng, 64), top_of(t, pal)
        f = field("flat", 1000, 3, rng, top)
        g = field("noise", 1000, 3, rng, top)
        add(name, [Img(t, 1000, 3, 1, f, cols, pal=pal), Img(t, 1000, 3, 1, g, cols, pal=pal),
                   Img(t, 1000, 3, 0, g, cols, pal=pal)])
    # J. segments of 1, 2 and 5 rows
    for t, seg in [(8, 1), (9, 2), (6, 5), (5, 1), (2, 2)]:
        name = f"segments_{TYPES[t].lower()}_{seg}"
        rng = rng_for(name)
        pal = palette_for(t, rng) if t in PPB else None
        cols, top = colours(rng, 64), top_of(t, pal)
        f = field("mixed", 37, 23, rng, top)
        add(name, [Img(t, 37, 23, 0, f, cols, pal=pal, seg=seg),
                   Img(t, 37, 23, 0, overlay(f, rng, top), cols, pal=pal, seg=seg)])
    # K. palette images whose palettes differ: copies are of units, not colours
    for t in (5, 4, 2):
        name = f"palettes_differ_{TYPES[t].lower()}"
        rng = rng_for(name)
        top = top_of(t, palette_for(t, rng))
        f = field("mixed", 50, 20, rng, top)
        add(name, [Img(t, 50, 20, 1, f, None, pal=palette_for(t, rng)) for _ in range(3)],
            note="palettes differ")
    # PLT8 and PLT4 with short palettes: entry i mod P
    for t, n in [(5, 7), (3, 5)]:
        name = f"short_palette_{TYPES[t].lower()}_{n}"
        rng = rng_for(name)
        f = field("noise", 23, 9, rng, 1 << BITS[t])
        pal = palette_for(t, rng, n)
        add(name, [Img(t, 23, 9, 1, f, None, pal=pal), Img(t, 23, 9, 1, f, None, pal=pal)])
    # L. RGB16 with bit 15 set at random: only the RGB32 output is defined from the input
    name = "rgb16_bit15"
    rng = rng_for(name)
    cols = colours(rng, 8)
    f = field("few", 40, 20, rng, 8)
    add(name, [Img(6, 40, 20, 1, f, cols, b15=True), Img(6, 40, 20, 1, f, cols, b15=True)])
    return cases


# ------------------------------------------------------------------ driver

def sha(b):
    return hashlib.sha256(b).hexdigest()


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        sys.exit(f"command failed ({r.returncode}): {' '.join(cmd[:3])}...\n{r.stderr}")
    return r.stdout


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    glzref, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    if os.path.exists(out):
        shutil.rmtree(out)
    os.makedirs(out)
    manifest = {"generator": "harness/glz/gen_corpus.py", "cases": []}
    totals = {"images": 0, "checked": 0, "not_checked": 0, "differ": 0}
    agg = {"cross": 0, "same": 0, "literal": 0, "maxD": 0, "max_o": 0, "max_d": 0, "max_L": 0,
           "F1": 0, "V1": 0, "dbytes": 0}
    encoded = {}
    for case in build_cases():
        cdir = os.path.join(out, case["name"])
        os.makedirs(cdir)
        lines, raws = [], []
        for k, im in enumerate(case["imgs"]):
            rng = random.Random(zlib.crc32(f"{case['name']}/{k}".encode()))
            raw = render(im.t, im.fld, im.w, im.h, im.cols, rng, im.b15)
            raws.append(raw)
            with open(os.path.join(cdir, f"{k}.raw"), "wb") as f:
                f.write(raw)
            lines.append(f"{im.enc} {im.t} {im.w} {im.h} {im.td} {im.seg} {cdir}/{k}.raw")
            if im.pal is not None:
                with open(os.path.join(cdir, f"{k}.pal"), "wb") as f:
                    f.write(b"".join(struct.pack("<I", e) for e in im.pal))
        with open(os.path.join(cdir, "list"), "w") as f:
            f.write("\n".join(lines) + "\n")
        run([glzref, "encode", str(case["window"]), str(case["encoders"]),
             os.path.join(cdir, "list"), cdir])
        os.remove(os.path.join(cdir, "list"))
        streams = [open(os.path.join(cdir, f"{k}.glz"), "rb").read() for k in range(len(raws))]
        encoded[case["name"]] = (case, raws, streams)

    # A8 from PLT8 cases, XXXA from RGBA cases
    derived = []
    for name, (case, raws, streams) in list(encoded.items()):
        if case["note"] or name.startswith("short_palette"):
            continue                    # about palettes only
        types = {im.t for im in case["imgs"]}
        if types == {5}:
            nm = name.replace("plt8", "a8") if "plt8" in name else name + "_a8"
            new = [s[:8] + bytes([(s[8] & 0xF0) | 11]) + s[9:] for s in streams]
            derived.append((nm, case, raws, new, 11))
        if types == {9}:
            nm = name.replace("rgba", "xxxa") if "rgba" in name else name + "_xxxa"
            new = []
            for s in streams:
                (c0, c1), (a0, a1) = walk(s)[0]
                new.append(s[:8] + bytes([(s[8] & 0xF0) | 10]) + s[9:33] + s[a0:a1])
            derived.append((nm, case, raws, new, 10))
    for nm, case, raws, new, t in derived:
        cdir = os.path.join(out, nm)
        os.makedirs(cdir)
        imgs = []
        for k, (im, raw, s) in enumerate(zip(case["imgs"], raws, new)):
            with open(os.path.join(cdir, f"{k}.glz"), "wb") as f:
                f.write(s)
            imgs.append(Img(t, im.w, im.h, im.td, None, None, enc=im.enc, seg=im.seg))
        c2 = dict(case, name=nm, imgs=imgs, note="derived", source=case["name"])
        encoded[nm] = (c2, raws, new)

    for name, (case, raws, streams) in sorted(encoded.items()):
        cdir = os.path.join(out, name)
        n = len(streams)
        ids = [struct.unpack(">Q", s[21:29])[0] for s in streams]
        order = list(range(n))
        if case["order"] == "swap":
            dep = [deps(s) for s in streams]
            for i in range(0, n - 1, 2):
                if ids[i] not in dep[i + 1]:
                    order[i], order[i + 1] = order[i + 1], order[i]
            seen = set()
            for k in order:
                assert dep[k] <= seen, "reordering broke a dependency"
                seen.add(ids[k])
        # expected outputs
        imgs_m = []
        for k in range(n):
            im, s, raw = case["imgs"][k], streams[k], raws[k]
            t = s[8] & 15
            pal = None
            if t in PPB:
                pb = open(os.path.join(cdir, f"{k}.pal"), "rb").read()
                pal = [struct.unpack("<I", pb[i:i + 4])[0] for i in range(0, len(pb), 4)]
            outs = expected(t, im.w, im.h, raw, pal)
            if im.b15:
                outs.pop(6, None)       # bit 15 may come from another pixel (LZ spec §4.1)
            passes, st = walk(s)
            if passes[-1][1] != len(s):
                sys.exit(f"{name}/{k}: walk ends at {passes[-1][1]} of {len(s)}")
            for key in agg:
                agg[key] = max(agg[key], st[key]) if key.startswith("max") or key == "dbytes" else agg[key] + st[key]
            imgs_m.append({
                "stream": f"{name}/{k}.glz", "raw": f"{case.get('source', name)}/{k}.raw",
                "palette": f"{name}/{k}.pal" if t in PPB else None,
                "type": t, "type_name": TYPES[t], "width": im.w, "height": im.h,
                "stride": struct.unpack(">I", s[17:21])[0], "top_down": (s[8] >> 4) and 1,
                "id": ids[k], "head": struct.unpack(">I", s[29:33])[0], "encoder": im.enc,
                "segment_rows": im.seg, "bytes": len(s),
                "outputs": {TYPES[a]: sha(b) for a, b in sorted(outs.items())},
                "reference": None})
            totals["images"] += 1
        # reference check
        reason = None
        types = {m["type"] for m in imgs_m}
        if types & {10, 11}:
            reason = "not compared: the reference decoder does not decode XXXA or A8"
        elif case.get("note") == "palettes differ":
            reason = "not compared: palettes differ between images, and the reference copies decoded colours"
        elif any(m["type"] in PPB and not m["top_down"] and stride_of(m["type"], m["width"]) * PPB[m["type"]] != m["width"]
                 for m in imgs_m):
            reason = "not compared: a palette layout the SPICE server never sends"
        elif any(m["type"] in (3, 4, 5) and
                 len(open(os.path.join(out, m["palette"]), "rb").read()) < 4 << BITS[m["type"]]
                 for m in imgs_m):
            reason = "not compared: a palette layout the SPICE server never sends"
        if reason:
            for m in imgs_m:
                m["reference"] = reason
            totals["not_checked"] += n
        else:
            with tempfile.TemporaryDirectory() as td:
                args = []
                for k in order:
                    a = os.path.join(out, imgs_m[k]["stream"])
                    if imgs_m[k]["palette"]:
                        a += ":" + os.path.join(out, imgs_m[k]["palette"])
                    args.append(a)
                res = run([glzref, "decode", td] + args).splitlines()
                for line in res:
                    f = line.split()
                    pos = int(f[0])
                    k = order[pos]
                    m = imgs_m[k]
                    dump = os.path.join(td, f"{pos}.raw")
                    got = open(dump, "rb").read() if os.path.exists(dump) else None
                    want = m["outputs"].get("RGBA" if m["type"] == 9 else "RGB32")
                    if got is not None and sha(got) == want:
                        # The reference logs a critical, after decoding, when the first image
                        # it receives is not the oldest; the output is still right.
                        m["reference"] = "match" if f[1] == "ok" else "match; logged: " + " ".join(f[4:])
                        totals["checked"] += 1
                    else:
                        m["reference"] = "DIFFERS: " + (" ".join(f[1:]) if f[1] != "ok" else "output")
                        totals["differ"] += 1
        manifest["cases"].append({"name": name, "window": case["window"], "encoders": case["encoders"],
                                  "order": order, "images": imgs_m})
    with open(os.path.join(out, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=1, sort_keys=True)
        f.write("\n")
    outputs = sum(len(m["outputs"]) for c in manifest["cases"] for m in c["images"])
    print(f"{len(manifest['cases'])} cases, {totals['images']} images, {outputs} outputs; "
          f"reference: {totals['checked']} match, {totals['differ']} differ, "
          f"{totals['not_checked']} not compared")
    print("items:", json.dumps(agg, sort_keys=True))


if __name__ == "__main__":
    main()
