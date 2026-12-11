# SPICE LZ: analysis notes

Reference side. These notes were made while reading spice-common's LGPL source. They are not for
a clean-room implementer.

Status, 2026-12-09:

| Milestone | Status |
|---|---|
| L1. Read the source, build a reference driver, record the format and its quirks | Done (this file, `harness/lz/`) |
| L2. Corpus: images of every type and size class, reference streams and decoded outputs | Done: `corpus/lz/`, 364 cases, 649 outputs |
| L3. Specification draft, `spec/lz-decoder-spec.md` | Done: draft 0.9 (zero sizes and short palette strides rejected; §5 client rules normative; the size limit is optional, §2.5, with the limits of spice-common, its client and spice-html5; §7.4 records the independent decoder) |
| L4. Spec-side decoder in `tools/`, checked against the corpus | Done: `tools/lz_decode.py`, 649/649 |
| L5. Robustness: malformed streams, compared with the reference | Done on smaug: 151 013 probes and 200 000 fuzzed streams, no mismatch; the two spec decoders agree on every rejection code (`lz_fuzz.py codes`); K3 and K4 found by reading the source (findings 13–15) |
| L6. Clean-room decoder, written from the specification only | Done: `cleanroom/lz/lz-py/`, written from draft 0.7: 649/649, probes and fuzz on smaug with no mismatch, and the same codes and offsets as the spec-side decoder on all 350 977 streams compared; its questions answered in draft 0.8 |

## 1. Sources

spice-common commit `242a9d5148380758d613139873ab69d8a238166e`, the same revision as QUIC. Copies
are in `harness/spice-common/common/`, LGPL-2.1-or-later.

| File | Lines | Git blob | SHA-256 |
|---|---|---|---|
| `common/lz.c` | 760 | `5d4fbd917b7602563ae5de064915d8a10516af25` | `81f4d8499b043f007c7a547eedb730eaf0e0a6beab5eace2bb258e1b39b6a39f` |
| `common/lz.h` | 82 | `388eda05f9735d111bf47b23c235e9acb7722c07` | `456c8bd4b24a7d7893556d446cd51bacfabf20c61919f5d9ea96406017d17ce4` |
| `common/lz_common.h` | 72 | `9b3905f109e579be57065442acc6ca12b421c9ad` | `5c73056e76de152c37a1717382d923450bed1f93cbab94bf9616be42d127b3ee` |
| `common/lz_config.h` | 39 | `b44fede8d49a4ba28739a4e95779315c7be8ff4e` | `742a5556575704d591818da24409e180f061c55392435779677f2a0792f0c223` |
| `common/lz_compress_tmpl.c` | 505 | `961976f36e1ac7eb490169d0aebf4a1988b59714` | `2d95f31ca34cddab6af90d9b99a73f808c6b82787eddc2c1b3bc44e759d58958` |
| `common/lz_decompress_tmpl.c` | 331 | `902039635a9950a7c7096008e0e7b2aa495b9c0a` | `06cdf3cdd53717d641408b8d2936910eed88e44aba260c861147ef52f12e7b3e` |

