"""The storage of a block-linear texture the GPU drew into becomes placed memory, so that its write-back happens (GitHub issue #286).

A memory pool becomes Vulkan memory when the GPU is first given an address in it, and drawing into a block-linear texture gives none. Tomodachi Life makes a pool for each texture:
the pool of its face paint was never placed, the write-back found no storage, and the game saved what the pool held before the drawing. The write-back now asks for the storage.
It asks while a submission is recorded, so the ask must not wait for a give-back, which may wait for that very submission.

WriteBack compiles the write-back of vka_tex_sync.c as it is, with stand-ins for Vulkan and the pools; PoolAsk the ask of vka_mem.c with the real list of give-backs (vka_pend.h).
"""
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
VK = ROOT / 'engine/gfx/vk_android'
SYNC, MEM = VK / 'vka_tex_sync.c', VK / 'vka_mem.c'


def function(src, name):
    """The definition of a function that starts in the first column, or '' when the source has none."""
    m = re.search(r'^(?:static )?[A-Za-z_][\w ]*[ *]' + name + r'\([^;{]*\) \{.*\n', src, re.M)
    if not m:
        return ''
    if m.group().count('{') == m.group().count('}'):
        return m.group()   # (all of it on one line)
    return src[m.start():src.index('\n}\n', m.start()) + 3]


def line(src, start):
    """The one source line that starts with this text."""
    i = src.index('\n' + start) + 1
    return src[i:src.index('\n', i) + 1]


