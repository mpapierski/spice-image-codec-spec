/* Seed search for further generators. For every seed, both tests in one pass:
 *
 * 1. High 24 bits (as seedscan.c): count the first K outputs whose 24-bit value equals the top 24
 *    bits of some table word, in any order. A seed is reported when a mode reaches MINHITS.
 * 2. Walk bytes (as walkseed.c, model of notes §1.6): bytes d[] are derived from the first K
 *    outputs; every start p and stride c = 1..4 is checked for a chain
 *    d[p + (t+1)c] == lo[d[p + tc]], t = 0 .. CHAIN-1.
 *
 * Generators (argv[2]):
 *   drand48  srand48(seed): X = seed << 16 | 0x330E, then X = 0x5DEECE66D X + 0xB mod 2^48.
 *            mrand48 = X >> 16 (32 bits, also floor(drand48() * 2^32)); lrand48 = X >> 17 (31 bits).
 *            24-bit modes: m.H = X >> 24 (also lrand48's top 24 bits), m.L = mrand48 & 0xFFFFFF,
 *            l.L = lrand48 & 0xFFFFFF. Bytes: m.low8 = mrand48 & 255, l.low8 = lrand48 & 255,
 *            high8 = X >> 40 = floor(256 drand48()), x255 = floor(255 drand48()).
 *   ran1     Numerical Recipes in C, 2nd ed. (1992), sec. 7.1: Park-Miller minimal standard with a
 *            Bays-Durham shuffle. Seeded by a first call with idum = -seed, seed = 1 .. 2^31 - 1.
 *   ran2     Same book: L'Ecuyer's combined generator with a Bays-Durham shuffle; idum = -seed.
 *   ran3     Same book: Knuth's subtractive generator; idum = -seed, seed = 0 .. 2^31 - 1.
 *            For ran1-3 a program sees only the float f the function returns: 24-bit mode
 *            H = floor(f * 2^24); bytes high8 = floor(256 f), x255 = floor(255 f).
 * Usage: seedextra T.txt <gen> <threads> [first_seed last_seed]
 */
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define K 1024
#define CHAIN 6
#define MINHITS 5

static uint8_t lo[256];
static uint8_t bits[1 << 21];      /* 2^24-bit set of table words >> 8 */
static const char *gen;
static int nthreads;
static uint64_t first_seed, last_seed;
static pthread_mutex_t lk = PTHREAD_MUTEX_INITIALIZER;
static long long nreports;

static inline int in_set(uint32_t v) { return (bits[v >> 3] >> (v & 7)) & 1; }

typedef struct {
    int nb, nw;
    const char *bname[4], *wname[3];
    uint8_t b[4][K];
    uint32_t w[3][K];
} outs_t;

/* ---- generators ---- */

static void gen_drand48(uint32_t seed, outs_t *o) {
    uint64_t x = ((uint64_t)seed << 16) | 0x330Eu;
    const uint64_t mask = (1ull << 48) - 1;
    o->nb = 4; o->nw = 3;
    o->bname[0] = "m.low8"; o->bname[1] = "l.low8"; o->bname[2] = "high8"; o->bname[3] = "x255";
    o->wname[0] = "m.H"; o->wname[1] = "m.L"; o->wname[2] = "l.L";
    for (int i = 0; i < K; i++) {
        x = (0x5DEECE66Dull * x + 0xBu) & mask;
        uint32_t m = (uint32_t)(x >> 16), l = (uint32_t)(x >> 17);
        double d = (double)x / 281474976710656.0;     /* drand48(): exact, 48-bit */
        o->b[0][i] = (uint8_t)m; o->b[1][i] = (uint8_t)l; o->b[2][i] = (uint8_t)(x >> 40);
        o->b[3][i] = (uint8_t)(int)(255.0 * d);
        o->w[0][i] = (uint32_t)(x >> 24); o->w[1][i] = m & 0xFFFFFF; o->w[2][i] = l & 0xFFFFFF;
    }
}

static void float_outputs(outs_t *o, int i, float f) {
    o->b[0][i] = (uint8_t)(int)(256.0f * f);           /* exact: f has 24 bits */
    o->b[1][i] = (uint8_t)(int)(255.0 * (double)f);
    o->w[0][i] = (uint32_t)((double)f * 16777216.0);
}

static void float_names(outs_t *o) {
    o->nb = 2; o->nw = 1;
    o->bname[0] = "high8"; o->bname[1] = "x255"; o->wname[0] = "H";
}

