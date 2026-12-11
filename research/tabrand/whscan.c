/* Wichmann-Hill (Applied Statistics algorithm AS 183, 1982), as Python's random module used it up to
 * version 2.2:
 *     x = 171 x mod 30269;  y = 172 y mod 30307;  z = 170 z mod 30323
 *     r = (x / 30269.0 + y / 30307.0 + z / 30323.0) % 1.0            (double, added left to right)
 * The state (x, y, z) has 30268 * 30306 * 30322 = 2.78e13 values, and every one is tried as the state
 * just before some draw, so any seed and any position in the stream is covered.
 *
 * Tests, for the outputs r1, r2, ... that follow each state:
 *   walk (notes §1.6): bytes b = floor(256 r), as Python's int(random() * 256) and randrange(256);
 *     a chain b[1 + (t+1)c] == lo[b[1 + tc]], t = 0 .. CHAIN-1, for stride c = 1..4.
 *   high 24 bits: h = floor(2^24 r), as the top 24 bits of int(random() * 2^32); h1, h(1+c) and
 *     h(1+2c) all among the table's top-24 values, for some c = 1..4. Chance over the whole space:
 *     about 2.78e13 * 4 * (256 / 2^24)^3 = 0.4 states. Each such state is reported with the number of
 *     hits among its next 1000 outputs at that stride; a real source gives hundreds.
 * Build with -ffp-contract=off, so that the compiler fuses no multiply and add and every rounding
 * is the one Python makes.
 * Usage: whscan T.txt <threads> [x_first x_last]
 */
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

#define AX 30269
#define AY 30307
#define AZ 30323
#define CHAIN 6
#define NK 5                       /* outputs computed in the fast path: r1 .. r5 */

static uint8_t lo[256];
static uint8_t bits[1 << 21];      /* 2^24-bit set of table words >> 8 */
static uint8_t coarse[1 << 13];    /* 2^16-bit set of table words >> 16 */
static double fx[AX], fy[AY], fz[AZ];
static double Fz[NK + 1][AZ];      /* Fz[k][z] = fz[170^k z mod AZ] */
static int32_t mx[NK + 1][AX], my[NK + 1][AY];
static int nthreads, x_first = 1, x_last = AX - 1;
static int next_x;
static pthread_mutex_t lk = PTHREAD_MUTEX_INITIALIZER;
static long long nreports, nslow;

static inline int in_set(uint32_t v) { return (bits[v >> 3] >> (v & 7)) & 1; }
static inline double wh(int x, int y, int z) {
    double s = (double)x / 30269.0 + (double)y / 30307.0 + (double)z / 30323.0;
    return s - (double)(int)s;      /* == fmod(s, 1.0), exact for 0 <= s < 3 */
}

/* exact checks for one state; outputs r[1..NR] follow the state (x0, y0, z0) and are computed only
 * as far as a check needs them */
#define NR (1 + CHAIN * 4)
typedef struct { int x, y, z, n; double r[NR + 1]; } lazy_t;
static inline double out(lazy_t *g, int i) {
    while (g->n < i) {
        g->x = 171 * g->x % AX; g->y = 172 * g->y % AY; g->z = 170 * g->z % AZ;
        g->r[++g->n] = wh(g->x, g->y, g->z);
    }
    return g->r[i];
}
static void slow(const int x0, const int y0, const int z0) {
    lazy_t g = {x0, y0, z0, 0, {0}};
    int b1 = (int)(out(&g, 1) * 256.0);
    int h1 = in_set((uint32_t)(out(&g, 1) * 16777216.0));
    for (int c = 1; c <= 4; c++) {
        int t = 0, prev = b1;
        while (t < CHAIN) {
            int b = (int)(out(&g, 1 + (t + 1) * c) * 256.0);
            if (b != lo[prev]) break;
            prev = b; t++;
        }
        if (t == CHAIN) {
            pthread_mutex_lock(&lk);
            printf("HIT walk state before x,y,z = %d,%d,%d: stride %d\n", x0, y0, z0, c);
            fflush(stdout); nreports++;
            pthread_mutex_unlock(&lk);
        }
        if (h1 && in_set((uint32_t)(out(&g, 1 + c) * 16777216.0)) &&
            in_set((uint32_t)(out(&g, 1 + 2 * c) * 16777216.0))) {
            int h = 0, x = x0, y = y0, z = z0;
            for (int i = 1; i <= 1000 * c; i++) {
                x = 171 * x % AX; y = 172 * y % AY; z = 170 * z % AZ;
                if ((i - 1) % c == 0) h += in_set((uint32_t)(wh(x, y, z) * 16777216.0));
            }
            pthread_mutex_lock(&lk);
            printf("HIGH24 state before x,y,z = %d,%d,%d: stride %d, %d hits in 1000 outputs\n", x0, y0, z0, c, h);
            fflush(stdout); nreports++;
            pthread_mutex_unlock(&lk);
        }
    }
}

