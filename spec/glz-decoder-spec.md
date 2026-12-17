# SPICE GLZ image streams: decoder specification

Draft 0.8, 2026-12-17.

**Editor.** Michał Papierski. The editor documents an existing format, and claims no rights in
the format or in the algorithm it is based on.

**Credits.** The GLZ format and its implementations, the encoder in the SPICE server and the
decoder in spice-gtk, are the work of the SPICE project developers (Red Hat, Inc. and
contributors). GLZ extends SPICE's LZ format [LZ-SPEC] with copies from earlier images. It keeps
LZ's items, and LZ's payload is the level 2 format of FastLZ, by Ariya Hidayat (Annex A). The
method, coding data as literals and copies of what has already been decoded, is that of Jacob Ziv
and Abraham Lempel [LZ77].

**Licence.** © 2026 Michał Papierski. This text is licensed under the Creative Commons Attribution
4.0 International licence (CC BY 4.0, `https://creativecommons.org/licenses/by/4.0/`). Under its
section 3(a)(1)(A)(i) the licensor designates the SPICE project developers and Ariya Hidayat, as
credited above, to receive attribution together with the editor. A reasonable credit is: "Based
on *SPICE GLZ image streams: decoder specification*, edited by Michał Papierski, CC BY 4.0. GLZ by
the SPICE project developers, based on LZ and FastLZ by Ariya Hidayat." The licence covers this
text only. It grants nothing in the format, the algorithm, or any patent (Annex B.2). The other
files of the repository this text comes from carry their own licences, listed in its `REUSE.toml`.

**Independence.** This specification is independent. It is not affiliated with or endorsed by
Red Hat, Inc., the SPICE project or the FastLZ project. "SPICE" is used only to name the protocol
the format belongs to.

**How it was made.** The analysis and the drafting were done with an AI assistant (Claude, by
Anthropic), under the editor's direction and review. The checks of §8 were run, not assumed.

**Patents.** The editor holds no patents. Red Hat holds a patent in force whose claims describe a
server that codes images by reference to images it sent before, and a client that decodes them.
Annex B.2 summarises it, and Red Hat's patent promise for open-source software.

| Part | Status |
|---|---|
| §1 Conventions, §2 Header, §3 Payload | Complete. Checked against the reference encoder and decoder on the 207-case corpus (§8.1). |
| §4 Sessions | Complete. Checked on the corpus, including images that arrive out of order, on hand-made sequences for each rule (§8.3), and on 200 000 reordered sessions against an independent decoder (§8.5). |
| §5 Output | Complete. Every output pair checked on the corpus; the reference decodes only to RGB32 and RGBA, which agree (§8.1). |
| §6 Use in SPICE, §7 Robustness | Complete. Checked against the reference on 307 222 edited sessions (§8.3): no stream that this specification accepts was decoded to a different output. |
| An independent decoder | Written: glz-py, in a clean room from draft 0.2, and brought up to draft 0.3. It agrees with the spec-side decoder on every test of §8.3 and §8.5 (§8.5). |
| An independent encoder | Written: enc-py's `glzenc.py`, in another clean room from draft 0.6. It copies only within each image (Annex B.2). The reference, glz-py and the spec-side decoder decode every session it codes from the corpus to the expected outputs (§8.5). |

Changes from draft 0.7: No change to which streams are accepted or to their output. This answers
questions raised while writing another independent decoder:

- §3.3 now says that a decoder reads all of a match's fields before the checks of §3.4 and §3.5.
  So a byte that a field needs and that is missing makes the stream `truncated`, even when the
  fields already read show that a check would fail. §7.4 gives the order of the checks within an
  item. `tools/glz_decode.py` and glz-py already did both.
- §5.2 no longer speaks of decoding XXXA into existing pixels. GLZ has no such decoding: every
  output goes to a buffer the decoder creates, as §5.3 and §8.4 already assumed.
- §8.4 says that the tools of §8 create `<out-dir>` before they run a decoder, and what a decoder
  does when it is missing.

Changes from draft 0.6: Editorial only. No change to which streams are accepted or to their
output. Two questions raised while writing an independent encoder are answered. §6.2 says how
the reference encoder counts its window and when $h$ is 0, and §4.4's note agrees with it. §8.1
says what the encoder numbers of the corpus's sessions stand for. §8.5 records the encoder, and
says that glz-py follows this draft. Annex B.1 says that the parts of the LZ specification this
one relies on also read the same in LZ draft 0.10, and cites LZ draft 0.6 by its release, now
that the repository keeps earlier drafts only as releases. Annex B.2 says how the encoder stays
clear of the claims it summarises.

Changes from draft 0.5: Editorial only. No change to which streams are accepted or to their
output. The repository now keeps each format's corpus and clean-room package in a folder of its
own; §8.1, §8.5 and Annex B.1 give the new paths, `corpus/glz/` and `cleanroom/glz/`. Annex B.1
says that the parts of the LZ specification this one relies on also read the same in LZ draft 0.9.
§8.5 says that glz-py follows this draft.

Changes from draft 0.4: Editorial only. No change to which streams are accepted or to their
output. §3.3 names the image-distance bytes of the $F = 1$ form, as it does for $F = 0$. Annex B.1
says where the copy of LZ draft 0.6 that it pins is kept, and that the parts of the LZ
specification this one relies on read the same in LZ draft 0.8. §8.5 says that glz-py follows this
draft.

Changes from draft 0.3: No change to which streams are accepted or to their output. §8.4 says
that each option comes once, that a decoder may take options of its own, and how a path that
begins with `--` is written, answering the clean-room implementer's ninth question. §8.5 records
glz-py brought up to draft 0.3.

Changes from draft 0.2: The eight questions of the clean-room implementer are answered (§8.5). One
rule is new: a decoder that waits resumes pending streams one at a time, in a queue (§4.5), because
the order can decide whether a stream is valid. The others state what the text left implicit: only
the mark's new value moves $R$, before pending streams resume (§4.4); the order of the checks of
§2.3, §4.2, §2.5 and §5.3 (§4.2); a retention refusal comes after the conditions of §4.3 (§4.6);
and the syntax and errors of the command line of §8.4. §8.5 records the independent decoder and its
results. The spec-side decoder follows the new rules, and gives the same result as before on every
test of §8.3.

Changes from draft 0.1: No normative change. §8.3 records the comparison with the reference on
edited sessions: the reference decoded no stream that this specification accepts to a different
output. §7.2 adds that the reference does not finish some sessions that this specification accepts
and the SPICE server does not send.

---

## 0. About this document

This document specifies the GLZ ("global LZ") lossless image stream used by the SPICE
remote-display protocol. A GLZ stream codes one image like an LZ stream [LZ-SPEC], with one
addition: a match may copy units from an earlier image of the same *session*, the sequence of
images that one encoder dictionary, shared by the display channels of a client, has coded.

