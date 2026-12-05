"""shader_split: RGG Studio's PARC archives and SLLZ streams. Yakuza Kiwami keeps its shaders as .fxo / .vso / .pso entries of data/shader/*.par, each SLLZ-compressed,
and the engine's own as SLLZ streams in main; parc_members lists an archive's files with their folder paths, sllz decodes a stream, parc_shaders takes the GLSLC outputs
of the shader entries only and sllz_streams those of the streams in a module. Synthetic archives written from the layout in parc_members and sllz. No game files needed."""
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/gfx/tools'))
_had = os.environ.get('DM_GAME'); os.environ['DM_GAME'] = '0100199023B2E000'   # shader_split loads a profile at import; other tests expect no default game
import shader_split as ss
if _had is None: del os.environ['DM_GAME']
else: os.environ['DM_GAME'] = _had


def pack_sllz(items, version=1, order=0):
    """items: literal bytes (int) and copies ((bytes back, length)), laid out as SLLZ version 1 does: a flag bit per item from the top bit, the next flag byte before
    each flag byte's 8th item → (the SLLZ stream, the bytes it decodes to)"""
    body, flag_at, out = bytearray(b'\0'), [0], bytearray()
    for k, it in enumerate(items):
        if isinstance(it, tuple): body[flag_at[k // 8]] |= 0x80 >> k % 8
        if k % 8 == 7: flag_at.append(len(body)); body.append(0)
        if isinstance(it, tuple):
            back, n = it; body += struct.pack('<H', back - 1 << 4 | n - 3)
            for _ in range(n): out.append(out[-back] if back <= len(out) else 0)   # a copy from before the start: the reader refuses it
        else: body.append(it); out.append(it)
    e = '>' if order else '<'
    return b'SLLZ' + bytes((order, version)) + struct.pack(e + 'HII', 16, len(out), 16 + len(body)) + bytes(body), bytes(out)


ITEMS = [*b'GSVS', (4, 8), *b'xyz', (1, 5), (8, 3), *b'end']   # an overlapping copy, the 8th item after its flag byte, a copy across that boundary, one that does not overlap
SHADER_A, PLAIN_A = pack_sllz(ITEMS)
PLAIN_B = b'GSPS' + bytes(range(64))


def with_head(stream, at, value):
    """stream with the u32 of its little-endian header at at set to value"""
    b = bytearray(stream); struct.pack_into('<I', b, at, value)
    return bytes(b)


def parc(files, order=1, cut=0, root_files=None, high=0):
    """files = [(folder, name, stored bytes, compressed flag, decoded length)] under the root '.' and one subfolder 'sub' → a PARC archive, its tables in the byte order order.
    root_files: how many files the root lists (default: its own); high: the offset bits 32..63 written in every file record"""
    folders = ['.', 'sub']
    by = {f: [x for x in files if x[0] == f] for f in folders}
    files = by['.'] + by['sub']
    e = '>' if order else '<'
    names = b''.join(n.encode().ljust(64, b'\0') for n in folders + [x[1] for x in files])
    dt = 0x20 + len(names); ft = dt + 32 * len(folders); data = ft + 32 * len(files)
    root = len(by['.']) if root_files is None else root_files
    table = struct.pack(e + '5I12x', 1, 1, root, 0, 0x10) + struct.pack(e + '5I12x', 0, 2, len(by['sub']), len(by['.']), 0x10)
    body, ents = b'', b''
    for _, _, stored, comp, n in files:
        ents += struct.pack(e + '6IQ', comp << 31, n, len(stored), data + len(body), 0x20, high, 0); body += stored
    head = b'PARC' + bytes((2, order, 0, 0)) + struct.pack(e + '6I', 0x20001, 0, len(folders), dt, len(files), ft)
    out = head + names + table + ents + body
    return out[:len(out) - cut]


ARCHIVE = [('.', 'a.vso', SHADER_A, 1, len(PLAIN_A)), ('.', 'map.dds', b'SLLZ\0\2 not read', 1, 99), ('sub', 'b.PSO', PLAIN_B, 0, len(PLAIN_B))]


class Parc(unittest.TestCase):
    def setUp(self):
        # each entry's bytes as glslc_shaders is given them, one stand-in output per entry (where, stage, control, code)
        self.seen = []
        stub = mock.patch.object(ss, 'glslc_shaders', lambda d, label, need=True: self.seen.append((label, bytes(d))) or [(label, 'vs', bytes(0x880), bytes(d))])
        stub.start(); self.addCleanup(stub.stop)
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.path = os.path.join(t.name, 'x.par')

    def scan(self, data):
        with open(self.path, 'wb') as f: f.write(data)
        ss.parc_shaders(self.path, 'data/shader/x.par', [])
        return self.seen

    def test_sllz(self):
        self.assertEqual(PLAIN_A, b'GSVS' + b'GSVS' * 2 + b'xyz' + b'zzzzz' + b'xyz' + b'end')
        self.assertEqual(ss.sllz(SHADER_A, 'a'), PLAIN_A)
        big, plain = pack_sllz(ITEMS, order=1)
        self.assertEqual(ss.sllz(big, 'a'), plain)   # a big-endian header

    def test_sllz_refuses(self):
        for bad, why in ((SHADER_A[:-1], 'not a version 1 SLLZ stream'),                       # cut short: the stored length no longer matches
                         (pack_sllz(ITEMS, version=2)[0], 'not a version 1 SLLZ stream'),
                         (b'SLLX' + SHADER_A[4:], 'not a version 1 SLLZ stream'),
                         (with_head(SHADER_A, 8, 1 << 20), 'not a version 1 SLLZ stream'),      # more than its stored bytes can decode to
                         (with_head(SHADER_A + b'\0', 12, len(SHADER_A) + 1), 'ending at'),      # a byte past the stream, counted in the stored length
                         (pack_sllz([*b'ab', (3, 3)])[0], 'reaches 3 bytes back'),
                         (with_head(SHADER_A, 8, len(PLAIN_A) + 1), 'ends at')):                 # the stream ends before its decoded length
            with self.subTest(why=why), self.assertRaisesRegex(SystemExit, why): ss.sllz(bad, 'a')

    def test_parc_members(self):
        for order in (0, 1):
            got = ss.parc_members(parc(ARCHIVE, order), 'x.par')
            self.assertEqual([(p, c, n) for p, c, n, _, _ in got], [('a.vso', True, len(PLAIN_A)), ('map.dds', True, 99), ('sub/b.PSO', False, len(PLAIN_B))])
        self.assertEqual({off >> 32 for *_, off in ss.parc_members(parc(ARCHIVE, high=1), 'x.par')}, {1})   # the offset's bits 32..63
        for root in (0, 1, 3):   # the subfolder's files no longer follow the root's: missed, or listed twice
            with self.subTest(root=root), self.assertRaisesRegex(SystemExit, 'folder 1 lists files from 2'): ss.parc_members(parc(ARCHIVE, root_files=root), 'x.par')

    def test_shader_entries_only(self):
        # the .dds entry's SLLZ data would not decode: it is never read
        self.assertEqual(self.scan(parc(ARCHIVE)), [('/data/shader/x.par/a.vso', PLAIN_A), ('/data/shader/x.par/sub/b.PSO', PLAIN_B)])

    def test_entry_of_another_length_is_refused(self):
        with self.assertRaisesRegex(SystemExit, r'sub/b\.PSO: 68 bytes, its entry says 69'): self.scan(parc(ARCHIVE[:2] + [('sub', 'b.PSO', PLAIN_B, 0, len(PLAIN_B) + 1)]))

    def test_sllz_streams_in_a_module(self):
        broken = with_head(SHADER_A, 8, len(PLAIN_A) + 1)   # a valid header whose stream ends before its decoded length
        module = (b'code SLLZ\0\2 and a magic in code ' + SHADER_A + bytes(7) + pack_sllz(ITEMS, version=2)[0] + bytes(3) + broken
                  + b'SLLZ\0\1\x10\0' + struct.pack('<II', 8, 1 << 30))   # a stored length past the module
        with mock.patch('builtins.print') as said: got, spans = ss.sllz_streams(module, 'main')
        at, cut = module.index(SHADER_A), module.index(broken)
        self.assertEqual(self.seen, [(f'main@{at:#x}', PLAIN_A)])
        self.assertEqual([w for w, *_ in got], [f'main@{at:#x}'])
        self.assertEqual(spans, [(at, at + len(SHADER_A))])   # only the stream that decoded, for raw_shaders to leave out
        self.assertEqual(said.call_count, 1)   # the damaged stream is named, not taken
        self.assertIn(f'main@{cut:#x}', str(said.call_args))

    def test_damaged_archive_is_left_out(self):
        with open(self.path, 'wb') as f: f.write(parc(ARCHIVE, cut=1))   # the last entry runs past the archive
        rel, keys, _, extra = ss.scan_file((self.path, 'data/shader/x.par'))   # scan_file hands it to parc_shaders, which refuses it
        self.assertEqual((rel, keys, extra[0]), ('data/shader/x.par', {}, 'unreadable'))
        self.assertIn('sub/b.PSO', extra[1])


if __name__ == '__main__':
    unittest.main()
