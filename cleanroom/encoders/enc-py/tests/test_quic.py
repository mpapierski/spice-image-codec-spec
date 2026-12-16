# SPDX-License-Identifier: MIT OR Apache-2.0
# Copyright (c) 2026 The enc-py authors
"""Tests of quicenc, from the QUIC specification (draft 0.14)."""

import hashlib
import os
import random
import unittest

import common
import quicenc


def bits_of(value, length):
    return format(value, "0%db" % length) if length else ""


class TablesTest(unittest.TestCase):
    def test_annex_a_hash(self):
        # QUIC Annex A: the SHA-256 of the 256 values as bytes.
        self.assertEqual(len(quicenc.K), 256)
        self.assertEqual(hashlib.sha256(bytes(quicenc.K)).hexdigest(),
                         "049c5ce52b57f4f89a5804ffdfc5b13dddb6dd6ff7df339671b23759fe705b22")

    def test_annex_a_balance(self):
        # QUIC Annex A: each value 0..63 occurs exactly four times.
        for value in range(64):
            self.assertEqual(quicenc.K.count(value), 4)

    def test_annex_b(self):
        # QUIC Annex B: P_k, N_k, S_k, and the escape length P_k + S_k.
        b8 = {0: (18, 18, 8), 1: (18, 36, 8), 2: (18, 72, 8), 3: (18, 144, 7),
              4: (15, 240, 4), 5: (7, 224, 5), 6: (3, 192, 6), 7: (1, 128, 7)}
        b5 = {0: (21, 21, 4), 1: (15, 30, 1), 2: (7, 28, 2), 3: (3, 24, 3), 4: (1, 16, 4)}
        for b, table in ((8, b8), (5, b5)):
            for k, expected in table.items():
                self.assertEqual(quicenc.code_parameters(b, k), expected, (b, k))

    def test_codeword_lengths(self):
        # QUIC §3.2: escape codewords never exceed 26 bits (b = 8) or 25 (b = 5).
        for b, limit in ((8, 26), (5, 25)):
            for k in range(b):
                for s in range(1 << b):
                    value, length = quicenc.codeword(s, b, k)
                    self.assertLessEqual(length, limit)
                    self.assertEqual(value >> length, 0)

    def test_top_rank(self):
        # QUIC Annex B: at k = b - 1 every codeword is s in b bits with its
        # most significant bit inverted; 179 is 00110011 and 0 is 10000000.
        self.assertEqual(bits_of(*quicenc.codeword(179, 8, 7)), "00110011")
        self.assertEqual(bits_of(*quicenc.codeword(0, 8, 7)), "10000000")
        for b in (8, 5):
            for s in range(1 << b):
                value, length = quicenc.codeword(s, b, b - 1)
                self.assertEqual((length, value), (b, s ^ (1 << (b - 1))))

    def test_prefix_free(self):
        # QUIC §3.2: each code is prefix-free, so every symbol decodes back
        # by the procedure of QUIC §3.3.
        for b in (8, 5):
            for k in range(b):
                p, n, suffix = quicenc.code_parameters(b, k)
                for s in range(1 << b):
                    text = bits_of(*quicenc.codeword(s, b, k))
                    z = len(text) - len(text.lstrip("0"))
                    if z < p:
                        decoded = z * (1 << k) + int(text[z + 1:z + 1 + k] or "0", 2)
                        self.assertEqual(len(text), z + 1 + k)
                    else:
                        decoded = n + int(text[p:] or "0", 2)
                        self.assertEqual(len(text), p + suffix)
                    self.assertEqual(decoded, s, (b, k, s))


