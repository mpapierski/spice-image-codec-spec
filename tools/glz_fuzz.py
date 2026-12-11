#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Compare tools/glz_decode.py with the reference GLZ decoder on malformed sessions.

Usage:
  python3 -I tools/glz_fuzz.py probes <glzref> <corpus-dir> [--jobs N] [--record FILE]
  python3 -I tools/glz_fuzz.py fuzz <glzref> <corpus-dir> <iterations> [--seed S] [--jobs N]
                                    [--record FILE]
  python3 -I tools/glz_fuzz.py codes <corpus-dir> <iterations> --decoder "<cmd>" [--seed S]
                                     [--jobs N] [--save DIR]

A test is a session of the corpus (RGB types only, the types SPICE sends) cut after some image
in its arrival order, with the last stream edited, or the session itself edited (an image
dropped, two swapped, an id or head distance changed). Both decoders decode the session in that
order; only the last stream's result is compared:

- the spec-side decoder accepts it: the reference must decode it to the same output, or the
  test is a MISMATCH. A reference that has not finished after REF_TIMEOUT seconds is not compared:
  the test is counted as "ref-timeout" and listed apart (spec §7.2, §8.3);
- the spec-side decoder rejects it: the test is counted by its reason code (spec §7.4), with
  what the reference did: "same" (accepted, no warning), "warned" (accepted with a GLib warning),
  "timeout" (not finished) or "failed" (no output, or the process ended). The counts go to the
  summary, nothing else.

Streams whose header asks for more than 2^25 pixels are not given to the reference ("skipped").
--record writes one JSON line a test: its label, the spec-side result (kind and code), the
reference's result, and the id and h of the last stream's header (null if it has no header).
Exit status: 0 if there is no mismatch, 1 otherwise; ref-timeout tests do not count as mismatches.

codes compares the spec-side decoder with another decoder, run as a command under the contract of
spec §8.4 (spec §8.5). No reference is involved, so every type is used. A test is a corpus case of
at most 12 images (one with more than one image 4 times in 5), its arrival order shuffled or some neighbours swapped, then perhaps an image
dropped or repeated, head distances or ids changed, one stream edited as in fuzz, and a base id
other than 0: sessions where copies wait (§4.5) and the release bound moves (§4.4). Every
stream's result is compared: accepted with the same id and the same output in the stream's own
type, or rejected with the same code and offset. A difference is a MISMATCH; with --save DIR the
session is written to DIR/<label>/.
"""
import hashlib
import json
import multiprocessing
import os
import random
import struct
import subprocess
import sys
import tempfile
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glz_decode as G  # noqa: E402

RGB = {6, 7, 8, 9}
MAX_REF_PIXELS = 1 << 25
REF_TIMEOUT = 5
GLZREF = None


# ------------------------------------------------------------------ the two decoders

def spec_run(streams):
    """Decodes a session; returns the last stream's result: ("ok", output) or ("reject", code)."""
    s = G.Session()
    res = {}
    for k, d in enumerate(streams):
        for kk, kind, a, b, extra in s.submit(k, d):
            res[kk] = (kind, a, extra)
    for kk, kind, a, b, extra in s.finish():
        res[kk] = (kind, a, extra)
    kind, a, extra = res[len(streams) - 1]
    if kind == "ok":
        img = extra[0]
        return "ok", G.output(img, 9 if img.hdr.type == 9 else 8)
    return "reject", a if kind == "reject" else "error"


