# Provenance of lz-py

`lz-py` was written in a clean room, under the rules of the package README
(`cleanroom-lz/README.md`), from *SPICE LZ image streams: decoder specification*, draft 0.7. It
was then checked against draft 0.8, which needed no change to `lzdec.py` (section 7). The
implementer had never read spice-common's LZ code, FastLZ, spice-gtk, spice-html5 or any other LZ
or SPICE codec, and read none of them during this work. No web page was fetched or searched. No
file outside `cleanroom-lz/` was read, listed or searched, on this computer or on smaug. The
binaries were only run, and `tools/lz_fuzz.py` was only run, never opened.

Line numbers below are those of `lzdec.py` with SHA-256
`8b5adf9b7fc54850c2500cd49a8721e7a97365273bd8d52d4d9285dd8361fab0`, the version that the runs in
`logs/` tested.

## 1. Files used

| File | SHA-256 | Use |
|---|---|---|
| `README.md` (package), as first given | `86c81446aaccfd3ff910f444f3c536f5172749b3f0fb7077627ef45dff93f156` | Rules, task, command lines of the checks |
| `README.md` (package), for draft 0.8 | `baff6093af663354c5becf6ebb68b2a4cac813e0d29722ab8a23e9f4a14f01e5` | Read in full: the new Updates section, the draft number in rule 3 and the Contents table changed. The rules and the checks are otherwise as before |
| `SHA256SUMS`, as first given | `894e8dd03b4eb78ce41e04f1fd77235dd56ee2e6cf0f6c7763efbbd328e73914` | Checked with `shasum -a 256 -c` here and `sha256sum -c` on smaug: all 940 OK |
| `SHA256SUMS`, for draft 0.8 | `48791500607997710f9a8f3d0f549dec6a8ee7782eedd84169ac843362653bd9` | Checked with `shasum -a 256 -c` here: all 941 OK |
| `spec/lz-decoder-spec-draft-0.7.md` (until draft 0.8, `spec/lz-decoder-spec.md`) | `2c1664e51d025fcc51843539586d5ce9b884a1ae0cb21ff317dfd8d12c23d877` | Draft 0.7: the only source for the format while `lz-py` was written. Read in full |
| `spec/lz-decoder-spec.md`, draft 0.8 | `814f6f281d67612cc4925b5577cc6c638b448c89f65645d90e8f8c2b7cc6f318` | Read as `diff -u` against draft 0.7, whose other lines it keeps unchanged: status table, changelog, §4.4, §5.1, §7.4, §7.5. Its MUST/SHOULD/MAY lines listed again |
| `corpus/manifest.json` | `6346b46e40c0fc0742d950b66075df9b582ac426e42b907d617c9a4b067bffbe` | Its fields were summarised, and the corpus test reads it (`tests/test_lzdec.py`, `CorpusTests`) |
| `corpus/*.lz`, `corpus/*.pal` (364 and 206 files) | each in `SHA256SUMS` | Inputs of `check`, `probes`, `fuzz` and the corpus test. `corpus/*.raw` were used only by the checker |
| `corpus/plt8_few_15x3.lz` | `99f4fc953ddad0fb544b1033478248b72b32dcef588030c0f1a4809054577650` | Given to `bin/lzref` (Q1) |
| `corpus/plt8_few_15x3.pal` | `d6aacfaaeafff03c9b25bf4a0313d184e6cfff4efd2d11a607202985bd7206a1` | Given to `bin/lzref`, whole and cut to 8 and 9 bytes (Q1) |
| `corpus/a8_few_17x13.lz` | `f0a31351846bdc890c6f7ae1536ec9eb54246f7cb0b4cac046e7465d35471933` | Given to `bin/lzref` (Q1, Q3) |
| `corpus/{rgb16,rgb24,rgb32,rgba,xxxa}_few_17x13.lz` | `634366ec…c61e`, `01591eb4…5bb9`, `aabb13a8…b3f`, `960be2c0…147f`, `5813f076…e12d` (in `SHA256SUMS`) | Given to `bin/lzref` with every output type, to see which pairs it offers |
| `corpus/a8_flat_256x96_bu.lz` | `4ecb979351510847f87f70d6fa21d7cb04e0cdbd389e2b27ca1cac2597997321` | Timing in `README.md` |
| `bin/lzref` | `040ec615a89b66d0b17b14a2eb6a24cae52ce658e91ebe14916fecb4afb1d45e` | Run here only: `info` once, `decode` about 40 times on corpus streams with various `<as-type>` and palettes (Q1, Q3). Never disassembled or traced |
| `bin/lzref-linux-x86_64` | `b727d34e40a984cb233f43ac534a0c355c49c87c229464b2d0cd6029e875558e` | Run on smaug, only by `tools/lz_fuzz.py` (`probes`, `fuzz`) |
| `tools/lz_fuzz.py` | `e090ee149853ee3e3c5bb8b204e2d63e87939d7670bd1ccb21dd475639f68b65` | Run only: without arguments (usage), `check`, `probes`, `fuzz`. Never opened |
| Python standard library | Python 3.14.7 (macOS arm64), 3.12.3 (smaug, Linux x86_64) | `lzdec.py` uses `re` and `sys`. The tests also use `hashlib`, `json`, `os`, `subprocess`, `tempfile` and `unittest` |

