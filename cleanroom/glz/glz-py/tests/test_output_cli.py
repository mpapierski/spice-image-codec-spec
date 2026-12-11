# SPDX-License-Identifier: MIT OR Apache-2.0
# Copyright (c) 2026 the glz-py contributors
"""Tests of §5 (output) and of the command-line contract of §8.4."""

import os
import struct
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import glzbuild as gb  # noqa: E402
import glzdec  # noqa: E402

SCRIPT = os.path.join(os.path.dirname(HERE), "glzdec.py")


def decode(data, out_type=None, palette=None):
    session = glzdec.Session()
    results = session.submit(data, out_type, palette, tag=0) + session.finish()
    return results[0]


class OutputTests(unittest.TestCase):
    """§5.1, §5.2, §5.3."""

    palette = [0x00112233, 0x00445566, 0xFF778899, 0x00AABBCC]

    def colour(self, i):
        e = self.palette[i]
        return bytes((e & 255, (e >> 8) & 255, (e >> 16) & 255, 0))

    def test_palette_types(self):
        unit = 0b10110010                    # 0xB2
        expected_indices = {
            1: [0, 1, 0, 0, 1, 1, 0, 1],     # PLT1_LE: low bit first
            2: [1, 0, 1, 1, 0, 0, 1, 0],     # PLT1_BE: high bit first
            3: [0x2, 0xB],                   # PLT4_LE: low nibble first
            4: [0xB, 0x2],                   # PLT4_BE: high nibble first
            5: [0xB2],                       # PLT8
        }
        for t, indices in expected_indices.items():
            width = len(indices)
            data = gb.stream(t, width, 1, gb.literal(bytes([unit]), 1))
            own = decode(data, t)
            self.assertEqual(own.output, bytes([unit]), t)
            converted = decode(data, glzdec.RGB32, self.palette)
            # PLT1: entry i; PLT4 and PLT8: entry i mod P (P = 4).
            self.assertEqual(converted.output,
                             b"".join(self.colour(i % 4) for i in indices), t)

    def test_palette_rows_keep_their_padding(self):
        # §5.1: W = 3, PLT1: one byte a row, 8 pixels in the converted output.
        data = gb.stream(1, 3, 2, gb.literal(b"\x01\x80", 1), top_down=0)
        result = decode(data, glzdec.RGB32, self.palette)
        row0 = self.colour(1) + self.colour(0) * 7
        row1 = self.colour(0) * 7 + self.colour(1)
        self.assertEqual(result.output, row0 + row1)     # storage order, though bottom-up
        self.assertEqual(result.header.top_down, 0)

    def test_rgb16(self):
        values = [0x0000, 0x7FFF, 0x8000 | (1 << 10) | (16 << 5) | 31]
        units = b"".join(struct.pack(">H", v) for v in values)
        data = gb.stream(6, 3, 1, gb.literal(units, 2))
        self.assertEqual(decode(data).output, b"".join(struct.pack("<H", v) for v in values))
        # x(c) = (c << 3) | (c >> 2): x(0) = 0, x(31) = 255, x(16) = 132, x(1) = 8.
        self.assertEqual(decode(data, glzdec.RGB32).output,
                         b"\0\0\0\0" b"\xff\xff\xff\0" + bytes((255, 132, 8, 0)))

    def test_rgb24_rgb32_rgba_xxxa_a8(self):
        units = b"\x01\x02\x03\x04\x05\x06"
        rgb24 = gb.stream(7, 2, 1, gb.literal(units, 3))
        self.assertEqual(decode(rgb24).output, units)
        self.assertEqual(decode(rgb24, glzdec.RGB32).output, b"\x01\x02\x03\0\x04\x05\x06\0")
        rgb32 = gb.stream(8, 2, 1, gb.literal(units, 3))
        self.assertEqual(decode(rgb32).output, b"\x01\x02\x03\0\x04\x05\x06\0")
        rgba = gb.stream(9, 2, 1, gb.literal(units, 3) + gb.literal(b"\x07\x08", 1))
        self.assertEqual(decode(rgba).output, b"\x01\x02\x03\x07\x04\x05\x06\x08")
        xxxa = gb.stream(10, 2, 1, gb.literal(b"\x07\x08", 1))
        self.assertEqual(decode(xxxa).output, b"\0\0\0\x07\0\0\0\x08")
        a8 = gb.stream(11, 2, 1, gb.literal(b"\x07\x08", 1))
        self.assertEqual(decode(a8).output, b"\x07\x08")
        self.assertEqual(decode(a8, glzdec.RGB32).output, b"\0\0\0\x07\0\0\0\x08")

    def test_pairs_not_offered(self):
        offered = {1: {1, 8}, 2: {2, 8}, 3: {3, 8}, 4: {4, 8}, 5: {5, 8}, 6: {6, 8},
                   7: {7, 8}, 8: {8}, 9: {9}, 10: {10}, 11: {11, 8}}
        for t, outs in offered.items():
            width = 8
            unit_size = gb.UNIT_SIZE[t]
            n = gb.stride_for(t, width) if t in gb.PALETTE_P else width
            payload = gb.literal(b"\x01" * n * unit_size, unit_size)
            if t == 9:
                payload += gb.literal(b"\x01" * n, 1)
            data = gb.stream(t, width, 1, payload)
            for out_type in range(0, 13):
                result = decode(data, out_type, self.palette)
                expected = "ok" if out_type in outs else "error"
                self.assertEqual(result.status, expected, (t, out_type))
                if expected == "error":
                    self.assertIsNone(result.output)

    def test_palette_needs_two_entries(self):
        data = gb.stream(5, 1, 1, gb.literal(b"\x00", 1))
        self.assertEqual(decode(data, glzdec.RGB32, None).status, "error")
        self.assertEqual(decode(data, glzdec.RGB32, [7]).status, "error")
        self.assertEqual(decode(data, glzdec.RGB32, [7, 8]).status, "ok")
        self.assertEqual(decode(data, glzdec.PLT8, None).status, "ok")


