# quic-py

A clean-room decoder for SPICE QUIC lossless image streams, in Python 3 with the standard library
only. It is written from the specification `../spec/quic-decoder-spec.md` (draft 0.8; first
written from draft 0.5, which differs only in informative text) and, where
the specification names it as the origin of a technique, the paper [SFALIC]. Both are pinned by
SHA-256 in the Sources table of `PROVENANCE.md`.

It is deliberately naive:

- it reads one bit at a time;
- it recomputes $P_k$, $N_k$ and $S_k$ from spec §3.2 on every use;
- it builds $2^n$ by repeated doubling, and $`\lceil \log_2 x \rceil`$ and
  $`\lfloor \log_2 x \rfloor`$ by counting;
- it keeps no derived tables, only $J$ (spec §3.5) and $K$ (Annex A), which are normative;
- it finds the run limit $e - x$ of spec §6.3 by scanning the columns after $x$ one at a time.

Every function, constant, branch and check cites its source in a comment. `PROVENANCE.md` maps
every MUST, SHOULD and MAY of the specification, and each section's definitions, to the code, and
lists the 23 implementation choices with their reasons, and what was checked when quic-py was
brought from draft 0.5 to draft 0.8.

Licensed under either of MIT (`LICENSE-MIT`) or Apache-2.0 (`LICENSE-APACHE`), at your option.

## Use

```bash
python3 quicdec.py decode <in.quic> <out.raw> [<as-type>] [--trace <file>]
```

- **Exit 0:** `<out.raw>` holds the image in the spec §8.1 layout of `<as-type>` (`gray`,
  `rgb16`, `rgb24`, `rgb32`, `rgba`), or of the stream's own type if `<as-type>` is omitted.
- **Exit 1:** the stream is rejected. stderr has `reject <code> <bit-position>`, with a spec §7.1
  code (or `too-short`, §7.4) and the §7.2 position. Nothing is written.
- **Exit 2:** the request is refused, and nothing is written: an `<as-type>` not offered for the
  stream's type (§6.4), or a usage or I/O error (§8.5).
- **Exit 3:** an internal error (a bug), with a traceback.
- `--trace <file>` writes the spec §8.2 records, also for a rejected stream.

It works with or without `python3 -I`, from any directory.

As a library:

```python
from quicpy import decode, to_layout, DecodeOptions
image = decode(data)                                  # raises Rejected or ResourceLimit
raw = to_layout(image, "rgb32")                       # raises RequestError if not offered
image = decode(data, DecodeOptions(max_pixels=1 << 24))
```

## Tests and checks

Unit tests (spec examples, Annex A SHA-256, Annex B, header rejections, invalid escape, run over
the limit, input length and trailer, resource limit, the command-line contract, and every corpus
hash and trace line), from `quic-py/`:

```bash
python3 -m unittest discover -s tests
```

The other checks run from `cleanroom/`, with `TMPDIR` set to a scratch directory:

```bash
python3 -I quic-py/check_traces.py
```

```bash
python3 -I tools/quic_fuzz.py corpus corpus --decoder "python3 -I quic-py/quicdec.py decode"
```

```bash
python3 -I tools/quic_fuzz.py probes corpus bin/quicref --decoder "python3 -I quic-py/quicdec.py decode" --save fuzz-out
```

```bash
python3 -I tools/quic_fuzz.py fuzz corpus bin/quicref --iterations 200000 --seed 1 --decoder "python3 -I quic-py/quicdec.py decode" --save fuzz-out
```

On Linux x86_64, pass `bin/quicref-linux-x86_64` in place of `bin/quicref`.

## Results

Obtained on 2026-12-09 against spec draft 0.8, from `cleanroom/`, with `TMPDIR` set to a scratch
directory, on two machines:

- **Mac:** Apple arm64, 10 cores, Python 3.14.7, reference `bin/quicref`. Unit tests,
  `check_traces.py`, `quic_fuzz.py corpus` and the §6.4 layout comparison.
- **smaug:** Linux x86_64 (Ubuntu 24.04), 32 cores, Python 3.12.3, reference
  `bin/quicref-linux-x86_64`. `quic_fuzz.py probes` and `fuzz`, run at the same time, from a copy of
  `cleanroom/` that passed `sha256sum -c SHA256SUMS` and holds the same quic-py code. The Mac
  crashed during the first attempt at these two runs, so they were moved there.

Every result below was obtained with these files:

