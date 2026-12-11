# Questions on the GLZ specification, draft 0.2

Raised by the clean-room implementer of glz-py (`glz-py/`), from *SPICE GLZ image streams:
decoder specification*, draft 0.2 (`spec/glz-decoder-spec.md`, SHA-256
`d0ac767f426d3914ed100f72fe94c3bc6c23d2a1a2065541ea47b3534f6db44f`), and the LZ specification
draft 0.5 it cites (`spec/lz-decoder-spec.md`, SHA-256
`c118f9910a3acaba33e15c1166e2dad34d6558bb043a94f7fe9e268247dba77a`). Section marks are those of the GLZ specification.

Each question says where the text is ambiguous or silent, what was observed by running the
black-box reference driver (`bin/glzref decode`, macOS arm64) where it can show anything, and
what glz-py does meanwhile, as one of its implementation choices (IC, in
`glz-py/PROVENANCE.md`). The observations can be repeated with

```
python3 -B -I glz-py/tests/observe_reference.py bin/glzref
```

and their output, as run, is `glz-py/logs/observe_reference.log`.

None of the questions is about the format of a single stream (§2, §3, §5): those sections
answered every question that came up, and glz-py decodes all 1 038 outputs of the corpus. Five
are about the session rules of §4, where they meet waiting and limits; three about the
command-line contract of §8.4.
The `probes` and `fuzz` runs of §8.3, made with glz-py on Linux x86_64, found no failure and
no mismatch, and raised no further question (`glz-py/PROVENANCE.md`, Results).

Summary:

| # | Section | Question | glz-py meanwhile |
|---|---|---|---|
| SQ1 | §4.4 | When the mark jumps over several ids at once, does $R$ use only the new $m$, or each id passed? | The new $m$ only (IC6) |
| SQ2 | §4.4, §4.5 | When an image settles and the mark grows, is $R$ updated before the streams waiting on that image resume? | Yes, $R$ first (IC6) |
| SQ3 | §4.5 | In what order do several streams waiting on one image resume? The order can decide which are valid. | Arrival order (IC7) |
| SQ4 | §2.5, §4.2, §5.3 | In what order are `id`, `size` and an error in the request checked? | `id`, then `size`, then the request (IC5) |
| SQ5 | §4.3, §4.6 | Where does the `window` refusal come among the conditions of §4.3? | After condition 5 (IC13) |
| SQ6 | §8.4 | List syntax: what are paths relative to; blank lines; extra fields; case of type names; the form of `--base`? | Current directory; skipped; usage error; any case; a decimal integer (IC2, IC3, IC16) |
| SQ7 | §8.4 | Is a palette file of a bad length an error when the request does not use the palette? | Yes, always (IC11) |
| SQ8 | §8.4 | What happens to the streams already decoded when a file named later in the list cannot be read? | Every file is read first; none is decoded (IC1) |

---

## SQ1. §4.4: a mark that jumps over several ids

§4.4: "Whenever $m$ grows, $R$ becomes the larger of $R$ and $m - h_m$". When images arrive out
of order, one settlement can make $m$ grow by several ids at once: in a session where ids 1
and 2 arrive before id 0, the settling of 0 takes $m$ from $-1$ to 2. Does $R$ then become
$\max(R, 2 - h_2)$ only, or $\max(R, 0 - h_0, 1 - h_1, 2 - h_2)$, as if $m$ had grown one id at a
time?

The two agree on what the SPICE server sends, since its $j - h_j$ never decreases (the window's
oldest image only moves forward, §4.4 informative). They differ when $j - h_j$ falls, and then
they decide whether a later copy is valid. Example: ids arrive in the order 1 ($h = 0$), 2
($h = 2$), 0 ($h = 0$), then 3 ($h = 3$) copies from 0. With the new $m$ only, $R = 0$ and the copy
is valid; counting every id passed, $R = 1$ and it is `ref-released`.

**Observed.** The reference decodes the copy from image 0 in that session, to image 0's pixels.
It does not when the same images arrive in order (0, 1, 2, then 3), where $R = 1$ under either
reading: there it logs `glz_decoder_window_bits: assertion 'w->images[slot] != NULL' failed` and
writes other pixels. So the reference keeps image 0 when the mark jumps, as the first reading
does (session SQ1-b against SQ1-c of `observe_reference.py`). It also logs `assertion 'image !=
NULL' failed` for each of the first two streams of SQ1-b (K6).

