#!/usr/bin/env python3
"""Generate the QUIC conformance corpus with the reference codec.

    gen_corpus.py <quicref> <outdir> [--traces <dir> --quicref-trace <quicref-trace>]

For every case this writes <name>.raw (encoder input) and <name>.quic (the
reference stream) into <outdir>, and a manifest.json holding, per case, the
SHA-256 of the stream and of every valid decoding of it. With --traces it also
writes <name>.trace (see quicref.c for the format).

The images are synthetic and deterministic (seeded per case). This script
contains no spice-common code; it only runs the reference binary.
"""
import hashlib
import json
import pathlib
import random
import subprocess
import sys

TYPES = {  # name: (enum value, bytes per pixel, max channel value, has alpha)
    "gray": (1, 1, 255, False),
    "rgb16": (2, 2, 31, False),
    "rgb24": (3, 3, 255, False),
    "rgb32": (4, 4, 255, False),
    "rgba": (5, 4, 255, True),
}
# Output formats the reference decoder accepts for each stream type.
DECODE_AS = {
    "gray": ["gray"],
    "rgb16": ["rgb16", "rgb32"],
    "rgb24": ["rgb24", "rgb32"],
    "rgb32": ["rgb32", "rgb24"],
    "rgba": ["rgba"],
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------- generators
# Each returns a list of rows; a row is a list of (r, g, b, a) with values in
# 0..m. Pixel values depend only on (generator, width, height, m), so RGB24 and
# RGB32 cases with the same name stem carry identical pixels.

def g_flat(w, h, m, rnd):
    c = (rnd.randint(0, m), rnd.randint(0, m), rnd.randint(0, m), m)
    return [[c] * w for _ in range(h)]


def g_noise(w, h, m, rnd):
    return [[tuple(rnd.randint(0, m) for _ in range(4)) for _ in range(w)] for _ in range(h)]


def g_gradient(w, h, m, rnd):
    rows = []
    for y in range(h):
        row = []
        for x in range(w):
            row.append(((x * (m + 1)) // max(w, 1) % (m + 1),
                        (y * (m + 1)) // max(h, 1) % (m + 1),
                        ((x + y) * (m + 1)) // max(w + h, 1) % (m + 1),
                        (x * 7 + y * 3) % (m + 1)))
        rows.append(row)
    return rows


def g_smooth(w, h, m, rnd):
    """Gradient plus small noise: small residuals, low ranks."""
    base = g_gradient(w, h, m, rnd)
    out = []
    for row in base:
        out.append([tuple(min(m, max(0, v + rnd.randint(-2, 2))) for v in p) for p in row])
    return out


def g_stripes(w, h, m, rnd):
    period = rnd.randint(2, 9)
    c0 = (rnd.randint(0, m), rnd.randint(0, m), rnd.randint(0, m), m)
    c1 = (rnd.randint(0, m), rnd.randint(0, m), rnd.randint(0, m), 0)
    return [[c0 if (x // period) % 2 == 0 else c1 for x in range(w)] for _ in range(h)]


def g_checker(w, h, m, rnd):
    c0 = (m, m, m, m)
    c1 = (0, m // 2, 0, 0)
    return [[c0 if (x + y) % 2 == 0 else c1 for x in range(w)] for y in range(h)]


def g_screen(w, h, m, rnd):
    """Synthetic desktop: flat background, rectangles, thin lines, glyph-like dots."""
    bg = (rnd.randint(0, m), rnd.randint(0, m), rnd.randint(0, m), m)
    img = [[bg] * w for _ in range(h)]
    for _ in range(max(1, (w * h) // 400)):
        x0, y0 = rnd.randrange(w), rnd.randrange(h)
        x1, y1 = min(w, x0 + rnd.randint(1, 40)), min(h, y0 + rnd.randint(1, 20))
        c = (rnd.randint(0, m), rnd.randint(0, m), rnd.randint(0, m), rnd.choice((0, m)))
        for y in range(y0, y1):
            img[y][x0:x1] = [c] * (x1 - x0)
    fg = (m - bg[0], m - bg[1], m - bg[2], m)
    for y in range(h):
        if rnd.random() < 0.3:
            for x in range(w):
                if rnd.random() < 0.15:
                    img[y][x] = fg
    return img


def g_runs(w, h, m, rnd):
    """Rows of random-length runs, often repeating the row above."""
    def new_row():
        row = []
        while len(row) < w:
            c = (rnd.randint(0, m), rnd.randint(0, m), rnd.randint(0, m), rnd.randint(0, m))
            row.extend([c] * min(w - len(row), int(rnd.expovariate(1 / 12)) + 1))
        return row
    rows = [new_row()]
    for _ in range(1, h):
        r = rnd.random()
        if r < 0.6:
            rows.append(list(rows[-1]))
        elif r < 0.8:
            row = list(rows[-1])
            for _ in range(rnd.randint(1, 4)):
                x = rnd.randrange(w)
                row[x] = tuple(rnd.randint(0, m) for _ in range(4))
            rows.append(row)
        else:
            rows.append(new_row())
    return rows


GENERATORS = {
    "flat": g_flat, "noise": g_noise, "gradient": g_gradient, "smooth": g_smooth,
    "stripes": g_stripes, "checker": g_checker, "screen": g_screen, "runs": g_runs,
}


def pack(rows, tname, junk_rnd=None):
    """Pack rows into the raw layout documented in quicref.c."""
    out = bytearray()
    for row in rows:
        for (r, g, b, a) in row:
            if tname == "gray":
                out.append(g)
            elif tname == "rgb16":
                v = (r << 10) | (g << 5) | b
                if junk_rnd is not None:
                    v |= junk_rnd.randint(0, 1) << 15
                out += v.to_bytes(2, "little")
            elif tname == "rgb24":
                out += bytes((b, g, r))
            elif tname == "rgb32":
                out += bytes((b, g, r, junk_rnd.randint(0, 255) if junk_rnd else 0))
            else:
                out += bytes((b, g, r, a))
    return bytes(out)


# ---------------------------------------------------------------- case list

def cases():
    out = []
    small = [(1, 1), (1, 7), (2, 5), (3, 3), (4, 4), (7, 1), (17, 13)]
    for t in TYPES:
        for gname in GENERATORS:
            for (w, h) in small + [(64, 64)]:
                out.append((t, gname, w, h, False))
            if gname in ("noise", "smooth", "screen", "runs"):
                # 16384 pixels per state: passes every update-rate step.
                out.append((t, gname, 128, 128, False))
    # Rows that straddle the 2048-pixel schedule boundaries.
    for t in ("rgb32", "rgba", "rgb16"):
        for gname in ("screen", "runs", "flat"):
            for (w, h) in [(683, 4), (2047, 2), (2048, 2), (2049, 3), (4097, 2), (1000, 20)]:
                out.append((t, gname, w, h, False))
    out.append(("gray", "runs", 2049, 3, False))
    # A run long enough to drive the run-length state to its maximum.
    out.append(("rgb24", "flat", 40000, 2, False))
    out.append(("rgb32", "flat", 40000, 2, False))
    # Longer still: the run index reaches 31 and further blocks are coded there.
    out.append(("gray", "flat", 70000, 2, False))
    # Ignored input bits: RGB32 pad byte and RGB16 bit 15 carry junk.
    out.append(("rgb32", "screen", 64, 64, True))
    out.append(("rgb16", "screen", 64, 64, True))
    return out


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, **kw)


def main():
    quicref = sys.argv[1]
    outdir = pathlib.Path(sys.argv[2])
    traces = quicref_trace = None
    if "--traces" in sys.argv:
        traces = pathlib.Path(sys.argv[sys.argv.index("--traces") + 1])
        quicref_trace = sys.argv[sys.argv.index("--quicref-trace") + 1]
        traces.mkdir(parents=True, exist_ok=True)
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = outdir / ".tmp.raw"

    manifest = {"format": 1, "cases": []}
    payload_by_pixels = {}
    for (t, gname, w, h, junk) in cases():
        enum, bpp, m, _ = TYPES[t]
        name = f"{t}_{gname}_{w}x{h}" + ("_junk" if junk else "")
        seed = int.from_bytes(hashlib.sha256(f"{gname}/{w}x{h}/{m}".encode()).digest()[:8], "big")
        rows = GENERATORS[gname](w, h, m, random.Random(seed))
        raw = pack(rows, t, random.Random(seed ^ 1) if junk else None)
        (outdir / f"{name}.raw").write_bytes(raw)
        run([quicref, "encode", t, str(w), str(h), str(outdir / f"{name}.raw"),
             str(outdir / f"{name}.quic")])
        stream = (outdir / f"{name}.quic").read_bytes()
        decodes = {}
        for as_t in DECODE_AS[t]:
            run([quicref, "decode", str(outdir / f"{name}.quic"), str(tmp), as_t])
            decodes[as_t] = sha(tmp.read_bytes())
        entry = {"name": name, "type": t, "width": w, "height": h, "generator": gname,
                 "ignored_bits_set": junk, "raw_sha256": sha(raw), "quic_bytes": len(stream),
                 "quic_sha256": sha(stream), "decode_sha256": decodes}
        if traces is not None:
            env = {"QUIC_TRACE": str(traces / f"{name}.trace")}
            run([quicref_trace, "decode", str(outdir / f"{name}.quic"), str(tmp)], env=env)
            if sha(tmp.read_bytes()) != decodes[t]:
                sys.exit(f"{name}: trace build decodes differently")
        # RGB24 and RGB32 streams of the same pixels differ only in the type word.
        if t in ("rgb24", "rgb32") and not junk:
            key = (gname, w, h)
            body = stream[:8] + stream[12:]
            if key in payload_by_pixels and payload_by_pixels[key] != body:
                sys.exit(f"{name}: RGB24/RGB32 payloads differ")
            payload_by_pixels[key] = body
        manifest["cases"].append(entry)
    tmp.unlink(missing_ok=True)
    (outdir / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    print(f"{len(manifest['cases'])} cases, "
          f"{sum(c['quic_bytes'] for c in manifest['cases'])} stream bytes")


if __name__ == "__main__":
    main()
