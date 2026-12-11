/* Walk-model generator search.
 *
 * Model (supported by the likelihood test in lik.py): the low-byte cycle of the table was built by
 * a walk. At each step a random byte r is drawn; the next node is the first unused node at or
 * above r (upward linear probing); the current node's low byte is set to that node. Early in the
 * walk almost every r lands on an unused node, so consecutive draws satisfy r[k+1] == lo[r[k]].
 *
 * For every state of a small-state generator (each state is tried as the state just before some
 * step's draw, so any position in the generator's stream is covered), the byte r is derived from
 * the generator's outputs and the chain condition is checked for CHAIN consecutive steps.
 *
 * Call patterns: each walk step consumes `calls` outputs (1..4); r comes from output number `at`
 * of the step (the others may have made the high 24 bits).
 * Derivations of r from a b-bit output o:
 *   low8:   o & 255                     (o % 256)
 *   high8:  o >> (b - 8)                ((o * 256) >> b, (int)(256.0 * o / (RAND_MAX + 1.0)))
 *   scaled: floor(256 * o / (2^b - 1))  ((int)(256.0 * o / RAND_MAX)); 256 is out of range
 * Usage: walkscan T.txt [chain]
 */
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static uint8_t lo[256];
static int CHAIN = 6;

typedef struct {
    const char *name;
    int kind;        /* 0: s = a s + c mod 2^32; 1: same mod 2^31; 2: mod 2^24; 3: s = a s mod 2^31-1 */
    uint32_t a, c;
    int shift, bits; /* output o = (s >> shift) & (2^bits - 1) */
    uint64_t nstates;
} gen_t;

static gen_t gens[] = {
    {"msvc",     0, 214013u,     2531011u,  16, 15, 1ull << 32},
    {"borland",  0, 22695477u,   1u,        16, 15, 1ull << 32},
    {"ansi",     0, 1103515245u, 12345u,    16, 15, 1ull << 32},
    {"glibc0",   1, 1103515245u, 12345u,    0,  31, 1ull << 31},
    {"delphi",   0, 134775813u,  1u,        0,  32, 1ull << 32},
    {"nr",       0, 1664525u,    1013904223u, 0, 32, 1ull << 32},
    {"m69069",   0, 69069u,      1u,        0,  32, 1ull << 32},
    {"vb6",      2, 0x43FD43FDu, 0xC39EC3u, 0,  24, 1ull << 24},
    {"qbasic",   2, 214013u,     2531011u,  0,  24, 1ull << 24},
    {"minstd",   3, 16807u,      0,         0,  31, 2147483646ull},
    {"minstd2",  3, 48271u,      0,         0,  31, 2147483646ull},
};
#define NGEN (int)(sizeof gens / sizeof gens[0])

static inline uint32_t step(const gen_t *g, uint32_t s) {
    switch (g->kind) {
    case 0: return g->a * s + g->c;
    case 1: return (g->a * s + g->c) & 0x7fffffffu;
    case 2: return (g->a * s + g->c) & 0xffffffu;
    default: return (uint32_t)(((uint64_t)g->a * s) % 2147483647ull);
    }
}

static inline int derive(const gen_t *g, uint32_t s, int how) {
    uint32_t o = (s >> g->shift) & (g->bits == 32 ? 0xffffffffu : ((1u << g->bits) - 1));
    switch (how) {
    case 0: return (int)(o & 255);
    case 1: return (int)(o >> (g->bits - 8));
    default: {
        uint64_t v = ((uint64_t)o * 256) / ((g->bits == 32 ? 0xffffffffull : ((1ull << g->bits) - 1)));
        return v > 255 ? -1 : (int)v;
    }
    }
}

typedef struct { int gi, how, calls, at; uint64_t lo_s, hi_s; long long hits; int best; } job_t;

static pthread_mutex_t lk = PTHREAD_MUTEX_INITIALIZER;
static const char *HOW[] = {"low8", "high8", "scaled"};

static void *run(void *arg) {
    job_t *j = (job_t *)arg;
    const gen_t *g = &gens[j->gi];
    for (uint64_t s0 = j->lo_s; s0 < j->hi_s; s0++) {
        uint32_t s = (uint32_t)s0;
        if (g->kind == 3) s = (uint32_t)(s0 + 1);   /* minstd states 1 .. 2^31-2 */
        /* outputs are produced by stepping first, as rand() does */
        int prev = -1, n = 0;
        for (int k = 0; k <= CHAIN; k++) {
            int r = -1;
            for (int c = 0; c < j->calls; c++) {
                s = step(g, s);
                if (c == j->at) r = derive(g, s, j->how);
            }
            if (r < 0) break;
            if (prev >= 0) {
                if (lo[prev] != r) break;
                n++;
            }
            prev = r;
        }
        if (n > j->best) j->best = n;
        if (n >= CHAIN) {
            j->hits++;
            pthread_mutex_lock(&lk);
            printf("HIT %s %s calls=%d at=%d state_before=%u (state index %llu)\n", g->name,
                   HOW[j->how], j->calls, j->at, (uint32_t)(g->kind == 3 ? s0 + 1 : s0),
                   (unsigned long long)s0);
            fflush(stdout);
            pthread_mutex_unlock(&lk);
        }
    }
    return NULL;
}

int main(int argc, char **argv) {
    FILE *f = fopen(argv[1], "r");
    for (int i = 0; i < 256; i++) {
        unsigned long v;
        if (fscanf(f, "%lu", &v) != 1) return 1;
        lo[i] = (uint8_t)(v & 255);
    }
    fclose(f);
    if (argc > 2) CHAIN = atoi(argv[2]);
    int NT = 8;
    for (int gi = 0; gi < NGEN; gi++)
    if (argc <= 3 || !strcmp(argv[3], gens[gi].name))
    for (int how = 0; how < 3; how++)
    for (int calls = 1; calls <= 4; calls++)
    for (int at = 0; at < 1; at++) {
        job_t jobs[8];
        pthread_t th[8];
        uint64_t N = gens[gi].nstates;
        for (int t = 0; t < NT; t++) {
            jobs[t] = (job_t){gi, how, calls, at, N * t / NT, N * (t + 1) / NT, 0, 0};
            pthread_create(&th[t], NULL, run, &jobs[t]);
        }
        long long hits = 0; int best = 0;
        for (int t = 0; t < NT; t++) {
            pthread_join(th[t], NULL);
            hits += jobs[t].hits;
            if (jobs[t].best > best) best = jobs[t].best;
        }
        printf("%-8s %-6s calls=%d at=%d: longest chain %d, hits %lld\n", gens[gi].name, HOW[how],
               calls, at, best, hits);
        fflush(stdout);
    }
    return 0;
}
