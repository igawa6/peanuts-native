"""A long submission goes to the GPU in parts, cut every DM_VK_CHUNK draws while it is recorded (engine/gfx/vk_android/vka_exec.c chunk_check, chunk). Once no part is
left, everything that follows is one part, which the GPU gets only when the recording ends. With 32 parts of 150 draws that part began at draw 4,800, so the GPU sat idle
at the end of every larger frame (issues #3294, #1022).

The replay's own code is built here with stand-ins for Vulkan and the render pass. It records frames of a given number of draws and prints where they were cut."""
from pathlib import Path
import random
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
EXEC = ROOT / 'engine/gfx/vk_android/vka_exec.c'
CFLAGS = ['-std=gnu11', '-O1', '-Werror=implicit-function-declaration', '-Werror=int-conversion', '-Werror=incompatible-pointer-types',
          '-fsanitize=address,undefined', '-fno-sanitize-recover=all']
HUGE = 1   # a pass over a target too large to end and open again

PRELUDE = r'''
#include <assert.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct cb_s { int begun, ended, submitted; } *VkCommandBuffer;
typedef int VkResult; typedef void *VkFence, *VkSemaphore, *VkCommandPool, *VkQueryPool, *VkDevice; typedef uint32_t VkPipelineStageFlags;
typedef struct { int sType; VkCommandPool commandPool; int level; uint32_t commandBufferCount; } VkCommandBufferAllocateInfo;
typedef struct { int sType; uint32_t flags; } VkCommandBufferBeginInfo;
#define VK_NULL_HANDLE NULL
#define VLOG(...) ((void)0)
#define VRED(...) ((void)0)
enum { VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO, VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO, VK_COMMAND_BUFFER_LEVEL_PRIMARY, VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT,
       VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT, VK_QUERY_RESULT_64_BIT, QT_SUBMIT_ERR, QT_PART };
typedef struct { int pass; } p_set_rt;
static struct { p_set_rt rt; int has_rt; uint64_t serial; } S;
static struct { VkDevice dev; } V;
static VkCommandPool g_pool; static VkCommandBuffer g_cb;
static uint64_t g_frame, g_stat_draws, g_n_chunks, vka_n_rp;
static int g_env_chunk, g_env_pass, g_allocs, g_open = -1, g_open_huge;   // the open pass, -1 = none
static int env(const char *k, int def) { return !strcmp(k, "DM_VK_CHUNK_PASS") ? g_env_pass : !strcmp(k, "DM_VK_CHUNK") ? g_env_chunk : def; }
#define VKA_ENV(k, d) env(k, d)
static uint64_t now_ns(void) { return 0; }
static VkResult alloc_cb(VkDevice d, const VkCommandBufferAllocateInfo *ai, VkCommandBuffer *out) { *out = calloc(1, sizeof **out); g_allocs++; return *out ? 0 : -1; }
static VkResult end_cb(VkCommandBuffer c) { assert(c->begun && !c->ended); c->ended = 1; return 0; }
static VkResult reset_cb(VkCommandBuffer c, uint32_t f) { c->begun = c->ended = c->submitted = 0; return 0; }
static VkResult begin_cb(VkCommandBuffer c, const VkCommandBufferBeginInfo *bi) { assert(!c->begun); c->begun = 1; return 0; }
static struct { VkResult (*vkAllocateCommandBuffers)(VkDevice, const VkCommandBufferAllocateInfo *, VkCommandBuffer *); VkResult (*vkEndCommandBuffer)(VkCommandBuffer);
                VkResult (*vkResetCommandBuffer)(VkCommandBuffer, uint32_t); VkResult (*vkBeginCommandBuffer)(VkCommandBuffer, const VkCommandBufferBeginInfo *); } vk = {alloc_cb, end_cb, reset_cb, begin_cb};
static void q_write(VkCommandBuffer cb, int stage, VkQueryPool p, uint32_t q);
static VkResult q_get(VkDevice d, VkQueryPool p, uint32_t first, uint32_t n, size_t size, void *out, uint64_t stride, uint32_t flags);
static struct { void (*write)(VkCommandBuffer, int, VkQueryPool, uint32_t); VkResult (*get)(VkDevice, VkQueryPool, uint32_t, uint32_t, size_t, void *, uint64_t, uint32_t); } qf = {q_write, q_get};
static VkQueryPool g_qp; static double g_ts_ns = 1;
static VkSemaphore vka_gate_sem(void) { return NULL; }
static VkResult vka_submit(VkCommandBuffer cb, uint64_t sig, uint32_t nw, const VkSemaphore *w, const uint64_t *wv, const VkPipelineStageFlags *st, VkSemaphore bin) {
    assert(cb->ended && !cb->submitted); cb->submitted = 1; return 0; }
static void vka_qtrace(int a, uint64_t b, uint64_t c, uint64_t d, uint32_t e, uint32_t f, uint32_t g, uint32_t h, const void *w) {}
static void vka_enc_sync(void) {}
static int vka_enc_call(void (*fn)(const void *), const void *a, size_t n) { return 0; }
static void vka_enc_switch(VkCommandBuffer c) {}
static void vka_rp_zstats(char *b, size_t n) { b[0] = 0; }
static void vka_gbar_settle(VkCommandBuffer c) {}
static void vka_gbar_cb(VkCommandBuffer c) {}
static void vka_ub_flush(void) {}
static void vka_up_flush(void) {}
static void vka_up_throttle(void) {}
static void vka_tex_gw_part(void) { assert(g_open < 0); }   // a part ends outside a pass
static void vka_draw_cb_switch(VkCommandBuffer c) {}
static void vka_gp_part(VkCommandBuffer c) {}
static int vka_gp_split(void) { return 0; }
static void vka_rp_end(void) { g_open = -1; }
static int vka_rp_open_for(const p_set_rt *rt, int has) { return g_open == rt->pass; }
static int vka_rp_split_ok(const p_set_rt *rt, int has) { return g_open != rt->pass; }
static int vka_rp_depth(uint32_t *w, uint32_t *h) { *w = *h = g_open_huge ? 6400 : 1080; return 0; }
'''

