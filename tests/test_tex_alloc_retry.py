"""A texture whose image could not be made for want of memory gets its image once memory is free again (peanuts-docs/reference/rendering.md, "A texture first used while memory
was short stays without an image").

The replay's texture cache runs here as it is: engine/gfx/vk_android/vka_tex.c and its vka_tex_*.c, vka_imgmem.c and vka_sparse.c, engine/gfx/nvn/nvn_tex.c and
engine/gfx/tex/nvn_deswizzle.c, compiled whole with the address and undefined-behaviour sanitizers. HARNESS plays the replay (a submission a frame, the draws' lookups in
vka_draw.c's order) and stands in for a Vulkan device with a fixed amount of memory and for the few host functions these cases reach; any other host function stops the run
with its name. Not covered: a real driver, and the order in which vka_exec.c and vka_draw.c really call the cache."""
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
UNITS = ('vk_android/vka_tex', 'vk_android/vka_tex_fmt', 'vk_android/vka_tex_gw', 'vk_android/vka_tex_upload', 'vk_android/vka_tex_sync', 'vk_android/vka_tex_desc',
         'vk_android/vka_imgmem', 'vk_android/vka_sparse', 'nvn/nvn_tex', 'tex/nvn_deswizzle')
# What the units include from Android and from the host's platform layer (engine/host/plat/plat.h stops every target but Android arm64)
HEADERS = {
    'inc/android/native_window.h': 'typedef struct ANativeWindow ANativeWindow;\n',
    'inc/android/hardware_buffer.h': '''#include <stdint.h>
typedef struct AHardwareBuffer AHardwareBuffer;
typedef struct AHardwareBuffer_Desc { uint32_t width, height, layers, format; uint64_t usage; uint32_t stride, rfu0; uint64_t rfu1; } AHardwareBuffer_Desc;
void AHardwareBuffer_describe(const AHardwareBuffer *, AHardwareBuffer_Desc *);
void AHardwareBuffer_release(AHardwareBuffer *);
''',
    'inc/vulkan/vulkan_android.h': '''struct AHardwareBuffer;
typedef struct VkAndroidHardwareBufferPropertiesANDROID { VkStructureType sType; void *pNext; VkDeviceSize allocationSize; uint32_t memoryTypeBits; } VkAndroidHardwareBufferPropertiesANDROID;
typedef struct VkImportAndroidHardwareBufferInfoANDROID { VkStructureType sType; const void *pNext; struct AHardwareBuffer *buffer; } VkImportAndroidHardwareBufferInfoANDROID;
typedef VkResult (VKAPI_PTR *PFN_vkGetAndroidHardwareBufferPropertiesANDROID)(VkDevice, const struct AHardwareBuffer *, VkAndroidHardwareBufferPropertiesANDROID *);
typedef VkResult (VKAPI_PTR *PFN_vkCreateAndroidSurfaceKHR)(VkInstance, const void *, const VkAllocationCallbacks *, VkSurfaceKHR *);
''',
    'inc/game_profile.h': '#include "game_profile_generic.h"\n',
    'engine/host/plat/plat.h': '''#pragma once
#include <signal.h>
#include <stddef.h>
#include <stdint.h>
#include <sys/types.h>
#include <time.h>
#ifdef __APPLE__
#define pthread_setname_np(t, n) pthread_setname_np(n)
#endif
''',
}

