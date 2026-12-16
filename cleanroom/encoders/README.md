# Clean-room package: SPICE QUIC, LZ and GLZ encoders

This folder holds everything the implementer of the MIT/Apache encoders for QUIC, LZ and GLZ may
use. The encoders must be derived from the specifications alone, and every decision in them must
be traceable to a specification or to a recorded choice of the implementer.

The specifications describe decoders: which streams are valid, and what each valid stream
decodes to. An encoder's task is the converse: for each input image, write a stream that its
specification says is valid and that decodes, by that specification, to the input image.

## Rules

1. **Stay inside this folder.** Read, list, search and run only what is in `cleanroom/encoders/`.
   Outside it, open only the three specifications, by these paths from this folder:
   `../../spec/quic-decoder-spec.md`, `../../spec/lz-decoder-spec.md` and
   `../../spec/glz-decoder-spec.md`. Do not list or search `spec/`, or open anything else in it.
   Everything else in the repository was written by people who read the LGPL implementations,
   and is off limits, including its names and listings: in particular `harness/`, `private/`,
   `build/`, `research/`, `tools/`, `corpus/`, the rest of `spec/`, `.github/`, the notes
   `spice-quic-notes.md`, `spice-lz-notes.md` and `spice-glz-notes.md`, the files at the top of
   the repository, and the other clean-room packages `cleanroom/quic/`, `cleanroom/lz/` and
   `cleanroom/glz/`. Do not run git, or anything else that reads the repository's history. The
   corpora you need are copied here.
2. **The specifications and nothing else.** Use no network at all: no web search, no fetching of
   pages, no package downloads. Do not look for, open or search for the source code of any
   implementation of QUIC, LZ, GLZ, FastLZ or SFALIC (the SPICE server, spice-common, spice-gtk,
   spice-html5, FastLZ, the SFALIC software, or any port of them), or for papers on them. Do not
   use what you may remember of those implementations either. If you notice that a decision
   rests on such a memory rather than on the specification, do not use it: record it in
   `PROVENANCE.md`. The specifications' annexes list the sources they were checked against, by
   name and hash; read only what the specifications say about them.
3. **The specifications are the source.** The three specifications of rule 1, at the drafts
   "Contents" gives, are normative where they say so, and their informative parts may be used and
   cited as such. The GLZ specification cites the LZ specification as [LZ-SPEC], at draft 0.6;
   its Annex B.1 says that the parts it relies on read the same in the LZ draft of rule 1.
4. **The binaries are black boxes, and only their decoders are used.** `bin/` holds the reference
   drivers, built from the LGPL implementations. Run only their `decode` command (below), on
   streams your encoders wrote, directly or through `tools/enc_check.py`. Never run any other
   command they have, and never disassemble them, trace into them or inspect their memory.
5. **Run the decoders and the checker; do not read their source.** `decoders/` holds the
   clean-room decoders of the three formats (MIT OR Apache-2.0), and `tools/enc_check.py` the
   checker, written by the specifications' side. Reading them would make your encoders depend on
   them rather than on the specifications.
6. **Gaps go to the specification.** If a specification is ambiguous, silent or appears wrong,
   do not fill the gap from outside sources. Record it in `SPEC-QUESTIONS.md`, with anything you
   observed by running the black boxes, and record what the encoder does meanwhile as an
   implementation choice.
7. **Long runs go to the big machine.** Run the full checks on the Linux x86_64 VM (`ssh
   smaug`, 32 cores). Copy this folder there into a directory of its own, `~/enc-cleanroom`, and
   work only inside it: other directories on smaug belong to the specifications' side and are off
   limits, as in rule 1. On this machine, run the checker only on small sets of cases
   (`--cases`).
8. **Write only your own files.** Write only in `enc-py/`, `SPEC-QUESTIONS.md` and the scratch
   folder `work/` (set `TMPDIR` to it). Change nothing else in this folder, and commit nothing.

## The task

Write `enc-py/`: three encoders in Python 3, standard library only, licensed MIT OR Apache-2.0,
with the licence texts as `enc-py/LICENSE-MIT` and `enc-py/LICENSE-APACHE` (the texts are the
same as in `decoders/*/`, which you may copy):

