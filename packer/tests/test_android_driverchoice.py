"""The launcher's GPU driver pick for a collection program (DriverChoice.java with app/src/jvmtest's DriverChoiceJvmTest): a program's title ID is its
application's with the program index in the low byte, and a program with no pick of its own uses the application's, so a collection's Turnip choice reaches
Super Mario Sunshine and Galaxy. A program's own pick still wins. Skipped without a JDK."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / 'app/src/main/java/dev/peanuts/app'
UI = REPO / 'app/src/main/java/dev/peanuts/ui'
TEST = REPO / 'app/src/jvmtest/java/dev/peanuts/app/DriverChoiceJvmTest.java'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class DriverChoiceJvm(unittest.TestCase):
    def test_choice(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            r = subprocess.run(['javac', '-Xlint:all', '-Werror', '-d', str(d / 'classes'), str(SRC / 'DriverChoice.java'), str(TEST)],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = subprocess.run(['java', '-cp', str(d / 'classes'), 'dev.peanuts.app.DriverChoiceJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(r.stdout.startswith('ok'), r.stdout)

    def test_the_launch_and_screens_use_it(self):
        """The launch (selected), the program's driver page (the inherited default) and the readiness warning (an inherited pick) all read the application's choice"""
        driver = (SRC / 'GpuDriver.java').read_text(encoding='utf-8')
        self.assertIn('DriverChoice.choiceId(titleId, t -> choice(c, t))', driver)
        self.assertIn('static String applicationChoice(Context c, String titleId)', driver)
        port = (UI / 'DriverPort.java').read_text(encoding='utf-8')
        self.assertIn('"applicationChoice", Context.class, String.class', port)
        page = (UI / 'DriverActivity.java').read_text(encoding='utf-8')
        self.assertIn('DriverPort.applicationChoice(this, gameTitleId)', page)
        self.assertIn('from the collection', page)
        self.assertIn("Follow the collection's pick for this game.", page)
        ready = (SRC / 'ReadinessActivity.java').read_text(encoding='utf-8')
        self.assertIn('GpuDriver.applicationChoice(c, p.titleId)', ready)
        self.assertIn("Its collection's GPU driver", ready)


if __name__ == '__main__':
    unittest.main()