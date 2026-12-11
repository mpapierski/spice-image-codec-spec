# Provenance of quic-py

## Sources

Every decision in quic-py comes from the specification, from the paper where the specification
names it as the origin of a technique, or from an implementation choice recorded in part C. The
decoder was written from draft 0.5 and brought up to draft 0.8, and it was checked with exactly
these files. Paths are relative to
`cleanroom/`.

| Role | Path | SHA-256 |
|---|---|---|
| Specification, draft 0.8 (normative where it says so), cited as `Spec §n` | `spec/quic-decoder-spec.md` | `16897d36e3e0d66368f49483617ac6035ffa434884654a1628984de27fa35510` |
| Specification, draft 0.5, from which quic-py was first written; used only to compare with draft 0.8 | `spec/quic-decoder-spec-draft-0.5.md` | `19077734b9754b7ff36e4b69d1d790d150d21493569c7bfb45d95ad8e252df11` |
| Paper [SFALIC], author's preprint as text, cited as `Paper §n [SFALIC]` | `paper/sfalic-preprint.txt` | `cc9db0cf3e52fba3e5f7f88137e239dfe33e77016f61839dda3f2a3d21d0954a` |
| Corpus manifest (spec §8.1) | `corpus/manifest.json` | `6b790bae4fe2e298c65441d382fa73c38d2f9a99f70f7a768beeae264d1014da` |
| Reference traces (spec §8.2), 400 files, each listed in `SHA256SUMS` | `traces/*.trace` | `bba52f788a5277217c979f8a3bee46ace960a1a20f9cd929b7fc3ed5013e2b01` (of the output of `shasum -a 256 traces/*.trace`, run in `cleanroom/`) |
| Package checksums, covering everything above and below | `SHA256SUMS` | `581567c4c3f1d42e6428264f9fbd6466d4ecefa9cf56c65ed93a3fc3cf2c126d` |
| Reference decoder, black box | `bin/quicref` | `5a2a4e07bb33d6f5cb8797275ecfbe2b39c2f06a80f34f625fae1cba9ec8aa51` |
| Reference decoder with tracing, black box | `bin/quicref-trace` | `1a84ec2fd920f51500c8536a8de6d473979a3c6f7f838d71cc08aa660119c146` |
| Reference decoder, Linux x86_64 build by the spec owner, black box; used for the probes and fuzz runs on smaug | `bin/quicref-linux-x86_64` | `7c4f16572a3c1a61ada8dd2269270a608206b0653f29a63635bfb2cec199dbb5` |
| Reference decoder with tracing, Linux x86_64 build, black box; pinned only, not run by quic-py's checks | `bin/quicref-trace-linux-x86_64` | `605ab2b60f461f532b99b6bd28b64ef2ca290b40eb49e8d234ec533b3a31a0a2` |
| Checker, run only | `tools/quic_fuzz.py` | `0aad238e6894303e96be59a41459697b9e63a3df441c60bcda15c2760300a3de` |
| Used by the checker, run only | `tools/quic_decode.py` | `e668b0ab1d4ec94732f25f79cbe3b3494b2852e5e5c9de8985e239d874c39060` |
| Used by the checker, run only | `tools/entropy_check.py` | `918688b1e6916f025280d61e0811800a23832d4adce5c2ed2e2dd7a176f4502a` |

Works cited by tag, as in spec Annex C:

- [SFALIC] R. Starosolski, "Simple fast and adaptive lossless image compression algorithm",
  *Software: Practice and Experience* 37(1):65–91, 2007. Read only as `paper/sfalic-preprint.txt`
  (hash above). The code cites its §2.2–§2.5.
- [JPEG-LS] ITU-T T.87. Not read; the table $J$ is taken from spec §3.5, which names [JPEG-LS] as
  its origin.
- [RFC2119] The meaning of MUST, SHOULD and MAY, as spec §0 says.

How the sources were used:

- The implementer did not open `tools/`. The three files were hashed, not read, and nothing in
  quic-py imports them.
