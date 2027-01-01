"""The Nmpl engine's NMPL_NVN shader records (Village in the Shade, Disgaea 7): the split's reader ssr_nmpl.py."""
import struct
import tempfile
import unittest
from pathlib import Path

from test_unity_text_glslc import ss
import ssr_nmpl   # shader_split puts packer/formats on the path


def record(sph):
    """One NMPL_NVN record: the header's offsets and lengths at +0x14 .. +0x24, a 0x880-byte control section, then the code area (header + SPH word 0)."""
    oc, nctl, ncode = 0x40, 0x880, 0x40
    d = bytearray(oc + nctl + ncode)
    d[:16] = b'NMPL_NVN\xc1\x1cSHADER'
    struct.pack_into('<5I', d, 0x14, oc, oc + nctl, 0, nctl, ncode)
    d[oc:oc + 4] = ss.CTL_MAGIC
    struct.pack_into('<I', d, oc + 0x20, nctl)
    struct.pack_into('<I', d, oc + 0x704, ncode)
    d[oc + nctl:oc + nctl + 4] = ss.GFX_MAGIC
    struct.pack_into('<I', d, oc + nctl + 0x30, sph)
    return bytes(d)


class Nmpl(unittest.TestCase):
    def test_records_in_an_archive(self):
        blob = b'FAFULLFS' + bytes(0x18) + record(0x400) + record(0x1400) + b'NMPL_NVN not a shader'
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / 'shader_1_00.dat'
            p.write_bytes(blob)
            _, keys, _, extra = ss.scan_file((str(p), p.name))
            self.assertEqual(extra, {})
            self.assertEqual(sorted((v[0], v[1]) for v in keys.values()),
                             [('/shader_1_00.dat#NMPL@0x20', 'vs'), ('/shader_1_00.dat#NMPL@0x920', 'ps')])
            p.write_bytes(blob[:0x920 + 0x500])   # the second record cut short
            self.assertEqual(ss.scan_file((str(p), p.name))[3][0], 'unreadable')

    def test_records_in_the_engine_nro(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / 'NmplDLL.nro'
            p.write_bytes(bytes(0x10) + b'NRO0' + bytes(0xc) + record(0x400))   # the NRO's magic past the 16 bytes the readers see: taken by name
            _, keys, _, extra = ss.scan_file((str(p), p.name))
            self.assertEqual(extra, {})
            self.assertEqual([(v[0], v[1]) for v in keys.values()], [('/NmplDLL.nro#NMPL@0x20', 'vs')])
            p.write_bytes(bytes(0x10) + b'NRO0' + bytes(0x100))   # another game's NRO: given back to the whole-file scan, which finds nothing
            self.assertEqual(ss.scan_file((str(p), p.name))[1], {})

    def test_records_in_loose_files(self):
        """The archives' members as RomFS files of their own: a .fxdat by its magic, whatever its name; a .fad and a .fpd by name, as they have no magic"""
        for name, head in (('nmplFxShader.fxdat', b'NMPL_FX_SHADER02'), ('renamed.bin', b'NMPL_FX_SHADER02'), ('AnmDat.fad', b'\x6d' + bytes(15)), ('EFS.FPD', b'\x6b' + bytes(15))):
            with self.subTest(name), tempfile.TemporaryDirectory() as directory:
                p = Path(directory) / name
                p.write_bytes(head + bytes(0x10) + record(0x400) + record(0x1400))
                _, keys, _, extra = ss.scan_file((str(p), p.name))
                self.assertEqual(extra, {})
                self.assertEqual(sorted((v[0], v[1]) for v in keys.values()), [(f'/{name}#NMPL@0x20', 'vs'), (f'/{name}#NMPL@0x920', 'ps')])

    def test_loose_files_without_a_record_are_given_back(self):
        for name, head in (('a.fxdat', b'NMPL_FX_SHADER02'), ('a.fad', b'\x6d' + bytes(15)), ('a.fpd', b'\x6b' + bytes(15))):
            for body in (bytes(0x100), bytes(0x10) + b'NMPL_NVN not a shader' + bytes(0x40)):
                with self.subTest(name, body=len(body)), tempfile.TemporaryDirectory() as directory:
                    p = Path(directory) / name
                    p.write_bytes(head + body)
                    args, found = (str(p), name), []
                    self.assertTrue(ssr_nmpl.takes(ss._SS, str(p), name, head, args))
                    self.assertIsNone(ssr_nmpl.scan(ss._SS, str(p), name, head, args, found, {}))
                    self.assertEqual(found, [])
                    self.assertEqual(ss.scan_file(args)[1], {})


if __name__ == '__main__':
    unittest.main()
