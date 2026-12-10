"""PEANUTS: legacy PAK v3 (UE 4.3 to 4.15): version 4's index and FPakEntry, a 44-byte footer without the encrypted index flag, compression blocks from the file start.
Synthetic paks, no game files or keys."""
import hashlib
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'gfx/tools'))
import uepak


def fstr(s):
    b = s.encode() + b'\0'
    return struct.pack('<i', len(b)) + b


class PakV3(unittest.TestCase):
    def test_legacy_entries(self):
        for compressed in (False, True):
            with self.subTest(compressed=compressed):
                raw = b'LSLG-test-shader' * 64
                data = zlib.compress(raw) if compressed else raw
                off = 128
                head = 73 if compressed else 53
                entry = struct.pack('<qqqi', off, len(data), len(raw), int(compressed)) + hashlib.sha1(data).digest()
                if compressed:
                    start = head + off   # before version 5 the blocks are from the file start
                    entry += struct.pack('<iqq', 1, start, start + len(data))
                entry += struct.pack('<BI', 0, len(raw))
                body = bytes(off) + entry + data
                index = fstr('../../../') + struct.pack('<i', 1) + fstr('HellbladeGame/Content/test.uexp') + entry
                footer = struct.pack('<IIQQ', uepak.PAK_MAGIC, 3, len(body), len(index)) + hashlib.sha1(index).digest()
                self.assertEqual(len(footer), 44)
                with tempfile.TemporaryDirectory() as tmp:
                    p = Path(tmp) / 'HellbladeGame-Switch.pak'
                    p.write_bytes(body + index + footer)
                    with open(p, 'rb') as f:
                        enc, ioff, isz, _, ver = uepak.footer(f)
                    self.assertEqual((enc, ver, ioff, isz), (0, 3, len(body), len(index)))
                    self.assertTrue(uepak.inline_shaders(str(p)))
                    pak = uepak.Pak(str(p))
                    try:
                        self.assertEqual(pak.version, 3)
                        self.assertEqual(pak.count, 1)
                        self.assertEqual(pak.read('HellbladeGame/Content/test.uexp'), raw)
                    finally:
                        pak.f.close()


if __name__ == '__main__':
    unittest.main()
