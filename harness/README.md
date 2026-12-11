# Reference harness

This directory builds the spice-common QUIC codec into command-line tools and uses them to make
the conformance corpus. It is the **reference side** of the clean-room process. An implementer
may run the binaries and use their outputs (the corpus and traces), but has no need to read the
files here or the spice-common source.

## Licensing

| File | Contains spice-common code? |
|---|---|
| `quicref.c`, `spice_log_stub.c` | No, but they compile and link with spice-common's `quic.c`, so the binaries are LGPL-2.1-or-later. |
| `instrument.py` | Short spice-common text fragments, used as anchors for the trace hooks. Treat it as LGPL-2.1-or-later. |
| `build.sh`, `gen_corpus.py`, `probe_container.py` | No. They only copy files or run the binaries. MIT OR Apache-2.0. |
| `spice-common/` | Yes: unmodified copies of the eight spice-common files the build compiles, with spice-common's `COPYING`. LGPL-2.1-or-later. See `spice-common/README.md`. |

## Requirements

- A C compiler.
- glib-2.0 headers, found through pkg-config.
- spice-protocol headers (`spice/macros.h`). Homebrew installs them under `include/spice-1`.
- python3.
- The spice-common files, which `spice-common/` holds; `make reference` uses them. A full checkout
  works too. The corpus was made from revision
  `242a9d5148380758d613139873ab69d8a238166e` (2026-11-27). The five files the build uses
  (`common/quic.c`, `quic.h`, `quic_config.h`, `quic_family_tmpl.c`, `quic_tmpl.c`) are pinned by
  SHA-256 in `build.sh` and in spec Annex C. `build.sh` refuses other files unless
  `QUIC_ALLOW_UNPINNED=1` is set.

## Binaries

`cleanroom/quic/bin/` holds the binaries built from that revision on macOS 27 (arm64) with Apple
clang 21.0.0:

| File | SHA-256 |
|---|---|
| `quicref` | `5a2a4e07bb33d6f5cb8797275ecfbe2b39c2f06a80f34f625fae1cba9ec8aa51` |
| `quicref-trace` | `1a84ec2fd920f51500c8536a8de6d473979a3c6f7f838d71cc08aa660119c146` |

`cleanroom/quic/bin/` also holds Linux x86_64 builds of the same revision, made on 2026-12-09 on
Ubuntu 24.04 with GCC 13.3. They decode the corpus to the manifest's 644 hashes and reproduce all
400 traces:

| File | SHA-256 |
|---|---|
| `quicref-linux-x86_64` | `7c4f16572a3c1a61ada8dd2269270a608206b0653f29a63635bfb2cec199dbb5` |
| `quicref-trace-linux-x86_64` | `605ab2b60f461f532b99b6bd28b64ef2ca290b40eb49e8d234ec533b3a31a0a2` |

A rebuild is not bit-identical, because the debug information differs. A rebuilt `quicref` still
decodes the corpus to the manifest's hashes, 644 of 644.

## Reproduce

Run from the project folder:

```bash
sh harness/build.sh <spice-common> build
```

```bash
python3 -I harness/gen_corpus.py build/quicref corpus/quic --traces traces --quicref-trace build/quicref-trace
```

```bash
python3 -I tools/entropy_check.py corpus/quic traces
```

```bash
python3 -I tools/quic_decode.py check corpus/quic traces
```

```bash
python3 -I tools/quic_decode.py mutations corpus/quic traces
```

```bash
python3 -I harness/probe_container.py build/quicref corpus/quic build/probe traces
```

```bash
python3 -I tools/quic_fuzz.py probes corpus/quic build/quicref --save build/fuzz
```

```bash
python3 -I tools/quic_fuzz.py fuzz corpus/quic build/quicref --iterations 200000 --seed 1 --save build/fuzz
```

`quic_fuzz.py` runs `quicref` as a black box on edited corpus streams and compares it with
`quic_decode.py` (spec §8.5). It writes any stream it cannot explain to the `--save` directory.
Set `TMPDIR` to choose where its workers keep their scratch files.

`build.sh` produces two binaries:

- `quicref` is built from untouched upstream sources and is used for the corpus.
- `quicref-trace` adds hooks that log each codeword, run code and model update (format in
  `quicref.c` and spec §8.2). `gen_corpus.py` checks that both binaries decode every case
  identically.

Corpus generation is deterministic: running it again gives a byte-identical `manifest.json`.
Traces are about 69 MB, so they are not kept in `corpus/quic/`. Regenerate them when needed.

## quicref

```
quicref encode <type> <width> <height> <in.raw> <out.quic>
quicref decode <in.quic> <out.raw> [<as-type>]
quicref info   <in.quic>
```

Types are `gray`, `rgb16`, `rgb24`, `rgb32` and `rgba`, with raw layouts as in spec §8.1.

Exit status:

| Status | Meaning |
|---|---|
| 0 | Success. |
| 1 | The library returned an error (for example bad magic or bad version). |
| 2 | The library raised a fatal error (for example a truncated stream, a bad run length, or an invalid type). |
| 3 | A library assertion failed. |
| 4 | Usage or I/O error. |

Set `QUIC_TRACE=<file>` when running `quicref-trace decode` to write a trace.

## glzref

The GLZ reference driver, `harness/glz/glzref.c`. It links the SPICE server's GLZ encoder
(`harness/spice-server/server/`, commit `3c863c1e…`) and spice-gtk's GLZ decoder
(`harness/spice-gtk/src/`, commit `3d626aa1…`), with spice-common's `canvas_utils.c` and
`mem.c`. `harness/glz/stub/` stands in for the parts of both projects the codec does not use.
One difference matters: in spice-gtk a match into an image that has not been decoded yet waits
for it, since it may arrive on another display channel; the stub checks once and does not wait,
so such a match fails at once.

```sh
harness/glz/build.sh [<build-dir>] [asan]     # or: make glzref (both variants)
glzref encode <window-pixels> <max-encoders> <list> <outdir>
glzref decode <outdir> <stream>[:<palette>]...
python3 -I harness/glz/gen_corpus.py <glzref> <out-dir>   # makes corpus/glz/ (GLZ spec §8.1)
```

`encode` takes one image a line: `<encoder> <type> <width> <height> <top_down> <segment-rows>
<raw-file>`, types 1–9 as in LZ, rows in memory order. All images go through one dictionary;
`<k>.glz` is written for the k-th line. `decode` runs the streams through one decoder window and
writes `<k>.raw`, the decoded surface in the order the stream codes its rows, 4 bytes a pixel. A
palette file (32-bit little-endian entries) after a colon is given to the decoder with its stream;
without one the decoder gets none, as in the SPICE client.
It prints `<k> ok <id> <type> <width> <height> <top_down> <stride>`, or `<k> critical <count>
<message>` when the decoder logged a failed check. Status 0 means every stream was processed,
whatever it logged; a memory error ends the process with its signal (or ASan's report).
