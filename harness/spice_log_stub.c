/*
 * Minimal replacement for spice-common's log.c, so the harness needs only
 * quic.c. Library assertions end the process with status 3, which lets a
 * fuzzing driver tell them apart from ordinary decode errors.
 * LGPL-2.1-or-later (part of the reference-side harness).
 */
#include <glib.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>

void spice_log(GLogLevelFlags log_level, const char *strloc, const char *function,
               const char *format, ...);

void spice_log(GLogLevelFlags log_level, const char *strloc, const char *function,
               const char *format, ...)
{
    va_list ap;
    fprintf(stderr, "quicref: spice_log(%d) %s %s: ", (int)log_level, strloc, function);
    va_start(ap, format);
    vfprintf(stderr, format, ap);
    va_end(ap);
    fputc('\n', stderr);
    if (log_level & (G_LOG_LEVEL_ERROR | G_LOG_LEVEL_CRITICAL)) {
        exit(3);
    }
}
