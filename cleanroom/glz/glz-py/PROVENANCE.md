# Provenance of glz-py

glz-py is a GLZ decoder written in a clean room: from the GLZ specification and the LZ
specification it cites, with the reference implementation available only as black-box binaries.
This file records what was used, where each rule of the specification is implemented, every
choice the specification left to the implementer, and the order of the work, so that a reader
can check that nothing in the code comes from anywhere else.

glz-py was written from GLZ draft 0.2 (steps 1–16 below), then brought up to GLZ draft 0.3
and LZ draft 0.6 (step 17), and checked against GLZ draft 0.4, which it follows without change
(step 18). The rule table and the implementation choices describe the current
code; the steps and the logs of the draft 0.2 work are kept as they were.

## The implementer

The code, tests and documents were written by an AI assistant (Claude, by Anthropic, model
Claude Opus 5.5), working as the clean-room implementer in a session of its own, started by the
project's coordinating session, on 2026-12-09. The implementer had not read the LGPL GLZ or LZ
sources, spice-gtk's decoder, FastLZ, spice-html5 or any port of them, and did not read them,
search for them or look at any other implementation of GLZ or LZ during the work. The same
implementer, in the same session and under the same rules, made the update to draft 0.3 on
2026-12-10, at the request of the coordinating session.

## Rules followed

The rules of the package's `README.md` (§ "Rules"):

1. Only files inside `cleanroom-glz/` were read, listed, searched or run. Nothing in the folder
   above it was opened or listed. The shared notes folder of the coordinating sessions, outside
   the package, was not read either, since it may hold material from the specification's side.
   On smaug, work was done only in `~/glz-cleanroom`, which holds a copy of this package and
   nothing else (plus the scratch directories `tmp/` and `fuzz-out/` of the checks, and the run
   script `run-long.sh`).
2. No GLZ, LZ or FastLZ implementation was looked for or read, on disk or on the web. No web
   search or web page was used at all.
3. The specification was the only source of the format.
4. `bin/glzref` and `bin/glzref-linux-x86_64` were only run: given streams, their status lines
   and output files read. They were not disassembled, traced or inspected.
