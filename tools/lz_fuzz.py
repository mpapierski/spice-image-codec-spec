#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Differential robustness checks for SPICE LZ decoders (spec/lz-decoder-spec.md §7.3, §7.4).

Usage:
  python3 -I tools/lz_fuzz.py probes <corpus-dir> <lzref>
  python3 -I tools/lz_fuzz.py fuzz <corpus-dir> <lzref> [--iterations N] [--seed S]
  python3 -I tools/lz_fuzz.py codes <corpus-dir> --decoder "<cmd>" [--iterations N] [--seed S]

probes and fuzz decode each test stream with tools/lz_decode.py and with the reference driver
(`lzref decode`, exit 0 accepted, 1 rejected, 3 assertion failure). The outcome is one of:
  agree     both accept with identical output, or both reject;
  known     a difference spec §6.3 lists, where the reference accepts and the specification
            rejects: K1, a palette stride below ceil(W/p); K3, a match length that wraps the
            reference's 32-bit counter;
  mismatch  any other: one accepts and the other rejects, or both accept with different output.
For every stream both decoders reject, the pair (reference exit, spec reject code) is counted, so
the report shows which reference behaviour each rejection rule meets.

codes runs tools/lz_decode.py and a decoder under test side by side on the streams of both
probes and fuzz, without the reference. The decoder is run as `<cmd> decode <in.lz> <out.raw>
[<as-type> [<palette.bin>]]` (spec §7.5), once a stream. The reference reports no reasons, so
this is what checks spec §6.4: the two must agree on every stream, in whether it is accepted, in
the output, and for a rejection in the code and offset. An error in the request (§4.4) counts as
its own outcome, and a decoder that breaks the contract of §7.5 as a mismatch.