static void *worker(void *arg) {
    (void)arg;
    long long slow_here = 0;
    for (;;) {
        pthread_mutex_lock(&lk);
        int x = next_x++;
        pthread_mutex_unlock(&lk);
        if (x > x_last) break;
        for (int y = 1; y < AY; y++) {
            double p[NK + 1];
            for (int k = 1; k <= NK; k++) p[k] = fx[mx[k][x]] + fy[my[k][y]];
            for (int z = 1; z < AZ; z++) {
                int b[NK + 1];
                double r1 = 0;
                for (int k = 1; k <= NK; k++) {
                    double s = p[k] + Fz[k][z];
                    double r = s - (double)(int)s;
                    if (k == 1) r1 = r;
                    b[k] = (int)(r * 256.0);
                }
                int L = lo[b[1]];
                uint32_t h = (uint32_t)(r1 * 16777216.0);
                int cand = (b[2] == L) | (b[3] == L) | (b[4] == L) | (b[5] == L);
                if (((coarse[h >> 11] >> ((h >> 8) & 7)) & 1) && in_set(h)) cand = 1;
                if (cand) {
                    slow_here++;
                    slow(x, y, z);
                }
            }
        }
        if (x % 256 == 0) fprintf(stderr, "wh progress: x = %d\n", x);
    }
    pthread_mutex_lock(&lk);
    nslow += slow_here;
    pthread_mutex_unlock(&lk);
    return NULL;
}

int main(int argc, char **argv) {
    if (argc < 3) { fprintf(stderr, "usage: whscan T.txt <threads> [x_first x_last]\n"); return 2; }
    FILE *f = fopen(argv[1], "r");
    if (!f) return 1;
    for (int i = 0; i < 256; i++) {
        unsigned long v;
        if (fscanf(f, "%lu", &v) != 1) return 1;
        lo[i] = (uint8_t)(v & 255);
        uint32_t w = (uint32_t)v >> 8;
        bits[w >> 3] |= (uint8_t)(1u << (w & 7));
        coarse[w >> 11] |= (uint8_t)(1u << ((w >> 8) & 7));
    }
    fclose(f);
    nthreads = atoi(argv[2]);
    if (argc >= 5) { x_first = atoi(argv[3]); x_last = atoi(argv[4]); }
    for (int x = 0; x < AX; x++) fx[x] = (double)x / 30269.0;
    for (int y = 0; y < AY; y++) fy[y] = (double)y / 30307.0;
    for (int z = 0; z < AZ; z++) fz[z] = (double)z / 30323.0;
    for (int v = 0; v < AX; v++) mx[0][v] = v;
    for (int v = 0; v < AY; v++) my[0][v] = v;
    for (int k = 1; k <= NK; k++) {
        for (int v = 0; v < AX; v++) mx[k][v] = 171 * mx[k - 1][v] % AX;
        for (int v = 0; v < AY; v++) my[k][v] = 172 * my[k - 1][v] % AY;
    }
    for (int z = 0; z < AZ; z++) {
        int zk = z;
        for (int k = 1; k <= NK; k++) { zk = 170 * zk % AZ; Fz[k][z] = fz[zk]; }
    }
    next_x = x_first;
    pthread_t th[64];
    for (int t = 0; t < nthreads; t++) pthread_create(&th[t], NULL, worker, NULL);
    for (int t = 0; t < nthreads; t++) pthread_join(th[t], NULL);
    printf("wh done: x %d..%d, all y and z; %lld states checked exactly, %lld reports\n", x_first, x_last,
           nslow, nreports);
    return 0;
}
