# Questions on the LZ specification, draft 0.7

These questions came up while writing `lz-py/` from draft 0.7 of the specification (now
`spec/lz-decoder-spec-draft-0.7.md`, SHA-256
`2c1664e51d025fcc51843539586d5ce9b884a1ae0cb21ff317dfd8d12c23d877`), under the rules of
`README.md`. Each says what the specification says, what was observed (only by running
`bin/lzref`, never by reading it), and what `lz-py` does meanwhile. The implementation choices
(IC…) are listed in `lz-py/PROVENANCE.md`.

None of them blocked the work: `check`, `probes` and `fuzz` pass without relying on any of
them. Questions 1, 2 and 4 are about the request (§4.4, §7.5), not about which streams are valid.

## Status in draft 0.8

Draft 0.8 (`spec/lz-decoder-spec.md`, SHA-256
`814f6f281d67612cc4925b5577cc6c638b448c89f65645d90e8f8c2b7cc6f318`) answers them as below. Line
numbers are those of draft 0.8. Each answer agrees with what `lz-py` already did, so `lzdec.py` is
unchanged.

| Question | Draft 0.8 | Where | Status |
|---|---|---|---|
| Q1 Palette length when no palette is needed | An error in the request whether or not the output type uses the palette. The tools give a palette only with a palette type, and only whole entries. The informative note records that `lzref` ignores an unused palette and drops a partial last entry | §7.5, lines 553–556 and 565–566 | Answered |
| Q2 Decoding into existing pixels | It is the JPEG_ALPHA case: the XXXA stream is decoded into the JPEG image's 4-byte pixels, and is the reference client's only decoding into existing pixels. Every other output type writes every byte. §5.2 rules 3 and 4 apply | §5.1 (informative), lines 353–358 | Answered |
| Q3 Spelling of `<as-type>` | Names as §2.2 writes them (`RGB32`). The tools write numbers in decimal digits only, with no sign, leading zero or space. Other spellings are the decoder's own choice | §7.5, lines 548–552 | Answered |
| Q4 Size refusal and error in the request together | The decoder MAY report either; neither writes output | §4.4, lines 334–335 | Answered. The order of the checks within the request stays unspecified; every one of them exits 2, so it shows only in the message |
| Q5 Names that differ from the package | §7.4 records that the folder held the corpus as `corpus/` and no `tools/lz_decode.py`. §7.1 and §7.2 keep `corpus-lz/`, and the references to QUIC stay; neither affects a decoder | §7.4, lines 509–512 and 535–536 | Closed, no change. Nothing open |

No question remains open that affects a decoder.

## Q1. A palette whose length is not a multiple of 4, when no palette is needed (§7.5)

**Spec.** §7.5: "`<palette.bin>` is the palette: 32-bit entries, little-endian. Every entry is
used, however many; PLT1 uses only entries 0 and 1 (§4.3). A length that is not a multiple of 4 is
an error in the request." The sentence has no condition. §4.4 counts as errors in the request
only an output type not offered and RGB32 from a palette type without a palette of 2 entries.

**Observed** with `bin/lzref` (macOS arm64) on `corpus/plt8_few_15x3.lz`:

| Request | Palette file | `lzref` | `lz-py` |
|---|---|---|---|
| `5` (PLT8 as PLT8) | 5 bytes | exit 0, decoded | exit 2 |
| `11` (A8 as A8), on `corpus/a8_few_17x13.lz` | 5 bytes | exit 0, decoded | exit 2 |
| `8` (PLT8 as RGB32) | 5 bytes | exit 1, "a palette is missing or too small" | exit 2 |
| `8` (PLT8 as RGB32) | 9 bytes (2 entries and 1 byte) | exit 0; output identical to that with the first 8 bytes | exit 2 |

So the reference driver ignores a palette it does not use, and drops a partial last entry.

**Question.** Is a length that is not a multiple of 4 an error in the request only when the
palette is used (RGB32 from a palette type), or always, as the sentence reads? And should a
partial last entry be an error even where the reference drops it? `tools/lz_fuzz.py` would count
`lz-py`'s exit 2 against `lzref`'s exit 0 as a mismatch, if it ever passed such a palette; in the
runs of `probes` and `fuzz` it did not (no mismatch).

**Meanwhile.** `lz-py` follows the sentence as written: any palette whose length is not a
multiple of 4 is an error in the request (exit 2), whatever the output type (IC6).

**Draft 0.8: answered** (§7.5, lines 553–556). "A length that is not a multiple of 4 is an error in
the request, whether or not the output type uses the palette." A partial last entry is therefore
an error too. The tools of §7 give only whole palettes, and only with palette types. The
informative note (lines 565–566) records what `lzref` does, as observed above. `lz-py` already
does this, so nothing changed.

## Q2. "Decoding into existing pixels (§5.1)" (§4.3)

**Spec.** §4.3, XXXA row: "Decoding into existing pixels (§5.1) leaves the other three bytes as
they are; in a buffer the decoder creates, they are 0." §5.1 describes the carriers, and says that
JPEG_ALPHA carries an XXXA stream for its alpha channel, but says nothing about decoding into
existing pixels.