WB_PRELUDE = r'''
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <vulkan/vulkan_core.h>
#include "nvn.h"
#include "../tex/nvn_deswizzle.h"
#include "../vk_android/vka_texfollow.h"
#include "../vk_android/vka_block_linear_spv.h"

static int g_red;
#define VLOG(...) ((void)sizeof(printf(__VA_ARGS__)))
#define VRED_ONCE(...) (g_red++, VLOG(__VA_ARGS__))
#define CHECK(c, ...) do { if (!(c)) { fprintf(stderr, "line %d: %s: ", __LINE__, #c); fprintf(stderr, __VA_ARGS__); fprintf(stderr, "\n"); exit(2); } } while (0)

typedef struct { VkFormat vk, view; uint8_t kind, srgb, bpb, bw, bh; } vka_fmt;
typedef struct { VkBuffer buf; uint8_t *ptr; VkDeviceSize off; } vka_span;
typedef struct vka_img {
    uint64_t serial; const uint8_t *mem; nvn_texdesc d; nvn_texlayout L; VkImage img; vka_fmt f; VkImageAspectFlags aspect;
    uint32_t w, h, layers, levels, samples;
    int refs, track, wb_pending; uint32_t tiled_wb_levels; uint8_t wb_asked, wb_later; uint64_t wb_fence;
    uint8_t tf, tf_key; const void *pool; uint64_t pgen;
} vka_img;
static struct { VkDevice dev; VkPhysicalDeviceProperties props; } V;
static pthread_mutex_t g_tmu = PTHREAD_MUTEX_INITIALIZER;

// The device: what the write-back records
static int g_dispatches; static VkDeviceSize g_dst;   // g_dst: where in guest memory the last dispatch writes (the stand-in's one buffer starts at address 0)
static VkDeviceSize g_dst_base;
static VkResult mk_setlayout(VkDevice d, const VkDescriptorSetLayoutCreateInfo *i, const VkAllocationCallbacks *a, VkDescriptorSetLayout *o) { (void)d; (void)i; (void)a; *o = (VkDescriptorSetLayout)1; return VK_SUCCESS; }
static void rm_setlayout(VkDevice d, VkDescriptorSetLayout l, const VkAllocationCallbacks *a) { (void)d; (void)l; (void)a; }
static VkResult mk_layout(VkDevice d, const VkPipelineLayoutCreateInfo *i, const VkAllocationCallbacks *a, VkPipelineLayout *o) { (void)d; (void)i; (void)a; *o = (VkPipelineLayout)1; return VK_SUCCESS; }
static void rm_layout(VkDevice d, VkPipelineLayout l, const VkAllocationCallbacks *a) { (void)d; (void)l; (void)a; }
static VkResult mk_module(VkDevice d, const VkShaderModuleCreateInfo *i, const VkAllocationCallbacks *a, VkShaderModule *o) { (void)d; (void)i; (void)a; *o = (VkShaderModule)1; return VK_SUCCESS; }
static void rm_module(VkDevice d, VkShaderModule m, const VkAllocationCallbacks *a) { (void)d; (void)m; (void)a; }
static VkResult mk_pipe(VkDevice d, VkPipelineCache c, uint32_t n, const VkComputePipelineCreateInfo *i, const VkAllocationCallbacks *a, VkPipeline *o) { (void)d; (void)c; (void)n; (void)i; (void)a; *o = (VkPipeline)1; return VK_SUCCESS; }
static void c_copy(VkCommandBuffer c, VkImage i, VkImageLayout l, VkBuffer b, uint32_t n, const VkBufferImageCopy *r) { (void)c; (void)i; (void)l; (void)b; (void)n; (void)r; }
static void c_barrier(VkCommandBuffer c, VkPipelineStageFlags a, VkPipelineStageFlags b, VkDependencyFlags d, uint32_t n, const VkMemoryBarrier *m, uint32_t nb, const VkBufferMemoryBarrier *bm,
                      uint32_t ni, const VkImageMemoryBarrier *im) { (void)c; (void)a; (void)b; (void)d; (void)n; (void)m; (void)nb; (void)bm; (void)ni; (void)im; }
static void c_bind(VkCommandBuffer c, VkPipelineBindPoint p, VkPipeline q) { (void)c; (void)p; (void)q; }
static void c_push(VkCommandBuffer c, VkPipelineBindPoint p, VkPipelineLayout l, uint32_t s, uint32_t n, const VkWriteDescriptorSet *w) { (void)c; (void)p; (void)l; (void)s; (void)n; g_dst_base = w[1].pBufferInfo->offset; }
static void c_const(VkCommandBuffer c, VkPipelineLayout l, VkShaderStageFlags s, uint32_t o, uint32_t n, const void *p) { (void)c; (void)l; (void)s; (void)o; (void)n; g_dst = g_dst_base + ((const uint32_t *)p)[1] * 4ull; }
static void c_dispatch(VkCommandBuffer c, uint32_t x, uint32_t y, uint32_t z) { (void)c; (void)x; (void)y; (void)z; g_dispatches++; }
static struct {
    PFN_vkCreateDescriptorSetLayout vkCreateDescriptorSetLayout; PFN_vkDestroyDescriptorSetLayout vkDestroyDescriptorSetLayout; PFN_vkCreatePipelineLayout vkCreatePipelineLayout;
    PFN_vkDestroyPipelineLayout vkDestroyPipelineLayout; PFN_vkCreateShaderModule vkCreateShaderModule; PFN_vkDestroyShaderModule vkDestroyShaderModule;
    PFN_vkCreateComputePipelines vkCreateComputePipelines; PFN_vkCmdCopyImageToBuffer vkCmdCopyImageToBuffer; PFN_vkCmdPipelineBarrier vkCmdPipelineBarrier;
    PFN_vkCmdBindPipeline vkCmdBindPipeline; PFN_vkCmdPushDescriptorSetKHR vkCmdPushDescriptorSetKHR; PFN_vkCmdPushConstants vkCmdPushConstants; PFN_vkCmdDispatch vkCmdDispatch;
} vk = {mk_setlayout, rm_setlayout, mk_layout, rm_layout, mk_module, rm_module, mk_pipe, c_copy, c_barrier, c_bind, c_push, c_const, c_dispatch};
static void vka_barrier(VkCommandBuffer cb) { (void)cb; }
static int vka_scratch(size_t n, size_t align, vka_span *out) { (void)n; (void)align; *out = (vka_span){(VkBuffer)2, NULL, 0}; return 1; }
static uint64_t vka_fence_last(void) { return 7; }
static void vka_mem_describe(uint64_t a, char *b, size_t n) { (void)a; snprintf(b, n, "-"); }

// The pools: one flag word for all of them, and the ranges that are placed memory
enum { ANSWER_PLACED, ANSWER_REFUSED, ANSWER_LATER, ANSWER_DROPPED };
static unsigned g_pool_flags; static int g_pool_sparse;
static struct { uint64_t lo, hi; } g_placed[8]; static int g_nplaced, g_asks, g_answer;
static uint64_t nvn_pool_live(const void *pool, unsigned *flags, int *sparse) { (void)pool; if (flags) *flags = g_pool_flags; if (sparse) *sparse = g_pool_sparse; return 5; }
static uint64_t vka_addr_run(uint64_t a, uint64_t n, VkBuffer *buf, VkDeviceSize *off) {
    for (int i = 0; i < g_nplaced; i++) if (g_placed[i].lo <= a && a < g_placed[i].hi) {
        if (buf) *buf = (VkBuffer)1;
        if (off) *off = a;
        return g_placed[i].hi - a < n ? g_placed[i].hi - a : n;
    }
    return 0;
}
static int vka_addr(uint64_t a, uint64_t n, VkBuffer *buf, VkDeviceSize *off, VkDeviceAddress *bda) { (void)bda; return vka_addr_run(a, n, buf, off) == n; }
static void place_range(const void *p, uint64_t n) { g_placed[g_nplaced].lo = (uint64_t)(uintptr_t)p; g_placed[g_nplaced++].hi = (uint64_t)(uintptr_t)p + n; }
static void unref_locked(vka_img *im) { if (!--im->refs) free(im); }
static vka_img *g_drop;
void wb_cancel_locked(vka_img *im);
int vka_pool_need_nowait(const void *p, uint64_t n, const char *why) {
    (void)why; g_asks++;
    CHECK(pthread_mutex_trylock(&g_tmu) == 0, "the texture table is locked during the ask: placing may take the same lock");
    if (g_answer == ANSWER_DROPPED) { wb_cancel_locked(g_drop); g_drop->refs = 1; unref_locked(g_drop); }   // as vka_tex_drop_pool: freed whatever its references are
    pthread_mutex_unlock(&g_tmu);
    if (g_answer == ANSWER_PLACED) place_range(p, n);
    return g_answer == ANSWER_PLACED || g_answer == ANSWER_REFUSED;
}
'''

