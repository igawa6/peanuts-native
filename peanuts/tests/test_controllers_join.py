"""The Players window (a game's controller applet, dev.peanuts.controllers.JoinScreen through dev.nxnative.android.CtrlScreen): its state and words
(JoinState), the controller kinds and their pictures (PadKind, res drawable pad_*), the UI text rules, and that nothing in it takes the keys' focus (the
host takes every controller key while it shows). The JVM part is skipped without a JDK."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
APP = REPO / 'android/app/src'
CTL = APP / 'main/java/dev/peanuts/controllers'
STATE, KIND, SCREEN = CTL / 'JoinState.java', CTL / 'PadKind.java', CTL / 'JoinScreen.java'
CTRL = APP / 'main/java/dev/nxnative/android/CtrlScreen.java'
TEST = APP / 'jvmtest/java/dev/peanuts/controllers/ControllersJvmTest.java'
DRAW = APP / 'peanuts/res/drawable'


class Source(unittest.TestCase):
    def test_every_kind_has_a_picture(self):
        arts = re.findall(r'[A-Z_0-9]+\("([a-z_0-9]+)"\)', KIND.read_text(encoding='utf-8'))
        self.assertGreaterEqual(len(arts), 13)
        for a in arts + ['key_l', 'key_r']:
            f = DRAW / f'pad_{a}.xml'
            self.assertTrue(f.exists(), f.name)
            self.assertNotIn(b'\r', f.read_bytes(), f'{f.name}: LF only')
            self.assertIn('android:viewportWidth="64"', f.read_text(encoding='utf-8'), f.name)

    def test_nothing_takes_the_focus(self):
        src = SCREEN.read_text(encoding='utf-8')
        self.assertIn('b.setFocusable(false);', src, 'the pill buttons are for touch')
        self.assertIn('card.setFocusable(false);', src)
        self.assertNotIn('requestFocus', src)
        self.assertIn('setClickable(true);   // touches stop here', src)

    def test_ctrl_screen_feeds_it(self):
        src = CTRL.read_text(encoding='utf-8')
        self.assertIn('new dev.peanuts.controllers.JoinScreen(', src)
        self.assertIn('Native.ctrlButton(0)', src)
        self.assertIn('Native.ctrlButton(1)', src)
        self.assertIn('Native.ctrlButton(2)', src)
        self.assertIn('UI.postDelayed(this, 100)', src)
        self.assertIn('indexOfChild(a.panelView())', src, 'under the in-game panel, so Stop stays reachable')

    def test_texts(self):
        for f in (STATE, SCREEN):
            for s in re.findall(r'"((?:[^"\\]|\\.)*)"', f.read_text(encoding='utf-8')):
                for bad in ('\u2014', '\u2013', '\u00b7', ' \u2022 ', '...', '\u2026', '!'):
                    self.assertNotIn(bad, s, f'{f.name}: "{s}" (UI-RULES.md)')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_state_and_kinds(self):
        with tempfile.TemporaryDirectory() as d:
            c = subprocess.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, str(STATE), str(KIND), str(TEST)], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = subprocess.run(['java', '-cp', d, 'dev.peanuts.controllers.ControllersJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
