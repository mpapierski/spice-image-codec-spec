#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Generate the LZ conformance corpus with the reference driver.

Usage: python3 -I harness/lz/gen_corpus.py <lzref> <out-dir>

The images are synthetic and deterministic (seeded per case). For every case the script writes
<name>.raw (encoder input), <name>.lz (reference stream) and, for palette types, <name>.pal (the
palette, little-endian 32-bit entries). It then decodes each stream with the reference for every
output type the reference offers for it, and records the SHA-256 of each output in manifest.json.
Decoded outputs are not stored.
"""
import hashlib
import json
import os
import random
import subprocess
import sys
import tempfile

TYPES = {1: "PLT1_LE", 2: "PLT1_BE", 3: "PLT4_LE", 4: "PLT4_BE", 5: "PLT8", 6: "RGB16",
         7: "RGB24", 8: "RGB32", 9: "RGBA", 10: "XXXA", 11: "A8"}
PPB = {1: 8, 2: 8, 3: 2, 4: 2, 5: 1}           # pixels per byte, palette types
UNIT = {6: 2, 7: 3, 8: 4, 9: 4, 10: 4, 11: 1}  # bytes per input pixel, other types
# Output types the reference offers for each stream type (lz_decode).
AS_TYPES = {1: [1, 8], 2: [2, 8], 3: [3, 8], 4: [4, 8], 5: [5, 8], 6: [6, 8], 7: [7, 8], 8: [8],
            9: [9], 10: [10], 11: [11, 8]}


def stride_of(t, w):
    return (w + PPB[t] - 1) // PPB[t] if t in PPB else w * UNIT[t]


def values(kind, n, rng, top):
    """n symbol values in [0, top) following a pattern kind."""
    if kind == "flat":
        v = rng.randrange(top)
        return [v] * n
    if kind == "noise":
        return [rng.randrange(top) for _ in range(n)]
    if kind == "few":
        pal = [rng.randrange(top) for _ in range(3)]
        out, cur = [], rng.choice(pal)
        for _ in range(n):
            if rng.random() < 0.08:
                cur = rng.choice(pal)
            out.append(cur)
        return out
    if kind.startswith("period"):
        p = int(kind[6:])
        base = [rng.randrange(top) for _ in range(p)]
        return [base[i % p] for i in range(n)]
    if kind == "far":
        # A block of noise, filler, then the block again: matches far behind (distance > 8192).
        blk = [rng.randrange(top) for _ in range(min(600, n // 4))]
        fill = [rng.randrange(top) for _ in range(max(0, min(n - 2 * len(blk), 9000)))]
        out = (blk + fill + blk)
        out += [rng.randrange(top) for _ in range(n - len(out))]
        return out[:n]
    if kind == "farmax":
        # The same block about 73 000 units apart, near the encoder's farthest distance (73 724).
        blk = [rng.randrange(top) for _ in range(300)]
        # A flat fill: a run updates the encoder's hash table only at its ends, so the block's
        # entries survive until the block comes again.
        fill = [rng.randrange(top)] * (73000 - len(blk))
        out = blk + fill + blk
        out += [rng.randrange(top) for _ in range(n - len(out))]
        return out[:n]
    if kind == "mixed":
        out = []
        while len(out) < n:
            k = rng.choice(["flat", "noise", "period3", "period7", "copy"])
            m = rng.randrange(1, 400)
            if k == "copy" and out:
                s = rng.randrange(len(out))
                out += out[s:s + m]
            else:
                out += values(k if k != "copy" else "noise", m, rng, top)
        return out[:n]
    raise ValueError(kind)


def make_raw(t, w, h, kind, rng):
    s = stride_of(t, w)
    if t in PPB:
        # Palette types are coded in bytes of packed indices; generate the bytes directly.
        return bytes(values(kind, s * h, rng, 256))
    n = w * h
    if t == 6:
        return b"".join(v.to_bytes(2, "little") for v in values(kind, n, rng, 1 << 16))
    if t == 11:
        return bytes(values(kind, n, rng, 256))
    # 24 bits of colour per pixel, then the fourth byte (alpha or pad) as its own plane.
    col = values(kind, n, rng, 1 << 24)
    alpha = values(kind if kind != "far" else "few", n, rng, 256)
    out = bytearray()
    for c, a in zip(col, alpha):
        out += bytes([c & 255, (c >> 8) & 255, c >> 16])
        if t != 7:
            out.append(a)
    return bytes(out)


def make_palette(t, rng):
    n = {1: 2, 2: 2, 3: 16, 4: 16, 5: 256}[t]
    n = rng.choice([n, max(2, n - rng.randrange(1, n))]) if n > 2 else 2
    return b"".join(rng.randrange(1 << 32).to_bytes(4, "little") for _ in range(n))


def cases():
    out = []
    for t in TYPES:
        sizes = [(1, 1), (2, 1), (3, 1), (4, 1), (5, 1), (1, 7), (17, 13), (64, 64)]
        if t in PPB:
            sizes += [(9, 5), (15, 3), (31, 2)]
        for (w, h) in sizes:
            for kind in (["noise", "flat"] if w * h < 32 else ["noise", "flat", "few", "period3", "mixed"]):
                out.append((t, w, h, kind, 1))
        # Larger cases: far matches, long runs, bottom-up storage.
        big = (256, 96) if t not in PPB else (256 * PPB[t], 96)
        out.append((t, big[0], big[1], "far", 1))
        out.append((t, big[0], big[1], "flat", 0))
        out.append((t, big[0], big[1], "mixed", 0))
        out.append((t, 300, 7, "period37", 1))
    # Matches near the farthest distance the encoder uses.
    out.append((11, 512, 160, "farmax", 1))
    out.append((8, 300, 250, "farmax", 1))
    out.append((5, 512, 160, "farmax", 0))
    return out


def main():
    lzref, outdir = sys.argv[1], sys.argv[2]
    os.makedirs(outdir, exist_ok=True)
    manifest = {"generator": "harness/lz/gen_corpus.py", "cases": []}
    tmp = tempfile.mkdtemp()
    for (t, w, h, kind, td) in cases():
        name = f"{TYPES[t].lower()}_{kind}_{w}x{h}" + ("" if td else "_bu")
        rng = random.Random(name)
        raw = make_raw(t, w, h, kind, rng)
        rawp, lzp = os.path.join(outdir, name + ".raw"), os.path.join(outdir, name + ".lz")
        with open(rawp, "wb") as f:
            f.write(raw)
        subprocess.run([lzref, "encode", str(t), str(w), str(h), str(td), rawp, lzp], check=True)
        entry = {"name": name, "type": t, "type_name": TYPES[t], "width": w, "height": h,
                 "stride": stride_of(t, w), "top_down": td, "outputs": {}}
        pal = None
        if t in PPB:
            pal = os.path.join(outdir, name + ".pal")
            with open(pal, "wb") as f:
                f.write(make_palette(t, rng))
        for a in AS_TYPES[t]:
            o = os.path.join(tmp, "out.raw")
            args = [lzref, "decode", lzp, o, str(a)] + ([pal] if pal and a == 8 else [])
            subprocess.run(args, check=True)
            with open(o, "rb") as f:
                entry["outputs"][TYPES[a]] = hashlib.sha256(f.read()).hexdigest()
        manifest["cases"].append(entry)
    with open(os.path.join(outdir, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=1, sort_keys=True)
        f.write("\n")
    n_out = sum(len(c["outputs"]) for c in manifest["cases"])
    print(f"{len(manifest['cases'])} cases, {n_out} outputs")


if __name__ == "__main__":
    main()