def ref_run(streams):
    """Decodes a session with glzref; returns the last stream's status and output."""
    with tempfile.TemporaryDirectory() as td:
        paths = []
        for k, d in enumerate(streams):
            p = os.path.join(td, f"s{k}.glz")
            with open(p, "wb") as f:
                f.write(d)
            paths.append(p)
        out = os.path.join(td, "out")
        os.mkdir(out)
        try:
            r = subprocess.run([GLZREF, "decode", out] + paths, capture_output=True,
                               timeout=REF_TIMEOUT)
        except subprocess.TimeoutExpired:
            return "timeout", None
        last = len(streams) - 1
        status = None
        for line in r.stdout.decode(errors="replace").splitlines():
            f = line.split()
            if f and f[0] == str(last):
                status = f[1]
        if r.returncode != 0 or status is None:
            return "failed", None
        dump = os.path.join(out, f"{last}.raw")
        data = open(dump, "rb").read() if os.path.exists(dump) else None
        if data is None:
            return "failed", None
        return ("same" if status == "ok" else "warned"), data


def too_big(d):
    if len(d) < 21:
        return False
    w, h = struct.unpack(">II", d[9:17])
    return w * h > MAX_REF_PIXELS


def head_fields(d):
    return struct.unpack(">QI", d[21:33]) if len(d) >= 33 else (None, None)


def run_test(test):
    label, streams = test
    kind, val = spec_run(streams)
    head = head_fields(streams[-1])
    if too_big(streams[-1]):
        return label, kind, val if kind == "reject" else "ok", "skipped", False, head
    rk, rdata = ref_run(streams)
    if kind == "ok":
        if rk == "timeout":
            return label, "ok", "ok", "ref-timeout", False, head
        same = rk in ("same", "warned") and rdata == val
        return label, "ok", "ok", ("match" if same else "MISMATCH:" + rk), not same, head
    return label, "reject", val, rk, False, head


# ------------------------------------------------------------------ tests

def load(corpus):
    m = json.load(open(os.path.join(corpus, "manifest.json")))
    sessions = []
    for c in m["cases"]:
        imgs = c["images"]
        if not all(i["type"] in RGB and i["reference"].startswith("match") for i in imgs):
            continue
        if len(imgs) > 12:
            continue
        streams = [open(os.path.join(corpus, imgs[k]["stream"]), "rb").read() for k in c["order"]]
        sessions.append((c["name"], streams))
    return sessions


def set_field(d, off, fmt, v):
    d = bytearray(d)
    d[off:off + struct.calcsize(fmt)] = struct.pack(fmt, v)
    return bytes(d)


