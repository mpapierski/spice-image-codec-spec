# SPDX-License-Identifier: MIT OR Apache-2.0
# Copyright (c) 2026 The enc-py authors
"""Tests of glzenc, from the GLZ specification (draft 0.6; they follow draft
0.7, which is editorial).

glzenc copies only within the image being coded (PROVENANCE IC22), so no
test here assembles or expects a copy from another image, and the test-only
parser of specparse.py rejects one.
"""

import collections
import os
import random
import unittest

import common
import glzenc
import specparse


def noise(rng, count):
    return bytes(rng.randrange(256) for _ in range(count))


def a8(rng, width, height=1, encoder=0):
    return glzenc.Image(encoder, 11, width, height, 1, noise(rng, width * height))


class ItemTest(unittest.TestCase):
    def parse_match(self, data, beta):
        """GLZ §3.3, on the bytes of one match item: (L, o, D, bytes used)."""
        r = specparse.Reader(data)
        c = r.byte()
        ell = c >> 5
        if ell == 7:
            while True:
                extra = r.byte()
                ell += extra
                if extra < 255:
                    break
        f, o = (c >> 4) & 1, c & 15
        o += r.byte() << 4
        b2 = r.byte()
        k = b2 >> 6
        if f == 0:
            d_image = (b2 & 63) + sum(r.byte() << (6 + 8 * i) for i in range(k))
        else:
            o += (b2 & 31) << 12
            d_image = sum(r.byte() << (8 * i) for i in range(k))
            if (b2 >> 5) & 1:
                o += r.byte() << 17
        return ell + beta, o, d_image, r.pos

    def test_all_forms(self):
        # GLZ §3.3: both forms, the byte y, the length field and extension;
        # every match copies within the image, D = 0 (GLZ §3.4).
        lengths = (1, 2, 6, 7, 8, 261, 262, 263, 131070)
        offsets = (0, 15, 16, 4095, 4096, 131071, 131072, 2 ** 25 - 1)
        for beta in (0, 1, 2):
            for ell in lengths:
                for o in offsets:
                    for form in (None, 0, 1):
                        if form == 0 and o >= 2 ** 12:
                            continue
                        out = bytearray()
                        glzenc.write_match(out, ell + beta, o, beta, form)
                        self.assertEqual(self.parse_match(bytes(out), beta),
                                         (ell + beta, o, 0, len(out)))

    def test_shortest_form(self):
        # IC27: F = 0 when o < 2^12; the byte y only when o >= 2^17; no
        # image-distance bytes.
        out = bytearray()
        glzenc.write_match(out, 5, 100, 0)
        self.assertEqual(len(out), 3)
        self.assertEqual(((out[0] >> 4) & 1, out[2]), (0, 0))
        out = bytearray()
        glzenc.write_match(out, 5, 5000, 0)
        self.assertEqual(len(out), 3)  # c, b1, b2
        self.assertEqual(((out[0] >> 4) & 1, out[2] >> 5), (1, 0))
        out = bytearray()
        glzenc.write_match(out, 5, 200000, 0)
        self.assertEqual(len(out), 4)  # c, b1, b2, y
        self.assertEqual(((out[0] >> 4) & 1, out[2] >> 5), (1, 1))


class HeaderTest(unittest.TestCase):
    def test_ids_and_heads(self):
        # IC12: ids 0, 1, 2, ...; IC23: h = 0 for every image, whatever the
        # window (IC24).
        rng = random.Random(1)
        images = [a8(rng, size) for size in (1200, 1200, 500, 1200, 10)]
        for window in (0, 1000, 3001, 10 ** 6):
            streams = glzenc.encode_session(window, images)
            self.assertEqual([int.from_bytes(s[21:29], "big") for s in streams], [0, 1, 2, 3, 4])
            self.assertEqual([int.from_bytes(s[29:33], "big") for s in streams], [0] * 5)

    def test_window_and_encoder_unused(self):
        # IC24, IC25: neither the window nor the encoder numbers change a
        # stream.
        rng = random.Random(2)
        raws = [noise(rng, 300) for _ in range(4)]
        first = glzenc.encode_session(10, [glzenc.Image(0, 11, 300, 1, 1, raw) for raw in raws])
        second = glzenc.encode_session(10 ** 6, [glzenc.Image(k % 3, 11, 300, 1, 1, raw)
                                                 for k, raw in enumerate(raws)])
        self.assertEqual(first, second)

    def test_images_coded_alone(self):
        # IC22: an image's payload does not depend on the images before it.
        rng = random.Random(3)
        raw = noise(rng, 64 * 20 * 4)
        image = glzenc.Image(0, 9, 64, 20, 1, raw)
        streams = glzenc.encode_session(10 ** 6, [image, image, a8(rng, 50), image])
        self.assertEqual(streams[1][33:], streams[0][33:])
        self.assertEqual(streams[3][33:], streams[0][33:])
        self.assertEqual(streams[0], glzenc.encode_session(0, [image])[0])

    def test_header(self):
        # GLZ §2.1: offsets and fields.
        rng = random.Random(4)
        image = glzenc.Image(3, 4, 5, 2, 0, noise(rng, 6))
        stream = glzenc.encode_session(100, [a8(rng, 3), image])[1]
        self.assertEqual(stream[0:8], bytes.fromhex("20205a4c00010001"))
        self.assertEqual(stream[8], 4 | (0 << 4))
        self.assertEqual([int.from_bytes(stream[i:i + 4], "big") for i in (9, 13, 17)], [5, 2, 3])
        self.assertEqual(int.from_bytes(stream[21:29], "big"), 1)
        self.assertEqual(int.from_bytes(stream[29:33], "big"), 0)