- `enc-py/quicenc.py`, `enc-py/lzenc.py` and `enc-py/glzenc.py`, each implementing its contract
  under "The encoders".

They are to be naive and unoptimised. Clarity comes first: a reader should be able to check each
encoder against its specification section by section. Speed and compression ratio are not goals,
but every stream must be valid and must decode to its input. Use every means of coding a
specification offers, in a simple way, so that the encoders exercise the formats: an encoder
that never copies, for example, would pass the checks but test little. A plain search is enough.
Record what you leave out, and why.

Alongside the code:

- `enc-py/README.md`: how to use the encoders, as commands and as a library.
- `enc-py/PROVENANCE.md`: the files used, with their SHA-256; for each rule of the
  specifications that a stream must meet, where the encoder meets it; every implementation
  choice, numbered (IC1, IC2, …), with its reason; the order in which things were done; and
  anything that reached your context from outside this folder (for example an index of notes
  the app loaded at the start), which you must not use.
- `enc-py/tests/`: tests of your own, written from the specifications.
- `enc-py/logs/`: the output of the checks below, as run.
- `SPEC-QUESTIONS.md` (in this folder): the questions of rule 6, each with what was observed and
  what the encoder does meanwhile.

## The encoders

Each encoder is a command. It exits 0 when it has written its output, and otherwise exits with
another status, with a message on standard error. Paths may be relative to the current
directory.

**QUIC**

```
quicenc.py encode <type> <width> <height> <in.raw> <out.quic>
```

`<type>` is `gray`, `rgb16`, `rgb24`, `rgb32` or `rgba`. `<in.raw>` holds the image in the raw
layout QUIC spec §8.1 gives for that type.

**LZ**

```
lzenc.py encode <type> <width> <height> <top_down> <in.raw> <out.lz>
```

`<type>` is a number of LZ spec §2.2. `<top_down>` is 0 or 1, the value of the header's row-order
field. `<in.raw>` holds the rows in storage order, each row as many bytes as the stride LZ spec
§2.3 gives for that type and width. Palette types take no palette: the stream carries none.

**GLZ**

```
glzenc.py encode <window> <list> <out-dir>
```

`<list>` is a session: one image a line, in coding order, as `<encoder> <type> <width> <height>
<top_down> <raw-file>`. The fields are as for LZ, read against the GLZ specification: the type is
a number of GLZ spec §2.2, and each row of `<raw-file>` has the stride GLZ spec §2.3 gives.
`<encoder>` says which of the session's encoders codes the image, numbered from 0. The session's
encoders share one dictionary, as GLZ spec §6.2 describes and §8.1 tests. `<window>` is the
window in pixels, as GLZ spec §6.2 uses the term. The encoder writes the stream of the $k$-th
line (from 0) to `<out-dir>/<k>.glz`. The session's base id is 0: the checker decodes the
streams in the order of the list, as GLZ spec §8.4 describes, without `--base`.

## Contents

