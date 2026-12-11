# SPDX-License-Identifier: MIT OR Apache-2.0
# Copyright (c) 2026 the lz-py authors.
#
# Tests of lzdec.py, written from "SPICE LZ image streams: decoder
# specification", draft 0.7. Each test names the section it checks.
#
# Run from cleanroom-lz/:  python3 -B -m unittest discover -s lz-py/tests -v

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
LZ_PY = os.path.dirname(HERE)
PACKAGE = os.path.dirname(LZ_PY)
CORPUS = os.path.join(PACKAGE, "corpus")
LZDEC = os.path.join(LZ_PY, "lzdec.py")

sys.path.insert(0, LZ_PY)
sys.path.insert(0, HERE)

import lzdec  # noqa: E402
from lzbuild import header, literal, literals, match, rgb16, word  # noqa: E402

T = {name: number for number, name in lzdec.TYPE_NAMES.items()}


def reject_of(data, **kw):
    """The (code, offset) of the rejection, or None if decoded."""
    try:
        lzdec.decode(data, **kw)
    except lzdec.LzReject as e:
        return (e.code, e.offset)
    return None


class HeaderTests(unittest.TestCase):
    """§2.1, §2.3, §6.4."""

    def valid(self, **over):
        f = dict(t=T["A8"], w=1, h=1, s=1)
        f.update(over)
        return header(**f)

    def test_rule1_truncated_header(self):
        self.assertEqual(reject_of(b""), ("truncated", 0))
        self.assertEqual(reject_of(self.valid()[:27]), ("truncated", 0))
        # Rule 1 comes before rule 2: 27 bytes of a bad magic are truncated.
        self.assertEqual(reject_of(b"\x00" * 27), ("truncated", 0))

    def test_rule2_magic(self):
        self.assertEqual(reject_of(self.valid(magic=0x4C5A2020) + b"\x00\x00"),
                         ("magic", 0))
        # Rule 2 before rule 3.
        self.assertEqual(reject_of(self.valid(magic=0, version=0)),
                         ("magic", 0))

    def test_rule3_version(self):
        for v in (0x00010000, 0x00020001, 0x01000100, 0):
            self.assertEqual(reject_of(self.valid(version=v)), ("version", 4))

    def test_rule4_type(self):
        for t in (0, 12, -1, 2 ** 31 - 1, -(2 ** 31)):
            self.assertEqual(reject_of(self.valid(t=t)), ("type", 8))
        # Rule 4 before rule 5.
        self.assertEqual(reject_of(self.valid(t=0, w=-1)), ("type", 8))

    def test_rule5_negative_sizes_in_order(self):
        self.assertEqual(reject_of(self.valid(w=-1)), ("width", 12))
        self.assertEqual(reject_of(self.valid(h=-1)), ("height", 16))
        self.assertEqual(reject_of(self.valid(s=-1)), ("stride", 20))
        self.assertEqual(reject_of(self.valid(w=-1, h=-1, s=-1)), ("width", 12))
        self.assertEqual(reject_of(self.valid(h=-5, s=-1)), ("height", 16))
        # 2^31 and more read signed are negative (§1.2).
        self.assertEqual(reject_of(self.valid(w=2 ** 31)), ("width", 12))
        # Rule 5 (S negative) comes before rule 6 (W = 0).
        self.assertEqual(reject_of(self.valid(w=0, s=-1)), ("stride", 20))

    def test_rule6_empty(self):
        self.assertEqual(reject_of(self.valid(w=0, s=0)), ("empty", 12))
        self.assertEqual(reject_of(self.valid(h=0)), ("empty", 16))
        self.assertEqual(reject_of(self.valid(w=0, h=0, s=0)), ("empty", 12))
        # Rule 6 comes before rule 7/8: W = 0 with a wrong stride.
        self.assertEqual(reject_of(self.valid(w=0, s=7)), ("empty", 12))

    def test_rule7_palette_stride(self):
        # S must be exactly ceil(W / p).
        cases = [("PLT1_LE", 9, 2), ("PLT1_BE", 8, 1), ("PLT4_LE", 3, 2),
                 ("PLT4_BE", 4, 2), ("PLT8", 5, 5), ("PLT1_LE", 1, 1)]
        for name, w, s in cases:
            hdr = header(T[name], w, 1, s)
            # The header is valid: the stream is then truncated at 28.
            self.assertEqual(reject_of(hdr), ("truncated", 28), name)
            self.assertEqual(reject_of(header(T[name], w, 1, s - 1)),
                             ("stride", 20), name)
            self.assertEqual(reject_of(header(T[name], w, 1, s + 1)),
                             ("stride", 20), name)

    def test_rule8_other_stride(self):
        for name, b in (("RGB16", 2), ("RGB24", 3), ("RGB32", 4), ("RGBA", 4),
                        ("XXXA", 4), ("A8", 1)):
            w = 7
            self.assertEqual(reject_of(header(T[name], w, 1, w * b)),
                             ("truncated", 28), name)
            self.assertEqual(reject_of(header(T[name], w, 1, w * b + 1)),
                             ("stride", 20), name)

    def test_rule8_exact_arithmetic(self):
        # §1.1: W * b must not wrap. RGB16 with W = 2^31 - 1: W * 2 is
        # 2^32 - 2, which no signed word holds, so every S is wrong.
        w = 2 ** 31 - 1
        for s in ((2 * w) % 2 ** 32 - 2 ** 32, 0x7FFFFFFE, 1):
            data = header(T["RGB16"], w, 1, s)
            self.assertEqual(reject_of(data, max_size=None), ("stride", 20))
        # RGB32 with W = 2^30 + 1: W * 4 wraps to 4 in 32 bits.
        self.assertEqual(reject_of(header(T["RGB32"], 2 ** 30 + 1, 1, 4),
                                   max_size=None), ("stride", 20))

    def test_top_down_not_checked(self):
        for td in (0, 1, 2, 0xFFFFFFFF):
            data = header(T["A8"], 1, 1, 1, top_down=td) + literal(9)
            image = lzdec.decode(data)
            self.assertEqual(image.top_down, td)
            self.assertEqual(image.data, b"\x09")

    def test_read_header_fields(self):
        h = lzdec.read_header(header(T["PLT4_BE"], 5, 3, 3, top_down=0))
        self.assertEqual((h.type, h.width, h.height, h.stride, h.top_down),
                         (T["PLT4_BE"], 5, 3, 3, 0))


