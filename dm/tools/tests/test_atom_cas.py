"""ATOM.CAS and ATOMS.CAS become a compare-and-swap with Rb as the comparator and Rb+1 as the new value, using synthetic shaders only.

Left out, Minecraft Dungeons II's spin lock around its brightest-pixel write never got the lock and the GPU hung (#1001).
Needs the translator and spirv-dis:
  DMSH_TEST_XLATE=$PWD/dm/gfx/tools/dmsh_xlate_bin/dmsh_xlate python3 -m unittest discover -s dm/tools/tests -p test_atom_cas.py -v
No game inputs are used.
"""
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
TABLE = (ROOT / 'dm/third_party/ryujinx/src/Ryujinx.Graphics.Shader/Decoders/InstTable.cs').read_text()
EXPECTED, NEW = 0x11, 0x22


def base(name):                                                 # by emitter, since MOV's register, immediate and constant forms share one InstName
    match = re.search(r'Add\("([01x]{64})", InstName\.\w+,\s*InstEmit\.' + name + r',', TABLE)
    assert match, f'{name} is not in InstTable.cs'
    return int(match[1].replace('x', '0'), 2)


def mov(rd, value):
    return base('Mov32i') | (value << 20) | (7 << 16) | (15 << 12) | rd


def mov_c(rd, offset):                                          # MOV Rd, c[0][offset]
    return base('MovC') | (15 << 39) | ((offset // 4) << 20) | (7 << 16) | rd


def shader(*insts):
    insts = [mov(4, EXPECTED), mov(5, NEW), *insts, base('Exit') | (7 << 16) | 15]
    words = []
    for i, inst in enumerate(insts):
        if i % 3 == 0: words.append(0)                          # Maxwell scheduling word
        words.append(inst)
    return struct.pack('<%dQ' % len(words), *words)


@unittest.skipUnless(os.environ.get('DMSH_TEST_XLATE') and shutil.which('spirv-dis'), 'set DMSH_TEST_XLATE to the offline translator (and have spirv-dis)')
class AtomCas(unittest.TestCase):
    def cas(self, code, shared=0):
        """The OpAtomicCompareExchange lines of the translated shader"""
        with tempfile.TemporaryDirectory(prefix='atom_cas_') as d:
            work = Path(d); (work / 'k.bin').write_bytes(code)
            job = dict(key='k', stage='cs', code=str(work / 'k.bin'), local=[8, 8, 1], shared=shared, ssbo_align=16, debug=False)
            (work / 'jobs.json').write_text(json.dumps([job]))
            r = subprocess.run([os.environ['DMSH_TEST_XLATE'], str(work / 'jobs.json'), d], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            dis = subprocess.run(['spirv-dis', str(work / 'k.spv')], capture_output=True, text=True, check=True).stdout
            return [line for line in dis.splitlines() if 'OpAtomicCompareExchange' in line]

    def test_global(self):                                      # ATOM.CAS.E R0, [R2], R4 with R2:R3 a storage buffer's address
        lines = self.cas(shader(mov_c(2, 0x310), mov_c(3, 0x314), base('AtomCas') | (1 << 48) | (4 << 20) | (7 << 16) | (2 << 8)))
        self.assertEqual(len(lines), 1, lines)
        self.assertTrue(lines[0].endswith(f'%uint_{NEW} %uint_{EXPECTED}'), lines)   # Value, then Comparator

    def test_shared(self):                                      # ATOMS.CAS R0, [R2 + 3 * 4], R4
        lines = self.cas(shader(mov(2, 0), base('AtomsCas') | (3 << 30) | (4 << 20) | (7 << 16) | (2 << 8)), shared=32)
        self.assertEqual(len(lines), 1, lines)
        self.assertTrue(lines[0].endswith(f'%uint_{NEW} %uint_{EXPECTED}'), lines)

    def test_64_bit_is_left_out(self):
        self.assertEqual(self.cas(shader(mov_c(2, 0x310), mov_c(3, 0x314), base('AtomCas') | (1 << 49) | (1 << 48) | (4 << 20) | (7 << 16) | (2 << 8))), [])


if __name__ == '__main__':
    unittest.main()