`LICENSE-MIT` and `LICENSE-APACHE` are the standard licence texts, written from memory. No file
was copied for them. The SHA-256 of `LICENSE-APACHE`,
`cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30`, is the one widely published
for the Apache Software Foundation's `LICENSE-2.0.txt`.

## 2. Requirements of the specification

Every MUST, MUST NOT, SHOULD and MAY of the specification (found with
`grep -nE '\b(MUST|SHOULD|MAY)( NOT)?\b'`). "0.7" and "0.8" are its lines in draft 0.7
(`spec/lz-decoder-spec-draft-0.7.md`) and draft 0.8 (`spec/lz-decoder-spec.md`). Draft 0.8 adds
one MAY (§4.4, line 335) and changes no other requirement. "Tests" are in `tests/test_lzdec.py`.

| 0.7 | 0.8 | § | Requirement | Implemented at (`lzdec.py`) | Tests |
|---|---|---|---|---|---|
| 108 | 115 | 1.1 | MUST reach the results exact arithmetic gives | Python integers are unbounded. Products at 241 (`w * b`), 250 and 251 (`S·H`, `W·H`), 263 (`S·H`); the length sum at 423, `L` at 444, `n + L` at 449 | `test_rule8_exact_arithmetic`, `test_match_past_end` (a 20 000-byte length extension) |
| 110 | 117 | 1.1 | A value that would overflow MUST NOT wrap around | As above. No masking anywhere | as above |
| 158 | 165 | 2.3 | MUST reject the stream if a rule holds; the first in order is reported | `read_header`, 194–244, rules in order 197–242 | `HeaderTests` |
| 199 | 206 | 2.5 | MAY refuse an image larger than a documented limit | `SPICE_SIZE_LIMIT` 255, `check_size_limit` 258–265 (IC4). Documented in `README.md` | `SizeLimitTests` |
| 201 | 208 | 2.5 | SHOULD check the limit right after the header, before allocating output | `decode` 656–658: right after `read_header`, before anything else | `test_limit_after_header_rules` |
| 202 | 209 | 2.5 | SHOULD let its caller set a smaller limit | `decode(..., max_size=...)` 634, used at 658 | `test_caller_sets_smaller_limit`, `test_no_limit` |
| 226 | 233 | 3.2 | MUST reject if $n + m > N$ | 401–402, before the units are read | `test_literal_past_end`, `test_alpha_past_end` |
| 243 | 250 | 3.3 | MUST reject if $d > n$, or if $n + L > N$ | 447–450, in the order of §6.4 | `test_match_before_start`, `test_match_past_end` |
| 259 | 266 | 3.4 | MUST reject if any bytes remain after the last payload | `decode_units` 485–486 | `test_trailing`, `test_no_trailing_check_between_payloads` |
| 261 | 268 | 3.4 | A truncated stream MUST be rejected | 390–393 (control byte), 405–406 (literal), 419–420 (length extension), 427–428 (`b`), 434–435 (`h`, `l`) | `test_truncated`, `test_match_truncated`, `test_alpha_missing` |
| 294 | 301 | 4.2 | SHOULD return top_down with the output | `Image.top_down` 624; `decode` returns the `Image` 674 | `test_top_down_not_checked`, `test_storage_order_whatever_top_down` |
| 323 | 330 | 4.4 | SHOULD offer the pairs of §4.3 | `OFFERED` 273–285, `make_output` 526–605 | `RequestTests.test_every_pair`, `OutputTests`, `CorpusTests` |
| 326 | 333 | 4.4 | An error in the request MUST be reported without writing output | `check_request` 334–359 raises before any decoding. `main` writes `<out.raw>` only after `decode` returned, 733–735 | `test_request_errors` (no output file), `test_palette_file` |
| 327 | 334 | 4.4 | MAY report it before reading the payload | Done: `decode` 660, before `decode_units` 672 (IC3) | `test_request_reported_before_payload`, `test_header_reported_before_request` |
| — | 335 | 4.4 | When the stream is also over the size limit, MAY report either the refusal or the error in the request; neither writes output (new in draft 0.8) | `decode` checks the limit at 658 before the request at 660, so the size refusal is reported (IC3) | Not tested with both at once |
| 355, 357 | 368, 370 | 5.2.1 | A client MUST treat a rejected stream or refused request as a failed image, and MUST NOT end | Client rule. The module gives what the client needs: exceptions derived from `LzError` (116–143), no partial output. The command line never ends without a status of §7.5 (or 70, IC9) | `test_xxxa_into_left_as_it_was_on_failure` |
| 358 | 371 | 5.2.2 | For LZ_RGB and LZ_PLT, the stream's W and H MUST equal the descriptor's | Client rule, not the decoder's. `Image.width`, `.height`, `.type` (621–622, 619) let a caller check it | — |
| 360–363 | 373–376 | 5.2.3 | For JPEG_ALPHA: XXXA, W and H, top_down MUST agree; client MUST NOT draw without alpha | Client rule. `Image.type`, `.width`, `.height`, `.top_down` give what it checks. `into` (IC7) writes alpha only after the whole stream is decoded | `test_xxxa_into_left_as_it_was_on_failure` |
| 365 | 378 | 5.2.4 | A client MAY log the reason | Client rule. `LzReject.code`/`.offset`, and messages on standard error | — |
| 375 | 388 | 6.1 | MUST reject every stream that does not meet §2.3, §3 and §4.5 | `read_header` 194–244, `decode_payload` 377–456, `decode_units` 470–487 | all of `HeaderTests`, `PayloadTests`, `RgbaTests`; `logs/probes-smaug.log`, `logs/fuzz-smaug.log` |
| 376 | 389 | 6.1 | MUST NOT reject a valid stream except under a size limit | Only the conditions of §2.3, §3.2–§3.4 and §2.5 raise `LzReject`/`LzSizeRefusal` | `CorpusTests`; `logs/check-*.log` |
| 376 | 389 | 6.1 | MUST NOT write output outside the image | Output is built in a new `bytearray` (530), one entry per unit. `into` must be exactly $4 \cdot W \cdot H$ bytes (667) and is written at `4 * i + 3` for $i < N$ (583–584) | `test_xxxa_into_left_as_it_was_on_failure` |
| 415 | 428 | 6.4 | SHOULD report each rejection with a code and an offset | Every `raise LzReject(code, offset)`: 199–242, 393–450, 486. Size: `LzSizeRefusal` 129–138. Command line prints `reject <code> <offset>` at 727 | every `reject_of(...)` assertion in the tests |

