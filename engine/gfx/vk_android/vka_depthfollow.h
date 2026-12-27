// Whether a depth target is still the image last drawn into over its storage (vka_tex.c vka_tex_depth_follow, DM_VK_DEPTH_FOLLOW)
// On the Switch, depth buffers of several sizes over one storage are the same memory. In the replay each size has an image of its own, so an image taken up again holds what
// its own last use left, and one just made holds zeros. The table remembers, by storage address, the image drawn into last: the image before may be gone by now
#pragma once
#include <stdint.h>
enum { VKDF_N = 1024, VKDF_PROBE = 32 };   // (a power of two)
typedef struct { const void *mem, *im; } vkdf_ent;
// Notes a pass into im over mem. kept: im was noted here since it was made (an address may be used again by another image). 1: im is not the image last drawn into over mem
static inline int vkdf_note(vkdf_ent *t, const void *mem, const void *im, int kept) {
    unsigned h = (unsigned)(((uint64_t)(uintptr_t)mem >> 12) * 0x9E3779B97F4A7C15ull >> 54), k = 0;
    while (k < VKDF_PROBE && t[(h + k) % VKDF_N].mem && t[(h + k) % VKDF_N].mem != mem) k++;
    vkdf_ent *e = &t[(h + (k < VKDF_PROBE ? k : 0)) % VKDF_N];
    if (e->mem == mem && e->im == im && kept) return 0;
    e->mem = mem; e->im = im;
    return 1;
}
