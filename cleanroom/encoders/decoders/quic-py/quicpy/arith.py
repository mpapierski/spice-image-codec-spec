"""Notation of spec 1.1, computed naively.

Implementation choice IC1 (naive): no shift operators, no bit tricks and no tables. 2^n is built by
repeated doubling, and both logarithms are found by counting.
"""


def pow2(n):
    """Spec 1.1: 2^n, by repeated doubling (IC1)."""
    result = 1
    count = 0
    while count < n:
        result = result + result
        count = count + 1
    return result


def mask(n):
    """Spec 1.1: mask(n) = 2^n - 1."""
    return pow2(n) - 1


def shr(a, n):
    """Spec 1.1: a >> n is floor(a / 2^n)."""
    return a // pow2(n)


def ceil_log2(x):
    """Spec 1.1: ceil(log2 x) for x >= 1, with ceil(log2 1) = 0. Counted up: the smallest c with
    2^c >= x (IC1)."""
    c = 0
    while pow2(c) < x:
        c = c + 1
    return c


def floor_log2(x):
    """floor(log2 x) for x >= 1, used by bucket() of spec 4.4. Counted up: the largest f with
    2^f <= x (IC1)."""
    f = 0
    while pow2(f + 1) <= x:
        f = f + 1
    return f
