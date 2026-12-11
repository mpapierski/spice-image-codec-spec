#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
# Copyright (c) 2026 the lz-py authors.
#
# A decoder for SPICE LZ image streams, written in a clean room from
# "SPICE LZ image streams: decoder specification", draft 0.7, 2026-12-10
# (spec/lz-decoder-spec.md, SHA-256 2c1664e51d025fcc51843539586d5ce9b884a1ae0cb21ff317dfd8d12c23d877).
#
# It is deliberately naive: each function follows one section of the
# specification, step by step, and the comments name the section and rule.
# PROVENANCE.md maps every requirement of the specification to the lines
# below, and lists the implementation choices (IC1, IC2, ...).
#
# Standard library only. Python 3 integers have no bounds, so every value is
# exact, as spec §1.1 requires: nothing here wraps around.

"""Decoder for SPICE LZ image streams (spec draft 0.7).

Library use:

    import lzdec
    image = lzdec.decode(stream_bytes, out_type=None, palette=None)
    image.data      # the output of spec §4.3, rows in storage order (§4.2)
    image.top_down  # the header's top_down word (§4.2)

Command line (spec §7.5):

    lzdec.py decode <in.lz> <out.raw> [<as-type> [<palette.bin>]]
"""

import re
import sys

__all__ = [
    "decode",
    "read_header",
    "Header",
    "Image",
    "LzError",
    "LzReject",
    "LzSizeRefusal",
    "LzRequestError",
    "SPICE_SIZE_LIMIT",
    "TYPE_NAMES",
    "main",
]


# ---------------------------------------------------------------------------
# §2.1 Fields, §2.2 Types
# ---------------------------------------------------------------------------

HEADER_SIZE = 28            # §2.1: "A stream starts with 7 words (28 bytes)"
MAGIC = 0x20205A4C          # §2.1 offset 0
VERSION = 0x00010001        # §2.1 offset 4 (major 1, minor 1)

# §2.2 type numbers
PLT1_LE = 1
PLT1_BE = 2
PLT4_LE = 3
PLT4_BE = 4
PLT8 = 5
RGB16 = 6
RGB24 = 7
RGB32 = 8
RGBA = 9
XXXA = 10
A8 = 11

# §2.2 names, used by the command line (§7.5 "as a number of §2.2 or its name")
TYPE_NAMES = {
    PLT1_LE: "PLT1_LE",
    PLT1_BE: "PLT1_BE",
    PLT4_LE: "PLT4_LE",
    PLT4_BE: "PLT4_BE",
    PLT8: "PLT8",
    RGB16: "RGB16",
    RGB24: "RGB24",
    RGB32: "RGB32",
    RGBA: "RGBA",
    XXXA: "XXXA",
    A8: "A8",
}

# §2.2: "Types 1-5 are the palette types. For them, p is the number of pixels
# per byte: 8, 8, 2, 2, 1."
PIXELS_PER_BYTE = {
    PLT1_LE: 8,
    PLT1_BE: 8,
    PLT4_LE: 2,
    PLT4_BE: 2,
    PLT8: 1,
}

# §2.3 rule 8: "b is 2 for RGB16, 3 for RGB24, 4 for RGB32, RGBA and XXXA,
# and 1 for A8".
BYTES_PER_PIXEL = {
    RGB16: 2,
    RGB24: 3,
    RGB32: 4,
    RGBA: 4,
    XXXA: 4,
    A8: 1,
}


def is_palette_type(t):
    """§2.2: types 1 to 5 are the palette types."""
    return t in PIXELS_PER_BYTE


# ---------------------------------------------------------------------------
# Errors: rejections (§6.4), size refusals (§2.5) and request errors (§4.4)
# ---------------------------------------------------------------------------

class LzError(Exception):
    """Base class of everything this decoder reports instead of an image."""


class LzReject(LzError):
    """The stream is not valid (§6.1). code and offset are those of §6.4."""

    def __init__(self, code, offset):
        LzError.__init__(self, "reject %s %d" % (code, offset))
        self.code = code
        self.offset = offset


class LzSizeRefusal(LzError):
    """The image is over this decoder's size limit (§2.5). Not a rejection:
    the stream may be valid. Reported with code "size" at offset 20 (§6.4)."""

    def __init__(self, size, limit):
        LzError.__init__(self, "reject size 20")
        self.code = "size"
        self.offset = 20
        self.size = size
        self.limit = limit