- `bin/quicref` and `bin/quicref-linux-x86_64` were run, never disassembled. `bin/quicref` was
  used to encode the test streams of the timing measurements in `README.md`, for the §6.4 layout
  comparison, and as the reference inside `quic_fuzz.py` on the Mac. `bin/quicref-linux-x86_64`
  was used only as the reference inside `quic_fuzz.py` for the probes and fuzz runs on smaug.
  quic-py's checks never run `bin/quicref-trace`: `traces/` holds its output.
- No other QUIC or SFALIC source code was consulted.
- An earlier prototype by the same implementer was withdrawn. quic-py was written again from the
  specification and owes nothing to it.

### Update from draft 0.5 to draft 0.8

All citations in quic-py are to draft 0.8. On 2026-12-09 the two drafts were compared with `diff`
(186 lines of output), without relying on the change log. What was checked:

- **Sections.** The headings of §0–§8 and Annexes A–C are identical in both drafts, with the same
  numbers and titles. Draft 0.8 only adds Annex D. So every `Spec §n` citation in the code, the
  tests, this file and `README.md` names the same section as before.
- **Text of the cited sections.** Outside the hunks listed next, the two drafts are identical
  line for line. So every cited section holds the same text, and the quotes in the code (§6.3 in
  `quicpy/schedule.py`) are still verbatim.
- **Normative statements.** Both drafts contain 25 lines with MUST, SHOULD or MAY, and the
  sentences that contain them are identical. Part A therefore still covers every one of them,
  with the same section numbers.
- **What draft 0.8 adds.** All of it is informative, or concerns sources rather than decoding:
  - §0: the date; a row in the status table saying §1–§7 are sufficient (citing §8.6); the change
    log; a sentence pointing to Annex D.
  - §6.3: an informative note that gives $e$ in closed form, and says a column scan gives the
    same $e$ at $O(W)$ per run code. See IC23.
  - §8.6: the results of quic-py itself, with draft 0.5.
  - Annex A: an informative note on a property of the full 32-bit table that $K$ does not
    carry, and that a decoder does not need.
  - Annex C: three more pinned works ([SFALIC-SW] archives, [SFALIC-WEB], [STAROSOLSKI-HAB]).
    quic-py reads none of them.
  - Annex D (informative): where Annex A comes from, the terms of its sources, and a patent search.
- **Constants.** $K$ (Annex A), $J$ (§3.5), the thresholds (§5.2) and the §7.2 position table are
  in unchanged lines.

No hunk changes a decoding rule, a rejection, a reported position or the trace format, so the
decoding code is unchanged. Only comments and documents were edited.

Check the hashes with `shasum -a 256 -c SHA256SUMS` in `cleanroom/`, and the spec, paper and
manifest against the table above. The line numbers below refer to the files as delivered. The
comments in the code carry the same citations, so they stay findable if lines move.

## A. Normative statements (MUST, MUST NOT, SHOULD, MAY)

