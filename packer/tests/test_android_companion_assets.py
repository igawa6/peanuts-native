"""Companion art / user assets import (CompanionAssets.java) on the JVM: verifies path contract,
prefix normalization (preserving art/ while stripping <TITLEID>/ and dualscreen/user/<TITLEID>/),
OS junk & symlink filtering, 32 MiB per-file limit, unsafe path refusal, atomic replacement, and clear."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / 'app/src/main/java/dev/peanuts/companion/CompanionAssets.java'
TEST = REPO / 'app/src/jvmtest/java/dev/peanuts/companion/CompanionAssetsJvmTest.java'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class CompanionAssetsJvm(unittest.TestCase):
    def test_companion_assets(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            r = subprocess.run(
                ['javac', '-Xlint:all,-try', '-Werror', '-d', str(d / 'classes'), str(SRC), str(TEST)],
                capture_output=True, text=True,
            )
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            (d / 'run').mkdir()
            r = subprocess.run(
                ['java', '-cp', str(d / 'classes'), 'dev.peanuts.companion.CompanionAssetsJvmTest', str(d / 'run')],
                capture_output=True, text=True,
            )
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(r.stdout.startswith('ok '), r.stdout)


if __name__ == '__main__':
    unittest.main()
