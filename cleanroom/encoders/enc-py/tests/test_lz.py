# SPDX-License-Identifier: MIT OR Apache-2.0
# Copyright (c) 2026 The enc-py authors
"""Tests of lzenc, from the LZ specification (draft 0.9; they follow draft
0.10, which is editorial)."""

import os
import random
import unittest

import common
import lzenc
import specparse


def noise(rng, count):
    return bytes(rng.randrange(256) for _ in range(count))


class ItemTest(unittest.TestCase):
    def parse_match(self, data, k):
        """LZ §3.3, on the bytes of one match item: (L, d, bytes used)."""
        r = specparse.Reader(data)
        c = r.byte()
        self.assertGreaterEqual(c, 32)
        ell = c >> 5
        if ell == 7:
            while True:
                extra = r.byte()
                ell += extra
                if extra < 255:
                    break
        b = r.byte()
        if (c & 31) == 31 and b == 255:
            d = 8192 + r.byte() * 256 + r.byte()
        else:
            d = ((c & 31) << 8) + b + 1
        return ell - 1 + k, d, r.pos

    def test_match_forms(self):
        # LZ §3.3: near distances 1..8191, far 8192..73727; length field and
        # its extension; minimum match k of each unit size.
        for k in (3, 2, 1):
            for length in (k, k + 1, k + 5, k + 6, k + 7, k + 260, k + 261, k + 262, k + 1000):
                for distance in (1, 2, 255, 256, 8190, 8191, 8192, 8193, 73726, 73727):
                    out = bytearray()
                    lzenc.write_match(out, length, distance, k)
                    self.assertEqual(self.parse_match(bytes(out), k),
                                     (length, distance, len(out)))

    def test_extension_bytes(self):
        out = bytearray()
        lzenc.write_match(out, 3 + 6, 1, 3)  # ell = 7: one extension byte, 0
        self.assertEqual(bytes(out), bytes([7 << 5, 0, 0]))
        out = bytearray()
        lzenc.write_match(out, 3 + 6 + 255, 1, 3)  # ell = 262: 255 then 0
        self.assertEqual(bytes(out), bytes([7 << 5, 255, 0, 0]))

    def test_literal_run(self):
        out = bytearray()
        lzenc.write_literal_run(out, [b"\1\2\3"] * 32)
        self.assertEqual(out[0], 31)
        self.assertEqual(len(out), 1 + 96)


def case_images(rng):
    """Images that call for every item form of LZ §3."""
    # A8 (one-byte units): far and near matches at the reach limits, a long
    # run, literal runs of 32 and more.
    block = noise(rng, 300)
    raw = block + noise(rng, 73727 - 300) + block  # distance 73 727, the largest
    yield "a8 far max", 11, len(raw), 1, 1, raw
    head = noise(rng, 40)
    raw = head + noise(rng, 8191 - 40) + head + noise(rng, 8192 - 40) + head
    yield "a8 near/far boundary", 11, len(raw), 1, 0, raw  # distances 8191, 8192
    yield "a8 long run", 11, 100, 30, 1, bytes([5]) * 3000
    yield "a8 period 3", 11, 50, 4, 0, bytes([1, 2, 3]) * 66 + bytes([9, 9])
    # Each type, with mixed content.
    for type_value in range(1, 12):
        for width, height in ((1, 1), (9, 5), (31, 2), (17, 13), (64, 20)):
            stride = lzenc.stride_of(type_value, width)
            row_kinds = [noise(rng, stride), bytes([rng.randrange(256)]) * stride]
            rows = []
            for y in range(height):
                if y % 3 == 2 and rows:
                    rows.append(rows[-1])
                else:
                    rows.append(row_kinds[y % 2] if y % 2 else noise(rng, stride))
            yield ("type %d %dx%d" % (type_value, width, height), type_value, width,
                   height, (width + height) % 2, b"".join(rows))


def expected_output(type_value, raw):
    """LZ §4.3, §7.5: the output of the stream's own type."""
    return specparse.mask_raw(type_value, raw)


class StreamTest(unittest.TestCase):
    def test_round_trip_and_forms(self):
        rng = random.Random(10)
        totals = __import__("collections").Counter()
        for name, type_value, width, height, top_down, raw in case_images(rng):
            with self.subTest(name):
                stream = lzenc.encode(type_value, width, height, top_down, raw)
                header, payloads, stats = specparse.parse_lz(stream)
                self.assertEqual(header, dict(type=type_value, width=width, height=height,
                                              stride=lzenc.stride_of(type_value, width),
                                              top_down=top_down))
                self.assertEqual(specparse.units_to_raw(type_value, payloads),
                                 expected_output(type_value, raw))
                totals.update({k: v for k, v in stats.items() if not k.startswith(("largest", "longest"))})
                totals["largest distance"] = max(totals["largest distance"], stats["largest distance"])
        for key in ("literal runs", "literal runs of 32 units", "near matches", "far matches",
                    "length extensions", "matches that overlap their output"):
            self.assertGreater(totals[key], 0, key)
        self.assertEqual(totals["largest distance"], 73727)

    def test_rgba_two_payloads(self):
        # LZ §4.5: the alpha payload starts afresh; its distances count from
        # its own first unit.
        raw = bytes([1, 2, 3, 200]) * 50
        stream = lzenc.encode(9, 10, 5, 1, raw)
        _, payloads, _ = specparse.parse_lz(stream)
        self.assertEqual(len(payloads), 2)
        self.assertEqual(payloads[1], [b"\xc8"] * 50)

    def test_rgb16_keeps_bit15(self):
        # LZ §4.1: an RGB16 unit is all 16 bits, so a copy copies bit 15 too;
        # the encoder compares all 16 bits, and the output equals the input.
        raw = bytes([0x34, 0x12, 0x34, 0x92]) * 20
        stream = lzenc.encode(6, 40, 1, 1, raw)
        _, payloads, _ = specparse.parse_lz(stream)
        self.assertEqual(specparse.units_to_raw(6, payloads), raw)

    def test_rejects_bad_input(self):
        with self.assertRaises(lzenc.EncodeError):
            lzenc.encode(12, 1, 1, 1, b"\0")
        with self.assertRaises(lzenc.EncodeError):
            lzenc.encode(5, 3, 1, 1, b"\0\0")
        with self.assertRaises(lzenc.EncodeError):
            lzenc.encode(5, 1, 1, 2, b"\0")


class DecodeTest(unittest.TestCase):
    """Streams decoded by the package's decoder and the reference driver,
    both run as black boxes, to the stream's own type (LZ §7.5)."""

    def test_decoders(self):
        rng = random.Random(11)
        folder = common.scratch_dir()
        for number, (name, type_value, width, height, top_down, raw) in enumerate(case_images(rng)):
            stream = lzenc.encode(type_value, width, height, top_down, raw)
            path = os.path.join(folder, "%d.lz" % number)
            common.write(path, stream)
            for command in (common.decoder("lz"), common.reference("lz")):
                if command is None:
                    continue
                with self.subTest(name, command=command[-1]):
                    out = os.path.join(folder, "%d.raw" % number)
                    result = common.run(command + ["decode", path, out])
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(common.read(out), expected_output(type_value, raw))


if __name__ == "__main__":
    unittest.main()
