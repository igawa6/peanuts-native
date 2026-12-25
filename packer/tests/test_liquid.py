"""Liquid Engine .dat/.idx/.str archives (ssr_liquid): header validation, claimed files, job planning, raw and zstd shader members, and bad wrappers left out. Synthetic bytes only."""
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'formats'))
_had = os.environ.get('DM_GAME'); os.environ['DM_GAME'] = '0100000000010000'
import shader_split as split
import ssr_liquid as liquid
if _had is None: del os.environ['DM_GAME']
else: os.environ['DM_GAME'] = _had

ss = split._SS


def wrapper(code, ctl, magic=0xcdbe5660, ver=4):
    return struct.pack('<IIQQIII', magic, ver, 0, 0, 0, len(code), 0) + code + ctl


def control(code):
    ctl = bytearray(0x880)
    ctl[:4] = split.CTL_MAGIC
    struct.pack_into('<I', ctl, 0x20, 0x880)
    struct.pack_into('<I', ctl, 0x704, len(code))
    return bytes(ctl)


def write_triple(td, entries):
    st = bytearray(liquid.MAGIC + struct.pack('<Q', len(entries)))
    ix = bytearray(liquid.MAGIC + struct.pack('<Q', len(entries)))
    dat = bytearray()
    for id_, name, raw, compressed in entries:
        b = name.encode()
        st += struct.pack('<II', id_, len(b)) + b
        body = raw
        stored = len(raw)
        if compressed:
            body = split.zstd_mod().compress(raw); stored = len(body)
        off = len(dat); dat += body
        ix += struct.pack('<IQQQB', id_, stored, len(raw), off, 0)
    base = Path(td) / 'common'
    Path(str(base) + '.str').write_bytes(st)
    Path(str(base) + '.idx').write_bytes(ix)
    Path(str(base) + '.dat').write_bytes(dat)
    return str(base) + '.dat'


class TestLiquid(unittest.TestCase):
    def setUp(self):
        self._stage, self._check = split.glslc_stage, split.check
        split.glslc_stage = lambda ctl, code: 'ps'
        split.check = lambda label, st, ctl, code: None
        self.addCleanup(lambda: (setattr(split, 'glslc_stage', self._stage), setattr(split, 'check', self._check)))

    def test_jobs_claim_triple_and_scan_raw_and_zstd(self):
        code = split.GFX_MAGIC + b'CODE' * 4
        ctl = control(code)
        with tempfile.TemporaryDirectory() as td:
            raw = wrapper(code, ctl)
            dat = write_triple(td, [(1, 'a.ps_5_0', raw, False), (2, 'b.ps_5_0', raw, True), (3, 'notes.txt', b'x', False)])
            jobs, claimed = liquid.jobs(ss, [(dat, 'common.dat'), (dat[:-4] + '.idx', 'common.idx'), (dat[:-4] + '.str', 'common.str')])
            self.assertEqual(claimed, {dat, dat[:-4] + '.idx', dat[:-4] + '.str'})
            self.assertEqual([(p, r, j) for p, r, j in jobs], [(dat, 'common.dat', (liquid.JOB,))])
            found = []
            liquid.liquid_shaders(ss, dat, 'common.dat', found)
            self.assertEqual([(w, st, len(c), code) for w, st, c, _ in found], [
                ('/common.dat#LIQUID/a.ps_5_0', 'ps', len(ctl), code),
                ('/common.dat#LIQUID/b.ps_5_0', 'ps', len(ctl), code)])
            again = []
            liquid.scan(ss, dat, 'common.dat', b'', (dat, 'common.dat', (liquid.JOB,)), again, None)
            self.assertEqual([(w, st) for w, st, _, _ in again], [('/common.dat#LIQUID/a.ps_5_0', 'ps'), ('/common.dat#LIQUID/b.ps_5_0', 'ps')])

    def test_bad_wrapper_and_triple_are_left_out(self):
        code = split.GFX_MAGIC + b'CODE' * 4
        ctl = control(code)
        with tempfile.TemporaryDirectory() as td:
            dat = write_triple(td, [(1, 'bad.ps_5_0', wrapper(code, ctl, magic=0x12345678), False)])
            found = []
            liquid.liquid_shaders(ss, dat, 'common.dat', found)
            self.assertEqual(found, [])
            self.assertIsNone(liquid._names(str(Path(td) / 'missing')))
            Path(str(Path(td) / 'broken.idx')).write_bytes(liquid.MAGIC)
            Path(str(Path(td) / 'broken.str')).write_bytes(liquid.MAGIC)
            self.assertIsNone(liquid._names(str(Path(td) / 'broken')))
            jobs, claimed = liquid.jobs(ss, [(str(Path(td) / 'broken.dat'), 'broken.dat')])
            self.assertEqual((jobs, claimed), ([], set()))


if __name__ == '__main__':
    unittest.main()
