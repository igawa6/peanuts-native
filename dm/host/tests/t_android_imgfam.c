// PEANUTS: image families (dm/gfx/vk_android/vka_imgfam.h; vka_tex.c img_create_, vka_imgmem.c vka_imem_bind_fam, DM_VK_IMG_FAMILY): which textures may share one
// allocation with their resolution variants, the live descriptions a family is sized by, and the allocations' lifetime.
// The model: Luigi's Mansion 3's dynamic resolution, one description per render size at the same pool offset, all live, the game drawing at one of them at a time.
// The replay gave each its own image memory (8,094 MiB of images at the opening bus cutscene on Turnip); here they take one allocation the size of the largest
#include <stdio.h>
#include <stdint.h>
#include "../../gfx/vk_android/vka_imgfam.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

#define IMG_RT (0x4u | 0x8u)   // IMAGE | COMPRESSIBLE
#define POOL 0x7000000000ull
#define FMT_RGBA16F 0x2a

// The bytes an image of w x h takes (the driver's requirement, monotonic in the texels for one format)
static uint64_t req(uint32_t w, uint32_t h) { return (uint64_t)w * h * 8 + 4096; }
typedef struct { uint64_t pool; int64_t off; uint32_t format; } key;

// The replay's binding of one image (vka_imem_bind_fam's table use): the allocation's handle; *fresh when it was made
static uint64_t g_next = 1;
static uint64_t bind(vkif_heaps *t, const vkif_census *c, uint64_t pool, int64_t off, uint32_t fmt, uint32_t w, uint32_t h, int *fam, int *fresh) {
    uint32_t lw, lh; *fresh = 0;
    *fam = vkif_family(c, pool, off, fmt, w, h, &lw, &lh);
    if (!*fam) return 0;   // its own memory
    key k = {pool, off, fmt}; uint64_t need = req(w, h), cap = req(lw, lh) > need ? req(lw, lh) : need;
    int i = vkif_heap_find(t, &k, sizeof k, need);
    if (i >= 0) { t->e[i].refs++; return t->e[i].h; }
    uint64_t h_ = g_next++; *fresh = 1;
    return vkif_heap_add(t, &k, sizeof k, h_, cap) >= 0 ? h_ : 0;
}

