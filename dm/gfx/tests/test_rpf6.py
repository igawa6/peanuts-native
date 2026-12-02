"""RAGE RPF6 archives (Red Dead Redemption): rgxd effect programs found by their zstd members, without game data."""
from pathlib import Path
import os
import struct
import sys
import tempfile
import unittest
import zlib
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import shader_split as split
from test_sumo import shader


def record(stage):
    ctl, code = shader(stage)
    return split.RGXD_REC + struct.pack('<II', len(code), len(ctl)) + code + ctl


class Rpf6(unittest.TestCase):
    def test_programs_from_rgxd_members_only(self):
        z = split.zstd_mod()
        effect = split.RGXD + b'\0' * 64 + record('vs') + b'gWorld\0' + record('ps')
        other = b'not an effect' + record('vs')   # a member that is not rgxd: left alone
        d = split.RPF6 + b'\0' * 60 + z.compress(other) + b'\x28\xb5\x2f\xfd broken' + z.compress(effect)
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, 'shaders.rpf')
            Path(p).write_bytes(d)
            found = []
            split.rpf6_shaders(p, 'shaders.rpf', found)
        self.assertEqual(sorted(s for _, s, _, _ in found), ['ps', 'vs'])
        self.assertTrue(all(label.startswith('/shaders.rpf#ZSTD@') and '#RGXD@' in label for label, *_ in found))


class Pkd(unittest.TestCase):
    """Double Eleven packs (d11extra/langselect.pkdswitch): zlib members back to back after a 12-byte header; GLSLC outputs among them"""
    def pack(self, members, count=None):
        return split.PKD + struct.pack('<I', len(members) if count is None else count) + b''.join(members)

    def test_members_with_glslc_outputs_only(self):
        font, vs, ps = zlib.compress(b'BMF font'), zlib.compress(split.RGXD_REC + b'vs output'), zlib.compress(split.RGXD_REC + b'ps output')
        seen = []
        with mock.patch.object(split, 'glslc_shaders', side_effect=lambda m, label, need: seen.append((label, bytes(m), need)) or [label]):
            found = split.pkd_shaders(self.pack([font, vs, ps]), 'd11extra/langselect.pkdswitch')
        self.assertEqual(seen, [(f'/d11extra/langselect.pkdswitch#ZLIB@{12 + len(font):#x}', split.RGXD_REC + b'vs output', False),
                                (f'/d11extra/langselect.pkdswitch#ZLIB@{12 + len(font) + len(vs):#x}', split.RGXD_REC + b'ps output', False)])
        self.assertEqual(len(found), 2)

    def test_broken_member_stops_the_pack(self):
        vs = zlib.compress(split.RGXD_REC + b'vs output')
        with mock.patch.object(split, 'glslc_shaders', side_effect=lambda m, label, need: [label]), mock.patch.object(split, 'red') as red:
            found = split.pkd_shaders(self.pack([b'not zlib', vs]), 'x.pkdswitch')
            self.assertEqual(found, []); red.assert_called_once()
            found = split.pkd_shaders(self.pack([vs[:-4]], count=1), 'x.pkdswitch')   # cut short
            self.assertEqual(found, [])


if __name__ == '__main__':
    unittest.main()