5. `tools/glz_fuzz.py` was only run. Its source was not read; what is known of it comes from its
   `--help` text and from the lists it gave the decoder (recorded by a wrapper script that logged
   the decoder's arguments and list file).
6. Gaps in the specification are recorded in `../SPEC-QUESTIONS.md`, and the code's choice for
   each is an implementation choice below.
7. `probes` and `fuzz` ran on smaug only. On the Mac only `check`, the unit tests and short
   black-box observations (a handful of sessions of at most 4 streams) were run.

The update to draft 0.3 followed the same rules. It read only the package's updated `README.md`,
`spec/glz-decoder-spec.md` (draft 0.3), `spec/glz-decoder-spec-draft-0.2.md` (to compare the
two drafts with `diff`), `spec/lz-decoder-spec.md` (draft 0.6) and the `--help` text of
`tools/glz_fuzz.py`; it ran `check` and the unit tests on the Mac, and nothing on smaug. The
check against draft 0.4 (step 18) read only the package's `README.md` ("Updates"),
`spec/glz-decoder-spec.md` (draft 0.4) and `spec/glz-decoder-spec-draft-0.3.md` (to compare the
two with `diff`), and ran nothing but `shasum`.

## Files used

| File | SHA-256 | Use |
|---|---|---|
| `README.md` (package), as of 2026-12-09 | `75bbbb9e9140b2b60dfc3c83475388e692f96a00ceb453cdeab5690be45004c5` | The rules and the task (draft 0.2 work) |
| `README.md` (package), as of 2026-12-10 | `4b6b99d0c63596d5f77af2a5f824640e70ff9fb6b60b53d242b1469aab953097` | The same rules; its "Updates" section (step 17) |
| `README.md` (package), as of 2026-12-10, later | `0bff6828c101c7fe90bd43f8099fe1e3877926868862d85bc4266d17ffa8d83b` | The same rules; its "Updates" section (step 18) |
| `SHA256SUMS`, as of 2026-12-09 | `8b583eb8dd899c51ad220a92e0555c46b1a02b461bd41189de3835d8bfd9f23b` | Checked first (`shasum -a 256 -c --quiet SHA256SUMS`: all files OK), here and on smaug |
| `SHA256SUMS`, as of 2026-12-10 | `4801c5db7d1b243a2c961f45b59c288ec664a31e0e05e8271fd7a0029e58c2ca` | Checked first for step 17 (`shasum -a 256 -c SHA256SUMS`: all files OK), on the Mac |
| `SHA256SUMS`, as of 2026-12-10, later | `033821844cd795d318ff4586e45c5dd2caedc370ec0401fa5c0ba531e9b89ca4` | Checked first for step 18 (all files OK), on the Mac |
| `spec/glz-decoder-spec.md`, draft 0.4 | `94921f14a6e2ab63eeeebb20a2a85947a4d0485843a172217fb0609f2b0dbd4a` | The current specification (step 18): compared with draft 0.3 with `diff`; its §8.4 checked against `glzdec.py` |
| `spec/glz-decoder-spec-draft-0.3.md`, draft 0.3 (the file that was `spec/glz-decoder-spec.md` in step 17) | `0c772b726176386808755a1fc8e74631ce33835547f609e4b5488c6c24533d46` | The specification glz-py was brought up to (step 17): its change log, §2.5, §4.2–§4.6, §5.3, §8.2, §8.4 and §8.5 read for the update. `glzdec.py` cites it |
| `spec/glz-decoder-spec-draft-0.2.md`, draft 0.2 (the file that was `spec/glz-decoder-spec.md` until 2026-12-09) | `d0ac767f426d3914ed100f72fe94c3bc6c23d2a1a2065541ea47b3534f6db44f` | The specification glz-py was written from: §1–§8 normative and informative parts; Annex A and B read, not used for code. Compared with draft 0.3 for step 17 |
| `spec/lz-decoder-spec.md`, draft 0.6 | `2acc87281c05560475ac8705c55b136647ed14eeb2e9ecfa2d2483f1026c63fc` | [LZ-SPEC] of draft 0.3. It differs from draft 0.5 only in informative text of LZ §6.3, which glz-py does not use |
| `spec/lz-decoder-spec.md`, draft 0.5 (no longer in the package) | `c118f9910a3acaba33e15c1166e2dad34d6558bb043a94f7fe9e268247dba77a` | [LZ-SPEC] of draft 0.2, for the parts GLZ cites (units LZ §4.1, rows LZ §4.2, output LZ §4.3, the CLI conventions of LZ §7.5 for comparison) |
| `corpus/manifest.json` | `43283b5b8823e0f0091ff58753622e0e6b986dde1ae2e107f0f56053f6548f0e` | Expected hashes, arrival orders; read by `tests/test_corpus.py` |
| `corpus/*/*.glz`, `*.pal` | listed in `SHA256SUMS` | Test data only. The `.raw` inputs were not used |
| `bin/glzref` | `ed3783e5bb2fd5732f490c78ee792e9115dafa3b38ee4986a3af0fe6b60316a9` | Run, for the observations of SQ1 and SQ8 |
| `bin/glzref-linux-x86_64` | `5cddc0d0169612a8869b81bad5f0f8c59eb05f964e36558111f66561c47989ed` | Run by `tools/glz_fuzz.py` on smaug |
| `tools/glz_fuzz.py` | `55d9088e4bdc48a508ae66be495759846f4c845dbf1a5bda7d8ba92dfac44848` | Run: `--help`, `check`, `probes`, `fuzz` |

The corpus, the two binaries and `tools/glz_fuzz.py` are the same files in both versions of the
package.

Python's standard library documentation (from memory) is the only other source. The licence
texts in `LICENSE-MIT` and `LICENSE-APACHE` are the standard MIT and Apache-2.0 texts.

## Where each rule is implemented

All in `glzdec.py` (SHA-256 below), whose comments carry the same section marks. Line numbers
are those of the current file (after step 17); section marks are those of draft 0.3, which are
the same in draft 0.4.

| Spec | Rule | Where |
|---|---|---|
| §1.1 | Exact integer arithmetic | Python integers throughout; no field is masked or wrapped |
| §1.2 | Big-endian words and long words | `_word`, `_long_word` (l. 139–146) |
| §2.1 | Header fields; type in bits 0–3 and row order in bits 4–7 of byte 8 | `parse_header` (l. 149), `Header` (l. 120) |
| §2.2 | Types, palette types and $p$ | constants (l. 47–61) |
| §2.3 | Rules 1–8, in order, with the offsets of §7.4 | `parse_header`, one line per rule (l. 151–175) |
| §2.4 | $N$; two passes for RGBA | `Header.units` (l. 132), `PASS_UNIT_SIZES` (l. 64) |
| §2.5 | Size limit, after §2.3 and §4.2; `size` at 9, id failed | `DEFAULT_MAX_PIXELS` (l. 103), `Session._start` (l. 556) |
| §3.1 | Units and their literal bytes; length bias $\beta$ | `PASS_UNIT_SIZES`, `LENGTH_BIAS` (l. 64–70); units kept as those bytes (IC17) |
| §3.2 | Literal run; `literal-past-end` before reading | `decode_payload` (l. 251–257) |
| §3.3 | Match fields 1–6, in order; $L = \ell + \beta$ | `decode_payload` (l. 259–283) |
| §3.4 | Copy within the image; `match-before-start`, then `match-past-end`; overlap | `decode_payload` (l. 285–292), `_copy_back` (l. 315) |
| §3.5 | Copy from another image; `ref-distance`, then `match-past-end`; same pass | `decode_payload` (l. 293–307) |
| §3.6 | End of a pass; `trailing`; `truncated` offsets | `decode_payload` (l. 247, 310), `_Reader` (l. 191–220) |
| §4.1 | Session, base id | `Session` (l. 472, 488) |
| §4.2 | Received, pending, stored, failed; `id` at 21; the order of the checks: §2.3, `id`, §2.5, §5.3, payload | `Session._start` (l. 539), `_was_received` (l. 568), `_complete_stored`, `_complete_rejected`, `_settle` (l. 619–644) |
| §4.3 | Conditions 1–5 in order | `Session._resolve` (l. 576–590) |
| §4.4 | Mark $m$, release bound $R$ from $m$'s new value only, moved before any pending stream resumes; freeing released images | `Session._advance_mark` (l. 646), called from `_settle` before the waiting streams are queued (l. 641); initial values (l. 491–492) |
| §4.5 | Waiting: suspend; one queue, joined in arrival order when an id settles; resume from condition 1 when the image is stored, `ref-missing` without condition 1 when it fails; at the end, the pending streams rejected one at a time, earliest first, the queue run after each | `decode_payload` `yield` (l. 304), `Session._advance` (l. 594), `_settle` (l. 643–644), `_apply_wakeups` (l. 606), `finish` (l. 519) |
| §4.6 | Retention limit, `window` after conditions 1–5, freed images keep type and $N$ | `Session._enforce_retention` (l. 664), `_resolve` (l. 588) |
| §5.1 | Rows in storage order; palette rows of $S \cdot p$ pixels; row order returned | `convert` (no reordering), `Result.header.top_down` |
| §5.2 | The output pairs | `convert` (l. 375), `_palette_indices` (l. 357), `_RGB16_TO_RGB32` (l. 351) |
| §5.3 | Errors in the request: no output, id failed, after §2.3, §4.2 and §2.5 | `request_problem` (l. 331), `Session._start` (l. 560) |
| §7.1 | Reject every invalid stream; no access outside the stream, the kept images, the output | Every read goes through `_Reader` (bounds-checked) or a slice of a kept image after §4.3 condition 5 |
| §7.4 | Codes and offsets | constants (l. 81–100) and each `Rejection` |
| §8.4 | Command line: list syntax, types, palettes, `--base` before `<list>` and at most $2^{64} - 1$, every file read first | `run` (l. 787), `read_list` (l. 717), `parse_type` (l. 687), `parse_arguments` (l. 761), `MAX_BASE` (l. 748) |

§6 (use in SPICE) is about the client around the decoder. Of it, glz-py provides what a client
needs: the size limit (§6.3 rule 6), the retention limit, and `request_error`, through which a
client fails an image for a reason of its own, such as a size that differs from the descriptor's
(§6.3 rule 3), so that its id settles.

## Implementation choices

Where the specification leaves a choice to the decoder (a MAY or SHOULD), or is silent, glz-py
does the following. Those that touch a question of `../SPEC-QUESTIONS.md` name it.

- **IC1. Inputs are read before decoding** (SQ8). The command reads the list and every stream
  and palette it names before it decodes anything; a file that cannot be read is an I/O error,
  exit status 4, with no status line. Reason: exit status 4 then means "nothing was decoded",
  which a harness can rely on, and a session is never cut short in the middle. *Draft 0.3:* now
  the rule of §8.4.
- **IC2. List syntax** (SQ6). Paths are relative to the current directory, as for any command
  line; lines are split on `\n` only, and a `\r` is white space; a blank line is skipped and
  takes no number; a line of more than three fields is a usage error (exit 4). Reason: the
  conventions of most command-line tools; a malformed list is not a property of a stream.
  *Draft 0.3:* §8.4 now says the same of paths, of lines of white space only and of more than
  three fields. What remains a choice is what a line and white space are: lines end at `\n`,
  and white space is what Python's `str.split()` splits on, so a `\r` before the `\n` is white
  space.
- **IC3. Output types** (SQ6). A number of §2.2 in ASCII decimal digits, or a name of §2.2 in
  any case. A token that names no type is an output type not offered: an error in the request,
  reported like the others (after §2.3 and §4.2). Reason: LZ §7.5 treats an unknown type the
  same way. *Draft 0.3:* now the rule of §8.4.
- **IC4. Size limit** (§2.5). $W \cdot H \le 2^{25} - 1$ by default, the limit implied by SPICE
  (§2.5 informative, §6.2) and the one `tools/glz_decode.py` uses (§8.2); `--max-pixels <n>`
  or `Session(max_pixels=...)` changes it, 0 or `None` removes it. It is checked before anything
  is allocated for the image. Reason: no stream the SPICE server sends is refused, and the
  checker does not give the reference larger images either.
- **IC5. Order of the checks before the payload** (SQ4). §2.3, then §4.2 (`id`), then §2.5
  (`size`), then §5.3 (request), then the payload. Reason: the id must be received before a
  refusal can fail it; the size limit is the earliest point after that, as §2.5 asks.
  *Draft 0.3:* now the rule of §4.2 (and §2.5, §5.3).
- **IC6. Release bound** (SQ1, SQ2). When a settlement makes $m$ grow, $R$ becomes
  $\max(R, m - h_m)$ with $m$'s new value only, and this happens, with the release of the images
  below $R$, before any stream waiting on the settled image resumes. Reason: the literal text of
  §4.4 and §4.5; the reference was observed to keep the image in the SQ1 session.
  *Draft 0.3:* now the rule of §4.4.
- **IC7. Order of resumption** (SQ3). Streams waiting on one image resume in arrival order;
  those that a resumed stream's completion releases are queued behind them (first in, first
  out). Reason: a deterministic order, the one in which the streams and images arrived; the
  queue also avoids recursion on long chains. *Draft 0.3:* §4.5 now requires one queue, which
  is this one: when an id settles, the streams pending on it join the end of the queue in
  arrival order, and the stream at the head runs until it completes or is pending again before
  the next is taken. Two parts of §4.5 that draft 0.2 did not spell out were checked against
  the code and also held already: a stream whose image fails is rejected with `ref-missing`
  without condition 1 being applied again, and at the end of the session the pending streams
  are rejected one at a time, earliest first, with the queue run after each. Tests:
  `test_failed_image_gives_ref_missing_without_condition_1`,
  `test_end_of_session_rejects_one_at_a_time`.
