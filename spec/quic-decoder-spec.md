# SPICE QUIC image streams: decoder specification

Draft 0.15, 2026-12-17.

**Editor.** Michał Papierski. The editor documents an existing format, and claims no rights in
the format, in the algorithm it is based on, or in the values of Annex A.

**Credits.** The QUIC format and its reference implementation, spice-common `common/quic.c`, are
the work of the SPICE project developers (Red Hat, Inc. and contributors). QUIC is based on the
SFALIC algorithm and software by Roman Starosolski; the values of Annex A come from the SFALIC
software (Annex D).

**Licence.** © 2026 Michał Papierski. This text is licensed under the Creative Commons Attribution
4.0 International licence (CC BY 4.0, `https://creativecommons.org/licenses/by/4.0/`). Under its
section 3(a)(1)(A)(i) the licensor designates the SPICE project developers and Roman Starosolski,
as credited above, to receive attribution together with the editor. A reasonable credit is:
"Based on *SPICE QUIC image streams: decoder specification*, edited by Michał Papierski, CC BY
4.0. QUIC by the SPICE project developers; SFALIC by Roman Starosolski." The licence covers this
text only. It grants nothing in the format, the algorithm, the values of Annex A, or any patent.
The other files of the repository this text comes from carry their own licences, listed in its
`REUSE.toml`.

**Independence.** This specification is independent. It is not affiliated with or endorsed by
Red Hat, Inc., the SPICE project or the Silesian University of Technology. "SPICE" is used only
to name the protocol the format belongs to.

**How it was made.** The analysis and the drafting were done with an AI assistant (Claude, by
Anthropic), under the editor's direction and review. The checks of §8 were run, not assumed.

**Patents.** The editor holds no patents. Annex D.2 records a brief search and summarises the
claims of the patents it found; it is not a freedom-to-operate opinion.

| Part | Status |
|---|---|
| §1 Conventions, §2 Container, §3 Entropy coding, Annexes A and B | Complete. Checked against the reference implementation on the 400-case corpus (§8.3). |
| §4 Model, §5 Coding states and update schedule, §6 Pixel coding order | Complete. A decoder written from §1–§6 reproduces the reference's trace and output for every corpus case (§8.4). |
| §7 Robustness | Complete. Checked against the reference on edited corpus streams (§8.5). |
| §1–§7 as a whole | Sufficient. A clean-room decoder written from draft 0.5 alone passes every check of §8.1–§8.5, and again when brought up to draft 0.8 (§8.6). |

Changes from draft 0.14: No change to which streams are accepted or to their output. This answers
questions raised while writing another independent decoder:

- §8.7 is new. It gives the command-line contract for decoders under test, which §8.5 left to the
  help text of `tools/quic_fuzz.py`. It is the contract that tool and quic-py already use. A usage
  or I/O error exits with status 2, not 4 as in the LZ and GLZ specifications.
- §2.3, §6.4 and §7.1 now say that the order of the checks is not specified: of the header
  conditions, a size limit, `too-short` and an error in the request. So which a decoder reports
  when several apply is not specified either.

Changes from draft 0.13: Editorial only. No change to which streams are accepted or to their
output. The repository now keeps each format's corpus and clean-room package in a folder of its
own; §8.1 and Annex C give the new paths, `corpus/quic/` and `cleanroom/quic/`.

Changes from draft 0.12: No normative change. Annex D.2 now summarises the claims of the patents
the search found, which draft 0.12 knew only by title, and gives the status of each. Two of the
Polish applications that draft 0.12 called pending were granted in 2018. An informative note
describes how the SPICE server chooses between QUIC and LZ, a step of the kind one of the Red Hat
patents in force claims, and D.2 records Red Hat's patent promise. Annex C pins the SPICE server
files read for that note, [SPICE-SERVER], and the promise, [RH-PROMISE].

Changes from draft 0.11: One change to which streams are valid. The image-size limit
$W \times H \le 2^{29} - 1$ (§2.3 rule 6 of draft 0.11) is no longer a validity rule: the format
has no such limit. §7.4 lets a decoder refuse an image over a limit it documents, with the code
`too-large` (§7.1), and records the limits of the SPICE implementations in use: spice-common's
decoder and encoder and its client [QUIC-REF], and spice-html5 [SPICE-HTML5]. A decoder that keeps
SPICE's limit, as `tools/quic_decode.py` and quic-py do, accepts and refuses exactly what it did
under draft 0.11, so the results of §8 stand. §7.3 and the integer widths of §7.4 say what changes
without that limit.

Changes from draft 0.10: No change to which streams are accepted or to their output. Validity is
now defined by the format, and each rule gives its reason; what the reference decoder does is
reported as evidence, not used as the definition (§0, §1.3, §2.3, §2.5, §6.3, §7). §7.3 is
informative: it describes where the reference decoder differs, for testing. The one rule that
comes from an implementation's limit, the image size of §2.3 rule 6, says so.

Changes from draft 0.9: No normative change. The editor, the credits, the licence of this text
(CC BY 4.0), a statement of independence and a note on how the text was made are new, before §0.

Changes from draft 0.8: No normative change. §8.6 records that quic-py was brought up to draft 0.8
and passed every check again, the long ones on Linux x86_64.

Changes from draft 0.7: No normative change. Annex D is new. It gives the terms of the sources
of Annex A and the grounds on which this specification includes those values, and it records a
brief patent search. Annex C pins two more works, [SFALIC-WEB] and [STAROSOLSKI-HAB].

Changes from draft 0.6: No normative change. Annex C also pins the author's own SFALIC 03 and 04
archives, and says how the mirror differs from them. Annex A adds an informative note on SFALIC 03.

Changes from draft 0.5: No normative change. An informative note in §6.3 gives $e$ in closed
form. §8.6 records the results of the independent implementation.

Changes from draft 0.4: Mathematical expressions are written in GitHub's math syntax. §7.2 gives the bit position to report for each header-level condition.
§6.4 says that asking for a layout a decoder does not offer is an error in the request, not a
rejection of the stream. §8.5 adds exit status 2 to the command-line contract. §8.6 is new.
Annex C is new: it pins every cited work by the SHA-256 of its files.

Changes from draft 0.3: §7 is new. The look-ahead rule of §2.5 is now a MUST. §3.5 forbids run
lengths that wrap around. §8.5 is new.

---

## 0. About this document

This document specifies the QUIC lossless image stream used by the SPICE remote-display protocol.
It aims to say everything needed to write an independent decoder that produces the same pixels as
the reference implementation (spice-common `common/quic.c`, [QUIC-REF]) for every stream that
implementation produces. Which other streams are valid is defined here, by the structure of the
format (§7.1), and not by what the reference decoder happens to accept or reject. The reference
decoder was compared with this specification only as a check (§8.5); §7.3 describes, for testing,
where it behaves differently.

The key words MUST, MUST NOT, SHOULD and MAY are used as in RFC 2119 [RFC2119]. Sections and notes marked
*informative* explain or give background and add no requirements.

The format is the SFALIC algorithm (R. Starosolski, "Simple fast and adaptive lossless image
compression algorithm", *Software: Practice and Experience* 37(1), 2007 [SFALIC]) with changes made by
SPICE. Where QUIC departs from the paper, the departure is noted. This document contains no source
code from spice-common or from the SFALIC distribution [SFALIC-SW]. It does contain numeric constants, such as
Annex A and the table J in §3.5, that a decoder needs in order to interoperate. Annex D says where
Annex A comes from, on what terms its sources were published, and on what grounds it is included.

References in square brackets are listed in Annex C, which pins each one by the SHA-256 of its
files, so that a reader can check they have the same text.

---

## 1. Conventions

### 1.1 Notation

Mathematical expressions use GitHub's math syntax. Pseudocode blocks use the same operators as
code: `a >> n`, `a & b`, `←`.

- All quantities are non-negative integers unless stated otherwise.
- `a >> n` is $`\lfloor a / 2^n \rfloor`$.
- `a & b` is bitwise AND.
- $\operatorname{mask}(n) = 2^n - 1$.
- $`\lceil \log_2 x \rceil`$ is defined for $x \ge 1$, with $`\lceil \log_2 1 \rceil = 0`$.
- Pixel $(x, y)$ is in column $x$ ($0 \ldots W-1$, left to right) and row $y$ ($0 \ldots H-1$,
  top to bottom).
- $b$ is the number of bits per channel sample (8 or 5, see §2.2).

### 1.2 Words and bit order

A stream is a sequence of 32-bit words. Each word is stored as 4 bytes in little-endian order.

Bits are consumed from each word starting at its most significant bit, bit 31, down to bit 0. Then
consumption continues with bit 31 of the next word. **Bit position** $p$ names bit
$31 - (p \bmod 32)$ of word $`\lfloor p / 32 \rfloor`$. The decoder keeps a current position,
which starts at 0.

- **peek(n)** is the integer formed by the $n$ bits at positions $p \ldots p+n-1$. The bit at $p$
  is the most significant. peek(0) = 0.
- **read(n)** returns peek(n), then advances $p$ by $n$.

Example: the bytes `51 55 49 43` form the word `0x43495551`. At $p = 0$, read(8) returns `0x43`.

Header fields, codewords and run codes follow one another directly. There is no alignment,
padding, marker or byte stuffing between them. The only padding is the trailer (§2.5).

### 1.3 Input length

Given an input of `len` bytes, a decoder MUST use only its first $`\lfloor \mathit{len} / 4 \rfloor`$
words. Up to three trailing bytes that do not complete a word are ignored: QUIC is read in whole
words, so they cannot hold any part of a codeword.

> *Informative.* The SPICE client also reads only whole words, and the reference decoder decodes
> such inputs exactly as it decodes the same input without the extra bytes.

---

## 2. Container

### 2.1 Header

The stream starts with five header words. Each is read with read(32); equivalently, each is a
little-endian 32-bit integer at byte offsets 0, 4, 8, 12 and 16.

| Word | Field | Value |
|---|---|---|
| 0 | magic | `0x43495551`. In byte order this is the ASCII text `QUIC`. |
| 1 | version | 0. Formed as $\mathit{major} \times 2^{16} + \mathit{minor}$, with $\mathit{major} = \mathit{minor} = 0$. |
| 2 | type | Image type, §2.2. |
| 3 | width | $W$, in pixels. |
| 4 | height | $H$, in pixels. |

The payload starts at bit position 160.

### 2.2 Image types

| Value | Name | Coded channels | $b$ | Coding states (§5) |
|---|---|---|---|---|
| 1 | GRAY | Y | 8 | Y has its own state |
| 2 | RGB16 | R, G, B | 5 | R, G and B share one state |
| 3 | RGB24 | R, G, B | 8 | R, G and B share one state |
| 4 | RGB32 | R, G, B | 8 | R, G and B share one state |
| 5 | RGBA | R, G, B, A | 8 | R, G and B share one state. A has its own. |

Values 0 and above 5 are invalid.

Types 3 and 4 differ only in the memory layout the sender used: 3 bytes per pixel, or 4 bytes with
one unused. Their payloads are identical for identical pixels. In the corpus, every RGB24/RGB32 pair
with the same pixels differs only in header word 2. Either type may be decoded into either layout.

Type 2 carries 5-bit channels: R in bits 14…10, G in bits 9…5, B in bits 4…0 of a 16-bit pixel.
The encoder ignores bit 15, and the reference decoder writes it as 0. (Informative) When a decoder
must present an RGB16 image as 8-bit channels, the reference expands each 5-bit value $v$ to
$`8v + \lfloor v / 4 \rfloor`$, that is `(v << 3) | (v >> 2)`.

### 2.3 Header validation

A decoder MUST reject the stream if any of the following holds:

1. The input has fewer than 6 words. That is 5 header words plus the look-ahead word, see §2.5.
2. $\mathit{magic} \ne$ `0x43495551`.
3. $\mathit{version} \ne 0$.
4. $\mathit{type}$ is not in $1 \ldots 5$.
5. $\mathit{width} \le 0$ or $\mathit{height} \le 0$, with each field read as a two's-complement
   signed 32-bit integer. Values of $2^{31}$ and above are therefore invalid.

The order of this list does not say which condition a decoder reports when several hold; §7.1
leaves that open.

> *Informative.* The rules follow from the format: a stream must hold its header and the
> look-ahead word (§2.5), identify itself as QUIC version 0 of a known type, and describe an image
> with at least one pixel. The format sets no upper limit on the image size; a decoder may apply
> one (§7.4).
>
> The reference implementation was probed on each condition with edited streams, and rejects all
> of them.

### 2.4 Payload

The payload is a sequence of **codewords** (§3.3) and **run codes** (§3.5), in the order defined in
§6. There is nothing else in it. Let $E$ be the bit position immediately after the last codeword or
run code.

### 2.5 Trailer and truncation

An encoder MUST follow the payload with zero bits up to the next multiple of 32, then one word
whose bits are all 0 (the trailer word). A stream is therefore $`\lceil E / 32 \rceil + 1`$ words
long.

The trailer word is part of the format: every stream ends with one. A decoder therefore treats the
last word of its input as the trailer, never as part of the header or payload, and an input with no
room for it is incomplete:

- Let $n$ be the number of words in the input (§1.3). The header, every codeword and every run code
  MUST end at bit position $32(n - 1)$ or earlier, that is, within the first $n - 1$ words. A
  decoder MUST reject the stream otherwise.
- Equivalently, the input must hold at least $`\lceil p / 32 \rceil + 1`$ words for every position
  $p$ the decoder reaches. For the header ($p = 160$), this is the 6-word minimum of §2.3. For a
  whole stream it is $`\lceil E / 32 \rceil + 1`$ words, so a stream whose only defect is a missing
  trailer word is rejected.
- A decoder MUST NOT reject a stream because the padding bits or the trailer word are not zero.
  They carry no information, so whether a stream is valid depends only on what it codes.
- A decoder MUST ignore words after the trailer.

> *Informative.* The rule fits how the reference decoder reads. It always holds the 32 bits that
> follow the current position, and fails as soon as that look-ahead would need a word beyond the
> input, so the last word of an input is never part of anything it reads. Draft 0.3 made the rule a
> SHOULD; from draft 0.4 it is a MUST, so that a stream missing its trailer word is invalid for
> every decoder. It costs nothing to implement: the decoder never reads the last word of its input.
>
> The reference implementation was probed on every corpus stream. With the trailer word removed,
> it fails every time. With 1–3 stray bytes, extra words, a trailer word of all ones, or every bit
> after $E$ set to 1, it produces the same image every time.

### 2.6 Transport in SPICE (informative)

A QUIC stream travels as the data of a QUIC image in the SPICE display channel. That data may be
split into chunks. The SPICE client passes each chunk to the decoder as
$`\lfloor \mathit{chunk\ length} / 4 \rfloor`$ words. A sender must therefore split only at word
boundaries.

The client also does the following:

- It checks that width and height equal the image descriptor's dimensions (`common/canvas_base.c`,
  [QUIC-REF]).
