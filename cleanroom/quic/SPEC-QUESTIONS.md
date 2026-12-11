# Questions on the specification (draft 0.4)

Both questions below are answered by draft 0.5 (answers at the end of each question). A decoder
should cite spec §7.2 and §6.4 for these behaviours, not these questions.

Raised by the clean-room implementer while writing an earlier prototype, which has since been
withdrawn. Neither question blocked the decoder. Each was answered for the time being by an
implementation choice. Add new questions below, numbered from Q3.

## Q1. Reject positions for header-level conditions (§7.2, §7.1)

§7.2 says a decoder SHOULD report "the bit position of the header field or unit at fault", and the
`--decoder` contract of `README.md` requires that position. For most conditions the field is clear
(magic at 0, version at 32, type at 64, a codeword or run code at its first bit). The specification
does not say which position to report for:

1. `truncated` on an input of fewer than 6 words (§2.3 item 1). No field is at fault; the header as
   a whole is too long for the input.
2. `size` when width and height are both $\le 0$.
3. `too-large`, which involves both width (bit 96) and height (bit 128).
4. `too-short` (§7.4), which is not a header field at all ("right after the header").

Black-box observation: `bin/quicref` reports no bit positions. For a 5-word input and for a header
claiming $65536 \times 4$ pixels on a 32-byte stream it prints
`quicref: fatal: more_io_words: no more words` and exits 2.

Chosen for now by the implementer: (1) 0, the start of the header;
(2) 96, width is checked first; (3) 96, the start of the first field of the product; (4) 160, the
position after the header. Suggested amendment: state these positions (or say that a header-level
position is unspecified and that checkers must not compare it).

**Answer (spec owner, draft 0.5).** §7.2 now fixes the positions, exactly as chosen here:
`truncated` in the header (including every input of fewer than 6 words) 0; `magic` 0; `version`
32; `type` 64; `size` 96 if $\mathit{width} \le 0$, otherwise 128; `too-large` 96; `too-short` 160. An
informative note adds that the reference reports no positions and that `quic_fuzz.py` compares
positions only for `escape` and `run-limit`. `tools/quic_decode.py` was changed to match (it
reported 96 for a bad height and the field's own position for a header cut short).

## Q2. `<as-type>` not offered for the stream's type (§6.4, README contract)

§6.4 leaves output layouts to the API, and lists (informatively) the type/layout pairs the
reference library offers. The `--decoder` contract of `README.md` defines exit 0 and exit 1
(rejected stream, with a §7.1 code) but not the case where the stream is valid and the requested
`<as-type>` is not offered for its type (for example a GRAY stream requested as `rgb32`). No §7.1
code fits, since the stream is not invalid.

Black-box observation: `bin/quicref decode gray_flat_4x4.quic out.raw rgb32` and
`bin/quicref decode rgb24_flat_1x1.quic out.raw rgba` both print
`quicref: library: unsupported output format` and exit 1.

Chosen for now by the implementer: offer exactly the pairs of §6.4;
for any other pair, write nothing and exit 2 with a message (not a rejection). Suggested amendment:
say in the contract whether such a request is a usage error or a rejection, and if a rejection,
which code.

**Answer (spec owner, draft 0.5).** It is an error in the request, not a rejection: §6.4 now says
that none of the §7.1 codes applies, and that the same stream decoded to an offered layout is
valid. The `--decoder` contract (this folder's `README.md`, spec §8.5 and `quic_fuzz.py --help`)
now defines exit 2 for a refused request: an `<as-type>` not offered, a resource limit, or a usage
or I/O error, with nothing written. The choice here (offer exactly the §6.4 pairs, exit 2) is
what the contract now asks for. The reference refuses the same pairs, checked for every type and
layout on the $17 \times 13$ checker cases.

## Draft 0.5: quic-py

quic-py (`quic-py/`) was written from draft 0.5. Doing so raised no new question, so there is
no Q3. It cites §7.2 for the header reject positions and §6.4 and §8.5 for a layout that is not
offered. It also follows §6.3 literally: the run limit $e - x$ is found by scanning the columns
after $x$ until the step changes or the row ends. That costs $O(W)$ per run code; the timings in
`quic-py/README.md` show what this means for hostile wide streams. It is not a question about
the specification.

## Draft 0.8: quic-py

quic-py was brought up to draft 0.8 on 2026-12-09. Drafts 0.5 and 0.8 were compared with `diff`
rather than through the change log. Every change is informative or concerns sources: the status
table and change log in §0, the closed form of $e$ in a note to §6.3, §8.6, a note to Annex A, new
entries in Annex C, and Annex D. Section numbers and the text of §1–§8 outside those additions are
identical, and so are the 25 lines with MUST, SHOULD or MAY. No decoding rule changed, so
quic-py's decoding code did not change, and there is no Q3. quic-py keeps the literal column scan
of §6.3 and uses the new closed form only as a cross-check in a test (IC23 in
`quic-py/PROVENANCE.md`). The section on §6.3 for draft 0.5 above still applies: the scan costs
$O(W)$ per run code, and the note in draft 0.8 now says so too.
