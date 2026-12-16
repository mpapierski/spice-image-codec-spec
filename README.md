# SPICE image streams: decoder specifications for QUIC, LZ and GLZ

The aim is a specification of each of SPICE's lossless image formats, QUIC, LZ and GLZ, complete
enough for a clean-room MIT/Apache decoder, together with the test material to prove such a
decoder correct. For each format, a decoder was then written in a clean room from the
specification alone, and in one more clean room, a naive encoder for each of the three.

| Path | What | Who may read it |
|---|---|---|
| [spec/quic-decoder-spec.md](spec/quic-decoder-spec.md) | The QUIC decoder specification (draft 0.14): container, entropy coding, model, pixel order, robustness, conformance, and the results of the independent implementation (§8.6). Validity is defined by the format; the reference decoder is used only as a check. Annex C pins every source read; Annex D gives the terms of the sources of the skip constants, records a brief patent search and summarises the claims of the patents found. CC BY 4.0. | Everyone, including the clean-room implementer. |
| [spec/lz-decoder-spec.md](spec/lz-decoder-spec.md) | The LZ decoder specification (draft 0.9): header, payload, output types, optional size limits with those of SPICE implementations in use (§2.5), robustness, conformance results, the results of the independent implementation (§7.4), and how it relates to FastLZ. CC BY 4.0. | Everyone. |
| [spec/glz-decoder-spec.md](spec/glz-decoder-spec.md) | The GLZ decoder specification (draft 0.6): LZ streams whose matches may also copy from earlier images of a session; the header, payload, sessions (ids, release, pending copies), output types for all eleven LZ types, use in SPICE with the client's requirements, robustness, conformance, and the results of the independent implementation (§8.5). CC BY 4.0. | Everyone. |
| [corpus/quic/](corpus/quic/) | 400 QUIC test cases: input image, reference stream, and expected output hashes in `manifest.json`. | Everyone. |
| [corpus/lz/](corpus/lz/) | 364 LZ test cases: encoder input, reference stream, palette where needed, and expected output hashes in `manifest.json`; `logs/` holds the robustness runs. | Everyone. |
| [corpus/glz/](corpus/glz/) | 207 GLZ sessions (754 images): reference streams, encoder input, palettes where needed, arrival order and expected output hashes in `manifest.json`. | Everyone. |
| [tools/](tools/) | Spec-side checking tools, written from the spec: `entropy_check.py` (§1–§3); `quic_decode.py`, a complete decoder for §1–§7 with trace comparison and mutation tests; `quic_fuzz.py`, malformed-stream probes and differential fuzzing against `quicref`. For LZ: `lz_decode.py`, a complete decoder (LZ spec §7.2); `lz_fuzz.py`, probes and differential fuzzing against `lzref`, and the rejection-code comparison with lz-py (LZ spec §7.3, §7.4). For GLZ: `glz_decode.py`, a complete decoder with sessions (GLZ spec §8.2); `glz_fuzz.py`, probes and differential fuzzing of sessions against `glzref` (GLZ spec §8.3). For the encoders: `enc_compare.py`, which compares an encoder's streams with the reference encoder's (informative). | Everyone. |
| [cleanroom/quic/](cleanroom/quic/README.md) | The QUIC clean-room package: copies of the spec (draft 0.8, with draft 0.5, which quic-py was first written from), the corpus, traces and tools, the reference binaries, the paper, and the rules the implementer works under, and the implementer's questions on the spec with their answers (`SPEC-QUESTIONS.md`). | The clean-room implementer, who reads nothing outside it. |
| [cleanroom/quic/quic-py/](cleanroom/quic/quic-py/README.md) | The MIT/Apache decoder in Python, written in the clean room from spec draft 0.5 and brought up to draft 0.8 on 2026-12-09. It is deliberately naive, cites a source for every choice (`PROVENANCE.md`), and pins every cited file by hash. It is the only implementation of the spec written without access to the reference source. It passes every check of spec §8.1–§8.5 (spec §8.6). | Everyone. |
| [cleanroom/lz/](cleanroom/lz/README.md) | The LZ clean-room package: copies of the LZ spec (draft 0.8, with draft 0.7, which lz-py was written from), the corpus, the reference binaries and a checker that runs a decoder through the command-line contract of LZ spec §7.5 (hashed in its `SHA256SUMS`), and the rules the implementer works under. `lz-py/` holds lz-py, the decoder written in it from the spec alone (LZ spec §7.4), with its provenance and results; `SPEC-QUESTIONS.md`, the implementer's questions, which draft 0.8 answers. lz-py is MIT OR Apache-2.0. | The LZ clean-room implementer, who reads nothing outside it. |
| [cleanroom/glz/](cleanroom/glz/README.md) | The GLZ clean-room package: copies of the GLZ spec (draft 0.4, with drafts 0.2 and 0.3, which glz-py was written from and brought up to) and the LZ spec it cites, the corpus, the reference binaries and a checker that runs a decoder through the command-line contract of GLZ spec §8.4 (hashed in its `SHA256SUMS`), and the rules the implementer works under. `glz-py/` holds glz-py, the decoder written in it from the spec alone (GLZ spec §8.5), with its provenance and results; `SPEC-QUESTIONS.md`, the implementer's questions, which drafts 0.3 and 0.4 answer. glz-py is MIT OR Apache-2.0. | The GLZ clean-room implementer, who reads nothing outside it. |
| [cleanroom/encoders/](cleanroom/encoders/README.md) | The encoder clean-room package: copies of the three specifications (QUIC 0.14, LZ 0.9, GLZ 0.6), the corpora's inputs and manifests without the reference streams, the reference drivers (to decode only), copies of quic-py, lz-py and glz-py (to run only), a checker that runs an encoder and decodes what it wrote (`tools/enc_check.py`), and the rules the implementer works under. `enc-py/` holds enc-py, the naive encoders written in it from the specifications alone (`quicenc.py`, `lzenc.py`, `glzenc.py`), with their provenance, tests and logs. Since the package's update of 2026-12-15, `glzenc.py` copies only within the image being coded, never from an earlier image (see "Licences"); `SPEC-QUESTIONS.md`, the implementer's questions, which no draft answers yet. enc-py is MIT OR Apache-2.0. | The encoder clean-room implementer, who reads nothing outside it. |
| [harness/](harness/) | Builds the LGPL reference codecs and generates the corpora. `harness/build.sh` builds `quicref` from the pinned spice-common files in `harness/spice-common/`, and `harness/gen_corpus.py` makes `corpus/quic/`. `harness/lz/` builds `lzref`, the LZ reference driver, from the same files, and makes `corpus/lz/`. `harness/glz/` builds `glzref`, the GLZ reference driver, from the pinned SPICE server and spice-gtk files in `harness/spice-server/` and `harness/spice-gtk/`, and makes `corpus/glz/`. | Reference side. The implementers run its binaries but do not need its source. |
| [spice-quic-notes.md](spice-quic-notes.md) | Analysis notes made while reading the LGPL source: provenance, deviations from the paper, milestone results. | Reference side only. Not for the clean-room implementer. |
| [spice-lz-notes.md](spice-lz-notes.md) | Analysis notes for SPICE's LZ codec: milestones, the format as read, and findings. | Reference side only. |
| [spice-glz-notes.md](spice-glz-notes.md) | Analysis notes for SPICE's GLZ codec: sources, the format as read, the decisions for the spec, and milestones. | Reference side only. Not for a clean-room implementer. |
| [research/tabrand/](research/tabrand/README.md) | How the `tabrand_chaos` table was made: the statistics, the construction model and the generator searches of notes §1, with the programs and logs to rerun them. | Reference side. Nothing in it is needed to implement a decoder. |
| `SHA256SUMS`, and each package's own | `SHA256SUMS`: SHA-256 of every project file, the three decoders, the encoders and their `SPEC-QUESTIONS.md` included. `cleanroom/quic/SHA256SUMS`, `cleanroom/lz/SHA256SUMS`, `cleanroom/glz/SHA256SUMS` and `cleanroom/encoders/SHA256SUMS`: each package as handed to its implementer, without the code written in it and the questions. Each decoder, and enc-py, pins the hash of its package's list, so the packages stay frozen. | Everyone. |

