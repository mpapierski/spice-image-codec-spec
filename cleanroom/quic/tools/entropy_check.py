#!/usr/bin/env python3
"""Check the container and entropy layers of QUIC streams against the spec.

    entropy_check.py <corpus-dir> <trace-dir>      check every case in the manifest
    entropy_check.py --tables                      print the Annex B tables

Implements sections 1-3 of spec/quic-decoder-spec.md and nothing else: the bit
reader (1.2), header and trailer rules (2), codeword decoding (3.3) and run
decoding (3.5). It cannot decode pixels, because the model is not implemented
here. Instead it replays the reference decoder's trace: for each unit it takes
the rank k (or the coding state) from the trace, decodes at the current bit
position as the spec says, and checks that the position, the decoded value, the
length and the run index all agree. It also checks that the units tile the
payload with no gaps and that the trailer has the length 2.5 predicts.

Written from the specification; contains no spice-common code.
"""
import json
import pathlib
import sys
from collections import Counter

L = 26
J = [0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3,
     4, 4, 5, 5, 6, 6, 7, 7, 8, 9, 10, 11, 12, 13, 14, 15]
MAGIC = 0x43495551
TYPES = {1: ("GRAY", 8), 2: ("RGB16", 5), 3: ("RGB24", 8), 4: ("RGB32", 8), 5: ("RGBA", 8)}


def ceil_log2(x):
    return (x - 1).bit_length()


def family(b, k):
    """Section 3.2: escape prefix length P, plain-codeword count N, suffix length S."""
    p = min(L - b, (1 << (b - k)) - 1)
    n = p << k
    s = ceil_log2((1 << b) - n)
    return p, n, s


class Error(Exception):
    pass


class Reader:
    """Section 1.2 bit reader over whole little-endian 32-bit words (1.3)."""

    def __init__(self, data):
        self.nwords = len(data) // 4
        words = [int.from_bytes(data[4 * i:4 * i + 4], "little") for i in range(self.nwords)]
        self.bits = "".join(f"{w:032b}" for w in words)
        self.pos = 0

    def peek(self, n):
        if self.pos + n > len(self.bits):
            raise Error("truncated")
        return int(self.bits[self.pos:self.pos + n] or "0", 2)

    def read(self, n):
        v = self.peek(n)
        self.pos += n
        return v


def decode_symbol(rd, b, k):
    """Section 3.3."""
    p, n, s = family(b, k)
    z = 0
    while z < p and rd.peek(1) == 0:
        rd.pos += 1
        z += 1
    if z < p:
        rd.read(1)
        return (z << k) + rd.read(k)
    v = n + rd.read(s)
    if v >= 1 << b:
        raise Error("invalid escape value")
    return v


def decode_run(rd, st, stats=None):
    """Section 3.5, without the segment limit (the trace gives no segment bounds)."""
    n = 0
    while rd.read(1) == 1:
        n += 1 << J[st["r"]]
        if st["r"] < 31:
            st["r"] += 1
        elif stats is not None:
            stats["blocks_at_index_31"] += 1
    if J[st["r"]] > 0:
        n += rd.read(J[st["r"]])
    if st["r"] > 0:
        st["r"] -= 1
    return n


def parse_header(rd):
    """Section 2.1-2.3."""
    if rd.nwords < 5:
        raise Error("short header")
    magic, version, typ, w, h = (rd.read(32) for _ in range(5))
    if magic != MAGIC or version != 0 or typ not in TYPES:
        raise Error("bad header")
    w = w - (1 << 32) if w >= 1 << 31 else w
    h = h - (1 << 32) if h >= 1 << 31 else h
    if w <= 0 or h <= 0 or w * h > (1 << 29) - 1:
        raise Error("bad size")
    return typ, w, h


