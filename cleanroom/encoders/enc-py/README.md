# enc-py: naive encoders for SPICE's QUIC, LZ and GLZ image streams

Three encoders in Python 3, standard library only, written from the decoder specifications of
the QUIC (draft 0.14), LZ (draft 0.9) and GLZ (draft 0.6) image streams used by SPICE, and from
nothing else. Each writes, for every input, a stream its specification says is valid and that
decodes to that input.

They follow the current drafts: QUIC 0.14, LZ 0.10 and GLZ 0.7, in the repository's `spec/`,
which the package reaches as `../../spec/` (rule 1 of the package's `README.md`; its "Contents"
gives their SHA-256, and `PROVENANCE.md` those of the drafts enc-py was written from). LZ 0.10
and GLZ 0.7, of 2026-12-16, are editorial: they answer the implementer's questions
(`SPEC-QUESTIONS.md`) and record enc-py's results (LZ §7.4, GLZ §8.5). No rule changed, and every
section enc-py cites has the number it had in the drafts it was written from. None of the answers
changes what enc-py writes (`PROVENANCE.md`).

They are deliberately naive: each is one file that a reader can check against its specification
section by section, and every decision cites a section or a numbered implementation choice
(`PROVENANCE.md`). Speed and compression ratio are not goals.

Licence: MIT OR Apache-2.0 (`LICENSE-MIT`, `LICENSE-APACHE`).

**GLZ copies only within the image.** GLZ lets a match copy from an earlier image of the session
(GLZ spec §3.5). `glzenc.py` never does: it does not search earlier images, and every match it
writes copies from the image being coded (image distance $D = 0$, GLZ spec §3.4); every other unit
goes in a literal run. enc-py holds no code that searches earlier images or writes references to
them, tests included. The reason is in GLZ spec Annex B.2: it lists two patents whose independent
claims are directed to a server that, for each segment of pixels, searches a dictionary of images
already sent to the client and on a match sends a reference to the earlier image in place of the
pixels; one of them, US 9,369,721, is in force (adjusted expiry 2030-06-16, as Annex B gives it).
An encoder that copies only within the image being coded makes no such search. This is an
engineering choice to stay clear of what those claims describe, not a legal opinion. It follows
the package README's update of 2026-12-15 (`PROVENANCE.md`, IC22).

| File | Format | Specification |
|---|---|---|
| `quicenc.py` | QUIC: one image, entropy-coded with an adaptive model, runs | `../../spec/quic-decoder-spec.md` |
| `lzenc.py` | LZ: one image, literal runs and copies within it | `../../spec/lz-decoder-spec.md` |
| `glzenc.py` | GLZ: a session of images, each coded alone with literal runs and copies within it | `../../spec/glz-decoder-spec.md` |

## Commands

Each encoder exits with status 0 when it has written its output. Otherwise it writes a message on
standard error and exits with 1 (bad input, or a file that cannot be read or written) or 2 (wrong
arguments). Paths may be relative to the current directory.

**QUIC**

```
python3 quicenc.py encode <type> <width> <height> <in.raw> <out.quic>
```

`<type>` is `gray`, `rgb16`, `rgb24`, `rgb32` or `rgba`. `<in.raw>` holds the image in the raw
layout of QUIC spec §8.1: rows top first, tightly packed; GRAY as Y; RGB16 as little-endian 16-bit
x1r5g5b5 (bit 15 is ignored: QUIC does not carry it); RGB24 as B, G, R; RGB32 as B, G, R, X (X is
not carried); RGBA as B, G, R, A.

```bash
python3 quicenc.py encode rgb24 640 480 image.raw image.quic
```

**LZ**

```
python3 lzenc.py encode <type> <width> <height> <top_down> <in.raw> <out.lz>
```

`<type>` is a number of LZ spec §2.2 (1–5 palette types, 6 RGB16, 7 RGB24, 8 RGB32, 9 RGBA,
10 XXXA, 11 A8). `<top_down>` is 0 or 1, written as the header's row-order field. `<in.raw>`
holds the rows in storage order, each row of the stride of LZ spec §2.3 ($\lceil W/p \rceil$ for
palette types, $W$ times 2, 3, 4, 4, 4 or 1 bytes for the others). RGB16 pixels are little-endian
16-bit values, all 16 bits kept. A palette type's rows are the packed indices; the stream carries
no palette.

