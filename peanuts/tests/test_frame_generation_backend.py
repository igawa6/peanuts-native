"""The frame generator choice (Lossless Scaling or ZeroFG): offered and passed to the host only in a build that has ZeroFG, read by the host once at the start."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[2]


def read(rel):
    return (ROOT / rel).read_text(encoding='utf-8')


class FrameGenerationBackend(unittest.TestCase):
    def test_launcher_passes_it_only_with_zerofg_in_the_build(self):
        lsfg = read('android/app/src/main/java/dev/nxnative/android/Lsfg.java')
        self.assertIn('return BuildConfig.NX_ZEROFG && "zerofg".equals(prefs(c).getString("fg_backend", "lsfg"));', lsfg)
        self.assertIn('if (zerofg(c)) env.add("DM_FG_BACKEND=zerofg");', lsfg)
        self.assertIn('if (BuildConfig.NX_ZEROFG) {', lsfg, 'the selector row')
        self.assertIn("buildConfigField 'boolean', 'NX_ZEROFG'", read('android/app/build.gradle'))

    def test_game_page_offers_it_before_the_game_starts(self):
        page = read('android/app/src/main/java/dev/nxnative/android/GameSettings.java')
        self.assertIn('if (BuildConfig.NX_LSFG && BuildConfig.NX_ZEROFG)', page)
        self.assertIn('"Frame generator", v -> generator(a, g, again)', page)
        self.assertIn('Lsfg.zerofg(a, w == 1);', page)
        self.assertIn('setSingleChoiceItems(Lsfg.GENERATORS,', page, 'one list of names for both choosers')

    def test_names_do_not_say_lsfg_once_there_are_two(self):
        lsfg = read('android/app/src/main/java/dev/nxnative/android/Lsfg.java')
        self.assertIn('on.setText(BuildConfig.NX_ZEROFG ? "Frame generation" : "Frame generation (LSFG)");', lsfg)
        names = re.search(r'GENERATORS = \{([^}]*)\}', lsfg).group(1)
        for name in re.findall(r'"([^"]*)"', names):   # PanelPolish.segmented draws a choice of up to 12 characters a label as the panel's segmented control
            self.assertLessEqual(len(name), 12, name)
        self.assertNotIn('LinearLayout.VERTICAL);   // two long names', lsfg)

    def test_host_reads_it_once_and_only_when_built(self):
        src = read('dm/gfx/vk_android/vka_framegen.c')
        self.assertEqual(src.count('getenv("DM_FG_BACKEND")'), 1)
        self.assertIn('#ifdef NX_ZEROFG\n    if ((e = getenv("DM_FG_BACKEND"))', src, 'the read sits under NX_ZEROFG')
        self.assertIn('NX_ZEROFG_DIR', read('android/host/CMakeLists.txt'))

    def test_switch_is_listed(self):
        rows = [l.split('\t')[0] for l in read('peanuts-docs/reference/env_switches.tsv').split('\n')]
        self.assertIn('DM_FG_BACKEND', rows)


if __name__ == '__main__':
    unittest.main()