| # | Spec | Statement | Where, or why not |
|---|---|---|---|
| N1 | §1.3 | A decoder MUST use only the first $`\lfloor \mathit{len}/4 \rfloor`$ words. | `quicpy/bits.py:19`. Test `InputLength`. |
| N2 | §2.3 | A decoder MUST reject the stream if (1) the input has fewer than 6 words; | `quicpy/header.py:56`. Test `HeaderRejections`. |
| N3 | §2.3 | … (2) magic $\ne$ `0x43495551`; | `quicpy/header.py:77` |
| N4 | §2.3 | … (3) version $\ne 0$; | `quicpy/header.py:80` |
| N5 | §2.3 | … (4) type is not in $1 \ldots 5$; | `quicpy/header.py:96`; the types, `quicpy/header.py:17` |
| N6 | §2.3 | … (5) width $\le 0$ or height $\le 0$, as signed 32-bit integers; | `quicpy/header.py:83`–`90`; `signed32`, `quicpy/header.py:47` |
| N7 | §2.3 | … (6) width $\times$ height $> 2^{29} - 1$, without overflow. | `quicpy/header.py:92` (Python integers do not overflow) |
| N8 | §2.5 | An encoder MUST follow the payload with zero bits and a zero trailer word. | Not applicable: quic-py is a decoder. The tests' stream builder does it (`tests/helpers.py`). |
| N9 | §2.5 | The header, every codeword and every run code MUST end at bit position $32(n-1)$ or earlier; a decoder MUST reject the stream otherwise. | `quicpy/bits.py:39` (`readable_end`) and `quicpy/bits.py:57` (checked for every bit); the decoder reports `truncated` at the start of the unit, `quicpy/decoder.py:182`, `:219`; header, `quicpy/header.py:56`. Test `test_missing_trailer`. |
| N10 | §2.5 | A decoder MUST NOT reject a stream because the padding bits or the trailer word are not zero. | By construction: nothing reads past $E$. Test `test_trailing_bytes_and_trailer`. |
| N11 | §2.5 | A decoder MUST ignore words after the trailer. | By construction: decoding stops at $E$ (`quicpy/decoder.py:156`); later words serve only as look-ahead (N9). |
| N12 | §3.3 | A decoder MUST reject an escape codeword whose value is $2^b$ or more. | `quicpy/codes.py:61`; reported at the codeword's first bit, `quicpy/decoder.py:222`. Test `test_invalid_escape`. |
| N13 | §3.5 | A decoder MUST reject the stream if $n > \mathit{limit}$, with $n$ the exact run length. | `quicpy/codes.py:100`; reported at the run code's first bit, `quicpy/decoder.py:185`. Test `test_run_over_limit`. |
| N14 | §3.5 | The length MUST NOT be allowed to wrap around. | `quicpy/codes.py:100`: Python integers do not wrap. |
| N15 | §3.5 | A decoder SHOULD stop reading one bits as soon as $n$ exceeds the limit. | Implemented, `quicpy/codes.py:90`. |
| N16 | §7.1 | A decoder MUST reject a stream if one of the listed conditions holds. | `truncated` N2, N9; `magic` N3; `version` N4; `size` N6; `too-large` N7; `type` N5; `escape` N12; `run-limit` N13. Codes: `quicpy/errors.py:10`–`17`. |
| N17 | §7.1 | Apart from resource limits, a decoder MUST NOT reject a stream for any other reason. | The only rejections are those of N16 and `too-short` (N26, which §7.4 allows because such a stream cannot be valid). Zero-length runs, a run equal to its limit and any pixel values are accepted (`quicpy/decoder.py:159`–`256`). Tests `test_run_equal_to_limit`, corpus. |
| N18 | §7.2 | A decoder MUST report a rejected stream as an error. | `Rejected`, `quicpy/errors.py:21`; `decode_stream` returns it, `quicpy/decoder.py:66`; the command line exits 1 with `reject <code> <position>`, `quicpy/cli.py:90`. |
| N19 | §7.2 | A decoder MUST NOT present the image of a rejected stream as decoded. | No `Image` is returned with an error (`quicpy/decoder.py:43`, `:66`); the command line writes no output file (`quicpy/cli.py:91`). Test `test_contract`. |
| N20 | §7.2 | A decoder MAY already have written part of the image. | Not used: the image is returned only on success. |
| N21 | §7.2 | A decoder's interface SHOULD tell callers not to use the output of a rejected stream. | Moot by N19; stated in the package docstring, `quicpy/__init__.py:15`. |
| N22 | §7.2 | A decoder SHOULD report the reason code and the bit position of the header field or unit at fault; a unit's position is its first bit; header positions as in the §7.2 table. | `Rejected(code, position)`, `quicpy/errors.py:21`. Units: `quicpy/decoder.py:174`, `:213`. Header table: `quicpy/header.py:26`–`31`, used at `:59`, `:79`, `:82`, `:87`, `:90`, `:95`, `:99`; `too-short` at 160, `quicpy/decoder.py:108`. Test `test_header`. |
| N23 | §7.3 | A decoder MUST reject both K1 and K2. | K1 by N12; K2 by N13 and N14 (the early stop rejects long before $2^{32}$). |
| N24 | §7.4 | A decoder SHOULD let its caller set a smaller limit on $W$, $H$ or $W \times H$. | `DecodeOptions.max_pixels`, `quicpy/decoder.py:12`, a limit on $W \times H$; refusal is `ResourceLimit`, `quicpy/errors.py:40`, not a rejection. Test `test_resource_limit_is_not_a_rejection`. |
| N25 | §7.4 | The decoder SHOULD check that limit right after the header, before it allocates the output. | `quicpy/decoder.py:102`, before any channel or row exists. |
| N26 | §7.4 | A decoder MAY reject right after the header if $32(n-1) < E_{\min}$. | Implemented, on by default: `quicpy/decoder.py:108` (`too-short`, position 160, §7.2). Test `test_early_length_check`. |
| N27 | §8.1 | A conforming decoder MUST reproduce every listed hash. | `quicpy/layouts.py:30` (`to_layout`); checked by `tests/test_corpus.py` (644 of 644) and `quic_fuzz.py corpus`. |

