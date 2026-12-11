# SPDX-License-Identifier: MIT OR Apache-2.0
# Copyright (c) 2026 the glz-py contributors
"""Tests of §2 (header) and §3 (payload) of the GLZ specification, draft 0.2, for one stream."""

import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import glzbuild as gb  # noqa: E402
import glzdec  # noqa: E402
from glzdec import Rejection  # noqa: E402


def decode_one(data, out_type=None, palette=None, **session_options):
    """Decode a single stream as a session of one (§4.1); return its Result."""
    session = glzdec.Session(**session_options)
    results = session.submit(data, out_type, palette, tag=0) + session.finish()
    assert len(results) == 1, results
    return results[0]


def rejection(data, **options):
    result = decode_one(data, **options)
    assert result.status == "reject", result
    return result.code, result.offset


class HeaderTests(unittest.TestCase):
    """§2.1, §2.3, and the offsets of §7.4."""

    def good(self, **fields):
        return gb.header(8, 3, 2, image_id=5, head=7, **fields)

    def test_fields(self):
        h = glzdec.parse_header(gb.header(5, 13, 4, image_id=2**64 - 1, head=2**32 - 1,
                                          top_down=0))
        self.assertEqual((h.type, h.top_down, h.width, h.height, h.stride, h.id, h.head),
                         (5, 0, 13, 4, 13, 2**64 - 1, 2**32 - 1))

    def test_rule1_truncated(self):
        full = self.good()
        for length in range(33):
            with self.assertRaises(Rejection) as caught:
                glzdec.parse_header(full[:length])
            self.assertEqual((caught.exception.code, caught.exception.offset), ("truncated", 0))
        # Rule 1 comes first: a short stream with a bad magic is truncated.
        with self.assertRaises(Rejection) as caught:
            glzdec.parse_header(b"\0" * 10)
        self.assertEqual(caught.exception.code, "truncated")

    def check(self, data, code, offset):
        with self.assertRaises(Rejection) as caught:
            glzdec.parse_header(data)
        self.assertEqual((caught.exception.code, caught.exception.offset), (code, offset))

    def test_rule2_magic(self):
        self.check(self.good(magic=0x4C5A2020), "magic", 0)
        self.check(self.good(magic=0x4C5A2020, version=0), "magic", 0)

    def test_rule3_version(self):
        self.check(self.good(version=0x00010000), "version", 4)
        self.check(self.good(version=0x00010001 + (1 << 16)), "version", 4)

    def test_rule4_type(self):
        for t in (0, 12, 13, 14, 15):
            self.check(self.good(type_byte=0x10 | t), "type", 8)
        # Rule 4 before rule 5.
        self.check(self.good(type_byte=0xF0), "type", 8)

    def test_rule5_order(self):
        for order in range(2, 16):
            self.check(self.good(type_byte=(order << 4) | 8), "order", 8)
        for order in (0, 1):
            self.assertEqual(glzdec.parse_header(self.good(type_byte=(order << 4) | 8)).top_down,
                             order)

    def test_rule6_empty(self):
        self.check(gb.header(8, 0, 2, stride=0), "empty", 9)
        self.check(gb.header(8, 3, 0), "empty", 13)
        self.check(gb.header(8, 0, 0, stride=0), "empty", 9)
        self.check(gb.header(8, 0, 2, stride=99), "empty", 9)     # rule 6 before rule 8

    def test_rules7_8_stride(self):
        expected = {1: 2, 2: 2, 3: 5, 4: 5, 5: 9, 6: 18, 7: 27, 8: 36, 9: 36, 10: 36, 11: 9}
        for t, stride in expected.items():                          # W = 9
            glzdec.parse_header(gb.header(t, 9, 1, stride=stride))
            self.check(gb.header(t, 9, 1, stride=stride + 1), "stride", 17)
            self.check(gb.header(t, 9, 1, stride=stride - 1), "stride", 17)
        # §1.1: no wrap-around: W * 4 with W = 2**30 is 2**32, which no stride equals.
        self.check(gb.header(8, 2**30, 1, stride=0), "stride", 17)
        glzdec.parse_header(gb.header(5, 2**32 - 1, 1, stride=2**32 - 1))
        glzdec.parse_header(gb.header(1, 2**32 - 1, 1, stride=2**29))

    def test_units(self):
        self.assertEqual(glzdec.parse_header(gb.header(1, 9, 3)).units, 6)      # S * H
        self.assertEqual(glzdec.parse_header(gb.header(8, 9, 3)).units, 27)     # W * H
        self.assertEqual(glzdec.parse_header(gb.header(9, 9, 3)).units, 27)


