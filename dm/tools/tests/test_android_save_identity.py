"""The launcher's one save identity (Pack.saveId, Folders.saveId): a collection member imported as its own library tile, like a program pack, saves as its application
does (pack.tsv's application row), so the start's DM_SAVE, Folders (the save folder, its picked folder, the Saves page) and the control interface's status name one folder.
The JVM part compiles Pack with a stub BuildConfig and runs PackSaveIdJvmTest over synthetic pack folders: an ordinary pack keeps the title's ID, a member's and a
program pack's application row is used, and a pack whose row is missing, empty, unreadable or not 16 hex digits keeps the title's ID. The source part pins that every
caller asks the one resolver instead of the tile's ID. Skipped without a JDK."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
APP = REPO / 'android/app/src'
SRC = APP / 'main/java/dev/nxnative/android'
STUB = ('package dev.nxnative.android;\npublic final class BuildConfig {\n    public static final String NX_PROFILES = "";\n'
        '    public static final String NX_DMSH_VK_CHAIN = "c0ffee000001", NX_DMSH_VK_ABI = "abc123abc123", NX_DMSH_VK_ABI_COMPAT = "";\n}\n')
TEST = APP / 'jvmtest/java/dev/nxnative/android/PackSaveIdJvmTest.java'


def read(name):
    return (SRC / name).read_text(encoding='utf-8')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Resolution(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='save_id_jvm_'))
        (cls.tmp / 'BuildConfig.java').write_text(STUB)
        srcs = [SRC / f'{n}.java' for n in ('Pack', 'DumpLayout', 'BuildCheck', 'RomfsCheck', 'Nup', 'Nsp', 'Zstd', 'Profile', 'ShaderLibs')]
        r = subprocess.run(['javac', '-Xlint:all,-try', '-Werror', '-d', str(cls.tmp / 'classes'), *map(str, srcs),
                            str(TEST), str(cls.tmp / 'BuildConfig.java')], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_identity(self):
        work = self.tmp / 'packs'
        work.mkdir()
        r = subprocess.run(['java', '-cp', str(self.tmp / 'classes'), 'dev.nxnative.android.PackSaveIdJvmTest', str(work)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout.strip(), 'ok')


class SharedPath(unittest.TestCase):
    """The callers name the resolved ID, not the tile's: the start, Folders and the Saves page, the control interface's status."""

    def test_callers(self):
        folders, game, saveui, port, status = read('Folders.java'), read('GameActivity.java'), read('SaveUi.java'), read('GamePagePort.java'), \
            (APP / 'main/java/dev/peanuts/ctl/Status.java').read_text(encoding='utf-8')
        self.assertIn('static String saveId(String titleId, String packDir) { return packDir == null || packDir.isEmpty() ? titleId : Pack.saveId(new File(packDir), titleId); }', folders)
        self.assertIn('Prefs.folder(a, "save_" + saveId(g))', folders)   # no key by the tile's ID for the save the game uses
        self.assertIn('String saveKey = "save_" + saveId(g);', folders)
        self.assertIn('String saveId = pack.saveId(id);', game)
        self.assertNotIn('pack.application.isEmpty()', game)
        self.assertIn('Prefs.backupsDir(new File(g.gameDir), Folders.saveId(g))', saveui)
        self.assertIn('Folders.saveId(g)', saveui)
        self.assertIn('Folders.saveId(titleId, packDir)', port)
        self.assertIn('saveFolder(c, r.titleId, r.game, r.pack)', status)


if __name__ == '__main__':
    unittest.main()
