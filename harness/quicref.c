/*
 * quicref: command-line driver for the spice-common QUIC reference codec.
 *
 * This file links against spice-common's quic.c (LGPL-2.1-or-later) and is
 * therefore distributed under LGPL-2.1-or-later as well. It belongs to the
 * reference side of the clean-room process: an implementer may run the binary
 * as a black box but should not need to read it.
 *
 * Usage:
 *   quicref encode <type> <width> <height> <in.raw> <out.quic>
 *   quicref decode <in.quic> <out.raw> [<as-type>]
 *   quicref info   <in.quic>
 *
 * <type> is one of gray, rgb16, rgb24, rgb32, rgba. Raw images are tightly
 * packed rows, top row first, with no padding between rows:
 *   gray   1 byte  per pixel: Y
 *   rgb16  2 bytes per pixel: little-endian uint16, bits 14..10 R, 9..5 G, 4..0 B
 *   rgb24  3 bytes per pixel: B, G, R
 *   rgb32  4 bytes per pixel: B, G, R, X (X ignored on encode, written as 0 on decode)
 *   rgba   4 bytes per pixel: B, G, R, A
 *
 * Exit status: 0 success; 1 the library returned QUIC_ERROR; 2 the library
 * raised a fatal error through the user context (for example a bad run
 * length or a truncated stream); 3 a library assertion failed; 4 usage or
 * I/O error.
 *
 * Tracing: if QUIC_TRACE names a file and the binary was built from the
 * instrumented sources (see build.sh), every entropy-coded unit the decoder
 * reads is written there, one line each:
 *   G <bitpos> <bpc> <rank> <symbol> <length>
 *   R <bitpos> <state> <melcstate-before> <runlength> <length>
 *   U <bitpos> <state> <channel> <context> <symbol> <rank> <c0,c1,...>
 * <bitpos> counts bits from the start of the stream (the header is bits
 * 0..159). <state> is "rgb" for the shared RGB state or "cN" for channel N.
 * A "U" line follows each per-channel model update; it gives the bucket's
 * rank and counters after the update (and after any halving).
 */

#include <errno.h>
#include <setjmp.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "quic.h"

/* Used by the instrumented build of quic.c; harmless otherwise. */
FILE *quic_trace_fp = NULL;
unsigned long long quic_trace_pos = 0;

typedef struct {
    QuicUsrContext usr;
    jmp_buf jmp;
    char msg[512];
} Usr;

static SPICE_GNUC_NORETURN void usr_error(QuicUsrContext *u, const char *fmt, ...)
{
    Usr *usr = (Usr *)u;
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(usr->msg, sizeof(usr->msg), fmt, ap);
    va_end(ap);
    longjmp(usr->jmp, 1);
}

static void usr_warn(QuicUsrContext *u, const char *fmt, ...)
{
    va_list ap;
    (void)u;
    fputs("quicref: library: ", stderr);
    va_start(ap, fmt);
    vfprintf(stderr, fmt, ap);
    va_end(ap);
}

static void *usr_malloc(QuicUsrContext *u, int size)
{
    (void)u;
    return malloc(size);
}

static void usr_free(QuicUsrContext *u, void *p)
{
    (void)u;
    free(p);
}

/* All input is handed over in one piece, so there is never more. */
static int usr_more_space(QuicUsrContext *u, uint32_t **io, int rows)
{
    (void)u; (void)io; (void)rows;
    return 0;
}

static int usr_more_lines(QuicUsrContext *u, uint8_t **lines)
{
    (void)u; (void)lines;
    return 0;
}

static void usr_init(Usr *usr)
{
    memset(usr, 0, sizeof(*usr));
    usr->usr.error = usr_error;
    usr->usr.warn = usr_warn;
    usr->usr.info = usr_warn;
    usr->usr.malloc = usr_malloc;
    usr->usr.free = usr_free;
    usr->usr.more_space = usr_more_space;
    usr->usr.more_lines = usr_more_lines;
}

static const struct {
    const char *name;
    QuicImageType type;
    int bytes_per_pixel;
} types[] = {
    { "gray", QUIC_IMAGE_TYPE_GRAY, 1 },
    { "rgb16", QUIC_IMAGE_TYPE_RGB16, 2 },
    { "rgb24", QUIC_IMAGE_TYPE_RGB24, 3 },
    { "rgb32", QUIC_IMAGE_TYPE_RGB32, 4 },
    { "rgba", QUIC_IMAGE_TYPE_RGBA, 4 },
};

static int type_index_by_name(const char *name)
{
    for (size_t i = 0; i < sizeof(types) / sizeof(types[0]); i++) {
        if (strcmp(types[i].name, name) == 0) {
            return (int)i;
        }
    }
    return -1;
}

static int type_index_by_value(QuicImageType t)
{
    for (size_t i = 0; i < sizeof(types) / sizeof(types[0]); i++) {
        if (types[i].type == t) {
            return (int)i;
        }
    }
    return -1;
}

static void die(const char *fmt, ...)
{
    va_list ap;
    fputs("quicref: ", stderr);
    va_start(ap, fmt);
    vfprintf(stderr, fmt, ap);
    va_end(ap);
    fputc('\n', stderr);
    exit(4);
}