The milestone status is at the top of the notes.

## How the clean-room decoders were made

Each codec went through the same process, with two roles kept apart, and so did the encoders
afterwards.

- **The specification's side** reads the LGPL sources (spice-common, the SPICE server and
  spice-gtk). It builds them into reference drivers, makes the corpus, and writes the
  specification, a spec-side decoder (`tools/*_decode.py`), the checkers and the notes.
- **The implementer** writes an MIT/Apache decoder from the specification alone.

The steps:

1. **Package.** The specification's side copies into a package folder (`cleanroom/quic/`,
   `cleanroom/lz/`, `cleanroom/glz/`, and `cleanroom/encoders/` for the encoders) only what the
   implementer may use. That is the
   specification and any it cites, the corpus, the reference drivers as binaries, and a checker
   that runs a decoder as a command. The checker is supplied for QUIC as well, together with the
   spec-side decoder, which rule 5 forbids reading. The notes, the harness sources and the GLZ and
   LZ spec-side decoders stay out. The package's `SHA256SUMS` fixes what was handed over.
2. **Rules.** The package's `README.md` sets the rules. The implementer stays inside the package.
   It never looks for or reads the SPICE, FastLZ or spice-html5 sources, or any port of them. The
   specification is its only source for the format. It runs the binaries and the checker but
   never reads, disassembles or traces them. A gap in the specification goes to
   `SPEC-QUESTIONS.md`, and meanwhile the implementer records its own choice.
