"""Examples, tables and rules of the specification, one test per item."""

import hashlib
import os
import subprocess
import sys
import tempfile
import unittest

from helpers import CLEANROOM, QUIC_PY, flip_bit, header_words, stream, words_to_bytes

from quicpy import DecodeOptions, Rejected, RequestError, ResourceLimit, decode, decode_stream
from quicpy import to_layout
from quicpy.arith import ceil_log2, floor_log2, pow2
from quicpy.bits import BitReader
from quicpy.codes import J, codeword_length, plain_count, prefix_length, suffix_length
from quicpy.model import bucket_index, unfold
from quicpy.schedule import K, segment_end

# Spec 3.6: the 32-byte stream of corpus case gray_flat_4x4.
FLAT_4X4 = bytes([
    0x51, 0x55, 0x49, 0x43, 0x00, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x04, 0x00, 0x00, 0x00,
    0x04, 0x00, 0x00, 0x00, 0x80, 0x80, 0x80, 0x33, 0x80, 0xf7, 0x82, 0xc0, 0x00, 0x00, 0x00, 0x00,
])


def reject_of(data, **options):
    try:
        decode(data, DecodeOptions(**options))
    except Rejected as error:
        return (error.code, error.position)
    raise AssertionError("expected a rejection")


class AnnexA(unittest.TestCase):
    def test_sha256(self):
        # Annex A: SHA-256 of the 256 values as bytes, in order.
        self.assertEqual(len(K), 256)
        self.assertEqual(hashlib.sha256(bytes(K)).hexdigest(),
                         "049c5ce52b57f4f89a5804ffdfc5b13dddb6dd6ff7df339671b23759fe705b22")

    def test_balanced(self):
        # Annex A: each value 0...63 occurs exactly four times.
        for value in range(64):
            self.assertEqual(K.count(value), 4)


class AnnexB(unittest.TestCase):
    def test_tables(self):
        # Annex B (informative): P_k, N_k, S_k, plain lengths and escape length, both b.
        table = {
            8: [(18, 18, 8, 18, 26), (18, 36, 8, 19, 26), (18, 72, 8, 20, 26),
                (18, 144, 7, 21, 25), (15, 240, 4, 19, 19), (7, 224, 5, 12, 12),
                (3, 192, 6, 9, 9), (1, 128, 7, 8, 8)],
            5: [(21, 21, 4, 21, 25), (15, 30, 1, 16, 16), (7, 28, 2, 9, 9), (3, 24, 3, 6, 6),
                (1, 16, 4, 5, 5)],
        }
        for b, rows in table.items():
            for k, (p, n, s, longest_plain, escape) in enumerate(rows):
                self.assertEqual(prefix_length(b, k), p)
                self.assertEqual(plain_count(b, k), n)
                self.assertEqual(suffix_length(b, k), s)
                self.assertEqual(codeword_length(0, b, k), 1 + k)
                self.assertEqual(codeword_length(n - 1, b, k), longest_plain)
                self.assertEqual(codeword_length(n, b, k), escape)

    def test_j_table(self):
        # Spec 3.5: 32 entries, J[0] first.
        self.assertEqual(len(J), 32)
        self.assertEqual(J[:4], [0, 0, 0, 0])
        self.assertEqual(J[24:], [8, 9, 10, 11, 12, 13, 14, 15])


