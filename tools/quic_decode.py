#!/usr/bin/env python3
"""Decode QUIC streams exactly as spec/quic-decoder-spec.md describes, to check the spec.

    quic_decode.py decode <in.quic> <out.raw> [<as-type>] [--trace <file>] [--compat]
    quic_decode.py check <corpus-dir> <trace-dir> [--only <text>]
    quic_decode.py mutations <corpus-dir> <trace-dir> [--only <text>]

A checking tool written from sections 1-7 and Annex A of the specification.
It favours following the text closely over speed, and it is not the
clean-room deliverable.

decode     Decodes one stream into the raw layouts of spec 8.1, optionally
           writing a trace in the format of spec 8.2. An invalid stream is
           reported with its section 7.1 reason code and bit position.
           --compat emulates the reference decoder's two known divergences
           (spec 7.3) instead of rejecting.
check      Decodes every corpus case. Compares its trace with the reference
           decoder's trace line by line (codewords, run codes and model updates
           with their counters) and every output layout with the manifest.
           Prints coverage counts for the rules of sections 4-6.
mutations  Repeats the check once per deliberate deviation from the spec (see
           MUTATIONS) and reports how many corpus cases expose each one.

Written from the specification; contains no spice-common code.
"""
import hashlib
import json
import os
import pathlib
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

# Section 3.
L = 26
J = [0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3,
     4, 4, 5, 5, 6, 6, 7, 7, 8, 9, 10, 11, 12, 13, 14, 15]
# Section 2.
MAGIC = 0x43495551
TYPES = {1: ("gray", 8), 2: ("rgb16", 5), 3: ("rgb24", 8), 4: ("rgb32", 8), 5: ("rgba", 8)}
LAYOUTS = {"gray": ["gray"], "rgb16": ["rgb16", "rgb32"], "rgb24": ["rgb24", "rgb32"],
           "rgb32": ["rgb24", "rgb32"], "rgba": ["rgba"]}
# Annex A.
K = [2, 23, 19, 21, 7, 18, 40, 14, 12, 32, 47, 44, 36, 6, 18, 11,
     4, 19, 42, 29, 16, 63, 57, 51, 16, 3, 5, 14, 15, 30, 20, 9,
     36, 45, 3, 57, 61, 0, 8, 5, 41, 14, 43, 27, 43, 59, 31, 35,
     39, 60, 42, 38, 13, 54, 62, 1, 26, 3, 11, 61, 52, 34, 7, 48,
     4, 59, 22, 12, 22, 8, 50, 4, 10, 6, 44, 8, 11, 46, 31, 51,
     53, 17, 1, 43, 46, 60, 36, 54, 10, 27, 39, 44, 22, 41, 23, 2,
     44, 0, 40, 53, 40, 48, 16, 43, 32, 28, 33, 12, 20, 2, 56, 62,
     55, 58, 18, 20, 13, 55, 38, 29, 57, 19, 49, 33, 47, 63, 59, 0,
     35, 61, 19, 25, 46, 38, 60, 4, 35, 1, 26, 40, 28, 10, 5, 14,
     25, 18, 48, 49, 20, 59, 62, 34, 46, 7, 33, 52, 34, 58, 9, 29,
     8, 55, 62, 60, 37, 36, 37, 50, 6, 3, 10, 28, 48, 24, 26, 61,
     57, 30, 11, 54, 2, 6, 50, 47, 7, 17, 35, 53, 32, 12, 23, 17,
     5, 21, 49, 55, 51, 45, 52, 27, 39, 25, 39, 63, 22, 24, 42, 52,
     56, 38, 41, 41, 56, 32, 13, 24, 26, 51, 27, 56, 58, 37, 24, 42,
     15, 28, 17, 30, 31, 15, 16, 23, 25, 54, 33, 34, 1, 29, 31, 50,
     53, 21, 49, 15, 47, 9, 0, 58, 37, 45, 30, 13, 9, 45, 63, 21]
assert hashlib.sha256(bytes(K)).hexdigest() == \
    "049c5ce52b57f4f89a5804ffdfc5b13dddb6dd6ff7df339671b23759fe705b22"
