/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Stand-in for spice-gtk's gio-coroutine.h. The real g_coroutine_condition_wait yields until the
 * condition holds, so a GLZ reference to an image that has not arrived waits for it (it may come
 * on another display channel). Here the condition is checked once: a reference to an image the
 * window does not hold fails at once, through the decoder's own checks. */
#ifndef GLZREF_GIO_COROUTINE_H
#define GLZREF_GIO_COROUTINE_H
#include <glib.h>
typedef struct GCoroutine GCoroutine;
typedef gboolean (*GConditionWaitFunc)(gpointer);
static inline GCoroutine *g_coroutine_self(void) { return NULL; }
static inline gboolean g_coroutine_condition_wait(GCoroutine *c, GConditionWaitFunc f, gpointer d)
{
    (void)c;
    return f(d);
}
#endif