HARNESS = r'''
#include "vka_tex_int.h"
#define CHECK(c, ...) do { if (!(c)) { printf("FAIL: "); printf(__VA_ARGS__); printf("\n"); g_bad = 1; } } while (0)
#define VK(t) static VKAPI_ATTR t VKAPI_CALL
static int g_bad;

// ---------- The device: an allocation larger than what is left of g_room gets VK_ERROR_OUT_OF_DEVICE_MEMORY, as a driver answers when its memory is short ----------
static uint64_t g_room, g_now = 1000000000ull, g_frame, g_fence;
static int g_tries, g_images, g_refuse, g_no_handle, g_in_pass, g_made_in_pass, g_clears, g_copies; static uint8_t g_copied;
typedef struct { uint64_t size; } mem_t;
typedef struct { uint32_t w, h; } img_t;
VK(VkResult) f_alloc(VkDevice d, const VkMemoryAllocateInfo *ai, const VkAllocationCallbacks *a, VkDeviceMemory *out) {
    if (ai->allocationSize > g_room) return VK_ERROR_OUT_OF_DEVICE_MEMORY;
    mem_t *m = malloc(sizeof *m); m->size = ai->allocationSize; g_room -= m->size; *out = (VkDeviceMemory)m; return VK_SUCCESS;
}
VK(void) f_free(VkDevice d, VkDeviceMemory m, const VkAllocationCallbacks *a) { if (m) { g_room += ((mem_t *)m)->size; free((void *)m); } }
VK(VkResult) f_bind(VkDevice d, VkImage i, VkDeviceMemory m, VkDeviceSize o) { return VK_SUCCESS; }
VK(VkResult) f_image(VkDevice d, const VkImageCreateInfo *ci, const VkAllocationCallbacks *a, VkImage *out) {
    g_tries++; if (g_in_pass) g_made_in_pass++;
    if (g_refuse) return VK_ERROR_FORMAT_NOT_SUPPORTED;
    if (g_no_handle) return VK_ERROR_OUT_OF_HOST_MEMORY;
    img_t *i = malloc(sizeof *i); i->w = ci->extent.width; i->h = ci->extent.height; g_images++; *out = (VkImage)i; return VK_SUCCESS;
}
VK(void) f_unimage(VkDevice d, VkImage i, const VkAllocationCallbacks *a) { if (i) { g_images--; free((void *)i); } }
VK(void) f_req(VkDevice d, VkImage i, VkMemoryRequirements *r) { const img_t *m = (const img_t *)i; *r = (VkMemoryRequirements){(VkDeviceSize)m->w * m->h * 4, 4096, 1}; }
VK(void) f_req2(VkDevice d, const VkImageMemoryRequirementsInfo2 *i, VkMemoryRequirements2 *r) { f_req(d, i->image, &r->memoryRequirements); }
VK(VkResult) f_view(VkDevice d, const VkImageViewCreateInfo *ci, const VkAllocationCallbacks *a, VkImageView *out) { img_t *v = malloc(sizeof *v); *v = *(const img_t *)ci->image; *out = (VkImageView)v; return VK_SUCCESS; }
VK(void) f_unview(VkDevice d, VkImageView v, const VkAllocationCallbacks *a) { free((void *)v); }
VK(void) f_fmt(VkPhysicalDevice p, VkFormat f, VkFormatProperties *o) {
    *o = (VkFormatProperties){0}; o->optimalTilingFeatures = VK_FORMAT_FEATURE_SAMPLED_IMAGE_BIT | VK_FORMAT_FEATURE_COLOR_ATTACHMENT_BIT | VK_FORMAT_FEATURE_TRANSFER_DST_BIT; }
VK(VkResult) f_ifmt(VkPhysicalDevice p, VkFormat f, VkImageType t, VkImageTiling l, VkImageUsageFlags u, VkImageCreateFlags c, VkImageFormatProperties *o) { memset(o, 0, sizeof *o); return VK_SUCCESS; }
VK(void) f_barrier(VkCommandBuffer cb, VkPipelineStageFlags s, VkPipelineStageFlags d, VkDependencyFlags f, uint32_t a, const VkMemoryBarrier *b, uint32_t c, const VkBufferMemoryBarrier *e, uint32_t g, const VkImageMemoryBarrier *h) { }
VK(void) f_clear(VkCommandBuffer cb, VkImage i, VkImageLayout l, const VkClearColorValue *c, uint32_t n, const VkImageSubresourceRange *r) { g_clears++; }
VK(void) f_copy(VkCommandBuffer cb, VkBuffer b, VkImage i, VkImageLayout l, uint32_t n, const VkBufferImageCopy *r) { g_copies++; g_copied = ((const uint8_t *)b)[r->bufferOffset]; }
// The texture pool's descriptor table (g_slot: the width of the image a slot shows, 1 for the null view), and the bitmap in which shaders report the texture IDs they read there
static uint32_t g_slot[8], *g_bitmap;
VK(void) f_props(VkPhysicalDevice p, VkPhysicalDeviceProperties2 *o) {
    for (VkBaseOutStructure *s = o->pNext; s; s = s->pNext) if (s->sType == VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_PROPERTIES) {
        VkPhysicalDeviceVulkan12Properties *q = (void *)s; uint32_t n = 1 << 20;
        q->maxDescriptorSetUpdateAfterBindSampledImages = q->maxPerStageDescriptorUpdateAfterBindSampledImages = n;
        q->maxDescriptorSetUpdateAfterBindSamplers = q->maxPerStageDescriptorUpdateAfterBindSamplers = n;
        q->maxDescriptorSetUpdateAfterBindStorageImages = q->maxPerStageDescriptorUpdateAfterBindStorageImages = n;
        q->maxDescriptorSetUpdateAfterBindStorageBuffers = q->maxPerStageDescriptorUpdateAfterBindStorageBuffers = n; }
}
VK(VkResult) f_dsl(VkDevice d, const VkDescriptorSetLayoutCreateInfo *c, const VkAllocationCallbacks *a, VkDescriptorSetLayout *o) { *o = (VkDescriptorSetLayout)&V; return VK_SUCCESS; }
VK(VkResult) f_dpool(VkDevice d, const VkDescriptorPoolCreateInfo *c, const VkAllocationCallbacks *a, VkDescriptorPool *o) { *o = (VkDescriptorPool)&V; return VK_SUCCESS; }
VK(VkResult) f_dset(VkDevice d, const VkDescriptorSetAllocateInfo *c, VkDescriptorSet *o) { *o = (VkDescriptorSet)&V; return VK_SUCCESS; }
VK(void) f_write(VkDevice d, uint32_t n, const VkWriteDescriptorSet *w, uint32_t c, const VkCopyDescriptorSet *s) {
    for (; n--; w++) if (w->descriptorType == VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE && w->dstArrayElement < 8) g_slot[w->dstArrayElement] = ((const img_t *)w->pImageInfo->imageView)->w; }
VK(void) f_bcopy(VkCommandBuffer cb, VkBuffer s, VkBuffer d, uint32_t n, const VkBufferCopy *r) { for (; n--; r++) memcpy((uint8_t *)d + r->dstOffset, (const uint8_t *)s + r->srcOffset, r->size); }
VK(void) f_fill(VkCommandBuffer cb, VkBuffer b, VkDeviceSize o, VkDeviceSize n, uint32_t v) { memset((uint8_t *)b + o, (int)v, n); }

// ---------- The host around the cache: every switch at its default, a pool the CPU writes, no GPU write into guest memory, no sparse pool, no page written after its upload ----------
vka_dev V; vka_fns vk; dm_game_profile_t g_profile;
_Atomic uint32_t vka_env_gen = 1; _Atomic(VkCommandBuffer) vka_disp_pend; uint64_t vka_disp_cleared, g_ubs_ov_calls, g_ubs_ov_scan; int vka_gp_active; _Thread_local int vka_scr_up;
double vka_env_slow(vka_envc *c, const char *key, double def) { c->v = def; c->gen = 1; return def; }
double vka_env_opt_slow(vka_envc *c, const char *key, const char *opt, double def) { return vka_env_slow(c, key, def); }
const char *vka_env_str_slow(vka_ctlenv_strc *c, uint32_t gen, const char *key) { c->gen = gen; c->set = 0; return NULL; }
uint64_t now_ns(void) { return g_now; }
uint64_t vka_frame(void) { return g_frame; }
uint64_t vka_fence_last(void) { return g_fence; }
uint64_t vka_done(void) { return g_fence ? g_fence - 1 : 0; }
int vka_ok(void) { return 1; }
int vka_nvn2(void) { return 0; }
int vka_nan_on(void) { return 0; }
uint64_t vka_fp_host(const char *who) { return 0; }
uint32_t vka_mem_type(uint32_t bits, VkMemoryPropertyFlags want, VkMemoryPropertyFlags avoid) { return 0; }
void vka_mem_grew(uint64_t n) { }
int vka_addr(uint64_t a, uint64_t n, VkBuffer *b, VkDeviceSize *o, VkDeviceAddress *d) { return 0; }
struct AHardwareBuffer *vka_gl_ahb(uint64_t serial) { return NULL; }
static struct { void (*fn)(void *); void *arg; } g_later[4096]; static int g_nlater;   // run at the next submission's start: the GPU is done with it by then
void vka_after(uint64_t fence, void (*fn)(void *), void *arg) { if (g_nlater == 4096) abort(); g_later[g_nlater].fn = fn; g_later[g_nlater++].arg = arg; }
static void *g_scr[4096]; static int g_nscr;   // a span's buffer handle is its memory
int vka_scratch(VkDeviceSize n, VkDeviceSize al, vka_span *o) { if (g_nscr == 4096) abort(); uint8_t *p = malloc(n); g_scr[g_nscr++] = p; *o = (vka_span){(VkBuffer)p, p, 0}; return 1; }
int vka_static(VkDeviceSize n, VkDeviceSize al, vka_span *o) { uint8_t *p = aligned_alloc(al, n); if (!g_bitmap) g_bitmap = (uint32_t *)p; *o = (vka_span){(VkBuffer)p, p, 0}; return 1; }
VkCommandBuffer vka_rp_cb(void) { return (VkCommandBuffer)&V; }
VkCommandBuffer vka_up_begin(void) { return (VkCommandBuffer)&vk; }
VkCommandBuffer vka_up_cur(VkCommandBuffer cb) { return cb; }
VkCommandBuffer vka_up_point(VkCommandBuffer cb) { return cb; }
void vka_up_end(void) { }
void vka_up_throttle(void) { }
uint64_t nvn_pool_live(const void *p, unsigned *flags, int *sparse) { if (sparse) *sparse = 0; if (!p) return 0; if (flags) *flags = ((const pool_t *)p)->flags; return 1; }
int nvn_pool_registration_live(const tex_t *t, uint64_t gen) { return 1; }
uint64_t nvn_pool_fin(void) { return 0; }
void nvn_pool_use(int on) { }
int nvn_flushed(const void *p, uint64_t n) { return 0; }
uint64_t nvn_sparse_gen(void) { return 0; }
uint64_t nvn_dirty_now(void) { return 1; }
void nvn_dirty_protect(const void *p, size_t n) { }
void nvn_dirty_unprotect_unused(const void *p, size_t n) { }
const void *nvn_dirty_span(const void *p, size_t n) { return p; }
int nvn_dirty_since_span(const void *s, const void *p, size_t n, uint64_t stamp) { return 0; }
size_t nvn_dirty_block_bytes(void) { return 4096; }
void nvn_dirty_fault_sites_tick(void); void nvn_dirty_fault_sites_tick(void) { }
uint64_t dm_guest_unmapped(uintptr_t a, size_t n) { return 0; }

// ---------- The replay ----------
enum { DIM_2D = 1, SIZE = 4096 };   // 4096 x 4096 RGBA8: 64 MiB, an allocation of its own (vka_imgmem.c)
static VkCommandBuffer CB;
static pool_t g_pool = {.flags = NVN_MEMORY_POOL_FLAGS_CPU_CACHED | NVN_MEMORY_POOL_FLAGS_GPU_CACHED};
static tex_t texture(uint32_t w, int flags, uint8_t *mem) {   // mem NULL: only the GPU writes it
    static uint64_t serial; tex_t t = {0}; t.serial = ++serial; t.mem = mem; t.pool = mem ? &g_pool : NULL;
    t.d = (nvn_texdesc){.target = NVN_TEXTURE_TARGET_2D, .format = NVN_FORMAT_RGBA8, .flags = flags, .width = w, .height = w, .depth = 1, .levels = 1};
    nvn_tex_layout(&t.d, &t.L); return t;
}
static void submission(void) {   // one a frame, 60 frames a second
    g_in_pass = 0; g_frame++; g_now += 16666667;
    for (int i = 0; i < g_nlater; i++) g_later[i].fn(g_later[i].arg);
    g_nlater = 0; for (int i = 0; i < g_nscr; i++) free(g_scr[i]);
    g_nscr = 0; vka_tex_prepare(CB, ++g_fence);
}
static int draw(int id) {   // 1: the draw has its texture. As vka_draw.c: a pending texture ends the open pass and is made (make_images), then the draw binds it in its pass
    if (vka_tex_id_pending_rec(id, DIM_2D)) { g_in_pass = 0; vka_tex_id_view(id, CB, DIM_2D, 0, NULL); }
    g_in_pass = 1; return vka_tex_id_view_rec(id, CB, DIM_2D, 0, NULL) != VK_NULL_HANDLE;
}
static int frames(int n, int first, int count) {   // n frames that draw with textures first .. first + count - 1: how many of them have an image in the last
    int have = 0;
    for (int f = 0; f < n; f++) { submission(); have = 0; for (int i = 0; i < count; i++) have += draw(first + i); }
    CHECK(!g_made_in_pass, "%d images made inside a render pass", g_made_in_pass);
    return have;
}

static void comes_back(int handle) {   // memory is short at a texture's first use (handle: vkCreateImage says so already), and free again a moment later
    tex_t t = texture(SIZE, 0, NULL); gpb_tex_init(&t); gpb_reg_tex(1, &t, NULL);
    g_room = handle ? 1ull << 30 : 1 << 20; g_no_handle = handle;
    CHECK(frames(1, 1, 1) == 0, "an image was made without memory");
    g_room = 1ull << 30; g_no_handle = 0;
    CHECK(frames(600, 1, 1) == 1, "no image 10 seconds after memory was free again (%d tries in all)", g_tries);
}
static void pool_read(void) {   // no draw binds the texture: a shader reads it through the pool's table and reports its ID
    tex_t t = texture(SIZE, 0, NULL); gpb_reg_tex(5, &t, NULL);
    g_room = 1 << 20;
    for (int f = 0; f < 600; f++) {
        submission();
        if (f == 60) { CHECK(g_tries == 1 && g_slot[5] <= 1, "%d tries, a slot of width %u without memory", g_tries, g_slot[5]); g_room = 1ull << 30; }
        g_bitmap[0] |= 1u << 5; vka_tex_pfb_draw(); vka_tex_pfb_commit(CB, g_fence);
    }
    CHECK(g_slot[5] == SIZE, "the table's slot has no image 9 seconds after memory was free again (%d tries in all)", g_tries);
}
static void short_for_long(void) {   // 300 textures drawn with in every frame, no memory for a minute: few tries. Then all of them get their images
    enum { N = 300 };
    for (int i = 1; i <= N; i++) { tex_t t = texture(SIZE, 0, NULL); gpb_reg_tex(i, &t, NULL); }
    g_room = 1 << 20; frames(1, 1, N);
    CHECK(g_tries == N, "%d tries for %d textures at their first use", g_tries, N);
    frames(3600, 1, N);
    CHECK(g_tries - N <= 61, "%d tries in a minute without memory", g_tries - N);
    g_room = 1ull << 40; int have = frames(600, 1, N);
    CHECK(have == N, "%d of %d textures have an image 10 seconds after memory was free again", have, N);
}
static void others(void) {   // neither a texture no memory suffices for nor 5,000 finalized since keep the others waiting
    enum { N = 6, GONE = 5000 };
    for (int i = 1; i <= N; i++) { tex_t t = texture(i & 1 ? SIZE : 16384, 0, NULL); gpb_reg_tex(i, &t, NULL); }
    g_room = 1 << 20; submission();
    for (int i = 0; i < GONE; i++) { tex_t t = texture(SIZE, 0, NULL); gpb_tex_init(&t); CHECK(!vka_tex_get(&t, CB), "an image was made without memory"); gpb_tex_release(&t); }
    frames(120, 1, N);
    g_room = 512ull << 20; int have = frames(600, 1, N);
    CHECK(have == N / 2, "%d of the %d textures that fit have an image", have, N / 2);
}
static void content(int waiting, void (*written)(const tex_t *)) {   // what the CPU wrote (waiting: while the texture had no image; else before its first use) is in the image made later
    static uint8_t mem[256 * 256 * 4 * 2] __attribute__((aligned(4096)));
    tex_t t = texture(256, NVN_TEXTURE_FLAGS_IMAGE, mem);   // (a texture shaders may write: only the CPU's write itself says that its storage counts)
    CHECK(t.L.size <= sizeof mem, "storage of %llu bytes", (unsigned long long)t.L.size);
    gpb_tex_init(&t); gpb_reg_tex(1, &t, NULL); memset(mem, 0x5a, sizeof mem);
    if (!waiting) written(&t);
    g_room = 0; CHECK(frames(1, 1, 1) == 0, "an image was made without memory");
    if (waiting) written(&t);
    g_room = 1ull << 30; CHECK(frames(600, 1, 1) == 1, "no image 10 seconds after memory was free again");
    CHECK(g_copies > 0 && g_copied == 0x5a, "the image does not hold what the CPU wrote (%d uploads, %d clears)", g_copies, g_clears);
    vka_img *im = vka_tex_get(&t, CB); int rule = written == gpb_tex_flushed;   // (and it follows its storage as it would have: by the follow rule after a flush, else by mode 0's path)
    CHECK(im && im->track && !im->tf == !rule, "track %d, tf %d", im ? im->track : 0, im ? im->tf : 0);
}
static void unchanged(void) {   // one try and one image for a texture that has room, one try for a format the driver refuses, none after the texture is finalized
    tex_t t = texture(SIZE, 0, NULL), r = texture(SIZE, 0, NULL), s = texture(SIZE, 0, NULL);
    gpb_reg_tex(1, &t, NULL); g_room = 1ull << 30; submission(); int others = g_images;   // (the null image)
    g_tries = 0; CHECK(frames(600, 1, 1) == 1 && g_tries == 1 && g_images == others + 1, "a texture with room: %d tries, %d images", g_tries, g_images - others);
    g_tries = 0; g_refuse = 1; gpb_reg_tex(2, &r, NULL); CHECK(frames(3600, 2, 1) == 0 && g_tries == 1, "a refused format: %d tries in a minute", g_tries);
    g_tries = 0; g_refuse = 0; g_room = 0; gpb_tex_init(&s); gpb_reg_tex(3, &s, NULL); frames(1, 3, 1); CHECK(g_tries == 1, "%d tries at a first use", g_tries);
    gpb_tex_release(&s); gpb_reg_tex(3, NULL, NULL); g_room = 1ull << 30; frames(600, 3, 1); CHECK(g_tries == 1, "a texture finalized without an image: %d tries", g_tries);
}

int main(int argc, char **argv) {
    vk.vkAllocateMemory = f_alloc; vk.vkFreeMemory = f_free; vk.vkBindImageMemory = f_bind; vk.vkCreateImage = f_image; vk.vkDestroyImage = f_unimage;
    vk.vkGetImageMemoryRequirements = f_req; vk.vkGetImageMemoryRequirements2 = f_req2; vk.vkCreateImageView = f_view; vk.vkDestroyImageView = f_unview;
    vk.vkGetPhysicalDeviceFormatProperties = f_fmt; vk.vkGetPhysicalDeviceImageFormatProperties = f_ifmt; vk.vkGetPhysicalDeviceProperties2 = f_props;
    vk.vkCmdPipelineBarrier = f_barrier; vk.vkCmdClearColorImage = f_clear; vk.vkCmdCopyBufferToImage = f_copy; vk.vkCmdCopyBuffer = f_bcopy; vk.vkCmdFillBuffer = f_fill;
    vk.vkCreateDescriptorSetLayout = f_dsl; vk.vkCreateDescriptorPool = f_dpool; vk.vkAllocateDescriptorSets = f_dset; vk.vkUpdateDescriptorSets = f_write;
    V.dev = (VkDevice)&V; V.max_alloc = 1ull << 40; V.guest_type = 32; V.uab = V.fstores = V.vstores = 1; V.props.limits.maxImageDimension2D = 16384; V.props.limits.maxBoundDescriptorSets = 8;
    V.memp.memoryTypeCount = 1; V.memp.memoryHeapCount = 1; V.memp.memoryHeaps[0].size = 1ull << 40; CB = vka_rp_cb();
    const char *c = argc > 1 ? argv[1] : "";
#define CASE(name, call) if (!strcmp(c, name)) { call; puts(g_bad ? "FAILED" : "PASSED"); return g_bad; }
    CASE("comes_back", comes_back(0)) CASE("no_handle", comes_back(1)) CASE("pool_read", pool_read()) CASE("short_for_long", short_for_long()) CASE("others", others())
    CASE("written_before", content(0, gpb_tex_cpu_written)) CASE("written_waiting", content(1, gpb_tex_cpu_written))
    CASE("flushed_before", content(0, gpb_tex_flushed)) CASE("flushed_waiting", content(1, gpb_tex_flushed)) CASE("unchanged", unchanged())
    printf("FAIL: no case %s\n", c); return 2;
}
'''


