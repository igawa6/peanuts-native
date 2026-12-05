"""Saber's shader caches (SnowRunner's .sdc files in shader.pak) and the zip members that carry them.
The caches are synthetic: entries of a 0x20-byte header, a 2200-byte control section whose +0x20 says 2176, and a
code area of one SPH word, in both container layouts (the compiled cache and the prebuild files). The zip cases
check that a stored member with extra bytes after its data (SnowRunner) is read as plain data, and that a chunk
chain (Star Fox's data.zip) still goes to viper_zip_member. No game files needed."""
import io
import os
import struct
import sys
import unittest
import zipfile
import zlib
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/gfx/tools'))
_had = os.environ.get('DM_GAME'); os.environ['DM_GAME'] = '0100620012D6E000'   # shader_split loads a profile at import (any existing one); other tests expect no default
import shader_split as ss
if _had is None: del os.environ['DM_GAME']
else: os.environ['DM_GAME'] = _had

NCTL, NCTL_OWN, NCODE = 2200, 2176, 0x80
SPH_VS, SPH_PS = 0x02060461, 0x00065462   # SPH word 0 at code +0x30 of a vertex and a pixel shader


def entry(sph, tag=0):
    ctl = bytearray(NCTL)
    ctl[:4] = ss.CTL_MAGIC
    struct.pack_into('<I', ctl, 0x20, NCTL_OWN)
    struct.pack_into('<I', ctl, 0x704, NCODE)
    ctl[0x800] = tag   # makes the entries differ
    code = bytearray(NCODE)
    code[:4] = ss.GFX_MAGIC
    struct.pack_into('<I', code, 0x30, sph)
    head = struct.pack('<8I', 0x20, 0, NCTL, 0, NCODE, 0, 0x20 + NCTL, 0)
    return head + bytes(ctl) + bytes(code)


def compiled_cache(body):
    packed = zlib.compress(body, 1)   # level 1 writes the 78 01 header the game's files have
    return struct.pack('<3I', ss.SDC_CACHE_VERSION, len(packed), len(body)) + packed


def prebuild_cache(*bodies):
    packed, index = b''.join(zlib.compress(b, 1) for b in bodies), bytes(24)
    return struct.pack('<4I', len(bodies), len(index), len(packed), 1) + index + packed


class SdcShaders(unittest.TestCase):
    BODY = b'\x03\0\0\0' + entry(SPH_VS, 1) + b'\x01\0\0\0' + entry(SPH_PS, 2)

    def stages(self, data):
        return [st for _, st, _, _ in ss.sdc_shaders(data, 'x.sdc')]

    def test_compiled_cache(self):
        self.assertEqual(self.stages(compiled_cache(self.BODY)), ['vs', 'ps'])

    def test_prebuild_file(self):
        self.assertEqual(self.stages(prebuild_cache(self.BODY)), ['vs', 'ps'])

    def test_prebuild_file_holds_a_stream_per_effect(self):
        self.assertEqual(self.stages(prebuild_cache(entry(SPH_VS, 1), entry(SPH_PS, 2))), ['vs', 'ps'])

    def test_control_section_keeps_the_headers_length(self):
        (_, _, ctl, code), = ss.sdc_shaders(compiled_cache(entry(SPH_VS)), 'x.sdc')
        self.assertEqual((len(ctl), len(code)), (NCTL, NCODE))

    def test_other_files_are_not_caches(self):
        self.assertIsNone(ss.sdc_shaders(b'PK\x03\x04' + bytes(64), 'x.bin'))
        self.assertIsNone(ss.sdc_shaders(compiled_cache(self.BODY)[:-1], 'x.sdc'))

    def test_magic_inside_code_is_not_an_entry(self):
        body = bytearray(entry(SPH_VS))
        body[0x20 + NCTL + 0x40:0x20 + NCTL + 0x44] = ss.CTL_MAGIC
        self.assertEqual(self.stages(compiled_cache(bytes(body))), ['vs'])


class ZipMember(unittest.TestCase):
    @staticmethod
    def archive(stored, file_data, crc_of):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w', zipfile.ZIP_STORED) as z:
            z.writestr('m', stored)
        z = zipfile.ZipFile(buf)
        info = z.getinfo('m')
        info.file_size, info.CRC = len(file_data), zlib.crc32(crc_of)   # what the directory of such a pak says
        return z

    def test_stored_data_with_extra_bytes_is_plain(self):
        data = os.urandom(100)
        z = self.archive(data + bytes(8), data, data)
        z.getinfo('m').compress_size = 108
        with mock.patch.object(ss, 'SABER_PAK', True):   # the gate: only a profile with saber_pak on reads these members whole
            self.assertEqual(ss.zip_member(z, 'm'), data)

    def test_chunk_chain_still_goes_to_viper(self):
        data = os.urandom(100)
        chain = struct.pack('<I', 100) + data   # a chunk as long as what is left is stored raw
        z = self.archive(chain, data, data)
        self.assertEqual(ss.zip_member(z, 'm'), data)


if __name__ == '__main__':
    unittest.main()
