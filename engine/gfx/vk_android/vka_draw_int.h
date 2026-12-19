// What the files of the draw path share (vka_draw.c and the files split from it: vka_dstate.c, vka_ndsr.c, vka_drawdiag.c). Private to them; the rest of the
// replay uses vka.h
#pragma once
#include "vka.h"
#pragma GCC visibility push(hidden)   // (the library's own: reached without the GOT, as the statics these were)

// vka_dstate.c: the queue's state records
extern int g_vattr_clear;   // DM_VK_VATTR_CLEAR (vka_draw_sub_begin reads it live)

// vka_draw.c
int prog_ps(const prog_t *p, vka_progsh *ps);   // a program's shaders by its serial (beside resolve)

#pragma GCC visibility pop