class LiteralTests(unittest.TestCase):
    """§3.1, §3.2, §3.6."""

    def test_units_of_each_type(self):
        cases = [  # (type, width, payload units, own-type output)
            (5, 3, b"\x01\x02\x03", b"\x01\x02\x03"),
            (11, 3, b"\x01\x02\x03", b"\x01\x02\x03"),
            (6, 2, b"\x12\x34\x56\x78", b"\x34\x12\x78\x56"),        # v >> 8 first; output LE
            (7, 2, b"\x01\x02\x03\x04\x05\x06", b"\x01\x02\x03\x04\x05\x06"),
            (8, 2, b"\x01\x02\x03\x04\x05\x06", b"\x01\x02\x03\x00\x04\x05\x06\x00"),
            (10, 2, b"\x07\x08", b"\x00\x00\x00\x07\x00\x00\x00\x08"),
        ]
        for t, width, units, output in cases:
            unit_size = gb.UNIT_SIZE[t]
            result = decode_one(gb.stream(t, width, 1, gb.literal(units, unit_size)))
            self.assertEqual((result.status, result.output), ("ok", output), t)

    def test_rgba_two_passes(self):
        colour = b"\x01\x02\x03\x04\x05\x06"
        payload = gb.literal(colour, 3) + gb.literal(b"\x80\x90", 1)
        result = decode_one(gb.stream(9, 2, 1, payload))
        self.assertEqual(result.output, b"\x01\x02\x03\x80\x04\x05\x06\x90")

    def test_long_literals(self):
        units = bytes(range(100))
        result = decode_one(gb.stream(5, 100, 1, gb.literal(units, 1)))
        self.assertEqual(result.output, units)

    def test_literal_past_end(self):
        data = gb.stream(5, 3, 1, bytes([3]) + b"\x01\x02\x03\x04")
        self.assertEqual(rejection(data), ("literal-past-end", 33))
        # §3.2: the run is checked before its bytes are read.
        self.assertEqual(rejection(gb.stream(5, 3, 1, bytes([3]))), ("literal-past-end", 33))
        data = gb.stream(5, 3, 1, b"\x00\x01" + bytes([2]) + b"\x02\x03\x04")
        self.assertEqual(rejection(data), ("literal-past-end", 35))

    def test_truncated(self):
        # A missing control byte: the stream's length.
        self.assertEqual(rejection(gb.stream(5, 3, 1, b"")), ("truncated", 33))
        self.assertEqual(rejection(gb.stream(5, 3, 1, b"\x00\x01")), ("truncated", 35))
        # A run whose bytes are missing: its control byte.
        self.assertEqual(rejection(gb.stream(8, 2, 1, b"\x01\x01\x02\x03\x04")),
                         ("truncated", 33))
        # RGBA: a missing alpha pass.
        self.assertEqual(rejection(gb.stream(9, 1, 1, b"\x00\x01\x02\x03")), ("truncated", 37))

    def test_trailing(self):
        data = gb.stream(5, 2, 1, gb.literal(b"\x01\x02", 1) + b"\x00")
        self.assertEqual(rejection(data), ("trailing", 36))
        data = gb.stream(9, 1, 1, gb.literal(b"\x01\x02\x03", 3) + gb.literal(b"\x04", 1)
                         + b"\xff\xff")
        self.assertEqual(rejection(data), ("trailing", 39))


