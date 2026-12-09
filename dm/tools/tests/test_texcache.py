"""The ASTC texture cache's store (dm/gfx/vk_android/vka_texcache.c, DM_VK_TEX_CACHE): built alone with texcache_test.c under ASan and UBSan, run in a temporary folder.
It checks the cache keeps converted levels, reads them back in another run, forgets a level whose byte was changed, recovers from a data file or an index cut short, empties
the files of another codec revision or a damaged header, stops storing when full, and holds up under many levels. Skipped without a C compiler."""
import shutil, subprocess, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / 'dm/gfx/vk_android/vka_texcache.c'
TEST = ROOT / 'dm/tools/tests/texcache_test.c'


class TexCache(unittest.TestCase):
    def test_store(self):
        cc = shutil.which('clang') or shutil.which('gcc') or shutil.which('cc')
        if not cc:
            self.skipTest('no C compiler')
        with tempfile.TemporaryDirectory() as d:
            exe = Path(d) / 'texcache_test'
            base = [cc, '-std=gnu17', '-g', '-O1', '-Wall', '-Wextra', '-DVKA_TC_TEST', str(SRC), str(TEST), '-o', str(exe), '-lpthread']
            r = subprocess.run(base + ['-fsanitize=address,undefined', '-fno-sanitize-recover=undefined'], capture_output=True, text=True)
            if r.returncode:   # (a toolchain without the sanitizers)
                r = subprocess.run(base, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            work = Path(d) / 'w'
            work.mkdir()
            r = subprocess.run([str(exe), str(work)], capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn('texcache ok', r.stdout)


if __name__ == '__main__':
    unittest.main()
