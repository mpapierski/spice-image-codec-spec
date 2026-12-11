/* SPDX-License-Identifier: LGPL-2.1-or-later
 * lzref: command-line driver for spice-common's LZ codec (lz.c). Links LGPL-2.1-or-later code.
 *   lzref encode <type> <width> <height> <top_down> <in.raw> <out.lz>
 *   lzref decode <in.lz> <out.raw> [<as-type> [<palette.bin>]]
 *   lzref info <in.lz>
 * Types are LzImageType numbers (1..11). Exit: 0 ok, 1 stream rejected (usr->error),
 * 3 assertion failure, 4 usage or I/O error. palette.bin: little-endian uint32 entries. */
#include <setjmp.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "lz.h"

static jmp_buf jmp;
static uint8_t *out_space; static size_t out_cap;
static void die(const char *m) { fprintf(stderr, "lzref: %s\n", m); exit(4); }
SPICE_GNUC_NORETURN static void u_error(LzUsrContext *u, const char *fmt, ...) {
    va_list ap; (void)u; va_start(ap, fmt); fprintf(stderr, "lzref: error: "); vfprintf(stderr, fmt, ap); va_end(ap);
    longjmp(jmp, 1);
}
static void u_warn(LzUsrContext *u, const char *fmt, ...) { (void)u; (void)fmt; }
static void *u_malloc(LzUsrContext *u, int n) { (void)u; return malloc(n); }
static void u_free(LzUsrContext *u, void *p) { (void)u; free(p); }
static int u_more_space(LzUsrContext *u, uint8_t **p) { (void)u; (void)p; return 0; }
static int u_more_lines(LzUsrContext *u, uint8_t **p) { (void)u; (void)p; return 0; }
static LzUsrContext usr = { u_error, u_warn, u_warn, u_malloc, u_free, u_more_space, u_more_lines };

static uint8_t *slurp(const char *path, size_t *n) {
    FILE *f = fopen(path, "rb"); if (!f) die("cannot open input");
    fseek(f, 0, SEEK_END); long l = ftell(f); fseek(f, 0, SEEK_SET);
    uint8_t *b = malloc(l ? l : 1); if (l && fread(b, 1, l, f) != (size_t)l) die("read failed");
    fclose(f); *n = l; return b;
}
static void spit(const char *path, const void *b, size_t n) {
    FILE *f = fopen(path, "wb"); if (!f || fwrite(b, 1, n, f) != n || fclose(f)) die("write failed");
}
static const int ppb[] = {0, 8, 8, 2, 2, 1};
static const int bpp[] = {0, 1, 1, 1, 1, 1, 2, 3, 4, 4, 4, 1};

int main(int argc, char **argv) {
    LzContext *lz = lz_create(&usr);
    if (!lz) die("lz_create failed");
    if (argc == 8 && !strcmp(argv[1], "encode")) {
        int type = atoi(argv[2]), w = atoi(argv[3]), h = atoi(argv[4]), td = atoi(argv[5]);
        if (type < 1 || type > 11) die("bad type");
        int stride = type <= 5 ? (w + ppb[type] - 1) / ppb[type] : w * bpp[type];
        size_t n; uint8_t *in = slurp(argv[6], &n);
        if (n != (size_t)stride * h) die("input size != stride * height");
        out_cap = n * 2 + 1024; out_space = malloc(out_cap);
        if (setjmp(jmp)) return 1;
        int len = lz_encode(lz, type, w, h, td, in, h, stride, out_space, out_cap);
        spit(argv[7], out_space, len);
        return 0;
    }
    if ((argc >= 4 && argc <= 6 && !strcmp(argv[1], "decode")) || (argc == 3 && !strcmp(argv[1], "info"))) {
        size_t n; uint8_t *in = slurp(argv[2], &n);
        SpicePalette *pal = NULL;
        if (argc == 6) {
            size_t pn; uint8_t *pb = slurp(argv[5], &pn);
            pal = calloc(1, sizeof(*pal) + pn + 4); pal->num_ents = pn / 4;
            for (size_t i = 0; i < pn / 4; i++) pal->ents[i] = pb[4*i] | pb[4*i+1] << 8 | pb[4*i+2] << 16 | (uint32_t)pb[4*i+3] << 24;
        }
        LzImageType type; int w, h, npix, td;
        if (setjmp(jmp)) return 1;
        lz_decode_begin(lz, in, n, &type, &w, &h, &npix, &td, pal);
        if (argv[1][0] == 'i') { printf("type %d width %d height %d n_pixels %d top_down %d\n", type, w, h, npix, td); return 0; }
        int as = argc >= 5 ? atoi(argv[4]) : (int)type;
        size_t unit = (as == LZ_IMAGE_TYPE_RGB32 || as == LZ_IMAGE_TYPE_RGBA || as == LZ_IMAGE_TYPE_XXXA) ? 4 :
                      as == LZ_IMAGE_TYPE_RGB24 ? 3 : as == LZ_IMAGE_TYPE_RGB16 ? 2 : 1;
        /* A palette stream decoded as itself is n_pixels / pixels-per-byte bytes (stride * height). */
        size_t outn = (type <= LZ_IMAGE_TYPE_PLT8 && as == (int)type) ? (size_t)npix / ppb[type] : (size_t)npix * unit;
        uint8_t *out = calloc(outn ? outn : 1, 1);
        lz_decode(lz, as, out);
        spit(argv[3], out, outn);
        return 0;
    }
    die("usage: lzref encode <type> <w> <h> <top_down> <in.raw> <out.lz> | decode <in.lz> <out.raw> [<as-type> [<palette.bin>]] | info <in.lz>");
    return 4;
}
