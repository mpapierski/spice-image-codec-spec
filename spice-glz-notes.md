# SPICE GLZ: analysis notes

Reference side. These notes were made while reading the LGPL source of the SPICE server (the
encoder) and spice-gtk (the decoder). They are not for a clean-room implementer.

Status, 2026-12-09:

| Milestone | Status |
|---|---|
| G1. Read the source, build a reference driver, record the format and its quirks | Done: this file, `harness/glz/` (`glzref` and `glzref-asan` build on smaug and round-trip all four RGB types); decisions D1–D9 settled (§2.5) |
| G2. Corpus: image sequences with references between images, their streams and decoded outputs | Done: `corpus/glz/`, 207 cases, 754 images, 1 038 outputs, made by `harness/glz/gen_corpus.py` on smaug; the reference matches on all 633 images it was given (spec §8.1) |
| G3. Specification draft, `spec/glz-decoder-spec.md` | Draft 0.6 |
| G4. Spec-side decoder in `tools/`, checked against the corpus | Done: `tools/glz_decode.py`, all 1 038 outputs (spec §8.2) |
| G5. Robustness: malformed streams and sequences, compared with the reference | Done: `tools/glz_fuzz.py` on smaug, 107 222 probes and 200 000 fuzz tests, no mismatch; the reference did not finish some sessions the spec accepts and the SPICE server does not send (spec §7.2, §8.3) |
| G6. Clean-room decoder, written from the specification only | Done: glz-py (`cleanroom/glz/glz-py/`), written from draft 0.2 in a fresh session under the package's rules and brought up to draft 0.3; passes §8.1 and §8.3, agrees with `tools/glz_decode.py` on every test and on 200 000 reordered sessions; its 9 questions answered in drafts 0.3 and 0.4 (spec §8.5) |

## 1. Sources

GLZ ("global LZ") has no single home. The encoder is in the SPICE server, the decoder in
spice-gtk, and the constants and the client's image path in spice-common. Copies of the files the
driver builds from are in `harness/spice-server/server/`, `harness/spice-gtk/src/` and
`harness/spice-common/common/`, all LGPL-2.1-or-later, copyright Red Hat, Inc.

SPICE server (`https://gitlab.freedesktop.org/spice/spice.git`), commit
`3c863c1ebdedd02959e35d34312347d78276d0c5` (2026-11-27):

| File | Git blob | SHA-256 | Bytes |
|---|---|---|---|
| `server/glz-encoder.c` | `4309daea611c3ac420da6fb24468cd95abbddbbc` | `0a48e42f4ae3a2c5f7c44f9dbd03f0f3a99bdd3ac4909af74f6f19937d05a38f` | 9 225 |
| `server/glz-encoder.h` | `d7c2181c82e98bb17fe0aa87b6ad3e3c9b7748ec` | `b218bb0c0cb2b350fdffb44e57d97ec6fd85b2e56baad068ef514d5f0e85729e` | 3 331 |
| `server/glz-encoder-priv.h` | `7757f232ced237d9d9c7ef08b6452e1a6063acdb` | `f7825283ca5119e5bf0614af01ae3bae744070b7c2b73f78db6836d97e0db360` | 7 488 |
| `server/glz-encoder-dict.c` | `6a1da29298c6cf5a7c759b4e5fadfa2145d7e190` | `0e08410e819d49d028598ef4a5c8e41d30e8091a7bf10637118730c073f2c5b8` | 22 711 |
| `server/glz-encoder-dict.h` | `b5a76361b2e4422bb2d1fc3eecccac9189fac5b4` | `ad69006eb87b163dbe603b60b1cc1f9e9b5760e9f9acc822e477c49a51b4d4c1` | 2 871 |
| `server/glz-encode.tmpl.c` | `c33dd51bf75029d2812149fd665a3c2d96910bb2` | `dd869d9f60483312465046af4f4eb31e2c5648f0b88058ce78e481a81ab20e16` | 16 001 |
| `server/glz-encode-match.tmpl.c` | `0c0487d7f75cfc742ca06f8eebaaf4e484739678` | `c0104430fe3516307ff871beb8131260200c858c2dad051bce5b0c14c0209a3d` | 6 178 |
| `server/image-encoders.cpp` (read only) | `d1eb989f15a824bd0e2baeba21c4c449ad6ac434` | `20543e4b97f30cfed1bf56a40869415e13d8bc51d0169f6f21fa52262432c408` | 46 752 |
| `server/dcc.cpp` (read only) | `2aaca4d777fe68d960364f7d2be9d032c36751e3` | `94e0743d39873f5b6b2380168f1a7767910baaa204fa3e238d51be2c38e57c12` | 43 936 |