**glz-py.** $R$ is computed from $m$'s new value only, the literal reading (IC6;
`Session._advance_mark`). Test: `test_release_bound_uses_the_new_mark`.

## SQ2. §4.4 and §4.5: updating R before resuming waiting copies

§4.5: "When $x$ is stored it resumes the stream, applying §4.3 again from condition 1". When
$x$'s settlement makes $m$ grow, §4.4 updates $R$. Is $R$ updated before the waiting stream
resumes, so that condition 1 sees the new bound, or after?

It matters: if images 1 to 3 have settled and image 3 has $h = 0$, then while image 4 waits on
image 0, the settling of 0 takes $m$ to 3 and $R$ to 3, so image 4's copy from 0 is
`ref-released` if $R$ moves first, and proceeds if it moves after.

The phrase "again from condition 1" suggests the first: condition 1 cannot newly fail for a
waiting copy otherwise, since $R \le m < x$ while $x$ is unsettled.

**Observed.** Nothing: the reference does not wait (§8.4 informative).

**glz-py.** $R$ is updated, and images released, as part of the settlement, before any stream
waiting on the settled image resumes (IC6; `Session._settle`). Test:
`test_release_bound_moves_before_waiters_resume`.

## SQ3. §4.5: the order in which waiting streams resume

When an image settles and several streams wait on it, §4.5 does not say in which order they
resume, nor, when a resumed stream completes and lets others resume, whether those come before
or after the rest of the first group. Because each completion can move $m$ and $R$ (§4.4), the
order can decide whether a stream is valid.

Example: streams arrive as 2 (copies from 0), 1 ($h = 1$), 3 ($h = 0$), 4 (copies from 0), 0.
When 0 settles, $m = 1$ and $R = 0$; 2 and 4 wait on it. If 2 resumes first, it settles, $m$
jumps to 3 and $R$ to 3, and 4's copy from 0 is `ref-released`. If 4 resumes first, both are
decoded.

**Observed.** Nothing: the reference does not wait.

**glz-py.** The streams waiting on one image resume in arrival order. A resumed stream that
completes queues the streams waiting on it behind those already queued, so streams resume in
the order their images settled (IC7; `Session._settle`, `Session._apply_wakeups`). Test:
`test_resume_order_decides_the_release_bound`.

A rule that made the result independent of the order would be simpler for decoders to agree
on, for example: resume every waiting stream against the $R$ of the moment the image settled.

## SQ4. §2.5, §4.2, §5.3: the order of `id`, `size` and an error in the request

§2.5 says a size limit SHOULD be checked "right after the header", and that the image's id is
then failed (§4.2). §5.3 says an error in the request is reported "after §2.3 and §4.2, and
before it reads the payload". Neither says where the size limit comes relative to §4.2, or
relative to an error in the request, so a stream that has two of these problems can be reported
in more than one way.

The size check must follow §4.2 if a refused stream's id is to be failed: an id rejected by
§4.2 is not received, and one that was already received cannot be failed again.

**Observed.** Nothing: the reference applies no size limit and has no output types.

**glz-py.** §2.3, then §4.2 (`id`), then §2.5 (`size`), then §5.3 (the request), then the
payload (IC5; `Session._start`). Test: `test_order_id_size_request`.

## SQ5. §4.3 and §4.6: where `window` comes

§4.6 says a copy from an image freed under a retention limit "is refused with the code
`window`", but not where that test falls among the conditions of §4.3. If it comes before
condition 4 or 5, a copy that is invalid (wrong type, past the end of the image) is refused
rather than rejected, and two decoders with the same limit report it differently.

**Observed.** Nothing: the reference has no retention limit.

**glz-py.** The library keeps a freed image's header, so it applies conditions 1 to 5 first,
and refuses with `window` only a copy that would otherwise proceed (IC13; `Session._resolve`).
The command applies no retention limit (IC12). Test: `test_retention_limit`.

## SQ6. §8.4: the syntax of the list and the options

§8.4 gives each line as `<stream> [<as-type> [<palette>]]` "separated by white space", but does
not say:

- what relative paths are relative to: the current directory, or the list's directory
  (`tools/glz_fuzz.py` runs the decoder from the directory that holds the streams and the list,
  so either works there);
- whether a blank line is skipped, and whether it takes a number $k$;
- what a line of more than three fields is;
- whether a type name is matched with its case (`RGB32`, `rgb32`), and whether a number may have
  a sign or leading zeros;
- the form and range of `--base <id>` (decimal; whether it may be negative or exceed $2^{64} - 1$),
  and whether options may follow the positional arguments.

