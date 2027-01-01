# new file (LINKDATA with its index inside, DEAD OR ALIVE Xtreme 3 Scarlet's .lnk archives)
"""shader_split: LINKDATA archives. Three Houses' DATA1.bin is read through the index beside it (DATA0.bin) and its entries reach kt_shaders as they are stored;
DEAD OR ALIVE Xtreme 3 Scarlet's data_NN.lnk carries its index inside, and its compressed entries are inflated from their 0x10-aligned chunks (kt_lnk) first. No game files needed."""
import io
import os
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'packer'))
_had = os.environ.get('DM_GAME'); os.environ['DM_GAME'] = '0100199023B2E000'   # shader_split loads a profile at import; other tests expect no default game
import shader_split as ss
if _had is None: del os.environ['DM_GAME']
else: os.environ['DM_GAME'] = _had


def lnk_chunks(data, plain_from=None):
    """data as .lnk chunks: 16 KB each, a u32 0x8000 | the zlib stream's length, or the plain length from chunk plain_from on, each padded to 0x10"""
    out = b''
    for k, o in enumerate(range(0, len(data), 0x4000)):
        c = data[o:o + 0x4000]
        body, u = (c, len(c)) if plain_from is not None and k >= plain_from else (zlib.compress(c), None)
        out += struct.pack('<I', u if u is not None else 0x8000 | len(body)) + body
        out += bytes(-len(out) & 0xf)
    return out


def archive(blobs):
    """[(stored bytes, inflated length, compressed)] → (the entries' bytes laid out at 0x800, their 32-byte entries)"""
    data, ents = b'', []
    for stored, n, comp in blobs:
        ents.append((len(data), n, len(stored), comp)); data += stored + bytes(-len(stored) & 0x7ff)
    return data, ents


PAYLOAD = bytes(range(256)) * 160 + b'tail'   # 40,964 bytes: two full chunks and a short one


def sector_chunks(data):
    chunks = [zlib.compress(data[i:i + 32768]) for i in range(0, len(data), 32768)]
    return struct.pack('<I', len(data)) + b''.join(struct.pack('<I', len(c)) + c for c in chunks) + bytes(4)