WB_MAIN = r'''
static uint8_t *g_mem;   // the game's memory: 1 MiB for each texture
static vka_img *make(int k) {
    vka_img *im = calloc(1, sizeof *im);
    im->serial = 100 + k; im->d = (nvn_texdesc){NVN_TEXTURE_TARGET_2D, NVN_FORMAT_RGBA8, 0, 0, 256, 256, 1, 2, 0, 0};
    nvn_tex_layout(&im->d, &im->L);
    im->mem = g_mem + ((size_t)k << 20); im->w = im->h = 256; im->layers = im->samples = 1; im->levels = 2;
    im->f = (vka_fmt){.bpb = 4, .bw = 1, .bh = 1}; im->aspect = VK_IMAGE_ASPECT_COLOR_BIT; im->refs = 1; im->track = 1; im->pool = g_mem; im->pgen = 5;
    return im;
}
static void drawn(vka_img *im, int level) {   // as img_written_core
    pthread_mutex_lock(&g_tmu); wb_queue_locked(im); im->tiled_wb_levels |= 1u << level; pthread_mutex_unlock(&g_tmu);
}
static void submit(int asks, int dispatches, int red) {   // one submission's end; what it did
    int a = g_asks, d = g_dispatches, r = g_red;
    vka_tex_writeback(VK_NULL_HANDLE);
    CHECK(g_red - r == red, "%d lines of a write-back that did not happen, not %d", g_red - r, red);
    CHECK(g_dispatches - d == dispatches, "%d levels written back, not %d", g_dispatches - d, dispatches);
    CHECK(g_asks - a == asks, "%d asks for the storage, not %d", g_asks - a, asks);
}
static void settled(const vka_img *im) { CHECK(!im->wb_pending && !im->tiled_wb_levels && im->refs == 1, "pending %d levels %#x refs %d", im->wb_pending, im->tiled_wb_levels, im->refs); }

int main(int argc, char **argv) {
    const char *c = argc > 1 ? argv[1] : "";
    V.props.limits.minStorageBufferOffsetAlignment = 64; V.props.limits.maxStorageBufferRange = 128u << 20; V.props.limits.maxComputeWorkGroupCount[0] = 65535;
    g_mem = aligned_alloc(1 << 20, 4 << 20); g_pool_flags = NVN_MEMORY_POOL_FLAGS_CPU_CACHED | NVN_MEMORY_POOL_FLAGS_GPU_CACHED;
    vka_img *im = make(0), *b = make(1);
    if (!strcmp(c, "unplaced")) {   // the pool holds nothing but the texture: its storage is asked for, once, and written
        drawn(im, 0); submit(1, 1, 0); settled(im);
        CHECK(g_dst == (uint64_t)(uintptr_t)im->mem, "written at %#llx, not at the texture's storage", (unsigned long long)g_dst);
        drawn(im, 0); drawn(im, 1); submit(0, 2, 0); settled(im);
    } else if (!strcmp(c, "placed")) {   // a pool the GPU already sees: nothing to ask for
        place_range(im->mem, im->L.size); drawn(im, 0); submit(0, 1, 0); settled(im);
    } else if (!strcmp(c, "not_written_back")) {   // what the write-back does not take asks for nothing: the pools of other render targets stay as they are
        im->track = 0; drawn(im, 0); submit(0, 0, 1); settled(im); im->track = 1;
        g_pool_flags = NVN_MEMORY_POOL_FLAGS_CPU_NO_ACCESS | NVN_MEMORY_POOL_FLAGS_GPU_CACHED; drawn(im, 0); submit(0, 0, 1); settled(im);
        g_pool_flags = NVN_MEMORY_POOL_FLAGS_CPU_CACHED; g_pool_sparse = 1; drawn(im, 0); submit(0, 0, 1); settled(im); g_pool_sparse = 0;
        V.props.limits.maxStorageBufferRange = 4096; drawn(im, 0); submit(0, 0, 1); settled(im);
    } else if (!strcmp(c, "refused")) {   // no memory for it: said, and not tried again at each submission
        g_answer = ANSWER_REFUSED; drawn(im, 0); submit(1, 0, 1); settled(im); drawn(im, 0); submit(0, 0, 1); settled(im);
    } else if (!strcmp(c, "later")) {   // it cannot be placed while this submission is recorded: written back with the next one, with what was drawn since
        g_answer = ANSWER_LATER; place_range(b->mem, b->L.size); drawn(im, 0); drawn(b, 0); submit(1, 1, 0); settled(b);
        CHECK(im->wb_pending && im->tiled_wb_levels == 1 && im->refs == 2, "pending %d levels %#x refs %d", im->wb_pending, im->tiled_wb_levels, im->refs);
        g_answer = ANSWER_PLACED; drawn(im, 1); submit(1, 2, 0); settled(im);
    } else if (!strcmp(c, "dropped")) {   // its pool is finalized during an ask that is put off, and the image goes with it
        g_answer = ANSWER_DROPPED; g_drop = im; place_range(b->mem, b->L.size); drawn(im, 0); drawn(b, 0); submit(1, 1, 0); settled(b); im = NULL;
    } else { fprintf(stderr, "unknown case %s\n", c); return 1; }
    free(im); free(b); free(g_mem);
    return 0;
}
'''
WB_CASES = ['unplaced', 'placed', 'not_written_back', 'refused', 'later', 'dropped']


