// A sampled view in another format of the same texel size than an image's list takes (vka_tex.c id_view: the class twin a shader's sampled type asks for, R32G32_SFLOAT
// over an R32G32_UINT texture): the image is remade with the format in its list, its content copied (vka_tex.c img_relist), instead of the binding reading as unbound for
// the life of an image made before the pair was learned. Free of Vulkan so the unit test (dm/host/tests/t_android_relist.c) can check it. Formats are VkFormat values.
// A remake needs a command buffer outside a render pass; one asked inside a pass is kept here (pending) for the next draw's preparation, which ends the pass for it
// (vka_tex.c vka_tex_id_pending). An image is remade at most once for a format: an entry stays as done after its try, so a refused remake does not end a pass at every draw
#ifndef VKA_RELIST_H
#define VKA_RELIST_H
#include <stdint.h>
#include "vka_fmtlist.h"

// What a view in format v of an image (own format own, list l) gets: listed: made as asked; relist: the image is remade with v in its list first (the pair is of one
// texel size and uncompressed colour, pair_ok; the image can be remade, remakable; and the list a remade image takes holds v, takes); unbound: none (the binding reads as
// unbound, as before)
enum { VKRL_LISTED, VKRL_RELIST, VKRL_UNBOUND };
static inline int vkrl_view_plan(const vkfl *l, uint32_t own, uint32_t v, int pair_ok, int remakable, int takes) {
    if (vkfl_has(l, own, v)) return VKRL_LISTED;
    return pair_ok && remakable && takes ? VKRL_RELIST : VKRL_UNBOUND;
}

// The pending remakes, by image (compared, never read: an image freed and another made at the same address has another serial)
enum { VKRL_N = 16, VKRL_TRIES = 8 };   // entries; tries put off (the image held, a pass open) before an entry is given up as done
enum { VKRL_FREE, VKRL_PENDING, VKRL_DONE };
typedef struct { const void *im; uint64_t serial; uint32_t fmt; uint8_t state, tries; } vkrl_ent;
typedef struct { vkrl_ent e[VKRL_N]; int npend; unsigned next; } vkrl;

static inline vkrl_ent *vkrl_find(vkrl *t, const void *im, uint64_t serial) {
    for (int i = 0; i < VKRL_N; i++) if (t->e[i].state != VKRL_FREE && t->e[i].im == im && t->e[i].serial == serial) return &t->e[i];
    return 0;
}
// Notes a remake of im with fmt to make outside a pass: 1 = pending now; 0 = already pending or done for that image, or no entry free (a done one is reused first)
static inline int vkrl_note(vkrl *t, const void *im, uint64_t serial, uint32_t fmt) {
    vkrl_ent *e = vkrl_find(t, im, serial);
    if (e) return 0;
    for (int i = 0; i < VKRL_N && !e; i++) if (t->e[i].state == VKRL_FREE) e = &t->e[i];
    for (int k = 0; k < VKRL_N && !e; k++) { vkrl_ent *d = &t->e[(t->next + k) % VKRL_N]; if (d->state == VKRL_DONE) { e = d; t->next = (t->next + k + 1) % VKRL_N; } }
    if (!e) return 0;
    *e = (vkrl_ent){im, serial, fmt, VKRL_PENDING, 0};
    t->npend++;
    return 1;
}
// The format im waits to be remade with, or 0
static inline uint32_t vkrl_pending(vkrl *t, const void *im, uint64_t serial) {
    if (!t->npend) return 0;
    vkrl_ent *e = vkrl_find(t, im, serial);
    return e && e->state == VKRL_PENDING ? e->fmt : 0;
}
// After a try: ok (remade), or refused for good (done either way); put_off: not possible now (the image held, a pass open): pending until VKRL_TRIES such tries
static inline void vkrl_tried(vkrl *t, const void *im, uint64_t serial, int put_off) {
    vkrl_ent *e = vkrl_find(t, im, serial);
    if (!e || e->state != VKRL_PENDING) return;
    if (put_off && ++e->tries < VKRL_TRIES) return;
    e->state = VKRL_DONE; t->npend--;
}
#endif
