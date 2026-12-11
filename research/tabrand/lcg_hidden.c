/* Search: are the high 24 bits of the table consecutive states of an LCG modulo 2^32,
 * x' = a x + c, with ANY a and c, whose low byte was then overwritten?
 *
 * Unknowns: the low bytes l0, l1, l2 of three consecutive states (2^24 combinations).
 * For each, a is solved from a * (x1 - x0) = x2 - x1 (mod 2^32), c = x1 - a x0, and the
 * candidate is checked against the high 24 bits of the following states.
 * Stride s (s outputs per table entry) is covered automatically: an LCG sampled every s steps
 * is again an LCG with multiplier a^s.
 *
 * Orders tried: index order, reverse index order, cycle order (following the low byte as a
 * next pointer from 0), reverse cycle order; each from several start positions.
 * Usage: lcg_hidden T.txt
 */
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>

static uint32_t T[256];

static uint32_t inv_odd(uint32_t a) { uint32_t x = a; for (int i = 0; i < 5; i++) x *= 2 - a * x; return x; }

static int check(const uint32_t *y, int start, int len, uint32_t a, uint32_t c, uint32_t x2) {
    /* x2 is the full state at position start+2; count further matches of the high 24 bits */
    uint32_t x = x2; int m = 0;
    for (int k = start + 3; k < len; k++) {
        x = a * x + c;
        if ((x >> 8) != y[k]) break;
        m++;
    }
    return m;
}

static void search(const char *name, const uint32_t *seq, int len, int start) {
    uint32_t y[256];
    for (int k = 0; k < len; k++) y[k] = seq[k] >> 8;
    int best = 0; uint32_t ba = 0, bc = 0;
    long long tried = 0;
    for (uint32_t l0 = 0; l0 < 256; l0++)
    for (uint32_t l1 = 0; l1 < 256; l1++)
    for (uint32_t l2 = 0; l2 < 256; l2++) {
        uint32_t x0 = (y[start] << 8) | l0, x1 = (y[start + 1] << 8) | l1, x2 = (y[start + 2] << 8) | l2;
        uint32_t d0 = x1 - x0, d1 = x2 - x1;
        if (d0 == 0) continue;
        int v = __builtin_ctz(d0);
        if (v > 0 && (d1 & ((1u << v) - 1))) continue;
        uint32_t base = (d1 >> v) * inv_odd(d0 >> v);   /* a mod 2^(32-v) */
        if (v > 0) base &= (v == 32) ? 0 : ((1u << (32 - v)) - 1);
        uint32_t nsol = (v >= 16) ? 65536 : (1u << v);
        for (uint32_t h = 0; h < nsol; h++) {
            uint32_t a = base + (v ? (h << (32 - v)) : 0);
            uint32_t c = x1 - a * x0;
            tried++;
            int m = check(y, start, len, a, c, x2);
            if (m > best) { best = m; ba = a; bc = c; }
        }
    }
    printf("%-14s start %3d: best run of further matches %d (a=%08x c=%08x), %lld candidates\n",
           name, start, best, ba, bc, tried);
    fflush(stdout);
}

int main(int argc, char **argv) {
    FILE *f = fopen(argv[1], "r");
    for (int i = 0; i < 256; i++) { unsigned long v; if (fscanf(f, "%lu", &v) != 1) return 1; T[i] = (uint32_t)v; }
    fclose(f);
    uint32_t idx[256], ridx[256], cyc[256], rcyc[256];
    for (int i = 0; i < 256; i++) { idx[i] = T[i]; ridx[i] = T[255 - i]; }
    int p = 0;
    for (int k = 0; k < 256; k++) { cyc[k] = T[p]; p = T[p] & 0xff; }
    for (int k = 0; k < 256; k++) rcyc[k] = cyc[255 - k];
    int starts[] = {0, 1, 100, 200};
    for (int s = 0; s < 4; s++) {
        search("index", idx, 256, starts[s]);
        search("reverse-index", ridx, 256, starts[s]);
        search("cycle", cyc, 256, starts[s]);
        search("reverse-cycle", rcyc, 256, starts[s]);
    }
    return 0;
}
