#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
# Copyright (c) 2026 The enc-py authors
"""glzenc: a naive encoder of SPICE GLZ image streams.

Written from "SPICE GLZ image streams: decoder specification", draft 0.6
(SHA-256 f8f96202af868b2043df72ac48ce185cb17e313f99f86614ca9a4d2e315347b3),
and from nothing else. It follows draft 0.7 (the repository's
spec/glz-decoder-spec.md, ../../spec/ from the package; SHA-256
f7906fb335c7c28f0ecfc1afc3b9ed39f4ae85d15c3d9d3a140ea805b3d81082; cited
below as "GLZ §n"), which is editorial: no rule changed, and every section
cited here has the number it had in draft 0.6. Implementation choices are
numbered ICn and recorded in PROVENANCE.md.

A session (GLZ §4) is a sequence of images. The encoder gives the images the
ids 0, 1, 2, ... in coding order (IC12) and writes for each image a stream
whose header gives its id and a window head distance h of 0 (GLZ §2.1,
IC23). Each pass of the payload (GLZ §2.4) is coded with literal runs and
matches (GLZ §3.2, §3.3), as in LZ. At each unit the encoder takes the
longest match it finds earlier in the same image (IC26), and codes it in its
shortest form (IC27).

Copies only within the image (IC22). GLZ also lets a match copy from an
earlier image of the session (GLZ §3.5). This encoder never does: it does
not search earlier images, and every match it writes copies from the image
being coded (image distance D = 0, GLZ §3.4). The package README (Updates,
2026-12-15) asks for this, because GLZ spec Annex B.2 lists patents whose
independent claims are directed to a server that searches a dictionary of
images already sent to the client and sends references to them in place of
pixels; one of them is in force. Copying only within the image makes no such
search. This is an engineering choice, not a legal opinion. GLZ §8.5 and
Annex B.2 of draft 0.7 record it.

Command line:

    glzenc.py encode <window> <list> <out-dir>

<list> holds one image a line, in coding order:
<encoder> <type> <width> <height> <top_down> <raw-file>. The stream of the
k-th line (from 0) goes to <out-dir>/<k>.glz. <window> and <encoder> are
checked and otherwise unused (IC24, IC25). Library use:
encode_session(window, images) returns the streams.
"""

import os
import sys

MAGIC = 0x20205A4C  # GLZ §2.1, as LZ
VERSION = 0x00010001  # GLZ §2.1, as LZ

# GLZ §2.2: the types, with p (pixels per byte) for the palette types, and for
# the others the bytes per pixel b of GLZ §2.3 rule 8.
PALETTE_PIXELS_PER_BYTE = {1: 8, 2: 8, 3: 2, 4: 2, 5: 1}
BYTES_PER_PIXEL = {6: 2, 7: 3, 8: 4, 9: 4, 10: 4, 11: 1}
TYPE_NAMES = {1: "PLT1_LE", 2: "PLT1_BE", 3: "PLT4_LE", 4: "PLT4_BE", 5: "PLT8",
              6: "RGB16", 7: "RGB24", 8: "RGB32", 9: "RGBA", 10: "XXXA", 11: "A8"}

# GLZ §3.2: a literal run holds 1 to 32 units.
MAX_LITERAL_RUN = 32
# GLZ §3.3 (informative note): o is below 2^12 in the F = 0 form and below
# 2^25 in the F = 1 form, which needs the byte y from 2^17 on.
OFFSET_LIMIT = 1 << 25
SHORT_OFFSET_LIMIT = 1 << 12
LONG_OFFSET_LIMIT = 1 << 17
# IC26: how many earlier positions the search tries at each unit.
MAX_CANDIDATES = 64
# Header field limits: unsigned words and long word (GLZ §1.2, §2.1).
WORD_LIMIT = 1 << 32
LONG_WORD_LIMIT = 1 << 64


class EncodeError(Exception):
    """The input cannot be encoded (bad list line, size or raw length)."""