class LzRequestError(LzError):
    """An error in the request (§4.4): an output type not offered for the
    stream's type, or a missing or unusable palette."""


# ---------------------------------------------------------------------------
# §1.2 Bytes and words
# ---------------------------------------------------------------------------

def read_word(data, offset):
    """§1.2: a word is 4 bytes read as an unsigned 32-bit integer, most
    significant byte first."""
    return ((data[offset] << 24)
            + (data[offset + 1] << 16)
            + (data[offset + 2] << 8)
            + data[offset + 3])


def as_signed(word):
    """§1.2: a word is read as a signed value by subtracting 2^32 when it is
    2^31 or more."""
    if word >= 2 ** 31:
        return word - 2 ** 32
    return word


def ceil_div(a, b):
    """ceil(a / b) for a >= 0 and b > 0, in exact integers (§1.1)."""
    return (a + b - 1) // b


# ---------------------------------------------------------------------------
# §2 Header
# ---------------------------------------------------------------------------

class Header(object):
    """The fields of §2.1, with T, W, H and S read signed (§2.1 table)."""

    def __init__(self, magic, version, type, width, height, stride, top_down):
        self.magic = magic
        self.version = version
        self.type = type            # T
        self.width = width          # W
        self.height = height        # H
        self.stride = stride        # S
        self.top_down = top_down    # unsigned word, not checked (§2.3)

    def __repr__(self):
        return ("Header(type=%d, width=%d, height=%d, stride=%d, top_down=%d)"
                % (self.type, self.width, self.height, self.stride,
                   self.top_down))


def read_header(data):
    """Read the header of §2.1 and validate it by §2.3, in the order of §2.3:
    the first rule that holds is the one reported (§6.4)."""
    # §2.3 rule 1: fewer than 28 bytes are available.  §6.4: truncated, 0.
    if len(data) < HEADER_SIZE:
        raise LzReject("truncated", 0)

    # §2.1 Fields
    magic = read_word(data, 0)
    version = read_word(data, 4)
    t = as_signed(read_word(data, 8))
    w = as_signed(read_word(data, 12))
    h = as_signed(read_word(data, 16))
    s = as_signed(read_word(data, 20))
    top_down = read_word(data, 24)

    # §2.3 rule 2: magic is not 0x20205A4C.  §6.4: magic, 0.
    if magic != MAGIC:
        raise LzReject("magic", 0)
    # §2.3 rule 3: version is not 0x00010001.  §6.4: version, 4.
    if version != VERSION:
        raise LzReject("version", 4)
    # §2.3 rule 4: T, read signed, is not between 1 and 11.  §6.4: type, 8.
    if t < 1 or t > 11:
        raise LzReject("type", 8)
    # §2.3 rule 5: W, read signed, is negative; then H; then S.
    # §6.4: width 12, height 16, stride 20.
    if w < 0:
        raise LzReject("width", 12)
    if h < 0:
        raise LzReject("height", 16)
    if s < 0:
        raise LzReject("stride", 20)
    # §2.3 rule 6: W = 0 or H = 0.  §6.4: empty, 12 if W = 0, else 16.
    if w == 0:
        raise LzReject("empty", 12)
    if h == 0:
        raise LzReject("empty", 16)
    if is_palette_type(t):
        # §2.3 rule 7: for a palette type, S != ceil(W/p).  §6.4: stride, 20.
        p = PIXELS_PER_BYTE[t]
        if s != ceil_div(w, p):
            raise LzReject("stride", 20)
    else:
        # §2.3 rule 8: for any other type, S != W * b, computed without
        # overflow (exact integers, §1.1).  §6.4: stride, 20.
        b = BYTES_PER_PIXEL[t]
        if s != w * b:
            raise LzReject("stride", 20)
    # §2.3: "top_down is not checked."
    return Header(magic, version, t, w, h, s, top_down)


def unit_count(header):
    """§2.4: N = S * H for a palette type, W * H otherwise."""
    if is_palette_type(header.type):
        return header.stride * header.height
    return header.width * header.height


# §2.5 (informative table): spice-common's limit, S * H <= 2^30 - 1.
SPICE_SIZE_LIMIT = 2 ** 30 - 1


def check_size_limit(header, max_size):
    """§2.5: a decoder MAY refuse an image larger than a limit it documents.
    This decoder's limit is on S * H (IC4). max_size None means no limit."""
    if max_size is None:
        return
    size = header.stride * header.height
    if size > max_size:
        raise LzSizeRefusal(size, max_size)


