# SPICE QUIC: analysis notes

Status: working notes, 2026-12-08. These notes record what was established from the LGPL source
and why. The decoder specification is a separate document, [spec/quic-decoder-spec.md](spec/quic-decoder-spec.md).

| Milestone | Status |
|---|---|
| 1. `TABRAND_CHAOS` provenance and generator search | Done (§1). Origin and construction established; the random source is still unknown (§1.8). |
| 2. Container and entropy layer: spec §1–§3, reference harness, corpus | Done (§5). |
| 3. Model, update schedule and pixel order: spec §4–§6, spec-derived decoder | Done (§6). |
| 4. Robustness: spec §7, malformed-stream fuzzing against the reference | Done (§7). |
| 5. Clean-room decoder and differential fuzzing | Done: `cleanroom/quic/quic-py/` passes every check (§8). |

Sources examined. Each one is pinned by the SHA-256 of the exact file read, and by its git blob id
where it came from git, so anyone can fetch it again and check it. Spec Annex C lists the same
values under the tags given here.

- **[QUIC-REF] spice-common**, LGPL-2.1+, `https://gitlab.freedesktop.org/spice/spice-common.git`,
  commit `242a9d5148380758d613139873ab69d8a238166e` (2026-11-27). The working tree was clean.
  `harness/build.sh` refuses other files.

  | File | Git blob | SHA-256 |
  |---|---|---|
  | `common/quic.c` | `681531677fbd6c3bca5e482c77bb709d4465ef8e` | `61b90583d40e02f2ab292fbcadebf29f4f4798aff5c284c3dc6cced26c2a23a6` |
  | `common/quic.h` | `4bfe927aaedfe9348c72fdf2b47b83c900d1c5dc` | `a33c0dcb480d2b0dfefc07caab516b81dd568e40b8024beccf5d800cd4748e78` |
  | `common/quic_config.h` | `df92f520698574f3894c7dfbd1345d65d0fbb21c` | `6791ef209289cc120894ff17aa4633990ca15e14b63d1a6dc36e521e4b97f00c` |
  | `common/quic_family_tmpl.c` | `6cc051b36889f773fe5401e204db6245d99e27df` | `64dc286c9ad53e366478e504ba976a2b9bc086d6fac508e735b59aa8a512ad8a` |
  | `common/quic_tmpl.c` | `ebae992d642a657a7505b3ca0e8145310805f32f` | `44e3eb7e588684f0a85afeb4eacf3c75d271bda645566e084a8ae7990c42c107` |

- **[SFALIC-SW] SFALIC v04 sources** by R. Starosolski, read from the GitHub mirror
  `bigfug/fugio-sfalic`, commit `c1d694258054cf500af67efee32a115a351b2ff1` (2019-10-20), directory
  `SFALIC/`. Upstream page: sun.aei.polsl.pl/~rstaros/sfalic/. It names no license and says
  "intended for research purposes only". On 2026-12-08 the mirror was compared with the author's
  own 04 archive (§1.1):
  - `tabrand.c`, `tabrand.h`, `cdftypes.h`, `taskparams.c` and the readme are the upstream files,
    with CRLF line ends converted to LF.
  - `cdfstat.c` and `taskparams.h` were edited by the mirror. It moved the global state into a
    structure passed to each function, and replaced asserts and exits with error returns. The
    diff shows no change to the model's arithmetic or constants.

  | File | Git blob | SHA-256 |
  |---|---|---|
  | `tabrand.c` | `807325d64cb58b9e7fb59a16c838812356c05090` | `60c13db5cc6f5c5e1ac7e87272686e29f2a527ef2bcb44d4c8fd7c56355fadce` |
  | `tabrand.h` | `19369a3c442bc42526c67c6cf987f7c2c5dca326` | `1670235e40f42ff5434ebe3e25cd65179edb2bf0003c0754481566c742f9d039` |
  | `cdfstat.c` | `92ea90086fe68224871c3c7ca467c23c921bef74` | `60f278c0623c31ded6f4b043d0224109e5475ac379a544397c72ad6d11c1221c` |
  | `cdftypes.h` | `e395b8aebe85f5bcdf1c7a805d585569f57cb48e` | `1571e1a359eb13e672737a5314e704a9740f2e8952ec3dcaf5c993d313cf5246` |
  | `taskparams.c` | `5b1dc97848214bf07c3cb81847743ff3576941eb` | `8a519c4b4568d9a35953f9cb6aff2c12f99b5f2839c0940ddfaf07de34d7abcd` |
  | `taskparams.h` | `d4e484ec575d3ea47b2aad4d5afa9a82dbfa714b` | `a515243d4cc0e1bd3d5c00516001ee81bf47238be43ac383296709e1ba01c806` |
  | `sfalic-04-readme.txt` | `e416ddafd8901d99ee01756072848039079a1ef0` | `520c9b33ba2024f1a6ca138f0357ed0955a9ebd26b178bed26c25fae6fd8c614` |

  Checked 2026-12-08: all 256 entries of the table in `tabrand.c` equal those in `quic.c`, all
  32 bits of each, and spec Annex A is their low 6 bits.
- **[SFALIC] the paper**: Starosolski, "Simple Fast and Adaptive Lossless Image Compression
  Algorithm", Software: Practice and Experience 37(1):65–91, 2007, DOI 10.1002/spe.746. Sections
  2.4, 2.5, 3.1 and 3.4 are the relevant ones. It was read as the author's preprint:
  - `https://sun.aei.polsl.pl/~rstaros/papers/s2006-spe-sfalic.pdf`, 28 pages, SHA-256
    `55319cb5ac82699df2a632e180f0805c4db00ba6687736bb1defd76b10fcbc0c`;
  - its `pdftotext -layout` text (Poppler 26.08.0), `cleanroom/quic/paper/sfalic-preprint.txt`,
    SHA-256 `cc9db0cf3e52fba3e5f7f88137e239dfe33e77016f61839dda3f2a3d21d0954a`. It regenerates
    byte-identically.
- **Project files** (spec, corpus, traces, tools, harness, clean-room package): `SHA256SUMS` and
  `cleanroom/quic/SHA256SUMS`. See README.md.

---

## 1. Milestone 1: `TABRAND_CHAOS`

The programs behind every number in this section, and the steps to rerun them, are in
[research/tabrand/](research/tabrand/README.md).

### 1.1 Provenance

SPICE did not create this table. It is copied **verbatim** from SFALIC v04 `tabrand.c`: the same
256 values in the same order, the same `++seed & 0xFF` indexing, and the same seed
initialisation (`stabrand()` sets the seed to `0xFF`, so the first draw reads entry 0).

