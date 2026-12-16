#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Check an encoder under test against the corpus (README.md, "Checking the encoders").

For every case of the corpus it runs the encoder on the case's input, through the contract of
README.md, "The encoders". It then decodes what the encoder wrote with this package's decoder of
that format and with the reference driver, and compares each output with the SHA-256 the
manifest gives for that output of the case. It contains no encoder and no decoder: both run as
commands.

    enc_check.py {quic,lz,glz} --encoder CMD [--decoder CMD] [--reference PATH|none]
                 [--corpus DIR] [--cases REGEX] [--jobs N] [--timeout S]
                 [--save DIR] [--keep DIR]

It prints a summary and PASS or FAIL, and exits 0 or 1.
"""

import argparse
import concurrent.futures
import hashlib
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading

PACKAGE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DECODERS = {
    "quic": ["python3", "-B", "-I", os.path.join(PACKAGE, "decoders", "quic-py", "quicdec.py"), "decode"],
    "lz": ["python3", "-B", "-I", os.path.join(PACKAGE, "decoders", "lz-py", "lzdec.py")],
    "glz": ["python3", "-B", "-I", os.path.join(PACKAGE, "decoders", "glz-py", "glzdec.py")],
}


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def tail(text, lines=3):
    t = [ln for ln in text.strip().splitlines() if ln.strip()]
    return " | ".join(t[-lines:]) if t else ""


def command(text):
    """Split a command; make each argument that names an existing file absolute, since the
    commands run from a temporary directory."""
    out = []
    for arg in shlex.split(text):
        out.append(os.path.abspath(arg) if os.path.isfile(arg) else arg)
    return out


def default_reference(fmt):
    system, machine = platform.system(), platform.machine()
    if system == "Darwin":
        name = f"{fmt}ref"
    elif system == "Linux" and machine in ("x86_64", "AMD64"):
        name = f"{fmt}ref-linux-x86_64"
    else:
        return None
    path = os.path.join(PACKAGE, "bin", name)
    return path if os.path.isfile(path) else None


def run(cmd, cwd, timeout):
    """Run a command; return (status, stdout, stderr). status is the exit status, or
    'timeout' or 'cannot-start'."""
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return "timeout", "", ""
    except OSError as e:
        return "cannot-start", "", str(e)
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


class Result:
    def __init__(self, name):
        self.name = name
        self.failures = []          # strings; any failure fails the case
        self.warnings = []          # strings; reported, do not fail the case
        self.decoder = [0, 0]       # outputs matching, outputs checked
        self.reference = [0, 0]     # outputs matching, outputs checked
        self.not_compared = 0       # outputs the reference is not compared on (manifest)
        self.stream_bytes = 0
        self.input_bytes = 0
        self.workdir = None
        self.streams = []           # (path of the stream, name under --keep)

    def fail(self, text):
        self.failures.append(text)

    def output(self, which, ok, label, detail=""):
        counter = self.decoder if which == "decoder" else self.reference
        counter[1] += 1
        if ok:
            counter[0] += 1
        else:
            self.fail(f"{which} {label}: {detail}".rstrip(": "))


def check_output(res, which, label, status, out, stderr, want):
    if status != 0:
        res.output(which, False, label, f"exit {status} {tail(stderr)}")
    elif not os.path.isfile(out):
        res.output(which, False, label, "exit 0 but no output written")
    else:
        got = sha256(out)
        res.output(which, got == want, label, "" if got == want else "output differs from the manifest")


# --- QUIC ------------------------------------------------------------------------------------

def quic_case(case, ctx):
    res = Result(case["name"])
    td = res.workdir = tempfile.mkdtemp(prefix="quic-", dir=ctx.tmp)
    raw = os.path.join(ctx.corpus, case["name"] + ".raw")
    res.input_bytes = os.path.getsize(raw)
    stream = os.path.join(td, case["name"] + ".quic")
    status, _, err = run(ctx.encoder + ["encode", case["type"], str(case["width"]), str(case["height"]),
                                        raw, stream], td, ctx.timeout)
    if status != 0 or not os.path.isfile(stream):
        res.fail(f"encoder: exit {status} {tail(err)}".rstrip())
        return res
    res.stream_bytes = os.path.getsize(stream)
    res.streams.append((stream, case["name"] + ".quic"))
    for as_type, want in sorted(case["decode_sha256"].items()):
        out = os.path.join(td, f"decoded-{as_type}.raw")
        status, _, err = run(ctx.decoder + [stream, out, as_type], td, ctx.timeout)
        check_output(res, "decoder", as_type, status, out, err, want)
        if ctx.reference:
            out = os.path.join(td, f"reference-{as_type}.raw")
            status, _, err = run([ctx.reference, "decode", stream, out, as_type], td, ctx.timeout)
            check_output(res, "reference", as_type, status, out, err, want)
    return res


# --- LZ --------------------------------------------------------------------------------------

def lz_case(case, ctx):
    res = Result(case["name"])
    td = res.workdir = tempfile.mkdtemp(prefix="lz-", dir=ctx.tmp)
    raw = os.path.join(ctx.corpus, case["name"] + ".raw")
    pal = os.path.join(ctx.corpus, case["name"] + ".pal")
    res.input_bytes = os.path.getsize(raw)
    stream = os.path.join(td, case["name"] + ".lz")
    status, _, err = run(ctx.encoder + ["encode", str(case["type"]), str(case["width"]), str(case["height"]),
                                        str(case["top_down"]), raw, stream], td, ctx.timeout)
    if status != 0 or not os.path.isfile(stream):
        res.fail(f"encoder: exit {status} {tail(err)}".rstrip())
        return res
    res.stream_bytes = os.path.getsize(stream)
    res.streams.append((stream, case["name"] + ".lz"))
    extra = [pal] if os.path.isfile(pal) else []
    for name, want in sorted(case["outputs"].items()):
        number = str(ctx.type_numbers[name])
        out = os.path.join(td, f"decoded-{name}.raw")
        status, _, err = run(ctx.decoder + ["decode", stream, out, number] + extra, td, ctx.timeout)
        check_output(res, "decoder", name, status, out, err, want)
        if ctx.reference:
            out = os.path.join(td, f"reference-{name}.raw")
            status, _, err = run([ctx.reference, "decode", stream, out, number] + extra, td, ctx.timeout)
            check_output(res, "reference", name, status, out, err, want)
    return res


# --- GLZ -------------------------------------------------------------------------------------

def link(src, dst):
    try:
        os.symlink(src, dst)
    except OSError:
        shutil.copyfile(src, dst)


def glz_case(case, ctx):
    res = Result(case["name"])
    td = res.workdir = tempfile.mkdtemp(prefix="glz-", dir=ctx.tmp)
    images = case["images"]
    lines = []
    for k, im in enumerate(images):
        raw = os.path.join(ctx.corpus, im["raw"])
        res.input_bytes += os.path.getsize(raw)
        link(raw, os.path.join(td, f"in-{k}.raw"))
        if im["palette"]:
            link(os.path.join(ctx.corpus, im["palette"]), os.path.join(td, f"palette-{k}.pal"))
        lines.append(f"{im['encoder']} {im['type']} {im['width']} {im['height']} {im['top_down']} in-{k}.raw")
    with open(os.path.join(td, "encode-list.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")
    os.mkdir(os.path.join(td, "streams"))
    status, _, err = run(ctx.encoder + ["encode", str(case["window"]), "encode-list.txt", "streams"], td,
                         ctx.timeout)
    if status != 0:
        res.fail(f"encoder: exit {status} {tail(err)}".rstrip())
        return res
    missing = [k for k in range(len(images)) if not os.path.isfile(os.path.join(td, "streams", f"{k}.glz"))]
    if missing:
        res.fail(f"encoder: exit 0 but no stream for line(s) {missing[:10]}")
        return res
    for k in range(len(images)):
        path = os.path.join(td, "streams", f"{k}.glz")
        res.stream_bytes += os.path.getsize(path)
        res.streams.append((path, os.path.join(case["name"], f"{k}.glz")))

    # The package's decoder, in coding order, once for each output type of the manifest: run v
    # decodes each image to its v-th output (in name order), or to its first if it has fewer.
    # Each output is counted once, in the run that first decodes it.
    names = [sorted(im["outputs"]) for im in images]
    for v in range(max(len(n) for n in names)):
        chosen = [n[v] if v < len(n) else n[0] for n in names]
        lines = []
        for k, im in enumerate(images):
            line = f"streams/{k}.glz {chosen[k]}"
            if im["palette"]:
                line += f" palette-{k}.pal"
            lines.append(line)
        list_name, out_dir = f"decode-list-{v}.txt", f"decoded-{v}"
        with open(os.path.join(td, list_name), "w") as f:
            f.write("\n".join(lines) + "\n")
        os.mkdir(os.path.join(td, out_dir))
        status, out, err = run(ctx.decoder + ["decode", list_name, out_dir], td, ctx.timeout)
        seen = {}
        for line in out.splitlines():
            f = line.split()
            if len(f) >= 2 and f[0].isdigit():
                seen.setdefault(int(f[0]), f[1:])
        for k, im in enumerate(images):
            if v >= len(names[k]):
                continue
            label = f"image {k} as {chosen[k]}"
            if status != 0:
                res.output("decoder", False, label, f"exit {status} {tail(err)}")
            elif k not in seen:
                res.output("decoder", False, label, "no status line")
            elif seen[k][0] != "ok":
                res.output("decoder", False, label, " ".join(seen[k]))
            else:
                check_output(res, "decoder", label, 0, os.path.join(td, out_dir, f"{k}.raw"), "",
                             im["outputs"][chosen[k]])

    # The reference driver, in coding order, where the manifest compares it.
    comparable = all(im["reference"].startswith("match") for im in images)
    if ctx.reference and not comparable:
        res.not_compared += len(images)
    elif ctx.reference:
        args = [ctx.reference, "decode", "reference"]
        for k, im in enumerate(images):
            args.append(f"streams/{k}.glz" + (f":palette-{k}.pal" if im["palette"] else ""))
        os.mkdir(os.path.join(td, "reference"))
        status, out, err = run(args, td, ctx.timeout)
        seen = {}
        for line in out.splitlines():
            f = line.split()
            if len(f) >= 2 and f[0].isdigit():
                seen.setdefault(int(f[0]), f[1:])
        for k, im in enumerate(images):
            label = f"image {k}"
            want = im["outputs"].get("RGBA" if im["type"] == 9 else "RGB32")
            if status != 0:
                res.output("reference", False, label, f"exit {status} {tail(err)}")
            elif k not in seen:
                res.output("reference", False, label, "no status line")
            else:
                if seen[k][0] == "critical":
                    res.warnings.append(f"reference {label}: logged {' '.join(seen[k][1:])}")
                check_output(res, "reference", label, 0, os.path.join(td, "reference", f"{k}.raw"), "", want)
    return res


# --- Driver ----------------------------------------------------------------------------------

CASES = {"quic": quic_case, "lz": lz_case, "glz": glz_case}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("format", choices=sorted(CASES))
    ap.add_argument("--encoder", required=True, help="the encoder under test, without its 'encode' argument")
    ap.add_argument("--decoder", help="the decoder to check with (default: this package's decoder of the format)")
    ap.add_argument("--reference", help="the reference driver (default: bin/ for this machine); 'none' to skip it")
    ap.add_argument("--corpus", help="the corpus folder (default: corpus/<format>)")
    ap.add_argument("--cases", help="only the cases whose name matches this regular expression")
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 1, help="cases run at once")
    ap.add_argument("--timeout", type=float, default=600, help="seconds allowed for one command")
    ap.add_argument("--save", help="write each failing case's files to SAVE/<case>/")
    ap.add_argument("--keep", help="write every stream the encoder wrote to KEEP/, named as in the corpus")
    a = ap.parse_args()

    ctx = argparse.Namespace()
    ctx.corpus = os.path.abspath(a.corpus or os.path.join(PACKAGE, "corpus", a.format))
    ctx.encoder = command(a.encoder)
    ctx.decoder = command(a.decoder) if a.decoder else DEFAULT_DECODERS[a.format]
    if a.reference == "none":
        ctx.reference = None
    elif a.reference:
        ctx.reference = os.path.abspath(a.reference)
    else:
        ctx.reference = default_reference(a.format)
        if ctx.reference is None:
            sys.exit(f"no reference driver for {platform.system()} {platform.machine()} in bin/: "
                     "pass --reference PATH or --reference none")
    ctx.timeout = a.timeout
    with open(os.path.join(ctx.corpus, "manifest.json")) as f:
        manifest = json.load(f)
    cases = manifest["cases"]
    if a.cases:
        cases = [c for c in cases if re.search(a.cases, c["name"])]
    if a.format == "lz":
        ctx.type_numbers = {c["type_name"]: c["type"] for c in manifest["cases"]}
        unknown = {n for c in cases for n in c["outputs"]} - set(ctx.type_numbers)
        if unknown:
            sys.exit(f"manifest output types with no number: {sorted(unknown)}")
    ctx.tmp = tempfile.mkdtemp(prefix="enc_check-")

    print(f"{a.format}: {len(cases)} cases from {ctx.corpus}")
    print(f"encoder:   {shlex.join(ctx.encoder)}")
    print(f"decoder:   {shlex.join(ctx.decoder)}")
    print(f"reference: {ctx.reference or 'not run'}", flush=True)

    results, lock = [], threading.Lock()
    done = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, a.jobs)) as pool:
        futures = [pool.submit(CASES[a.format], c, ctx) for c in cases]
        for fut in concurrent.futures.as_completed(futures):
            res = fut.result()
            with lock:
                results.append(res)
                done += 1
                for text in res.failures[:5]:
                    print(f"FAIL {res.name}: {text}", flush=True)
                if len(res.failures) > 5:
                    print(f"FAIL {res.name}: … and {len(res.failures) - 5} more", flush=True)
                for text in res.warnings[:3]:
                    print(f"warn {res.name}: {text}", flush=True)
                if done % 25 == 0 or done == len(cases):
                    print(f"  {done}/{len(cases)} cases", file=sys.stderr, flush=True)
            if a.keep:
                for path, name in res.streams:
                    dst = os.path.join(a.keep, name)
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    shutil.copyfile(path, dst)
            if a.save and res.failures:
                dst = os.path.join(a.save, res.name)
                shutil.rmtree(dst, ignore_errors=True)
                shutil.copytree(res.workdir, dst, symlinks=False)
                with open(os.path.join(dst, "result.json"), "w") as f:
                    json.dump({"case": res.name, "failures": res.failures, "warnings": res.warnings}, f, indent=1)
            shutil.rmtree(res.workdir, ignore_errors=True)
    shutil.rmtree(ctx.tmp, ignore_errors=True)

    failed = [r for r in results if r.failures]
    dec = [sum(r.decoder[i] for r in results) for i in (0, 1)]
    ref = [sum(r.reference[i] for r in results) for i in (0, 1)]
    not_compared = sum(r.not_compared for r in results)
    warnings = sum(len(r.warnings) for r in results)
    encoded = sum(1 for r in results if r.streams)
    stream_bytes = sum(r.stream_bytes for r in results)
    input_bytes = sum(r.input_bytes for r in results)
    print()
    print(f"cases:     {len(results)}, encoded {encoded}, failed {len(failed)}")
    print(f"decoder:   {dec[0]}/{dec[1]} outputs match the manifest")
    if ctx.reference:
        extra = f"; {not_compared} images not compared (manifest)" if a.format == "glz" else ""
        print(f"reference: {ref[0]}/{ref[1]} outputs match the manifest{extra}")
        if warnings:
            print(f"reference: {warnings} logged warnings (see 'warn' lines)")
    print(f"bytes:     {stream_bytes} written for {input_bytes} of input")
    ok = not failed and encoded == len(results) and len(results) > 0
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
