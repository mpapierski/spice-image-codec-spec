# SPDX-License-Identifier: MIT OR Apache-2.0
# Copyright (c) 2026 the glz-py contributors
"""Tests of §3.5 and §4 (sessions) of the GLZ specification, draft 0.2."""

import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import glzbuild as gb  # noqa: E402
import glzdec  # noqa: E402

WIDTH = 4


def pixels(seed):
    return b"".join(bytes([(seed * 16 + i) & 255, (0x40 + seed) & 255, 0x80 + i])
                    for i in range(WIDTH))


def rgb32(units):
    return b"".join(units[i:i + 3] + b"\0" for i in range(0, len(units), 3))


def image(image_id, head, seed=None, stream_type=8):
    """A 4 x 1 image of literal units."""
    seed = image_id if seed is None else seed
    payload = gb.literal(pixels(seed), 3)                        # RGB24, RGB32, RGBA colour
    if stream_type == 9:
        payload += gb.literal(bytes([seed] * WIDTH), 1)          # RGBA alpha
    return gb.stream(stream_type, WIDTH, 1, payload, image_id=image_id, head=head)


def copy(image_id, head, distance, offset=0, length=WIDTH, width=WIDTH):
    """An RGB32 image that copies `length` units of image id - distance, from `offset`."""
    payload = gb.match(length, 3, offset, distance)
    if length < width:
        payload += gb.literal(b"\x01\x02\x03" * (width - length), 3)
    return gb.stream(8, width, 1, payload, image_id=image_id, head=head)


class Run:
    """Decode a session; results by tag, and the order they completed in."""

    def __init__(self, streams, **options):
        self.session = glzdec.Session(**options)
        self.order = []
        self.by_tag = {}
        for k, data in enumerate(streams):
            self.add(self.session.submit(data, glzdec.RGB32, tag=k))
        self.add(self.session.finish())

    def add(self, results):
        for result in results:
            self.order.append(result.tag)
            self.by_tag[result.tag] = result

    def status(self, k):
        r = self.by_tag[k]
        return ("ok", r.id) if r.status == "ok" else (r.status, r.code, r.offset)