- **IC8. Waiting** (§4.5). glz-py waits for pending copies until the session ends
  (`Session.finish`, or the end of the list), with no time or stream-count limit, and does not
  use the MAY of §4.5 to reject a waiting stream early because of a later item: it reports the
  first failing item in order. Reason: SPICE needs waiting (§4.5 informative), and the
  spec-side decoder waits the same way (§8.2).
- **IC9. Output pairs** (§5.3). glz-py offers exactly the pairs of §5.2, no others. Reason: the
  SHOULD of §5.3; other conversions are outside the specification.
- **IC10. XXXA output** (§5.2). The output is always a new buffer, so the first three bytes of
  each pixel are 0, as §8.4 requires; glz-py does not decode into existing pixels. The same
  holds for A8 to RGB32.
- **IC11. Palettes** (SQ7). A palette is used only for RGB32 output from a palette type, and
  every entry is kept; otherwise it is ignored. A palette file whose length is not a multiple of
  4 is an error in the request whatever the output type. Reason: §8.4 states the length rule
  without condition; the checker gives palettes also when it asks for the palette type itself.
  *Draft 0.3:* now said explicitly in §8.4.
- **IC12. Retention limit** (§4.6). Available to library callers as
  `Session(retention_limit=bytes)`, counting the bytes of the units of stored images; off by
  default, and the command does not apply one. Reason: the MAY of §4.6, and §8.2's spec-side
  decoder applies none, so the checks compare like with like.