class SizeLimitTests(unittest.TestCase):
    """§2.5."""

    def test_spice_limit_by_default(self):
        # S * H = 2^30 > 2^30 - 1: refused, code size at 20.
        data = header(T["A8"], 2 ** 15, 2 ** 15, 2 ** 15)
        with self.assertRaises(lzdec.LzSizeRefusal) as cm:
            lzdec.decode(data)
        self.assertEqual((cm.exception.code, cm.exception.offset), ("size", 20))
        # Exactly at the limit: not refused, so the header-only stream is
        # truncated at 28.
        data = header(T["A8"], 2 ** 30 - 1, 1, 2 ** 30 - 1)
        self.assertEqual(reject_of(data), ("truncated", 28))

    def test_limit_is_on_stride_times_height(self):
        # RGB32: S * H = 4 * W * H.
        data = header(T["RGB32"], 2 ** 28, 1, 2 ** 30)
        with self.assertRaises(lzdec.LzSizeRefusal):
            lzdec.decode(data)

    def test_caller_sets_smaller_limit(self):
        data = header(T["A8"], 4, 4, 4) + literals(list(range(16)))
        self.assertEqual(lzdec.decode(data, max_size=16).data, bytes(range(16)))
        with self.assertRaises(lzdec.LzSizeRefusal):
            lzdec.decode(data, max_size=15)

    def test_no_limit(self):
        data = header(T["A8"], 2 ** 15, 2 ** 15, 2 ** 15)
        self.assertEqual(reject_of(data, max_size=None), ("truncated", 28))

    def test_limit_after_header_rules(self):
        # The header's rules come first; the limit right after them.
        data = header(T["A8"], 2 ** 15, 2 ** 15, 7)
        self.assertEqual(reject_of(data), ("stride", 20))


