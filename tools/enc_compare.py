#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Compare the streams an encoder wrote for a corpus with the reference encoder's streams.

    python3 -I tools/enc_compare.py <format> <kept-dir> <corpus-dir>

<format> is quic, lz or glz. <kept-dir> holds the streams the encoder wrote, named as in the
corpus, as `cleanroom/encoders/tools/enc_check.py --keep <kept-dir>` writes them; <corpus-dir> is
corpus/<format>, whose streams the reference encoder wrote.

Informative only: a stream is right when it decodes to its input, which enc_check.py checks. Byte
identity and size say how close the encoder's choices are to the reference encoder's, where the
format leaves a choice. Prints one summary line, and the cases where the encoder wrote more
bytes than the reference, largest difference first.
"""
import os
import sys

EXTENSIONS = {"quic": ".quic", "lz": ".lz", "glz": ".glz"}


def main(argv):
    if len(argv) != 3 or argv[0] not in EXTENSIONS:
        sys.stderr.write(__doc__)
        return 2
    fmt, kept, corpus = argv
    ext = EXTENSIONS[fmt]
    count = same = missing = 0
    total = total_ref = 0
    larger = []
    smaller = 0
    for root, _, files in os.walk(kept):
        for name in sorted(files):
            if not name.endswith(ext):
                continue
            path = os.path.join(root, name)
            rel = os.path.relpath(path, kept)
            ref_path = os.path.join(corpus, rel)
            if not os.path.isfile(ref_path):
                missing += 1
                continue
            with open(path, "rb") as f:
                ours = f.read()
            with open(ref_path, "rb") as f:
                ref = f.read()
            count += 1
            same += ours == ref
            total += len(ours)
            total_ref += len(ref)
            if len(ours) > len(ref):
                larger.append((len(ours) - len(ref), rel, len(ours), len(ref)))
            elif len(ours) < len(ref):
                smaller += 1
    if count == 0:
        print(f"{fmt}: no streams in {kept} have a counterpart in {corpus}")
        return 1
    print(f"{fmt}: {count} streams, {same} byte-identical to the reference encoder's; "
          f"{total} bytes against {total_ref} ({100 * total / total_ref:.1f} %); "
          f"{smaller} smaller, {len(larger)} larger"
          + (f"; {missing} without a reference stream" if missing else ""))
    for diff, rel, ours, ref in sorted(larger, reverse=True)[:10]:
        print(f"  larger: {rel}: {ours} bytes against {ref} (+{diff})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