def stride_of(type_value, width):
    """GLZ §2.3 rules 7 and 8: the only stride a valid header can give."""
    if type_value in PALETTE_PIXELS_PER_BYTE:
        p = PALETTE_PIXELS_PER_BYTE[type_value]
        return (width + p - 1) // p
    return width * BYTES_PER_PIXEL[type_value]


# ---------------------------------------------------------------------------
# GLZ §2.4, §3.1: the units of each pass.
#
# A unit is kept as the bytes a literal run carries for it (GLZ §3.1), so that
# two units are the same unit exactly when these bytes are equal.


def pass_units(type_value, raw):
    """Return the passes of an image, as (units, length bias beta) pairs."""
    if type_value in PALETTE_PIXELS_PER_BYTE or type_value == 11:
        # Palette types and A8: one byte a unit; a palette unit packs p
        # indices (GLZ §2.2), and is carried as it is.
        return [([raw[i:i + 1] for i in range(len(raw))], 2)]
    if type_value == 6:
        # RGB16: the 16-bit value v, stored little-endian in the raw rows
        # (IC6), is carried as v >> 8 then v & 255. All 16 bits are kept, so
        # the output is the input, as GLZ §8.1 computes the expected outputs.
        return [([bytes((raw[i + 1], raw[i])) for i in range(0, len(raw), 2)], 1)]
    if type_value == 7:
        # RGB24: B, G, R.
        return [([raw[i:i + 3] for i in range(0, len(raw), 3)], 0)]
    if type_value == 8:
        # RGB32: B, G, R of each 4-byte pixel; the unused byte is not coded.
        return [([raw[i:i + 3] for i in range(0, len(raw), 4)], 0)]
    if type_value == 9:
        # RGBA (GLZ §2.4): the colour pass of B, G, R units, then the alpha
        # pass of A units.
        colour = [raw[i:i + 3] for i in range(0, len(raw), 4)]
        alpha = [raw[i + 3:i + 4] for i in range(0, len(raw), 4)]
        return [(colour, 0), (alpha, 2)]
    if type_value == 10:
        # XXXA: the unit is the fourth byte of each 4-byte pixel, as in LZ.
        return [([raw[i + 3:i + 4] for i in range(0, len(raw), 4)], 2)]
    raise EncodeError("type %d has no units" % type_value)


class Pass:
    """The units of one pass of the image being coded, and an index of where
    each run of key_length units starts among the units already coded, for
    the search (IC26)."""

    def __init__(self, units, beta):
        self.units = units
        self.beta = beta
        self.key_length = 1 + beta  # the shortest match, L = ell + beta, ell >= 1
        self.index = {}  # key -> positions, in increasing order

    def key_at(self, position):
        return tuple(self.units[position:position + self.key_length])

    def remember(self, position):
        if position + self.key_length <= len(self.units):
            self.index.setdefault(self.key_at(position), []).append(position)


# ---------------------------------------------------------------------------
# GLZ §3.2, §3.3: items.


def write_literal_run(out, units):
    """GLZ §3.2: control byte m - 1, then the m units."""
    assert 1 <= len(units) <= MAX_LITERAL_RUN
    out.append(len(units) - 1)
    for unit in units:
        out += unit


def write_length_extension(out, ell):
    """GLZ §3.3 step 1: when the length field is 7, bytes follow that add up
    to ell - 7; every byte but the last is 255, and the last is below 255."""
    rest = ell - 7
    while rest >= 255:
        out.append(255)
        rest -= 255
    out.append(rest)


def match_form(o):
    """IC27: the form the encoder writes for offset o, the shortest: F = 0
    when o is below 2^12, F = 1 otherwise. Returns None if no form of
    GLZ §3.3 holds o."""
    if o < SHORT_OFFSET_LIMIT:
        return 0
    if o < OFFSET_LIMIT:
        return 1
    return None