def sector_archive(blobs):
    index, data = [], b''
    for stored, n in blobs:
        index.append(struct.pack('<QII', 1 + len(data) // 256, len(stored), n))
        data += stored + bytes(-len(stored) & 255)
    return (struct.pack('<4I', 0x77df9, len(index), 256, 0) + b''.join(index)).ljust(256, bytes(1)) + data


class Linkdata(unittest.TestCase):
    def scan(self, path, rel):
        seen = []
        real = ss.kt_shaders
        ss.kt_shaders = lambda d, label, out: seen.append((label, bytes(d)))
        try:
            for job in ss.linkdata_jobs(path, rel, parts=2) or []: ss.linkdata_shaders(job[0], job[1], job[2], [])
        finally: ss.kt_shaders = real
        return seen

    def test_sector_streams(self):
        inflate = ss.shader_readers.ssr_linkdata.inflate_sectors
        for n in (1, 32767, 32768, 32769, 65536, 65537):
            with self.subTest(n=n):
                plain = b'x' * n
                data = sector_chunks(plain)
                self.assertEqual(inflate(data, n), plain)
                self.assertIsNone(inflate(data, n + 1))
                for bad in (data[:-1], data[:-4], data + b'x', data[:4] + bytes(4) + data[8:],
                            data[:4] + b'\xff' * 4 + data[8:], data[:8] + bytes(2) + data[10:]):
                    self.assertIsNone(inflate(bad, n))

    def test_sector_block_boundaries(self):
        inflate = ss.shader_readers.ssr_linkdata.inflate_sectors
        def chunk(z): return struct.pack('<I', len(z)) + z
        z = zlib.compress(b'a')
        for n, body in ((1, chunk(z + z)), (1, chunk(z[:-1])), (1, chunk(z) * 2),
                        (1, chunk(zlib.compress(bytes(1 << 20)))), (2, chunk(z)), (2, chunk(z) * 2),
                        (32769, chunk(z) + chunk(zlib.compress(bytes(32768))))):
            self.assertIsNone(inflate(struct.pack('<I', n) + body + bytes(4), n))

    def test_sector_archive(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / 'LINKDATA_A.BIN'
            p.write_bytes(sector_archive([(PAYLOAD, 0), (b'', 0), (b'\1' * 4, 0x01010101), (sector_chunks(PAYLOAD), len(PAYLOAD))]))
            expected = [('/a#0', PAYLOAD), ('/a#3', PAYLOAD)]
            self.assertEqual(self.scan(str(p), 'a'), expected)
            with mock.patch.object(ss, 'SPOOL', 16):
                self.assertEqual(self.scan(str(p), 'a'), expected)
                class Direct(io.BytesIO):
                    copies_on_fileno = True
                    def fileno(self): raise AssertionError('would copy the whole archive')
                data = p.read_bytes()
                with mock.patch.object(ss, 'open', lambda *args: Direct(data)):
                    self.assertEqual(self.scan(str(p), 'a'), expected)

    def test_sector_g2s(self):
        from test_split_stream import G2S_A
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / 'LINKDATA_PATCH_000.BIN'
            plain = bytes(32749) + G2S_A   # the first GLSLC magic crosses a block boundary
            p.write_bytes(sector_archive([(b'', 0), (sector_chunks(plain), len(plain))]))
            jobs, files = ss.scan_jobs([(str(p), p.name)])
            self.assertEqual(files, [])
            keys = {k: v for job in jobs for k, v in ss.scan_file(job)[1].items()}
            self.assertEqual(sorted(row[1] for row in keys.values()), ['ps', 'vs'])
            self.assertTrue(all(row[0].startswith('/' + p.name + '#1#GLSLC@') for row in keys.values()))
            with mock.patch.object(ss, 'map_sources', return_value=[]):
                self.assertEqual(ss.scan_jobs([(str(p), p.name)], want=set()), ([], []))

    def test_sector_blob(self):
        # The BNSH probe in scan_blob looks up the decoded header in a table of byte strings.
        plain = b'BNSH' + bytes(120)
        data = ss.shader_readers.ssr_linkdata.inflate_sectors(sector_chunks(plain), len(plain))
        self.assertIsInstance(data, bytes)
        found = []
        ss.kt_shaders(data, '/empty', found)
        self.assertEqual(found, [])

    def test_sector_index(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / 'LINKDATA.bin'
            data = sector_archive([(b'raw', 0), (b'abcd', 0)])
            def change(at, fmt, *values):
                buf = bytearray(data); struct.pack_into(fmt, buf, at, *values); p.write_bytes(buf)
                return ss.linkdata_entries(str(p))
            for at in (0, 8, 12): self.assertIsNone(change(at, '<I', 99))
            for count in (0, 0xffffffff):
                with self.assertRaisesRegex(SystemExit, 'LINKDATA index'): change(4, '<I', count)
            for row in ((0, 1, 0), (1, 1, 0), (2, 257, 0), (1 << 50, 1, 0), (2, 0, 1),
                        (2, 4, 0x01010101), (2, 12, 1), (2, 40, 0xffffffff)):
                with self.subTest(row=row), self.assertRaisesRegex(SystemExit, 'LINKDATA'): change(32, '<QII', *row)
            p.write_bytes(sector_archive([(bytes(24), 1)]))
            with self.assertRaisesRegex(SystemExit, 'entry 0 does not inflate'): self.scan(str(p), 'bad')

    def test_kt_lnk(self):
        self.assertEqual(ss.kt_lnk(lnk_chunks(PAYLOAD), len(PAYLOAD)), PAYLOAD)
        self.assertEqual(ss.kt_lnk(lnk_chunks(PAYLOAD, plain_from=2), len(PAYLOAD)), PAYLOAD)   # the last chunk stored plain, as data_00.lnk entry 3709's
        self.assertEqual(ss.kt_lnk(lnk_chunks(b'x' * 0x4000, plain_from=0), 0x4000), b'x' * 0x4000)   # a whole plain chunk: the u32 0x4000, bit 15 clear
        self.assertIsNone(ss.kt_lnk(lnk_chunks(PAYLOAD)[:-40], len(PAYLOAD)))   # cut short
        self.assertIsNone(ss.kt_lnk(lnk_chunks(PAYLOAD), len(PAYLOAD) + 1))   # fewer bytes than the entry says
        bad = bytearray(lnk_chunks(PAYLOAD)); bad[8] ^= 0xff
        self.assertIsNone(ss.kt_lnk(bytes(bad), len(PAYLOAD)))   # a broken zlib stream

    def test_lnk_archive(self):
        with tempfile.TemporaryDirectory() as t:
            data, ents = archive([(lnk_chunks(PAYLOAD, plain_from=2), len(PAYLOAD), 1), (b'plain entry', 11, 0), (b'', 0, 0)])
            head = 32 + 32 * len(ents); head += -head & 0x7ff
            ents = [(off + head, n, s, c) for off, n, s, c in ents]
            body = b''.join(struct.pack('<QQQQ', *e) for e in ents)
            p = os.path.join(t, 'data_00.lnk')
            size = head + len(data)
            with open(p, 'wb') as f: f.write(b'b000\0\0\0\0' + struct.pack('<QQQ', len(ents), size, 0x800) + body + bytes(head - 32 - len(body)) + data)
            self.assertEqual(ss.lnk_entries(p), ents)
            self.assertEqual(self.scan(p, '00/data_00.lnk'), [('/00/data_00.lnk#0', PAYLOAD), ('/00/data_00.lnk#1', b'plain entry')])
            with open(p, 'ab') as f: f.write(b'x')
            self.assertIsNone(ss.lnk_entries(p))   # the size in the header no longer matches
            self.assertIsNone(ss.linkdata_jobs(p, '00/data_00.lnk'))
            q = os.path.join(t, 'data_00.bin')
            os.rename(p, q); self.assertIsNone(ss.lnk_entries(q))   # not a .lnk

    def test_index_beside(self):
        stored = zlib.compress(PAYLOAD)
        with tempfile.TemporaryDirectory() as t:
            data, ents = archive([(stored, len(PAYLOAD), 1), (b'plain entry', 11, 0), (b'', 0, 0)])
            with open(os.path.join(t, 'DATA1.bin'), 'wb') as f: f.write(data)
            with open(os.path.join(t, 'DATA0.bin'), 'wb') as f: f.write(b''.join(struct.pack('<QQQQ', *e) for e in ents) + b'part')   # a partial entry at the end is not read
            self.assertEqual(self.scan(os.path.join(t, 'DATA1.bin'), 'DATA1.bin'), [('/DATA1.bin#0', stored), ('/DATA1.bin#1', b'plain entry')])   # as stored: kt_shaders inflates
            with open(os.path.join(t, 'DATA0.bin'), 'wb'): pass
            self.assertEqual(ss.linkdata_jobs(os.path.join(t, 'DATA1.bin'), 'DATA1.bin'), [])   # an empty index plans no job, and the file is scanned whole


if __name__ == '__main__':
    unittest.main()
