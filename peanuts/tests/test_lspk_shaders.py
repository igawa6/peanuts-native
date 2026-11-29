"""Exercise the Larian v13 splitter with synthetic containers."""
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "dm"
sys.path[:0] = [str(TOOLS / "tools"), str(TOOLS / "gfx/tools")]
import lspk_shaders as lspk
import lz4.block


class LarianShaders(unittest.TestCase):
    def test_unrelated_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "unrelated.pak"
            path.write_bytes(bytes(64))
            self.assertFalse(lspk.scan(str(path), path.name, [], None))

    def test_linked_program(self):
        stage = bytearray(0x48)
        stage[:4] = lspk._GLSLC
        struct.pack_into("<I", stage, 0x44, len(stage))
        payload = struct.pack(">I", len(stage) | 0x80000000) + zlib.compress(stage)
        index = lspk._ENTRY.pack(b"Shaders/test.bshd", 0, len(payload), 0, 0, 0, 0)
        packed = struct.pack("<I",1) + lz4.block.compress(index, store_size=False)
        header = struct.pack("<IIIH",13,len(payload),len(packed),1).ljust(32,b"\x00") + struct.pack("<I4s",40,b"LSPK")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.pak"
            path.write_bytes(payload + packed + header)
            records = []
            def parse(blob, label, need):
                self.assertEqual(blob, stage)
                return [(label,"cs",b"control",b"code")]
            self.assertTrue(lspk.scan(str(path),path.name,records,parse))
            self.assertEqual(len(records),1)
            self.assertEqual(records[0][1:],("cs",b"control",b"code"))


if __name__ == "__main__":
    unittest.main()