class PayloadTests(unittest.TestCase):
    """§3, §6.4."""

    def a8(self, w, h=1):
        return header(T["A8"], w, h, w)

    def test_literal_runs(self):
        self.assertEqual(lzdec.decode(self.a8(1) + literal(0x42)).data, b"\x42")
        units = list(range(32))
        self.assertEqual(lzdec.decode(self.a8(32) + literal(*units)).data,
                         bytes(units))
        self.assertEqual(lzdec.decode(self.a8(5) + literal(1, 2) + literal(3, 4, 5)).data,
                         bytes([1, 2, 3, 4, 5]))

    def test_literal_past_end(self):
        self.assertEqual(reject_of(self.a8(2) + literal(1, 2, 3)),
                         ("literal-past-end", 28))
        # Checked before the units are read: a run past N with its units
        # missing is literal-past-end, not truncated.
        self.assertEqual(reject_of(self.a8(2) + b"\x02"),
                         ("literal-past-end", 28))
        self.assertEqual(reject_of(self.a8(3) + literal(1, 2) + literal(3, 4)),
                         ("literal-past-end", 31))

    def test_truncated(self):
        # No control byte at all: at the stream's length.
        self.assertEqual(reject_of(self.a8(1)), ("truncated", 28))
        self.assertEqual(reject_of(self.a8(3) + literal(1, 2)),
                         ("truncated", 31))
        # A unit of a literal run missing: at the item's control byte.
        self.assertEqual(reject_of(self.a8(2) + b"\x01\x05"), ("truncated", 28))
        self.assertEqual(reject_of(self.a8(4) + literal(1) + b"\x02\x05"),
                         ("truncated", 30))

    def test_match_overlapping(self):
        # d = 1 repeats the last unit L times (§3.3).
        data = self.a8(8) + literal(7) + match(7, 1, 3)
        self.assertEqual(lzdec.decode(data).data, b"\x07" * 8)
        data = self.a8(9) + literal(1, 2, 3) + match(6, 3, 3)
        self.assertEqual(lzdec.decode(data).data, bytes([1, 2, 3] * 3))
        data = self.a8(7) + literal(1, 2) + match(5, 2, 3)
        self.assertEqual(lzdec.decode(data).data, bytes([1, 2, 1, 2, 1, 2, 1]))

    def test_match_length_field(self):
        # Length field l from 1 to 6, k = 3: L = l + 2.
        for ell in range(1, 7):
            data = self.a8(1 + ell + 2) + literal(5) + bytes([ell << 5, 0])
            self.assertEqual(lzdec.decode(data).data, b"\x05" * (ell + 3))

    def test_match_length_extension(self):
        # l = 7: read bytes and add each until one is below 255.
        for ext, ell in (([0], 7), ([254], 261), ([255, 0], 262),
                         ([255, 255, 3], 7 + 255 + 255 + 3)):
            length = ell - 1 + 3
            data = (self.a8(1 + length) + literal(9)
                    + match(None, 1, 3, length_bytes=ext))
            self.assertEqual(lzdec.decode(data).data, b"\x09" * (1 + length),
                             ext)

    def test_match_truncated(self):
        base = self.a8(600) + literal(9)
        # In the length extension.
        self.assertEqual(reject_of(base + b"\xE0"), ("truncated", 30))
        self.assertEqual(reject_of(base + b"\xE0\xFF\xFF"), ("truncated", 30))
        # The distance byte b.
        self.assertEqual(reject_of(base + b"\x20"), ("truncated", 30))
        self.assertEqual(reject_of(base + b"\xE0\x05"), ("truncated", 30))
        # The far distance bytes h and l.
        self.assertEqual(reject_of(base + b"\x3F\xFF"), ("truncated", 30))
        self.assertEqual(reject_of(base + b"\x3F\xFF\x00"), ("truncated", 30))

    def test_match_before_start(self):
        self.assertEqual(reject_of(self.a8(3) + match(3, 1, 3)),
                         ("match-before-start", 28))
        self.assertEqual(reject_of(self.a8(10) + literal(1, 2) + match(3, 3, 3)),
                         ("match-before-start", 31))
        # d > n and n + L > N: match-before-start (§6.4).
        self.assertEqual(reject_of(self.a8(4) + literal(1) + match(9, 2, 3)),
                         ("match-before-start", 30))
        # A far match before the start.
        self.assertEqual(reject_of(self.a8(9000) + literal(1) + match(3, 8192, 3)),
                         ("match-before-start", 30))

    def test_match_past_end(self):
        self.assertEqual(reject_of(self.a8(4) + literal(1) + match(4, 1, 3)),
                         ("match-past-end", 30))
        # A length beyond any machine integer (§1.1): no wrap-around.
        ext = [255] * 20000 + [0]
        self.assertEqual(reject_of(self.a8(4) + literal(1)
                                   + match(None, 1, 3, length_bytes=ext)),
                         ("match-past-end", 30))

    def test_near_and_far_distances(self):
        # 8191 is the largest near distance: c & 31 = 31 with b = 254.
        units = [i & 255 for i in range(8191)]
        data = (self.a8(8191 + 3) + literals(units) + match(3, 8191, 3))
        self.assertEqual(match(3, 8191, 3), bytes([0x3F, 254]))
        self.assertEqual(lzdec.decode(data).data, bytes(units + units[:3]))
        # 8192 is the smallest far distance.
        units = [(i * 7) & 255 for i in range(8192)]
        data = (self.a8(8192 + 4) + literals(units) + match(4, 8192, 3))
        self.assertEqual(match(4, 8192, 3), bytes([0x5F, 255, 0, 0]))
        self.assertEqual(lzdec.decode(data).data, bytes(units + units[:4]))

    def test_farthest_distance(self):
        # 73727: h = l = 255.
        units = [(i * 13 + (i >> 8)) & 255 for i in range(73727)]
        data = (self.a8(73727 + 3) + literals(units) + match(3, 73727, 3))
        self.assertEqual(match(3, 73727, 3), bytes([0x3F, 255, 255, 255]))
        self.assertEqual(lzdec.decode(data).data, bytes(units + units[:3]))

    def test_trailing(self):
        data = self.a8(1) + literal(1)
        self.assertEqual(reject_of(data + b"\x00"), ("trailing", 30))
        self.assertEqual(reject_of(data + b"\x00\x01\x02"), ("trailing", 30))

    def test_minimum_match_by_unit(self):
        # §3.3 step 4: k = 3 for 1-byte units, 2 for RGB16, 1 for 3-byte.
        # Length field 1 gives L = k.
        data = header(T["RGB16"], 3, 1, 6) + literal(rgb16(0x1234)) + b"\x20\x00"
        self.assertEqual(lzdec.decode(data).data, b"\x34\x12" * 3)
        data = (header(T["RGB24"], 2, 1, 6) + literal(b"\x01\x02\x03")
                + b"\x20\x00")
        self.assertEqual(lzdec.decode(data).data, b"\x01\x02\x03" * 2)
        data = (header(T["RGB32"], 2, 1, 8) + literal(b"\x01\x02\x03")
                + b"\x20\x00")
        self.assertEqual(lzdec.decode(data).data, b"\x01\x02\x03\x00" * 2)
        data = header(T["XXXA"], 4, 1, 16) + literal(7) + b"\x20\x00"
        self.assertEqual(lzdec.decode(data).data, b"\x00\x00\x00\x07" * 4)

    def test_rows_and_units(self):
        # A payload codes N units across rows: matches cross rows freely.
        data = header(T["A8"], 2, 3, 2) + literal(1, 2) + match(4, 2, 3)
        self.assertEqual(lzdec.decode(data).data, bytes([1, 2, 1, 2, 1, 2]))
        # Palette types code S * H units.
        data = header(T["PLT1_LE"], 9, 2, 2) + literal(1, 2, 3, 4)
        self.assertEqual(lzdec.decode(data).data, bytes([1, 2, 3, 4]))
        self.assertEqual(reject_of(header(T["PLT1_LE"], 9, 2, 2)
                                   + literal(1, 2, 3)), ("truncated", 32))