- **IC13. `window`** (SQ5). A freed image keeps its header, so §4.3 conditions 1–5 are applied
  first, and only a copy that would proceed is refused with `window`. Reason: an invalid stream
  is then reported as invalid, whatever the limit. *Draft 0.3:* now the rule of §4.6.
- **IC14. No output for an image that is not decoded.** A rejected or refused stream, or a
  request in error, writes no `<k>.raw` (§5.3; §6.3 rule 7).
- **IC15. Status lines** (§8.4). Each line is printed, and flushed, when its stream completes;
  a stream's output file is written before its line. When one stream lets others complete, its
  own line comes first, then theirs, in the order of IC7.
- **IC16. Options** (SQ6, SQ9). Changed in step 17 to follow §8.4 of draft 0.3: `--base` comes
  before `<list>`, and its value is in ASCII decimal digits (leading zeros allowed) from 0 to
  $2^{64} - 1$; anything else is a usage error (exit 4, no status line). Until step 17, glz-py
  also accepted `--base` after `<list>` and values above $2^{64} - 1$. Choices that remain
  (SQ9): `--max-pixels` is an addition to §8.4 (IC4), and follows the same rules as `--base`
  (before `<list>`); each option may be given at most once, as the synopsis
  `[--base <id>]` shows; and any argument that begins with `--` is taken as an option, so an
  unknown one before `<list>`, or any such argument after it, is a usage error, and a path that
  begins with `--` has to be written as `./--…`. Reason: the synopsis of §8.4, and an error
  rather than a silent guess for a mistyped option. *Draft 0.4:* §8.4 now says all of this, so
  none of it remains a choice: options before `<list>`, each at most once; a decoder may take
  options of its own, which it documents (`--max-pixels`, in `README.md`); an argument before
  `<list>` that begins with `--` is an option; an option not taken, one given twice, a value
  out of range, and a `<list>` or `<out-dir>` that begins with `--` are usage errors.
