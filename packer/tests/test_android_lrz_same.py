"""DM_VK_LRZ_SAME=1 (a game option) is DM_VK_LRZ_TOUCH=2 in the game's environment: an option can only say 1, and mode 1 of DM_VK_LRZ_TOUCH touches LRZ on a
depth-buffer switch only. GameActivity.settingsEnv adds it after the option lines, and the game's start takes settingsEnv before the user's lines, so a
DM_VK_LRZ_TOUCH line of theirs wins."""
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ACT = REPO / 'app/src/main/java/dev/peanuts/app/GameActivity.java'
TEX = REPO / 'engine/gfx/vk_android/vka_tex.c'
LINE = 'if (env.contains("DM_VK_LRZ_SAME=1")) env.add("DM_VK_LRZ_TOUCH=2");'


class LrzSame(unittest.TestCase):
    def test_settings_env_adds_it_after_the_option_lines(self):
        s = ACT.read_text(encoding='utf-8')
        body = s[s.index('private String settingsEnv('):]
        self.assertLess(body.index('prof.optionsEnv('), body.index(LINE))
        self.assertLess(body.index(LINE), body.index('fpsModeAtStart = onScreen('), 'the line is inside settingsEnv')

    def test_the_replay_has_a_mode_2(self):
        # the value it passes is one the replay reads: vka_lrz_touch takes the mode, and 2 adds the read on same-depth loaded passes
        s = TEX.read_text(encoding='utf-8')
        self.assertIn('void vka_lrz_touch(', s)
        self.assertRegex(s, r'loads && mode >= 2')


if __name__ == '__main__':
    unittest.main()