def check_case(stream, trace_lines, stats):
    rd = Reader(stream)
    typ, w, h = parse_header(rd)
    b = TYPES[typ][1]
    states = {}
    end = None
    for line in trace_lines:
        f = line.split()
        if f[0] == "E":
            end = int(f[1])
            break
        if f[0] == "U":
            continue  # model updates are checked by quic_decode.py, not here
        pos = int(f[1])
        if pos != rd.pos:
            raise Error(f"gap: unit at {pos}, reader at {rd.pos}")
        if f[0] == "G":
            tb, k, sym, ln = (int(x) for x in f[2:6])
            if tb != b or not 0 <= k < b:
                raise Error(f"bad rank or depth at {pos}")
            got = decode_symbol(rd, b, k)
            if got != sym or rd.pos - pos != ln:
                raise Error(f"symbol at {pos}: spec {got}/{rd.pos - pos} ref {sym}/{ln}")
            p, n, _ = family(b, k)
            stats["codewords", b, k, "escape" if got >= n else "plain"] += 1
        elif f[0] == "R":
            sid, r0, run, ln = f[2], int(f[3]), int(f[4]), int(f[5])
            st = states.setdefault(sid, {"r": 0})
            if st["r"] != r0:
                raise Error(f"run index at {pos}: spec {st['r']} ref {r0}")
            got = decode_run(rd, st, stats)
            if got != run or rd.pos - pos != ln:
                raise Error(f"run at {pos}: spec {got}/{rd.pos - pos} ref {run}/{ln}")
            stats["runs", sid] += 1
            stats["highest_r"] = max(stats["highest_r"], r0)
            stats["zero_runs"] += got == 0
            stats["max_run"] = max(stats["max_run"], got)
        else:
            raise Error(f"unknown trace record {f[0]}")
    if end is None or end != rd.pos:
        raise Error("trace end does not match reader position")
    # Section 2.5: pad to a word boundary, then exactly one trailer word.
    expect_words = -(-end // 32) + 1
    if rd.nwords != expect_words:
        raise Error(f"stream has {rd.nwords} words, 2.5 predicts {expect_words}")
    if "1" in rd.bits[end:]:
        stats["nonzero_trailer"] += 1
    return typ, w, h


def print_tables():
    for b in (8, 5):
        print(f"\nb = {b}\n")
        print("| k | P_k | N_k | S_k | plain lengths | escape length | escape values |")
        print("|---|---|---|---|---|---|---|")
        for k in range(b):
            p, n, s = family(b, k)
            top = n + (1 << s) - 1
            note = f"{n}..{(1 << b) - 1}" + (f" (suffix up to {top} invalid)" if top >= 1 << b else "")
            print(f"| {k} | {p} | {n} | {s} | {k + 1}..{p + k} | {p + s} | {note} |")


def main():
    if sys.argv[1:] == ["--tables"]:
        print_tables()
        return
    corpus, traces = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
    manifest = json.loads((corpus / "manifest.json").read_text())
    stats = Counter()
    failures = 0
    for case in manifest["cases"]:
        name = case["name"]
        stream = (corpus / f"{name}.quic").read_bytes()
        lines = (traces / f"{name}.trace").read_text().splitlines()
        try:
            typ, w, h = check_case(stream, lines, stats)
            if (TYPES[typ][0].lower(), w, h) != (case["type"], case["width"], case["height"]):
                raise Error("header does not match manifest")
        except Error as e:
            failures += 1
            print(f"FAIL {name}: {e}")
        stats["cases"] += 1
    print(f"{stats['cases'] - failures}/{stats['cases']} cases pass")
    for b in (8, 5):
        row = []
        for k in range(b):
            row.append(f"k{k}:{stats['codewords', b, k, 'plain']}/{stats['codewords', b, k, 'escape']}")
        print(f"b={b} plain/escape per rank: " + " ".join(row))
    print("runs per state:", {k[1]: v for k, v in stats.items() if isinstance(k, tuple) and k[0] == "runs"})
    print(f"zero-length runs {stats['zero_runs']}, longest run {stats['max_run']}, "
          f"highest run index seen {stats['highest_r']}, "
          f"blocks coded at index 31 {stats['blocks_at_index_31']}, "
          f"streams with non-zero trailer bits {stats['nonzero_trailer']}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
