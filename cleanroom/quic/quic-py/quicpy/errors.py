"""Errors: rejected streams (spec 7.1, 7.2), resource limits (spec 7.4) and refused requests
(spec 6.4).

Implementation choice IC7: three exception classes. Rejected means the stream is invalid (spec
7.1). ResourceLimit and RequestError mean the request was refused; spec 7.4 and spec 6.4 say
neither makes the stream invalid. OutOfInput is internal to the decoder.
"""

# Spec 7.1: the recommended reason codes, plus `too-short` of spec 7.4.
TRUNCATED = "truncated"
MAGIC = "magic"
VERSION = "version"
SIZE = "size"
TOO_LARGE = "too-large"
TYPE = "type"
ESCAPE = "escape"
RUN_LIMIT = "run-limit"
TOO_SHORT = "too-short"  # Spec 7.4 MAY: the early length check; spec 7.2 gives its position.


class Rejected(Exception):
    """Spec 7.2 MUST: a rejected stream is reported as an error.

    Spec 7.2 SHOULD: it carries the reason code (spec 7.1) and the bit position of the header
    field or unit at fault (the first bit of a codeword or run code; the spec 7.2 table for
    conditions found in the header).
    """

    def __init__(self, code, position):
        super().__init__(code, position)
        self.code = code
        self.position = position

    def __str__(self):
        # Implementation choice IC8: the text form is the `reject <code> <bit-position>` line of
        # the command-line contract (spec 8.5, cleanroom/README.md).
        return "reject " + self.code + " " + str(self.position)


class ResourceLimit(Exception):
    """Spec 7.4: a stream over the caller's limit is refused; that does not make it invalid."""

    def __init__(self, pixels, limit):
        super().__init__(pixels, limit)
        self.pixels = pixels
        self.limit = limit

    def __str__(self):
        return ("image of " + str(self.pixels) + " pixels is over the caller's limit of "
                + str(self.limit))


class RequestError(Exception):
    """Spec 6.4: asking for a layout the decoder does not offer for the stream's type is an error
    in the request, not a rejection of the stream."""


class OutOfInput(Exception):
    """Spec 2.5: a bit at or after position 32 x (n - 1) was needed.

    Implementation choice IC7: raised by the bit reader and turned by the decoder into a
    `truncated` rejection at the start of the unit being read (spec 7.2: "The position of a
    codeword or run code is its first bit").
    """