## 3. Definitions, section by section

| § | Definition | Implemented at (`lzdec.py`) |
|---|---|---|
| 1.1 | $W, H, S, T$ | `Header` 176–191; read at 204–207 |
| 1.1 | $N$ | `unit_count` 247–251 |
| 1.1 | $\gg, \ll, \&, \|$, $\lfloor a/b \rfloor$, $\bmod$ on non-negative integers | Python `>>`, `<<`, `&`, `\|`, `//`, `%` on non-negative `int` |
| 1.2 | Word: 4 bytes, big-endian, unsigned | `read_word` 150–156 |
| 1.2 | Word read signed: subtract $2^{32}$ when $\ge 2^{31}$ | `as_signed` 159–164 |
| 2.1 | Header: 7 words, 28 bytes; magic, version, type, width, height, stride, top_down | `HEADER_SIZE`, `MAGIC`, `VERSION` 53–55; fields read at 202–208 (T, W, H, S signed; top_down unsigned) |
| 2.2 | Types 1–11 and names | constants 58–68, `TYPE_NAMES` 71–83 |
| 2.2 | Palette types and $p$ | `PIXELS_PER_BYTE` 87–93, `is_palette_type` 107–109 |
| 2.2 | Pixel bit order of each palette type | `palette_indices` 494–510 |
| 2.3 | Rules 1–8 and their order; $b$ of rule 8; $\lceil W/p \rceil$ | `read_header` 194–244; `BYTES_PER_PIXEL` 97–104; `ceil_div` 167–169 |
| 2.3 | top_down is not checked | 243–244 (no check) |
| 2.4 | $N = S \cdot H$ for palette types, $W \cdot H$ otherwise | `unit_count` 247–251 |
| 2.5 | Size limit, refusal not a rejection, code `size` | `SPICE_SIZE_LIMIT` 255, `check_size_limit` 258–265, `LzSizeRefusal` 129–138 (IC4, IC10) |
| 3.1 | Items, control byte $c$, list of units, $n$ | `decode_payload` 377–456: `units` 381, `n` 382, `c` 394 |
| 3.2 | Literal run, $c < 32$, $m = c + 1$ | 397–410 |
| 3.3 | Match, $c \ge 32$: $\ell = c \gg 5$ and its extension | 411–425 |
| 3.3 | Distance byte $b$, near $d = ((c \& 31) \ll 8) + b + 1$ | 427–430, 440–442 |
| 3.3 | Far match: $c \& 31 = 31$ and $b = 255$, then $h$, $l$, $d = 8192 + h \cdot 256 + l$ | 431–439 |
| 3.3 | $L = \ell - 1 + k$; $k$ = 3, 2, 1 by unit size | 444; `unit_shape` 459–467 |
| 3.3 | Copy: unit $i$ is unit $n - d + i$ of the list as it stands (overlap allowed) | 453–455 |
| 3.4 | Payload ends when $n = N$ | loop condition 387 |
| 3.4 | Bytes remaining after the last payload; truncated stream | 485–486; see section 2 |
| 4.1 | Units: 1 byte; RGB16 $v$ from bytes $v \gg 8$, $v \& 255$; three bytes B, G, R | `read_unit` 366–374, `unit_shape` 459–467 |
| 4.2 | Rows in storage order, whatever top_down | `make_output` 526–605 emits units in decoded order, never reorders; `Image` 608–631 |
| 4.2 | Palette rows hold $S \cdot p$ indices, all kept in converted output | 535–544 converts every unit's $p$ indices |
| 4.3 | Output of each pair | `make_output`: palette as itself 531–534; palette as RGB32 535–544; RGB16 545–549 and 550–556; RGB24 557–562; RGB24/RGB32 as RGB32 563–569; RGBA 570–577; XXXA 578–590; A8 591–594 and 595–601 |
| 4.3 | Palette entry $e$ as $e \& 255$, $(e \gg 8) \& 255$, $(e \gg 16) \& 255$, 0 | 539–544 |
| 4.3 | Palette $P \ge 2$; PLT1 uses entry $i$; PLT4/PLT8 use entry $i \bmod P$ | `palette_entry` 513–518; `check_request` 354–358 |
| 4.3 | $\mathrm{x}(c) = (c \ll 3) \mathbin{\|} (c \gg 2)$ | `x5` 521–523 |
| 4.3, 5.1 | XXXA into existing pixels / new buffer with 0s. Draft 0.8's §5.1 (lines 353–358) says what decoding into existing pixels is: the JPEG_ALPHA case, as XXXA output | 578–590; `decode` 661–670 (IC7) |
| 4.4 | Output types offered; error in the request | `OFFERED` 273–285, `check_request` 334–359, `LzRequestError` 141–143 |
| 4.5 | RGBA: colour payload (3-byte, $k = 1$), then alpha (1-byte, $k = 3$), separate distances | `decode_units` 476–482; `decode_payload` starts a new list for each payload (381) |
| 6.1 | Valid stream | `decode` 634–675 accepts exactly what passes §2.3, §3, §4.5 |
| 6.4 | Codes and offsets; `match-before-start` before `match-past-end` | see section 2, and 447–450 |
| 7.5 | Command line, `<as-type>` by number or name, palette file, `<out.raw>` format, exit statuses | `main` 701–739, `parse_as_type` 691–698, `output_type_number` 288–302, `palette_entries` 305–331, exit codes 684–688, `run` 742–748 |
| 7.5 (0.8) | A name as §2.2 writes it (line 548) | exact comparison in `output_type_number`, 297–301 (IC8) |
| 7.5 (0.8) | A palette length that is not a multiple of 4 is an error in the request whether or not the output type uses the palette (lines 554–555) | `palette_entries` 312–317, called by `check_request` at 347 for every request (IC6) |