Streams whose header asks for more than LIMIT output bytes are skipped (counted).
"""
import collections
import hashlib
import json
import multiprocessing
import os
import random
import shlex
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lz_decode as spec  # noqa: E402

LIMIT = 1 << 26
REF = None
TMP = None
DEC = None


def init(ref):
    global REF, TMP
    REF = ref
    TMP = tempfile.mkdtemp(prefix="lzfuzz-")


def ref_decode(data, as_type, pal):
    i = os.path.join(TMP, "in.lz")
    o = os.path.join(TMP, "out.raw")
    with open(i, "wb") as f:
        f.write(data)
    args = [REF, "decode", i, o] + ([] if as_type is None else [str(as_type)])
    if pal is not None:
        p = os.path.join(TMP, "pal.bin")
        with open(p, "wb") as f:
            f.write(b"".join(e.to_bytes(4, "little") for e in pal))
        args.append(p)
    if os.path.exists(o):
        os.unlink(o)
    r = subprocess.run(args, capture_output=True, timeout=60)
    if r.returncode == 0:
        with open(o, "rb") as f:
            return 0, hashlib.sha256(f.read()).hexdigest()
    return r.returncode, None


def out_size(data):
    """Output bytes the header asks for, or 0 if the header does not parse."""
    try:
        hd = spec.parse_header(spec.Reader(data))
    except spec.Reject:
        return 0
    t, n = hd["type"], hd["units"]
    return n * (spec.PPB.get(t, 1)) * 4


def short_palette_stride(data):
    """K1 of spec §6.3: a palette type whose stride is below ceil(W/p)."""
    if len(data) < 24:
        return False
    t, w, _, st = (int.from_bytes(data[o:o + 4], "big") for o in (8, 12, 16, 20))
    return t in spec.PPB and st < -(-w // spec.PPB[t])


def length_wraps(data, at):
    """K3 of spec §6.3: the match at `at` has a length field the reference's 32-bit counter
    cannot hold (it keeps l - 1 in 32 bits)."""
    if at >= len(data) or data[at] >> 5 != 7:
        return False
    total, i = 6, at + 1
    while i < len(data):
        total += data[i]
        if data[i] != 255:
            break
        i += 1
    return total >= 1 << 32


def run_one(job):
    data, as_type, pal = job
    if out_size(data) > LIMIT:
        return ("skipped", None)
    at = None
    try:
        _, out = spec.decode(data, as_type, pal)
        mine = ("accept", hashlib.sha256(out).hexdigest())
    except spec.Reject as e:
        mine, at = ("reject", e.reason), e.offset
    except spec.Refuse:
        mine = ("reject", "refused")
    rc, h = ref_decode(data, as_type, pal)
    if rc == 0 and mine[0] == "accept":
        return ("agree", "accept") if h == mine[1] else ("mismatch", "different output")
    if rc == 0 and mine == ("reject", "stride") and short_palette_stride(data):
        return ("known", "K1 palette stride below ceil(W/p)")
    if rc == 0 and mine == ("reject", "match-past-end") and length_wraps(data, at):
        return ("known", "K3 match length wraps 32 bits")
    if rc != 0 and mine[0] == "reject":
        return ("agree", f"ref exit {rc} / {mine[1]}")
    return ("mismatch", f"ref exit {rc} / spec {mine[0]} {mine[1] if mine[0] == 'reject' else ''}")


def load(corpus):
    m = json.load(open(os.path.join(corpus, "manifest.json")))
    out = []
    for c in m["cases"]:
        data = open(os.path.join(corpus, c["name"] + ".lz"), "rb").read()
        pal = spec.read_palette(os.path.join(corpus, c["name"] + ".pal")) if c["type"] in spec.PALETTE else None
        out.append((c, data, pal))
    return out


def hdr(t, w, h, s, td=1):
    return struct.pack(">7I", spec.MAGIC, spec.VERSION, t, w, h, s, td)


def crafted():
    """Hand-made streams for each rule of spec §6."""
    s = []
    a8 = lambda w, h, p: hdr(11, w, h, w) + bytes(p)  # noqa: E731
    s += [a8(4, 1, [3, 1, 2, 3, 4]), a8(4, 1, [0, 9, 0x20, 0]), a8(4, 1, [0, 9, 0x20, 1]),
          a8(0, 1, []), a8(0, 1, [0, 1]), a8(4, 0, []), a8(4, 0, [0]), a8(1, 1, [0, 5]),
          a8(4, 1, [4, 1, 2, 3, 4, 5]), a8(4, 1, [0, 1, 0x40, 0]), a8(4, 1, [0, 1, 0x20, 0, 9])]
    # far matches: valid at exactly 8192 back, and one past the start
    lit = sum(([31] + [(7 * i + j) & 255 for j in range(32)] for i in range(256)), [])  # 8192 units
    s.append(a8(8195, 1, lit + [0x3f, 255, 0, 0]))   # far match, exactly 8192 back: valid
    s.append(a8(8195, 1, lit + [0x3f, 255, 0, 1]))   # 8193 back: before the start
    s.append(a8(8, 1, [4, 1, 2, 3, 4, 5, 0x3f, 255, 0, 0]))
    s.append(a8(8, 1, [4, 1, 2, 3, 4, 5, 0x3f, 255, 255, 255]))
    # long length chains
    s.append(a8(600, 1, [0, 7, 0xe0, 255, 255, 79, 0]))
    s.append(a8(600, 1, [0, 7, 0xe0, 255, 255, 80, 0]))
    # K3: a length extension of 16 843 009 bytes of 255; 32 bits wrap it to a match of 8
    s.append(a8(9, 1, [0, 0x41, 0xe0]) + b"\xff" * 16843009 + bytes([0, 0]))
    # palette stride rules: too small (accepted), +1 with and without a partial byte
    for t, w, st in [(5, 4, 2), (5, 4, 5), (3, 5, 3), (3, 5, 4), (3, 4, 3), (1, 9, 2), (1, 9, 3),
                     (1, 8, 2), (2, 1, 1), (2, 1, 2), (1, 0, 0), (1, 0, 1)]:
        s.append(hdr(t, w, 1, st) + bytes([max(st, 1) - 1] + [0x5a] * max(st, 1)))
    # RGB stride and size rules
    s += [hdr(8, 4, 1, 16) + bytes([3] + [7] * 12), hdr(8, 4, 1, 12) + bytes([3] + [7] * 12),
          hdr(7, 4, 1, 12) + bytes([3] + [7] * 12), hdr(6, 4, 1, 8) + bytes([3] + [7] * 8),
          hdr(6, 4, 1, 8) + bytes([0, 1, 2, 0x20, 0]), hdr(6, 4, 1, 8) + bytes([0, 1, 2, 0x40, 0]),
          hdr(8, 1 << 29, 1, 0), hdr(11, 65536, 16384, 65536), hdr(11, 65536, 16385, 65536)]
    # header fields: magic, version, type, sign bits
    base = bytearray(a8(4, 1, [3, 1, 2, 3, 4]))
    for off, val in [(0, 0x4C5A2020), (4, 0x00010000), (4, 0x00020001), (8, 0), (8, 12),
                     (8, 0xFFFFFFFF), (12, 0x80000004), (16, 0x80000001), (20, 0x80000004),
                     (24, 0), (24, 0xFFFFFFFF), (24, 2)]:
        b = bytearray(base)
        b[off:off + 4] = val.to_bytes(4, "big")
        s.append(bytes(b))
    s += [bytes(base[:k]) for k in range(len(base))]
    # RGBA: alpha payload missing, short, and with an extra byte
    rgba = hdr(9, 2, 1, 8) + bytes([1, 1, 2, 3, 4, 5, 6])
    s += [rgba, rgba + bytes([0]), rgba + bytes([1, 9, 9]), rgba + bytes([1, 9, 9, 9])]
    return s


def jobs_for(data, t, pal):
    jobs = [(data, None, None)]
    if t in spec.PALETTE and pal is not None:
        jobs.append((data, 8, pal))
    elif t in (6, 7, 11):
        jobs.append((data, 8, None))
    return jobs


def probes(cases):
    jobs = []
    for s in crafted():
        jobs.append((s, None, None))
        if len(s) >= 12 and int.from_bytes(s[8:12], "big") in spec.PALETTE:
            jobs.append((s, 8, [0x112233, 0x445566, 0x778899]))
    for c, data, pal in cases:
        t = c["type"]
        small = len(data) <= 300
        cuts = range(len(data)) if small else sorted({28, 29, 30, len(data) - 1, len(data) - 2}
                                                    | set(range(28, len(data), max(1, len(data) // 64))))
        for k in cuts:
            jobs += jobs_for(data[:k], t, pal)
        jobs += jobs_for(data + b"\0", t, pal)
        if small:
            for i in range(28, len(data)):
                for bit in range(8):
                    b = bytearray(data)
                    b[i] ^= 1 << bit
                    jobs += jobs_for(bytes(b), t, pal)
        for off in range(8, 28, 4):
            for val in (0, 1, 2, 0x7FFFFFFF, 0x80000000, 0xFFFFFFFF):
                b = bytearray(data)
                b[off:off + 4] = val.to_bytes(4, "big")
                jobs.append((bytes(b), None, None))
    return jobs


def mutate(data, rng):
    b = bytearray(data)
    for _ in range(rng.choice([1, 1, 1, 2, 3, 5])):
        op = rng.randrange(6)
        i = rng.randrange(28, max(29, len(b))) if len(b) > 28 else rng.randrange(max(1, len(b)))
        if op == 0 and b:
            b[min(i, len(b) - 1)] ^= 1 << rng.randrange(8)
        elif op == 1 and b:
            b[min(i, len(b) - 1)] = rng.choice([0, 31, 32, 0xE0, 0xFF, rng.randrange(256)])
        elif op == 2:
            b[i:i] = bytes([rng.randrange(256)])
        elif op == 3 and len(b) > 29:
            del b[i:i + rng.randrange(1, 4)]
        elif op == 4:
            del b[i:]
        else:
            j = rng.randrange(len(b) + 1)
            b[i:i] = b[j:j + rng.randrange(1, 16)]
    return bytes(b)


def fuzz(cases, iterations, seed):
    rng = random.Random(seed)
    small = [c for c in cases if len(c[1]) <= 4096]
    for _ in range(iterations):
        c, data, pal = rng.choice(small)
        t = c["type"]
        m = mutate(data, rng)
        if t in spec.PALETTE and pal is not None and rng.random() < 0.3:
            yield (m, 8, pal)
        elif t in (6, 7, 11) and rng.random() < 0.3:
            yield (m, 8, None)
        else:
            yield (m, None, None)


def init_codes(cmd):
    global DEC, TMP
    DEC = shlex.split(cmd)
    TMP = tempfile.mkdtemp(prefix="lzcodes-")


def outcome_spec(data, as_type, pal):
    try:
        _, out = spec.decode(data, as_type, pal)
        return ("accept", hashlib.sha256(out).hexdigest())
    except spec.Reject as e:
        return ("reject", e.reason, e.offset)
    except spec.Refuse:
        return ("request",)


def outcome_cmd(data, as_type, pal):
    """The decoder under test, run as a command (spec §7.5)."""
    i, o = os.path.join(TMP, "in.lz"), os.path.join(TMP, "out.raw")
    with open(i, "wb") as f:
        f.write(data)
    args = DEC + ["decode", i, o] + ([] if as_type is None else [str(as_type)])
    if pal is not None:
        p = os.path.join(TMP, "pal.bin")
        with open(p, "wb") as f:
            f.write(b"".join(e.to_bytes(4, "little") for e in pal))
        args.append(p)
    if os.path.exists(o):
        os.unlink(o)
    try:
        r = subprocess.run(args, capture_output=True, timeout=300)
    except subprocess.TimeoutExpired:
        return ("contract", "no result within 300 s")
    if r.returncode == 0 and os.path.exists(o):
        with open(o, "rb") as f:
            return ("accept", hashlib.sha256(f.read()).hexdigest())
    if r.returncode == 1:
        for line in reversed(r.stderr.decode("utf-8", "replace").splitlines()):
            f = line.split()
            if len(f) == 3 and f[0] == "reject" and f[2].isdigit():
                return ("reject", f[1], int(f[2]))
    if r.returncode == 2:
        return ("request",)
    return ("contract", f"exit {r.returncode}")


def codes_one(job):
    data, as_type, pal = job
    if out_size(data) > LIMIT:
        return ("skipped", None)
    a, b = outcome_spec(data, as_type, pal), outcome_cmd(data, as_type, pal)
    if a != b:
        return ("mismatch", f"lz_decode.py {a[:3]} / decoder {b[:3]}")
    return ("agree", a[0] if a[0] != "reject" else "reject " + a[1])


def report(results, label):
    kinds = collections.Counter(r[0] for r in results)
    pairs = collections.Counter(r[1] for r in results if r[0] == "agree")
    mism = collections.Counter(r[1] for r in results if r[0] == "mismatch")
    known = collections.Counter(r[1] for r in results if r[0] == "known")
    for k, v in sorted(known.items()):
        print(f"  known    {v:8d}  {k}")
    print(f"{label}: {len(results)} streams: " + ", ".join(f"{k} {v}" for k, v in sorted(kinds.items())))
    for k, v in sorted(pairs.items(), key=lambda kv: -kv[1]):
        print(f"  agree    {v:8d}  {k}")
    for k, v in sorted(mism.items(), key=lambda kv: -kv[1]):
        print(f"  MISMATCH {v:8d}  {k}")
    return kinds.get("mismatch", 0) == 0


def main(argv):
    if len(argv) < 3 or argv[0] not in ("probes", "fuzz", "codes"):
        print(__doc__, file=sys.stderr)
        return 4
    cases = load(argv[1])
    first = 2 if argv[0] == "codes" else 3
    opts = dict(zip(argv[first::2], argv[first + 1::2]))
    if argv[0] == "codes" and "--decoder" not in opts:
        print(__doc__, file=sys.stderr)
        return 4
    iterations, seed = int(opts.get("--iterations", 200000)), int(opts.get("--seed", 1))
    if argv[0] == "probes":
        jobs = probes(cases)
    elif argv[0] == "fuzz":
        jobs = list(fuzz(cases, iterations, seed))
    else:
        jobs = probes(cases) + list(fuzz(cases, iterations, seed))
    if argv[0] == "codes":
        work, init_fn = codes_one, init_codes
    else:
        work, init_fn = run_one, init
    arg = opts["--decoder"] if argv[0] == "codes" else os.path.abspath(argv[2])
    with multiprocessing.Pool(initializer=init_fn, initargs=(arg,)) as pool:
        results = pool.map(work, jobs, chunksize=64)
    ok = report(results, argv[0])
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
