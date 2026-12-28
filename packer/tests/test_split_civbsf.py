"""Firaxis' CIVBSF shader bundles (ssr_civbsf.py): the shader table, a shader with pragma strings before its blob, and a table that does not read.
Synthetic bundles; no game files."""
import struct
import sys
import tempfile
import unittest
from pathlib import Path

from test_unity_text_glslc import ss

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'formats'))
import ssr_civbsf


def shader(sph_type):
    """(control, code) that glslc_stage and check accept: a graphics stage of the SPH's shader type (1 vertex, 5 pixel)"""
    nctl, ncode = 0x850, 0x40
    ctl, code = bytearray(nctl), bytearray(ncode)
    ctl[:4] = ss.CTL_MAGIC
    struct.pack_into('<I', ctl, 0x20, nctl)
    struct.pack_into('<I', ctl, 0x704, ncode)
    code[:4] = ss.GFX_MAGIC
    struct.pack_into('<I', code, 0x30, sph_type << 10 | 1)
    return bytes(ctl), bytes(code)


def civbsf(shaders):
    """A bundle of [(name, pragma strings, control, code)]: the header, table 0 at 0x90 (0x50-byte records), then each shader's pragmas, blob and data"""
    table = 0x90
    out = bytearray(table + 0x50 * len(shaders))
    for i, (name, pragmas, ctl, code) in enumerate(shaders):
        first = len(out)
        out += b''.join(p + b'\0' for p in pragmas)
        blob = len(out)
        data = blob + 16 + len(name) + 1
        out += struct.pack('<QQ', data, 16 + len(code) + len(ctl)) + name + b'\0'
        out += struct.pack('<4I', ssr_civbsf.DATA, len(code), len(ctl), 0) + code + ctl
        struct.pack_into('<3Q', out, table + i * 0x50, first, blob, blob + 16)
    out[:8] = b'CIVBSF\0\0'
    struct.pack_into('<I', out, 0xC, len(out))
    struct.pack_into('<Q', out, 0x20, table)
    struct.pack_into('<I', out, 0x68, len(shaders))
    return bytes(out)


class Civbsf(unittest.TestCase):
    def test_table(self):
        vs, ps = shader(1), shader(5)
        d = civbsf([(b'VS_ScreenTri', [], *vs), (b'PS_CopyDepth_1x', [b'Sony_pragma', b'PSSL_target_output_format(target 0 FMT_32_R)'], *ps)])
        self.assertEqual(ssr_civbsf.shaders(d), [(0, 'VS_ScreenTri', *vs), (1, 'PS_CopyDepth_1x', *ps)])
        with self.assertRaises(ValueError): ssr_civbsf.shaders(d[:-1])                     # the size at +0xC no longer the file's
        bad = bytearray(d); struct.pack_into('<I', bad, len(d) - len(ps[0]) - len(ps[1]) - 16, 0)
        with self.assertRaises(ValueError): ssr_civbsf.shaders(bytes(bad))                  # a data header without 0xff00ff00

    def test_scan_finds_single_stage_shaders(self):
        d = civbsf([(b'VS_ScreenTri', [], *shader(1)), (b'PS_Bloom', [b'Sony_pragma'], *shader(5))])
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / 'ShaderAutoGen_Linux_NVN_FinalRelease.bs'
            p.write_bytes(d)
            _, keys, pairs, _ = ss.scan_file((str(p), p.name))
        self.assertEqual(sorted((e[0], e[1]) for e in keys.values()),
                         [(f'/{p.name}#CIVBSF@0:VS_ScreenTri', 'vs'), (f'/{p.name}#CIVBSF@1:PS_Bloom', 'ps')])
        self.assertEqual(pairs, set())   # stages bound per draw: paired later by separable_pairs, whose SINGLE_STAGE names the tag
        self.assertIn('#CIVBSF@', ss.SINGLE_STAGE)


if __name__ == '__main__':
    unittest.main()
