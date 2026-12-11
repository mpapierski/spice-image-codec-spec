"""Test helpers: paths, and streams built bit by bit (spec 1.2)."""

import os
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
QUIC_PY = os.path.dirname(TESTS)
CLEANROOM = os.path.dirname(QUIC_PY)

if QUIC_PY not in sys.path:
    sys.path.insert(0, QUIC_PY)


def words_to_bytes(words):
    """Spec 1.2: each word is stored as 4 bytes in little-endian order."""
    out = bytearray()
    for word in words:
        out += word.to_bytes(4, "little")
    return bytes(out)


def header_words(type_value, width, height, magic=0x43495551, version=0):
    """Spec 2.1: the five header words."""
    return [magic, version, type_value, width % (1 << 32), height % (1 << 32)]


def stream(type_value, width, height, payload_bits, trailer=0):
    """A stream as an encoder writes it (spec 2.5): header, payload bits (a string of '0' and
    '1', MSB first, spec 1.2), zero bits up to the next multiple of 32, then a trailer word."""
    bits = payload_bits + "0" * ((-len(payload_bits)) % 32)
    words = header_words(type_value, width, height)
    for i in range(0, len(bits), 32):
        words.append(int(bits[i:i + 32], 2))
    words.append(trailer)
    return words_to_bytes(words)


def flip_bit(data, p):
    """Flip the bit at position p (spec 1.2: bit 31 - (p mod 32) of word floor(p / 32))."""
    out = bytearray(data)
    word_index = p // 32
    bit = 31 - (p % 32)
    byte_index = 4 * word_index + bit // 8
    out[byte_index] ^= 1 << (bit % 8)
    return bytes(out)
