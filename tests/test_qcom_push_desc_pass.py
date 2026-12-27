"""Graphics push descriptors are forgotten at render-pass begin on Qualcomm drivers before 512.800 (vka_draw.c pd_gfx_forget).

On Qualcomm 512.676.53 (Adreno 740), carrying g_pd[0] across vkCmdBeginRendering with DM_VK_DYN_FILTER=0 and DM_VK_PUSH_DELTA=1
drops un-pushed descriptors across attachment-less UI passes (FINAL FANTASY TACTICS's frosted HUD backdrop flashed in for
1 or 2 frames every 72 frames). Resetting g_pd[0].n on V.qcom_old at pass begin keeps Turnip and newer drivers untouched and
keeps partial pushes inside each pass.
"""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
DRAW = ROOT / 'engine/gfx/vk_android/vka_draw.c'


class QcomPushDescPass(unittest.TestCase):
    def test_forget_called_at_pass_begin_for_qcom_old_only(self):
        src = DRAW.read_text(encoding='utf-8')
        self.assertRegex(
            src,
            r'static\s+void\s+pd_gfx_forget\(void\)\s*\{\s*g_pd\[0\]\.n\s*=\s*0;\s*\}',
            'pd_gfx_forget must clear g_pd[0].n only',
        )
        m = re.search(
            r'R\.on\s*=\s*1;\s*vka_n_rp\+\+;\s*if\s*\(g_dyn_filter\s*==\s*2\)\s*vka_dyn_invalidate\(\);[^}]*\}',
            src,
            re.DOTALL,
        )
        self.assertIsNotNone(m, 'vka_rp_begin pass-start invalidation block not found')
        block = m.group(0)
        self.assertIn('ds_forget();', block)
        self.assertIn('if (V.qcom_old) pd_gfx_forget();', block)
        self.assertNotRegex(block, r'(?<!qcom_old\)\s)pd_gfx_forget\(\);')


if __name__ == '__main__':
    unittest.main()