def write_match(out, length, o, beta, form=None):
    """GLZ §3.3 and §3.4: a match of ``length`` units that copies from the
    image being coded, at distance d = o + 1, so with image distance D = 0
    (IC22). ``form`` (0 or 1) forces a form, for tests; by default the
    shortest is written (IC27). The fields are written in the order the
    decoder reads them; with D = 0 there are no image-distance bytes."""
    ell = length - beta  # L = ell + beta
    assert ell >= 1
    if form is None:
        form = match_form(o)
    field = min(ell, 7)
    if form == 0:
        assert o < SHORT_OFFSET_LIMIT
        out.append((field << 5) | (0 << 4) | (o & 15))  # step 2: F = 0, o's bits 0..3
        if field == 7:
            write_length_extension(out, ell)  # step 1
        out.append((o >> 4) & 255)  # step 3: b1, o's bits 4..11
        out.append(0)  # steps 4, 5: b2 with k = 0 and D's bits 0..5 all 0, so D = 0
    else:
        assert form == 1 and o < OFFSET_LIMIT
        out.append((field << 5) | (1 << 4) | (o & 15))  # step 2: F = 1
        if field == 7:
            write_length_extension(out, ell)  # step 1
        out.append((o >> 4) & 255)  # step 3: b1, o's bits 4..11
        has_y = 1 if o >= LONG_OFFSET_LIMIT else 0
        out.append((has_y << 5) | ((o >> 12) & 31))  # step 6: b2 with k = 0, so D = 0
        if has_y:
            out.append((o >> 17) & 255)  # step 6: y, o's bits 17..24


# ---------------------------------------------------------------------------
# The search, within the image being coded (IC22, IC26).


def match_length(units, start, n):
    """How many units from units[n] on equal units[start] on, without passing
    the end of the pass. With start < n a match may overlap its own output
    (GLZ §3.4): unit n + i is copied from unit n - d + i as it stands, which
    is units[n - d + i] of the input."""
    length = 0
    while n + length < len(units) and units[start + length] == units[n + length]:
        length += 1
    return length


def find_match(current, n):
    """Return (length, o) of the longest match found for current.units from
    n on, or (0, 0).

    The search tries up to MAX_CANDIDATES earlier positions of the same pass
    that start with the same key_length units, nearest to n first, while
    o = d - 1 stays below 2^25 (GLZ §3.3, §3.4). The first of the longest
    wins, so the nearest on a tie.
    """
    units = current.units
    if n + current.key_length > len(units):
        return 0, 0
    best = (0, 0)
    positions = current.index.get(current.key_at(n), [])
    for tried, start in enumerate(reversed(positions)):  # every start is below n
        o = n - start - 1
        if tried == MAX_CANDIDATES or match_form(o) is None:
            break
        length = match_length(units, start, n)
        if length > best[0]:
            best = (length, o)
            if n + length == len(units):
                break  # nothing can be longer
    return best


def encode_pass(current):
    """GLZ §3.2 - §3.4, §3.6: the items of one pass, coding exactly N
    units."""
    units = current.units
    total = len(units)
    out = bytearray()
    literals = []

    def flush_literals():
        if literals:
            write_literal_run(out, literals)
            literals.clear()

    n = 0
    while n < total:
        length, o = find_match(current, n)
        if length >= current.key_length:  # L = ell + beta with ell >= 1
            flush_literals()
            write_match(out, length, o, current.beta)
            for position in range(n, n + length):
                current.remember(position)
            n += length
        else:
            literals.append(units[n])
            current.remember(n)
            n += 1
            if len(literals) == MAX_LITERAL_RUN:
                flush_literals()
    flush_literals()
    return out


# ---------------------------------------------------------------------------
# GLZ §4: the session.