## B. Definitions, section by section

| Spec | Rule | Code |
|---|---|---|
| §1.1 | $2^n$, $\operatorname{mask}(n)$, `a >> n`, $`\lceil \log_2 x \rceil`$ | `quicpy/arith.py:8`, `:18`, `:23`, `:28` |
| §1.2 | Little-endian words; bits from bit 31 down; bit position $p$; peek and read | `quicpy/bits.py:18`, `:50`, `:57`, `:70`, `:76` |
| §2.1 | Five header words; magic and version values; payload at 160 | `quicpy/header.py:8`, `:10`, `:31`, `:54` |
| §2.2 | Types, coded channels, $b$ | `quicpy/header.py:17` |
| §2.4 | $E$, the position after the last unit | `quicpy/decoder.py:156` |
| §3.2 | $L$, $P_k$, $N_k$, $S_k$, codeword lengths (recomputed on every use) | `quicpy/codes.py:12`, `:15`, `:20`, `:26`, `:31` |
| §3.3 | `decode_symbol` | `quicpy/codes.py:40` |
| §3.5 | $J$, `decode_run` | `quicpy/codes.py:70`, `:74` |
| §4.1 | unfold, reconstruction | `quicpy/model.py:13`, `:27` |
| §4.2 | Prediction | `quicpy/model.py:32`; $A$ and $B$, `quicpy/decoder.py:229` |
| §4.3 | Residual row; $R[-1]$ before each row; $R[x] \leftarrow s$; context $v = R[x-1]$; runs leave it alone | `quicpy/model.py:97`–`119`; `quicpy/decoder.py:146`, `:149`, `:228`, `:209`, `:191` |
| §4.4 | bucket($v$); $b$ buckets per channel; counters 0 and rank $b-1$ at the start | `quicpy/model.py:48`, `:54`, `:97` |
| §4.5 | Rank selection; update with ties to the largest rank, rank chosen before halving, halving only when $m > T$ | `quicpy/decoder.py:211`; `quicpy/model.py:64` |
| §5.1 | Coding states, in coding order, with $r$, $j$, $w$ set to 0 | `quicpy/schedule.py:70`; `quicpy/decoder.py:125`–`131` |
| §5.2 | Pixel number, step, skip mask, thresholds, segments | `quicpy/schedule.py:32`, `:35`, `:40`, `:45`; `quicpy/decoder.py:241` |
| §5.3 | Skip counter and updates | `quicpy/schedule.py:89`; `quicpy/decoder.py:242`–`254` |
| §6.1 | Rows, then states in order | `quicpy/decoder.py:133`–`155` |
| §6.2 | `decode_row` | `quicpy/decoder.py:159` |
| §6.3 | Run test; at most one run code per pixel; run limit $e - x$ by a literal column scan; run pixels | `quicpy/decoder.py:259`, `:168`, `:173`; `segment_end`, `quicpy/schedule.py:50`; `quicpy/decoder.py:194` |
| §6.4 | Samples; a layout not offered is an error in the request, not a rejection | `quicpy/layouts.py:15`, `:30`; `RequestError`, `quicpy/errors.py:53`; command line exit 2, `quicpy/cli.py:110` |
| §7.1 | Reason codes | `quicpy/errors.py:10`–`18` |
| §8.1 | Raw layouts; RGB16 expansion $(v \ll 3) \mid (v \gg 2)$ (§2.2) | `quicpy/layouts.py:30`, `:24` |
| §8.2 | Trace records G, R, U, E | `quicpy/decoder.py:187`, `:224`, `:248`, `:156`; `--trace`, `quicpy/cli.py:77` |
| §8.5 | Command-line contract: exit 0, 1 with `reject <code> <position>`, 2 for a refused request | `quicpy/cli.py:1`; exit 1 at `:94`; exit 2 at `:44`, `:53`, `:62`, `:70`, `:86`, `:97`, `:110`, `:117` |
| Annex A | $K[0 \ldots 255]$ | `quicpy/schedule.py:12`; SHA-256 and balance checked by `tests/test_spec.py` `AnnexA` |
| Annex B | Derived values (informative) | Not used; checked by `tests/test_spec.py` `AnnexB` |

