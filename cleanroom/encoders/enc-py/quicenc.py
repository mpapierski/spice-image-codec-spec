#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
# Copyright (c) 2026 The enc-py authors
"""quicenc: a naive encoder of SPICE QUIC image streams.

Written from "SPICE QUIC image streams: decoder specification", draft 0.14
(the repository's spec/quic-decoder-spec.md, ../../spec/ from the package;
SHA-256 43837e9b62bd60959630970afe7959afaa77904c213d8174d27d8cafd82c177c;
cited below as "QUIC §n"), and from nothing else. Implementation choices are
numbered ICn and recorded in PROVENANCE.md.

The specification describes a decoder. A QUIC decoder takes no decision of
its own: the model (QUIC §4, §5) and the pixel coding order (QUIC §6) say,
from the pixels already decoded, which unit comes next and with which rank.
The encoder therefore runs the same model on the source image, which equals
the decoded image because the format is lossless, and writes each unit the
decoder will read. Its only freedom is the length of each run (QUIC §3.5,
§6.3), and it takes the longest the image allows (IC3).

Command line:

    quicenc.py encode <type> <width> <height> <in.raw> <out.quic>

<type> is gray, rgb16, rgb24, rgb32 or rgba, and <in.raw> holds the image in
the raw layout of QUIC §8.1. Library use: encode(type_name, width, height,
raw) returns the stream as bytes.
"""

import collections
import sys

# ---------------------------------------------------------------------------
# QUIC §2.2: image types.
# name: (header value, bits per sample b, bytes per raw pixel (QUIC §8.1),
#        coding states as lists of channel names, in coding order (QUIC §5.1))
TYPES = {
    "gray": (1, 8, 1, [["Y"]]),
    "rgb16": (2, 5, 2, [["R", "G", "B"]]),
    "rgb24": (3, 8, 3, [["R", "G", "B"]]),
    "rgb32": (4, 8, 4, [["R", "G", "B"]]),
    "rgba": (5, 8, 4, [["R", "G", "B"], ["A"]]),
}

MAGIC = 0x43495551  # QUIC §2.1, word 0
VERSION = 0  # QUIC §2.1, word 1

# QUIC §3.2: the codeword length limit L.
CODEWORD_LIMIT = 26

# QUIC §3.5: the table J.
J = (0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3,
     4, 4, 5, 5, 6, 6, 7, 7, 8, 9, 10, 11, 12, 13, 14, 15)

# QUIC §5.2: pixels per step, and the halving threshold T of each step t.
STEP_PIXELS = 2048
LAST_STEP = 6
THRESHOLDS = (110, 550, 900, 800, 550, 400, 350)

# QUIC Annex A: the skip constants K[0..255].
K = (
    2, 23, 19, 21, 7, 18, 40, 14, 12, 32, 47, 44, 36, 6, 18, 11,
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
    53, 21, 49, 15, 47, 9, 0, 58, 37, 45, 30, 13, 9, 45, 63, 21,
)


class EncodeError(Exception):
    """The input cannot be encoded (bad type, size or raw length)."""


# ---------------------------------------------------------------------------
# QUIC §1.2: words and bit order.


class BitWriter:
    """Writes the bit positions of QUIC §1.2 in order.

    Bits fill each 32-bit word from bit 31 down to bit 0; each finished word
    is stored as 4 bytes in little-endian order. ``pos`` is the bit position
    p of the next bit written.
    """

    def __init__(self):
        self.data = bytearray()
        self.pending = 0  # bits of the current word, not yet stored
        self.pending_bits = 0  # how many bits ``pending`` holds (0..31)
        self.pos = 0

    def write(self, value, nbits):
        """Write ``value`` in ``nbits`` bits, most significant bit first."""
        if nbits < 0 or value < 0 or value >> nbits:
            raise ValueError("value %d does not fit in %d bits" % (value, nbits))
        self.pending = (self.pending << nbits) | value
        self.pending_bits += nbits
        self.pos += nbits
        while self.pending_bits >= 32:
            word = self.pending >> (self.pending_bits - 32)
            self.data += word.to_bytes(4, "little")
            self.pending_bits -= 32
            self.pending &= (1 << self.pending_bits) - 1

    def finish(self):
        """QUIC §2.5: zero bits up to the next multiple of 32, then the
        trailer word, all zero. Returns the stream."""
        if self.pending_bits:
            self.write(0, 32 - self.pending_bits)
        self.write(0, 32)
        return bytes(self.data)


