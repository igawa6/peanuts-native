"""PEANUTS(upstream-candidate): execute the real buffer operations over synthetic NVN mappings."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]
GFX = REPO / 'dm/gfx'
PRELUDE = r'''
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "vka_draw_range.h"
typedef uint64_t VkBuffer, VkDeviceSize;
typedef struct { uint64_t srcOffset, dstOffset, size; } VkBufferCopy;
typedef struct { void *ptr; VkBuffer buf; uint64_t off; } vka_span;
enum { PAGE = 4096, PAGES = 4 };
static uint8_t memory[6][PAGE], staging[2 * PAGE];
static const uint64_t virtual_base = UINT64_C(0x6000000000);
typedef struct { const uint8_t *phys; uint64_t gen; } vpte;
struct vpool { uint8_t *base; uint64_t size, len; };
static struct vpool pool;
static int nvn_sparse_has(void) { return pool.size != 0; }
static void rjoin_queue(uintptr_t a, uintptr_t e, const char *why) { (void)a; (void)e; (void)why; }
static vpte pages[PAGES];
static pthread_mutex_t g_vp_mu = PTHREAD_MUTEX_INITIALIZER;
static _Atomic uint64_t g_vp_gen = 1;
typedef struct { uint64_t addr, size; } nvn_sparse_part;
static int mapping_updates_on_placement;
static unsigned commands, errors;
static int g_cb;
#define VLOG(...) ((void)0)
#define VRED(...) (++errors)
#define VRED_ONCE(...) (++errors)
static struct vpool *vpool_at(const void *unused, uint64_t addr) {
    (void)unused;
    return addr >= virtual_base && addr - virtual_base < pool.size ? &pool : NULL;
}
static const vpte *vpt_get(const struct vpool *v, uint64_t off) {
    assert(v == &pool && off < v->size); return &pages[off / PAGE];
}
static uint64_t address(unsigned page, unsigned off) { return (uint64_t)(uintptr_t)(memory[page] + off); }
// The device-memory fixture: one real Vulkan allocation per physical page.
static uint64_t vka_addr_run(uint64_t addr, uint64_t n, VkBuffer *b, VkDeviceSize *o) {
    for (unsigned i = 0; i < 6; i++) if (addr >= address(i, 0) && addr - address(i, 0) < PAGE) {
        *b = i + 1; *o = addr - address(i, 0);
        return n < PAGE - *o ? n : PAGE - *o;
    }
    return 0;
}
static int vka_addr(uint64_t addr, uint64_t n, VkBuffer *b, VkDeviceSize *o, void *unused) {
    (void)unused; return n && vka_addr_run(addr, n, b, o) == n;
}
static void mtl_pool_need(const void *p, uint64_t n, const char *why) {
    (void)p; (void)n; (void)why;
    if (mapping_updates_on_placement) atomic_fetch_add(&g_vp_gen, 1);
}
static uint8_t *data(VkBuffer b, uint64_t off, uint64_t size) {
    assert(b >= 1 && b <= 7);
    assert(off + size <= (b == 7 ? sizeof staging : PAGE));
    return (b == 7 ? staging : memory[b - 1]) + off;
}
static void copy(int cb, VkBuffer from, VkBuffer to, unsigned count, const VkBufferCopy *r) {
    (void)cb; assert(count == 1); commands++;
    memcpy(data(to, r->dstOffset, r->size), data(from, r->srcOffset, r->size), r->size);
}
static void fill(int cb, VkBuffer b, uint64_t off, uint64_t size, uint32_t value) {
    (void)cb; assert(size && !((off | size) & 3)); commands++;
    uint8_t *p = data(b, off, size);
    for (uint64_t i = 0; i < size; i += 4) memcpy(p + i, &value, 4);
}
static struct {
    void (*vkCmdCopyBuffer)(int, VkBuffer, VkBuffer, unsigned, const VkBufferCopy *);
    void (*vkCmdFillBuffer)(int, VkBuffer, uint64_t, uint64_t, uint32_t);
} vk = {copy, fill};
static int vka_scratch(uint64_t n, unsigned align, vka_span *s) {
    (void)align; assert(n <= sizeof staging); *s = (vka_span){staging, 7, 0}; return 1;
}
static void vka_tex_gw_copy(uint64_t s, uint64_t d, uint64_t n) { (void)s; (void)d; (void)n; }
static void vka_tex_gw_fill(uint64_t d, uint64_t n, uint32_t v) { (void)d; (void)n; (void)v; }
static void vka_tex_gw_update(uint64_t d, uint64_t n, const void *p) { (void)d; (void)n; (void)p; }
'''

CASES = r'''
static void reset(void) {
    memset(memory, 0, sizeof memory); memset(pages, 0, sizeof pages);
    pool = (struct vpool){(uint8_t *)(uintptr_t)virtual_base, PAGES * PAGE, PAGES * PAGE};
    pages[0].phys = memory[0]; pages[1].phys = memory[2]; pages[3].phys = memory[1];
    commands = errors = 0;
}
int main(int argc, char **argv) {
    assert(argc == 2); reset();
    if (!strcmp(argv[1], "copy")) {
        for (unsigned i = 0; i < PAGE; i++) memory[4][i] = (uint8_t)(i * 17 + 9);
        buf_copy(address(4, 0), address(5, 0), 48);
        assert(!memcmp(memory[4], memory[5], 48));
        // Rise's first reported copy: 48 bytes into a virtual pool, then read it through the virtual address.
        buf_copy(address(4, 0), virtual_base + 0xc0, 48);
        assert(!memcmp(memory[4], memory[0] + 0xc0, 48));
        buf_copy(virtual_base + 0xc0, address(5, 64), 48);
        assert(!memcmp(memory[4], memory[5] + 64, 48));
        // A single logical transfer crosses physically disjoint pages.
        buf_copy(address(4, 0), virtual_base + PAGE - 16, 48);
        assert(!memcmp(memory[4], memory[0] + PAGE - 16, 16));
        assert(!memcmp(memory[4] + 16, memory[2], 32));
        buf_copy(virtual_base + PAGE - 16, address(5, 128), 48);
        assert(!memcmp(memory[4], memory[5] + 128, 48));
        assert(commands == 7 && errors == 0);
    } else if (!strcmp(argv[1], "fill_update")) {
        uint32_t word = 0x12345678, got;
        buf_fill(virtual_base + PAGE - 8, 16, word);
        memcpy(&got, memory[0] + PAGE - 8, 4); assert(got == word);
        memcpy(&got, memory[2] + 4, 4); assert(got == word);
        uint8_t bytes[48]; for (unsigned i = 0; i < sizeof bytes; i++) bytes[i] = (uint8_t)i;
        buf_update(bytes, virtual_base + PAGE - 16, sizeof bytes);
        assert(!memcmp(bytes, memory[0] + PAGE - 16, 16));
        assert(!memcmp(bytes + 16, memory[2], 32));
        assert(commands == 4 && errors == 0);
        buf_fill(virtual_base + 1, 4, word); assert(commands == 4 && errors == 1);
    } else if (!strcmp(argv[1], "holes_remap")) {
        memset(memory[4], 0x6a, PAGE); memset(memory[1], 0x7b, PAGE);
        // A hole stops the transfer; it must not write through into a later mapped page.
        buf_copy(address(4, 0), virtual_base + 2 * PAGE - 8, 16);
        assert(memory[2][PAGE - 1] == 0x6a && memory[1][0] == 0x7b);
        assert(commands == 1 && errors == 1);
        buf_update(memory[4], virtual_base + 2 * PAGE, 16);
        assert(commands == 1 && errors == 2);
        buf_fill(virtual_base + 2 * PAGE, 16, 0); assert(commands == 1 && errors == 3);
        pages[0].phys = memory[3];
        buf_copy(address(4, 0), virtual_base, 16);
        assert(memory[3][0] == 0x6a && memory[0][0] == 0);
        // Unmapping a previously valid page must not leave a stale buffer lookup.
        pages[0].phys = NULL;
        buf_copy(address(4, 0), virtual_base, 16); assert(commands == 2 && errors == 4);
        buf_copy(0, 0, 0); buf_fill(0, 0, 0); buf_update(NULL, 0, 0);
        assert(commands == 2 && errors == 4);
    } else if (!strcmp(argv[1], "indirect")) {
        VkBuffer b, cb; VkDeviceSize o, co;
        assert(mdi_ranges(address(4, 0), address(5, 0), 3, 20, 20, &b, &o, &cb, &co));
        assert(mdi_ranges(virtual_base + 128, virtual_base + PAGE + 4, 3, 20, 20, &b, &o, &cb, &co));
        assert(b == 1 && o == 128 && cb == 3 && co == 4);
        // Vulkan requires each whole argument/count range in one buffer, never across a gap or separate allocations.
        assert(!mdi_ranges(virtual_base + PAGE - 16, virtual_base, 2, 20, 20, &b, &o, &cb, &co));
        assert(!mdi_ranges(virtual_base, virtual_base + 2 * PAGE, 1, 20, 20, &b, &o, &cb, &co));
        assert(!mdi_ranges(virtual_base + 1, virtual_base, 1, 20, 20, &b, &o, &cb, &co));
        assert(!mdi_ranges(virtual_base, virtual_base + 1, 1, 20, 20, &b, &o, &cb, &co));
    } else return 2;
    return 0;
}
'''


class SparseBuffers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cc = shutil.which('cc')
        if not cc:
            raise unittest.SkipTest('needs a C compiler')
        nvn = (GFX / 'nvn/hle_nvn.c').read_text()
        mem = (GFX / 'vk_android/vka_mem.c').read_text()
        commands = (GFX / 'vk_android/vka_exec.c').read_text()
        draw = (GFX / 'vk_android/vka_draw.c').read_text()
        # Compile the production mapping resolver and transfer/indirect-range functions, not reimplementations.
        functions = nvn[nvn.index('static uint64_t vpt_run('):nvn.index('int nvn_sparse_runs(')]
        functions += mem[mem.index('uint64_t nvn_sparse_run('):mem.index('int plat_mem_read(')]
        functions += commands[commands.index('static void buf_copy('):commands.index('// ---------- Clears ----------')]
        functions += draw[draw.index('static int mdi_ranges('):draw.index('// They are not: the count as the CPU reads it now')]
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        path = Path(cls.tmp.name)
        source = path / 'sparse.c'
        source.write_text(PRELUDE + functions + CASES)
        cls.exe = path / 'sparse'
        result = subprocess.run([cc, '-std=c11', '-O1', '-fsanitize=undefined', '-fno-sanitize-recover=all',
                                 '-pthread', '-I', str(GFX / 'vk_android'), str(source), '-o', str(cls.exe)],
                                capture_output=True, text=True)
        if result.returncode:
            raise AssertionError(result.stderr)

    def run_case(self, case):
        result = subprocess.run([str(self.exe), case], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_copy_to_and_from_disjoint_pages(self):
        self.run_case('copy')

    def test_fill_and_inline_update_cross_pages(self):
        self.run_case('fill_update')

    def test_holes_and_changed_mappings(self):
        self.run_case('holes_remap')

    def test_gpu_indirect_arguments_and_count(self):
        self.run_case('indirect')


NATIVE_PRELUDE = r'''
#include <stdlib.h>
typedef uint64_t VkDeviceMemory;
typedef unsigned VkBufferUsageFlags;
typedef struct { unsigned sType, flags; uint64_t size; unsigned usage; } VkBufferCreateInfo;
typedef struct { uint64_t size, alignment; unsigned memoryTypeBits; } VkMemoryRequirements;
typedef struct { uint64_t resourceOffset, size; VkDeviceMemory memory; uint64_t memoryOffset; unsigned flags; } VkSparseMemoryBind;
typedef struct { VkBuffer buffer; uint64_t offset, range; } VkDescriptorBufferInfo;
enum { VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO = 1, VK_BUFFER_CREATE_SPARSE_BINDING_BIT = 1,
       VK_BUFFER_CREATE_SPARSE_ALIASED_BIT = 2, VK_BUFFER_USAGE_STORAGE_BUFFER_BIT = 1,
       VK_BUFFER_USAGE_TRANSFER_SRC_BIT = 2, VK_BUFFER_USAGE_TRANSFER_DST_BIT = 4 };
static struct { int dev, sparse_buf; unsigned guest_type; uint64_t sb_range; } V = {0, 1, 0, 64 * PAGE};
#define VKA_ENV(name, fallback) (fallback)
#define UNPLACED(kind, addr) ((void)0)
typedef struct { uint64_t lo, hi, mem, buf, boff; } seg_t;
static pthread_rwlock_t g_rw = PTHREAD_RWLOCK_INITIALIZER;
static pthread_mutex_t g_pl = PTHREAD_MUTEX_INITIALIZER;
#define map_gen g_vp_gen
static uint64_t mem_gen = 1, alignment = PAGE, charged, budget = 1 << 20;
static uint64_t buffer_sizes[256];
static unsigned next_buffer = 64, binds_made, destroyed;
static int bind_fails, memory_updates_on_create;
static uint64_t nvn_sparse_gen(void) { return map_gen; }
static uint64_t vka_mem_gen(void) { return mem_gen; }
static uint64_t vka_fence_last(void) { return 7; }
static const seg_t *lookup(uintptr_t a, seg_t *out) {
    for (unsigned i = 0; i < 6; i++) if (a >= address(i, 0) && a - address(i, 0) < PAGE) {
        *out = (seg_t){address(i, 0), address(i, PAGE), i + 1, i + 1, 0}; return out;
    }
    return NULL;
}
static int create_buffer(int dev, const VkBufferCreateInfo *ci, void *allocator, VkBuffer *b) {
    (void)dev; (void)allocator;
    assert(ci->flags == (VK_BUFFER_CREATE_SPARSE_BINDING_BIT | VK_BUFFER_CREATE_SPARSE_ALIASED_BIT));
    assert(next_buffer < 256); *b = next_buffer++; buffer_sizes[*b] = ci->size;
    if (memory_updates_on_create) mem_gen++;
    return 0;
}
static void buffer_requirements(int dev, VkBuffer b, VkMemoryRequirements *mr) {
    (void)dev; assert(b >= 64 && b < next_buffer);
    *mr = (VkMemoryRequirements){(buffer_sizes[b] + alignment - 1) & ~(alignment - 1), alignment, 1};
}
static void destroy_buffer(int dev, VkBuffer b, void *allocator) {
    (void)dev; (void)allocator; assert(buffer_sizes[b]); buffer_sizes[b] = 0; destroyed++;
}
static struct {
    int (*vkCreateBuffer)(int, const VkBufferCreateInfo *, void *, VkBuffer *);
    void (*vkGetBufferMemoryRequirements)(int, VkBuffer, VkMemoryRequirements *);
    void (*vkDestroyBuffer)(int, VkBuffer, void *);
} native_vk = {create_buffer, buffer_requirements, destroy_buffer};
#define vk native_vk
typedef struct { VkBuffer buffer; unsigned count; VkSparseMemoryBind binds[8]; } vks_buf;
static vks_buf *aliases[256];
static vks_buf *vks_buffer_new(VkBuffer b, const VkSparseMemoryBind *binds, uint32_t count) {
    if (bind_fails) return NULL;
    assert(count && count <= 8); uint64_t end = 0;
    for (unsigned i = 0; i < count; i++) {
        assert(binds[i].resourceOffset == end && binds[i].memory >= 1 && binds[i].memory <= 6);
        assert(binds[i].memoryOffset + binds[i].size <= PAGE);
        end += binds[i].size;
    }
    assert(end == buffer_sizes[b]);
    vks_buf *s = calloc(1, sizeof *s); assert(s);
    s->buffer = b; s->count = count; memcpy(s->binds, binds, count * sizeof *binds);
    aliases[b] = s; binds_made++; return s;
}
static int vks_buffer_free(vks_buf *s) {
    assert(aliases[s->buffer] == s); aliases[s->buffer] = NULL;
    destroy_buffer(0, s->buffer, NULL); free(s); return 1;
}
static int vks_va_take(uint64_t n) { if (charged + n > budget) return 0; charged += n; return 1; }
static void vks_va_give(uint64_t n) { assert(n <= charged); charged -= n; }
static struct { void (*fn)(void *); void *arg; } deferred[32];
static unsigned ndeferred;
static void vka_after(uint64_t fence, void (*fn)(void *), void *arg) {
    assert(fence == 7 && ndeferred < 32); deferred[ndeferred].fn = fn; deferred[ndeferred++].arg = arg;
}
static void finish_gpu(void) {
    for (unsigned i = 0; i < ndeferred; i++) deferred[i].fn(deferred[i].arg);
    ndeferred = 0;
}
static void gpu_write(VkBuffer b, uint64_t offset, uint8_t value) {
    vks_buf *s = aliases[b]; assert(s);
    for (unsigned i = 0; i < s->count; i++) {
        VkSparseMemoryBind *p = &s->binds[i];
        if (offset >= p->resourceOffset && offset - p->resourceOffset < p->size) {
            memory[p->memory - 1][p->memoryOffset + offset - p->resourceOffset] = value; return;
        }
    }
    abort();
}
'''

NATIVE_CASES = r'''
int main(int argc, char **argv) {
    assert(argc == 2);
    pool = (struct vpool){(uint8_t *)(uintptr_t)virtual_base, PAGES * PAGE, PAGES * PAGE};
    pages[0].phys = memory[0]; pages[1].phys = memory[2]; pages[2].phys = memory[4];
    VkDescriptorBufferInfo bi;
    if (!strcmp(argv[1], "unsupported")) V.sparse_buf = 0;
    if (!strcmp(argv[1], "alignment")) alignment = 2 * PAGE;
    if (!strcmp(argv[1], "budget")) budget = 0;
    if (!strcmp(argv[1], "bind_failure")) bind_fails = 1;
    if (!strcmp(argv[1], "placement_updates")) mapping_updates_on_placement = 1;
    if (!strcmp(argv[1], "memory_updates")) memory_updates_on_create = 1;
    assert(ssbo_desc(virtual_base, 5 * PAGE / 2, &bi));
    if (!V.sparse_buf || alignment != PAGE || !budget || bind_fails) {
        assert(bi.buffer == 1 && bi.range == PAGE && !charged && !binds_made);
        return 0;
    }
    assert(bi.range == 5 * PAGE / 2 && bi.offset == 0 && binds_made == 1);
    VkBuffer original = bi.buffer;
    gpu_write(original, PAGE + 13, 0x4a); gpu_write(original, 2 * PAGE + 19, 0x6b);
    assert(memory[2][13] == 0x4a && memory[4][19] == 0x6b);   // GPU writes alias the physical pools, including beyond the first run
    if (!strcmp(argv[1], "span") || !strcmp(argv[1], "placement_updates") || !strcmp(argv[1], "memory_updates")) {
        assert(ssbo_desc(virtual_base, 5 * PAGE / 2, &bi) && bi.buffer == original && binds_made == 1);
        map_gen++;   // an unrelated mapping change must not make another binding of the same physical runs
        assert(ssbo_desc(virtual_base, 5 * PAGE / 2, &bi) && bi.buffer == original && binds_made == 1);
        assert(ssbo_desc(address(1, 12), 64, &bi) && bi.buffer == 2 && bi.range == 64);
    } else if (!strcmp(argv[1], "remap")) {
        pages[1].phys = memory[3]; map_gen++;
        assert(ssbo_desc(virtual_base, 5 * PAGE / 2, &bi) && bi.buffer != original && binds_made == 2);
        gpu_write(original, PAGE + 17, 0x77); gpu_write(bi.buffer, PAGE + 17, 0x88);
        assert(memory[2][17] == 0x77 && memory[3][17] == 0x88);   // already recorded commands keep the old mapping
    } else if (!strcmp(argv[1], "hole")) {
        pages[2].phys = NULL; map_gen++;
        assert(ssbo_desc(virtual_base, 3 * PAGE, &bi) && bi.range == 2 * PAGE);
    } else if (!strcmp(argv[1], "unknown_size")) {
        assert(ssbo_desc(virtual_base, 0, &bi) && bi.range == 3 * PAGE);
    } else if (!strcmp(argv[1], "retire")) {
        vka_gpu_buffer_collect(); vka_gpu_buffer_collect(); vka_gpu_buffer_collect();
        assert(ndeferred == 1 && aliases[original]);
        gpu_write(original, PAGE + 21, 0x99); finish_gpu();
        assert(!aliases[original] && !charged);
    } else if (!strcmp(argv[1], "free_pool")) {
        virtual_forget(3, 1); mem_gen++;
        assert(!aliases[original] && !charged);
    } else return 2;
    return 0;
}
'''


class SparseDescriptors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cc = shutil.which('cc')
        if not cc:
            raise unittest.SkipTest('needs a C compiler')
        nvn = (GFX / 'nvn/hle_nvn.c').read_text()
        mem = (GFX / 'vk_android/vka_mem.c').read_text()
        draw = (GFX / 'vk_android/vka_draw.c').read_text()
        prelude = PRELUDE.replace('static uint8_t memory', '_Alignas(65536) static uint8_t memory')
        functions = nvn[nvn.index('static uint64_t vpt_run('):nvn.index('int nvn_sparse_runs(')]
        functions += mem[mem.index('uint64_t nvn_sparse_run('):mem.index('int plat_mem_read(')]
        functions += mem[mem.index('// PEANUTS(upstream-candidate): one storage-buffer descriptor'):mem.index('// Raw global memory\'s sink')]
        functions += draw[draw.index('static int ssbo_desc('):draw.index('// Driver segments (c0')]
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        path = Path(cls.tmp.name)
        source = path / 'descriptors.c'
        source.write_text(prelude + NATIVE_PRELUDE + functions + NATIVE_CASES)
        cls.exe = path / 'descriptors'
        result = subprocess.run([cc, '-std=c11', '-O1', '-fsanitize=undefined', '-fno-sanitize-recover=all',
                                 '-pthread', '-I', str(GFX / 'vk_android'), str(source), '-o', str(cls.exe)],
                                capture_output=True, text=True)
        if result.returncode:
            raise AssertionError(result.stderr)

    def test_virtual_descriptors(self):
        for case in ('span', 'placement_updates', 'memory_updates', 'remap', 'hole', 'unknown_size', 'retire', 'free_pool', 'unsupported', 'alignment', 'budget', 'bind_failure'):
            with self.subTest(case=case):
                result = subprocess.run([str(self.exe), case], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)


QUEUE_PRELUDE = r'''
#include <vulkan/vulkan_core.h>
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
typedef struct vks_img vks_img;
typedef struct vks_buf vks_buf;
static struct { VkDevice dev; VkQueue q; int sparse_buf; pthread_mutex_t qmu; } V = {.sparse_buf = 1, .qmu = PTHREAD_MUTEX_INITIALIZER};
static uint64_t signalled, waited;
static unsigned submits, batches, destroyed;
static int fail_submit, fail_bind, fail_wait, fail_semaphore, hung;
#define VRED(...) ((void)0)
#define VRED_ONCE(...) ((void)0)
static int vka_hung(void) { return hung; }
static uint64_t vka_hang_ns(void) { return 1; }
static void vka_device_lost(const char *why) { (void)why; hung = 1; }
static void slot_give(uint32_t slot, uint64_t n) { (void)slot; (void)n; assert(0); }
static void blocks_trim(void) {}
void vks_queue_locked(uint32_t *, VkSemaphore *, uint64_t *, VkPipelineStageFlags *);
static VkResult semaphore(VkDevice d, const VkSemaphoreCreateInfo *ci, const VkAllocationCallbacks *a, VkSemaphore *s) {
    (void)d; (void)a; assert(((const VkSemaphoreTypeCreateInfo *)ci->pNext)->semaphoreType == VK_SEMAPHORE_TYPE_TIMELINE);
    if (fail_semaphore) return VK_ERROR_OUT_OF_HOST_MEMORY;
    *s = (VkSemaphore)(uintptr_t)1; return VK_SUCCESS;
}
static VkResult submit(VkQueue q, uint32_t count, const VkSubmitInfo *si, VkFence f) {
    (void)q; (void)f; assert(count == 1 && !si->commandBufferCount);
    const VkTimelineSemaphoreSubmitInfo *t = si->pNext;
    if (signalled) assert(t->waitSemaphoreValueCount == 1 && *t->pWaitSemaphoreValues == signalled);
    else assert(!t->waitSemaphoreValueCount);
    assert(t->signalSemaphoreValueCount == 1 && *t->pSignalSemaphoreValues == signalled + 1);
    submits++;
    if (fail_submit) return VK_ERROR_OUT_OF_HOST_MEMORY;
    signalled = *t->pSignalSemaphoreValues; return VK_SUCCESS;
}
static VkResult bind(VkQueue q, uint32_t count, const VkBindSparseInfo *bi, VkFence f) {
    (void)q; (void)f; assert(count == 1 && bi->bufferBindCount == 1);
    const VkTimelineSemaphoreSubmitInfo *t = bi->pNext;
    assert(t->waitSemaphoreValueCount == 1 && *t->pWaitSemaphoreValues == signalled);
    assert(t->signalSemaphoreValueCount == 1 && *t->pSignalSemaphoreValues == signalled + 1);
    assert(bi->pBufferBinds[0].bindCount == 2 && bi->pBufferBinds[0].pBinds[1].resourceOffset == 4096);
    batches++;
    if (fail_bind) return VK_ERROR_OUT_OF_HOST_MEMORY;
    signalled = *t->pSignalSemaphoreValues; return VK_SUCCESS;
}
static VkResult wait_semaphore(VkDevice d, const VkSemaphoreWaitInfo *wi, uint64_t timeout) {
    (void)d; (void)timeout; assert(wi->semaphoreCount == 1 && *wi->pValues <= signalled);
    waited = *wi->pValues; return fail_wait ? VK_TIMEOUT : VK_SUCCESS;
}
static void destroy(VkDevice d, VkBuffer b, const VkAllocationCallbacks *a) { (void)d; (void)b; (void)a; destroyed++; }
static struct {
    PFN_vkCreateSemaphore vkCreateSemaphore; PFN_vkQueueSubmit vkQueueSubmit; PFN_vkQueueBindSparse vkQueueBindSparse;
    PFN_vkWaitSemaphores vkWaitSemaphores; PFN_vkDestroyBuffer vkDestroyBuffer;
} vk = {semaphore, submit, bind, wait_semaphore, destroy};
'''
QUEUE_CASES = r'''
int main(int argc, char **argv) {
    assert(argc == 2);
    fail_submit = !strcmp(argv[1], "submit_failure"); fail_bind = !strcmp(argv[1], "bind_failure");
    fail_semaphore = !strcmp(argv[1], "semaphore_failure");
    VkSparseMemoryBind ranges[2] = {{.size = 4096, .memory = (VkDeviceMemory)(uintptr_t)4},
                                  {.resourceOffset = 4096, .size = 4096, .memory = (VkDeviceMemory)(uintptr_t)5}};
    vks_buf *s = vks_buffer_new((VkBuffer)(uintptr_t)2, ranges, 2);
    if (fail_submit || fail_bind || fail_semaphore) {
        assert(!s && !g_pb && !destroyed);
        fail_submit = fail_bind = fail_semaphore = 0;
        s = vks_buffer_new((VkBuffer)(uintptr_t)2, ranges, 2);
    }
    assert(s && s->last == signalled && !g_pb);
    VkSemaphore ws[1]; uint64_t wv[1]; VkPipelineStageFlags wst[1]; uint32_t nw = 0;
    unsigned before = submits;
    vks_queue_locked(&nw, ws, wv, wst);
    assert(nw == 1 && wv[0] == s->last && wst[0] == VK_PIPELINE_STAGE_ALL_COMMANDS_BIT && submits == before);
    if (!strcmp(argv[1], "wait_failure")) { fail_wait = 1; assert(!vks_buffer_free(s) && !destroyed); fail_wait = 0; }
    if (!strcmp(argv[1], "device_lost")) { hung = 1; assert(!vks_buffer_free(s) && !destroyed); hung = 0; }
    assert(vks_buffer_free(s) && destroyed == 1 && waited == signalled);
    s = vks_buffer_new((VkBuffer)(uintptr_t)3, ranges, 2);
    assert(s && s->last == signalled && vks_buffer_free(s) && destroyed == 2);
    return 0;
}
'''


class SparseQueue(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cc = shutil.which('cc')
        if not cc:
            raise unittest.SkipTest('needs a C compiler')
        sparse = (GFX / 'vk_android/vka_sparse.c').read_text()
        functions = sparse[sparse.index('#define TILE'):sparse.index('static int grow(')]
        functions += sparse[sparse.index('static int timeline_ready('):sparse.index('// Sparse address space')]
        functions += sparse[sparse.index('#define CMPK'):sparse.index('void vks_stats(')]
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        path = Path(cls.tmp.name)
        source = path / 'queue.c'
        source.write_text(QUEUE_PRELUDE + functions + QUEUE_CASES)
        cls.exe = path / 'queue'
        result = subprocess.run([cc, '-std=c11', '-O1', '-fsanitize=undefined', '-fno-sanitize-recover=all',
                                 '-pthread', '-I', str(REPO / 'dm/third_party/vulkan-headers/include'), str(source), '-o', str(cls.exe)],
                                capture_output=True, text=True)
        if result.returncode:
            raise AssertionError(result.stderr)

    def test_bind_order_and_failures(self):
        for case in ('order', 'submit_failure', 'bind_failure', 'semaphore_failure', 'wait_failure', 'device_lost'):
            with self.subTest(case=case):
                result = subprocess.run([str(self.exe), case], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