class Notation(unittest.TestCase):
    def test_arith(self):
        # Spec 1.1.
        self.assertEqual([pow2(n) for n in range(6)], [1, 2, 4, 8, 16, 32])
        self.assertEqual([ceil_log2(x) for x in (1, 2, 3, 4, 5, 238)], [0, 1, 2, 2, 3, 8])
        self.assertEqual([floor_log2(x) for x in (1, 2, 3, 4, 7, 8, 256)], [0, 1, 1, 2, 2, 3, 8])

    def test_bit_order(self):
        # Spec 1.2 example: bytes 51 55 49 43 form 0x43495551; at p = 0, read(8) returns 0x43.
        reader = BitReader(bytes([0x51, 0x55, 0x49, 0x43, 0, 0, 0, 0]))
        self.assertEqual(reader.read(8), 0x43)

    def test_unfold(self):
        # Spec 4.1 example: b = 8, x = 166, pi = 0, s = 179.
        self.assertEqual(unfold(179, 8), 166)
        self.assertEqual([unfold(s, 8) for s in (0, 1, 2, 3)], [0, 255, 1, 254])

    def test_buckets(self):
        # Spec 4.4 table.
        self.assertEqual([bucket_index(v, 8) for v in (0, 1, 2, 3, 6, 7, 126, 127, 255)],
                         [0, 1, 1, 2, 2, 3, 6, 7, 7])
        self.assertEqual([bucket_index(v, 5) for v in (0, 1, 2, 14, 15, 31)], [0, 1, 1, 3, 4, 4])


class WorkedExample(unittest.TestCase):
    def test_gray_flat_4x4(self):
        # Spec 3.6 and spec 5.4.
        outcome = decode_stream(FLAT_4X4, DecodeOptions(trace=True))
        self.assertIsNone(outcome.error)
        image = outcome.image
        self.assertEqual(to_layout(image, "gray"), bytes([166]) * 16)
        # Spec 3.6: the payload ends at E = 218.
        self.assertEqual(outcome.trace[-1], "E 218")
        # Spec 3.6: the first codeword, escape at rank 7: s = 179, 8 bits.
        self.assertEqual(outcome.trace[0], "G 160 8 7 179 8")
        # Spec 5.4 table: counters after each update of rows 0 and 1, and the new rank.
        updates = [line.split() for line in outcome.trace if line.startswith("U")]
        expected = [
            ("26,26,26,25,16,11,9,8", "7"),
            ("1,2,3,4,5,6,7,8", "0"),
            ("27,28,29,29,21,17,16,16", "7"),
            ("28,30,32,33,26,23,23,24", "6"),
            ("2,4,6,8,10,12,14,16", "0"),
            ("29,32,35,37,31,29,30,32", "5"),
            ("30,34,38,41,36,35,37,40", "0"),
        ]
        for fields, (counters, rank) in zip(updates, expected):
            self.assertEqual((fields[7], fields[6]), (counters, rank))
        # Spec 3.6: the run code `10` at (3, 1): r = 0, n = 1, 2 bits.
        runs = [line for line in outcome.trace if line.startswith("R")]
        self.assertEqual(len(runs), 3)
        self.assertEqual(runs[0].split()[2:], ["c0", "0", "1", "2"])


class InputLength(unittest.TestCase):
    def test_trailing_bytes_and_trailer(self):
        image = decode(FLAT_4X4)
        expected = to_layout(image, "gray")
        # Spec 1.3: up to three trailing bytes are ignored.
        for extra in (b"\xff", b"\xff\xff", b"\xff\xff\xff"):
            self.assertEqual(to_layout(decode(FLAT_4X4 + extra), "gray"), expected)
        # Spec 2.5: a non-zero trailer word, non-zero padding and words after the trailer are no
        # error.
        ones = FLAT_4X4[:28] + b"\xff\xff\xff\xff"
        self.assertEqual(to_layout(decode(ones), "gray"), expected)
        padded = bytearray(FLAT_4X4)
        padded[24] |= 0x3f  # Bits after E = 218 in word 6 (the low 6 bits of 0xC082F780).
        self.assertEqual(to_layout(decode(bytes(padded)), "gray"), expected)
        self.assertEqual(to_layout(decode(FLAT_4X4 + b"\x01\x02\x03\x04" * 3), "gray"), expected)

    def test_missing_trailer(self):
        # Spec 2.5: a stream whose only defect is a missing trailer word is rejected. With 7 words,
        # units must end by 32 x 6 = 192; the codeword at 192 (spec 3.6: the first of row 1) is
        # the first that reaches into the last word. Spec 7.2: its first bit.
        self.assertEqual(reject_of(FLAT_4X4[:28]), ("truncated", 192))


