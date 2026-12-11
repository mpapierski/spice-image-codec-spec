/* Walk-model search for seeded generators (see walkscan.c for the model).
 * For each seed, the first K outputs are turned into bytes (low 8 bits, or top 8 bits of the
 * output's b bits), and every start position p and stride c = 1..4 is checked for a chain
 * d[p + (t+1)c] == lo[d[p + tc]], t = 0 .. CHAIN-1.
 * Generators: mt2002, mtpy, mt1999, mt1998 (32-bit outputs), glibc (random(), 31-bit outputs).
 * Usage: walkseed T.txt <gen> <threads> [first last]
 */
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define N 624
#define M 397
#define K 640
#define CHAIN 6

static uint8_t lo[256];
static const char *gen;
static int nthreads;
static uint64_t first_seed = 0, last_seed = 0xFFFFFFFFull;
static uint32_t py_base[N];
static pthread_mutex_t lk = PTHREAD_MUTEX_INITIALIZER;
static long long nhits = 0;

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

/* fills out[0..K-1]; returns output bit width */
static int outputs(uint32_t s, uint32_t *out) {
    if (!strcmp(gen, "glibc")) {
        static __thread int32_t r[34 + 310 + K];
        if (s == 0) s = 1;
        r[0] = (int32_t)s;
        for (int i = 1; i < 31; i++) {
            int64_t v = (16807LL * r[i - 1]) % 2147483647LL;
            if (v < 0) v += 2147483647LL;
            r[i] = (int32_t)v;
        }
        for (int i = 31; i < 34; i++) r[i] = r[i - 31];
        for (int i = 34; i < 34 + 310 + K; i++) r[i] = (int32_t)((uint32_t)r[i - 31] + (uint32_t)r[i - 3]);
        for (int i = 0; i < K; i++) out[i] = ((uint32_t)r[34 + 310 + i]) >> 1;
        return 31;
    }
    uint32_t mt[N + K];
    if (!strcmp(gen, "mt2002")) init_genrand(mt, s);
    else if (!strcmp(gen, "mt1999")) { mt[0] = s; for (int i = 1; i < N; i++) mt[i] = 69069u * mt[i - 1]; }
    else if (!strcmp(gen, "mt1998")) {
        uint32_t x = s;
        for (int i = 0; i < N; i++) {
            mt[i] = x & 0xffff0000u; x = 69069u * x + 1;
            mt[i] |= (x & 0xffff0000u) >> 16; x = 69069u * x + 1;
        }
    } else {
        memcpy(mt, py_base, sizeof(uint32_t) * N);
        int i = 1;
        for (int k = N; k; k--) {
            mt[i] = (mt[i] ^ ((mt[i - 1] ^ (mt[i - 1] >> 30)) * 1664525u)) + s;
            i++; if (i >= N) { mt[0] = mt[N - 1]; i = 1; }
        }
        for (int k = N - 1; k; k--) {
            mt[i] = (mt[i] ^ ((mt[i - 1] ^ (mt[i - 1] >> 30)) * 1566083941u)) - (uint32_t)i;
            i++; if (i >= N) { mt[0] = mt[N - 1]; i = 1; }
        }
        mt[0] = 0x80000000u;
    }
    twist(mt);
    for (int i = 0; i < N; i++) out[i] = temper(mt[i]);
    twist(mt);
    for (int i = N; i < K; i++) out[i] = temper(mt[i - N]);
    return 32;
}

static void check(uint64_t seed, const uint32_t *out, int bits) {
    uint8_t d[2][K];
    for (int i = 0; i < K; i++) { d[0][i] = (uint8_t)(out[i] & 255); d[1][i] = (uint8_t)(out[i] >> (bits - 8)); }
    for (int how = 0; how < 2; how++)
    for (int c = 1; c <= 4; c++)
    for (int p = 0; p + CHAIN * c < K; p++) {
        int t = 0;
        while (t < CHAIN && d[how][p + (t + 1) * c] == lo[d[how][p + t * c]]) t++;
        if (t == CHAIN) {
            pthread_mutex_lock(&lk);
            printf("HIT %s seed %llu %s stride %d at output %d\n", gen, (unsigned long long)seed,
                   how ? "high8" : "low8", c, p);
            fflush(stdout); nhits++;
            pthread_mutex_unlock(&lk);
        }
    }
}

static void *worker(void *arg) {
    int t = (int)(intptr_t)arg;
    uint32_t out[K];
    for (uint64_t s = first_seed + (uint64_t)t; s <= last_seed; s += (uint64_t)nthreads) {
        int bits = outputs((uint32_t)s, out);
        check(s, out, bits);
        if (t == 0 && ((s - first_seed) & 0x0fffffffull) < (uint64_t)nthreads) {
            fprintf(stderr, "%s progress: seed %llu\n", gen, (unsigned long long)s);
        }
    }
    return NULL;
}

int main(int argc, char **argv) {
    FILE *f = fopen(argv[1], "r");
    for (int i = 0; i < 256; i++) { unsigned long v; if (fscanf(f, "%lu", &v) != 1) return 1; lo[i] = (uint8_t)(v & 255); }
    fclose(f);
    gen = argv[2]; nthreads = atoi(argv[3]);
    if (argc >= 6) { first_seed = strtoull(argv[4], 0, 0); last_seed = strtoull(argv[5], 0, 0); }
    init_genrand(py_base, 19650218u);
    pthread_t th[64];
    for (int t = 0; t < nthreads; t++) pthread_create(&th[t], NULL, worker, (void *)(intptr_t)t);
    for (int t = 0; t < nthreads; t++) pthread_join(th[t], NULL);
    printf("%s done: seeds %llu..%llu, %lld hits\n", gen, (unsigned long long)first_seed,
           (unsigned long long)last_seed, nhits);
    return 0;
}