MAIN = r'''
// The timestamp queries: a write lands in the slot's own range, once a submission, and holds a clock that goes on by 10 a write (a part's top to its bottom, its bottom to the next top)
static uint64_t g_q[NSLOT * QPS], g_tick;
static void q_write(VkCommandBuffer cb, int stage, VkQueryPool p, uint32_t q) {
    unsigned k = (g_slot_i - 1) % NSLOT;
    assert(q >= k * QPS && q < (k + 1) * QPS && !g_q[q] && cb->begun && !cb->ended); g_q[q] = g_tick += 10; }
static VkResult q_get(VkDevice d, VkQueryPool p, uint32_t first, uint32_t n, size_t size, void *out, uint64_t stride, uint32_t flags) {
    assert(first + n <= NSLOT * QPS && n * 8 <= size); memcpy(out, g_q + first, n * 8); return 0; }
// stdin: DM_VK_CHUNK DM_VK_CHUNK_PASS, then "draws flags" for each pass. The frame is recorded in more submissions than there are slots, each cut the same
int main(void) {
    static int len[20000], huge[20000]; int np = 0; static uint64_t cut[2][NCHUNK + 1]; static struct cb_s first[NSLOT];
    if (scanf("%d %d", &g_env_chunk, &g_env_pass) != 2) return 2;
    while (np < 20000 && scanf("%d %d", &len[np], &huge[np]) == 2) np++;
    int ncut = 0; uint64_t passes = 0;
    for (int sub = 0; sub < 2 * NSLOT + 1; sub++) {
        unsigned k = g_slot_i++ % NSLOT; g_frame = (uint64_t)sub;   // vka_rp_sub_begin's part of it
        memset(g_q + k * QPS, 0, QPS * sizeof *g_q);
        g_slot[k].cb = g_cb = &first[k]; reset_cb(g_cb, 0); begin_cb(g_cb, NULL);
        g_slot_frame[k] = g_frame; g_slot_ts[k] = 1; g_slot_parts[k] = 1; g_part_seen = 0; atomic_store(&g_gpu[g_frame % GRING].frame, g_frame); atomic_store(&g_gpu[g_frame % GRING].ns, 0);
        qf.write(g_cb, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, g_qp, k * QPS);
        g_chunk_draws = g_env_chunk; g_nx = 0; g_chunk_d0 = g_stat_draws;
        uint64_t d0 = g_stat_draws, rp0 = vka_n_rp; int n = 0, a0 = g_allocs;
        S.has_rt = 1;
        for (int i = 0; i < np; i++) for (int j = 0; j < len[i]; j++) {
            S.rt.pass = i; int nx = g_nx;
            chunk_check();
            if (g_nx != nx) { assert(n < NCHUNK && g_open < 0); cut[sub > 0][n++] = g_stat_draws - d0; }
            if (g_open != i) { vka_rp_end(); g_open = i; g_open_huge = huge[i]; vka_n_rp++; }
            g_stat_draws++;
        }
        vka_rp_end();
        if (sub) assert(n == ncut && !memcmp(cut[0], cut[1], sizeof cut[0][0] * (size_t)n) && vka_n_rp - rp0 == passes);
        ncut = n; passes = vka_n_rp - rp0;
        assert(g_allocs - a0 == (sub < NSLOT ? n : 0));   // a slot's command buffers are used again
        assert(g_slot_parts[k] == (uint32_t)n + 1);
        qf.write(g_cb, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT, g_qp, k * QPS + 2 * (g_slot_parts[k] - 1) + 1);   // sub_commit's part
        gpu_slot_done(k);
        assert(atomic_load(&g_gpu[g_frame % GRING].ns) == 10u * (unsigned)(n + 1));   // every part's GPU time is counted
    }
    for (unsigned k = 0; k < NSLOT; k++) for (int i = 0; i < NCHUNK; i++) free(g_slot[k].x[i]);
    printf("%llu", (unsigned long long)passes);
    for (int i = 0; i < ncut; i++) printf(" %llu", (unsigned long long)cut[0][i]);
    printf("\n");
    return 0;
}
'''