class HeaderRejections(unittest.TestCase):
    def test_header(self):
        good = header_words(1, 4, 4) + [0, 0, 0]

        def with_word(index, value):
            words = list(good)
            words[index] = value
            return words_to_bytes(words)

        # Spec 2.3 item 1 and spec 7.2: fewer than 6 words, `truncated` at 0.
        for size in range(0, 24):
            self.assertEqual(reject_of(words_to_bytes(good)[:size]), ("truncated", 0))
        # Spec 2.3 items 2-6 and the spec 7.2 table.
        self.assertEqual(reject_of(with_word(0, 0x43495550)), ("magic", 0))
        self.assertEqual(reject_of(with_word(1, 1)), ("version", 32))
        self.assertEqual(reject_of(with_word(2, 0)), ("type", 64))
        self.assertEqual(reject_of(with_word(2, 6)), ("type", 64))
        self.assertEqual(reject_of(with_word(3, 0)), ("size", 96))
        self.assertEqual(reject_of(with_word(3, 1 << 31)), ("size", 96))
        self.assertEqual(reject_of(with_word(4, 0)), ("size", 128))
        self.assertEqual(reject_of(with_word(4, 0xffffffff)), ("size", 128))
        both = words_to_bytes(header_words(1, 0, 0) + [0])
        self.assertEqual(reject_of(both), ("size", 96))
        too_large = words_to_bytes(header_words(1, 1 << 15, (1 << 14) + 1) + [0])
        self.assertEqual(reject_of(too_large), ("too-large", 96))
        # Spec 2.3: W x H = 2^29 - 1 exactly is not too large; this input is too short instead
        # (spec 7.4, position 160).
        largest = words_to_bytes(header_words(1, (1 << 29) - 1, 1) + [0])
        self.assertEqual(reject_of(largest), ("too-short", 160))

    def test_early_length_check(self):
        # Spec 7.4: a header claiming far more pixels than the input holds. With the MAY check
        # off, decoding ends in `truncated` (spec 7.4).
        claim = words_to_bytes(header_words(1, 1000, 1000) + [0, 0, 0, 0])
        self.assertEqual(reject_of(claim), ("too-short", 160))
        self.assertEqual(reject_of(claim, early_length_check=False)[0], "truncated")


class PayloadRejections(unittest.TestCase):
    def test_invalid_escape(self):
        # Spec 3.3: GRAY 2 x 1. Pixel (0, 0) at rank 7 codes s = 0 (`10000000`, Annex B); the
        # update of bucket 0 makes rank 0 its new rank (spec 5.4 table, second row pattern).
        # Pixel (1, 0) has context 0, so rank 0: 18 zeros, then an 8-bit suffix. Suffix 255 gives
        # s = 18 + 255 = 273 >= 256: `escape` at the codeword's first bit, 168.
        data = stream(1, 2, 1, "10000000" + "0" * 18 + "11111111")
        self.assertEqual(reject_of(data), ("escape", 168))
        # The largest valid suffix value, 237, gives s = 255 and decodes.
        data = stream(1, 2, 1, "10000000" + "0" * 18 + format(237, "08b"))
        self.assertEqual(len(to_layout(decode(data), "gray")), 2)

    def test_run_over_limit(self):
        # Spec 3.6: the run code `10` at (3, 1) has limit 1. Flipping its zero bit makes it start
        # `11`: two blocks of 2^J[0] and 2^J[1], n = 2 > 1. Spec 3.5 SHOULD stops there; spec 3.5
        # MUST rejects; spec 7.2: at the run code's first bit.
        outcome = decode_stream(FLAT_4X4, DecodeOptions(trace=True))
        first_run = int([l for l in outcome.trace if l.startswith("R")][0].split()[1])
        self.assertEqual(reject_of(flip_bit(FLAT_4X4, first_run + 1)), ("run-limit", first_run))

    def test_run_equal_to_limit(self):
        # Spec 7.1: a run code whose length equals its limit is no error (spec 3.6: n = 1 = limit).
        self.assertIsNone(decode_stream(FLAT_4X4).error)


