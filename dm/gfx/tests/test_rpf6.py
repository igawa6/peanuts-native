"""RAGE RPF6 archives (Red Dead Redemption): rgxd effect programs found by their zstd members, without game data."""
from pathlib import Path
import os
import struct
import sys
import tempfile
import unittest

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


if __name__ == '__main__':
    unittest.main()
