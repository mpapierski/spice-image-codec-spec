# SPDX-License-Identifier: MIT OR Apache-2.0
# Copyright (c) 2026 the glz-py contributors
"""The corpus of §8.1, through the library: every case in its arrival order, every output the
manifest lists, and every image's id. Skipped when the corpus is not next to glz-py."""

import hashlib
import json
import os
import struct
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import glzdec  # noqa: E402

CORPUS = os.path.join(os.path.dirname(os.path.dirname(HERE)), "corpus")
NAMES = {name: value for value, name in glzdec.TYPE_NAMES.items()}


def read(path):
    with open(path, "rb") as handle:
        return handle.read()


@unittest.skipUnless(os.path.exists(os.path.join(CORPUS, "manifest.json")), "no corpus")
class CorpusTests(unittest.TestCase):

    def test_corpus(self):
        manifest = json.loads(read(os.path.join(CORPUS, "manifest.json")))
        checked = 0
        for case in manifest["cases"]:
            images = case["images"]
            output_types = sorted({name for image in images for name in image["outputs"]})
            for output_name in output_types:
                session = glzdec.Session()
                results = []
                for index in case["order"]:
                    image = images[index]
                    out_type = NAMES[output_name]
                    if output_name not in image["outputs"]:
                        out_type = image["type"]
                    palette = None
                    if image["palette"]:
                        data = read(os.path.join(CORPUS, image["palette"]))
                        palette = list(struct.unpack(f"<{len(data) // 4}I", data))
                    results += session.submit(read(os.path.join(CORPUS, image["stream"])),
                                              out_type, palette, tag=index)
                results += session.finish()
                for result in results:
                    image = images[result.tag]
                    with self.subTest(case=case["name"], image=result.tag, output=output_name):
                        self.assertEqual(result.status, "ok", result)
                        self.assertEqual(result.id, image["id"])
                        if output_name in image["outputs"]:
                            self.assertEqual(hashlib.sha256(result.output).hexdigest(),
                                             image["outputs"][output_name])
                            checked += 1
        self.assertEqual(checked, 1038)


if __name__ == "__main__":
    unittest.main()