# Section 5.
STEP_LEN = 2048
LAST_STEP = 6
THRESHOLD = [110, 550, 900, 800, 550, 400, 350]

# Deliberate deviations, each one a plausible misreading of the spec. The
# "mutations" command checks that the corpus exposes every one of them, except
# those marked as having no effect on valid streams.
MUTATIONS = {
    "tie-low": "4.5: on a tie, choose the lowest rank instead of the highest",
    "rank-after-halving": "4.5: choose the rank after halving instead of before",
    "halve-at-threshold": "4.5: halve when the minimum equals the threshold too",
    "threshold-lag": "5.2: use the previous step's threshold",
    "left-context-zero": "4.3: set the column -1 entry to 0 for every row",
    "run-writes-residual": "4.3: run pixels write symbol 0 into the residual row",
    "runs-count-down": "5.3: run pixels count down the skip counter",
    "countdown-row-reset": "5.3: reset the skip counter to 0 at each row",
    "steps-skip-runs": "5.2: count only pixels coded by symbols towards steps",
    "step-at-row-start": "5.2: change step only at the start of a row",
    "other-skip-table": "Annex A: use K[i] = i mod 64, also balanced",
    "shared-buckets": "4.4: R, G and B share one set of buckets",
    "alpha-uses-rgb-state": "5.1: alpha shares the RGB state's counters and run index",
    "run-test-from-x2": "6.3: apply the run test from x = 2",
    "run-guard-off": "6.3: allow a second run code at the same pixel",
    "pred-round-up": "4.2: predict (A + B + 1) >> 1",
    "segment-limit-off": "6.3: bound runs by the row end only (no effect on valid streams)",
}
NO_EFFECT_EXPECTED = {"segment-limit-off"}


def ceil_log2(x):
    return (x - 1).bit_length()


def family(b, k):
    """Section 3.2: escape prefix length P, plain-codeword count N, suffix length S."""
    p = min(L - b, (1 << (b - k)) - 1)
    n = p << k
    return p, n, ceil_log2((1 << b) - n)


FAMILY = {b: [family(b, k) for k in range(b)] for b in (8, 5)}


def code_len(b, k, s):
    p, n, sl = FAMILY[b][k]
    return (s >> k) + 1 + k if s < n else p + sl


# LENGTHS[b][s][k] is the codeword length of symbol s at rank k (section 3.2).
LENGTHS = {b: [[code_len(b, k, s) for k in range(b)] for s in range(1 << b)] for b in (8, 5)}
# Section 4.4: bucket of context value v.
BUCKET = {b: [min((v + 1).bit_length() - 1, b - 1) for v in range(1 << b)] for b in (8, 5)}
# Section 4.1: unfold symbol s to a residual modulo 2^b.
UNFOLD = {b: [(s >> 1) if s % 2 == 0 else (1 << b) - 1 - (s >> 1) for s in range(1 << b)]
          for b in (8, 5)}


# Section 7.1 reason codes, plus the two optional early checks of section 7.4.
REASONS = {
    "truncated": "a unit or the header reaches the last word of the input (2.5)",
    "magic": "magic is not 0x43495551 (2.3)",
    "version": "version is not 0 (2.3)",
    "size": "width or height is not positive (2.3)",
    "too-large": "width x height exceeds 2^29 - 1, this decoder's size limit (7.4)",
    "type": "type is not 1-5 (2.3)",
    "escape": "escape codeword value of 2^b or more (3.3)",
    "run-limit": "run longer than its limit (3.5, 6.3)",
    "too-short": "input shorter than the image's minimum payload (7.4)",
    "limit": "image larger than the caller's pixel limit (7.4)",
}


class Error(Exception):
    """The stream is invalid according to the specification (section 7.1)."""

    def __init__(self, reason, pos=None):
        assert reason in REASONS
        at = f" at bit {pos}" if pos is not None else ""
        super().__init__(f"{reason}{at}: {REASONS[reason]}")
        self.reason = reason
        self.pos = pos


class Divergence(Exception):
    """The trace differs from the expected trace."""


