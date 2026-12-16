#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
# Copyright (c) 2026 The enc-py authors
"""lzenc: a naive encoder of SPICE LZ image streams.

Written from "SPICE LZ image streams: decoder specification", draft 0.9
(SHA-256 cb91a47fdcd11888dde1a5502ff7ecc0d67a4f758ea6f151d55d1058086e206c),
and from nothing else. It follows draft 0.10 (the repository's
spec/lz-decoder-spec.md, ../../spec/ from the package; SHA-256
d9031a7f5111a3a1d074fae21822fe5f17172e4644bcd7c330a91c667a052526; cited
below as "LZ §n"), which is editorial: no rule changed, and every section
cited here has the number it had in draft 0.9. Implementation choices are
numbered ICn and recorded in PROVENANCE.md.

A stream is a header (LZ §2) and one payload, or two for RGBA (LZ §4.5), of
items (LZ §3): literal runs and matches. The encoder walks the units of a
payload in order. At each unit it looks for the longest match the format can
code (IC7, IC8); if that match is at least the minimum match length k of
LZ §3.3, it writes a match, and otherwise it adds the unit to a literal run
(IC9). It uses every item form LZ §3 offers: literal runs of 1 to 32 units,
near and far matches, and the length extension.

Command line:

    lzenc.py encode <type> <width> <height> <top_down> <in.raw> <out.lz>

<type> is a number of LZ §2.2, <top_down> 0 or 1, and <in.raw> holds the rows
in storage order, each row of the stride of LZ §2.3. Library use:
encode(type_value, width, height, top_down, raw) returns the stream.
"""

import sys

MAGIC = 0x20205A4C  # LZ §2.1
VERSION = 0x00010001  # LZ §2.1

# LZ §2.2: the types, with p (pixels per byte) for the palette types, and for
# the others the bytes per pixel b of LZ §2.3 rule 8.
PALETTE_PIXELS_PER_BYTE = {1: 8, 2: 8, 3: 2, 4: 2, 5: 1}
BYTES_PER_PIXEL = {6: 2, 7: 3, 8: 4, 9: 4, 10: 4, 11: 1}
TYPE_NAMES = {1: "PLT1_LE", 2: "PLT1_BE", 3: "PLT4_LE", 4: "PLT4_BE", 5: "PLT8",
              6: "RGB16", 7: "RGB24", 8: "RGB32", 9: "RGBA", 10: "XXXA", 11: "A8"}

# LZ §3.2: a literal run holds 1 to 32 units.
MAX_LITERAL_RUN = 32
# LZ §3.3: near distances run from 1 to 8191, far ones from 8192 to 73 727.
MAX_NEAR_DISTANCE = 8191
MAX_FAR_DISTANCE = 8192 + 255 * 256 + 255
# IC8: how many earlier positions the search tries at each unit.
MAX_CANDIDATES = 64


class EncodeError(Exception):
    """The input cannot be encoded (bad type, size, row order or raw length)."""


def stride_of(type_value, width):
    """LZ §2.3 rules 7 and 8: the only stride a valid header can give."""
    if type_value in PALETTE_PIXELS_PER_BYTE:
        p = PALETTE_PIXELS_PER_BYTE[type_value]
        return (width + p - 1) // p
    return width * BYTES_PER_PIXEL[type_value]


def minimum_match(unit_bytes):
    """LZ §3.3 step 4: k is 3 for 1-byte units, 2 for RGB16, 1 for 3-byte
    units."""
    return {1: 3, 2: 2, 3: 1}[unit_bytes]


# ---------------------------------------------------------------------------
# LZ §4.1, §4.5: the units of each payload, from the raw rows.
#
# A unit is kept as the bytes a literal run carries for it (LZ §4.1), so that
# two units are the same unit exactly when these bytes are equal, and a
# literal run is the concatenation of its units.