Also read, not copied: `common/canvas_base.c` (`canvas_get_lz`, the client's use of the decoder)
and `common/draw.h` (`SpicePalette`).

**Provenance.** `lz.c` and both templates are copyright Red Hat (2009), LGPL-2.1-or-later, and
"incorporate work" by Ariya Hidayat (2005–2007) under the MIT licence. `lz.h` says the codec is
"based on fastlz", and the match encoder says "like fastlz level 2". Compared on 2026-12-09 with FastLZ
at commit `b1342dabcf5257ab303743c9332fe75e9147a011` (`fastlz.c`, SHA-256 `44065d56…`): the
payload is FastLZ's level 2 block format with four changes, recorded in spec Annex A.

## 2. The format, as read

A stream is a 28-byte header and then one LZ77 payload, or two for RGBA.

**Header.** Seven 32-bit words, **big-endian** (QUIC's are little-endian): magic `0x20205A4C`
(the bytes `20 20 5A 4C`; the source's comment calls it "LZ  ", which is its little-endian
reading), version `0x00010001`, type, width, height, stride, top_down.

**Types** (`LzImageType`): 1 PLT1_LE, 2 PLT1_BE, 3 PLT4_LE, 4 PLT4_BE, 5 PLT8, 6 RGB16, 7 RGB24,
8 RGB32, 9 RGBA, 10 XXXA, 11 A8. 0 is invalid.

**Units.** The payload codes *units*: one byte for the palette types, A8 and the alpha plane;
two bytes for RGB16; three bytes (B, G, R) for RGB24 and RGB32. A palette unit is a byte of packed
indices, so it holds 8, 2 or 1 pixels. The payload codes exactly $H \cdot \mathit{stride}$ units
for palette types and $W \cdot H$ units for the others.

**Payload.** A sequence of items, each starting with a control byte $c$:

- $c < 32$: a literal run of $c + 1$ units, each coded as its bytes.
- $c \ge 32$: a match. Length field $\ell = c \gg 5$ (1…7); if $\ell = 7$, add following bytes
  while they are 255, and the first byte below 255. Then the low byte of the distance. Distance
  $d = ((c \mathbin{\&} 31) \ll 8) + b + 1$, except that $c \mathbin{\&} 31 = 31$ with $b = 255$
  means a far match: $d = 8192 + $ the next two bytes, big-endian. The match length is
  $\ell - 1 + k$ where $k$ is 3 for one-byte units, 2 for RGB16 and 1 for RGB24/32; it is
  copied unit by unit from $d$ units back, so it may overlap its own output (a run when $d = 1$).

The payload ends when exactly the expected number of units has been produced, and the stream must
end there too.

**RGBA** is an RGB32 payload followed directly by an alpha payload (one byte per pixel, the fourth
byte of each output pixel). **XXXA** is the alpha payload alone.

## 3. Findings

1. **Header byte order differs from QUIC.** LZ's words are big-endian; the magic is not "LZ  " in
   the stream.
2. **Length bias depends on the unit.** The minimum match is 1 unit for RGB24/32, 2 for RGB16 and
   3 for one-byte units, and a coded length of 1 means that minimum. So the same bytes copy a
   different number of units depending on the type.
3. **Far matches.** The near form can reach 8191 units; the escape (5 high bits all 1, low byte
   255) switches to $8192 + v$ with a 16-bit $v$. The encoder only produces far distances up to
   73 724 units back ($v \le 65532$); the decoder accepts $v$ up to 65535.
4. **RGB16 bit 15 is not preserved.** The encoder compares only the low 15 bits when it looks for
   matches, and a match copies whole 16-bit values. So a decoded pixel can take bit 15 from an
   earlier pixel. In a test image with bit 15 set on every third pixel, 168 of 256 decoded pixels
   differed from the input, all in bit 15 only. Harmless for x1r5g5b5, but the corpus must record
   decoded outputs, not inputs.
5. **RGB16 literal byte order relies on unspecified C behaviour.** The literal decoder computes
   `(decode(e) << 8) | decode(e)`; C does not fix which call runs first. GCC 13.3 (`-O0`, `-O2`)
   and clang 21 both read the high byte first, which matches the encoder. The RGB16→RGB32 path
   sequences the two reads explicitly.
6. **Output conversions.** RGB24 streams can be decoded as RGB32, and RGB16 and the palette types
   as RGB32 too (A8 as RGB32 puts the value in the fourth byte). Palette lookups for PLT8 and PLT4
   take the index modulo the palette size; PLT1 uses entries 0 and 1 directly. Converting a palette
   type needs at least 2 entries.
7. **Palette rows include padding pixels.** A PLT1/PLT4 stream decoded to RGB32 yields
   $\mathit{stride} \cdot 8$ or $\cdot 2$ pixels per row, not $W$; the caller drops the extra ones.
   The stride check only rejects a stride that is too *large*; a too-small stride is accepted
   (then the payload simply codes fewer units).
8. **Malformed streams abort the client.** Bad magic, version, type, sizes or a truncated payload
   are reported through the caller's error handler, which the SPICE client turns into a failed
   image. But a match that reaches before the start, a run past the end, and trailing bytes fail a
   `spice_assert`, which calls `spice_error` and so aborts the process.
9. **Zero-sized images.** With width 0 the decoder still reads a control byte, so a header-only
   stream is rejected as truncated and any payload fails an assertion.
10. **Header limits.** Width, height and stride are read as signed 32-bit values and rejected if
    negative; $\mathit{stride} \cdot H$ must not exceed $2^{30} - 1$; RGB types need
    $\mathit{stride} = W \cdot \text{bytes per unit}$ (4 for RGB32, RGBA and XXXA).
11. *Kept in private notes outside this repository:* a client-side issue found while reading.
    The spec covers it only through its general requirements (§5.2).
12. *Kept in the same private notes:* another client-side issue (§5.2, §6).
13. **Match length wraps 32 bits (spec K3).** The decoder keeps the length in a `uint32_t`
    (`lz_decompress_tmpl.c`, `len += code`). About 16.8 million extension bytes of 255 wrap it,
    and the reference then decodes the match with the wrapped length. Checked on smaug: A8
    $9 \times 1$, literal `0x41`, then `E0`, 16 843 009 × `FF`, `00`, `00` (16 843 042 bytes) is
    accepted as 9 bytes of `0x41`. No memory error: the wrapped length is still bounds-checked.
    In the spec as K3, and in the probes.
14. *Kept in the same private notes:* one of the issues behind spec K4, which the spec names
    only generically.
15. *Kept in the same private notes:* another issue behind spec K4.

Malformed-stream probes with `build/lzref` (prototype, 2026-12-09):

| Stream | Reference |
|---|---|
| Valid A8 $4 \times 1$; a run of 3 at distance 1 | Accepted |
| One trailing byte | Assertion (exit 3) |
| Truncated by one byte; header only with width 0 | Rejected (exit 1) |
| Width 0 with a payload; literal run past the end; match before the start; far match before the start | Assertion (exit 3) |
| Bad magic, bad version, type 12, RGB stride mismatch, negative width, image too large | Rejected (exit 1) |
| PLT8 with stride 2 for width 4 | Accepted |
| PLT8 as RGB32 without a palette | Rejected (exit 1) |

## 4. Reference driver

`harness/lz/lzref.c`, built by `harness/lz/build.sh` (or `make lzref`) into `build/lzref`:

- `lzref encode <type> <width> <height> <top_down> <in.raw> <out.lz>`
- `lzref decode <in.lz> <out.raw> [<as-type> [<palette.bin>]]`
- `lzref info <in.lz>`

Exit 0 success, 1 rejected through the error handler, 3 assertion failure, 4 usage or I/O error.
`palette.bin` holds little-endian 32-bit entries. It uses a stub `draw.h` with only `SpicePalette`.
