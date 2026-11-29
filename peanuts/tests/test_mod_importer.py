"""ModImporter's layout normalizer (Atmosphere / Yuzu-Eden "load" / bare), plain-Java javac/java, same pattern as test_runtime_shader_map.py."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRCS = [
    REPO / 'android/app/src/main/java/dev/peanuts/mods/ModStore.java',
    REPO / 'android/app/src/main/java/dev/peanuts/mods/ModImporter.java',
]


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class ModImporterTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='mod_importer_')
        cls.root = Path(cls.tmp.name)
        cls.classes = cls.root / 'classes'
        cls.classes.mkdir()
        runner = cls.root / 'ModImporterTest.java'
        runner.write_text('''package dev.peanuts.mods;
import java.io.File;
public final class ModImporterTest {
    public static void main(String[] args) throws Exception {
        File staging = new File(args[0]);
        File modsRoot = new File(args[1]);
        String titleId = args[2];
        String displayName = args[3];
        ModImporter.Result r = ModImporter.importFrom(staging, modsRoot, titleId, displayName, null);
        if (!r.ok) { System.out.println("error: " + r.error); return; }
        System.out.println("ok: " + r.modName + " " + r.kind);
    }
}
''');
        subprocess.run(['javac', '-d', str(cls.classes)] + [str(s) for s in SRCS] + [str(runner)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.staging = Path(tempfile.mkdtemp(dir=self.root, prefix='staging_'))
        self.mods_root = Path(tempfile.mkdtemp(dir=self.root, prefix='mods_'))
        self.title = '0100000000000000'

    def run_import(self, name='My Mod'):
        r = subprocess.run(['java', '-cp', str(self.classes), 'dev.peanuts.mods.ModImporterTest',
                             str(self.staging), str(self.mods_root), self.title, name],
                            check=True, capture_output=True, text=True)
        return r.stdout.strip()

    def write(self, rel, content=b'x'):
        p = self.staging / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content)

    def mod_dir(self, name):
        return self.mods_root / name   # the mods root is per game now (<game home>/mods, no title-ID level)

    # ---- bare layout ----
    def test_bare_romfs_only_is_a_files_mod(self):
        self.write('romfs/Model/retexture.bntx')
        out = self.run_import()
        self.assertEqual(out, 'ok: My Mod files')
        self.assertTrue((self.mod_dir('My Mod') / 'romfs' / 'Model' / 'retexture.bntx').is_file())

    def test_bare_exefs_makes_it_a_code_mod(self):
        self.write('romfs/text.txt')
        self.write('exefs/subsdk1')
        out = self.run_import()
        self.assertEqual(out, 'ok: My Mod code')
        self.assertTrue((self.mod_dir('My Mod') / 'exefs' / 'subsdk1').is_file())
        self.assertTrue((self.mod_dir('My Mod') / 'romfs' / 'text.txt').is_file())

    def test_bare_cheats_only(self):
        self.write('cheats/01020304AABBCCDD.txt', b'[Cheat]\n04000000 00000000 00000000\n')
        out = self.run_import()
        self.assertEqual(out, 'ok: My Mod files')
        self.assertTrue((self.mod_dir('My Mod') / 'cheats' / '01020304AABBCCDD.txt').is_file())

    # ---- Yuzu/Eden "load" layout: a single wrapper folder holding romfs/exefs ----
    def test_load_layout_single_wrapper_uses_its_name(self):
        self.write('CTGP-DX/romfs/Course/new_course.szs')
        out = self.run_import('ignored')
        self.assertEqual(out, 'ok: CTGP-DX files')
        self.assertTrue((self.mod_dir('CTGP-DX') / 'romfs' / 'Course' / 'new_course.szs').is_file())

    def test_load_layout_with_exefs_is_code(self):
        self.write('RaceMod/romfs/x.bin')
        self.write('RaceMod/exefs/subsdk0')
        out = self.run_import()
        self.assertEqual(out, 'ok: RaceMod code')

    # ---- Atmosphere layout ----
    def test_atmosphere_matching_title_id(self):
        tid = self.title
        self.write(f'atmosphere/contents/{tid}/romfs/Pack01/data.arc')
        self.write(f'atmosphere/exefs_patches/anti_desync/1.ips')
        out = self.run_import('CTGP-DX')
        self.assertEqual(out, 'ok: CTGP-DX code')
        self.assertTrue((self.mod_dir('CTGP-DX') / 'romfs' / 'Pack01' / 'data.arc').is_file())
        self.assertTrue((self.mod_dir('CTGP-DX') / 'exefs_patches' / 'anti_desync' / '1.ips').is_file())

    def test_atmosphere_mismatched_title_id_is_rejected(self):
        self.write('atmosphere/contents/0100000000000099/romfs/x.bin')
        out = self.run_import()
        self.assertTrue(out.startswith('error: '))
        self.assertIn('0100000000000099', out)
        self.assertFalse(self.mod_dir('My Mod').exists())

    def test_atmosphere_case_insensitive_title_id_match(self):
        self.write(f'atmosphere/contents/{self.title.lower()}/romfs/x.bin')
        out = self.run_import()
        self.assertEqual(out, 'ok: My Mod files')

    # ---- an add-on's files (#633): the add-on's title ID is the game's + 0x1000, its index in the last three digits ----
    def test_a_folder_named_after_an_add_on_is_that_add_ons_files(self):
        self.title = '010055D009F78000'
        self.write('010055D009F79002/romfs/Data/outfit.bin')   # the "load" layout, wrapped in the add-on's title ID
        out = self.run_import('Outfits')
        self.assertEqual(out, 'ok: Outfits files')
        self.assertTrue((self.mod_dir('Outfits') / 'aoc' / '2' / 'romfs' / 'Data' / 'outfit.bin').is_file())
        self.assertFalse((self.mod_dir('Outfits') / 'romfs').exists())   # never over the game's own files

    def test_an_add_on_named_folder_without_romfs_is_still_a_mod_folder(self):
        self.title = '010055D009F78000'
        self.write('010055D009F79002/exefs/main.pchtxt', b'@nsobid-00\n')   # named like an add-on, but holds code, not add-on files
        self.assertEqual(self.run_import(), 'ok: 010055D009F79002 code')

    def test_atmosphere_game_and_add_on_folders_both_go_in(self):
        self.title = '010055D009F78000'
        self.write('atmosphere/contents/010055D009F78000/romfs/a.bin')
        self.write('atmosphere/contents/010055d009f79001/romfs/b.bin')
        self.write('atmosphere/contents/0100AAAA00001001/romfs/c.bin')   # another game's add-on: left out
        self.assertEqual(self.run_import(), 'ok: My Mod files')
        self.assertTrue((self.mod_dir('My Mod') / 'romfs' / 'a.bin').is_file())
        self.assertTrue((self.mod_dir('My Mod') / 'aoc' / '1' / 'romfs' / 'b.bin').is_file())
        self.assertEqual(sorted(p.name for p in (self.mod_dir('My Mod') / 'aoc').iterdir()), ['1'])

    # ---- Ryujinx layout: mods/contents/<title ID>/<mod name>/ (how emulator builds of .pchtxt mods are zipped) ----
    def test_ryujinx_layout_takes_the_mod_folder_and_its_name(self):
        self.write(f'mods/contents/{self.title}/60 FPS/exefs/speedfix_main.pchtxt', b'@nsobid-00\n')
        self.write(f'mods/contents/{self.title}/60 FPS/romfs/Pack/a.pack')
        self.assertEqual(self.run_import('zip name'), 'ok: 60 FPS code')
        self.assertTrue((self.mod_dir('60 FPS') / 'exefs' / 'speedfix_main.pchtxt').is_file())
        self.assertTrue((self.mod_dir('60 FPS') / 'romfs' / 'Pack' / 'a.pack').is_file())

    def test_ryujinx_layout_for_another_game_is_refused(self):
        self.write('mods/contents/0100000000000099/Other/romfs/x.bin')
        out = self.run_import()
        self.assertTrue(out.startswith('error: ') and '0100000000000099' in out, out)

    def test_ryujinx_layout_add_on_folder_is_that_add_ons_files(self):
        self.title = '010055D009F78000'
        self.write('mods/contents/010055D009F78000/Outfits/romfs/a.bin')
        self.write('mods/contents/010055d009f79002/Outfits/romfs/Data/outfit.bin')   # an add-on's title ID: game's + 0x1000, index 2
        self.write('mods/contents/0100AAAA00001001/Other/romfs/c.bin')                 # another game's add-on: left out
        self.assertEqual(self.run_import(), 'ok: Outfits files')
        self.assertTrue((self.mod_dir('Outfits') / 'romfs' / 'a.bin').is_file())
        self.assertTrue((self.mod_dir('Outfits') / 'aoc' / '2' / 'romfs' / 'Data' / 'outfit.bin').is_file())
        self.assertEqual(sorted(p.name for p in (self.mod_dir('Outfits') / 'aoc').iterdir()), ['2'])

    def test_ryujinx_layout_add_on_alone_is_not_another_games_mod(self):
        self.title = '010055D009F78000'
        self.write('mods/contents/010055D009F79001/Costumes/romfs/x.bin')
        self.assertEqual(self.run_import('zip name'), 'ok: Costumes files')
        self.assertTrue((self.mod_dir('Costumes') / 'aoc' / '1' / 'romfs' / 'x.bin').is_file())
        self.assertFalse((self.mod_dir('Costumes') / 'romfs').exists())

    # ---- an SD card's files (PEANUTS): what a mod's code reads from the card, beside atmosphere/ ----
    def test_cobalt_release_keeps_its_sd_card_files(self):
        self.title = '0100A6301214E000'
        self.write('atmosphere/contents/0100A6301214E000/exefs/subsdk9', b'exlaunch')
        self.write('engage/cobalt/cache.lut')
        self.assertEqual(self.run_import('Cobalt'), 'ok: Cobalt code')
        self.assertTrue((self.mod_dir('Cobalt') / 'exefs' / 'subsdk9').is_file())
        self.assertTrue((self.mod_dir('Cobalt') / 'sdcard' / 'engage' / 'cobalt' / 'cache.lut').is_file())

    def test_sd_card_files_alone_with_a_plugin_are_code(self):
        self.write('engage/mods/Plug/plug.nro', bytes(16) + b'NRO0')
        self.write('engage/mods/Plug/patches/xml/item.xml')
        self.assertEqual(self.run_import('Plug'), 'ok: Plug code')   # its plugin needs the build with mods
        self.assertTrue((self.mod_dir('Plug') / 'sdcard' / 'engage' / 'mods' / 'Plug' / 'plug.nro').is_file())

    def test_sd_card_files_alone_without_code_are_files(self):
        self.write('engage/mods/Outfits/patches/xml/item.xml')
        self.assertEqual(self.run_import('Outfits'), 'ok: Outfits files')
        self.assertTrue((self.mod_dir('Outfits') / 'sdcard' / 'engage' / 'mods' / 'Outfits' / 'patches' / 'xml' / 'item.xml').is_file())

    # ---- nothing recognizable ----
    def test_nothing_recognizable_is_an_error_not_an_empty_mod(self):
        self.write('readme.txt', b'just docs')
        out = self.run_import()
        self.assertTrue(out.startswith('error: '))
        self.assertFalse(self.mod_dir('My Mod').exists())

    # ---- name collision ----
    def test_name_collision_gets_a_suffix(self):
        self.write('romfs/a.bin')
        self.run_import('Dupe')
        # a second, unrelated staging folder importing under the same requested name
        staging2 = Path(tempfile.mkdtemp(dir=self.root, prefix='staging2_'))
        (staging2 / 'romfs').mkdir()
        (staging2 / 'romfs' / 'b.bin').write_bytes(b'y')
        r = subprocess.run(['java', '-cp', str(self.classes), 'dev.peanuts.mods.ModImporterTest',
                             str(staging2), str(self.mods_root), self.title, 'Dupe'],
                            check=True, capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), 'ok: Dupe (2) files')


if __name__ == '__main__':
    unittest.main()