- It renders RGB24 and RGB32 as 32-bit xRGB, and RGBA as 32-bit ARGB.
- It renders RGB16 as either 16-bit x1R5G5B5 or expanded 32-bit xRGB, depending on the target
  surface.
- It rejects GRAY. GRAY streams are nevertheless well defined, and this specification covers them.

---

## 3. Entropy coding

### 3.1 Residual symbols

Each channel sample in the payload is coded as a **symbol** $s$, with $0 \le s < 2^b$. §4 defines
how samples and symbols relate. Before each symbol, the model (§4) supplies a **rank** $k$ with
$0 \le k < b$, which selects one code from the family below.

### 3.2 Code family

Let $L = 26$, the codeword length limit. For each rank $k$, define the escape prefix length $P_k$,
the number $N_k$ of symbols coded with plain codewords, and the escape suffix length $S_k$:

```math
P_k = \min\left(L - b,\; 2^{b-k} - 1\right), \qquad
N_k = P_k \cdot 2^k, \qquad
S_k = \left\lceil \log_2\left(2^b - N_k\right) \right\rceil
```

The codeword for symbol $s$ at rank $k$ is:

- **Plain codeword**, when $s < N_k$: $`\lfloor s / 2^k \rfloor`$ zero bits, then a one bit, then
  $s \bmod 2^k$ written in $k$ bits. Its length is $`\lfloor s / 2^k \rfloor + 1 + k`$.
- **Escape codeword**, when $s \ge N_k$: $P_k$ zero bits, then $s - N_k$ written in $S_k$ bits. Its
  length is $P_k + S_k$.

All multi-bit fields are written most significant bit first (§1.2).

A plain codeword starts with fewer than $P_k$ zeros followed by a one, and an escape codeword
starts with exactly $P_k$ zeros, so each code is prefix-free. Annex B lists the derived values.
Escape codewords never exceed 26 bits for $b = 8$ or 25 bits for $b = 5$.

### 3.3 Decoding a symbol

```
decode_symbol(b, k):
    z ← 0
    while z < P_k and peek(1) = 0:
        read(1); z ← z + 1
    if z < P_k:
        read(1)                         -- the terminating one bit
        return z × 2^k + read(k)
    s ← N_k + read(S_k)
    if s ≥ 2^b: the stream is invalid
    return s
```

A decoder MUST reject a stream that contains an escape codeword whose value is $2^b$ or more. Such
values can only arise for $b = 8$ with $k \le 3$, and for $b = 5$ with $k = 0$. An encoder never
produces them.

> *Informative, for differential testing.* The reference decoder does not detect these invalid
> escapes; §7.3 (K1) describes what it does instead. A fuzzer that compares against it must expect
> "reference produced an image, conforming decoder rejected" when the stream contains such a
> codeword.

### 3.4 Relation to the paper (informative)

The paper's threshold $`\pi_k = \min\left((l_{\max} - N) \cdot 2^k,\ 2^N - 2^k\right)`$ equals $N_k$
here. QUIC inverts every unary part relative to the paper:

- The paper writes the quotient as ones terminated by a zero, and its escape prefix as ones.
- QUIC writes zeros terminated by a one, and its escape prefix as zeros.

Codeword lengths, and therefore compression, are the same. The bitstreams are not.

### 3.5 Run codes

Some pixels are coded as runs instead of individual symbols (§6). Each coding state (§5) has a
**run index** $r$ with $0 \le r \le 31$. It is set to 0 at the start of every image. Let

```math
J = (0, 0, 0, 0,\ 1, 1, 1, 1,\ 2, 2, 2, 2,\ 3, 3, 3, 3,\ 4, 4, 5, 5,\ 6, 6, 7, 7,\ 8, 9, 10, 11,\ 12, 13, 14, 15)
```

where $J[0]$ is first. This is the table of the same name in JPEG-LS (ITU-T T.87) [JPEG-LS].

A run code gives a run length $n \ge 0$. The decoder also knows **limit**, the number of pixels
from the first pixel of the run to the end of its segment (§6.3).

```
decode_run(state, limit):
    n ← 0
    while read(1) = 1:
        n ← n + 2^J[r]
        if r < 31: r ← r + 1
    if J[r] > 0: n ← n + read(J[r])
    if r > 0: r ← r − 1
    if n > limit: the stream is invalid
    return n
```

- $r$ here is the run index of the given state.
- A decoder MUST reject the stream if $n > \mathit{limit}$, where $n$ is the exact run length. The
  length MUST NOT be allowed to wrap around; the reference lets it wrap (§7.3, K2).
- A decoder SHOULD stop reading one bits as soon as $n$ exceeds the limit. $n$ then never exceeds
  $\mathit{limit} + 2^{15}$, and hostile input cannot make the decoder read long strings of one bits
  (§7.4).
- $n = 0$ is valid and common. In the corpus, about a quarter of all run codes have $n = 0$.

The encoder side, for reference: while $`n \ge 2^{J[r]}`$, write a one bit, subtract $`2^{J[r]}`$
from $n$, and raise $r$ by one unless it is already 31. Then write a zero bit, then $n$ in $J[r]$
bits, then lower $r$ by one unless it is already 0.

> *Informative.* The block structure, the $J$ table and the adaptation of $r$ are those of JPEG-LS
> run mode. QUIC differs from JPEG-LS in three ways:
>
> 1. A run that ends at the end of a segment is coded like any other run, with the zero bit, the
>    remainder and the decrement of $r$. JPEG-LS instead emits a single one bit for a partial block
>    at the end of a line.
> 2. QUIC has no run-interruption sample coding. The pixel that ends a run is coded by the
>    ordinary model.
> 3. $r$ belongs to a coding state. RGB and alpha keep separate run indexes.
>
> SFALIC has no run mode at all; QUIC added it.

### 3.6 Worked example (informative)

Corpus case `gray_flat_4x4` is a $4 \times 4$ GRAY image in which every pixel is 166. The stream
is 32 bytes:

```
51 55 49 43  00 00 00 00  01 00 00 00  04 00 00 00   header: QUIC, version 0, type 1, 4, 4
04 00 00 00  80 80 80 33  80 f7 82 c0  00 00 00 00   height 4; words 5 and 6; trailer
```

Words 5 and 6 are `0x33808080` and `0xC082F780`. From bit position 160 they read:

```
00110011 10000000 10000000 10000000 | 1 1000000 100000 10 1 1 1 10 1 1 1 10 | 000000
```

In this example the model supplies the ranks; §5.4 shows how.

| Bits | Unit | Rank $k$ | Result |
|---|---|---|---|
| `00110011` | codeword | 7 | $P_7 = 1$. One zero, so escape: $s = 128 + 0110011_2 = 179$ |
| `10000000` ×3 | codeword | 7 | Plain: $s = 0$ |
| `1` | codeword | 0 | Plain: $s = 0$ |
| `1000000` | codeword | 6 | Plain: $s = 0$ |
| `100000` | codeword | 5 | Plain: $s = 0$ |
| `10` | run code | $r = 0$ | One block of $`2^{J[0]} = 1`$, then the zero bit. $J[1] = 0$, so no remainder. $n = 1$. $r$ goes $0 \to 1 \to 0$ |
| `1 1 1` `10` ×2 | 3 codewords at rank 0, then a run code | | Rows 2 and 3 repeat the pattern of row 1 |

The payload ends at $E = 218$. The encoder pads with zeros to position 224 and adds the trailer
word. The stream is $`\lceil 218 / 32 \rceil + 1 = 8`$ words. The symbol 179 is the first pixel's
residual, $166 - 0$ folded by the mapping in §4.

---

## 4. Model

The model does two jobs. It turns each decoded symbol into a sample, and it supplies the rank used
to decode the next symbol. It works on each channel separately: channels never share predictions,
residual rows or buckets. The only thing channels share is the update schedule (§5), and only
when they belong to the same coding state.

### 4.1 Residuals and symbols

Let $M = 2^b - 1$. A sample $x$ with prediction $\pi$, both in $0 \ldots M$, has the residual
$e = (x - \pi) \bmod 2^b$. The encoder codes the symbol