def payload_units(type_value, raw):
    """Return the payloads of the stream, as lists of units (bytes objects),
    each with its unit size in bytes."""
    if type_value in PALETTE_PIXELS_PER_BYTE or type_value == 11:
        # Palette types and A8: one byte a unit; a palette unit packs p
        # indices (LZ §2.2), and is carried as it is.
        return [([raw[i:i + 1] for i in range(len(raw))], 1)]
    if type_value == 6:
        # RGB16: the 16-bit value v, stored little-endian in the raw rows
        # (IC6), is carried as v >> 8 then v & 255. All 16 bits are kept,
        # bit 15 too, as the corpus's RGB16 outputs need (LZ §7.1).
        return [([bytes((raw[i + 1], raw[i])) for i in range(0, len(raw), 2)], 2)]
    if type_value == 7:
        # RGB24: B, G, R.
        return [([raw[i:i + 3] for i in range(0, len(raw), 3)], 3)]
    if type_value == 8:
        # RGB32: B, G, R of each 4-byte pixel; the unused byte is not coded.
        return [([raw[i:i + 3] for i in range(0, len(raw), 4)], 3)]
    if type_value == 9:
        # RGBA (LZ §4.5): the colour payload of B, G, R units, then the alpha
        # payload of A units.
        colour = [raw[i:i + 3] for i in range(0, len(raw), 4)]
        alpha = [raw[i + 3:i + 4] for i in range(0, len(raw), 4)]
        return [(colour, 3), (alpha, 1)]
    if type_value == 10:
        # XXXA (LZ §4.3): the unit is the fourth byte of each 4-byte pixel.
        return [([raw[i + 3:i + 4] for i in range(0, len(raw), 4)], 1)]
    raise EncodeError("type %d has no units" % type_value)


# ---------------------------------------------------------------------------
# LZ §3: items.


def write_literal_run(out, units):
    """LZ §3.2: control byte m - 1, then the m units."""
    assert 1 <= len(units) <= MAX_LITERAL_RUN
    out.append(len(units) - 1)
    for unit in units:
        out += unit


def write_length_extension(out, ell):
    """LZ §3.3 step 1: when the length field is 7, bytes follow that add up
    to ell - 7; every byte but the last is 255, and the last is below 255."""
    rest = ell - 7
    while rest >= 255:
        out.append(255)
        rest -= 255
    out.append(rest)


def write_match(out, length, distance, k):
    """LZ §3.3: a match of ``length`` units, ``distance`` units back."""
    ell = length - k + 1  # L = ell - 1 + k
    assert ell >= 1 and 1 <= distance <= MAX_FAR_DISTANCE
    field = min(ell, 7)
    if distance <= MAX_NEAR_DISTANCE:
        # Near form: d = ((c & 31) << 8) + b + 1. Its largest value has
        # c & 31 = 31 and b = 254, so it never forms the far escape.
        out.append((field << 5) | ((distance - 1) >> 8))
        if field == 7:
            write_length_extension(out, ell)
        out.append((distance - 1) & 255)
    else:
        # Far form: c & 31 = 31 and b = 255, then h and l with
        # d = 8192 + h * 256 + l.
        out.append((field << 5) | 31)
        if field == 7:
            write_length_extension(out, ell)
        out.append(255)
        out.append((distance - 8192) >> 8)
        out.append((distance - 8192) & 255)


# ---------------------------------------------------------------------------
# The search (IC7, IC8).


def find_match(units, n, positions, k):
    """Return (length, distance) of the longest match for the units from n
    on, among the earlier positions that start with the same k units; or
    (0, 0) when there is none.

    ``positions`` lists, in increasing order, every earlier position i < n
    whose k units equal units[n : n + k]. The search tries the nearest
    MAX_CANDIDATES of them within MAX_FAR_DISTANCE (IC8), and keeps the
    first of the longest (so the nearest, on a tie). A match may run past n
    and overlap its own output (LZ §3.3): the decoder copies unit n - d + i
    as it stands when unit n + i is appended, and that is units[n - d + i]
    of the input, which is checked to equal units[n + i].
    """
    total = len(units)
    best_length, best_distance = 0, 0
    tried = 0
    for i in range(len(positions) - 1, -1, -1):
        start = positions[i]
        distance = n - start
        if distance > MAX_FAR_DISTANCE or tried == MAX_CANDIDATES:
            break
        tried += 1
        length = 0
        while n + length < total and units[start + length] == units[n + length]:
            length += 1
        if length > best_length:
            best_length, best_distance = length, distance
            if n + length == total:
                break  # nothing can be longer
    return best_length, best_distance


