# SPDX-License-Identifier: MIT OR Apache-2.0
# Copyright (c) 2026 the glz-py contributors
"""Build GLZ streams by hand, for the tests, from the specification (draft 0.2) alone.

Nothing here searches for matches: each test says which items it wants, so that every form of
§3.3 (F = 0 and F = 1, every number of distance bytes, the optional byte y, length extensions)
can be written on purpose, including forms an encoder would not choose.
"""

MAGIC = 0x20205A4C
VERSION = 0x00010001

PALETTE_P = {1: 8, 2: 8, 3: 2, 4: 2, 5: 1}           # §2.2
BYTES_PER_PIXEL = {6: 2, 7: 3, 8: 4, 9: 4, 10: 4, 11: 1}
UNIT_SIZE = {1: 1, 2: 1, 3: 1, 4: 1, 5: 1, 6: 2, 7: 3, 8: 3, 9: 3, 10: 1, 11: 1}
BIAS = {1: 2, 2: 1, 3: 0}                            # §3.1


def stride_for(stream_type, width):
    """§2.3 rules 7 and 8."""
    if stream_type in PALETTE_P:
        return -(-width // PALETTE_P[stream_type])
    return width * BYTES_PER_PIXEL[stream_type]


def header(stream_type, width, height, image_id=0, head=0, top_down=1, stride=None,
           magic=MAGIC, version=VERSION, type_byte=None):
    """§2.1: the 33-byte header."""
    if stride is None:
        stride = stride_for(stream_type, width)
    if type_byte is None:
        type_byte = (top_down << 4) | stream_type
    return (magic.to_bytes(4, "big") + version.to_bytes(4, "big") + bytes([type_byte])
            + width.to_bytes(4, "big") + height.to_bytes(4, "big") + stride.to_bytes(4, "big")
            + image_id.to_bytes(8, "big") + head.to_bytes(4, "big"))


def literal(unit_bytes, unit_size):
    """§3.2: literal runs of at most 32 units carrying `unit_bytes`."""
    assert len(unit_bytes) % unit_size == 0
    out = bytearray()
    units = len(unit_bytes) // unit_size
    i = 0
    while i < units:
        m = min(32, units - i)
        out.append(m - 1)
        out += unit_bytes[i * unit_size:(i + m) * unit_size]
        i += m
    return bytes(out)


def match(length, unit_size, offset, distance=0, far=None, k=None, y=None):
    """§3.3: one match of `length` units.

    distance 0: a copy from `offset` + 1 units back (§3.4); otherwise a copy of units from
    `offset` on of image id - distance (§3.5). far chooses F (default: the shortest form); k the
    number of distance bytes (default: the fewest); y, for F = 1, whether to write the last byte
    (default: only when needed).
    """
    ell = length - BIAS[unit_size]
    assert ell >= 1
    if far is None:
        far = 1 if offset >= 1 << 12 else 0
    if far == 0:
        assert offset < 1 << 12
        if k is None:
            k = 0
            while distance >= 1 << (6 + 8 * k):
                k += 1
        assert k <= 3 and distance < 1 << (6 + 8 * k)
    else:
        assert offset < 1 << 25
        if k is None:
            k = 0
            while distance >= 1 << (8 * k):
                k += 1
        assert k <= 3 and distance < 1 << (8 * k)
        if y is None:
            y = offset >= 1 << 17
        assert y or offset < 1 << 17
    out = bytearray()
    out.append((min(ell, 7) << 5) | (far << 4) | (offset & 15))
    if ell >= 7:                                       # 1. length extension
        rest = ell - 7
        while rest >= 255:
            out.append(255)
            rest -= 255
        out.append(rest)
    out.append((offset >> 4) & 255)                    # 3. b1
    if far == 0:
        out.append((k << 6) | (distance & 63))         # 4. b2
        for i in range(k):                             # 5. distance bytes
            out.append((distance >> (6 + 8 * i)) & 255)
    else:
        out.append((k << 6) | (int(bool(y)) << 5) | ((offset >> 12) & 31))
        for i in range(k):                             # 6. distance bytes, then y
            out.append((distance >> (8 * i)) & 255)
        if y:
            out.append(offset >> 17)
    return bytes(out)


def stream(stream_type, width, height, payload, **fields):
    return header(stream_type, width, height, **fields) + payload


def rgb32_literal_stream(pixels_bgr, image_id=0, head=0, width=None, height=1):
    """An RGB32 stream of literal runs carrying B, G, R units."""
    data = b"".join(pixels_bgr)
    width = width if width is not None else len(pixels_bgr) // height
    return stream(8, width, height, literal(data, 3), image_id=image_id, head=head)
