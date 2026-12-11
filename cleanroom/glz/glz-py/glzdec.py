#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
# Copyright (c) 2026 the glz-py contributors
"""glz-py: a clean-room decoder for SPICE GLZ image streams.

Written from these two texts only, and from nothing else about GLZ, LZ or FastLZ:

  [GLZ]  "SPICE GLZ image streams: decoder specification", draft 0.3
         (spec/glz-decoder-spec.md)
  [LZ]   "SPICE LZ image streams: decoder specification", draft 0.6
         (spec/lz-decoder-spec.md), which [GLZ] cites as [LZ-SPEC]

glz-py was written from GLZ draft 0.2 and LZ draft 0.5, and brought up to the drafts above
(PROVENANCE.md, step 17). A mark such as "§3.3" refers to a section of [GLZ]; "LZ §4.3" to one
of [LZ]. "IC7" names implementation choice 7, recorded with its reason in PROVENANCE.md; "SQ3"
names question 3 of SPEC-QUESTIONS.md.

As a library:

    session = Session(base=0)
    for result in session.submit(stream_bytes, out_type=RGB32, tag="first"):
        ...                                 # the streams that completed (§4.5)
    for result in session.finish():         # the end of the session
        ...

As a command (§8.4):

    glzdec.py decode [--base <id>] [--max-pixels <n>] <list> <out-dir>
"""

from __future__ import annotations

import collections
import dataclasses
import os
import struct
import sys
from typing import Callable, Generator, Iterable, Optional, Sequence

# ---------------------------------------------------------------------------------------------
# §2.1 Header fields, §1.2 words

HEADER_SIZE = 33
MAGIC = 0x20205A4C
VERSION = 0x00010001

# §2.2 Types
PLT1_LE, PLT1_BE, PLT4_LE, PLT4_BE, PLT8, RGB16, RGB24, RGB32, RGBA, XXXA, A8 = range(1, 12)

TYPE_NAMES = {
    PLT1_LE: "PLT1_LE", PLT1_BE: "PLT1_BE", PLT4_LE: "PLT4_LE", PLT4_BE: "PLT4_BE",
    PLT8: "PLT8", RGB16: "RGB16", RGB24: "RGB24", RGB32: "RGB32", RGBA: "RGBA",
    XXXA: "XXXA", A8: "A8",
}

# §2.2: the palette types, and p, the number of pixels per byte for each.
PIXELS_PER_BYTE = {PLT1_LE: 8, PLT1_BE: 8, PLT4_LE: 2, PLT4_BE: 2, PLT8: 1}
PALETTE_TYPES = frozenset(PIXELS_PER_BYTE)

# §2.3 rule 8: b, the bytes per pixel of the encoder's input for the other types.
BYTES_PER_PIXEL = {RGB16: 2, RGB24: 3, RGB32: 4, RGBA: 4, XXXA: 4, A8: 1}

# §2.4 and §3.1: the unit size in bytes of each pass. RGBA has a colour pass then an alpha pass.
PASS_UNIT_SIZES = {
    PLT1_LE: (1,), PLT1_BE: (1,), PLT4_LE: (1,), PLT4_BE: (1,), PLT8: (1,),
    RGB16: (2,), RGB24: (3,), RGB32: (3,), RGBA: (3, 1), XXXA: (1,), A8: (1,),
}

# §3.1: the length bias beta of a unit of 1, 2 or 3 bytes.
LENGTH_BIAS = {1: 2, 2: 1, 3: 0}

# §5.2: the output types offered for each stream type (§5.3: "A decoder SHOULD offer the pairs
# of §5.2"). glz-py offers exactly these (IC9).
OFFERED_OUTPUTS = {
    PLT1_LE: (PLT1_LE, RGB32), PLT1_BE: (PLT1_BE, RGB32), PLT4_LE: (PLT4_LE, RGB32),
    PLT4_BE: (PLT4_BE, RGB32), PLT8: (PLT8, RGB32),
    RGB16: (RGB16, RGB32), RGB24: (RGB24, RGB32), RGB32: (RGB32,), RGBA: (RGBA,),
    XXXA: (XXXA,), A8: (A8, RGB32),
}

