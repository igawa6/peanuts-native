"""Transform-feedback captures copied into guest RAM as pending GPU writes for buffer textures:
the Android replay copies captured vertices from its staging buffer into the guest's placed
buffers in vka_tf_flush (engine/gfx/vk_android/vka_tf.c). Registering each copied destination
run with vka_tex_gw_tbuf() ensures any read-only buffer texture over that memory refreshes its
GPU row image before the next draw instead of sampling stale CPU bytes (Hellblade: Senua's
Sacrifice gameplay lighting washout and flicker when UE4 reads transform-feedback buffers as
buffer textures).

Checked here: the production vka_tf_flush() function extracted from engine/gfx/vk_android/vka_tf.c
and compiled against mock Vulkan calls for empty flushes, split virtual-pool runs, dropped
unmapped tails, and deferred pass-end barriers."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TF_C = ROOT / 'engine/gfx/vk_android/vka_tf.c'

HARNESS = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>

typedef uint64_t VkBuffer, VkDeviceSize, VkCommandBuffer;
typedef struct { uint64_t src, dst, size; } VkBufferCopy;

static struct { int ch; VkDeviceSize off, len; uint64_t dst; } g_pend[4];
static struct { VkBuffer buf; uint64_t used; } g_ch[1];
static int g_npend, g_ncopied, g_tf_defer_bar, g_tf_bar_owed, g_nch = 1;
static int barriers, copies, marks;

#define vka_barrier_stages(...) (++barriers)
#define tf_copy_barrier(cb) (++barriers)
#define VRED_ONCE(...) ((void)0)

static uint64_t vka_gpu_addr_run(uint64_t a, uint64_t n, VkBuffer *b, VkDeviceSize *o) {
    if (a >= 0x5000) return 0;
    *b = 42;
    *o = a - 0x1000;
    return n < 4096 ? n : 4096;
}

static VkBufferCopy last_copy;
static void capture_copy(VkCommandBuffer cb, VkBuffer src, VkBuffer dst, int count, VkBufferCopy *c) {
    (void)cb; (void)src;
    assert(copies == marks && dst == 42 && count == 1);
    last_copy = *c;
    copies++;
}
static struct {
    void (*vkCmdCopyBuffer)(VkCommandBuffer, VkBuffer, VkBuffer, int, VkBufferCopy *);
} vk = {capture_copy};

static void vka_tex_gw_tbuf(uint64_t dst, uint64_t n) {
    assert(copies == marks + 1 && last_copy.dst + 0x1000 == dst && last_copy.size == n);
    marks++;
}

%(FLUSH)s

int main(void) {
    /* Empty flush: no barriers, copies, or texel-buffer write registrations. */
    vka_tf_flush(1);
    assert(!barriers && !copies && !marks);

    /* Two pending ranges: first splits across two 4 KiB runs (4096 + 32);
       second copies 4096 bytes at 0x4000 and drops the unmapped tail at 0x5000. */
    g_npend = 2;
    g_ch[0].used = 99;
    g_pend[0] = (typeof(g_pend[0])){0, 64, 4128, 0x1000};
    g_pend[1] = (typeof(g_pend[0])){0, 8192, 8192, 0x4000};
    vka_tf_flush(1);
    assert(copies == 3 && marks == 3 && barriers == 2 && !g_npend && !g_ch[0].used && g_ncopied == 2);

    /* Deferred barrier: still registers every copied run and records g_tf_bar_owed. */
    g_tf_defer_bar = 1;
    g_tf_bar_owed = 0;
    g_npend = 1;
    g_pend[0] = (typeof(g_pend[0])){0, 64, 4128, 0x1000};
    vka_tf_flush(1);
    assert(copies == 5 && marks == 5 && barriers == 3 && g_tf_bar_owed == 1 && !g_npend);
    return 0;
}
'''


@unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
class TransformFeedbackGpuWrites(unittest.TestCase):
    def test_vka_tf_flush_marks_copied_runs(self):
        src = TF_C.read_text()
        m = re.search(r'^void vka_tf_flush\(VkCommandBuffer cb\) \{.*?^\}', src, re.M | re.S)
        self.assertIsNotNone(m, 'vka_tf_flush not found in engine/gfx/vk_android/vka_tf.c')
        with tempfile.TemporaryDirectory() as d:
            c = Path(d, 'test_tf_gw.c')
            exe = Path(d, 'test_tf_gw')
            c.write_text(HARNESS % {'FLUSH': m.group(0)})
            subprocess.run(
                ['cc', '-std=gnu11', '-Wall', '-Werror', '-o', str(exe), str(c)],
                check=True,
            )
            subprocess.run([str(exe)], check=True)


if __name__ == '__main__':
    unittest.main()
