"""The companion of a build with mods that lies elsewhere than the game's own pack (peanuts-docs/reference/packing.md, "No companion for a build
with mods in the build folder"): the launcher finds the folder the companion is installed in (beside the game's own pack, packs/peanuts, beside the
game's file) and passes it to the host as PN_COMPANION_ROOT, and the host's search, compiled from peanuts.c, looks there first."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'app/src/main/java'
TITLE = '0100000011D90000'


def read(p):
    return p.read_text(encoding='utf-8')


class Launcher(unittest.TestCase):
    def test_a_build_with_mods_looks_where_a_companion_is_installed(self):
        src = read(APP / 'dev/peanuts/companion/Companion.java')
        body = src[src.index('public static java.io.File companionRoot('):]
        body = body[:body.index('\n    }\n') + 7]
        self.assertIn('roots.add(new java.io.File(parent, "peanuts"));', body, 'beside the pack first')
        self.assertIn('dev.peanuts.build.ModdedBuild.isVariantPack(pack)', body, 'the other folders for a build with mods only')
        self.assertRegex(body, r'for \(Games\.Entry e : Games\.load\(c\)\) if \(id\.equalsIgnoreCase\(e\.titleId\)\)')
        order = [body.index(x) for x in ('new java.io.File(parent, "peanuts")', 'roots.add(entry.companionRoot())', '"packs/peanuts"', 'entry.gameFolder()')]
        self.assertEqual(order, sorted(order), "beside the pack, beside the game's own pack, packs/peanuts, beside the game's file")
        self.assertIn('if (CompanionSection.packageFor(r, id) != null) return r;', body, 'only a folder with a package for the title')
        self.assertIn('companionRoot(game, new java.io.File(pack), id) != null', src, "the launcher's own check uses the same answer")

    def test_the_list_entry_gives_the_install_folders(self):
        games = read(APP / 'dev/peanuts/companion/Games.java')
        self.assertIn('File companionRoot() { return packDir == null || packDir.isEmpty() ? null : new File(new File(packDir).getParentFile(), "peanuts"); }', games)
        self.assertIn('return g.isDirectory() ? g : g.getAbsoluteFile().getParentFile();', games, "the folder of the game's file")

    def test_the_game_gets_the_folder(self):
        ga = read(APP / 'dev/peanuts/app/GameActivity.java')
        self.assertIn('File companionRoot = dev.peanuts.companion.Companion.companionRoot(this, packDir, id);', ga)
        self.assertIn('if (companionRoot != null) env.add("PN_COMPANION_ROOT=" + companionRoot.getPath());', ga)
        self.assertRegex(read(ROOT / 'peanuts-docs/reference/env_switches.tsv'), r'(?m)^PN_COMPANION_ROOT\tpath\t')

    def test_the_host_reads_it_first(self):
        src = read(ROOT / 'engine/peanuts/peanuts.c')
        fn = src[src.index('static int rt_find_package('):]
        first = fn.index('getenv("PN_COMPANION_ROOT")')
        self.assertLess(first, fn.index('"%s/../peanuts", dm_module_dir()'), 'before the folders beside the pack')
        self.assertIn('char roots[4][512]', fn, 'room for the launcher\'s folder beside the three the host derives')


@unittest.skipUnless(shutil.which('cc'), 'no C compiler')
class HostSearch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='companion-root-')
        cls.root = Path(cls.temp.name)
        src = read(ROOT / 'engine/peanuts/peanuts.c')
        begin = src.index('static int rt_pkgdir_suffix(')
        title = src[src.index('static uint64_t rt_running_title(void) {'):]
        title = title[:title.index('\n}\n') + 3]   # the real one: where the pack's path names the title
        end = src.index('// ---- the game\'s threads stopped', begin)
        harness = cls.root / 'search.c'
        harness.write_text('''#define _POSIX_C_SOURCE 200809L
#include <dirent.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define __android_log_print(...) ((void)0)
#define DM_GAME_PROGRAM_ID 0   /* no profile value: the title from the pack's path */
static const char *pack;
static const char *dm_module_dir(void) { return pack; }
''' + title + src[begin:end] + '''
int main(int argc, char **argv) {
    if (argc == 2) { pack = argv[1]; printf("%016" PRIX64 "\\n", rt_running_title()); return 0; }
    if (argc != 3) return 2;
    pack = argv[1]; setenv("DM_ROMFS", argv[2], 1);
    char dir[768]; uint64_t title = 0;
    if (!rt_find_package(dir, sizeof dir, &title)) return 1;
    puts(dir); return 0;
}
''')
        cls.exe = cls.root / 'search'
        subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', str(harness), '-o', str(cls.exe)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def setUp(self):
        self.case = Path(tempfile.mkdtemp(dir=self.root))
        self.variant = self.case / 'builds' / TITLE / 'mod-acf8bd2c76c4' / 'pack'   # the build with mods, in the build folder
        self.variant.mkdir(parents=True)
        self.app = self.case / 'app/packs/peanuts'                                  # the companion, beside the game's own pack in app storage
        self.game = str(self.case / 'builds' / TITLE / 'game.nup') + ':update/393216/romfs'

    def package(self, root, name='Lumi'):
        folder = root / name
        (folder / 'dualscreen').mkdir(parents=True)
        (folder / 'dualscreen/manifest.json').write_text(json.dumps({'title_id': TITLE}))
        return folder

    def search(self, companion_root):
        env = {k: v for k, v in os.environ.items() if k != 'PN_COMPANION_ROOT'}
        if companion_root is not None: env['PN_COMPANION_ROOT'] = companion_root.as_posix()
        r = subprocess.run([str(self.exe), self.variant.as_posix(), self.game], capture_output=True, text=True, env=env)
        return Path(r.stdout.strip()).resolve() if r.returncode == 0 else None

    def title(self, pack):
        r = subprocess.run([str(self.exe), pack.as_posix()], capture_output=True, text=True)
        return r.stdout.strip()

    def test_the_running_title_from_each_kind_of_pack(self):
        self.assertEqual(self.title(self.variant), TITLE, 'a build with mods: <title ID>/mod-<hash>/pack, three folders up')
        self.assertEqual(self.title(self.case / 'builds' / TITLE / 'pack'), TITLE, 'the build folder: <title ID>/pack')
        self.assertEqual(self.title(self.case / 'app/packs' / TITLE), TITLE, "the app's packs/<title ID>")
        self.assertEqual(self.title(self.case / 'games' / (TITLE + '-work') / 'android-pack'), TITLE, '<title ID>-work/android-pack beside the dump')

    def test_another_titles_package_in_a_shared_folder_is_passed_over(self):
        self.package(self.app, 'Aaa')
        (self.app / 'Aaa/dualscreen/manifest.json').write_text(json.dumps({'title_id': '010003F003A34000'}))   # another game's companion, also in packs/peanuts
        want = self.package(self.app, 'Zzz')
        self.assertEqual(self.search(self.app), want.resolve(), "the running title's package, not the first one listed")

    def test_without_the_folder_the_companion_in_app_storage_is_not_found(self):
        self.package(self.app)
        self.assertIsNone(self.search(None), 'the case the launcher\'s folder is for')

    def test_with_the_folder_it_is_found(self):
        want = self.package(self.app)
        self.assertEqual(self.search(self.app), want.resolve())

    def test_the_folder_comes_before_the_ones_beside_the_pack(self):
        want = self.package(self.app)
        self.package(self.case / 'builds' / TITLE / 'peanuts', 'Old')   # an old package left beside the build folder's game
        self.assertEqual(self.search(self.app), want.resolve())

    def test_an_empty_folder_falls_back_to_the_ones_beside_the_pack(self):
        beside = self.package(self.case / 'builds' / TITLE / 'peanuts')
        self.app.mkdir(parents=True)
        self.assertEqual(self.search(self.app), beside.resolve())


if __name__ == '__main__':
    unittest.main()
