/* Seed scan: does any seed of a 32-bit generator produce, among its first outputs, many of the
 * table's words? The low byte of every table word is a constructed permutation, so only 24 bits
 * of each word are compared:
 *   mode H: output >> 8         == table word >> 8   (table word = output with low byte replaced)
 *   mode L: output & 0xFFFFFF   == table word >> 8   (table word = (output << 8) | permutation)
 *   mode S: output >> 7         == table word >> 8   (31-bit generators: output's top 24 bits)
 * Order does not matter: hits are counted wherever they occur in the first K outputs.
 * Chance: about K * 256 / 2^24 hits per seed per mode (0.0095 for K = 624); a seed is reported
 * when a mode reaches MINHITS, which chance alone essentially never does.
 *
 * Generators (argv[2]):
 *   mt2002   MT19937 init_genrand(seed)                      (Matsumoto & Nishimura, 2002)
 *   mt1999   MT19937 sgenrand(seed), mt[i] = 69069 mt[i-1]   (mt19937int.c, 1999)
 *   mt1998   MT19937 sgenrand(seed), two 16-bit halves of 69069 LCG (mt19937.c, 1998)
 *   mtpy     MT19937 init_by_array({seed}, 1)                (Python random.seed(int))
 *   glibc    glibc random() TYPE_3 after srandom(seed)       (31-bit output, mode S)
 * Usage: seedscan T.txt <gen> <threads> [first_seed last_seed]
 */
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define N 624
#define M 397
#define K 624
#define MINHITS 5

static uint8_t bits[1 << 21];            /* 2^24-bit set of table words >> 8 */
static const char *gen;
static uint64_t first_seed = 0, last_seed = 0xFFFFFFFFull;
static int nthreads;
static uint32_t py_base[N];              /* init_genrand(19650218) */
static pthread_mutex_t out_lock = PTHREAD_MUTEX_INITIALIZER;
static uint64_t reported = 0;

static inline int in_set(uint32_t v) { return (bits[v >> 3] >> (v & 7)) & 1; }

static void init_genrand(uint32_t *mt, uint32_t s) {
    mt[0] = s;
    for (int i = 1; i < N; i++) mt[i] = 1812433253u * (mt[i - 1] ^ (mt[i - 1] >> 30)) + (uint32_t)i;
}

static void twist(uint32_t *mt) {
    for (int i = 0; i < N; i++) {
        uint32_t y = (mt[i] & 0x80000000u) | (mt[(i + 1) % N] & 0x7fffffffu);
        mt[i] = mt[(i + M) % N] ^ (y >> 1) ^ ((y & 1) ? 0x9908b0dfu : 0);
    }
}

static inline uint32_t temper(uint32_t y) {
    y ^= y >> 11; y ^= (y << 7) & 0x9d2c5680u; y ^= (y << 15) & 0xefc60000u; y ^= y >> 18;
    return y;
}

static void report(uint64_t seed, int h, int l, int s) {
    pthread_mutex_lock(&out_lock);
    printf("%s seed %llu: hits H=%d L=%d S=%d\n", gen, (unsigned long long)seed, h, l, s);
    fflush(stdout);
    reported++;
    pthread_mutex_unlock(&out_lock);
}

