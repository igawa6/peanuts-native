// Image families: live resolution variants of one image share one allocation (DM_VK_IMG_FAMILY, default 0; vka_tex.c img_create_, vka_imgmem.c vka_imem_bind_fam),
// as the Metal host's image_texture does (nvn_mtl.m; docs/reference/rendering.md "Live resolution variants share physical image storage"). Pure logic, free of Android
// and Vulkan, so a unit test on Linux can check it (dm/host/tests/t_android_imgfam.c).
// An NVN texture is a description of storage in a pool. A game with dynamic resolution (Luigi's Mansion 3) initializes one description per render size at the same
// pool offset and keeps all of them live; on the console they are the same bytes. The replay keyed images by description and gave each its own memory: 8,094 MiB of
// images at the opening bus cutscene on Turnip. Here a description of the family's shape is recorded when its texture object is initialized (vkif_census), so the first
// image made of a family can take an allocation as large as the family's largest declared description, and the family's later images are bound at offset 0 of it.
// Only GPU-only (CPU_NO_ACCESS), non-sparse storage; flags exactly COMPRESSIBLE | IMAGE; single-level, single-sample 2D images without a packaged layout or stride;
// sharing stays within one pool, offset and format. A single description at an address keeps its own memory.
#ifndef VKA_IMGFAM_H
#define VKA_IMGFAM_H
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

// NVN's values (dm/gfx/nvn/include/nvn.h; vka_tex.c checks them at compile time)
#define VKIF_NVN_TARGET_2D 0x1u
#define VKIF_NVN_FLAGS (0x4u | 0x8u)        // NVN_TEXTURE_FLAGS_IMAGE | NVN_TEXTURE_FLAGS_COMPRESSIBLE
#define VKIF_NVN_POOL_CPU_NO_ACCESS 0x1u

// The family's shape (nvn_mtl.m image_shape plus image_texture's pool checks): 1 = the texture may share an allocation with its resolution variants
static inline int vkif_shape(uint32_t target, uint32_t flags, uint32_t depth, uint32_t levels, uint32_t samples, uint32_t stride, int has_layout,
                             int has_pool, uint32_t pool_flags, int pool_sparse) {
    return has_pool && !has_layout && flags == VKIF_NVN_FLAGS && target == VKIF_NVN_TARGET_2D && depth <= 1 && levels <= 1 && samples <= 1 && !stride
        && (pool_flags & VKIF_NVN_POOL_CPU_NO_ACCESS) && !pool_sparse;
}

// ---- The live descriptions of the family's shape (texture objects initialized and not finalized), by serial
typedef struct { uint64_t serial, pool; int64_t off; uint32_t format, w, h; } vkif_desc;
typedef struct { vkif_desc *e; int n, cap; } vkif_census;
static inline void vkif_del(vkif_census *c, uint64_t serial) {
    for (int i = 0; i < c->n; i++) if (c->e[i].serial == serial) { c->e[i] = c->e[--c->n]; return; }
}
// nvnTextureInitialize of a texture of the shape (an initialize again of the same serial replaces it). 0 = not recorded (no memory)
static inline int vkif_add(vkif_census *c, const vkif_desc *d) {
    vkif_del(c, d->serial);
    if (c->n == c->cap) {
        int cap = c->cap ? 2 * c->cap : 256; vkif_desc *e = (vkif_desc *)realloc(c->e, (size_t)cap * sizeof *e);
        if (!e) return 0;
        c->e = e; c->cap = cap;
    }
    c->e[c->n++] = *d;
    return 1;
}
static inline void vkif_drop_pool(vkif_census *c, uint64_t pool) {   // the pool finalized: its descriptions go
    for (int i = 0; i < c->n; ) if (c->e[i].pool == pool) c->e[i] = c->e[--c->n]; else i++;
}
// The family of (pool, off, format) a w x h image belongs to: 1 when another live description there has another size; *lw x *lh the largest (by texels) of them,
// this one included. 0: a single size at that address (its own memory, as before)
static inline int vkif_family(const vkif_census *c, uint64_t pool, int64_t off, uint32_t format, uint32_t w, uint32_t h, uint32_t *lw, uint32_t *lh) {
    int fam = 0; *lw = w; *lh = h;
    for (int i = 0; i < c->n; i++) {
        const vkif_desc *d = &c->e[i];
        if (d->pool != pool || d->off != off || d->format != format) continue;
        if (d->w != w || d->h != h) fam = 1;
        if ((uint64_t)d->w * d->h > (uint64_t)*lw * *lh) { *lw = d->w; *lh = d->h; }
    }
    return fam;
}

// ---- The shared allocations: one per family key (pool, offset, format, and what makes images alias consistently: usage, create flags, memory type), each with its
// size and the images bound to it. A larger image than any allocation of its key holds gets one of its own size (the old allocations go with their last image)
enum { VKIF_KEY = 64, VKIF_HEAPS = 256 };
typedef struct { uint8_t key[VKIF_KEY]; uint32_t klen; uint64_t h, size; int refs; } vkif_heap;
typedef struct { vkif_heap e[VKIF_HEAPS]; int n; uint64_t bytes; } vkif_heaps;
// The smallest allocation of the key that holds need bytes: its index, -1 = none
static inline int vkif_heap_find(const vkif_heaps *t, const void *key, uint32_t klen, uint64_t need) {
    int best = -1;
    for (int i = 0; i < t->n; i++)
        if (t->e[i].klen == klen && !memcmp(t->e[i].key, key, klen) && t->e[i].size >= need && (best < 0 || t->e[i].size < t->e[best].size)) best = i;
    return best;
}
// A new allocation h of size bytes, with its first image: its index, -1 = the table is full (the image keeps the allocation as its own)
static inline int vkif_heap_add(vkif_heaps *t, const void *key, uint32_t klen, uint64_t h, uint64_t size) {
    if (klen > VKIF_KEY || t->n == VKIF_HEAPS) return -1;
    vkif_heap *e = &t->e[t->n]; memset(e, 0, sizeof *e);
    memcpy(e->key, key, klen); e->klen = klen; e->h = h; e->size = size; e->refs = 1; t->bytes += size;
    return t->n++;
}
// An image of allocation h given back: 1 = it was the last (the entry is gone, the caller frees h), 0 = others hold it, -1 = not in the table
static inline int vkif_heap_unref(vkif_heaps *t, uint64_t h) {
    for (int i = 0; i < t->n; i++) if (t->e[i].h == h) {
        if (--t->e[i].refs > 0) return 0;
        t->bytes -= t->e[i].size; t->e[i] = t->e[--t->n];
        return 1;
    }
    return -1;
}
#endif
