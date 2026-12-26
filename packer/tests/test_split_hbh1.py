# the Level-5 HBH1 reader (Yo-kai Watch 4), ported from nxnative's test_split_hbh1.py
"""Synthetic HBH1 stage files in loose files and CRI CPK archives. No game data."""
import struct
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'packer'))
sys.path.insert(0, str(REPO / 'packer/fuzz'))
import fuzz_shader_split as fz
import cpk

ss = fz.ss


def utf_table(name, cols, rows):
    """A CRI @UTF table: every column stored per row, (column name, type) in cols."""
    size = {4: 4, 6: 8, 0xa: 4}
    strings = bytearray(b'<NULL>\0')
    def string(s):
        o = len(strings); strings.extend(s.encode() + b'\0'); return o
    name_at = string(name)
    col_bytes = b''.join(bytes([0x50 | t]) + struct.pack('>I', string(c)) for c, t in cols)
    width = sum(size[t] for _, t in cols)
    body = bytearray()
    for r in rows:
        for c, t in cols:
            body += struct.pack('>I', string(r[c])) if t == 0xa else struct.pack('>Q' if t == 6 else '>I', r[c])
    ro = 0x18 + len(col_bytes); so = ro + len(body)
    head = struct.pack('>HHIIIHHI', 1, ro, so, so + len(strings), name_at, len(cols), width, len(rows))
    t = head + col_bytes + bytes(body) + bytes(strings)
    return b'@UTF' + struct.pack('>I', len(t)) + t


def chunk(magic, table):
    return magic + b'\xff\0\0\0' + struct.pack('<I', len(table)) + bytes(4) + table


def cpk_file(files):
    """A stored CRI CPK with its TOC right after the header, as in Bayonetta 2 and Yo-kai Watch 4."""
    content = 0x2000
    data, at = bytearray(), {}
    for nm, b in files.items():
        at[nm] = content + len(data); data += b + bytes(-len(b) % 0x800)
    rows = [{'DirName': 'd', 'FileName': nm, 'FileSize': len(b), 'ExtractSize': len(b), 'FileOffset': at[nm] - 0x800}
            for nm, b in files.items()]
    toc_chunk = chunk(b'TOC ', utf_table('CpkTocInfo', [('DirName', 0xa), ('FileName', 0xa), ('FileSize', 4), ('ExtractSize', 4), ('FileOffset', 6)], rows))
    head = chunk(b'CPK ', utf_table('CpkHeader', [('ContentOffset', 6), ('TocOffset', 6)], [{'ContentOffset': content, 'TocOffset': 0x800}]))
    return bytes(head.ljust(0x800, b'\0') + toc_chunk).ljust(content, b'\0') + bytes(data)


def stage_file(stage):
    if stage == 'cs':   # headerless compute: instructions from +0, workgroup dimensions at control +0x748
        ctl = bytearray(fz.VS[0]); struct.pack_into('<3I', ctl, 0x748, 32, 1, 1)
        ctl, code = bytes(ctl), bytes(4) + bytes(fz.VS[1][4:])
    else:
        ctl, code = {'vs': fz.VS, 'ps': fz.PS, 'gs': fz.stage(0x1061)}[stage]
    nxgl = 0xa0
    code_at = 0x20
    ctl_at = code_at + len(code)
    block_end = ctl_at + len(ctl) + 8
    data = bytearray(nxgl + block_end + 0x10)
    data[:4] = b'HBH1'
    struct.pack_into('<2I', data, 0x24, nxgl, block_end)
    struct.pack_into('<4s5I', data, nxgl, b'NXGL', 1, code_at, len(code), ctl_at, len(ctl))
    data[nxgl + code_at:nxgl + ctl_at] = code
    data[nxgl + ctl_at:nxgl + ctl_at + len(ctl)] = ctl
    return data, bytes(ctl), bytes(code)


class Hbh1(unittest.TestCase):
    def test_loose_and_cpk_stages(self):
        keys = {}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, 'shader')
            for stage in ('vs', 'ps', 'gs', 'cs'):
                with self.subTest(stage=stage):
                    data, ctl, code = stage_file(stage)
                    path.write_bytes(data)
                    _, loose, pairs, _ = ss.scan_file_in((str(path), path.name))
                    key = ss.skey(ctl, code)
                    self.assertEqual({k: v[:4] for k, v in loose.items()}, {key: ('/shader#HBH1@0xa0', stage, ctl, code)})
                    self.assertEqual(pairs, set())
                    keys[key] = (stage, ctl, code)
        self.assertEqual({v[0] for v in keys.values()}, {'vs', 'ps', 'gs', 'cs'})
        self.assertIn('#HBH1@', ss.SINGLE_STAGE)

    def test_cpk_entry_stages(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp, 'shader.cpk')
            files = {}
            want = {}
            for i, stage in enumerate(('vs', 'ps', 'gs', 'cs')):
                data, ctl, code = stage_file(stage)
                files[f's{i}.bin'] = bytes(data)
                want[ss.skey(ctl, code)] = (stage, ctl, code)
            archive.write_bytes(cpk_file(files))
            found = []
            ss.cpk_shaders(str(archive), 'shader.cpk', cpk.files(str(archive)), found)
            got = {ss.skey(r[2], r[3]): (r[1], r[2], r[3]) for r in found}
            self.assertEqual(got, want)
            self.assertTrue(all(r[0].startswith('/shader.cpk/d/s') and r[0].endswith('#HBH1@0xa0') for r in found))

    def test_rejects_invalid_ranges_and_headers(self):
        data, _, code = stage_file('ps')
        ctl_at = 0xa0 + 0x20 + len(code)
        for offset, value in ((0x24, 0x3f), (0x28, len(data)), (0xa0, 0), (0xa4, 2),
                              (0xa8, 0x18), (0xac, 0x110), (0xb0, 0x100), (0xb4, 0x750),
                              (0xc0, 0), (ctl_at, 0), (ctl_at + 0x704, 0x108)):
            with self.subTest(offset=offset, value=value):
                bad = bytearray(data)
                struct.pack_into('<I', bad, offset, value)
                with self.assertRaisesRegex(SystemExit, r'\[RED\].*HBH1'):
                    ss.scan_blob(bytes(bad), '/shader', [])
        with self.assertRaisesRegex(SystemExit, r'\[RED\].*HBH1'):
            ss.scan_blob(bytes(data[:0xb0]), '/shader', [])

    def test_rejects_truncated_graphics_header_before_pairing(self):
        data, _, code = stage_file('ps')
        ctl_at = 0xa0 + 0x20 + len(code)
        struct.pack_into('<I', data, 0xac, 0x34)
        struct.pack_into('<I', data, ctl_at + 0x704, 0x34)
        with self.assertRaisesRegex(SystemExit, 'truncated graphics code header'):
            ss.scan_blob(bytes(data), '/shader', [])


if __name__ == '__main__':
    unittest.main()