- **IC17. Units in memory.** A pass is kept as the bytes of §3.1 in literal-run order (an RGB16
  unit high byte first), and converted to the output type when the stream completes. Reason:
  copies of whole units are then copies of byte ranges, and one representation serves every
  output type.
- **IC18. Forgetting released ids.** Images below $R$ are removed from memory entirely. Since
  every id from $b$ to $m$ is received and $R \le m + 1$, an id at most $m$ is still known to
  be received (§4.2). Reason: memory bounded by the images §4.4 keeps; no change to any result.

## Order of the work

1. Checked the package: `shasum -a 256 -c --quiet SHA256SUMS` passed.
2. Read the package `README.md`, then `spec/glz-decoder-spec.md` and `spec/lz-decoder-spec.md`
   in full.
3. Listed `corpus/` and read the structure of `corpus/manifest.json` (keys, arrival orders,
   output types).
4. Wrote `glzdec.py`: header, payload as a generator that suspends at a pending copy, output,
   session, command line.
5. Ran `tools/glz_fuzz.py check`: PASS at the first run (1 038 outputs).
6. Ran `check` again through a wrapper that logged the decoder's arguments and list, to see
   what the checker asks for: type names, and palettes also for palette-type output.
7. On smaug: found no `~/glz-cleanroom`, created it, copied the package into it, checked
   `SHA256SUMS` there (OK), and ran `tools/glz_fuzz.py --help`.