def symbols(objects):
    """(defined, undefined) external names of the objects."""
    out = subprocess.run(['nm', '-g', *map(str, objects)], check=True, capture_output=True, text=True).stdout
    under = '_' if os.uname().sysname == 'Darwin' else ''
    names = [(m[1], m[2].removeprefix(under)) for m in re.finditer(r'^(?:[0-9a-fA-F]+)?\s+([A-Za-z])\s+(\S+)$', out, re.M)]
    return {n for k, n in names if k not in 'Uwv'}, {n for k, n in names if k == 'U'}


@unittest.skipUnless(shutil.which('cc') and shutil.which('nm'), 'needs a C compiler')
class TexAllocRetry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        d = Path(tmp.name)
        for name in ('engine/gfx/vk_android', 'engine/gfx/nvn', 'engine/gfx/tex'):   # links, so that ../../host/dm.h finds the platform header above
            (d / name).mkdir(parents=True)
            for f in (ROOT / name).iterdir():
                (d / name / f.name).symlink_to(f)
        for name, text in HEADERS.items():
            (d / name).parent.mkdir(parents=True, exist_ok=True)
            (d / name).write_text(text, encoding='utf-8')
        (d / 'engine/host/dm.h').symlink_to(ROOT / 'engine/host/dm.h')
        (d / 'harness.c').write_text(HARNESS, encoding='utf-8')
        inc = [d / 'inc', d / 'engine/gfx/vk_android', ROOT / 'engine/gfx/nvn/include', ROOT / 'third_party/vulkan-headers/include', ROOT / 'engine/peanuts/profile']
        san = ['-g', '-pthread', '-fsanitize=address,undefined', '-fno-sanitize-recover=undefined']
        cls.exe = d / 't'

        def cc(*args):
            r = subprocess.run(['cc', *san, *map(str, args)], capture_output=True, text=True, check=False)
            if r.returncode:
                raise AssertionError(r.stdout + r.stderr)

        def build(src, warn):
            o = d / (src.stem + '.o')
            cc('-std=gnu11', '-D_GNU_SOURCE', '-O1', warn, *(f'-I{i}' for i in inc), '-c', '-o', o, src)
            return o

        objects = [build(d / f'engine/gfx/{u}.c', '-w') for u in UNITS] + [build(d / 'harness.c', '-Wall')]
        have, want = symbols(objects)
        # the host functions no case reaches: each stops the run with its name
        rest = sorted(n for n in want - have if re.match(r'(vka|vks|nvn|gpb|dm|AHardwareBuffer)_', n))
        (d / 'rest.c').write_text('#include <stdio.h>\n#include <stdlib.h>\n' + ''.join(
            f'void {n}(void) {{ puts("FAIL: {n} is called and has no stand-in"); fflush(stdout); abort(); }}\n' for n in rest), encoding='utf-8')
        cc('-o', cls.exe, *objects, build(d / 'rest.c', '-w'), '-lm')

    def case_(self, name):
        r = subprocess.run([str(self.exe), name], capture_output=True, text=True, timeout=300, check=False,
                           env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})   # (the process ends with its images)
        self.assertEqual((r.returncode, r.stdout), (0, 'PASSED\n'), r.stderr[-3000:])
        return r.stderr

    def test_memory_comes_back(self):
        self.case_('comes_back')

    def test_image_handle_refused_for_memory(self):
        self.case_('no_handle')

    def test_texture_read_through_the_pool(self):
        self.case_('pool_read')

    def test_memory_short_for_long(self):   # and the log does not fill with the tries
        log = self.case_('short_for_long')
        self.assertLessEqual(log.count('of image memory not allocated'), 70)

    def test_others_do_not_wait_longer(self):
        self.case_('others')

    def test_cpu_writes_are_kept(self):
        for name in ('written_before', 'written_waiting', 'flushed_before', 'flushed_waiting'):
            with self.subTest(name):
                self.case_(name)

    def test_what_stays(self):
        self.case_('unchanged')


if __name__ == '__main__':
    unittest.main()
