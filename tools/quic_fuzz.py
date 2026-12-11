#!/usr/bin/env python3
"""Malformed-stream probes and differential fuzzing against the reference decoder (spec 7, 8.5).

    quic_fuzz.py probes <corpus-dir> <quicref> [--only <text>] [--save <dir>] [--decoder <cmd>]
    quic_fuzz.py fuzz <corpus-dir> <quicref> [--iterations N] [--seed S]
                      [--max-bytes B] [--save <dir>] [--decoder <cmd>]
    quic_fuzz.py replay <quicref> <file.quic>... [--decoder <cmd>]
    quic_fuzz.py corpus <corpus-dir> --decoder <cmd> [--only <text>]

Every test stream goes through three decoders:

  ref     the reference decoder binary, `quicref decode`, used as a black box;
  strict  quic_decode.py as the specification requires, or the decoder under
          test given by --decoder;
  compat  quic_decode.py emulating the reference's known divergences (spec 7.3).

--decoder <cmd> plugs in another decoder as "strict". <cmd> is a command
prefix, split like a shell command line; the tool appends arguments:

  <cmd> <in.quic> <out.raw> [<as-type>]

  exit 0   the stream is valid; <out.raw> holds the image in the layout of
           spec 8.1 for <as-type>, or for the stream's own type if <as-type> is
           omitted.
  exit 1   the stream is rejected; stderr contains a line
           "reject <code> <bit-position>", where <code> is a spec 7.1 reason
           code (or too-short, see 7.4) and <bit-position> is where the header
           field or unit at fault starts, as spec 7.2 defines it.
  exit 2   the decoder refuses the request: an <as-type> it does not offer
           for the stream's type (spec 6.4), a resource limit (7.4), or a
           usage or I/O error. Nothing is written. This tool asks only for the
           stream's own layout or one the manifest lists, and sets no limit,
           so it counts exit 2 as a crash, like any other status.
  other    counted as a crash of the decoder under test.

Each stream gets one verdict:

  agree    strict and ref both reject, or both accept with identical output.
  known    ref accepts and strict rejects. compat matches ref exactly, and the
           first divergence compat applied lies where strict stopped.
  mismatch anything else, including compat differing from ref. The stream is
           written to --save for investigation.
  crash    the reference failed an assertion or died on a signal.

probes  Systematic edits of every corpus stream: truncation, zeroed tails,
        single-bit flips, header edits, invalid escapes, runs at and over their
        limit, and run codes whose length wraps at 2^32.
fuzz    Random edits of corpus streams up to --max-bytes (default 16384).
        Iteration i uses its own generator seeded from (seed, i), so any
        iteration can be rerun on its own.
replay  Runs the three decoders on the given files and prints the verdicts.
corpus  Runs the --decoder on every corpus case, in every output layout the
        manifest lists, and compares the SHA-256 of each output (spec 8.1).

Exit status is 0 when every verdict is agree or known. Written from the
specification; contains no spice-common code.
"""
import hashlib
import json
import os
import pathlib
import random
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from collections import Counter, OrderedDict, defaultdict
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import quic_decode as qd  # noqa: E402

# Section 7.4: the checking tool's own pixel limit, so hostile headers cannot
# make the Python decoder run for hours. Streams it hits are counted as skipped.
MAX_PIXELS = 1 << 24
REF_TIMEOUT = 120

# Reference messages (stderr of quicref) and the reason codes of spec 7.1 they
# correspond to.
REF_MESSAGES = [
    ("bad magic", "magic"),
    ("bad version", "version"),
    ("invalid size", "size"),
    ("image too large", "too-large"),
    ("bad image type", "type"),
    ("no more words", "truncated"),
    ("wrong RLE", "run-limit"),
]
# Pairs of (strict reason, ref reason) other than equal codes that are expected
# when both reject: strict stops reading a run's one bits early (7.4), the
# early size check (7.4) fires before the reference runs out of input, and an
# invalid escape (7.3) is rejected by strict but decoded on by the reference.
EXPECTED_PAIRS = {("run-limit", "truncated")}
EXPECTED_FIRST = {"too-short", "escape"}