3. **Start.** The implementer is a separate session, started with none of the specification side's
   conversation. It gets the package's path and a brief: the language, the checks to pass, and
   that every decision must cite the specification or a recorded choice. Later messages to it
   carry only process, such as that a new draft is in the package or which check to run. Nothing
   learned from the LGPL sources goes into them.
4. **Questions.** The specification's side answers only by publishing a new draft. The draft goes
   into the package, the old one is kept beside it, and the package README's "Updates" says what
   changed. The implementer then brings its decoder up to the new draft and cites it.
5. **Record.** The implementer keeps a `PROVENANCE.md` with:
   - every file it used, with its SHA-256;
   - every MUST, SHOULD and MAY of the specification, and its definitions, mapped to the code;
   - its implementation choices, with reasons;
   - the order of its work.
6. **Checks.**
   - The decoder runs on the corpus.
   - Probes and fuzzing compare it with the reference.
   - For LZ and GLZ, its reason codes are compared with the spec-side decoder's, and for GLZ also
     its results on reordered sessions.
   - The specification's side reruns checks itself, and checks every hash the `PROVENANCE.md`
     pins against the package's files, or against the older copies where a file was superseded.
   - Each specification records the outcome in its independent-implementation section.

| Codec | Package and decoder | Specification drafts | Results | What differed |
|---|---|---|---|---|
| QUIC | `cleanroom/quic/`, `cleanroom/quic/quic-py/` | Written from 0.5, brought up to 0.8 | QUIC spec §8.6 | A Rust prototype came first, at the editor's request, and was withdrawn when the editor switched to Python. The implementer's transcript was audited afterwards (QUIC notes §8.3). Every file it read or wrote was in the package or its own scratch folder. One run used a byte-identical copy of the package's checker from outside the package; it failed at once, and its traceback showed four lines of job plumbing. The package is frozen; quic-py pins its hash. |
| LZ | `cleanroom/lz/`, `cleanroom/lz/lz-py/` | Written from 0.7; follows 0.8 and 0.9 unchanged | LZ spec §7.4 | The specification's side assembled the package, with a checker written for it that holds no decoder. Its rules add that the implementer lists nothing outside the package, reads no notes folder shared between sessions, and changes nothing the specification's side put there. The specification's side checked the implementer's transcript against the rules: everything it read, listed or ran was in the package, its own scratch folder, or its own folder on the 32-core machine. The app put the editor's memory index (five one-line entries, none on LZ) into its context at the start; it reported this, and did not use it. |
| GLZ | `cleanroom/glz/`, `cleanroom/glz/glz-py/` | Written from 0.2, brought up to 0.3; follows 0.4 to 0.6 unchanged | GLZ spec §8.5 | The specification's side assembled the package. According to its own record (`PROVENANCE.md`, "Rules followed"), the implementer ran the checker without reading it, and on the 32-core machine worked only in a folder of its own. No transcript audit is recorded. |
| Encoders | `cleanroom/encoders/`, `cleanroom/encoders/enc-py/` | QUIC 0.14, LZ 0.9, GLZ 0.6 | `make enc-check`; enc-py's `PROVENANCE.md` §6–§7 | One package for the three formats. Its README was updated once, on 2026-12-15, to restrict the GLZ encoder to copies within the image; the package list and enc-py's pin changed with it. Its corpora hold the inputs and the outputs they must decode to, but not the reference streams. Its checker runs an encoder and decodes every stream with the package's copies of quic-py, lz-py and glz-py and with the reference drivers' decoders; the drivers' other commands were off limits. `make enc-check` adds the spec-side decoders. The specification's side checked the implementer's transcript against the rules: everything it read, listed or ran was in the package, its scratch folder or its own folder on the 32-core machine, with two exceptions, both reported by the implementer. On 2026-12-12 a listing of `~/.claude` was appended to one command and its output discarded unseen. On 2026-12-15 a `git status` was appended to one command in the same way, and the app's permission check refused the whole command before it ran. The app put the editor's memory index into its context; it reported this, and did not use it. |

