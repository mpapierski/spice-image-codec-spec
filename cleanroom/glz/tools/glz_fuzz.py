#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Checks a GLZ decoder under test against the corpus and the reference (GLZ spec §8).

Clean-room package version: the decoder under test is a command that follows the command-line
contract of spec §8.4; this tool contains no decoder.

Usage:
  python3 -B -I tools/glz_fuzz.py check <corpus-dir> --decoder "<cmd>" [--jobs N]
  python3 -B -I tools/glz_fuzz.py probes <glzref> <corpus-dir> --decoder "<cmd>" [--jobs N]
                                         [--save DIR] [--record FILE]
  python3 -B -I tools/glz_fuzz.py fuzz <glzref> <corpus-dir> <iterations> --decoder "<cmd>"
                                       [--seed S] [--jobs N] [--save DIR] [--record FILE]

The decoder is run as `<cmd> decode <list> <out-dir>` (spec §8.4), from a temporary directory:
the list names the streams relative to it. Arguments of <cmd> that name an existing file or
directory are made absolute first.

check: decodes every case of the corpus in its arrival order and compares every output that
manifest.json lists (spec §8.1) with its SHA-256, and every image's id with the manifest. An
image with several outputs is decoded once for each, in separate runs of the session. Prints
PASS if every output matches.

probes, fuzz: the tests of spec §8.3, generated as the specification's side generates them (the
same labels for the same seed). A test is a corpus session of RGB types cut after some image in
its arrival order, with the last stream edited, or the session itself edited. The decoder and
the reference (`glzref decode`) decode the session in that order; only the last stream's
result is compared:

- the decoder accepts it: the reference must decode it to the same output, or the test is a
  MISMATCH. The decoder is asked for RGBA output if the stream's type field says RGBA, and for
  RGB32 if it says RGB16, RGB24 or RGB32; for any other type field the output is not compared
  ("not-compared"). A reference that has not finished after REF_TIMEOUT seconds is not compared
  ("ref-timeout", spec §7.2);
- the decoder rejects it: the test is counted by the decoder's reason code, with what the
  reference did: "same" (accepted, no warning), "warned" (accepted with a GLib warning),
  "timeout" (not finished) or "failed" (no output, or the process ended);
- the decoder fails: no status line for a stream, a status line twice, an `error` line, an exit
  status other than 0, or no exit within DUT_TIMEOUT seconds. The test is a FAILURE.

