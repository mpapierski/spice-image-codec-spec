"""Extract the 256-entry table from a pinned source file and write it as T.txt (one decimal per line).

Usage: python3 -I extract_table.py <tabrand.c or quic.c> [out=T.txt]

The file must be one of the pinned copies below; anything else is refused, so every result in
this folder is tied to a known file. All of them hold the same 256 values.
"""
import hashlib
import re
import sys

PINNED = {
    # SFALIC v04 tabrand.c, GitHub mirror bigfug/fugio-sfalic c1d6942 (LF line ends)
    "60c13db5cc6f5c5e1ac7e87272686e29f2a527ef2bcb44d4c8fd7c56355fadce": "SFALIC 04 tabrand.c (mirror)",
    # SFALIC v04 tabrand.c from sfalic-04-src.zip on the author's site (CRLF line ends)
    "c0096936596a05d79c6ee1f550ead86c4f94cf9851f417866640447d6fe76c0d": "SFALIC 04 tabrand.c (upstream)",
    # SFALIC v03 tabrand.c from sfalic-03-src.zip on the author's site
    "5c165a0f12bd459b788a78dd9a51e70d7d47b794f67b2d7e7102bf209c227d03": "SFALIC 03 tabrand.c (upstream)",
    # spice-common common/quic.c at 242a9d5148380758d613139873ab69d8a238166e
    "61b90583d40e02f2ab292fbcadebf29f4f4798aff5c284c3dc6cced26c2a23a6": "spice-common quic.c",
}


def main():
    path = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else "T.txt"
    data = open(path, "rb").read()
    digest = hashlib.sha256(data).hexdigest()
    name = PINNED.get(digest)
    if name is None:
        sys.exit(f"refused: {path} has SHA-256 {digest}, which is not pinned")
    text = data.decode("latin-1")
    start = text.index("{", text.index("tabrand_chaos") if "tabrand_chaos" in text else text.index("TABRAND_CHAOS"))
    values = [int(v, 16) for v in re.findall(r"0x([0-9a-fA-F]{8})", text[start:text.index("}", start)])]
    if len(values) != 256:
        sys.exit(f"expected 256 values, found {len(values)}")
    with open(out, "w") as handle:
        handle.write("\n".join(str(v) for v in values) + "\n")
    print(f"{name}: 256 values written to {out}")


if __name__ == "__main__":
    main()