| File | SHA-256 |
|---|---|
| `spec/quic-decoder-spec.md` (draft 0.8) | `16897d36e3e0d66368f49483617ac6035ffa434884654a1628984de27fa35510` |
| `tools/quic_fuzz.py` | `0aad238e6894303e96be59a41459697b9e63a3df441c60bcda15c2760300a3de` |
| `tools/quic_decode.py` | `e668b0ab1d4ec94732f25f79cbe3b3494b2852e5e5c9de8985e239d874c39060` |
| `tools/entropy_check.py` | `918688b1e6916f025280d61e0811800a23832d4adce5c2ed2e2dd7a176f4502a` |
| `bin/quicref` (Mac) | `5a2a4e07bb33d6f5cb8797275ecfbe2b39c2f06a80f34f625fae1cba9ec8aa51` |
| `bin/quicref-linux-x86_64` (smaug) | `7c4f16572a3c1a61ada8dd2269270a608206b0653f29a63635bfb2cec199dbb5` |
| `SHA256SUMS` (corpus, traces and the rest; `shasum -a 256 -c` passes) | `581567c4c3f1d42e6428264f9fbd6466d4ecefa9cf56c65ed93a3fc3cf2c126d` |

| Check | Machine | Result | Time |
|---|---|---|---|
| Unit tests | Mac | 21 tests pass, including every corpus trace line and all 644 hashes | 5 s |
| `check_traces.py` (spec §8.2) | Mac | 400 of 400 traces identical to `traces/` | 6 s |
| `quic_fuzz.py corpus` (spec §8.1) | Mac | 400/400 cases pass; 644/644 decoded layouts match the manifest | 11 s |
| `quic_fuzz.py probes` (spec §8.5) | smaug | 240 305 streams: 239 515 agree, 784 known (617 K1, 167 K2), 0 mismatch, 0 crash; 6 skipped by the tool's own pixel limit, as in spec §8.5. Exit 0, nothing saved to `fuzz-out/` | 2 690 s |
| `quic_fuzz.py fuzz`, 200 000 iterations, seed 1 | smaug | 200 000 streams: 195 545 agree, 4 455 known (all K1), 0 mismatch, 0 crash. Exit 0, nothing saved to `fuzz-out/` | 2 118 s |
| Layouts not offered (spec §6.4), all 25 type and layout pairs on the $17 \times 13$ checker cases | Mac | Refused (exit 2, nothing written) for the same 17 pairs as `bin/quicref`; the other 8 identical to its output | — |

The probe and fuzz counts equal those spec §8.5 reports, row by row, and those of the earlier run
against draft 0.5 with `bin/quicref` on the Mac. When both decoders reject, every pair of reason
codes is one that spec §8.5 expects (`too-short` against `truncated` or `run-limit`, `escape`
against `truncated` or `run-limit`, `run-limit` against `truncated`). Logs: `probes.log`,
`fuzz.log`.

### Cost of the literal run-limit scan

Finding $e$ by scanning columns (spec §6.3) costs $O(W - x)$ per run code, so a row of $W$
pixels with a run code every few pixels costs $O(W^2)$. It made no check impractically slow: the
corpus has no wide image with many run codes, and `fuzz` edits only streams of at most 16 KiB.
Hostile wide streams do show it. The streams below are GRAY images whose even rows are uniform and
whose odd rows repeat `a a b`, so that the run test holds at every third pixel and reads a run code
of length 0. They were encoded with `bin/quicref encode`, and quic-py decodes each to its source
image. For comparison only, the same decoder was timed with $e$ computed from the closed form in the
informative note of spec §6.3, $`e = \min\left(W,\ 2048(t + 1) - yW\right)`$ for $t < 6$ and
$e = W$ for $t = 6$, swapped in by a scratch script; quic-py itself contains no such shortcut
(IC23 in `PROVENANCE.md`). These timings were measured on 2026-12-08 against draft 0.5 and were
not repeated: draft 0.8 changes no decoding rule, and the decoding logic has not changed since.

| Stream | Bytes | Run codes | Literal scan | Closed form | Slowdown |
|---|---|---|---|---|---|
| $4096 \times 4$ | 9 436 | 2 730 | 1.1 s | 0.28 s | 4× |
| $16384 \times 4$ | 38 136 | 10 921 | 20.5 s | 1.2 s | 17× |
| $65536 \times 4$ | 146 904 | 43 689 | 242 s | 4.4 s | 55× |
| $262144 \times 2$ | 308 192 | 87 380 | 2 273 s | 10.3 s | 220× |

The $262144 \times 2$ time was measured while the fuzz run was using the other cores. The
quadratic term dominates: each 4× in $W$ costs about 16× once rows are wide. A stream of the same
kind with $W = 2^{28}$ and $H = 2$, within the $2^{29} - 1$ pixel limit, would be about 315 MB and,
extrapolating from the last row, take about $`2273\ \mathrm{s} \times 2^{20} \approx 2.4 \times 10^9\ \mathrm{s}`$,
some 75 years. This is the price of following §6.3 literally, which the task asked for. A decoder
that must resist such input would compute $e$ from the closed form of spec §6.3 instead.