def encode_payload(units, unit_bytes):
    """LZ §3: the items of one payload, coding exactly len(units) units."""
    k = minimum_match(unit_bytes)
    total = len(units)
    out = bytearray()
    literals = []
    index = {}  # the k units at a position -> earlier positions (IC7)

    def remember(position):
        # Make a position available to later searches.
        if position + k <= total:
            index.setdefault(tuple(units[position:position + k]), []).append(position)

    def flush_literals():
        if literals:
            write_literal_run(out, literals)
            literals.clear()

    n = 0
    while n < total:
        length, distance = 0, 0
        if n + k <= total:
            candidates = index.get(tuple(units[n:n + k]), [])
            length, distance = find_match(units, n, candidates, k)
        if length >= k:
            flush_literals()
            write_match(out, length, distance, k)
            for position in range(n, n + length):
                remember(position)
            n += length
        else:
            literals.append(units[n])
            remember(n)
            n += 1
            if len(literals) == MAX_LITERAL_RUN:
                flush_literals()
    flush_literals()
    return out


# ---------------------------------------------------------------------------
# LZ §2: the header, and the whole stream.


def encode(type_value, width, height, top_down, raw):
    """Encode one image; return the LZ stream as bytes."""
    if type_value not in TYPE_NAMES:
        raise EncodeError("type %r is not a type of LZ §2.2 (1 to 11)" % (type_value,))
    # LZ §2.3 rules 5 and 6: W and H are positive, read as signed words.
    for what, value in (("width", width), ("height", height)):
        if not 1 <= value <= 2 ** 31 - 1:
            raise EncodeError("%s %d is outside 1 .. 2^31 - 1" % (what, value))
    if top_down not in (0, 1):
        raise EncodeError("top_down must be 0 or 1 (IC5)")
    stride = stride_of(type_value, width)
    if stride > 2 ** 31 - 1:
        raise EncodeError("stride %d does not fit a signed word" % stride)
    if len(raw) != stride * height:
        raise EncodeError("raw input is %d bytes; %d rows of stride %d need %d"
                          % (len(raw), height, stride, stride * height))
    out = bytearray()
    for word in (MAGIC, VERSION, type_value, width, height, stride, top_down):
        out += word.to_bytes(4, "big")  # LZ §1.2, §2.1
    for units, unit_bytes in payload_units(type_value, bytes(raw)):
        out += encode_payload(units, unit_bytes)
    return bytes(out)


# ---------------------------------------------------------------------------
# Command line (README "The encoders"; IC1).

USAGE = "usage: lzenc.py encode <type> <width> <height> <top_down> <in.raw> <out.lz>"


def parse_number(text, what):
    if not text.isdigit() or not text.isascii():
        raise EncodeError("%s %r is not a decimal number" % (what, text))
    return int(text)


def main(argv):
    if len(argv) != 7 or argv[0] != "encode":
        print(USAGE, file=sys.stderr)
        return 2
    _, type_text, width_text, height_text, top_down_text, in_path, out_path = argv
    try:
        type_value = parse_number(type_text, "type")
        width = parse_number(width_text, "width")
        height = parse_number(height_text, "height")
        top_down = parse_number(top_down_text, "top_down")
        with open(in_path, "rb") as f:
            raw = f.read()
        stream = encode(type_value, width, height, top_down, raw)
        with open(out_path, "wb") as f:
            f.write(stream)
    except (EncodeError, OSError) as e:
        print("lzenc: %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