# ---------------------------------------------------------------------------
# §4.3, §4.4 Output types offered, and the request
# ---------------------------------------------------------------------------

# §4.3 table: for each stream type, the output types it may be asked for.
OFFERED = {
    PLT1_LE: (PLT1_LE, RGB32),
    PLT1_BE: (PLT1_BE, RGB32),
    PLT4_LE: (PLT4_LE, RGB32),
    PLT4_BE: (PLT4_BE, RGB32),
    PLT8: (PLT8, RGB32),
    RGB16: (RGB16, RGB32),
    RGB24: (RGB24, RGB32),
    RGB32: (RGB32,),
    RGBA: (RGBA,),
    XXXA: (XXXA,),
    A8: (A8, RGB32),
}


def output_type_number(out_type):
    """Turn a requested output type (a number of §2.2, or its name) into a
    number of §2.2, or None when it is not a type of §2.2 (§7.5)."""
    if isinstance(out_type, bool):
        return None
    if isinstance(out_type, int):
        if out_type in TYPE_NAMES:
            return out_type
        return None
    if isinstance(out_type, str):
        for number in TYPE_NAMES:
            if TYPE_NAMES[number] == out_type:
                return number
        return None
    return None


def palette_entries(palette):
    """The palette as a list of 32-bit entries. Bytes are read as
    little-endian 32-bit entries (§7.5); a length that is not a multiple of 4
    is an error in the request (§7.5). A sequence of integers is used as it
    is (IC6)."""
    if palette is None:
        return None
    if isinstance(palette, (bytes, bytearray, memoryview)):
        raw = bytes(palette)
        if len(raw) % 4 != 0:
            raise LzRequestError(
                "the palette's length, %d bytes, is not a multiple of 4"
                % len(raw))
        entries = []
        for i in range(0, len(raw), 4):
            entries.append(raw[i]
                           + (raw[i + 1] << 8)
                           + (raw[i + 2] << 16)
                           + (raw[i + 3] << 24))
        return entries
    entries = []
    for e in palette:
        if isinstance(e, bool) or not isinstance(e, int) or e < 0 or e >= 2 ** 32:
            raise LzRequestError("a palette entry is not a 32-bit value: %r"
                                 % (e,))
        entries.append(e)
    return entries


def check_request(header, out_type, palette):
    """§4.4: check the request against the stream's type. Returns the output
    type's number and the palette's entries (or None)."""
    # §7.5: "omitted, it is the stream's own type."
    if out_type is None:
        number = header.type
    else:
        number = output_type_number(out_type)
        # §7.5: a number or name that is not a type of §2.2 is an output
        # type not offered: an error in the request.
        if number is None:
            raise LzRequestError("%r is not an output type of spec §2.2"
                                 % (out_type,))
    entries = palette_entries(palette)
    # §4.4: an output type the decoder does not offer for the stream's type.
    if number not in OFFERED[header.type]:
        raise LzRequestError("%s streams cannot be decoded as %s"
                             % (TYPE_NAMES[header.type], TYPE_NAMES[number]))
    # §4.4: RGB32 from a palette type without a palette of at least 2
    # entries.
    if is_palette_type(header.type) and number == RGB32:
        if entries is None or len(entries) < 2:
            raise LzRequestError(
                "RGB32 output from a palette type needs a palette of at "
                "least 2 entries")
    return number, entries


# ---------------------------------------------------------------------------
# §3 Payload
# ---------------------------------------------------------------------------

def read_unit(data, pos, unit_size):
    """§4.1: one unit of a literal run, from its bytes at data[pos:].
    1: a byte u.  2: an RGB16 value v, whose bytes are v >> 8, then v & 255.
    3: three bytes B, G, R."""
    if unit_size == 1:
        return data[pos]
    if unit_size == 2:
        return (data[pos] << 8) + data[pos + 1]
    return (data[pos], data[pos + 1], data[pos + 2])


