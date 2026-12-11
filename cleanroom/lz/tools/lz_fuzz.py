#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Checks for an LZ decoder under test, run as a command (LZ spec §7.1, §7.3, §7.5).

Usage (from cleanroom-lz/):
  python3 -I tools/lz_fuzz.py check <corpus-dir> --decoder "<cmd>"
  python3 -I tools/lz_fuzz.py probes <corpus-dir> <lzref> --decoder "<cmd>" [--save DIR]
  python3 -I tools/lz_fuzz.py fuzz <corpus-dir> <lzref> --decoder "<cmd>" [--iterations N]
                                   [--seed S] [--save DIR]

<cmd> is split as a shell would split it, and run as
  <cmd> decode <in.lz> <out.raw> [<as-type> [<palette.bin>]]
following spec §7.5: exit 0 decoded, 1 rejected with "reject <code> <offset>" on standard error,
2 error in the request, 4 usage or I/O error.

check decodes every case of the corpus to every output its manifest.json lists, and compares the
SHA-256 of each output.

probes and fuzz decode each test stream with the decoder and with the reference driver
(`lzref decode`, exit 0 accepted, 1 rejected, 3 assertion failure), and compare. The outcome is:
  agree     both accept with identical output, or both reject (an error in the request counts
            as a rejection here, since the reference exits 1 for both);
  known     a difference spec §6.3 lists, where the reference accepts and the specification
            rejects: K1, a palette stride below ceil(W/p), told from the header; K3, a match
            length that wraps the reference's 32-bit counter, told from the stream at the
            offset the decoder reports;
  mismatch  any other: one accepts and the other rejects, both accept with different output,
            or the decoder fails the contract of §7.5 (another exit status, no reason, a crash,
            or no result within 300 s).
Streams whose header asks for more than 2^26 bytes of output (as RGB32) are skipped, and
counted. --save DIR writes each mismatching stream to DIR, with its output type and palette.
probes is a fixed list of about 151 000 streams; fuzz with 200 000 iterations makes 200 000.
Run both on a machine with many cores: every stream starts the decoder once.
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

# Spec §2.2 and §2.3: what this checker needs to build streams and to size them.
NAMES = {1: "PLT1_LE", 2: "PLT1_BE", 3: "PLT4_LE", 4: "PLT4_BE", 5: "PLT8", 6: "RGB16",
         7: "RGB24", 8: "RGB32", 9: "RGBA", 10: "XXXA", 11: "A8"}
BY_NAME = {v: k for k, v in NAMES.items()}
PALETTE = {1, 2, 3, 4, 5}
PPB = {1: 8, 2: 8, 3: 2, 4: 2, 5: 1}
STRIDE_BYTES = {6: 2, 7: 3, 8: 4, 9: 4, 10: 4, 11: 1}
MAGIC = 0x20205A4C
VERSION = 0x00010001
SPICE_LIMIT = (1 << 30) - 1   # spec §2.5: S * H in SPICE's implementations
LIMIT = 1 << 26               # this checker's own limit on output bytes
TIMEOUT = 300

REF = DEC = TMP = None


def init(ref, dec):
    global REF, DEC, TMP
    REF, DEC = ref, dec
    TMP = tempfile.mkdtemp(prefix="lzcheck-")


def signed(v):
    return v - (1 << 32) if v >= 1 << 31 else v


