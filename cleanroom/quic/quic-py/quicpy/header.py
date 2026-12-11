"""The header (spec 2.1), image types (spec 2.2) and header validation (spec 2.3), with the reject
positions of spec 7.2."""

from .arith import pow2
from .errors import MAGIC, SIZE, TOO_LARGE, TRUNCATED, TYPE, VERSION, OutOfInput, Rejected

# Spec 2.1: word 0, magic = 0x43495551 (the ASCII text `QUIC` in byte order).
MAGIC_VALUE = 0x43495551
# Spec 2.1: word 1, version = 0 (major x 2^16 + minor, with major = minor = 0).
VERSION_VALUE = 0
# Spec 2.3 item 6: W x H must not exceed 2^29 - 1.
MAX_PIXELS = pow2(29) - 1

# Spec 2.2: image types, by value: (name, number of coded channels, b).
# Implementation choice IC10: lower-case names, the same as the manifest keys (spec 8.1) and the
# <as-type> names of the command-line contract (spec 8.5).
TYPES = {
    1: ("gray", 1, 8),   # Spec 2.2: GRAY, channel Y, b = 8.
    2: ("rgb16", 3, 5),  # Spec 2.2: RGB16, channels R, G, B, b = 5.
    3: ("rgb24", 3, 8),  # Spec 2.2: RGB24, channels R, G, B, b = 8.
    4: ("rgb32", 3, 8),  # Spec 2.2: RGB32, channels R, G, B, b = 8.
    5: ("rgba", 4, 8),   # Spec 2.2: RGBA, channels R, G, B, A, b = 8.
}

# Spec 7.2 table: the bit positions reported for conditions found in the header.
POSITION_HEADER_START = 0   # Spec 7.2: `truncated` in the header, and `magic`: 0.
POSITION_VERSION = 32       # Spec 7.2: `version`: 32.
POSITION_TYPE = 64          # Spec 7.2: `type`: 64.
POSITION_WIDTH = 96         # Spec 7.2: `size` if width <= 0, and `too-large`: 96.
POSITION_HEIGHT = 128       # Spec 7.2: `size` otherwise: 128.
POSITION_PAYLOAD = 160      # Spec 2.1: the payload starts at 160; spec 7.2: `too-short`: 160.


class Header:
    """Spec 2.1: the five header words, validated."""

    def __init__(self, type_value, width, height):
        self.type_value = type_value
        # Spec 2.2: the type's name, channel count and bits per sample.
        self.type_name = TYPES[type_value][0]
        self.channel_count = TYPES[type_value][1]
        self.b = TYPES[type_value][2]
        self.width = width
        self.height = height


def signed32(word):
    """Spec 2.3 item 5: a field read as a two's-complement signed 32-bit integer."""
    if word >= pow2(31):
        return word - pow2(32)
    return word


def read_header(reader):
    """Spec 2.1 and spec 2.3: read the five header words and validate them. Raises Rejected."""
    # Spec 2.3 item 1 MUST: reject an input of fewer than 6 words (5 header words plus the
    # look-ahead word of spec 2.5). Spec 7.1 code `truncated`; spec 7.2 position 0.
    if reader.word_count() < 6:
        raise Rejected(TRUNCATED, POSITION_HEADER_START)
    # Spec 2.1: each header word is read with read(32). Spec 2.5: the header ends at 160, which is
    # within the first n - 1 words once n >= 6, so these reads cannot run out of input; the
    # handler is kept so that the rule of spec 2.5 is enforced in one place.
    try:
        magic = reader.read(32)
        version = reader.read(32)
        type_value = reader.read(32)
        width_word = reader.read(32)
        height_word = reader.read(32)
    except OutOfInput:
        # Spec 2.5 and spec 7.2: `truncated` in the header, position 0.
        raise Rejected(TRUNCATED, POSITION_HEADER_START)

    # Implementation choice IC9: the checks run in the order magic, version, size, too-large,
    # type. Spec 7.1 lets conditions be checked in any order; its informative note gives this as
    # the reference's order, so the reported codes agree with the reference's.

    # Spec 2.3 item 2 MUST: magic != 0x43495551. Spec 7.2 position 0.
    if magic != MAGIC_VALUE:
        raise Rejected(MAGIC, POSITION_HEADER_START)
    # Spec 2.3 item 3 MUST: version != 0. Spec 7.2 position 32.
    if version != VERSION_VALUE:
        raise Rejected(VERSION, POSITION_VERSION)
    # Spec 2.3 item 5 MUST: width <= 0 or height <= 0, each read as a signed 32-bit integer.
    width = signed32(width_word)
    height = signed32(height_word)
    # Spec 7.2: `size` is reported at 96 if width <= 0 ...
    if width <= 0:
        raise Rejected(SIZE, POSITION_WIDTH)
    # Spec 7.2: ... otherwise at 128.
    if height <= 0:
        raise Rejected(SIZE, POSITION_HEIGHT)
    # Spec 2.3 item 6 MUST: width x height > 2^29 - 1, computed without overflow (Python integers
    # do not overflow; spec 7.4). Spec 7.2: `too-large` at 96, the first of the two fields.
    if width * height > MAX_PIXELS:
        raise Rejected(TOO_LARGE, POSITION_WIDTH)
    # Spec 2.3 item 4 MUST: type not in 1 ... 5 (spec 2.2: values 0 and above 5 are invalid).
    # Spec 7.2 position 64.
    if type_value not in TYPES:
        raise Rejected(TYPE, POSITION_TYPE)
    return Header(type_value, width, height)
