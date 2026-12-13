"""PEANUTS: DM_VK_TU_FLUSHALL=1 (a game option) is TU_DEBUG=flushall in the game's environment: GameActivity.settingsEnv adds it after the option lines, and the readiness
check, which makes the process's first Vulkan device (when Turnip reads TU_DEBUG), takes settingsEnv before the user's lines, so a TU_DEBUG line of theirs wins."""
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ACT = REPO / 'app/src/main/java/dev/peanuts/app/GameActivity.java'
LINE = 'if (env.contains("DM_VK_TU_FLUSHALL=1")) env.add("TU_DEBUG=flushall");'

NO_LRZ_FC = 'if (env.contains("DM_VK_TU_NO_LRZ_FC=1")) env.add(env.contains("DM_VK_TU_FLUSHALL=1") ? "TU_DEBUG=flushall,nolrzfc" : "TU_DEBUG=nolrzfc");'


class TuFlushall(unittest.TestCase):
    def test_settings_env_adds_it_after_the_option_lines(self):
        s = ACT.read_text(encoding='utf-8')
        body = s[s.index('private String settingsEnv('):]
        self.assertLess(body.index('prof.optionsEnv('), body.index(LINE))
        self.assertLess(body.index(LINE), body.index('fpsModeAtStart = onScreen('), 'the line is inside settingsEnv')

    def test_lrz_fast_clear_option_comes_after_and_keeps_flushall(self):
        s = ACT.read_text(encoding='utf-8')
        body = s[s.index('private String settingsEnv('):]
        self.assertLess(body.index(LINE), body.index(NO_LRZ_FC), 'the last TU_DEBUG line wins, so the one that can hold both flags comes second')
        self.assertLess(body.index(NO_LRZ_FC), body.index('fpsModeAtStart = onScreen('), 'the line is inside settingsEnv')

    def test_readiness_check_takes_it_before_the_user_lines(self):
        s = ACT.read_text(encoding='utf-8')
        hold = s[s.index('private boolean readinessHold('):]
        self.assertLess(hold.index('settingsEnv(id, pack, genv);'), hold.index('genv.addAll(quietEnv(new File(files, "env.txt")));'))
        self.assertLess(hold.index('genv.addAll(envLines(Prefs.gameEnv(this, id)));'), hold.index('Readiness.gameEnv(genv, PROTECTED)'))


if __name__ == '__main__':
    unittest.main()
