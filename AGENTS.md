# Instructions for agents

These rules are for AI coding agents, and for anyone else, changing this repository. `README.md`
says what is here and why.

**If you are a clean-room implementer, stop reading here.** This file is outside your package,
and your package's `README.md` is your only instruction.

## Every change to a specification is a new draft

The three specifications are `spec/quic-decoder-spec.md`, `spec/lz-decoder-spec.md` and
`spec/glz-decoder-spec.md`. The repository keeps one copy of each, its current draft, and never
a copy anywhere else. Every earlier draft is a GitHub release, `<format>-draft-<n>`, made by
`.github/workflows/pdf.yml` on a push to `main`. The workflow releases a draft only if its number
has no release yet. An edit pushed under a number that is already released is never released,
and the file in `spec/` then no longer matches the release of its number.

So any change to a specification file, however small (a typo, a link, a reflowed line), needs a
new draft:

1. See whether the current number is released: `gh release view <format>-draft-<n>`. If it is,
   raise the number by one in its last place (0.10 becomes 0.11) on the `Draft <n>, <date>.` line
   near the top, and set the date. If it is not released yet, keep the number and add to its
   change note.
2. Put a `Changes from draft <previous>:` paragraph above the earlier ones. Say what changed and
   whether it changes which streams are accepted or their output; if not, begin with "Editorial
   only."
3. Update what names the current draft: the specification's row in the first table of
   `README.md`, the process table there, which says which drafts each clean-room implementation
   follows, and `version` and `date-released` in `CITATION.cff`. If a clean-room package is
   given the current drafts, also its `README.md`: the draft in "Contents", and an entry under
   "Updates" saying what changed.
4. Every draft that a clean-room package or a record names must have a row, with its SHA-256, in
   the table under "Specification drafts" in `README.md`.
5. Run `make pdf`, `make sums` and `make verify`.

Pushing to `main` then releases the new draft.

## Clean-room packages and code

- `cleanroom/quic/`, `cleanroom/lz/`, `cleanroom/glz/` and `cleanroom/encoders/` are clean-room
  packages. Never change a file that a package's `SHA256SUMS` lists. The code written in the
  package pins that list's hash, and `make sums` refuses to run if the list has changed.
- The code written in the packages (`quic-py/`, `lz-py/`, `glz-py/`, `enc-py/`) and each
  `SPEC-QUESTIONS.md` are changed only by a clean-room implementer. That is a separate session
  that follows the package's `README.md` and has seen nothing else of the repository. Do not edit
  them yourself, and put nothing in them from the notes, the harness or the reference sources.
- Answer a clean-room question only with a new draft (above) and an entry under "Updates" in the
  package's `README.md`.

## Everything else

- After changing any file that `SHA256SUMS` covers, run `make sums`, then `make verify`.
- Cite sources by SHA-256, and code also by git commit or blob.
- Write math in GitHub's syntax: `$...$` inline, and a `math` code block for a display.
- Wrap Markdown prose at 100 columns.
- Give every new file a licence: an SPDX header, or its path in `REUSE.toml`.