## 4. Implementation choices

**IC1. Naive unit list.** Each payload keeps its units in a Python `list`, with 1-byte units and
RGB16 values as `int`s and 3-byte units as `(B, G, R)` tuples. Matches are copied one unit at a
time, `units[n - d + i]`, exactly as §3.3 words it. Literal units are read one at a time
(`read_unit`). *Reason:* the package README asks for code that follows the text step by step,
with no speed-ups the specification does not give.

**IC2. No output unless decoded.** The output is built only after the last payload and the
trailing check (§3.4) have passed. The command line opens `<out.raw>` only after `decode`
returns, so a rejection, a refusal or an error in the request leaves no file, and leaves an
existing file as it was. *Reason:* §4.4 "without writing output", §2.5 "writes no output", §5.2
rule 4.

**IC3. Order of checks.** In this order: the header (§2.3, in its own order), then the size
limit (§2.5), then the request (§4.4), then the payloads (§3, §4.5) and the trailing check (§3.4).
Within the request: the output type's spelling, then the palette's length (multiple of 4), then
whether the pair is offered, then the palette's size for RGB32 from a palette type. Then the
`into` buffer (IC7). *Reason:* §2.5 SHOULD (right after the header). §4.4's note says that the
reference reports header errors before the output type. The rest is unspecified (Q4).
*Draft 0.8:* §4.4 (line 335) now lets a decoder report either a size refusal or an error in the
request when both apply, so reporting the refusal is within the text. The order within the request
remains a choice, and shows only in the message, since all of these exit 2.

