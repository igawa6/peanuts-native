"""Unambiguous pairing of a gamepad proxy and a separate motion-only InputDevice (no Android dependency)."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
REPO = Path(__file__).resolve().parents[2]
SRC = REPO / 'app/src/main/java/dev/peanuts/app/PadMotionDevices.java'
TEST = REPO / 'app/src/jvmtest/java/dev/peanuts/app/PadMotionDevicesJvmTest.java'

@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class PadMotionDevicesJvm(unittest.TestCase):
    def test_pairing(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', directory, str(SRC), str(SRC.with_name('PadMotionAxes.java')), str(TEST)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            result = subprocess.run(['java', '-cp', directory, 'dev.peanuts.app.PadMotionDevicesJvmTest'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), 'ok')

if __name__ == '__main__':
    unittest.main()