static void scan_mt(uint64_t seed) {
    uint32_t mt[N];
    uint32_t s = (uint32_t)seed;
    if (!strcmp(gen, "mt2002")) {
        init_genrand(mt, s);
    } else if (!strcmp(gen, "mt1999")) {
        mt[0] = s;
        for (int i = 1; i < N; i++) mt[i] = 69069u * mt[i - 1];
    } else if (!strcmp(gen, "mt1998")) {
        uint32_t x = s;
        for (int i = 0; i < N; i++) {
            mt[i] = x & 0xffff0000u; x = 69069u * x + 1;
            mt[i] |= (x & 0xffff0000u) >> 16; x = 69069u * x + 1;
        }
    } else { /* mtpy: init_by_array with key = {s} */
        memcpy(mt, py_base, sizeof mt);
        int i = 1;
        for (int k = N; k; k--) {
            mt[i] = (mt[i] ^ ((mt[i - 1] ^ (mt[i - 1] >> 30)) * 1664525u)) + s + 0;
            i++;
            if (i >= N) { mt[0] = mt[N - 1]; i = 1; }
        }
        for (int k = N - 1; k; k--) {
            mt[i] = (mt[i] ^ ((mt[i - 1] ^ (mt[i - 1] >> 30)) * 1566083941u)) - (uint32_t)i;
            i++;
            if (i >= N) { mt[0] = mt[N - 1]; i = 1; }
        }
        mt[0] = 0x80000000u;
    }
    twist(mt);
    int h = 0, l = 0;
    for (int i = 0; i < K; i++) {
        uint32_t y = temper(mt[i]);
        h += in_set(y >> 8);
        l += in_set(y & 0xffffff);
    }
    if (h >= MINHITS || l >= MINHITS) report(seed, h, l, 0);
}

static void scan_glibc(uint64_t seed) {
    /* glibc random_r TYPE_3: r[i] = 16807 r[i-1] mod (2^31-1), 31 words; discard 310 outputs */
    int32_t r[34 + 310 + K];
    uint32_t s = (uint32_t)seed;
    if (s == 0) s = 1;
    r[0] = (int32_t)s;
    for (int i = 1; i < 31; i++) {
        int64_t v = (16807LL * r[i - 1]) % 2147483647LL;
        if (v < 0) v += 2147483647LL;
        r[i] = (int32_t)v;
    }
    for (int i = 31; i < 34; i++) r[i] = r[i - 31];
    int total = 34 + 310 + K;
    for (int i = 34; i < total; i++) r[i] = (int32_t)((uint32_t)r[i - 31] + (uint32_t)r[i - 3]);
    int h = 0, l = 0, sh = 0;
    for (int i = 34 + 310; i < total; i++) {
        uint32_t o = ((uint32_t)r[i]) >> 1;          /* 31-bit output */
        sh += in_set(o >> 7);
        l += in_set(o & 0xffffff);
        h += in_set(o >> 8);
    }
    if (h >= MINHITS || l >= MINHITS || sh >= MINHITS) report(seed, h, l, sh);
}

static void *worker(void *arg) {
    int t = (int)(intptr_t)arg;
    int is_glibc = !strcmp(gen, "glibc");
    for (uint64_t s = first_seed + (uint64_t)t; s <= last_seed; s += (uint64_t)nthreads) {
        if (is_glibc) scan_glibc(s); else scan_mt(s);
        if (t == 0 && ((s - first_seed) & 0x0fffffffull) < (uint64_t)nthreads) {
            pthread_mutex_lock(&out_lock);
            fprintf(stderr, "%s progress: seed %llu\n", gen, (unsigned long long)s);
            pthread_mutex_unlock(&out_lock);
        }
    }
    return NULL;
}

int main(int argc, char **argv) {
    if (argc < 4) { fprintf(stderr, "usage\n"); return 2; }
    FILE *f = fopen(argv[1], "r");
    for (int i = 0; i < 256; i++) {
        unsigned long v;
        if (fscanf(f, "%lu", &v) != 1) return 1;
        uint32_t w = (uint32_t)v >> 8;
        bits[w >> 3] |= (uint8_t)(1u << (w & 7));
    }
    fclose(f);
    gen = argv[2];
    nthreads = atoi(argv[3]);
    if (argc >= 6) { first_seed = strtoull(argv[4], 0, 0); last_seed = strtoull(argv[5], 0, 0); }
    init_genrand(py_base, 19650218u);
    pthread_t th[64];
    for (int t = 0; t < nthreads; t++) pthread_create(&th[t], NULL, worker, (void *)(intptr_t)t);
    for (int t = 0; t < nthreads; t++) pthread_join(th[t], NULL);
    printf("%s done: seeds %llu..%llu, %llu reported\n", gen, (unsigned long long)first_seed,
           (unsigned long long)last_seed, (unsigned long long)reported);
    return 0;
}
