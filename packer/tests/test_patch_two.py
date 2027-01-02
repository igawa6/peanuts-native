"""Two-patch-area (TWO) layout reach checks and synthetic NSO end-to-end tests (issue #4166).

Covers two_front, two_pick_back, and two_defer across:
- Earlier TWO layouts where BACK_OFF already leaves >= 16 MB of headroom (EA SPORTS FC 27 at 0xdec0000),
  which stay byte-identical (FRONT = 16 MB, SPLIT = 0x6f00000).
- High-BACK_OFF layouts like Bloodstained 1.60 (132.14 MB text, BACK_OFF = 0xefe0000), where fixed 16 MB
  FRONT left a dead zone past 0x6f00000 that exceeded the +/-128 MB reach of AArch64 B.
- Very high BACK_OFF layouts with large front patch areas, where two_pick_back uses the effective front
  cursor (capped at -16 KB so pass 1 never overstates reach past 128 MB) and two_defer defers gap windows.
- End-to-end patch_nso.py rewrites on synthetic TWO NSOs, including the DM_PATCH_FRONT rerun path and
  omitting BACK_OFF/BACK_LEN when the back patch area is empty.
"""
import ast
import hashlib
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

import lz4.block

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

try:
    import capstone
    HAVE_REWRITER = capstone.cs_version()[0] == 5
except ImportError:
    HAVE_REWRITER = False

tree = ast.parse((TOOLS / 'patch_nso.py').read_text(encoding='utf-8'))
scope = {}
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n, ast.FunctionDef)
     and n.name in ('two_front', 'two_pick_back', 'two_defer')], type_ignores=[]),
     str(TOOLS / 'patch_nso.py'), 'exec'), scope)
two_front = scope['two_front']
two_pick_back = scope['two_pick_back']
two_defer = scope['two_defer']

B_REACH = 0x8000000
ADD_X18 = 0x8b0f09d2   # add x18, x14, x15, lsl #2 (Bloodstained 1.60 site at main+0x6f0002c)
RET = 0xd65f03c0


def decode_b_target(pc, word):
    """Decode an unconditional AArch64 B instruction at pc, returning target address or None."""
    if word & 0xFC000000 != 0x14000000:
        return None
    imm26 = word & 0x3FFFFFF
    if imm26 & 0x2000000:
        imm26 -= 0x4000000
    return pc + imm26 * 4


def parse_fixups(path):
    """Parse '# KEY\\tVALUE' header rows from a .fixups.tsv file."""
    out = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        if not line.startswith('# '):
            continue
        k, _, v = line[2:].partition('\t')
        out[k] = v
    return out


def make_two_nso(text_sz, ro_sz, data_sz, bss_sz, funcs):
    """Build a valid compressed NSO with MOD0 and .eh_frame_hdr covering the full text segment."""
    # Cover empty zero-filled stretches between test functions with FDEs so nso_code.data_blocks
    # does not linearly disassemble 132 MB of filler, keeping end-to-end TWO tests fast.
    text = bytearray(text_sz)
    struct.pack_into('<I', text, 4, 0x20)
    text[0x20:0x24] = b'MOD0'
    fdes = []
    pos = 0
    for start, words in sorted(funcs.items()):
        if start > pos:
            fdes.append((pos, start - pos))
        struct.pack_into('<' + 'I' * len(words), text, start, *words)
        end = start + len(words) * 4
        fdes.append((start, end - start))
        pos = end
    if pos < text_sz:
        fdes.append((pos, text_sz - pos))

    ro = bytearray(ro_sz)
    eh_off = text_sz
    struct.pack_into('<ii', text, 0x30, eh_off - 0x20, eh_off + 0xc + len(fdes) * 8 - 0x20)
    ro[0:4] = bytes((1, 0x1b, 3, 0x3b))
    struct.pack_into('<iI', ro, 4, 0x200 - 4, len(fdes))
    struct.pack_into('<II', ro, 0x200, 16, 0)
    ro[0x208:0x211] = b'\x01zR\0\x04\x78\x1e\x01\x1b'
    for i, (start, size) in enumerate(fdes):
        fde = 0x240 + i * 24
        struct.pack_into('<ii', ro, 0xc + i * 8, start - eh_off, (eh_off + fde) - eh_off)
        struct.pack_into('<IIiI', ro, fde, 16, fde + 4 - 0x200, start - (eh_off + fde + 8), size)

    segs = (bytes(text), bytes(ro), bytes(data_sz))
    hdr, body, mo = bytearray(0x100), bytearray(), 0
    hdr[:4] = b'NSO0'
    hdr[0x40:0x60] = bytes(range(0x20))
    for i, s in enumerate(segs):
        c = lz4.block.compress(s, store_size=False)
        struct.pack_into('<III', hdr, 0x10 + i * 0x10, 0x100 + len(body), mo, len(s))
        struct.pack_into('<I', hdr, 0x60 + 4 * i, len(c))
        hdr[0xa0 + 0x20 * i:0xc0 + 0x20 * i] = hashlib.sha256(s).digest()
        body += c
        mo = (mo + len(s) + 0xfff) & ~0xfff
    struct.pack_into('<I', hdr, 0xc, 0x38 | 7)
    struct.pack_into('<I', hdr, 0x3c, bss_sz)
    return bytes(hdr + body)


