/* Compare seedextra's drand48 family with the C library: mrand48, lrand48, drand48 in turn. */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
int main(void) {
    long seeds[] = {0, 1, 12345, 54321, 2147483647L, -1L};
    int bad = 0;
    for (int s = 0; s < 6; s++) {
        uint64_t x = (((uint64_t)(uint32_t)seeds[s]) << 16) | 0x330E;
        srand48(seeds[s]);
        for (int i = 0; i < 30; i++) {
            x = (0x5DEECE66Dull * x + 0xB) & ((1ull << 48) - 1);
            if (i % 3 == 0) { long m = mrand48(); if ((uint32_t)m != (uint32_t)(x >> 16)) bad++; }
            else if (i % 3 == 1) { long l = lrand48(); if ((uint32_t)l != (uint32_t)(x >> 17)) bad++; }
            else { double d = drand48(); if (d != (double)x / 281474976710656.0) bad++; }
        }
    }
    printf("drand48 family vs libc: %d mismatches in 180 outputs\n", bad);
    return bad != 0;
}
