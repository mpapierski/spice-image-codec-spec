# SPDX-License-Identifier: MIT OR Apache-2.0
# Copyright (c) 2026 the lz-py authors.
#
# Helpers for the tests: they write LZ streams item by item, from the coding
# of spec §2.1 and §3, so that each test can say exactly what its stream holds.
# This is not an encoder: it searches for nothing, and writes the items it is
# given, valid or not.

MAGIC = 0x20205A4C
VERSION = 0x00010001


def word(value):
    """§1.2: a 32-bit word, most significant byte first. Negative values are
    written as their 32-bit two's complement, as §1.2 reads them back."""
    return (value % 2 ** 32).to_bytes(4, "big")


def header(t, w, h, s, top_down=1, magic=MAGIC, version=VERSION):
    """§2.1: the 7 words of the header."""
    return (word(magic) + word(version) + word(t) + word(w) + word(h)
            + word(s) + word(top_down))


def literal(*units):
    """§3.2: a literal run of the given units. Each unit is given as its
    bytes (§4.1): an int for 1-byte units, or a bytes/tuple for others."""
    if not 1 <= len(units) <= 32:
        raise ValueError("a literal run has 1 to 32 units")
    out = bytearray([len(units) - 1])
    for u in units:
        if isinstance(u, int):
            out.append(u)
        else:
            out.extend(bytes(u))
    return bytes(out)


def rgb16(v):
    """§4.1: the bytes of an RGB16 unit v: v >> 8, then v & 255."""
    return bytes([v >> 8, v & 255])


def match(length, distance, k, length_bytes=None):
    """§3.3: a match of `length` units (L) at `distance` (d), for minimum
    match k. With length_bytes, the length extension is written as given,
    after a length field of 7, and `length` is ignored."""
    if length_bytes is not None:
        field = 7
        extension = bytes(length_bytes)
    else:
        ell = length - k + 1            # L = l - 1 + k
        if ell < 1:
            raise ValueError("match too short for k")
        if ell < 7:
            field = ell
            extension = b""
        else:
            field = 7
            rest = ell - 7
            extension = bytearray()
            while rest >= 255:
                extension.append(255)
                rest -= 255
            extension.append(rest)
            extension = bytes(extension)
    if 1 <= distance <= 8191:
        high = (distance - 1) >> 8
        b = (distance - 1) & 255
        return bytes([(field << 5) | high]) + extension + bytes([b])
    if 8192 <= distance <= 73727:
        far = distance - 8192
        return (bytes([(field << 5) | 31]) + extension
                + bytes([255, far >> 8, far & 255]))
    raise ValueError("no coding for distance %d" % distance)


def literals(units):
    """Literal runs of up to 32 units for a list of 1-byte units."""
    out = bytearray()
    for i in range(0, len(units), 32):
        out.extend(literal(*units[i:i + 32]))
    return bytes(out)
