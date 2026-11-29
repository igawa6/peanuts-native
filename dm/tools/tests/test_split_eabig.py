"""PEANUTS: EA BIG4 archives (eabig.py, shader_split.py ea_big_shaders): the table, then only members named .big or .fxo, through chunkzip, down to the GLSLC output
of an NXSHADER effect. Synthetic archives; no game files. EASF (the encrypted layer) needs main's code for its key and is not covered here."""
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

from test_unity_text_glslc import glslc_output, ss

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'gfx/tools'))
import eabig


def big4(members):
    """A BIG4 archive of [(name, bytes)]: big-endian header, entry count, header length, then per entry offset, size and NUL-terminated name"""
    table = b''.join(struct.pack('>II', 0, 0) + nm.encode() + b'\0' for nm, _ in members)
    hlen = 16 + len(table)
    out, pos, rows = bytearray(), hlen, []
    for nm, d in members:
        rows.append(struct.pack('>II', pos, len(d)) + nm.encode() + b'\0'); out += d; pos += len(d)
    head = b'BIG4' + struct.pack('<I', hlen + len(out)) + struct.pack('>II', len(members), hlen) + b''.join(rows)
    assert len(head) == hlen
    return head + bytes(out)


def chunkzip(d, bs=0x400, al=16):
    """A chunkzip file: 'chunkzip', version 2, size, block size, block count, alignment, 12 zero bytes, then each raw-deflate block with its size and kind, its bytes
    starting on the alignment"""
    blocks = [d[i:i + bs] for i in range(0, len(d), bs)]
    out = bytearray(b'chunkzip' + struct.pack('>IIIII', 2, len(d), bs, len(blocks), al) + bytes(12))
    for b in blocks:
        z = zlib.compressobj(9, zlib.DEFLATED, -15); c = z.compress(b) + z.flush()
        out += bytes((-(len(out) + 8)) % al)
        out += struct.pack('>II', len(c), 1) + c
    return bytes(out)


def nxshader(glslc):
    return b'NXSHADER' + bytes(8) + glslc


class Big4(unittest.TestCase):
    def test_entries_and_chunkzip_round_trip(self):
        data = bytes(range(256)) * 13
        self.assertEqual(eabig.unchunk(chunkzip(data)), data)
        a = big4([('a.fxo', b'x' * 5), ('b/c.dds', b'y' * 3)])
        self.assertEqual(eabig.big4_entries(a[:eabig.big4_header_len(a[:16])], len(a)), [('a.fxo', 46, 5), ('b/c.dds', 51, 3)])   # header: 16 bytes + 8 + 'a.fxo\0' + 8 + 'b/c.dds\0'
        with self.assertRaises(eabig.Error): eabig.big4_entries(a[:eabig.big4_header_len(a[:16])], len(a) - 1)   # an entry past the archive's end
        with self.assertRaises(eabig.Error): eabig.unchunk(chunkzip(data)[:-1])                                 # a truncated block

    def test_scan_reads_the_effect_in_a_compressed_inner_archive(self):
        inner = big4([('effect.fxo', nxshader(glslc_output())), ('notes.txt', b'hello')])
        outer = big4([('data/fifarna/shader.big', chunkzip(inner)), ('data/model.dds', nxshader(glslc_output()))])   # .dds: not a shader member, left unread
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / 'datax.big'
            p.write_bytes(outer)
            _, keys, _, extra = ss.scan_file((str(p), p.name))
            self.assertEqual(extra, {})
            self.assertEqual([(v[0], v[1]) for v in keys.values()], [('/datax.big/data/fifarna/shader.big/effect.fxo#GLSLC@0x10', 'vs')])


if __name__ == '__main__':
    unittest.main()