8. Wrote `tests/glzbuild.py`, a stream writer from §2–§3. Ran `bin/glzref` on two corpus
   streams to see that it works on the Mac (its first run, into a missing directory, exited 4
   with "write failed"). Wrote `tests/observe_reference.py` and ran the SQ1 sessions through
   `bin/glzref`.
9. Changed `glzdec.py` to accept only ASCII digits in numbers of the command line.
10. Wrote `tests/test_header_payload.py`. Several of its expected offsets were wrong, from the
    test's own arithmetic; they were corrected, and the decoder was not changed.
11. Wrote `tests/test_session.py`; it passed.
12. Reviewed `glzdec.py` against the specification section by section: added the references to
    the implementation choices and questions in its comments, and split list lines on `\n`
    only. The tests and `check` passed.
13. Copied `glz-py/` to smaug (`glzdec.py` SHA-256 `d1ddc03b…`, as below) and started
    `run-long.sh` there with `nohup`: `probes`, then `fuzz` with 200 000 iterations and seed 1,
    each with `TMPDIR` inside `~/glz-cleanroom` and with `--save` and `--record`.
14. While they ran: wrote `tests/test_output_cli.py` (one expected status line in it was wrong,
    and was corrected), the SQ3 test, `tests/test_corpus.py`, the licence files, `README.md`,
    `../SPEC-QUESTIONS.md` and this file; ran `check` again for `logs/check.log`, and
    `tests/observe_reference.py` for `logs/observe_reference.log`.
15. `probes` finished with PASS; its log and its per-test record were copied into `logs/`.
16. `fuzz` finished; its log and record were copied into `logs/`, and the results below were
    filled in.

`glzdec.py` was not changed after step 12.

### Update to draft 0.3 (2026-12-10)