static uint8_t *read_file(const char *path, size_t *len)
{
    FILE *f = fopen(path, "rb");
    if (!f) {
        die("cannot open %s: %s", path, strerror(errno));
    }
    size_t cap = 1 << 16, n = 0;
    uint8_t *buf = malloc(cap);
    for (;;) {
        if (n == cap) {
            cap *= 2;
            buf = realloc(buf, cap);
        }
        size_t r = fread(buf + n, 1, cap - n, f);
        if (r == 0) {
            break;
        }
        n += r;
    }
    fclose(f);
    *len = n;
    return buf;
}

static void write_file(const char *path, const void *data, size_t len)
{
    FILE *f = fopen(path, "wb");
    if (!f || fwrite(data, 1, len, f) != len || fclose(f) != 0) {
        die("cannot write %s", path);
    }
}

static int cmd_encode(int argc, char **argv)
{
    if (argc != 7) {
        die("usage: quicref encode <type> <width> <height> <in.raw> <out.quic>");
    }
    int ti = type_index_by_name(argv[2]);
    if (ti < 0) {
        die("unknown type %s", argv[2]);
    }
    long width = strtol(argv[3], NULL, 10);
    long height = strtol(argv[4], NULL, 10);
    if (width <= 0 || height <= 0 || width > 1 << 20 || height > 1 << 20) {
        die("bad size");
    }
    size_t raw_len;
    uint8_t *raw = read_file(argv[5], &raw_len);
    size_t stride = (size_t)width * types[ti].bytes_per_pixel;
    if (raw_len != stride * (size_t)height) {
        die("raw size %zu, expected %zu", raw_len, stride * (size_t)height);
    }

    /* Worst case is under 4 words per pixel (4 channels x 26 bits + a run code). */
    size_t nwords = (size_t)width * (size_t)height * 4 + 64;
    uint32_t *out = calloc(nwords, 4);

    Usr usr;
    usr_init(&usr);
    QuicContext *q = quic_create(&usr.usr);
    if (!q) {
        die("quic_create failed");
    }
    if (setjmp(usr.jmp)) {
        fprintf(stderr, "quicref: fatal: %s", usr.msg);
        return 2;
    }
    int words = quic_encode(q, types[ti].type, (int)width, (int)height, raw, (unsigned)height,
                            (int)stride, out, (unsigned)nwords);
    if (words <= 0) {
        fprintf(stderr, "quicref: quic_encode returned %d\n", words);
        return 1;
    }
    write_file(argv[6], out, (size_t)words * 4);
    quic_destroy(q);
    free(out);
    free(raw);
    return 0;
}

static int cmd_decode(int argc, char **argv, int info_only)
{
    if ((info_only && argc != 3) || (!info_only && (argc < 4 || argc > 5))) {
        die("usage: quicref decode <in.quic> <out.raw> [<as-type>] | quicref info <in.quic>");
    }
    size_t in_len;
    uint8_t *in = read_file(argv[2], &in_len);
    /* Like the SPICE client, use only whole 32-bit words. */
    size_t nwords = in_len / 4;
    uint32_t *words = calloc(nwords ? nwords : 1, 4);
    memcpy(words, in, nwords * 4);

    const char *trace = getenv("QUIC_TRACE");
    if (trace && *trace && !info_only) {
        quic_trace_fp = fopen(trace, "w");
        if (!quic_trace_fp) {
            die("cannot open trace %s", trace);
        }
    }
    quic_trace_pos = 0;

    Usr usr;
    usr_init(&usr);
    QuicContext *q = quic_create(&usr.usr);
    if (!q) {
        die("quic_create failed");
    }
    if (setjmp(usr.jmp)) {
        if (quic_trace_fp) {
            fclose(quic_trace_fp);
        }
        fprintf(stderr, "quicref: fatal: %s", usr.msg);
        return 2;
    }
    QuicImageType type;
    int width, height;
    if (quic_decode_begin(q, words, (unsigned)nwords, &type, &width, &height) != QUIC_OK) {
        fprintf(stderr, "quicref: quic_decode_begin failed\n");
        return 1;
    }
    int ti = type_index_by_value(type);
    printf("%s %d %d\n", ti >= 0 ? types[ti].name : "invalid", width, height);
    if (info_only) {
        return 0;
    }
    int oi = argc == 5 ? type_index_by_name(argv[4]) : ti;
    if (oi < 0) {
        die("unknown output type");
    }
    size_t stride = (size_t)width * types[oi].bytes_per_pixel;
    uint8_t *out = calloc(stride * (size_t)height, 1);
    if (quic_decode(q, types[oi].type, out, (int)stride) != QUIC_OK) {
        fprintf(stderr, "quicref: quic_decode failed\n");
        return 1;
    }
    if (quic_trace_fp) {
        fprintf(quic_trace_fp, "E %llu\n", quic_trace_pos);
        fclose(quic_trace_fp);
    }
    write_file(argv[3], out, stride * (size_t)height);
    quic_destroy(q);
    free(out);
    free(words);
    free(in);
    return 0;
}

int main(int argc, char **argv)
{
    if (argc >= 2 && strcmp(argv[1], "encode") == 0) {
        return cmd_encode(argc, argv);
    }
    if (argc >= 2 && strcmp(argv[1], "decode") == 0) {
        return cmd_decode(argc, argv, 0);
    }
    if (argc >= 2 && strcmp(argv[1], "info") == 0) {
        return cmd_decode(argc, argv, 1);
    }
    die("usage: quicref encode|decode|info ...");
    return 4;
}
