# SPICE LZ image streams: decoder specification

Draft 0.11, 2026-12-17.

**Editor.** Michał Papierski. The editor documents an existing format, and claims no rights in
the format or in the algorithm it is based on.

**Credits.** The LZ format and its reference implementation, spice-common `common/lz.c`, are the
work of the SPICE project developers (Red Hat, Inc. and contributors). Its payload is the level 2
format of FastLZ, by Ariya Hidayat, adapted to pixels (Annex A). The method, coding data as
literals and copies from a sliding window of what has already been decoded, is that of Jacob Ziv
and Abraham Lempel [LZ77].

**Licence.** © 2026 Michał Papierski. This text is licensed under the Creative Commons Attribution
4.0 International licence (CC BY 4.0, `https://creativecommons.org/licenses/by/4.0/`). Under its
section 3(a)(1)(A)(i) the licensor designates the SPICE project developers and Ariya Hidayat, as
credited above, to receive attribution together with the editor. A reasonable credit is: "Based
on *SPICE LZ image streams: decoder specification*, edited by Michał Papierski, CC BY 4.0. LZ by
the SPICE project developers, based on FastLZ by Ariya Hidayat." The licence covers this text
only. It grants nothing in the format, the algorithm, or any patent. The other files of the
repository this text comes from carry their own licences, listed in its `REUSE.toml`.

**Independence.** This specification is independent. It is not affiliated with or endorsed by
Red Hat, Inc., the SPICE project or the FastLZ project. "SPICE" is used only to name the protocol
the format belongs to.

**How it was made.** The analysis and the drafting were done with an AI assistant (Claude, by
Anthropic), under the editor's direction and review. The checks of §7 were run, not assumed.

**Patents.** The editor holds no patents. Annex B.2 says what was looked at.

| Part | Status |
|---|---|
| §1 Conventions, §2 Header, §3 Payload | Complete. Checked against the reference implementation on the 364-case corpus (§7.1). |
| §4 Units and output | Complete. Every output type the reference offers, checked on the corpus (§7.1). |
| §5 Use in SPICE, §6 Robustness | Complete. Checked against the reference on 151 013 edited streams and 200 000 fuzzed ones (§7.3). With SPICE's size limit applied (§2.5), every difference found is a stream the reference accepts and this specification rejects (§6.3). |
| An independent decoder | Complete. `lz-py`, written in the clean room from this specification alone, decodes the corpus and agrees with the reference and with `tools/lz_decode.py` on every stream of §7.3 (§7.4). |
| An independent encoder | Complete. `enc-py`'s `lzenc.py`, written in another clean room from draft 0.9 alone, codes every corpus input to a stream that the reference, `lz-py` and `tools/lz_decode.py` decode to the expected outputs (§7.4). |

Changes from draft 0.10: No change to which streams are accepted or to their output. §3.3 now
says that a decoder reads all of a match's fields before it checks $d > n$ and $n + L > N$. So a
byte that a field needs and that is missing makes the stream `truncated`, even when the fields
already read show that a check would fail. §6.4 gives the order of the checks within an item.
`tools/lz_decode.py` and `lz-py` already did both. This answers a question raised while writing
another independent decoder.

Changes from draft 0.9: Editorial only. No change to which streams are accepted or to their
output. §7.1 says that every RGB16 output in the corpus equals its input, bit 15 included, and
what that means for an encoder that ignores bit 15. This answers a question raised while writing
an independent encoder, which §7.4 now records. §7.4 also says that `lz-py` follows this draft.

Changes from draft 0.8: Editorial only. No change to which streams are accepted or to their
output. The repository now keeps each format's corpus and clean-room package in a folder of its
own; §7.1, §7.3 and §7.4 give the new paths, `corpus/lz/` and `cleanroom/lz/`.

Changes from draft 0.7: No change to which streams are accepted or to their output. The
questions raised while writing the independent decoder are answered: §5.1 says what decoding into
existing pixels is; §4.4 lets a decoder report either a size refusal or an error in the request
when both apply; §7.5 says that a palette's length is checked whether or not the palette is used,
how the tools write `<as-type>`, and how names are matched. §7.4 records the decoder and its
results.

Changes from draft 0.6: No change to which streams are accepted or to their output. §7.4 will
record a new independent decoder.

Changes from draft 0.5: No change to which streams are accepted or to their output. Editorial
only: §6.3 is shortened.

Changes from draft 0.4: One change to which streams are valid. The image-size limit
$S \cdot H \le 2^{30} - 1$ (§2.3 rule 9 of draft 0.4) is no longer a validity rule: the format
has no such limit. The new §2.5 lets a decoder refuse an image over a limit it documents, with
the code `size` (§6.4), and records the limits of the SPICE implementations in use: spice-common's
encoder and decoder [LZ-REF], its client [LZ-CLIENT], and spice-html5 [SPICE-HTML5]. A decoder
that keeps SPICE's limit, as `tools/lz_decode.py` does, accepts and refuses exactly what it did
under draft 0.4, so the results of §7 stand. §6.1, §6.3, §7.3 and §7.5 say how such a refusal is
treated.