def probes(sessions):
    out = []
    for name, ss in sessions:
        for cut in range(1, len(ss) + 1):
            pre, d = ss[:cut - 1], ss[cut - 1]
            t = f"{name}@{cut - 1}"
            out.append((t + ":valid", pre + [d]))
            out.append((t + ":trailing", pre + [d + b"\0"]))
            if cut != len(ss) and len(ss) > 3:
                continue        # edits of every byte only for the last stream of long sessions
            n = len(d)
            cuts = range(n) if n <= 700 else sorted(set(range(0, 40)) | set(random.Random(n).sample(range(n), 120)))
            for i in cuts:
                out.append((t + f":trunc{i}", pre + [d[:i]]))
            flips = range(n * 8) if n <= 300 else range(40 * 8)
            for b in flips:
                e = bytearray(d)
                e[b // 8] ^= 1 << (b % 8)
                out.append((t + f":flip{b}", pre + [bytes(e)]))
            iid, head = struct.unpack(">QI", d[21:33])
            for v in sorted({0, 1, 2, 3, iid, iid + 1, iid - 1 if iid else 0, 1 << 63, (1 << 64) - 1}):
                out.append((t + f":id={v}", pre + [set_field(d, 21, ">Q", v)]))
            for v in sorted({0, 1, 2, head, head + 1, max(head - 1, 0), (1 << 32) - 1}):
                out.append((t + f":head={v}", pre + [set_field(d, 29, ">I", v)]))
            for off, name_ in ((9, "w"), (13, "h"), (17, "s")):
                v0 = struct.unpack(">I", d[off:off + 4])[0]
                for v in sorted({0, 1, v0 - 1, v0 + 1, 1 << 31, (1 << 32) - 1}):
                    out.append((t + f":{name_}={v}", pre + [set_field(d, off, ">I", v)]))
            for v in range(256):
                if v != d[8]:
                    out.append((t + f":byte8={v}", pre + [d[:8] + bytes([v]) + d[9:]]))
            if pre:
                out.append((t + ":drop-first", pre[1:] + [d]))
                out.append((t + ":drop-prev", pre[:-1] + [d]))
                out.append((t + ":swap", pre[:-1] + [d, pre[-1]]))
                out.append((t + ":dup", pre + [pre[-1]]))
    return out


def mutate(rng, d, others):
    d = bytearray(d)
    for _ in range(rng.randrange(1, 6)):
        op = rng.randrange(8)
        if not d:
            d = bytearray(rng.randbytes(rng.randrange(1, 40)))
            continue
        i = rng.randrange(len(d))
        if op == 0:
            d[i] ^= 1 << rng.randrange(8)
        elif op == 1:
            d[i] = rng.randrange(256)
        elif op == 2:
            d[i:i] = rng.randbytes(rng.randrange(1, 9))
        elif op == 3:
            del d[i:i + rng.randrange(1, 9)]
        elif op == 4:
            del d[rng.randrange(len(d)):]
        elif op == 5 and others:
            o = rng.choice(others)
            j = rng.randrange(len(o))
            d[i:] = o[j:j + rng.randrange(1, 200)] + d[i:]
        elif op == 6 and len(d) >= 33:
            off = rng.choice((21, 25, 29))
            v = struct.unpack(">I", d[off:off + 4])[0] + rng.randrange(-3, 4)
            d[off:off + 4] = struct.pack(">I", min(max(v, 0), 0xFFFFFFFF))
        else:
            d[i] = rng.choice((0, 1, 0x1f, 0x20, 0x3f, 0x7f, 0xe0, 0xf0, 0xff))
    return bytes(d)


def fuzz_tests(sessions, n, seed):
    rng = random.Random(seed)
    small = [(nm, ss) for nm, ss in sessions if max(len(x) for x in ss) <= 4096]
    for it in range(n):
        name, ss = rng.choice(small)
        cut = rng.randrange(1, len(ss) + 1)
        pre, d = list(ss[:cut - 1]), ss[cut - 1]
        r = rng.random()
        if pre and r < 0.05:
            del pre[rng.randrange(len(pre))]
        elif pre and r < 0.10:
            pre, d = pre[:-1] + [d], pre[-1]
        yield f"{name}@{cut - 1}:fuzz{it}", pre + [mutate(rng, d, ss)]


# ------------------------------------------------------------------ codes: two decoders, every stream

DECODER = None
SAVE = None


def session_tests(corpus, n, seed):
    m = json.load(open(os.path.join(corpus, "manifest.json")))
    cases = []
    for c in m["cases"]:
        if len(c["images"]) <= 12:
            cases.append((c["name"], [open(os.path.join(corpus, c["images"][k]["stream"]), "rb").read()
                                      for k in c["order"]]))
    multi = [c for c in cases if len(c[1]) > 1]
    rng = random.Random(seed)
    for it in range(n):
        name, ss = rng.choice(multi if rng.random() < 0.8 else cases)
        ss = list(ss)
        if rng.random() < 0.6:
            rng.shuffle(ss)
        else:
            for _ in range(rng.randrange(1, 4)):
                i = rng.randrange(len(ss))
                j = min(i + 1, len(ss) - 1)
                ss[i], ss[j] = ss[j], ss[i]
        if len(ss) > 1 and rng.random() < 0.2:
            del ss[rng.randrange(len(ss))]
        if rng.random() < 0.05:
            ss.insert(rng.randrange(len(ss) + 1), rng.choice(ss))
        for i, d in enumerate(ss):
            if len(d) >= 33 and rng.random() < 0.2:
                iid = struct.unpack(">Q", d[21:29])[0]
                h = rng.choice((0, 1, rng.randrange(0, iid + 3)))
                ss[i] = set_field(d, 29, ">I", min(h, (1 << 32) - 1))
            if len(ss[i]) >= 33 and rng.random() < 0.05:
                iid = struct.unpack(">Q", ss[i][21:29])[0]
                ss[i] = set_field(ss[i], 21, ">Q", max(0, iid + rng.randrange(-2, 3)))
        if rng.random() < 0.15:
            i = rng.randrange(len(ss))
            ss[i] = mutate(rng, ss[i], ss)
        base = rng.randrange(1, 3) if rng.random() < 0.1 else 0
        yield f"{name}:codes{it}", base, ss


def spec_all(base, streams):
    """Every stream's result with the spec-side decoder, and the call it completed in."""
    s = G.Session(base)
    res, when = {}, {}
    for k, d in enumerate(streams):
        for kk, kind, a, b, extra in s.submit(k, d):
            res[kk], when[kk] = (kind, a, b, extra), k
    for kk, kind, a, b, extra in s.finish():
        res[kk], when[kk] = (kind, a, b, extra), len(streams)
    out = {}
    for k in range(len(streams)):
        kind, a, b, extra = res[k]
        if kind == "ok":
            out[k] = ("ok", str(a), hashlib.sha256(G.output(extra[0], None)).hexdigest())
        elif kind == "reject":
            out[k] = ("reject", a, str(b))
        else:
            out[k] = ("error",)
    waited = sum(1 for k in range(len(streams)) if when[k] > k)
    return out, waited


def dut_all(base, streams, td):
    for k, d in enumerate(streams):
        with open(os.path.join(td, f"{k}.glz"), "wb") as f:
            f.write(d)
    with open(os.path.join(td, "list"), "w") as f:
        f.write("".join(f"{k}.glz\n" for k in range(len(streams))))
    os.makedirs(os.path.join(td, "out"))
    cmd = DECODER + ["decode"] + (["--base", str(base)] if base else []) + ["list", "out"]
    try:
        r = subprocess.run(cmd, cwd=td, capture_output=True, timeout=120)
    except subprocess.TimeoutExpired:
        return None, "timeout"
    if r.returncode != 0:
        return None, f"exit {r.returncode}"
    out = {}
    for line in r.stdout.decode(errors="replace").splitlines():
        f = line.split()
        if not f or not f[0].isdigit():
            continue
        k = int(f[0])
        if k in out:
            return None, f"two lines for {k}"
        if f[1] == "ok":
            p = os.path.join(td, "out", f"{k}.raw")
            h = hashlib.sha256(open(p, "rb").read()).hexdigest() if os.path.exists(p) else None
            out[k] = ("ok", f[2] if len(f) > 2 else "?", h)
        elif f[1] == "reject":
            out[k] = ("reject",) + tuple(f[2:4])
        else:
            out[k] = ("error",)
    if set(out) != set(range(len(streams))):
        return None, "missing status lines"
    return out, None


def codes_test(test):
    label, base, streams = test
    mine, waited = spec_all(base, streams)
    with tempfile.TemporaryDirectory() as td:
        theirs, problem = dut_all(base, streams, td)
    kinds = Counter(v[0] if v[0] != "reject" else v[1] for v in mine.values())
    if problem is None and theirs == mine:
        return label, True, None, waited, kinds
    diff = problem or "; ".join(f"{k}: spec {mine[k]} decoder {theirs[k]}"
                                for k in sorted(mine) if theirs[k] != mine[k])
    if SAVE:
        d = os.path.join(SAVE, label.replace(":", "_"))
        os.makedirs(d, exist_ok=True)
        for k, s in enumerate(streams):
            with open(os.path.join(d, f"{k}.glz"), "wb") as f:
                f.write(s)
        with open(os.path.join(d, "result.json"), "w") as f:
            json.dump({"label": label, "base": base, "difference": diff}, f, indent=1)
    return label, False, diff, waited, kinds


def init_codes(decoder, save):
    global DECODER, SAVE
    DECODER, SAVE = decoder, save


def codes_main(a, jobs, seed):
    decoder = None
    if "--decoder" in a:
        i = a.index("--decoder"); decoder = a[i + 1]; del a[i:i + 2]
    save = None
    if "--save" in a:
        i = a.index("--save"); save = os.path.abspath(a[i + 1]); del a[i:i + 2]
    if decoder is None or len(a) != 3:
        sys.exit(__doc__)
    import shlex
    cmd = [os.path.abspath(x) if os.path.exists(x) else x for x in shlex.split(decoder)]
    tests = list(session_tests(a[1], int(a[2]), seed))
    with multiprocessing.Pool(jobs, initializer=init_codes, initargs=(cmd, save)) as pool:
        results = pool.map(codes_test, tests, chunksize=16)
    bad = [(label, diff) for label, same, diff, _, _ in results if not same]
    streams = sum(len(t[2]) for t in tests)
    waited = sum(r[3] for r in results)
    kinds = Counter()
    for r in results:
        kinds.update(r[4])
    print(f"{len(tests)} sessions, {streams} streams ({waited} completed after a later stream "
          f"arrived): {len(tests) - len(bad)} sessions agree, {len(bad)} differ")
    print("results of the spec side, by stream:", dict(sorted(kinds.items())))
    for label, diff in bad[:50]:
        print("MISMATCH", label, diff)
    return 1 if bad else 0


# ------------------------------------------------------------------ main

def init(g):
    global GLZREF
    GLZREF = g


def summarise(results):
    acc = Counter()
    rej = Counter()
    bad = []
    slow = []
    for label, kind, code, ref, mismatch, _ in results:
        if kind == "ok":
            acc[ref] += 1
            if mismatch:
                bad.append((label, ref))
            elif ref == "ref-timeout":
                slow.append(label)
        else:
            rej[(code, ref)] += 1
    total = len(results)
    print(f"{total} tests: {sum(acc.values())} accepted by the spec decoder, "
          f"{sum(rej.values())} rejected; {len(bad)} mismatches")
    print("accepted:", dict(acc))
    print("rejected, by code and reference result:")
    for (code, ref), v in sorted(rej.items()):
        print(f"  {code:20} {ref:8} {v}")
    for label, ref in bad[:50]:
        print("MISMATCH", label, ref)
    for label in slow[:50]:
        print("REF-TIMEOUT", label)
    return 1 if bad else 0


def main():
    a = sys.argv[1:]
    jobs = os.cpu_count()
    if "--jobs" in a:
        i = a.index("--jobs"); jobs = int(a[i + 1]); del a[i:i + 2]
    seed = 1
    record = None
    if "--record" in a:
        i = a.index("--record"); record = a[i + 1]; del a[i:i + 2]
    if "--seed" in a:
        i = a.index("--seed"); seed = int(a[i + 1]); del a[i:i + 2]
    if a and a[0] == "codes":
        sys.exit(codes_main(a, jobs, seed))
    if len(a) < 3 or a[0] not in ("probes", "fuzz"):
        sys.exit(__doc__)
    glzref, corpus = os.path.abspath(a[1]), a[2]
    sessions = load(corpus)
    if a[0] == "probes":
        tests = probes(sessions)
    else:
        tests = list(fuzz_tests(sessions, int(a[3]), seed))
    with multiprocessing.Pool(jobs, initializer=init, initargs=(glzref,)) as pool:
        results = pool.map(run_test, tests, chunksize=64)
    if record:
        with open(record, "w") as f:
            for label, kind, code, ref, _, (iid, h) in results:
                f.write(json.dumps({"label": label, "spec": kind, "code": code, "ref": ref,
                                    "id": iid, "h": h}) + "\n")
    sys.exit(summarise(results))


if __name__ == "__main__":
    main()