class CommandLineTests(unittest.TestCase):
    """§8.4."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, data):
        with open(os.path.join(self.dir, name), "wb") as handle:
            handle.write(data)

    def run_decoder(self, lines, *options):
        self.write("list", "".join(line + "\n" for line in lines).encode())
        proc = subprocess.run([sys.executable, "-B", "-I", SCRIPT, "decode", *options, "list",
                               "out"], cwd=self.dir, capture_output=True, text=True)
        return proc.returncode, proc.stdout.splitlines()

    def output(self, k):
        path = os.path.join(self.dir, "out", f"{k}.raw")
        if not os.path.exists(path):
            return None
        with open(path, "rb") as handle:
            return handle.read()

    def test_session(self):
        first = gb.stream(8, 2, 1, gb.literal(b"\x01\x02\x03\x04\x05\x06", 3), image_id=0)
        copier = gb.stream(8, 2, 1, gb.match(2, 3, 0, 1), image_id=1, head=1)
        self.write("a.glz", first)
        self.write("b.glz", copier)
        self.write("p.pal", struct.pack("<2I", 0x10203, 0x40506))
        self.write("c.glz", gb.stream(5, 2, 1, gb.literal(b"\x00\x01", 1), image_id=2))
        status, lines = self.run_decoder(["b.glz RGB32", "", "a.glz 8", "c.glz plt8 p.pal",
                                          "c.glz"])
        self.assertEqual(status, 0)
        self.assertEqual(lines, ["1 ok 0", "0 ok 1", "2 ok 2", "3 reject id 21"])
        self.assertEqual(self.output(0), b"\x01\x02\x03\0\x04\x05\x06\0")
        self.assertEqual(self.output(1), self.output(0))
        self.assertEqual(self.output(2), b"\x00\x01")
        self.assertIsNone(self.output(3))

    def test_base(self):
        self.write("a.glz", gb.stream(11, 1, 1, b"\x00\x09", image_id=7))
        self.assertEqual(self.run_decoder(["a.glz"], "--base", "7"), (0, ["0 ok 7"]))
        self.assertEqual(self.run_decoder(["a.glz"], "--base", "8"), (0, ["0 reject id 21"]))

    def run_arguments(self, *arguments):
        self.write("list", b"a.glz\n")
        proc = subprocess.run([sys.executable, "-B", "-I", SCRIPT, "decode", *arguments],
                              cwd=self.dir, capture_output=True, text=True)
        return proc.returncode, proc.stdout.splitlines()

    def test_base_rules(self):
        # §8.4 (draft 0.3): --base comes before <list>, at most once, in decimal digits from
        # 0 to 2**64 - 1; anything else is a usage error (IC16, SQ9).
        top = 2**64 - 1
        self.write("a.glz", gb.stream(11, 1, 1, b"\x00\x09", image_id=top))
        self.assertEqual(self.run_arguments("--base", str(top), "list", "out"),
                         (0, [f"0 ok {top}"]))
        for arguments in [("--base", str(top + 1), "list", "out"),
                          ("list", "--base", "7", "out"),
                          ("list", "out", "--base", "7"),
                          ("list", "--base"),
                          ("--base", "7", "--base", "7", "list", "out"),
                          ("--base", "+7", "list", "out"),
                          ("--base", " 7", "list", "out"),
                          ("--base", "", "list", "out"),
                          ("list", "out", "--max-pixels", "5"),
                          ("--max-pixels", "5", "--max-pixels", "5", "list", "out")]:
            with self.subTest(arguments=arguments):
                self.assertEqual(self.run_arguments(*arguments), (4, []))
        # Leading zeros are decimal digits; the two options in either order.
        self.write("a.glz", gb.stream(11, 1, 1, b"\x00\x09", image_id=7))
        self.assertEqual(self.run_arguments("--max-pixels", "1", "--base", "0007", "list",
                                            "out"), (0, ["0 ok 7"]))
        self.assertEqual(self.run_arguments("--base", "0008", "--max-pixels", "1", "list",
                                            "out"), (0, ["0 reject id 21"]))

    def test_errors_in_the_request(self):
        self.write("a.glz", gb.stream(5, 1, 1, b"\x00\x09"))
        self.write("bad.pal", b"\x00" * 6)
        status, lines = self.run_decoder(["a.glz RGB32", "a.glz FOO", "a.glz PLT8 bad.pal"])
        self.assertEqual(status, 0)
        self.assertEqual([line.split()[:2] for line in lines],
                         [["0", "error"], ["1", "reject"], ["2", "reject"]])
        status, lines = self.run_decoder(["a.glz FOO"])
        self.assertEqual(lines[0].split()[:2], ["0", "error"])
        status, lines = self.run_decoder(["a.glz PLT8 bad.pal"])
        self.assertEqual(lines[0].split()[:2], ["0", "error"])
        self.assertIsNone(self.output(0))

    def test_waiting_until_the_end(self):
        self.write("b.glz", gb.stream(8, 2, 1, gb.match(2, 3, 0, 1), image_id=1, head=1))
        self.assertEqual(self.run_decoder(["b.glz"]), (0, ["0 reject ref-missing 33"]))

    def test_usage_and_io_errors(self):
        self.write("a.glz", gb.stream(11, 1, 1, b"\x00\x09"))
        self.assertEqual(self.run_decoder(["missing.glz"])[0], 4)
        self.assertEqual(self.run_decoder(["a.glz", "missing.glz"]), (4, []))
        self.assertEqual(self.run_decoder(["a.glz A8 missing.pal"])[0], 4)
        self.assertEqual(self.run_decoder(["a.glz A8 x y"])[0], 4)
        self.assertEqual(self.run_decoder(["a.glz"], "--base")[0], 4)
        self.assertEqual(self.run_decoder(["a.glz"], "--base", "-1")[0], 4)
        self.assertEqual(self.run_decoder(["a.glz"], "--frobnicate")[0], 4)
        proc = subprocess.run([sys.executable, "-B", "-I", SCRIPT], capture_output=True)
        self.assertEqual(proc.returncode, 4)


if __name__ == "__main__":
    unittest.main()
