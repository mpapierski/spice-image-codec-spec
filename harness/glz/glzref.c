/* SPDX-License-Identifier: LGPL-2.1-or-later
 * glzref: command-line driver for SPICE's GLZ codec. It links the SPICE server's encoder
 * (server/glz-encoder*.c) and spice-gtk's decoder (src/decode-glz.c), both LGPL-2.1-or-later.
 *
 *   glzref encode <window-pixels> <max-encoders> <list> <outdir>
 *       Encodes a sequence of images through one shared dictionary. <list> has one image per
 *       line: <encoder> <type> <width> <height> <top_down> <segment-rows> <raw-file>
 *       <raw-file> holds the rows in memory order, stride bytes each (as glz_encode takes them):
 *       ceil(w/ppb) for palette types, w * 2, 3 or 4 for RGB16, RGB24, RGB32 and RGBA. Each
 *       image is fed to the dictionary in segments of <segment-rows> rows (0: all at once).
 *       Writes <outdir>/<k>.glz for the k-th line, counting from 0, and prints
 *       "<k> <image-id> <bytes>" for each.
 *   glzref decode <outdir> <stream>[:<palette>]...
 *       Decodes the streams in the order given, through one decoder window. Each stream is read
 *       into a buffer of exactly its size. A palette file (little-endian 32-bit entries) after a
 *       colon is passed to the decoder with that stream; without one the decoder gets NULL, as
 *       in the SPICE client. For the k-th stream it writes <outdir>/<k>.raw, the
 *       decoded surface in stream order (the first row the stream codes comes first), |stride|
 *       bytes a row, and prints one line:
 *         "<k> ok <id> <type> <width> <height> <top_down> <stride>"
 *         "<k> critical <count> <first message>"   (a g_return_*_if_fail check failed)
 *       A missing reference does not wait: the coroutine stub returns at once (see stub/).
 *       Outputs over GLZREF_MAX_DUMP bytes (default 2^28) are not written.
 *
 * Exit: 0 done (even if a stream logged a critical), 1 encoder error (usr->error),
 * 4 usage or I/O error. A crash in the decoder ends the process with its signal. */
#include <setjmp.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <glib.h>
#include <pixman.h>

#include "glz-encoder.h"
#include "decode.h"
#include "common/canvas_utils.h"

static void die(const char *m) { fprintf(stderr, "glzref: %s\n", m); exit(4); }

static uint8_t *slurp(const char *path, size_t *n) {
    FILE *f = fopen(path, "rb"); if (!f) die("cannot open input");
    fseek(f, 0, SEEK_END); long l = ftell(f); fseek(f, 0, SEEK_SET);
    uint8_t *b = malloc(l ? (size_t)l : 1); if (!b) die("out of memory");
    if (l && fread(b, 1, (size_t)l, f) != (size_t)l) die("read failed");
    fclose(f); *n = (size_t)l; return b;
}
static void spit(const char *path, const void *b, size_t n) {
    FILE *f = fopen(path, "wb"); if (!f || fwrite(b, 1, n, f) != n || fclose(f)) die("write failed");
}

/* ---------------------------------------------------------------- encoder */

static jmp_buf enc_jmp;
static uint8_t *seg_next; static unsigned seg_rows_left, seg_rows; static int seg_stride;

SPICE_GNUC_PRINTF(2, 3) static void e_error(GlzEncoderUsrContext *u, const char *fmt, ...) {
    va_list ap; (void)u; va_start(ap, fmt);
    fprintf(stderr, "glzref: encoder error: "); vfprintf(stderr, fmt, ap); va_end(ap);
    longjmp(enc_jmp, 1);
}
SPICE_GNUC_PRINTF(2, 3) static void e_quiet(GlzEncoderUsrContext *u, const char *fmt, ...) { (void)u; (void)fmt; }
static void *e_malloc(GlzEncoderUsrContext *u, size_t n) { (void)u; return malloc(n); }
static void e_free(GlzEncoderUsrContext *u, void *p) { (void)u; free(p); }
static int e_more_lines(GlzEncoderUsrContext *u, uint8_t **lines) {
    (void)u;
    if (!seg_rows_left) return 0;
    unsigned n = seg_rows_left < seg_rows ? seg_rows_left : seg_rows;
    *lines = seg_next; seg_next += (size_t)n * seg_stride; seg_rows_left -= n;
    return (int)n;
}
static int e_more_space(GlzEncoderUsrContext *u, uint8_t **p) { (void)u; (void)p; return 0; }
static void e_free_image(GlzEncoderUsrContext *u, GlzUsrImageContext *i) { (void)u; (void)i; }
static GlzEncoderUsrContext eusr = {
    .error = e_error, .warn = e_quiet, .info = e_quiet, .malloc = e_malloc, .free = e_free,
    .more_lines = e_more_lines, .more_space = e_more_space, .free_image = e_free_image,
};