#define NTAB 32
#define EPS 1.2e-7
#define RNMX (1.0 - EPS)

static void gen_ran1(uint32_t seed, outs_t *o) {
    const int32_t IA = 16807, IM = 2147483647, IQ = 127773, IR = 2836;
    const int32_t NDIV = 1 + (IM - 1) / NTAB;
    const double AM = 1.0 / IM;
    int32_t iv[NTAB], idum = (int32_t)seed, k, iy;
    if (idum < 1) idum = 1;
    for (int j = NTAB + 7; j >= 0; j--) {
        k = idum / IQ;
        idum = IA * (idum - k * IQ) - IR * k;
        if (idum < 0) idum += IM;
        if (j < NTAB) iv[j] = idum;
    }
    iy = iv[0];
    float_names(o);
    for (int i = 0; i < K; i++) {
        k = idum / IQ;
        idum = IA * (idum - k * IQ) - IR * k;
        if (idum < 0) idum += IM;
        int j = iy / NDIV;
        iy = iv[j];
        iv[j] = idum;
        float temp = (float)(AM * iy);
        float_outputs(o, i, temp > RNMX ? (float)RNMX : temp);
    }
}

static void gen_ran2(uint32_t seed, outs_t *o) {
    const int32_t IM1 = 2147483563, IM2 = 2147483399, IMM1 = IM1 - 1;
    const int32_t IA1 = 40014, IA2 = 40692, IQ1 = 53668, IQ2 = 52774, IR1 = 12211, IR2 = 3791;
    const int32_t NDIV = 1 + IMM1 / NTAB;
    const double AM = 1.0 / IM1;
    int32_t iv[NTAB], idum = (int32_t)seed, idum2, k, iy;
    if (idum < 1) idum = 1;
    idum2 = idum;
    for (int j = NTAB + 7; j >= 0; j--) {
        k = idum / IQ1;
        idum = IA1 * (idum - k * IQ1) - k * IR1;
        if (idum < 0) idum += IM1;
        if (j < NTAB) iv[j] = idum;
    }
    iy = iv[0];
    float_names(o);
    for (int i = 0; i < K; i++) {
        k = idum / IQ1;
        idum = IA1 * (idum - k * IQ1) - k * IR1;
        if (idum < 0) idum += IM1;
        k = idum2 / IQ2;
        idum2 = IA2 * (idum2 - k * IQ2) - k * IR2;
        if (idum2 < 0) idum2 += IM2;
        int j = iy / NDIV;
        iy = iv[j] - idum2;
        iv[j] = idum;
        if (iy < 1) iy += IMM1;
        float temp = (float)(AM * iy);
        float_outputs(o, i, temp > RNMX ? (float)RNMX : temp);
    }
}

static void gen_ran3(uint32_t seed, outs_t *o) {
    const int32_t MBIG = 1000000000, MSEED = 161803398;
    const double FAC = 1.0 / MBIG;
    int32_t ma[56], mj, mk;
    int32_t a = (int32_t)seed;                       /* labs(idum) */
    mj = MSEED - a;
    if (mj < 0) mj = -mj;
    mj %= MBIG;
    ma[55] = mj;
    mk = 1;
    for (int i = 1; i <= 54; i++) {
        int ii = (21 * i) % 55;
        ma[ii] = mk;
        mk = mj - mk;
        if (mk < 0) mk += MBIG;
        mj = ma[ii];
    }
    for (int r = 1; r <= 4; r++)
        for (int i = 1; i <= 55; i++) {
            ma[i] -= ma[1 + (i + 30) % 55];
            if (ma[i] < 0) ma[i] += MBIG;
        }
    int inext = 0, inextp = 31;
    float_names(o);
    for (int i = 0; i < K; i++) {
        if (++inext == 56) inext = 1;
        if (++inextp == 56) inextp = 1;
        mj = ma[inext] - ma[inextp];
        if (mj < 0) mj += MBIG;
        ma[inext] = mj;
        float_outputs(o, i, (float)(mj * FAC));
    }
}

/* ---- tests ---- */