# §7.4 Reason codes
TRUNCATED = "truncated"
BAD_MAGIC = "magic"
BAD_VERSION = "version"
BAD_TYPE = "type"
BAD_ORDER = "order"
EMPTY = "empty"
BAD_STRIDE = "stride"
BAD_ID = "id"
SIZE = "size"
LITERAL_PAST_END = "literal-past-end"
MATCH_BEFORE_START = "match-before-start"
MATCH_PAST_END = "match-past-end"
REF_DISTANCE = "ref-distance"
REF_RELEASED = "ref-released"
REF_MISSING = "ref-missing"
REF_TYPE = "ref-type"
REF_PAST_END = "ref-past-end"
WINDOW = "window"
TRAILING = "trailing"

# §2.5: the size limit glz-py applies by default, on W * H: SPICE's, W * H <= 2**25 - 1 (IC4).
DEFAULT_MAX_PIXELS = 2 ** 25 - 1


class Rejection(Exception):
    """A stream rejected (or refused, for `size` and `window`) with a code and offset of §7.4."""

    def __init__(self, code: str, offset: int):
        super().__init__(f"{code} at {offset}")
        self.code = code
        self.offset = offset


# ---------------------------------------------------------------------------------------------
# §2 Header


@dataclasses.dataclass(frozen=True)
class Header:
    """The fields of §2.1, after §2.3."""

    type: int        # T, §2.2
    top_down: int    # the row order: 0 bottom row first, 1 top row first
    width: int       # W
    height: int      # H
    stride: int      # S
    id: int          # the image's id in its session (§4)
    head: int        # h, the window head distance (§4.3, §4.4)

    @property
    def units(self) -> int:
        """N, the number of units each pass codes (§2.4)."""
        if self.type in PALETTE_TYPES:
            return self.stride * self.height
        return self.width * self.height


def _word(data: bytes, offset: int) -> int:
    """§1.2: 4 bytes, big-endian, unsigned."""
    return int.from_bytes(data[offset:offset + 4], "big")


def _long_word(data: bytes, offset: int) -> int:
    """§1.2: 8 bytes, big-endian, unsigned."""
    return int.from_bytes(data[offset:offset + 8], "big")


