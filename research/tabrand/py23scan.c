/* Seed search for Python 2.3's random module seeded from the clock.
 *
 * Python 2.3 (2.3a1 of 2002-12-31 onward) replaced Wichmann-Hill with MT19937. Random.seed(None),
 * which `import random` calls for the module's shared instance, takes a = long(time.time() * 256)
 * and passes it to the C seed function. That splits abs(a) into 32-bit words, least significant
 * first, and calls init_by_array(key, keyused). Between 1973 and 2106, a has two words.
 *
 * For every a in [first, last], both tests in one pass over the first K tempered outputs y:
 * 1. High 24 bits (as seedscan.c): H = y >> 8, in any order. int(random() * 2**32) and
 *    int(random() * 2**24) both carry the top 24 bits of the first output of a pair, so H covers
 *    them. Reported at MINHITS.
 * 2. Walk bytes (as walkseed.c, notes §1.6): top8 = y >> 24. randint(0, 255), randrange(256) and
 *    int(random() * 256) give top8 of every second output (stride 2). Every start p and stride
 *    c = 1..4 is checked for d[p + (t+1)c] == lo[d[p + tc]], t < CHAIN.
 * Python 2.3 has no getrandbits(), and random() drops the low bits of both outputs, so the low
 * bits of an output never reach a program; seedscan.c's L mode and low8 bytes are not tested.
 *
 * Usage: py23scan T.txt <threads> [first_a last_a]      (default: 2002-12-31 to 2005-02-18 UTC)
 *        py23scan T.txt dump <a>                          (first outputs, for checking)
 *        py23scan T.txt selftest                          (8-seed code against the one-seed code)
 */
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define N 624
#define M 397
#define K (2 * N)
#define CHAIN 6
#define MINHITS 5

static uint8_t lo[256];
static uint8_t bits[1 << 21];
static uint32_t py_base[N];
static int nthreads;
static uint64_t first_a, last_a;
static pthread_mutex_t lk = PTHREAD_MUTEX_INITIALIZER;
static long long nreports;

static inline int in_set(uint32_t v) { return (bits[v >> 3] >> (v & 7)) & 1; }

static void init_genrand(uint32_t *mt, uint32_t s) {
    mt[0] = s;
    for (int i = 1; i < N; i++) mt[i] = 1812433253u * (mt[i - 1] ^ (mt[i - 1] >> 30)) + (uint32_t)i;
}

static void twist(uint32_t *mt) {
    for (int i = 0; i < N; i++) {
        uint32_t y = (mt[i] & 0x80000000u) | (mt[(i + 1) % N] & 0x7fffffffu);
        mt[i] = mt[(i + M) % N] ^ (y >> 1) ^ ((y & 1u) ? 0x9908b0dfu : 0u);
    }
}

static inline uint32_t temper(uint32_t y) {
    y ^= y >> 11;
    y ^= (y << 7) & 0x9d2c5680u;
    y ^= (y << 15) & 0xefc60000u;
    y ^= y >> 18;
    return y;
}

/* init_by_array(key, klen), with init_genrand(19650218) precomputed in py_base */
static void seed_py(uint32_t *mt, uint64_t a) {
    uint32_t key[2] = {(uint32_t)a, (uint32_t)(a >> 32)};
    int klen = key[1] ? 2 : 1;
    memcpy(mt, py_base, sizeof py_base);
    int i = 1, j = 0;
    for (int k = N; k; k--) {
        mt[i] = (mt[i] ^ ((mt[i - 1] ^ (mt[i - 1] >> 30)) * 1664525u)) + key[j] + (uint32_t)j;
        i++; j++;
        if (i >= N) { mt[0] = mt[N - 1]; i = 1; }
        if (j >= klen) j = 0;
    }
    for (int k = N - 1; k; k--) {
        mt[i] = (mt[i] ^ ((mt[i - 1] ^ (mt[i - 1] >> 30)) * 1566083941u)) - (uint32_t)i;
        i++;
        if (i >= N) { mt[0] = mt[N - 1]; i = 1; }
    }
    mt[0] = 0x80000000u;
}

static void outputs(uint64_t a, uint32_t *y) {
    uint32_t mt[N];
    seed_py(mt, a);
    for (int b = 0; b < K / N; b++) {
        twist(mt);
        for (int i = 0; i < N; i++) y[b * N + i] = temper(mt[i]);
    }
}

/* The same for L seeds a .. a + L - 1 at once, lane by lane, so the compiler can use vector
 * instructions. All L seeds must have the same number of key words. */