Changes from draft 0.3: No change to which streams are accepted or to their output. Cites Ziv and
Lempel's 1977 paper [LZ77] in the credits, §0 and Annex B, and drops §0's sentence on QUIC. §1.1
requires exact arithmetic. §6.3 is corrected: its first sentence stated the difference the wrong
way round, and it lists two more kinds of stream that the reference accepts and this
specification rejects (K3, K4). §6.4 reports a truncated item at its control byte, as the
independent decoder does, and §7.5 treats an unknown output type as an error in the request.
§7.1 states the corpus's size range correctly. §7.3 and §7.4 were rerun, and `tools/lz_fuzz.py
codes` now checks the rejection codes of §6.4. Validity is now defined by the format, and each
rule of §2.3 and §3.4 gives its reason; what the reference decoder does is reported as evidence,
not used as the definition (§0, §2.3, §6.1, §6.3). The order of §2.3 decides only which code is
reported. §4.4 no longer forbids a decoder to offer other conversions.

Changes from draft 0.2: No change to which streams are accepted or to their output. The questions
raised while writing the independent decoder (§7.4) are answered: the output keeps the storage
order of rows (§4.2); XXXA output in a new buffer has its other bytes 0 (§4.3); rejections have
reason codes and positions (§6.4); §7.5 is a command-line contract for decoders under test. §7.4
records that decoder's results.

Changes from draft 0.1: A width or height of 0 is rejected in the header, as libpng and
libjpeg-turbo reject empty images (§2.3). A palette stride must be exactly $\lceil W/p \rceil$;
draft 0.1 accepted any smaller stride, as the reference does (§2.3, §6.3). §5 is now normative: it
says what a SPICE client does with a rejected stream, including the alpha stream of JPEG_ALPHA.

---

## 0. About this document

This document specifies the LZ lossless image stream used by the SPICE remote-display protocol.
It aims to say everything needed to write an independent decoder that produces the same output as
the reference implementation (spice-common `common/lz.c`, [LZ-REF]) for every stream that
implementation produces. Which other streams are valid is defined here, by the structure of the
format (§2–§4), and not by what the reference decoder happens to accept or reject. The reference
decoder was compared with this specification only as a check (§7.3); §6.3 describes, for testing,
where it behaves differently.

The key words MUST, MUST NOT, SHOULD and MAY are used as in RFC 2119 [RFC2119]. Sections and
notes marked *informative* add no requirements.

LZ is a byte-oriented coder of the LZ77 family [LZ77]: a stream is a header and one or two
payloads of literal runs and back-references. This document contains no source code from
spice-common or FastLZ.

References in square brackets are listed in Annex B, which pins each one by the SHA-256 of its
files.

## 1. Conventions

### 1.1 Notation

$W$ and $H$ are the image width and height in pixels, $S$ the stride from the header, $T$ the
type. $N$ is the number of units a payload codes (§2.4). $x \gg k$, $x \ll k$, $\mathbin{\&}$ and
$\mathbin{|}$ are shifts and bitwise operations on non-negative integers. $\lfloor a/b \rfloor$
is integer division rounding down, and $a \bmod b$ its remainder.

All arithmetic here is on integers without bounds. A decoder MUST reach the results that exact
arithmetic gives: a value that would overflow a machine integer, such as a product of header
fields or a match length (§3.3), MUST NOT wrap around.

### 1.2 Bytes and words

A stream is a sequence of bytes. A *word* is 4 bytes read as an unsigned 32-bit integer,
**most significant byte first** (big-endian). A word is read as a *signed* value by subtracting
$2^{32}$ when it is $2^{31}$ or more.

> *Informative.* QUIC's words are little-endian; LZ's are big-endian. The reference's source
> calls the magic "LZ  ", which is how its value reads in little-endian memory; in the stream its
> bytes are `20 20 5A 4C`.

## 2. Header

### 2.1 Fields

A stream starts with 7 words (28 bytes):

| Offset | Field | Meaning |
|---|---|---|
| 0 | magic | `0x20205A4C` |
| 4 | version | `0x00010001` (major 1, minor 1) |
| 8 | type $T$ | §2.2, signed |
| 12 | width $W$ | Pixels per row, signed |
| 16 | height $H$ | Rows, signed |
| 20 | stride $S$ | Bytes per row of the encoder's input, signed |
| 24 | top_down | 0: rows are stored bottom row first; any other value: top row first |

### 2.2 Types

| $T$ | Name | Pixel | Unit (§4.1) | $S$ |
|---|---|---|---|---|
| 1 | PLT1_LE | 1-bit index, low bit first | byte: 8 pixels | $\lceil W/8 \rceil$ (§2.3) |
| 2 | PLT1_BE | 1-bit index, high bit first | byte: 8 pixels | $\lceil W/8 \rceil$ (§2.3) |
| 3 | PLT4_LE | 4-bit index, low nibble first | byte: 2 pixels | $\lceil W/2 \rceil$ (§2.3) |
| 4 | PLT4_BE | 4-bit index, high nibble first | byte: 2 pixels | $\lceil W/2 \rceil$ (§2.3) |
| 5 | PLT8 | 8-bit index | byte: 1 pixel | $W$ (§2.3) |
| 6 | RGB16 | x1r5g5b5 | 2 bytes | $2W$ |
| 7 | RGB24 | B, G, R | 3 bytes | $3W$ |
| 8 | RGB32 | B, G, R, unused | 3 bytes | $4W$ |
| 9 | RGBA | B, G, R, A | 3 bytes, then 1 (§4.5) | $4W$ |
| 10 | XXXA | alpha only | byte | $4W$ |
| 11 | A8 | 8-bit alpha | byte | $W$ |

Types 1–5 are the *palette types*. For them, $p$ is the number of pixels per byte: 8, 8, 2, 2, 1.

### 2.3 Header validation

A decoder MUST reject the stream if any of these holds. When several hold, the first in this
order is the one reported (§6.4):

1. fewer than 28 bytes are available;
2. magic is not `0x20205A4C`;
3. version is not `0x00010001`;
4. $T$, read signed, is not between 1 and 11;
5. $W$, read signed, is negative; then $H$; then $S$;
6. $W = 0$ or $H = 0$;
7. for a palette type: $S \ne \lceil W/p \rceil$;
8. for any other type: $S \ne W \cdot b$, where $b$ is 2 for RGB16, 3 for RGB24, 4 for RGB32,
   RGBA and XXXA, and 1 for A8, computed without overflow.

top_down is not checked.

> *Informative.* The reasons for the rules:
>
> - Rules 1–5 follow from the format: a stream must hold its header, identify itself as LZ
>   version 1.1 of a known type, and give sizes that are not negative.
> - Rule 6 follows the libraries most image decoders are built on: libpng rejects an IHDR chunk
>   whose width or height is 0 [LIBPNG], and libjpeg-turbo stops with "empty image" when a frame's
>   width or height is 0 [LIBJPEG-TURBO]. An image with no pixels has nothing to draw, and a client
>   that divides by the height or allocates by it is then safe.
> - Rules 7 and 8 keep the stride consistent with the width. For a palette type it must be the
>   bytes a row of $W$ pixels needs, $\lceil W/p \rceil$, which is what the reference encoder
>   writes; a smaller stride could not hold the row. For the other types the stride carries no
>   information beyond $W$.
> - The format sets no upper limit on the image size; a decoder may apply one (§2.5).
>
> The reference computes $W \cdot b$, and some sizes derived from the header, in signed 32-bit
> integers, where they can overflow (K4 in §6.3). This specification uses the exact values.

### 2.4 Units in the payload

$$N = \begin{cases} S \cdot H & \text{for a palette type,}\\ W \cdot H & \text{otherwise.}\end{cases}$$

A payload codes exactly $N$ units. By §2.3, $N \ge 1$.

### 2.5 Size limits

The format puts no upper limit on the image size beyond the range of the header's fields. A
decoder MAY refuse a stream whose image is larger than a limit it documents, on $S \cdot H$, on
$N$, or on the size of its output. Such a refusal says that this decoder will not decode the image,
not that the stream is invalid. A decoder that applies a limit SHOULD check it right after the
header, before it allocates any output, and SHOULD let its caller set a smaller one. It reports
the refusal with the code `size` (§6.4), or as an error in the request (§4.4); either way it
writes no output.

> *Informative.* Limits in the SPICE implementations in use:
>
> | Implementation | Limit |
> |---|---|
> | spice-common `common/lz.c` [LZ-REF], used by the SPICE server and by clients built on spice-gtk | $S \cdot H \le 2^{30} - 1$, in the encoder and the decoder alike. Some of its size computations overflow below that (K4, §6.3). |
> | spice-common `common/canvas_base.c` [LZ-CLIENT], the client's image path | The stream's width and height must equal the image descriptor's (§5.2). |
> | spice-html5 [SPICE-HTML5], a client in JavaScript | None of its own. It decodes only RGB32, RGBA and XXXA streams, into browser image data, whose size the browser limits. |
>
> No SPICE encoder in use produces a stream with $S \cdot H > 2^{30} - 1$, so a decoder that uses
> that as its limit refuses nothing a SPICE server sends. `tools/lz_decode.py` does so (§7.2).

## 3. Payload

### 3.1 Items

A payload is a sequence of *items*. Each starts with a control byte $c$. Decoding keeps a list of
the units produced so far; let $n$ be its length.

### 3.2 Literal run

If $c < 32$, the item is a literal run of $m = c + 1$ units (1 to 32). The decoder MUST reject the
stream if $n + m > N$. Otherwise it reads the $m$ units, each as the bytes of §4.1, and appends
them.

### 3.3 Match

If $c \ge 32$, the item is a match:

1. Length field: $\ell = c \gg 5$, from 1 to 7. If $\ell = 7$, read bytes and add each to $\ell$,
   until one is less than 255 (that one is added too).
2. Read a byte $b$. The distance is $d = ((c \mathbin{\&} 31) \ll 8) + b + 1$, from 1 to 8191,
   unless $c \mathbin{\&} 31 = 31$ and $b = 255$.
3. In that case the match is *far*: read two more bytes $h$ and $l$, and
   $d = 8192 + h \cdot 256 + l$, from 8192 to 73 727.
4. The match length is $L = \ell - 1 + k$, where $k$ is the minimum match: 3 for 1-byte units,
   2 for RGB16, 1 for 3-byte units.

The decoder reads all of these fields before it checks them. A byte that a field needs and that
is not present makes the stream truncated (§3.4), even when the fields already read show that a
check below would fail.

The decoder MUST reject the stream if $d > n$ (the copy would start before the first unit), or if
$n + L > N$. Otherwise it appends $L$ units, the $i$-th of which ($i = 0, 1, \ldots$) is a copy
of unit $n - d + i$ of the list as it stands when that unit is appended. So a match may overlap
its own output: with $d = 1$ it repeats the last unit $L$ times.

> *Informative.* Each distance has one coding: the near form covers 1 to 8191 (its largest value
> is $c \mathbin{\&} 31 = 31$ with $b = 254$), and the far form 8192 to 73 727. The reference
> encoder makes far matches only up to 73 724 units back. $\ell$ has no upper limit; the reference
> keeps $\ell - 1$ in a 32-bit counter, which an extension of about 16.8 million bytes of 255
> wraps (K3 in §6.3).

### 3.4 End

After each item, if $n = N$ the payload ends. Since every item adds at least one unit and no item
may pass $N$, the payload always ends exactly at $N$.

After the last payload of the stream (the only one, or the alpha payload of RGBA), the decoder MUST
reject the stream if any bytes remain. A byte needed by an item and not present is a truncated
stream, which MUST be rejected.

> *Informative.* An LZ stream has no trailer or length field of its own: the header fixes $N$, and
> the stream ends with the item that completes it. Bytes left over mean that the header and the
> payload do not match, which is the only sign of a damaged stream the format gives. QUIC, read in
> 32-bit words and ended by a trailer word, ignores what follows the trailer [QUIC-SPEC]; LZ has
> neither.

## 4. Units and output

### 4.1 Units

| Type | Unit | Bytes in a literal run |
|---|---|---|
| Palette types, XXXA, A8, the alpha payload of RGBA | 1 byte $u$ | $u$ |
| RGB16 | a 16-bit value $v$ | $v \gg 8$, then $v \mathbin{\&} 255$ |
| RGB24, RGB32, the colour payload of RGBA | three bytes | B, G, R |

A palette unit is a byte of packed indices for $p$ pixels (§2.2). Copies (§3.3) copy whole units,
so an RGB16 copy copies all 16 bits.

> *Informative.* The reference encoder ignores bit 15 when it compares RGB16 pixels, so a match
> may copy a different bit 15 from the one in its input: decoded RGB16 images can differ from the
> encoder's input in bit 15, which x1r5g5b5 does not use. The reference decoder reads the two bytes
> of an RGB16 literal in one C expression whose order the language leaves unspecified; GCC 13 and
> clang 21 read the high byte first, as this section requires.

### 4.2 Rows and padding

The units form rows in storage order: $S$ units per row for palette types, $W$ for the others.
If top_down is 0, the first stored row is the bottom row of the image.

The output keeps the rows in storage order, whatever top_down is. top_down is information for the
caller: one that wants the top row first reverses the rows when top_down is 0. A decoder SHOULD
return top_down with the output.

For palette types each row holds $S \cdot p$ pixel indices, of which the first $W$ are the
image's. Converted output (§4.3) keeps all $S \cdot p$ pixels of each row; a caller that wants
$W$ pixels drops the rest.

### 4.3 Output types

A decoder is asked for an *output type*. The output for each pair is:

| Stream type | Output type | Output, per unit |
|---|---|---|
| Palette type | the same | The unit's byte. $N$ bytes. |
| Palette type | RGB32 | For each of its $p$ indices $i$ in the order of §2.2: entry $e$ of the palette (below) as the 4 bytes $e \mathbin{\&} 255$, $(e \gg 8) \mathbin{\&} 255$, $(e \gg 16) \mathbin{\&} 255$, 0. $N \cdot p$ pixels. |
| RGB16 | RGB16 | $v$ as a 16-bit value. |
| RGB16 | RGB32 | $\mathrm{x}(v \mathbin{\&} 31)$, $\mathrm{x}((v \gg 5) \mathbin{\&} 31)$, $\mathrm{x}((v \gg 10) \mathbin{\&} 31)$, 0, where $\mathrm{x}(c) = (c \ll 3) \mathbin{\|} (c \gg 2)$. |
| RGB24 | RGB24 | B, G, R. |
| RGB24, RGB32 | RGB32 | B, G, R, 0. |
| RGBA | RGBA | B, G, R from the colour payload, then A from the alpha payload. |
| XXXA | XXXA | The fourth byte of each 4-byte pixel is the unit. Decoding into existing pixels (§5.1) leaves the other three bytes as they are; in a buffer the decoder creates, they are 0. |
| A8 | A8 | The unit. |
| A8 | RGB32 | 0, 0, 0, then the unit. |

The palette for RGB32 output has $P \ge 2$ entries, each a 32-bit value. For PLT1_LE and PLT1_BE
the entry is entry $i$ (0 or 1). For PLT4 and PLT8 it is entry $i \bmod P$.

### 4.4 Output types offered

A decoder SHOULD offer the pairs of §4.3. Other conversions are outside this specification, and
the tools of §7 ask only for these pairs. Asking for an output type the decoder does not offer for
the stream's type, or for RGB32 from a palette type without a palette of at least 2 entries, is an
error in the request, not a property of the stream. A decoder MUST report it
without writing output, and MAY report it before reading the payload. When the stream is also over
a size limit the decoder applies (§2.5), it MAY report either; neither writes output.

> *Informative.* The reference checks the output type after the header (§2.3), so a stream that
> fails §2.3 is reported as such first.

### 4.5 RGBA

An RGBA stream has two payloads, back to back, each of $N = W \cdot H$ units: the colour payload
(3-byte units, $k = 1$) and then the alpha payload (1-byte units, $k = 3$). Copies in the alpha
payload refer only to alpha units. The two payloads are separate: the alpha payload starts with
its own first control byte, and its distances count from its own first unit.

## 5. Use in SPICE

### 5.1 Carriers (informative)

Image descriptors of type `SPICE_IMAGE_TYPE_LZ_RGB` (101) and `SPICE_IMAGE_TYPE_LZ_PLT` (100)
carry an LZ stream, the second with a palette or a cached palette's ID. `SPICE_IMAGE_TYPE_JPEG_ALPHA`
(108) carries a JPEG image followed by an XXXA stream for its alpha channel. The client decodes
the JPEG image into 4-byte pixels, then decodes the XXXA stream into those same pixels, as XXXA
output: each unit sets the fourth byte of its pixel, and the other three bytes keep the JPEG
colour (§4.3). In the reference client, this is the only decoding into existing pixels. Every
other output type writes every byte, so for it a new buffer and an existing one give the same
result. Rules 3 and 4 of §5.2 apply: if the alpha stream is rejected, the image fails as a whole.

The reference client (spice-common `canvas_base.c`, [LZ-CLIENT]) asks for these output types: RGBA as RGBA;
RGB24, RGB32 and the palette types as RGB32; A8 as A8; RGB16 as RGB32 or RGB16, depending on its
surface format.

### 5.2 Client requirements

A client cannot rely on the server to send only valid streams. So:

1. A client MUST treat a stream that a decoder rejects (§2.3, §3, §4.5), or a request the decoder
   refuses (§4.4), as a failed image: it draws nothing from the stream, and it carries on with the
   rest of the session. A malformed image MUST NOT end the client.
2. For LZ_RGB and LZ_PLT, the stream's width and height MUST equal the descriptor's; otherwise the
   image fails. An XXXA stream in these descriptors fails too: it has no colour.
3. For JPEG_ALPHA, the alpha stream MUST be of type XXXA, its width and height MUST equal the JPEG
   image's, and its top_down MUST agree with the descriptor's top-down flag (zero with zero, nonzero
   with nonzero); otherwise the image fails. If the alpha stream is rejected, the **whole** image
   fails: the client MUST NOT draw the JPEG pixels without their alpha, or with alpha partly
   decoded.
4. A failed image leaves the destination as it was. A client MAY log the reason.

> *Informative.* Rule 1 is where the reference differs: it fails an assertion on some malformed
> streams, which ends the process (§6.2). Rule 3 keeps a client from showing a half-decoded alpha
> channel, which would look like a valid image.

## 6. Robustness

### 6.1 Requirements

A stream is valid if and only if it meets §2.3, §3 and §4.5. A decoder MUST reject every stream
that does not, MUST NOT reject a valid stream except under a size limit (§2.5), and MUST NOT write
output outside the image it was asked for, whatever the stream contains.

### 6.2 What the reference does (informative)

The reference reports some rejections through its caller's error handler, which the SPICE client
turns into a failed image, and fails an assertion on others. In spice-common an assertion failure
aborts the process, so for those streams the SPICE client terminates.

| Condition | Section | Reference |
|---|---|---|
| Header fields, sizes; truncated stream | §2.3, §3.4 | Error handler |
| Literal run or match past $N$; match before the first unit | §3.2, §3.3 | Assertion |
| Bytes after the last payload | §3.4 | Assertion |
| Output type not offered; palette missing or under 2 entries | §4.4 | Error handler |

### 6.3 Where the reference decoder differs (informative)

The rules of §2–§4 do not come from the reference decoder's checks. This section is for testing a
decoder against it, and for clients that run alongside it. In the checks of §7.3,
`tools/lz_decode.py` applied SPICE's size limit (§2.5). Every stream it accepted, the reference
accepted with the same output. Every stream the reference rejected or failed on, it rejected, or
refused under that limit. The reverse does not hold: the reference accepts these kinds of stream,
which this specification rejects.

| Key | Stream | Reference | This specification |
|---|---|---|---|
| K1 | A palette type whose stride is less than $\lceil W/p \rceil$ | Accepted: it decodes $S \cdot H$ units, and the output has fewer pixels per row than the image is wide | Rejected (§2.3 rule 7) |
| K2 | Width or height 0 | The decoder rejects the stream when it reads the payload; its caller may fail before that | Rejected in the header (§2.3 rule 6) |
| K3 | A match whose length extension makes $\ell - 1 \ge 2^{32}$ (about 16.8 million bytes of 255) | Its counter wraps, and it decodes the match with the wrapped length: in §7.3 it accepted such a stream as a 9-unit image | Rejected: $L > N$ (§3.3) |
| K4 | Some headers whose sizes overflow the reference's signed 32-bit arithmetic | Accepted, with an image whose size depends on the overflow | Rejected, by §2.3 or because the payload does not code $N$ units (§3.4) |

K2 is listed for completeness: both reject, for different reasons. The reference encoder produces
none of these streams. K1 and K3 are among the probes of §7.3. K4 was found by reading the
reference and confirmed by running it on two such streams. Signed overflow is undefined behaviour
in C, so another build of the reference may behave differently.

### 6.4 Reason codes and positions

A decoder SHOULD report each rejection with one of these codes and a byte offset in the stream:

| Code | Condition | Offset |
|---|---|---|
| `truncated` | A byte the header or an item needs is not there (§2.3 rule 1, §3.4) | 0 for the header; otherwise the item's control byte, or the stream's length if the control byte itself is missing |
| `magic`, `version`, `type` | §2.3 rules 2, 3, 4 | 0, 4, 8 |
| `width`, `height` | §2.3 rule 5, $W$ or $H$ negative | 12, 16 |
| `empty` | §2.3 rule 6 | 12 if $W = 0$, else 16 |
| `stride` | §2.3 rule 5 ($S$ negative), rules 7 and 8 | 20 |
| `size` | A size limit the decoder applies (§2.5); not a rejection | 20 |
| `literal-past-end` | §3.2 | The item's control byte |
| `match-before-start` | §3.3, $d > n$ | The item's control byte |
| `match-past-end` | §3.3, $n + L > N$ | The item's control byte |
| `trailing` | §3.4 | The first byte after the last payload |

Within an item, the checks come in the order of §3:

- A literal run is checked against $N$ before its units are read (§3.2). A run that passes $N$ is
  `literal-past-end`, even if its units are cut short.
- All of a match's fields are read before it is checked (§3.3). A match cut short is `truncated`.
  When a match has both $d > n$ and $n + L > N$, the code is `match-before-start`.

The codes and offsets let two decoders be compared on why they reject, not only on whether they
do; the reference reports neither.

## 7. Conformance

### 7.1 Corpus

The corpus (`corpus/lz/`) has 364 cases, made with the reference encoder by
`harness/lz/gen_corpus.py`: every type, at sizes from $1 \times 1$ up to $2048 \times 96$ and
$300 \times 250$, with noise,
flat, few-colour, periodic and mixed content, matches up to 73 000 units back, length extensions of
over 280 bytes, both row orders, and palette rows with partly used last bytes. Each case is
`<name>.raw` (the encoder's input), `<name>.lz` (the stream) and, for palette types, `<name>.pal`
(little-endian 32-bit entries, 2 to 256 of them). `manifest.json` holds the SHA-256 of the
reference's output for every output type the reference offers for the case: 649 outputs. RGB16
output is stored as little-endian 16-bit values; XXXA output as 4-byte pixels whose first three
bytes are 0.

Every RGB16 output in the manifest equals its case's input, bit 15 included, although the
reference encoder ignores bit 15 when it compares pixels (§4.1). Four inputs hold pixels that
differ only in bit 15: `rgb16_noise_64x64`, `rgb16_mixed_64x64`, `rgb16_far_256x96` and
`rgb16_mixed_256x96_bu`. In them, the reference encoder made no copy that changed bit 15. So these
hashes also check that an encoder keeps bit 15. An encoder that ignores it, as the reference does,
still writes valid streams, but on those four inputs they may decode to RGB16 output that differs
from the manifest, in bit 15 only.

### 7.2 Spec-side decoder

`tools/lz_decode.py`, written from this specification, decodes all 364 cases to all 649 manifest
hashes (`python3 -I tools/lz_decode.py check corpus/lz`). Its size limit (§2.5) is SPICE's,
$S \cdot H \le 2^{30} - 1$.

### 7.3 Malformed streams

`tools/lz_fuzz.py` decodes each test stream with `tools/lz_decode.py` and with the reference
(`lzref`, built by `harness/lz/build.sh`) and compares. It counts a stream as agreeing if both
accept with identical output or both reject, as known if it is a difference §6.3 lists, and as a
mismatch otherwise. It was run on Linux x86_64 (Ubuntu 24.04),
with the reference built from the revision of Annex B by GCC 13.3; the same reference decodes the
corpus to all 649 hashes.

| Run | Streams | Result |
|---|---|---|
| `probes`: hand-made streams for each rule of §2–§4 and for K3, every truncation and every bit flip of short corpus streams, sampled truncations of long ones, boundary values in every header field | 151 013 | 150 800 agree (68 551 accepted by both, 82 249 rejected by both); 213 known: 212 K1, 1 K3. No mismatch. |
| `fuzz`, 200 000 iterations, seed 1: 1 to 5 random edits (bit flips, byte changes, insertions, deletions, truncations, splices) of corpus streams up to 4 096 bytes | 200 000 | 199 962 agree, 2 known (K1), 36 skipped, no mismatch (§7.3.1). |

#### 7.3.1 Fuzz results

36 streams were skipped because their header asks for more than $2^{26}$ bytes of output (the
tool's own limit). Of the 199 962 that agree, 27 651 were accepted by both with identical output
and 172 311 rejected by both:

| Reference | Rule of this specification | Streams |
|---|---|---|
| Assertion | Match before the first unit (§3.3) | 65 899 |
| Error handler | Truncated, in the header or a payload (§2.3 rule 1, §3.4) | 59 702 |
| Assertion | Trailing bytes (§3.4) | 29 748 |
| Assertion | Literal run past $N$ (§3.2) | 9 640 |
| Assertion | Match past $N$ (§3.3) | 2 841 |
| Error handler | Other header rules of §2.3 (stride, magic, version, type, zero size, width, height), and SPICE's size limit of §2.5 | 4 356 |
| Assertion | Zero size, or a palette stride below $\lceil W/p \rceil$ (§2.3 rules 6 and 7), where the reference accepts the header and fails later in the payload | 125 |

Where both rejected, the reference used its error handler for the header and for truncation, and
an assertion for the payload rules, as §6.2 says. The logs are `corpus/lz/logs/probes.log` and
`corpus/lz/logs/fuzz.log`. Each run took about 13 s on 32 cores.

### 7.4 Independent implementation

`lz-py` is a second decoder, in Python 3 with its standard library only, licensed MIT OR
Apache-2.0. It was written from draft 0.7 of this specification alone, to test whether §1–§6 are
enough on their own. Its author was a separate AI session (Claude, by Anthropic), started fresh,
without any of the specification side's working, under clean-room rules:

- It was given a folder, now `cleanroom/lz/`, holding only this specification, the corpus of §7.1
  (as `corpus/`), the reference driver `lzref` as a binary, and a checker that runs a decoder
  through the contract of §7.5 and holds no decoder of its own. `tools/lz_decode.py` was not in
  it.
- It read, listed and ran nothing outside that folder, its own temporary files, and a directory
  of its own on the machine of §7.3, and used no web. It ran `lzref` only as a black box, and the
  checker without reading its source.
- Where this specification was unclear, it was to raise a question, not fill the gap from other
  sources.

The specification's side checked the session's record of every command it ran against these
rules. `lz-py` was written in one pass: its `lzdec.py` (SHA-256
`8b5adf9b7fc54850c2500cd49a8721e7a97365273bd8d52d4d9285dd8361fab0`) was not changed after its
first run. Its results, each run by both sides:

| Check | Result |
|---|---|
| Corpus (§7.1) | 649 of 649 outputs match. |
| `probes` (§7.3), against the reference | 151 013 streams: 150 800 agree, 213 known (212 K1, 1 K3). No mismatch. |
| `fuzz`, 200 000 iterations, seed 1, against the reference | 199 962 agree, 2 known (K1), 36 skipped. No mismatch. |
| `tools/lz_fuzz.py codes`, against `tools/lz_decode.py`, on the streams of both runs | 351 013 streams: 350 977 agree, 36 skipped. No mismatch. |

The counts against the reference are those of §7.3 exactly. The last run compares the two
decoders on everything §6.4 asks for: whether each stream is accepted, the output, and for a
rejection its code and offset. The log of that run is `corpus/lz/logs/codes.log`.

Its author raised five questions. Draft 0.8 answers four of them (§4.4, §5.1, §7.5); the fifth
was about the names the folder gives the corpus and the tools, which are those above. None
changes which streams are valid, and `lz-py` already does what draft 0.8 says. Drafts 0.9 and
0.10 are editorial, and draft 0.11 writes down the order of the checks that `lz-py` already
follows (§3.3, §6.4), so it follows them too. `lz-py`, its provenance, tests and logs, and the
questions are in `cleanroom/lz/`.

**An independent encoder.** `enc-py` is a set of naive encoders, in Python 3 with its standard
library only, licensed MIT OR Apache-2.0. It was written in another clean room
(`cleanroom/encoders/`), from draft 0.9 of this specification and the QUIC and GLZ specifications
alone. Its folder held the corpus's inputs and manifest, but not the reference's streams; the
reference driver, to decode only; and a copy of `lz-py`, to run. The specification's side
checked the session's record of every command it ran against the folder's rules. `make enc-check`
runs its `lzenc.py` on every case of §7.1:

| Check | Result |
|---|---|
| Decoded by the reference, by `lz-py` and by `tools/lz_decode.py` | 364 cases: each decoder gives 649 of 649 outputs. |
| What the streams use | Literal runs, 5 396 near and 169 far matches, 4 955 length extensions, and 1 929 matches that overlap their output. |
| Against the reference encoder's streams | 142 of 364 are the same, byte for byte. In all, 657 184 bytes against 664 547. |

Its implementer asked one question on this specification: whether the manifest's RGB16 outputs
are the reference's, given §4.1's note on bit 15. §7.1 now answers it. `lzenc.py` keeps all 16
bits, so the answer changes nothing in it. `enc-py` and the questions are in
`cleanroom/encoders/`.

### 7.5 Command-line contract for decoders under test

The tools of §7 run a decoder under test as

```
<decoder> decode <in.lz> <out.raw> [<as-type> [<palette.bin>]]
```

- `<as-type>` is the output type, as a number of §2.2 or its name as §2.2 writes it (`RGB32`);
  omitted, it is the stream's own type. A number or name that is not a type of §2.2 is an output
  type not offered: an error in the request. The tools of §7 write the number in decimal digits
  only, with no sign, leading zero or space. How a decoder reads other spellings is its own
  choice.
- `<palette.bin>` is the palette: 32-bit entries, little-endian. Every entry is used, however
  many; PLT1 uses only entries 0 and 1 (§4.3). A length that is not a multiple of 4 is an error in
  the request, whether or not the output type uses the palette. The tools of §7 give a palette
  only with a palette type, and only whole entries.
- `<out.raw>` receives the output of §4.3, rows in storage order (§4.2). RGB16 output is
  little-endian 16-bit values; XXXA output is 4-byte pixels whose first three bytes are 0.
- Exit status: 0 decoded; 1 stream rejected, with `reject <code> <offset>` (§6.4) on standard
  error; 2 error in the request (§4.4); 4 usage or I/O error. A refusal under a size limit (§2.5)
  is reported either as `reject size <offset>` with status 1, or as an error in the request.

> *Informative.* The reference driver `lzref` takes the same arguments, but only numbers for
> `<as-type>`. It exits 1 both for a rejected stream and for an error in the request, and 3 when
> an assertion fails (§6.2). It ignores a palette that the output type does not use, and drops a
> partial last entry.

---

## Annex A. Relation to FastLZ (informative)

The payload of §3 is the level 2 block format of FastLZ [FASTLZ], with four changes:

| | FastLZ level 2 | SPICE LZ |
|---|---|---|
| Unit | Byte | Byte, 2-byte RGB16 value, or 3-byte B, G, R pixel (§4.1) |
| Minimum match $k$ | 3 | 3, 2 or 1, by unit size |
| First byte | Its top 3 bits mark the level; the first item must be a literal run | No marker; the header gives everything |
| End | At the end of the input | When $N$ units are produced (§3.4); the input must then be exhausted |

The control byte, the 3-bit length field and its 255-continued extension, the 13-bit near
distance, the escape to a 16-bit far distance with its offset of 8191, and the bias of 1 on
distances and literal counts are FastLZ's. The header, the types, the units, the second payload of
RGBA, and the output conversions are SPICE's.

> FastLZ's source uses the same limits by name: 32 for the longest literal run, 8191 for the
> largest near distance, and $65535 + 8191 - 1 = 73\,725$, a bound its encoder keeps match
> distances below. The SPICE encoder keeps those limits, in units, so its farthest match is
> 73 724 units back (§3.3).

## Annex B. References and intellectual property (informative)

### B.1 References

| Key | Work | Pinned |
|---|---|---|
| [LZ77] | Jacob Ziv and Abraham Lempel, "A universal algorithm for sequential data compression", *IEEE Transactions on Information Theory* 23(3), pp. 337–343, May 1977 | DOI `10.1109/TIT.1977.1055714` |
| [LZ-REF] | spice-common, `https://gitlab.freedesktop.org/spice/spice-common`, commit `242a9d5148380758d613139873ab69d8a238166e`: `common/lz.c`, `lz.h`, `lz_common.h`, `lz_config.h`, `lz_compress_tmpl.c`, `lz_decompress_tmpl.c` | SHA-256 below |
| [FASTLZ] | Ariya Hidayat, FastLZ, `https://github.com/ariya/FastLZ`, commit `b1342dabcf5257ab303743c9332fe75e9147a011` (2024-08-02), `fastlz.c` and `LICENSE.MIT` | SHA-256 below |
| [LZ-CLIENT] | spice-common, as [LZ-REF]: `common/canvas_base.c`, the client's image path | SHA-256 below |
| [SPICE-HTML5] | spice-html5, `https://gitlab.freedesktop.org/spice/spice-html5`, commit `85262d0a4f9c0d9996575e0afa57d680fcf5bd6f` (2026-11-03): `src/lz.js`, `src/quic.js`, `src/spicetype.js`. LGPL-3.0-or-later. Read only for its limits | SHA-256 below |
| [LIBPNG] | libpng, `https://github.com/pnggroup/libpng`, commit `0fdef309cc33a24081943c2ae4096950426e0216` (2026-11-27), `png.c`, function `png_check_IHDR` | SHA-256 below |
| [LIBJPEG-TURBO] | libjpeg-turbo, `https://github.com/libjpeg-turbo/libjpeg-turbo`, commit `4b393201fb3e576ef401a903a5cceafa1a8e65c1` (2026-12-08), `src/jdmarker.c`, function `get_sof` | SHA-256 below |
| [QUIC-SPEC] | *SPICE QUIC image streams: decoder specification*, this repository, `spec/quic-decoder-spec.md` | — |
| [RFC2119] | S. Bradner, "Key words for use in RFCs to Indicate Requirement Levels", BCP 14, RFC 2119, March 1997 | — |