class CopyFromAnotherImageTests(unittest.TestCase):
    """§3.5 and §4.3."""

    def test_copy_units(self):
        run = Run([image(0, 0), copy(1, 1, 1, offset=1, length=3)])
        self.assertEqual(run.status(1), ("ok", 1))
        self.assertEqual(run.by_tag[1].output,
                         rgb32(pixels(0)[3:12] + b"\x01\x02\x03"))

    def test_rgba_passes_copy_from_their_own_pass(self):
        first = image(0, 0, seed=7, stream_type=9)
        payload = gb.match(4, 3, 0, 1) + gb.match(4, 1, 0, 1)
        second = gb.stream(9, WIDTH, 1, payload, image_id=1, head=1)
        session = glzdec.Session()
        session.submit(first, glzdec.RGBA, tag=0)
        result, = session.submit(second, glzdec.RGBA, tag=1)
        expected = b"".join(pixels(7)[i:i + 3] + b"\x07" for i in range(0, 12, 3))
        self.assertEqual(result.output, expected)

    def test_far_image_distance(self):
        # 301 images back, F = 0 with one distance byte, and F = 1.
        streams = [image(i, i) for i in range(301)]
        streams.append(copy(301, 301, 301))
        streams.append(gb.stream(8, WIDTH, 1, gb.match(WIDTH, 3, 0, 300, far=1), image_id=302,
                                 head=302))
        run = Run(streams)
        self.assertEqual(run.by_tag[301].output, rgb32(pixels(0)))
        self.assertEqual(run.by_tag[302].output, rgb32(pixels(2)))

    def test_ref_distance(self):
        run = Run([image(0, 0), copy(1, 0, 1)])                       # D > h
        self.assertEqual(run.status(1), ("reject", "ref-distance", 33))
        run = Run([image(5, 0), copy(6, 9, 7)], base=5)                # D > id - b
        self.assertEqual(run.status(1), ("reject", "ref-distance", 33))
        run = Run([image(5, 0), copy(6, 9, 1)], base=5)
        self.assertEqual(run.status(1), ("ok", 6))

    def test_check_order_in_3_5(self):
        # ref-distance before match-past-end; match-past-end before §4.3.
        run = Run([image(0, 0), copy(1, 0, 1, length=9)])
        self.assertEqual(run.status(1), ("reject", "ref-distance", 33))
        run = Run([copy(1, 1, 1, length=9)])                           # 0 never arrives
        self.assertEqual(run.status(0), ("reject", "match-past-end", 33))

    def test_ref_released(self):
        # m reaches 1 with h_1 = 0, so R = 1 (§4.4).
        run = Run([image(0, 0), image(1, 0), copy(2, 2, 2)])
        self.assertEqual(run.status(2), ("reject", "ref-released", 33))
        self.assertNotIn(0, run.session._images)                       # freed

    def test_release_bound_uses_the_new_mark(self):
        # SQ1: m jumps from -1 to 2; R = max(R, 2 - h_2) = 0, so image 0 is kept.
        run = Run([image(1, 0), image(2, 2), image(0, 0), copy(3, 3, 3)])
        self.assertEqual(run.status(3), ("ok", 3))
        self.assertEqual(run.by_tag[3].output, rgb32(pixels(0)))
        self.assertEqual(run.session.release_bound, 0)
        # In order, R = 1 after image 1.
        run = Run([image(0, 0), image(1, 0), image(2, 2), copy(3, 3, 3)])
        self.assertEqual(run.status(3), ("reject", "ref-released", 33))

    def test_ref_missing_from_failed_image(self):
        bad = gb.stream(8, WIDTH, 1, b"\x00\x01\x02", image_id=0)       # truncated
        run = Run([bad, copy(1, 1, 1)])
        self.assertEqual(run.status(0), ("reject", "truncated", 33))
        self.assertEqual(run.status(1), ("reject", "ref-missing", 33))

    def test_ref_type(self):
        run = Run([image(0, 0, stream_type=7), copy(1, 1, 1)])         # RGB24, then RGB32
        self.assertEqual(run.status(1), ("reject", "ref-type", 33))

    def test_ref_past_end(self):
        run = Run([image(0, 0), copy(1, 1, 1, offset=1, length=4)])
        self.assertEqual(run.status(1), ("reject", "ref-past-end", 33))

    def test_palette_copies_are_of_units(self):
        # §4.3: a copy between palette images with different palettes copies indices.
        two = gb.stream(5, 3, 1, gb.literal(b"\x00\x01\x00", 1), image_id=0)
        copier = gb.stream(5, 3, 1, gb.match(3, 1, 0, 1), image_id=1, head=1)
        session = glzdec.Session()
        palette_a = [0x000000FF, 0x0000FF00]
        palette_b = [0x00FF0000, 0x00010203]
        a, = session.submit(two, glzdec.RGB32, palette_a, tag=0)
        b, = session.submit(copier, glzdec.RGB32, palette_b, tag=1)
        self.assertEqual(a.output, b"\xff\0\0\0" b"\0\xff\0\0" b"\xff\0\0\0")
        self.assertEqual(b.output, b"\0\0\xff\0" b"\x03\x02\x01\0" b"\0\0\xff\0")