def sessions(rng):
    """Sessions that call for every form of item the encoder writes."""
    flat_rgb = bytes([10, 20, 30, 0]) * 400
    yield "repeat rgb32", 10 ** 6, [glzenc.Image(0, 8, 40, 10, 1, flat_rgb),
                                    glzenc.Image(1, 8, 40, 10, 0, flat_rgb)]
    head = noise(rng, 4200 * 4)
    raw = head + head[:800 * 4]  # a copy from 4 200 pixels back: o >= 2^12, F = 1
    yield "far offset rgba", 10 ** 6, [glzenc.Image(0, 9, 100, 50, 1, raw)]
    big = noise(rng, 135000)
    raw = big + big[:5000]  # a copy from 135 000 units back: o >= 2^17, the byte y
    yield "y byte a8", 10 ** 6, [glzenc.Image(0, 11, 1000, 140, 1, raw),
                                 glzenc.Image(0, 11, 1000, 140, 1, raw)]
    pixels = noise(rng, 64 * 8 * 3)
    rgb32 = b"".join(pixels[i:i + 3] + b"\0" for i in range(0, len(pixels), 3))
    yield "mixed types", 10 ** 6, [glzenc.Image(0, 7, 64, 8, 1, pixels),
                                   glzenc.Image(1, 8, 64, 8, 1, rgb32),
                                   glzenc.Image(0, 7, 64, 8, 0, pixels)]
    for type_value in range(1, 12):
        stride = glzenc.stride_of(type_value, 33)
        base = noise(rng, stride * 3) * 3  # rows that repeat within the image
        images = [glzenc.Image(k % 2, type_value, 33, 9, k % 2,
                               base if k != 2 else noise(rng, stride * 9))
                  for k in range(4)]
        yield "type %d" % type_value, 33 * 9 * 3, images
    yield "long match", 10 ** 6, [glzenc.Image(0, 6, 300, 40, 1, bytes([1, 2]) * 12000)]


def own_output(image):
    """GLZ §5.2, §8.4: the output of the stream's own type."""
    return specparse.mask_raw(image.type_value, image.raw)


def rgb32_output(image):
    """GLZ §5.2: RGB16, RGB24 and RGB32 as RGB32; RGBA as RGBA."""
    raw = image.raw
    if image.type_value == 9:
        return raw
    if image.type_value == 8:
        return specparse.mask_raw(8, raw)
    if image.type_value == 7:
        return b"".join(raw[i:i + 3] + b"\0" for i in range(0, len(raw), 3))
    x = lambda c: (c << 3) | (c >> 2)
    out = bytearray()
    for i in range(0, len(raw), 2):
        v = raw[i] | (raw[i + 1] << 8)
        out += bytes((x(v & 31), x((v >> 5) & 31), x((v >> 10) & 31), 0))
    return bytes(out)