CORPUS = None
QUICREF = None
DUT = None      # the --decoder command, as a list, or None
SAVE = None
TMP = None
CASES = OrderedDict()   # a few recently used corpus cases, see case()
CACHE_SIZE = 24


# --- Bit helpers --------------------------------------------------------------

def to_bits(data):
    return "".join(f"{int.from_bytes(data[4 * i:4 * i + 4], 'little'):032b}"
                   for i in range(len(data) // 4))


def from_bits(bits):
    assert len(bits) % 32 == 0
    return b"".join(int(bits[i:i + 32], 2).to_bytes(4, "little") for i in range(0, len(bits), 32))


def finish(payload_bits):
    """Header and payload bits -> stream: zero padding to a word, then the zero trailer (2.5)."""
    pad = -len(payload_bits) % 32
    return from_bits(payload_bits + "0" * pad + "0" * 32)


def encode_run(r, n):
    """Section 3.5, encoder side: the run code for length n from run index r."""
    ones = 0
    while r < 31 and n >= 1 << qd.J[r]:
        n -= 1 << qd.J[r]
        r += 1
        ones += 1
    if r == 31:
        ones += n >> qd.J[31]
        n &= (1 << qd.J[31]) - 1
    tail = f"{n:0{qd.J[r]}b}" if qd.J[r] else ""
    return "1" * ones + "0" + tail


def invalid_suffixes(b, k):
    """Section 3.3: escape suffix values that give a symbol of 2^b or more."""
    p, n, sl = qd.FAMILY[b][k]
    return [v for v in range(1 << sl) if n + v >= 1 << b]


# --- The three decoders --------------------------------------------------------

def run_ref(data):
    src, dst = TMP / "in.quic", TMP / "out.raw"
    src.write_bytes(data)
    if dst.exists():
        dst.unlink()
    try:
        p = subprocess.run([QUICREF, "decode", str(src), str(dst)], capture_output=True,
                           timeout=REF_TIMEOUT)
    except subprocess.TimeoutExpired:
        return ("crash", None, "timeout")
    if p.returncode == 0:
        return ("ok", dst.read_bytes(), None)
    if p.returncode < 0:
        return ("crash", None, f"signal {-p.returncode}")
    if p.returncode == 3:
        return ("crash", None, "assertion")
    err = p.stderr.decode(errors="replace")
    for text, reason in REF_MESSAGES:
        if text in err:
            return ("reject", None, reason)
    if p.returncode == 1 and len(data) < 4:
        return ("reject", None, "truncated")    # no whole word at all
    return ("crash", None, f"exit {p.returncode}: {err.strip()[:200]}")


def run_dut(data, as_type=None):
    """The decoder under test (--decoder), in the result format of run_ours."""
    src, dst = TMP / "dut.quic", TMP / "dut.raw"
    src.write_bytes(data)
    if dst.exists():
        dst.unlink()
    cmd = DUT + [str(src), str(dst)] + ([as_type] if as_type else [])
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=REF_TIMEOUT)
    except subprocess.TimeoutExpired:
        return ("crash", None, "decoder under test: timeout", None, [])
    if p.returncode == 0 and dst.exists():
        return ("ok", dst.read_bytes(), None, None, [])
    err = p.stderr.decode(errors="replace")
    m = re.search(r"^reject (\S+) (\d+)\s*$", err, re.M)
    if p.returncode == 1 and m and m.group(1) in qd.REASONS:
        return ("reject", None, m.group(1), int(m.group(2)), [])
    return ("crash", None, f"decoder under test: exit {p.returncode}: {err.strip()[:200]}", None, [])


def run_strict(data, mutation=None):
    return run_dut(data) if DUT and mutation is None else run_ours(data, "strict", mutation)


def run_ours(data, mode, mutation=None):
    dec = qd.Decoder(mutation=mutation, mode=mode, trace=False, max_pixels=MAX_PIXELS)
    try:
        name, w, h, rows = dec.decode(data)
    except qd.Error as e:
        return ("reject", None, e.reason, e.pos, list(dec.events))
    return ("ok", qd.layout(name, name, rows), None, None, list(dec.events))


def verdict(data, original=None, mutation=None):
    """Returns (verdict, detail dict). original: the unedited stream's decoded image."""
    ref = run_ref(data)
    strict = run_strict(data, mutation)
    compat = run_ours(data, "compat", mutation)
    info = {"ref": ref[2] or "ok", "strict": strict[2] or "ok", "compat": compat[2] or "ok",
            "events": compat[4]}
    if ref[0] == "crash":
        return "crash", info
    if strict[0] == "crash":
        info["why"] = strict[2]
        return "mismatch", info
    if "limit" in (strict[2], compat[2]):
        return "skipped", info
    if ref[0] == "ok" and original is not None:
        info["image"] = "same" if ref[1] == original else "different"
    if compat[:2] != ref[:2]:
        info["why"] = "compat differs from ref"
        return "mismatch", info
    if strict[:2] == ref[:2]:
        return "agree", info
    if strict[0] == "reject" and ref[0] == "ok" and compat[4]:
        kind, pos = compat[4][0]
        if pos == strict[3] and {"escape": "escape", "run-wrap": "run-limit"}[kind] == strict[2]:
            info["known"] = {"escape": "K1", "run-wrap": "K2"}[kind]
            return "known", info
    info["why"] = "strict differs from ref"
    return "mismatch", info


# --- Corpus and units ------------------------------------------------------------

def init_worker(corpus, quicref, save, decoder=None):
    global CORPUS, QUICREF, SAVE, TMP, DUT
    CORPUS, QUICREF = pathlib.Path(corpus), quicref
    DUT = shlex.split(decoder) if decoder else None
    SAVE = pathlib.Path(save) if save else None
    TMP = pathlib.Path(tempfile.mkdtemp(prefix="quicfuzz-"))


def case(name):
    """Stream, decoded image, units (from the spec decoder), and payload end E."""
    if name in CASES:
        CASES.move_to_end(name)
    else:
        data = (CORPUS / f"{name}.quic").read_bytes()
        dec = qd.Decoder(trace=False, record=True)
        tname, w, h, rows = dec.decode(data)
        CASES[name] = {"data": data, "bits": to_bits(data), "image": qd.layout(tname, tname, rows),
                       "units": dec.units, "end": dec.end, "w": w, "h": h, "type": tname}
        while len(CASES) > CACHE_SIZE:
            CASES.popitem(last=False)
    return CASES[name]


def splice(c, pos, length, code):
    """Replace the unit at pos with code, keeping the rest of the payload, and re-pad (2.5)."""
    bits = c["bits"]
    return finish(bits[:pos] + code + bits[pos + length:c["end"]])


def save(kind, label, data, info):
    if SAVE is None:
        return
    SAVE.mkdir(parents=True, exist_ok=True)
    stem = f"{kind}-{label}".replace("/", "_").replace(" ", "_")
    (SAVE / f"{stem}.quic").write_bytes(data)
    (SAVE / f"{stem}.json").write_text(json.dumps(info, indent=1) + "\n")


# --- Probes ---------------------------------------------------------------------

def probe_streams(name, probe):
    """Yields (label, stream, mutation) for one probe on one corpus case."""
    c = case(name)
    data, bits, units, end = c["data"], c["bits"], c["units"], c["end"]
    nwords = len(data) // 4
    rng = random.Random(f"{probe}:{name}")
    if probe == "truncate":
        # Every whole-word prefix of a short stream, a sample of a long one.
        ms = range(nwords) if nwords <= 256 else sorted(
            set(range(7)) | {nwords - 2, nwords - 1} | set(rng.sample(range(nwords), 56)))
        for m in ms:
            yield f"words={m}", data[:4 * m], None
    elif probe == "zero-tail":
        # Keep the length, but zero every bit from a unit boundary on.
        cuts = sorted({u[1] for u in units} | {160})
        for cut in cuts if len(cuts) <= 24 else sorted(rng.sample(cuts, 24)):
            yield f"from={cut}", from_bits(bits[:cut] + "0" * (len(bits) - cut)), None
    elif probe == "flip":
        # Every bit of a short stream, a sample of 512 bits of a long one.
        nbits = len(bits)
        positions = range(nbits) if nbits <= 64 * 32 else sorted(
            set(range(160)) | set(rng.sample(range(160, nbits), 352)))
        for p in positions:
            flipped = bits[:p] + ("1" if bits[p] == "0" else "0") + bits[p + 1:]
            yield f"bit={p}", from_bits(flipped), None
    elif probe == "header":
        w, h = c["w"], c["h"]
        values = {
            0: [0, qd.MAGIC ^ 1, qd.MAGIC ^ 0x80000000, 0x51554943],
            1: [1, 0x10000, 0xFFFFFFFF],
            2: [0, 1, 2, 3, 4, 5, 6, 255, 0xFFFFFFFF],
        }
        dims = lambda v, o: [0, 1, 2, 3, 4, v - 1, v + 1, 2 * v, max(v // 2, 1), o, 2 ** 31 - 1,
                             2 ** 31, 2 ** 32 - 1, 2 ** 29 - 1, (2 ** 29 - 1) // o,
                             (2 ** 29 - 1) // o + 1]
        values[3], values[4] = dims(w, h), dims(h, w)
        for word, vals in values.items():
            for v in sorted(set(vals)):
                edited = data[:4 * word] + v.to_bytes(4, "little") + data[4 * word + 4:]
                yield f"word{word}={v}", edited, None
        yield "swap", data[:12] + data[16:20] + data[12:16] + data[20:], None
    elif probe == "escape":
        # Section 3.3: overwrite the suffix of existing escape codewords with
        # invalid values. The codeword keeps its length, so the rest stays aligned.
        cands = [u for u in units if u[0] == "G" and invalid_suffixes(u[4], u[5])
                 and u[6] >= qd.FAMILY[u[4]][u[5]][1]]
        picks = cands if len(cands) <= 6 else [cands[0], cands[-1]] + rng.sample(cands[1:-1], 4)
        for u in picks:
            _, pos, length, _, b, k, s, x, y = u
            p, n, sl = qd.FAMILY[b][k]
            bad = invalid_suffixes(b, k)
            for v in sorted({bad[0], bad[-1], rng.choice(bad)}):
                code = "0" * p + f"{v:0{sl}b}"
                yield f"G@{pos} b={b} k={k} s={n + v}", splice(c, pos, length, code), None
    elif probe in ("run-limit", "segment-limit"):
        # Section 6.3: re-encode run codes with n = limit and n = limit + 1.
        runs = [u for u in units if u[0] == "R"]
        w = c["w"]
        seg = [u for u in runs if u[7] + u[6] < w]       # limit set by a step boundary
        if probe == "segment-limit":
            for u in seg:
                _, pos, length, st, r, n, limit, x, y = u
                yield (f"R@{pos} x={x} y={y} n={limit + 1}",
                       splice(c, pos, length, encode_run(r, limit + 1)), ("segment-limit-off", pos))
            return
        rest = [u for u in runs if u not in seg]
        picks = seg + (rest if len(rest) <= 10 else [rest[0], rest[-1]] + rng.sample(rest[1:-1], 8))
        for u in picks:
            _, pos, length, st, r, n, limit, x, y = u
            for n2 in (limit, limit + 1):
                yield f"R@{pos} x={x} y={y} n={n2}", splice(c, pos, length, encode_run(r, n2)), None
    elif probe == "run-wrap":
        # Section 7.3, K2: give each state's last run code the length n + 2^32.
        last = {}
        for u in units:
            if u[0] == "R":
                last[u[3]] = u
        for st, u in sorted(last.items()):
            _, pos, length, _, r, n, limit, x, y = u
            yield f"{st} R@{pos} n={n}+2^32", splice(c, pos, length, encode_run(r, n + 2 ** 32)), None


PROBES = ["truncate", "zero-tail", "flip", "header", "escape", "run-limit", "segment-limit",
          "run-wrap"]


def probe_job(args):
    name, probe = args
    out = Counter()
    pairs = Counter()
    images = Counter()
    notes = []
    for label, data, mutation in probe_streams(name, probe):
        c = case(name)
        if mutation:
            # The reference must reject this run, and a decoder with the mutation
            # must not: it gets past the run, so its verdict or its reason differs.
            mutation, pos = mutation
            ref = run_ref(data)
            spec = run_strict(data)
            ours = run_ours(data, mutation=mutation, mode="strict")
            out["ref rejects the run"] += ref[2] == "run-limit"
            out["strict rejects the run"] += spec[2:4] == ("run-limit", pos)
            out["exposed"] += ours[2:4] != ("run-limit", pos)
            out["probes"] += 1
            continue
        v, info = verdict(data, c["image"])
        out[v] += 1
        if "known" in info:
            out[info["known"]] += 1
        if probe == "escape":
            b = label.split(" b=")[1].split()[0]
            out[f"escape b={b} streams"] += 1
            out[f"escape b={b} accepted by ref"] += info["ref"] == "ok"
        if info.get("image"):
            images[info["image"]] += 1
        if v != "skipped" and info["ref"] != "ok" and info["strict"] != "ok":
            pairs[info["strict"], info["ref"]] += 1
        if v in ("mismatch", "crash"):
            info.update(case=name, probe=probe, label=label)
            notes.append(info)
            save(v, f"{probe}-{name}-{label}", data, info)
    return name, probe, out, pairs, images, notes


def cmd_probes(corpus, quicref, only, save_dir, decoder):
    manifest = json.loads((pathlib.Path(corpus) / "manifest.json").read_text())
    names = [c["name"] for c in manifest["cases"] if only is None or only in c["name"]]
    # Largest first; each job is one probe on one case.
    size = {n: (pathlib.Path(corpus) / f"{n}.quic").stat().st_size for n in names}
    jobs = sorted(((n, p) for n in names for p in PROBES), key=lambda j: -size[j[0]])
    totals = defaultdict(Counter)
    pairs = defaultdict(Counter)
    images = defaultdict(Counter)
    cases_hit = defaultdict(set)
    notes = []
    with ProcessPoolExecutor(os.cpu_count(), initializer=init_worker,
                             initargs=(str(corpus), quicref, save_dir, decoder)) as pool:
        for name, probe, out, pr, im, nt in pool.map(probe_job, jobs, chunksize=1):
            totals[probe].update(out)
            pairs[probe].update(pr)
            images[probe].update(im)
            if sum(out.values()):
                cases_hit[probe].add(name)
            notes += nt
    return report(totals, pairs, images, cases_hit, notes, PROBES)


def report(totals, pairs, images, cases_hit, notes, order):
    bad = 0
    label = "Probe" if cases_hit is not None else "Operator"
    print(f"| {label} | Cases | Streams | agree | known (K1/K2) | mismatch | crash | skipped "
          "| ref accepted: same image / different |")
    print("|---|---|---|---|---|---|---|---|---|")
    grand = Counter()
    for probe in order:
        t = totals[probe]
        if probe == "segment-limit":
            continue
        n = sum(t[k] for k in ("agree", "known", "mismatch", "crash", "skipped"))
        im = images[probe]
        ncases = len(cases_hit[probe]) if cases_hit is not None else "-"
        print(f"| {probe} | {ncases} | {n} | {t['agree']} | {t['known']} "
              f"({t['K1']}/{t['K2']}) | {t['mismatch']} | {t['crash']} | {t['skipped']} "
              f"| {im['same']} / {im['different']} |")
        grand.update(t)
        grand["streams"] += n
        grand["same"] += im["same"]
        grand["different"] += im["different"]
        bad += t["mismatch"] + t["crash"]
    g = grand
    print(f"| all | | {g['streams']} | {g['agree']} | {g['known']} ({g['K1']}/{g['K2']}) "
          f"| {g['mismatch']} | {g['crash']} | {g['skipped']} | {g['same']} / {g['different']} |")
    if "segment-limit" in totals:
        t = totals["segment-limit"]
        print(f"\nRuns ending at a step boundary, re-encoded one pixel too long: {t['probes']} "
              f"in {len(cases_hit['segment-limit'])} cases. The reference rejects "
              f"{t['ref rejects the run']} at the run, strict {t['strict rejects the run']}; "
              f"the segment-limit-off mutation gets past {t['exposed']}.")
        bad += t["probes"] - t["exposed"] + 2 * t["probes"] - t["ref rejects the run"] \
            - t["strict rejects the run"]
    if totals["escape"]["escape b=8 streams"] + totals["escape"]["escape b=5 streams"]:
        t = totals["escape"]
        print("\nInvalid escapes, streams the reference accepted (compat must match it exactly): "
              + ", ".join(f"b={b}: {t[f'escape b={b} accepted by ref']} of "
                          f"{t[f'escape b={b} streams']}" for b in (8, 5)))
    allpairs = Counter()
    for p in pairs.values():
        allpairs.update(p)
    print("\nReason codes when both reject (strict, ref): count")
    unexpected = 0
    for (s, r), n in sorted(allpairs.items(), key=lambda kv: -kv[1]):
        ok = s == r or (s, r) in EXPECTED_PAIRS or s in EXPECTED_FIRST
        unexpected += 0 if ok else n
        print(f"  {s:10} {r:10} {n}{'' if ok else '   <- unexpected'}")
    for note in notes[:20]:
        print("  " + json.dumps(note))
    if len(notes) > 20:
        print(f"  ... {len(notes) - 20} more")
    print(f"\n{'PASS' if not bad else 'FAIL'}: {bad} mismatches or crashes; "
          f"{unexpected} rejections with an unexpected pair of reasons")
    return bad


# --- Random fuzzing -------------------------------------------------------------

OPERATORS = {
    "flip1": 20, "flipN": 10, "byte": 8, "word": 5, "truncate": 5, "zero-tail": 5,
    "delete-bits": 6, "insert-bits": 6, "dup-words": 3, "splice": 5, "header": 6,
    "run-reencode": 12, "escape": 5,
}


def fuzz_stream(rng, names):
    name = rng.choice(names)
    c = case(name)
    data, bits, units = c["data"], c["bits"], c["units"]
    op = rng.choices(list(OPERATORS), weights=list(OPERATORS.values()))[0]
    nbits = len(bits)
    if op == "flip1" or op == "flipN":
        b = list(bits)
        for p in rng.sample(range(nbits), 1 if op == "flip1" else min(nbits, rng.randint(2, 8))):
            b[p] = "1" if b[p] == "0" else "0"
        out = from_bits("".join(b))
    elif op == "byte":
        p = rng.randrange(len(data))
        out = data[:p] + bytes([rng.randrange(256)]) + data[p + 1:]
    elif op == "word":
        p = rng.randrange(len(data) // 4)
        v = rng.choice([0, 0xFFFFFFFF, rng.getrandbits(32)])
        out = data[:4 * p] + v.to_bytes(4, "little") + data[4 * p + 4:]
    elif op == "truncate":
        out = data[:rng.randrange(len(data) + 1)]
    elif op == "zero-tail":
        p = rng.randrange(160, nbits)
        out = from_bits(bits[:p] + "0" * (nbits - p))
    elif op == "delete-bits":
        p, k = rng.randrange(160, nbits), rng.randint(1, 40)
        nb = bits[:p] + bits[p + k:]
        out = from_bits(nb + "0" * (-len(nb) % 32))
    elif op == "insert-bits":
        p, k = rng.randrange(160, nbits), rng.randint(1, 40)
        nb = bits[:p] + "".join(rng.choice("01") for _ in range(k)) + bits[p:]
        out = from_bits(nb + "0" * (-len(nb) % 32))
    elif op == "dup-words":
        nw = len(data) // 4
        p, k = rng.randrange(5, nw), rng.randint(1, 8)
        out = data[:4 * p] + data[4 * p:4 * (p + k)] + data[4 * p:]
    elif op == "splice":
        other = case(rng.choice([n for n in names if n.split("_")[0] == name.split("_")[0]]))
        p = rng.randrange(160, nbits)
        q = rng.randrange(160, len(other["bits"]))
        nb = bits[:p] + other["bits"][q:]
        out = from_bits(nb + "0" * (-len(nb) % 32))
        case(name)
    elif op == "header":
        word = rng.randrange(5)
        v = rng.choice([0, 1, 2, 3, 4, 5, 6, 0xFFFFFFFF, rng.getrandbits(32),
                        int.from_bytes(data[4 * word:4 * word + 4], "little") ^ (1 << rng.randrange(32)),
                        int.from_bytes(data[4 * word:4 * word + 4], "little") + rng.choice([-1, 1])])
        v &= 0xFFFFFFFF
        out = data[:4 * word] + v.to_bytes(4, "little") + data[4 * word + 4:]
    elif op == "run-reencode":
        runs = [u for u in units if u[0] == "R"]
        if not runs:
            return fuzz_stream(rng, names)
        _, pos, length, st, r, n, limit, x, y = rng.choice(runs)
        n2 = rng.choice([0, max(n - 1, 0), n + 1, limit, limit + 1, rng.randint(0, limit + 3)])
        out = splice(c, pos, length, encode_run(r, n2))
    elif op == "escape":
        cands = [u for u in units if u[0] == "G" and invalid_suffixes(u[4], u[5])]
        if not cands:
            return fuzz_stream(rng, names)
        _, pos, length, _, b, k, s, x, y = rng.choice(cands)
        p, n, sl = qd.FAMILY[b][k]
        code = "0" * p + f"{rng.choice(invalid_suffixes(b, k)):0{sl}b}"
        out = splice(c, pos, length, code)
    return name, op, out


FUZZ_NAMES = None


def init_fuzz_worker(corpus, quicref, save, names, decoder):
    global FUZZ_NAMES
    init_worker(corpus, quicref, save, decoder)
    FUZZ_NAMES = names


def fuzz_job(args):
    seed, start, count = args
    out = Counter()
    pairs = Counter()
    images = Counter()
    notes = []
    for i in range(start, start + count):
        rng = random.Random(f"{seed}:{i}")
        name, op, data = fuzz_stream(rng, FUZZ_NAMES)
        v, info = verdict(data, case(name)["image"])
        out[op, v] += 1
        if "known" in info:
            out[op, info["known"]] += 1
        if info.get("image"):
            images[op, info["image"]] += 1
        if v != "skipped" and info["ref"] != "ok" and info["strict"] != "ok":
            pairs[info["strict"], info["ref"]] += 1
        if v in ("mismatch", "crash"):
            info.update(case=name, op=op, iteration=i, seed=seed)
            notes.append(info)
            save(v, f"fuzz-{seed}-{i}", data, info)
    return out, pairs, images, notes


def cmd_fuzz(corpus, quicref, iterations, seed, max_bytes, save_dir, decoder):
    manifest = json.loads((pathlib.Path(corpus) / "manifest.json").read_text())
    names = sorted(c["name"] for c in manifest["cases"]
                   if (pathlib.Path(corpus) / f"{c['name']}.quic").stat().st_size <= max_bytes)
    print(f"{len(names)} corpus streams of at most {max_bytes} bytes; {iterations} iterations, "
          f"seed {seed}")
    chunk = 200
    jobs = [(seed, s, min(chunk, iterations - s)) for s in range(0, iterations, chunk)]
    totals = defaultdict(Counter)
    pairs = defaultdict(Counter)
    images = defaultdict(Counter)
    notes = []
    with ProcessPoolExecutor(os.cpu_count(), initializer=init_fuzz_worker,
                             initargs=(str(corpus), quicref, save_dir, names, decoder)) as pool:
        for out, pr, im, nt in pool.map(fuzz_job, jobs):
            for (op, v), n in out.items():
                totals[op][v] += n
            pairs["all"].update(pr)
            for (op, kind), n in im.items():
                images[op][kind] += n
            notes += nt
    return report(totals, pairs, images, None, notes, list(OPERATORS))


def cmd_replay(quicref, files, decoder):
    init_worker(".", quicref, None, decoder)
    bad = 0
    for f in files:
        v, info = verdict(pathlib.Path(f).read_bytes())
        bad += v in ("mismatch", "crash")
        print(f"{f}: {v} {json.dumps(info)}")
    return bad


def corpus_job(args):
    name, layouts = args
    data = (CORPUS / f"{name}.quic").read_bytes()
    failures = []
    for as_type, digest in layouts.items():
        out = run_dut(data, as_type)
        if out[0] != "ok":
            failures.append(f"{name} as {as_type}: {out[0]} {out[2]}")
        elif hashlib.sha256(out[1]).hexdigest() != digest:
            failures.append(f"{name} as {as_type}: output differs from the manifest")
    return name, len(layouts), failures


def cmd_corpus(corpus, only, decoder):
    manifest = json.loads((pathlib.Path(corpus) / "manifest.json").read_text())
    jobs = [(c["name"], c["decode_sha256"]) for c in manifest["cases"]
            if only is None or only in c["name"]]
    cases = layouts = 0
    failures = []
    with ProcessPoolExecutor(os.cpu_count(), initializer=init_worker,
                             initargs=(str(corpus), None, None, decoder)) as pool:
        for name, n, fl in pool.map(corpus_job, jobs, chunksize=4):
            cases += not fl
            layouts += n - len(fl)
            failures += fl
    for f in failures:
        print("FAIL " + f)
    total = sum(len(j[1]) for j in jobs)
    print(f"{cases}/{len(jobs)} cases pass; {layouts}/{total} decoded layouts match the manifest")
    return len(failures)


def main():
    argv = sys.argv[1:]
    opts = {}
    for key in ("--only", "--save", "--iterations", "--seed", "--max-bytes", "--decoder"):
        if key in argv:
            i = argv.index(key)
            opts[key] = argv[i + 1]
            argv = argv[:i] + argv[i + 2:]
    dec = opts.get("--decoder")
    if len(argv) >= 3 and argv[0] == "probes":
        sys.exit(1 if cmd_probes(argv[1], argv[2], opts.get("--only"), opts.get("--save"), dec)
                 else 0)
    if len(argv) >= 3 and argv[0] == "fuzz":
        sys.exit(1 if cmd_fuzz(argv[1], argv[2], int(opts.get("--iterations", 10000)),
                               int(opts.get("--seed", 1)), int(opts.get("--max-bytes", 16384)),
                               opts.get("--save"), dec) else 0)
    if len(argv) >= 3 and argv[0] == "replay":
        sys.exit(1 if cmd_replay(argv[1], argv[2:], dec) else 0)
    if len(argv) >= 2 and argv[0] == "corpus" and dec:
        sys.exit(1 if cmd_corpus(argv[1], opts.get("--only"), dec) else 0)
    sys.exit(__doc__)


if __name__ == "__main__":
    main()