class PendingTests(unittest.TestCase):
    """§4.5."""

    def test_wait_then_proceed(self):
        run = Run([copy(1, 1, 1), image(0, 0)])
        self.assertEqual(run.order, [1, 0])
        self.assertEqual(run.status(0), ("ok", 1))
        self.assertEqual(run.by_tag[0].output, rgb32(pixels(0)))

    def test_wait_then_image_fails(self):
        bad = gb.stream(8, WIDTH, 1, b"\x05", image_id=0)
        run = Run([copy(1, 1, 1), bad])
        self.assertEqual(run.order, [1, 0])
        self.assertEqual(run.status(1), ("reject", "literal-past-end", 33))
        self.assertEqual(run.status(0), ("reject", "ref-missing", 33))

    def test_session_ends_while_waiting(self):
        payload = gb.literal(pixels(9)[:3], 3) + gb.match(3, 3, 0, 1)
        waiting = gb.stream(8, WIDTH, 1, payload, image_id=1, head=1)
        run = Run([waiting])
        self.assertEqual(run.status(0), ("reject", "ref-missing", 37))

    def test_first_failing_item_is_reported(self):
        # The stream waits at its first item; its later trailing byte is not reported.
        run = Run([copy(1, 1, 1) + b"\x00"])
        self.assertEqual(run.status(0), ("reject", "ref-missing", 33))
        run = Run([copy(1, 1, 1) + b"\x00", image(0, 0)])
        self.assertEqual(run.status(0), ("reject", "trailing", 36))

    def test_chain_completes_in_order(self):
        run = Run([copy(3, 1, 1), copy(2, 1, 1), copy(1, 1, 1), image(0, 0)])
        self.assertEqual(run.order, [3, 2, 1, 0])
        for k in range(3):
            self.assertEqual(run.by_tag[k].output, rgb32(pixels(0)))
        self.assertEqual(run.session.mark, 3)

    def test_chain_fails_in_turn(self):
        bad = gb.stream(8, WIDTH, 1, b"", image_id=0)
        run = Run([copy(2, 1, 1), copy(1, 1, 1), bad])
        self.assertEqual([run.status(k)[1] for k in range(3)],
                         ["ref-missing", "ref-missing", "truncated"])

    def test_several_waiters_resume_in_arrival_order(self):
        run = Run([copy(2, 2, 2), copy(1, 1, 1), image(0, 0)])
        self.assertEqual(run.order, [2, 0, 1])

    def test_resume_order_decides_the_release_bound(self):
        # IC7, SQ3: images 2 and 4 both wait on 0; 1 (h 1) and 3 (h 0) have settled. When 0
        # settles, m = 1 and R = 0. Image 2 resumes first (arrival order) and settles, so m
        # jumps to 3 and R = 3 - h_3 = 3; image 4's copy from 0 is then from a released image.
        # Had image 4 resumed first, both would have been decoded.
        streams = [copy(2, 2, 2), image(1, 1), image(3, 0), copy(4, 4, 4), image(0, 0)]
        run = Run(streams)
        self.assertEqual(run.status(0), ("ok", 2))
        self.assertEqual(run.status(3), ("reject", "ref-released", 33))
        self.assertEqual(run.order, [1, 2, 4, 0, 3])

    def test_release_bound_moves_before_waiters_resume(self):
        # IC6: image 4 waits on image 0. Images 1, 2 and 3 (h 0) settle first; when 0
        # settles, m jumps to 3 and R = 3 - h_3 = 3 > 0 before image 4 resumes, so its copy
        # is from a released image.
        streams = [image(1, 1), image(2, 2), copy(4, 4, 4), image(3, 0), image(0, 0)]
        run = Run(streams)
        self.assertEqual(run.status(2), ("reject", "ref-released", 33))


    def test_failed_image_gives_ref_missing_without_condition_1(self):
        # §4.5 (draft 0.3): image 2 waits on 0. Image 1 (h 0) has settled; when 0 fails, m
        # becomes 1 and R = 1 - h_1 = 1 > 0, but image 2 is rejected with `ref-missing`: when
        # the image fails, condition 1 is not applied again.
        bad = gb.stream(8, WIDTH, 1, b"\x05", image_id=0)
        run = Run([image(1, 0), copy(2, 2, 2), bad])
        self.assertEqual(run.session.release_bound, 1)
        self.assertEqual(run.status(1), ("reject", "ref-missing", 33))

    def test_end_of_session_rejects_one_at_a_time(self):
        # §4.5 (draft 0.3): at the end of the session the pending streams are rejected one at
        # a time, the earliest to arrive first, and the queue is run after each. Image 3 waits
        # on 2 and image 6 on 5, neither of which arrives; image 4 waits on 3. Image 3 is
        # rejected first, then image 4 from the queue, then image 6.
        run = Run([copy(3, 1, 1), copy(6, 1, 1), copy(4, 1, 1)])
        self.assertEqual(run.order, [0, 2, 1])
        for k in range(3):
            self.assertEqual(run.status(k), ("reject", "ref-missing", 33))

