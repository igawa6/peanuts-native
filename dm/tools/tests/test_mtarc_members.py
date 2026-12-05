"""MT Framework ARC v7 readers: zlib-wrapped and raw-DEFLATE member payloads."""
import ast
from pathlib import Path
import struct
import unittest
import zlib

TOOLS = Path(__file__).resolve().parents[1]
TREE = ast.parse((TOOLS.parent / 'gfx/tools/shader_split.py').read_text())
FN = next(n for n in TREE.body if isinstance(n, ast.FunctionDef) and n.name == 'mtarc_members')
scope = {'struct': struct, 'zlib': zlib}
exec(compile(ast.Module(body=[FN], type_ignores=[]), str(TOOLS.parent / 'gfx/tools/shader_split.py'), 'exec'), scope)


def archive(path_size, payload, raw_deflate=False):
    if raw_deflate:
        c = zlib.compressobj(level=9, wbits=-zlib.MAX_WBITS)
        packed = c.compress(payload) + c.flush()
    else:
        packed = zlib.compress(payload)
    stride = path_size + 16
    data_off = 8 + stride
    out = bytearray(data_off + len(packed))
    out[:4] = b'ARC\0'
    struct.pack_into('<HH', out, 4, 7, 1)
    out[8:8 + len(b'fixture/shader.spk')] = b'fixture/shader.spk'
    struct.pack_into('<4I', out, 8 + path_size, 0, len(packed), len(payload), data_off)
    out[data_off:] = packed
    return bytes(out)


class MtArcDeflate(unittest.TestCase):
    def test_zlib_wrapped_member(self):
        payload = b'SPK\0' + bytes(range(64))
        for width in (64, 128):
            with self.subTest(path_size=width):
                rows = list(scope['mtarc_members'](archive(width, payload), 'fixture.arc'))
                self.assertEqual(rows, [('fixture/shader.spk', payload)])

    def test_raw_deflate_member(self):
        payload = b'SPK\0' + bytes(range(64))
        for width in (64, 128):
            with self.subTest(path_size=width):
                rows = list(scope['mtarc_members'](archive(width, payload, raw_deflate=True), 'fixture.arc'))
                self.assertEqual(rows, [('fixture/shader.spk', payload)])


if __name__ == '__main__': unittest.main()