class Image:
    """An image to encode, as one line of the list gives it."""

    def __init__(self, encoder, type_value, width, height, top_down, raw):
        self.encoder = encoder
        self.type_value = type_value
        self.width = width
        self.height = height
        self.top_down = top_down
        self.raw = bytes(raw)

    def validate(self):
        if self.type_value not in TYPE_NAMES:
            raise EncodeError("type %r is not a type of GLZ §2.2 (1 to 11)" % (self.type_value,))
        # GLZ §2.3 rule 6, and the unsigned words of GLZ §2.1.
        for what, value in (("width", self.width), ("height", self.height)):
            if not 1 <= value < WORD_LIMIT:
                raise EncodeError("%s %d is outside 1 .. 2^32 - 1" % (what, value))
        if self.top_down not in (0, 1):  # GLZ §2.3 rule 5
            raise EncodeError("top_down must be 0 or 1")
        if self.encoder < 0:  # IC25
            raise EncodeError("encoder %d is negative" % self.encoder)
        stride = stride_of(self.type_value, self.width)
        if stride >= WORD_LIMIT:
            raise EncodeError("stride %d does not fit a word" % stride)
        if len(self.raw) != stride * self.height:
            raise EncodeError("raw input is %d bytes; %d rows of stride %d need %d"
                              % (len(self.raw), self.height, stride, stride * self.height))
        return stride


class Session:
    """The ids of a session (GLZ §4.1, §4.2): 0, 1, 2, ... in coding order
    (IC12). Nothing else carries over from one image to the next (IC22)."""

    def __init__(self):
        self.next_id = 0

    def encode_image(self, image):
        stride = image.validate()
        image_id = self.next_id
        if image_id >= LONG_WORD_LIMIT:
            raise EncodeError("the session has run out of ids")
        # IC23: no copy reaches back to another image, so h = 0 (GLZ §2.1).
        head = 0

        payload = bytearray()
        for units, beta in pass_units(image.type_value, image.raw):
            payload += encode_pass(Pass(units, beta))

        header = bytearray()
        header += MAGIC.to_bytes(4, "big")  # GLZ §2.1, offset 0
        header += VERSION.to_bytes(4, "big")  # offset 4
        header.append(image.type_value | (image.top_down << 4))  # offset 8
        header += image.width.to_bytes(4, "big")  # offset 9
        header += image.height.to_bytes(4, "big")  # offset 13
        header += stride.to_bytes(4, "big")  # offset 17
        header += image_id.to_bytes(8, "big")  # offset 21
        header += head.to_bytes(4, "big")  # offset 29
        self.next_id += 1
        return bytes(header + payload)


def encode_session(window, images):
    """Encode the images of one session, in coding order; return the
    streams, one for each image. ``window`` is checked and otherwise unused
    (IC24)."""
    if window < 0:
        raise EncodeError("the window %d is negative" % window)
    for image in images:
        image.validate()
    session = Session()
    return [session.encode_image(image) for image in images]


# ---------------------------------------------------------------------------
# Command line (README "The encoders"; IC1, IC17).

USAGE = "usage: glzenc.py encode <window> <list> <out-dir>"


def parse_number(text, what):
    if not text.isdigit() or not text.isascii():
        raise EncodeError("%s %r is not a decimal number" % (what, text))
    return int(text)


def read_list(path):
    """Read the list: one image a line, as <encoder> <type> <width> <height>
    <top_down> <raw-file>. Lines of white space only are skipped (IC17)."""
    images = []
    with open(path, "r", encoding="utf-8") as f:
        lines = f.read().splitlines()
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        fields = line.strip().split(None, 5)
        if len(fields) != 6:
            raise EncodeError("%s line %d: expected 6 fields, found %d" % (path, number, len(fields)))
        encoder, type_value, width, height, top_down = (
            parse_number(text, what) for text, what in
            zip(fields[:5], ("encoder", "type", "width", "height", "top_down")))
        with open(fields[5], "rb") as f:
            raw = f.read()
        images.append(Image(encoder, type_value, width, height, top_down, raw))
    return images


def main(argv):
    if len(argv) != 4 or argv[0] != "encode":
        print(USAGE, file=sys.stderr)
        return 2
    _, window_text, list_path, out_dir = argv
    try:
        window = parse_number(window_text, "window")
        images = read_list(list_path)
        streams = encode_session(window, images)
        os.makedirs(out_dir, exist_ok=True)
        for k, stream in enumerate(streams):
            with open(os.path.join(out_dir, "%d.glz" % k), "wb") as f:
                f.write(stream)
    except (EncodeError, OSError, UnicodeDecodeError) as e:
        print("glzenc: %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