spice-gtk (`https://gitlab.freedesktop.org/spice/spice-gtk.git`), commit
`3d626aa11f47cc62740a83fc3310dbb88e296189` (2026-12-04):

| File | Git blob | SHA-256 | Bytes |
|---|---|---|---|
| `src/decode-glz.c` | `9aa038ba31d7faa4d257a1e09bd64e0566167620` | `17a62e69632ef2d91d337f93f8f1f70905491484680e6c990831dbdccc157d82` | 11 633 |
| `src/decode-glz-tmpl.c` | `76d832c5b34d32d8c03e8d1b071ece12c706129f` | `8e791bc340d838b0af7c8c687e23a9032bc5d8b23cd73facc7fd2ed82964becd` | 13 520 |
| `src/decode.h` (read only) | `634681da1939ecf5b461107d19be2593a444c478` | `6c246917fdcb17016636264bf3e879b01c616e790ec877789bc45031ee623d17` | 1 318 |
| `src/channel-display.c` (read only) | `beedb16d0d6b130a390313d21677c72dfdf4e880` | `cf4fcaf13c8a05610000b73f52b9e1ff04b0284da19e1298594f6eaf3de72b05` | 78 715 |
| `src/spice-session.c` (read only) | `9f58301a1e2689075edf52c92d7635ef1c7efa22` | `c50ba947ddafce18dd81d3cbce52c33a37c81c7a63c9e97192edada0a94c36d7` | 89 172 |

spice-common, commit `242a9d5148380758d613139873ab69d8a238166e`, as for QUIC and LZ. Added for
GLZ:

| File | Git blob | SHA-256 |
|---|---|---|
| `common/canvas_utils.c` | `ae53cf7eb1cdb3851ccb06bf4e896daef89b8bf7` | `4c5553cc4487e798953ec10761b1574e3d3bdceb2636cbf66b6a43ff12cdccfb` |
| `common/canvas_utils.h` | `c7e564f9d8f87c4abbe53c4e6cb9b3c22528ff41` | `e3c43b8d28de83774f74111281d55e28b9fa34119c7a4f0c412461c01d4c3c0a` |
| `common/pixman_utils.h` | `fd4ca6dd5763c1f2f982f8f0bc526fd2cfaa534f` | `a09b539bd395fbba07f95146b091c59e7e430f05a88a97181bffe2a3b0363633` |
| `common/draw.h` | `c852b06da280ddd918f65d998facf689ec71f6f0` | `7bb84e112a4ce59e982f0869653375a5886855983559591c1004ee8e8ee40a5b` |
| `common/mem.c` | `f9543b7ce143702841dc662778f3e62c645d8d60` | `387d97c32811355964370e2b374aaf1d885b566b0ae78c422e457e507c07068f` |
| `common/mem.h` | `274f424479cabcaa4eadc0039bac8113d51de647` | `98410ad146d7cf1452c4ade46f168e3cca6601852a854a6f7aa27d02d9bd8156` |

Also read: `common/lz_common.h` (pinned for LZ), and `common/canvas_base.c`
(`canvas_get_glz`, `canvas_get_zlib_glz_rgb`; blob `016b586d…`, pinned in the LZ spec).

**Provenance.** All GLZ files are copyright Red Hat (2009 and 2010), LGPL-2.1-or-later. Unlike
`common/lz.c`, none of them credits FastLZ or Ariya Hidayat, though the item coding (literal runs
under 32, a 3-bit length with 255-continued extension, a run test on the previous unit) is LZ's,
and so FastLZ's. To be settled before the spec's credits are written: whether GLZ is described as
derived from LZ (and so from FastLZ), which the structure shows, or only "related".

## 2. The format, as read

### 2.1 Stream

A GLZ stream codes one image. It is LZ (see `spice-lz-notes.md`) with three changes: a different
header, a different match coding, and matches that may copy from an earlier image.

