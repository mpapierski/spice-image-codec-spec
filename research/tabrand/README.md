# How `tabrand_chaos` was made: methodology and programs

This folder reproduces every claim of [spice-quic-notes.md](../../spice-quic-notes.md) §1 about the
origin of the 256-entry table `tabrand_chaos` that SPICE QUIC copies from SFALIC. This is the
reference side of the project, and none of it is needed to implement a decoder: the spec needs
only the 256 six-bit values of Annex A.

## Steps

All commands run from this folder. Programs are C99 with pthreads, or Python 3 with the standard
library only.

1. **Extract the table from a pinned file.** `extract_table.py` accepts only the four pinned
   copies: SFALIC 04 `tabrand.c` (GitHub mirror and author's archive), SFALIC 03 `tabrand.c`
   (author's archive) and spice-common `quic.c`. All four hold the same 256 values.

   ```bash
   python3 -I extract_table.py <path to tabrand.c or quic.c>
   ```

2. **Measure the structure** (notes §1.3 and §1.6):

   ```bash
   python3 -I table_stats.py
   ```

3. **Compare with construction models** (notes §1.6). The two simulation scripts draw many tables
   from each model with an ideal random source. The likelihood script computes the exact
   probability of the observed cycle under a walk with upward probing, a walk with downward
   probing and a uniform walk, for every possible start, and calibrates the result on simulated
   walks.

   ```bash
   python3 -I simulate_shuffles.py 4000
   ```

   ```bash
   python3 -I simulate_walks.py 3000
   ```

   ```bash
   python3 -I walk_likelihood.py
   ```

4. **Search for the generator** (notes §1.4 and §1.7). Build each C program with
   `cc -O3 -pthread -o <name> <name>.c`, and add `-ffp-contract=off` for `whscan`, so that its
   floating-point roundings are Python's. Each one was first checked on a table planted with a
   known generator, and found it. `constants.py` runs in under a second and `walkscan` in minutes.
   Measured wall times for the long searches, on a 16-core, 32-thread Ryzen 9 3950X with two
   32-thread searches sharing it most of the time:

   - `seedscan`: 28–38 minutes per generator.
   - `walkseed`: 58–68 minutes per generator.
   - `seedextra`: 42–53 minutes each for `ran1`, `ran2` and `ran3`, and 2.5 hours for `drand48`.
   - `whscan`: 3.6 hours, alone for all but the first 25 minutes.

   On the 10-core Mac, `walkseed` took 39–47 minutes per generator with 8 threads, and `py23scan`
   3.1 hours with 10.

   | Program | Hypothesis tested | Space searched |
   |---|---|---|
   | `constants.py` | The high 24 bits come from a well-known constant ($\pi$, $e$, $\sqrt{2}$, the golden ratio, sines, roots of primes) or the logistic map. | The lists in the script |
   | `lcg_hidden` | The high 24 bits are consecutive states of an LCG modulo $2^{32}$ with any multiplier and increment, with the low byte replaced. Any stride is included. | All $2^{24}$ low-byte completions of 3 states, in index, reverse index, cycle and reverse cycle order, from 4 start positions each |
   | `seedscan` | The high 24 bits are outputs of a seeded 32-bit generator, in any order. | Every 32-bit seed of MT19937 (2002, 1999 and 1998 seedings, and Python's), and glibc `random()`; first 624 outputs |
   | `walkscan` | The walk's random bytes come from a small-state generator. | Every state of MSVC, Borland C, ANSI C, glibc TYPE_0, Delphi, Numerical Recipes, Marsaglia 69069, VB6, QBasic, minstd 16807 and 48271; low 8 bits, top 8 bits, or scaled by `RAND_MAX`; 1–4 outputs per step |
   | `walkseed` | The walk's random bytes come from a seeded generator. | Every 32-bit seed of the MT19937 seedings and glibc `random()`; first 640 outputs, any start, strides 1–4 |
   | `seedextra` | Both hypotheses above, for further seeded generators. | Every seed of `srand48()` ($2^{32}$) and of Numerical Recipes in C (2nd ed.) `ran1`, `ran2` and `ran3` ($2^{31}$); first 1024 outputs |
   | `py23scan` | Both hypotheses, for Python 2.3's `random` module seeded from the clock. | Every seed $`\lfloor 256\,t \rfloor`$ for a Unix time $t$ from 2002-12-31 to 2005-02-18 ($1.73 \times 10^{10}$ seeds); first 1248 outputs |
| `whscan` | Both hypotheses, for Wichmann–Hill (AS 183, Python's generator up to 2.2). | Every one of its $2.78 \times 10^{13}$ states |

   ```bash
   python3 -I constants.py
   ```

   ```bash
   ./lcg_hidden T.txt
   ```

   ```bash
   ./seedscan T.txt mt2002 8
   ```

   ```bash
   ./walkscan T.txt 6
   ```

   ```bash
   ./walkseed T.txt mt2002 8
   ```

   ```bash
   ./seedextra T.txt ran1 32
   ```

   ```bash
   ./py23scan T.txt 10
   ```

   ```bash
   ./whscan T.txt 32
   ```

5. **Check the generator code** (`checks/`). `ref_gens.py` implements the `seedextra` generators
   again in Python with plain modular arithmetic. `cmp.py` compares the two on several seeds.
   `libc48.c` compares the `drand48` model with the C library's `srand48`, `mrand48`, `lrand48` and
   `drand48`. `plant.py` and `plant_wh.py` write tables planted from a known seed, which
   `seedextra` and `whscan` must find. Wichmann–Hill follows Python 2.2's `random.py`: no Python 2
   was at hand to compare with. `plant_py23.py check` compares `py23scan`'s outputs with Python
   3's, which seeds from an integer as Python 2.3 does, and `py23scan T.txt selftest` compares its
   8-seed code with its one-seed code. `plant_py23.py plant` writes a planted table.
   `drand48_report.py` follows up `seedextra`'s one report and shows that it is chance; its output
   is `results/drand48_report.txt`.

   ```bash
   python3 -I checks/cmp.py checks ./seedextra T.txt
   ```

   ```bash
   cc -O2 -o libc48 checks/libc48.c && ./libc48
   ```

   ```bash
   ./py23scan T.txt dump 270000012345 > dump.txt && python3 -I checks/plant_py23.py check 270000012345 dump.txt
   ```

   ```bash
   ./py23scan T.txt selftest
   ```

   ```bash
   python3 -I checks/drand48_report.py T.txt
   ```

Results are in the notes, §1. The logs of the long searches are in [results/](results/), one per
program and generator, as `<program>_<generator>.log`. `walkscan.log` has one line per setup with
the longest chain found. The other logs list reports only, then a last line with the range
searched and the number of reports, so a log with only that line means no match. The last line of
`whscan.log` also gives how many states passed its fast filter and were checked exactly.
`smaug_queue1.log`, `smaug_queue2.log` and `mac_runs.log` record when each search started and
ended.
