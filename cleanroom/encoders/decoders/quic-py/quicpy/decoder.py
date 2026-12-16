"""Pixel coding order (spec 6.1, 6.2, 6.3), robustness (spec 7) and trace records (spec 8.2)."""

from .bits import BitReader
from .codes import decode_run, decode_symbol
from .errors import (ESCAPE, RUN_LIMIT, TOO_SHORT, TRUNCATED, OutOfInput, Rejected,
                     ResourceLimit)
from .header import POSITION_PAYLOAD, read_header
from .model import Channel, bucket_index, predict, reconstruct
from .schedule import CodingState, segment_end, step, threshold


class DecodeOptions:
    """Implementation choice IC14: the caller's options.

    - max_pixels: spec 7.4 SHOULD, a caller's limit on W x H; None means no limit.
    - early_length_check: spec 7.4 MAY, reject as `too-short` right after the header when
      32 x (n - 1) < E_min. On by default: it cheaply refuses headers that claim far more pixels
      than the input can hold.
    - trace: spec 8.2, collect trace records.
    """

    def __init__(self, max_pixels=None, early_length_check=True, trace=False):
        self.max_pixels = max_pixels
        self.early_length_check = early_length_check
        self.trace = trace


class Image:
    """A decoded image: spec 6.4, W x H pixels, each made of the samples of spec 2.2, of b bits.

    Implementation choice IC11: channels[c][y][x] is the sample of channel c (spec 8.2 numbering:
    0, 1, 2, 3 for R, G, B, A, and 0 for Y) at (x, y).
    """

    def __init__(self, type_name, width, height, b, channels):
        self.type_name = type_name
        self.width = width
        self.height = height
        self.b = b
        self.channels = channels


class Outcome:
    """Implementation choice IC16: the result of decoding together with the trace records
    collected so far, which are kept for a rejected stream too (spec 8.2 is a debugging aid).

    Exactly one of image and error is set. Spec 7.2 MUST NOT: no image is presented for a rejected
    stream.
    """

    def __init__(self, image, error, trace):
        self.image = image
        self.error = error
        self.trace = trace


def decode_stream(data, options=None):
    """Decode the bytes of a QUIC stream. Returns an Outcome; never raises Rejected or
    ResourceLimit."""
    if options is None:
        options = DecodeOptions()
    decoder = _Decoder(data, options)
    try:
        image = decoder.run()
    except (Rejected, ResourceLimit) as error:
        # Spec 7.2 MUST: report a rejected stream as an error; MUST NOT present its image.
        return Outcome(None, error, decoder.trace)
    return Outcome(image, None, decoder.trace)


def decode(data, options=None):
    """Implementation choice IC14: the simplest entry point. Returns the Image, or raises Rejected
    (spec 7.2) or ResourceLimit (spec 7.4)."""
    outcome = decode_stream(data, options)
    if outcome.error is not None:
        raise outcome.error
    return outcome.image


