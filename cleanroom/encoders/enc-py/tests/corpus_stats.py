# SPDX-License-Identifier: MIT OR Apache-2.0
# Copyright (c) 2026 The enc-py authors
"""Count which means of coding the encoders use on the package's corpora.

    python3 -B -I tests/corpus_stats.py [quic|lz|glz ...] [--jobs N]

Encodes every corpus case with the encoders as libraries, parses each LZ and
GLZ stream with the test-only parsers of specparse.py (which also check that
it decodes to the input), takes the QUIC encoder's own counts, and prints the
totals. It also counts how many QUIC streams are byte-identical to the
reference encoder's, whose SHA-256 the manifest gives: an observation only,
since the reference's streams are not a target (package README).

A long run: on the Mac, run it only on the big machine (package README,
rule 7).
"""

import collections
import hashlib
import json
import multiprocessing
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402  (puts enc-py on the path)
import glzenc  # noqa: E402
import lzenc  # noqa: E402
import quicenc  # noqa: E402
import specparse  # noqa: E402

CORPUS = os.path.join(common.PACKAGE, "corpus")


def manifest(name):
    with open(os.path.join(CORPUS, name, "manifest.json")) as f:
        return json.load(f)["cases"]


def quic_case(case):
    raw = common.read(os.path.join(CORPUS, "quic", case["name"] + ".raw"))
    encoder = quicenc.QuicEncoder(case["type"], case["width"], case["height"], raw)
    stream = encoder.encode()
    stats = collections.Counter(encoder.stats)
    stats["cases"] = 1
    stats["bytes written"] = len(stream)
    if hashlib.sha256(stream).hexdigest() == case["quic_sha256"]:
        stats["streams identical to the reference encoder's"] = 1
    return stats


def merge(totals, stats):
    for key, value in stats.items():
        if key.startswith(("largest", "longest")):
            totals[key] = max(totals[key], value)
        else:
            totals[key] += value


def lz_case(case):
    raw = common.read(os.path.join(CORPUS, "lz", case["name"] + ".raw"))
    stream = lzenc.encode(case["type"], case["width"], case["height"], case["top_down"], raw)
    _, payloads, stats = specparse.parse_lz(stream)
    if specparse.units_to_raw(case["type"], payloads) != specparse.mask_raw(case["type"], raw):
        raise AssertionError("%s does not decode to its input" % case["name"])
    stats["cases"] = 1
    stats["bytes written"] = len(stream)
    return stats


def glz_case(case):
    images = []
    for entry in case["images"]:
        raw = common.read(os.path.join(CORPUS, "glz", entry["raw"]))
        images.append(glzenc.Image(entry["encoder"], entry["type"], entry["width"],
                                   entry["height"], entry["top_down"], raw))
    streams = glzenc.encode_session(case["window"], images)
    session = specparse.GlzSession()
    for image, stream in zip(images, streams):
        _, passes = session.decode(stream)
        if specparse.units_to_raw(image.type_value, passes) != specparse.mask_raw(image.type_value, image.raw):
            raise AssertionError("%s does not decode to its input" % case["name"])
    stats = session.stats
    stats["cases"] = 1
    stats["images"] = len(images)
    stats["bytes written"] = sum(len(s) for s in streams)
    return stats


def main(argv):
    jobs = os.cpu_count()
    formats = []
    args = list(argv)
    while args:
        arg = args.pop(0)
        if arg == "--jobs":
            jobs = int(args.pop(0))
        else:
            formats.append(arg)
    work = {"quic": quic_case, "lz": lz_case, "glz": glz_case}
    with multiprocessing.Pool(jobs) as pool:
        for name in formats or ["quic", "lz", "glz"]:
            totals = collections.Counter()
            for stats in pool.imap_unordered(work[name], manifest(name)):
                merge(totals, stats)
            print("== %s" % name)
            for key in sorted(totals):
                print("%-50s %d" % (key, totals[key]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
