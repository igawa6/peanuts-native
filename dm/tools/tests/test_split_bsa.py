"""PEANUTS: Bethesda version 105 archives and the .fxp effect files in them (shader_split.py bsa_files, fxp_shaders, bsa_shaders): a vertex, a pixel and a compute record
with their parameter blocks, only .fxp members read, a broken record refused. Synthetic files; no game files."""
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'gfx/tools'))
_had = os.environ.get('DM_GAME'); os.environ['DM_GAME'] = '01007BB017812000'   # shader_split loads a profile at import; other tests expect no default game
import shader_split as ss
if _had is None: del os.environ['DM_GAME']
else: os.environ['DM_GAME'] = _had


def record(stage, salt):
    """One effect record: magic, blob length, the stage's parameter block, the blob {0x10, control length, code offset, code length, control, code}"""
    code = bytearray(0x100)
    if stage == 'cs': code[:4] = ss.CS_MAGIC
    else: code[:4] = ss.GFX_MAGIC; struct.pack_into('<I', code, 0x30, 0x0061 | {'vs': 1, 'ps': 5}[stage] << 10)
    code[0x80] = salt
    ctl = bytearray(0x880); ctl[:4] = ss.CTL_MAGIC; struct.pack_into('<I', ctl, 0x20, 0x880); struct.pack_into('<I', ctl, 0x704, len(code))
    if stage == 'cs': struct.pack_into('<3I', ctl, 0x748, 8, 8, 1)
    blob = struct.pack('<4I', 0x10, len(ctl), 0x10 + len(ctl), len(code)) + bytes(ctl) + bytes(code)
    return ss.FXP + struct.pack('<I', len(blob)) + b'\xff' * {'vs': 0x20, 'ps': 0x48, 'cs': 0x28}[stage] + blob


def fxp(*groups):
    """An effect file of groups: (vertex records, pixel records) for a graphics group, [compute records] for a compute group"""
    out = b''
    for g in groups: out += struct.pack('<II', len(g[0]), len(g[1])) + b''.join(g[0] + g[1]) if isinstance(g, tuple) else struct.pack('<I', len(g)) + b''.join(g)
    return out


def bsa(folder, files):
    """A version 105 archive with folder and file names, of one folder {name: bytes}"""
    nnames = sum(len(n) + 1 for n in files)
    block = bytes([len(folder) + 1]) + folder.encode() + b'\0'
    at = 0x24 + 24
    data_at = at + len(block) + 16 * len(files) + nnames
    recs, data = b'', b''
    for n, m in files.items(): recs += struct.pack('<QII', 0, len(m), data_at + len(data)); data += m
    head = struct.pack('<4s8I', b'BSA\0', 105, 0x24, 3, 1, len(files), len(folder) + 1, nnames, 0)
    return head + struct.pack('<QIIQ', 0, len(files), 0, at + nnames) + block + recs + b''.join(n.encode() + b'\0' for n in files) + data


class Fxp(unittest.TestCase):
    def test_records(self):
        got = list(ss.fxp_shaders(fxp(([record('vs', 1)], [record('ps', 2), record('ps', 4)]), ([record('vs', 5)], [record('ps', 6)]), [record('cs', 3)]), '/x.fxp'))
        self.assertEqual([st for _, st, _, _ in got], ['vs', 'ps', 'ps', 'vs', 'ps', 'cs'])
        self.assertTrue(all(len(c) == 0x880 and len(k) == 0x100 for _, _, c, k in got))

    def test_a_broken_record_is_refused(self):
        good = fxp(([record('vs', 1)], [record('ps', 2)]))
        swapped = fxp(([record('ps', 2)], [record('vs', 1)]))   # a pixel shader where the group says vertex
        for bad in (good[:-4], good + struct.pack('<II', 1, 1), good[:12] + struct.pack('<I', 0x123) + good[16:], swapped):   # cut, a group with no records after it, a wrong record length
            with self.assertRaises(SystemExit): list(ss.fxp_shaders(bad, '/x.fxp'))


class Archive(unittest.TestCase):
    def test_only_fxp_members(self):
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, 'a.bsa')
            Path(p).write_bytes(bsa('shadersfx', {'a.dds': b'DDS ' + b'\0' * 60, 'shaders011.fxp': fxp(([record('vs', 1)], [record('ps', 2)]))}))
            with open(p, 'rb') as f: files, named = ss.bsa_files(f, '/a.bsa')
            self.assertEqual([n for n, *_ in files], ['shadersfx/a.dds', 'shadersfx/shaders011.fxp']); self.assertFalse(named)
            found = ss.Shaders(); ss.bsa_shaders(p, 'Data/a.bsa', found)
            self.assertEqual(sorted(st for _, st, _ in found.seen), ['ps', 'vs'])
            self.assertTrue(all(w.startswith('/Data/a.bsa/shadersfx/shaders011.fxp#FXP@') for w, _, _ in found.seen))


if __name__ == '__main__': unittest.main()
