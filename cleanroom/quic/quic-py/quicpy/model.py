"""The model: residuals and symbols (spec 4.1), prediction (spec 4.2), contexts and the residual
row (spec 4.3), buckets (spec 4.4), and rank selection and update (spec 4.5).

Origins: the residual mapping and the predictor (A + B) / 2 are those of paper 2.2 [SFALIC]; the
counters per rank, the context buckets and ties going to the highest rank are those of paper 2.4
[SFALIC]. The spec is followed where the two differ.
"""

from .arith import floor_log2, pow2, shr
from .codes import codeword_length


def unfold(s, b):
    """Spec 4.1: unfold(s) = s >> 1 if s is even, M - (s >> 1) if s is odd, with M = 2^b - 1.

    (Paper 2.2 [SFALIC] gives the same reordering, "first, last, second, last but one".)
    """
    # Spec 4.1: M = 2^b - 1.
    big_m = pow2(b) - 1
    # Spec 4.1: s even.
    if s % 2 == 0:
        return shr(s, 1)
    # Spec 4.1: s odd.
    return big_m - shr(s, 1)


def reconstruct(s, prediction, b):
    """Spec 4.1: x = (unfold(s) + pi) mod 2^b. (Paper 2.2 [SFALIC]: X = (Rm + Pred(X)) mod 2^N.)"""
    return (unfold(s, b) + prediction) % pow2(b)


def predict(x, y, left, above):
    """Spec 4.2: the prediction pi of pixel (x, y), from A = left, the sample at (x - 1, y), and
    B = above, the sample at (x, y - 1). (Paper 2.2 [SFALIC]: Pred7, (A + B) / 2.)"""
    # Spec 4.2: pixel (0, 0): 0.
    if x == 0 and y == 0:
        return 0
    # Spec 4.2: (x, 0) with x >= 1: A.
    if y == 0:
        return left
    # Spec 4.2: (0, y) with y >= 1: B.
    if x == 0:
        return above
    # Spec 4.2: all others: (A + B) >> 1.
    return shr(left + above, 1)


def bucket_index(v, b):
    """Spec 4.4: bucket(v) = min(floor(log2(v + 1)), b - 1). (Paper 2.4 [SFALIC]: buckets grow
    exponentially, starting with a bucket holding a single context.)"""
    return min(floor_log2(v + 1), b - 1)


class Bucket:
    """Spec 4.4: b cost counters C[0], ..., C[b - 1] and a current rank. (Paper 2.4 [SFALIC]: one
    counter per code rank.)"""

    def __init__(self, b):
        # Spec 4.4: at the start of every image, every counter is 0 and every rank is b - 1.
        # Implementation choice IC12: counters are Python integers in a plain list.
        self.counters = [0] * b
        self.rank = b - 1

    def update(self, s, threshold, b):
        """Spec 4.5, update(bucket, s, T), transcribed line by line."""
        # Spec 4.5: for k in 0 ... b-1: C[k] <- C[k] + length(s, k)   (length from spec 3.2)
        k = 0
        while k < b:
            self.counters[k] = self.counters[k] + codeword_length(s, b, k)
            k = k + 1
        # Spec 4.5: m <- the smallest of C[0 ... b-1]
        m = self.counters[0]
        k = 1
        while k < b:
            if self.counters[k] < m:
                m = self.counters[k]
            k = k + 1
        # Spec 4.5: rank <- the largest k with C[k] = m. Ties go to the largest rank, chosen
        # before halving and kept. (Paper 2.4 [SFALIC] also gives ties to the highest rank.)
        k = 0
        while k < b:
            if self.counters[k] == m:
                self.rank = k
            k = k + 1
        # Spec 4.5: if m > T (strictly greater): for k in 0 ... b-1: C[k] <- C[k] >> 1
        if m > threshold:
            k = 0
            while k < b:
                self.counters[k] = shr(self.counters[k], 1)
                k = k + 1


class Channel:
    """The per-channel model of spec 4: residual row (spec 4.3), buckets (spec 4.4) and decoded
    samples (spec 6.4). Spec 4: channels never share predictions, residual rows or buckets."""

    def __init__(self, width, b):
        # Spec 4.3: a residual row with entries R[-1], R[0], ..., R[W - 1].
        # Implementation choice IC13: R[x] is stored at list index x + 1, so R[-1] is element 0.
        # Every entry starts at 0; spec 4.3 (informative) notes that every entry is written in row 0
        # before it is first read, apart from R[-1], which spec 4.3 items 1 and 2 set.
        self.residual_row = [0] * (width + 1)
        # Spec 4.4: b buckets, each with its own counters and rank; spec 4.4: every channel has its
        # own buckets, including R, G and B, even though they share a coding state.
        self.buckets = []
        i = 0
        while i < b:
            self.buckets.append(Bucket(b))
            i = i + 1
        # Implementation choice IC11: the decoded samples, one list per row, each row a list of
        # W integers. Rows are appended as decoding reaches them.
        self.rows = []

    def residual(self, x):
        """Spec 4.3: R[x], for x from -1 to W - 1 (IC13: stored at index x + 1)."""
        return self.residual_row[x + 1]

    def set_residual(self, x, s):
        """Spec 4.3: R[x] <- s (IC13: stored at index x + 1)."""
        self.residual_row[x + 1] = s
