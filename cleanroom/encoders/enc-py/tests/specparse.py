# SPDX-License-Identifier: MIT OR Apache-2.0
# Copyright (c) 2026 The enc-py authors
"""Test-only parsers of LZ streams and GLZ sessions.

These are small decoders, written for the tests from the same specifications
as the encoders (LZ §2-§4, GLZ §2-§4.2), and used for two things: to check that
each stream the encoders write is valid and decodes to the input, without
relying only on the package's decoders, and to count which forms of item a
stream uses. They implement only what the tests need: valid streams decode,
and every rule the specifications give for validity raises ``Invalid``. The
GLZ parser also raises ``Invalid`` on any copy from another image, which
enc-py does not write (PROVENANCE IC22). They are not used by the encoders.
"""

import collections


class Invalid(Exception):
    pass


class Reader:
    def __init__(self, data, offset=0):
        self.data = data
        self.pos = offset

    def byte(self):
        if self.pos >= len(self.data):
            raise Invalid("truncated at %d" % self.pos)
        value = self.data[self.pos]
        self.pos += 1
        return value

    def take(self, count):
        if self.pos + count > len(self.data):
            raise Invalid("truncated at %d" % self.pos)
        value = self.data[self.pos:self.pos + count]
        self.pos += count
        return value

    def word(self, size=4):
        return int.from_bytes(self.take(size), "big")


PALETTE_P = {1: 8, 2: 8, 3: 2, 4: 2, 5: 1}
PIXEL_BYTES = {6: 2, 7: 3, 8: 4, 9: 4, 10: 4, 11: 1}


def unit_sizes(type_value):
    """LZ §4.1, §4.5 and GLZ §2.4, §3.1: the unit size of each payload."""
    if type_value in PALETTE_P or type_value in (10, 11):
        return [1]
    if type_value == 6:
        return [2]
    if type_value == 9:
        return [3, 1]
    return [3]


def expected_stride(type_value, width):
    if type_value in PALETTE_P:
        p = PALETTE_P[type_value]
        return (width + p - 1) // p
    return width * PIXEL_BYTES[type_value]


def units_to_raw(type_value, payloads):
    """Lay the decoded units out as the encoders' raw input, with the bytes
    no unit carries (RGB32's fourth byte, XXXA's first three) set to 0."""
    out = bytearray()
    if type_value == 9:
        for colour, alpha in zip(*payloads):
            out += colour + alpha
    elif type_value == 8:
        for unit in payloads[0]:
            out += unit + b"\0"
    elif type_value == 10:
        for unit in payloads[0]:
            out += b"\0\0\0" + unit
    elif type_value == 6:
        for unit in payloads[0]:
            out += bytes((unit[1], unit[0]))  # v >> 8, v & 255 -> little-endian
    else:
        for unit in payloads[0]:
            out += unit
    return bytes(out)


def mask_raw(type_value, raw):
    """The input raw as the decoders must reproduce it."""
    if type_value == 8:
        return bytes(b if i % 4 != 3 else 0 for i, b in enumerate(raw))
    if type_value == 10:
        return bytes(b if i % 4 == 3 else 0 for i, b in enumerate(raw))
    return bytes(raw)


# ---------------------------------------------------------------------------
# LZ


def parse_lz(stream):
    """Decode an LZ stream; return (header dict, payloads, stats)."""
    r = Reader(stream)
    if len(stream) < 28:
        raise Invalid("header truncated")
    magic, version, t, w, h, s, top_down = (r.word() for _ in range(7))
    signed = lambda v: v - (1 << 32) if v >= 1 << 31 else v
    t, w, h, s = signed(t), signed(w), signed(h), signed(s)
    if magic != 0x20205A4C or version != 0x00010001:
        raise Invalid("magic or version")
    if not 1 <= t <= 11:
        raise Invalid("type")
    if w < 0 or h < 0 or s < 0 or w == 0 or h == 0:
        raise Invalid("size")
    if s != expected_stride(t, w):
        raise Invalid("stride")
    n_units = s * h if t in PALETTE_P else w * h
    stats = collections.Counter()
    payloads = []
    for size in unit_sizes(t):
        k = {1: 3, 2: 2, 3: 1}[size]
        units = []
        while len(units) < n_units:
            at = r.pos
            c = r.byte()
            if c < 32:
                m = c + 1
                if len(units) + m > n_units:
                    raise Invalid("literal past end at %d" % at)
                for _ in range(m):
                    units.append(bytes(r.take(size)))
                stats["literal runs"] += 1
                if m == 32:
                    stats["literal runs of 32 units"] += 1
                continue
            ell = c >> 5
            if ell == 7:
                stats["length extensions"] += 1
                while True:
                    extra = r.byte()
                    ell += extra
                    if extra < 255:
                        break
            b = r.byte()
            if (c & 31) == 31 and b == 255:
                hi, lo = r.byte(), r.byte()
                d = 8192 + hi * 256 + lo
                stats["far matches"] += 1
            else:
                d = ((c & 31) << 8) + b + 1
                stats["near matches"] += 1
            length = ell - 1 + k
            if d > len(units):
                raise Invalid("match before start at %d" % at)
            if len(units) + length > n_units:
                raise Invalid("match past end at %d" % at)
            if d < length:
                stats["matches that overlap their output"] += 1
            stats["largest distance"] = max(stats["largest distance"], d)
            stats["longest match"] = max(stats["longest match"], length)
            for _ in range(length):
                units.append(units[len(units) - d])
        payloads.append(units)
    if r.pos != len(stream):
        raise Invalid("trailing bytes")
    header = dict(type=t, width=w, height=h, stride=s, top_down=top_down)
    return header, payloads, stats