```bash
python3 lzenc.py encode 8 640 480 1 image.raw image.lz
```

**GLZ**

```
python3 glzenc.py encode <window> <list> <out-dir>
```

`<list>` is a session: one image a line, in coding order, as
`<encoder> <type> <width> <height> <top_down> <raw-file>`, with the fields of LZ read against GLZ
spec §2.2 and §2.3. Blank lines are skipped. The images get the ids 0, 1, 2, … in the order of the
list; the stream of the $k$-th line goes to `<out-dir>/<k>.glz` (the folder is made if needed). A
decoder decodes them as one session with base id 0. Each image is coded alone, with copies only
within it (above), so each header gives the head distance $h = 0$ (GLZ spec §2.1, §4.4): no image
needs an earlier one, and once every image up to id $m$ is settled, the release bound is $m$, so a
decoder may free every image below $m$ (GLZ spec §4.4). `<window>` (a whole number, 0 or more)
and `<encoder>` are checked and otherwise unused (`PROVENANCE.md`, IC24 and IC25).

```bash
cat > session.txt <<'EOF'
0 8 640 480 1 frame0.raw
0 8 640 480 1 frame1.raw
EOF
python3 glzenc.py encode 4194304 session.txt out/
```

## Libraries

Each file is also a module with no dependencies on the others. Put `enc-py/` on `sys.path`.

```python
import quicenc, lzenc, glzenc

stream = quicenc.encode("rgba", width, height, raw)            # bytes
stream = lzenc.encode(9, width, height, 1, raw)                # bytes
streams = glzenc.encode_session(4194304, [                     # one bytes object per image
    glzenc.Image(encoder=0, type_value=8, width=w, height=h, top_down=1, raw=raw0),
    glzenc.Image(encoder=0, type_value=8, width=w, height=h, top_down=1, raw=raw1),
])
```

Invalid input raises `EncodeError` of the module. `quicenc.QuicEncoder(...)` also gives the
counts of what a stream holds (`.stats`) and the payload's end $E$ (`.payload_end`), after
`.encode()`.

## What the streams use

Counted over the package's corpora by `tests/corpus_stats.py` (`logs/corpus-stats.log`):

- **QUIC** has one way to code each pixel, given the model; the encoder's only choice is the
  length of each run, and it takes the longest. Its streams hold plain and escape codewords, run
  codes of length 0 and longer, runs cut at step boundaries, and run blocks at run index 31.
- **LZ**: literal runs of 1 to 32 units, near and far matches (the far form up to its largest
  distance, 73 727, in the tests), the length extension, and matches that overlap their own
  output, in both payloads of RGBA.
- **GLZ**: literal runs and copies within the image, never from another image (above); both
  forms of §3.3 (F = 0 for offsets below $2^{12}$, F = 1 from $2^{12}$), the byte $y$ for offsets of
  $2^{17}$ and more, the length extension. Every match has image distance $D = 0$ and so no
  image-distance bytes. The encoder writes the shortest form of each match; the F = 1 form for an
  offset below $2^{12}$ is written only by the tests (`tests/test_glz.py`), still with $D = 0$, and
  decoded by the package's decoder. The tests' GLZ parser rejects any copy from another image.

## Tests

```bash
cd enc-py && python3 -B -m unittest discover -s tests -v
```

The tests are written from the specifications: the worked examples and tables of the QUIC
specification, the item formats of LZ and GLZ, round trips through test-only parsers of LZ and GLZ
(`tests/specparse.py`), and round trips through the package's decoders and the reference drivers'
`decode` command, both run as black boxes. Set `TMPDIR` to the package's `work/` folder; the tests
write their scratch files there.

`tests/corpus_stats.py` encodes the whole corpora and counts what the streams use. It is a long
run: run it on the big machine.

## Checks

The package's checker, run on its full corpora, from the package folder:

```bash
python3 -B -I tools/enc_check.py quic --encoder "python3 -B -I enc-py/quicenc.py"
```

```bash
python3 -B -I tools/enc_check.py lz --encoder "python3 -B -I enc-py/lzenc.py"
```

```bash
python3 -B -I tools/enc_check.py glz --encoder "python3 -B -I enc-py/glzenc.py"
```

The outputs, as run, are in `logs/`.
