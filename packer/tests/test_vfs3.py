# new file (the Level-5 VFS3 reader in shader_split.py, GitHub PR #230)
"""Synthetic VFS3 archives in Level-5's and Falcom's layouts. No game files needed."""
import io
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_had = os.environ.get('DM_GAME')
os.environ['DM_GAME'] = '01007BB017812000'  # shader_split requires an existing profile at import
import shader_split as split
if _had is None: del os.environ['DM_GAME']
else: os.environ['DM_GAME'] = _had
import ssr_vfs3   # on the path through shader_split


def fixture(offset=0):
    data = b'shader member with repeated data' * 512
    z = split.zstd_mod()
    compressed = z.compress(data, options={z.CompressionParameter.content_size_flag: 0, z.CompressionParameter.checksum_flag: 0})
    header = int.from_bytes(compressed[6:9], 'little')
    assert compressed[:5] == b'\x28\xb5\x2f\xfd\0' and header & 7 == 5 and header >> 3 == len(compressed) - 9
    body = compressed[9:]; name = b'sample.vfxo'
    archive = bytearray(split.VFS3 + struct.pack('<I', 1) + struct.pack('<IiiiIII', 0, 0, -1, -1, 0, 0, 1))
    archive += struct.pack('<IQQQIIIhh', 1, offset, len(body), len(data), 0, 0, 0, 3, -1)
    base = (len(archive) + 24 + 15) & ~15; chunks = base + len(body); dictionaries = chunks + 12; names = dictionaries + 8
    archive += struct.pack('<QQQ', chunks, dictionaries, names); archive += bytes(base - len(archive)) + body
    archive += struct.pack('<IIiII', 8, 4, len(body), 0, 0) + struct.pack('<II', 1, len(name)) + name + struct.pack('<II', 1, 0)
    return io.BytesIO(archive), data


def falcom_fixture(codec=ssr_vfs3.FALCOM_ZSTD, grow=0, parent=0, spare=0):
    """Falcom's layout. Folders: the root (no name), 'shaders' and 'sub' in it. Files by ID: 0 'b.shd' stored, 1 'a.shd' a compressed block then a stored one,
    2 'c.bin' (no shader), 3 'sub/d.SHD'; the records are not in the order of the IDs. codec, grow (bytes more than stored) and parent (of 'shaders'): faults;
    spare: bytes between the index and the payload's aligned start are not 0"""
    z = split.zstd_mod()
    head = b'compressed part of the shader ' * 300; tail = b'stored tail block'
    compressed = z.compress(head, options={z.CompressionParameter.content_size_flag: 0, z.CompressionParameter.checksum_flag: 0})
    assert compressed[:5] == b'\x28\xb5\x2f\xfd\0' and int.from_bytes(compressed[6:9], 'little') & 7 == 5
    body = compressed[9:]
    a, b, c, d = head + tail, b'stored shader', b'other member', b'nested shader'
    folders = [(0, 0, -1, 1, 1, -1, 0), (0, 1, parent, 2, 1, 0, 3), (0, 2, 1, -1, 0, 3, 1)]
    payload = body + tail + b + c + d; stored_a = len(body) + len(tail)
    at_c = stored_a + len(b); at_d = at_c + len(c)
    records = [(0, stored_a, len(a), 0, 1, codec, 1), (at_c, len(c), len(c), 0, 2, 32, 1), (stored_a, len(b), len(b), 0, 0, 32, 1), (at_d, len(d) + grow, len(d) + grow, 0, 3, 32, 2)]
    archive = bytearray(split.VFS3 + struct.pack('<I', len(folders)) + b''.join(struct.pack('<7i', *r) for r in folders))
    archive += struct.pack('<I', len(records)) + b''.join(struct.pack('<QQQIIII', *r) for r in records)
    base = (len(archive) + 16 + 15) & ~15
    table = b''.join(struct.pack('<I', len(x)) + x for x in (b'', struct.pack('<ii', len(body), -len(tail)), b'', b''))
    chunks = base + len(payload); names = chunks + 4 + len(table)
    archive += struct.pack('<QQ', chunks, names); archive += bytes([spare]) * (base - len(archive)) + payload
    archive += struct.pack('<I', len(table)) + table
    for strings in ((b'b.shd', b'a.shd', b'c.bin', b'd.SHD'), (b'', b'shaders', b'sub')):
        archive += struct.pack('<I', len(strings)) + b''.join(struct.pack('<I', len(x)) + x for x in strings)
    return io.BytesIO(archive), [('shaders/a.shd', a), ('shaders/b.shd', b), ('shaders/sub/d.SHD', d)]


class Vfs3Falcom(unittest.TestCase):
    def members(self, archive):
        layout = ssr_vfs3.falcom_layout(archive)
        self.assertIsNotNone(layout)
        return list(ssr_vfs3.falcom_members(split, archive, 'data.vfs', layout))

    def test_members_by_path(self):
        for spare in (0, 0xff):
            archive, want = falcom_fixture(spare=spare)
            self.assertEqual(self.members(archive), want)

    def test_faults_are_red(self):
        for fault, why in (({'codec': 3}, 'member metadata'), ({'grow': 1}, 'member range'), ({'parent': 2}, 'folder parents'), ({'parent': 9}, 'folder parents')):
            with self.subTest(fault), self.assertRaisesRegex(SystemExit, why):
                self.members(falcom_fixture(**fault)[0])

    def test_level5_layout_is_not_taken(self):
        for archive, data in (fixture(), fixture(1)):
            self.assertIsNone(ssr_vfs3.falcom_layout(archive))
        self.assertIsNone(ssr_vfs3.falcom_layout(io.BytesIO(split.VFS3 + bytes(4))))   # cut short: vfs3_members says so

    def test_the_split_reads_both_layouts(self):
        """scan_file, the split's own job for a RomFS file: Falcom's members take the stage their output says, Level-5's must have their extension's"""
        stage = 'ps'
        def shaders(data, label): return [(f'{label}#GLSLC@0x0', stage, bytes(0x900), data)]
        with tempfile.TemporaryDirectory() as d, mock.patch.object(split, 'glslc_shaders', shaders):
            def scan(archive):
                p = os.path.join(d, 'data.vfs'); Path(p).write_bytes(archive.getvalue())
                return split.scan_file((p, 'data.vfs'))
            rel, keys, _, extra = scan(falcom_fixture()[0])
            self.assertEqual((rel, extra), ('data.vfs', {}))
            self.assertEqual([v[0] for v in keys.values()], [f'/data.vfs/shaders/{n}#GLSLC@0x0' for n in ('a.shd', 'b.shd', 'sub/d.SHD')])
            self.assertRegex(str(scan(fixture()[0])[3]), 'stage mismatch')   # sample.vfxo is a vertex shader's name
            stage = 'vs'; rel, keys, _, extra = scan(fixture()[0])
            self.assertEqual((rel, [v[0] for v in keys.values()], extra), ('data.vfs', ['/data.vfs/sample.vfxo#GLSLC@0x0'], {}))


class Vfs3(unittest.TestCase):
    def test_compressed_member(self):
        archive, data = fixture()
        self.assertEqual(list(split.vfs3_members(archive, 'example.vfs')), [('sample.vfxo', data)])

    def test_member_crossing_index(self):
        archive, _ = fixture(1)
        with self.assertRaisesRegex(SystemExit, 'member range'):
            list(split.vfs3_members(archive, 'example.vfs'))
