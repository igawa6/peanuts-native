"""A cheat's addresses past main, and the branches of its code between modules, are aimed at where the host put the modules (GitHub issues #2378, #3393).

The console maps main, subsdk0, subsdk1, ... one right after the other. A cheat file keeps its code in the free end of subsdk0's text and reaches it by that distance from main; the
host's modules stand farther apart, so the hook in main ran into live code of subsdk0. engine/host/hle_cheat_layout.h is compiled as it is and checked against packer/xmod.py's layout
(the one a build with code mods uses) and against instructions encoded here."""
from pathlib import Path
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'packer'))
import xmod  # noqa: E402

HARNESS = r'''
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include "hle_cheat_layout.h"
/* in: n, then n rows of off size host; then rows of module offset word */
int main(int argc, char **argv) {
    if (argc > 1) {   /* the size of an image file */
        static uint8_t b[1 << 16]; FILE *f = fopen(argv[1], "rb"); size_t n = f ? fread(b, 1, sizeof b, f) : 0;
        printf("%" PRIx64 "\n", chl_size(b, n)); return 0;
    }
    int n; chl_mod m[CHL_MAX];
    if (scanf("%d", &n) != 1) return 1;
    for (int i = 0; i < n; i++) { if (scanf("%" SCNx64 " %" SCNx64 " %" SCNx64, &m[i].off, &m[i].size, &m[i].host) != 3) return 1; m[i].mod = i; }
    int k; uint64_t off; uint32_t w;
    while (scanf("%d %" SCNx64 " %" SCNx32, &k, &off, &w) == 3) {
        uint32_t o; int64_t to; int ok = chl_aim(m, n, k, off, w, &o, &to);
        printf("%d %08" PRIx32 "\n", ok, o);
    }
    return 0;
}
'''


def enc(kind, d, page_delta=0):
    """The instruction that reaches d bytes on (adrp: page_delta pages)"""
    if kind in ('b', 'bl'):
        return (0x94000000 if kind == 'bl' else 0x14000000) | (d >> 2) & 0x3FFFFFF
    if kind == 'cbz':
        return 0xB4000003 | ((d >> 2) & 0x7FFFF) << 5
    if kind == 'ldr':
        return 0x58000004 | ((d >> 2) & 0x7FFFF) << 5
    if kind == 'tbz':
        return 0x36180005 | ((d >> 2) & 0x3FFF) << 5
    v = page_delta if kind == 'adrp' else d
    return (0x90000000 if kind == 'adrp' else 0x10000000) | (v & 3) << 29 | ((v >> 2) & 0x7FFFF) << 5 | 7


REACH = {'b': 1 << 27, 'bl': 1 << 27, 'cbz': 1 << 20, 'ldr': 1 << 20, 'tbz': 1 << 15, 'adr': 1 << 20, 'adrp': 1 << 32}


# main and two subsdks at the console's distances, from packer/xmod.py's rule, and farther apart here
CONSOLE = xmod.layout({'sdk': (0x100, 0xD30000), 'subsdk1': (0x100, 0x30000), 'main': (0x100, 0x2DB4000), 'subsdk0': (0x100, 0x77F000)})
HOST = (0x7A372D8000, 0x7A372D8000 + 0x2DD0000, 0x7A372D8000 + 0x2DD0000 + 0x794000)
MODS = [(CONSOLE[n][0], CONSOLE[n][2], h) for n, h in zip(('main', 'subsdk0', 'subsdk1'), HOST)]


@unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
class CheatLayout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory(prefix='cheat_layout_')
        c, cls.exe = Path(cls.dir.name, 't.c'), Path(cls.dir.name, 't')
        c.write_text(HARNESS, encoding='utf-8')
        r = subprocess.run(['cc', '-std=gnu11', '-O1', '-g', '-Wall', '-Werror', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I', str(ROOT / 'engine/host'),
                            '-o', str(cls.exe), str(c)], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def aim(self, mods, rows):
        text = f'{len(mods)}\n' + ''.join(f'{o:x} {s:x} {h:x}\n' for o, s, h in mods) + ''.join(f'{k} {o:x} {w:08x}\n' for k, o, w in rows)
        r = subprocess.run([str(self.exe)], input=text, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        return [(int(a), int(b, 16)) for a, b in (line.split() for line in r.stdout.splitlines())]

    def test_random_instructions_reach_the_same_place(self):
        rnd = random.Random(3393)
        rows, want = [], []
        for _ in range(20000):
            kind = rnd.choice(tuple(REACH))
            i, k = rnd.randrange(3), rnd.randrange(3)
            (ao, asz, ah), (bo, bsz, bh) = MODS[i], MODS[k]
            off, toff = rnd.randrange(asz // 4) * 4, rnd.randrange(bsz // 4) * 4
            d, dh = bo + toff - ao - off, bh + toff - ah - off
            pd, ph = ((bo + toff) >> 12) - ((ao + off) >> 12), ((bh + toff) >> 12) - ((ah + off) >> 12)
            if not -REACH[kind] <= d < REACH[kind]:
                continue   # the console could not hold this instruction either
            rows.append((i, off, enc(kind, d, pd)))
            fits = -REACH[kind] <= dh < REACH[kind]
            want.append((1, enc(kind, dh, ph)) if fits else (0, None))
        self.assertGreater(len(rows), 8000)
        got = self.aim(MODS, rows)
        for r, (ok, w), (wok, ww) in zip(rows, got, want):
            self.assertEqual(ok, wok, f'module {r[0]} +{r[1]:#x} {r[2]:08x}')
            if wok:
                self.assertEqual(w, ww, f'module {r[0]} +{r[1]:#x} {r[2]:08x}')

    def test_words_that_stay(self):
        end = MODS[2][0] + MODS[2][1]
        rows = [(0, 0x1000, 0xD503201F), (0, 0x1000, 0xB9004009), (1, 0, 0),   # nop, str, the padding of a text
                (0, 0x1000, enc('b', 0x100)), (1, 0x2000, enc('adrp', 0, 1)),   # inside their own module
                (2, MODS[2][1] - 4, enc('cbz', 0x1000))]   # past the last module, no branch: may be a cheat's data
        self.assertEqual(self.aim(MODS, rows), [(1, r[2]) for r in rows])
        # a branch past the last module with a known place, or before main, is refused
        self.assertEqual([ok for ok, _ in self.aim(MODS, [(0, 0, enc('b', end)), (0, 0x10, enc('bl', -0x20))])], [0, 0])
        # no layout: every word as it is
        self.assertEqual(self.aim([], []), [])

    def test_a_module_size_on_the_console(self):
        img = bytearray(0x400)
        struct.pack_into('<I', img, 4, 0x100)
        struct.pack_into('<4siii', img, 0x100, b'MOD0', 0, 0, 0x6101)   # bss ends at 0x6201
        p = Path(self.dir.name, 'img')
        size = lambda: subprocess.run([str(self.exe), str(p)], capture_output=True, text=True, timeout=60).stdout.strip()   # noqa: E731
        p.write_bytes(img)
        self.assertEqual(size(), '7000')
        img[0x100:0x104] = b'XXXX'; p.write_bytes(img)
        self.assertEqual(size(), '0', 'no MOD0 header')
        struct.pack_into('<I', img, 4, 0x3F0); p.write_bytes(img)
        self.assertEqual(size(), '0', 'a header past the image')


if __name__ == '__main__':
    unittest.main()