# ---------------------------------------------------------------------------
# QUIC §1.1 and §3.2: the code family.


def ceil_log2(x):
    """QUIC §1.1: the ceiling of log2 x, for x >= 1, with ceil(log2 1) = 0."""
    n = 0
    while (1 << n) < x:
        n += 1
    return n


def code_parameters(b, k):
    """QUIC §3.2: the escape prefix length P_k, the number N_k of symbols
    with plain codewords, and the escape suffix length S_k."""
    p = min(CODEWORD_LIMIT - b, (1 << (b - k)) - 1)
    n = p << k
    s = ceil_log2((1 << b) - n)
    return p, n, s


def codeword(s, b, k):
    """QUIC §3.2: the codeword of symbol s at rank k, as (value, length).

    A plain codeword is floor(s / 2^k) zero bits, a one bit, then s mod 2^k
    in k bits: written as one field, that is the value 2^k + (s mod 2^k) in
    floor(s / 2^k) + 1 + k bits. An escape codeword is P_k zero bits, then
    s - N_k in S_k bits: the value s - N_k in P_k + S_k bits.
    """
    p, n, suffix = code_parameters(b, k)
    if s < n:
        return (1 << k) | (s & ((1 << k) - 1)), (s >> k) + 1 + k
    return s - n, p + suffix


def codeword_length(s, b, k):
    """QUIC §3.2: the length of the codeword of s at rank k."""
    return codeword(s, b, k)[1]


# ---------------------------------------------------------------------------
# QUIC §4: the model.


def fold(e, b):
    """QUIC §4.1: the symbol of residual e (0 <= e < 2^b)."""
    m = (1 << b) - 1
    if e <= m // 2:
        return 2 * e
    return 2 * (m - e) + 1


def bucket_index(v, b):
    """QUIC §4.4: bucket(v) = min(floor(log2(v + 1)), b - 1)."""
    return min((v + 1).bit_length() - 1, b - 1)


class Bucket:
    """QUIC §4.4: b cost counters and a current rank, which start at 0 and
    b - 1 for every image."""

    def __init__(self, b):
        self.b = b
        self.counters = [0] * b
        self.rank = b - 1

    def update(self, s, threshold):
        """QUIC §4.5, update(bucket, s, T)."""
        b = self.b
        for k in range(b):
            self.counters[k] += codeword_length(s, b, k)
        smallest = min(self.counters)
        # Ties go to the largest rank; the rank is chosen before halving.
        self.rank = max(k for k in range(b) if self.counters[k] == smallest)
        # Halving needs the smallest counter strictly greater than T.
        if smallest > threshold:
            self.counters = [c >> 1 for c in self.counters]


class Channel:
    """One channel's model: its samples, residual row and buckets."""

    def __init__(self, name, samples, width, b):
        self.name = name
        self.samples = samples  # samples[y * width + x], QUIC §6.4
        self.b = b
        # QUIC §4.3: R[-1], R[0], ..., R[W-1], stored at index x + 1.
        self.residual_row = [0] * (width + 1)
        self.buckets = [Bucket(b) for _ in range(b)]  # QUIC §4.4

    def get_residual(self, x):
        return self.residual_row[x + 1]

    def set_residual(self, x, s):
        self.residual_row[x + 1] = s


class CodingState:
    """QUIC §5.1: channels coded together, with the run index r, the skip
    index j and the skip counter w, all 0 at the start of the image."""

    def __init__(self, channels):
        self.channels = channels
        self.r = 0
        self.j = 0
        self.w = 0


# ---------------------------------------------------------------------------
# Raw input (QUIC §8.1) to samples (QUIC §2.2, §6.4).