class TwoLayoutMath(unittest.TestCase):
    def test_fc27_layout_stays_unchanged(self):
        # EA SPORTS FC 27: BACK_OFF = 0xdec0000 leaves > 16 MB of headroom past SPLIT = 0x6f00000.
        front = two_front(0xdec0000)
        self.assertEqual(front, 0x1000000)
        split = B_REACH - front - 0x100000
        self.assertEqual(split, 0x6f00000)
        self.assertFalse(two_pick_back(0x6effffc, split, -front, 0, 0xdec0000, 0))
        self.assertTrue(two_pick_back(0x6f00000, split, -front, 0, 0xdec0000, 0x330000))
        self.assertFalse(two_defer(0x6f00000, split, -front, 0, 0xdec0000, 0))

    def test_intermediate_back_off_shrinks_front_smoothly(self):
        # BACK_OFF = 0xe500000 -> room = 0xef00000 - 0xe500000 = 0xa00000 (10 MB), aligned to 64 KB.
        front = two_front(0xe500000)
        self.assertEqual(front, 0xa00000)
        split = B_REACH - front - 0x100000
        self.assertEqual(0xe500000 - split, 0x7000000)
        # Explicit DM_PATCH_FRONT always wins on rerun.
        self.assertEqual(two_front(0xefe0000, 0x510000), 0x510000)

    def test_bloodstained_back_off_shrinks_front_to_64k_on_first_pass(self):
        # Bloodstained 1.60: BACK_OFF = 0xefe0000 exceeds 0xef00000, so pass 1 starts at 64 KB.
        front = two_front(0xefe0000)
        self.assertEqual(front, 0x10000)
        split = B_REACH - front - 0x100000
        self.assertEqual(split, 0x7ef0000)
        # Sites in the old dead zone (0x6f0002c..0x7100000) stay in front; 0x8420000 goes to back.
        self.assertFalse(two_pick_back(0x6f0002c, split, -front, 0, 0xefe0000, 0))
        self.assertTrue(two_pick_back(0x8420000, split, -front, 0, 0xefe0000, 0))

    def test_high_back_off_with_large_front_uses_front_cursor_and_defers_windows(self):
        # Extreme case: BACK_OFF = 0xf800000 (248 MB), DM_PATCH_FRONT = 0xa10000 (~10 MB), SPLIT = 0x74f0000.
        front = 0xa10000
        split = B_REACH - front - 0x100000   # 0x74f0000
        back_off = 0xf800000                 # back reaches down to 0x7900000 with 1 MB margin
        # Before sorted(kinds) emits into patch_front, a window at 0x7600000 reaches neither cursor -> deferred.
        self.assertTrue(two_defer(0x7600000, split, -front, 0, back_off, 0))
        # Once patch_front has filled to 0x980000 (cursor at -0x90000), 0x7600000 reaches front safely.
        self.assertFalse(two_defer(0x7600000, split, -front, 0x980000, back_off, 0))
        self.assertFalse(two_pick_back(0x7600000, split, -front, 0x980000, back_off, 0))
        # Once past back's reach (0x7900000), sites switch to back.
        self.assertTrue(two_pick_back(0x7900000, split, -front, 0x980000, back_off, 0))

    def test_pass1_front_cursor_is_capped_at_minus_16k(self):
        # On pass 1 with small FRONT=0x10000 and 4 MB emitted (patch_off + front_len = +0x3f0000),
        # a site past 128 MB (0x8100000) must still go to back rather than pretending front reaches it.
        front = 0x10000
        split = B_REACH - front - 0x100000
        self.assertTrue(two_pick_back(0x8100000, split, -front, 0x400000, 0xfe00000, 0))
        # Below 128 MB where back cannot reach (0x7f80000 vs BACK_OFF=0xfff0000), front is closer and wins.
        self.assertFalse(two_pick_back(0x7f80000, split, -front, 0x400000, 0xfff0000, 0))


