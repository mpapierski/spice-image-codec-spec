#!/usr/bin/env python3
"""Probe how the reference decoder treats edited streams (spec section 2).

    probe_container.py <quicref> <corpus-dir> <scratch-dir> [<trace-dir>]

For every corpus case, decode variants of the stream and report how the
reference reacts:
  * last word removed                 (spec 2.5: must fail)
  * 1..3 stray bytes appended         (spec 1.3: ignored)
  * extra zero / random words appended (spec 2.5: ignored)
  * trailer word and padding bits set to ones (spec 2.5: not checked)
Then header edits on one case (spec 2.3). Runs the reference as a black box.
"""
import hashlib
import json
import pathlib
import subprocess
import sys


def decode(quicref, data, scratch, info=False):
    src = scratch / "probe.quic"
    dst = scratch / "probe.raw"
    src.write_bytes(data)
    dst.unlink(missing_ok=True)
    cmd = [quicref, "info", str(src)] if info else [quicref, "decode", str(src), str(dst)]
    r = subprocess.run(cmd, capture_output=True)
    out = hashlib.sha256(dst.read_bytes()).hexdigest() if (r.returncode == 0 and not info) else None
    return r.returncode, out


def main():
    quicref, corpus, scratch = sys.argv[1], pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3])
    traces = pathlib.Path(sys.argv[4]) if len(sys.argv) > 4 else None
    scratch.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((corpus / "manifest.json").read_text())
    tally = {}

    def note(key, ok):
        tally.setdefault(key, [0, 0])[0 if ok else 1] += 1

    for case in manifest["cases"]:
        data = (corpus / f"{case['name']}.quic").read_bytes()
        want = case["decode_sha256"][case["type"]]
        rc, _ = decode(quicref, data[:-4], scratch)
        note("drop trailer word -> fails", rc != 0)
        for extra in (b"\x01", b"\x01\x02", b"\xff\xff\xff"):
            rc, h = decode(quicref, data + extra, scratch)
            note("1-3 stray bytes -> same image", rc == 0 and h == want)
        rc, h = decode(quicref, data + b"\0" * 8 + b"\xa5" * 8, scratch)
        note("extra words -> same image", rc == 0 and h == want)
        # Ones in the trailer word and in the padding after the payload. The
        # payload end E is not known here, so set only bits that 2.5 says are
        # padding: the whole trailer word, plus the low bits of the last data
        # word that come after E (taken from the trace when available).
        ones = bytearray(data)
        ones[-4:] = b"\xff\xff\xff\xff"
        rc, h = decode(quicref, bytes(ones), scratch)
        note("trailer word all ones -> same image", rc == 0 and h == want)
        if traces is not None:
            end = int((traces / f"{case['name']}.trace").read_text().split()[-1])
            pad = bytearray(data)
            for p in range(end, 32 * (len(data) // 4)):
                w, bit = divmod(p, 32)
                pad[4 * w + (31 - bit) // 8] |= 1 << ((31 - bit) % 8)
            rc, h = decode(quicref, bytes(pad), scratch)
            note("all bits after payload end set -> same image", rc == 0 and h == want)

    # Header edits (2.3) on one case.
    base = bytearray((corpus / "rgb32_screen_64x64.quic").read_bytes())

    def with_word(i, v):
        d = bytearray(base)
        d[4 * i:4 * i + 4] = (v & 0xFFFFFFFF).to_bytes(4, "little")
        return bytes(d)

    header_cases = [
        ("bad magic", with_word(0, 0x43495552)),
        ("version 1", with_word(1, 1)),
        ("version 0x10000", with_word(1, 0x10000)),
        ("type 0", with_word(2, 0)),
        ("type 6", with_word(2, 6)),
        ("width 0", with_word(3, 0)),
        ("width 0x80000000", with_word(3, 0x80000000)),
        ("height 0xffffffff", with_word(4, 0xFFFFFFFF)),
        ("w*h = 2^29-1 (536870911 x 1)", with_word(4, 1)[:12] + (536870911).to_bytes(4, "little")
         + (1).to_bytes(4, "little") + bytes(base[20:])),
        ("w*h = 2^29 (268435456 x 2)", with_word(4, 2)[:12] + (268435456).to_bytes(4, "little")
         + (2).to_bytes(4, "little") + bytes(base[20:])),
        ("only 4 words", bytes(base[:16])),
        ("only 5 words", bytes(base[:20])),
    ]
    results = []
    for label, data in header_cases:
        rc, _ = decode(quicref, data, scratch, info=True)
        results.append((label, rc))
    for key, (ok, bad) in tally.items():
        print(f"{key}: {ok} as expected, {bad} not")
    print("header probes (quicref info exit status: 0 ok, 1 rejected, 2 fatal error):")
    for label, rc in results:
        print(f"  {label}: {rc}")


if __name__ == "__main__":
    main()
