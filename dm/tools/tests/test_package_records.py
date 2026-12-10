"""The split package's records read back by their header lengths (shader_split.py package_record, dmsh_build.py record_index and job_for):
a code area holding the control magic or the 'BTCDBTCD' separator is one record as written (Hellblade: Senua's Sacrifice's key
6c9f0eb4cc741366 has the control magic in its code area, and the split stopped on it). And bigant_shaders takes a blob only when its
records pair most of its control sections: 3 coincidental pairings among that game's main's 31 loose control sections are not the
format (raw_shaders pairs all 31). No game files needed."""
import ast
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/gfx/tools'))
_had = os.environ.get('DM_GAME'); os.environ['DM_GAME'] = '010044500CF8E000'   # shader_split loads a profile at import
import shader_split as ss
if _had is None: del os.environ['DM_GAME']
else: os.environ['DM_GAME'] = _had


def ctl(code_len, seed=0):
    c = bytearray(0x880); c[:4] = ss.CTL_MAGIC
    struct.pack_into('<I', c, 0x20, 0x880)
    struct.pack_into('<2I', c, 0x700, code_len, code_len)   # c1 empty, at the code area's end
    c[0x100] = seed
    return bytes(c)


def code(seed=0):
    """A vertex code area holding both magics the old readers cut at"""
    d = bytearray(0x100); d[:4] = ss.GFX_MAGIC
    struct.pack_into('<I', d, 0x30, 1 << 10 | 1)   # SPH word 0: vertex
    d[0x40:0x44] = ss.CTL_MAGIC; d[0x50:0x58] = b'BTCDBTCD'; d[0x60] = seed
    return bytes(d)


def dmsh_fns(*names):
    """dmsh_build.py's functions by name, as vk_android_build.py borrows them (the file runs as a script)"""
    tree = ast.parse((REPO / 'dm/gfx/tools/dmsh_build.py').read_text())
    fns = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    ns = {'os': os, 're': __import__('re'), 'mmap': __import__('mmap'), 'struct': struct,
          'dmsh_ampere': type('A', (), {'is_nvn2': staticmethod(lambda c: False)}),
          'vertex_ab': lambda *a: None, 'tf_layout': lambda *a: None, 'early_fragment_tests': lambda *a: False, 'FACTS': {}}
    exec(compile(ast.Module(body=[fns[n] for n in names], type_ignores=[]), 'dmsh_build.py', 'exec'), ns)
    return ns


class PackageRecords(unittest.TestCase):
    def test_magics_inside_a_record_round_trip(self):
        recs = [bytes(ss.package_record(ctl(0x100, 1), code(1))), ss.EMPTY_RECORD,
                bytes(ss.package_record(ctl(0x100, 2), code(2)))]
        self.assertIsNone(ss.record_problem(ctl(0x100), code()))
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, 'vs_data.bin'); Path(path).write_bytes(b''.join(recs))
            fd, offs = dmsh_fns('record_index')['record_index'](path)
            try:
                got = [os.pread(fd, offs[k + 1] - offs[k], offs[k]) for k in range(len(offs) - 1)]
            finally:
                os.close(fd)
            self.assertEqual(got, recs)
            job, c1 = dmsh_fns('job_for')['job_for']('k' * 16, 'vs_data.bin', recs[0], d)
            self.assertEqual(Path(job['code']).read_bytes(), code(1)[0x30:], 'the whole code area, magics and all')
            self.assertEqual(c1, b'')

    def test_a_package_without_header_lengths_is_cut_at_the_separators(self):
        recs = [b'BTCDBTCD' + b'\x01' * 40, b'BTCDBTCD' + b'\x02' * 7]
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, 'pkg.bin'); Path(path).write_bytes(b'header' + b''.join(recs))
            fd, offs = dmsh_fns('record_index')['record_index'](path)
            try:
                got = [os.pread(fd, offs[k + 1] - offs[k], offs[k]) for k in range(len(offs) - 1)]
            finally:
                os.close(fd)
            self.assertEqual(got, recs)


def bigant_blob(nctl, nrec):
    """Codes pooled first, then the control sections, then nrec records {code offset from the pool, control offset from the
    record's second word} (bigant_shaders)"""
    codes = b''.join(code(i) for i in range(nctl))
    ctls = b''.join(ctl(0x100, i) for i in range(nctl))
    recs = b''.join(struct.pack('<2I', 0x100 * i, 8 * nrec + len(codes) + 0x880 * i - (8 * i + 4)) for i in range(nrec))
    return recs + codes + ctls


class BigAnt(unittest.TestCase):
    def test_a_blob_pairing_its_control_sections_is_read(self):
        out = ss.bigant_shaders(bigant_blob(4, 4), 'blob')
        self.assertEqual([st for _, st, _, _ in out], ['vs'] * 4)

    def test_coincidental_pairings_are_not_the_format(self):
        self.assertEqual(ss.bigant_shaders(bigant_blob(4, 1), 'main'), [])


if __name__ == '__main__':
    unittest.main()