The author's own archives were downloaded from `https://sun.aei.polsl.pl/~rstaros/` on 2026-12-08.
The dates below are the server's `Last-Modified`.

| Path under `~rstaros/` | Date | Bytes | SHA-256 | Mentions the table |
|---|---|---|---|---|
| `sfalic/sfalic-03-src.zip` | 2005-08-11 | 28 302 | `16697eb6a3ca9c8af5323bd5753e49deec8b7089b360fc4310206d6bd9606cbd` | Yes |
| `sfalic/sfalic-03-readme.txt` | 2005-08-11 | 2 614 | `430d97adb124ccaf7065dafc9988b5f2415f6a5666fd8c329e38c94c8cdc0f51` | No |
| `sfalic/sfalic-04-src.zip` | 2005-08-11 | 27 573 | `fb68174cecddcb13bf2eef53de3e54fca3bf2347df1aa9012ac68a02ace35ad3` | Yes |
| `hbp/hbp.zip` | 2011-03-14 | 130 290 | `ed73036145f5490697956045ab1ca6dcae5afa6725c0269fbb50c339c2d43edf` | No |
| `wddpc/wddpc.zip` | 2015-02-11 | 5 172 | `3b54d3de5d63ad89a7896c61d7ce41e3c8cd235cc5827e40765bbc9c9ba090b0` | No |
| `colortransf-rdls/colortransf-rdls.zip` | 2016-01-18 | 221 497 | `f83d65454639c7f0d75fb73a751bfedf9ba638f4329f30a7dc31d7692f83a153` | No |
| `rdls-ss-dwt/v10/rdls_ss_dwt_10.zip` | 2020-05-24 | 30 171 | `87c3f5337b25c29e654618e6bdaaa2d95d37a7598ab660ac4b91c6c89aa74b68` | No |
| `papers/ss2003-eh.pdf` (Starosolski and Skarbek, "Modified Golomb-Rice Codes for Lossless Compression of Medical Images", 2003) | 2003-05-29 | 208 131 | `7cd8a1d418a737bf86c2cf6ec81e3d69ac831377594f96c7e86cd83bbe3af8ec` | No |
| `papers/s2007-taai.pdf` (Starosolski, "Parallelization of an adaptive compression algorithm using the reduced model update frequency method", *Theoretical and Applied Informatics* 19(2), 2007) | 2016-11-23 | 125 500 | `a5f96b80e6947936d208d400cb47957bf7cd19aa02ea95f4fe20bb4bfd1dba50` | No. It describes the random skip, not the table. |
| `sfalic/` (the download page, HTML; spec [SFALIC-WEB]). Downloaded again on 2026-12-09, unchanged. | 2015-04-28 | 3 806 | `03567b90da455490389ac84e7039deb06bc9b824beae274a2a4a41d8bc5be20a` | No. It states the terms: research purposes only, no warranty, no licence. |
| `wniosek/3-autoreferat-w-jezyku-angielskim.pdf` (the author's English habilitation summary, 27 pages; spec [STAROSOLSKI-HAB]). Downloaded on 2026-12-09. | 2016-11-25 | 2 144 600 | `9ecf4f46e93d592ba9a3852dae5f2b8b5465bc7af08fbe74d0e19ae665f4cb9a` | No. §4b.4 (PDF page 8) says QUIC is directly based on the SFALIC sources, which make up most of QUIC's code, and that the author agreed to every request to use the SFALIC implementation. Its bibliography lists the author's patents (spec Annex D.2). |

The `tabrand` files inside the two SFALIC archives:

| File | Date in the zip | SHA-256 |
|---|---|---|
| 03 `tabrand.c` | 2005-02-17 | `5c165a0f12bd459b788a78dd9a51e70d7d47b794f67b2d7e7102bf209c227d03` |
| 03 `tabrand.h` | 2005-02-17 | `766cbb35252d488bf371a40e2ae5f5538a999a5e1ef5f3b8be9054bb75c6b822` |
| 04 `tabrand.c` | 2005-08-11 | `c0096936596a05d79c6ee1f550ead86c4f94cf9851f417866640447d6fe76c0d` |
| 04 `tabrand.h` | 2005-08-11 | `ca7977df758ff1dc63999e5acd0360ca1905cca3bbb8a33ac131994825e4e485` |

- **03 and 04 hold the same table.** All 256 entries are equal, all 32 bits of each.
- **The GitHub mirror is the 04 file.** Removing the carriage returns from the 04 `tabrand.c` gives
  `60c13db5…`, the SHA-256 of the mirror's copy (see Sources above). Spec draft 0.7 pins both
  archives and their `tabrand.c` in Annex C.
- **SFALIC 03 explains the single cycle.** Its `tabrand.c` keeps four other draw functions,
  disabled with `#if 0`; version 04 removed them.
  - `tabrand3()` follows the table as a linked list, `seed = T[seed & 0xFF]`. Its comment reads
    "wymaga, aby na TABRAND_SEEDMASK bitach wart z chaos byl pelen cykl (jest)". In English:
    it requires that the values of `chaos`, on the `TABRAND_SEEDMASK` bits, form a full cycle,
    and they do. A second comment says it is potentially faster than the others.
  - `tabrand4()` indexes with the whole value. Its comment says it would also need every value
    to be at most `TABRAND_SEEDMASK`, and that it will not work.
  - The header describes the module as a generator that reads a table of pseudo-random numbers
    cyclically.

So the single 256-cycle of §1.3 was a requirement the author checked, not chance. No file says
how the values were generated. The paper only says (section 2.5) that "even the simplest
pseudo-random number generator should suffice", and that the seed is fixed so it need not be
stored. The question is therefore about Starosolski's generator, not SPICE's.

### 1.2 How the table is consumed

- Each coding state keeps a counter `seed`. A draw increments `seed` and returns
  `T[seed mod 256]`. The table is cyclic with period 256, and the draw order is just
  $0, 1, 2, \ldots$
- Each state starts with `seed = 255`, so its first draw returns `T[0]`. This happens for every
  image, and the counter is never carried over between images.
- A drawn value is only ever used as $T[k] \bmod 2^m$ (`T[k] & (2^m − 1)` in the code), where $m$ is `wmidx`. This is the number
  of symbols to skip before the next model update.
- In SPICE, `wmidx` runs from `DEFwmistart = 0` to `DEFwmimax = 6`, both compile-time
  constants. So **only the low 6 bits of each entry can ever affect the bitstream.** A decoder
  needs 256 six-bit values (192 bytes of information), not 256 32-bit words.

### 1.3 Structure recovered from the table

Below, $\ell(i) = T[i] \bmod 256$ is the low byte, read as a map $i \mapsto \ell(i)$. That is how
`tabrand3()` uses it.

| Property | Finding | Meaning |
|---|---|---|
| Low byte $\ell(i)$ | An exact **permutation of $0 \ldots 255$** | Deliberate. A random table has this with probability about $256!/256^{256} \approx 10^{-110}$. |
| Consequence for masks $2^m - 1$, $m \le 8$ | Over any full 256-draw period, every skip value $0 \ldots 2^m - 1$ occurs **exactly** $256/2^m$ times | The paper's update frequency $p = 2/(2^m + 1)$ holds exactly per period, not just on average. This follows from the permutation. The requirement the author wrote down was the cycle (§1.1). |
| Shorter windows | Not balanced: the first 64 draws masked with 63 give 49 distinct values | Balanced per period only. It is not a stratified design. |
| The map $i \mapsto \ell(i)$ | One **single 256-cycle**, with no fixed points. From 0 it runs $0, 66, 22, 185, 145, 210, 105, \ldots$ | Required by `tabrand3()` of SFALIC 03 (§1.1). A random permutation is a single cycle with probability 1/256. Under SPICE's `++seed` indexing it has no effect. |
| Closeness to the identity | Correlation of $i$ and $\ell(i)$: 0.206. Inversions: 14 069. Short forward steps, $`\ell(i) - i \in \{1, 2, 3\}`$: 12. Short backward steps, $`\ell(i) - i \in \{-3, -2, -1\}`$: 1. $\lvert \ell(i) - i \rvert < 32$: 79 times. | For a uniformly random single cycle: correlation $0 \pm 0.063$ ($z = 3.3$), inversions $`16\,320 \pm 685`$, about 3 short steps of each kind, 59 close pairs. Short forward steps are four times too common, and short backward steps are not. §1.6 explains this. |
| Bits 8–31 | Per-bit counts of ones range from 112 to 146 out of 256. Linear complexity (Berlekamp–Massey) is about 128 per bit. The top 4 bits give $\chi^2 = 15.0$ on 15 degrees of freedom. | Indistinguishable from random. No GF(2)-linear generator (LFSR/xorshift) at this length. |
| LCG relations | None modulo $2^{32}$, none on the high 24 bits modulo $2^{24}$, none multiplicative modulo $2^{31} - 1$. Checked in index order and in cycle order, and with the low byte treated as unknown (§1.7). | Not the output of a full-width LCG, even with the low byte replaced. |

Recipe, as far as the table shows: the low byte is a cyclic permutation built by a random walk
(§1.6), and the high 24 bits are independent random noise that SPICE never reads.

### 1.4 First generator search: shuffles driven by C runtime `rand()`

Hypothesis: the low-byte permutation came from a textbook shuffle driven by a classic C runtime
`rand()`. If so, the generator and seed could be recovered, and the table regenerated rather than
copied.

The search enumerates **every** one of the $2^{32}$ (or $2^{31}$) internal states, which covers any seed and any
position in the stream. It crosses these generators: MSVC, Borland C, the ANSI C example LCG,
glibc TYPE_0, Delphi/Turbo Pascal, Numerical Recipes, minstd 16807/48271, Marsaglia 69069. Index
derivations: `r % n` and `r*n >> bits`. Constructions: Sattolo top-down and bottom-up, plus
Fisher–Yates visiting order (linked list) top-down and bottom-up. Each is tried on the
permutation and on its inverse.

A second search covers glibc `rand()`/`random()` (TYPE_3) over all $2^{32}$ `srand()` seeds. Its
model was checked against the known output: `srand(1)` gives 1804289383, then 846930886.

Result for the LCG family: **no match.** All 160 runs finished, each over the full $2^{32}$ state
space. The deepest prefix agreement per run was:

| Depth reached | Runs |
|---|---|
| 3 | 77 |
| 4 | 82 |
| 5 | 1 (Numerical Recipes, `r % n`, Sattolo top-down, inverse permutation) |

This matches pure chance: about one state per run should reach depth 4, and about 0.6 runs in
total should reach depth 5. A genuine generator would agree for all 255 steps. So none of these
generators, used with these shuffles, produced the permutation.

Result for glibc: **no match.** The search covered all $2^{32}$ `srand()` seeds, each tested with
the 16 variants (4 shuffles × 2 index derivations × permutation or inverse). The deepest
agreement was 5 steps in one place; the rest reached 3–4. A real match would have reached the
24-step limit of the test.

§1.6 shows why these searches could not succeed: the permutation was not made by a shuffle.

### 1.5 Conclusion for the decoder (holds whatever the search finds)

- What is normative is the 256 values $T[i] \bmod 64$ (`T[i] & 0x3F`), read in order $0, 1, \ldots, 255$ and wrapping,
  starting at index 0 for every state of every image. The specification should list these 256
  six-bit numbers as interoperability constants. It should not reproduce the 32-bit table.
- If the generator is recovered, the specification can define the constants by an algorithm.
  If not, the constants stay a list of numbers.
- Do not "improve" the table, for example by substituting another balanced permutation. Any
  change to the low 6 bits changes which pixels update the model, and the decoder desynchronises
  silently: it produces wrong pixels, not an error.

### 1.6 How the cycle was built: a random walk with upward probing

The model that fits is a random walk over the 256 nodes, which builds the cycle as a linked list:

```
start at node s; mark s used
repeat 255 times:
    r ← a random byte
    while r is used: r ← (r + 1) mod 256        -- probe upward
    ℓ(current) ← r; mark r used; current ← r
ℓ(current) ← s                                  -- close the cycle
```

The evidence (`walk_likelihood.py`, `simulate_walks.py`, `simulate_shuffles.py`):

- **Likelihood.** For a given start $s$, the probability of the observed cycle under this model
  can be computed exactly. Against a uniformly random single cycle, the log-likelihood ratio is
  $+86.2$ nats for $s = 66$ and $+84.9$ for $s = 0$, a factor of about $10^{37}$.
- **Calibration.** Three tables simulated from the model score $+69$, $+78$ and $+99$ on the same
  test. Three uniformly random cycles score $-19$, $-43$ and $-49$. A walk probing downward scores
  $-90.1$ on the observed table.
- **Start.** The two best starts differ only in one link. $\ell(0) = 66$, so with $s = 0$ the first
  draw gave 66, and with $s = 66$ node 0 was the last node visited and its link to 66 closed the
  cycle. A programmer would most likely start at 0.
- **The step counts.** Under the model, short forward steps average 14.9 (observed: 12) and short
  backward steps 2.1 (observed: 1). Under Sattolo's algorithm, a walk that redraws instead of
  probing, and a walk probing downward, none of 3 000 simulated tables had 12 or more short
  forward steps.
- **Shuffles.** Fisher–Yates, Sattolo, naive swap shuffles, transposition passes, and linked lists
  made from them: at most 0.1 % of 4 000 simulated tables were a single cycle with a correlation
  of 0.206 or more.
- **What the model does not fully explain.** The correlation of $i$ and $\ell(i)$ is
  $0.043 \pm 0.072$ under the model, and 0.206 or more occurred in 1.4 % of simulated tables. This is one
  tail result among the several statistics checked, so it does not count against the model, but
  it is recorded here.

The model changes what to search for. Early in the walk few nodes are used, so most draws are
not moved by probing, and the draws equal the cycle read in order: $r_1 = \ell(s)$,
$r_2 = \ell(r_1)$, and so on. If the start was 0, the generator's first bytes were
$66, 22, 185, 145, 210, \ldots$ A generator that drove the walk must therefore produce a run of
consecutive cycle elements somewhere in its byte stream, after whatever derivation turned its
output into a byte. That is the test of §1.7.

### 1.7 Second generator search: the walk's random source

Each C program below was first run on a table planted with a known generator, seed and
derivation, and found it. Each one enumerates every state or every seed, so it covers any seed,
including one taken from the clock. The one exception is `py23scan.c`, which covers every clock
seed in a window of about two years. The generators of `seedextra.c` were also compared output by
output with a second implementation in Python, and `drand48` with the C libraries of macOS and
glibc. `py23scan.c` was compared with Python 3, which seeds from an integer the same way as
Python 2.3. The long searches ran on a 16-core, 32-thread Linux machine and on the 10-core Mac used
for the rest of this project; their logs are in `research/tabrand/results/`.

A walk match is a run of 6 consecutive draws that each follow the cycle, $r_{k+1} = \ell(r_k)$:
7 bytes in cycle order. One draw follows by chance with probability $1/256$, so over $2^{32}$
states a run of 4 is expected once ($2^{32} \cdot 256^{-4} = 1$), and a run of 6 about
$2^{32} \cdot 256^{-6} = 2^{-16}$ times per setup.

| Program | Hypothesis tested | Space searched | Result |
|---|---|---|---|
| `lcg_hidden.c` | The high 24 bits are consecutive states of an LCG modulo $2^{32}$, with any multiplier and increment, and the low byte was then replaced. | All $2^{24}$ low-byte completions of 3 states, in index, reverse index, cycle and reverse cycle order, from 4 start positions each. Any stride. | No match |
| `constants.py` | The high 24 bits come from a well-known constant or a chaotic map. | $\lvert\sin i\rvert$, $\sin i \bmod 1$, $\lvert\cos i\rvert$, $\sqrt{i} \bmod 1$, $\sqrt{p}$ and $\sqrt[3]{p}$ of primes; the first 600 words of $\pi$, $e$, $\sqrt{2}$ and the golden ratio; the logistic map in 270 settings | No match. Constants: 1 hit in 31 285 words, both columns together, where 1.0 is chance. Logistic map: 29 hits, where 33.8 is chance. |
| `walkscan.c` | The walk's bytes come from a small-state generator. | Every state of MSVC, Borland C, ANSI C, glibc TYPE_0, Delphi, Numerical Recipes, Marsaglia 69069, VB6, QBasic, minstd 16807 and 48271. Byte taken as the low 8 bits, the top 8 bits, or scaled by `RAND_MAX`. 1–4 generator calls per step. | No match in 132 setups. The longest run was 4, at chance level. |
| `seedscan.c` | The high 24 bits are outputs of a seeded 32-bit generator, in any order. | Every 32-bit seed of MT19937 (2002, 1999 and 1998 seedings, and Python's), and glibc `random()`. First 624 outputs. | No match for any of the five over all $2^{32}$ seeds. |
| `walkseed.c` | The walk's bytes come from a seeded generator. | Every 32-bit seed of the same five generators. First 640 outputs, any start, 1–4 calls per step, low or top 8 bits. | No match for any of the five over all $2^{32}$ seeds. |
| `seedextra.c` | Both hypotheses, for further seeded generators. | Every seed of `srand48()` ($2^{32}$), and of Numerical Recipes in C (2nd ed., 1992) `ran1`, `ran2` and `ran3` ($2^{31}$ each). First 1024 outputs. Words as the 32-bit outputs or $\lfloor 2^{32} f \rfloor$ for a float $f$; bytes as the low 8 bits, $\lfloor 256 f \rfloor$ or $\lfloor 255 f \rfloor$. | No match. `ran1`, `ran2` and `ran3` gave no report over all $2^{31}$ seeds. `drand48` gave one report over all $2^{32}$ seeds, which is chance: seed 4 264 676 196 has 5 high-24 hits among its first 1024 outputs, the reporting threshold, where chance predicts 0.1 such reports for the whole search. Its hits match table entries 29, 208, 30, 94 and 61, in no order, and its first 200 000 outputs hold only 6 hits, where chance gives 3. The seed that made the table would give 256 hits, in table order. |
| `py23scan.c` | Both hypotheses, for Python 2.3's `random` module seeded from the clock. Python 2.3 was the first version with MT19937; from 2.4 the seed comes from the operating system's random source where there is one. | Every seed $`a = \lfloor 256\,t \rfloor`$ for a Unix time $t$ from 2002-12-31 (Python 2.3a1) to 2005-02-18 (the day after SFALIC 03 `tabrand.c`): $1.73 \times 10^{10}$ seeds, two 32-bit key words each. First 1248 outputs `y`. Words `y >> 8`; bytes `y >> 24`, which is what `randint(0, 255)` and `int(random() * 256)` read, strides 1–4. | No match over all $1.73 \times 10^{10}$ seeds. |
| `whscan.c` | Both hypotheses, for Wichmann–Hill (AS 183), Python's generator up to version 2.2. | Every one of its $30268 \cdot 30306 \cdot 30322 \approx 2.78 \times 10^{13}$ states. Bytes $\lfloor 256 r \rfloor$, words $\lfloor 2^{24} r \rfloor$, strides 1–4. | No match over all states. |

MSVC `rand()` was the prime suspect. The SFALIC page offers executables built with the Intel
compiler for Windows (03 and 04), Linux and Solaris (04 only), and the author's later packages
build with MinGW. On Windows, both compilers use the Microsoft C runtime's `rand()`. That
generator is now excluded for every seed, with the usual ways of turning its output into a
byte. So are glibc's TYPE_0 generator and the ANSI C example generator, which several Unix C
libraries use for `rand()`. glibc's default `random()` is covered by the seeded searches.

### 1.8 Status

- **Established.** The table comes from SFALIC (2005 or earlier), unchanged in SPICE. The author
  required the low byte to be a single 256-cycle, and checked that it is. The cycle was built
  by a random walk with upward probing, most likely from node 0. The high 24 bits are
  independent noise.
- **Not recovered.** The random source. It is none of the generators of §1.4 and §1.7, used in the
  ways tested. Untested: other generators; a byte or word assembled from several calls; and
  sources that cannot be replayed (`/dev/random`, a hardware source, or hand editing).
- **Terms.** Spec Annex D gives the terms of the sources of the table and the grounds on which the
  spec includes its low 6 bits, and records a brief patent search. Since draft 0.13, D.2 also
  summarises the claims of each patent found and gives its status.
- **Next step.** Ask the author. Any correspondence with the author is private and kept outside
  this repository.
- **Effect on the decoder: none.** §1.5 holds whatever the answer is.

---

## 2. Where SPICE departs from or goes beyond the paper

Each row below must be stated normatively in the specification. "Paper" means the SFALIC paper or
SFALIC defaults.

| # | Topic | Paper / SFALIC | SPICE QUIC |
|---|---|---|---|
| 1 | Predictor | Selectable Pred0–Pred8. Default **Pred8**, $(3A + 3B - 2C)/4$ | Fixed: row 0 uses A (left). Column 0 of rows ≥ 1 uses B (above). Other pixels use $`\lfloor (A+B)/2 \rfloor`$ (Pred7). The first pixel of the image is predicted as 0. |
| 2 | Residual mapping | Mapping of prediction errors to non-negative symbols | Error taken modulo $2^b$, with $b$ = bpc, and folded: $e \le (2^b - 1)/2$ maps to $2e$, otherwise to $2(2^b - 1 - e) + 1$. Decoding inverts this and adds the prediction modulo $2^b$. |
| 3 | Bit depths | 1–16 bpp greyscale | 8 bpc (GRAY, RGB24, RGB32, RGBA) and 5 bpc (RGB16 x555). Only the 8- and 5-bpc code families exist. |
| 4 | Colour | Greyscale only | R, G, B are coded as three planes with **separate** context buckets and counters, but **one shared** update-scheduling and run state. Codewords are interleaved per pixel in R, G, B order. No inter-channel decorrelation. |
| 5 | Alpha (RGBA) | n/a | Alpha is a fourth channel with its **own** state. It is coded row by row after each RGB row: row 0 RGB, row 0 A, row 1 RGB, … |
| 6 | Run mode | **None** in SFALIC | Added: JPEG-LS style adaptive run-length "melcode" with the 32-entry JPEG-LS table $J$. Triggered by a neighbourhood test. Run pixels do not refresh the context row and do not advance the update countdown. Unlike JPEG-LS, a run that reaches the end of its segment is coded like an interrupted run (zero bit, remainder, index decrement), and a run never crosses a segment boundary. A uniform area that straddles one is coded as two runs. The decoder adds up the run length in a 32-bit `int` and checks it only after reading every one bit, so a run code of $2^{17}$ or more one bits wraps around (spec §7.3, K2). |
| 7 | Code family | Limited-length Golomb–Rice family, lmax = 26. Unary parts are ones ended by a zero, and the escape prefix is ones. | Same thresholds and lengths, with lmax = 26 fixed, but **every unary part is bit-inverted**: zeros ended by a one, and an escape prefix of zeros. Escapes with out-of-range values go undetected by the reference decoder (spec §7.3, K1). |
| 8 | Contexts and buckets | Context = previous residual (above residual for column 0). Model structure b: $1, 2, 4, 8, \ldots$ | Same. evol = 3 fixed, so 8-bpc buckets are $`\{0\}, \{1, 2\}, \{3 \ldots 6\}, \ldots, \{63 \ldots 126\}, \{127 \ldots 255\}`$. Initial best rank is $b - 1$. Ties go to the higher rank, as in the paper. The context row persists across rows, and run pixels leave stale entries in it. |
| 9 | Counter halving | Threshold tuned empirically per update frequency and model structure (paper §3.4) | `besttrigtab` copied from SFALIC, row evol = 3, indexed by `wmidx` (values used: 110, 550, 900, 800, 550, 400, 350). The paper gives no values. Halving needs the smallest counter to **exceed** the threshold (the paper says "reaches"). The rank is chosen before halving and kept. |
| 10 | Update-frequency schedule | Start at 100 %, decrease every d = 2048 pixels down to p = 3.08 % (m = 6) | Same constants. The pixel counter `wmileft` is per state and counts run pixels too. Rows are split into segments where `wmidx` changes. The pending skip count carries across rows and segments. |
| 11 | Seed and table | Fixed seed | Reset per image and per state. Same table (§1). |
| 12 | Container | Own file header | 5 × 32-bit header words: magic "QUIC", version 0, type, width, height. Then an MSB-first bitstream in little-endian 32-bit words, padded and followed by zero words for decoder lookahead. |

---

## 3. Specification

The specification lives in [spec/quic-decoder-spec.md](spec/quic-decoder-spec.md). It has eight
sections: conventions, container, entropy coding, model, update schedule, pixel order, robustness
and conformance. Annex A holds the 256 skip constants and Annex B the derived code tables. It uses
its own names throughout, and none of the spice-common identifiers.

---

## 4. Process for an MIT/Apache decoder (clean room)

1. **Spec side** (may read the LGPL source): write sections 1–7 of §3 in prose, formulas and
   pseudocode. Copy no code, identifiers or comments. Derived tables appear only as formulas plus
   non-normative examples. The one exception is the 256 six-bit constants.
2. **Test-vector side** (uses libspice-common as a black box): build the reference encoder and
   decoder and generate a corpus of `(raw image, QUIC stream)` pairs with hashes. The corpus
   should cover:
   - every type: RGB16, RGB24, RGB32, RGBA (and GRAY for completeness);
   - widths 1–4, which exercise the run-mode `i > 2` guard;
   - widths and heights around multiples of 2048, which exercise `wmidx` segment splits;
   - flat images, which exercise long runs and melcode state saturation;
   - noise, which exercises escape codewords and counter halving;
   - gradients and screenshots.
3. **Implementation side** (fresh context: never shown the LGPL source or these notes' source
   paths): implement from the spec alone, then compare against the corpus and fuzz differentially
   against the reference decoder.
4. Every disagreement is traced to a missing or ambiguous sentence in the spec. The spec is
   fixed first, and only then the code.

The legal status of the table constants and of the clean-room process should be confirmed with
counsel. This document is engineering notes, not legal advice.

---

## 5. Milestone 2: container and entropy layer

### 5.1 What was built

| Path | Side | What it is |
|---|---|---|
| `spec/quic-decoder-spec.md` | Spec | §1–§3 and Annexes A–B complete. §4–§7 outlined. |
| `harness/` | Reference (LGPL) | Builds spice-common `quic.c` into `quicref` (pristine) and `quicref-trace` (logs every codeword and run code). Includes the corpus generator and the container probes. See `harness/README.md`. |
| `corpus/quic/` | Data | 400 cases: `.raw` input, `.quic` reference stream, and `manifest.json` with the SHA-256 of all 644 valid decodings. Generation is deterministic. |
| `tools/entropy_check.py` | Spec | Implements spec §1–§3 only and replays reference traces against them. |

### 5.2 Verification

- `entropy_check.py`: 400 of 400 cases agree with spec §1–§3 on every unit's position, value,
  length and run index. That is about 1.7 million codewords, with escapes at every rank for
  b = 8 and b = 5, and 54 182 run codes in RGB, alpha and GRAY states. Among them are 13 124
  zero-length runs and a 69 997-pixel run that exercises the run-index cap at 31. The units tile
  each payload with no gaps, and every stream is exactly $`\lceil E/32 \rceil + 1`$ words long.
- `probe_container.py` ran the reference decoder on edited copies of every stream:
  - With the trailer word removed, it fails all 400.
  - With 1–3 stray bytes, extra words, a trailer of all ones, or every bit after E set, it
    produces the same image in all cases.
  - Each invalid header field is rejected.
  - $\mathit{width} \times \mathit{height} = 2^{29} - 1$ is accepted, and $2^{29}$ is rejected.

### 5.3 Findings that were not obvious from the code

1. **Look-ahead defines validity.** The reference decoder always holds the next 32 bits. So it
   needs the trailer word to be present, and it needs at least 6 words just to read the header.
   Neither requirement is checked explicitly anywhere. Spec §2.5 turns this into a rule:
   reject if fewer than $`\lceil p/32 \rceil + 1`$ words are present at any reached position $p$.
2. **The bit polarity of the code family is inverted relative to the paper** (deviations table,
   row 7). An implementation written from the paper alone would fail on the first codeword.
3. **Out-of-range escape values** ($b = 8$ with $k \le 3$, $b = 5$ with $k = 0$) are silently accepted by
   the reference decoder. For b = 8 the value wraps modulo 256. The spec requires rejecting them
   and records this as a known divergence for differential fuzzing.
4. **Runs are bounded by segments, not rows** (deviations table, row 6). Shown in
   `rgb32_flat_2049x3`: row 1 has a run of 2044 pixels up to the schedule boundary, then a fresh
   run of 2.
5. **RGB24 and RGB32 streams are identical apart from the type word.** This was checked for all
   69 pairs in the corpus.
6. **Chunked transport** (canvas): each chunk is passed as $`\lfloor \mathit{len}/4 \rfloor`$ words, so a chunk split inside a
   word would corrupt the stream. The canvas also rejects GRAY, and checks width and height against
   the image descriptor.

## 6. Milestone 3: model, update schedule and pixel order

### 6.1 What was built

| Path | Side | What changed |
|---|---|---|
| `spec/quic-decoder-spec.md` | Spec | Draft 0.3. §4 Model, §5 Coding states and update schedule, and §6 Pixel coding order are complete, with a worked example (§5.4). §8 gains the U trace record (§8.2) and the model check (§8.4). |
| `harness/instrument.py` | Reference (LGPL) | A fourth trace hook logs a `U` line after each per-channel model update: context, symbol, and the bucket's rank and counters afterwards. |
| `tools/quic_decode.py` | Spec | A complete decoder written from spec §1–§6 and Annex A. `check` compares its trace and output with the reference's, and `mutations` checks that the corpus exposes each rule. |
| `tools/entropy_check.py` | Spec | Now skips `U` lines. |

§6 was planned for milestone 4. It moved into milestone 3 because a decoder that emits a
comparable trace must already reconstruct pixels: the run test and the predictions depend on them.

### 6.2 Verification

- The corpus was regenerated with the new trace build. `manifest.json` is byte-identical, so the
  hook changes nothing.
- `quic_decode.py check`: 400 of 400 cases give a trace identical to the reference's. That covers
  every codeword, every run code, and every model update with all its counters. All 644 decoded
  layouts match the manifest. The decoder needed no change to the spec text to get there. The one
  failure on the first run was a bug in the tool itself: the RGBA alpha channel was appended to a
  list shared with the RGB state.
- Coverage: updates and halvings in all seven steps; 93 668 tied updates; 544 halvings that would
  change the rank if it were chosen again; 93 257 stale contexts (28 655 non-zero); 2 812 skip
  counters carried into a new row; 121 runs cut at a step boundary.
- `quic_decode.py mutations`: each of 16 plausible misreadings of §4–§6 and Annex A is exposed by
  33 to 384 corpus cases (table in spec §8.4). The 17th, bounding runs by the row end instead of
  the segment end, changes nothing on valid streams, as the spec predicts.
- `entropy_check.py` still passes 400 of 400.

### 6.3 Findings that were not obvious from the code

1. **Segments only bound runs.** The reference splits each row into segments where `wmidx`
   changes, and carries `waitcnt` and `wmileft` between segment calls. For a decoder this collapses
   to two rules: pixel $(x, y)$ has step $`\min(\lfloor (yW + x)/2048 \rfloor, 6)`$, and a run may not pass the next step
   boundary. `run_index` is reset per segment, but that never matters, because it only suppresses a
   second run code at a run's own start pixel.
2. **The skip bookkeeping is a single countdown.** The `stopidx`/`waitcnt` arithmetic of the
   segment loops, including the separate path for pixel 0, is equivalent to this: after each pixel
   coded by symbols, update and draw if w = 0, otherwise decrement w. Run pixels pause it. The spec
   states it in this form (§5.3).
3. **Annex A is inert for small images.** In step 0 the mask is 0, so the table is only read from
   a state's pixel 2048 on. A test suite of small images cannot detect a wrong table. 114 corpus
   cases can.
4. **Back-to-back run codes.** The run guard only blocks a second run code at the pixel where a run
   code was just read, that is, after a zero-length run. After a run of $n \ge 1$, the test is applied
   again at the pixel that ended the run. If the row above is flat there, the encoder must emit a
   zero-length run code. 9 729 of the corpus's 13 124 zero-length run codes are of this kind,
   costing 1 + J[r] bits each. The milestone 2 outline wording ("a run never starts at the pixel
   where the previous one ended") was wrong, and spec §6.2 now says what happens.
5. **Stale contexts matter.** Run pixels do not write the context row, so a pixel after a run takes
   its context from an earlier row. A decoder that writes 0 there instead diverges on 47 cases.
6. **Halving and ties versus the paper.** Ties go to the largest rank, as the paper says. Halving
   needs the smallest counter to exceed the threshold, while the paper says "reaches"; halving on
   equality diverges on 153 cases. The rank is chosen before halving and not revisited (72 cases
   expose the alternative). The threshold values come from SFALIC's `cdfstat.c`; the paper gives
   none.
7. **Counters fit in 16 bits.** The bound is $`52 \times (T_{\max} + 1) = 46\,852`$; the corpus peaks at 7 215.

### 6.4 Plan for milestone 4 (done, see §7)

1. Write spec §7. List every rejection condition, then probe the reference with malformed streams
   to settle what a decoder MUST reject and what it MAY accept. The malformed streams are:
   - truncation at every unit boundary;
   - bit flips in codewords and run codes;
   - invalid escapes;
   - runs over the limit;
   - every header edit.

   Record each known divergence, such as the reference's wrap-around on invalid escapes.
2. Recommend resource limits: the $2^{29} - 1$ pixel cap, one row buffer per channel, and an early
   stop on over-long runs.
3. Add a `fuzz` mode that runs mutated corpus streams through both `quicref` and
   `quic_decode.py` and classifies each disagreement against the list from step 1.
4. Milestone 5 then hands the spec, the corpus and the `quicref` binary to a fresh session that
   never sees the LGPL source or these notes, to write the MIT/Apache decoder.

## 7. Milestone 4: robustness

### 7.1 What was built

| Path | Side | What changed |
|---|---|---|
| `spec/quic-decoder-spec.md` | Spec | Draft 0.4. §7 Robustness is complete: rejection conditions (§7.1), result of a rejected stream (§7.2), the two known divergences from the reference (§7.3), and resource limits (§7.4). §2.5's look-ahead rule is now a MUST. §3.5 forbids wrapping run lengths. §8.5 records the robustness check. |
| `tools/quic_decode.py` | Spec | Rejections carry a §7.1 reason code and a bit position. `--compat` emulates K1 and K2. The early checks of §7.4 run right after the header. Units can be recorded with their pixel and run limit. |
| `tools/quic_fuzz.py` | Spec | `probes`, `fuzz` and `replay`: each edited stream is decoded by `quicref` (black box), strict, and compat, then classified as agree, known, mismatch or crash. |

### 7.2 How the reference rejects streams

Read from `quic.c` and `quic_tmpl.c` and then confirmed by the probes. The decoder can fail in
only these places:

| Where | What it checks | Spec |
|---|---|---|
| `quic_decode_begin` | Zero words; magic; version; `width <= 0 || height <= 0`; `(uint64_t)w*h > SPICE_MAX_IMAGE_SIZE`; then the type, in `quic_image_params`. | §2.3 |
| `more_io_words`, from `read_io_word` | The look-ahead word is past the input (`more_space` returns 0). | §2.5 |
| `uncompress_row_seg`, after `decode_state_run` | `run_end < 0 || run_end > end - i`, where `end` is the segment end. | §3.5, §6.3 |
| `quic_decode` | The output format does not suit the stream's type. This is an API check, not a stream check. | — |

There is no other check on the payload. `golomb_decoding` returns whatever the escape suffix
gives, and `find_bucket` masks the context with `& bppmask` precisely so that garbage cannot index
out of bounds. Every `spice_assert` on the decode path tests values that the stream cannot
influence, and none fired on the 440 305 test streams.

### 7.3 Verification

- **Probes** (`quic_fuzz.py probes`): 240 305 systematic edits of all 400 corpus streams:
  - every whole-word truncation of short streams;
  - zeroed tails;
  - every single-bit flip of streams up to 64 words;
  - boundary values in every header field;
  - invalid escapes;
  - runs at and one over their limit;
  - wrapped run codes.

  None was a mismatch, and none crashed the reference. 784 were known divergences: 617 of K1 and
  167 of K2.
- **Fuzz** (`quic_fuzz.py fuzz`, 200 000 iterations, seed 1): none was a mismatch or a crash, and
  4 455 were K1.
- **Compat matches the reference exactly.** On all 440 305 streams it agreed with the reference,
  in verdict and in image. The reference's own behaviour therefore confirms the §7.3 descriptions.
- **Reason codes agree** whenever both decoders reject, apart from the three expected pairings in
  spec §8.5.
- **Skipped streams.** The checking tool's pixel cap skipped 6 header-edited streams. They were
  rerun without the cap, and all 6 agree.
- **Earlier checks still pass** with the final tools: `check`, `entropy_check`, the container
  probes, and the mutations, of which all 16 are caught on the corpus and the 17th by the probes.
  See spec §8.3–§8.5.

### 7.4 Findings that were not obvious from the code

1. **The look-ahead rule means "never read the last word".** §2.5 was a pair of conditions
   (MUST not run past the input, SHOULD have $`\lceil p/32 \rceil + 1`$ words). They reduce to one rule: no
   header field and no unit may reach into the last word of the input. This also gives the 6-word
   minimum. With the header fields checked in the reference's order, strict and the reference now
   report the same reason for every truncated header. The rule became a MUST: no encoder omits the
   trailer, and the rule makes the accepted streams exactly the reference's.
2. **A second divergence, K2: the run length wraps at $2^{32}$.** `decode_state_run` adds
   `melcorder` (unsigned) to `int runlen` for every one bit, without looking at the limit. Only
   the caller compares the result with the segment end, and it tests `run_end < 0` as well. A run
   code with 131 072 or more one bits (16 KiB) therefore wraps, and is accepted when the wrapped
   value fits. The probe re-encoded the last run of each state in 135 cases with $n + 2^{32}$, and the
   reference decoded all 167 to the original image. Accepting such a stream is harmless, because
   the bounds check still holds, but it is a divergence that a fuzzer would eventually report.
3. **K1 for b = 5 depends on zero-initialised table entries.** For an escape value s of 32–36,
   the reference behaves as follows:
   - `correlate_row` keeps s, since it is a BYTE.
   - `find_bucket` masks the next context with `& 31`.
   - `update_model` takes the code lengths from `golomb_code_len[s]`, which `golomb_coding_slow`
     filled in for every byte value: escape length at every rank.
   - The sample is `xlatL2U[s]`, an entry that `correlate_init` never writes. The table lives in
     the static `family_5bpc`, so the entry is 0.

   Each of these three details is needed. On the 8 b = 5 streams the reference accepted, a variant
   that unfolds $s \bmod 32$ differs on 4, one that clamps the context to 31 on 1, and one that takes
   the lengths of $s \bmod 32$ on 6.
4. **Every payload bit pattern parses, except invalid escapes.** The code family and the run codes
   are complete prefix codes. The only payload conditions are therefore truncation, an over-long
   run and an invalid escape. Corruption is mostly silent: 25 % of single-bit flips give a
   different image with no error.
5. **The segment-limit mutation is now exposed.** It was the one misreading in §6.3 of these
   notes that no valid stream could catch. 7 107 over-long runs at step boundaries catch it, and
   the reference rejects each of them at the run.
6. **Amplification is large, so callers need a size limit.** A 19 492-byte stream decodes to a
   64 MiB GRAY image. The lower bound $E_{\min}$ in §7.4 is a free sanity check, but it still lets a
   39 KiB RGBA header claim nearly $2^{29}$ pixels. The SPICE client is protected by its check against
   the image descriptor; a standalone decoder needs a caller limit.

### 7.5 Plan for milestone 5 (done, see §8)

1. Hand a fresh session the spec, the corpus, the `quicref` binary and `tools/`. It must not see
   the LGPL source, `harness/` sources, or these notes.
2. It writes the MIT/Apache decoder (language to be chosen), passes the corpus (§8.1), and runs
   `quic_fuzz.py`'s comparison with its decoder in place of strict.
3. Every disagreement goes back to the spec first, as in §4 of these notes.

## 8. Milestone 5: clean-room decoder in Python

### 8.1 Result

- `cleanroom/quic/quic-py/` is a decoder written from the spec alone, in Python 3 with the standard
  library only, licensed MIT OR Apache-2.0. A separate session wrote it, working only inside
  `cleanroom/quic/` under the rules of [cleanroom/quic/README.md](cleanroom/quic/README.md). It is
  1 612 lines, tests included.
- It is the only implementation of the spec written without access to the reference source.
  `tools/quic_decode.py` was written by the spec owner after reading the LGPL source.
- The brief:
  - as naive as possible: one bit at a time, the code family recomputed from §3.2 on every use, and
    the run limit found by a literal column scan (§6.3);
  - every decision cited to the spec, to the paper [SFALIC], or to a recorded implementation choice;
  - every cited file pinned by SHA-256;
  - all §8 checks: corpus, traces, probes, and fuzz with seed 1 at 200 000 iterations.
- Provenance: `quic-py/PROVENANCE.md` opens with a Sources table of 10 pinned files. It maps all
  27 MUST, SHOULD and MAY statements and each section's definitions to file and line, and lists 22
  implementation choices with their reasons.
- Results, all with spec draft 0.5:

  | Check | Result |
  |---|---|
  | Unit tests | 21 pass |
  | Traces (spec §8.2) | 400 of 400 identical, on the first full run |
  | Corpus (spec §8.1) | 400 of 400 cases, 644 of 644 layout hashes |
  | Probes (spec §8.5) | 240 305 streams, the counts of the spec §8.5 table; 0 mismatch, 0 crash |
  | Fuzz, 200 000 iterations, seed 1 | the counts of the spec §8.5 table; 0 mismatch, 0 crash |
  | Layouts not offered (spec §6.4) | the same 17 of 25 pairs refused as by `bin/quicref`; the other 8 identical |

- Cost of the literal column scan: $O(W)$ per run code, so $O(W^2)$ for a wide row with many run
  codes. On streams with a run code every third pixel it is 4× slower than the closed form at
  $W = 4096$ and 220× slower at $W = 262144$ (2 273 s against 10.3 s). Spec draft 0.6 adds the
  closed form for $e$ to §6.3 as an informative note.
- History, 2026-12-08: the editor first asked for Rust. A Rust prototype passed every §8 check,
  then the editor switched to Python, and the prototype was withdrawn (discarded, not used
  further). Its run showed that draft 0.4 was enough to decode bit-exactly. It also produced the
  two questions below.

### 8.2 Spec questions and draft 0.5

The implementer raised two questions in
[cleanroom/quic/SPEC-QUESTIONS.md](cleanroom/quic/SPEC-QUESTIONS.md). Neither touched decoding.

- **Q1: bit positions for header-level rejections.** Draft 0.5 §7.2 fixes them:
  - `truncated` in the header: 0;
  - `size`: 96 or 128;
  - `too-large`: 96;
  - `too-short`: 160.

  `tools/quic_decode.py` had reported 96 for a bad height, and the field's own position for a
  header cut short. It now matches. With the change, the full probe set of §8.5 gives the same
  counts.
- **Q2: an `<as-type>` the stream's type does not offer.** Draft 0.5 §6.4 makes this an error in
  the request, not a rejection, and the `--decoder` contract defines exit 2 for it. The reference
  refuses the same 17 of the 25 type and layout pairs.
- **Open point.** A 5-word input with a bad magic is both `truncated` and `magic`. §7.1 leaves the
  choice of code open, and `quic_decode.py` reports `magic`.

### 8.3 Checks by the spec owner

Done on 2026-12-08, after the session reported.

- **Transcript audit.** Every tool call the session made after the Python brief was checked: 74
  shell commands, 3 file reads, 19 file writes. Every file read or written was in
  `cleanroom/quic/` or in the session's own scratch directory. `tools/` was run and hashed, never opened. quic-py imports
  only itself and the standard library. No tool output showed source from `tools/`.
- **Disclosed by the session, from the Rust phase.** One background command ran the copy of
  `tools/quic_fuzz.py` outside `cleanroom/quic/`. Its bytes are identical to
  `cleanroom/quic/tools/quic_fuzz.py`.
  The run failed at once, and its traceback showed four lines of the tool's job plumbing (`fuzz_job`,
  `verdict`, `run_ref` and a `subprocess.run` call), with no decoding logic. quic-py was written
  later, from the spec.
- **Reruns.** Unit tests: 21 pass. Traces: 400 of 400 identical. Corpus: 400 of 400 cases, 644 of
  644 layouts. Fuzz with a seed the session never used: 100 000 iterations with seed 20261208 gave 97 861 agree, 2 139 known (all K1), 0 mismatch, 0 crash, and no unexpected pair of reason codes.
- **Provenance.** The 10 hashes of the Sources table match the files. All 143 file and line
  references in `PROVENANCE.md` point at the code they cite. The decoder core reads as a
  line-by-line transcription of the spec's pseudocode, with a citation on nearly every line.
- **Spec.** Draft 0.6 records these results in §8.6 and adds the closed form of $e$ to §6.3 (both
  informative). `cleanroom/quic/spec/` stays at draft 0.5, the text quic-py was written from and
  pins.
- **Housekeeping.** Eleven worker processes left behind by an interrupted probes run of the session
  were stopped.
