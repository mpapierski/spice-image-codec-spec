#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Spec-side decoder for SPICE LZ streams, written from spec/lz-decoder-spec.md.

Usage:
  python3 -I tools/lz_decode.py decode <in.lz> <out.raw> [<as-type> [<palette.bin>]]
  python3 -I tools/lz_decode.py check <corpus-dir>      # every case and output in manifest.json
  python3 -I tools/lz_decode.py stats <corpus-dir>      # which payload features the corpus uses

Exit status of decode (spec §7.5): 0 decoded, 1 stream rejected, 2 request refused (§4.4), 4 usage or
I/O error. A rejection prints "reject <code> <offset>" (spec §6.4) on standard error.
"""
import hashlib
import json
import os
import sys

# Spec §2.2
TYPES = {1: "PLT1_LE", 2: "PLT1_BE", 3: "PLT4_LE", 4: "PLT4_BE", 5: "PLT8", 6: "RGB16",
         7: "RGB24", 8: "RGB32", 9: "RGBA", 10: "XXXA", 11: "A8"}
BY_NAME = {v: k for k, v in TYPES.items()}
PALETTE = {1, 2, 3, 4, 5}
PPB = {1: 8, 2: 8, 3: 2, 4: 2, 5: 1}
STRIDE_BYTES = {6: 2, 7: 3, 8: 4, 9: 4, 10: 4, 11: 1}
# Spec §4.4: output types offered for each stream type.
OFFERED = {1: {1, 8}, 2: {2, 8}, 3: {3, 8}, 4: {4, 8}, 5: {5, 8}, 6: {6, 8}, 7: {7, 8}, 8: {8},
           9: {9}, 10: {10}, 11: {11, 8}}
MAGIC = 0x20205A4C
VERSION = 0x00010001
MAX_IMAGE = (1 << 30) - 1  # this decoder's size limit on S * H (spec §2.5): SPICE's


class Reject(Exception):
    def __init__(self, reason, offset):
        super().__init__(f"{reason} at byte {offset}")
        self.reason, self.offset = reason, offset


class Refuse(Exception):
    pass


class Reader:
    def __init__(self, data):
        self.data, self.pos, self.item = data, 0, 0

    def byte(self):
        if self.pos >= len(self.data):
            raise Reject("truncated", self.item)  # spec §6.4: the item cut short
        b = self.data[self.pos]
        self.pos += 1
        return b

    def word(self):  # spec §1.2: header words are big-endian
        v = 0
        for _ in range(4):
            v = (v << 8) | self.byte()
        return v


def signed(v):
    return v - (1 << 32) if v >= 1 << 31 else v


def parse_header(r):
    """Spec §2.3, in its order, then this decoder's size limit (§2.5)."""
    if len(r.data) < 28:
        raise Reject("truncated", 0)
    if r.word() != MAGIC:
        raise Reject("magic", 0)
    if r.word() != VERSION:
        raise Reject("version", 4)
    t = signed(r.word())
    if not 1 <= t <= 11:
        raise Reject("type", 8)
    w, h, s = signed(r.word()), signed(r.word()), signed(r.word())
    if w < 0:
        raise Reject("width", 12)
    if h < 0:
        raise Reject("height", 16)
    if s < 0:
        raise Reject("stride", 20)
    if w == 0 or h == 0:
        raise Reject("empty", 12 if w == 0 else 16)
    if t in PALETTE:
        if s != -(-w // PPB[t]):  # rule 7: exactly ceil(W/p)
            raise Reject("stride", 20)
    elif s != w * STRIDE_BYTES[t]:
        raise Reject("stride", 20)
    if s * h > MAX_IMAGE:  # spec §2.5: a size limit, reported with the code `size`
        raise Reject("size", 20)
    top_down = r.word()
    n = h * s if t in PALETTE else w * h
    return {"type": t, "width": w, "height": h, "stride": s, "top_down": top_down, "units": n}


def unit_bytes(kind):
    return {"byte": 1, "rgb16": 2, "bgr": 3}[kind]


def payload(r, n, kind, stats=None):
    """Spec §3: decode one payload of n units. Units are tuples of bytes."""
    k = {"byte": 3, "rgb16": 2, "bgr": 1}[kind]   # minimum match, spec §3.3
    nb = unit_bytes(kind)
    out = []
    while True:
        at = r.item = r.pos
        c = r.byte()
        if c < 32:
            m = c + 1
            if len(out) + m > n:
                raise Reject("literal-past-end", at)
            for _ in range(m):
                out.append(tuple(r.byte() for _ in range(nb)))
            if stats is not None:
                stats["literal"] += 1
                stats["literal32"] += m == 32
        else:
            length = c >> 5
            if length == 7:
                while True:
                    b = r.byte()
                    length += b
                    if stats is not None:
                        stats["length-byte"] += 1
                    if b != 255:
                        break
            low = r.byte()
            dist = ((c & 31) << 8) + low + 1
            if c & 31 == 31 and low == 255:
                v = r.byte() << 8
                v |= r.byte()
                dist = 8192 + v
                if stats is not None:
                    stats["far"] += 1
            length = length - 1 + k
            if dist > len(out):
                raise Reject("match-before-start", at)
            if len(out) + length > n:
                raise Reject("match-past-end", at)
            for _ in range(length):
                out.append(out[-dist])
            if stats is not None:
                stats["match"] += 1
                stats["run"] += dist == 1
                stats["max-length"] = max(stats["max-length"], length)
                stats["max-distance"] = max(stats["max-distance"], dist)
        if len(out) == n:
            return out


def expand(v):  # spec §4.3: 5 bits to 8
    return (v << 3) | (v >> 2)


def decode(data, as_type=None, palette=None, stats=None):
    r = Reader(data)
    hd = parse_header(r)
    t, n = hd["type"], hd["units"]
    a = t if as_type is None else as_type
    if a not in OFFERED[t]:
        raise Refuse(f"{TYPES[t]} cannot be decoded as {TYPES.get(a, a)}")
    if t in PALETTE and a == 8 and (palette is None or len(palette) < 2):
        raise Refuse("a palette of at least 2 entries is needed")
    out = bytearray()
    if t in PALETTE or t in (10, 11):
        units = payload(r, n, "byte", stats)
        vals = [u[0] for u in units]
        if a == t and t != 10:
            out = bytes(vals)
        elif t == 10:
            for v in vals:
                out += bytes([0, 0, 0, v])
        elif t == 11:
            for v in vals:
                out += bytes([0, 0, 0, v])
        else:
            bits, per = 8 // PPB[t], PPB[t]
            for v in vals:
                if t == 5:
                    idx = [v]
                elif t in (3, 1):  # little-endian: least significant bits first
                    idx = [(v >> (bits * j)) & ((1 << bits) - 1) for j in range(per)]
                else:              # big-endian: most significant bits first
                    idx = [(v >> (bits * (per - 1 - j))) & ((1 << bits) - 1) for j in range(per)]
                for i in idx:
                    e = palette[i] if t in (1, 2) else palette[i % len(palette)]
                    out += bytes([e & 255, (e >> 8) & 255, (e >> 16) & 255, 0])
    elif t == 6:
        units = payload(r, n, "rgb16", stats)
        for hi, lo in units:
            v = (hi << 8) | lo
            if a == 6:
                out += v.to_bytes(2, "little")
            else:
                out += bytes([expand(v & 31), expand((v >> 5) & 31), expand((v >> 10) & 31), 0])
    else:
        units = payload(r, n, "bgr", stats)
        for b, g, rr in units:
            out += bytes([b, g, rr]) if a == 7 else bytes([b, g, rr, 0])
        if t == 9:
            alpha = payload(r, n, "byte", stats)
            for i, (v,) in enumerate(alpha):
                out[4 * i + 3] = v
    if r.pos != len(data):
        raise Reject("trailing", r.pos)
    return hd, bytes(out)


def read_palette(path):
    """Spec §7.5: 32-bit little-endian entries; a partial entry is an error in the request."""
    raw = open(path, "rb").read()
    if len(raw) % 4:
        raise Refuse(f"palette file of {len(raw)} bytes is not a whole number of 4-byte entries")
    return [int.from_bytes(raw[i:i + 4], "little") for i in range(0, len(raw), 4)]


def check(corpus):
    m = json.load(open(os.path.join(corpus, "manifest.json")))
    ok = bad = 0
    for c in m["cases"]:
        data = open(os.path.join(corpus, c["name"] + ".lz"), "rb").read()
        pal = read_palette(os.path.join(corpus, c["name"] + ".pal")) if c["type"] in PALETTE else None
        for name, want in c["outputs"].items():
            try:
                _, out = decode(data, BY_NAME[name], pal)
                got = hashlib.sha256(out).hexdigest()
            except (Reject, Refuse) as e:
                got = f"error: {e}"
            if got == want:
                ok += 1
            else:
                bad += 1
                print(f"MISMATCH {c['name']} as {name}: {got[:40]}")
    print(f"{len(m['cases'])} cases; {ok}/{ok + bad} outputs match the manifest")
    return bad == 0


def corpus_stats(corpus):
    m = json.load(open(os.path.join(corpus, "manifest.json")))
    st = {"literal": 0, "literal32": 0, "match": 0, "run": 0, "far": 0, "length-byte": 0,
          "max-length": 0, "max-distance": 0}
    for c in m["cases"]:
        decode(open(os.path.join(corpus, c["name"] + ".lz"), "rb").read(), stats=st)
    for k, v in st.items():
        print(f"{k:13s} {v}")


def main(argv):
    try:
        if 3 <= len(argv) <= 5 and argv[0] == "decode":
            data = open(argv[1], "rb").read()
            try:
                a = None
                if len(argv) > 3:  # spec §7.5: a name or number of §2.2; anything else is not offered
                    a = BY_NAME.get(argv[3])
                    if a is None:
                        if not argv[3].isdigit():
                            raise Refuse(f"unknown output type {argv[3]!r}")
                        a = int(argv[3])
                pal = read_palette(argv[4]) if len(argv) > 4 else None
                _, out = decode(data, a, pal)
            except Reject as e:
                print(f"reject {e.reason} {e.offset}", file=sys.stderr)
                return 1
            except Refuse as e:
                print(f"refused: {e}", file=sys.stderr)
                return 2
            open(argv[2], "wb").write(out)
            return 0
        if len(argv) == 2 and argv[0] == "check":
            return 0 if check(argv[1]) else 1
        if len(argv) == 2 and argv[0] == "stats":
            corpus_stats(argv[1])
            return 0
    except OSError as e:
        print(f"I/O error: {e}", file=sys.stderr)
        return 4
    print(__doc__, file=sys.stderr)
    return 4


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
