#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
# Copyright (c) 2026 the glz-py contributors
"""Run hand-made sessions through the black-box reference driver and through glz-py, for the
observations recorded in SPEC-QUESTIONS.md. The reference is only run, never inspected.

    python3 -B -I glz-py/tests/observe_reference.py bin/glzref

Every session is of RGB32 images 4 x 1 whose pixels are literal runs, so a copy's output can be
told from the image it came from.
"""

import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import glzbuild as gb  # noqa: E402
import glzdec  # noqa: E402

WIDTH = 4


def pixels(seed):
    """4 distinct B, G, R units for image `seed`."""
    return b"".join(bytes([seed * 16 + i, 0x40 + seed, 0x80 + i]) for i in range(WIDTH))


def literal_image(image_id, head):
    return gb.stream(8, WIDTH, 1, gb.literal(pixels(image_id), 3), image_id=image_id, head=head)


def copy_image(image_id, head, distance):
    """An image that copies all 4 units of image id - distance (§3.5)."""
    return gb.stream(8, WIDTH, 1, gb.match(WIDTH, 3, 0, distance), image_id=image_id, head=head)


def rgb32(seed):
    unit = pixels(seed)
    return b"".join(unit[i:i + 3] + b"\0" for i in range(0, len(unit), 3))


def run_reference(glzref, streams):
    with tempfile.TemporaryDirectory() as tmp:
        paths = []
        for k, data in enumerate(streams):
            path = os.path.join(tmp, f"{k}.glz")
            with open(path, "wb") as handle:
                handle.write(data)
            paths.append(path)
        out = os.path.join(tmp, "out")
        os.mkdir(out)
        try:
            proc = subprocess.run([glzref, "decode", out] + paths, capture_output=True,
                                  text=True, timeout=10)
        except subprocess.TimeoutExpired:
            return ["timeout"], {}
        outputs = {}
        for k in range(len(streams)):
            path = os.path.join(out, f"{k}.raw")
            if os.path.exists(path):
                with open(path, "rb") as handle:
                    outputs[k] = handle.read()
        lines = proc.stdout.splitlines() + [f"exit {proc.returncode}"]
        return lines, outputs


def run_glzpy(streams):
    session = glzdec.Session()
    lines = []
    for k, data in enumerate(streams):
        lines += session.submit(data, glzdec.RGB32, tag=k)
    lines += session.finish()
    return lines


def describe(output, seeds):
    for seed in seeds:
        if output == rgb32(seed):
            return f"the pixels of image {seed}"
    return "other pixels" if output is not None else "no output"


SESSIONS = [
    ("SQ1-a in order: 0 (h 0), 1 (h 0), then 2 (h 2) copies from 0. R = 1 after image 1.",
     [literal_image(0, 0), literal_image(1, 0), copy_image(2, 2, 2)]),
    ("SQ1-b out of order: 1 (h 0), 2 (h 2), 0 (h 0): m jumps from -1 to 2; then 3 (h 3) "
     "copies from 0. R = 0 with m's new value only, 1 if every step counts.",
     [literal_image(1, 0), literal_image(2, 2), literal_image(0, 0), copy_image(3, 3, 3)]),
    ("SQ1-c the same ids in order: 0, 1 (h 0), 2 (h 2), then 3 (h 3) copies from 0. R = 1.",
     [literal_image(0, 0), literal_image(1, 0), literal_image(2, 2), copy_image(3, 3, 3)]),
    ("SQ1-d control: 0, 1, 2 with h = id, then 3 (h 3) copies from 0. R = 0.",
     [literal_image(0, 0), literal_image(1, 1), literal_image(2, 2), copy_image(3, 3, 3)]),
]


def main(argv):
    if len(argv) != 2:
        sys.stderr.write(__doc__)
        return 4
    glzref = argv[1]
    for title, streams in SESSIONS:
        print(f"== {title}")
        lines, outputs = run_reference(glzref, streams)
        last = len(streams) - 1
        print("  reference: " + " | ".join(lines))
        print(f"  reference, last stream: {describe(outputs.get(last), range(len(streams)))}")
        results = run_glzpy(streams)
        for result in results:
            if result.tag == last:
                what = (f"ok, {describe(result.output, range(len(streams)))}"
                        if result.status == "ok" else f"{result.status} {result.code} "
                        f"{result.offset}")
                print(f"  glz-py, last stream: {what}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