**Observed.** Not applicable: the reference driver has another command line.

**glz-py.** Paths relative to the current directory; blank lines skipped and not numbered; more
than three fields a usage error (exit 4); names in any case, numbers as ASCII decimal digits,
and a token that names no type is an error in the request; `--base` a non-negative decimal
integer of any size, an option anywhere after `decode` (IC2, IC3, IC16).

## SQ7. §8.4: a palette file the request does not use

§8.4: "a length that is not a multiple of 4 is an error in the request". Does that hold when the
palette is not used: for a palette type asked for its own type, or for a type that has no
palette? `tools/glz_fuzz.py check` gives the palette even when it asks for the palette type
itself (`0.glz PLT8 0.pal`).

**Observed.** Not applicable.

**glz-py.** A palette file of a bad length is an error in the request whatever the output type,
since the contract states it of the file without condition; a well-formed palette that the
request does not use is ignored (IC11). Test: `test_errors_in_the_request`.

## SQ8. §8.4: a file that cannot be read

§8.4: exit status "4 for a usage or I/O error". When a stream or palette named on a later line
cannot be read, may the decoder already have decoded and reported earlier lines, or should it
report the unreadable stream on its own line (`error`) and carry on?

**Observed.** Not applicable. (The reference driver exits 4 when it cannot write its output.)

**glz-py.** It reads the list and every file it names before it decodes anything, so an
unreadable file gives exit status 4 and no status line at all (IC1). Test:
`test_usage_and_io_errors`.

---

# Questions on draft 0.3

Draft 0.3 (`spec/glz-decoder-spec.md`, SHA-256
`0c772b726176386808755a1fc8e74631ce33835547f609e4b5488c6c24533d46`) answers SQ1–SQ8 (its
§8.5), and glz-py now follows those answers (`glz-py/PROVENANCE.md`, step 17). Checking glz-py
against draft 0.3 raised one new question, SQ9, which draft 0.4 (`spec/glz-decoder-spec.md`,
SHA-256 `94921f14a6e2ab63eeeebb20a2a85947a4d0485843a172217fb0609f2b0dbd4a`) answers in §8.4.
Draft 0.3 is now `spec/glz-decoder-spec-draft-0.3.md`.

| # | Section | Question | glz-py | Status |
|---|---|---|---|---|
| SQ9 | §8.4 | Arguments the synopsis does not list: a repeated `--base`, a decoder's own options, paths that begin with `--` | Each option once, all before `<list>`; an argument that begins with `--` is an option (IC16) | Answered in draft 0.4, §8.4, as glz-py does |

## SQ9. §8.4: arguments the synopsis does not list (answered in draft 0.4)

§8.4 runs a decoder as `<decoder> decode [--base <id>] <list> <out-dir>`, and says of `--base`:
"It comes before `<list>`, and its value is in decimal digits, from 0 to $2^{64} - 1$; anything
else is a usage error." It does not say:

- whether `--base` may be given twice: the synopsis shows it once, but "anything else" may be
  read as being about its place and value only;
- whether a decoder may take options of its own, and where. glz-py has one, `--max-pixels`,
  because §2.5 says a decoder SHOULD let its caller set a smaller size limit;
- whether `<list>` or `<out-dir>` may be a path that begins with `--`. That decides whether
  `decode list --base` is a usage error (`--base` after `<list>`, with no value) or a list and
  an output directory named `--base`.

**Observed.** Not applicable: the reference driver has another command line, and
`tools/glz_fuzz.py` runs a decoder as `<cmd> decode <list> <out-dir>` (its `--help`), without
`--base`.

**glz-py.** Each option may be given once; `--max-pixels` comes before `<list>`, like `--base`.
Any argument that begins with `--` is taken as an option, so an unknown one before `<list>`, or
any such argument after it, is a usage error (exit 4, no status line), and a path that begins
with `--` has to be written as `./--…` (IC16). Test: `test_base_rules`.

**Answer (draft 0.4, §8.4).** Options come before `<list>`, each at most once. A decoder may take
options of its own, which it documents; the tools of §8 pass only `--base`. An argument before
`<list>` that begins with `--` is an option. An option the decoder does not take, an option
given twice, a value out of range, and a `<list>` or `<out-dir>` that begins with `--` are usage
errors; such a path is written as `./--…`. This is what glz-py does, so `glzdec.py` did not
change (`glz-py/PROVENANCE.md`, step 18).
