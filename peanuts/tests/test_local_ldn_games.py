"""Peanuts Local: which games get "Play together" (dev.peanuts.local.LdnGames): main imports nn::ldn, read from the pack's main.patched.bin, less the
games that import it without local play; Mario Kart 8 Deluxe marked tested. LdnGamesJvmTest builds small module images and reads them; this runner reads
the same files with the repository's own reader (dm/tools/nso_syms.py dynsyms) and checks both agree. The JVM part is skipped without a JDK."""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
APP = REPO / 'android/app/src'
CODE = APP / 'main/java/dev/peanuts/local/LdnGames.java'
TEST = APP / 'jvmtest/java/dev/peanuts/local/LdnGamesJvmTest.java'
sys.path.insert(0, str(REPO / 'dm/tools'))
import nso_syms  # noqa: E402


class Tables(unittest.TestCase):
    def test_listed_games_have_profiles(self):
        src = CODE.read_text(encoding='utf-8')
        for tid in re.findall(r'"([0-9A-F]{16})", "', src):
            self.assertTrue((REPO / 'dm/games' / tid / 'game.tsv').is_file(), tid)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_ldn_games(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            out = d / 'img'
            out.mkdir()
            subprocess.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', str(d), str(CODE), str(TEST)], check=True, capture_output=True, text=True)
            r = subprocess.run(['java', '-cp', str(d), 'dev.peanuts.local.LdnGamesJvmTest', str(out)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            lines = r.stdout.split('\n')
            self.assertEqual(lines[-2] if lines[-1] == '' else lines[-1], 'ok')
            seen = 0
            for l in lines:
                if not l.startswith('img'):
                    continue
                name, java = l.split()
                syms = nso_syms.dynsyms((out / name).read_bytes())
                ldn = any(s.startswith('_ZN2nn3ldn') and not defined for s, defined, _ in syms)
                self.assertEqual(ldn, java == 'true', name)
                seen += 1
            self.assertEqual(seen, 4)


if __name__ == '__main__':
    unittest.main()