static void check(uint64_t seed, const outs_t *o) {
    for (int m = 0; m < o->nw; m++) {
        int h = 0;
        for (int i = 0; i < K; i++) h += in_set(o->w[m][i]);
        if (h >= MINHITS) {
            pthread_mutex_lock(&lk);
            printf("SEED %s seed %llu mode %s: %d hits\n", gen, (unsigned long long)seed, o->wname[m], h);
            fflush(stdout); nreports++;
            pthread_mutex_unlock(&lk);
        }
    }
    for (int bi = 0; bi < o->nb; bi++) {
        const uint8_t *d = o->b[bi];
        uint8_t nx[K];
        for (int i = 0; i < K; i++) nx[i] = lo[d[i]];
        for (int c = 1; c <= 4; c++)
            for (int p = 0; p + CHAIN * c < K; p++) {
                if (d[p + c] != nx[p]) continue;
                int t = 1;
                while (t < CHAIN && d[p + (t + 1) * c] == nx[p + t * c]) t++;
                if (t == CHAIN) {
                    pthread_mutex_lock(&lk);
                    printf("HIT %s seed %llu %s stride %d at output %d\n", gen, (unsigned long long)seed,
                           o->bname[bi], c, p);
                    fflush(stdout); nreports++;
                    pthread_mutex_unlock(&lk);
                }
            }
    }
}

static void *worker(void *arg) {
    int t = (int)(intptr_t)arg;
    outs_t *o = malloc(sizeof *o);
    for (uint64_t s = first_seed + (uint64_t)t; s <= last_seed; s += (uint64_t)nthreads) {
        uint32_t s32 = (uint32_t)s;
        if (!strcmp(gen, "drand48")) gen_drand48(s32, o);
        else if (!strcmp(gen, "ran1")) gen_ran1(s32, o);
        else if (!strcmp(gen, "ran2")) gen_ran2(s32, o);
        else gen_ran3(s32, o);
        check(s, o);
        if (t == 0 && ((s - first_seed) & 0x0fffffffull) < (uint64_t)nthreads)
            fprintf(stderr, "%s progress: seed %llu\n", gen, (unsigned long long)s);
    }
    free(o);
    return NULL;
}

int main(int argc, char **argv) {
    if (argc < 4) { fprintf(stderr, "usage: seedextra T.txt <gen> <threads> [first last]\n"); return 2; }
    FILE *f = fopen(argv[1], "r");
    if (!f) return 1;
    for (int i = 0; i < 256; i++) {
        unsigned long v;
        if (fscanf(f, "%lu", &v) != 1) return 1;
        lo[i] = (uint8_t)(v & 255);
        uint32_t w = (uint32_t)v >> 8;
        bits[w >> 3] |= (uint8_t)(1u << (w & 7));
    }
    fclose(f);
    gen = argv[2];
    if (!strcmp(argv[3], "dump") && argc >= 5) {       /* print the first outputs of one seed */
        static outs_t o;
        uint32_t s32 = (uint32_t)strtoul(argv[4], 0, 0);
        if (!strcmp(gen, "drand48")) gen_drand48(s32, &o);
        else if (!strcmp(gen, "ran1")) gen_ran1(s32, &o);
        else if (!strcmp(gen, "ran2")) gen_ran2(s32, &o);
        else gen_ran3(s32, &o);
        for (int i = 0; i < 6; i++) {
            for (int m = 0; m < o.nw; m++) printf("%s=%u ", o.wname[m], o.w[m][i]);
            for (int m = 0; m < o.nb; m++) printf("%s=%u ", o.bname[m], o.b[m][i]);
            printf("\n");
        }
        return 0;
    }
    nthreads = atoi(argv[3]);
    if (strcmp(gen, "drand48") && strcmp(gen, "ran1") && strcmp(gen, "ran2") && strcmp(gen, "ran3")) {
        fprintf(stderr, "unknown generator %s\n", gen); return 2;
    }
    /* seed ranges: srand48 takes 32 bits; NR idum is a 32-bit long, so seeds up to 2^31 - 1 */
    first_seed = !strcmp(gen, "ran1") || !strcmp(gen, "ran2") ? 1 : 0;
    last_seed = !strcmp(gen, "drand48") ? 0xFFFFFFFFull : 0x7FFFFFFFull;
    if (argc >= 6) { first_seed = strtoull(argv[4], 0, 0); last_seed = strtoull(argv[5], 0, 0); }
    pthread_t th[64];
    for (int t = 0; t < nthreads; t++) pthread_create(&th[t], NULL, worker, (void *)(intptr_t)t);
    for (int t = 0; t < nthreads; t++) pthread_join(th[t], NULL);
    printf("%s done: seeds %llu..%llu, %lld reports\n", gen, (unsigned long long)first_seed,
           (unsigned long long)last_seed, nreports);
    return 0;
}
