"""ArbitrateLock's short spin as a profile fact: game.tsv lock_spin <µs> (build.gradle lockSpinOf, Profile.lockSpin, column 57) makes the launcher pass PN_LOCK_SPIN=<µs>,
which hle_thread.c peanuts_lock_spin_ns reads (off by default, at most 200). A user's PN_LOCK_SPIN line (env.txt, the game's Extra environment) comes after the launcher's
settings and wins. Every profile with the key gives 1 to 200; a profile without it passes nothing, so nothing changes for it."""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
THREAD = REPO / 'engine/host/hle_thread.c'
ACTIVITY = REPO / 'app/src/main/java/dev/peanuts/app/GameActivity.java'
PROFILE = REPO / 'app/src/main/java/dev/peanuts/app/Profile.java'
GRADLE = REPO / 'app/build.gradle'


def lock_spin_rows():
    out = {}
    for t in sorted((REPO / 'games').glob('*/game.tsv')):
        rows = [l.split('\t') for l in t.read_text(encoding='utf-8').splitlines() if l.split('\t')[0] == 'lock_spin']
        if rows: out[t.parent.name] = rows
    return out


class LockSpinEnv(unittest.TestCase):
    def test_host_reads_the_switch(self):
        src = THREAD.read_text(encoding='utf-8')
        fn = src[src.index('uint64_t peanuts_lock_spin_ns(void) {'):]
        fn = fn[:fn.index('\n}\n')]
        self.assertIn('getenv("PN_LOCK_SPIN")', fn)
        self.assertIn('v > 200 ? 200 : v', fn, 'the host clamps to 200 µs, as the key does')

    def test_launcher_passes_it_from_the_profile(self):
        act = ACTIVITY.read_text(encoding='utf-8')
        self.assertIn('if (prof != null && prof.lockSpin > 0) env.add("PN_LOCK_SPIN=" + prof.lockSpin);', act)
        self.assertIn('c.length > 57 && !c[57].isEmpty()', PROFILE.read_text(encoding='utf-8'))
        self.assertIn("onlinePlayOf(g), lockSpinOf(g)", GRADLE.read_text(encoding='utf-8'), 'lock_spin is column 57, after online_play')

    def test_a_kit_game_gets_it_too(self):
        store = (REPO / 'app/src/main/java/dev/peanuts/build/PnkStore.java').read_text(encoding='utf-8')
        fn = store[store.index('private static void applyKitToRow('):]
        fn = fn[:fn.index('// Strictly gate')]   # a setting any kit may bring, as online_play: no code, at most 200 µs
        self.assertIn('firstColVal(rows, "lock_spin")', fn)
        self.assertIn('lockSpin.matches("[1-9][0-9]{0,2}") && Integer.parseInt(lockSpin) <= 200) row[57] = lockSpin;', fn)

    def test_every_profile_with_the_key(self):
        rows = lock_spin_rows()
        for gid, rs in rows.items():
            self.assertEqual(len(rs), 1, f'{gid}: one lock_spin row')
            self.assertTrue(len(rs[0]) == 2 and re.fullmatch(r'[1-9][0-9]{0,2}', rs[0][1]) and int(rs[0][1]) <= 200, f'{gid}: lock_spin takes microseconds, 1 to 200: {rs[0]}')

    def test_game_py_refuses_a_bad_value(self):
        src = (REPO / 'games/0100D560102C8000/game.tsv').read_text(encoding='utf-8')   # any profile: the key row is added to it
        for bad in ('0', '201', '050', 'x'):
            with tempfile.TemporaryDirectory() as d:
                g = Path(d) / '0100D560102C8000'; g.mkdir()
                (g / 'game.tsv').write_text(re.sub(r'(?m)^lock_spin\t.*\n', '', src) + f'lock_spin\t{bad}\n', encoding='utf-8')
                r = subprocess.run([sys.executable, str(REPO / 'games/game.py'), 'header', '0100D560102C8000', str(Path(d) / 'x.h')],
                                   capture_output=True, text=True, env={'DM_GAMES_DIR': d, 'DM_GAMES_FIRST': '1', 'PATH': '/usr/bin:/bin'})
                self.assertIn('lock_spin takes microseconds, 1 to 200', r.stdout + r.stderr, bad)


if __name__ == '__main__':
    unittest.main()