class ModelTest(unittest.TestCase):
    def test_fold(self):
        # QUIC §4.1: the example, and fold being one-to-one.
        self.assertEqual(quicenc.fold(166, 8), 179)
        for b in (8, 5):
            self.assertEqual(sorted(quicenc.fold(e, b) for e in range(1 << b)),
                             list(range(1 << b)))

    def test_buckets(self):
        # QUIC §4.4: the bucket table.
        groups8 = [[0], [1, 2], range(3, 7), range(7, 15), range(15, 31),
                   range(31, 63), range(63, 127), range(127, 256)]
        for index, group in enumerate(groups8):
            for v in group:
                self.assertEqual(quicenc.bucket_index(v, 8), index)
        groups5 = [[0], [1, 2], range(3, 7), range(7, 15), range(15, 32)]
        for index, group in enumerate(groups5):
            for v in group:
                self.assertEqual(quicenc.bucket_index(v, 5), index)

    def test_worked_example_updates(self):
        # QUIC §5.4: the counters and ranks after the first updates.
        b0, b7 = quicenc.Bucket(8), quicenc.Bucket(8)
        b0.update(179, 110)
        self.assertEqual((b0.counters, b0.rank), ([26, 26, 26, 25, 16, 11, 9, 8], 7))
        b7.update(0, 110)
        self.assertEqual((b7.counters, b7.rank), ([1, 2, 3, 4, 5, 6, 7, 8], 0))
        b0.update(0, 110)
        self.assertEqual((b0.counters, b0.rank), ([27, 28, 29, 29, 21, 17, 16, 16], 7))
        b0.update(0, 110)
        self.assertEqual((b0.counters, b0.rank), ([28, 30, 32, 33, 26, 23, 23, 24], 6))

    def test_halving(self):
        # QUIC §4.5: the rank is chosen before halving, and halving needs the
        # smallest counter strictly above T.
        bucket = quicenc.Bucket(8)
        bucket.counters = [100, 100, 100, 100, 100, 100, 100, 102]
        bucket.update(0, 110)  # lengths 1..8: 101 102 103 ... 110; m = 101
        self.assertEqual(bucket.counters, [101, 102, 103, 104, 105, 106, 107, 110])
        self.assertEqual(bucket.rank, 0)
        bucket.counters = [109, 110, 111, 112, 113, 114, 115, 116]
        bucket.update(0, 110)  # m = 110, not above T: no halving
        self.assertEqual(bucket.counters[0], 110)
        bucket.update(0, 110)  # m = 111 > 110: halve
        self.assertEqual(bucket.counters[0], 111 >> 1)

    def test_segment_end(self):
        # QUIC §6.3: the closed form agrees with a scan of the columns.
        for width in (1, 2, 3, 7, 683, 2047, 2048, 2049, 4097, 5000, 13000):
            for y in range(0, 14000 // width + 2):
                for x in range(0, width, max(1, width // 50)):
                    t = quicenc.step_of(y * width + x)
                    e = x + 1
                    while e < width and quicenc.step_of(y * width + e) == t:
                        e += 1
                    self.assertEqual(quicenc.segment_end(x, y, width), e, (width, y, x))


class RunCodeTest(unittest.TestCase):
    def decode_run(self, bits, r):
        """QUIC §3.5, decode_run, on a string of bits."""
        pos = 0
        n = 0
        while bits[pos] == "1":
            pos += 1
            n += 1 << quicenc.J[r]
            if r < 31:
                r += 1
        pos += 1
        if quicenc.J[r] > 0:
            n += int(bits[pos:pos + quicenc.J[r]], 2)
            pos += quicenc.J[r]
        if r > 0:
            r -= 1
        return n, r, pos

    def test_round_trip(self):
        encoder = quicenc.QuicEncoder("gray", 1, 1, b"\0")
        state = quicenc.CodingState([])
        rng = random.Random(1)
        for n in [0, 1, 2, 3, 7, 100, 69997] + [rng.randrange(5000) for _ in range(300)]:
            for r in (0, 5, 17, 30, 31):
                encoder.bits = quicenc.BitWriter()
                state.r = r
                encoder.write_run(state, n)
                start = len(encoder.bits.data) * 8
                text = "".join(format(byte, "08b") for byte in
                               [b for i in range(0, len(encoder.bits.data), 4)
                                for b in reversed(encoder.bits.data[i:i + 4])])
                text += bits_of(encoder.bits.pending, encoder.bits.pending_bits)
                decoded, r_after, used = self.decode_run(text, r)
                self.assertEqual((decoded, r_after, used), (n, state.r, encoder.bits.pos),
                                 (n, r, start))


class StreamTest(unittest.TestCase):
    def test_worked_example(self):
        # QUIC §3.6: corpus case gray_flat_4x4, every pixel 166.
        expected = bytes.fromhex(
            "51554943 00000000 01000000 04000000"
            "04000000 80808033 80f782c0 00000000")
        encoder = quicenc.QuicEncoder("gray", 4, 4, bytes([166]) * 16)
        self.assertEqual(encoder.encode(), expected)
        self.assertEqual(encoder.payload_end, 218)

    def test_length_and_trailer(self):
        # QUIC §2.5: ceil(E / 32) + 1 words, zero padding, zero trailer.
        rng = random.Random(2)
        for width, height in ((1, 1), (5, 3), (31, 2), (64, 9)):
            raw = bytes(rng.randrange(256) for _ in range(width * height * 4))
            encoder = quicenc.QuicEncoder("rgba", width, height, raw)
            stream = encoder.encode()
            e = encoder.payload_end
            self.assertEqual(len(stream), 4 * ((e + 31) // 32 + 1))
            self.assertEqual(stream[-4:], b"\0\0\0\0")
            last = int.from_bytes(stream[-8:-4], "little")
            if e % 32:
                self.assertEqual(last & ((1 << (32 - e % 32)) - 1), 0)

    def test_header(self):
        # QUIC §2.1: five little-endian words.
        for name, (value, _, pixel_bytes, _) in quicenc.TYPES.items():
            stream = quicenc.encode(name, 3, 2, bytes(6 * pixel_bytes))
            words = [int.from_bytes(stream[i:i + 4], "little") for i in range(0, 20, 4)]
            self.assertEqual(words, [0x43495551, 0, value, 3, 2])

    def test_rejects_bad_input(self):
        with self.assertRaises(quicenc.EncodeError):
            quicenc.encode("gray", 0, 1, b"")
        with self.assertRaises(quicenc.EncodeError):
            quicenc.encode("gray", 2, 2, b"\0\0\0")
        with self.assertRaises(quicenc.EncodeError):
            quicenc.encode("rgb48", 1, 1, b"\0")


def make_image(kind, type_name, width, height, rng):
    pixel_bytes = quicenc.TYPES[type_name][2]
    count = width * height
    if kind == "noise":
        return bytes(rng.randrange(256) for _ in range(count * pixel_bytes))
    if kind == "flat":
        return bytes(rng.randrange(256) for _ in range(pixel_bytes)) * count
    if kind == "stripes":
        colours = [bytes(rng.randrange(256) for _ in range(pixel_bytes)) for _ in range(3)]
        return b"".join(colours[(x // 5) % 3] for _ in range(height) for x in range(width))
    if kind == "mixed":
        colours = [bytes(rng.randrange(256) for _ in range(pixel_bytes)) for _ in range(4)]
        out = bytearray()
        for y in range(height):
            for x in range(width):
                if (x // 7 + y // 3) % 3 == 0:
                    out += bytes(rng.randrange(256) for _ in range(pixel_bytes))
                else:
                    out += colours[(x // 11) % 4]
        return bytes(out)
    raise ValueError(kind)


def expected_output(type_name, raw):
    """QUIC §8.1, §6.4: the decoded layout of the stream's own type: RGB32
    has X = 0, RGB16 has bit 15 = 0."""
    if type_name == "rgb32":
        return bytes(b if i % 4 != 3 else 0 for i, b in enumerate(raw))
    if type_name == "rgb16":
        return bytes(b if i % 2 == 0 else b & 0x7F for i, b in enumerate(raw))
    return raw


class DecodeTest(unittest.TestCase):
    """Streams decoded by the package's decoder and the reference driver,
    both run as black boxes."""

    CASES = [
        ("noise", 1, 1), ("noise", 3, 3), ("flat", 4, 4), ("stripes", 17, 13),
        ("mixed", 64, 9), ("flat", 2049, 3), ("stripes", 4097, 2),
        ("mixed", 2047, 2), ("noise", 1, 7), ("flat", 7, 1),
    ]

    def check(self, type_name, width, height, raw, stats=None):
        encoder = quicenc.QuicEncoder(type_name, width, height, raw)
        stream = encoder.encode()
        if stats is not None:
            stats.update(encoder.stats)
        folder = common.scratch_dir()
        path = os.path.join(folder, "s.quic")
        common.write(path, stream)
        expected = expected_output(type_name, raw)
        for command in (common.decoder("quic"), common.reference("quic")):
            if command is None:
                continue
            out = os.path.join(folder, "out.raw")
            result = common.run(command + ["decode", path, out])
            self.assertEqual(result.returncode, 0, (command, result.stderr))
            self.assertEqual(common.read(out), expected, (command, type_name, width, height))

    def test_all_types(self):
        rng = random.Random(3)
        stats = __import__("collections").Counter()
        for type_name in quicenc.TYPES:
            for kind, width, height in self.CASES:
                with self.subTest(type=type_name, kind=kind, size=(width, height)):
                    self.check(type_name, width, height,
                               make_image(kind, type_name, width, height, rng), stats)
        # Every kind of unit occurs (README: exercise the format).
        for key in ("plain codewords", "escape codewords", "run codes of length 0",
                    "run codes of length 1 or more", "runs stopped by a step boundary"):
            self.assertGreater(stats[key], 0, key)

    def test_long_run(self):
        # QUIC §8.3: a run of 69 997 pixels takes r to 31.
        encoder = quicenc.QuicEncoder("gray", 70000, 2, bytes([9]) * 140000)
        encoder.encode()
        self.assertGreater(encoder.stats["run blocks at r = 31"], 0)
        self.check("gray", 70000, 2, bytes([9]) * 140000)

    def test_rgb16_bit15(self):
        # QUIC §2.2: the encoder ignores bit 15; decoders write it as 0.
        rng = random.Random(4)
        raw = bytes(rng.randrange(256) for _ in range(2 * 40 * 6))
        self.check("rgb16", 40, 6, raw)


if __name__ == "__main__":
    unittest.main()
