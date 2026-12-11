# lz-py

A decoder for SPICE LZ image streams in Python 3, standard library only. It was written in a clean
room from *SPICE LZ image streams: decoder specification*, draft 0.7
(`../spec/lz-decoder-spec-draft-0.7.md`, SHA-256
`2c1664e51d025fcc51843539586d5ce9b884a1ae0cb21ff317dfd8d12c23d877`), and from nothing else. It was
then checked against draft 0.8 (`../spec/lz-decoder-spec.md`, SHA-256
`814f6f281d67612cc4925b5577cc6c638b448c89f65645d90e8f8c2b7cc6f318`), which needed no change.
`PROVENANCE.md` says what was used, how each requirement of the specification is implemented,
and which choices were made where the specification leaves room.

It is deliberately naive. Each function follows one section of the specification step by step,
and the comments name the section and rule, so the code can be checked against the text. It
keeps the decoded units in a Python list and copies matches one unit at a time. On the corpus,
with Python 3.14 on the Mac it was written on, payloads decode at 6 to 25 million units a second,
before the output conversion. Use it as a reference, not on a hot path.

Licence: MIT OR Apache-2.0, at your option (`LICENSE-MIT`, `LICENSE-APACHE`).

## Command

```
python3 lzdec.py decode <in.lz> <out.raw> [<as-type> [<palette.bin>]]
```

This is the command-line contract of spec §7.5:

- `<as-type>` is the output type: a number of spec §2.2 (`1` to `11`) or its name (`PLT1_LE`,
  `PLT1_BE`, `PLT4_LE`, `PLT4_BE`, `PLT8`, `RGB16`, `RGB24`, `RGB32`, `RGBA`, `XXXA`, `A8`, case as
  written). Omitted, it is the stream's own type.
- `<palette.bin>` is the palette: 32-bit little-endian entries. It is needed for RGB32 output from
  a palette type, with at least 2 entries.
- `<out.raw>` receives the output of spec §4.3, rows in storage order (§4.2). RGB16 output is
  little-endian 16-bit values. XXXA output is 4-byte pixels whose first three bytes are 0.
  Nothing is written unless the stream is decoded.

| Exit | Meaning | Standard error |
|---|---|---|
| 0 | Decoded | nothing |
| 1 | Stream rejected (§6.1), or refused under the size limit (§2.5) | `reject <code> <offset>`, codes and offsets of §6.4 |
| 2 | Error in the request (§4.4): output type not offered, palette missing, too small, or not a multiple of 4 bytes | a message |
| 4 | Usage or I/O error | a message |
| 70 | Internal error: a bug in lz-py (not part of §7.5) | a message |

Examples, from `cleanroom-lz/`:

```bash
python3 -B -I lz-py/lzdec.py decode corpus/rgb24_few_17x13.lz /tmp/out.raw
```

```bash
python3 -B -I lz-py/lzdec.py decode corpus/plt8_few_15x3.lz /tmp/out.raw RGB32 corpus/plt8_few_15x3.pal
```

## Library

`lzdec.py` is a single module. Put its folder on `sys.path` and import it:

```python
import lzdec

with open("image.lz", "rb") as f:
    stream = f.read()

try:
    image = lzdec.decode(stream, out_type="RGB32", palette=palette_bytes)
except lzdec.LzReject as e:          # the stream is invalid (§6.1)
    print("rejected:", e.code, e.offset)
except lzdec.LzSizeRefusal as e:     # over the size limit (§2.5), code "size", offset 20
    print("too large:", e.size, ">", e.limit)
except lzdec.LzRequestError as e:    # an error in the request (§4.4)
    print("bad request:", e)
else:
    image.data       # bytes: the output of §4.3, rows in storage order (§4.2)
    image.top_down   # the header's top_down word; 0 means the first row is the bottom row
    image.width, image.height, image.stride, image.type, image.out_type
```

`decode(data, out_type=None, palette=None, max_size=SPICE_SIZE_LIMIT, into=None)`:

- `out_type`: a number of §2.2, its name, or `None` for the stream's own type.
- `palette`: bytes of 32-bit little-endian entries, or a sequence of integers. Used only for RGB32
  output from a palette type.
- `max_size`: the limit on $S \cdot H$ (§2.5). The default is SPICE's, $2^{30} - 1$, which refuses
  nothing a SPICE server sends. Pass a smaller value to lower it, or `None` for no limit.
- `into`: only for an XXXA stream decoded as XXXA. An existing `bytearray` of $4 \cdot W \cdot H$
  bytes. The fourth byte of each pixel receives the alpha, and the other bytes are left as they
  are (§4.3). It is written only once the whole stream has been decoded, so a rejected stream
  leaves it unchanged.

All three errors derive from `lzdec.LzError`. None of them writes output. `lzdec.read_header(data)`
reads and validates only the header (§2.1, §2.3) and returns a `Header`.

The output keeps the rows in the order they are stored. A caller that wants the top row first
reverses the rows when `top_down` is 0 (§4.2). For palette types each row holds
$S \cdot p$ pixels, of which the first $W$ are the image's (§4.2). A SPICE client must also apply
the rules of spec §5.2, such as checking the stream's size against the image descriptor. Those
are the caller's job, not this module's.

## Tests

From `cleanroom-lz/`:

```bash
python3 -B -m unittest discover -s lz-py/tests -v
```

`tests/test_lzdec.py` checks each rule of the specification on streams written item by item
(`tests/lzbuild.py`): the header rules and their order, literal runs, near and far matches,
the length extension, every rejection code and offset of §6.4, RGBA's two payloads, every output
conversion, the request errors and the command line. If `../corpus/` is present, it also decodes
every case of the corpus to every output in its manifest and compares the SHA-256.

The checks of the clean-room package (`tools/lz_fuzz.py`, spec §7.1 and §7.3) were run as the
package README says. Their output is in `logs/`.
