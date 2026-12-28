// Texture follow (engine/gfx/vk_android/vka_texfollow.h; vka_tex.c storage_mode, vka_tex_sync.c gpb_tex_flushed, the prepare's scan): the modes and which profile key keeps its old path,
// the first-use shape tex_dirty_upload tracked, the GPU-written range set (overlap, edges, owners moving and leaving, owners that do not count), the re-upload decision, and the block-linear write-back of rendered mips, the same in every mode.
#include <stdio.h>
#include "../../gfx/vk_android/vka_texfollow.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

typedef struct { uint64_t epoch; int dead; } own;   // an image as the callback sees it
static uint64_t ep(const void *o, void *ctx) { const own *w = o; return (o == ctx || w->dead) ? 0 : w->epoch; }

#define CP (NVN_MEMORY_POOL_FLAGS_CPU_CACHED | NVN_MEMORY_POOL_FLAGS_GPU_CACHED)

// An image as vka_tex.c keeps it, through the decisions that use the header: its first use (vka_tex_get / storage_mode), a flush over it once it exists
// (gpb_tex_flushed), a CPU write the prepare re-uploads or declines (tf_skip_locked) and the block-linear write-back of a GPU write into it (tiled_wb_kind)
typedef struct { int track, tf, tf_key; } img_m;
// first use. base: the mode-0 decisions track it (data in the storage, a key in force: tex_dirty_upload's first use, tex_flush_upload's mark); first / mark: the rule's first-use
// track or its flush mark before the first use; key: the profile key the rule stands in for is set (mode 2)
static img_m first_use(int base, int first, int mark, int key) {
    img_m im = {0};
    im.track = base || first || mark;
    im.tf = vka_tf_takes(im.track, base, first, mark);
    im.tf_key = im.tf && key;
    return im;
}
static void flushed(img_m *im, int mode, int key) {   // a flush over a texture with an image (no GPU content over it)
    if (vka_tf_key(mode, key)) { im->track = 1; im->tf = 0; return; }   // gpb_tex_cpu_written: uploaded again, then followed through mode 0's path
    if (!vka_tf_follow(mode, key)) return;                   // mode 0, no key: nothing
    if (vka_tf_flush_takes(im->track)) im->tf = 1;
    if (im->tf && key) im->tf_key = 1;
    im->track = 1;
}
static void cpu_write_after_gpu_over(img_m *im, uint64_t gpu_over, uint64_t up) {   // the prepare: a GPU write over its storage, then the CPU's
    if (im->tf && !vka_tf_reupload_ok(gpu_over, up)) { im->track = 0; im->tf = 0; }
}
static int wb(const img_m *im) { return vka_tf_wb_tracked(im->track, im->tf, im->tf_key); }