class SessionTest(unittest.TestCase):
    def test_round_trip_and_forms(self):
        rng = random.Random(20)
        totals = collections.Counter()
        for name, window, images in sessions(rng):
            with self.subTest(name):
                streams = glzenc.encode_session(window, images)
                session = specparse.GlzSession()  # rejects any copy from another image
                for k, (image, stream) in enumerate(zip(images, streams)):
                    header, passes = session.decode(stream)
                    self.assertEqual((header["id"], header["head"]), (k, 0))
                    self.assertEqual(specparse.units_to_raw(image.type_value, passes),
                                     own_output(image))
                for key, value in session.stats.items():
                    if key.startswith(("largest", "longest")):
                        totals[key] = max(totals[key], value)
                    else:
                        totals[key] += value
        for key in ("literal runs", "literal runs of 32 units", "length extensions",
                    "copies within the image", "F = 0 matches", "F = 1 matches",
                    "F = 1 matches with the byte y", "matches with 0 image-distance bytes"):
            self.assertGreater(totals[key], 0, key)
        for k in (1, 2, 3):
            self.assertEqual(totals["matches with %d image-distance bytes" % k], 0)
        self.assertGreaterEqual(totals["largest offset within an image"], 2 ** 17)

    def test_rejects_bad_input(self):
        with self.assertRaises(glzenc.EncodeError):
            glzenc.encode_session(100, [glzenc.Image(0, 12, 1, 1, 1, b"\0")])
        with self.assertRaises(glzenc.EncodeError):
            glzenc.encode_session(100, [glzenc.Image(0, 5, 2, 1, 1, b"\0")])
        with self.assertRaises(glzenc.EncodeError):
            glzenc.encode_session(100, [glzenc.Image(0, 5, 1, 1, 2, b"\0")])
        with self.assertRaises(glzenc.EncodeError):
            glzenc.encode_session(-1, [])


def write_list(folder, lines):
    path = os.path.join(folder, "list")
    with open(path, "w") as f:
        f.write("".join(line + "\n" for line in lines))
    return path


class DecodeTest(unittest.TestCase):
    """Sessions decoded by the package's decoder (GLZ §8.4) and, for the RGB
    types, by the reference driver, both run as black boxes."""

    def test_decoders(self):
        rng = random.Random(21)
        for number, (name, window, images) in enumerate(sessions(rng)):
            folder = common.scratch_dir()
            streams = glzenc.encode_session(window, images)
            paths = []
            for k, stream in enumerate(streams):
                paths.append(os.path.join(folder, "%d.glz" % k))
                common.write(paths[-1], stream)
            out = os.path.join(folder, "dec")
            os.makedirs(out)
            result = common.run(common.decoder("glz") + ["decode", write_list(folder, paths), out])
            self.assertEqual(result.returncode, 0, result.stderr)
            lines = result.stdout.decode().split("\n")
            for k, image in enumerate(images):
                with self.subTest(name, image=k):
                    self.assertIn("%d ok %d" % (k, k), lines)
                    self.assertEqual(common.read(os.path.join(out, "%d.raw" % k)), own_output(image))
            reference = common.reference("glz")
            if reference and all(image.type_value in (6, 7, 8, 9) for image in images):
                ref_out = os.path.join(folder, "ref")
                os.makedirs(ref_out)
                result = common.run(reference + ["decode", ref_out] + paths)
                self.assertEqual(result.returncode, 0, result.stderr)
                for k, image in enumerate(images):
                    with self.subTest(name, image=k, decoder="reference"):
                        self.assertTrue(any(line.startswith("%d ok" % k)
                                            for line in result.stdout.decode().split("\n")),
                                        result.stdout)
                        self.assertEqual(common.read(os.path.join(ref_out, "%d.raw" % k)),
                                         rgb32_output(image))

    def test_forced_long_form(self):
        """The F = 1 form for an offset below 2^12 (GLZ §3.3: every form is
        valid), which the encoder itself never writes (IC27). The stream is
        one A8 image, assembled with the encoder's item writers, and decoded
        by the package's decoder only."""
        rng = random.Random(22)
        units = noise(rng, 64)
        payload = bytearray()
        glzenc.write_literal_run(payload, [units[i:i + 1] for i in range(32)])
        glzenc.write_literal_run(payload, [units[i:i + 1] for i in range(32, 64)])
        glzenc.write_match(payload, 40, 63, 2, form=1)  # d = 64: units 0 .. 39 again
        header = bytearray(glzenc.MAGIC.to_bytes(4, "big") + glzenc.VERSION.to_bytes(4, "big"))
        header.append(11 | (1 << 4))
        for value in (104, 1, 104):
            header += value.to_bytes(4, "big")
        header += (0).to_bytes(8, "big") + (0).to_bytes(4, "big")
        stream = bytes(header + payload)
        _, passes = specparse.GlzSession().decode(stream)
        self.assertEqual(b"".join(passes[0]), units + units[:40])
        folder = common.scratch_dir()
        path = os.path.join(folder, "0.glz")
        common.write(path, stream)
        out = os.path.join(folder, "dec")
        os.makedirs(out)
        result = common.run(common.decoder("glz") + ["decode", write_list(folder, [path]), out])
        self.assertIn("0 ok 0", result.stdout.decode().split("\n"), result.stdout)
        self.assertEqual(common.read(os.path.join(out, "0.raw")), units + units[:40])


if __name__ == "__main__":
    unittest.main()
