"""Settings › Library › Save folder (DefaultSaves, AppStorage): the review of #1770. A game whose new place holds a save already has the two compared
(SaveCompare, on the JVM: SaveCompareJvmTest with SaveStore): the same one is just said, a newer one there plays, an older one there is asked about (Turn off brings
back the app's save from before the folder was set). A save folder that is set but out of reach (no All files access, the folder gone) stops a game's start
instead of playing the app's older save. Copies are checked by SHA-256, keep each file's time, and a game's name is read only when its folder must be named.
The JVM half is skipped without a JDK."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/SaveCompareJvmTest.java'


def read(name):
    return (SRC / name).read_text(encoding='utf-8')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class SaveCompareJvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory() as d:
            srcs = [SRC / 'SaveStore.java', SRC / 'SaveCompare.java', TEST]
            r = subprocess.run(['javac', '-Xlint:all,-try', '-Werror', '-encoding', 'UTF-8', '-d', d, *map(str, srcs)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = subprocess.run(['java', '-cp', d, 'dev.nxnative.android.SaveCompareJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-3000:])
            self.assertIn('PASS', r.stdout)


class TurnOffAsksAboutAnOlderSave(unittest.TestCase):
    def setUp(self):
        self.s = read('DefaultSaves.java')

    def test_a_save_there_is_compared(self):
        copy = self.s[self.s.index('private static Result copyAll'):self.s.index('private static void compare(')]
        self.assertIn('compare(e, src, dst, r);', copy)
        self.assertNotIn('r.kept.add(label(e)); continue;', copy, 'a save there is no longer kept without a look')

    def test_older_is_asked_and_restored_with_a_backup(self):
        self.assertIn('if (ok && !r.older.isEmpty()) newer(a, to, r.older, after)', self.s)
        newer = self.s[self.s.index('private static void restoreNewer'):self.s.index('private static File backupsFor')]
        self.assertIn('SaveStore.restore(p[0], p[1], bk, st)', newer, 'SaveStore.restore: the older save backed up first, the copy checked, then swapped')
        self.assertIn('SaveStore.lock(o.base)', newer, "another user's save under the game's lock too")
        self.assertIn('"Keep the older ones"', self.s)

    def test_summary_says_which_is_newer(self):
        self.assertIn('NEWER save in the new place', self.s)
        self.assertIn('Already there, the same save', self.s)


class UnreachableFolderStopsTheStart(unittest.TestCase):
    def test_problem(self):
        a = read('AppStorage.java')
        p = a[a.index('static String saveFolderProblem'):a.index('static File defaultSaveDir')]
        self.assertIn('isExternalStorageManager()', p)
        self.assertIn('!r.isDirectory()', p)

    def test_game_start_refuses(self):
        g = read('GameActivity.java')
        d = g[g.index('private File saveDir('):g.index('holdLock(dir);')]
        self.assertRegex(d, r'chosen == null\) \{ String why = AppStorage\.saveFolderProblem\(this\); if \(why != null\) throw new IOException\(why\); \}')

    def test_picker_hides_the_old_copies(self):
        self.assertIn('AppStorage.saveFolderProblem(c) != null', read('SavesProvider.java'))


class Copies(unittest.TestCase):
    def test_sha256_and_time(self):
        s = read('DefaultSaves.java')
        part = s[s.index('private static void copyPart'):s.index('private static void copyTree')]
        self.assertIn('SaveStore.scan(from).diff(SaveStore.scan(stage))', part)
        self.assertIn('to.setLastModified(from.lastModified())', s)

    def test_name_read_only_for_a_new_folder(self):
        a = read('AppStorage.java')
        self.assertIn('DefaultSaves.folderIn(new File(root), id, () -> name != null && !name.isEmpty() ? name : nameOf(c, id))', a)
        self.assertIn('java.util.function.Supplier<String> name', read('DefaultSaves.java'))
        self.assertEqual(read('Folders.java').count('AppStorage.save(a, g.titleId, g.name)'), 2)


class ProviderCommitFailure(unittest.TestCase):
    def test_player_is_told(self):
        s = read('SavesProvider.java')
        fail = s[s.index('w.commit();'):s.index('notifyChange')]
        self.assertIn('Toast.makeText', fail)


if __name__ == '__main__':
    unittest.main()