**IC4. Size limit.** By default the limit is SPICE's, $S \cdot H \le 2^{30} - 1$ (§2.5's table),
on $S \cdot H$ rather than $N$ or the output's size. The library's `max_size` sets another limit,
or none (`None`). The command line uses the default and has no option for it, since §7.5 has
none. A refusal is `reject size 20`, exit 1. *Reason:* §2.5 says no SPICE encoder exceeds this
limit, so it refuses nothing a SPICE server sends, and it bounds the memory a hostile header can
ask for.

**IC5. RGB16 byte order.** RGB16 output is little-endian 16-bit values, in the library's
`Image.data` as in `<out.raw>`. *Reason:* §7.5 fixes it for the file. The library returns the
same bytes, so the two cannot differ.

**IC6. Palettes.** As bytes, a palette is read as 32-bit little-endian entries (§7.5). A length
that is not a multiple of 4 is an error in the request whenever a palette is given, used or not.
The library also takes a sequence of integers, each $0 \le e < 2^{32}$. A palette is ignored for
any request other than RGB32 from a palette type. *Reason:* §7.5's sentence has no condition.
The reference driver ignores an unused palette and drops a partial last entry (Q1).
*Draft 0.8:* §7.5 (lines 554–555) now says it: an error in the request "whether or not the output
type uses the palette". That part is no longer a choice. Taking a sequence of integers in the
library, and ignoring a palette the output type does not use, remain choices.

**IC7. Decoding into existing pixels.** `decode(..., into=bytearray)` is offered only for XXXA
decoded as XXXA. `into` must be a `bytearray` of exactly $4 \cdot W \cdot H$ bytes, or the request
is in error. Its fourth byte of each pixel is written, and only after the whole stream has
decoded. *Reason:* §4.3's XXXA row, §6.1 (nothing written outside the image), §5.2 rule 4 (a failed
image leaves the destination as it was). §5.1, which §4.3 cites for this, does not describe it
(Q2). *Draft 0.8:* §5.1 (lines 353–358) now describes it as the JPEG_ALPHA case, decoded as
XXXA, and the reference client's only decoding into existing pixels. Offering `into` only for
XXXA as XXXA matches that.

**IC8. `<as-type>` spelling.** An argument of ASCII decimal digits with an optional sign is a
number. Anything else is a name, compared exactly (case-sensitive) with §2.2's names. In the
library, `out_type` is an `int` or a name `str`; `bool` and other kinds are not a type. A value
that is not a type of §2.2 is an error in the request, reported after the header (IC3).
*Reason:* §7.5 does not say how numbers are written (Q3). *Draft 0.8:* §7.5 (lines 548–552) says
names are matched as §2.2 writes them, so the exact comparison is now the text's. The tools write
numbers in plain decimal digits, and "How a decoder reads other spellings is its own choice": the
reading of a sign and leading zeros stays this decoder's choice.