17. Brought glz-py up to GLZ draft 0.3 and LZ draft 0.6, at the coordinating session's request.
    - Checked the updated package (`shasum -a 256 -c SHA256SUMS`: all files OK; new hashes in
      the table above). Read the package `README.md` ("Updates"), the change log of draft 0.3,
      §4.2, §4.4, §4.5, §4.6, §8.4 and §8.5, and compared draft 0.2 with draft 0.3 with `diff`.
      The other changes are §2.5 and §5.3 (the order of the checks, as in §4.2), §8.2 (the
      spec-side decoder resumes in the order of §4.5), the status table, and Annex B (LZ draft
      0.6).
    - Checked each rule of draft 0.3 against `glzdec.py`, rather than relying on §8.5's summary:
      - §4.2, §2.5, §5.3, the order §2.3, `id`, size limit, request, payload: already so
        (`Session._start`).
      - §4.4, $R$ from $m$'s new value only, moved before any pending stream resumes: already so
        (`_settle` calls `_advance_mark` before it queues the waiting streams).
      - §4.5, one queue that the streams pending on an id join in arrival order when it
        settles, each run until it completes or is pending again: already so (`_settle`,
        `_apply_wakeups`). On a stored image, §4.3 again from condition 1: already so (the loop
        in `decode_payload` calls `_resolve` again). On a failed image, `ref-missing` without
        condition 1: already so (`_apply_wakeups`). At the end of the session, rejected one at
        a time, earliest first, with the queue run after each: already so (`finish`).
      - §4.6, `window` only after conditions 1–5, a freed image keeping its type and $N$:
        already so (`_resolve`, `_enforce_retention`).
      - §8.4, the list (white-space-only lines, more than three fields, paths), output type
        tokens, palette lengths, reading every file first, exit statuses: already so. `--base`:
        glz-py accepted it after `<list>`, more than once, and with values above $2^{64} - 1$,
        which draft 0.3 makes usage errors. This was the only departure, as §8.5 says.
      - LZ draft 0.6 changes only informative text of LZ §6.3, which glz-py does not cite.
    - Changed `glzdec.py`: `parse_arguments` and `_parse_count`, with the constant `MAX_BASE`,
      so that options come before `<list>`, each at most once, and `--base` is at most
      $2^{64} - 1$ (§8.4; IC16). Comments and docstrings now cite draft 0.3 (the module
      docstring, §4.2, §4.4, §4.5, §4.6, §8.4). No other code changed: compared with `diff`, the
      header, payload, output and session code is the same line for line. New SHA-256 below.
    - Added three tests (72 in all): `test_failed_image_gives_ref_missing_without_condition_1`
      and `test_end_of_session_rejects_one_at_a_time` for §4.5, which passed before the change
      as well, and `test_base_rules` for §8.4, which fails with the draft 0.2 version.
    - Raised SQ9 (`../SPEC-QUESTIONS.md`, "Questions on draft 0.3"): what §8.4 leaves open
      about arguments it does not list. Updated `README.md`, and in this file the sources, the
      rule table, IC1–IC3, IC5–IC7, IC11, IC13 and IC16.
    - Ran the unit tests and `check` on the Mac (`logs/tests-draft-0.3.log`,
      `logs/check-draft-0.3.log`). Did not run `probes` or `fuzz` again: `tools/glz_fuzz.py`
      runs the decoder as `<cmd> decode <list> <out-dir>` (its `--help`), never with `--base`;
      for those arguments the old and new `parse_arguments` give the same result, and the code
      that decodes did not change, so every result of those runs is the same.

### Check against draft 0.4 (2026-12-10)

18. Checked glz-py against GLZ draft 0.4, at the coordinating session's request. The package
    checked out (`shasum -a 256 -c SHA256SUMS`: all files OK). Compared with draft 0.3 with
    `diff`, draft 0.4 changes only §8.4, where it answers SQ9, and the record of glz-py in the
    status table and §8.5; no section is renumbered. Checked each rule of its §8.4 against
    `parse_arguments`: options before `<list>`, each at most once (a second one is refused);
    a decoder's own options allowed if documented (`--max-pixels`, in `README.md` and the usage
    line); an argument before `<list>` that begins with `--` taken as an option, and an unknown
    one refused; `--base` in decimal digits up to $2^{64} - 1$; a `<list>` or `<out-dir>` that
    begins with `--` refused. All already so, and covered by `test_base_rules` and
    `test_usage_and_io_errors`. `glzdec.py` was not changed, comments included: its citations
    name draft 0.3, now `spec/glz-decoder-spec-draft-0.3.md`, whose section marks are those of
    draft 0.4, and keeping it as it was keeps the step 17 checks tied to the same file. So the
    tests and `check` were not run again. Updated `README.md`, this file (sources, IC16) and
    SQ9 in `../SPEC-QUESTIONS.md` (answered).

## Results

### The draft 0.2 version

`glzdec.py` SHA-256: `d1ddc03b91f2abdf222599c24a8429aef41b534421a4ea052e58fb9e31bc94ea`. All
three runs used this file.

| Run | Where | Time | Result |
|---|---|---|---|
| `check` ([`logs/check.log`](logs/check.log)) | the Mac | 4 s | 207 cases, 754 images, 1 038 outputs: **PASS** |
| `probes` ([`logs/probes.log`](logs/probes.log)) | smaug, in the background | 2 455 s | 107 222 tests: 27 419 accepted (21 211 same output as the reference, 6 208 reference stopped after 5 s), 79 803 rejected; 0 failures, 0 mismatches: **PASS** |
| `fuzz` ([`logs/fuzz.log`](logs/fuzz.log)), 200 000 iterations, seed 1 | smaug, in the background | 7 676 s | 200 000 tests: 18 056 accepted (13 869 same output, 4 187 reference stopped after 5 s), 181 944 rejected; 0 failures, 0 mismatches: **PASS** |