Paper citations in the code, where the spec gives the paper as the origin of a technique:

- Paper §2.2 [SFALIC]: the residual mapping and the predictor $(A + B)/2$ (`quicpy/model.py`).
- Paper §2.3 [SFALIC]: the limited-length Golomb–Rice code family, $l_{\max}$ and $\pi_k$
  (`quicpy/codes.py`).
- Paper §2.4 [SFALIC]: counters per rank, context buckets, ties to the highest rank
  (`quicpy/model.py`).
- Paper §2.5 [SFALIC]: the reduced model update frequency method (`quicpy/schedule.py`).

## C. Implementation choices

| # | Choice | Why | Where |
|---|---|---|---|
| IC1 | Deliberately naive. One bit read at a time. $P_k$, $N_k$, $S_k$ recomputed on every use. $2^n$ by repeated doubling, both logarithms by counting, no shift or mask operators, no derived tables. The run limit $e$ is found by a literal column scan. | The user's request. | `quicpy/__init__.py:10`, `quicpy/arith.py`, `quicpy/bits.py:76`, `quicpy/codes.py`, `quicpy/schedule.py:50` |
| IC2 | Python 3, standard library only; package `quicpy`, one module per part of the spec. | The task brief. | `quicpy/__init__.py:18` |
| IC3 | The whole input is converted to a list of words up front. | The simplest form of the word sequence of §1.2. | `quicpy/bits.py:12` |
| IC4 | Bit positions are Python integers. | §7.4: 32 bits overflow for inputs over 512 MiB. | `quicpy/bits.py:14` |
| IC5 | For an empty input, the readable end is 0. | Avoids a negative end; such input is rejected by §2.3 anyway. | `quicpy/bits.py:43` |
| IC6 | peek(1) obeys the look-ahead rule like read. | §3.3 peeks only bits it then consumes, so this rejects exactly what §2.5 rejects. | `quicpy/bits.py:62` |
| IC7 | Errors are exceptions: `Rejected` (§7.1), `ResourceLimit` (§7.4), `RequestError` (§6.4), and an internal `OutOfInput` turned into `truncated` at the unit's first bit. | §7.4 and §6.4 say a refusal does not make a stream invalid; §7.2 wants the unit's position. | `quicpy/errors.py:4`, `:58` |
| IC8 | The text of a rejection is `reject <code> <position>`. | The command-line contract of §8.5. | `quicpy/errors.py:35` |
| IC9 | Header checks run in the order magic, version, size, too-large, type. | §7.1 allows any order; its informative note gives this as the reference's order, so the reported codes agree with it. | `quicpy/header.py:73` |
| IC10 | Type and layout names `gray`, `rgb16`, `rgb24`, `rgb32`, `rgba`. | The manifest keys (§8.1) and the `<as-type>` names of §8.5. | `quicpy/header.py:15`, `quicpy/layouts.py:11` |
| IC11 | The image is one list of rows per channel, each row a list of $W$ integers, and rows are appended as decoding reaches them. | The simplest layout. Memory follows the rows actually decoded, not the size the header claims (§7.4). | `quicpy/model.py:110`, `quicpy/decoder.py:31`, `:136` |
| IC12 | Counters are Python integers in a plain list. | The simplest type; §4.5 notes 16 bits suffice. | `quicpy/model.py:60` |
| IC13 | $R[x]$ is stored at list index $x + 1$, so $R[-1]$ is element 0. Entries start at 0. | The simplest indexing. §4.3 (informative) notes every entry is written in row 0 before it is read, apart from $R[-1]$, which §4.3 sets. | `quicpy/model.py:99`, `:114`, `:118` |
| IC14 | `DecodeOptions(max_pixels=None, early_length_check=True, trace=False)`, a `decode()` entry point, and an internal decoder object. | Exposes the §7.4 SHOULD and MAY. The early check cheaply refuses headers that claim far more pixels than the input holds. | `quicpy/decoder.py:12`, `:71`, `:80` |
| IC15 | The decoder keeps (channel, $v$, $s$) of each channel of a pixel until the §5.3 update. | §5.3 updates after every channel of the pixel is decoded. | `quicpy/decoder.py:203` |
| IC16 | Trace records are collected and written for a rejected stream too. | The trace is a debugging aid (§8.2), most useful on failure. | `quicpy/decoder.py:44`, `quicpy/cli.py:77` |
| IC17 | Offer exactly the §8.1 layouts, for exactly the type and layout pairs §6.4 (informative) lists. | §6.4 leaves layouts to the API; these are the pairs the reference offers and the manifest hashes. | `quicpy/layouts.py:3` |
| IC18 | Command line `quicdec.py decode <in> <out> [<as-type>] [--trace <file>]`, with `--trace` allowed anywhere. | The §8.5 contract plus the task brief. | `quicpy/cli.py:19`, `:36` |
| IC19 | The command line sets no resource limit. | So that it decodes every stream the spec accepts; the library offers the limit (N24). | `quicpy/cli.py:72` |
| IC20 | An internal error (a bug) exits with status 3 and a traceback. | Python's default status for an uncaught exception is 1, which the contract reserves for rejections. | `quicpy/cli.py:22` |
| IC21 | `quicdec.py` puts its own directory on `sys.path`. | `python3 -I` does not, and the entry point must work with or without `-I`, from any directory. | `quicdec.py:4` |
| IC22 | The corpus checks run cases in parallel (thread or process pool), with temporary files under `TMPDIR`. | Test speed only; the decoder is single-threaded. | `check_traces.py:7`, `tests/test_corpus.py:4` |
| IC23 | Material that is new since draft 0.5 is informative, and the decoder does not use it. In particular, the run limit $e$ is still found by the literal column scan of §6.3, not by the closed form of the §6.3 informative note. The closed form appears only in a test, as an independent cross-check of the scan. | The normative §6.3 rule is unchanged, and the note says the scan gives the same $e$. Following §6.3 literally is part of the naive design (IC1), which the brief asked for. The cost is $O(W)$ per run code, $O(W^2)$ per row on hostile input; `README.md` measures it. A decoder that must resist such input should use the closed form instead. | `quicpy/schedule.py:50`; `tests/test_spec.py:214` |

23 implementation choices in all.

## D. Spec questions

`../SPEC-QUESTIONS.md` holds Q1 and Q2, raised against draft 0.4 and answered by draft 0.5:
header reject positions (§7.2) and layouts not offered (§6.4, §8.5). quic-py follows those
sections and cites them, not the questions. Writing quic-py from draft 0.5 raised no new
question, and neither did bringing it up to draft 0.8 (see "Update from draft 0.5 to draft 0.8"
above).
