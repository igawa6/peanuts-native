"""Keen Games' shader package (shader_split.py ksp_shader, ksp_main): a member is u32 code area length, u32 control length, the code area, the control section and nothing
else; a zip of such members linked into a module is found by its end record, and its shaders are programs of one stage ('#KSP' in SINGLE_STAGE). Synthetic bytes only."""
import contextlib
import io
import struct
import unittest
import zipfile

from dm.tools.tests.test_split_gzip import ss

CODE_LEN = 0x80


def member():
    """A compute member: a code area with no header, then a 0x880-byte control section with the code area's length at +0x704 and a thread group at +0x748"""
    c = bytearray(0x880); c[:4] = ss.CTL_MAGIC; struct.pack_into('<I', c, 0x704, CODE_LEN); struct.pack_into('<3I', c, 0x748, 32, 32, 1)
    code = bytearray(CODE_LEN); struct.pack_into('<Q', code, 0, 0x001c4400e00007f0)
    return struct.pack('<2I', CODE_LEN, len(c)) + bytes(code) + bytes(c)


def package(names):
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w', zipfile.ZIP_DEFLATED) as z:
        for n in names: z.writestr(n, member())
    return b.getvalue()


class KeenShaderPackage(unittest.TestCase):
    def test_member(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            got = ss.ksp_shader(member(), 'm')
        self.assertEqual([(k, st) for k, st, _, _ in got], [('m#KSP', 'cs')])
        self.assertEqual((len(got[0][2]), len(got[0][3])), (0x880, CODE_LEN))
        self.assertNotIn('[RED]', out.getvalue())

    def test_not_a_member(self):
        self.assertEqual(ss.ksp_shader(member() + b'\0', 'm'), [])        # the two lengths do not make up the whole member
        self.assertEqual(ss.ksp_shader(b'\0' * 64, 'm'), [])

    def test_zip_in_a_module(self):
        z = package(['copy.cso.nvn', 'clear.cso.nvn'])
        img = b'\x1f' * 0x1234 + z + b'\x2e' * 0x321                       # the zip is not at an aligned offset, and bytes follow it
        with contextlib.redirect_stdout(io.StringIO()) as out:
            got = ss.ksp_main(img, 'main')
        self.assertEqual([k for k, _, _, _ in got], ['main@0x1234/copy.cso.nvn#KSP', 'main@0x1234/clear.cso.nvn#KSP'])
        self.assertNotIn('[RED]', out.getvalue())

    def test_zip_of_other_files_and_stray_end_records(self):
        b = io.BytesIO()
        with zipfile.ZipFile(b, 'w') as z: z.writestr('readme.txt', 'not a shader')
        self.assertEqual(ss.ksp_main(b'PK\x05\x06' + b'\0' * 40 + b.getvalue() + b'PK\x05\x06', 'main'), [])

    def test_single_stage(self):
        self.assertIn('#KSP', ss.SINGLE_STAGE)


if __name__ == '__main__':
    unittest.main()