def decode_payload(data, pos, n_units, unit_size, k):
    """Decode one payload of §3 that codes n_units units (N) of unit_size
    bytes each, with minimum match k (§3.3 step 4), starting at data[pos].
    Returns the list of units and the position after the payload."""
    units = []          # §3.1: "a list of the units produced so far"
    n = 0               # §3.1: "let n be its length"
    end = len(data)

    # §3.4: "After each item, if n = N the payload ends." N >= 1 (§2.4), so
    # there is at least one item.
    while n != n_units:
        # §3.1: each item starts with a control byte c.
        item = pos
        if pos >= end:
            # §3.4, §6.4: truncated, at the stream's length when the control
            # byte itself is missing.
            raise LzReject("truncated", end)
        c = data[pos]
        pos += 1

        if c < 32:
            # §3.2 Literal run of m = c + 1 units.
            m = c + 1
            # §3.2: MUST reject if n + m > N.  §6.4: literal-past-end.
            if n + m > n_units:
                raise LzReject("literal-past-end", item)
            # §3.2: "Otherwise it reads the m units, each as the bytes of
            # §4.1, and appends them."  §3.4: a missing byte is truncated.
            if pos + m * unit_size > end:
                raise LzReject("truncated", item)
            for _ in range(m):
                units.append(read_unit(data, pos, unit_size))
                pos += unit_size
            n += m
        else:
            # §3.3 Match.
            # Step 1: length field l = c >> 5, from 1 to 7. If l = 7, read
            # bytes and add each to l, until one is less than 255 (that one
            # is added too).
            length_field = c >> 5
            if length_field == 7:
                while True:
                    if pos >= end:
                        raise LzReject("truncated", item)
                    e = data[pos]
                    pos += 1
                    length_field += e
                    if e < 255:
                        break
            # Step 2: read a byte b.
            if pos >= end:
                raise LzReject("truncated", item)
            b = data[pos]
            pos += 1
            if (c & 31) == 31 and b == 255:
                # Step 3: a far match: read two more bytes h and l, and
                # d = 8192 + h * 256 + l.
                if pos + 2 > end:
                    raise LzReject("truncated", item)
                hi = data[pos]
                lo = data[pos + 1]
                pos += 2
                d = 8192 + hi * 256 + lo
            else:
                # Step 2: d = ((c & 31) << 8) + b + 1.
                d = ((c & 31) << 8) + b + 1
            # Step 4: L = l - 1 + k.
            length = length_field - 1 + k
            # §3.3: MUST reject if d > n, or if n + L > N.  §6.4: when both
            # hold, the code is match-before-start.
            if d > n:
                raise LzReject("match-before-start", item)
            if n + length > n_units:
                raise LzReject("match-past-end", item)
            # §3.3: append L units, the i-th of which is a copy of unit
            # n - d + i of the list as it stands when that unit is appended.
            for i in range(length):
                units.append(units[n - d + i])
            n += length
    return units, pos


def unit_shape(stream_type):
    """§4.1 and §3.3 step 4: the unit size in bytes and the minimum match k
    of a stream type's (only, or colour) payload."""
    if stream_type == RGB16:
        return 2, 2
    if stream_type in (RGB24, RGB32, RGBA):
        return 3, 1
    # Palette types, XXXA, A8.
    return 1, 3


def decode_units(data, header):
    """Decode the payloads that follow the header (§3, §4.5), and check that
    no byte remains after the last one (§3.4). Returns the units of the
    (colour) payload and, for RGBA, the units of the alpha payload."""
    n_units = unit_count(header)            # §2.4
    unit_size, k = unit_shape(header.type)
    units, pos = decode_payload(data, HEADER_SIZE, n_units, unit_size, k)
    alpha = None
    if header.type == RGBA:
        # §4.5: the alpha payload follows the colour payload, with its own
        # first control byte, N = W * H 1-byte units and k = 3; its
        # distances count from its own first unit.
        alpha, pos = decode_payload(data, pos, n_units, 1, 3)
    # §3.4: after the last payload, MUST reject if any bytes remain.
    # §6.4: trailing, at the first byte after the last payload.
    if pos != len(data):
        raise LzReject("trailing", pos)
    return units, alpha


# ---------------------------------------------------------------------------
# §4.3 Output
# ---------------------------------------------------------------------------

def palette_indices(stream_type, u):
    """§2.2 and §4.3: the p indices of a palette unit u, in the order of
    §2.2."""
    if stream_type == PLT1_LE:
        # 1-bit index, low bit first.
        return [(u >> j) & 1 for j in range(8)]
    if stream_type == PLT1_BE:
        # 1-bit index, high bit first.
        return [(u >> (7 - j)) & 1 for j in range(8)]
    if stream_type == PLT4_LE:
        # 4-bit index, low nibble first.
        return [u & 15, u >> 4]
    if stream_type == PLT4_BE:
        # 4-bit index, high nibble first.
        return [u >> 4, u & 15]
    # PLT8: 8-bit index.
    return [u]


