"""Code and constants that a mod's patch puts in the zero bytes after a segment, up to the end of its last page (a code cave), are in the patched module and
in the rewritten one (GitHub #4056). Atmosphère patches a module as it is mapped, in whole pages, so such a patch works on a console; the segments of an NSO
file do not have those bytes. Runs packer/patch_ips.py, scripts/pack_android.py apply_mod_patches and packer/patch_nso.py on synthetic modules."""
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'packer')); sys.path.insert(0, str(REPO / 'scripts')); sys.path.insert(0, str(Path(__file__).resolve().parent))
import nso
import pack_android as pa
from nso_asm import B
from test_nso_match import NOP, RET, image
from test_patch_ips import BUILD_ID, BUILD_ID16, make_nso

CODE = image({0x100: (NOP, NOP, RET)})
# text ends at 0x804 and ro at 0x1f02, each inside its last page; data at 0x2000 (its unwind table at 0x3000)
TEXT, RO, DATA = bytes(CODE[:0x804]), bytes(CODE[0x1000:0x1f02]), bytes(CODE[0x2000:])
CAVE = 0xc00
BL = B(0x104, CAVE) | 0x80000000   # bl to the cave, over a nop of the function
# ldr s0, [x0]; ldr s1, <the word at +0x14>; fmul s0, s0, s1; ret; two words nothing reads or runs; 0.82f, which is not an instruction
CAVE_WORDS = (0xBD400000, 0x1C000081, 0x1E210800, RET, 0, 0x3F520D21)


def words(*w): return struct.pack(f'<{len(w)}I', *w)


def apart(d, by):
    """The NSO d with ro and data by bytes further on: whole pages between text and ro that belong to neither"""
    d = bytearray(d)
    for i in (1, 2): struct.pack_into('<I', d, 0x14 + 0x10 * i, struct.unpack_from('<I', d, 0x14 + 0x10 * i)[0] + by)
    return bytes(d)


