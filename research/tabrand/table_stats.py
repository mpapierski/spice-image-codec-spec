"""Structure of the table: every statistic quoted in spice-quic-notes.md §1.3 and §1.6.

Usage: python3 -I table_stats.py [T.txt]   (T.txt from extract_table.py)

lo[i] = T[i] & 0xFF is read as a map i -> lo[i] ("next pointer", as SFALIC 03's tabrand3() uses it).
Expected values are for a uniformly random permutation, or for a uniformly random single cycle where
that differs; simulate_shuffles.py and simulate_walks.py give the distributions under other models.
"""
import bisect
import math
import sys
from collections import Counter

T = [int(x) for x in open(sys.argv[1] if len(sys.argv) > 1 else "T.txt")]
n = 256
lo = [t & 0xFF for t in T]
hi = [t >> 8 for t in T]

print("low byte is a permutation of 0..255:", sorted(lo) == list(range(n)))
x, length = 0, 0
while True:
    x = lo[x]
    length += 1
    if x == 0:
        break
print("cycle length from 0:", length, "(a single cycle)" if length == n else "")
print("fixed points:", sum(lo[i] == i for i in range(n)))

m = (n - 1) / 2
corr = sum((i - m) * (lo[i] - m) for i in range(n)) / sum((i - m) ** 2 for i in range(n))
print(f"correlation of i and lo[i]: {corr:.4f}  (uniform: 0 +- {1 / math.sqrt(n - 1):.4f}, z = {corr * math.sqrt(n - 1):.2f})")

inv = sum(1 for i in range(n) for j in range(i + 1, n) if lo[i] > lo[j])
mu, sd = n * (n - 1) / 4, math.sqrt(n * (n - 1) * (2 * n + 5) / 72)
print(f"inversions: {inv}  (uniform: {mu:.0f} +- {sd:.0f}, z = {(inv - mu) / sd:.2f})")

buckets = Counter(min(abs(lo[i] - i) // 32, 7) for i in range(n))
expected = []
for k in range(8):
    # pairs (i, v) with |v - i| in bucket k, divided by n: expected count for a uniform permutation
    lo_d, hi_d = 32 * k, (32 * (k + 1) - 1 if k < 7 else n - 1)
    pairs = sum(1 for i in range(n) for v in range(n) if lo_d <= abs(v - i) <= hi_d)
    expected.append(pairs / n)
print("|lo[i] - i| in buckets of 32:", [buckets[k] for k in range(8)])
print("  uniform expectation:       ", [round(e, 1) for e in expected])

steps = Counter(lo[i] - i for i in range(n))
print("count of lo[i] - i = d, d = -6..6:", {d: steps[d] for d in range(-6, 7)})
print("  d in 1..3:", sum(steps[d] for d in (1, 2, 3)), " d in -3..-1:", sum(steps[d] for d in (-1, -2, -3)),
      " (uniform: about 3 each)")
print("lo[i] > i:", sum(lo[i] > i for i in range(n)), "(uniform single cycle: 127.5)")


def lis(seq):
    tails = []
    for v in seq:
        k = bisect.bisect_left(tails, v)
        tails[k:k + 1] = [v]
    return len(tails)


print("longest increasing / decreasing subsequence:", lis(lo), lis([-v for v in lo]))

print("high 24 bits, ones per bit 31..8:", [sum((t >> b) & 1 for t in T) for b in range(31, 7, -1)])
nib = Counter(t >> 28 for t in T)
print("top nibble chi-square (15 df):", round(sum((nib[k] - 16) ** 2 / 16 for k in range(16)), 1))
print("words below 2^31:", sum(t < 2 ** 31 for t in T))
