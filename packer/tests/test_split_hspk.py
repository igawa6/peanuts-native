"""HSPK shader packages and NSGZ shader blobs (Sega's Fenrir engine): the split's reader ssr_hspk.py (a loose HSPK file by its magic, an HSPK archive entry through
scan_blob) and the main reader ssr_nsgz_main.py. No game data: the packages are built here from made-up one-shader BNSH files."""
import contextlib
import gzip
import io
import struct
import tempfile
import unittest
from pathlib import Path

from test_unity_text_glslc import ss
import ssr_nsgz_main


def stage(sph_type, n):
    """(control section, code area) of one stage (test_split_targeted.py's), with n in an instruction word so each n is another shader"""
    code = bytearray(ss.GFX_MAGIC + bytes(0x2c)); code += struct.pack('<I', sph_type) + bytes(0x4c); code += bytes.fromhex('0f00000000000000') * 7 + struct.pack('<Q', n)
    ctl = bytearray(0x880); ctl[:4] = ss.CTL_MAGIC; struct.pack_into('<I', ctl, 0x20, 0x880); struct.pack_into('<I', ctl, 0x704, len(code))
    return bytes(ctl), bytes(code)


def bnsh(slot, n):
    """A BNSH of one variation with one stage: slot 0 vertex, slot 4 pixel"""
    ctl, code = stage(0x0461 if slot == 0 else 0x1462, n)
    d = bytearray(0x300); d[:8] = b'BNSH\0\0\0\0'; d[0x60:0x64] = b'grsc'
    struct.pack_into('<IQ', d, 0x7c, 1, 0x100); struct.pack_into('<Q', d, 0x110, 0x140)
    struct.pack_into('<Q', d, 0x148 + 8 * slot, 0x200)
    at = len(d); d += ctl + code
    struct.pack_into('<QQII', d, 0x208, at, at + len(ctl), len(code), len(ctl))
    struct.pack_into('<I', d, 0x1c, len(d))
    return bytes(d)


def nsgz(b):
    """An NSGZ blob: 'NSGZ' + 4 spaces, u32 stored length, u32 0, then the gzip stream, padded to 16"""
    z = gzip.compress(b, mtime=0)
    d = b'NSGZ    ' + struct.pack('<II', len(z), 0) + z
    return d + bytes(-len(d) % 16)


def hspk(name, vs, ps, vs_index, ps_index, *more):
    """An HSPK package: technique name with vertex shaders vs and pixel shaders ps (their n) and the variants' blob indexes of each stage; more: other techniques,
    each (name, vs, ps, vs_index, ps_index)"""
    techs = ((name, vs, ps, vs_index, ps_index),) + more
    data = bytearray(0x10)   # KSPP data: version, technique count, technique table
    struct.pack_into('<IIQ', data, 0, 4, len(techs), 0x10)
    table = len(data); data += bytes(0x40 * len(techs))
    for t, (name, vs, ps, vs_index, ps_index) in enumerate(techs):
        tech = table + 0x40 * t
        stages = len(data); data += bytes(0x80)
        name_at = len(data); data += name.encode() + bytes(16 - len(name) % 16)
        struct.pack_into('<Q', data, tech + 8, name_at); struct.pack_into('<IQ', data, tech + 20, 2, stages)
        for s, (st, ns, index) in enumerate(((1, vs, vs_index), (2, ps, ps_index))):
            idx = len(data); data += struct.pack(f'<{len(index)}I', *index) + bytes(-4 * len(index) % 16)
            blobs = len(data); data += bytes(0x40 * len(ns))
            for i, n in enumerate(ns):
                at = len(data); data += nsgz(bnsh(0 if st == 1 else 4, n))
                struct.pack_into('<I', data, blobs + 0x40 * i, at); struct.pack_into('<Q', data, blobs + 0x40 * i + 0x10, at)
            struct.pack_into('<IIIIQQ', data, stages + 0x40 * s, st, 0, len(index), len(ns), idx, blobs)
    kspk = b'KSPK' + struct.pack('<II', 0, 0x20) + bytes(0x14)
    kspp = b'KSPP' + struct.pack('<II', len(data), 0x20) + bytes(0x14) + bytes(data)
    return b'HSPK' + struct.pack('<II', len(kspk) + len(kspp), 0x20) + bytes(0x14) + kspk + kspp