class PatchInPadding(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.d = Path(d.name)
        self.src = self.module(make_nso((TEXT, RO, DATA), bss=0x9000, build_id=BUILD_ID))

    def module(self, data):
        (self.d / 'main').write_bytes(data); return nso.load(data)

    def rows(self, *rows):   # (offset in the module, bytes), written as a player's .pchtxt
        d = self.d / 'patches'; d.mkdir(exist_ok=True)
        text = f'@nsobid-{BUILD_ID16.upper()}\n@flag offset_shift 0x100\n@enabled\n' + ''.join(f'{o:08X} {b.hex().upper()}\n' for o, b in rows) + '@stop\n'
        (d / 'mod.pchtxt').write_text(text, encoding='utf-8'); return d

    def tool(self, *rows):
        return subprocess.run([sys.executable, str(REPO / 'packer/patch_ips.py'), str(self.d / 'main'), str(self.rows(*rows)), str(self.d / 'out')], capture_output=True, text=True)

    def patched(self, *rows):
        """The module that patch_ips.py writes, after the checks that hold for every patch: the rows' bytes and no others are changed, no segment moves"""
        r = self.tool(*rows)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        m, want = nso.read(self.d / 'out'), bytearray(self.src.image)
        for o, b in rows:
            self.assertEqual(bytes(m.image[o:o + len(b)]).hex(), b.hex(), f'the bytes at {o:#x}')
            want[o:o + len(b)] = b
        self.assertEqual(bytes(m.image), bytes(want))
        self.assertEqual(([at for at, _ in m.segments], m.bss, m.build_id), ([at for at, _ in self.src.segments], self.src.bss, BUILD_ID))
        return m

    def test_a_code_cave_after_the_text(self):
        m = self.patched((0x104, words(BL)), (CAVE, words(*CAVE_WORDS)))
        self.assertEqual(m.segments, ((0, CAVE + 4 * len(CAVE_WORDS)), *self.src.segments[1:]))

    def test_constants_after_ro(self):
        m = self.patched((0x1f40, b'\x00\x00\x80\x3f'))
        self.assertEqual(m.segments, (self.src.segments[0], (0x1000, 0xf44), self.src.segments[2]))

    def test_a_row_over_the_end_of_each(self):   # half in the segment, half behind it; the text then ends on a whole instruction
        m = self.patched((0x802, b'\1\2\3\4\5'), (0x1f00, b'\6\7\x08'))
        self.assertEqual(m.segments, ((0, 0x808), (0x1000, 0xf04), self.src.segments[2]))

    def test_up_to_the_last_byte_of_the_page(self):
        m = self.patched((0xffc, words(RET)), (0x1fff, b'\x55'))
        self.assertEqual(m.segments, ((0, 0x1000), (0x1000, 0x1000), self.src.segments[2]))

    def test_no_row_there_changes_nothing(self):
        """The file is the one without this rule, byte for byte: the segments as the module declares them, uncompressed, no hashes"""
        self.patched((0x104, words(BL)), (0x1f00, b'\x07'), (0x2000, b'\x09'))
        text, ro, data = bytearray(TEXT), bytearray(RO), bytearray(DATA)
        text[0x104:0x108] = words(BL); ro[0xf00] = 7; data[0] = 9
        want = bytearray(make_nso((bytes(text), bytes(ro), bytes(data)), compress=(0, 0, 0), bss=0x9000, build_id=BUILD_ID))
        want[0xc:0x10] = bytes(4); want[0xa0:0x100] = bytes(0x60)
        self.assertEqual((self.d / 'out').read_bytes(), bytes(want))

    def test_pages_between_two_segments_are_refused(self):
        self.src = self.module(apart(make_nso((TEXT, RO, DATA), bss=0x9000, build_id=BUILD_ID), 0x2000))
        m = self.patched((CAVE, words(*CAVE_WORDS)))   # the text's own last page is still its own
        self.assertEqual(m.segments[0], (0, CAVE + 4 * len(CAVE_WORDS)))
        (self.d / 'out').unlink()
        r = self.tool((0x1230, words(RET)))
        self.assertNotEqual(r.returncode, 0, 'the row was dropped without a word')
        self.assertIn('[RED] a patch writes at 0x1230 of the module, between its text segment', r.stderr)
        self.assertFalse((self.d / 'out').exists())
        with self.assertRaisesRegex(pa.Error, '^main: a patch writes at 0x1230'): pa.apply_mod_patches('main', self.d / 'main', [self.d / 'patches'], self.d)

    def test_the_pack_step_counts_the_cave_as_changed_text(self):
        """The words that cross_module searches for branches into another module: a cave may hold one"""
        changed = []
        got = pa.apply_mod_patches('main', self.d / 'main', [self.rows((0x104, words(BL)), (CAVE, words(*CAVE_WORDS)))], self.d, changed)
        self.assertEqual(changed, [0x104] + [CAVE + 4 * i for i, w in enumerate(CAVE_WORDS) if w])
        self.assertEqual(nso.read(got).text_end, CAVE + 4 * len(CAVE_WORDS))

    def rewritten(self, name, *rows):
        """(patched.bin, {fixups header key: value}, the text words the rewriter lists as changed) of the patched module"""
        self.patched(*rows); d = self.d / name; d.mkdir()
        r = subprocess.run([sys.executable, str(REPO / 'packer/patch_nso.py'), str(self.d / 'out'), str(d), 'main', '--target', 'android'],
                           env=dict(os.environ, DM_GAME='0100000000010000', DM_REWRITE_J='1'), capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        head = dict(l[2:].split('\t')[:2] for l in (d / 'main.fixups.tsv').read_text().splitlines() if l.startswith('# ') and '\t' in l)
        runs = [l.split('\t') for l in (d / 'main.changed.tsv').read_text().splitlines() if l and not l.startswith('#')]
        return (d / 'main.patched.bin').read_bytes(), head, {o for a, n, *_ in runs for o in range(int(a, 16), int(a, 16) + int(n, 0), 4)}

    def test_the_rewriter_leaves_the_caves_words_as_they_are(self):
        plain, was, _ = self.rewritten('plain')
        got, head, changed = self.rewritten('modded', (0x104, words(BL)), (CAVE, words(*CAVE_WORDS)))
        want = bytearray(plain); want[0x104:0x108] = words(BL); want[CAVE:CAVE + 4 * len(CAVE_WORDS)] = words(*CAVE_WORDS)
        self.assertEqual(got, bytes(want))   # the cave with the data words behind its ret, and nothing else moves
        self.assertEqual(changed, set())
        self.assertEqual((head.pop('TEXT_END'), was.pop('TEXT_END')), (f'{CAVE + 4 * len(CAVE_WORDS):#x}', '0x804'))
        self.assertEqual(head, was)

    def test_the_rewriter_takes_the_cave_as_code(self):
        """An instruction that the phone cannot run as it is (here the thread pointer read) is rewritten in a cave too"""
        mrs = 0xD53BD068   # mrs x8, tpidrro_el0
        got, _, changed = self.rewritten('modded', (0x104, words(BL)), (CAVE, words(mrs, 0xF9400108, RET, 0, 0x3F520D21)))
        w = struct.unpack_from('<5I', got, CAVE)
        self.assertEqual(changed, {CAVE})
        self.assertNotEqual(w[0], mrs)
        self.assertEqual(w[1:], (0xF9400108, RET, 0, 0x3F520D21))


if __name__ == '__main__':
    unittest.main()