def run_advance(r, hits):
    """Section 3.5: run length added by `hits` one bits from run index r, and the new index."""
    n = 0
    while hits and r < 31:
        n += 1 << J[r]
        r += 1
        hits -= 1
    return n + (hits << J[31]), r


def run_hits_to_exceed(r, limit):
    """The number of one bits after which a run code starting at index r exceeds limit."""
    n = hits = 0
    while r < 31:
        n += 1 << J[r]
        r += 1
        hits += 1
        if n > limit:
            return hits
    return hits + (limit - n) // (1 << J[31]) + 1


class Reader:
    """Section 1.2 bit reader over the input's whole 32-bit words (1.3).

    Section 2.5: the last word of the input is look-ahead only. No unit, and no
    header field, may reach into it, so only the first nwords - 1 words are
    readable. In compat mode the reader records each section 7.3 divergence it
    applies in `events` instead of rejecting.
    """

    def __init__(self, data, compat=False):
        self.nwords = len(data) // 4
        self.bits = "".join(f"{int.from_bytes(data[4 * i:4 * i + 4], 'little'):032b}"
                            for i in range(self.nwords))
        self.n = 32 * max(self.nwords - 1, 0)
        self.pos = 0
        self.compat = compat
        self.events = []

    def read(self, n):
        p, q = self.pos, self.pos + n
        if q > self.n:
            raise Error("truncated", self.pos)
        self.pos = q
        return int(self.bits[p:q], 2) if n else 0

    def decode_symbol(self, b, k):
        """Section 3.3."""
        p, n, sl = FAMILY[b][k]
        start = self.pos
        lim = start + p
        one = self.bits.find("1", start, min(lim, self.n))
        if one < 0:
            if lim > self.n:
                raise Error("truncated", start)
            self.pos = lim
            s = n + self.read(sl)
            if s >= 1 << b:
                if not self.compat:
                    raise Error("escape", start)
                # Section 7.3, K1: the reference keeps s modulo 256 for b = 8,
                # and keeps s itself for b = 5 (see Decoder.decode_row).
                self.events.append(("escape", start))
                if b == 8:
                    s &= 0xFF
            return s
        self.pos = one + 1
        return ((one - start) << k) + self.read(k)

    def decode_run(self, sched, limit):
        """Section 3.5, with the early stop of section 7.4.

        Strict: reject as soon as the run exceeds limit. Compat (section 7.3, K2):
        read every one bit, then reduce the length modulo 2^32 as a signed 32-bit
        integer before comparing it with limit.
        """
        r, start = sched.r, self.pos
        zero = self.bits.find("0", start, self.n)
        ones = (zero if zero >= 0 else self.n) - start
        if not self.compat and ones >= run_hits_to_exceed(r, limit):
            raise Error("run-limit", start)
        if zero < 0:
            raise Error("truncated", start)
        n, r = run_advance(r, ones)
        self.pos = zero + 1
        if J[r]:
            n += self.read(J[r])
        if r > 0:
            r -= 1
        sched.r = r
        if self.compat:
            wrapped = n % (1 << 32)
            if wrapped >= 1 << 31 or wrapped > limit:
                raise Error("run-limit", start)
            if wrapped != n:
                self.events.append(("run-wrap", start))
            return wrapped
        if n > limit:
            raise Error("run-limit", start)
        return n


def header_word(rd):
    """One header word; the header is one unit for section 2.5, so a cut reports position 0 (7.2)."""
    try:
        return rd.read(32)
    except Error:
        raise Error("truncated", 0) from None


def parse_header(rd):
    """Sections 2.1-2.3, checked in the reference's order (any order gives the same verdict).
    Reject positions as in section 7.2."""
    if header_word(rd) != MAGIC:
        raise Error("magic", 0)
    if header_word(rd) != 0:
        raise Error("version", 32)
    typ, w, h = header_word(rd), header_word(rd), header_word(rd)
    w = w - (1 << 32) if w >= 1 << 31 else w
    h = h - (1 << 32) if h >= 1 << 31 else h
    if w <= 0:
        raise Error("size", 96)
    if h <= 0:
        raise Error("size", 128)
    if w * h > (1 << 29) - 1:  # spec 7.4: this decoder's size limit, SPICE's; a refusal
        raise Error("too-large", 96)
    if typ not in TYPES:
        raise Error("type", 64)
    return typ, w, h


