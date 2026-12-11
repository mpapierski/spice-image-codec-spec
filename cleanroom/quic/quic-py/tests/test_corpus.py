"""Every corpus case (spec 8.1): every trace line against the reference's trace (spec 8.2, 8.4),
and every layout hash the manifest lists (spec 8.1 MUST).

Implementation choice IC22: the cases are decoded in parallel with concurrent.futures.
"""

import concurrent.futures
import hashlib
import json
import os
import unittest

from helpers import CLEANROOM

from quicpy import DecodeOptions, decode_stream, to_layout


def check_case(case):
    """Decode one case; return (name, layouts checked, list of failures)."""
    name = case["name"]
    with open(os.path.join(CLEANROOM, "corpus", name + ".quic"), "rb") as handle:
        data = handle.read()
    outcome = decode_stream(data, DecodeOptions(trace=True))
    failures = []
    with open(os.path.join(CLEANROOM, "traces", name + ".trace")) as handle:
        expected = handle.read().splitlines()
    if outcome.trace != expected:
        i = 0
        while i < len(expected) and i < len(outcome.trace) and outcome.trace[i] == expected[i]:
            i = i + 1
        failures.append(name + ": trace differs at line " + str(i + 1))
    if outcome.error is not None:
        failures.append(name + ": " + str(outcome.error))
        return name, 0, failures
    checked = 0
    for layout, digest in sorted(case["decode_sha256"].items()):
        raw = to_layout(outcome.image, layout)
        if hashlib.sha256(raw).hexdigest() != digest:
            failures.append(name + ": layout " + layout + " differs from the manifest")
        checked = checked + 1
    return name, checked, failures


class Corpus(unittest.TestCase):
    def test_every_case(self):
        with open(os.path.join(CLEANROOM, "corpus", "manifest.json")) as handle:
            cases = json.load(handle)["cases"]
        self.assertEqual(len(cases), 400)
        failures = []
        layouts = 0
        with concurrent.futures.ProcessPoolExecutor() as pool:
            for name, checked, problems in pool.map(check_case, cases):
                layouts = layouts + checked
                failures.extend(problems)
        self.assertEqual(failures, [])
        # Spec 8.4: 644 decoded layouts.
        self.assertEqual(layouts, 644)


if __name__ == "__main__":
    unittest.main()
