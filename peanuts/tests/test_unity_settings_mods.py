"""UnitySettingsMods: parsing unity_settings.txt, the in-place edits and the staged copies (plain Java, javac / java)."""
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
JAVA = REPO / 'android/app/src/main/java/dev/peanuts/mods'
RUNNER = r'''
package dev.peanuts.mods;
import java.io.File;
import java.util.*;
public final class UnityRunner {
    public static void main(String[] a) throws Exception {
        // args: <files dir> <romfs dir> <mod dir>... : stage the mods in this order, print the notes and the staged folder
        List<ModStore.Mod> mods = new ArrayList<>();
        for (int i = 2; i < a.length; i++) {
            ModStore.Mod m = new ModStore.Mod(new File(a[i]));
            m.name = m.dir.getName(); m.enabled = true; mods.add(m);
        }
        List<String> notes = new ArrayList<>();
        File out = UnitySettingsMods.stage(new File(a[0]), "0100000000000000", mods, new File(a[1]), notes);
        for (String n : notes) System.out.println(n);
        System.out.println("root=" + (out == null ? "null" : out.getPath()));
    }
}
'''


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class UnitySettingsModsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        runner = d / 'UnityRunner.java'
        runner.write_text(RUNNER)
        subprocess.run(['javac', '-d', str(d / 'classes'), str(JAVA / 'ModStore.java'), str(JAVA / 'UnitySettingsMods.java'), str(runner)], check=True)
        cls.classes = d / 'classes'

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name)
        (self.d / 'romfs/Data').mkdir(parents=True)
        self.original = struct.pack('<iif', 7, 1, 0.5)
        (self.d / 'romfs/Data/gg').write_bytes(self.original)

    def tearDown(self):
        self.t.cleanup()

    def mod(self, name, text):
        m = self.d / 'mods' / name
        m.mkdir(parents=True)
        (m / 'unity_settings.txt').write_text(text)
        return m

    def stage(self, *mods):
        r = subprocess.run(['java', '-cp', str(self.classes), 'dev.peanuts.mods.UnityRunner', str(self.d / 'files'), str(self.d / 'romfs'), *map(str, mods)],
                           check=True, capture_output=True, text=True)
        lines = r.stdout.strip().split('\n')
        root = lines[-1][len('root='):]
        return (None if root == 'null' else Path(root)), '\n'.join(lines[:-1])

    def test_values_are_written_to_a_copy(self):
        root, notes = self.stage(self.mod('A', 'file Data/gg\nsize 12\nset 4 i32 1 0\nset 0x8 f32 0.5 2.5\n'))
        self.assertEqual((root / 'Data/gg').read_bytes(), struct.pack('<iif', 7, 0, 2.5))
        self.assertEqual((self.d / 'romfs/Data/gg').read_bytes(), self.original)
        self.assertIn('unity settings: A (2)', notes)

    def test_the_earlier_mod_wins_a_shared_offset(self):
        root, _ = self.stage(self.mod('High', 'file Data/gg\nset 4 i32 1 3\n'), self.mod('Low', 'file Data/gg\nset 4 i32 1 2\n'))
        self.assertEqual(struct.unpack_from('<i', (root / 'Data/gg').read_bytes(), 4)[0], 3)

    def test_another_build_is_left_alone(self):
        for text in ('file Data/gg\nsize 99\nset 4 i32 1 0\n', 'file Data/gg\nset 4 i32 5 0\n', 'file Data/gg\nset 100 i32 1 0\n', 'file Data/gg\nset 0x7ffffffffffffffc i32 1 0\n', 'file Data/none\nset 0 i32 7 0\n'):
            with self.subTest(text=text):
                shutil.rmtree(self.d / 'mods', ignore_errors=True)
                root, notes = self.stage(self.mod('A', text))
                self.assertIsNone(root)
                self.assertIn('unity settings:', notes)

    def test_an_offset_past_the_end_leaves_the_other_mods(self):
        # an offset near the largest long must not wrap past the bound and throw, which would drop every settings mod of the start
        root, notes = self.stage(self.mod('Bad', 'file Data/gg\nset 0x7ffffffffffffffc i32 1 0\n'), self.mod('Good', 'file Data/gg\nset 4 i32 1 9\n'))
        self.assertEqual(struct.unpack_from('<i', (root / 'Data/gg').read_bytes(), 4)[0], 9)
        self.assertIn('does not hold the expected value', notes)

    def test_a_path_out_of_the_romfs_is_refused(self):
        root, notes = self.stage(self.mod('A', 'file ../gg\nset 0 i32 7 0\n'))
        self.assertIsNone(root)
        self.assertIn('relative to the RomFS', notes)


if __name__ == '__main__':
    unittest.main()