class MatchTests(unittest.TestCase):
    """§3.3, §3.4."""

    def test_every_form_of_one_match_decodes_the_same(self):
        prefix = gb.literal(bytes(range(10)), 1)
        expected = bytes(range(10)) + bytes(range(4, 8))
        forms = [dict(far=0, k=k) for k in range(4)]
        forms += [dict(far=1, k=k, y=y) for k in range(4) for y in (False, True)]
        for form in forms:
            data = gb.stream(5, 14, 1, prefix + gb.match(4, 1, 5, **form))
            result = decode_one(data)
            self.assertEqual((result.status, result.output), ("ok", expected), form)

    def test_length_bias_per_unit_size(self):
        # The shortest match (l = 1) is 3 units of 1 byte, 2 of RGB16, 1 of 3 bytes.
        for t, width, unit_size, length in ((5, 4, 1, 3), (6, 3, 2, 2), (8, 2, 3, 1)):
            unit = bytes(range(1, unit_size + 1))
            data = gb.stream(t, width, 1, gb.literal(unit, unit_size)
                             + bytes([0x20, 0x00, 0x00]))      # l = 1, F = 0, o = 0, D = 0
            result = decode_one(data, out_type=t)
            self.assertEqual(result.status, "ok", t)
            self.assertEqual(width, 1 + length)

    def test_length_extension(self):
        for length in (9, 10, 11, 264, 265, 266, 1000):
            data = gb.stream(5, 1 + length, 1, b"\x00\xaa" + gb.match(length, 1, 0))
            result = decode_one(data)
            self.assertEqual((result.status, result.output), ("ok", b"\xaa" * (1 + length)))

    def test_overlapping_copies(self):
        data = gb.stream(8, 7, 1, gb.literal(b"\x01\x02\x03\x04\x05\x06", 3)
                         + gb.match(5, 3, 1))                 # d = 2, L = 5
        pixels = [b"\x01\x02\x03\x00", b"\x04\x05\x06\x00"]
        self.assertEqual(decode_one(data).output, b"".join(pixels * 3 + pixels[:1]))

    def test_far_offsets_within_image(self):
        n = (1 << 17) + 5
        units = bytes(i & 255 for i in range(n))
        payload = gb.literal(units, 1) + gb.match(3, 1, n - 1)    # d = n: the first unit
        result = decode_one(gb.stream(5, n + 3, 1, payload))
        self.assertEqual(result.output, units + units[:3])

    def test_match_before_start(self):
        data = gb.stream(5, 5, 1, gb.literal(b"\x01\x02", 1) + gb.match(3, 1, 2))
        self.assertEqual(rejection(data), ("match-before-start", 36))
        # §3.4: d > n is reported before n + L > N.
        data = gb.stream(5, 3, 1, gb.literal(b"\x01\x02", 1) + gb.match(9, 1, 2))
        self.assertEqual(rejection(data), ("match-before-start", 36))
        data = gb.stream(5, 3, 1, gb.match(3, 1, 0))
        self.assertEqual(rejection(data), ("match-before-start", 33))

    def test_match_past_end(self):
        data = gb.stream(5, 4, 1, gb.literal(b"\x01\x02", 1) + gb.match(3, 1, 0))
        self.assertEqual(rejection(data), ("match-past-end", 36))

    def test_huge_length_does_not_wrap(self):
        # §1.1: about 2**32 / 255 bytes of 255 would wrap a 32-bit counter. Use a length that
        # is merely huge: it must be reported as past the end.
        data = gb.stream(5, 4, 1, b"\x00\x01" + bytes([0xE0]) + b"\xff" * 20000 + b"\x00"
                         + b"\x00\x00")
        self.assertEqual(rejection(data), ("match-past-end", 35))

    def test_truncated_match(self):
        prefix = gb.literal(b"\x01\x02\x03\x04", 1)
        full = gb.match(300, 1, 1, far=1, k=2, y=True)
        for cut in range(1, len(full)):
            data = gb.stream(5, 304, 1, prefix + full[:cut])
            self.assertEqual(rejection(data), ("truncated", 38), cut)

    def test_alpha_pass_counts_its_own_units(self):
        colour = gb.literal(b"\x01\x02\x03", 3) + gb.match(1, 3, 0)          # 2 units
        # In the alpha pass, d = 1 with n = 0 is before the start, though the colour pass has
        # 2 units.
        data = gb.stream(9, 2, 1, colour + gb.match(3, 1, 0))
        self.assertEqual(rejection(data), ("match-before-start", 40))


if __name__ == "__main__":
    unittest.main()