static const int ppb[] = {0, 8, 8, 2, 2, 1};
static const int bpp[] = {0, 1, 1, 1, 1, 1, 2, 3, 4, 4, 4, 1};

static int cmd_encode(int argc, char **argv) {
    if (argc != 6) die("usage: glzref encode <window-pixels> <max-encoders> <list> <outdir>");
    unsigned window = (unsigned)strtoul(argv[2], NULL, 10);
    unsigned max_enc = (unsigned)strtoul(argv[3], NULL, 10);
    if (max_enc < 1 || max_enc > 255) die("max-encoders must be 1..255");
    if (setjmp(enc_jmp)) return 1;
    GlzEncDictContext *dict = glz_enc_dictionary_create(window, max_enc, &eusr);
    if (!dict) die("dictionary creation failed");
    GlzEncoderContext **enc = calloc(max_enc, sizeof(*enc));
    for (unsigned i = 0; i < max_enc; i++) {
        enc[i] = glz_encoder_create((uint8_t)i, dict, &eusr);
        if (!enc[i]) die("encoder creation failed");
    }
    FILE *list = fopen(argv[4], "r"); if (!list) die("cannot open list");
    char raw[4096]; unsigned e; int type, w, h, td; unsigned rows; int k = 0;
    while (fscanf(list, "%u %d %d %d %d %u %4095s", &e, &type, &w, &h, &td, &rows, raw) == 7) {
        if (e >= max_enc) die("encoder number out of range");
        if (type < 1 || type > 9) die("type must be 1..9");
        if (w < 1 || h < 1) die("width and height must be positive");
        int stride = type <= 5 ? (w + ppb[type] - 1) / ppb[type] : w * bpp[type];
        size_t n; uint8_t *in = slurp(raw, &n);   /* kept: the dictionary points into it */
        if (n != (size_t)stride * h) die("raw size != stride * height");
        seg_rows = rows ? rows : (unsigned)h;
        if (seg_rows > (unsigned)h) seg_rows = (unsigned)h;
        seg_stride = stride;
        unsigned first = seg_rows;
        seg_next = in + (size_t)first * stride; seg_rows_left = (unsigned)h - first;
        size_t cap = (size_t)stride * h * 2 + 4096;
        uint8_t *out = malloc(cap); if (!out) die("out of memory");
        GlzEncDictImageContext *ctx = NULL;
        int len = glz_encode(enc[e], (LzImageType)type, w, h, td, in, first, stride,
                             out, (unsigned)cap, NULL, &ctx);
        char path[4200]; snprintf(path, sizeof path, "%s/%d.glz", argv[5], k);
        spit(path, out, (size_t)len);
        /* the image id is header bytes 21..28, big-endian */
        uint64_t id = 0; for (int i = 0; i < 8; i++) id = (id << 8) | out[21 + i];
        printf("%d %llu %d\n", k, (unsigned long long)id, len);
        free(out); k++;
    }
    fclose(list);
    return 0;
}

/* ---------------------------------------------------------------- decoder */

static int criticals; static char first_critical[512];
static void log_handler(const gchar *domain, GLogLevelFlags level, const gchar *msg, gpointer d) {
    (void)domain; (void)d;
    if (level & (G_LOG_LEVEL_CRITICAL | G_LOG_LEVEL_WARNING | G_LOG_LEVEL_ERROR)) {
        if (!criticals++) snprintf(first_critical, sizeof first_critical, "%s", msg);
    }
}