ASK_PRELUDE = r'''
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include "vka_holes.h"
#include "vka_pend.h"
#include "vka_place.h"
#include "vka_placediag.h"
#define VLOG(...) ((void)sizeof(printf(__VA_ARGS__)))
static int g_red;
#define VRED(...) (g_red++, VLOG(__VA_ARGS__))
#define VRED_ONCE(...) VRED(__VA_ARGS__)
#define CHECK(c, ...) do { if (!(c)) { fprintf(stderr, "line %d: %s: ", __LINE__, #c); fprintf(stderr, __VA_ARGS__); fprintf(stderr, "\n"); exit(2); } } while (0)
typedef uint64_t VkDeviceSize; typedef uint64_t VkDeviceAddress; typedef void *VkBuffer;
typedef struct { uintptr_t lo, hi; int refs, fd_alias; } seg_t;
static struct { uint64_t placed_align, max_alloc; } V;
static pthread_mutex_t g_pl = PTHREAD_MUTEX_INITIALIZER; static pthread_rwlock_t g_rw = PTHREAD_RWLOCK_INITIALIZER;
static vkh_tab g_hole; static _Atomic int g_nhole;
static uint64_t g_placed_bytes, g_placed_logged, t_place_bytes, t_pend_ns; static _Atomic uint64_t g_place_bytes, g_place_n, g_place_ns; static vkpg_tab g_pg;
static uint64_t mono_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec; }
static seg_t g_sg[16]; static int g_nsg, g_places, g_refuse;
static int compact(uintptr_t lo, uintptr_t hi) { (void)lo; (void)hi; return 1; }
static int place(uintptr_t lo, uintptr_t hi, VkDeviceSize *grow) {
    (void)grow; if (g_refuse) return 0;
    int i = g_nsg++; while (i && g_sg[i - 1].lo > lo) { g_sg[i] = g_sg[i - 1]; i--; }
    g_sg[i] = (seg_t){lo, hi, 1, 0}; g_places++; g_placed_bytes += hi - lo; t_place_bytes += hi - lo;
    return 1;
}
static int vka_addr(uint64_t a, uint64_t n, VkBuffer *b, VkDeviceSize *o, VkDeviceAddress *d) {
    (void)b; (void)o; (void)d; for (int i = 0; i < g_nsg; i++) if (g_sg[i].lo <= a && a + n <= g_sg[i].hi) return 1;
    return 0;
}
'''
ASK_MIDDLE = r'''
static uint64_t part_gran(void) { return 16u << 20; }
static uint64_t join_cap(void) { return 0; }
static int join_queue(uint64_t id, uintptr_t a, uintptr_t e, const char *why) { (void)id; (void)a; (void)e; (void)why; return 0; }
static int parts_placed(const pool_ent *p, uintptr_t a, uintptr_t e) { (void)p; (void)a; (void)e; return 0; }
static void parts_mark(pool_ent *p, uintptr_t lo, uintptr_t hi) { (void)p; (void)lo; (void)hi; }
static void placed_line(uint64_t tot) { (void)tot; }
static void join_placed(const pool_ent *p, uintptr_t a, uintptr_t e, const char *why) { (void)p; (void)a; (void)e; (void)why; }
'''
ASK_MAIN = r'''
enum { K = 1024, A = 0x40000000 };
static pthread_mutex_t g_cm = PTHREAD_MUTEX_INITIALIZER; static pthread_cond_t g_cc = PTHREAD_COND_INITIALIZER; static int g_committed;
static struct { uintptr_t lo, hi; } g_back;
// A give-back (unplace): it waits for the last fence reserved, here the one of the submission being recorded, then the range is free. At most 1 s: the hang time
static void *give_back(void *arg) {
    (void)arg; struct timespec t; clock_gettime(CLOCK_REALTIME, &t); t.tv_sec++;
    pthread_mutex_lock(&g_cm); while (!g_committed) if (pthread_cond_timedwait(&g_cc, &g_cm, &t)) break;
    int ok = g_committed; pthread_mutex_unlock(&g_cm);
    vkpd_done(&g_pend, g_back.lo, g_back.hi);
    return (void *)(intptr_t)ok;
}
static pthread_t start_give_back(uintptr_t lo, uintptr_t hi) {
    pthread_t t; g_back.lo = lo; g_back.hi = hi; g_committed = 0;
    CHECK(vkpd_add(&g_pend, lo, hi), "no memory"); CHECK(!pthread_create(&t, NULL, give_back, NULL), "no thread");
    return t;
}
static void commit(pthread_t t) {   // the submission is recorded: its fence can come
    pthread_mutex_lock(&g_cm); g_committed = 1; pthread_cond_broadcast(&g_cc); pthread_mutex_unlock(&g_cm);
    void *ok; pthread_join(t, &ok);
    CHECK(ok, "the give-back ran into the hang time: the ask held back the submission it waits for");
}
static void pool(uintptr_t mem, uint64_t size) {
    g_pool = calloc(1, sizeof *g_pool); g_npool = 1; g_pool[0] = (pool_ent){.mem = mem, .size = size, .lazy = 1, .id = ++g_pool_id};
    g_lazy_bytes = size; atomic_store(&g_nlazy, 1); atomic_fetch_add(&g_lzgen, 1);
}
static void whole(uint64_t size) { CHECK(!g_pool[0].lazy && !g_nlazy && !g_lazy_bytes && vka_addr(A, 1, NULL, NULL, NULL), "lazy %d, %d pools and %llu bytes not placed of %llu", g_pool[0].lazy, g_nlazy, (unsigned long long)g_lazy_bytes, (unsigned long long)size); }
#define ASK(n) vka_pool_need_nowait((const void *)(uintptr_t)A, n, "a test")

int main(int argc, char **argv) {
    const char *c = argc > 1 ? argv[1] : "";
    if (!strcmp(c, "give_back")) {   // a pool made where one was just finalized, asked for while the give-back waits for this submission
        pool(A, 256 * K); pthread_t t = start_give_back(A, A + 256 * K);
        int r = ASK(256 * K); commit(t);
        CHECK(!r && !g_places && g_pool[0].lazy == 1 && !g_red, "answer %d, %d placements, lazy %d, %d red lines", r, g_places, g_pool[0].lazy, g_red);
        CHECK(ASK(256 * K) == 1 && g_places == 1, "placed once the give-back ended: %d placements", g_places); whole(256 * K);
        CHECK(ASK(256 * K) == 1 && g_places == 1, "placed already: nothing more");
    } else if (!strcmp(c, "partly")) {   // the give-back is over the pool's last part only: what was placed before it is kept, and no reference is taken twice
        g_sg[g_nsg++] = (seg_t){A + 64 * K, A + 80 * K, 1, 0};   // (another pool's segment)
        pool(A, 128 * K); pthread_t t = start_give_back(A + 100 * K, A + 128 * K);
        int r = ASK(128 * K); commit(t);
        CHECK(!r && g_places == 1 && g_pool[0].lazy == 1 && g_pool[0].segs.n == 2, "answer %d, %d placements, lazy %d, %d segments", r, g_places, g_pool[0].lazy, g_pool[0].segs.n);
        CHECK(ASK(128 * K) == 1 && g_places == 2 && g_pool[0].segs.n == 3, "%d placements, %d segments", g_places, g_pool[0].segs.n); whole(128 * K);
        CHECK(g_nsg == 3 && g_sg[0].refs == 1 && g_sg[1].refs == 2 && g_sg[2].refs == 1, "references %d %d %d", g_sg[0].refs, g_sg[1].refs, g_sg[2].refs);
    } else if (!strcmp(c, "placing")) {   // another thread places the pool, and may itself wait for a give-back
        pool(A, 256 * K); g_pool[0].lazy = 2; alarm(20);   // (an ask that waits is ended)
        CHECK(ASK(256 * K) == 0 && !g_places, "%d placements", g_places);
        g_pool[0].lazy = 1; CHECK(ASK(256 * K) == 1 && g_places == 1, "%d placements", g_places); whole(256 * K);
    } else if (!strcmp(c, "refused")) {   // the driver has no memory for it: an answer, there is nothing to ask again for
        pool(A, 256 * K); g_refuse = 1; CHECK(ASK(256 * K) == 1 && g_red == 1 && !g_pool[0].lazy, "%d red lines, lazy %d", g_red, g_pool[0].lazy);
    } else if (!strcmp(c, "game_thread")) {   // the game's own asks wait for the give-back, as before
        pool(A, 256 * K); pthread_t t = start_give_back(A, A + 256 * K);
        pthread_mutex_lock(&g_cm); g_committed = 1; pthread_cond_broadcast(&g_cc); pthread_mutex_unlock(&g_cm);
        gpb_pool_need((const void *)(uintptr_t)A, 256 * K, "a test"); commit(t); CHECK(g_places == 1, "%d placements", g_places); whole(256 * K);
    } else { fprintf(stderr, "unknown case %s\n", c); return 1; }
    free(g_pool[0].segs.lo); free(g_pool); free(g_pend.r);
    return 0;
}
'''
ASK_CASES = ['give_back', 'partly', 'placing', 'refused', 'game_thread']


@unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
class Base(unittest.TestCase):
    def build(self, code, includes, sources=()):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        c, exe = Path(d.name, 't.c'), Path(d.name, 't')
        c.write_text(code, encoding='utf-8')
        r = subprocess.run(['cc', '-std=gnu11', '-O1', '-g', '-w', '-Werror=implicit-function-declaration', '-fsanitize=address,undefined',
                            '-fno-sanitize-recover=all', *[f'-I{ROOT / i}' for i in includes], '-o', str(exe), str(c), *map(str, sources), '-lpthread'], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, f'compile failed:\n{r.stderr[-6000:]}')
        return exe

    def run_cases(self, exe, cases):
        for case in cases:
            with self.subTest(case=case):
                run = subprocess.run([str(exe), case], capture_output=True, text=True, timeout=60, env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
                self.assertEqual(run.returncode, 0, run.stderr[-3000:])


class WriteBack(Base):
    def test_storage_is_placed(self):
        src = SYNC.read_text(encoding='utf-8')
        record = function(src, 'tiled_wb_record')
        code = [src[src.index('\nstatic vka_img **g_wb;') + 1:src.index(record)], record]   # the queue, what is written back, its pipeline
        code += [function(src, f) for f in ('tiled_wb_place_locked', 'vka_tex_writeback')]
        exe = self.build(WB_PRELUDE + ''.join(code) + WB_MAIN, ['engine/gfx/nvn/include', 'engine/gfx/nvn', 'third_party/vulkan-headers/include'],
                         [ROOT / 'engine/gfx/nvn/nvn_tex.c', ROOT / 'engine/gfx/tex/nvn_deswizzle.c'])
        self.run_cases(exe, WB_CASES)


class PoolAsk(Base):
    def test_does_not_wait_while_a_submission_is_recorded(self):
        src = MEM.read_text(encoding='utf-8')
        code = [line(src, 'static uintptr_t pg_align(void)'), function(src, 'sg_find'), line(src, 'static vkpd_tab g_pend = VKPD_INIT;'), function(src, 'pend_wait_as'), function(src, 'pend_wait'),
                line(src, 'typedef struct { uintptr_t *lo; int n, cap; } seglist;')]
        code += [function(src, f) for f in ('sl_room', 'sl_add', 'sl_has', 'place_ref', 'cover')]
        code += [line(src, s) for s in ('typedef struct { uintptr_t mem; uint64_t size; seglist segs;', 'static pool_ent *g_pool;', 'static pthread_mutex_t g_pmu', 'static _Atomic int g_nlazy;',
                                        'static _Atomic uint64_t g_lzgen', 'enum { NNEG = 1024', 'typedef struct { uint64_t gen; uintptr_t a, e; int join; } negent;', 'static __thread negent t_neg')]
        # What pool_need also reads once it asks again for memory the driver refused (#3995). Taken when the source has it
        code += [line(src, s) for s in ('static __thread uint64_t t_refused;', 'static __thread uint64_t t_neg_until[', 'static const uint64_t REF_MIN', 'static uint64_t g_ref_until') if '\n' + s in src]
        code += [function(src, 'place_pool'), ASK_MIDDLE, function(src, 'ref_note'), function(src, 'ref_held')]
        code += [line(src, 'static int pool_need(') if '\nstatic int pool_need(' in src else line(src, 'static void pool_need(')]
        code += [function(src, f) for f in ('gpb_pool_need', 'vka_pool_need_nowait', 'pool_need')]
        if 'vka_pool_need_nowait' not in src:   # the only ask there was
            code.append('static int vka_pool_need_nowait(const void *a, uint64_t n, const char *w) { gpb_pool_need(a, n, w); return 1; }\n')
        self.run_cases(self.build(ASK_PRELUDE + ''.join(code) + ASK_MAIN, ['engine/gfx/vk_android']), ASK_CASES)


if __name__ == '__main__':
    unittest.main()
