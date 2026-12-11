"""Follow-up of seedextra's one report: drand48 seed 4264676196, mode m.H (X >> 24), 5 hits.
A seed that made the table's high 24 bits gives 256 hits among its first 1024 outputs, at a fixed
stride and in table order. This prints where the hits are, which table entries they match, how many
there are over a long stretch, and how many reports chance alone predicts for the whole search.
Usage: drand48_report.py T.txt"""
import math, sys
T = [int(v) for v in open(sys.argv[1])]
hi = {t >> 8: i for i, t in enumerate(T)}
seed, n_out = 4264676196, 200000
x = (seed << 16) | 0x330E
hits = []
for n in range(n_out):
    x = (0x5DEECE66D * x + 0xB) % 2**48
    if (x >> 24) in hi:
        hits.append((n, hi[x >> 24]))
print("hits (output, table index):", hits)
print(f"hits in the first {n_out} outputs: {len(hits)}, chance level {n_out * 256 / 2**24:.1f}")
lam = 1024 * 256 / 2**24                    # expected hits per seed and mode among 1024 outputs
p = 1 - sum(math.exp(-lam) * lam**k / math.factorial(k) for k in range(5))
print(f"P(>= 5 hits) per seed and mode: {p:.3g}; expected reports over 2^32 seeds and 3 modes: {p * 2**32 * 3:.3f}")