class RgbaTests(unittest.TestCase):
    """§4.5."""

    def hdr(self, w, h=1):
        return header(T["RGBA"], w, h, 4 * w)

    def test_two_payloads(self):
        data = (self.hdr(3) + literal(b"\x01\x02\x03") + b"\x40\x00"
                + literal(9, 8, 7))
        self.assertEqual(lzdec.decode(data).data,
                         b"\x01\x02\x03\x09\x01\x02\x03\x08\x01\x02\x03\x07")

    def test_alpha_minimum_match_and_distances(self):
        # Alpha units are 1 byte with k = 3; its distances count from its own
        # first unit, so a match at the alpha's start is before the start.
        colour = literal(b"\x01\x02\x03", b"\x04\x05\x06", b"\x07\x08\x09")
        data = self.hdr(3) + colour + match(3, 1, 3)
        self.assertEqual(reject_of(data), ("match-before-start", 38))
        data = self.hdr(4) + literal(b"\x01\x02\x03") + match(3, 1, 1) + literal(5) + match(3, 1, 3)
        self.assertEqual(lzdec.decode(data).data, b"\x01\x02\x03\x05" * 4)

    def test_alpha_missing(self):
        data = self.hdr(1) + literal(b"\x01\x02\x03")
        self.assertEqual(reject_of(data), ("truncated", 32))

    def test_no_trailing_check_between_payloads(self):
        # The alpha payload starts right after the colour payload.
        data = self.hdr(1) + literal(b"\x01\x02\x03") + literal(4)
        self.assertEqual(lzdec.decode(data).data, b"\x01\x02\x03\x04")
        self.assertEqual(reject_of(data + b"\x00"), ("trailing", 34))

    def test_alpha_past_end(self):
        data = self.hdr(1) + literal(b"\x01\x02\x03") + literal(4, 5)
        self.assertEqual(reject_of(data), ("literal-past-end", 32))