class SegmentEnd(unittest.TestCase):
    def test_scan_against_closed_form(self):
        # Spec 6.3, informative note (since draft 0.6): e = W when t = 6, and otherwise
        # e = min(W, 2048(t + 1) - yW). Cross-check of the column scan only: the closed form is used
        # here, never by the decoder (IC23).
        def closed_form(x, y, width):
            n = y * width + x
            t = min(n // 2048, 6)
            if t == 6:
                return width
            return min(width, (t + 1) * 2048 - y * width)

        for width in (1, 3, 5, 100, 1023, 2047, 2048, 2049, 4097, 12289):
            for y in range(12288 // width + 2):
                for x in range(0, width, max(1, width // 97)):
                    self.assertEqual(segment_end(x, y, width), closed_form(x, y, width))


class Limits(unittest.TestCase):
    def test_resource_limit_is_not_a_rejection(self):
        # Spec 7.4: a stream over the caller's limit is refused; that does not make it invalid.
        with self.assertRaises(ResourceLimit):
            decode(FLAT_4X4, DecodeOptions(max_pixels=15))
        self.assertIsNone(decode_stream(FLAT_4X4, DecodeOptions(max_pixels=16)).error)

    def test_layout_not_offered(self):
        # Spec 6.4: a layout not offered is an error in the request, not a rejection.
        image = decode(FLAT_4X4)
        for layout in ("rgb16", "rgb24", "rgb32", "rgba"):
            with self.assertRaises(RequestError):
                to_layout(image, layout)


class CommandLine(unittest.TestCase):
    def run_cli(self, args, isolated=True, cwd=None):
        command = [sys.executable] + (["-I"] if isolated else [])
        command += [os.path.join(QUIC_PY, "quicdec.py")] + args
        return subprocess.run(command, capture_output=True, text=True, cwd=cwd)

    def test_contract(self):
        # Spec 8.5: the --decoder contract.
        corpus = os.path.join(CLEANROOM, "corpus")
        with tempfile.TemporaryDirectory() as scratch:
            out = os.path.join(scratch, "out.raw")
            source = os.path.join(corpus, "gray_flat_4x4.quic")
            for isolated in (True, False):
                # Exit 0, with or without -I, from any working directory.
                proc = self.run_cli(["decode", source, out], isolated, cwd=scratch)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                with open(out, "rb") as handle:
                    self.assertEqual(handle.read(), bytes([166]) * 16)
                os.remove(out)
            # Exit 1 with `reject <code> <position>`, nothing written.
            bad = os.path.join(scratch, "bad.quic")
            with open(bad, "wb") as handle:
                handle.write(FLAT_4X4[:20])
            proc = self.run_cli(["decode", bad, out])
            self.assertEqual(proc.returncode, 1)
            self.assertIn("reject truncated 0", proc.stderr)
            self.assertFalse(os.path.exists(out))
            # Exit 2 for a layout not offered (spec 6.4), nothing written.
            proc = self.run_cli(["decode", source, out, "rgb32"])
            self.assertEqual(proc.returncode, 2)
            self.assertFalse(os.path.exists(out))
            # Exit 2 for usage and I/O errors.
            self.assertEqual(self.run_cli(["decode", source]).returncode, 2)
            self.assertEqual(self.run_cli(["decode", source, out, "bgr"]).returncode, 2)
            missing = os.path.join(scratch, "missing.quic")
            self.assertEqual(self.run_cli(["decode", missing, out]).returncode, 2)
            # --trace writes spec 8.2 records.
            trace = os.path.join(scratch, "t.trace")
            proc = self.run_cli(["decode", source, out, "--trace", trace])
            self.assertEqual(proc.returncode, 0)
            with open(trace) as handle, \
                    open(os.path.join(CLEANROOM, "traces", "gray_flat_4x4.trace")) as expected:
                self.assertEqual(handle.read(), expected.read())


if __name__ == "__main__":
    unittest.main()