def out_size(data):
    """Output bytes the header asks for, as RGB32, or 0 when the header fails a rule of §2.3 or
    SPICE's limit of §2.5 (such a stream is rejected at once, so it is always run)."""
    if len(data) < 28:
        return 0
    magic, version, t, w, h, s = struct.unpack(">6I", data[:24])
    t, w, h, s = signed(t), signed(w), signed(h), signed(s)
    if magic != MAGIC or version != VERSION or not 1 <= t <= 11 or min(w, h, s) <= 0:
        return 0
    if (s != -(-w // PPB[t])) if t in PALETTE else (s != w * STRIDE_BYTES[t]):
        return 0
    if s * h > SPICE_LIMIT:
        return 0
    n = h * s if t in PALETTE else w * h
    return n * PPB.get(t, 1) * 4


def short_palette_stride(data):
    """K1 of spec §6.3: a palette type whose stride is below ceil(W/p)."""
    if len(data) < 24:
        return False
    t, w, _, st = (int.from_bytes(data[o:o + 4], "big") for o in (8, 12, 16, 20))
    return t in PPB and st < -(-w // PPB[t])


def length_wraps(data, at):
    """K3 of spec §6.3: the item at `at` is a match whose length field the reference's 32-bit
    counter cannot hold."""
    if at is None or not 0 <= at < len(data) or data[at] >> 5 != 7:
        return False
    total, i = 6, at + 1
    while i < len(data):
        total += data[i]
        if data[i] != 255:
            break
        i += 1
    return total >= 1 << 32


def files(tag, data, pal):
    i, o = os.path.join(TMP, f"{tag}.lz"), os.path.join(TMP, f"{tag}.raw")
    with open(i, "wb") as f:
        f.write(data)
    p = None
    if pal is not None:
        p = os.path.join(TMP, f"{tag}.pal")
        with open(p, "wb") as f:
            f.write(b"".join(e.to_bytes(4, "little") for e in pal))
    if os.path.exists(o):
        os.unlink(o)
    return i, o, p


def args_for(i, o, as_type, p):
    return [i, o] + ([] if as_type is None else [str(as_type)]) + ([] if p is None else [p])


def ref_decode(data, as_type, pal):
    i, o, p = files("ref", data, pal)
    r = subprocess.run([REF, "decode"] + args_for(i, o, as_type, p), capture_output=True,
                       timeout=60)
    if r.returncode == 0:
        with open(o, "rb") as f:
            return 0, hashlib.sha256(f.read()).hexdigest()
    return r.returncode, None


def dec_decode(data, as_type, pal):
    """The decoder's result: ("accept", sha256), ("reject", code, offset), ("request",), or
    ("contract", what went wrong)."""
    i, o, p = files("dec", data, pal)
    try:
        r = subprocess.run(DEC + ["decode"] + args_for(i, o, as_type, p), capture_output=True,
                           timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return ("contract", f"no result within {TIMEOUT} s")
    if r.returncode == 0:
        if not os.path.exists(o):
            return ("contract", "exit 0 without an output file")
        with open(o, "rb") as f:
            return ("accept", hashlib.sha256(f.read()).hexdigest())
    if r.returncode == 1:
        for line in reversed(r.stderr.decode("utf-8", "replace").splitlines()):
            f = line.split()
            if len(f) == 3 and f[0] == "reject" and f[2].isdigit():
                return ("reject", f[1], int(f[2]))
        return ("contract", "exit 1 without a line 'reject <code> <offset>'")
    if r.returncode == 2:
        return ("request",)
    return ("contract", f"exit {r.returncode}")


def run_one(job):
    data, as_type, pal = job
    if out_size(data) > LIMIT:
        return ("skipped", None, None)
    mine = dec_decode(data, as_type, pal)
    if mine[0] == "contract":
        return ("mismatch", "decoder: " + mine[1], job)
    rc, h = ref_decode(data, as_type, pal)
    if rc == 0 and mine[0] == "accept":
        return ("agree", "accept", None) if h == mine[1] else ("mismatch", "different output", job)
    if rc == 0 and mine[0] in ("reject", "request") and short_palette_stride(data):
        return ("known", "K1 palette stride below ceil(W/p)", None)
    if rc == 0 and mine[0] == "reject" and length_wraps(data, mine[2]):
        return ("known", "K3 match length wraps 32 bits", None)
    if rc != 0 and mine[0] in ("reject", "request"):
        reason = mine[1] if mine[0] == "reject" else "error in the request"
        return ("agree", f"ref exit {rc} / {reason}", None)
    if mine[0] == "accept":
        return ("mismatch", f"reference exit {rc}, decoder accepts", job)
    return ("mismatch", f"reference accepts, decoder {' '.join(map(str, mine))}", job)


def read_palette(path):
    raw = open(path, "rb").read()
    return [int.from_bytes(raw[i:i + 4], "little") for i in range(0, len(raw), 4)]


def load(corpus):
    m = json.load(open(os.path.join(corpus, "manifest.json")))
    out = []
    for c in m["cases"]:
        data = open(os.path.join(corpus, c["name"] + ".lz"), "rb").read()
        pal = read_palette(os.path.join(corpus, c["name"] + ".pal")) if c["type"] in PALETTE else None
        out.append((c, data, pal))
    return out


def check_one(job):
    name, out_name, data, pal, want = job
    got = dec_decode(data, BY_NAME[out_name], pal)
    if got == ("accept", want):
        return ("match", None)
    return ("mismatch", f"{name} as {out_name}: {' '.join(map(str, got))}")


def hdr(t, w, h, s, td=1):
    return struct.pack(">7I", MAGIC, VERSION, t, w, h, s, td)


def crafted():
    """Hand-made streams for the rules of spec §2-§4 and for K3."""
    s = []
    a8 = lambda w, h, p: hdr(11, w, h, w) + bytes(p)  # noqa: E731
    s += [a8(4, 1, [3, 1, 2, 3, 4]), a8(4, 1, [0, 9, 0x20, 0]), a8(4, 1, [0, 9, 0x20, 1]),
          a8(0, 1, []), a8(0, 1, [0, 1]), a8(4, 0, []), a8(4, 0, [0]), a8(1, 1, [0, 5]),
          a8(4, 1, [4, 1, 2, 3, 4, 5]), a8(4, 1, [0, 1, 0x40, 0]), a8(4, 1, [0, 1, 0x20, 0, 9])]
    lit = sum(([31] + [(7 * i + j) & 255 for j in range(32)] for i in range(256)), [])
    s.append(a8(8195, 1, lit + [0x3f, 255, 0, 0]))
    s.append(a8(8195, 1, lit + [0x3f, 255, 0, 1]))
    s.append(a8(8, 1, [4, 1, 2, 3, 4, 5, 0x3f, 255, 0, 0]))
    s.append(a8(8, 1, [4, 1, 2, 3, 4, 5, 0x3f, 255, 255, 255]))
    s.append(a8(600, 1, [0, 7, 0xe0, 255, 255, 79, 0]))
    s.append(a8(600, 1, [0, 7, 0xe0, 255, 255, 80, 0]))
    s.append(a8(9, 1, [0, 0x41, 0xe0]) + b"\xff" * 16843009 + bytes([0, 0]))
    for t, w, st in [(5, 4, 2), (5, 4, 5), (3, 5, 3), (3, 5, 4), (3, 4, 3), (1, 9, 2), (1, 9, 3),
                     (1, 8, 2), (2, 1, 1), (2, 1, 2), (1, 0, 0), (1, 0, 1)]:
        s.append(hdr(t, w, 1, st) + bytes([max(st, 1) - 1] + [0x5a] * max(st, 1)))
    s += [hdr(8, 4, 1, 16) + bytes([3] + [7] * 12), hdr(8, 4, 1, 12) + bytes([3] + [7] * 12),
          hdr(7, 4, 1, 12) + bytes([3] + [7] * 12), hdr(6, 4, 1, 8) + bytes([3] + [7] * 8),
          hdr(6, 4, 1, 8) + bytes([0, 1, 2, 0x20, 0]), hdr(6, 4, 1, 8) + bytes([0, 1, 2, 0x40, 0]),
          hdr(8, 1 << 29, 1, 0), hdr(11, 65536, 16384, 65536), hdr(11, 65536, 16385, 65536)]
    base = bytearray(a8(4, 1, [3, 1, 2, 3, 4]))
    for off, val in [(0, 0x4C5A2020), (4, 0x00010000), (4, 0x00020001), (8, 0), (8, 12),
                     (8, 0xFFFFFFFF), (12, 0x80000004), (16, 0x80000001), (20, 0x80000004),
                     (24, 0), (24, 0xFFFFFFFF), (24, 2)]:
        b = bytearray(base)
        b[off:off + 4] = val.to_bytes(4, "big")
        s.append(bytes(b))
    s += [bytes(base[:k]) for k in range(len(base))]
    rgba = hdr(9, 2, 1, 8) + bytes([1, 1, 2, 3, 4, 5, 6])
    s += [rgba, rgba + bytes([0]), rgba + bytes([1, 9, 9]), rgba + bytes([1, 9, 9, 9])]
    return s


def jobs_for(data, t, pal):
    jobs = [(data, None, None)]
    if t in PALETTE and pal is not None:
        jobs.append((data, 8, pal))
    elif t in (6, 7, 11):
        jobs.append((data, 8, None))
    return jobs


def probes(cases):
    jobs = []
    for s in crafted():
        jobs.append((s, None, None))
        if len(s) >= 12 and int.from_bytes(s[8:12], "big") in PALETTE:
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
        if t in PALETTE and pal is not None and rng.random() < 0.3:
            yield (m, 8, pal)
        elif t in (6, 7, 11) and rng.random() < 0.3:
            yield (m, 8, None)
        else:
            yield (m, None, None)


def report(results, label):
    kinds = collections.Counter(r[0] for r in results)
    pairs = collections.Counter(r[1] for r in results if r[0] == "agree")
    mism = collections.Counter(r[1] for r in results if r[0] == "mismatch")
    known = collections.Counter(r[1] for r in results if r[0] == "known")
    print(f"{label}: {len(results)} streams: " + ", ".join(f"{k} {v}" for k, v in sorted(kinds.items())))
    for k, v in sorted(known.items()):
        print(f"  known    {v:8d}  {k}")
    for k, v in sorted(pairs.items(), key=lambda kv: -kv[1]):
        print(f"  agree    {v:8d}  {k}")
    for k, v in sorted(mism.items(), key=lambda kv: -kv[1]):
        print(f"  MISMATCH {v:8d}  {k}")
    return kinds.get("mismatch", 0) == 0


def save(results, where):
    os.makedirs(where, exist_ok=True)
    n = 0
    for r in results:
        if r[0] != "mismatch" or r[2] is None:
            continue
        data, as_type, pal = r[2]
        base = os.path.join(where, f"{n:05d}")
        with open(base + ".lz", "wb") as f:
            f.write(data)
        if pal is not None:
            with open(base + ".pal", "wb") as f:
                f.write(b"".join(e.to_bytes(4, "little") for e in pal))
        with open(base + ".txt", "w") as f:
            f.write(f"as-type {as_type}\n{r[1]}\n")
        n += 1
    print(f"saved {n} mismatching streams to {where}")


def main(argv):
    mode = argv[0] if argv else None
    pos, opts, i = [], {}, 1
    while i < len(argv):
        if argv[i].startswith("--") and i + 1 < len(argv):
            opts[argv[i]] = argv[i + 1]
            i += 2
        else:
            pos.append(argv[i])
            i += 1
    want = {"check": 1, "probes": 2, "fuzz": 2}.get(mode)
    if want is None or len(pos) != want or "--decoder" not in opts:
        print(__doc__, file=sys.stderr)
        return 4
    dec = shlex.split(opts["--decoder"])
    cases = load(pos[0])
    if mode == "check":
        jobs = [(c["name"], name, data, pal, h) for c, data, pal in cases
                for name, h in c["outputs"].items()]
        with multiprocessing.Pool(initializer=init, initargs=(None, dec)) as pool:
            results = pool.map(check_one, jobs, chunksize=4)
        bad = [r[1] for r in results if r[0] != "match"]
        for b in bad:
            print("MISMATCH", b)
        print(f"{len(cases)} cases; {len(results) - len(bad)}/{len(results)} outputs match the manifest")
        print("PASS" if not bad else "FAIL")
        return 0 if not bad else 1
    if mode == "probes":
        jobs = probes(cases)
    else:
        jobs = list(fuzz(cases, int(opts.get("--iterations", 200000)), int(opts.get("--seed", 1))))
    with multiprocessing.Pool(initializer=init, initargs=(os.path.abspath(pos[1]), dec)) as pool:
        results = pool.map(run_one, jobs, chunksize=16)
    ok = report(results, mode)
    if "--save" in opts:
        save(results, opts["--save"])
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