int main(void) {
    // modes: unset / 0 off, 1 on with keys in force, 2 on with keys ignored; out-of-range values clamp
    CHECK(vka_tf_mode(0) == 0 && vka_tf_mode(-3) == 0 && vka_tf_mode(1) == 1 && vka_tf_mode(2) == 2 && vka_tf_mode(7) == 2, "mode clamp");
    CHECK(vka_tf_key(0, 1) && vka_tf_key(1, 1) && !vka_tf_key(2, 1) && !vka_tf_key(0, 0), "a profile key is in force in modes 0 and 1 only");
    CHECK(!vka_tf_follow(0, 0) && !vka_tf_follow(0, 1), "mode 0: no follow, key or not");
    CHECK(vka_tf_follow(1, 0) && !vka_tf_follow(1, 1), "mode 1: follow where no key, the key's old path where one is set");
    CHECK(vka_tf_follow(2, 0) && vka_tf_follow(2, 1), "mode 2: follow everywhere");

    // first-use shape (dirty_first's conditions)
    CHECK(vka_tf_first_shape(0, CP, 1, 0, 1, 0), "a sampled plain texture in a cached pool");
    CHECK(vka_tf_first_shape(0, CP, 1, 0, 0, 1), "a copy source");
    CHECK(vka_tf_first_shape(0, NVN_MEMORY_POOL_FLAGS_CPU_UNCACHED | NVN_MEMORY_POOL_FLAGS_GPU_CACHED | NVN_MEMORY_POOL_FLAGS_COMPRESSIBLE, 1, 0, 1, 0), "FFT's 0xa2 pool (pool COMPRESSIBLE is no texture flag)");
    CHECK(!vka_tf_first_shape(0, CP, 1, 0, 0, 0), "a first use as a render target / copy destination");
    CHECK(!vka_tf_first_shape(0, CP, 0, 0, 1, 0), "no pool");
    CHECK(!vka_tf_first_shape(0, CP, 1, 1, 1, 0), "a packaged layout");
    CHECK(!vka_tf_first_shape(NVN_TEXTURE_FLAGS_IMAGE, CP, 1, 0, 1, 0), "IMAGE");
    CHECK(!vka_tf_first_shape(NVN_TEXTURE_FLAGS_COMPRESSIBLE, CP, 1, 0, 1, 0), "COMPRESSIBLE texture");
    CHECK(!vka_tf_first_shape(NVN_TEXTURE_FLAGS_SPARSE, CP, 1, 0, 1, 0), "SPARSE");
    CHECK(!vka_tf_first_shape(0, NVN_MEMORY_POOL_FLAGS_CPU_NO_ACCESS, 1, 0, 1, 0), "CPU_NO_ACCESS pool");
    CHECK(!vka_tf_first_shape(0, CP | NVN_MEMORY_POOL_FLAGS_VIRTUAL, 1, 0, 1, 0), "virtual pool");

    // the range set
    vka_gwr s = {0};
    own a = {5, 0}, b = {9, 0}, c = {3, 0}, big = {2, 0};
    CHECK(vka_gwr_max(&s, 0, 100, ep, NULL) == 0, "empty set");
    CHECK(!vka_gwr_add(&s, 10, 10, &a) && !vka_gwr_add(&s, 10, 20, NULL), "empty range / no owner refused");
    CHECK(vka_gwr_add(&s, 0x2000, 0x3000, &b) && vka_gwr_add(&s, 0x1000, 0x2000, &a) && vka_gwr_add(&s, 0x5000, 0x6000, &c), "adds");
    CHECK(s.n == 3 && s.e[0].lo == 0x1000 && s.e[1].lo == 0x2000 && s.e[2].lo == 0x5000, "sorted by start");
    CHECK(vka_gwr_max(&s, 0x1800, 0x1900, ep, NULL) == 5, "inside a");
    CHECK(vka_gwr_max(&s, 0x1fff, 0x2001, ep, NULL) == 9, "across a and b: the newest");
    CHECK(vka_gwr_max(&s, 0x3000, 0x5000, ep, NULL) == 0, "the gap: ends touch, no overlap");
    CHECK(vka_gwr_max(&s, 0x0, 0x1000, ep, NULL) == 0, "ends at a's start");
    CHECK(vka_gwr_max(&s, 0x5fff, 0x7000, ep, NULL) == 3, "the last byte of c");
    CHECK(vka_gwr_max(&s, 0x1000, 0x6000, ep, &b) == 5, "the asker itself does not count");
    b.dead = 1; CHECK(vka_gwr_max(&s, 0x2000, 0x3000, ep, NULL) == 0, "a dead owner does not count"); b.dead = 0;
    // a long range starting far before the query is still found (maxlen bounds the scan back)
    CHECK(vka_gwr_add(&s, 0x100, 0x100000, &big), "long range");
    CHECK(vka_gwr_max(&s, 0x80000, 0x80010, ep, NULL) == 2, "inside the long range, past every short one");
    CHECK(vka_gwr_max(&s, 0x1800, 0x1801, ep, NULL) == 5, "a short newer range inside the long older one");
    // an owner moves (one entry per owner), and leaves
    CHECK(vka_gwr_add(&s, 0x9000, 0xa000, &a) && s.n == 4, "a moved, still 4 entries");
    CHECK(vka_gwr_max(&s, 0x1800, 0x1801, ep, NULL) == 2, "a's old range gone (only the long range left there)");
    CHECK(vka_gwr_max(&s, 0x9800, 0x9801, ep, NULL) == 5, "a's new range");
    CHECK(vka_gwr_drop(&s, &big) && !vka_gwr_drop(&s, &big) && s.n == 3, "drop once");
    CHECK(vka_gwr_max(&s, 0x80000, 0x80010, ep, NULL) == 0, "the long range gone");
    // many entries: order kept through growth
    own many[600];
    for (int i = 0; i < 600; i++) { many[i].epoch = 100 + (uint64_t)i; many[i].dead = 0; vka_gwr_add(&s, 0x1000000 + (uint64_t)(599 - i) * 0x100, 0x1000000 + (uint64_t)(599 - i) * 0x100 + 0x80, &many[i]); }
    int sorted = 1; for (int i = 1; i < s.n; i++) sorted &= s.e[i - 1].lo <= s.e[i].lo;
    CHECK(sorted && s.n == 603, "600 more, sorted");
    CHECK(vka_gwr_max(&s, 0x1000000 + 10 * 0x100, 0x1000000 + 10 * 0x100 + 1, ep, NULL) == 100 + 589, "one of many");
    CHECK(vka_gwr_max(&s, 0x1000000 + 10 * 0x100 + 0x80, 0x1000000 + 11 * 0x100, ep, NULL) == 0, "between two of many");
    vka_gwr_free(&s);

    // vka_gwr_clear: empty / disjoint / touching, full cover, right trim, left trim (sorted order preserved),
    // middle split into two remnants of the same owner, misaligned 16 KiB 64x64 vs 64x128 spans, re-add, and drop-all
    vka_gwr cs = {0};
    own g1 = {11, 0}, g2 = {22, 0}, g3 = {33, 0}, g4 = {44, 0}, g5 = {55, 0};
    CHECK(vka_gwr_clear(&cs, 0x1000, 0x2000) == 0, "clear on empty set");
    CHECK(vka_gwr_add(&cs, 0x1000, 0x3000, &g1) && vka_gwr_add(&cs, 0x2000, 0x5000, &g2) &&
          vka_gwr_add(&cs, 0x4000, 0x6000, &g3) && vka_gwr_add(&cs, 0x8000, 0x9000, &g4), "seed clear set");
    CHECK(vka_gwr_clear(&cs, 0x3000, 0x3000) == 0 && vka_gwr_clear(&cs, 0x6000, 0x8000) == 0, "empty / touching / gap clear is a no-op");
    CHECK(cs.n == 4, "no-op kept all 4 entries");
    // Full cover of g4 only
    CHECK(vka_gwr_clear(&cs, 0x8000, 0x9000) == 1 && cs.n == 3 && vka_gwr_max(&cs, 0x8000, 0x9000, ep, NULL) == 0, "full cover removes g4");
    // Left head cover of g1 [0x1000,0x3000) and g2 [0x2000,0x5000) -> g1 [0x2800,0x3000), g2 [0x2800,0x5000)
    CHECK(vka_gwr_clear(&cs, 0x1000, 0x2800) == 2 && cs.n == 3, "left trim touches g1 and g2");
    for (int i = 1; i < cs.n; i++) CHECK(cs.e[i - 1].lo <= cs.e[i].lo, "sorted after left trim");
    CHECK(vka_gwr_max(&cs, 0x1000, 0x2800, ep, NULL) == 0, "trimmed prefix cleared");
    CHECK(vka_gwr_max(&cs, 0x2800, 0x2fff, ep, NULL) == 22, "trimmed g1+g2 tail kept (g2 newest)");
    CHECK(vka_gwr_max(&cs, 0x2800, 0x2fff, ep, &g2) == 11, "g1 tail still present");
    // Right tail cover of g3 [0x4000,0x6000)
    CHECK(vka_gwr_clear(&cs, 0x5800, 0x7000) == 1 && vka_gwr_max(&cs, 0x5800, 0x7000, ep, NULL) == 0, "right trim clears g3 tail");
    CHECK(vka_gwr_max(&cs, 0x4000, 0x5800, ep, NULL) == 33, "g3 prefix kept");
    // Middle split of g2 [0x2800,0x5000) + g3 [0x4000,0x5800) via [0x3800,0x4800)
    // Expected: g1 [0x2800,0x3000), g2_L [0x2800,0x3800), g2_R [0x4800,0x5000), g3 [0x4800,0x5800)
    CHECK(vka_gwr_clear(&cs, 0x3800, 0x4800) == 2 && cs.n == 4, "middle split of g2 + left trim of g3");
    for (int i = 1; i < cs.n; i++) CHECK(cs.e[i - 1].lo <= cs.e[i].lo, "sorted after middle split");
    CHECK(vka_gwr_max(&cs, 0x3800, 0x4800, ep, NULL) == 0, "middle hole cleared");
    CHECK(vka_gwr_max(&cs, 0x3000, 0x3800, ep, NULL) == 22 && vka_gwr_max(&cs, 0x4800, 0x4fff, ep, &g3) == 22, "both g2 remnants readable");
    CHECK(vka_gwr_max(&cs, 0x4800, 0x5800, ep, NULL) == 33, "g3 remnant readable");
    // Re-add g2 after split replaces BOTH split remnants with one full entry
    CHECK(vka_gwr_add(&cs, 0x2000, 0x5000, &g2) && cs.n == 3, "re-add replaces both split remnants");
    // Split again and verify vka_gwr_drop removes ALL remnants of g2
    CHECK(vka_gwr_clear(&cs, 0x3000, 0x3800) == 1 && cs.n == 4, "split g2 again");
    CHECK(vka_gwr_drop(&cs, &g2) && cs.n == 2 && !vka_gwr_drop(&cs, &g2), "drop removes all remnants of g2");
    CHECK(vka_gwr_max(&cs, 0x2000, 0x5000, ep, NULL) == 33, "only g1/g3 left after dropping split g2");
    CHECK(vka_gwr_max(&cs, 0x2000, 0x3000, ep, NULL) == 11, "g1 intact after dropping g2");
    // Misaligned 16 KiB (64x64 RGBA8 = 0x4000) overlapping 64x128 (0x8000) across 0x200-aligned pool offsets
    vka_gwr_clear(&cs, 0, 0x10000);
    CHECK(cs.n == 0, "full wipe leaves 0 entries");
    CHECK(vka_gwr_add(&cs, 0x4080587600ull, 0x4080587600ull + 0x8000ull, &g5), "add 64x128 span at 0x200-aligned offset");
    CHECK(vka_gwr_clear(&cs, 0x4080587600ull + 0x4200ull, 0x4080587600ull + 0x8200ull) == 1, "clear overlapping 64x64 span");
    CHECK(vka_gwr_max(&cs, 0x4080587600ull, 0x4080587600ull + 0x4200ull, ep, NULL) == 55, "uncovered head of 64x128 survives");
    CHECK(vka_gwr_max(&cs, 0x4080587600ull + 0x4200ull, 0x4080587600ull + 0x8200ull, ep, NULL) == 0, "written 64x64 span cleared");
    // Growth during middle split (fill exact cap then split)
    vka_gwr_free(&cs);
    own split_own[256];
    for (int i = 0; i < 256; i++) {
        split_own[i].epoch = 1000 + (uint64_t)i; split_own[i].dead = 0;
        uint64_t base = 0x100000ull + (uint64_t)i * 0x1000ull;
        CHECK(vka_gwr_add(&cs, base, base + 0x800ull, &split_own[i]), "fill initial cap");
    }
    CHECK(cs.n == 256 && cs.cap == 256, "at exact cap 256");
    CHECK(vka_gwr_clear(&cs, 0x100200ull, 0x100400ull) == 1 && cs.n == 257 && cs.cap == 512, "middle split grows cap cleanly");
    for (int i = 1; i < cs.n; i++) CHECK(cs.e[i - 1].lo <= cs.e[i].lo, "sorted after growing split");
    CHECK(vka_gwr_drop(&cs, &split_own[0]) && cs.n == 255, "drop removes both grown remnants");
    vka_gwr_free(&cs);

    // the re-upload decision, as the prepare meets it
    uint64_t epoch = 0, up;
    up = epoch;                                   // uploaded at epoch 0
    CHECK(vka_tf_reupload_ok(0, up), "no GPU image over the storage: upload");
    uint64_t g_before = ++epoch; up = epoch;      // a GPU write over it, then the upload
    CHECK(vka_tf_reupload_ok(g_before, up), "a GPU write before the last upload: upload");
    uint64_t g_after = ++epoch;                   // a GPU write over it after the upload, then a CPU write
    CHECK(!vka_tf_reupload_ok(g_after, up), "a GPU write after the last upload: declined");

    // The block-linear write-back of GPU-rendered mips is the same in every mode: the rule never adds one mode 0 does not make, nor takes away one it makes
    // (Breath of the Wild on the AYN Thor, DM_VK_TEX_FOLLOW=1: a 96x96 render target flushed before its first use was taken by the rule's flush mark, its rendered mip was then
    // queued for a write-back mode 0 never makes, and the write-back failed on storage not placed in guest RAM: "rendered mips 0x1 not written back into its storage")
    for (int mode = 0; mode <= 2; mode++) {
        // no profile key: flushed before its first use, first used as a render target (the rule's flush mark; mode 0: a zero image)
        img_m rt = first_use(0, 0, vka_tf_follow(mode, 0), 0);
        CHECK(rt.track == (mode > 0), "mode %d: the rule's flush mark tracks the render target only with follow on", mode);
        CHECK(!wb(&rt), "mode %d: a render target the rule alone tracks is not written back (mode 0: untracked, no write-back)", mode);
        // no profile key: empty at its first sample, tracked by the rule's first-use path, rendered into later
        img_m ef = first_use(0, mode > 0, 0, 0);
        CHECK(ef.tf == (mode > 0) && !wb(&ef), "mode %d: an empty first sample the rule follows is not written back", mode);
        // no profile key: tracked by mode 0's own decisions (data at an NVN1 first sample), flushed after its first use, a GPU write over its storage after its upload, a CPU write,
        // then rendered into: mode 0 kept it tracked and writes it back
        img_m bt = first_use(1, 0, 0, 0);
        flushed(&bt, mode, 0);
        CHECK(!bt.tf, "mode %d: the flush does not make an image mode 0 tracks a follower of the rule", mode);
        cpu_write_after_gpu_over(&bt, 5, 3);
        CHECK(bt.track && wb(&bt), "mode %d: an image mode 0 tracks keeps its tracking and its write-back", mode);
        // tex_flush_upload set (Tears of the Kingdom): flushed before its first use as a render target. Mode 0 and 1: the key's mark; mode 2: the rule's mark in its place.
        // A GPU write over its storage, a CPU write: the key never stops following, so the write-back stays where mode 2 declines the re-upload
        img_m kt = first_use(vka_tf_key(mode, 1), 0, vka_tf_follow(mode, 1), 1);
        cpu_write_after_gpu_over(&kt, 5, 3);
        CHECK(wb(&kt), "mode %d: a render target tex_flush_upload tracks is written back, the rule standing in for the key or not", mode);
        // tex_flush_upload set, tex_dirty_upload not: empty at its first sample (the rule's first-use track in modes 1 and 2), flushed later, then rendered into.
        // Mode 0 and 1: the key's flush makes it tracked through mode 0's path; mode 2: the rule's flush over its own follower, in place of the key. Written back in every mode
        img_m fk = first_use(0, mode > 0, 0, 0);
        flushed(&fk, mode, 1);
        cpu_write_after_gpu_over(&fk, 5, 3);
        CHECK(wb(&fk), "mode %d: a texture tex_flush_upload marked after its first use is written back, as mode 0 with the key", mode);
    }

    printf("t_android_texfollow: %s\n", fails ? "FAILED" : "ok");
    return fails != 0;
}
