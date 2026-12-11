"""The aligned storage texel buffer shadows (DM_VK_TBUF_STORAGE_SHADOW, dm/gfx/vk_android/vka_draw.c) are made by ibs_prep before rp_begin, and vka_rp_end flushes them.
So a pass that rp_begin would end for this draw must be ended before ibs_prep: draw_body asks the same rp_open_keeps that rp_begin asks (targets, render-area fit and the
colour store-op boundary). If the two tests drifted, rp_begin could end the pass after the shadows were made, and the draw's stores into them would not be copied back."""
import re
from pathlib import Path
import unittest

SRC = (Path(__file__).resolve().parents[3] / 'dm/gfx/vk_android/vka_draw.c').read_text(encoding='utf-8')


def body(name):
    m = re.search(r'^static int ' + name + r'\([^)]*\) \{.*?^\}', SRC, re.S | re.M)
    assert m, name
    return m.group(0)


class ShadowPass(unittest.TestCase):
    def test_rp_begin_keeps_the_pass_only_through_rp_open_keeps(self):
        b = body('rp_begin')
        self.assertIn('rp_open_keeps(rt, has_rt, sc, has_sc, d, sh, same_targets)', b)
        self.assertNotIn('rp_keeps_color_store(', b)   # the store-op test lives in rp_open_keeps only

    def test_rp_open_keeps_has_the_store_op_boundary(self):
        b = body('rp_open_keeps')
        for part in ('rp_area_fits(', 'walk_has_rw_img()', 'R.c_dc', 'rp_keeps_color_store('):
            self.assertIn(part, b)

    def test_draw_body_ends_the_pass_before_the_shadows_with_the_same_test(self):
        pre = SRC.index('!rp_open_keeps(rt, has_rt, sc, has_sc, d, sh, same_targets)) { vka_rp_end(); same_targets = 0; }')
        prep = SRC.index('if (ibs_prep(sh)) same_targets = 0;')
        self.assertLess(pre, prep)
        self.assertLess(prep, SRC.index('if (!rp_begin(rt, has_rt, sc, has_sc, d, sh, same_targets))', prep))


if __name__ == '__main__':
    unittest.main()