What this process does not establish:

- **The model may know the reference.** Both sides were sessions of the same AI assistant (each
  specification's "How it was made"; glz-py's `PROVENANCE.md`). No implementer session saw the
  LGPL sources, but they are public, and may be in the model's training data. A session-level
  process cannot rule that out. The evidence that each decoder comes from its specification is
  its `PROVENANCE.md`: every rule is traced to the text, and every other decision is recorded as
  a choice.
- **The separation is between sessions and folders, not between people or machines.** One person
  directed both sides, and the specification's side started each implementer session. The
  implementers ran on the same computers as the specification's side, in folders of their own.
- **The briefs and messages are not in the repository.** They are in the sessions' transcripts.
  The repository records them only in outline: in each `PROVENANCE.md`, and for QUIC in the notes
  (§8.1).
- **It is an engineering record, not a legal opinion.**

## Licences

This repository holds work under four licences. `REUSE.toml` gives the licence of every file in
the format of the REUSE specification, and `LICENSES/` holds the texts.

| Files | Licence | Why |
|---|---|---|
| The specifications, the notes, the corpora and the traces, and the packages' documents and copies of them | CC BY 4.0 | Free to reuse, with credit. Each specification names who is to be credited, in its Credits and Licence paragraphs. |
| The decoders quic-py, lz-py and glz-py, and the encoders enc-py; `tools/` and the packages' `tools/`; `research/`; the Makefile; `spec/pdf/`; and the harness scripts that only build or run the binaries | MIT OR Apache-2.0 | Code written for this project. |
| The rest of `harness/`, including `harness/spice-common/`, `harness/spice-server/` and `harness/spice-gtk/`, and the binaries in each package's `bin/` | LGPL-2.1-or-later | They are, contain or link LGPL code from spice-common, the SPICE server or spice-gtk. Their full source is in `harness/`. |

The QUIC clean-room package lists the text of R. Starosolski's SFALIC preprint,
`cleanroom/quic/paper/sfalic-preprint.txt`, but this repository does not include it: its author
holds the rights. `make paper` downloads the author's PDF, checks its SHA-256, and recreates the
text byte for byte with `pdftotext -layout` from Poppler 26.08.0. Run it before `make verify`.

**The GLZ encoder copies only within each image.** GLZ spec Annex B lists two patents whose
independent claims are directed to a server that searches images already sent to the client and
sends references to them in place of pixels. One, US 9,369,721, is in force; Annex B gives its
adjusted expiry as 2030-06-16. So `cleanroom/encoders/enc-py/glzenc.py` never searches earlier images and never writes
a copy from another image: every match copies from the image being coded (GLZ §3.4), and every
header gives a head distance of 0. Its streams are valid GLZ, but larger than they would be with
copies between images. This is an engineering choice to stay clear of what those claims
describe, not a legal opinion; Red Hat's patent promise is described in the same annex.

The licences cover files, not the formats. Nothing here grants rights in the QUIC, LZ or GLZ
formats, the algorithms they are based on, the values of Annex A of the QUIC spec, or any patent.
This project is independent, and not affiliated with or endorsed by Red Hat, Inc., the SPICE
project, the FastLZ project or the Silesian University of Technology. `CITATION.cff` says how to cite it.

The four standard licence texts are the SPDX copies from `https://github.com/spdx/license-list-data`,
commit `cc4fe1ac462bd3ad3c81a07234baf7d9541ee871`, `text/<id>.txt`, downloaded on 2026-12-09:

| File | SHA-256 |
|---|---|
| `LICENSES/Apache-2.0.txt` | `074e6e32c86a4c0ef8b3ed25b721ca23aca83df277cd88106ef7177c354615ff` |
| `LICENSES/CC-BY-4.0.txt` | `d557539df68e771cc1eedcc91d13f70fca930e508d11eedcafa4b15db49e3744` |
| `LICENSES/LGPL-2.1-or-later.txt` | `5749785c8bdefafcb5d798270ed0a967036fe2ca63dcedade1627565dfef81d2` |
| `LICENSES/MIT.txt` | `b05785f9f18e6716bab63424b11454513b9943a222595b70411009202fc592b5` |