class IdTests(unittest.TestCase):
    """§4.1, §4.2, §4.4."""

    def test_repeated_id(self):
        run = Run([image(0, 0), image(0, 0, seed=5), copy(1, 1, 1)])
        self.assertEqual(run.status(1), ("reject", "id", 21))
        self.assertEqual(run.by_tag[2].output, rgb32(pixels(0)))   # nothing changed

    def test_repeated_failed_and_pending_ids(self):
        bad = gb.stream(8, WIDTH, 1, b"", image_id=0)
        run = Run([bad, image(0, 0)])
        self.assertEqual(run.status(1), ("reject", "id", 21))
        run = Run([copy(1, 1, 1), copy(1, 1, 1)])
        self.assertEqual(run.status(1), ("reject", "id", 21))

    def test_header_rejection_does_not_receive_the_id(self):
        bad = gb.stream(8, WIDTH, 1, gb.literal(pixels(0), 3), image_id=0, stride=1)
        run = Run([bad, image(0, 0)])
        self.assertEqual(run.status(0), ("reject", "stride", 17))
        self.assertEqual(run.status(1), ("ok", 0))

    def test_below_base(self):
        run = Run([image(4, 0), image(5, 0)], base=5)
        self.assertEqual(run.status(0), ("reject", "id", 21))
        self.assertEqual(run.status(1), ("ok", 5))

    def test_released_ids_stay_received(self):
        streams = [image(i, 0) for i in range(5)] + [image(2, 0)]
        run = Run(streams)
        self.assertEqual(run.session.release_bound, 4)
        self.assertEqual(run.status(5), ("reject", "id", 21))

    def test_first_arrival_not_first_id(self):
        run = Run([image(1, 1), image(0, 0)])
        self.assertEqual((run.status(0), run.status(1)), (("ok", 1), ("ok", 0)))


class LimitTests(unittest.TestCase):
    """§2.5, §4.6, §5.3 and the order of the checks after the header (IC5)."""

    def test_size_refusal_fails_the_id(self):
        big = gb.stream(8, 3, 2, gb.literal(b"\x01\x02\x03" * 6, 3), image_id=0)
        run = Run([big, copy(1, 1, 1)], max_pixels=5)
        self.assertEqual(run.status(0), ("reject", "size", 9))
        self.assertEqual(run.status(1), ("reject", "ref-missing", 33))
        run = Run([big], max_pixels=6)
        self.assertEqual(run.status(0), ("ok", 0))
        run = Run([big], max_pixels=None)
        self.assertEqual(run.status(0), ("ok", 0))

    def test_default_size_limit(self):
        self.assertEqual(glzdec.DEFAULT_MAX_PIXELS, 2**25 - 1)
        run = Run([gb.stream(8, 2**13, 2**12, b"")])
        self.assertEqual(run.status(0), ("reject", "size", 9))
        run = Run([gb.stream(8, 2**25 - 1, 1, b"")])
        self.assertEqual(run.status(0), ("reject", "truncated", 33))

    def test_order_id_size_request(self):
        big = gb.stream(8, 3, 2, b"", image_id=0)
        run = Run([image(0, 0), big], max_pixels=5)
        self.assertEqual(run.status(1), ("reject", "id", 21))
        session = glzdec.Session(max_pixels=5)
        result, = session.submit(big, glzdec.RGBA, tag=0)                # not offered
        self.assertEqual((result.status, result.code), ("reject", "size"))

    def test_request_error_fails_the_id(self):
        session = glzdec.Session()
        error, = session.submit(image(0, 0), glzdec.RGBA, tag=0)
        self.assertEqual((error.status, error.output), ("error", None))
        after, = session.submit(copy(1, 1, 1), glzdec.RGB32, tag=1)
        self.assertEqual((after.status, after.code), ("reject", "ref-missing"))
        self.assertEqual(session.mark, 1)

    def test_request_error_given_by_caller(self):
        session = glzdec.Session()
        bad_header, = session.submit(b"\0" * 40, tag=0, request_error="bad palette file")
        self.assertEqual((bad_header.status, bad_header.code), ("reject", "magic"))
        error, = session.submit(image(0, 0), tag=1, request_error="bad palette file")
        self.assertEqual((error.status, error.message), ("error", "bad palette file"))

    def test_retention_limit(self):
        # Each image keeps 12 bytes of units; with a limit of 24, storing image 2 frees 0.
        run = Run([image(0, 0), image(1, 1), image(2, 2), copy(3, 3, 3), copy(4, 4, 3)],
                  retention_limit=24)
        self.assertEqual(run.status(3), ("reject", "window", 33))
        self.assertEqual(run.status(4), ("ok", 4))
        # §4.3 conditions 4 and 5 come before the refusal (IC13).
        run = Run([image(0, 0), image(1, 1), image(2, 2), copy(3, 3, 3, offset=1)],
                  retention_limit=24)
        self.assertEqual(run.status(3), ("reject", "ref-past-end", 33))


if __name__ == "__main__":
    unittest.main()