@unittest.skipUnless(HAVE_REWRITER, 'the rewriter needs Capstone 5')
class TwoEndToEnd(unittest.TestCase):
    def run_patch(self, nso_bytes, extra_env=None):
        with tempfile.TemporaryDirectory(prefix='two_nso_') as d:
            tmp = Path(d)
            src = tmp / 'main.nso'
            out = tmp / 'out'
            src.write_bytes(nso_bytes)
            env = dict(os.environ, DM_GAME='', DM_REWRITE_J='2')
            env.pop('DM_PATCH_FRONT', None)
            env.pop('DM_IN_PROCESS', None)
            if extra_env:
                env.update(extra_env)
            r = subprocess.run(
                [sys.executable, str(TOOLS / 'patch_nso.py'), str(src), str(out), 'main', '--target', 'android'],
                env=env, capture_output=True, text=True, timeout=180,
            )
            fixups = parse_fixups(out / 'main.fixups.tsv') if (out / 'main.fixups.tsv').is_file() else None
            patched = (out / 'main.patched.bin').read_bytes() if (out / 'main.patched.bin').is_file() else None
            return r, fixups, patched

    def check_loader_invariants(self, fixups, patched):
        patch_off = int(fixups['PATCH_OFF'], 16)
        key_off = int(fixups['KEY_PAGE_OFF'], 16)
        key_sz = int(fixups['KEY_PAGE_SIZE'], 16)
        img_sz = int(fixups['IMAGE_SIZE'], 16)
        file_len = int(fixups['FILE_IMAGE_LEN'], 16)
        back_off = int(fixups['BACK_OFF'], 16) if 'BACK_OFF' in fixups else 0
        back_len = int(fixups['BACK_LEN'], 16) if 'BACK_LEN' in fixups else 0
        self.assertLess(patch_off, 0)
        self.assertEqual(patch_off % 0x4000, 0)
        self.assertEqual(file_len % 0x4000, 0)
        self.assertEqual(key_off % 0x4000, 0)
        self.assertEqual(key_sz, 0x4000)
        self.assertLessEqual(key_off + key_sz, img_sz)
        self.assertGreaterEqual(len(patched), file_len + back_len)
        front_len = ((len(patched) - back_len - file_len) + 0x3FFF) & ~0x3FFF
        self.assertLessEqual(front_len, -patch_off)
        if back_off or back_len:
            self.assertGreater(back_len, 0)
            self.assertEqual(back_off % 0x4000, 0)
            self.assertEqual(back_len % 0x4000, 0)
            self.assertGreaterEqual(back_off, key_off + key_sz)
            self.assertEqual(back_off + back_len, img_sz)

    def test_bloodstained_geometry_rewrites_and_reruns_cleanly(self):
        # Bloodstained 1.60 geometry: 132.14 MB text, 200.72 MB image, 39.11 MB bss -> BACK_OFF = 0xefe0000.
        # Put enough x18 sites in front (> 1200 sites -> > 52 KB stubs) to exceed pass 1's 64 KB FRONT
        # and exercise the automatic DM_PATCH_FRONT rerun, plus the exact 0x6f0002c gap site and a back site.
        front_block = [ADD_X18] * 1400 + [RET]
        funcs = {
            0x1000: front_block,
            0x6f0002c: [ADD_X18, RET],
            0x7400000: [ADD_X18, RET],
            0x8420000: [ADD_X18, RET],
        }
        nso_bytes = make_two_nso(0x8424000, 0x4480000, 0x14000, 0x271c000, funcs)
        r, fixups, patched = self.run_patch(nso_bytes)
        self.assertEqual(r.returncode, 0, r.stdout[-400:] + '\n' + r.stderr[-400:])
        self.assertIn('rewriting again with', r.stdout)
        self.check_loader_invariants(fixups, patched)
        patch_off = int(fixups['PATCH_OFF'], 16)
        back_off = int(fixups['BACK_OFF'], 16)
        back_len = int(fixups['BACK_LEN'], 16)
        self.assertLess(patch_off, -0x10000)
        self.assertEqual(back_off, 0xefe0000)
        self.assertGreater(back_len, 0)
        # Verify patched branch targets at 0x1000, 0x6f0002c, 0x7400000 land in front and 0x8420000 lands in back.
        for addr in (0x1000, 0x6f0002c, 0x7400000):
            tgt = decode_b_target(addr, struct.unpack_from('<I', patched, addr)[0])
            self.assertIsNotNone(tgt, hex(addr))
            self.assertTrue(patch_off <= tgt < 0, f'{addr:#x} -> {tgt:#x} not in front [{patch_off:#x}, 0)')
        tgt_back = decode_b_target(0x8420000, struct.unpack_from('<I', patched, 0x8420000)[0])
        self.assertIsNotNone(tgt_back)
        self.assertTrue(back_off <= tgt_back < back_off + back_len,
                        f'0x8420000 -> {tgt_back:#x} not in back [{back_off:#x}, {back_off + back_len:#x})')

    def test_two_with_no_back_sites_omits_back_fixups(self):
        # A TWO module whose rewrite sites all sit in front must not emit BACK_OFF with BACK_LEN=0 (loader.c rejects it).
        funcs = {0x1000: [ADD_X18, RET], 0x6f0002c: [ADD_X18, RET]}
        nso_bytes = make_two_nso(0x8424000, 0x4480000, 0x14000, 0x271c000, funcs)
        r, fixups, patched = self.run_patch(nso_bytes)
        self.assertEqual(r.returncode, 0, r.stdout[-400:] + '\n' + r.stderr[-400:])
        self.check_loader_invariants(fixups, patched)
        self.assertNotIn('BACK_OFF', fixups)
        self.assertNotIn('BACK_LEN', fixups)


if __name__ == '__main__':
    unittest.main()