| Path | What |
|---|---|
| `SHA256SUMS` | SHA-256 of every file the specifications' side put here, and of the three specifications of rule 1. Check with `shasum -a 256 -c SHA256SUMS` (or `sha256sum -c SHA256SUMS`) from this folder. It does not cover `enc-py/`, `SPEC-QUESTIONS.md` or `work/`. |
| `../../spec/quic-decoder-spec.md` | QUIC, draft 0.14, 2026-12-11. Not in this folder (rule 1). SHA-256 `43837e9b62bd60959630970afe7959afaa77904c213d8174d27d8cafd82c177c`. |
| `../../spec/lz-decoder-spec.md` | LZ, draft 0.10, 2026-12-16. Not in this folder (rule 1). SHA-256 `d9031a7f5111a3a1d074fae21822fe5f17172e4644bcd7c330a91c667a052526`. |
| `../../spec/glz-decoder-spec.md` | GLZ, draft 0.7, 2026-12-16. Not in this folder (rule 1). SHA-256 `f7906fb335c7c28f0ecfc1afc3b9ed39f4ae85d15c3d9d3a140ea805b3d81082`. |
| `corpus/quic/` | The inputs of QUIC spec §8.1's 400 cases, `<name>.raw`, and `manifest.json` (SHA-256 `6b790bae…`), which gives each case's type and size and the SHA-256 of each output it must decode to. |
| `corpus/lz/` | The inputs of LZ spec §7.1's 364 cases, `<name>.raw`, with `<name>.pal` for palette types, and `manifest.json` (SHA-256 `6346b46e…`) with each case's header fields and outputs. |
| `corpus/glz/` | The inputs of GLZ spec §8.1's 207 sessions, one directory each, and `manifest.json` (SHA-256 `43283b5b…`) with each session's window and encoders, and each image's encoder, header fields, input and outputs. Some sessions use the inputs of another. |
| `bin/` | The reference drivers `quicref`, `lzref` and `glzref`, for macOS arm64 (`glzref` needs Homebrew's glib and pixman) and as `*-linux-x86_64` for smaug. |
| `decoders/` | The clean-room decoders quic-py, lz-py and glz-py, as written from these specifications' earlier drafts and checked against all three corpora: the files needed to run them. Run only. |
| `tools/enc_check.py` | The checker. SHA-256 `bb877f6a7bd36ac84aabc9de4bcb5574ed46e125373cd327350a01c6b6ec3e97`. Run only. |
| `enc-py/` | The encoders, written here by the implementer. |
| `SPEC-QUESTIONS.md` | Questions on the specifications, written by the implementer. |

The manifests are copies of the corpora's. They also describe the reference encoders' streams,
which are not in this package. Those streams are not a target: yours need not resemble them.

## The reference drivers' decoders

```
quicref decode <in.quic> <out.raw> [<as-type>]
lzref decode <in.lz> <out.raw> [<as-type> [<palette.bin>]]
glzref decode <out-dir> <stream>[:<palette>]...
```

- `quicref decode` writes the raw layout of QUIC spec §8.1 for `<as-type>` (a type name), or for
  the stream's own type. It exits 0 when it has decoded the stream; 1, 2 or 3 when it rejects
  it; 4 on a usage or I/O error.
- `lzref decode` takes the arguments of LZ spec §7.5, with `<as-type>` as a number. It exits 0
  when it has decoded the stream, 1 when it rejects it or refuses the request, 3 when an
  assertion fails, and 4 when a file cannot be read.
- `glzref decode` decodes the streams in the order given, as one session. For the $k$-th (from
  0) it prints `<k> ok …`, or `<k> critical <count> <first message>` if it logged warnings, and
  writes `<out-dir>/<k>.raw`: 4 bytes a pixel, RGBA for RGBA streams and RGB32 otherwise. A
  palette after a colon is given to the decoder with that stream. It does not decode XXXA or A8,
  and where palettes differ between images it differs from the specification (GLZ spec §7.3);
  the manifest says which images it is compared on.

## Checking the encoders

From this folder, with `TMPDIR` pointing at `work/`:

```bash
python3 -B -I tools/enc_check.py quic --encoder "python3 -B -I enc-py/quicenc.py"
```

```bash
python3 -B -I tools/enc_check.py lz --encoder "python3 -B -I enc-py/lzenc.py"
```

```bash
python3 -B -I tools/enc_check.py glz --encoder "python3 -B -I enc-py/glzenc.py"
```

For each case, the checker runs the encoder through its contract, decodes what it wrote with
the package's decoder of the format and with the reference driver, and compares each output
with the SHA-256 in the manifest. GLZ sessions are decoded in coding order, once for each output
type an image has. It prints `PASS` when every case was encoded and every output matches, and
`FAIL` otherwise, with a line for each failure:

- `encoder: exit <status> …`: the encoder failed, or wrote nothing.
- `decoder <output>: …` or `reference <output>: …`: that decoder rejected the stream, refused
  it, or decoded it to something other than the manifest's output.
- `warn … logged …` (GLZ): the reference logged a warning while decoding the stream; reported,
  but not a failure.

Options: `--cases REGEX` runs only the cases whose names match; `--jobs N` runs N cases at once
(default: all cores); `--timeout S` allows S seconds for one command (default 600); `--save DIR`
keeps each failing case's files; `--keep DIR` keeps every stream written; `--reference none`
skips the reference driver. `--encoder` takes the command without its `encode` argument; quote
paths that contain spaces inside it.

## Updates

**2026-12-15: GLZ copies only within the image.** For GLZ, this replaces the request in "The
task" to use every means of coding a specification offers. `glzenc.py` must not search earlier
images, and must write no copy from another image (GLZ §3.5): every match copies from the image
being coded ($D = 0$, GLZ §3.4), and every other unit goes in a literal run. Remove from `enc-py/`
the code that searches earlier images or writes references to them, tests that assemble such
streams included, so that enc-py holds no such code. Nothing else changes: every stream must
still be valid and decode to its input, and the checks are the same.

The reason is in GLZ spec Annex B. It lists two patents whose independent claims are directed to
a server that, for each segment of pixels, searches a dictionary of images already sent to the
client, and on a match sends a reference to the earlier image in place of the pixels. One of
them, US 9,369,721, is in force; Annex B gives its adjusted expiry as 2030-06-16. An encoder that
copies only within the image being coded makes no such search. This is an engineering choice to
stay clear of what those claims describe, not a legal opinion.

The head distance $h$ that `glzenc.py` writes (GLZ §4.4), and what it does with `<window>` and
`<encoder>`, are then the implementer's choices within the specification: record them. Where
this makes a question in `SPEC-QUESTIONS.md` moot for the encoder, say so there; do not delete
it. `enc-py/README.md` and `enc-py/PROVENANCE.md` must state the restriction and its reason.

**2026-12-16: LZ draft 0.10 and GLZ draft 0.7.** `spec/lz-decoder-spec.md` is now LZ draft 0.10,
and `spec/glz-decoder-spec.md` GLZ draft 0.7. QUIC is unchanged. The drafts they replace, LZ 0.9
and GLZ 0.6 (SHA-256 `cb91a47fdcd11888dde1a5502ff7ecc0d67a4f758ea6f151d55d1058086e206c` and
`f8f96202af868b2043df72ac48ce185cb17e313f99f86614ca9a4d2e315347b3`), are no longer in this
folder: the repository keeps them as its releases `lz-draft-0.9` and `glz-draft-0.6`. Both new
drafts are editorial: they change neither which streams are valid nor their output. They
answer the questions in `SPEC-QUESTIONS.md`: EQ1 in GLZ §6.2 and the note of §4.4, EQ2 in GLZ
§8.1, and EQ3 in LZ §7.1. They also record enc-py's results (LZ §7.4, GLZ §8.5), and GLZ Annex
B.2 the restriction of the update above. Each draft's "Changes from" paragraph says what
changed. Bring enc-py up to the new drafts: check each answer against what enc-py does, cite the
new drafts where enc-py relies on them, and record in `SPEC-QUESTIONS.md` how each question was
answered.

**2026-12-16, later: the specifications are read in the repository's `spec/`.** This folder no
longer holds copies of the specifications. The repository keeps one copy of each, its current
draft, in its top-level `spec/`, and every earlier draft as a release. Rule 1 now lets you open
those three files, and only them, as `../../spec/quic-decoder-spec.md`,
`../../spec/lz-decoder-spec.md` and `../../spec/glz-decoder-spec.md`; rule 3 and "Contents" say
the same. `SHA256SUMS` names them by those paths, so `shasum -a 256 -c SHA256SUMS` from this
folder still checks them. The drafts are the ones of the update above, with one change to GLZ
draft 0.7, made before it was published: Annex B.1 cites LZ draft 0.6 by its release
`lz-draft-0.6`, not by a copy in another package, and the draft's "Changes from draft 0.6" says
so. That changes no rule. Its SHA-256 is now `f7906fb335c7c28f…` ("Contents"), where
you read `426797f9…`. QUIC 0.14 and LZ 0.10 are unchanged. Update the paths and hashes enc-py
cites. The checks and tests read no specification, so a copy of this folder elsewhere, such as
the one on the Linux VM, needs none: check it there with `sha256sum -c --ignore-missing`, or
leave the three lines out of the check.
