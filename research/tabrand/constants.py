"""Are the table's high 24 bits taken from a well-known constant or a chaotic map? (notes §1.7)

Usage: python3 -I constants.py [T.txt]   (T.txt from extract_table.py)

Each candidate source gives a list of 32-bit words. A word is a hit if its top 24 bits (word >> 8) or its
low 24 bits (word & 0xFFFFFF) equal the top 24 bits of some table entry. A word matches by chance with
probability 256 / 2^24, so a list of N words expects N / 65536 chance hits in each column. A real source
would give a run of up to 256 hits.
"""
import math
import sys
from decimal import Decimal, getcontext

T = [int(x) for x in open(sys.argv[1] if len(sys.argv) > 1 else "T.txt")]
HIGH = {t >> 8 for t in T}


def hits(words):
    return sum((w >> 8) in HIGH for w in words), sum((w & 0xFFFFFF) in HIGH for w in words)


def primes(limit):
    sieve = [True] * (limit + 1)
    sieve[0] = sieve[1] = False
    for i in range(2, int(limit ** 0.5) + 1):
        if sieve[i]:
            sieve[i * i :: i] = [False] * len(sieve[i * i :: i])
    return [i for i in range(limit + 1) if sieve[i]]


def arctan_inv(x, prec):
    getcontext().prec = prec
    x = Decimal(x)
    total, term, n, sign = Decimal(0), 1 / x, 1, 1
    while term / n > Decimal(10) ** (-prec):
        total += sign * term / n
        term /= x * x
        n += 2
        sign = -sign
    return total


def fraction_words(x, count):
    """The first `count` 32-bit words of the fractional part of x."""
    f, out = x % 1, []
    for _ in range(count):
        f *= 2 ** 32
        w = int(f)
        out.append(w)
        f -= w
    return out


P = primes(40000)
sources = {
    "abs(sin(i)) * 2^32, i = 0..4095": [int(abs(math.sin(i)) * 2 ** 32) & 0xFFFFFFFF for i in range(4096)],
    "frac(sin(i)) * 2^32, i = 0..4095": [int((math.sin(i) % 1) * 2 ** 32) & 0xFFFFFFFF for i in range(4096)],
    "abs(cos(i)) * 2^32, i = 0..4095": [int(abs(math.cos(i)) * 2 ** 32) & 0xFFFFFFFF for i in range(4096)],
    "frac(sqrt(i)) * 2^32, i = 1..8191": [int((math.sqrt(i) % 1) * 2 ** 32) for i in range(1, 8192)],
    "frac(cbrt(p)) * 2^32, primes p < 40000": [int(((p ** (1 / 3)) % 1) * 2 ** 32) for p in P],
}
getcontext().prec = 50
sources["frac(sqrt(p)) * 2^32, primes p < 40000"] = [int((Decimal(p).sqrt() % 1) * 2 ** 32) for p in P]
PREC = 6000  # decimal digits; 600 words need about 5800
pi = 4 * (4 * arctan_inv(5, PREC) - arctan_inv(239, PREC))
getcontext().prec = PREC
sources["pi, first 600 fraction words"] = fraction_words(pi, 600)
sources["e, first 600 fraction words"] = fraction_words(Decimal(1).exp(), 600)
sources["sqrt(2), first 600 fraction words"] = fraction_words(Decimal(2).sqrt(), 600)
sources["golden ratio, first 600 fraction words"] = fraction_words((1 + Decimal(5).sqrt()) / 2, 600)

print(f"{'source':42s} {'words':>6s} {'top-24 hits':>12s} {'low-24 hits':>12s} {'chance each':>12s}")
for name, words in sources.items():
    a, b = hits(words)
    print(f"{name:42s} {len(words):6d} {a:12d} {b:12d} {len(words) / 65536:12.2f}")

STARTS = [0.1, 0.2, 0.3, 0.4, 0.5, 0.123, 0.1234, 0.12345, 0.7, 0.9, 0.31415926, math.pi - 3, math.e - 2,
          1 / 3, 0.333, 0.01, 0.001, 0.6, 0.8, 0.25, 0.75, 0.11, 0.13, 0.17, 0.19, 0.23, 0.29]
RATES = [4.0, 3.99, 3.999, 3.9999, 3.9, 3.95, 3.97, 3.98, 3.7, 3.8]
best, total = (0, (None, None)), 0
for x0 in STARTS:
    for r in RATES:
        x, words = x0, []
        for _ in range(4096):
            x = r * x * (1 - x)
            words.append(int(x * 2 ** 32) & 0xFFFFFFFF)
        a, b = hits(words)
        total += a + b
        if a + b > best[0]:
            best = (a + b, (x0, r))
runs = len(STARTS) * len(RATES)
print(f"logistic map x <- r x (1 - x): {runs} runs of 4096 words; {total} hits in all "
      f"(chance {runs * 2 * 4096 / 65536:.1f}); most in one run: {best[0]} at x0, r = {best[1]}")
