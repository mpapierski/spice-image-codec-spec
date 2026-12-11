# Clean-room package: SPICE GLZ decoder

This folder holds everything the implementer of the MIT/Apache GLZ decoder may use. The decoder
must be derived from the specification, and every decision in it must be traceable to the
specification or to a recorded choice of the implementer. The implementer has never read the
LGPL implementation of GLZ or LZ, and must not read it while this work goes on.

## Updates

- **2026-12-10, later.** The specification was updated from draft 0.3 to draft 0.4, which answers
  SQ9 (§8.4) as glz-py had chosen, and records glz-py brought up to draft 0.3 (§8.5). No change to
  which streams are accepted or to their output. Draft 0.3 is kept as
  `spec/glz-decoder-spec-draft-0.3.md`.
- **2026-12-10.** The specification was updated from draft 0.2 to draft 0.3, which answers the
  eight questions of `SPEC-QUESTIONS.md` (§4.2, §4.4, §4.5, §4.6, §8.4) and records glz-py's
  results (§8.5). One rule is new: pending streams resume from one queue, in arrival order
  (§4.5). Draft 0.2, the text glz-py was written from, is kept as
  `spec/glz-decoder-spec-draft-0.2.md`. The LZ specification it cites is now draft 0.6, which
  differs from draft 0.5 only in informative text (LZ §6.3) and its version lines; draft 0.5 is
  no longer in the package. The corpus, the binaries and the checker are unchanged.

## Rules

1. **Stay inside this folder.** Read, search and run only what is in `cleanroom-glz/`. The folder
   above it holds analysis notes, spec-side decoders and reference-side sources written by people
   who read the LGPL implementation. They are off limits, including their names and listings. In
   particular, never read these, in the folder above: `harness/`, `private/`, `build/`, `research/`, `tools/`, `corpus/`,
   `corpus-lz/`, `corpus-glz/`, `spec/`, `spice-glz-notes.md`, `spice-lz-notes.md`,
   `spice-quic-notes.md`, or the other clean-room packages `cleanroom/` and `cleanroom-lz/`. The
   specifications and corpus you need are copied here.
2. **No other GLZ or LZ implementation.** Do not look for, open or search the web for the source
   code of the SPICE server's GLZ encoder (`glz-encoder*.c`, `glz-encode*.tmpl.c`), spice-gtk's
   decoder (`decode-glz.c`, `decode-glz-tmpl.c`), spice-common's LZ codec (`lz.c`,
   `lz_compress_tmpl.c`, `lz_decompress_tmpl.c`, `lz_common.h`, `lz_config.h`), FastLZ
   (`fastlz.c`), spice-html5, or any port of them to another language.
3. **The specification is the source.** `spec/glz-decoder-spec.md` (draft 0.4) is normative where
   it says so. It cites the LZ specification as [LZ-SPEC]: that is `spec/lz-decoder-spec.md`
   (draft 0.6), here for that reason. Annex B of the GLZ specification lists the LGPL sources it
   was checked against, by name and hash; read only what the specification says about them.
