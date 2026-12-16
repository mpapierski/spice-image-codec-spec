"""Words, bit order and the look-ahead rule: spec 1.2, 1.3 and 2.5."""

from .arith import pow2
from .errors import OutOfInput


class BitReader:
    """Spec 1.2: a stream is a sequence of 32-bit words; bits are consumed from bit 31 of each
    word down to bit 0, then from bit 31 of the next word. The decoder keeps a current position p,
    which starts at 0.

    Implementation choice IC3: the whole input is converted to a list of words up front, the
    simplest form of the word sequence of spec 1.2.
    Implementation choice IC4: positions are Python integers, which cannot overflow (spec 7.4
    notes that 32 bits overflow for inputs over 512 MiB).
    """

    def __init__(self, data):
        # Spec 1.3 MUST: use only the first floor(len / 4) words; up to three trailing bytes that
        # do not complete a word are ignored.
        word_count = len(data) // 4
        self.words = []
        i = 0
        while i < word_count:
            # Spec 1.2: each word is stored as 4 bytes in little-endian order.
            b0 = data[4 * i]
            b1 = data[4 * i + 1]
            b2 = data[4 * i + 2]
            b3 = data[4 * i + 3]
            self.words.append(b0 + b1 * 256 + b2 * 65536 + b3 * 16777216)
            i = i + 1
        # Spec 1.2: the current position starts at 0.
        self.position = 0

    def word_count(self):
        """Spec 2.5: n, the number of words in the input (spec 1.3)."""
        return len(self.words)

    def readable_end(self):
        """Spec 2.5 MUST: the header, every codeword and every run code must end at bit position
        32 x (n - 1) or earlier; the last word serves only as look-ahead.

        Implementation choice IC5: 0 for an empty input, where no bit may be read.
        """
        n = self.word_count()
        if n == 0:
            return 0
        return 32 * (n - 1)

    def bit_at(self, p):
        """Spec 1.2: bit position p names bit 31 - (p mod 32) of word floor(p / 32)."""
        word = self.words[p // 32]
        shift = 31 - (p % 32)
        # Implementation choice IC1 (naive): the bit is isolated by division and remainder.
        return (word // pow2(shift)) % 2

    def peek_bit(self):
        """Spec 1.2: peek(1), the bit at the current position.

        Spec 2.5: the bit at p belongs to the unit being read, so the unit would end at p + 1;
        that must be at most 32 x (n - 1).
        Implementation choice IC6: peek obeys the same rule as read. Spec 3.3 peeks only a bit
        it then consumes, so this rejects exactly the streams spec 2.5 rejects.
        """
        p = self.position
        if p + 1 > self.readable_end():
            raise OutOfInput()
        return self.bit_at(p)

    def read_bit(self):
        """Spec 1.2: read(1), then advance p by 1. Spec 2.5 as for peek_bit."""
        bit = self.peek_bit()
        self.position = self.position + 1
        return bit

    def read(self, n):
        """Spec 1.2: read(n), the n bits at p ... p+n-1, most significant first; read(0) = 0.

        Implementation choice IC1 (naive): one bit at a time.
        """
        value = 0
        count = 0
        while count < n:
            value = value * 2 + self.read_bit()
            count = count + 1
        return value
