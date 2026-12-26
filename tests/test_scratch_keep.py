"""The Vulkan replay's scratch pool keeps the blocks a heavy frame needs, instead of freeing them and allocating them again in every frame (vka_dev.c "Scratch memory",
vka_sblk.h). The section of vka_dev.c is compiled as it is over a stand-in Vulkan device that counts allocations and refuses to free or hand out a block the GPU still
uses, with frames, fences and a clock played by the program below. MiB throughout; a block is 16 MiB."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
VKA = ROOT / 'engine/gfx/vk_android'

PRE = r'''
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan_core.h>
#include <pthread.h>
#include <stdarg.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "vka_sblk.h"
#define FNS(X) X(vkCreateBuffer) X(vkDestroyBuffer) X(vkGetBufferMemoryRequirements) X(vkAllocateMemory) X(vkFreeMemory) X(vkBindBufferMemory) X(vkMapMemory) \
    X(vkUnmapMemory) X(vkGetSemaphoreCounterValue)
#define DECL(n) PFN_##n n;
static struct { FNS(DECL) } vk;
static struct { VkDevice dev; } V;
typedef struct { VkBuffer buf; uint8_t *ptr; VkDeviceSize off; } vka_span;
extern _Thread_local int vka_scr_up;
#define VRED(...) do { printf("[RED] " __VA_ARGS__); exit(3); } while (0)
#define VLOG(...) do { char l[400]; snprintf(l, sizeof l, __VA_ARGS__); } while (0)
static uint64_t t_now, t_done, t_udone;   // the clock, the submissions' timeline and the upload timeline
static uint64_t now_ns(void) { return t_now; }
static uint64_t vka_done(void) { return t_done; }
static int vka_hung(void) { return 0; }
static uint32_t vka_mem_type(uint32_t bits, VkMemoryPropertyFlags want, VkMemoryPropertyFlags no) { (void)bits; (void)want; (void)no; return 0; }
static uint64_t vka_tex_mem_nolock(int *n) { *n = 0; return 0; }
static uint64_t vka_mem_placed_nolock(void) { return 0; }
static uint64_t vks_bytes_nolock(void) { return 0; }
void vka_mem_grew(uint64_t bytes);
'''

DRIVER = r'''
#define MB (1ull << 20)
enum { NBLK = 1 << 16 };   // block k: its buffer, memory and address are k * 2^32 (never read or written)
static struct { uint64_t size, fence; int live, open, up; } K[NBLK];
static int n_blk; static uint64_t held, peak, made;
static void bad(const char *why, uint64_t k) { printf("FAIL %s (block %llu)\n", why, (unsigned long long)k); exit(4); }
static int busy(uint64_t k) { return K[k].open || K[k].fence > (K[k].up ? t_udone : t_done); }
static VkResult mk_buf(VkDevice d, const VkBufferCreateInfo *i, const VkAllocationCallbacks *a, VkBuffer *b) {
    (void)d; (void)a; if (++n_blk == NBLK) bad("too many blocks", 0);
    K[n_blk].size = i->size; *b = (VkBuffer)((uint64_t)n_blk << 32); return VK_SUCCESS; }
static void rm_buf(VkDevice d, VkBuffer b, const VkAllocationCallbacks *a) { (void)d; (void)b; (void)a; }
static void reqs(VkDevice d, VkBuffer b, VkMemoryRequirements *r) { (void)d; *r = (VkMemoryRequirements){K[(uint64_t)b >> 32].size, 256, 1}; }
static VkResult mk_mem(VkDevice d, const VkMemoryAllocateInfo *i, const VkAllocationCallbacks *a, VkDeviceMemory *m) {
    (void)d; (void)a; K[n_blk].live = 1; held += i->allocationSize; made += i->allocationSize; if (held > peak) peak = held;
    *m = (VkDeviceMemory)((uint64_t)n_blk << 32); return VK_SUCCESS; }
static void rm_mem(VkDevice d, VkDeviceMemory m, const VkAllocationCallbacks *a) {
    (void)d; (void)a; uint64_t k = (uint64_t)m >> 32;
    if (!K[k].live) bad("freed twice", k); if (busy(k)) bad("freed while in use", k);
    K[k].live = 0; held -= K[k].size; }
static VkResult bindm(VkDevice d, VkBuffer b, VkDeviceMemory m, VkDeviceSize o) { (void)d; (void)b; (void)m; (void)o; return VK_SUCCESS; }
static VkResult mapm(VkDevice d, VkDeviceMemory m, VkDeviceSize o, VkDeviceSize n, VkMemoryMapFlags f, void **p) {
    (void)d; (void)o; (void)n; (void)f; *p = (void *)(uintptr_t)(uint64_t)m; return VK_SUCCESS; }
static void unmap(VkDevice d, VkDeviceMemory m) { (void)d; (void)m; }
static VkResult counter(VkDevice d, VkSemaphore s, uint64_t *v) { (void)d; (void)s; *v = t_udone; return VK_SUCCESS; }

#define MS 1000000ull
// After every request: the pool is never larger than what is in use and 64 MiB, or than what the submissions had in use at once in the last two windows (over: how often
// it was). A window ends at the first request after its second, which the frames below bring at most 39 ms late
enum { H = 1 << 14 };
static uint64_t ht[H], hu[H], over; static unsigned hn;
static void look(void) {
    uint64_t u[2] = {0}, need = 0; for (int k = 1; k <= n_blk; k++) if (K[k].live && busy(k)) u[K[k].up] += K[k].size;
    ht[hn % H] = t_now; hu[hn++ % H] = u[0];
    if (held <= u[0] + u[1] + 64 * MB) return;
    for (unsigned k = 0; k < H && k < hn; k++) if (t_now - ht[k] < 2080 * MS && hu[k] > need) need = hu[k];
    over += held > need;
}
// bytes in pieces of at most piece; every piece's block is checked and marked as the owner's (up: an upload batch)
static void take(uint64_t bytes, uint64_t piece, int up) {
    vka_scr_up = up;
    for (; bytes; bytes -= piece) {
        if (piece > bytes) piece = bytes;
        vka_span s; if (!vka_scratch(piece, 16, &s)) bad("no memory", 0);
        uint64_t k = (uint64_t)s.buf >> 32;
        if (!K[k].live || s.off + piece > K[k].size) bad("a span outside its block", k);
        if (!K[k].open && busy(k)) bad("handed out while in use", k);
        if (K[k].open && K[k].up != up) bad("a block with two owners", k);
        K[k].open = 1; K[k].up = up;
        if (s.off == 0) look();
    }
    vka_scr_up = 0;
}
static void close_(uint64_t value, int up) {
    for (int k = 1; k <= n_blk; k++) if (K[k].open && K[k].up == up) { K[k].open = 0; K[k].fence = value; }
    if (up) retire(1, value); else vka_scratch_retire(value);
}
static uint64_t g_f, g_u;   // the last submission's fence, the last upload batch's value
static uint64_t sub(uint64_t bytes, uint64_t flight, uint64_t ns) {   // one submission with this much scratch, the GPU flight submissions behind: the bytes allocated
    uint64_t m = made; t_now += ns; g_f++; t_done = g_f > flight + 1 ? g_f - 1 - flight : 0;
    take(bytes, 256 << 10, 0); close_(g_f, 0); return made - m;
}
static void start(void) {   // an empty pool, a new clock
    t_done = t_udone = UINT64_MAX; while (g_busy) { sblk *b = g_busy; g_busy = b->next; vk.vkFreeMemory(V.dev, b->mem, NULL); free(b); }
    t_now += 100000000000ull; t_done = t_udone = g_f = g_u = peak = 0; memset(K, 0, sizeof K); n_blk = 0; if (held) bad("not empty", 0);
}
static uint64_t rnd(void) { static uint64_t x = 88172645463325252ull; x ^= x << 13; x ^= x >> 7; x ^= x << 17; return x; }
int main(void) {
    vk.vkCreateBuffer = mk_buf; vk.vkDestroyBuffer = rm_buf; vk.vkGetBufferMemoryRequirements = reqs; vk.vkAllocateMemory = mk_mem; vk.vkFreeMemory = rm_mem;
    vk.vkBindBufferMemory = bindm; vk.vkMapMemory = mapm; vk.vkUnmapMemory = unmap; vk.vkGetSemaphoreCounterValue = counter; g_utl = (VkSemaphore)1;
    static const int need[] = {3, 5, 8, 11, 13};
    for (int i = 0; i < 5; i++) for (uint64_t fl = 1; fl <= 2; fl++) {   // the same frame again and again
        start(); uint64_t m = 0;
        for (int f = 0; f < 200; f++) { uint64_t n = sub(need[i] * 16 * MB, fl, 17 * MS); if (f >= 150) m += n; }
        printf("steady-%d-%llu %llu %llu %llu\n", need[i], (unsigned long long)fl, (unsigned long long)(m / 50 / MB), (unsigned long long)(peak / MB), (unsigned long long)(held / MB));
    }
    {   // a heavy scene's fences come early or late: 0 to 2 submissions behind
        start(); uint64_t m = 0;
        for (int f = 0; f < 400; f++) { uint64_t n = sub(12 * 16 * MB, f % 7 == 3 ? 0 : 1 + (uint64_t)(f % 3 == 0), 50 * MS); if (f >= 100) m += n; }
        printf("jitter %llu %llu %llu\n", (unsigned long long)(m / 300 / MB), (unsigned long long)(peak / MB), (unsigned long long)(held / MB));
    }
    {   // 24 submissions a frame, one of them heavy; the GPU finishes a frame at a time
        start(); uint64_t m = 0;
        for (int f = 0; f < 200; f++) for (int s = 0; s < 24; s++) { uint64_t n = sub(s == 5 ? 12 * 16 * MB : MB, 24 + (uint64_t)s, s ? 0 : 17 * MS); if (f >= 150) m += n; }
        printf("many %llu %llu %llu\n", (unsigned long long)(m / 50 / MB), (unsigned long long)(peak / MB), (unsigned long long)(held / MB));
    }
    {   // the heavy scene ends: when is the pool as small as it was before it
        start(); for (int f = 0; f < 100; f++) sub(2 * 16 * MB, 2, 17 * MS);
        uint64_t before = held; for (int f = 0; f < 100; f++) sub(13 * 16 * MB, 2, 17 * MS);
        uint64_t t = t_now, high = held; while (held > before + 64 * MB && t_now - t < 60000 * MS) sub(2 * 16 * MB, 2, 17 * MS);
        printf("ends %llu %llu %llu\n", (unsigned long long)(before / MB), (unsigned long long)(high / MB), (unsigned long long)((t_now - t) / MS));
    }
    {   // one submission of 90 blocks at boot, then 2 a frame
        start(); for (int f = 0; f < 300; f++) sub((f == 5 ? 90 : 2) * 16 * MB, 2, 17 * MS);
        printf("burst 0 %llu %llu\n", (unsigned long long)(peak / MB), (unsigned long long)(held / MB));
    }
    {   // a boot's uploads, levels of up to 144 MiB, in batches of 64 MiB with at most 256 MiB of them in flight; then 2 blocks a frame
        start(); uint64_t batch = 0;
        for (int i = 0; i < 3000; i++) {
            uint64_t n = i % 40 == 7 ? 144 * MB : i % 11 == 3 ? 21 * MB : (1 + (uint64_t)i % 7) * MB;
            take(n, n, 1); batch += n; t_now += MS;
            if (batch >= 64 * MB) { close_(++g_u, 1); batch = 0; t_udone = g_u > 3 ? g_u - 3 : 0; }
            if (i % 60 == 59) sub(32 * MB, 2, MS);
        }
        close_(++g_u, 1); t_udone = g_u; uint64_t p = peak; for (int f = 0; f < 150; f++) sub(2 * 16 * MB, 2, 17 * MS);
        printf("uploads 0 %llu %llu\n", (unsigned long long)(p / MB), (unsigned long long)(held / MB));
    }
    {   // blocks of finished batches that stay count as no batch's (vka_up_throttle sums b->up to know whether it has to ask the driver)
        start(); for (int f = 0; f < 60; f++) sub(13 * 16 * MB, 2, 17 * MS);
        take(400 * MB, 4 * MB, 1); close_(++g_u, 1); t_udone = g_u; sub(16 * MB, 2, 17 * MS);
        uint64_t up = 0; for (sblk *b = g_busy; b; b = b->next) if (b->up) up += b->size;
        printf("staging %llu 0 %llu\n", (unsigned long long)(up / MB), (unsigned long long)(held / MB));
    }
    {   // anything at all: no block freed or handed out while in use (rm_mem, take), and look()'s limit
        start(); over = 0;
        for (int f = 0; f < 6000; f++) {
            uint64_t n = rnd() % 97 == 0 ? 60 : f / 700 % 3 == 0 ? 1 : 1 + rnd() % 14, lag = rnd() % 4;
            t_now += rnd() % 40 * MS; g_f++; if (g_f > lag + 1 && g_f - 1 - lag > t_done) t_done = g_f - 1 - lag;
            if (rnd() % 5 == 0) { uint64_t b = (1 + rnd() % 150) * MB; take(b, b, 1); close_(++g_u, 1); }
            if (t_udone < g_u && rnd() % 2) t_udone += 1 + rnd() % (g_u - t_udone);
            for (uint64_t i = 0; i < n; i++) { uint64_t piece = rnd() % 50 == 0 ? 40 * MB : 16 * MB - rnd() % MB; take(piece, piece, 0); }
            close_(g_f, 0);
        }
        printf("random %llu %llu %llu\n", (unsigned long long)over, (unsigned long long)(peak / MB), (unsigned long long)(made / MB));
    }
    vka_sblk_need w = {0};   // the window: what a second needed counts for one more, a gap of two seconds forgets it
    int ok = vka_sblk_need_add(&w, 500, 10 * VKA_SBLK_WINDOW) == 500 && vka_sblk_need_add(&w, 100, 10 * VKA_SBLK_WINDOW + 5) == 500 && vka_sblk_need_add(&w, 100, 11 * VKA_SBLK_WINDOW) == 500
             && vka_sblk_need_add(&w, 200, 12 * VKA_SBLK_WINDOW - 1) == 500 && vka_sblk_need_add(&w, 50, 12 * VKA_SBLK_WINDOW) == 200 && vka_sblk_need_add(&w, 40, 14 * VKA_SBLK_WINDOW) == 40
             && vka_sblk_keep(VKA_SBLK_STD, 48 * MB, 900 * MB, 0) && !vka_sblk_keep(VKA_SBLK_STD, 64 * MB, 900 * MB, 899 * MB) && vka_sblk_keep(VKA_SBLK_STD, 640 * MB, 900 * MB, 900 * MB)
             && !vka_sblk_keep(VKA_SBLK_STD + 65536, 0, 0, 900 * MB);
    printf("rule %d 0 0\n", ok);
    return 0;
}
'''


def section():
    s = (VKA / 'vka_dev.c').read_text(encoding='utf-8')
    return s[s.index('// ---------- Scratch memory ----------'):s.index('// ---------- Upload batches ----------')]


@unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
class ScratchKeep(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as d:
            c, exe = Path(d, 't.c'), Path(d, 't')
            c.write_text(PRE + section() + DRIVER, encoding='utf-8')
            r = subprocess.run(['cc', '-std=gnu11', '-O1', '-g', '-Wall', '-Wno-unused-function', '-Wno-misleading-indentation', '-I', str(VKA),
                                '-I', str(ROOT / 'third_party/vulkan-headers/include'), '-o', str(exe), str(c), '-lpthread'], capture_output=True, text=True)
            if r.returncode:
                raise AssertionError(r.stderr)
            r = subprocess.run([str(exe)], capture_output=True, text=True)
        cls.rc, cls.out = r.returncode, r.stdout + r.stderr
        cls.got = {ln.split()[0]: tuple(map(int, ln.split()[1:])) for ln in r.stdout.splitlines() if len(ln.split()) == 4}

    def test_no_block_freed_or_reused_while_the_gpu_reads_it(self):
        self.assertEqual(self.rc, 0, self.out)

    def test_a_steady_frame_allocates_nothing(self):   # (MiB allocated a frame; the most held at once: the blocks of the frames in flight and the one being recorded)
        for need in (3, 5, 8, 11, 13):
            for flight in (1, 2):
                made, peak, _ = self.got[f'steady-{need}-{flight}']
                self.assertEqual((made, peak), (0, need * (flight + 1) * 16), (need, flight))

    def test_late_and_early_fences(self):
        self.assertEqual(self.got['jitter'][:2], (0, 12 * 3 * 16))

    def test_many_submissions_a_frame(self):   # one heavy submission of 24
        self.assertEqual(self.got['many'][0], 0)

    def test_a_heavy_scene_ends(self):   # the blocks it needed go within two seconds or so
        before, high, ms = self.got['ends']
        self.assertEqual((before, high), (96, 624))
        self.assertLessEqual(ms, 2100)

    def test_a_burst_does_not_stay(self):   # the peak is the burst itself; then the 6 blocks in use and at most 4 idle ones
        self.assertEqual(self.got['burst'][1], (90 + 2 * 2) * 16)
        self.assertLessEqual(self.got['burst'][2], 10 * 16)

    def test_boot_uploads(self):   # levels of up to 144 MiB (Mario Kart World 1.8.0): the pool is what it was with 64 MiB of idle blocks at most, at its peak and after it
        self.assertEqual(self.got['uploads'][1:], (671, 144))

    def test_finished_staging_is_no_batch_s(self):
        self.assertEqual(self.got['staging'][0], 0)

    def test_never_more_than_needed(self):
        self.assertEqual(self.got['random'][0], 0)

    def test_the_rule(self):
        self.assertEqual(self.got['rule'][0], 1)


if __name__ == '__main__':
    unittest.main()
