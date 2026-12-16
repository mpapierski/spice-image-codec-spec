#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Check the clean-room packages against their own SHA256SUMS.

    python3 -I tools/check_packages.py [<package> ...]

<package> is a folder name under cleanroom/ (quic, lz, glz, encoders); with none, all four.

A package's SHA256SUMS lists every file its implementer was given, by SHA-256, the specification
drafts included. The repository keeps no copy of a draft in a package: the current drafts are in
spec/, and every draft is a release, listed in README.md under "Specification drafts". A package
names a draft as spec/<name> (the frozen decoder packages, which once held copies) or as
../../spec/<name> (the repository's own spec/, read from the package). A listed draft passes if
the file it names has its hash, or if its hash is that of a draft in that table or of a current
draft in spec/. Every other listed file must be in the package with its listed hash.

Exit status 0 if every package passes, 1 otherwise.
"""
import hashlib
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKAGES = ["quic", "lz", "glz", "encoders"]
DRAFT_ROW = re.compile(r"^\|\s*`((?:quic|lz|glz)-draft-[0-9]+\.[0-9]+)`\s*\|\s*`([0-9a-f]{64})`")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def known_drafts():
    """SHA-256 -> name, for every draft in README.md's table and every current draft in spec/."""
    drafts = {}
    with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
        for line in f:
            m = DRAFT_ROW.match(line)
            if m:
                drafts[m.group(2)] = m.group(1)
    for name in sorted(os.listdir(os.path.join(ROOT, "spec"))):
        if name.endswith("-decoder-spec.md"):
            drafts.setdefault(sha256(os.path.join(ROOT, "spec", name)), f"spec/{name}")
    return drafts


def check(package, drafts):
    folder = os.path.join(ROOT, "cleanroom", package)
    held = by_draft = 0
    failures = []
    with open(os.path.join(folder, "SHA256SUMS"), encoding="utf-8") as f:
        for line in f:
            digest, rel = line.rstrip("\n").split("  ", 1)
            path = os.path.join(folder, rel)
            draft = rel.startswith(("spec/", "../../spec/"))
            if os.path.isfile(path) and sha256(path) == digest:
                held += 1
            elif draft and digest in drafts:
                by_draft += 1
            elif draft:
                failures.append(f"{rel}: {digest[:16]}… is no known draft")
            elif os.path.isfile(path):
                failures.append(f"{rel}: SHA-256 differs from the list")
            else:
                failures.append(f"{rel}: missing")
    for msg in failures:
        print(f"cleanroom/{package}: {msg}")
    state = "FAIL" if failures else "ok"
    print(f"cleanroom/{package}: {state}: {held} files match, {by_draft} specification drafts "
          f"matched by release")
    return not failures


def main(argv):
    names = argv or PACKAGES
    unknown = [n for n in names if n not in PACKAGES]
    if unknown:
        sys.stderr.write(__doc__)
        return 2
    drafts = known_drafts()
    results = [check(n, drafts) for n in names]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