```math
\operatorname{fold}(e) =
\begin{cases}
2e & \text{if } e \le \lfloor M/2 \rfloor, \\
2(M - e) + 1 & \text{otherwise.}
\end{cases}
```

fold is a one-to-one map of $0 \ldots M$ onto itself. Read $e$ as a signed value in
$-2^{b-1} \ldots 2^{b-1} - 1$: then $0, 1, 2, \ldots$ become the even symbols $0, 2, 4, \ldots$,
and $-1, -2, -3, \ldots$ become the odd symbols $1, 3, 5, \ldots$. The decoder inverts it:

```math
\operatorname{unfold}(s) =
\begin{cases}
\lfloor s/2 \rfloor & \text{if } s \text{ is even}, \\
M - \lfloor s/2 \rfloor & \text{if } s \text{ is odd},
\end{cases}
\qquad
x = \left(\operatorname{unfold}(s) + \pi\right) \bmod 2^b.
```

Example: $b = 8$, $x = 166$, $\pi = 0$. Then $e = 166$, which is above 127, so
$s = 2 \times (255 - 166) + 1 = 179$.

### 4.2 Prediction

Let $A$ be the sample of the same channel at $(x - 1, y)$, and $B$ the sample at $(x, y - 1)$. Both
are decoded before $(x, y)$.

| Pixel | Prediction $\pi$ |
|---|---|
| $(0, 0)$ | 0 |
| $(x, 0)$ with $x \ge 1$ | $A$ |
| $(0, y)$ with $y \ge 1$ | $B$ |
| All others | $`\lfloor (A + B) / 2 \rfloor`$ |

> *Informative.* The paper offers nine predictors. Its default is
> $\mathrm{Pred8} = (3A + 3B - 2C) / 4$, where $C$ is the pixel above and to the left. QUIC fixes
> the paper's Pred7, $(A + B) / 2$, and never uses $C$.

### 4.3 Contexts and the residual row

Each channel keeps a **residual row** with entries $R[-1], R[0], \ldots, R[W - 1]$. Each entry
holds a symbol value. The row persists from one image row to the next and is never cleared.

1. Before row 0 is decoded, $R[-1] \leftarrow 0$.
2. Before row $y \ge 1$ is decoded, $R[-1] \leftarrow R[0]$.
3. When the sample at column $x$ is decoded from symbol $s$, $R[x] \leftarrow s$.
4. Run pixels (§6.3) leave the row unchanged.

The **context** of the sample at column $x$ is the value $v = R[x - 1]$.

