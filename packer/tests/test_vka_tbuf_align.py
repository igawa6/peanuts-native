"""vka_tbuf_align_rule (engine/gfx/vk_android/vka_tbuf_align.h): the offset a texel buffer view must be a multiple of. Vulkan 1.3 asks for the device's uniform / storage
TexelBufferOffsetAlignmentBytes, or one texel where its SingleTexelAlignment flag is set (one component's size for a three-component format); without those limits, or with
DM_VK_TBUF_ALIGN=0, minTexelBufferOffsetAlignment as before. Turnip reports 64 for the old limit and one texel for the new one: Assassin's Creed II's visibility pass writes a storage
texel buffer of R32 texels 16, 40 or 56 bytes past a 64-byte boundary. Built with the host's C compiler."""
import shutil
import subprocess
import tempfile
from pathlib import Path
import unittest

REPO = Path(__file__).resolve().parents[2]
HDR = REPO / 'engine/gfx/vk_android/vka_tbuf_align.h'
MAIN = r'''
#include "vka_tbuf_align.h"
#include <stdio.h>
#include <stdlib.h>
int main(int c, char **v) {
    if (c == 8) { printf("%u\n", vka_tbuf_align_both((uint32_t)atoi(v[1]), (uint32_t)atoi(v[2]), atoi(v[3]), (uint32_t)atoi(v[4]), atoi(v[5]), (uint32_t)atoi(v[6]), atoi(v[7]))); return 0; }
    printf("%u\n", vka_tbuf_align_rule((uint32_t)atoi(v[1]), (uint32_t)atoi(v[2]), atoi(v[3]), (uint32_t)atoi(v[4]), atoi(v[5])));
    return 0;
}
'''


class TbufAlign(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cc = shutil.which('cc') or shutil.which('clang')
        if not cc: raise unittest.SkipTest('no C compiler')
        cls.tmp = tempfile.TemporaryDirectory(); d = Path(cls.tmp.name)
        (d / 'm.c').write_text(MAIN)
        r = subprocess.run([cc, '-std=c11', '-O1', '-Wall', '-Werror', '-I', str(HDR.parent), str(d / 'm.c'), '-o', str(d / 'align')], capture_output=True, text=True)
        if r.returncode: raise AssertionError(r.stderr)
        cls.exe = d / 'align'

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def rule(self, min_align, bytes_, single, texel, on=1):
        r = subprocess.run([str(self.exe), str(min_align), str(bytes_), str(single), str(texel), str(on)], capture_output=True, text=True, check=True)
        return int(r.stdout)

    def both(self, min_align, ub, us, sb, ss, texel, on=1):
        r = subprocess.run([str(self.exe), str(min_align), str(ub), str(us), str(sb), str(ss), str(texel), str(on)], capture_output=True, text=True, check=True)
        return int(r.stdout)

    # The guest-memory buffers (vka_mem.c seg_buffer) are made with both UNIFORM_TEXEL_BUFFER_BIT and STORAGE_TEXEL_BUFFER_BIT, so a view of one must meet
    # both limits (VUIDs VkBufferViewCreateInfo-buffer-02750 and -02751): the least multiple of the two alignments
    def test_buffer_with_both_usages_meets_both_limits(self):
        self.assertEqual(self.both(64, 16, 1, 64, 0, 4), 64)    # uniform: one R32 texel; storage: 64 bytes
        self.assertEqual(self.both(64, 64, 0, 16, 1, 4), 64)    # the other way round
        self.assertEqual(self.both(256, 16, 0, 32, 0, 4), 32)

    def test_equal_limits_change_nothing(self):   # Turnip and Qualcomm report the same uniform and storage limits
        self.assertEqual(self.both(64, 64, 1, 64, 1, 4), self.rule(64, 64, 1, 4))
        self.assertEqual(self.both(64, 64, 1, 64, 1, 12), self.rule(64, 64, 1, 12))

    def test_both_with_the_switch_off_or_no_limits_keeps_the_old_rule(self):
        self.assertEqual(self.both(64, 16, 1, 64, 0, 4, on=0), 64)
        self.assertEqual(self.both(64, 0, 1, 0, 1, 4), 64)

    def test_single_texel_device_takes_one_texel(self):
        self.assertEqual(self.rule(64, 64, 1, 4), 4)     # R32: the offsets 16, 40 and 56 are multiples of it
        self.assertEqual(self.rule(64, 64, 1, 16), 16)   # RGBA32
        self.assertEqual(self.rule(64, 64, 1, 12), 4)    # RGB32: one component's size
        self.assertEqual(self.rule(64, 64, 1, 6), 2)     # RGB16

    def test_bytes_limit_when_smaller_than_the_texel(self):
        self.assertEqual(self.rule(256, 16, 1, 32), 16)

    def test_no_single_texel_flag_keeps_the_bytes_limit(self):
        self.assertEqual(self.rule(64, 64, 0, 4), 64)
        self.assertEqual(self.rule(256, 16, 0, 4), 16)

    def test_unknown_texel_keeps_the_bytes_limit(self):
        self.assertEqual(self.rule(64, 64, 1, 0), 64)

    def test_no_vulkan13_limits_keeps_the_old_rule(self):
        self.assertEqual(self.rule(64, 0, 1, 4), 64)
        self.assertEqual(self.rule(0, 0, 0, 4), 1)

    def test_switch_off_restores_the_old_rule(self):
        self.assertEqual(self.rule(64, 64, 1, 4, on=0), 64)


if __name__ == '__main__':
    unittest.main()