## Common tasks

Run `make` from the project folder for the list. The main targets:

| Command | What it does |
|---|---|
| `make pdf` | Builds `build/quic-decoder-spec.pdf`, `build/lz-decoder-spec.pdf` and `build/glz-decoder-spec.pdf` from the specs with pandoc and xelatex. `spec/pdf/gfm-pdf.lua` maps GitHub's math syntax onto pandoc's and fits wide tables to the page; it changes no text. The default fonts come with macOS; elsewhere, name others: `make pdf MAINFONT='DejaVu Serif' MONOFONT='DejaVu Sans Mono'`. |
| `make test` | Runs the quic-py unit tests (about 10 s). |
| `make check` | Runs the checks of QUIC spec §8.1–§8.4: the entropy layer, the model and traces, and quic-py on the corpus and traces; then `tools/lz_decode.py` on the LZ corpus (LZ spec §7.2) and `tools/glz_decode.py` on the GLZ corpus (GLZ spec §8.2). About 30 s. |
| `make verify` | Checks every file against `SHA256SUMS`, and each clean-room package against its own `SHA256SUMS`. |
| `make paper` | Downloads the SFALIC preprint, checks it, and recreates `cleanroom/quic/paper/sfalic-preprint.txt`, which the repository does not include. Needed once before `make verify`. |
| `make sums` | Regenerates `SHA256SUMS` after you change project files. It refuses if a clean-room package has changed, or if its list is no longer the one its decoder pins. |
| `make probes`, `make fuzz` | The robustness checks of spec §8.5, quic-py against `cleanroom/quic/bin/quicref` (about 60 and 45 minutes; on Linux x86_64 pass `QUICREF=bin/quicref-linux-x86_64`). `make fuzz ITERATIONS=1000 SEED=2` changes the run. |
| `make tabrand` | Builds the `research/tabrand` search programs into `build/tabrand/`. |
| `make reference` | Builds `quicref` and `quicref-trace` into `build/` with `harness/build.sh`, from the spice-common files in `harness/spice-common/`. `SPICE_COMMON=<checkout>` builds from a full checkout instead. |
| `make lzref` | Builds the LZ reference driver `build/lzref` from `harness/lz/` and the files in `harness/spice-common/`. |
| `make glzref` | Builds the GLZ reference driver `build/glzref` and `build/glzref-asan` (AddressSanitizer) from `harness/glz/`; needs glib and pixman. Built and run on Linux x86_64 so far. |
| `make lz-probes`, `make lz-fuzz` | The LZ robustness checks of LZ spec §7.3, `tools/lz_decode.py` against the reference: `LZREF=<path to lzref>`. Each takes about 15 s on 32 cores; run them on a big machine. |
| `make glz-probes`, `make glz-fuzz` | The GLZ robustness checks of GLZ spec §8.3, `tools/glz_decode.py` against the reference: `GLZREF=<path to glzref>`. Run them on a big machine: about 34 and 117 minutes on 32 cores. |
| `make glz-codes` | GLZ spec §8.5: `tools/glz_decode.py` against glz-py, the clean-room decoder, on reordered sessions, every stream compared. Run it on a big machine. |
| `make lz-codes` | LZ spec §7.4: `tools/lz_decode.py` and lz-py side by side on the same streams, comparing rejection codes and offsets (§6.4). It runs lz-py as a command (LZ spec §7.5), once a stream: about 9 minutes on 32 cores. Run it on a big machine. |
| `make enc-test` | Runs the enc-py unit tests (about 15 s on 32 cores, 25 s on a laptop). |
| `make enc-check` | Runs enc-py, the clean-room encoders, on the three corpora through the encoder package's checker. Every stream is decoded by the package's copy of the clean-room decoder and by the reference driver, then by the spec-side decoder (`tools/*_decode.py`), and every output is compared with the manifest. Then `tools/enc_compare.py` compares the streams with the reference encoder's (informative). About 20 s on 32 cores. |
| `make clean` | Removes `build/` and every `__pycache__`. |

Everything is written to `build/`, which no hash list covers. The checks remove the `__pycache__`
folders Python creates, so the clean-room packages stay as they were handed over.