> *Informative.* After a pixel coded by symbols, $v$ is the left neighbour's symbol. At column 0 it
> is the symbol of the pixel above, $(0, y - 1)$. After a run, $R[x - 1]$ still holds a symbol from
> an earlier row: the symbol of $(x - 1, y')$ for the latest row $y' < y$ in which that pixel was
> not a run pixel. The corpus has 93 257 such contexts, of which 28 655 are non-zero. Row 0 has no
> runs, so every entry is written in row 0 before it is first read.

### 4.4 Buckets

The contexts of a channel are grouped into $b$ **buckets**:

```math
\operatorname{bucket}(v) = \min\left(\lfloor \log_2(v + 1) \rfloor,\ b - 1\right)
```

| $b$ | Buckets $0, 1, \ldots$ |
|---|---|
| 8 | $`\{0\}, \{1, 2\}, \{3 \ldots 6\}, \{7 \ldots 14\}, \{15 \ldots 30\}, \{31 \ldots 62\}, \{63 \ldots 126\}, \{127 \ldots 255\}`$ |
| 5 | $`\{0\}, \{1, 2\}, \{3 \ldots 6\}, \{7 \ldots 14\}, \{15 \ldots 31\}`$ |

Each bucket holds $b$ cost counters $C[0], \ldots, C[b - 1]$ and a current rank. At the start of
every image, every counter is 0 and every rank is $b - 1$.

Every channel has its own buckets. This includes R, G and B, even though they share a coding state.

### 4.5 Rank selection and update

To decode a sample with context $v$, the decoder uses the current rank of $\operatorname{bucket}(v)$
as the rank $k$ in §3.3.

When the schedule (§5.3) calls for an update, each channel of the state updates the bucket of its
sample's context $v$. The inputs are the sample's symbol $s$ and the threshold $T$ of the pixel's
step (§5.2):

```
update(bucket, s, T):
    for k in 0 … b−1:
        C[k] ← C[k] + length(s, k)      -- length of the codeword for s at rank k, §3.2
    m ← the smallest of C[0 … b−1]
    rank ← the largest k with C[k] = m
    if m > T:
        for k in 0 … b−1:
            C[k] ← C[k] >> 1
```

Three details decide interoperability:

- **Ties go to the largest rank.** Ties are frequent: 93 668 updates in the corpus have one.
- **The rank is chosen before halving and kept.** Halving rounds down, so it can create a new tie;
  choosing again after halving would change the rank in 544 corpus updates.
- **Halving needs $m$ strictly greater than $T$.**

> *Informative.*
>
> - The paper also gives ties to the largest rank.
> - The paper says counters are halved when the smallest one "reaches" the threshold. The rule here
>   is that it must exceed it, and a decoder that also halves on equality diverges on 153 corpus
>   cases.
> - The paper gives no threshold values. Those in §5.2 are the SFALIC software's values
>   ([SFALIC-SW], `cdfstat.c`) for bucket sizes $1, 2, 4, \ldots$.
> - Counters stay below $`52 \times (900 + 1) = 46\,852`$, so 16-bit unsigned storage suffices.
>   Between two halvings of a bucket, every update raises its smallest counter by at least 1, so
>   the bucket gets at most $T + 1$ updates, and each update adds at most 26 to any counter. The
>   largest counter in the corpus is 7 215.

## 5. Coding states and update schedule

### 5.1 Coding states

A **coding state** is a group of channels that are coded together. They share one update schedule
and one run index.

| Type | Coding states, in coding order |
|---|---|
| GRAY | Y |
| RGB16, RGB24, RGB32 | RGB, holding channels R, G, B in that order |
| RGBA | RGB, holding R, G, B; then A |

Each state holds three variables. Each is set to 0 at the start of every image:

- the run index $r$ (§3.5);
- the skip index $j$, the position of the next draw in Annex A;
- the skip counter $w$.

Each pixel of a state is either **coded by symbols**, with one codeword per channel of the state,
or is a **run pixel** (§6.3).

### 5.2 Steps and segments

A state codes every pixel of every row. Pixel $(x, y)$ is the state's pixel number $n = yW + x$, and
its **step** is

```math
t = \min\left(\lfloor n / 2048 \rfloor,\ 6\right).
```

The step fixes two parameters:

| Step $t$ | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|---|
| Skip mask $2^t - 1$ | 0 | 1 | 3 | 7 | 15 | 31 | 63 |
| Halving threshold $T$ | 110 | 550 | 900 | 800 | 550 | 400 | 350 |

Run pixels count towards $n$ like any other pixel.

A **segment** is a maximal sequence of pixels in one row that share a step. A row therefore splits
wherever $n$ reaches one of $2048, 4096, \ldots, 12288$. Segments matter only for the run limit
(§6.3).

> *Informative.* With skips spread evenly over $0 \ldots 2^t - 1$, a state updates on average once
> every $(2^t + 1)/2$ pixels coded by symbols: every pixel in step 0, and about 3.1 % of them in
> step 6. This is the paper's schedule with its default parameters: start at 100 %, and lower the
> rate every $d = 2048$ pixels until it reaches $`p = 3.08\%`$.

### 5.3 Skip counter and updates

After a state has decoded every channel of a pixel coded by symbols, it does the following, with
$t$ the pixel's step:

```
if w = 0:
    w ← K[j] & (2^t − 1)                -- K is Annex A
    j ← (j + 1) mod 256
    for each channel of the state, in order:
        update(bucket(v), s, T)          -- §4.5; v and s are this pixel's context and symbol
                                         --   in that channel, T is the threshold of step t
else:
    w ← w − 1
```

Run pixels leave $w$ and $j$ unchanged. So after each update the state skips the next $w$ pixels
coded by symbols, then updates again. The skip counter carries across rows, segments and runs.

> *Informative.* In step 0 the mask is 0, so every pixel coded by symbols updates the model and
> Annex A has no effect. The skip constants only matter from a state's pixel 2048 on. That is why
> only 114 corpus cases expose a wrong table (§8.4).

### 5.4 Worked example (informative)

This continues §3.6, the $4 \times 4$ GRAY image of value 166, with a single state Y. Every pixel is
in step 0, so every pixel coded by symbols updates the model. "Counters after" lists
$C[0 \ldots 7]$ of the updated bucket.

| Pixel | $v$ | Bucket | Rank $k$ | $s$ | Counters after | New rank |
|---|---|---|---|---|---|---|
| $(0, 0)$ | 0 | 0 | 7 | 179 | 26 26 26 25 16 11 9 8 | 7 |
| $(1, 0)$ | 179 | 7 | 7 | 0 | 1 2 3 4 5 6 7 8 | 0 |
| $(2, 0)$ | 0 | 0 | 7 | 0 | 27 28 29 29 21 17 16 16 | 7, a tie with 6 |
| $(3, 0)$ | 0 | 0 | 7 | 0 | 28 30 32 33 26 23 23 24 | 6, a tie with 5 |
| $(0, 1)$ | 179 | 7 | 0 | 0 | 2 4 6 8 10 12 14 16 | 0 |
| $(1, 1)$ | 0 | 0 | 6 | 0 | 29 32 35 37 31 29 30 32 | 5, a tie with 0 |
| $(2, 1)$ | 0 | 0 | 5 | 0 | 30 34 38 41 36 35 37 40 | 0 |
| $(3, 1)$ | | | | | Run test holds. Limit 1, run code `10`, $n = 1$ | |
| $(0, 2) \ldots (2, 2)$ | 0 | 0 | 0 | 0 | | 0 |

Notes on the table:

- At $(0, 1)$ the context is $R[-1] = R[0] = 179$, the symbol of the pixel above.
- Rows 2 and 3 repeat the pattern of $(0, 2) \ldots (2, 2)$ followed by a run of 1.
- The ranks 7, 7, 7, 7, 0, 6, 5, then 0 from $(0, 2)$ on, are those used in §3.6.

## 6. Pixel coding order

### 6.1 Rows and states

```
for y in 0 … H−1:
    for each coding state, in the order of §5.1:
        for each channel of the state: set R[−1] as in §4.3
        decode_row(state, y)
```

For RGBA, the A samples of row $y$ therefore follow all R, G and B samples of row $y$. The RGB
state's pixels and runs are decided from R, G and B alone, and the A state's from A alone.

### 6.2 Decoding a row

```
decode_row(state, y):
    x ← 0
    run_read_at ← none
    while x < W:
        if run_test(state, x, y) and run_read_at ≠ x:          -- §6.3
            run_read_at ← x
            n ← decode_run(state, limit = e − x)               -- §3.5, e as in §6.3
            for each channel c of the state:
                sample_c(x … x+n−1, y) ← sample_c(x−1, y)
            x ← x + n
        else:
            for each channel c of the state, in order:
                v ← R_c[x−1]
                s ← decode_symbol(b, rank of bucket_c(v))      -- §3.3, §4.4, §4.5
                R_c[x] ← s
                sample_c(x, y) ← (unfold(s) + π_c) mod 2^b     -- §4.1, §4.2
            apply the schedule of §5.3
            x ← x + 1
```

After a run of $n \ge 1$, the loop evaluates the run test again at the pixel that ended the run,
and can read a second run code there. In a stream from an encoder, that run code has length 0,
because the run ended where the pixel changed. About three quarters of all zero-length run codes in
the corpus are of this kind. After a run code of length 0, the pixel at $x$ is coded by symbols,
because $`\mathit{run\_read\_at} = x`$.

### 6.3 Run test and run limit

The run test holds at $(x, y)$ when all four of the following are true:

1. $y \ge 1$;
2. $x \ge 3$;
3. pixel $(x - 1, y - 1)$ equals pixel $(x, y - 1)$;
4. pixel $(x - 1, y)$ equals pixel $(x - 2, y)$.

"Equals" compares every channel of the state and no others. For the RGB state of an RGBA image,
it compares R, G and B, and ignores A.

The decoder reads a run code only when the test holds and no run code has yet been read at
$(x, y)$ for this state.

The **run limit** is $e - x$, where $e$ is the column just after the end of the segment that
contains $x$ (§5.2). That is, $e$ is the smaller of $W$ and the first column after $x$ at which the
step changes. A run code whose length exceeds the limit makes the stream invalid (§3.5).

The $n$ run pixels $x \ldots x + n - 1$ take the values of pixel $x - 1$ in every channel of the
state. They leave the residual rows (§4.3) and the schedule (§5.3) unchanged, but they count towards
the pixel number $n$ of §5.2.

> *Informative.*
>
> - An encoder applies the same test to the source image. When the test holds, it codes as the run
>   length the number of pixels from $x$ on that equal pixel $x - 1$, stopping at the end of the
>   segment.
> - A uniform area that crosses a step boundary is therefore coded as two runs. The corpus has 121
>   runs that end at a step boundary inside a row.
> - For valid streams, segments affect decoding only through this limit. A decoder that bounds
>   runs by the row end decodes every corpus stream identically, but it accepts runs that no
>   encoder writes: the limit is part of the format, because the encoder applies it too.
> - $e$ can be computed directly. With $t$ the step of pixel $(x, y)$, $e = W$ when $t = 6$, and
>   otherwise $`e = \min\left(W,\ 2048(t + 1) - yW\right)`$. Scanning the columns after $x$ for
>   the first change of step gives the same $e$, but costs $O(W)$ per run code, which a hostile
>   stream can turn into $O(W^2)$ per row (§8.6).

### 6.4 Samples and output

A decoded image is $W \times H$ pixels, each made of the samples of §2.2: Y for GRAY, R, G, B for
RGB16, RGB24 and RGB32, and R, G, B, A for RGBA. Samples have $b$ bits. This specification fixes the
sample values. How a decoder lays them out in memory is up to its API.

If a caller asks for a layout that the decoder does not offer for the stream's type, that is an
error in the request, not a rejection of the stream. None of the codes of §7.1 applies, and the
same stream decoded to an offered layout is valid.

A decoder reports an error in the request without writing output. When it checks the request is
not specified: before or after the header (§2.3), a size limit or `too-short` (§7.4), even after
the payload. So when the stream also meets a condition of §7.1, or a limit, a decoder may report
either. The tools of §8 ask only for layouts that a decoder must offer (§8.1), so they never meet
this case.

> *Informative.* The reference library offers these output layouts, which are those of §8.1:
>
> - GRAY as GRAY only.
> - RGB16 as RGB16, with bit 15 = 0, or as RGB32 with each 5-bit value $v$ expanded to
>   $`8v + \lfloor v / 4 \rfloor`$.
> - RGB24 and RGB32 streams as either RGB24 or RGB32, with X = 0.
> - RGBA as RGBA only.
>
> The manifest gives a hash for each of these layouts. Asked for any other layout, the reference
> reports an error ("unsupported output format"); `bin/quicref` then exits with status 1, which it
> also uses for some rejected streams.

## 7. Robustness

This section collects every condition on which a decoder must reject a stream. It also says what
a decoder must do with a rejected stream, describes where the reference decoder behaves
differently (informative), and recommends resource limits.

### 7.1 Rejection conditions

A decoder MUST reject a stream if one of the following conditions holds. The codes are
recommended names for error reports; `tools/quic_decode.py` uses them.

| Code | Condition | Section |
|---|---|---|
| `truncated` | The header, a codeword or a run code reaches into the last word of the input, or beyond it. This includes every input of fewer than 6 words. | §2.3, §2.5 |
| `magic` | $\mathit{magic} \ne$ `0x43495551`. | §2.3 |
| `version` | $\mathit{version} \ne 0$. | §2.3 |
| `size` | $\mathit{width} \le 0$ or $\mathit{height} \le 0$, each read as a signed 32-bit integer. | §2.3 |
| `type` | $\mathit{type}$ is not in $1 \ldots 5$. | §2.3 |
| `escape` | An escape codeword's value is $2^b$ or more. | §3.3 |
| `run-limit` | A run code's length exceeds its run limit. | §3.5, §6.3 |

A decoder that applies a size limit (§7.4) reports a stream over it with the code `too-large`.
That is a refusal, not a rejection: the stream is not invalid. Apart from such limits, a decoder
MUST NOT reject a stream for any other reason. In particular, none of the following is an error:

- non-zero padding bits or trailer word, words after the trailer, or 1–3 trailing bytes
  (§1.3, §2.5);
- a run code of length 0, including one read at the pixel where a run has just ended (§6.2);
- a run code whose length equals its limit;
- any pixel values at all.

The conditions can be checked in any order. A stream that meets any of them is invalid as a whole,
and which condition a decoder reports when several hold is not specified. The same holds for a
refusal under a size limit and for the early rejection `too-short` (§7.4), as far as the header
fields they use are valid: `too-large` needs a valid size, and `too-short` a valid size and type.

> *Informative.*
>
> - Apart from invalid escapes, every bit sequence parses as codewords and run codes: the code
>   family of §3.2 and the run codes of §3.5 leave no bit pattern unused. A corrupted payload
>   therefore shows up as a truncated stream, an over-long run or an invalid escape, or not at all.
> - The reference checks the header fields in the order magic, version, size, too-large, type, and
>   then stops at the first unit that meets a condition. One difference in reporting follows from
>   §3.5: the reference reads all the one bits of a run code before comparing the length with the
>   limit. When the one bits run past the end of the input, it reports truncation where a decoder
>   with the early stop reports `run-limit`.

### 7.2 Result of a rejected stream

- A decoder MUST report a rejected stream as an error, and MUST NOT present its image as decoded.
- A decoder MAY already have written part of the image when it detects a condition. The reference
  writes each row into the caller's buffer as soon as it is decoded, and a payload condition can
  arise in the last row. A decoder's interface SHOULD tell callers not to use the output of a
  rejected stream.
- A decoder SHOULD report the reason code and the bit position of the header field or unit at
  fault. The position of a codeword or run code is its first bit. For conditions found in the
  header, the position is:

  | Code | Position |
  |---|---|
  | `truncated`, header (§2.5, including every input of fewer than 6 words) | 0, the start of the header |
  | `magic` | 0 |
  | `version` | 32 |
  | `type` | 64 |
  | `size` | 96 if $\mathit{width} \le 0$, otherwise 128 |
  | `too-large`, a size limit (§7.4) | 96, the first of the two fields |
  | `too-short` (§7.4) | 160, the end of the header |

> *Informative.* The reference reports no bit positions. Positions locate payload units exactly;
> header-level positions carry little information and are fixed above only so that decoders
> agree. `tools/quic_fuzz.py` compares positions only for `escape` and `run-limit` (§8.5).
>
> *Informative.* QUIC has no integrity check of its own. Because almost every bit sequence parses
> (§7.1), corruption often goes undetected: in the probes of §8.5, a quarter of all single-bit
> flips decoded without error to a different image. Detecting corruption is the transport's job.

### 7.3 Where the reference decoder differs (informative)

The rules of §7.1 do not come from the reference decoder's checks. This section is for testing a
decoder against it. In every check of §8.5, a decoder that follows this specification with SPICE's
size limit (§7.4) and the reference decoder reached the same verdict, and the same samples when
both accepted, except on two kinds of stream. In both, the reference accepts streams that §7.1
rejects. Its encoder never produces such streams. A decoder with a larger limit, or none, also
decodes the images over $2^{29} - 1$ pixels that the reference refuses.

**K1. Escape values of $2^b$ or more (§3.3).** The reference does not check the value, and goes on
as follows.

- $b = 8$: it uses $s \bmod 256$ instead of $s$ everywhere: as the residual row entry, for the
  sample, and in the model update.
- $b = 5$: $s$ is one of $32 \ldots 36$.
  - The residual row stores $s$ itself.
  - A bucket lookup with $s$ as the context uses $s \bmod 32$ (§4.4).
  - The model update adds the escape length $P_k + S_k$ to $C[k]$ for every rank $k$ (§4.5).
  - The sample equals the prediction, as if $\operatorname{unfold}(s)$ were 0 (§4.1).

**K2. Run lengths of $2^{31}$ or more (§3.5).** The reference reads every one bit of a run code
before comparing the length with the limit, and it adds up the length in a signed 32-bit integer.

- A length from $2^{31}$ to $2^{32} - 1$ becomes negative, and the stream is rejected.
- A length of $2^{32}$ or more wraps modulo $2^{32}$. The run is accepted if the wrapped value is at
  most the limit.
- Reaching $2^{32}$ takes at least 131 072 one bits in a single run code (131 101 from run index
  0), about 16 KiB.
- The run index is updated as §3.5 describes, and ends at 30.

Neither behaviour is a conformance option: §3.3 and §3.5 require a decoder to reject both. They
are described so that differential testing can tell them apart from real disagreements. When a
decoder and the reference disagree, the difference is explained by K1 or K2 if the following
three things all hold:

- the reference accepts the stream;
- the decoder rejects it;
- the unit where the decoder rejects is one of these:
  - for K1, an escape codeword whose value is $2^b$ or more;
  - for K2, a run code whose exact length is $2^{32}$ or more, and whose length modulo $2^{32}$ is
    at most its limit.

`tools/quic_decode.py --compat` emulates both behaviours. It agrees with the reference on every
probe and fuzz stream of §8.5.

### 7.4 Resource limits

**Image size.** The format puts no upper limit on $W \times H$ beyond the range of the signed
32-bit fields of §2.3, so a header can claim nearly $2^{62}$ pixels. Uniform areas cost almost
nothing to code: the reference encodes a uniform $8192 \times 8192$ GRAY image, 64 MiB of samples,
in 19 492 bytes. A decoder MAY therefore refuse a stream whose $W \times H$ exceeds a limit it
documents, reporting it with the code `too-large` (§7.1). Any product of $W$ and $H$ must be
computed without overflow, for example in 64 bits.

> *Informative.* Limits in the SPICE implementations in use:
>
> | Implementation | Limit |
> |---|---|
> | spice-common `common/quic.c` [QUIC-REF], decoder, used by clients built on spice-gtk | $W \times H \le 2^{29} - 1$ (536 870 911), checked right after the header, as `too-large` does. It accepts $2^{29} - 1$ exactly. |
> | spice-common `common/quic.c`, encoder, used by the SPICE server | None. |
> | spice-common `common/canvas_base.c` [QUIC-REF], the client's image path | Width and height must equal the image descriptor's (§2.6). |
> | spice-html5 [SPICE-HTML5], a client in JavaScript | None of its own. It allocates $4WH$ bytes, and draws into browser image data, whose size the browser limits. |
>
> So no SPICE client decodes a stream over $2^{29} - 1$ pixels, though the format allows one. Both
> quic-py and the checker `tools/quic_decode.py` use SPICE's limit, which at 4 bytes per pixel
> allows an output of 2 GiB.

- A decoder SHOULD apply some limit and document it, and SHOULD let its caller set a smaller one,
  on $W$, $H$ or $W \times H$.
- The decoder SHOULD check its limit right after the header, before it allocates the output.
- A stream over the limit is refused, not rejected: that does not make it invalid.

**Lower bound on the input.** Row 0, and columns 0–2 of every later row, are always coded by
symbols (§6.3), and every codeword is at least one bit long. So every valid stream has
$E \ge E_{\min}$, where

```math
E_{\min} = 160 + C \cdot \bigl(W + (H - 1) \cdot \min(W, 3)\bigr)
```

and $C$ is the number of coded channels: 1 for GRAY, 3 for RGB16, RGB24 and RGB32, and 4 for RGBA.

- A decoder MAY reject a stream right after the header if $32(n - 1) < E_{\min}$. Such a stream
  cannot be valid: decoding it would end in `truncated`, or earlier in another condition.
  `quic_decode.py` reports this early rejection as `too-short`.
- This check catches headers that claim far more pixels than the input can hold.
- It does not bound the output size. An RGBA header with $`W = 40\,065`$ and $`H = 13\,399`$ claims
  536 830 935 pixels, just under SPICE's limit of $2^{29} - 1$, and passes the check with less than
  40 KiB of input.

**Working memory.** Apart from the output, the decoder needs the following:

- Per channel:
  - the residual row: $W + 1$ entries of 8 bits;
  - $b$ buckets, each with $b$ counters and a rank;
  - the previous and current rows of samples. Prediction and the run test look back at most one
    row and two columns.
- Per coding state: $r$, $j$ and $w$.

That is $O(W)$ memory in addition to the output. Counters never exceed 46 852 (§4.5), so 16 bits
are enough for them.

**Time.** Decoding takes time linear in $W \times H$ plus the input length.

- A codeword is at most 26 bits long.
- With the early stop of §3.5, a run code that is rejected costs fewer than
  $32 + \mathit{limit} / 2^{15}$ one bits. For a run limit of $2^{29} - 1$, the largest SPICE's
  size limit allows, that is at most 16 414.
- Without the early stop, a run code can be as long as the input. The length must then be
  accumulated in an integer that cannot overflow (§7.3, K2).

**Integer widths.** With SPICE's size limit:

| Quantity | Range |
|---|---|
| Bit position $p$ | $< 32n$ |
| $W$, $H$, and the pixel number $yW + x$ | $< 2^{29}$ |
| Run length during decoding, with the early stop | $\le \mathit{limit} + 2^{15} < 2^{30}$ |
| Counters $C[k]$ | $`\le 46\,852`$ |
| Symbols and residual row entries | $< 2^b$ |
| $r$, $j$, $w$ | $\le 31$, $\le 255$, $\le 63$ |

So with that limit, 32-bit integers suffice for everything except two things:

- $W \times H$, which must not overflow;
- the bit position, for inputs over 512 MiB.

A decoder without that limit needs 64 bits for $W \times H$, the pixel number and the run length.

**Input in pieces.** In SPICE, a stream can arrive in several chunks (§2.6). Whether the last word
received so far may be read depends on whether more input follows (§2.5). A decoder that consumes
input as it arrives must therefore hold back that word until it knows.

## 8. Conformance

### 8.1 Corpus

The `corpus/quic/` directory holds, for each case, `<name>.raw` and `<name>.quic`.

- `<name>.raw` is the encoder input. Rows are tightly packed, top row first, in these layouts:
  - GRAY: Y
  - RGB16: little-endian 16-bit
  - RGB24: B, G, R
  - RGB32: B, G, R, X
  - RGBA: B, G, R, A
- `<name>.quic` is the stream the reference encoder produced from it.

`manifest.json` lists, for each case, the type, size and generator. For every output layout the
reference decoder accepts for that type, it gives the SHA-256 of the decoded image. Decoded RGB32
has X = 0, and decoded RGB16 has bit 15 = 0. A conforming decoder MUST reproduce every listed
hash.

The corpus has 400 cases: all five types, eight synthetic image generators, sizes from $1 \times 1$ to
$70000 \times 2$, and row widths that straddle the 2048-pixel schedule boundaries.

### 8.2 Trace records (informative)

For debugging, a decoder can log one line per unit and per model update. The reference harness
logs the same format, so the two logs can be compared line by line, and the first differing line
locates a divergence.

```
G <p> <b> <k> <s> <length>              codeword at bit position p
R <p> <state> <r> <n> <length>          run code; r is the run index before decoding
U <p> <state> <c> <v> <s> <k> <C0,…>    update of channel c (§4.5): context v, symbol s, then
                                        the bucket's rank and counters after the update
E <p>                                   end of payload (E)
```

The fields are as follows:

- state is `rgb` for the RGB state, `c0` for the Y state of GRAY, and `c3` for the A state of RGBA.
- $c$ is 0, 1, 2 or 3 for R, G, B or A, and 0 for Y.
- The U lines of a pixel follow its G lines, in channel order. Their $p$ is the position after the
  pixel's last codeword.

The first differing line points at the rule to examine:

- A U line whose counters or rank differ points at §4.5 or at the threshold in §5.2.
- A U line that is missing or extra points at §5.2 or §5.3.
- A G line whose rank differs, after identical U lines, points at §4.3 or §4.4.
- An R line where a G line was expected, or the reverse, points at §6.3, or at §4.1 and §4.2 if
  earlier samples were wrong.
- A different run index points at §3.5 or §5.1.
- A different position or value with the same rank points at §3.

### 8.3 Entropy-layer check

`tools/entropy_check.py` implements §1–§3 and nothing else. For each corpus case it replays the
reference decoder's trace. For each unit it takes the rank or the state from the trace, decodes at
the current position as §3 says, and requires the same:

- position;
- value;
- length;
- run index.

It then requires the units to tile the payload with no gaps, and the stream length to equal
$`\lceil E / 32 \rceil + 1`$.

It ignores U lines.

Result on draft 0.4: 400 of 400 cases pass. The cases cover:

- about 1.7 million codewords;
- escape codewords at every rank for both $b = 8$ and $b = 5$;
- 54 182 run codes in all three kinds of state (RGB, alpha, GRAY);
- 13 124 runs of length 0;
- a run of 69 997 pixels, which takes $r$ to 31 and codes a further block there.

### 8.4 Model and pixel check

`tools/quic_decode.py` implements §1–§6 and Annex A. For each corpus case it decodes the stream,
compares its trace with the reference decoder's trace line by line, and compares every decoded
layout with the manifest. The trace comparison includes every U line with its counters.

Result on draft 0.4: 400 of 400 cases pass, and all 644 decoded layouts match the manifest. The
cases cover:

| Step $t$ | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|---|
| Update pixels | 235 225 | 90 251 | 18 107 | 8 705 | 4 535 | 2 367 | 5 569 |
| Halvings | 31 350 | 2 564 | 279 | 271 | 336 | 276 | 250 |

They also include:

- 93 668 updates with a tie;
- 544 halvings after which choosing the rank again would change it;
- 93 257 contexts taken from an earlier row, 28 655 of them non-zero;
- 2 812 rows that start with a skip counter carried over from the previous row;
- 20 065 runs followed directly by an update pixel;
- 121 runs that end at a step boundary inside a row.

To check that the corpus actually tests each rule, `quic_decode.py mutations` repeats the check
with one deliberate misreading at a time. A misreading is exposed when the trace or an image
differs.

| Rule | Misreading | Cases that expose it |
|---|---|---|
| §4.2 | Predict $`\lfloor (A + B + 1) / 2 \rfloor`$ | 173 |
| §4.3 | Set $R[-1]$ to 0 for every row | 317 |
| §4.3 | Run pixels write symbol 0 into the residual row | 47 |
| §4.4 | R, G and B share one set of buckets | 330 |
| §4.5 | On a tie, choose the lowest rank | 384 |
| §4.5 | Choose the rank after halving | 72 |
| §4.5 | Halve when the smallest counter equals $T$ | 153 |
| §5.1 | A shares the RGB state's schedule and run index | 33 |
| §5.2 | Use the previous step's threshold | 107 |
| §5.2 | Count only pixels coded by symbols towards the step | 72 |
| §5.2 | Change step only at the start of a row | 49 |
| §5.3 | Run pixels count down the skip counter | 78 |
| §5.3 | Reset the skip counter at each row | 81 |
| Annex A | Use $K[i] = i \bmod 64$, which is also balanced | 114 |
| §6.3 | Apply the run test from $x = 2$ | 147 |
| §6.3 | Allow a second run code at the same pixel | 67 |
| §6.3 | Bound runs by the row end only | 0, as expected: this changes only which streams are rejected. The run-limit probes of §8.5 expose it. |

### 8.5 Robustness check

`tools/quic_fuzz.py` edits corpus streams and decodes each edited stream in three ways:

- with the reference decoder, used as a black box;
- with `quic_decode.py` following this specification ("strict");
- with `quic_decode.py --compat`, which applies the two behaviours of §7.3 instead of rejecting.

With `--decoder <command>`, another decoder takes the place of strict, so the same checks apply
to it. §8.7 gives the command line it is run with. `quic_fuzz.py corpus --decoder <command>`
checks such a decoder against every hash in the manifest (§8.1).

Each stream gets one verdict:

| Verdict | Meaning |
|---|---|
| agree | strict and the reference both reject, or both accept and produce identical output. |
| known | The reference accepts and strict rejects. compat reproduces the reference exactly, and the first §7.3 behaviour it applied is at the unit where strict stopped. |
| mismatch | Anything else, including any difference between compat and the reference. |
| crash | The reference failed an assertion or died on a signal. |

The tables below also split the streams the reference accepted into those that decode to the
same image as the unedited stream and those that do not. A flip in the padding or the trailer
word, or a cut of 1–3 trailing bytes, leaves the image unchanged.

`probes` edits every corpus stream systematically:

| Probe | Edits |
|---|---|
| truncate | Every whole-word prefix of the stream. Streams over 256 words get a sample of 63 prefixes, including the 7 shortest and the 2 longest. |
| zero-tail | Every bit from a unit boundary on is set to 0, keeping the length. At most 24 boundaries per stream. |
| flip | Every single bit of streams up to 64 words. For longer streams, the 160 header bits and 352 random payload bits. |
| header | Each header word is set to boundary and neighbouring values: magic and version off by one bit; type 0–6, 255 and $2^{32} - 1$; width and height 0–4, $\pm 1$, doubled, halved, swapped, $2^{29} - 1$, $2^{31} - 1$, $2^{31}$ and $2^{32} - 1$, and the values that put $W \times H$ just at and just over $2^{29} - 1$. |
| escape | Existing escape codewords at the ranks where §3.3 allows invalid values get invalid suffixes: up to 6 codewords per stream, 3 values each. The codeword keeps its length, so the rest of the stream stays aligned. |
| run-limit | Run codes re-encoded with $n = \mathit{limit}$ and $n = \mathit{limit} + 1$: every run whose limit is set by a step boundary, and 10 others per stream. |
| run-wrap | The last run code of each coding state re-encoded with length $n + 2^{32}$ (§7.3, K2). |

Result on draft 0.4: 240 305 streams, no mismatch and no crash.

| Probe | Cases | Streams | agree | known: K1 / K2 | Reference accepted: same image / different |
|---|---|---|---|---|---|
| truncate | 400 | 15 001 | 15 001 | 0 / 0 | 0 / 0 |
| zero-tail | 400 | 8 041 | 8 041 | 0 / 0 | 1 / 1 807 |
| flip | 400 | 181 760 | 181 634 | 126 / 0 | 12 423 / 46 326 |
| header | 400 | 17 503 | 17 479 | 24 / 0 | 1 186 / 3 298 |
| escape | 154 | 1 713 | 1 280 | 433 / 0 | 0 / 433 |
| run-limit | 135 | 16 120 | 16 086 | 34 / 0 | 488 / 791 |
| run-wrap | 135 | 167 | 0 | 0 / 167 | 167 / 0 |
| All | | 240 305 | 239 521 | 617 / 167 | 14 265 / 52 655 |

"Cases" counts the corpus cases that offered something to edit: 154 have escape codewords at the
ranks concerned, and 135 have run codes. The tool's own pixel limit (§7.4) skipped 6 streams with
edited headers. Rerun without the limit, all 6 agree: both decoders reject them as `truncated`.

`fuzz` applies one random edit per iteration to a random corpus stream of at most 16 KiB: bit
flips, byte and word overwrites, truncation, zeroed tails, deleted or inserted bits, duplicated
words, splices of two streams of the same type, header edits, re-encoded run codes, and invalid
escapes. Iteration $i$ draws from its own generator, seeded from the run's seed and $i$, so any
failure can be replayed on its own.

Result on draft 0.4, 200 000 iterations with seed 1: no mismatch and no crash.

| Edit | Streams | agree | known: K1 / K2 | Reference accepted: same image / different |
|---|---|---|---|---|
| One bit flipped | 45 598 | 45 568 | 30 / 0 | 4 149 / 11 412 |
| 2–8 bits flipped | 23 270 | 23 265 | 5 / 0 | 52 / 1 922 |
| Byte overwritten | 18 541 | 18 533 | 8 / 0 | 1 721 / 3 816 |
| Word overwritten | 11 319 | 11 313 | 6 / 0 | 1 210 / 2 110 |
| Truncated at a byte | 11 497 | 11 497 | 0 / 0 | 174 / 0 |
| Tail zeroed | 11 511 | 11 511 | 0 / 0 | 2 570 / 2 112 |
| 1–40 bits deleted | 13 766 | 13 756 | 10 / 0 | 2 684 / 3 048 |
| 1–40 bits inserted | 13 664 | 13 651 | 13 / 0 | 2 910 / 5 290 |
| Words duplicated | 6 813 | 6 809 | 4 / 0 | 3 502 / 1 202 |
| Two streams spliced | 11 388 | 11 363 | 25 / 0 | 2 418 / 3 279 |
| Header word edited | 13 836 | 13 806 | 30 / 0 | 775 / 2 361 |
| Run code re-encoded | 9 587 | 9 527 | 60 / 0 | 1 310 / 431 |
| Invalid escape | 9 210 | 4 946 | 4 264 / 0 | 706 / 3 558 |
| All | 200 000 | 195 545 | 4 455 / 0 | 24 181 / 40 541 |

What the runs show:

- **The reference never crashed.** No stream made it fail an assertion or die on a signal.
- **§7.3 is complete for these streams.** compat agreed with the reference on every stream,
  rejections included. Every case where the reference accepted a stream that strict rejected was
  explained by K1 or K2.
- **K1, the invalid escapes, is fully characterised.** In the escape probe the reference accepted
  425 of 1 418 $b = 8$ streams and 8 of 295 $b = 5$ streams, and compat reproduced every image exactly.
  Each $b = 5$ detail of §7.3 matters: on those 8 streams, unfolding $s \bmod 32$, clamping the
  context to 31, or taking the code lengths of $s \bmod 32$ each changes at least one image.
- **K2, the run-length wrap, is real.** The reference accepted all 167 wrapped run codes, each
  over 131 000 bits long, and decoded every one to exactly the original image.
- **Segments bound runs.** 7 107 runs that end at a step boundary, in 37 cases, were re-encoded
  one pixel too long. The reference and strict reject every one at that run. A decoder
  that bounds runs by the row end instead (the last mutation of §8.4) gets past all of them.
- **Corruption often goes unnoticed.** Of the 181 760 single-bit flips, 46 326 (25 %) decoded
  without error to a different image, and 12 423 (7 %) to the same image.
- **The reason codes agree.** When both reject, strict and the reference report the same §7.1
  code, with three expected exceptions:
  - strict's early length check (§7.4, `too-short`) fires before the reference runs out of input
    or meets an over-long run;
  - strict's early stop on a run (§3.5) reports `run-limit` where the reference reads the one
    bits past the end of the input and reports truncation;
  - strict stops at an invalid escape, while the reference decodes on and fails later.

### 8.6 Independent implementation (informative)

A second decoder, quic-py, was written to test whether §1–§7 are enough on their own. Its
implementer worked under clean-room rules and had:

- draft 0.5 of this specification, and later draft 0.8 (see below);
- the paper;
- the corpus and the reference's traces;
- the reference as a binary, used as a black box;
- the tools of §8, which it ran but did not read.

It had no QUIC or SFALIC source code. quic-py is written in Python 3 with the standard library
only, and licensed MIT or Apache-2.0. It is the only implementation of this specification written
without access to the reference implementation's source. It is deliberately naive: it reads one
bit at a time, recomputes $P_k$, $N_k$ and $S_k$ on every use, and finds the run limit $e - x$ of
§6.3 by scanning columns. Every decision in it cites a section of this specification, the paper,
or one of 23 recorded implementation choices, and every file it cites is pinned by SHA-256.

Results, with draft 0.5:

| Check | Result |
|---|---|
| §8.1 corpus | 400 of 400 cases; 644 of 644 layout hashes. |
| §8.2 traces | 400 of 400 identical to the reference's, on the first full run. |
| §8.5 probes | 240 305 streams, with the counts of the §8.5 table: 239 515 agree, 617 K1 and 167 K2 known, and the same 6 streams skipped by the tool's pixel limit. No mismatch, no crash. |
| §8.5 fuzz, 200 000 iterations, seed 1 | The counts of the §8.5 table: 195 545 agree, 4 455 known (all K1). No mismatch, no crash. |
| §8.5 fuzz, 100 000 iterations, seed 20261208, rerun by the editor | 97 861 agree, 2 139 known (all K1). No mismatch, no crash. |
| §6.4, all 25 type and layout pairs | The same 17 pairs refused as by the reference; identical output for the other 8. |

When both decoders rejected a stream, every pair of reason codes was one that §8.5 expects.

What the results show:

- **§1–§7 are sufficient.** A decoder written from them, without the reference's source, matched
  every trace on its first full run.
- **No decoding rule was unclear.** The implementer raised two questions, both about how errors
  are reported, and draft 0.5 answers them (§6.4, §7.2). Draft 0.5 changes no decoding rule, and
  writing quic-py from it raised no further question. The decoder of `tools/` reports the header
  positions of §7.2; run again with it, the probes of §8.5 give the same counts.
- **A literal §6.3 is slow on hostile input.** Scanning for $e$ costs $O(W)$ per run code, so a
  wide row with a run code every few pixels costs $O(W^2)$. A $262144 \times 2$ GRAY stream with
  87 380 run codes took 2 273 s, against 10.3 s with $e$ computed by the formula in §6.3. The
  slowdown grows with the width: 4× at $W = 4096$, 55× at $W = 65536$.

**Update to draft 0.8.** On 2026-12-09 quic-py was brought up to draft 0.8. Its implementer
compared drafts 0.5 and 0.8 with `diff` and found no normative change: the 25 sentences with
MUST, SHOULD or MAY and the text of §1–§8 outside the informative additions are identical. Only
quic-py's comments and documents changed. It keeps the column scan of §6.3 and uses the closed
form of $e$ only as a cross-check in a test, as a 23rd recorded choice. Every check above was run
again: §8.1, §8.2 and §6.4 on macOS (arm64), and the §8.5 probes and 200 000-iteration fuzz run
on Linux x86_64 (Ubuntu 24.04, Python 3.12.3) against a Linux build of the reference from the
same source revision. Every count was the same as with draft 0.5. The Linux build is pinned in
the clean-room package; it reproduces all 400 traces and 644 layout hashes.

### 8.7 Command-line contract for decoders under test

The tools of §8 run a decoder under test as

```
<decoder> <in.quic> <out.raw> [<as-type>]
```

where `<decoder>` is the command the tool is given, which may end in a subcommand, such as
`quicdec decode`.

- `<as-type>` is the output layout: `gray`, `rgb16`, `rgb24`, `rgb32` or `rgba`, the layouts of
  §8.1 in lower case, as the manifest names them. Omitted, it is the stream's own type. The tools
  of §8 write these names exactly, and only those the manifest lists for the stream. How a
  decoder reads other spellings is its own choice; a name it does not take is an error in the
  request.
- `<out.raw>` receives the image in the layout of §8.1: rows top row first, tightly packed, RGB16
  as little-endian 16-bit values with bit 15 = 0, and RGB32 with X = 0.
- Exit status:
  - 0: the stream is valid, and `<out.raw>` holds its image.
  - 1: the stream is rejected. Standard error holds the line `reject <code> <position>`: a code
    of §7.1, or `too-short` (§7.4), and the bit position of §7.2, in decimal. `<out.raw>` may be
    missing or partly written (§7.2).
  - 2: the decoder refuses the request: an `<as-type>` it does not offer for the stream's type
    (§6.4), or a usage or I/O error. It writes no output.
  - Any other status, or death by a signal, is a failure of the decoder.
- A refusal under a size limit (§7.4) is reported either as `reject too-large 96` with status 1,
  or with status 2. The tools of §8 set no limit and count status 2 as a failure. So a decoder run
  by them reports its limit with status 1, or applies none on its command line.
- Standard error may hold other lines; the tools read only the `reject` line. They do not read
  standard output.

> *Informative.* The LZ and GLZ specifications define contracts in the same style, but with
> status 4 for a usage or I/O error. This one is older, and keeps the 2 that the tools of §8 and
> quic-py use.
>
> The reference driver `quicref decode` takes the same arguments, but reports no reason codes. It
> exits 1 when the library returns an error, which covers some rejected streams and a layout not
> offered; 2 when the library stops on a fatal error, such as a truncated stream; 3 when an
> assertion fails; and 4 for a usage or I/O error. It uses only the whole 32-bit words of its
> input.

---

## Annex A. Skip constants K[0…255] (normative)

The update schedule (§5) draws skip counts from this sequence, starting at $K[0]$ for every coding
state of every image. Each value is in $0 \ldots 63$. Row labels give the index of the first value in the
row.

```
  0:  2 23 19 21  7 18 40 14 12 32 47 44 36  6 18 11
 16:  4 19 42 29 16 63 57 51 16  3  5 14 15 30 20  9
 32: 36 45  3 57 61  0  8  5 41 14 43 27 43 59 31 35
 48: 39 60 42 38 13 54 62  1 26  3 11 61 52 34  7 48
 64:  4 59 22 12 22  8 50  4 10  6 44  8 11 46 31 51
 80: 53 17  1 43 46 60 36 54 10 27 39 44 22 41 23  2
 96: 44  0 40 53 40 48 16 43 32 28 33 12 20  2 56 62
112: 55 58 18 20 13 55 38 29 57 19 49 33 47 63 59  0
128: 35 61 19 25 46 38 60  4 35  1 26 40 28 10  5 14
144: 25 18 48 49 20 59 62 34 46  7 33 52 34 58  9 29
160:  8 55 62 60 37 36 37 50  6  3 10 28 48 24 26 61
176: 57 30 11 54  2  6 50 47  7 17 35 53 32 12 23 17
192:  5 21 49 55 51 45 52 27 39 25 39 63 22 24 42 52
208: 56 38 41 41 56 32 13 24 26 51 27 56 58 37 24 42
224: 15 28 17 30 31 15 16 23 25 54 33 34  1 29 31 50
240: 53 21 49 15 47  9  0 58 37 45 30 13  9 45 63 21
```

SHA-256 of the 256 values as bytes, in order:
`049c5ce52b57f4f89a5804ffdfc5b13dddb6dd6ff7df339671b23759fe705b22`.

(Informative) The values are the low 6 bits of the 256-entry table in `tabrand.c` of
[SFALIC-SW]. `quic.c` of [QUIC-REF] copies that table unchanged, all 32 bits of every entry. Both
were checked against the files pinned in Annex C. Annex D gives the terms of both sources.

Each value $0 \ldots 63$ occurs exactly four times. A draw with mask $m = 2^j - 1$, where $j \le 6$,
uses $K[i] \bmod 2^j$, that is `K[i] & m`. Over any 256 consecutive draws, every skip count
$0 \ldots m$ therefore occurs equally often.
(Informative) This is the property that makes the paper's update frequency exact. Substituting any
other sequence silently changes which pixels update the model, so the decoder produces wrong
images without reporting an error.

(Informative) The full table has a further property that this format does not use. Its low 8 bits
form a single cycle through $0 \ldots 255$: following $i \mapsto T[i] \bmod 256$ from any index
visits every index once. SFALIC 03 [SFALIC-SW] keeps a disabled draw function that walks the
table this way, and its comment states that it requires the cycle and that the table has it.
Since $K[i] = T[i] \bmod 64$, that cycle cannot be recovered from $K$ alone, and a decoder does
not need it.

## Annex B. Code family values (informative)

These follow from §3.2 and were computed by `tools/entropy_check.py --tables`. "Invalid" marks
escape suffix values that §3.3 rejects.

$b = 8$

| $k$ | $P_k$ | $N_k$ | $S_k$ | Plain lengths | Escape length | Escape symbols |
|---|---|---|---|---|---|---|
| 0 | 18 | 18 | 8 | 1…18 | 26 | 18…255; suffix values giving 256…273 invalid |
| 1 | 18 | 36 | 8 | 2…19 | 26 | 36…255; 256…291 invalid |
| 2 | 18 | 72 | 8 | 3…20 | 26 | 72…255; 256…327 invalid |
| 3 | 18 | 144 | 7 | 4…21 | 25 | 144…255; 256…271 invalid |
| 4 | 15 | 240 | 4 | 5…19 | 19 | 240…255 |
| 5 | 7 | 224 | 5 | 6…12 | 12 | 224…255 |
| 6 | 3 | 192 | 6 | 7…9 | 9 | 192…255 |
| 7 | 1 | 128 | 7 | 8 | 8 | 128…255 |

$b = 5$

| $k$ | $P_k$ | $N_k$ | $S_k$ | Plain lengths | Escape length | Escape symbols |
|---|---|---|---|---|---|---|
| 0 | 21 | 21 | 4 | 1…21 | 25 | 21…31; 32…36 invalid |
| 1 | 15 | 30 | 1 | 2…16 | 16 | 30…31 |
| 2 | 7 | 28 | 2 | 3…9 | 9 | 28…31 |
| 3 | 3 | 24 | 3 | 4…6 | 6 | 24…31 |
| 4 | 1 | 16 | 4 | 5 | 5 | 16…31 |

At the top rank $k = b - 1$, every codeword is $b$ bits long: it is $s$ written in $b$ bits with the
most significant bit inverted. For example, at $b = 8$ and $k = 7$, $s = 179$ ($10110011_2$) is coded
`00110011`, and $s = 0$ is coded `10000000`.

## Annex C. References (informative)

Each cited work that is a file is pinned by its SHA-256. Files taken from a git repository are
also given with the commit and their git blob id (`git hash-object`). Either hash identifies the
exact text, so a reader can fetch the work again and check it. The SHA-256 can be checked with
`shasum -a 256` or `sha256sum`.

| Tag | Work |
|---|---|
| [RFC2119] | S. Bradner, "Key words for use in RFCs to Indicate Requirement Levels", RFC 2119, 1997. Cited by number. |
| [JPEG-LS] | ITU-T Recommendation T.87 (ISO/IEC 14495-1), JPEG-LS. Cited by number, for the table $J$ of §3.5 only. |
| [SFALIC] | R. Starosolski, "Simple fast and adaptive lossless image compression algorithm", *Software: Practice and Experience* 37(1):65–91, 2007, DOI 10.1002/spe.746. Read as the author's preprint (below). |
| [QUIC-REF] | spice-common, the reference implementation. Repository `https://gitlab.freedesktop.org/spice/spice-common.git`, commit `242a9d5148380758d613139873ab69d8a238166e` (2026-11-27). LGPL-2.1-or-later. |
| [SPICE-HTML5] | spice-html5, a SPICE client in JavaScript. Repository `https://gitlab.freedesktop.org/spice/spice-html5`, commit `85262d0a4f9c0d9996575e0afa57d680fcf5bd6f` (2026-11-03). LGPL-3.0-or-later. Read only for its limits (§7.4). |
| [SPICE-SERVER] | The SPICE server. Repository `https://gitlab.freedesktop.org/spice/spice.git`, commit `3c863c1ebdedd02959e35d34312347d78276d0c5` (2026-11-27). LGPL-2.1-or-later. Read only for the note in Annex D.2. |
| [RH-PROMISE] | Red Hat, "Red Hat's patent promise", edition of 2017-09-21, `https://www.redhat.com/en/about/patent-promise`. Pinned by its edition date. |
| [SFALIC-SW] | SFALIC v04, the software by R. Starosolski (upstream `https://sun.aei.polsl.pl/~rstaros/sfalic/`). Read from the GitHub mirror `bigfug/fugio-sfalic`, commit `c1d694258054cf500af67efee32a115a351b2ff1` (2019-10-20), directory `SFALIC/`, and checked against the author's own 03 and 04 archives (below). No file of the archives or the mirror names a licence or holds a copyright notice. |
| [SFALIC-WEB] | The SFALIC download page, `https://sun.aei.polsl.pl/~rstaros/sfalic/`, which offers the 03 and 04 archives and states the terms quoted in Annex D. |
| [STAROSOLSKI-HAB] | R. Starosolski, "Summary of academic achievements", the English summary (Załącznik 3) of the author's habilitation application, 27 pages, PDF created 2016-11-25. |

[SFALIC], author's preprint:

| File | SHA-256 | Bytes |
|---|---|---|
| `https://sun.aei.polsl.pl/~rstaros/papers/s2006-spe-sfalic.pdf` (28 pages, created 2006-12-20) | `55319cb5ac82699df2a632e180f0805c4db00ba6687736bb1defd76b10fcbc0c` | 791 263 |
| Plain text of that PDF, made with `pdftotext -layout` (Poppler 26.08.0); `cleanroom/quic/paper/sfalic-preprint.txt` | `cc9db0cf3e52fba3e5f7f88137e239dfe33e77016f61839dda3f2a3d21d0954a` | 93 950 |

[QUIC-REF], the files that make up the codec, and `common/canvas_base.c`, the client's image path
(§2.6, §7.4); then the files of [SPICE-HTML5] read for §7.4:

| File | Git blob | SHA-256 | Bytes |
|---|---|---|---|
| `common/quic.c` | `681531677fbd6c3bca5e482c77bb709d4465ef8e` | `61b90583d40e02f2ab292fbcadebf29f4f4798aff5c284c3dc6cced26c2a23a6` | 46 664 |
| `common/quic.h` | `4bfe927aaedfe9348c72fdf2b47b83c900d1c5dc` | `a33c0dcb480d2b0dfefc07caab516b81dd568e40b8024beccf5d800cd4748e78` | 2 451 |
| `common/quic_config.h` | `df92f520698574f3894c7dfbd1345d65d0fbb21c` | `6791ef209289cc120894ff17aa4633990ca15e14b63d1a6dc36e521e4b97f00c` | 1 267 |
| `common/quic_family_tmpl.c` | `6cc051b36889f773fe5401e204db6245d99e27df` | `64dc286c9ad53e366478e504ba976a2b9bc086d6fac508e735b59aa8a512ad8a` | 3 962 |
| `common/quic_tmpl.c` | `ebae992d642a657a7505b3ca0e8145310805f32f` | `44e3eb7e588684f0a85afeb4eacf3c75d271bda645566e084a8ae7990c42c107` | 22 881 |
| `common/canvas_base.c` | `016b586daa5fbe144785670b3cecb45aa5a8cc32` | `a5807b9b11c55127c17632a2cfe612bd7546daeb71c892c87831813a2b2f3b89` | 120 610 |
| spice-html5 `src/quic.js` | `2d84d442f7c7a2ea18e6dd33caa1e08f1de87c6f` | `1a710bc6eeb60565d016b5d6bfd70d49a7a1abe5e4b88aa9bed1f8da71cf8566` | 44 720 |
| spice-html5 `src/spicetype.js` | `8b2c398278df0c5fe69646bd0af9ea8254420e0d` | `79f68a17b16c20d1eb4eeb747a4b03464e409e9cb87e99d7c84dd1dfc4758bc0` | 12 779 |

[SPICE-SERVER], the files read for Annex D.2:

| File | Git blob | SHA-256 | Bytes |
|---|---|---|---|
| `server/spice-bitmap-utils.c` | `50903e386b85e4942cbc9d5ec7115602c0cdbd66` | `9dcd8b4e7db2a81000a28a6b531638b66c009c5c086c3a01bcefe1809a5459b8` | 8 695 |
| `server/spice-bitmap-utils.tmpl.c` | `a104cb271582217e6670bda4c4585987d8d06469` | `1becf4199d5a4e9a3e737cb16eec404d9ec1cc035609ad273fedf42eb3e67189` | 4 249 |
| `server/dcc.cpp` | `2aaca4d777fe68d960364f7d2be9d032c36751e3` | `94e0743d39873f5b6b2380168f1a7767910baaa204fa3e238d51be2c38e57c12` | 43 936 |

[SFALIC-SW], the files consulted:

| File | Git blob | SHA-256 | Bytes |
|---|---|---|---|
| `SFALIC/tabrand.c` | `807325d64cb58b9e7fb59a16c838812356c05090` | `60c13db5cc6f5c5e1ac7e87272686e29f2a527ef2bcb44d4c8fd7c56355fadce` | 3 533 |
| `SFALIC/tabrand.h` | `19369a3c442bc42526c67c6cf987f7c2c5dca326` | `1670235e40f42ff5434ebe3e25cd65179edb2bf0003c0754481566c742f9d039` | 303 |
| `SFALIC/cdfstat.c` | `92ea90086fe68224871c3c7ca467c23c921bef74` | `60f278c0623c31ded6f4b043d0224109e5475ac379a544397c72ad6d11c1221c` | 23 553 |
| `SFALIC/cdftypes.h` | `e395b8aebe85f5bcdf1c7a805d585569f57cb48e` | `1571e1a359eb13e672737a5314e704a9740f2e8952ec3dcaf5c993d313cf5246` | 367 |
| `SFALIC/taskparams.c` | `5b1dc97848214bf07c3cb81847743ff3576941eb` | `8a519c4b4568d9a35953f9cb6aff2c12f99b5f2839c0940ddfaf07de34d7abcd` | 2 283 |
| `SFALIC/taskparams.h` | `d4e484ec575d3ea47b2aad4d5afa9a82dbfa714b` | `a515243d4cc0e1bd3d5c00516001ee81bf47238be43ac383296709e1ba01c806` | 2 021 |
| `SFALIC/sfalic-04-readme.txt` | `e416ddafd8901d99ee01756072848039079a1ef0` | `520c9b33ba2024f1a6ca138f0357ed0955a9ebd26b178bed26c25fae6fd8c614` | 2 746 |

[SFALIC-SW], the author's archives, downloaded 2026-12-08:

| File | SHA-256 | Bytes |
|---|---|---|
| `https://sun.aei.polsl.pl/~rstaros/sfalic/sfalic-03-src.zip` | `16697eb6a3ca9c8af5323bd5753e49deec8b7089b360fc4310206d6bd9606cbd` | 28 302 |
| its `tabrand.c` | `5c165a0f12bd459b788a78dd9a51e70d7d47b794f67b2d7e7102bf209c227d03` | 4 351 |
| `https://sun.aei.polsl.pl/~rstaros/sfalic/sfalic-04-src.zip` | `fb68174cecddcb13bf2eef53de3e54fca3bf2347df1aa9012ac68a02ace35ad3` | 27 573 |
| its `tabrand.c` | `c0096936596a05d79c6ee1f550ead86c4f94cf9851f417866640447d6fe76c0d` | 3 593 |

All three copies of `tabrand.c` hold the same table. The mirror's `tabrand.c`, `tabrand.h`,
`cdftypes.h`, `taskparams.c` and readme are the 04 archive's files with CRLF line ends converted
to LF. Its `cdfstat.c` and `taskparams.h` were edited by the mirror, to move global state into a
structure and to replace asserts with error returns. Nothing this specification takes from them
changed.

[SFALIC-WEB] and [STAROSOLSKI-HAB]:

| File | SHA-256 | Bytes |
|---|---|---|
| `https://sun.aei.polsl.pl/~rstaros/sfalic/` (HTML), downloaded 2026-12-08 and again 2026-12-09, the same both times | `03567b90da455490389ac84e7039deb06bc9b824beae274a2a4a41d8bc5be20a` | 3 806 |
| `https://sun.aei.polsl.pl/~rstaros/wniosek/3-autoreferat-w-jezyku-angielskim.pdf`, downloaded 2026-12-09 | `9ecf4f46e93d592ba9a3852dae5f2b8b5465bc7af08fbe74d0e19ae665f4cb9a` | 2 144 600 |

Test material of §8. `corpus/quic/manifest.json` holds the SHA-256 of every expected decoding; its own
SHA-256 is `6b790bae4fe2e298c65441d382fa73c38d2f9a99f70f7a768beeae264d1014da`. `SHA256SUMS` at the
top of the project lists every file of the corpus, the traces, the tools and the harness. In the
clean-room package, `cleanroom/quic/SHA256SUMS` does the same.

## Annex D. Intellectual property (informative)

This annex records where the material this specification takes from other people's work comes
from, on what terms it was published, and on what grounds it is used here, so that readers can
judge for themselves. It states facts. It is not legal advice.

### D.1 The skip constants of Annex A

Annex A is the only part of this specification taken from source code. The rest describes
behaviour in the editor's own words, or comes from the paper [SFALIC] and from [JPEG-LS], the
origin of the table $J$ of §3.5.

What the sources say:

| Source | Terms |
|---|---|
| [SFALIC-SW]: the author's 03 and 04 archives, and the mirror | None. No file names a licence or holds a copyright notice. |
| [SFALIC-WEB]: the page the archives are downloaded from | The implementation "is intended for research purposes only" and is provided as is, without warranty. The page names no licence. |
| [QUIC-REF] | `quic.c` holds the whole 32-bit table under LGPL-2.1-or-later, with Red Hat's copyright line and a comment that the codec is based on SFALIC by its author. That licence is Red Hat's. No document seen records the terms on which Red Hat took the SFALIC code. |
| [STAROSOLSKI-HAB], §4b.4, PDF page 8 | The author writes that QUIC in SPICE is directly based on the SFALIC sources, which make up most of QUIC's code. The author also writes that people asked several times to use the SFALIC implementation, that the author agreed each time, and that Red Hat's is the only such use whose outcome the author knows. No licence terms are given. |

The grounds on which this specification includes the values:

1. **Only what a decoder needs.** Annex A holds the low 6 bits of each entry: 256 values in
   $0 \ldots 63$, 192 bytes of information. It does not hold the 32-bit table, and this
   specification holds no code from either source. A decoder has no way around these values: any
   other sequence decodes wrong pixels without reporting an error (Annex A).
2. **No design in the values beyond that.** §2.5 of [SFALIC] says the skip counts only need to
   be pseudo-random, and that even the simplest generator would do. The one property the format
   relies on, that each value $0 \ldots 63$ occurs four times (Annex A), follows from the low
   bytes of the table being a permutation of $0 \ldots 255$.
3. **The author's statement** in [STAROSOLSKI-HAB], summarised in the table above.
4. **Attribution.** §0, Annex A and Annex C name SFALIC, its author, and the files the values come
   from.

No written permission from the author that covers this specification is on record.

### D.2 Patents

On 2026-12-09 the editor made a brief patent search. It used web searches for patents on SFALIC,
on the reduced model update frequency method of §2.5 of [SFALIC], on LOCO-I and [JPEG-LS], and
by SPICE's developers at Qumranet and Red Hat. It also used the list of the author's patents in
[STAROSOLSKI-HAB] (§4b.1 and the bibliography, PDF pages 4 and 26). No patent database was
searched systematically. The claims of each patent found were read on the same day, from Google
Patents. The status given for each is the one Google Patents shows, from IFI CLAIMS data; it was
not checked with the patent offices. What follows summarises the claims. It does not construe
them, and it is not a freedom-to-operate opinion. Patents are cited by number.

No patent on SFALIC, on the reduced model update frequency method, or on QUIC was found. These
were found:

| Patent | Status | Claims | Bearing on this format |
|---|---|---|---|
| PL 224996 B1, on application P.393036 (filed 2010-11-24), by the author of SFALIC | Granted 2016-08-24, published 2017-02-28. Whether it is still in force was not checked. A Polish patent has effect in Poland only, for at most 20 years from filing: here until 2030-11-24. | 10. Claim 1: transform the R, G and B components of a colour image into R, $R - G$ and $R - B$, then compress the result. The other claims add the layout of the samples (interleaved or by plane, preferably of 8 or 16 bits), lossless compression, negated differences, a transform module of two $(N+1)$-bit subtractors, and its place in a camera's processing chain. | None found. QUIC applies no transform across channels: each channel is coded on its own (§4). |
| PL 227649 B1, on application P.394125 (filed 2011-03-07), by the same author | Granted, published 2018-01-31. Draft 0.12 called it pending. In force not checked; at most until 2031-03-07. | 14. Claim 1: as above, but into R, $R - G$ and $G - B$. The other claims add negated differences, differences taken modulo the range of a component and offset by a constant (preferably half the modulus), and lossless compression by [JPEG-LS] or JPEG 2000 (claims 4 and 12). | As above. |
| PL 229208 B1, on application P.396766 (filed 2011-10-25), by the same author | Granted, published 2018-06-29. Draft 0.12 called it pending. In force not checked; at most until 2031-10-25. | 10. Claim 1: before lossless compression or after decompression, replace at least one component of a colour or multispectral image by a weighted sum of that component and another component filtered to reduce noise; the weights may be negative and need not sum to 1. The other claims add the layout of the samples, a linear smoothing filter, JPEG 2000, a variant in modular arithmetic, and the slices of volume data. | As above. |
| US 5,680,129 (Hewlett-Packard, filed 1995-07-18) | Expired at the end of its term, 2015-07-18. | 46. LOCO-I, the basis of [JPEG-LS]: prediction from the neighbours to the north, west, north-west and north-east; contexts from quantised gradients; context-specific Huffman or Golomb-Rice codes; an alphabet extended with runs of constant residuals; and a near-lossless mapping. The formulas of claims 1 and 17 are images on Google Patents and were not read. | Expired. QUIC takes the table $J$ of §3.5 from [JPEG-LS]. |
| US 8,392,596 B2 (Red Hat, filed 2009-05-26, by a SPICE developer) | Lapsed for non-payment of the 12th-year maintenance fee, effective 2025-03-05. | 21. Independent claims 1, 11 and 16: a host finds, in an image to be shown at a client, a region whose rate of change across a sequence of images shows it to be streaming video and a region whose rate shows it to be text. It compresses the two by different methods, the first giving the smaller output, and sends both. The other claims add lossy and lossless methods, detection from drawing commands, a virtual machine, and time stamps. | None. The claims are about how a server chooses to code regions of a screen; they say nothing of an image format. |
| US 9,025,898 B2 (Red Hat Israel, filed 2009-04-06, by SPICE developers) | In force. The 4th-, 8th- and 12th-year fees were paid, the last on 2026-10-27. Google Patents gives its adjusted expiry as 2032-07-30. | 19. Independent claims 1, 10 and 15: for each image of a stream, give each pixel of at least part of the image one of three scores, according to whether it is identical, similar or different to one or more of its neighbours. Compare the average score with a threshold to decide whether the image as a whole is real-life or artificial content, choose a compression method on that basis, compress the image with it, and send it to a client. Claims 5, 13 and 19 set the scores: zero for identical, a positive value for a difference above a threshold, a negative value for one below it. Claims 7 to 9 add a virtual machine. | None for a decoder, which neither chooses a method nor compresses. The SPICE server makes a choice of this kind (below). |
| US 9,369,721 B2 (Red Hat Israel; a continuation, filed 2012-09-14, of an application of 2009 by SPICE developers) | In force. The 12th-year fee falls due in 2027. Google Patents gives its adjusted expiry as 2030-06-16. | 18. Independent claims 1, 9 and 14: a host searches a shared dictionary of segments of images already sent to a client and, on a match, sends an identifier of the earlier image, a location in it and a length in place of the pixels. Claims 7, 8, 17 and 18 add a client that decodes such references and keeps a window of earlier images. The GLZ decoder specification in this repository summarises it with its parent, US 8,355,585. | None found. A QUIC image refers to no other image. |

**The SPICE server's choice of QUIC (informative).** In its two automatic modes, `auto_glz` and
`auto_lz`, the SPICE server [SPICE-SERVER] chooses between QUIC and LZ or GLZ for each RGB image
that QUIC can code, by sampling it (`server/dcc.cpp`, `server/spice-bitmap-utils.c` and
`server/spice-bitmap-utils.tmpl.c`). It takes every 15th pixel and compares it with the pixels to
its right, below, and below to the right. Each pair scores 0.5 if the pixels are identical, 1.0 if
they contrast (a component differs by at least 60, or by at least 8 in 16-bit pixels), and −0.25
otherwise. If the average score is below a threshold, −0.03 for 24- and 32-bit pixels and 0 for
16-bit pixels, the server sends the image as QUIC. That is a step of the kind US 9,025,898
claims; its scores are not the values of claims 5, 13 and 19. The step belongs to an encoder. A
decoder of this specification decodes whatever QUIC stream it is given, and makes no such choice.
Whether an encoder that does falls within a claim is a legal question this document does not
answer.

Red Hat's patent promise [RH-PROMISE] says that Red Hat will not enforce its patents against
software distributed under a licence approved by the Open Source Initiative or the Free Software
Foundation whose matching source code is available to the public free of charge, on the conditions
it states. It binds Red Hat's subsidiaries, which include Red Hat Israel. MIT and Apache-2.0 are
such licences.