**Question.** Is "decoding into existing pixels" the JPEG_ALPHA case, where the alpha is written
into the JPEG image's pixels? Is it meant only for XXXA, or for other output types too? If it is
part of the decoder's interface, a sentence in §4.3 or §5.1 would help, together with §5.2 rule 4
("A failed image leaves the destination as it was").

**Meanwhile.** The library takes an optional `into`, a `bytearray` of $4 \cdot W \cdot H$ bytes,
only for XXXA decoded as XXXA. It writes the fourth byte of each pixel, and only after the whole
stream has been decoded, so a rejected stream leaves it as it was (IC7). The command line always
writes a new buffer, as §7.5 says.

**Draft 0.8: answered** (§5.1, informative, lines 353–358). Decoding into existing pixels is
the JPEG_ALPHA case. The client decodes the JPEG image into 4-byte pixels, then the XXXA stream
into the same pixels: each unit sets the fourth byte, and the other three keep the JPEG colour. In
the reference client it is the only such decoding. Every other output type writes every byte, so
a new buffer and an existing one give the same result. §5.2 rules 3 and 4 apply. `lz-py`'s `into`
(XXXA as XXXA only, written only after the whole stream decodes) matches this, so nothing changed.

## Q3. Spelling of `<as-type>` (§7.5)

**Spec.** §7.5: "`<as-type>` is the output type, as a number of §2.2 or its name". It does not say
how a number is written (sign, leading zeros, spaces) or whether names are case-sensitive.

**Observed** with `bin/lzref` on `corpus/a8_few_17x13.lz` (README: it takes only numbers):

| `<as-type>` | `lzref` | `lz-py` |
|---|---|---|
| `A8`, `foo`, empty | exit 1, "unsupported output format" | `A8` decodes (exit 0); the others exit 2 |
| `0`, `12`, `-1` | exit 1, "unsupported output format" | exit 2 |
| `08`, `+8` | exit 0 (decoded as RGB32) | exit 0 |
| ` 8` (leading space), `8x` | exit 0 (decoded as RGB32) | exit 2 |
| `0x8` | exit 1, "unsupported output format" | exit 2 |

So the reference driver reads a leading decimal number and ignores what follows it.

**Question.** Should §7.5 say how a number is written? The tools of §7 pass plain decimal numbers,
so this matters only to other callers.

**Meanwhile.** `lz-py` reads an argument made only of ASCII decimal digits, with an optional
sign, as a number, and anything else as a name, compared exactly with the names of §2.2 (`RGB32`,
not `rgb32`). A number or name that is not a type of §2.2 is an error in the request (IC8).

**Draft 0.8: answered** (§7.5, lines 548–552). A name is matched "as §2.2 writes it (`RGB32`)".
The tools of §7 write numbers "in decimal digits only, with no sign, leading zero or space", and
"How a decoder reads other spellings is its own choice." `lz-py`'s exact name match is now what
§7.5 says. Its reading of other number spellings (IC8) remains its own choice, as §7.5 allows.
Nothing changed.

## Q4. Order of a size refusal and an error in the request (§2.5, §4.4)

**Spec.** §2.5: a decoder that applies a size limit "SHOULD check it right after the header,
before it allocates any output". §4.4: an error in the request "MAY [be reported] before reading
the payload", and the informative note says the reference checks the output type after the header
(§2.3). When a stream is over the limit and the request is also in error, the specification does
not say which one is reported. Both write no output, and `tools/lz_fuzz.py` counts both as a
rejection, so it matters only for the exit status (1 or 2).

**Meanwhile.** `lz-py` checks, in this order: the header (§2.3), its size limit (§2.5), then the
request (§4.4), then the payloads (§3, §4.5). Within the request: the output type's spelling, the
palette's length, the output type for the stream's type, then the palette's size (IC3).

**Draft 0.8: answered** (§4.4, lines 334–335). "When the stream is also over a size limit the
decoder applies (§2.5), it MAY report either; neither writes output." `lz-py` reports the size
refusal, which this allows. The order of the checks within the request is still not specified.
It needs no answer, since all of them are errors in the request with exit 2. Nothing changed.

## Q5. Editorial: names that differ from this package

These do not affect the decoder, and are noted only in case the package and the specification are
meant to match:

- §7.1 and §7.2 call the corpus `corpus-lz/`; this package has it as `corpus/`.
- §7.2, §7.3 and §2.5 refer to `tools/lz_decode.py`, which is not in this package (as expected
  under the clean-room rules).
- §3.4's informative note and §1.2 refer to QUIC [QUIC-SPEC], which is not in this package. Nothing
  in LZ depends on it.

**Draft 0.8: closed, no change.** §7.4 (lines 509–512) records that the folder held the corpus as
`corpus/` and did not hold `tools/lz_decode.py`. Lines 535–536 say this question was about those
names. §7.1 and §7.2 keep `corpus-lz/`, and the references to QUIC stay. None of this affects a
decoder, and nothing is left open.