**IC9. Internal errors.** An unexpected exception in the command line, including `MemoryError`,
is reported as `lzdec: internal error: …` with exit status 70. That status is not part of §7.5.
*Reason:* a bug must not look like one of the decisions 0, 1, 2 or 4. The checks of §7 would
count it as a mismatch, which is right.

**IC10. A size refusal is not an `LzReject`.** `LzSizeRefusal` and `LzReject` are separate
classes, both derived from `LzError`. Both have `code` and `offset` (`size`, 20 for the refusal),
and the command line reports both as `reject <code> <offset>`, exit 1. *Reason:* §2.5 says a
refusal "says that this decoder will not decode the image, not that the stream is invalid".
§7.5 allows status 1 with `reject size`.

**IC11. Command-line usage and I/O.** Any argument count other than 3 to 5, or a first argument
other than `decode`, is a usage error, exit 4. `<in.lz>` and `<palette.bin>` are read before
anything is decoded, so an unreadable palette is exit 4 even for an invalid stream. A failure to
write `<out.raw>` is exit 4. *Reason:* §7.5 "4 usage or I/O error". The order is unspecified, and
reading the files first is the simplest.

**IC12. Library interface.** `read_header` validates only the header. `decode` returns an
`Image` with the output and the header's fields: `type`, `out_type`, `width`, `height`, `stride`,
`top_down`. *Reason:* §4.2 SHOULD return top_down. The other fields let a client apply §5.2
rules 2 and 3.

## 5. Order of work

Times are CET, 2026-12-10, on this computer (macOS arm64). smaug's logs carry UTC (CET − 1 h).

| Time | What |
|---|---|
| 17:47 | Started. Read `cleanroom-lz/README.md`. Listed the package's folders. `shasum -a 256 -c SHA256SUMS`: all OK |
| 17:48 | Read `spec/lz-decoder-spec.md` (draft 0.7, now `spec/lz-decoder-spec-draft-0.7.md`) in full |
| 17:49 | Summarised `corpus/manifest.json` (types, output pairs, 649 outputs). Ran `tools/lz_fuzz.py` without arguments for its usage |
| 17:50 | Ran `bin/lzref` (`info`, `decode`) on corpus streams. With palettes of 0, 4, 5 and 8 bytes: an unused palette is ignored. With every `<as-type>` from 0 to 12 and −1: the pairs offered are exactly §4.3's |
| 17:51 | Listed the MUST/SHOULD/MAY lines of the specification. Wrote `lzdec.py` |
| 17:52 | `check` here: PASS, 649/649, on the first run. `lzdec.py` is unchanged since |
| 17:53 | Checked smaug (32 cores, Python 3.12.3) and that `~/lz-cleanroom` did not exist. Copied the package there with `tar` over `ssh`. `sha256sum -c SHA256SUMS` there: all OK. Started `logs/smaug-run.sh` with `nohup`: `check` (PASS, 16:53Z), then `probes`, then `fuzz` |
| 17:54–17:58 | Wrote `tests/lzbuild.py` and `tests/test_lzdec.py`. Three expected offsets in the tests were wrong (the control byte of the second item is at 30 or 31, not 29 or 30). The tests were corrected, not the decoder. 63 tests pass |
| 17:56 | `probes` finished on smaug (16:53–16:56Z): PASS. 151 013 streams: 150 800 agree, 213 known (212 K1, 1 K3), no mismatch |
| 17:58 | Ran `bin/lzref` with 9-byte palettes and odd `<as-type>` spellings (Q1, Q3) |
| 17:59–18:01 | Wrote `SPEC-QUESTIONS.md`, `LICENSE-MIT`, `LICENSE-APACHE` and `README.md`. Timed the payload decoder on the corpus |
| 18:01 | `fuzz` finished on smaug (16:56–17:01Z): PASS. 200 000 streams: 199 962 agree, 2 known (K1), 36 skipped, no mismatch |
| 18:01 | Copied the smaug logs to `logs/`. Reran `check` (PASS) and the tests (63 OK) here with logging. Copied `tests/` to smaug and ran them there: 63 OK |
| 18:02–18:05 | Wrote this file. Reported |
| 18:21 | A message from the specification's side, process only: draft 0.8 is in the package. `shasum -a 256 -c SHA256SUMS`: all 941 OK. Read the package README again. Compared draft 0.7 and draft 0.8 with `diff -u` |
| 18:22 | Listed the MUST/SHOULD/MAY lines of draft 0.8: one new MAY (§4.4), nothing else changed. Checked §4.4, §5.1 and §7.5 of draft 0.8 against `lzdec.py`: it already does what they say. `lzdec.py` and `tests/` not changed |
| 18:22–18:23 | Recorded in `SPEC-QUESTIONS.md` where draft 0.8 answers each question |
| 18:23 | Reran `check` (PASS, 649/649) and the tests (63 OK) here, with logs. `probes` and `fuzz` not rerun, since `lzdec.py` did not change |
| 18:24–18:26 | Updated this file, and `README.md` (C1). Reported |

