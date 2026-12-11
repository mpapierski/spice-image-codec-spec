# Clean-room package: SPICE QUIC decoder

This folder holds everything the implementer of the MIT/Apache decoder may use. The decoder must
be derived from the specification, and every decision in it must be traceable to the
specification, to the SFALIC paper, or to a recorded choice of the implementer.

## Updates

- **2026-12-09.** The specification was updated from draft 0.5 to draft 0.8. The change log at the
  top of draft 0.8 lists what changed in drafts 0.6, 0.7 and 0.8; none of it is normative. Draft
  0.5 is kept as `spec/quic-decoder-spec-draft-0.5.md`. Nothing else in the package changed.
- **2026-12-09.** Linux x86_64 builds of the two binaries were added as
  `bin/quicref-linux-x86_64` and `bin/quicref-trace-linux-x86_64`. They were built from the same
  spice-common revision on Ubuntu 24.04 with GCC 13.3, and behave as the macOS builds: they decode
  all 400 corpus cases to the manifest's 644 hashes and reproduce all 400 traces byte for byte.

## Rules

1. **Stay inside this folder.** Read, search and run only what is in `cleanroom/`. The folder
   above it holds analysis notes and reference-side sources written by people who read the LGPL
   implementation. They are off limits, including their names and listings.
2. **No other QUIC implementation.** Do not look for, open or search the web for any QUIC codec
   source code. That includes spice-common (`quic.c`, `quic_tmpl.c`, `quic_family_tmpl.c`),
   spice-gtk, spice-html5 (`quic.js`), any port to another language, and the SFALIC source code.
3. **The specification is the source.** `spec/quic-decoder-spec.md` is normative where it says so.
   The paper in `paper/` may be read and cited for background and for the origin of a technique.
   Where the two differ, the specification wins; it notes each departure.
4. **The binaries are black boxes.** `bin/quicref` and `bin/quicref-trace` are built from the LGPL
   reference implementation (spice-common revision
   `242a9d5148380758d613139873ab69d8a238166e`). Run them; never disassemble them.
5. **Run the tools; do not read their source.** `tools/` holds checking tools written from the
   specification. `quic_decode.py` among them is a complete decoder, so reading it would make your
   code a derivative of it rather than of the specification.
6. **Gaps go to the specification.** If the specification is ambiguous, silent or appears wrong,
   do not fill the gap from outside sources. Record it in `SPEC-QUESTIONS.md`, together with
   anything you observed by running the black boxes. The specification is then amended, and the
   code cites the amendment.

## Contents

| Path | What |
|---|---|
| `SHA256SUMS` | SHA-256 of every file below. Check with `shasum -a 256 -c SHA256SUMS` (or `sha256sum -c SHA256SUMS`) from this folder. It does not cover `quic-py/` or `SPEC-QUESTIONS.md`, which the implementer writes. |
| `quic-py/` | The decoder, in Python, written here by the implementer. |
| `spec/quic-decoder-spec.md` | The specification, draft 0.8. Annex C lists every work it cites, pinned by SHA-256. |
| `spec/quic-decoder-spec-draft-0.5.md` | Draft 0.5, the text quic-py was first written from. Kept so that the two drafts can be compared. Cite draft 0.8. |
| `paper/sfalic-preprint.txt` | R. Starosolski, "Simple Fast and Adaptive Lossless Image Compression Algorithm", Software: Practice and Experience 37(1):65–91, 2007, DOI 10.1002/spe.746. Text of the author's preprint, for reference: `pdftotext -layout` (Poppler 26.08.0) of `https://sun.aei.polsl.pl/~rstaros/papers/s2006-spe-sfalic.pdf`, whose SHA-256 is `55319cb5ac82699df2a632e180f0805c4db00ba6687736bb1defd76b10fcbc0c`. The text's own SHA-256 is `cc9db0cf3e52fba3e5f7f88137e239dfe33e77016f61839dda3f2a3d21d0954a`. Cite it as [SFALIC] (spec Annex C). |
| `corpus/` | 400 cases: `<name>.raw` (encoder input), `<name>.quic` (reference stream) and `manifest.json` with the SHA-256 of every valid decoding (spec §8.1). |
| `traces/` | The reference decoder's trace of every corpus case, in the format of spec §8.2. |
| `bin/quicref` | Reference codec: `quicref decode <in.quic> <out.raw> [<as-type>]`, `quicref info <in.quic>`, `quicref encode <type> <w> <h> <in.raw> <out.quic>`. Exit 0 = success, 1 or 2 = stream rejected (1 also when the requested `<as-type>` is not offered for the stream's type, spec §6.4), 3 = assertion failure, 4 = usage or I/O error. SHA-256 `5a2a4e07bb33d6f5cb8797275ecfbe2b39c2f06a80f34f625fae1cba9ec8aa51`. |
| `bin/quicref-trace` | The same, plus tracing: `QUIC_TRACE=<file> bin/quicref-trace decode ...` writes a §8.2 trace. SHA-256 `1a84ec2fd920f51500c8536a8de6d473979a3c6f7f838d71cc08aa660119c146`. |
| `bin/quicref-linux-x86_64`, `bin/quicref-trace-linux-x86_64` | The same two programs built for Linux x86_64. SHA-256 `7c4f16572a3c1a61ada8dd2269270a608206b0653f29a63635bfb2cec199dbb5` and `605ab2b60f461f532b99b6bd28b64ef2ca290b40eb49e8d234ec533b3a31a0a2`. |
| `tools/quic_fuzz.py` | Checks a decoder against the corpus, and against the reference on malformed streams (spec §8.5). |
| `tools/quic_decode.py`, `tools/entropy_check.py` | Used by `quic_fuzz.py`. Run only. |

## Checking a decoder

`quic_fuzz.py` drives any decoder through a small command-line contract. With
`--decoder "<cmd>"` it runs

```
<cmd> <in.quic> <out.raw> [<as-type>]
```

- **Exit 0:** the stream is valid. `<out.raw>` holds the image in the raw layout of spec §8.1 for
  `<as-type>`, or for the stream's own type when `<as-type>` is omitted.
- **Exit 1:** the stream is rejected. stderr contains a line `reject <code> <bit-position>`.
  `<code>` is a reason code of spec §7.1 (or `too-short`, §7.4). `<bit-position>` is where the
  header field or the unit at fault starts, as spec §7.2 defines it.
- **Exit 2:** the decoder refuses the request: an `<as-type>` it does not offer for the stream's
  type (spec §6.4), a resource limit (§7.4), or a usage or I/O error. Nothing is written.
  `quic_fuzz.py` never makes such a request, so it counts exit 2 as a crash.
- **Anything else** also counts as a crash of the decoder.

Run from this folder, with `TMPDIR` pointing at a scratch directory:

```bash
python3 -I tools/quic_fuzz.py corpus corpus --decoder "<cmd>"
```

```bash
python3 -I tools/quic_fuzz.py probes corpus bin/quicref --decoder "<cmd>" --save fuzz-out
```

```bash
python3 -I tools/quic_fuzz.py fuzz corpus bin/quicref --iterations 200000 --seed 1 --decoder "<cmd>" --save fuzz-out
```

`probes` and `fuzz` take about 15 minutes each on 10 cores. A stream they cannot explain is
written to `fuzz-out/`, with a JSON file describing it. `python3 -I tools/quic_fuzz.py replay
bin/quicref <file.quic> --decoder "<cmd>"` reruns a single stream.
