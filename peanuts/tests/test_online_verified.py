#!/usr/bin/env python3
"""The game builds online play is verified on are one list in two places: the host's g_verified (dm/peanuts/net/pn_net.c), which keeps every other build
offline, and the launcher's OnlineStatus.VERIFIED (android/app/src/main/java/dev/peanuts/online/OnlineStatus.java), from which Nextendo.status decides
whether a start may go online and which version a game needs. A build in one and not the other would get the account without online play, or the other way
round. The launcher's entries also name the title and its version, which must be the build's own row in that title's profile. The status rules run on the JVM
(OnlineStatusJvmTest); skipped without a JDK."""
import os, re, shutil, subprocess, tempfile, unittest
from pathlib import Path

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
STATUS = 'android/app/src/main/java/dev/peanuts/online/OnlineStatus.java'


def host():
    s = Path(ROOT, 'dm/peanuts/net/pn_net.c').read_text(encoding='utf-8')
    body = s[s.index('g_verified[] = {'):]
    return re.findall(r'\{\s*"([0-9a-f]{32})"\s*,\s*"([^"]+)"\s*\}', body[:body.index('};')])


def launcher():
    s = Path(ROOT, STATUS).read_text(encoding='utf-8')
    body = s[s.index('VERIFIED = {'):]
    return re.findall(r'\{\s*"([0-9A-F]{16})"\s*,\s*"([0-9.]+)"\s*,\s*"([0-9a-f]{32})"\s*,\s*"([^"]+)"\s*\}', body[:body.index('};')])


class Verified(unittest.TestCase):
    def test_host_and_launcher_agree(self):
        h, l = host(), launcher()
        self.assertTrue(h, 'no verified build in pn_net.c')
        self.assertEqual([m for m, _ in h], [m for _, _, m, _ in l])
        for (_, what), (_, ver, _, name) in zip(h, l):
            self.assertEqual(what, f'{name} {ver}')

    def test_each_is_its_titles_build_and_version(self):
        for tid, ver, main, name in launcher():
            t = os.path.join(ROOT, 'dm/games', tid, 'game.tsv')
            self.assertTrue(os.path.isfile(t), f'{name}: no profile {tid}')
            rows = re.findall(r'^build\t\S+\t(\S+)\t.*\bmain=([0-9a-f]{32})', Path(t).read_text(encoding='utf-8'), re.M)
            self.assertIn((ver, main), rows, f'{name}: {ver} with main {main} is no build row of {tid}')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class StatusJvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory() as d:
            src = [os.path.join(ROOT, STATUS), os.path.join(ROOT, 'android/app/src/jvmtest/java/dev/peanuts/online/OnlineStatusJvmTest.java')]
            c = subprocess.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, *src], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = subprocess.run(['java', '-cp', d, 'dev.peanuts.online.OnlineStatusJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
            self.assertEqual(r.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
