# glz-py

A decoder for SPICE GLZ image streams, in Python 3 with the standard library only. It was
written in a clean room from *SPICE GLZ image streams: decoder specification*, draft 0.2, and
the LZ specification it cites, draft 0.5, then brought up to GLZ draft 0.3 and LZ draft 0.6,
and checked against GLZ draft 0.4, which it follows without change; [PROVENANCE.md](PROVENANCE.md)
says how.

Licensed under either of [MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE), at your option
(`SPDX-License-Identifier: MIT OR Apache-2.0`).

Everything is in one file, [`glzdec.py`](glzdec.py), laid out in the order of the
specification: header (§2), payload (§3), output (§5), sessions (§4), command line (§8.4). Each
rule carries the section it implements.

## What it does

- Decodes the streams of a *session* (§4) in the order they arrive. A copy from an image that
  has not arrived yet waits until that image settles (§4.5), and is rejected with `ref-missing`
  if the session ends first. Waiting streams resume from one queue, in the order of §4.5. Images
  that no later stream may copy from are freed (§4.4).
- Rejects every stream the specification calls invalid, with the reason code and byte offset
  of §7.4.
- Produces every output pair of §5.2, rows in storage order (§5.1). RGB16 output is
  little-endian 16-bit values; XXXA output has 0 in the first three bytes of each pixel.
- Refuses an image of more than $2^{25} - 1$ pixels ($W \cdot H$) with `size` (§2.5), the limit
  SPICE implies; the caller can change it. A retention limit (§4.6) is available to library
  callers; it is off by default.

It does not decode the SPICE carriers around a stream (§6.1, zlib) or check an image against its
descriptor (§6.3); a SPICE client does that before it calls the decoder.

## As a command

```
python3 glzdec.py decode [--base <id>] [--max-pixels <n>] <list> <out-dir>
```

This is the command-line contract of spec §8.4, with one option of glz-py's own
(`--max-pixels`), as §8.4 allows:

- `<list>` names the streams of one session, one a line, in arrival order:
  `<stream> [<as-type> [<palette>]]`. `<as-type>` is the output type, a number of §2.2 or its
  name in any case (`RGB32`, `plt8`, …); omitted, it is the stream's own type. `<palette>` is a
  file of 32-bit little-endian entries, used for RGB32 output from a palette type. Paths are
  relative to the current directory; lines of white space only are skipped and take no number;
  a line of more than three fields is a usage error.
- `--base <id>` sets the session's base id: decimal digits, from 0 to $2^{64} - 1$ (default 0).
- `--max-pixels <n>` sets the size limit on $W \cdot H$ (default $2^{25} - 1$; 0 for none).
- Options come before `<list>`, each at most once; anything else is a usage error. An argument
  that begins with `--` is taken as an option, so a path that begins with `--` must be written
  as `./--…`.
- For the $k$-th stream (from 0), when it completes, one line on standard output:
  `<k> ok <id>`, `<k> reject <code> <offset>`, or `<k> error <message>` for an error in the
  request (an output type not offered for the stream's type, a palette missing or too short, an
  unknown type name, a palette file whose length is not a multiple of 4). A stream that waits
  completes later, so lines may come out of order. Accepted streams write `<out-dir>/<k>.raw`.
- Exit status 0 when the list was processed, whatever its streams did; 4 for a usage error or
  a file that cannot be read or written (checked for every input before anything is decoded).

Example:

```
$ cat session.txt
1.glz RGB32
0.glz RGB32
$ python3 glzdec.py decode session.txt out
1 ok 0
0 ok 1
```

Here the stream on line 0 (id 1) copies from id 0, which arrives on line 1, so it completes
after it.

## As a library

```python
import glzdec

session = glzdec.Session(base=0)                 # max_pixels=..., retention_limit=...
for data in streams:                             # bytes of each stream, in arrival order
    for result in session.submit(data, out_type=glzdec.RGB32, palette=None, tag=data):
        handle(result)
for result in session.finish():                  # the end of the session (§4.5)
    handle(result)
```

`submit` returns the streams that completed: usually the one just given, none if it waits, and
any earlier ones it let complete. Each `Result` has `tag` (what you passed), `status` (`"ok"`,
`"reject"` or `"error"`), `header` (the fields of §2.1, including `top_down`, when the header
was valid), and `output` (bytes, rows in storage order) or `code` and `offset` (§7.4) or
`message`.

A SPICE client that must fail an image for a reason of its own, such as a width that differs
from the descriptor's (§6.3 rule 3), passes `request_error="..."` to `submit`: the stream is
then reported as an error in the request, and its id is failed, so the session's mark moves on.

Lower-level pieces: `parse_header(data)` applies §2.3 and raises `Rejection(code, offset)`;
`convert(header, passes, out_type, palette)` is §5.2.

## Tests

```
python3 -B -m unittest discover -s tests
```

The tests are written from the specification: hand-made streams for every rule of §2–§5, the
session rules of §4 (waiting, release, ids, limits), the command line, and the corpus of §8.1
through the library. `tests/glzbuild.py` writes streams item by item, in every form §3.3
allows. `tests/observe_reference.py <glzref>` runs the sessions behind the questions in
`../SPEC-QUESTIONS.md` through the black-box reference driver.

## Checks

[`logs/`](logs/) holds the output of the package's checker, `tools/glz_fuzz.py`: `check.log`
(the corpus), `probes.log` and `fuzz.log` (200 000 iterations, seed 1), the last two run on
Linux x86_64, all three with PASS. `probes-record.jsonl.gz` and `fuzz-record.jsonl.gz` are the
per-test records of those two runs (`--record`). `observe_reference.log` is the output of
`tests/observe_reference.py`. These were made with the draft 0.2 version of `glzdec.py`.

After the update to draft 0.3, `check-draft-0.3.log` (PASS) and `tests-draft-0.3.log` (72
tests, OK) were made with the current `glzdec.py`. `probes` and `fuzz` were not run again:
the update changed only how `--base` is parsed, and the checker never passes `--base`.
`glzdec.py` did not change for draft 0.4, so these are also its results under draft 0.4.
PROVENANCE.md summarises them.