**Releases.** On every push to `main` that changes `spec/`, `.github/workflows/pdf.yml` builds the
three PDFs on Ubuntu 24.04, with DejaVu Sans Mono in place of Menlo. Each specification draft that
has no release yet gets one, tagged `<format>-draft-<n>` (for example `quic-draft-0.14`), with its
PDF, the change note of that draft, and the SHA-256 of the source and of the PDF.

## Pinned sources and file hashes

Every external work is pinned by the SHA-256 of the exact files read, and by commit and git blob id
where it came from git: the SFALIC paper and sources, and the files of spice-common, the SPICE
server, spice-gtk, spice-html5 and FastLZ that were read. QUIC spec Annex C, LZ spec Annex B.1 and
GLZ spec Annex B.1 list them, and the notes list the same values. `harness/build.sh`,
`harness/lz/build.sh` and `harness/glz/build.sh` check the files they compile against their pins
before they build.

`make verify` checks the project's files and each package. By hand, from the project folder:

```bash
shasum -a 256 -c SHA256SUMS
```

```bash
for d in cleanroom/quic cleanroom/lz cleanroom/glz cleanroom/encoders; do (cd "$d" && shasum -a 256 -c SHA256SUMS) || break; done
```

The clean-room packages are frozen. Each decoder, and enc-py, was checked against exactly its
package's files, and its `PROVENANCE.md` pins the hash of the package's `SHA256SUMS`:

| Package list | Pinned by | SHA-256 |
|---|---|---|
| `cleanroom/quic/SHA256SUMS` | quic-py | `581567c4c3f1d42e6428264f9fbd6466d4ecefa9cf56c65ed93a3fc3cf2c126d` |
| `cleanroom/lz/SHA256SUMS` | lz-py | `48791500607997710f9a8f3d0f549dec6a8ee7782eedd84169ac843362653bd9` |
| `cleanroom/glz/SHA256SUMS` | glz-py | `033821844cd795d318ff4586e45c5dd2caedc370ec0401fa5c0ba531e9b89ca4` |
| `cleanroom/encoders/SHA256SUMS` | enc-py | `87b138762d83170869b5dfadf0bb773f47e6ea8c8645878b5a7a9f76db28ad98` |

Change nothing they list. Put new spec drafts in `spec/` only.

Until 2026-12-11 the QUIC corpus and package were `corpus/` and `cleanroom/`, and the LZ and GLZ
ones `corpus-lz/`, `corpus-glz/`, `cleanroom-lz/` and `cleanroom-glz/`. The frozen packages, the
decoders' records and the spec drafts before QUIC 0.14, LZ 0.9 and GLZ 0.6 use those names. The
move changed no file in a package, so every hash above still holds.

After you change a file the project list covers, regenerate it with `make sums`, or by hand:

```bash
find Makefile .gitignore .gitattributes .github README.md REUSE.toml CITATION.cff LICENSES spice-quic-notes.md spice-lz-notes.md spice-glz-notes.md spec corpus tools harness research cleanroom/quic/SHA256SUMS cleanroom/quic/SPEC-QUESTIONS.md cleanroom/quic/quic-py cleanroom/lz/SHA256SUMS cleanroom/lz/SPEC-QUESTIONS.md cleanroom/lz/lz-py cleanroom/glz/SHA256SUMS cleanroom/glz/SPEC-QUESTIONS.md cleanroom/glz/glz-py cleanroom/encoders/SHA256SUMS cleanroom/encoders/SPEC-QUESTIONS.md cleanroom/encoders/enc-py -type f ! -name .DS_Store ! -path '*/__pycache__/*' | LC_ALL=C sort | xargs shasum -a 256 > SHA256SUMS
```

If a package ever has to change, regenerate its list first, without its decoder and its
`SPEC-QUESTIONS.md`, then the project list, and record the new hash wherever the decoder pins the
old one. For `cleanroom/quic/`:

```bash
(cd cleanroom/quic && find . -type f ! -path './quic-py/*' ! -name SHA256SUMS ! -name SPEC-QUESTIONS.md ! -name .DS_Store ! -path '*/__pycache__/*' | sed 's|^\./||' | LC_ALL=C sort | xargs shasum -a 256 > SHA256SUMS)
```

For `cleanroom/encoders/`, leave out `enc-py/` and the scratch folder `work/` in place of `quic-py/`.