def min_payload_end(name, w, h):
    """Section 7.4: the smallest possible E. Row 0 and columns 0-2 of every later
    row are coded by symbols, and every codeword is at least one bit long."""
    channels = {"gray": 1, "rgba": 4}.get(name, 3)
    return 160 + channels * (w + (h - 1) * min(w, 3))


class Channel:
    """One channel: its decoded rows, residual row (4.3) and buckets (4.4)."""

    def __init__(self, number, b, width):
        self.number = number
        self.rows = []
        self.res = [0] * (width + 1)       # res[x + 1] holds the entry for column x
        self.res_row = [-1] * (width + 1)  # row that last wrote each entry (statistics only)
        self.buckets = [[[0] * b, b - 1] for _ in range(b)]


class Schedule:
    """The per-state variables of sections 3.5 and 5.1."""

    def __init__(self):
        self.r = 0       # run index
        self.j = 0       # next index into Annex A
        self.w = 0       # skip counter
        self.coded = 0   # used only by the steps-skip-runs mutation


class State:
    def __init__(self, name, channels, sched):
        self.name = name
        self.channels = channels
        self.sched = sched


class Decoder:
    """mode is "strict" (the specification) or "compat" (emulate the reference, 7.3).

    trace: collect trace lines in self.lines. record: collect every unit in
    self.units, with its pixel and, for run codes, the run limit.
    max_pixels: the caller's limit of section 7.4 (None for 2^29 - 1 only).
    """

    def __init__(self, mutation=None, expect=None, stats=None, mode="strict", trace=True,
                 record=False, max_pixels=None):
        assert mode in ("strict", "compat")
        self.mut = mutation
        self.mode = mode
        self.expect = expect   # expected trace lines, or None
        self.ti = 0
        self.tracing = expect is not None or trace
        self.lines = [] if expect is None and trace else None
        self.units = [] if record else None
        self.max_pixels = max_pixels
        self.stats = stats if stats is not None else Counter()
        self.where = None
        self.events = []

    def emit(self, line):
        if self.expect is None:
            self.lines.append(line)
            return
        if self.ti >= len(self.expect) or self.expect[self.ti] != line:
            ref = self.expect[self.ti] if self.ti < len(self.expect) else "<end of trace>"
            raise Divergence(f"trace line {self.ti + 1} at {self.where}: spec '{line}' ref '{ref}'")
        self.ti += 1

    def decode(self, data):
        rd = self.rd = Reader(data, compat=self.mode == "compat")
        self.events = rd.events
        typ, w, h = parse_header(rd)
        name, b = TYPES[typ]
        self.b, self.w, self.h = b, w, h
        # Section 7.4: optional early checks, made before any allocation.
        if min_payload_end(name, w, h) > rd.n:
            raise Error("too-short", 160)
        if self.max_pixels is not None and w * h > self.max_pixels:
            raise Error("limit", 96)
        if name == "gray":
            chans = [Channel(0, b, w)]
            states = [State("c0", chans, Schedule())]
        else:
            chans = [Channel(i, b, w) for i in range(3)]
            states = [State("rgb", chans[:], Schedule())]
            if self.mut == "shared-buckets":
                chans[1].buckets = chans[2].buckets = chans[0].buckets
            if name == "rgba":
                chans.append(Channel(3, b, w))
                sched = states[0].sched if self.mut == "alpha-uses-rgb-state" else Schedule()
                states.append(State("c3", [chans[3]], sched))
        # Section 6.1: rows top to bottom; within a row, the RGB (or Y) state, then A.
        for y in range(h):
            for st in states:
                self.decode_row(st, y)
        end = self.end = rd.pos
        # Section 2.5: the reader never reads the last word, so it is present.
        assert rd.nwords >= -(-end // 32) + 1
        if self.tracing:
            self.emit(f"E {end}")
        if self.expect is not None and self.ti != len(self.expect):
            raise Divergence(f"spec decoder ended at trace line {self.ti}, reference has more")
        return name, w, h, [c.rows for c in chans]

    def step(self, sched, y, x):
        """Section 5.2: the update-rate step of the state's pixel number y*W + x."""
        if self.mut == "steps-skip-runs":
            number = sched.coded
        elif self.mut == "step-at-row-start":
            number = y * self.w
        else:
            number = y * self.w + x
        return min(number // STEP_LEN, LAST_STEP)

    def segment_end(self, y, x, t):
        """Section 5.2: the first column after x where the step changes, or the row end."""
        if t == LAST_STEP or self.mut == "segment-limit-off":
            return self.w
        return min(self.w, (t + 1) * STEP_LEN - y * self.w)

    def decode_row(self, st, y):
        b, width, rd, mut, stats = self.b, self.w, self.rd, self.mut, self.stats
        mask = (1 << b) - 1
        chans, sched = st.channels, st.sched
        for ch in chans:
            ch.rows.append([0] * width)
            # Section 4.3: the column -1 entry.
            ch.res[0] = 0 if (y == 0 or mut == "left-context-zero") else ch.res[1]
            ch.res_row[0] = y
        cur = [ch.rows[y] for ch in chans]
        prev = [ch.rows[y - 1] for ch in chans] if y else None
        if mut == "countdown-row-reset":
            sched.w = 0
        if y and sched.w:
            stats["skip counter carried into a row"] += 1
        first_run_x = 2 if mut == "run-test-from-x2" else 3
        run_at = -1   # column where this row's latest run code was read
        x = 0
        while x < width:
            self.where = f"{st.name} x={x} y={y}"
            t = self.step(sched, y, x)
            # Section 6.3: the run test.
            if (y and x >= first_run_x and (run_at != x or mut == "run-guard-off")
                    and all(p[x - 1] == p[x] for p in prev)
                    and all(c[x - 1] == c[x - 2] for c in cur)):
                limit = self.segment_end(y, x, t) - x
                run_at = x
                p0, r0 = rd.pos, sched.r
                n = rd.decode_run(sched, limit)
                if self.tracing:
                    self.emit(f"R {p0} {st.name} {r0} {n} {rd.pos - p0}")
                if self.units is not None:
                    self.units.append(("R", p0, rd.pos - p0, st.name, r0, n, limit, x, y))
                for c in cur:
                    c[x:x + n] = [c[x - 1]] * n
                if mut == "run-writes-residual":
                    for ch in chans:
                        ch.res[x + 1:x + n + 1] = [0] * n
                if mut == "runs-count-down":
                    sched.w = max(0, sched.w - n)
                if n and n == limit and x + n < width:
                    stats["runs ending at a step boundary inside a row"] += 1
                if n and sched.w == 0:
                    stats["runs followed by an update pixel"] += 1
                x += n
                continue
            # Section 6.2: one pixel coded by symbols, channels in order.
            coded = []
            for ch, c, ci in zip(chans, cur, range(len(chans))):
                ctx = ch.res[x]
                if x and ch.res_row[x] != y:
                    stats["contexts from an earlier row"] += 1
                    stats["contexts from an earlier row, non-zero"] += ctx != 0
                # The mask only matters in compat mode, where a b = 5 entry can be 32-36 (7.3).
                bucket = ch.buckets[BUCKET[b][ctx & mask]]
                k = bucket[1]
                p0 = rd.pos
                s = rd.decode_symbol(b, k)
                if self.tracing:
                    self.emit(f"G {p0} {b} {k} {s} {rd.pos - p0}")
                if self.units is not None:
                    self.units.append(("G", p0, rd.pos - p0, st.name, b, k, s, x, y))
                ch.res[x + 1] = s
                ch.res_row[x + 1] = y
                # Section 4.2: the prediction.
                if y == 0:
                    pred = c[x - 1] if x else 0
                elif x == 0:
                    pred = prev[ci][0]
                elif mut == "pred-round-up":
                    pred = (c[x - 1] + prev[ci][x] + 1) >> 1
                else:
                    pred = (c[x - 1] + prev[ci][x]) >> 1
                # Section 7.3, K1: the reference unfolds b = 5 symbols of 32-36 to 0.
                c[x] = ((UNFOLD[b][s] if s <= mask else 0) + pred) & mask
                coded.append((ch, ctx, s))
            sched.coded += 1
            # Section 5.3: the skip counter.
            if sched.w == 0:
                table = range(256) if mut == "other-skip-table" else K
                sched.w = table[sched.j] & ((1 << t) - 1)
                sched.j = (sched.j + 1) % 256
                th = THRESHOLD[max(t - 1, 0)] if mut == "threshold-lag" else THRESHOLD[t]
                stats["updates", t] += 1
                for ch, ctx, s in coded:
                    bucket = ch.buckets[BUCKET[b][ctx & mask]]
                    self.update(bucket, b, s, th, t)
                    if self.tracing:
                        self.emit(f"U {rd.pos} {st.name} {ch.number} {ctx} {s} {bucket[1]} "
                                  + ",".join(map(str, bucket[0])))
            else:
                sched.w -= 1
            x += 1

    def update(self, bucket, b, s, threshold, t):
        """Section 4.5."""
        counters, stats, mut = bucket[0], self.stats, self.mut
        # Compat mode only (7.3, K1): a b = 5 symbol of 32-36 costs the escape length at every rank.
        lengths = LENGTHS[b][s] if s < 1 << b else [code_len(b, k, s) for k in range(b)]
        for k in range(b):
            counters[k] += lengths[k]
        low = min(counters)
        if counters.count(low) > 1:
            stats["updates with a tie"] += 1
        if mut == "tie-low":
            bucket[1] = counters.index(low)
        else:
            bucket[1] = b - 1 - counters[::-1].index(low)
        stats["largest counter"] = max(stats["largest counter"], max(counters))
        if low > threshold or (mut == "halve-at-threshold" and low == threshold):
            stats["halvings", t] += 1
            for k in range(b):
                counters[k] >>= 1
            low2 = min(counters)
            again = b - 1 - counters[::-1].index(low2)
            if again != bucket[1]:
                stats["halvings that change the lowest-cost rank"] += 1
                if mut == "rank-after-halving":
                    bucket[1] = again


def expand5(v):
    return (v << 3) | (v >> 2)


def layout(name, as_type, rows):
    """Section 6.4 (informative): the raw layouts of section 8.1."""
    out = bytearray()
    if as_type == "gray":
        for row in rows[0]:
            out += bytes(row)
    elif name == "rgb16" and as_type == "rgb16":
        for rr, gr, br in zip(*rows):
            for r, g, b in zip(rr, gr, br):
                out += ((r << 10) | (g << 5) | b).to_bytes(2, "little")
    elif name == "rgb16":
        for rr, gr, br in zip(*rows):
            for r, g, b in zip(rr, gr, br):
                out += bytes((expand5(b), expand5(g), expand5(r), 0))
    elif as_type == "rgba":
        for rr, gr, br, ar in zip(*rows):
            for r, g, b, a in zip(rr, gr, br, ar):
                out += bytes((b, g, r, a))
    else:
        tail = b"\0" if as_type == "rgb32" else b""
        for rr, gr, br in zip(*rows):
            for r, g, b in zip(rr, gr, br):
                out += bytes((b, g, r)) + tail
    return bytes(out)


def check_one(args):
    corpus, traces, case, mutation = args
    name = case["name"]
    stream = (pathlib.Path(corpus) / f"{name}.quic").read_bytes()
    expect = (pathlib.Path(traces) / f"{name}.trace").read_text().splitlines()
    stats = Counter()
    dec = Decoder(mutation, expect, stats)
    try:
        tname, w, h, rows = dec.decode(stream)
    except (Error, Divergence) as e:
        return name, f"{type(e).__name__}: {e}", stats
    if (tname, w, h) != (case["type"], case["width"], case["height"]):
        return name, "header does not match manifest", stats
    for as_type, digest in case["decode_sha256"].items():
        if hashlib.sha256(layout(tname, as_type, rows)).hexdigest() != digest:
            return name, f"decoded {as_type} image differs from the manifest", stats
    stats["cases"] += 1
    stats["layouts"] += len(case["decode_sha256"])
    stats["samples"] += w * h * len(rows)
    return name, None, stats


def run_all(corpus, traces, mutation, only):
    manifest = json.loads((pathlib.Path(corpus) / "manifest.json").read_text())
    cases = [c for c in manifest["cases"] if only is None or only in c["name"]]
    # Largest first, so the pool finishes evenly.
    cases.sort(key=lambda c: -c["width"] * c["height"])
    jobs = [(str(corpus), str(traces), c, mutation) for c in cases]
    with ProcessPoolExecutor(max_workers=os.cpu_count()) as pool:
        return list(pool.map(check_one, jobs, chunksize=1))


def cmd_check(corpus, traces, only):
    results = run_all(corpus, traces, None, only)
    total = Counter()
    failures = 0
    for name, err, stats in results:
        if err:
            failures += 1
            print(f"FAIL {name}: {err}")
        else:
            for key, v in stats.items():
                if key == "largest counter":
                    total[key] = max(total[key], v)
                else:
                    total[key] += v
    print(f"{len(results) - failures}/{len(results)} cases pass: identical traces, and "
          f"{total['layouts']} decoded layouts match the manifest")
    print(f"samples decoded: {total['samples']}")
    print("updates per step:  " + " ".join(f"{t}:{total['updates', t]}" for t in range(7)))
    print("halvings per step: " + " ".join(f"{t}:{total['halvings', t]}" for t in range(7)))
    for key in ("updates with a tie", "halvings that change the lowest-cost rank",
                "largest counter", "contexts from an earlier row",
                "contexts from an earlier row, non-zero", "skip counter carried into a row",
                "runs followed by an update pixel", "runs ending at a step boundary inside a row"):
        print(f"{key}: {total[key]}")
    return failures


def cmd_mutations(corpus, traces, only):
    print("| Mutation | What it changes | Cases that expose it |")
    print("|---|---|---|")
    bad = 0
    for mutation, desc in MUTATIONS.items():
        results = run_all(corpus, traces, mutation, only)
        caught = [name for name, err, _ in results if err]
        expected = mutation not in NO_EFFECT_EXPECTED
        if bool(caught) != expected:
            bad += 1
        example = f" (e.g. {min(caught, key=len)})" if caught else ""
        print(f"| `{mutation}` | {desc} | {len(caught)} of {len(results)}{example} |")
    return bad


def cmd_decode(argv):
    trace = None
    mode = "strict"
    if "--compat" in argv:
        argv = [a for a in argv if a != "--compat"]
        mode = "compat"
    if "--trace" in argv:
        i = argv.index("--trace")
        trace = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    src, dst = argv[0], argv[1]
    dec = Decoder(mode=mode, trace=bool(trace))
    try:
        name, w, h, rows = dec.decode(pathlib.Path(src).read_bytes())
    except Error as e:
        print(f"invalid stream: {e}", file=sys.stderr)
        print(f"reject {e.reason} {e.pos if e.pos is not None else 0}", file=sys.stderr)
        return 1
    finally:
        if trace:
            pathlib.Path(trace).write_text("".join(line + "\n" for line in dec.lines))
        for kind, pos in dec.events:
            print(f"compat: applied 7.3 {kind} at bit {pos}", file=sys.stderr)
    as_type = argv[2] if len(argv) > 2 else name
    if as_type not in LAYOUTS[name]:
        print(f"cannot decode {name} as {as_type}", file=sys.stderr)
        return 4
    pathlib.Path(dst).write_bytes(layout(name, as_type, rows))
    print(name, w, h)
    return 0


def main():
    argv = sys.argv[1:]
    if not argv:
        sys.exit(__doc__)
    only = None
    if "--only" in argv:
        i = argv.index("--only")
        only = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    if argv[0] == "decode":
        sys.exit(cmd_decode(argv[1:]))
    if argv[0] == "check":
        sys.exit(1 if cmd_check(pathlib.Path(argv[1]), pathlib.Path(argv[2]), only) else 0)
    if argv[0] == "mutations":
        sys.exit(1 if cmd_mutations(pathlib.Path(argv[1]), pathlib.Path(argv[2]), only) else 0)
    sys.exit(__doc__)


if __name__ == "__main__":
    main()