def split_channels(type_name, width, height, raw):
    """Return a dict channel name -> list of samples, from the raw layout of
    QUIC §8.1 for the type."""
    _, b, pixel_bytes, _ = TYPES[type_name]
    count = width * height
    if len(raw) != count * pixel_bytes:
        raise EncodeError("raw input is %d bytes; a %s image of %d x %d needs %d"
                          % (len(raw), type_name, width, height, count * pixel_bytes))
    if type_name == "gray":
        return {"Y": list(raw)}
    if type_name == "rgb16":
        # QUIC §8.1: little-endian 16-bit. QUIC §2.2: R in bits 14..10, G in
        # 9..5, B in 4..0; the encoder ignores bit 15.
        values = [raw[2 * i] | (raw[2 * i + 1] << 8) for i in range(count)]
        return {
            "R": [(v >> 10) & 31 for v in values],
            "G": [(v >> 5) & 31 for v in values],
            "B": [v & 31 for v in values],
        }
    # QUIC §8.1: RGB24 is B, G, R; RGB32 is B, G, R, X; RGBA is B, G, R, A.
    planes = {
        "B": list(raw[0::pixel_bytes]),
        "G": list(raw[1::pixel_bytes]),
        "R": list(raw[2::pixel_bytes]),
    }
    if type_name == "rgba":
        planes["A"] = list(raw[3::pixel_bytes])
    return planes


# ---------------------------------------------------------------------------
# QUIC §5.2, §6.3: steps and segments.