class OutputTests(unittest.TestCase):
    """§4.1, §4.2, §4.3."""

    PAL = [0x00112233, 0xFFAABBCC, 0x00010203, 0x00040506]

    @staticmethod
    def rgb32_of(e):
        return bytes([e & 255, (e >> 8) & 255, (e >> 16) & 255, 0])

    def test_plt1_le(self):
        data = header(T["PLT1_LE"], 8, 1, 1) + literal(0b00000101)
        out = lzdec.decode(data, out_type=T["RGB32"], palette=self.PAL).data
        idx = [1, 0, 1, 0, 0, 0, 0, 0]
        self.assertEqual(out, b"".join(self.rgb32_of(self.PAL[i]) for i in idx))
        self.assertEqual(lzdec.decode(data).data, b"\x05")

    def test_plt1_be(self):
        data = header(T["PLT1_BE"], 8, 1, 1) + literal(0b00000101)
        out = lzdec.decode(data, out_type="RGB32", palette=self.PAL).data
        idx = [0, 0, 0, 0, 0, 1, 0, 1]
        self.assertEqual(out, b"".join(self.rgb32_of(self.PAL[i]) for i in idx))

    def test_plt4(self):
        data = header(T["PLT4_LE"], 2, 1, 1) + literal(0x21)
        out = lzdec.decode(data, out_type=8, palette=self.PAL).data
        self.assertEqual(out, self.rgb32_of(self.PAL[1]) + self.rgb32_of(self.PAL[2]))
        data = header(T["PLT4_BE"], 2, 1, 1) + literal(0x21)
        out = lzdec.decode(data, out_type=8, palette=self.PAL).data
        self.assertEqual(out, self.rgb32_of(self.PAL[2]) + self.rgb32_of(self.PAL[1]))

    def test_index_mod_palette_size(self):
        # PLT4 and PLT8: entry i mod P.
        pal = self.PAL[:3]
        data = header(T["PLT8"], 3, 1, 3) + literal(5, 255, 2)
        out = lzdec.decode(data, out_type=8, palette=pal).data
        self.assertEqual(out, self.rgb32_of(pal[2]) + self.rgb32_of(pal[0])
                         + self.rgb32_of(pal[2]))
        data = header(T["PLT4_BE"], 2, 1, 1) + literal(0xF4)
        out = lzdec.decode(data, out_type=8, palette=pal).data
        self.assertEqual(out, self.rgb32_of(pal[0]) + self.rgb32_of(pal[1]))

    def test_plt1_uses_entries_0_and_1(self):
        data = header(T["PLT1_LE"], 8, 1, 1) + literal(0xFF)
        out = lzdec.decode(data, out_type=8, palette=self.PAL).data
        self.assertEqual(out, self.rgb32_of(self.PAL[1]) * 8)

    def test_palette_bytes_little_endian(self):
        raw = b"".join(e.to_bytes(4, "little") for e in self.PAL)
        data = header(T["PLT8"], 4, 1, 4) + literal(0, 1, 2, 3)
        out = lzdec.decode(data, out_type=8, palette=raw).data
        self.assertEqual(out, b"".join(self.rgb32_of(e) for e in self.PAL))

    def test_palette_rows_keep_all_pixels(self):
        # W = 9, S = 2: each row converts to S * p = 16 pixels (§4.2).
        data = header(T["PLT1_LE"], 9, 2, 2) + literal(0, 0xFF, 0, 0)
        out = lzdec.decode(data, out_type=8, palette=[0, 0x00FFFFFF]).data
        self.assertEqual(len(out), 2 * 16 * 4)
        white = b"\xFF\xFF\xFF\x00"
        black = b"\x00\x00\x00\x00"
        self.assertEqual(out, black * 8 + white * 8 + black * 16)

    def test_rgb16(self):
        data = header(T["RGB16"], 2, 1, 4) + literal(rgb16(0x7FFF), rgb16(0x8421))
        self.assertEqual(lzdec.decode(data).data, b"\xFF\x7F\x21\x84")
        out = lzdec.decode(data, out_type=8).data
        # 0x8421: b = 1, g = 1, r = 1, bit 15 ignored. x(1) = 8 | 0 = 8.
        self.assertEqual(out, b"\xFF\xFF\xFF\x00" + b"\x08\x08\x08\x00")
        data = header(T["RGB16"], 1, 1, 2) + literal(rgb16((16 << 10) | (2 << 5) | 31))
        # x(31) = 255, x(2) = 16 | 0 = 16, x(16) = 128 | 4 = 132.
        self.assertEqual(lzdec.decode(data, out_type=8).data, bytes([255, 16, 132, 0]))

    def test_rgb24_rgb32(self):
        data = header(T["RGB24"], 2, 1, 6) + literal(b"\x01\x02\x03", b"\x04\x05\x06")
        self.assertEqual(lzdec.decode(data).data, b"\x01\x02\x03\x04\x05\x06")
        self.assertEqual(lzdec.decode(data, out_type="RGB32").data,
                         b"\x01\x02\x03\x00\x04\x05\x06\x00")
        data = header(T["RGB32"], 2, 1, 8) + literal(b"\x01\x02\x03", b"\x04\x05\x06")
        self.assertEqual(lzdec.decode(data).data, b"\x01\x02\x03\x00\x04\x05\x06\x00")

    def test_a8(self):
        data = header(T["A8"], 2, 1, 2) + literal(0x10, 0xFE)
        self.assertEqual(lzdec.decode(data).data, b"\x10\xFE")
        self.assertEqual(lzdec.decode(data, out_type=8).data,
                         b"\x00\x00\x00\x10\x00\x00\x00\xFE")

    def test_xxxa_new_buffer(self):
        data = header(T["XXXA"], 2, 1, 8) + literal(0x10, 0xFE)
        self.assertEqual(lzdec.decode(data).data,
                         b"\x00\x00\x00\x10\x00\x00\x00\xFE")

    def test_xxxa_into_existing_pixels(self):
        data = header(T["XXXA"], 2, 1, 8) + literal(0x10, 0xFE)
        pixels = bytearray(b"\x01\x02\x03\x04\x05\x06\x07\x08")
        image = lzdec.decode(data, into=pixels)
        self.assertIs(image.data, pixels)
        self.assertEqual(pixels, b"\x01\x02\x03\x10\x05\x06\x07\xFE")

    def test_xxxa_into_left_as_it_was_on_failure(self):
        # A rejected stream writes nothing (§5.2 rule 4, §6.1).
        data = header(T["XXXA"], 2, 1, 8) + literal(0x10) + match(9, 1, 3)
        pixels = bytearray(b"\x01\x02\x03\x04\x05\x06\x07\x08")
        with self.assertRaises(lzdec.LzReject):
            lzdec.decode(data, into=pixels)
        self.assertEqual(pixels, b"\x01\x02\x03\x04\x05\x06\x07\x08")
        # Wrong size: an error in the request, nothing written.
        with self.assertRaises(lzdec.LzRequestError):
            lzdec.decode(header(T["XXXA"], 2, 1, 8) + literal(1, 2),
                         into=bytearray(7))

    def test_storage_order_whatever_top_down(self):
        payload = literal(1, 2, 3, 4, 5, 6)
        for td in (0, 1):
            image = lzdec.decode(header(T["A8"], 2, 3, 2, top_down=td) + payload)
            self.assertEqual(image.data, bytes([1, 2, 3, 4, 5, 6]))
            self.assertEqual(image.top_down, td)

    def test_rgb16_copy_copies_16_bits(self):
        data = (header(T["RGB16"], 3, 1, 6) + literal(rgb16(0x8001))
                + match(2, 1, 2))
        self.assertEqual(lzdec.decode(data).data, b"\x01\x80" * 3)