## 6. Logs

| File | What |
|---|---|
| `logs/check-mac.log` | `check` on this computer, Python 3.14.7: 649/649, PASS |
| `logs/check-smaug.log` | `check` on smaug, Python 3.12.3: 649/649, PASS |
| `logs/probes-smaug.log` | `probes` on smaug: PASS |
| `logs/fuzz-smaug.log` | `fuzz --iterations 200000 --seed 1` on smaug: PASS |
| `logs/tests-mac.log`, `logs/tests-smaug.log` | `python3 -B -m unittest discover -s lz-py/tests -v`: 63 tests, OK |
| `logs/check-mac-draft-0.8.log`, `logs/tests-mac-draft-0.8.log` | The same two, rerun here once draft 0.8 was in the package: 649/649 PASS; 63 tests OK |
| `logs/smaug-run.sh` | The script that ran `check`, `probes` and `fuzz` on smaug, with `TMPDIR` inside `~/lz-cleanroom` |

Each log starts with the command, the machine, the Python version and the SHA-256 of `lzdec.py`,
and ends with the exit status. The `--save` folders (`fuzz-out-probes`, `fuzz-out-fuzz` on smaug)
are empty: no mismatching stream.

## 7. Draft 0.8

Draft 0.8 changes no rule on which streams are valid, and no output. Its changes, against draft 0.7:

| § | Change | Effect on `lz-py` |
|---|---|---|
| Status table, changelog | Record the independent decoder | None |
| 4.4 | New MAY: with a size refusal and an error in the request together, report either | None. `lz-py` reports the refusal (IC3) |
| 5.1 (informative) | Decoding into existing pixels is the JPEG_ALPHA case, as XXXA output | None. `into` is XXXA only (IC7) |
| 7.4 | Records `lz-py`, the clean-room rules and the results | None |
| 7.5 | Names as §2.2 writes them; how the tools write numbers; palette length checked whether or not the palette is used; the reference driver's palette handling | None. Already so (IC6, IC8) |

So `lzdec.py` (SHA-256 `8b5adf9b7fc54850c2500cd49a8721e7a97365273bd8d52d4d9285dd8361fab0`),
`tests/` and the licence files are unchanged. No implementation choice was added; IC3, IC6, IC7
and IC8 now give draft 0.8's text as part of their reason. `SPEC-QUESTIONS.md` records where
draft 0.8 answers each question. All five are answered or closed.

Corrections to the records, not to the code:

- **C1.** `README.md` named `../spec/lz-decoder-spec.md` with draft 0.7's SHA-256. That path now
  holds draft 0.8, so it names `../spec/lz-decoder-spec-draft-0.7.md` as the text `lz-py` was
  written from, and `../spec/lz-decoder-spec.md` as the draft it was checked against.
- **C2.** This file: the files used, the requirement lines of both drafts (section 2), the
  definitions of §5.1 and §7.5 (section 3), the reasons of IC3, IC6, IC7 and IC8, the timeline and
  the logs.

A note on §7.4, lines 513–515 of draft 0.8 ("It read, listed and ran nothing outside that folder,
its own temporary files, and a directory of its own on the machine of §7.3"). That is right for
files and folders. On smaug, this session also ran a few system commands to learn the machine
(`nproc`, `uname -sm`, `python3 --version`, `free -g`, `uptime`, `pgrep -f lz_fuzz.py`), and
`test -e ~/lz-cleanroom` before creating it. On this computer, `bin/lzref` ran about 40 times
on corpus streams. None of these read or listed anything of another project, and all were
reported in the first report.