def palette_entry(stream_type, entries, i):
    """§4.3: for PLT1_LE and PLT1_BE the entry is entry i (0 or 1); for PLT4
    and PLT8 it is entry i mod P."""
    if stream_type in (PLT1_LE, PLT1_BE):
        return entries[i]
    return entries[i % len(entries)]


def x5(c):
    """§4.3: x(c) = (c << 3) | (c >> 2)."""
    return (c << 3) | (c >> 2)


def make_output(header, out_type, entries, units, alpha, into):
    """§4.3: the output for each (stream type, output type) pair, per unit,
    in the order of the units: rows in storage order (§4.2)."""
    t = header.type
    out = bytearray()
    if is_palette_type(t) and out_type == t:
        # The unit's byte. N bytes.
        for u in units:
            out.append(u)
    elif is_palette_type(t) and out_type == RGB32:
        # For each of its p indices i in the order of §2.2: entry e as
        # e & 255, (e >> 8) & 255, (e >> 16) & 255, 0. N * p pixels.
        for u in units:
            for i in palette_indices(t, u):
                e = palette_entry(t, entries, i)
                out.append(e & 255)
                out.append((e >> 8) & 255)
                out.append((e >> 16) & 255)
                out.append(0)
    elif t == RGB16 and out_type == RGB16:
        # v as a 16-bit value; little-endian (§7.5, IC5).
        for v in units:
            out.append(v & 255)
            out.append(v >> 8)
    elif t == RGB16 and out_type == RGB32:
        # x(v & 31), x((v >> 5) & 31), x((v >> 10) & 31), 0.
        for v in units:
            out.append(x5(v & 31))
            out.append(x5((v >> 5) & 31))
            out.append(x5((v >> 10) & 31))
            out.append(0)
    elif t == RGB24 and out_type == RGB24:
        # B, G, R.
        for (blue, green, red) in units:
            out.append(blue)
            out.append(green)
            out.append(red)
    elif t in (RGB24, RGB32) and out_type == RGB32:
        # B, G, R, 0.
        for (blue, green, red) in units:
            out.append(blue)
            out.append(green)
            out.append(red)
            out.append(0)
    elif t == RGBA and out_type == RGBA:
        # B, G, R from the colour payload, then A from the alpha payload.
        for i in range(len(units)):
            (blue, green, red) = units[i]
            out.append(blue)
            out.append(green)
            out.append(red)
            out.append(alpha[i])
    elif t == XXXA and out_type == XXXA:
        # The fourth byte of each 4-byte pixel is the unit. Into existing
        # pixels the other three bytes are left as they are; in a buffer the
        # decoder creates, they are 0.
        if into is not None:
            for i in range(len(units)):
                into[4 * i + 3] = units[i]
            return into
        for u in units:
            out.append(0)
            out.append(0)
            out.append(0)
            out.append(u)
    elif t == A8 and out_type == A8:
        # The unit.
        for u in units:
            out.append(u)
    elif t == A8 and out_type == RGB32:
        # 0, 0, 0, then the unit.
        for u in units:
            out.append(0)
            out.append(0)
            out.append(0)
            out.append(u)
    else:
        # check_request() lets through only the pairs of §4.3.
        raise AssertionError("pair not offered: %d as %d" % (t, out_type))
    return bytes(out)


class Image(object):
    """A decoded image: the output of §4.3 and the header's fields.

    data      bytes (or the bytearray given as `into`), rows in storage order
              (§4.2): the first stored row is the bottom row when top_down
              is 0.
    top_down  the header's top_down word (§4.2: returned with the output).
    """

    def __init__(self, header, out_type, data):
        self.header = header
        self.type = header.type
        self.out_type = out_type
        self.width = header.width
        self.height = header.height
        self.stride = header.stride
        self.top_down = header.top_down
        self.data = data

    def __repr__(self):
        return ("Image(type=%s, out_type=%s, width=%d, height=%d, "
                "top_down=%d, %d bytes)"
                % (TYPE_NAMES[self.type], TYPE_NAMES[self.out_type],
                   self.width, self.height, self.top_down, len(self.data)))