class RequestTests(unittest.TestCase):
    """§4.4, §7.5."""

    OFFERED = {
        "PLT1_LE": ("PLT1_LE", "RGB32"), "PLT1_BE": ("PLT1_BE", "RGB32"),
        "PLT4_LE": ("PLT4_LE", "RGB32"), "PLT4_BE": ("PLT4_BE", "RGB32"),
        "PLT8": ("PLT8", "RGB32"), "RGB16": ("RGB16", "RGB32"),
        "RGB24": ("RGB24", "RGB32"), "RGB32": ("RGB32",), "RGBA": ("RGBA",),
        "XXXA": ("XXXA",), "A8": ("A8", "RGB32"),
    }

    @staticmethod
    def one_pixel(name):
        t = T[name]
        if t <= 5:
            return header(t, 1, 1, 1) + literal(1)
        if name == "RGB16":
            return header(t, 1, 1, 2) + literal(rgb16(1))
        if name in ("RGB24", "RGB32"):
            return header(t, 1, 1, 3 if name == "RGB24" else 4) + literal(b"\x01\x02\x03")
        if name == "RGBA":
            return header(t, 1, 1, 4) + literal(b"\x01\x02\x03") + literal(4)
        if name == "XXXA":
            return header(t, 1, 1, 4) + literal(4)
        return header(t, 1, 1, 1) + literal(4)

    def test_every_pair(self):
        for name in self.OFFERED:
            data = self.one_pixel(name)
            for out in T:
                if out in self.OFFERED[name]:
                    lzdec.decode(data, out_type=out, palette=[0, 1])
                    lzdec.decode(data, out_type=T[out], palette=[0, 1])
                else:
                    with self.assertRaises(lzdec.LzRequestError, msg=(name, out)):
                        lzdec.decode(data, out_type=out, palette=[0, 1])
            # Omitted: the stream's own type.
            self.assertEqual(lzdec.decode(data).out_type, T[name])

    def test_not_a_type(self):
        data = self.one_pixel("A8")
        for bad in (0, 12, -1, "rgb32", "", "RGB 32", 8.0, True):
            with self.assertRaises(lzdec.LzRequestError, msg=repr(bad)):
                lzdec.decode(data, out_type=bad)

    def test_palette_needed_for_rgb32(self):
        data = self.one_pixel("PLT8")
        for pal in (None, [], [5], b"", b"\x01\x02\x03\x04"):
            with self.assertRaises(lzdec.LzRequestError, msg=repr(pal)):
                lzdec.decode(data, out_type="RGB32", palette=pal)
        lzdec.decode(data, out_type="RGB32", palette=[5, 6])
        lzdec.decode(data, out_type="RGB32", palette=b"\x00" * 8)
        # Not needed for the palette type itself.
        self.assertEqual(lzdec.decode(data).data, b"\x01")

    def test_palette_length_not_multiple_of_4(self):
        # §7.5: an error in the request (IC6: whenever a palette is given).
        for name, out in (("PLT8", "RGB32"), ("PLT8", "PLT8"), ("A8", "A8")):
            with self.assertRaises(lzdec.LzRequestError):
                lzdec.decode(self.one_pixel(name), out_type=out,
                             palette=b"\x00" * 9)

    def test_header_reported_before_request(self):
        data = header(T["A8"], 1, 1, 2) + literal(1)
        self.assertEqual(reject_of(data, out_type=99), ("stride", 20))
        self.assertEqual(reject_of(data[:20], out_type=99), ("truncated", 0))

    def test_request_reported_before_payload(self):
        # The payload is bad too; the request error comes first.
        data = header(T["A8"], 1, 1, 1) + match(3, 1, 3)
        with self.assertRaises(lzdec.LzRequestError):
            lzdec.decode(data, out_type="RGBA")


