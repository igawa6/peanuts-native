"""Synthetic VooFoo .vfs archive for ssr_voofoo. No game files needed."""
import os
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_had = os.environ.get('DM_GAME')
os.environ['DM_GAME'] = '01007BB017812000'  # shader_split requires an existing profile at import
import shader_split as split
if _had is None: del os.environ['DM_GAME']
else: os.environ['DM_GAME'] = _had

CTL = bytes.fromhex('34127698')
GFX = bytes.fromhex('78563412')
VS_WORD = 0x0461    # SPH word 0: type 1 (vertex)
PS_WORD = 0x1461    # SPH word 0: type 5 (pixel)


def record(nctl, ncode, sph_word, extra_ctl=0, embedded_ctl_at=None):
    """One shader record as the .vfs holds it: [total][control length][control][extra][code length][code][pad]"""
    ctl, code = bytearray(nctl), bytearray(ncode)
    ctl[:4] = CTL
    struct.pack_into('<I', ctl, 0x20, nctl)
    struct.pack_into('<I', ctl, 0x704, ncode)
    code[:4] = GFX
    struct.pack_into('<I', code, 0x30, sph_word)
    if embedded_ctl_at is not None: code[embedded_ctl_at:embedded_ctl_at + 4] = CTL   # a false control magic inside a code area
    total = nctl + extra_ctl + ncode + 0xC
    return (struct.pack('<2I', total, nctl + extra_ctl) + bytes(ctl) + bytes(extra_ctl) +
            struct.pack('<I', ncode) + bytes(code) + bytes(4))


def vfs(members):
    """A .vfs: u32 count, one 24-byte record per member, then the zlib streams"""
    table, data = b'', b''
    for m in members:
        z = zlib.compress(m)
        table += struct.pack('<6I', 0, 0, len(data), len(m), len(z), 0)
        data += z
    return struct.pack('<I', len(members)) + table + data


def good(raw):
    return vfs([record(0x880, 0x100, VS_WORD),
                record(0x8A0, 0x120, PS_WORD, embedded_ctl_at=0x40),
                b'not a shader member ' * 0x200])


class VooFoo(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def path(self, name, data):
        p = Path(self.dir.name) / name
        p.write_bytes(data)
        return str(p), name

    def test_shader_records_taken(self):
        rel, uniq, pairs, trees = split.scan_file(self.path('game.vfs', good(None)))
        self.assertEqual(sorted(e[1] for e in uniq.values()), ['ps', 'vs'])
        self.assertEqual(len(uniq), 2)

    def test_control_section_longer_than_0x880(self):
        p = self.path('game.vfs', vfs([record(0x8A0, 0x120, PS_WORD)]))
        _, uniq, _, _ = split.scan_file(p)
        self.assertEqual([e[1] for e in uniq.values()], ['ps'])
        self.assertTrue(all(e[2][:4] == CTL and len(e[2]) == 0x8A0 for e in uniq.values()))

    def test_a_table_that_does_not_hold_together_is_given_back(self):
        data = bytearray(good(None))
        struct.pack_into('<I', data, 4 + 24 + 8, 1)   # the second member's B is not cumulative
        self.assertEqual(split.scan_file(self.path('broken.vfs', bytes(data)))[1], {})
        data = bytearray(good(None))
        struct.pack_into('<I', data, 4 + 20, 1)       # the first record's sixth word is not 0
        self.assertEqual(split.scan_file(self.path('broken.vfs', bytes(data)))[1], {})

    def test_a_0x400_longer_control_block_is_taken(self):
        p = self.path('game.vfs', vfs([record(0x880, 0x100, PS_WORD, extra_ctl=0x400)]))
        _, uniq, _, _ = split.scan_file(p)
        self.assertEqual([e[1] for e in uniq.values()], ['ps'])
        self.assertTrue(all(e[2][:4] == CTL and len(e[2]) == 0x880 + 0x400 for e in uniq.values()))

    def test_another_control_length_difference_is_left_out(self):
        p = self.path('game.vfs', vfs([record(0x880, 0x100, PS_WORD, extra_ctl=0x200),
                                       record(0x880, 0x100, VS_WORD)]))
        _, uniq, _, _ = split.scan_file(p)
        self.assertEqual([e[1] for e in uniq.values()], ['vs'])

    def test_not_a_vfs_name(self):
        self.assertEqual(split.scan_file(self.path('game.bin', good(None)))[1], {})


if __name__ == '__main__':
    unittest.main()