4. **The binaries are black boxes.** `bin/glzref` and `bin/glzref-linux-x86_64` are built from
   the LGPL reference implementation (the SPICE server and spice-gtk revisions of the GLZ
   specification's Annex B.1). Run them; never disassemble them, trace into them or inspect their
   memory.
5. **Run the tools; do not read their source.** `tools/glz_fuzz.py` is a checker written by the
   specification's side. It contains no decoder (it runs the decoder under test as a command),
   but it is for running only.
6. **Gaps go to the specification.** If the specification is ambiguous, silent or appears wrong,
   do not fill the gap from outside sources. Record it in `SPEC-QUESTIONS.md`, together with
   anything you observed by running the black boxes, and record what the code does meanwhile as an
   implementation choice.
7. **Long runs go to the big machine.** `probes` and `fuzz` run on the Linux x86_64 VM (`ssh
   smaug`, 32 cores) with `bin/glzref-linux-x86_64`, never on a laptop. Copy this folder there
   into a directory of its own (for example `~/glz-cleanroom`) and work only inside it: other
   directories on smaug belong to the specification's side and are off limits, as in rule 1.
   `check` is short and may run anywhere.

## The task

Write `glz-py/`: a GLZ decoder in Python 3, standard library only, licensed MIT OR Apache-2.0,
with the licence texts as `glz-py/LICENSE-MIT` and `glz-py/LICENSE-APACHE`. It decodes sessions as the specification describes and implements
the command-line contract of spec §8.4, so that `tools/glz_fuzz.py` can run it. Alongside the
code:

- `glz-py/README.md`: how to use it, as a command and as a library.
- `glz-py/PROVENANCE.md`: the files used, with their SHA-256; where each rule of the
  specification is implemented; every implementation choice, numbered (IC1, IC2, …), with its
  reason; and the order in which things were done.
- `glz-py/tests/`: tests of your own, written from the specification.
- `glz-py/logs/`: the output of `check`, `probes` and `fuzz` (below), as run.
- `SPEC-QUESTIONS.md` (in this folder): the questions of rule 6, each with what was observed and
  what `glz-py` does meanwhile.

Clarity comes before speed: a reader should be able to check the code against the specification
section by section.

## Contents

| Path | What |
|---|---|
| `SHA256SUMS` | SHA-256 of every file the specification's side put here: `spec/`, `corpus/`, `bin/`, `tools/` and this README. Check with `shasum -a 256 -c SHA256SUMS` (or `sha256sum -c SHA256SUMS`) from this folder. It does not cover `glz-py/` or `SPEC-QUESTIONS.md`, which the implementer writes. |
| `spec/glz-decoder-spec.md` | The specification, draft 0.4, 2026-12-10. SHA-256 `94921f14a6e2ab63eeeebb20a2a85947a4d0485843a172217fb0609f2b0dbd4a`. |
| `spec/glz-decoder-spec-draft-0.3.md` | Draft 0.3, 2026-12-10, the text glz-py was brought up to. SHA-256 `0c772b726176386808755a1fc8e74631ce33835547f609e4b5488c6c24533d46`. |
| `spec/glz-decoder-spec-draft-0.2.md` | Draft 0.2, 2026-12-09, the text glz-py was written from. Kept so the drafts can be compared. SHA-256 `d0ac767f426d3914ed100f72fe94c3bc6c23d2a1a2065541ea47b3534f6db44f`. |
| `spec/lz-decoder-spec.md` | The LZ specification, draft 0.6, cited by the GLZ specification as [LZ-SPEC]. SHA-256 `2acc87281c05560475ac8705c55b136647ed14eeb2e9ecfa2d2483f1026c63fc`. |
| `corpus/` | 207 cases (spec §8.1), one directory each: `<k>.glz` (the stream of image $k$), `<k>.raw` (the encoder's input), `<k>.pal` for palette images (little-endian 32-bit entries); and `manifest.json`, which gives for each case the arrival order and for each image its header fields and the SHA-256 of each of its outputs: 754 images, 1 038 outputs. `manifest.json` SHA-256 `43283b5b8823e0f0091ff58753622e0e6b986dde1ae2e107f0f56053f6548f0e`. |
| `bin/glzref` | Reference driver, macOS arm64 (needs Homebrew's glib and pixman), stripped. See below. SHA-256 `ed3783e5bb2fd5732f490c78ee792e9115dafa3b38ee4986a3af0fe6b60316a9`. |
| `bin/glzref-linux-x86_64` | The same program built for Linux x86_64 on Ubuntu 24.04 with GCC 13.3 (smaug), from the same revisions, stripped. SHA-256 `5cddc0d0169612a8869b81bad5f0f8c59eb05f964e36558111f66561c47989ed`. |
| `tools/glz_fuzz.py` | The checks of spec §8.1 and §8.3, adapted from the project's `tools/glz_fuzz.py` to run a decoder given by `--decoder "<cmd>"` instead of the specification side's own decoder, and to check the corpus. SHA-256 `55d9088e4bdc48a508ae66be495759846f4c845dbf1a5bda7d8ba92dfac44848`. Run only. |
| `glz-py/` | The decoder, written here by the implementer. |
| `SPEC-QUESTIONS.md` | Questions on the specification, written by the implementer. |

## The reference driver

```
glzref decode <out-dir> <stream>[:<palette>]...
```

Decodes the streams in the order given, as one session, and for the $k$-th (from 0) prints one
line and writes `<out-dir>/<k>.raw`:

- `<k> ok <id> <type> <width> <height> <top_down> <stride>`: decoded with no warning.
- `<k> critical <count> <first message>`: the decoder logged `<count>` GLib warnings or criticals
  (spec §7.2) while decoding it. It may still have written an output.

The output is the decoded image, always 4 bytes a pixel (RGBA for RGBA streams, RGB32 otherwise,
spec §5.2), rows in the order the stream codes them, `|stride|` bytes a row. Outputs over
$2^{28}$ bytes are not written. A palette file after a colon is given to the decoder with that
stream; without one it gets none. A copy from an image the driver has not been given does not
wait (spec §8.4). Exit status: 0 when every stream was processed, whatever they did; 4 for a
usage or I/O error. A crash ends the process with its signal.

```
glzref encode <window-pixels> <max-encoders> <list> <out-dir>
```

Encodes a sequence of images through one shared dictionary, with up to `<max-encoders>`
encoders. `<list>` has one image a line: `<encoder> <type> <width> <height> <top_down>
<segment-rows> <raw-file>`. `<type>` is a number of spec §2.2. `<raw-file>` holds the rows in
storage order, as many bytes a row as the stride of spec §2.3 for that type. Each image is given
to the encoder in pieces of `<segment-rows>` rows (0: all at once). It writes `<out-dir>/<k>.glz`
for the $k$-th line and prints `<k> <id> <bytes>`. Exit status: 0 done, 1 encoder error, 4 usage
or I/O error.

## Checking a decoder

`tools/glz_fuzz.py` runs the decoder under test as `<cmd> decode <list> <out-dir>`, the contract
of spec §8.4, from a temporary directory; the list names the streams relative to it. An
argument of `<cmd>` that names an existing file is made absolute first, so a relative path to
your script works. Quote paths that contain spaces inside `<cmd>`.

The corpus (spec §8.1), every output and every image's id, a minute or two:

```bash
python3 -B -I tools/glz_fuzz.py check corpus --decoder "python3 -B -I glz-py/<your-script>.py"
```

The probes and the fuzz run of spec §8.3, on smaug, from the package's directory there, with
`TMPDIR` pointing at a scratch directory inside it. They take hours with a decoder in Python;
run them in the background (`nohup`, or `tmux`) and keep their output:

```bash
python3 -B -I tools/glz_fuzz.py probes bin/glzref-linux-x86_64 corpus --decoder "<cmd>" --save fuzz-out
```

```bash
python3 -B -I tools/glz_fuzz.py fuzz bin/glzref-linux-x86_64 corpus 200000 --seed 1 --decoder "<cmd>" --save fuzz-out
```

Each prints a summary and `PASS` when there is no mismatch and no failure, or `FAIL`:

- **Mismatch:** your decoder accepted the last stream of a test and the reference decoded it to
  a different output, or gave none.
- **Failure:** your decoder broke the contract: no status line for a stream, two for one, an
  `error` line, an exit status other than 0, or no exit within 120 s.
- **Not failures:** `ref-timeout`, a stream your decoder accepted that the reference did not
  finish within 5 s (spec §7.2 says it does not finish some valid sessions); `not-compared`, an
  accepted stream whose type the reference cannot be compared on; and every stream your decoder
  rejects, which is counted by reason code with what the reference did.

With `--save DIR`, each mismatching or failing test is written to `DIR/<label>/`: its streams
`<k>.glz` in the order given, the list your decoder was given, and `result.json`.