The per-test records are [`logs/probes-record.jsonl.gz`](logs/probes-record.jsonl.gz) (107 222 lines)
and [`logs/fuzz-record.jsonl.gz`](logs/fuzz-record.jsonl.gz) (200 000 lines), compressed with
`gzip -9 -n`. Neither run saved a test (`--save` directories empty).

Comparison with spec §8.3, which gives the same two runs for `tools/glz_decode.py`:

- The numbers of tests, of accepted streams and of rejected streams are equal in both runs
  (27 419 / 79 803 and 18 056 / 181 944).
- The split of accepted streams between "same output" and "reference stopped" differs slightly:
  21 211 / 6 208 here against 21 197 / 6 222 in the spec (probes), and 13 869 / 4 187 against
  13 867 / 4 189 (fuzz). That split depends on whether the reference finishes within 5 s on the
  machine, not on this decoder: the decoder accepted the same number of streams, and in every
  one where the reference finished, its output was the same.
- For the rejected streams, the number per reason code, both runs together, equals the totals of
  the table in spec §8.3.1 for every code:

| Code | probes | fuzz | Total | Spec §8.3.1 |
|---|---:|---:|---:|---:|
| `truncated` | 20 472 | 42 925 | 63 397 | 63 397 |
| `magic` | 3 520 | 14 489 | 18 009 | 18 009 |
| `version` | 3 520 | 12 177 | 15 697 | 15 697 |
| `type` | 8 941 | 1 477 | 10 418 | 10 418 |
| `order` | 17 270 | 911 | 18 181 | 18 181 |
| `empty` | 279 | 2 613 | 2 892 | 2 892 |
| `stride` | 10 373 | 20 561 | 30 934 | 30 934 |
| `id` | 209 | 1 799 | 2 008 | 2 008 |
| `size` | 1 516 | 1 517 | 3 033 | 3 033 |
| `literal-past-end` | 622 | 1 860 | 2 482 | 2 482 |
| `match-before-start` | 2 321 | 16 880 | 19 201 | 19 201 |
| `match-past-end` | 1 179 | 2 699 | 3 878 | 3 878 |
| `ref-distance` | 5 801 | 52 122 | 57 923 | 57 923 |
| `ref-released` | 0 | 1 | 1 | 1 |
| `ref-missing` | 2 841 | 6 011 | 8 852 | 8 852 |
| `ref-type` | 90 | 380 | 470 | 470 |
| `ref-past-end` | 346 | 405 | 751 | 751 |
| `trailing` | 503 | 3 117 | 3 620 | 3 620 |
| all | 79 803 | 181 944 | 261 747 | 261 747 |

The fuzz log's SHA-256 on smaug and on the Mac after copying was the same
(`73945cb431c6995052e2f80815af3a8bb541eddd6d1f88b02cabcfb46a192f17`).

### After the update to draft 0.3

`glzdec.py` SHA-256: `090adbec7e071a7118b87f86619bb04abf010734d203937a83113e8d005ca80d`.

| Run | Where | Result |
|---|---|---|
| Unit tests ([`logs/tests-draft-0.3.log`](logs/tests-draft-0.3.log)) | the Mac | 72 tests: OK |
| `check` ([`logs/check-draft-0.3.log`](logs/check-draft-0.3.log)) | the Mac, 5 s | 207 cases, 754 images, 1 038 outputs: **PASS** |
| `probes`, `fuzz` | not run again | The change does not reach them (step 17); the results above stand |

### Draft 0.4

`glzdec.py` is unchanged (SHA-256
`090adbec7e071a7118b87f86619bb04abf010734d203937a83113e8d005ca80d`), so the results of the draft
0.3 update above are its results under draft 0.4 too (step 18).
