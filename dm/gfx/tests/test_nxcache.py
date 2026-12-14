"""Synthetic shadercache.nx fixtures; no game bytes. NVN records cross zlib block boundaries."""
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/tools/fuzz'))
import fuzz_shader_split as fixture
from ssr_nxcache import framing, records

ss = fixture.ss
BLOCK = 32768


def cache(data, version=13):
    blocks = [data[i:i + BLOCK] for i in range(0, len(data), BLOCK)]
    out = bytearray(struct.pack('<II', version, len(blocks)))
    for block in blocks:
        compressed = zlib.compress(block)
        out += struct.pack('<I', len(compressed))
        if version == 28:
            out += struct.pack('<I', len(block))
        out += compressed
    return bytes(out)


def record(stage):
    control, code = fixture.stage(stage)
    return struct.pack('<4I', len(control), len(code), 0, 0) + code + control


VS, PS = record(0x0461), record(0x1462)
STREAM = bytes(BLOCK - 200) + VS + PS + PS


class ShaderCache(unittest.TestCase):
    def test_records_cross_blocks_and_deduplicate(self):
        for version, width in ((13, 4), (28, 8)):
            with self.subTest(version=version):
                blob = cache(STREAM, version)
                self.assertEqual(framing(blob, version, struct.unpack_from('<I', blob, 4)[0]), width)
                found = records(ss, blob, '/shadercache.nx')
                self.assertEqual(len(found), 3)
                self.assertEqual(len(ss.uniq_keys(found)), 2)
                self.assertEqual({r[1] for r in found}, {'vs', 'ps'})
                self.assertTrue(all(r[0].startswith('/shadercache.nx#NXBLK@0x') for r in found))

    def test_dispatch_only_named_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'shadercache.nx'
            p.write_bytes(cache(STREAM))
            rel, shaders, pairs, trees = ss.scan_file_in((str(p), p.name))
            self.assertEqual((rel, len(shaders), pairs, trees), ('shadercache.nx', 2, set(), {}))
            other = Path(tmp) / 'other.nx'
            other.write_bytes(cache(STREAM))
            self.assertFalse(any(r.takes(ss._SS, str(other), other.name, other.read_bytes()[:16], (str(other), other.name))
                                 for r in ss.shader_readers.READERS if r.name == 'nxcache'))

    def test_corrupt_file_is_not_silently_skipped(self):
        blob = cache(STREAM)
        self.assertIsNone(framing(blob[:-1], 13, struct.unpack_from('<I', blob, 4)[0]))
        with self.assertRaisesRegex(SystemExit, 'do not fill the file'):
            records(ss, blob[:-1], '/shadercache.nx')
        with self.assertRaisesRegex(SystemExit, 'no NVN records'):
            records(ss, cache(b'only assets'), '/shadercache.nx')
        block = zlib.compress(b'only assets')
        wrong_raw = struct.pack('<IIII', 28, 1, len(block), 999) + block
        with self.assertRaisesRegex(SystemExit, 'expected 999'):
            records(ss, wrong_raw, '/shadercache.nx')
        with self.assertRaisesRegex(SystemExit, 'exactly one complete zlib stream'):
            records(ss, struct.pack('<III', 13, 1, len(block) + 1) + block + b'X', '/shadercache.nx')


if __name__ == '__main__':
    unittest.main()
