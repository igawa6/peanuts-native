"""engine/peanuts/net/pn_ocw.c on the PC: Open Course World's config is taken only when it is whole, main is changed only where it holds what 3.0.3 has, and the
player's token goes into the game's own handshake. Builds engine/peanuts/net/tests/pn_ocw_test.c and runs it. Skipped without a C compiler."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

NET = Path(__file__).resolve().parents[1] / 'engine/peanuts/net'
CC = shutil.which(os.environ.get('CC', 'cc'))


@unittest.skipUnless(CC, 'no C compiler')
class Ocw(unittest.TestCase):
    def test_config_image_and_handshake(self):
        with tempfile.TemporaryDirectory() as d:
            exe = Path(d) / 'pn_ocw_test'
            r = subprocess.run([CC, '-O1', '-Wall', '-Wextra', '-Werror', '-DPN_OCW_TEST', '-o', str(exe), str(NET / 'tests/pn_ocw_test.c'), str(NET / 'pn_ocw.c')],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