def decode(data, out_type=None, palette=None, max_size=SPICE_SIZE_LIMIT,
           into=None):
    """Decode an LZ stream.

    data      the stream, bytes-like.
    out_type  the output type (§4.3): a number of §2.2, its name, or None for
              the stream's own type.
    palette   for RGB32 output from a palette type (§4.3): bytes of 32-bit
              little-endian entries, or a sequence of integers.
    max_size  this decoder's size limit on S * H (§2.5), by default SPICE's,
              2^30 - 1; None for no limit.
    into      only for XXXA streams decoded as XXXA: an existing bytearray of
              4 * W * H bytes, whose fourth byte of each pixel receives the
              unit and whose other bytes are left as they are (§4.3). It is
              written only after the whole stream has been decoded.

    Returns an Image. Raises LzReject for an invalid stream, LzSizeRefusal
    for an image over max_size, and LzRequestError for an error in the
    request. On any of these, nothing is written to `into`.
    """
    data = bytes(data)
    # §2.3 header validation.
    header = read_header(data)
    # §2.5: checked right after the header, before any output is allocated.
    check_size_limit(header, max_size)
    # §4.4: the request is checked after the header and before the payload.
    number, entries = check_request(header, out_type, palette)
    if into is not None:
        # IC7: `into` is only for XXXA as XXXA, and must be the image's size,
        # so that nothing is written outside the image (§6.1).
        if header.type != XXXA or number != XXXA:
            raise LzRequestError("decoding into existing pixels is offered "
                                 "only for XXXA streams decoded as XXXA")
        if not isinstance(into, bytearray) or len(into) != 4 * unit_count(header):
            raise LzRequestError("the existing pixels must be a bytearray of "
                                 "4 * W * H = %d bytes"
                                 % (4 * unit_count(header)))
    # §3, §4.5 payloads; §3.4 end.
    units, alpha = decode_units(data, header)
    # §4.3 output.
    return Image(header, number, make_output(header, number, entries, units,
                                             alpha, into))


# ---------------------------------------------------------------------------
# §7.5 Command-line contract
# ---------------------------------------------------------------------------

USAGE = "usage: lzdec.py decode <in.lz> <out.raw> [<as-type> [<palette.bin>]]"

EXIT_DECODED = 0
EXIT_REJECTED = 1
EXIT_REQUEST = 2
EXIT_USAGE_OR_IO = 4
EXIT_INTERNAL = 70      # IC9: not part of §7.5; a bug in this decoder.


def parse_as_type(text):
    """§7.5: <as-type> is a number of §2.2 or its name. A decimal number
    (with an optional sign) is read as a number; anything else is passed on
    as a name (IC8). Whether it is a type of §2.2 is checked with the
    request, after the header (§4.4)."""
    if re.fullmatch(r"[+-]?[0-9]+", text, flags=re.ASCII):
        return int(text)
    return text


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    if len(argv) < 3 or len(argv) > 5 or argv[0] != "decode":
        sys.stderr.write(USAGE + "\n")
        return EXIT_USAGE_OR_IO
    in_path = argv[1]
    out_path = argv[2]
    out_type = None
    if len(argv) >= 4:
        out_type = parse_as_type(argv[3])
    palette = None
    try:
        with open(in_path, "rb") as f:
            data = f.read()
        if len(argv) == 5:
            with open(argv[4], "rb") as f:
                palette = f.read()
    except OSError as e:
        sys.stderr.write("lzdec: cannot read: %s\n" % (e,))
        return EXIT_USAGE_OR_IO
    try:
        image = decode(data, out_type, palette)
    except (LzReject, LzSizeRefusal) as e:
        # §7.5: exit 1, with "reject <code> <offset>" (§6.4) on standard
        # error. A size refusal is reported as "reject size <offset>".
        sys.stderr.write("reject %s %d\n" % (e.code, e.offset))
        return EXIT_REJECTED
    except LzRequestError as e:
        # §7.5: exit 2, error in the request (§4.4); no output is written.
        sys.stderr.write("lzdec: error in the request: %s\n" % (e,))
        return EXIT_REQUEST
    try:
        with open(out_path, "wb") as f:
            f.write(image.data)
    except OSError as e:
        sys.stderr.write("lzdec: cannot write: %s\n" % (e,))
        return EXIT_USAGE_OR_IO
    return EXIT_DECODED


def run():
    try:
        status = main()
    except Exception as e:  # IC9: a bug here must not look like a decision.
        sys.stderr.write("lzdec: internal error: %r\n" % (e,))
        status = EXIT_INTERNAL
    sys.exit(status)


if __name__ == "__main__":
    run()