Header, 33 bytes, big-endian:

| Offset | Size | Field | Notes |
|---|---|---|---|
| 0 | 4 | magic | `0x20205A4C`, LZ's |
| 4 | 4 | version | `0x00010001`, LZ's |
| 8 | 1 | type and row order | bits 0–3: the LZ image type; bits 4–7: top-down flag. The encoder writes 0 or 1 in bits 4–7; the decoder takes any non-zero value as top-down |
| 9 | 4 | width | |
| 13 | 4 | height | |
| 17 | 4 | stride | bytes a row, as in LZ |
| 21 | 8 | image id | |
| 29 | 4 | window head distance | see §2.3 |

The payload follows at byte 33: one item sequence coding $N$ units, $N = W \cdot H$ for RGB
types and $S \cdot H$ for palette types; for RGBA, a second sequence codes the $W \cdot H$ alpha
bytes. Units are LZ's, except that RGB24 and RGB32 both code 3 bytes (b, g, r) a unit, and an
RGB16 unit is big-endian (the encoder writes `pix >> 8` first) with bit 15 ignored by its match
test. The reference decoder is never given the stream's length, so nothing marks the end: the
item sequence stops when $N$ units are decoded.

### 2.2 Items

Control byte $c$:

- $c < 32$: a literal run of $c + 1$ units.
- $c \ge 32$: a match. $\ell = c \gg 5$ (1–7). If $\ell = 7$, bytes are added to $\ell$ until one
  is not 255 (that byte is added too). Then:
  - $F = (c \gg 4) \mathbin{\&} 1$, $o = c \mathbin{\&} 15$; the next byte $b_1$ gives $o \mathrel{+}= b_1 \ll 4$.
  - The next byte $b_2$, with $k = b_2 \gg 6$, the number of image-distance bytes that follow:
    - $F = 0$: $D = (b_2 \mathbin{\&} 63) + \sum_{i<k} x_i \ll (6 + 8i)$.
    - $F = 1$: $o \mathrel{+}= (b_2 \mathbin{\&} 31) \ll 12$; $D = \sum_{i<k} x_i \ll 8i$;
      then if bit 5 of $b_2$ is set, one more byte $y$: $o \mathrel{+}= y \ll 17$.
  - Length $L = \ell + \beta$, with $\beta = 2$ for palette types and the alpha pass, 1 for RGB16,
    0 for RGB24, RGB32 and RGBA's colour pass. (LZ has $L = \ell - 1 + k$; GLZ's field is one
    higher for the same length.)
  - $D = 0$: a match in the same image, $o + 1$ units back. $D > 0$: a copy of $L$ units from
    image $\mathit{id} - D$, starting at its unit $o$.
  - For PLT4 and PLT1, the decoder converts $o$ and $L$ from bytes to pixels (×2, ×8) and copies
    decoded pixels.

So $o < 2^{25}$ and $D < 2^{30}$ ($F = 0$) or $2^{24}$ ($F = 1$). The encoder writes the shortest
form (`glz-encode-match.tmpl.c`): $F = 0$ when $o < 2^{12}$, the very-long byte only when
$o \ge 2^{17}$, and the fewest image-distance bytes. The decoder accepts every form.

The walk of these rules (a first sketch, which became `tools/glz_decode.py`) consumes
every stream of the first round trip to its last byte.

### 2.3 Images, ids and the window

- **Ids.** The server's shared dictionary numbers images 0, 1, 2, … (`last_image_id++`), across
  all encoders that share it. One dictionary serves all display channels of a client with the
  same `glz_dictionary_id` (spice-gtk always sends 1), so ids interleave across channels. After
  migration the dictionary is recreated from `last_image_id`.
- **Window.** The client asks for a window in `SpiceMsgcDisplayInit.glz_dictionary_window_size`,
  in pixels (spice-gtk: 3 145 728 to 16 777 216, from 12–64 MiB). The server fails the init if
  it exceeds $2^{25}$ (`LZ_MAX_WINDOW_SIZE`), and does not GLZ-encode an image of that many pixels
  or more (`image_encoders_compress_glz`). Before encoding an image, the dictionary drops the
  oldest images until the window holds the new one; the encoder may then reference only images
  from the new head on, of the same type (`REF_SEG_IS_VALID`), and alive.