static int cmd_decode(int argc, char **argv) {
    if (argc < 4) die("usage: glzref decode <outdir> <stream>...");
    g_log_set_default_handler(log_handler, NULL);
    SpiceGlzDecoderWindow *win = glz_decoder_window_new();
    SpiceGlzDecoder *dec = glz_decoder_new(win);
    for (int k = 0; k + 3 < argc; k++) {
        char spec[4200]; snprintf(spec, sizeof spec, "%s", argv[k + 3]);
        SpicePalette *pal = NULL;
        char *colon = strrchr(spec, ':');
        if (colon) {
            *colon = 0;
            size_t pn; uint8_t *pb = slurp(colon + 1, &pn);
            if (pn % 4 || pn == 0) die("palette size must be a positive multiple of 4");
            pal = malloc(sizeof(SpicePalette) + pn);
            pal->unique = 0; pal->num_ents = (uint16_t)(pn / 4);
            for (size_t i = 0; i < pn / 4; i++)
                pal->ents[i] = (uint32_t)pb[4*i] | (uint32_t)pb[4*i+1] << 8 |
                               (uint32_t)pb[4*i+2] << 16 | (uint32_t)pb[4*i+3] << 24;
            free(pb);
        }
        size_t n; uint8_t *in = slurp(spec, &n);
        LzDecodeUsrData ud = { NULL };
        criticals = 0; first_critical[0] = 0;
        dec->ops->decode(dec, in, pal, &ud);
        if (criticals) {
            for (char *c = first_critical; *c; c++) if (*c == '\n') *c = ' ';
            printf("%d critical %d %s\n", k, criticals, first_critical);
        }
        if (ud.out_surface) {
            pixman_image_t *s = ud.out_surface;
            int hgt = pixman_image_get_height(s), stride = pixman_image_get_stride(s);
            size_t row = (size_t)(stride < 0 ? -stride : stride);
            uint8_t *data = (uint8_t *)pixman_image_get_data(s);
            /* a header can claim a huge image: write the output only up to a limit */
            const char *lim = getenv("GLZREF_MAX_DUMP");
            size_t max_dump = lim ? (size_t)strtoull(lim, NULL, 10) : ((size_t)1 << 28);
            if (row * (size_t)hgt <= max_dump && data) {
                uint8_t *buf = malloc(row * (size_t)hgt + 1);
                if (!buf) die("out of memory");
                /* stream order: for a negative stride (bottom-up) the stream's first row is
                   the last pixman row, the lowest address */
                for (int r = 0; r < hgt; r++) {
                    int pr = stride < 0 ? hgt - 1 - r : r;
                    memcpy(buf + row * r, data + (ptrdiff_t)stride * pr, row);
                }
                char path[4200]; snprintf(path, sizeof path, "%s/%d.raw", argv[2], k);
                spit(path, buf, row * (size_t)hgt);
                free(buf);
            }
            if (!criticals) {
                uint64_t id = 0; for (int i = 0; i < 8 && n >= 29; i++) id = (id << 8) | in[21 + i];
                printf("%d ok %llu %d %d %d %d %d\n", k, (unsigned long long)id, in[8] & 0x0f,
                       pixman_image_get_width(s), hgt, (in[8] >> 4) ? 1 : 0, stride);
            }
            /* the window holds its own reference to the surface */
            pixman_image_unref(s);
        } else if (!criticals) {
            printf("%d critical 0 no surface\n", k);
        }
        fflush(stdout);
        /* the input buffer is not freed: the reference does not keep pointers into it, but
           freeing it is not needed for a short run */
    }
    glz_decoder_destroy(dec);
    glz_decoder_window_destroy(win);
    return 0;
}

int main(int argc, char **argv) {
    if (argc >= 2 && !strcmp(argv[1], "encode")) return cmd_encode(argc, argv);
    if (argc >= 2 && !strcmp(argv[1], "decode")) return cmd_decode(argc, argv);
    die("usage: glzref encode ... | glzref decode ...");
    return 4;
}