#define L 8
static void outputs_lanes(uint64_t a, uint32_t (*y)[K]) {
    static __thread uint32_t mt[N][L];
    uint32_t k0[L], k1[L];
    int klen = (a + L - 1) >> 32 ? 2 : 1;
    for (int l = 0; l < L; l++) { k0[l] = (uint32_t)(a + l); k1[l] = (uint32_t)((a + l) >> 32); }
    for (int i = 0; i < N; i++)
        for (int l = 0; l < L; l++) mt[i][l] = py_base[i];
    int i = 1, j = 0;
    for (int k = N; k; k--) {
        const uint32_t *key = j ? k1 : k0;
        for (int l = 0; l < L; l++)
            mt[i][l] = (mt[i][l] ^ ((mt[i - 1][l] ^ (mt[i - 1][l] >> 30)) * 1664525u)) + key[l] + (uint32_t)j;
        i++; j++;
        if (i >= N) { for (int l = 0; l < L; l++) mt[0][l] = mt[N - 1][l]; i = 1; }
        if (j >= klen) j = 0;
    }
    for (int k = N - 1; k; k--) {
        for (int l = 0; l < L; l++)
            mt[i][l] = (mt[i][l] ^ ((mt[i - 1][l] ^ (mt[i - 1][l] >> 30)) * 1566083941u)) - (uint32_t)i;
        i++;
        if (i >= N) { for (int l = 0; l < L; l++) mt[0][l] = mt[N - 1][l]; i = 1; }
    }
    for (int l = 0; l < L; l++) mt[0][l] = 0x80000000u;
    for (int b = 0; b < K / N; b++) {
        for (int i = 0; i < N; i++) {
            int i1 = i + 1 < N ? i + 1 : 0, im = i + M < N ? i + M : i + M - N;
            for (int l = 0; l < L; l++) {
                uint32_t v = (mt[i][l] & 0x80000000u) | (mt[i1][l] & 0x7fffffffu);
                mt[i][l] = mt[im][l] ^ (v >> 1) ^ ((0u - (v & 1u)) & 0x9908b0dfu);
            }
        }
        for (int i = 0; i < N; i++)
            for (int l = 0; l < L; l++) {
                uint32_t v = mt[i][l];
                v ^= v >> 11;
                v ^= (v << 7) & 0x9d2c5680u;
                v ^= (v << 15) & 0xefc60000u;
                v ^= v >> 18;
                y[l][b * N + i] = v;
            }
    }
}

static void report(const char *s) {
    pthread_mutex_lock(&lk);
    fputs(s, stdout); fflush(stdout); nreports++;
    pthread_mutex_unlock(&lk);
}

static void check(uint64_t a, const uint32_t *y) {
    char buf[160];
    int h = 0;
    for (int i = 0; i < K; i++) h += in_set(y[i] >> 8);
    if (h >= MINHITS) { snprintf(buf, sizeof buf, "SEED py23 a %llu mode H: %d hits\n", (unsigned long long)a, h); report(buf); }
    uint8_t d[K], nx[K];
    {
        for (int i = 0; i < K; i++) { d[i] = (uint8_t)(y[i] >> 24); nx[i] = lo[d[i]]; }
        for (int c = 1; c <= 4; c++)
            for (int p = 0; p + CHAIN * c < K; p++) {
                if (d[p + c] != nx[p]) continue;
                int t = 1;
                while (t < CHAIN && d[p + (t + 1) * c] == nx[p + t * c]) t++;
                if (t == CHAIN) {
                    snprintf(buf, sizeof buf, "HIT py23 a %llu top8 stride %d at output %d\n",
                             (unsigned long long)a, c, p);
                    report(buf);
                }
            }
    }
}

static void *worker(void *arg) {
    /* thread t takes blocks of L consecutive seeds: first_a + (t + n * nthreads) * L */
    int t = (int)(intptr_t)arg;
    static __thread uint32_t y[L][K];
    for (uint64_t a = first_a + (uint64_t)t * L; a <= last_a; a += (uint64_t)nthreads * L) {
        if (a + L - 1 <= last_a && ((a >> 32) == ((a + L - 1) >> 32) || (a >> 32) != 0)) {
            outputs_lanes(a, y);
            for (int l = 0; l < L; l++) check(a + l, y[l]);
        } else {
            for (uint64_t s = a; s < a + L && s <= last_a; s++) { outputs(s, y[0]); check(s, y[0]); }
        }
        if (t == 0 && ((a - first_a) & 0x0fffffffull) < (uint64_t)nthreads * L)
            fprintf(stderr, "py23 progress: a %llu\n", (unsigned long long)a);
    }
    return NULL;
}

int main(int argc, char **argv) {
    if (argc < 3) { fprintf(stderr, "usage: py23scan T.txt <threads> [first_a last_a] | py23scan T.txt dump <a>\n"); return 2; }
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
    init_genrand(py_base, 19650218u);
    if (!strcmp(argv[2], "dump") && argc >= 4) {
        static uint32_t y[K];
        outputs(strtoull(argv[3], 0, 0), y);
        for (int i = 0; i < 8; i++) printf("%u\n", y[i]);
        printf("%u\n", y[K - 1]);
        return 0;
    }
    if (!strcmp(argv[2], "selftest")) {                 /* lanes against the one-seed code */
        static uint32_t yl[L][K], y1[K];
        const uint64_t as[] = {0, 1, 4294967288ull, 4294967296ull, 266570956800ull, 283823308792ull};
        for (unsigned n = 0; n < sizeof as / sizeof as[0]; n++) {
            outputs_lanes(as[n], yl);
            for (int l = 0; l < L; l++) {
                outputs(as[n] + l, y1);
                if (memcmp(y1, yl[l], sizeof y1)) { printf("MISMATCH a %llu\n", (unsigned long long)(as[n] + l)); return 1; }
            }
        }
        printf("selftest ok\n");
        return 0;
    }
    nthreads = atoi(argv[2]);
    first_a = 1041292800ull * 256;          /* 2002-12-31 00:00 UTC, Python 2.3a1 */
    last_a = 1108684800ull * 256 - 1;       /* 2005-02-18 00:00 UTC, after SFALIC 03 tabrand.c */
    if (argc >= 5) { first_a = strtoull(argv[3], 0, 0); last_a = strtoull(argv[4], 0, 0); }
    pthread_t th[64];
    for (int t = 0; t < nthreads; t++) pthread_create(&th[t], NULL, worker, (void *)(intptr_t)t);
    for (int t = 0; t < nthreads; t++) pthread_join(th[t], NULL);
    printf("py23 done: a %llu..%llu, %lld reports\n", (unsigned long long)first_a,
           (unsigned long long)last_a, nreports);
    return 0;
}
