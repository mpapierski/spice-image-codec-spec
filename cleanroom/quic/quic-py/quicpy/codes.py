"""Entropy coding: the code family (spec 3.2), symbol decoding (spec 3.3) and run codes (spec 3.5).

The code family is the limited-codeword-length Golomb-Rice family of paper 2.3 [SFALIC], with the
unary parts inverted as spec 3.4 describes; the spec is followed where the two differ.
Implementation choice IC1 (naive): P_k, N_k and S_k are recomputed from their formulas on every
use; nothing is tabulated.
"""

from .arith import ceil_log2, pow2, shr

# Spec 3.2: L = 26, the codeword length limit (paper 2.3 [SFALIC] calls it l_max).
L = 26


def prefix_length(b, k):
    """Spec 3.2: P_k = min(L - b, 2^(b-k) - 1), the escape prefix length."""
    return min(L - b, pow2(b - k) - 1)


def plain_count(b, k):
    """Spec 3.2: N_k = P_k x 2^k, the number of symbols coded with plain codewords. (Spec 3.4: the
    paper's threshold pi_k of paper 2.3 [SFALIC].)"""
    return prefix_length(b, k) * pow2(k)


def suffix_length(b, k):
    """Spec 3.2: S_k = ceil(log2(2^b - N_k)), the escape suffix length."""
    return ceil_log2(pow2(b) - plain_count(b, k))


def codeword_length(s, b, k):
    """Spec 3.2: the length of the codeword for symbol s at rank k."""
    # Spec 3.2: plain codeword when s < N_k: length (s >> k) + 1 + k.
    if s < plain_count(b, k):
        return shr(s, k) + 1 + k
    # Spec 3.2: escape codeword when s >= N_k: length P_k + S_k.
    return prefix_length(b, k) + suffix_length(b, k)


def decode_symbol(reader, b, k):
    """Spec 3.3, decode_symbol(b, k), transcribed line by line.

    Returns s, or None for an escape value of 2^b or more (spec 7.1 code `escape`); the caller
    attaches the codeword's first bit as the position (spec 7.2). Raises errors.OutOfInput when the
    codeword reaches into the last word of the input (spec 2.5).
    """
    # Spec 3.3: z <- 0
    z = 0
    # Spec 3.3: while z < P_k and peek(1) = 0: read(1); z <- z + 1
    while z < prefix_length(b, k) and reader.peek_bit() == 0:
        reader.read(1)
        z = z + 1
    # Spec 3.3: if z < P_k:
    if z < prefix_length(b, k):
        # Spec 3.3: read(1), the terminating one bit.
        reader.read(1)
        # Spec 3.3: return z x 2^k + read(k)
        return z * pow2(k) + reader.read(k)
    # Spec 3.3: s <- N_k + read(S_k)
    s = plain_count(b, k) + reader.read(suffix_length(b, k))
    # Spec 3.3 MUST: if s >= 2^b the stream is invalid (spec 7.1 code `escape`).
    if s >= pow2(b):
        return None
    # Spec 3.3: return s
    return s


# Spec 3.5: the table J, J[0] first, copied verbatim. It is the table of the same name in JPEG-LS
# [JPEG-LS] (spec 3.5).
J = [0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3,
     4, 4, 5, 5, 6, 6, 7, 7, 8, 9, 10, 11, 12, 13, 14, 15]


def decode_run(reader, state, limit):
    """Spec 3.5, decode_run(state, limit), transcribed line by line, with the early stop.

    r is the run index of the given state (spec 3.5, spec 5.1). Returns n, or None when n exceeds
    limit (spec 7.1 code `run-limit`); the caller attaches the run code's first bit as the position
    (spec 7.2). Raises errors.OutOfInput (spec 2.5).
    """
    # Spec 3.5: n <- 0
    n = 0
    # Spec 3.5: while read(1) = 1:
    while reader.read(1) == 1:
        # Spec 3.5: n <- n + 2^J[r]
        n = n + pow2(J[state.run_index])
        # Spec 3.5: if r < 31: r <- r + 1
        if state.run_index < 31:
            state.run_index = state.run_index + 1
        # Spec 3.5 SHOULD: stop reading one bits as soon as n exceeds limit. The remainder below
        # only adds to n, so the exact length then exceeds limit too, and spec 3.5 MUST rejects.
        if n > limit:
            return None
    # Spec 3.5: if J[r] > 0: n <- n + read(J[r])
    if J[state.run_index] > 0:
        n = n + reader.read(J[state.run_index])
    # Spec 3.5: if r > 0: r <- r - 1
    if state.run_index > 0:
        state.run_index = state.run_index - 1
    # Spec 3.5 MUST: if n > limit the stream is invalid, with n the exact length. Python integers
    # do not wrap, so the length never wraps around (spec 3.5 MUST NOT, spec 7.3 K2).
    if n > limit:
        return None
    # Spec 3.5: return n
    return n