class Hspk(unittest.TestCase):
    PKG = hspk('tech_a', (1, 2), (3, 4), (0, 1, 1, 0), (0, 0, 1, 0))   # variants (0, 0), (1, 0), (1, 1) and (0, 0) again: three pairs

    def test_a_loose_package(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / 'shaders.hsg'
            p.write_bytes(self.PKG)
            _, keys, pairs, extra = ss.scan_file((str(p), p.name))
            self.assertEqual(extra, {})
            self.assertEqual(sorted((v[0], v[1]) for v in keys.values()),
                             [('/shaders.hsg#HSPK#tech_a#var0', 'ps'), ('/shaders.hsg#HSPK#tech_a#var0', 'vs'), ('/shaders.hsg#HSPK#tech_a#var1', 'vs'),
                              ('/shaders.hsg#HSPK#tech_a#var2', 'ps')])
            self.assertEqual(len(pairs), 3)
            p.write_bytes(self.PKG[:-0x100])   # the last blob cut short
            self.assertEqual(ss.scan_file((str(p), p.name))[3][0], 'unreadable')

    def scan(self, d):
        """scan_file of d as a loose file: (labels and stages of its keys, its pairs, what it printed)"""
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / 'shaders.hsg'
            p.write_bytes(d)
            with contextlib.redirect_stdout(io.StringIO()) as said:
                _, keys, pairs, extra = ss.scan_file((str(p), p.name))
            self.assertEqual(extra, {})
            return sorted((v[0], v[1]) for v in keys.values()), pairs, said.getvalue()

    def test_two_techniques_of_one_name(self):
        keys, pairs, said = self.scan(hspk('tech_a', (1,), (3,), (0,), (0,), ('tech_a', (2,), (4,), (0,), (0,))))
        self.assertEqual(keys, [(f'/shaders.hsg#HSPK#tech_a#var{n}', st) for n in range(2) for st in ('ps', 'vs')])   # the second technique's pair is kept too
        self.assertEqual((len(pairs), said), (2, ''))

    def test_blobs_no_variant_names_are_counted(self):
        keys, pairs, said = self.scan(hspk('tech_a', (1, 2), (3, 4), (0, 0), (0, 0)))   # only blob 0 of each stage is named
        self.assertEqual((keys, len(pairs)), ([('/shaders.hsg#HSPK#tech_a#var0', 'ps'), ('/shaders.hsg#HSPK#tech_a#var0', 'vs')], 1))
        self.assertEqual(said, 'hspk: /shaders.hsg: 1 vertex and 1 pixel blob(s) that no variant names, left out (first: tech_a vs 1)\n')
        self.assertEqual(self.scan(self.PKG)[2], '')   # every blob named: no line

    def test_a_damaged_package_stops_its_file(self):
        empty_chunk = self.PKG[:0x24] + bytes(8) + self.PKG[0x2c:]   # a chunk of length 0 before KSPP: the walk would not move on
        far_blob = hspk('tech_b', (1,), (3,), (0, 1), (0, 0))   # a variant names a vertex blob past the one there is
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / 'shaders.hsg'
            for d in (empty_chunk, far_blob):
                p.write_bytes(d)
                self.assertEqual(ss.scan_file((str(p), p.name))[3][0], 'unreadable')

    def test_a_package_in_an_archive(self):
        out = []
        ss.scan_blob(self.PKG, '/data.cpk/shaders.hsg', out)
        self.assertEqual([(w, st) for w, st, _, _ in out],
                         [(f'/data.cpk/shaders.hsg#HSPK#tech_a#var{n}', st) for n in range(3) for st in ('vs', 'ps')])

    def test_another_blob_takes_the_old_path(self):
        out = []
        ss.scan_blob(bnsh(0, 5), '/data.cpk/plain.bnsh', out)
        self.assertEqual([(w, st) for w, st, _, _ in out], [('/data.cpk/plain.bnsh#BNSH@0x0#var0', 'vs')])

    def test_nsgz_blobs_in_main(self):
        img = bytearray(0x40)
        at = []
        for slot, n in ((0, 1), (4, 2), (0, 3), (4, 4)):
            at.append(len(img)); img += nsgz(bnsh(slot, n)); img += bytes(-len(img) % 0x100)
        img += b'NSGZ    ' + struct.pack('<II', 8, 0) + bytes(16)   # not a gzip stream: left out
        got = [(w, st) for w, st, _, _ in ssr_nsgz_main.scan_main(ss._SS, bytes(img), 'main')]
        plain = [(f'main#NSGZ@{o:x}', st) for o, st in zip(at, ('vs', 'ps', 'vs', 'ps'))]
        var = [(plain[i][0] + '#var', st) for i in (0, 2) for st in ('vs', 'ps')]   # each vertex shader with the pixel shader after it, under the vertex shader's label
        self.assertEqual(got, var + plain)   # the pairs first, then the plain labels
        self.assertEqual(ssr_nsgz_main.scan_main(ss._SS, bytes(4096), 'main'), [])


if __name__ == '__main__':
    unittest.main()