[LZ77] is identified by its DOI only: it is published behind a paywall, so no copy of it is kept
or hashed here, and none of this specification is taken from it.

| File | Git blob | SHA-256 |
|---|---|---|
| `common/lz.c` | `5d4fbd917b7602563ae5de064915d8a10516af25` | `81f4d8499b043f007c7a547eedb730eaf0e0a6beab5eace2bb258e1b39b6a39f` |
| `common/lz.h` | `388eda05f9735d111bf47b23c235e9acb7722c07` | `456c8bd4b24a7d7893556d446cd51bacfabf20c61919f5d9ea96406017d17ce4` |
| `common/lz_common.h` | `9b3905f109e579be57065442acc6ca12b421c9ad` | `5c73056e76de152c37a1717382d923450bed1f93cbab94bf9616be42d127b3ee` |
| `common/lz_config.h` | `b44fede8d49a4ba28739a4e95779315c7be8ff4e` | `742a5556575704d591818da24409e180f061c55392435779677f2a0792f0c223` |
| `common/lz_compress_tmpl.c` | `961976f36e1ac7eb490169d0aebf4a1988b59714` | `2d95f31ca34cddab6af90d9b99a73f808c6b82787eddc2c1b3bc44e759d58958` |
| `common/lz_decompress_tmpl.c` | `902039635a9950a7c7096008e0e7b2aa495b9c0a` | `06cdf3cdd53717d641408b8d2936910eed88e44aba260c861147ef52f12e7b3e` |
| `common/canvas_base.c` | `016b586daa5fbe144785670b3cecb45aa5a8cc32` | `a5807b9b11c55127c17632a2cfe612bd7546daeb71c892c87831813a2b2f3b89` |
| spice-html5 `src/lz.js` | `645756e36f77c172e3d5ea7878f53e53a997dc32` | `f8292313755793caf095e1634d7fb7cdd99e6b089aef7e352ddeebf15301db60` |
| spice-html5 `src/quic.js` | `2d84d442f7c7a2ea18e6dd33caa1e08f1de87c6f` | `1a710bc6eeb60565d016b5d6bfd70d49a7a1abe5e4b88aa9bed1f8da71cf8566` |
| spice-html5 `src/spicetype.js` | `8b2c398278df0c5fe69646bd0af9ea8254420e0d` | `79f68a17b16c20d1eb4eeb747a4b03464e409e9cb87e99d7c84dd1dfc4758bc0` |
| FastLZ `fastlz.c` | — | `44065d56055c1dcf6d8f1664369e769c40161953fc8a6b53325f837a9fc02013` |
| FastLZ `LICENSE.MIT` | — | `ac79d763e61494f8b0302d9b0f367c74a7e9d2d7b94270ec1f8dcfb0074da8d9` |
| libpng `png.c` | — | `f2588075b30e0a19467720d8572a1df77a3b8f2f21a7b7cf10ed2aa11ea7e934` |
| libjpeg-turbo `src/jdmarker.c` | — | `f1ea7316e9f05c99929bfc70afebecc505b76fa14836c425d60ad33179771033` |

### B.2 Intellectual property

The reference is LGPL-2.1-or-later, copyright Red Hat, and its LZ files carry the MIT notice of
FastLZ's author for the work they incorporate. This specification contains no code from either. It
contains no table or constant beyond the numbers of §2 and §3 that a decoder needs to interoperate.

The editor did not search patents for LZ beyond the search recorded in [QUIC-SPEC] Annex D.2. One
of the Red Hat patents listed there is, by its title, about compressing images with a shared
dictionary; that is closer to SPICE's GLZ format than to LZ, and its claims were not read. LZ77
was published in 1977 [LZ77] and FastLZ's format in 2005–2007. This is not a freedom-to-operate opinion.
