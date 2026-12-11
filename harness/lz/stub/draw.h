/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Stub: only the SpicePalette type that lz.h needs from spice-common's draw.h. */
#ifndef LZREF_DRAW_STUB_H
#define LZREF_DRAW_STUB_H
#include <stdint.h>
#include "log.h"  /* the real draw.h gets it through mem.h */
typedef struct SpicePalette {
    uint64_t unique;
    uint16_t num_ents;
    uint32_t ents[0];
} SpicePalette;
#endif