def parse_header(data: bytes) -> Header:
    """Read the header of §2.1 and apply §2.3, rule by rule, in its order."""
    if len(data) < HEADER_SIZE:                                     # rule 1
        raise Rejection(TRUNCATED, 0)
    if _word(data, 0) != MAGIC:                                     # rule 2
        raise Rejection(BAD_MAGIC, 0)
    if _word(data, 4) != VERSION:                                   # rule 3
        raise Rejection(BAD_VERSION, 4)
    stream_type = data[8] & 0x0F                                    # bits 0-3
    row_order = data[8] >> 4                                        # bits 4-7
    if not 1 <= stream_type <= 11:                                  # rule 4
        raise Rejection(BAD_TYPE, 8)
    if row_order not in (0, 1):                                     # rule 5
        raise Rejection(BAD_ORDER, 8)
    width = _word(data, 9)
    height = _word(data, 13)
    if width == 0:                                                  # rule 6
        raise Rejection(EMPTY, 9)
    if height == 0:
        raise Rejection(EMPTY, 13)
    stride = _word(data, 17)
    if stream_type in PALETTE_TYPES:                                # rule 7: ceil(W / p)
        expected_stride = -(-width // PIXELS_PER_BYTE[stream_type])
    else:                                                           # rule 8: W * b
        expected_stride = width * BYTES_PER_PIXEL[stream_type]
    if stride != expected_stride:
        raise Rejection(BAD_STRIDE, 17)
    return Header(
        type=stream_type,
        top_down=row_order,
        width=width,
        height=height,
        stride=stride,
        id=_long_word(data, 21),     # §2.3: id and h take any value here
        head=_word(data, 29),
    )


# ---------------------------------------------------------------------------------------------
# §3 Payload


class _Reader:
    """Reads the bytes of a payload, item by item (§3.2), and reports a missing byte as
    `truncated` at the offset §7.4 gives."""

    def __init__(self, data: bytes):
        self.data = data
        self.pos = HEADER_SIZE      # §2.1: the payload starts at offset 33
        self.item = HEADER_SIZE     # offset of the current item's control byte

    def control_byte(self) -> int:
        """Start an item. A missing control byte is truncated at the stream's length (§7.4)."""
        self.item = self.pos
        if self.pos >= len(self.data):
            raise Rejection(TRUNCATED, len(self.data))
        self.pos += 1
        return self.data[self.item]

    def byte(self) -> int:
        """One more byte of the current item (§3.6: a missing byte is a truncated stream)."""
        if self.pos >= len(self.data):
            raise Rejection(TRUNCATED, self.item)
        self.pos += 1
        return self.data[self.pos - 1]

    def take(self, count: int) -> bytes:
        """`count` more bytes of the current item."""
        if self.pos + count > len(self.data):
            raise Rejection(TRUNCATED, self.item)
        self.pos += count
        return self.data[self.pos - count:self.pos]


# The signature of the session's §4.3 check: resolve(x, type, o, L, item offset) returns the
# passes of image x when the copy may proceed, None when x is not settled, or raises Rejection.
Resolver = Callable[[int, int, int, int, int], Optional[Sequence[bytes]]]

# What the payload decoder yields when it must wait (§4.5): (x, offset of the match's control byte).
Wait = tuple


def decode_payload(data: bytes, header: Header, base: int,
                   resolve: Resolver) -> Generator[Wait, None, list]:
    """Decode the passes of §3, as a generator.

    It yields (x, item_offset) when a copy from image x cannot proceed yet because x is not
    settled (§4.3 condition 2); the caller resumes it with next() once x is stored, and the
    copy then applies §4.3 again from condition 1 (§4.5). It returns the list of passes, each a
    bytes object of N units in the byte form of §3.1 (IC17), or raises Rejection.
    """
    reader = _Reader(data)
    n_units = header.units                                          # N, §2.4
    passes = []
    for pass_index, unit_size in enumerate(PASS_UNIT_SIZES[header.type]):
        beta = LENGTH_BIAS[unit_size]                               # §3.1
        units = bytearray()          # the list of units the pass has produced, as bytes
        n = 0                        # its length in units
        while n < n_units:           # §3.6: after each item, if n = N the pass ends
            c = reader.control_byte()

            if c < 32:
                # §3.2 Literal run of m = c + 1 units.
                m = c + 1
                if n + m > n_units:
                    raise Rejection(LITERAL_PAST_END, reader.item)
                units += reader.take(m * unit_size)
                n += m
                continue

            # §3.3 Match: its fields, in the order the specification reads them.
            ell = c >> 5                                            # 1. length field
            if ell == 7:
                while True:
                    extra = reader.byte()
                    ell += extra
                    if extra < 255:
                        break
            far = (c >> 4) & 1                                      # 2. F
            o = c & 15                                              #    o
            o += reader.byte() << 4                                 # 3. b1
            b2 = reader.byte()                                      # 4. b2
            k = b2 >> 6                                             #    image-distance bytes
            if far == 0:                                            # 5. F = 0
                distance = b2 & 63
                for i in range(k):
                    distance += reader.byte() << (6 + 8 * i)
            else:                                                   # 6. F = 1
                o += (b2 & 31) << 12
                distance = 0
                for i in range(k):
                    distance += reader.byte() << (8 * i)
                if (b2 >> 5) & 1:
                    o += reader.byte() << 17
            length = ell + beta                                     # L = l + beta

            if distance == 0:
                # §3.4 Copy within the image, from d = o + 1 units back.
                d = o + 1
                if d > n:
                    raise Rejection(MATCH_BEFORE_START, reader.item)
                if n + length > n_units:
                    raise Rejection(MATCH_PAST_END, reader.item)
                units += _copy_back(units, n, d, length, unit_size)
            else:
                # §3.5 Copy from image x = id - D.
                if distance > header.head or distance > header.id - base:
                    raise Rejection(REF_DISTANCE, reader.item)
                if n + length > n_units:
                    raise Rejection(MATCH_PAST_END, reader.item)
                x = header.id - distance
                while True:
                    source = resolve(x, header.type, o, length, reader.item)    # §4.3
                    if source is not None:
                        break
                    yield (x, reader.item)                                       # §4.5
                # Units o to o + L - 1 of the same pass of image x.
                start = o * unit_size
                units += source[pass_index][start:start + length * unit_size]
            n += length
        passes.append(bytes(units))
    if reader.pos != len(data):                                     # §3.6
        raise Rejection(TRAILING, reader.pos)
    return passes


def _copy_back(units: bytearray, n: int, d: int, length: int, unit_size: int) -> bytes:
    """§3.4: the `length` units whose i-th is a copy of unit n - d + i of the list as it stands
    when that unit is appended. When d < length the copy overlaps its own output, so the units
    repeat with period d."""
    start = (n - d) * unit_size
    if d >= length:
        return bytes(units[start:start + length * unit_size])
    period = bytes(units[start:n * unit_size])                      # the last d units
    repeats = -(-length // d)
    return (period * repeats)[:length * unit_size]


# ---------------------------------------------------------------------------------------------
# §5 Output


def request_problem(header: Header, out_type: int,
                    palette: Optional[Sequence[int]]) -> Optional[str]:
    """§5.3: describe an error in the request, or return None. The palette matters only for
    RGB32 output from a palette type (IC11)."""
    if out_type not in OFFERED_OUTPUTS[header.type]:
        name = TYPE_NAMES.get(out_type, str(out_type))
        return (f"output type {name} is not offered for a "
                f"{TYPE_NAMES[header.type]} stream")
    if header.type in PALETTE_TYPES and out_type == RGB32:
        if palette is None or len(palette) < 2:
            return "RGB32 output from a palette type needs a palette of at least 2 entries"
    return None


def _expand5(c: int) -> int:
    """§5.2: x(c) = (c << 3) | (c >> 2)."""
    return (c << 3) | (c >> 2)


# §5.2 RGB16 to RGB32, for every 16-bit value v.
_RGB16_TO_RGB32 = [
    bytes((_expand5(v & 31), _expand5((v >> 5) & 31), _expand5((v >> 10) & 31), 0))
    for v in range(1 << 16)
]


def _palette_indices(stream_type: int, unit: int) -> list:
    """§2.2: the p indices packed in a palette unit, in pixel order."""
    if stream_type == PLT1_LE:
        return [(unit >> i) & 1 for i in range(8)]            # low bit first
    if stream_type == PLT1_BE:
        return [(unit >> (7 - i)) & 1 for i in range(8)]      # high bit first
    if stream_type == PLT4_LE:
        return [unit & 15, unit >> 4]                         # low nibble first
    if stream_type == PLT4_BE:
        return [unit >> 4, unit & 15]                         # high nibble first
    return [unit]                                             # PLT8


def _palette_colour(entry: int) -> bytes:
    """§5.2: entry e as the 4 bytes e & 255, (e >> 8) & 255, (e >> 16) & 255, 0."""
    return bytes((entry & 255, (entry >> 8) & 255, (entry >> 16) & 255, 0))


def convert(header: Header, passes: Sequence[bytes], out_type: int,
            palette: Optional[Sequence[int]] = None) -> bytes:
    """§5.2: the output of a decoded image, rows in storage order (§5.1).

    RGB16 output is little-endian 16-bit values (§8.4). XXXA output is in a buffer the decoder
    creates, so its first three bytes are 0 (IC10). The request must have passed
    request_problem().
    """
    t = header.type
    units = passes[0]
    if t in PALETTE_TYPES:
        if out_type == t:
            return units                                      # the unit's byte
        # RGB32: for PLT1 entry i; for PLT4 and PLT8 entry i mod P.
        count = len(palette)
        per_byte = []
        for unit in range(256):
            colours = []
            for i in _palette_indices(t, unit):
                entry = palette[i] if t in (PLT1_LE, PLT1_BE) else palette[i % count]
                colours.append(_palette_colour(entry))
            per_byte.append(b"".join(colours))
        return b"".join([per_byte[u] for u in units])
    if t == RGB16:
        values = struct.unpack(f">{len(units) // 2}H", units)    # v: high byte first (§3.1)
        if out_type == RGB16:
            return struct.pack(f"<{len(values)}H", *values)       # little-endian (§8.4)
        return b"".join([_RGB16_TO_RGB32[v] for v in values])
    if t == RGB24 and out_type == RGB24:
        return units                                          # B, G, R
    if t in (RGB24, RGB32, RGBA):
        out = bytearray(len(units) // 3 * 4)                  # B, G, R, then 0 or A
        out[0::4] = units[0::3]
        out[1::4] = units[1::3]
        out[2::4] = units[2::3]
        if t == RGBA:
            out[3::4] = passes[1]                             # A from the alpha pass
        return bytes(out)
    if t == A8 and out_type == A8:
        return units
    # XXXA as XXXA, A8 as RGB32: 0, 0, 0, then the unit.
    out = bytearray(len(units) * 4)
    out[3::4] = units
    return bytes(out)


# ---------------------------------------------------------------------------------------------
# §4 Sessions

PENDING, STORED, FAILED = "pending", "stored", "failed"     # §4.2


@dataclasses.dataclass
class Result:
    """How one submitted stream completed (§4.2, §8.4)."""

    tag: object                          # what the caller gave submit()
    status: str                          # "ok", "reject" or "error"
    header: Optional[Header] = None      # when the header met §2.3
    out_type: Optional[int] = None
    output: Optional[bytes] = None       # "ok": the output of §5.2, rows in storage order
    code: Optional[str] = None           # "reject": the code of §7.4
    offset: Optional[int] = None         # "reject": the offset of §7.4
    message: Optional[str] = None        # "error": the error in the request (§5.3)

    @property
    def id(self) -> Optional[int]:
        return self.header.id if self.header else None


@dataclasses.dataclass
class _Image:
    """A received id (§4.2)."""

    header: Header
    state: str = PENDING
    passes: Optional[list] = None        # a stored image's units, None once freed (§4.6)

    @property
    def size(self) -> int:
        return sum(len(p) for p in self.passes) if self.passes else 0


@dataclasses.dataclass
class _Job:
    """A stream being decoded."""

    seq: int                             # arrival order
    tag: object
    header: Header
    out_type: int
    palette: Optional[Sequence[int]]
    steps: Optional[Generator] = None    # decode_payload()
    waiting_for: Optional[int] = None    # x, while the stream is pending on it (§4.5)
    wait_item: int = 0                   # the offset of that match's control byte


class Session:
    """The streams of one GLZ session, decoded in the order they arrive (§4.1).

    base:            the session's base id b (§4.1); 0 for a new session.
    max_pixels:      the size limit of §2.5, on W * H (IC4); None for no limit.
    retention_limit: the retention limit of §4.6, in bytes of stored units (IC12); None for no
                     limit.

    Copies whose image has not settled wait (§4.5) until it settles or finish() is called,
    with no other bound (IC8).
    """

    def __init__(self, base: int = 0, max_pixels: Optional[int] = DEFAULT_MAX_PIXELS,
                 retention_limit: Optional[int] = None):
        if base < 0:
            raise ValueError("the base id is not negative")
        self.base = base                     # b
        self.max_pixels = max_pixels
        self.retention_limit = retention_limit
        self.mark = base - 1                 # m, §4.4: b - 1 while b is not settled
        self.release_bound = base            # R, §4.4: starts at b
        self._images = {}                    # received ids at or above R -> _Image
        self._waiting = {}                   # x -> jobs pending on x (§4.5)
        self._retained = 0                   # bytes of stored units kept (§4.6)
        self._seq = 0
        self._wakeups = collections.deque()  # (job, x settled as stored?) still to apply
        self._results = []                   # results of the current call

    # --- public interface ---------------------------------------------------------------

    def submit(self, stream: bytes, out_type: Optional[int] = None,
               palette: Optional[Sequence[int]] = None, tag: object = None,
               request_error: Optional[str] = None) -> list:
        """Decode the next stream of the session.

        out_type is the output type of §5.2 (None: the stream's own type); palette the palette
        entries for RGB32 output from a palette type. request_error is an error in the request
        the caller has found itself (for example a palette file of the wrong length); it is
        reported as §5.3 says. Returns the Results of the streams that completed: this one,
        unless it waits (§4.5), and then any earlier ones it let complete (IC15).
        """
        self._results = []
        self._seq += 1
        self._start(self._seq, stream, out_type, palette, tag, request_error)
        self._apply_wakeups()
        return self._results

    def finish(self) -> list:
        """End the session (§4.5): the streams still pending are rejected with `ref-missing`
        one at a time, the earliest to arrive first, and the queue is run after each."""
        self._results = []
        while self._waiting:
            jobs = [job for jobs in self._waiting.values() for job in jobs]
            job = min(jobs, key=lambda j: j.seq)
            self._waiting[job.waiting_for].remove(job)
            if not self._waiting[job.waiting_for]:
                del self._waiting[job.waiting_for]
            self._complete_rejected(job, Rejection(REF_MISSING, job.wait_item))
            self._apply_wakeups()
        return self._results

    def pending_ids(self) -> list:
        """The ids received and not settled (§4.2)."""
        return sorted(i for i, image in self._images.items() if image.state == PENDING)

    # --- §4.2 Receiving a stream -----------------------------------------------------------

    def _start(self, seq, stream, out_type, palette, tag, request_error):
        try:
            header = parse_header(stream)                               # §2.3
        except Rejection as rejection:
            self._results.append(Result(tag, "reject", code=rejection.code,
                                        offset=rejection.offset))
            return                                                      # nothing changes
        if out_type is None:
            out_type = header.type                                      # §8.4
        if self._was_received(header.id):                               # §4.2
            self._results.append(Result(tag, "reject", header, out_type, code=BAD_ID,
                                        offset=21))
            return                                                      # nothing changes
        self._images[header.id] = _Image(header)                        # received, pending
        job = _Job(seq, tag, header, out_type, palette)

        # §2.5: a size limit, after §2.3 and §4.2, before anything is allocated (§4.2, SQ4).
        if self.max_pixels is not None and header.width * header.height > self.max_pixels:
            self._complete_rejected(job, Rejection(SIZE, 9))
            return
        # §5.3: an error in the request, after §2.3, §4.2 and §2.5 and before the payload.
        problem = request_error or request_problem(header, out_type, palette)
        if problem is not None:
            self._settle(header.id, FAILED)
            self._results.append(Result(tag, "error", header, out_type, message=problem))
            return
        job.steps = decode_payload(stream, header, self.base, self._resolve)
        self._advance(job)

    def _was_received(self, image_id: int) -> bool:
        """§4.2: an id below b, or one already received. Every id from b to m is received, and
        R <= m + 1, so the ids below R that were freed are covered by `image_id <= mark`
        (IC18)."""
        return image_id < self.base or image_id <= self.mark or image_id in self._images

    # --- §4.3 Resolving a copy from another image --------------------------------------------

    def _resolve(self, x: int, stream_type: int, o: int, length: int, item: int):
        if x < self.release_bound:                                       # condition 1
            raise Rejection(REF_RELEASED, item)
        image = self._images.get(x)
        if image is None or image.state == PENDING:                      # condition 2
            return None
        if image.state == FAILED:                                        # condition 3
            raise Rejection(REF_MISSING, item)
        if image.header.type != stream_type:                             # condition 4
            raise Rejection(REF_TYPE, item)
        if o + length > image.header.units:                              # condition 5
            raise Rejection(REF_PAST_END, item)
        if image.passes is None:                       # §4.6: after conditions 1-5 (SQ5)
            raise Rejection(WINDOW, item)
        return image.passes

    # --- Running a stream, §4.5 waiting ------------------------------------------------------

    def _advance(self, job: _Job):
        """Run the stream until it completes or waits."""
        try:
            x, item = next(job.steps)
        except StopIteration as done:
            self._complete_stored(job, done.value)
        except Rejection as rejection:
            self._complete_rejected(job, rejection)
        else:
            job.waiting_for, job.wait_item = x, item
            self._waiting.setdefault(x, []).append(job)

    def _apply_wakeups(self):
        """§4.5: run the queue. When an id settles, the streams pending on it join the end of
        the queue in arrival order; the stream at the head is resumed (§4.3 again from
        condition 1) or rejected (`ref-missing`, without condition 1), and run until it
        completes or is pending again, before the next is taken (IC7, SQ3)."""
        while self._wakeups:
            job, stored = self._wakeups.popleft()
            job.waiting_for = None
            if stored:
                self._advance(job)                       # §4.5: §4.3 again from condition 1
            else:
                self._complete_rejected(job, Rejection(REF_MISSING, job.wait_item))

    def _complete_stored(self, job: _Job, passes: list):
        output = convert(job.header, passes, job.out_type, job.palette)
        image = self._images[job.header.id]
        image.passes = passes
        self._retained += image.size
        self._settle(job.header.id, STORED)
        self._results.append(Result(job.tag, "ok", job.header, job.out_type, output=output))

    def _complete_rejected(self, job: _Job, rejection: Rejection):
        if job.steps is not None:
            job.steps.close()
        self._settle(job.header.id, FAILED)
        self._results.append(Result(job.tag, "reject", job.header, job.out_type,
                                    code=rejection.code, offset=rejection.offset))

    # --- §4.2 Settling, §4.4 release, §4.6 retention ----------------------------------------

    def _settle(self, image_id: int, state: str):
        image = self._images[image_id]
        image.state = state
        if state == FAILED:
            image.passes = None
        self._advance_mark()                          # §4.4: R moves before any resumes (SQ2)
        self._enforce_retention()                                        # §4.6
        for job in sorted(self._waiting.pop(image_id, []), key=lambda j: j.seq):
            self._wakeups.append((job, state == STORED))                 # §4.5

    def _advance_mark(self):
        """§4.4: m is the largest id such that every id from b to m is settled. Whenever m
        grows, R becomes max(R, m - h_m), with m's new value only (SQ1); ids below R are
        released and their images freed."""
        old_mark = self.mark
        while True:
            following = self._images.get(self.mark + 1)
            if following is None or following.state == PENDING:
                break
            self.mark += 1
        if self.mark == old_mark:
            return
        bound = max(self.release_bound, self.mark - self._images[self.mark].header.head)
        for released in range(self.release_bound, bound):
            image = self._images.pop(released)
            self._retained -= image.size
        self.release_bound = bound

    def _enforce_retention(self):
        """§4.6: past the limit, free stored images, lowest id first."""
        if self.retention_limit is None:
            return
        for image_id in sorted(self._images):
            if self._retained <= self.retention_limit:
                break
            image = self._images[image_id]
            if image.state == STORED and image.passes is not None:
                self._retained -= image.size
                image.passes = None


# ---------------------------------------------------------------------------------------------
# §8.4 Command-line contract

USAGE = "usage: glzdec.py decode [--base <id>] [--max-pixels <n>] <list> <out-dir>"


class UsageError(Exception):
    """A usage or I/O error: exit status 4 (§8.4)."""


def parse_type(token: str) -> Optional[int]:
    """§8.4: an output type, as a number of §2.2 in decimal digits or its name in any case.
    Returns None when the token names no type of §2.2 (an error in the request)."""
    if token.isascii() and token.isdigit():
        value = int(token)
        return value if value in TYPE_NAMES else None
    for value, name in TYPE_NAMES.items():
        if token.upper() == name:
            return value
    return None


@dataclasses.dataclass
class ListEntry:
    """One line of the list (§8.4): `<stream> [<as-type> [<palette>]]`."""

    stream: bytes
    out_type: Optional[int] = None
    palette: Optional[list] = None
    request_error: Optional[str] = None


def _read_file(path: str) -> bytes:
    try:
        with open(path, "rb") as handle:
            return handle.read()
    except OSError as error:
        raise UsageError(f"cannot read {path}: {error.strerror or error}") from error


def read_list(path: str) -> list:
    """§8.4: read the list and every file it names, before anything is decoded. Paths are
    relative to the current directory, a line of white space only is skipped, and a line of
    more than three fields is a usage error; lines end at "\n" (IC2). A palette is kept
    whatever the output type, and one whose length is not a multiple of 4 is an error in the
    request even when the output type does not use it."""
    text = _read_file(path).decode("utf-8", errors="surrogateescape")
    entries = []
    for line_number, line in enumerate(text.split("\n"), 1):     # a "\r" is white space
        fields = line.split()
        if not fields:
            continue
        if len(fields) > 3:
            raise UsageError(f"{path}:{line_number}: more than 3 fields")
        entry = ListEntry(_read_file(fields[0]))
        if len(fields) >= 2:
            entry.out_type = parse_type(fields[1])
            if entry.out_type is None:
                entry.request_error = f"{fields[1]} is not an output type"
        if len(fields) == 3:
            data = _read_file(fields[2])
            if len(data) % 4 != 0:
                entry.request_error = entry.request_error or (
                    f"palette {fields[2]} has {len(data)} bytes, not a multiple of 4")
            else:
                entry.palette = list(struct.unpack(f"<{len(data) // 4}I", data))
        entries.append(entry)
    return entries


# §8.4: the largest value of --base.
MAX_BASE = 2**64 - 1


def _parse_count(option: str, token: Optional[str], maximum: Optional[int] = None) -> int:
    """A value in decimal digits (ASCII), at most maximum; anything else is a usage error."""
    if token is None or not (token.isascii() and token.isdigit()):
        raise UsageError(f"{option} needs a value in decimal digits\n{USAGE}")
    value = int(token)
    if maximum is not None and value > maximum:
        raise UsageError(f"{option} is above {maximum}\n{USAGE}")
    return value


def parse_arguments(argv: Sequence[str]):
    """§8.4: `decode [--base <id>] <list> <out-dir>`, with glz-py's `--max-pixels <n>` (IC4).
    Options come before <list>, each at most once, and the value of --base is in decimal
    digits from 0 to 2**64 - 1; anything else is a usage error (IC16, SQ9). Returns (base,
    max_pixels, list path, output directory)."""
    if not argv or argv[0] != "decode":
        raise UsageError(USAGE)
    limits = {"--base": MAX_BASE, "--max-pixels": None}
    options = {}
    arguments = list(argv[1:])
    while arguments and arguments[0].startswith("--"):
        option = arguments.pop(0)
        if option not in limits:
            raise UsageError(f"unknown option {option}\n{USAGE}")
        if option in options:
            raise UsageError(f"{option} given twice\n{USAGE}")
        value = arguments.pop(0) if arguments else None
        options[option] = _parse_count(option, value, limits[option])
    # An option after <list> (or any argument that begins with "--" there) is a usage error.
    if len(arguments) != 2 or any(argument.startswith("--") for argument in arguments):
        raise UsageError(USAGE)
    base = options.get("--base", 0)
    max_pixels = options.get("--max-pixels", DEFAULT_MAX_PIXELS) or None
    return base, max_pixels, arguments[0], arguments[1]


def run(argv: Sequence[str], out=sys.stdout) -> int:
    """§8.4: decode the session the list gives, print a status line for each stream as it
    completes, and write each output to <out-dir>/<k>.raw before its line (IC15). A stream
    that is not decoded writes no file (IC14)."""
    try:
        base, max_pixels, list_path, out_dir = parse_arguments(argv)
        entries = read_list(list_path)
        os.makedirs(out_dir, exist_ok=True)
        session = Session(base=base, max_pixels=max_pixels)

        def report(results: Iterable[Result]):
            for result in results:
                k = result.tag
                if result.status == "ok":
                    path = os.path.join(out_dir, f"{k}.raw")
                    try:
                        with open(path, "wb") as handle:
                            handle.write(result.output)
                    except OSError as error:
                        raise UsageError(f"cannot write {path}: {error.strerror}") from error
                    line = f"{k} ok {result.id}"
                elif result.status == "reject":
                    line = f"{k} reject {result.code} {result.offset}"
                else:
                    line = f"{k} error {result.message}"
                out.write(line + "\n")
                out.flush()

        for k, entry in enumerate(entries):
            report(session.submit(entry.stream, entry.out_type, entry.palette, tag=k,
                                  request_error=entry.request_error))
        report(session.finish())
        return 0
    except UsageError as error:
        sys.stderr.write(f"glzdec: {error}\n")
        return 4
    except OSError as error:
        sys.stderr.write(f"glzdec: {error}\n")
        return 4


def main() -> int:
    return run(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