int main(void) {
    // the shape (nvn_mtl.m image_shape and image_texture's pool checks)
    CHECK(vkif_shape(1, IMG_RT, 1, 1, 1, 0, 0, 1, 0x1, 0), "a GPU-only single-level 2D render image: in");
    CHECK(vkif_shape(1, IMG_RT, 0, 0, 0, 0, 0, 1, 0x1 | 0x10, 0), "depth, levels and samples 0 count as 1; other pool flags beside CPU_NO_ACCESS: in");
    CHECK(!vkif_shape(1, IMG_RT, 1, 1, 1, 0, 0, 1, 0x0, 0), "a pool the CPU can write: out (its content may be the CPU's)");
    CHECK(!vkif_shape(1, IMG_RT, 1, 1, 1, 0, 0, 1, 0x1, 1), "a sparse pool: out");
    CHECK(!vkif_shape(1, IMG_RT, 1, 1, 1, 0, 0, 0, 0x1, 0), "no pool: out");
    CHECK(!vkif_shape(1, IMG_RT, 1, 2, 1, 0, 0, 1, 0x1, 0), "mipmapped: out");
    CHECK(!vkif_shape(1, IMG_RT, 1, 1, 4, 0, 0, 1, 0x1, 0), "multisampled: out");
    CHECK(!vkif_shape(5, IMG_RT, 1, 1, 1, 0, 0, 1, 0x1, 0) && !vkif_shape(1, IMG_RT, 4, 1, 1, 0, 0, 1, 0x1, 0), "a 2D array or a 3D texture: out");
    CHECK(!vkif_shape(1, 0x8, 1, 1, 1, 0, 0, 1, 0x1, 0) && !vkif_shape(1, IMG_RT | 0x1, 1, 1, 1, 0, 0, 1, 0x1, 0), "flags other than exactly IMAGE | COMPRESSIBLE: out");
    CHECK(!vkif_shape(1, IMG_RT, 1, 1, 1, 256, 0, 1, 0x1, 0) && !vkif_shape(1, IMG_RT, 1, 1, 1, 0, 1, 1, 0x1, 0), "a stride or a packaged layout: out");

    vkif_census c = {0}; vkif_heaps t = {0};
    // a single description at an address: no family, its own memory as before
    { vkif_desc d = {1, POOL, 0x100000, FMT_RGBA16F, 1920, 1080}; vkif_add(&c, &d);
      uint32_t lw, lh; CHECK(!vkif_family(&c, POOL, 0x100000, FMT_RGBA16F, 1920, 1080, &lw, &lh), "one description: no family");
      vkif_add(&c, &d); CHECK(c.n == 1, "initialized again: replaced, not added (%d)", c.n); }

    // Luigi's Mansion 3: the render sizes the controller may pick, initialized at the same offset, all live
    static const uint32_t W[] = {1600, 1280, 1920, 1440, 1088}, H[] = {900, 720, 1080, 810, 612};
    const int64_t OFF = 0x2000000;
    for (int i = 0; i < 5; i++) { vkif_desc d = {10 + (uint64_t)i, POOL, OFF, FMT_RGBA16F, W[i], H[i]}; CHECK(vkif_add(&c, &d), "description %d recorded", i); }
    { uint32_t lw, lh; CHECK(vkif_family(&c, POOL, OFF, FMT_RGBA16F, 1280, 720, &lw, &lh) && lw == 1920 && lh == 1080, "a family; its largest is 1920x1080 (%ux%u)", lw, lh); }
    // the first image used is a small one: the allocation is the largest description's size already
    int fam, fresh; uint64_t a = bind(&t, &c, POOL, OFF, FMT_RGBA16F, 1280, 720, &fam, &fresh);
    CHECK(fam && fresh && a && t.n == 1 && t.e[0].size == req(1920, 1080), "the first image makes the allocation, sized %llu for 1920x1080 (%llu)", (unsigned long long)req(1920, 1080), (unsigned long long)t.e[0].size);
    uint64_t total_before = 0, total_after = t.bytes;
    for (int i = 0; i < 5; i++) { total_before += req(W[i], H[i]);
        uint64_t b = bind(&t, &c, POOL, OFF, FMT_RGBA16F, W[i], H[i], &fam, &fresh);
        CHECK(fam && b == a && !fresh, "%ux%u: bound to the same allocation, not made", W[i], H[i]); }
    total_after = t.bytes;
    CHECK(t.n == 1 && t.e[0].refs == 6, "one allocation, six images (%d, %d)", t.n, t.e[0].refs);
    CHECK(total_after * 3 < total_before, "%.1f MiB for the family instead of %.1f MiB", total_after / 1048576.0, total_before / 1048576.0);

    // sharing stays within one pool, offset and format
    { vkif_desc o1 = {30, POOL, OFF, FMT_RGBA16F + 1, 960, 540}, o2 = {31, POOL, OFF + 0x1000000, FMT_RGBA16F, 960, 540}, o3 = {32, POOL + 0x100000000ull, OFF, FMT_RGBA16F, 960, 540};
      vkif_add(&c, &o1); vkif_add(&c, &o2); vkif_add(&c, &o3);
      uint32_t lw, lh;
      CHECK(!vkif_family(&c, POOL, OFF, FMT_RGBA16F + 1, 960, 540, &lw, &lh), "another format at the offset: its own");
      CHECK(!vkif_family(&c, POOL, OFF + 0x1000000, FMT_RGBA16F, 960, 540, &lw, &lh), "another offset: its own");
      CHECK(!vkif_family(&c, POOL + 0x100000000ull, OFF, FMT_RGBA16F, 960, 540, &lw, &lh), "another pool: its own");
      vkif_desc o4 = {33, POOL, OFF, FMT_RGBA16F, 960, 540}; vkif_add(&c, &o4);
      CHECK(vkif_family(&c, POOL, OFF, FMT_RGBA16F, 960, 540, &lw, &lh) && lw == 1920, "a new size at the family's address joins it (%u)", lw); }

    // a description declared later, larger than the allocation: an allocation of its own size; the old one stays with its images
    { vkif_desc big = {40, POOL, OFF, FMT_RGBA16F, 2560, 1440}; vkif_add(&c, &big);
      uint64_t b = bind(&t, &c, POOL, OFF, FMT_RGBA16F, 2560, 1440, &fam, &fresh);
      CHECK(fam && fresh && b != a && t.n == 2, "larger than the allocation: a new one (%d allocations)", t.n);
      uint64_t s = bind(&t, &c, POOL, OFF, FMT_RGBA16F, 1280, 720, &fam, &fresh);
      CHECK(s == a && !fresh, "a small image takes the smallest allocation that holds it");
      CHECK(vkif_heap_unref(&t, b) == 1 && t.n == 1, "the larger allocation's only image gone: freed"); }

    // finalized texture objects and pools
    vkif_del(&c, 40);
    for (int i = 1; i < 5; i++) vkif_del(&c, 10 + (uint64_t)i);
    { uint32_t lw, lh; CHECK(vkif_family(&c, POOL, OFF, FMT_RGBA16F, 1600, 900, &lw, &lh) && lw == 1600 && lh == 900, "1600x900 and 960x540 left: still a family, largest 1600x900 (%ux%u)", lw, lh);
      vkif_del(&c, 30); vkif_del(&c, 31); vkif_del(&c, 32);
      vkif_drop_pool(&c, POOL);
      CHECK(c.n == 0, "the pool finalized: its descriptions gone (%d left)", c.n); }
    // the images go with their textures, the allocation with the last of them
    { int r = 0, last = -1; for (int k = 0; k < 7; k++) { r = vkif_heap_unref(&t, a); if (r == 1) last = k; }
      CHECK(last == 6 && t.n == 0 && t.bytes == 0, "freed with its seventh and last image (%d), nothing counted after", last);
      CHECK(vkif_heap_unref(&t, a) == -1, "given back again: not in the table"); }
    // a full table: the image keeps the allocation as its own
    { vkif_heaps f = {0}; key k = {1, 2, 3}; int ok = 1; for (int i = 0; i < VKIF_HEAPS; i++) ok &= vkif_heap_add(&f, &k, sizeof k, 100 + (uint64_t)i, 4096) == i;
      CHECK(ok && vkif_heap_add(&f, &k, sizeof k, 9999, 4096) == -1, "a full table refuses a new allocation"); }
    free(c.e);
    if (fails) { printf("t_android_imgfam: %d FAILED\n", fails); return 1; }
    printf("t_android_imgfam: ok (shape, census, one allocation for a resolution family, separation, a larger late description, lifetime)\n");
    return 0;
}
