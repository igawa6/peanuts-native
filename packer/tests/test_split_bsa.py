"""Bethesda version 105 archives and the .fxp effect files in them (The Elder Scrolls V: Skyrim): the split's reader ssr_bsa.py. Synthetic files; no game files."""
import io
import struct
import tempfile
import unittest
from pathlib import Path

from test_unity_text_glslc import ss
import ssr_bsa


def record(stage, salt):
    """One effect record: magic, blob length, the stage's parameter block, the blob {0x10, control length, code offset, code length, control, code}"""
    code = bytearray(0x100)
    if stage == 'cs': code[:4] = ss.CS_MAGIC
    else: code[:4] = ss.GFX_MAGIC; struct.pack_into('<I', code, 0x30, 0x0061 | {'vs': 1, 'ps': 5}[stage] << 10)
    code[0x80] = salt
    ctl = bytearray(0x880); ctl[:4] = ss.CTL_MAGIC; struct.pack_into('<I', ctl, 0x20, 0x880); struct.pack_into('<I', ctl, 0x704, len(code))
    if stage == 'cs': struct.pack_into('<3I', ctl, 0x748, 8, 8, 1)
    blob = struct.pack('<4I', 0x10, len(ctl), 0x10 + len(ctl), len(code)) + bytes(ctl) + bytes(code)
    return ssr_bsa.FXP + struct.pack('<I', len(blob)) + b'\xff' * ssr_bsa.PARAMS[stage] + blob


def fxp(*groups):
    """An effect file of groups: (vertex records, pixel records) for a graphics group, [compute records] for a compute group"""
    out = b''
    for g in groups: out += struct.pack('<II', len(g[0]), len(g[1])) + b''.join(g[0] + g[1]) if isinstance(g, tuple) else struct.pack('<I', len(g)) + b''.join(g)
    return out


def bsa(folder, files, flags=3):
    """A version 105 archive with folder and file names, of one folder {name: bytes}"""
    nnames = sum(len(n) + 1 for n in files)
    block = bytes([len(folder) + 1]) + folder.encode() + b'\0'
    at = 0x24 + 24
    data_at = at + len(block) + 16 * len(files) + nnames
    recs, data = b'', b''
    for n, m in files.items():
        if flags & 0x100: full = f'{folder}\\{n}'.encode(); m = bytes([len(full)]) + full + m
        recs += struct.pack('<QII', 0, len(m), data_at + len(data)); data += m
    head = struct.pack('<4s8I', b'BSA\0', 105, 0x24, flags, 1, len(files), len(folder) + 1, nnames, 0)
    return head + struct.pack('<QIIQ', 0, len(files), 0, at + nnames) + block + recs + b''.join(n.encode() + b'\0' for n in files) + data


class Fxp(unittest.TestCase):
    def test_records(self):
        d = fxp(([record('vs', 1)], [record('ps', 2), record('ps', 4)]), ([record('vs', 5)], [record('ps', 6)]), [record('cs', 3)])
        got = list(ssr_bsa.fxp_shaders(ss, d, '/x.fxp'))
        self.assertEqual([st for _, st, _, _ in got], ['vs', 'ps', 'ps', 'vs', 'ps', 'cs'])
        self.assertTrue(all(len(c) == 0x880 and len(k) == 0x100 for _, _, c, k in got))

    def test_a_broken_record_is_refused(self):
        good = fxp(([record('vs', 1)], [record('ps', 2)]))
        swapped = fxp(([record('ps', 2)], [record('vs', 1)]))   # a pixel shader where the group says vertex
        for bad in (good[:-4], good + struct.pack('<II', 1, 1), good[:12] + struct.pack('<I', 0x123) + good[16:], swapped):   # cut, a group without its records, a wrong record length
            with self.assertRaises(SystemExit): list(ssr_bsa.fxp_shaders(ss, bad, '/x.fxp'))


class Archive(unittest.TestCase):
    FILES = {'a.dds': b'DDS ' + b'\0' * 60, 'shaders011.fxp': fxp(([record('vs', 1)], [record('ps', 2)]))}

    def scan(self, blob):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / 'a.bsa'; p.write_bytes(blob)
            return ss.scan_file((str(p), 'Data/a.bsa'))

    def test_the_split_reads_the_fxp_members(self):
        for flags in (3, 0x103):   # 0x100: a path before each file's data
            with self.subTest(flags=flags):
                _, keys, _, extra = self.scan(bsa('shadersfx', self.FILES, flags))
                self.assertEqual(extra, {})
                self.assertEqual(sorted(v[1] for v in keys.values()), ['ps', 'vs'])
                self.assertTrue(all(v[0].startswith('/Data/a.bsa/shadersfx/shaders011.fxp#FXP@') for v in keys.values()))

    def test_an_archive_without_effects(self):
        self.assertEqual(self.scan(bsa('textures', {'a.dds': b'DDS ' + b'\0' * 60}))[1], {})

    def test_what_it_cannot_read_is_named(self):
        good = bsa('shadersfx', self.FILES)
        for bad in (good[:0x30], good[:-4], good[:4] + struct.pack('<I', 104) + good[8:], bsa('shadersfx', self.FILES, 7)):   # cut in the tables, cut in the data, another version, compressed
            self.assertEqual(self.scan(bad)[3][0], 'unreadable')

    def test_file_table(self):
        files, named = ssr_bsa.bsa_files(ss, io.BytesIO(bsa('shadersfx', self.FILES)), '/a.bsa')
        self.assertEqual([n for n, *_ in files], ['shadersfx/a.dds', 'shadersfx/shaders011.fxp']); self.assertFalse(named)


if __name__ == '__main__': unittest.main()