Streams whose header asks for more than 2^25 pixels are not given to the reference ("skipped").
--save DIR writes each MISMATCH and FAILURE test to DIR/<label>/: its streams (<k>.glz, in
order), the list given to the decoder, and result.json (both sides' results).
--record FILE writes one JSON line a test: its label, the decoder's result (kind and code) and
the reference's result.
Exit status: 0 (and PASS) if there is no mismatch and no failure, 1 otherwise.
"""
import hashlib
import json
import multiprocessing
import os
import random
import re
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
from collections import Counter

RGB = {6, 7, 8, 9}
MAX_REF_PIXELS = 1 << 25
REF_TIMEOUT = 5
DUT_TIMEOUT = 120
GLZREF = None
DECODER = None
SAVE = None


# ------------------------------------------------------------------ the decoder under test

def absolute_cmd(cmd):
    return [os.path.abspath(a) if os.path.exists(a) else a for a in shlex.split(cmd)]


def run_dut(td, lines):
    """Runs the decoder on a list in td; returns ({k: fields}, problem or None)."""
    with open(os.path.join(td, "list"), "w") as f:
        f.write("".join(ln + "\n" for ln in lines))
    out = os.path.join(td, "out")
    os.makedirs(out, exist_ok=True)
    try:
        r = subprocess.run(DECODER + ["decode", "list", "out"], cwd=td, capture_output=True,
                           timeout=DUT_TIMEOUT)
    except subprocess.TimeoutExpired:
        return {}, f"no exit within {DUT_TIMEOUT} s"
    status = {}
    for line in r.stdout.decode(errors="replace").splitlines():
        f = line.split()
        if not f or not f[0].isdigit():
            continue
        k = int(f[0])
        if k in status:
            return status, f"two status lines for stream {k}"
        status[k] = f[1:]
    if r.returncode != 0:
        err = r.stderr.decode(errors="replace").strip().splitlines()
        return status, f"exit status {r.returncode}" + (f": {err[-1]}" if err else "")
    for k in range(len(lines)):
        if k not in status or not status[k]:
            return status, f"no status line for stream {k}"
        if status[k][0] == "error":
            return status, f"stream {k}: " + " ".join(status[k])
        if status[k][0] not in ("ok", "reject"):
            return status, f"stream {k}: unknown status {status[k][0]}"
    return status, None


def out_type(d):
    t = d[8] & 0x0F if len(d) > 8 else None
    return 9 if t == 9 else 8 if t in (6, 7, 8) else None


def dut_run(streams, td):
    """Decodes a session with the decoder; returns the last stream's result:
    ("ok", output), ("ok-other", None), ("reject", code) or ("failure", detail)."""
    lines = []
    for k, d in enumerate(streams):
        with open(os.path.join(td, f"{k}.glz"), "wb") as f:
            f.write(d)
        lines.append(f"{k}.glz")
    t = out_type(streams[-1])
    if t is not None:
        lines[-1] += f" {t}"
    status, problem = run_dut(td, lines)
    if problem:
        return "failure", problem
    last = len(streams) - 1
    f = status[last]
    if f[0] == "reject":
        return "reject", f[1] if len(f) > 1 else "?"
    if t is None:
        return "ok-other", None
    p = os.path.join(td, "out", f"{last}.raw")
    if not os.path.exists(p):
        return "failure", f"stream {last}: ok but no {last}.raw"
    return "ok", open(p, "rb").read()


# ------------------------------------------------------------------ the reference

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


def save(label, streams, result, td):
    if not SAVE:
        return
    d = os.path.join(SAVE, re.sub(r"[^A-Za-z0-9_.@=-]", "_", label))
    os.makedirs(d, exist_ok=True)
    for k, s in enumerate(streams):
        with open(os.path.join(d, f"{k}.glz"), "wb") as f:
            f.write(s)
    if os.path.exists(os.path.join(td, "list")):
        shutil.copyfile(os.path.join(td, "list"), os.path.join(d, "list"))
    with open(os.path.join(d, "result.json"), "w") as f:
        json.dump(dict(result, label=label), f, indent=1)


def run_test(test):
    label, streams = test
    with tempfile.TemporaryDirectory() as td:
        kind, val = dut_run(streams, td)
        if kind == "failure":
            save(label, streams, {"decoder": "failure", "detail": val}, td)
            return label, "failure", val, "-", True
        code = val if kind == "reject" else "ok"
        if too_big(streams[-1]):
            return label, "reject" if kind == "reject" else "ok", code, "skipped", False
        if kind == "ok-other":
            return label, "ok", "ok", "not-compared", False
        rk, rdata = ref_run(streams)
        if kind == "ok":
            if rk == "timeout":
                return label, "ok", "ok", "ref-timeout", False
            same = rk in ("same", "warned") and rdata == val
            if not same:
                save(label, streams, {"decoder": "ok", "reference": rk,
                                      "reference_has_output": rdata is not None}, td)
            return label, "ok", "ok", ("match" if same else "MISMATCH:" + rk), not same
        return label, "reject", val, rk, False


# ------------------------------------------------------------------ check: the corpus

def check_case(job):
    corpus, case, r = job
    imgs, order = case["images"], case["order"]
    bad, checked = [], []
    with tempfile.TemporaryDirectory() as td:
        lines, want = [], []
        for j, k in enumerate(order):
            im = imgs[k]
            shutil.copyfile(os.path.join(corpus, im["stream"]), os.path.join(td, f"{j}.glz"))
            names = list(im["outputs"])
            name = names[min(r, len(names) - 1)] if names else None
            line = f"{j}.glz"
            if name:
                line += f" {name}"
                if im["palette"]:
                    shutil.copyfile(os.path.join(corpus, im["palette"]), os.path.join(td, f"{j}.pal"))
                    line += f" {j}.pal"
            lines.append(line)
            want.append((k, name, r < len(names)))
        status, problem = run_dut(td, lines)
        if problem:
            return [f"{case['name']} (run {r}): {problem}"], []
        for j, (k, name, new) in enumerate(want):
            im = imgs[k]
            f = status[j]
            if f[0] != "ok":
                bad.append(f"{case['name']}/{k}: {' '.join(f)}")
                continue
            if len(f) < 2 or f[1] != str(im["id"]):
                bad.append(f"{case['name']}/{k}: id {f[1] if len(f) > 1 else '?'}, manifest {im['id']}")
            if name is None or not new:
                continue
            p = os.path.join(td, "out", f"{j}.raw")
            got = hashlib.sha256(open(p, "rb").read()).hexdigest() if os.path.exists(p) else None
            checked.append((case["name"], k, name))
            if got != im["outputs"][name]:
                bad.append(f"{case['name']}/{k}: output {name} " + ("missing" if got is None else "differs"))
    return bad, checked


def check(corpus, jobs):
    m = json.load(open(os.path.join(corpus, "manifest.json")))
    work = []
    for case in m["cases"]:
        rounds = max([len(im["outputs"]) for im in case["images"]] + [1])
        work += [(corpus, case, r) for r in range(rounds)]
    with multiprocessing.Pool(jobs, initializer=init, initargs=(None, DECODER, None)) as pool:
        results = pool.map(check_case, work, chunksize=4)
    bad = [b for bb, _ in results for b in bb]
    checked = {c for _, cc in results for c in cc}
    images = sum(len(c["images"]) for c in m["cases"])
    for b in bad[:100]:
        print("FAIL", b)
    print(f"{len(m['cases'])} cases, {images} images, {len(checked)} outputs checked: "
          f"{'PASS' if not bad else f'{len(bad)} failures'}")
    return 1 if bad else 0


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



# ------------------------------------------------------------------ main

def init(g, decoder, save_dir):
    global GLZREF, DECODER, SAVE
    GLZREF, DECODER, SAVE = g, decoder, save_dir


def summarise(results):
    acc = Counter()
    rej = Counter()
    bad = []
    slow = []
    for label, kind, code, ref, flagged in results:
        if kind == "failure":
            bad.append((label, "FAILURE " + code))
        elif kind == "ok":
            acc[ref] += 1
            if flagged:
                bad.append((label, ref))
            elif ref == "ref-timeout":
                slow.append(label)
        else:
            rej[(code, ref)] += 1
    total = len(results)
    fails = sum(1 for r in results if r[1] == "failure")
    print(f"{total} tests: {sum(acc.values())} accepted by the decoder, "
          f"{sum(rej.values())} rejected, {fails} failures; "
          f"{len(bad) - fails} mismatches")
    print("accepted:", dict(acc))
    print("rejected, by code and reference result:")
    for (code, ref), v in sorted(rej.items()):
        print(f"  {code:20} {ref:8} {v}")
    for label, what in bad[:50]:
        print("MISMATCH" if not what.startswith("FAILURE") else "FAILURE", label,
              what.removeprefix("FAILURE "))
    for label in slow[:20]:
        print("REF-TIMEOUT", label)
    print("PASS" if not bad else "FAIL")
    return 1 if bad else 0


def take(a, opt, default=None):
    if opt in a:
        i = a.index(opt)
        v = a[i + 1]
        del a[i:i + 2]
        return v
    return default


def main():
    a = sys.argv[1:]
    jobs = int(take(a, "--jobs", os.cpu_count()))
    seed = int(take(a, "--seed", 1))
    record = take(a, "--record")
    save_dir = take(a, "--save")
    decoder = take(a, "--decoder")
    if decoder is None or not a or a[0] not in ("check", "probes", "fuzz"):
        sys.exit(__doc__)
    global DECODER
    DECODER = absolute_cmd(decoder)
    if a[0] == "check":
        if len(a) != 2:
            sys.exit(__doc__)
        sys.exit(check(a[1], jobs))
    if len(a) < 3 or (a[0] == "fuzz" and len(a) < 4):
        sys.exit(__doc__)
    glzref, corpus = os.path.abspath(a[1]), a[2]
    if save_dir:
        save_dir = os.path.abspath(save_dir)
        os.makedirs(save_dir, exist_ok=True)
    sessions = load(corpus)
    if a[0] == "probes":
        tests = probes(sessions)
    else:
        tests = list(fuzz_tests(sessions, int(a[3]), seed))
    with multiprocessing.Pool(jobs, initializer=init, initargs=(glzref, DECODER, save_dir)) as pool:
        results = pool.map(run_test, tests, chunksize=64)
    if record:
        with open(record, "w") as f:
            for label, kind, code, ref, _ in results:
                f.write(json.dumps({"label": label, "decoder": kind, "code": code, "ref": ref})
                        + "\n")
    sys.exit(summarise(results))


if __name__ == "__main__":
    main()