# ---------------------------------------------------------------------------
# GLZ


class GlzSession:
    """GLZ §4.2, for streams that arrive in coding order, as enc-py writes
    them. enc-py writes no copy from another image (package README, Updates,
    2026-12-15; PROVENANCE IC22), so this parser does not resolve one: a
    match with an image distance D > 0 raises Invalid."""

    def __init__(self, base=0):
        self.base = base
        self.received = set()
        self.stats = collections.Counter()

    def decode(self, stream):
        """Decode one stream; return (header dict, passes)."""
        r = Reader(stream)
        if len(stream) < 33:
            raise Invalid("header truncated")
        magic, version = r.word(), r.word()
        tb = r.byte()
        w, h, s = r.word(), r.word(), r.word()
        image_id, head = r.word(8), r.word()
        t, order = tb & 15, tb >> 4
        if magic != 0x20205A4C or version != 0x00010001:
            raise Invalid("magic or version")
        if not 1 <= t <= 11 or order not in (0, 1):
            raise Invalid("type or order")
        if w == 0 or h == 0 or s != expected_stride(t, w):
            raise Invalid("size or stride")
        if image_id < self.base or image_id in self.received:
            raise Invalid("id")
        self.received.add(image_id)
        n_units = s * h if t in PALETTE_P else w * h
        passes = []
        for size in unit_sizes(t):
            beta = {1: 2, 2: 1, 3: 0}[size]
            units = []
            while len(units) < n_units:
                at = r.pos
                c = r.byte()
                if c < 32:
                    m = c + 1
                    if len(units) + m > n_units:
                        raise Invalid("literal past end at %d" % at)
                    for _ in range(m):
                        units.append(bytes(r.take(size)))
                    self.stats["literal runs"] += 1
                    if m == 32:
                        self.stats["literal runs of 32 units"] += 1
                    continue
                ell = c >> 5
                if ell == 7:
                    self.stats["length extensions"] += 1
                    while True:
                        extra = r.byte()
                        ell += extra
                        if extra < 255:
                            break
                f = (c >> 4) & 1
                o = c & 15
                o += r.byte() << 4
                b2 = r.byte()
                k = b2 >> 6
                if f == 0:
                    d_image = b2 & 63
                    for i in range(k):
                        d_image += r.byte() << (6 + 8 * i)
                    self.stats["F = 0 matches"] += 1
                else:
                    o += (b2 & 31) << 12
                    d_image = 0
                    for i in range(k):
                        d_image += r.byte() << (8 * i)
                    self.stats["F = 1 matches"] += 1
                    if (b2 >> 5) & 1:
                        o += r.byte() << 17
                        self.stats["F = 1 matches with the byte y"] += 1
                self.stats["matches with %d image-distance bytes" % k] += 1
                if d_image != 0:
                    raise Invalid("copy from another image at %d: enc-py writes none" % at)
                length = ell + beta
                self.stats["longest match"] = max(self.stats["longest match"], length)
                d = o + 1  # GLZ §3.4
                if d > len(units):
                    raise Invalid("match before start at %d" % at)
                if len(units) + length > n_units:
                    raise Invalid("match past end at %d" % at)
                self.stats["copies within the image"] += 1
                self.stats["largest offset within an image"] = max(
                    self.stats["largest offset within an image"], o)
                for _ in range(length):
                    units.append(units[len(units) - d])
            passes.append(units)
        if r.pos != len(stream):
            raise Invalid("trailing bytes")
        header = dict(type=t, width=w, height=h, stride=s, top_down=order,
                      id=image_id, head=head)
        return header, passes