- **Window head distance** $h$: the new image's id minus the head image's id, or 0 if the window
  had to be emptied. So every cross-image match has $1 \le D \le h$. The head only moves forward
  (shown in the dictionary's `get_new_head`: a later head earlier than an earlier one would
  contradict the earlier one being the first that fits).
- **Decoder window** (spice-gtk). A hash table of decoded images by id. After each image it
  takes the latest image of the gap-free run of ids (`tail_gap - 1`) and frees every image with
  an id below that image's $\mathit{id} - h$. A match into an image not yet decoded waits for it
  (`g_coroutine_condition_wait`), since it may still arrive on another display channel.
- **Types across images.** The encoder matches only images of the same type. The decoder does not
  check: it copies whole decoded 32-bit pixels (or, in the alpha pass, their alpha byte) from
  whatever image the id names.

### 2.4 Transport

- `SPICE_IMAGE_TYPE_GLZ_RGB`: `SpiceLZRGBData`, a `data_size` and the stream.
- `SPICE_IMAGE_TYPE_ZLIB_GLZ_RGB`: `glz_data_size`, `data_size` and the stream deflated with zlib.
  The server wraps only streams of at least 100 bytes, and only when that makes them smaller.
- Neither carries a palette. The server GLZ-encodes only RGB formats
  (`spice_assert(bitmap_fmt_is_rgb(...))`), and the client passes a NULL palette, with a comment
  that palette images are not decoded globally because one byte string means different colours
  under different palettes.

### 2.5 Points for the specification, as settled for draft 0.1

- **D1. Types.** All eleven LZ types, as the editor asked (2026-12-09): GLZ covers what LZ covers.
  The palette types are coded by the encoder but never sent by the SPICE server; XXXA and A8 are
  neither encoded nor decoded by any implementation, and are defined by analogy with LZ.
- **D2. Matches across types.** Rejected: the named image must have the stream's type (RGB24 and
  RGB32 included). Palette images copy units, whatever their palettes.
- **D3. Row-order nibble** 2–15: rejected.
- **D4. Trailing bytes.** Rejected, as in LZ.
- **D5. References.** $1 \le D \le \min(h, \mathit{id} - b)$, image not released, settled, stored,
  same type, $o + L \le N$.
- **D6. Retention.** The reference's rule over the gap-free run of settled ids; a failed stream
  settles its id, so the run moves on.
- **D7. Waiting.** Pending copies wait, bounded; a decoder may also refuse to wait.
- **D8. RGB16 bit 15.** As LZ.
- **D9. Size.** Optional limits, as LZ; SPICE's observed limits are informative.

## 3. Findings

As for QUIC and LZ, the reference decoder does not check everything the format requires, and on
some malformed streams it misbehaves. Those findings are kept in private notes outside this
repository; the specification covers them only through its general requirements on what a
decoder must check.

## 4. Reference driver

`harness/glz/glzref.c` links the server's encoder and spice-gtk's decoder, with stand-ins in
`harness/glz/stub/` for the parts of both projects the codec does not need:

- the SPICE server's `red-common.h`; spice-gtk's `decode.h` (the decoder interface copied from
  spice-common's `canvas_base.h`), `spice-util.h` (debug output off), `spice-version.h`;
- `gio-coroutine.h`: `g_coroutine_condition_wait` checks the condition once instead of yielding,
  so a reference to a missing image fails at once through the decoder's own checks.

`harness/glz/build.sh [<build-dir>] [asan]` checks the pinned hashes and builds `glzref` or
`glzref-asan`. Built on smaug (gcc, glib 2.80, pixman 0.42.2, spice-protocol 0.14.3).

- `glzref encode <window-pixels> <max-encoders> <list> <outdir>`: encodes a sequence through one
  dictionary; each list line names the encoder, type, size, row order, segment rows and raw file.
- `glzref decode <outdir> <stream>[:<palette>]...`: decodes a sequence through one window, with
  a palette file for a stream if one is given after a colon; writes each decoded surface in
  stream row order and prints `ok` or the first `critical` the decoder logged.

First round trip (6 images: RGB32 top-down and bottom-up in 7-row segments, RGBA on a second
encoder, RGB24, RGB16 bottom-up, RGB32 again): every output equals the input converted as
expected, with and without ASan. The second image refers to the first ($D = 1$).