def between(s, a, b):
    i = s.index(a)
    return s[i:s.index(b, i)]


def program(s):
    """the replay's slots, its GPU time per part, and the code that cuts a submission, with the stand-ins around them"""
    return (PRELUDE + between(s, 'enum { NSLOT = 8 };', 'static VkCommandPool g_pool;') + between(s, 'enum { GRING = 64 };', 'static int ts_init(void)')
            + between(s, 'static void gpu_slot_done(', 'double gpb_gpu_ms(') + between(s, 'typedef struct { VkCommandBuffer cb; uint32_t q; uint64_t gate; } part_arg;',
                                                                                         'uint64_t vka_retire_fence(void)') + MAIN)


def rule(chunk, cp, passes, parts=32):
    """where a submission was cut when every part had the same length: at the first draw, once the part has `chunk` draws, that opens a pass, or `cp` draws inside one"""
    cuts, start, d = [], 0, 0
    for n, huge in passes:
        for j in range(n):
            if len(cuts) < parts and ((chunk > 0 and d - start >= chunk and j == 0) or (cp > 0 and d - start >= cp and j > 0 and not huge)):
                cuts.append(d)
                start = d
            d += 1
    return cuts


class SubmissionParts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cc = shutil.which('cc')
        if not cc:
            raise unittest.SkipTest('needs a C compiler')
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        src, cls.exe = Path(cls.tmp.name) / 't.c', Path(cls.tmp.name) / 't'
        src.write_text(program(EXEC.read_text(encoding='utf-8')), encoding='utf-8')
        r = subprocess.run([cc, *CFLAGS, str(src), '-o', str(cls.exe)], capture_output=True, text=True)
        if r.returncode:
            raise AssertionError(r.stderr[:4000])

    def cut(self, passes, chunk=150, cp=150):
        """(render passes, the draws each cut came before, the draws of each part) of a submission of these (draws, flags) passes"""
        r = subprocess.run([str(self.exe)], input=f'{chunk} {cp}\n' + ''.join(f'{n} {f}\n' for n, f in passes), capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        npass, *cuts = map(int, r.stdout.split())
        ends = [0, *cuts, sum(n for n, _ in passes)]
        return npass, cuts, [b - a for a, b in zip(ends, ends[1:])]

    def test_no_long_last_part(self):
        for draws, nparts in ((5100, 33), (6900, 39), (9900, 49), (19000, 80)):   # issue #3294: Animal Crossing: New Horizons with 6,800 draws a frame
            for passes in ([(draws, 0)], [(100, 0)] * (draws // 100)):
                _, _, parts = self.cut(passes)
                self.assertEqual(parts[:32], [150] * 32, draws)
                self.assertLessEqual(max(parts), 300, (draws, parts))
                self.assertEqual(len(parts), nparts, (draws, parts))
        _, _, parts = self.cut([(100, 0)] * 69, cp=0)   # cut between passes only: the first pass that begins at or after 150 draws, then 300
        self.assertEqual(parts, [200] * 32 + [300, 200])

    def test_a_frame_of_32_parts_is_cut_as_before(self):
        rnd = random.Random(3294)
        for chunk, cp in ((150, 150), (250, 250), (600, 600), (150, 0), (0, 150), (600, 150), (0, 0)):
            for _ in range(12):
                limit, passes, d = 32 * (min(x for x in (chunk, cp) if x) if chunk or cp else 150), [], 0
                while d < limit:
                    n = min(rnd.choice((1, 7, 40, 180, 900, 2500)) + rnd.randrange(60), limit - d)
                    passes.append((n, HUGE if rnd.random() < .1 else 0))
                    d += n
                was = rule(chunk, cp, passes)
                self.assertLess(len(was), 32)
                self.assertEqual(self.cut(passes, chunk, cp)[1], was, (chunk, cp, passes))

    def test_the_first_32_parts_of_a_longer_frame(self):
        for chunk, cp in ((150, 150), (250, 250), (150, 0)):
            passes = [(90, 0), (700, 0), (333, 0)] * 12
            self.assertEqual(self.cut(passes, chunk, cp)[1][:32], rule(chunk, cp, passes)[:32], (chunk, cp))

    def test_past_the_last_part(self):
        # A view of 24,800 draws (Donkey Kong Bananza's map): the parts reach 19,200 draws, as 32 parts of 600 did, and the draws after stay in one pass
        npass, cuts, parts = self.cut([(24800, 0)])
        self.assertEqual((cuts[-1], parts[-1]), (19200, 5600))
        self.assertEqual(npass, len(parts))

    def test_off(self):
        self.assertEqual(self.cut([(6900, 0), (300, 0)], 0, 0), (2, [], [7200]))


if __name__ == '__main__':
    unittest.main()
