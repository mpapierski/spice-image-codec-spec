/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Stand-in for spice-gtk's decode.h, without the canvas: the GLZ decoder interface types are
 * copied from spice-common's common/canvas_base.h (commit 242a9d51). */
#ifndef GLZREF_DECODE_H
#define GLZREF_DECODE_H
#include <stdint.h>
#include <glib.h>
#include "common/draw.h"

typedef struct _SpiceGlzDecoder SpiceGlzDecoder;
typedef struct {
    void (*decode)(SpiceGlzDecoder *decoder,
                   uint8_t *data,
                   SpicePalette *plt,
                   void *usr_data);
} SpiceGlzDecoderOps;
struct _SpiceGlzDecoder {
  SpiceGlzDecoderOps *ops;
};

typedef struct SpiceGlzDecoderWindow SpiceGlzDecoderWindow;
SpiceGlzDecoderWindow *glz_decoder_window_new(void);
void glz_decoder_window_clear(SpiceGlzDecoderWindow *w);
void glz_decoder_window_destroy(SpiceGlzDecoderWindow *w);
SpiceGlzDecoder *glz_decoder_new(SpiceGlzDecoderWindow *w);
void glz_decoder_destroy(SpiceGlzDecoder *d);
#endif
