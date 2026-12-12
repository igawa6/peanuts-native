"""PEANUTS: shader_split reads MT Framework shader packages ('SPK\\0') in both layouts (mtspk_shaders): the code area before its control section (The Great Ace
Attorney Chronicles, Resident Evil 6) and the control section before its code area with the engine's own bytes after the code (Resident Evil Revelations 2),
where the header's vertex and pixel counts are compared with what was found. mtarc_members with a head decompresses only the members that start with it.
Synthetic archives written from the layout in mtarc_members. No game files needed."""
import contextlib
import io
import os
import struct
import sys
import unittest
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/gfx/tools'))
_had = os.environ.get('DM_GAME'); os.environ['DM_GAME'] = '01007BB017812000'   # shader_split loads a profile at import; other tests expect no default game
import shader_split as ss
if _had is None: del os.environ['DM_GAME']
else: os.environ['DM_GAME'] = _had


def stage(sph_type, n):
    """(control section, code area) of one stage (test_split_targeted.py's), with n in an instruction word so each n is another shader"""
    code = bytearray(ss.GFX_MAGIC + bytes(0x2c)); code += struct.pack('<I', sph_type) + bytes(0x4c); code += bytes.fromhex('0f00000000000000') * 7 + struct.pack('<Q', n)
    ctl = bytearray(0x880); ctl[:4] = ss.CTL_MAGIC; struct.pack_into('<I', ctl, 0x20, 0x880); struct.pack_into('<I', ctl, 0x704, len(code))
    return bytes(ctl), bytes(code)


def vs(n): return stage(0x0461, n)
def ps(n): return stage(0x1462, n)


def arc(members, path_size=64):
    """An ARC v7 of (path, data, compressed) members, entries of path_size + 16 bytes"""
    table = bytearray(ss.MTARC + struct.pack('<HH', 7, len(members)))
    offset = len(table) + len(members) * (path_size + 16)
    payload = bytearray()
    for path, data, compress in members:
        stored = zlib.compress(data) if compress else data
        table += path.ljust(path_size, b'\0') + struct.pack('<4I', 0x12345678, len(stored), 0x40000000 | len(data), offset)
        offset += len(stored); payload += stored
    return bytes(table + payload)


def rev2_spk(counts):
    """A package in Revelations 2's layout: header (u16 counts at +0xa, +0xc, +0xe), then per shader its control section, its code area and 0x4c bytes of the engine's"""
    vctl, vcode = vs(1); pctl, pcode = ps(2)
    head = bytearray(ss.MTSPK + bytes(28)); struct.pack_into('<3H', head, 0xa, *counts)
    pad = bytes(0x4c)
    return bytes(head) + vctl + vcode + pad + pctl + pcode + pad, (len(head) + len(vctl), len(head) + len(vctl) + len(vcode) + len(pad) + len(pctl)), (vctl, vcode, pctl, pcode)


class MtFrameworkPackages(unittest.TestCase):
    def test_control_before_code(self):
        spk, (at_v, at_p), (vctl, vcode, pctl, pcode) = rev2_spk((1, 1, 1))
        a = arc([(b'other\\plain', b'not a package', True), (b'sc\\NX_64\\S0611', spk, True)])
        self.assertEqual(list(ss.mtarc_members(a, 'test.arc', ss.MTSPK)), [('sc/NX_64/S0611', spk)], 'only the package is decompressed whole')
        found, out = [], io.StringIO()
        with contextlib.redirect_stdout(out): ss.mtarc_shaders(a, 'test.arc', found)
        label = 'test.arc#sc/NX_64/S0611#MTSPK'
        self.assertEqual(found, [(f'{label}@{at_v:#x}', 'vs', vctl, vcode), (f'{label}@{at_p:#x}', 'ps', pctl, pcode)])
        self.assertNotIn('[RED]', out.getvalue())

    def test_header_counts_that_disagree_are_reported(self):
        spk, _, _ = rev2_spk((3, 3, 2))
        out = io.StringIO()
        with contextlib.redirect_stdout(out): found = list(ss.mtspk_shaders(spk, 'S0611'))
        self.assertEqual([st for _, st, _, _ in found], ['vs', 'ps'], 'the shaders found are kept')
        self.assertIn('[RED] S0611 SPK: 1 vertex and 1 pixel shaders found, the header says 3 and 2', out.getvalue())

    def test_code_before_control_is_unchanged(self):   # The Great Ace Attorney Chronicles' layout
        vctl, vcode = vs(1); pctl, pcode = ps(2)
        head = ss.MTSPK + bytes(28)
        spk = head + vcode + vctl + pcode + pctl
        found = list(ss.mtspk_shaders(spk, 'root'))
        self.assertEqual(found, [(f'root#MTSPK@{len(head):#x}', 'vs', vctl, vcode),
                                 (f'root#MTSPK@{len(head) + len(vcode) + len(vctl):#x}', 'ps', pctl, pcode)])


if __name__ == '__main__':
    unittest.main()