def step_of(pixel_number):
    """QUIC §5.2: t = min(floor(n / 2048), 6)."""
    return min(pixel_number // STEP_PIXELS, LAST_STEP)


def segment_end(x, y, width):
    """QUIC §6.3: e, the column just after the end of the segment that holds
    (x, y): the smaller of W and the first column after x at which the step
    changes. Computed with the closed form of the informative note of QUIC
    §6.3 (IC4); tests/test_quic.py checks it against a scan of the columns.
    """
    t = step_of(y * width + x)
    if t == LAST_STEP:
        return width
    return min(width, STEP_PIXELS * (t + 1) - y * width)


# ---------------------------------------------------------------------------
# The encoder proper.


class QuicEncoder:
    def __init__(self, type_name, width, height, raw):
        if type_name not in TYPES:
            raise EncodeError("unknown type %r; expected one of %s"
                              % (type_name, ", ".join(TYPES)))
        # QUIC §2.3 rule 5: width and height are positive signed 32-bit
        # integers.
        for what, value in (("width", width), ("height", height)):
            if not 1 <= value <= 2 ** 31 - 1:
                raise EncodeError("%s %d is outside 1 .. 2^31 - 1" % (what, value))
        self.type_name = type_name
        self.type_value, self.b, _, state_layout = TYPES[type_name]
        self.width = width
        self.height = height
        planes = split_channels(type_name, width, height, raw)
        self.states = [
            CodingState([Channel(name, planes[name], width, self.b) for name in names])
            for names in state_layout
        ]
        self.bits = BitWriter()
        # What the stream holds, for tests and logs: codewords by kind, run
        # codes by length, and run codes stopped by the end of a segment.
        self.stats = collections.Counter()
        self.payload_end = None  # E of QUIC §2.4, once encoded

    # -- QUIC §4.2 ---------------------------------------------------------
    def prediction(self, channel, x, y):
        w = self.width
        if y == 0:
            return 0 if x == 0 else channel.samples[y * w + x - 1]
        if x == 0:
            return channel.samples[(y - 1) * w + x]
        a = channel.samples[y * w + x - 1]
        b = channel.samples[(y - 1) * w + x]
        return (a + b) // 2

    # -- QUIC §6.3 ---------------------------------------------------------
    def pixels_equal(self, state, x1, y1, x2, y2):
        """Whether two pixels are equal in every channel of the state."""
        w = self.width
        return all(c.samples[y1 * w + x1] == c.samples[y2 * w + x2]
                   for c in state.channels)

    def run_test(self, state, x, y):
        return (y >= 1 and x >= 3
                and self.pixels_equal(state, x - 1, y - 1, x, y - 1)
                and self.pixels_equal(state, x - 1, y, x - 2, y))

    # -- QUIC §3.5, the encoder side ----------------------------------------
    def write_run(self, state, n):
        self.stats["run codes"] += 1
        self.stats["run codes of length 0" if n == 0 else "run codes of length 1 or more"] += 1
        while n >= (1 << J[state.r]):
            self.bits.write(1, 1)
            n -= 1 << J[state.r]
            if state.r < 31:
                state.r += 1
            else:
                self.stats["run blocks at r = 31"] += 1
        self.bits.write(0, 1)
        self.bits.write(n, J[state.r])
        if state.r > 0:
            state.r -= 1

    # -- QUIC §6.2, the converse of decode_row ------------------------------
    def encode_row(self, state, y):
        w = self.width
        x = 0
        run_read_at = None
        while x < w:
            if self.run_test(state, x, y) and run_read_at != x:
                # The decoder reads a run code here (QUIC §6.2, §6.3). Its
                # length is the number of pixels from x on that equal pixel
                # x - 1, up to the end of the segment (IC3).
                run_read_at = x
                limit_end = segment_end(x, y, w)
                n = 0
                while x + n < limit_end and self.pixels_equal(state, x + n, y, x - 1, y):
                    n += 1
                if x + n == limit_end < w:
                    self.stats["runs stopped by a step boundary"] += 1
                self.write_run(state, n)
                x += n
            else:
                coded = []
                for channel in state.channels:
                    v = channel.get_residual(x - 1)  # QUIC §4.3: the context
                    bucket = channel.buckets[bucket_index(v, self.b)]
                    k = bucket.rank  # QUIC §4.5
                    sample = channel.samples[y * w + x]
                    e = (sample - self.prediction(channel, x, y)) % (1 << self.b)
                    s = fold(e, self.b)  # QUIC §4.1
                    value, length = codeword(s, self.b, k)  # QUIC §3.2
                    self.stats["plain codewords" if s < code_parameters(self.b, k)[1]
                               else "escape codewords"] += 1
                    self.bits.write(value, length)
                    channel.set_residual(x, s)  # QUIC §4.3 rule 3
                    coded.append((bucket, s))
                self.apply_schedule(state, y * w + x, coded)
                x += 1

    # -- QUIC §5.3 ---------------------------------------------------------
    def apply_schedule(self, state, pixel_number, coded):
        t = step_of(pixel_number)
        if state.w == 0:
            self.stats["model updates"] += 1
            state.w = K[state.j] & ((1 << t) - 1)
            state.j = (state.j + 1) % 256
            for bucket, s in coded:  # the state's channels, in order
                bucket.update(s, THRESHOLDS[t])
        else:
            state.w -= 1

    # -- QUIC §2 and §6.1 ---------------------------------------------------
    def encode(self):
        for value in (MAGIC, VERSION, self.type_value, self.width, self.height):
            self.bits.write(value, 32)  # QUIC §2.1
        for y in range(self.height):
            for state in self.states:
                for channel in state.channels:
                    # QUIC §4.3 rules 1 and 2.
                    channel.set_residual(-1, 0 if y == 0 else channel.get_residual(0))
                self.encode_row(state, y)
        self.payload_end = self.bits.pos
        return self.bits.finish()  # QUIC §2.5


def encode(type_name, width, height, raw):
    """Encode one image; return the QUIC stream as bytes."""
    return QuicEncoder(type_name, width, height, bytes(raw)).encode()


# ---------------------------------------------------------------------------
# Command line (README "The encoders"; IC1).

USAGE = "usage: quicenc.py encode <type> <width> <height> <in.raw> <out.quic>"


def parse_size(text, what):
    if not text.isdigit() or not text.isascii():
        raise EncodeError("%s %r is not a decimal number" % (what, text))
    return int(text)


def main(argv):
    if len(argv) != 6 or argv[0] != "encode":
        print(USAGE, file=sys.stderr)
        return 2
    _, type_name, width_text, height_text, in_path, out_path = argv
    try:
        width = parse_size(width_text, "width")
        height = parse_size(height_text, "height")
        with open(in_path, "rb") as f:
            raw = f.read()
        stream = encode(type_name, width, height, raw)
        with open(out_path, "wb") as f:
            f.write(stream)
    except EncodeError as e:
        print("quicenc: %s" % e, file=sys.stderr)
        return 1
    except OSError as e:
        print("quicenc: %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
