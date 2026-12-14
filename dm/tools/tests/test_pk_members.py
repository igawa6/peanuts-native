"""shader_split.pk_members: Bandai Namco's .pk data file with its .pkh index (GOD EATER 3). Synthetic archives, no game files needed."""
import os
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/gfx/tools'))
_had = os.environ.get('DM_GAME'); os.environ['DM_GAME'] = '0100620012D6E000'   # shader_split loads a profile at import; other tests expect no default game
import shader_split as ss
if _had is None: del os.environ['DM_GAME']
else: os.environ['DM_GAME'] = _had

SHADER = b'KPKy' + bytes(12) + b'BNSH\0\0\0\0' + bytes(range(256)) * 4
PLAIN = b'{"a": 1}' * 40


def archive(dirpath, streams, name='archive00', pad=b'\0', skip_empty=()):
    """The .pk and .pkh of the streams (raw bytes), each zlib stream on a multiple of 16 with padding between, and the index rows in a scrambled (hash) order"""
    data, rows = b'', []
    for i, raw in enumerate(streams):
        z = zlib.compress(raw) if raw else b''
        while len(data) % 16: data += pad
        rows.append((len(data), len(raw), len(z), 0x1000 + 7 * i, 0))
        data += z
    rows = rows[::-1]   # index order is the hash's, not the offset's
    ix = b'PKH\0' + struct.pack('>III', len(rows), 5, 0) + b''.join(struct.pack('>QIIII', *r) for r in rows) + bytes(16)
    Path(dirpath, name + '.pk').write_bytes(data); Path(dirpath, name + '.pkh').write_bytes(ix)
    return str(Path(dirpath, name + '.pk'))


class PkMembers(unittest.TestCase):
    def test_streams_in_file_order(self):
        with tempfile.TemporaryDirectory() as d:
            p = archive(d, [PLAIN, SHADER, b'', b'x' * 5000])
            got = list(ss.pk_members(p, 'a.pk'))
        # the empty entry is skipped; the numbers are the index rows' (the index is in reverse order here)
        self.assertEqual([(n, x) for n, x in got], [('#3', PLAIN), ('#2', SHADER), ('#0', b'x' * 5000)])

    def test_is_pk_needs_the_index(self):
        with tempfile.TemporaryDirectory() as d:
            p = archive(d, [PLAIN])
            self.assertTrue(ss.is_pk(p))
            Path(p + 'h').write_bytes(b'NOPE' + bytes(40)); self.assertFalse(ss.is_pk(p))
            Path(p + 'h').unlink(); self.assertFalse(ss.is_pk(p))
            q = Path(d, 'plain.bin'); q.write_bytes(b'data'); self.assertFalse(ss.is_pk(str(q)))

    def test_a_stream_the_index_misplaces_stops(self):
        with tempfile.TemporaryDirectory() as d:
            p = archive(d, [PLAIN, SHADER])
            ix = bytearray(Path(p + 'h').read_bytes()); struct.pack_into('>Q', ix, 16, 1 << 40); Path(p + 'h').write_bytes(bytes(ix))   # one row past the end of the file
            with self.assertRaisesRegex(SystemExit, 'past the end of the file'):
                list(ss.pk_members(p, 'a.pk'))

    def test_a_wrong_length_stops(self):
        with tempfile.TemporaryDirectory() as d:
            p = archive(d, [PLAIN])
            ix = bytearray(Path(p + 'h').read_bytes()); struct.pack_into('>I', ix, 16 + 8, len(PLAIN) + 1); Path(p + 'h').write_bytes(bytes(ix))
            with self.assertRaisesRegex(SystemExit, 'the index says'):
                list(ss.pk_members(p, 'a.pk'))

    def test_only_the_shader_stream_holds_a_bnsh(self):
        # the streams come back whole, and only the one holding a BNSH is a candidate for scan_blob
        with tempfile.TemporaryDirectory() as d:
            p = archive(d, [PLAIN, SHADER, PLAIN + b'!'])
            kinds = [b'BNSH\0\0\0\0' in x for _, x in ss.pk_members(p, 'a.pk')]
        self.assertEqual(sorted(kinds), [False, False, True])


class PkJobs(unittest.TestCase):
    def test_a_pk_is_an_archive_job_its_reader_takes(self):
        with tempfile.TemporaryDirectory() as d:
            p = archive(d, [PLAIN])
            big, files = ss.scan_jobs([(p, 'archive00.pk'), (p + 'h', 'archive00.pkh')])
            self.assertEqual(big, [(p, 'archive00.pk', (ss.PK,))])
            self.assertEqual([r for _, r in files], ['archive00.pkh'])
            self.assertEqual(ss.scan_file(big[0])[0], 'archive00.pk')


if __name__ == '__main__':
    unittest.main()