The document aims to say everything needed to write an independent decoder that produces the same
output as the reference decoder (spice-gtk `src/decode-glz.c`, [GLZ-REF]) for every sequence the
reference encoder (the SPICE server's `server/glz-encoder*.c`, [GLZ-ENC]) produces. Which other
streams and sequences are valid is defined here, by the structure of the format (§2–§5), and not
by what the reference decoder happens to accept. The reference was compared with this
specification only as a check (§8); §7.3 says where it behaves differently. Where this document
says what an encoder in use does, or what limits were observed in SPICE, it is informative: it
describes the implementations of Annex B, not the format.

The key words MUST, MUST NOT, SHOULD and MAY are used as in RFC 2119 [RFC2119]. Sections and
notes marked *informative* add no requirements.

This document contains no source code from the SPICE server, spice-gtk, spice-common or FastLZ.
References in square brackets are listed in Annex B, which pins each one by the SHA-256 of its
files.

## 1. Conventions

### 1.1 Notation

$W$ and $H$ are the image width and height in pixels, $S$ the stride from the header, $T$ the
type, $N$ the number of units a pass codes (§2.4). $\mathit{id}$ is the image's id and $h$ its
window head distance (§2.1). $x \gg k$, $x \ll k$, $\mathbin{\&}$ and $\mathbin{|}$ are shifts
and bitwise operations on non-negative integers; $\lceil a/b \rceil$ is division rounding up.

All arithmetic here is on integers without bounds. A decoder MUST reach the results that exact
arithmetic gives: a value that would overflow a machine integer, such as a product of header
fields, a match length, or an id minus a distance, MUST NOT wrap around.

### 1.2 Bytes and words

A stream is a sequence of bytes. A *word* is 4 bytes read as an unsigned 32-bit integer, most
significant byte first (big-endian). A *long word* is 8 bytes read the same way as an unsigned
64-bit integer. Unlike LZ, no field is read as a signed value.

## 2. Header

### 2.1 Fields

A stream starts with a 33-byte header:

| Offset | Size | Field | Meaning |
|---|---|---|---|
| 0 | word | magic | `0x20205A4C`, as LZ |
| 4 | word | version | `0x00010001`, as LZ |
| 8 | byte | type $T$ and row order | Bits 0–3: the type (§2.2). Bits 4–7: the row order, 0 if rows are stored bottom row first, 1 if top row first |
| 9 | word | width $W$ | Pixels per row |
| 13 | word | height $H$ | Rows |
| 17 | word | stride $S$ | Bytes per row of the encoder's input |
| 21 | long word | $\mathit{id}$ | The image's id in its session (§4) |
| 29 | word | $h$ | Window head distance: how far back, in ids, this image's copies from other images may reach (§4.3) |

The payload starts at offset 33.

### 2.2 Types

The types are LZ's [LZ-SPEC, §2.2]:

| $T$ | Name | Pixel | Unit (§3.1) | $S$ |
|---|---|---|---|---|
| 1 | PLT1_LE | 1-bit index, low bit first | byte: 8 pixels | $\lceil W/8 \rceil$ |
| 2 | PLT1_BE | 1-bit index, high bit first | byte: 8 pixels | $\lceil W/8 \rceil$ |
| 3 | PLT4_LE | 4-bit index, low nibble first | byte: 2 pixels | $\lceil W/2 \rceil$ |
| 4 | PLT4_BE | 4-bit index, high nibble first | byte: 2 pixels | $\lceil W/2 \rceil$ |
| 5 | PLT8 | 8-bit index | byte: 1 pixel | $W$ |
| 6 | RGB16 | x1r5g5b5 | 2 bytes | $2W$ |
| 7 | RGB24 | B, G, R | 3 bytes | $3W$ |
| 8 | RGB32 | B, G, R, unused | 3 bytes | $4W$ |
| 9 | RGBA | B, G, R, A | 3 bytes, then 1 (§3.1) | $4W$ |
| 10 | XXXA | alpha only | byte | $4W$ |
| 11 | A8 | 8-bit alpha | byte | $W$ |

Types 1–5 are the *palette types*; for them $p$ is the number of pixels per byte: 8, 8, 2, 2, 1.

> *Informative.* The SPICE server GLZ-encodes only RGB16, RGB24, RGB32 and RGBA images (§6.2).
> Its encoder also takes the palette types. No implementation produces or decodes XXXA or A8 GLZ
> streams; they are defined here as LZ defines them, so that GLZ covers the types LZ covers.

### 2.3 Header validation

A decoder MUST reject the stream if any of these holds. When several hold, the first in this
order is the one reported (§7.4):

1. fewer than 33 bytes are available;
2. magic is not `0x20205A4C`;
3. version is not `0x00010001`;
4. $T$ is not between 1 and 11;
5. the row order is neither 0 nor 1;
6. $W = 0$ or $H = 0$;
7. for a palette type: $S \ne \lceil W/p \rceil$;
8. for any other type: $S \ne W \cdot b$, where $b$ is 2 for RGB16, 3 for RGB24, 4 for RGB32,
   RGBA and XXXA, and 1 for A8.

$\mathit{id}$ and $h$ take any value here; §4 says which ids a session accepts.

> *Informative.* The reasons for the rules:
>
> - Rules 1–4 follow from the format: a stream must hold its header and identify itself as
>   version 1.1 of a known type.
> - Rule 5: the encoder writes 0 or 1. Other values have no meaning, and a decoder that accepted
>   them would have to choose one; rejecting them leaves the 4 bits free for a later version.
> - Rules 6–8 are LZ's [LZ-SPEC, §2.3], for the same reasons: an image with no pixels has nothing
>   to draw, a palette row of $W$ pixels needs $\lceil W/p \rceil$ bytes, and for the other types
>   the stride carries nothing beyond $W$.
> - The format sets no upper limit on the image size; a decoder may apply one (§2.5).

### 2.4 Passes and unit counts

$$N = \begin{cases} S \cdot H & \text{for a palette type,}\\ W \cdot H & \text{otherwise.}\end{cases}$$

An RGBA payload has two *passes*, each coding $N$ units: the colour pass and then the alpha pass.
Every other type has one pass. By §2.3, $N \ge 1$.

### 2.5 Size limits

The format puts no upper limit on the image size beyond the range of the header's fields. A decoder
MAY refuse a stream whose image is larger than a limit it documents, on $W \cdot H$, on $N$, or on
the size of its output. Such a refusal says that this decoder will not decode the image, not that
the stream is invalid. A decoder that applies a limit SHOULD check it right after the header and
§4.2, before it allocates anything for the image, and SHOULD let its caller set a smaller one. It
reports the refusal with the code `size` (§7.4); the image's id is then *failed* (§4.2).

> *Informative.* Limits observed in SPICE:
>
> | Implementation | Limit |
> |---|---|
> | SPICE server [GLZ-ENC] | It GLZ-encodes an image only if $W \cdot H$ is less than the client's window (§6.2), and refuses a window over $2^{25}$ pixels. So no GLZ image it sends has $W \cdot H \ge 2^{25}$. |
> | spice-gtk [GLZ-CLIENT] | It asks for a window of 3 145 728 to 16 777 216 pixels, so the server sends it no GLZ image of $2^{24}$ pixels or more. Its decoder applies no limit of its own. |
>
> A SPICE client knows the window $w$ it asked for. Refusing $W \cdot H \ge w$ refuses nothing the
> SPICE server sends it (§6.3). `tools/glz_decode.py` refuses $W \cdot H > 2^{25} - 1$ (§8.2).

## 3. Payload

### 3.1 Units

| Type | Unit | Bytes in a literal run |
|---|---|---|
| Palette types, XXXA, A8, the alpha pass of RGBA | 1 byte | the byte |
| RGB16 | a 16-bit value $v$ | $v \gg 8$, then $v \mathbin{\&} 255$ |
| RGB24, RGB32, the colour pass of RGBA | 3 bytes | B, G, R |

A palette unit is a byte of packed indices for $p$ pixels (§2.2). Copies (§3.4, §3.5) copy whole
units. A unit of 1, 2 or 3 bytes has the *length bias* $\beta = 2$, 1 or 0.

> *Informative.* These are LZ's units [LZ-SPEC, §4.1]. The reference encoder ignores bit 15 when it
> compares RGB16 units, so a copy may carry a different bit 15 from the encoder's input; x1r5g5b5
> does not use it, and the RGB32 output (§5.2) does not depend on it.

### 3.2 Items

Each pass is a sequence of *items*. Each starts with a control byte $c$. Decoding a pass keeps the
list of units it has produced; let $n$ be its length.

If $c < 32$, the item is a *literal run* of $m = c + 1$ units (1 to 32). The decoder MUST reject
the stream if $n + m > N$. Otherwise it reads the $m$ units, each as the bytes of §3.1, and
appends them.

### 3.3 Matches

If $c \ge 32$, the item is a *match*. Its fields are read in this order:

1. Length field: $\ell = c \gg 5$, from 1 to 7. If $\ell = 7$, read bytes and add each to $\ell$,
   until one is less than 255 (that one is added too).
2. $F = (c \gg 4) \mathbin{\&} 1$, and $o = c \mathbin{\&} 15$.
3. Read a byte $b_1$: $o \mathrel{+}= b_1 \ll 4$.
4. Read a byte $b_2$. Let $k = b_2 \gg 6$, from 0 to 3, the number of image-distance bytes.
5. If $F = 0$: read $k$ bytes $x_0, \ldots, x_{k-1}$, and
   $D = (b_2 \mathbin{\&} 63) + \sum_{i<k} x_i \ll (6 + 8i)$.
6. If $F = 1$: $o \mathrel{+}= (b_2 \mathbin{\&} 31) \ll 12$; read $k$ bytes $x_0, \ldots, x_{k-1}$,
   and $D = \sum_{i<k} x_i \ll 8i$; then, if $(b_2 \gg 5) \mathbin{\&} 1 = 1$, read one more byte
   $y$ and $o \mathrel{+}= y \ll 17$.

A decoder reads all of these fields before it applies the checks of §3.4 or §3.5. A byte that a
field needs and that is not present makes the stream truncated (§3.6), even when the fields
already read show that a check would fail.

The match length is $L = \ell + \beta$ (§3.1). $D$ is the *image distance*: 0 for a copy within
this image (§3.4), more for a copy from image $\mathit{id} - D$ (§3.5).

> *Informative.* $o$ is less than $2^{12}$ when $F = 0$, and less than $2^{25}$ when $F = 1$. $D$
> is less than $2^{30}$ when $F = 0$ and less than $2^{24}$ when $F = 1$. A value can be coded in
> more than one form, and every form is valid. The reference encoder writes the shortest: $F = 0$
> when $o < 2^{12}$, the last byte $y$ only when $o \ge 2^{17}$, and the fewest distance bytes. It
> references at most $2^{24} - 1$ images back.

### 3.4 Copy within the image

If $D = 0$, the copy distance is $d = o + 1$. The decoder MUST reject the stream if $d > n$ (the
copy would start before the first unit of the pass), and then if $n + L > N$. Otherwise it appends
$L$ units, the $i$-th of which ($i = 0, 1, \ldots$) is a copy of unit $n - d + i$ of the list as it
stands when that unit is appended. So a copy may overlap its own output: with $d = 1$ it repeats
the last unit $L$ times.

### 3.5 Copy from another image

If $D > 0$, the decoder MUST reject the stream if $D > h$ or $D > \mathit{id} - b$, where $b$ is the
session's base id (§4.1), and then if $n + L > N$. Otherwise the match names image
$x = \mathit{id} - D$, which §4.3 resolves. If §4.3 lets the copy proceed, the decoder appends units
$o$ to $o + L - 1$ of the same pass of image $x$ (the colour pass from the colour pass, the alpha
pass from the alpha pass).

### 3.6 End

After each item, if $n = N$ the pass ends; the alpha pass of RGBA starts with its own first control
byte. After the last pass, the decoder MUST reject the stream if any bytes remain. A byte needed
by an item and not present is a truncated stream, which MUST be rejected.

> *Informative.* As in LZ, nothing in a GLZ stream marks its end: the header fixes $N$ and the
> stream ends with the item that completes it. Bytes left over mean that the header and the
> payload do not match. The reference decoder is given no length, so it cannot see them (K2,
> §7.3); in SPICE the length is known (§6.1).

## 4. Sessions

### 4.1 Sessions and ids

A decoder decodes the streams of a *session* in the order they arrive, and keeps state between
them. Each stream's $\mathit{id}$ names its image within the session. The session has a *base id*
$b$, the first id it can contain: 0 for a new session (§6.3).

### 4.2 The state of an id

An id is *received* when a stream with that id meets §2.3 and is accepted by this rule: a decoder
MUST reject a stream whose $\mathit{id} < b$, or whose id has already been received in the session,
with the code `id`; such a stream changes nothing in the session.

A received id is then *pending* while its stream is being decoded, and becomes *settled* when the
stream completes:

- *stored*, when the stream is decoded: the decoder keeps the image's type, $W$, $H$, $S$, and the
  units of each pass;
- *failed*, when the stream is rejected after its header (§3, §4.3), or refused (§2.5, §4.6), or
  its request is in error (§5.3).

A decoder applies the checks to a stream in this order, and reports the first that fails: §2.3
(the header), this section's rule (`id`), a size limit (§2.5), the request (§5.3), then the
payload (§3, with §4.3 for copies from other images).

### 4.3 Resolving a copy from another image

For a match of §3.5 that names image $x$, the decoder applies these conditions in order:

1. If $x < R$, the session's release bound (§4.4), the decoder MUST reject the stream
   (`ref-released`).
2. If $x$ is not settled, the copy is *pending* (§4.5).
3. If $x$ is failed, the decoder MUST reject the stream (`ref-missing`).
4. If $x$ is stored with a type other than $T$, the decoder MUST reject the stream (`ref-type`).
5. If $o + L$ is greater than $x$'s unit count $N$ (§2.4), the decoder MUST reject the stream
   (`ref-past-end`).

Otherwise the copy proceeds (§3.5).

> *Informative.* Condition 4 follows from the units: units of different types are not the same
> thing (an RGB16 unit is 15 bits of colour, a palette unit a byte of indices), and RGB24 and RGB32
> are different types even though their units are both B, G, R. The reference encoder copies only
> from images of the same type. A palette image may copy from a palette image of its type whose
> palette is different: the copy is of units, that is, of indices, and each image's output uses its
> own palette (§5.2).

### 4.4 Release

The session's *mark* $m$ is the largest id such that every id from $b$ to $m$ is settled, or
$b - 1$ if $b$ is not settled. Its *release bound* $R$ starts at $b$. Whenever $m$ grows, $R$
becomes the larger of $R$ and $m - h_m$, where $h_m$ is the $h$ of image $m$'s header. When $m$
grows by several ids at once, only its new value counts: the ids it passes over do not move $R$.
$R$ moves as part of the settling that made $m$ grow, before any stream pending on the settled id
resumes (§4.5). Images with ids below $R$ are *released*: a copy from one is rejected (§4.3), so a
decoder MAY free their memory, and SHOULD do so. A decoder MUST keep every stored image with id at
least $R$, except under a retention limit (§4.6).

> *Informative.* The encoder keeps a window of recent images and copies only from images in it.
> When it codes image $j$, $h_j$ is $j$ minus the id of the oldest image left in the window, or 0
> if none is left: the window was empty, as before a session's first image, or had to be emptied
> (§6.2). The window's oldest image only moves forward, so once image $m$ has
> been coded, no later image copies from below $m - h_m$. Images arrive out of order when they come
> on different display channels (§6.2), so an image with an id below $m$ may still be on its way;
> once every id up to $m$ has arrived, none can be, and the bound is safe. The reference decoder
> applies the same rule to the images it has decoded. In SPICE the images from $R$ to $m$ are in
> the window of image $m$, so in a session where images arrive in order, what a decoder keeps is at
> most the window the client asked for (§6.2).

### 4.5 Pending copies

A copy whose image $x$ is not settled is pending. The decoder either waits, or rejects the stream
with `ref-missing`.

A decoder that waits suspends the stream at that item and goes on with the other streams of the
session. When $x$ is stored it resumes the stream, applying §4.3 again from condition 1; when $x$
fails, it rejects the stream (`ref-missing`), without applying condition 1 again. It MUST bound the
wait: it rejects the stream with `ref-missing` when the session ends with $x$ unsettled, and MAY do
so sooner, after a time or a number of streams it documents. A stream rejected while pending is
failed (§4.2), and a stream pending on it is then rejected in turn.

Pending streams resume in this order. The decoder keeps one queue. When an id settles, the
streams pending on it join the end of the queue, in the order they arrived in the session. The
decoder takes the stream at the head of the queue, resumes or rejects it as above, and runs it
until it completes or is pending again before it takes the next. A stream that completes settles
its own id, and the streams pending on that id join the queue behind those already in it. At the
end of the session, the pending streams are rejected one at a time, the earliest to arrive first,
and the queue is run after each. The order matters: each settling can move $R$ (§4.4), and with it
whether a stream that resumes later passes condition 1.

The reported rejection is the first condition, in item order, that the stream fails. A decoder MAY
reject a stream that has a pending copy without waiting when a later item fails a condition that
needs no other image (§3.2–§3.6, and the first conditions of §3.5); it then reports that item.

> *Informative.* In SPICE a decoder has to wait: one display channel may receive an image that
> copies from an image still in transit on another (§6.2). The reference waits until the image
> arrives, without a limit of its own. A copy cannot wait for an image with a higher id, since
> $D \ge 1$, so waiting cannot form a cycle. A queue, rather than resuming a stream as soon as its
> image settles, keeps a decoder's stack bounded however long a chain of pending streams grows. The
> reference driver does not wait (§8.4), so it cannot show an order; the SPICE server does not send
> sessions where the order decides anything, since its $j - h_j$ never decreases.

### 4.6 Retention limit

A decoder MAY bound the memory it keeps for stored images, at a limit it documents. When the limit
is passed, it frees stored images, lowest id first. A copy from an image freed this way is refused
with the code `window` (§7.4) if it meets conditions 1 to 5 of §4.3; a decoder that frees an
image keeps its type and unit count for those conditions. Like a size limit, the refusal says that
this decoder no longer has the image, not that the stream is invalid. The refused stream is failed
(§4.2).

> *Informative.* A session where some id never settles, because its stream is lost or very late,
> keeps $m$ and so $R$ from moving, and a decoder without a retention limit then keeps every image
> that follows. A SPICE client can set the limit from the window it asked for (§6.3).

## 5. Output

### 5.1 Rows

The units of a pass form rows in storage order: $S$ units per row for palette types, $W$ for the
others. If the row order is 0, the first stored row is the bottom row of the image. The output
keeps the rows in storage order, as LZ's does [LZ-SPEC, §4.2]; a decoder SHOULD return the row
order with it. For palette types each row holds $S \cdot p$ pixel indices, of which the first $W$
are the image's; converted output keeps all of them.

### 5.2 Output types

A decoder is asked for an *output type* for each stream; for RGB32 output from a palette type it is
also given the image's palette. The output pairs are LZ's [LZ-SPEC, §4.3]:

| Stream type | Output type | Output, per unit |
|---|---|---|
| Palette type | the same | The unit's byte. $N$ bytes. |
| Palette type | RGB32 | For each of its $p$ indices $i$ in the order of §2.2: entry $e$ of the palette as the 4 bytes $e \mathbin{\&} 255$, $(e \gg 8) \mathbin{\&} 255$, $(e \gg 16) \mathbin{\&} 255$, 0. For PLT1_LE and PLT1_BE, $e$ is entry $i$; for PLT4 and PLT8, entry $i \bmod P$, where $P \ge 2$ is the number of entries. |
| RGB16 | RGB16 | $v$ as a 16-bit value. |
| RGB16 | RGB32 | $\mathrm{x}(v \mathbin{\&} 31)$, $\mathrm{x}((v \gg 5) \mathbin{\&} 31)$, $\mathrm{x}((v \gg 10) \mathbin{\&} 31)$, 0, where $\mathrm{x}(c) = (c \ll 3) \mathbin{\|} (c \gg 2)$. |
| RGB24 | RGB24 | B, G, R. |
| RGB24, RGB32 | RGB32 | B, G, R, 0. |
| RGBA | RGBA | B, G, R from the colour pass, then A from the alpha pass. |
| XXXA | XXXA | 0, 0, 0, then the unit. |
| A8 | A8 | The unit. |
| A8 | RGB32 | 0, 0, 0, then the unit. |

The output of an image depends only on its own units and its own palette. It always goes to a
buffer the decoder creates: GLZ has no decoding into existing pixels. No carrier of §6.1 asks for
it, and the reference decoder does not decode XXXA at all (§7.3, K4).

### 5.3 Errors in the request

A decoder SHOULD offer the pairs of §5.2. Asking for an output type the decoder does not offer for
the stream's type, or for RGB32 from a palette type without a palette of at least 2 entries, is an
error in the request, not a property of the stream. A decoder reports it after §2.3, §4.2 and a
size limit (§2.5), and before it reads the payload; it writes no output, and the image's id is
failed. The image is not stored, because a decoder cannot tell whether a later request will be in
error too, and the session's state must not depend on that.

## 6. Use in SPICE

### 6.1 Carriers (informative)

Image descriptors of type `SPICE_IMAGE_TYPE_GLZ_RGB` (102) carry a GLZ stream and its length
(`SpiceLZRGBData`: `data_size` and the data). Descriptors of type `SPICE_IMAGE_TYPE_ZLIB_GLZ_RGB`
(107) carry it compressed with zlib [RFC1950] (`SpiceZlibGlzRGBData`: `glz_data_size`, the length
of the GLZ stream; `data_size`; and the zlib data). Neither carries a palette.

### 6.2 The dictionary and the window (informative)

What the SPICE server [GLZ-ENC] and spice-gtk [GLZ-CLIENT] do:

- **Dictionaries.** Each display channel sends `SpiceMsgcDisplayInit` with a
  `glz_dictionary_id` and a `glz_dictionary_window_size` in pixels. The server keeps one
  dictionary for all display channels of a client that send the same `glz_dictionary_id`, so the
  images of one session come on several channels and may arrive out of order. spice-gtk sends
  `glz_dictionary_id` 1 on every display channel, and keeps one decoder window for its whole
  session, cleared when it connects.
- **Window.** spice-gtk asks for a window of half the guest's video memory, within 12 to 64 MiB,
  divided by 4: 3 145 728 to 16 777 216 pixels. The server fails the init if the window is over
  $2^{25}$ pixels. An image counts $W \cdot H$ pixels if it is RGB16, RGB24, RGB32 or RGBA (once,
  not once a pass). A palette image counts $\lceil W/p \rceil \cdot p \cdot H$: the encoder codes
  one when it is given one, although the server never gives it one. Before coding an image, the
  dictionary drops its oldest images, one at a time, while the images it keeps and the new one
  together count more pixels than the window. The new image then joins the window. Images of
  every type count, although copies come only from images of the same type. If no image is left,
  $h$ is 0 (§4.4), as it is for the first image of a session. An image that counts more than the
  window is an error in the encoder. When the encoder is given an image in several segments of
  rows, it counts each segment as its share of the image's pixels, rounded down, so the total it
  compares can be a few pixels less than the sum of the images' counts.
- **Ids.** The dictionary numbers images 0, 1, 2, … in coding order, across all channels that
  share it. After a migration the new server's dictionary continues from the last id.
- **Types.** The server GLZ-encodes only RGB16, RGB24, RGB32 and RGBA bitmaps, and only if
  $W \cdot H$ is less than the window. Its encoder copies only from images of the same type, and
  writes the shortest forms (§3.3).
- **zlib.** When its zlib wrapping is enabled, the server sends ZLIB_GLZ_RGB if the GLZ stream is
  at least 100 bytes and zlib makes it smaller.
- **Palettes.** No palette is sent with a GLZ image, and spice-gtk's decoder is given none. Its
  source says why: one byte string means different colours under different palettes. This
  specification defines palette types anyway, with copies of units (§4.3), for decoders used
  outside SPICE.

### 6.3 Client requirements

A client cannot rely on the server to send only valid streams. So:

1. A client MUST decode all GLZ images of a dictionary in one session (§4.1): the images of every
   display channel that sent the same `glz_dictionary_id`. A new dictionary's session has base id
   0.
2. A client MUST treat a stream that a decoder rejects or refuses, or a request in error, as a
   failed image: it draws nothing from the stream, and it carries on with the rest of the session.
   A malformed image MUST NOT end the client.
3. The stream's width and height MUST equal the descriptor's, and its type MUST be RGB16, RGB24,
   RGB32 or RGBA, the types a GLZ descriptor can carry without a palette. Otherwise the image
   fails, and if its header met §2.3 its id is failed in the session (§4.2), so that the session's
   mark can move on.
4. For ZLIB_GLZ_RGB, the zlib data MUST inflate to exactly `glz_data_size` bytes, which are the GLZ
   stream; otherwise the image fails. A client SHOULD check `glz_data_size` against its limits
   before it inflates.
5. A client that waits for pending copies (§4.5) MUST NOT stop decoding the other display
   channels while it waits, and SHOULD fail a pending image when the channel the awaited image would
   come on is closed.
6. A client SHOULD apply a size limit (§2.5) no larger than the window $w$ it asked for, refusing
   $W \cdot H \ge w$, and a retention limit (§4.6). A limit of a small multiple of $w$ leaves room
   for images that arrive ahead of a late one.
7. A failed image leaves the destination as it was. A client MAY log the reason.

> *Informative.* Rule 3 keeps a session's state moving when a server sends a stream the client
> will not draw: a failed id settles, a missing one does not. Rule 6 bounds what a server can make
> a client allocate: one image is at most $w$ pixels, and the images kept are those of the window.

## 7. Robustness

### 7.1 Requirements

A stream is valid if and only if it meets §2.3, §3 and §4.2, and every copy from another image
proceeds under §4.3, given the session's state when it is decoded. A decoder MUST reject every
stream that is not valid, MUST NOT reject a valid stream except under a size limit (§2.5) or a
retention limit (§4.6), and MUST NOT read or write outside the stream, the images it keeps, or the
output it was asked for, whatever the streams of the session contain.

### 7.2 The reference decoder (informative)

As with the reference decoders of QUIC and LZ, the reference GLZ decoder relies on the server: it
checks the magic and the version, and few of the other conditions of §2–§4. It reports a problem as
a GLib warning, and has no way to tell its caller that a stream failed. On some streams that this
specification rejects, it does not fail cleanly. On some sessions that this specification accepts,
which the SPICE server does not send, it does not finish (§8.3). Those cases are not described
here.

### 7.3 Where the reference decoder differs (informative)

This section is for testing a decoder against the reference. In the checks of §8, every image the
reference decoded from the corpus matched this specification's output (§8.1).

| Key | Stream or sequence | Reference | This specification |
|---|---|---|---|
| K1 | Row order 2 to 15 | Taken as top-down | Rejected (§2.3 rule 5) |
| K2 | Bytes after the last pass | Not seen: the reference is given no length | Rejected (§3.6) |
| K3 | Palette types | Decoded only to RGB32, and a copy from another image copies its decoded colours. With the same palette in both images the result is the same; with different palettes it is not | Copies of units; each image's output uses its own palette (§4.3, §5.2) |
| K4 | XXXA and A8 | Not decoded | Defined as in LZ (§2.2) |
| K5 | A copy from an image of another type | Copies that image's decoded pixels | Rejected (§4.3 condition 4) |
| K6 | The first image to arrive is not the session's first id | Decoded correctly, with a warning | Decoded (§4) |
| K7 | Other malformed streams and sequences | See §7.2 | Rejected (§2–§4) |

The reference encoder produces none of K1, K2, K5 or K7. K3 and K4 arise only outside SPICE (§6.2).
K6 happens when the session's first images come on different channels.

### 7.4 Reason codes and positions

A decoder SHOULD report each rejection with one of these codes and a byte offset in the stream:

| Code | Condition | Offset |
|---|---|---|
| `truncated` | A byte the header or an item needs is not there (§2.3 rule 1, §3.6) | 0 for the header; otherwise the item's control byte, or the stream's length if the control byte itself is missing |
| `magic`, `version`, `type`, `order` | §2.3 rules 2, 3, 4, 5 | 0, 4, 8, 8 |
| `empty` | §2.3 rule 6 | 9 if $W = 0$, else 13 |
| `stride` | §2.3 rules 7 and 8 | 17 |
| `id` | §4.2: an id below $b$, or already received | 21 |
| `size` | A size limit the decoder applies (§2.5); a refusal | 9 |
| `literal-past-end` | §3.2 | The item's control byte |
| `match-before-start` | §3.4, $d > n$ | The item's control byte |
| `match-past-end` | §3.4 or §3.5, $n + L > N$ | The item's control byte |
| `ref-distance` | §3.5, $D > h$ or $D > \mathit{id} - b$ | The item's control byte |
| `ref-released` | §4.3 condition 1 | The item's control byte |
| `ref-missing` | §4.3 condition 3, or §4.5 | The item's control byte |
| `ref-type` | §4.3 condition 4 | The item's control byte |
| `ref-past-end` | §4.3 condition 5 | The item's control byte |
| `window` | A retention limit the decoder applies (§4.6); a refusal | The item's control byte |
| `trailing` | §3.6 | The first byte after the last pass |

Within an item, the checks come in the order of §3:

- A literal run is checked against $N$ before its units are read (§3.2). A run that passes $N$ is
  `literal-past-end`, even if its units are cut short.
- All of a match's fields are read before it is checked (§3.3). A match cut short is `truncated`.
  A copy within the image is then checked for $d > n$, then $n + L > N$ (§3.4); a copy from
  another image for $D$, then $n + L > N$ (§3.5), then the conditions of §4.3.

## 8. Conformance

### 8.1 Corpus

The corpus (`corpus/glz/`) has 207 cases, made by `harness/glz/gen_corpus.py` with the reference
encoder (`glzref encode`, built by `harness/glz/build.sh`). A case is a session: up to 302 images
coded through one dictionary. The cases cover every type, both row orders, sizes from $1 \times 1$
up to $256 \times 521$ and $1000 \times 3$, single images, repeated and scrolling images, images
with a changed rectangle, three encoders sharing one dictionary (in coding order, and with
neighbouring images swapped where neither copies from the other), small windows that the head moves
through, offsets of $2^{17}$ units and more both within an image and into another one, copies 300
and 301 images back, matches of 131 070 units, input fed to the encoder in segments of 1 to 7 rows,
palette images whose palettes differ, and palettes shorter than their type's index range. In all,
the streams hold 1 470 copies from other images and 40 179 copies within an image.

The XXXA and A8 cases are made from encoder output, since no encoder produces them: A8 from PLT8
cases, whose payloads are the same one-byte units, by changing the type; XXXA from RGBA cases, by
keeping only the alpha pass.

Each case is a directory: for image $k$, `<k>.glz` (the stream), `<k>.raw` (the encoder's input,
rows in storage order; for the XXXA and A8 cases, the input of the case they were made from) and,
for palette types, `<k>.pal` (32-bit little-endian entries). `manifest.json` lists for each case
the arrival order and, for each image, its header fields and the SHA-256 of its output for each
output type of §5.2 that the type has: 1 038 outputs. For each image it also gives the number
of the session's encoder that coded it: 0 when the session has one encoder, and 0 to 2 in the
six cases with three. No rule of §2–§5 depends on that number. A stream names its image by id
and its sources by image distance, and an image may copy from an image that another of the
session's encoders coded: the six cases hold 140 such copies. The number stands for the display
channel an image came on (§6.2). It matters only to the order in which a session's streams can
arrive, and an encoder under test may ignore it. GLZ is lossless, so the expected outputs are
computed from the encoder's input. The one exception is RGB16 input with bit 15 set at random,
for which only the RGB32 output is listed (§3.1). RGB16 output is stored as little-endian 16-bit
values.

The reference decoder (`glzref decode`) decoded each case in its arrival order. It decoded 633
images, and its output matched the expected RGB32 or RGBA output for every one. For 3 of them,
the first image of a reordered case, it logged a warning (K6). The other 121 were not given to it:
88 are XXXA or A8 (K4), 9 are in cases whose palettes differ (K3), and 24 are palette images laid
out in ways the SPICE server never sends (§7.2). `manifest.json` records which is which.

### 8.2 Spec-side decoder

`tools/glz_decode.py`, written from this specification, decodes every case to all 1 038 manifest
hashes (`python3 -I tools/glz_decode.py check corpus/glz`). Its size limit (§2.5) is SPICE's,
$W \cdot H \le 2^{25} - 1$. It waits for pending copies until the end of the list it is given,
resumes them in the order of §4.5, and applies no retention limit.

### 8.3 Malformed streams and sequences

Hand-made sequences give each code of §7.4 except `window` (which this decoder never reports), a
copy that waits for a later image and then proceeds, and a copy that fails because the image it
waits for fails.

`tools/glz_fuzz.py` compares `tools/glz_decode.py` (§8.2) with the reference on edited sessions.
A test starts from a corpus case of RGB types with at most 12 images, every one of which the
reference decoded to the expected output (§8.1). The case is cut after one of its images in
arrival order. Then either the last stream is edited, or the sequence is: an image dropped, the
last two swapped, an image repeated, or an id or a head distance changed. Both decoders decode the
test's streams in order, and only the last stream's result is compared. Where this specification
accepts the stream, the reference must give the same output; otherwise the test is a mismatch. A
reference that has not finished after 5 s is stopped. A stream whose header asks for more than
$2^{25}$ pixels is not given to the reference. The runs were made on Linux x86_64 (Ubuntu 24.04,
32 cores). The reference was built by `harness/glz/build.sh` with GCC 13.3, from the revision of
Annex B.1.

| Run | Edits | Tests | Accepted | Rejected |
|---|---|---|---|---|
| `probes` | For every cut: the stream as it is, and with a byte appended. For the last stream of a case, and for every stream of a case of up to 3 images: every truncation and every bit flip (sampled in longer streams); boundary values of the id, head distance, width, height and stride; every other value of byte 8; dropping the first or the previous image; swapping the last two; repeating the previous one | 107 222 | 27 419 | 79 803 |
| `fuzz` | 200 000 iterations, seed 1, on cases whose streams are at most 4 096 bytes. In 1 test in 20 an earlier image is dropped, and in 1 in 20 the last two are swapped. Then 1 to 5 random edits of the last stream: bit flips, byte changes, special byte values, insertions of random bytes or of bytes from the case's streams, deletions, truncations, and changes of $-3$ to $+3$ to either 32-bit word of the id or to the head distance | 200 000 | 18 056 | 181 944 |

`make glz-probes` and `make glz-fuzz` run them; the fuzz run's iterations and seed are the
Makefile's defaults. They took about 34 and 117 minutes.

Neither run found a mismatch. Of the tests this specification accepts, the reference decoded
21 197 (probes) and 13 867 (fuzz) to the same output. It did not finish the other 6 222 and 4 189
within 5 s. Each of those was examined, and each is a session whose ids or head distances the
SPICE server does not send (§7.2).

#### 8.3.1 Rejected streams

For the streams this specification rejects, the table below gives what the reference did, by reason
code, for both runs together. "Accepted" means the reference returned an image; "with a warning"
means it also logged a GLib warning. "No output" means it failed or was stopped. "Not given" means
the header asked for more than $2^{25}$ pixels. On these streams the reference's result can differ
between runs of the same test (failed in one run, stopped in another), so the counts are those of
the runs above; this specification's results do not change.

| Code (§7.4) | Accepted, no warning | Accepted, with a warning | No output | Not given |
|---|---|---|---|---|
| `truncated` | 12 573 | 26 230 | 21 952 | 2 642 |
| `magic` | — | 2 489 | 8 550 | 6 970 |
| `version` | — | 2 358 | 7 755 | 5 584 |
| `type` | — | — | 9 745 | 673 |
| `order` | 3 954 | 10 473 | 3 241 | 513 |
| `empty` | — | — | 2 892 | — |
| `stride` | 6 111 | 9 418 | 7 389 | 8 016 |
| `id` | 108 | 1 002 | 886 | 12 |
| `size` | — | — | — | 3 033 |
| `literal-past-end` | — | 1 988 | 494 | — |
| `match-before-start` | — | 16 385 | 2 816 | — |
| `match-past-end` | — | 3 512 | 366 | — |
| `ref-distance` | 407 | 49 906 | 7 610 | — |
| `ref-released` | — | 1 | — | — |
| `ref-missing` | 32 | 5 359 | 3 461 | — |
| `ref-type` | 104 | 336 | 30 | — |
| `ref-past-end` | 231 | 488 | 32 | — |
| `trailing` | 2 213 | 471 | 936 | — |
| All | 25 733 | 130 416 | 78 155 | 27 443 |

The reference accepted 25 733 of these streams without a warning. They include K1 (`order`) and
K2 (`trailing`), and streams that break rules the reference does not check (§7.2).

### 8.4 Command-line contract for decoders under test

The tools of §8 run a decoder under test as

```
<decoder> decode [--base <id>] <list> <out-dir>
```

- `<list>` is the session: one stream a line, in arrival order, as `<stream> [<as-type>
  [<palette>]]`, separated by white space. A line of white space only is skipped, and takes no
  number. A line of more than three fields is a usage error. Paths are relative to the decoder's
  current directory.
- `<as-type>` is the output type, as a number of §2.2 in decimal digits or its name in any case;
  omitted, it is the stream's own type. A token that names no type is an error in the request.
- `<palette>` is a file of 32-bit little-endian entries. A length that is not a multiple of 4 is
  an error in the request, even when the output type does not use the palette; a palette the
  output type does not use is otherwise ignored.
- `--base` sets the session's base id; it is 0 by default. Its value is in decimal digits, from
  0 to $2^{64} - 1$.
- Options come before `<list>`, each at most once. A decoder MAY take options of its own, which
  it documents; the tools of §8 pass only `--base`. An argument before `<list>` that begins with
  `--` is an option. An option the decoder does not take, an option given twice, a value out of
  range, and a `<list>` or `<out-dir>` that begins with `--` are usage errors: such a path is
  written as `./--…`.
- The decoder reads the list and every file it names before it decodes anything. If one cannot
  be read, it prints no status line and exits with status 4.
- `<out-dir>` is a directory. The tools of §8 create it, empty, before they run the decoder. A
  decoder MAY create it, and its parents, when it is missing. If it is missing and the decoder does
  not create it, or cannot, the decoder prints no status line and exits with status 4, as for a
  file it cannot read.
- The output of the $k$-th line (from 0) goes to `<out-dir>/<k>.raw`: §5.2's output, rows in
  storage order. RGB16 output is little-endian 16-bit values; XXXA output is 4-byte pixels whose
  first three bytes are 0.
- When the $k$-th stream completes, the decoder prints one line on standard output: `<k> ok <id>`,
  `<k> reject <code> <offset>` (§7.4), or `<k> error <message>` for an error in the request.
  Streams complete in any order: a stream whose copy is pending completes when the image it waits
  for settles, or at the end of the list.
- Exit status: 0 when the list has been processed, whatever its streams did; 4 for a usage or I/O
  error.

> *Informative.* The reference driver `glzref decode` takes a list of streams as arguments,
> `<stream>[:<palette>]`, and decodes every stream to RGB32 or RGBA. It does not wait: its
> decoder's wait returns at once.

### 8.5 Independent implementation

A second decoder, glz-py, was written to test whether §1–§6 are enough on their own. Its
implementer worked under clean-room rules (`cleanroom/glz/README.md`), with draft 0.2 of this
specification and the LZ specification it cites, the corpus, the reference driver as a binary used
as a black box, and a copy of `tools/glz_fuzz.py` that runs a decoder through §8.4, to run only. It
had no source of the SPICE server, spice-gtk, spice-common or FastLZ, and did not read
`tools/glz_decode.py`. glz-py is Python 3 with the standard library only, licensed MIT or
Apache-2.0, and every decision in it cites a section of this specification or one of its recorded
implementation choices (`cleanroom/glz/glz-py/PROVENANCE.md`).

| Check | Result |
|---|---|
| §8.1 corpus | 207 cases: 1 038 of 1 038 outputs, and every image's id. |
| §8.3 probes, on Linux x86_64 | 107 222 tests: 27 419 accepted, 79 803 rejected. No mismatch with the reference, and no failure of the contract of §8.4. |
| §8.3 fuzz, 200 000 iterations, seed 1, on Linux x86_64 | 200 000 tests: 18 056 accepted, 181 944 rejected. No mismatch, no failure. |

The accepted and rejected counts are those of §8.3, and so are the rejections by reason code. Only
the split of accepted tests between the reference's same output and its not finishing within 5 s
differs, by 14 tests or fewer: it depends on how fast the reference ran.

The reference reports no reasons and does not wait, so the rest is checked between the two
decoders. On every test of §8.3, glz-py and `tools/glz_decode.py` give the same result: accepted,
or rejected with the same code. `tools/glz_fuzz.py codes` (`make glz-codes`) then runs both on
whole sessions made to exercise §4: a corpus case of at most 12 images, of any type, its arrival
order shuffled or neighbouring images swapped, then perhaps an image dropped or repeated, head
distances or ids changed, one stream edited as in §8.3, and a base id other than 0. Every stream's
result is compared: the same id and output in the stream's own type, or the same code and offset.
With 200 000 sessions and seed 1 there are 754 976 streams, of which 237 982 completed only after
a later stream had arrived, and 3 858 were rejected with `ref-released`. The two decoders
agree on every one.

The same run with the spec-side decoder of draft 0.2 finds 145 sessions where it differs from
glz-py. In 138, a stream waited for an image that then failed, and that decoder applied condition
1 again and reported `ref-released`, where §4.5 already said `ref-missing`. In 7, the order in
which pending streams resumed decided whether a later stream was released (SQ3 below). The
spec-side decoder of draft 0.3 follows §4.5 in both, and gives the same result as before on every
test of §8.3. The run took 16 minutes on 32 cores; its log is `corpus/glz/logs/codes.log`.

glz-py's implementer raised eight questions on draft 0.2 and one on draft 0.3
(`cleanroom/glz/SPEC-QUESTIONS.md`). None is about the format of a single stream: five are about
the session rules of §4 where they meet waiting and limits, and four about §8.4. Drafts 0.3 and
0.4 answer them, all but one detail the way glz-py had chosen:

| Question | Answer |
|---|---|
| SQ1. A mark that grows by several ids at once | Only its new value moves $R$ (§4.4). The reference driver, run by the implementer, behaves the same way. |
| SQ2. Whether $R$ moves before pending streams resume | It does (§4.4). |
| SQ3. The order in which pending streams resume | One queue, in arrival order (§4.5). |
| SQ4. The order of `id`, `size` and an error in the request | §2.3, `id`, `size`, the request, then the payload (§4.2). |
| SQ5. Where `window` comes | After conditions 1 to 5 of §4.3 (§4.6). |
| SQ6. The syntax of the list and of `--base` | As §8.4 now says. glz-py accepted `--base` after `<list>` and above $2^{64} - 1$; draft 0.3 makes both a usage error. |
| SQ7. A palette file the request does not use | An error in the request if its length is not a multiple of 4 (§8.4). |
| SQ8. A file that cannot be read | The decoder reads every file before it decodes anything, and exits with status 4 and no status line (§8.4). |
| SQ9. A repeated `--base`, a decoder's own options, a path that begins with `--` | Each option at most once, before `<list>`; a decoder may take its own; such a path is written as `./--…` (§8.4, draft 0.4). |

SQ3 shows why the order needed saying: in draft 0.2 the spec-side decoder resumed a pending stream
as soon as its image settled, depth first, and glz-py took them from a queue, so the two disagreed
on 7 sessions of the run above. Tests that compare single streams with the reference could not
have found it, since the reference does not wait.

glz-py was then brought up to draft 0.3 in the clean room. Checking each rule against its code, its
implementer found that only `--base` departed (SQ6), and changed only the parsing of the command
line. It passes §8.1 and its own tests again, and the run of 200 000 sessions above, made again with
it, gives the same counts, every stream agreeing (`corpus/glz/logs/codes-0.3.log`). The tests of
§8.3 were not run again: they never pass `--base`, and nothing else changed. It also follows draft
0.4, which answers SQ9 as glz-py had chosen; drafts 0.5 to 0.7, which are editorial; and draft
0.8, which writes down what glz-py already does: it reads a match's fields before checking them,
decodes into new buffers only, and creates `<out-dir>` when it is missing.

**An independent encoder.** enc-py is a set of naive encoders, in Python 3 with the standard
library only, licensed MIT OR Apache-2.0. It was written in another clean room
(`cleanroom/encoders/`), from draft 0.6 of this specification and the LZ and QUIC specifications
alone. Its folder held the corpus's inputs and manifest, but not the reference's streams; the
reference driver, to decode only; and a copy of glz-py, to run. The specification's side checked
the session's record of every command it ran against the folder's rules.

Its `glzenc.py` copies only within the image being coded ($D = 0$, §3.4), never from an earlier
image, and writes $h = 0$ in every header. Annex B.2 says why. `make enc-check` codes every
session of §8.1 in coding order, with base id 0:

| Check | Result |
|---|---|
| Decoded by glz-py and by `tools/glz_decode.py` | 207 sessions, 754 streams: each decoder gives 1 038 of 1 038 outputs. |
| Decoded by the reference | The 633 images it is compared on (§8.1): all match. |
| What the streams use | 103 783 matches, all within the image: 103 730 in the form $F = 0$, 53 in $F = 1$, 4 of them with the byte $y$. No copy from another image. |
| Against the reference encoder's streams | 64 of 754 are the same, byte for byte. In all, 554 862 bytes against 408 062, since the reference also copies from other images. |

Its implementer asked two questions on this specification: how the window is counted, and what
the encoder numbers of §8.1 change. §6.2 and §8.1 now answer them. In both, it had already chosen
what this draft describes, except that it counted a palette image as $W \cdot H$ pixels. Since
`glzenc.py` no longer keeps a window, neither answer changes it. enc-py and the questions are in
`cleanroom/encoders/`.

---

## Annex A. Relation to LZ (informative)

| | LZ [LZ-SPEC] | GLZ |
|---|---|---|
| Header | 28 bytes: 7 words, read signed | 33 bytes: type and row order in one byte; unsigned words; an id and a window head distance |
| Items | Literal runs $c < 32$; matches with a 3-bit length and 255-continued extension | The same |
| Match length | $L = \ell - 1 + k$, $k = 3, 2, 1$ for 1-, 2- and 3-byte units | $L = \ell + \beta$, $\beta = 2, 1, 0$: the same lengths, coded one higher |
| Match position | A distance $d$ back, 1 to 73 727, near or far form | An offset $o$ below $2^{25}$, and an image distance $D$: $D = 0$ is a distance $o + 1$ back in this image; $D > 0$ is unit $o$ of an earlier image |
| State | None between streams | A session of images (§4) |

FastLZ's level 2 format [FASTLZ] is the source of LZ's items: literal runs of up to 32, a 3-bit
match length extended by bytes of 255, and a 13-bit distance with a far escape. GLZ keeps the
first two and replaces the distance with the offset and image distance of §3.3. Its source files
do not credit FastLZ; the relation is in the structure.

## Annex B. References and intellectual property (informative)

### B.1 References

| Key | Work | Pinned |
|---|---|---|
| [LZ77] | Jacob Ziv and Abraham Lempel, "A universal algorithm for sequential data compression", *IEEE Transactions on Information Theory* 23(3), pp. 337–343, May 1977 | DOI `10.1109/TIT.1977.1055714` |
| [LZ-SPEC] | *SPICE LZ image streams: decoder specification*, draft 0.6, this repository's release `lz-draft-0.6`. The current draft is `spec/lz-decoder-spec.md`, and every draft is a release; in drafts 0.8 to 0.11, §2, §3 and §4.1–§4.3, the parts this specification relies on, read the same, except that draft 0.11 adds to §3.3 that a match's fields are read before they are checked, as §3.3 here says too. | SHA-256 below |
| [GLZ-ENC] | SPICE server, `https://gitlab.freedesktop.org/spice/spice.git`, commit `3c863c1ebdedd02959e35d34312347d78276d0c5` (2026-11-27): `server/glz-encoder.c`, `glz-encoder.h`, `glz-encoder-priv.h`, `glz-encoder-dict.c`, `glz-encoder-dict.h`, `glz-encode.tmpl.c`, `glz-encode-match.tmpl.c`; and, read for §6.2, `server/image-encoders.cpp`, `server/dcc.cpp` | SHA-256 below |
| [GLZ-REF] | spice-gtk, `https://gitlab.freedesktop.org/spice/spice-gtk.git`, commit `3d626aa11f47cc62740a83fc3310dbb88e296189` (2026-12-04): `src/decode-glz.c`, `src/decode-glz-tmpl.c`, `src/decode.h` | SHA-256 below |
| [GLZ-CLIENT] | spice-gtk, as [GLZ-REF]: `src/channel-display.c`, `src/spice-session.c`; and spice-common, commit `242a9d5148380758d613139873ab69d8a238166e`: `common/canvas_base.c` | SHA-256 below |
| [QUIC-SPEC] | *SPICE QUIC image streams: decoder specification*, this repository, `spec/quic-decoder-spec.md` | — |
| [FASTLZ] | Ariya Hidayat, FastLZ, `https://github.com/ariya/FastLZ`, commit `b1342dabcf5257ab303743c9332fe75e9147a011` (2024-08-02), `fastlz.c` | SHA-256 below |
| [RH-PROMISE] | Red Hat, "Red Hat's patent promise", edition of 2017-09-21, `https://www.redhat.com/en/about/patent-promise` | Edition date |
| [RFC1950] | P. Deutsch and J-L. Gailly, "ZLIB Compressed Data Format Specification version 3.3", RFC 1950, May 1996 | — |
| [RFC2119] | S. Bradner, "Key words for use in RFCs to Indicate Requirement Levels", BCP 14, RFC 2119, March 1997 | — |

[LZ77] is identified by its DOI only: it is published behind a paywall, so no copy of it is kept
or hashed here, and none of this specification is taken from it.

| File | Git blob | SHA-256 |
|---|---|---|
| LZ draft 0.6, release `lz-draft-0.6` | — | `2acc87281c05560475ac8705c55b136647ed14eeb2e9ecfa2d2483f1026c63fc` |
| server `glz-encoder.c` | `4309daea611c3ac420da6fb24468cd95abbddbbc` | `0a48e42f4ae3a2c5f7c44f9dbd03f0f3a99bdd3ac4909af74f6f19937d05a38f` |
| server `glz-encoder.h` | `d7c2181c82e98bb17fe0aa87b6ad3e3c9b7748ec` | `b218bb0c0cb2b350fdffb44e57d97ec6fd85b2e56baad068ef514d5f0e85729e` |
| server `glz-encoder-priv.h` | `7757f232ced237d9d9c7ef08b6452e1a6063acdb` | `f7825283ca5119e5bf0614af01ae3bae744070b7c2b73f78db6836d97e0db360` |
| server `glz-encoder-dict.c` | `6a1da29298c6cf5a7c759b4e5fadfa2145d7e190` | `0e08410e819d49d028598ef4a5c8e41d30e8091a7bf10637118730c073f2c5b8` |
| server `glz-encoder-dict.h` | `b5a76361b2e4422bb2d1fc3eecccac9189fac5b4` | `ad69006eb87b163dbe603b60b1cc1f9e9b5760e9f9acc822e477c49a51b4d4c1` |
| server `glz-encode.tmpl.c` | `c33dd51bf75029d2812149fd665a3c2d96910bb2` | `dd869d9f60483312465046af4f4eb31e2c5648f0b88058ce78e481a81ab20e16` |
| server `glz-encode-match.tmpl.c` | `0c0487d7f75cfc742ca06f8eebaaf4e484739678` | `c0104430fe3516307ff871beb8131260200c858c2dad051bce5b0c14c0209a3d` |
| server `image-encoders.cpp` | `d1eb989f15a824bd0e2baeba21c4c449ad6ac434` | `20543e4b97f30cfed1bf56a40869415e13d8bc51d0169f6f21fa52262432c408` |
| server `dcc.cpp` | `2aaca4d777fe68d960364f7d2be9d032c36751e3` | `94e0743d39873f5b6b2380168f1a7767910baaa204fa3e238d51be2c38e57c12` |
| spice-gtk `decode-glz.c` | `9aa038ba31d7faa4d257a1e09bd64e0566167620` | `17a62e69632ef2d91d337f93f8f1f70905491484680e6c990831dbdccc157d82` |
| spice-gtk `decode-glz-tmpl.c` | `76d832c5b34d32d8c03e8d1b071ece12c706129f` | `8e791bc340d838b0af7c8c687e23a9032bc5d8b23cd73facc7fd2ed82964becd` |
| spice-gtk `decode.h` | `634681da1939ecf5b461107d19be2593a444c478` | `6c246917fdcb17016636264bf3e879b01c616e790ec877789bc45031ee623d17` |
| spice-gtk `channel-display.c` | `beedb16d0d6b130a390313d21677c72dfdf4e880` | `cf4fcaf13c8a05610000b73f52b9e1ff04b0284da19e1298594f6eaf3de72b05` |
| spice-gtk `spice-session.c` | `9f58301a1e2689075edf52c92d7635ef1c7efa22` | `c50ba947ddafce18dd81d3cbce52c33a37c81c7a63c9e97192edada0a94c36d7` |
| spice-common `canvas_base.c` | `016b586daa5fbe144785670b3cecb45aa5a8cc32` | `a5807b9b11c55127c17632a2cfe612bd7546daeb71c892c87831813a2b2f3b89` |
| FastLZ `fastlz.c` | — | `44065d56055c1dcf6d8f1664369e769c40161953fc8a6b53325f837a9fc02013` |

### B.2 Intellectual property

The SPICE server and spice-gtk are LGPL-2.1-or-later, copyright Red Hat. This specification
contains no code from them. It contains no table or constant beyond the numbers of §2 and §3 that a
decoder needs to interoperate.

Two Red Hat patents, by SPICE developers, are titled "Data compression of images using a shared
dictionary". Their claims were read for this draft, on 2026-12-09, from Google Patents. What
follows summarises them. It does not construe them, and it is not a freedom-to-operate opinion.

| Patent | Status (Google Patents, from IFI CLAIMS data; not checked with the USPTO) | Claims |
|---|---|---|
| US 8,355,585 B2, filed 2009-05-12 | Lapsed for non-payment of the 12th-year maintenance fee, effective 2025-01-15 | 17. Independent claims 1, 7 and 12: a server that, for each segment of pixels of an image, finds through a dictionary a match in an image already sent to the client, extends it to the longest match, and sends the image coded with references in place of those pixels. Claims 16 and 17 add a client that rebuilds images from such references and keeps a window of earlier images, dropping the oldest when the window is full. |
| US 9,369,721 B2, a continuation filed 2012-09-14 | In force. The 4th- and 8th-year fees were paid; the 12th-year fee falls due in 2027. Google Patents gives its adjusted expiry as 2030-06-16. | 18. Independent claims 1, 9 and 14: a host whose virtual machine generates the images. For each segment of pixels, the host searches a shared dictionary of segments of images already sent to the client and, on a match, sends the client metadata in place of the pixels: an identifier of the earlier image, the location in it, and a length. Claims 7, 8, 17 and 18 add the client, as in the first patent. |

GLZ's copies from other images (§3.5) are references of that kind: an image distance, an offset
and a length. Every independent claim of both patents is directed to the server side, which
searches the dictionary and sends the references. The claims that describe the client, the side
this specification covers, depend on those server-side claims. Whether a decoder alone could fall
within any claim, directly or otherwise, is a legal question this document does not answer.

The independent encoder of §8.5 makes no such search. It copies only within the image being
coded, never from an earlier image, so its streams hold no references to images sent before. This
is an engineering choice to stay clear of what the claims describe, not a legal opinion.

Red Hat's patent promise [RH-PROMISE] says that Red Hat will not enforce its patents against
software distributed under a licence approved by the Open Source Initiative or the Free Software
Foundation whose matching source code is available to the public free of charge, on the conditions
it states. It binds Red Hat's subsidiaries, which include Red Hat Israel, the patents' owner. MIT
and Apache-2.0 are such licences. The editor made no other patent search for GLZ.