class CommandLineTests(unittest.TestCase):
    """§7.5."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def path(self, name):
        return os.path.join(self.dir.name, name)

    def put(self, name, data):
        with open(self.path(name), "wb") as f:
            f.write(data)
        return self.path(name)

    def run_cli(self, *args):
        p = subprocess.run([sys.executable, "-B", "-I", LZDEC] + list(args),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return p.returncode, p.stderr.decode("utf-8", "replace")

    def test_decoded(self):
        src = self.put("a.lz", header(T["A8"], 2, 1, 2) + literal(1, 2))
        out = self.path("a.raw")
        self.assertEqual(self.run_cli("decode", src, out), (0, ""))
        with open(out, "rb") as f:
            self.assertEqual(f.read(), b"\x01\x02")
        for as_type in ("11", "A8"):
            self.assertEqual(self.run_cli("decode", src, out, as_type)[0], 0)
        self.assertEqual(self.run_cli("decode", src, out, "8")[0], 0)
        with open(out, "rb") as f:
            self.assertEqual(f.read(), b"\x00\x00\x00\x01\x00\x00\x00\x02")

    def test_rgb16_little_endian(self):
        src = self.put("a.lz", header(T["RGB16"], 1, 1, 2) + literal(rgb16(0x1234)))
        out = self.path("a.raw")
        self.assertEqual(self.run_cli("decode", src, out)[0], 0)
        with open(out, "rb") as f:
            self.assertEqual(f.read(), b"\x34\x12")

    def test_palette_file(self):
        src = self.put("p.lz", header(T["PLT8"], 2, 1, 2) + literal(0, 1))
        pal = self.put("p.pal", (0x00030201).to_bytes(4, "little")
                       + (0x00060504).to_bytes(4, "little"))
        out = self.path("p.raw")
        self.assertEqual(self.run_cli("decode", src, out, "8", pal)[0], 0)
        with open(out, "rb") as f:
            self.assertEqual(f.read(), b"\x01\x02\x03\x00\x04\x05\x06\x00")
        bad = self.put("bad.pal", b"\x00" * 7)
        self.assertEqual(self.run_cli("decode", src, out, "8", bad)[0], 2)
        self.assertEqual(self.run_cli("decode", src, out, "8")[0], 2)

    def test_rejected(self):
        src = self.put("t.lz", header(T["A8"], 2, 1, 2) + literal(1))
        out = self.path("t.raw")
        self.assertEqual(self.run_cli("decode", src, out),
                         (1, "reject truncated 30\n"))
        self.assertFalse(os.path.exists(out))
        src = self.put("s.lz", header(T["A8"], 2 ** 15, 2 ** 15, 2 ** 15))
        self.assertEqual(self.run_cli("decode", src, out), (1, "reject size 20\n"))
        self.assertFalse(os.path.exists(out))

    def test_request_errors(self):
        src = self.put("a.lz", header(T["A8"], 1, 1, 1) + literal(1))
        out = self.path("a.raw")
        for as_type in ("0", "12", "-3", "RGBA", "rgb32", "x"):
            self.assertEqual(self.run_cli("decode", src, out, as_type)[0], 2, as_type)
        self.assertFalse(os.path.exists(out))

    def test_usage_and_io(self):
        src = self.put("a.lz", header(T["A8"], 1, 1, 1) + literal(1))
        out = self.path("a.raw")
        self.assertEqual(self.run_cli()[0], 4)
        self.assertEqual(self.run_cli("decode", src)[0], 4)
        self.assertEqual(self.run_cli("encode", src, out)[0], 4)
        self.assertEqual(self.run_cli("decode", src, out, "8", "p", "extra")[0], 4)
        self.assertEqual(self.run_cli("decode", self.path("missing.lz"), out)[0], 4)
        self.assertEqual(self.run_cli("decode", src, out, "8",
                                      self.path("missing.pal"))[0], 4)
        self.assertEqual(self.run_cli("decode", src,
                                      os.path.join(self.path("no-dir"), "o"))[0], 4)


@unittest.skipUnless(os.path.exists(os.path.join(CORPUS, "manifest.json")),
                     "corpus not found next to lz-py/")
class CorpusTests(unittest.TestCase):
    """§7.1: every output of every case, against the manifest's SHA-256."""

    def test_corpus(self):
        with open(os.path.join(CORPUS, "manifest.json")) as f:
            manifest = json.load(f)
        count = 0
        for case in manifest["cases"]:
            with open(os.path.join(CORPUS, case["name"] + ".lz"), "rb") as f:
                data = f.read()
            palette = None
            pal_path = os.path.join(CORPUS, case["name"] + ".pal")
            if os.path.exists(pal_path):
                with open(pal_path, "rb") as f:
                    palette = f.read()
            h = lzdec.read_header(data)
            self.assertEqual((h.type, h.width, h.height, h.stride, h.top_down),
                             (case["type"], case["width"], case["height"],
                              case["stride"], case["top_down"]), case["name"])
            for out_name, digest in sorted(case["outputs"].items()):
                image = lzdec.decode(data, out_type=out_name, palette=palette)
                self.assertEqual(hashlib.sha256(image.data).hexdigest(), digest,
                                 "%s as %s" % (case["name"], out_name))
                count += 1
        self.assertEqual(count, 649)


if __name__ == "__main__":
    unittest.main()
