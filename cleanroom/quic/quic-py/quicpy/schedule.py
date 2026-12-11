"""Coding states (spec 5.1), steps and segments (spec 5.2), the skip counter and updates (spec 5.3),
and the skip constants K of Annex A.

Origin: the reduced model update frequency method of paper 2.5 [SFALIC], with a fixed
pseudo-random sequence and a rate that falls as coding proceeds.
"""

from .arith import mask

# Spec Annex A (normative): the skip constants K[0...255], copied verbatim, row by row. The test
# test_annex_a checks the SHA-256 that Annex A gives for these values as bytes.
K = [
    2, 23, 19, 21, 7, 18, 40, 14, 12, 32, 47, 44, 36, 6, 18, 11,
    4, 19, 42, 29, 16, 63, 57, 51, 16, 3, 5, 14, 15, 30, 20, 9,
    36, 45, 3, 57, 61, 0, 8, 5, 41, 14, 43, 27, 43, 59, 31, 35,
    39, 60, 42, 38, 13, 54, 62, 1, 26, 3, 11, 61, 52, 34, 7, 48,
    4, 59, 22, 12, 22, 8, 50, 4, 10, 6, 44, 8, 11, 46, 31, 51,
    53, 17, 1, 43, 46, 60, 36, 54, 10, 27, 39, 44, 22, 41, 23, 2,
    44, 0, 40, 53, 40, 48, 16, 43, 32, 28, 33, 12, 20, 2, 56, 62,
    55, 58, 18, 20, 13, 55, 38, 29, 57, 19, 49, 33, 47, 63, 59, 0,
    35, 61, 19, 25, 46, 38, 60, 4, 35, 1, 26, 40, 28, 10, 5, 14,
    25, 18, 48, 49, 20, 59, 62, 34, 46, 7, 33, 52, 34, 58, 9, 29,
    8, 55, 62, 60, 37, 36, 37, 50, 6, 3, 10, 28, 48, 24, 26, 61,
    57, 30, 11, 54, 2, 6, 50, 47, 7, 17, 35, 53, 32, 12, 23, 17,
    5, 21, 49, 55, 51, 45, 52, 27, 39, 25, 39, 63, 22, 24, 42, 52,
    56, 38, 41, 41, 56, 32, 13, 24, 26, 51, 27, 56, 58, 37, 24, 42,
    15, 28, 17, 30, 31, 15, 16, 23, 25, 54, 33, 34, 1, 29, 31, 50,
    53, 21, 49, 15, 47, 9, 0, 58, 37, 45, 30, 13, 9, 45, 63, 21,
]

# Spec 5.2: the halving threshold T of each step t = 0 ... 6, copied verbatim.
THRESHOLDS = [110, 550, 900, 800, 550, 400, 350]


def step(pixel_number):
    """Spec 5.2: the step t = min(floor(n / 2048), 6) of the state's pixel number n."""
    return min(pixel_number // 2048, 6)


def skip_mask(t):
    """Spec 5.2: the skip mask 2^t - 1 of step t."""
    return mask(t)


def threshold(t):
    """Spec 5.2: the halving threshold T of step t."""
    return THRESHOLDS[t]


def segment_end(x, y, width):
    """Spec 6.3: e, the column just after the end of the segment that contains x in row y, where
    "$e$ is the smaller of $W$ and the first column after $x$ at which the step changes". A segment
    is a maximal sequence of pixels in one row that share a step (spec 5.2).

    Found literally, as requested: the columns after x are visited one at a time, the step of each
    recomputed from its pixel number n = y x W + column (spec 5.2), until the step differs from
    the step at x or the row ends. This costs O(W) per run code.
    """
    # Spec 5.2: the step of pixel (x, y).
    step_at_x = step(y * width + x)
    # Spec 6.3: "the first column after $x$".
    column = x + 1
    # Spec 6.3: "$e$ is the smaller of $W$ and the first column after $x$ at which the step
    # changes".
    while column < width and step(y * width + column) == step_at_x:
        column = column + 1
    return column


class CodingState:
    """Spec 5.1: a group of channels coded together, sharing one update schedule and one run index.

    Spec 5.1: each state holds the run index r (spec 3.5), the skip index j (the position of the
    next draw in Annex A) and the skip counter w, each set to 0 at the start of every image.
    """

    def __init__(self, trace_name, channel_indices):
        # Spec 8.2: the state's name in trace records (`rgb`, `c0` or `c3`).
        self.trace_name = trace_name
        # Spec 5.1: the channels of the state, in coding order.
        self.channel_indices = channel_indices
        # Spec 5.1 and spec 3.5: r <- 0 at the start of every image.
        self.run_index = 0
        # Spec 5.1: j <- 0.
        self.skip_index = 0
        # Spec 5.1: w <- 0.
        self.skip_counter = 0

    def schedule(self, t):
        """Spec 5.3, after a pixel coded by symbols, with t the pixel's step. Returns True when the
        channels of the state must update their buckets (spec 4.5).

        (Paper 2.5 [SFALIC], Figure 2: update when delay = 0 and draw a new delay; otherwise
        decrement delay.)
        """
        # Spec 5.3: if w = 0:
        if self.skip_counter == 0:
            # Spec 5.3: w <- K[j] & (2^t - 1), written as a remainder (IC1).
            self.skip_counter = K[self.skip_index] % (skip_mask(t) + 1)
            # Spec 5.3: j <- (j + 1) mod 256
            self.skip_index = (self.skip_index + 1) % 256
            # Spec 5.3: for each channel of the state, in order: update(...) (done by the caller).
            return True
        # Spec 5.3: else: w <- w - 1
        self.skip_counter = self.skip_counter - 1
        return False