class _Decoder:
    """Implementation choice IC14: the decoder's state other than the image: the bit reader, the
    options and the trace records."""

    def __init__(self, data, options):
        self.reader = BitReader(data)
        self.options = options
        self.trace = []

    def emit(self, line):
        """Spec 8.2: keep one trace record, when tracing."""
        if self.options.trace:
            self.trace.append(line)

    def run(self):
        reader = self.reader
        # Spec 2.1, spec 2.3: the header.
        header = read_header(reader)
        width = header.width
        height = header.height
        b = header.b

        # Spec 7.4 SHOULD: check the caller's limit right after the header, before allocating
        # the output. A stream over the limit is refused; that does not make it invalid.
        if self.options.max_pixels is not None:
            if width * height > self.options.max_pixels:
                raise ResourceLimit(width * height, self.options.max_pixels)

        # Spec 7.4 MAY: E_min = 160 + C x (W + (H - 1) x min(W, 3)), with C the number of coded
        # channels; reject right after the header if 32 x (n - 1) < E_min. Spec 7.2: position 160.
        if self.options.early_length_check:
            e_min = 160 + header.channel_count * (width + (height - 1) * min(width, 3))
            if 32 * (reader.word_count() - 1) < e_min:
                raise Rejected(TOO_SHORT, POSITION_PAYLOAD)

        # Spec 4: one model per coded channel (spec 2.2).
        channels = []
        c = 0
        while c < header.channel_count:
            channels.append(Channel(width, b))
            c = c + 1

        # Spec 5.1: the coding states, in coding order, with their trace names (spec 8.2).
        if header.type_name == "gray":
            # Spec 5.1: GRAY has the state Y; spec 8.2 names it `c0`.
            states = [CodingState("c0", [0])]
        elif header.type_name == "rgba":
            # Spec 5.1: RGBA has the state RGB, holding R, G, B; then A (`c3`, spec 8.2).
            states = [CodingState("rgb", [0, 1, 2]), CodingState("c3", [3])]
        else:
            # Spec 5.1: RGB16, RGB24, RGB32 have the state RGB, holding R, G, B in that order.
            states = [CodingState("rgb", [0, 1, 2])]

        # Spec 6.1: for y in 0 ... H-1:
        y = 0
        while y < height:
            # Implementation choice IC11: append row y of every channel now, so that memory follows
            # the rows actually reached rather than the size the header claims (spec 7.4).
            for channel in channels:
                channel.rows.append([0] * width)
            # Spec 6.1: for each coding state, in the order of spec 5.1:
            for state in states:
                # Spec 6.1: for each channel of the state: set R[-1] as in spec 4.3.
                for index in state.channel_indices:
                    channel = channels[index]
                    if y == 0:
                        # Spec 4.3 item 1: before row 0 is decoded, R[-1] <- 0.
                        channel.set_residual(-1, 0)
                    else:
                        # Spec 4.3 item 2: before row y >= 1 is decoded, R[-1] <- R[0].
                        channel.set_residual(-1, channel.residual(0))
                # Spec 6.1: decode_row(state, y).
                self.decode_row(state, channels, y, width, b)
            y = y + 1

        # Spec 2.4 and spec 8.2: E, the bit position just after the last unit: `E <p>`.
        self.emit("E " + str(reader.position))
        return Image(header.type_name, width, height, b, [channel.rows for channel in channels])

    def decode_row(self, state, channels, y, width, b):
        """Spec 6.2, decode_row(state, y), transcribed."""
        reader = self.reader
        # Spec 6.2: x <- 0
        x = 0
        # Spec 6.2: run_read_at <- none
        run_read_at = None
        # Spec 6.2: while x < W:
        while x < width:
            # Spec 6.2: if run_test(state, x, y) and run_read_at != x:   (spec 6.3)
            if run_test(state, channels, x, y) and run_read_at != x:
                # Spec 6.2: run_read_at <- x
                run_read_at = x
                # Spec 6.3: the run limit is e - x.
                limit = segment_end(x, y, width) - x
                # Spec 7.2: the position of a run code is its first bit. Spec 8.2: r is the run
                # index before decoding.
                start = reader.position
                run_index_before = state.run_index
                # Spec 6.2: n <- decode_run(state, limit = e - x)   (spec 3.5)
                try:
                    n = decode_run(reader, state, limit)
                except OutOfInput:
                    # Spec 2.5 MUST and spec 7.1: `truncated`, at the run code's first bit.
                    raise Rejected(TRUNCATED, start)
                if n is None:
                    # Spec 3.5 MUST and spec 7.1: `run-limit`, at the run code's first bit.
                    raise Rejected(RUN_LIMIT, start)
                # Spec 8.2: `R <p> <state> <r> <n> <length>`.
                self.emit("R " + str(start) + " " + state.trace_name + " "
                          + str(run_index_before) + " " + str(n) + " "
                          + str(reader.position - start))
                # Spec 6.2: for each channel c of the state:
                #   sample_c(x ... x+n-1, y) <- sample_c(x-1, y)
                # Spec 6.3: run pixels leave the residual rows and the schedule unchanged.
                for index in state.channel_indices:
                    row = channels[index].rows[y]
                    i = 0
                    while i < n:
                        row[x + i] = row[x - 1]
                        i = i + 1
                # Spec 6.2: x <- x + n
                x = x + n
            else:
                # Implementation choice IC15: (channel, v, s) of each channel of this pixel, kept
                # for the update of spec 5.3, which follows all channels of the pixel.
                pending = []
                # Spec 6.2: for each channel c of the state, in order:
                for index in state.channel_indices:
                    channel = channels[index]
                    # Spec 6.2 and spec 4.3: v <- R_c[x-1], the context.
                    v = channel.residual(x - 1)
                    # Spec 4.5: the rank is the current rank of bucket(v) (spec 4.4).
                    k = channel.buckets[bucket_index(v, b)].rank
                    # Spec 7.2: the position of a codeword is its first bit.
                    start = reader.position
                    # Spec 6.2: s <- decode_symbol(b, rank of bucket_c(v))   (spec 3.3)
                    try:
                        s = decode_symbol(reader, b, k)
                    except OutOfInput:
                        # Spec 2.5 MUST and spec 7.1: `truncated`, at the codeword's first bit.
                        raise Rejected(TRUNCATED, start)
                    if s is None:
                        # Spec 3.3 MUST and spec 7.1: `escape`, at the codeword's first bit.
                        raise Rejected(ESCAPE, start)
                    # Spec 8.2: `G <p> <b> <k> <s> <length>`.
                    self.emit("G " + str(start) + " " + str(b) + " " + str(k) + " " + str(s)
                              + " " + str(reader.position - start))
                    # Spec 6.2 and spec 4.3 item 3: R_c[x] <- s
                    channel.set_residual(x, s)
                    # Spec 4.2: A is the sample at (x - 1, y), B the sample at (x, y - 1).
                    left = None
                    if x >= 1:
                        left = channel.rows[y][x - 1]
                    above = None
                    if y >= 1:
                        above = channel.rows[y - 1][x]
                    # Spec 6.2 and spec 4.1: sample_c(x, y) <- (unfold(s) + pi_c) mod 2^b
                    channel.rows[y][x] = reconstruct(s, predict(x, y, left, above), b)
                    pending.append((index, v, s))
                # Spec 6.2: apply the schedule of spec 5.3, with t the pixel's step; spec 5.2: the
                # pixel number is n = y x W + x, and run pixels count towards it.
                t = step(y * width + x)
                if state.schedule(t):
                    # Spec 5.3: for each channel of the state, in order: update(bucket(v), s, T),
                    # with T the threshold of step t (spec 5.2).
                    for index, v, s in pending:
                        bucket = channels[index].buckets[bucket_index(v, b)]
                        bucket.update(s, threshold(t), b)
                        # Spec 8.2: `U <p> <state> <c> <v> <s> <k> <C0,...>`, p the position after
                        # the pixel's last codeword; k and the counters after the update.
                        if self.options.trace:
                            counters = ",".join(str(value) for value in bucket.counters)
                            self.emit("U " + str(reader.position) + " " + state.trace_name + " "
                                      + str(index) + " " + str(v) + " " + str(s) + " "
                                      + str(bucket.rank) + " " + counters)
                # Spec 6.2: x <- x + 1
                x = x + 1


def run_test(state, channels, x, y):
    """Spec 6.3: the run test at (x, y) for a state. "Equals" compares every channel of the state
    and no others."""
    # Spec 6.3 condition 1: y >= 1.
    if y < 1:
        return False
    # Spec 6.3 condition 2: x >= 3.
    if x < 3:
        return False
    for index in state.channel_indices:
        rows = channels[index].rows
        # Spec 6.3 condition 3: pixel (x - 1, y - 1) equals pixel (x, y - 1).
        if rows[y - 1][x - 1] != rows[y - 1][x]:
            return False
        # Spec 6.3 condition 4: pixel (x - 1, y) equals pixel (x - 2, y).
        if rows[y][x - 1] != rows[y][x - 2]:
            return False
    return True
