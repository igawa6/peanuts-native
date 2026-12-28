#!/usr/bin/env python3
"""Unit tests for the Ubisoft Scimitar .forge reader (packer/forge.py)."""
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import forge


def make_scimitar_block(chunks, typ=6, ver=1):
    """Build a Scimitar compressed block from [(raw_len, payload_bytes)]."""
    out = bytearray(forge.BLOCK)
    out += struct.pack('<HBHHH', ver, typ, 0x8000, 0x8000, len(chunks))
    for raw_len, data in chunks:
        out += struct.pack('<HH' if ver == 1 else '<II', raw_len, len(data))
    for _, data in chunks:
        out += struct.pack('<I', 0x12345678) + data
    return bytes(out)


def make_scimitar_forge(ver, items):
    """Build a minimal Scimitar v25/v31 forge with chained tables (1 entry per table)."""
    buf = bytearray(forge.MAGIC + struct.pack('<Iq', ver, 0x20))
    buf += b'\0' * (0x20 - len(buf))
    tab_off, row_fmt, name_stride, entry_head = 0x20, '<qII', forge.NAME_REC, forge.ENTRY_HEAD

    # Reserve data header (0x40 bytes at 0x20)
    hdr_pos = len(buf)
    buf += b'\0' * 0x40
    # Append payloads first so we know their offsets
    payload_locs = []
    for name, body in items:
        off = len(buf)
        buf += b'\0' * entry_head + body
        payload_locs.append((off, len(body), name))
    # Build one chained table per item to test table chaining
    table_offs = []
    for i, (off, body_len, name) in enumerate(payload_locs):
        idx_off = len(buf)
        buf += struct.pack(row_fmt, off, i + 1, body_len)
        name_off = len(buf)
        rec = bytearray(name_stride)
        nb = name.encode('latin1')
        rec[forge.NAME_AT:forge.NAME_AT + len(nb)] = nb
        buf += rec
        tpos = len(buf)
        table_offs.append(tpos)
        buf += struct.pack('<IIqqIIqq', 1, 0, idx_off, -1, i, i, name_off, 0)
    for i in range(len(table_offs) - 1):
        struct.pack_into('<q', buf, table_offs[i] + 16, table_offs[i + 1])
    struct.pack_into('<I', buf, hdr_pos, len(items))
    struct.pack_into('<q', buf, hdr_pos + tab_off, table_offs[0] if table_offs else -1)
    return bytes(buf)


def make_scimitar_forge_v27(items):
    """Build a minimal Scimitar v27 forge: table offset +0x24, 20-byte rows, 0xc0 name records, full entry size."""
    buf = bytearray(forge.MAGIC + struct.pack('<Iq', 27, 0x20))
    buf += b'\0' * (0x20 - len(buf))
    hdr_pos = len(buf)
    buf += b'\0' * 0x40
    rows, payload_locs = [], []
    for i, (name, body) in enumerate(items):
        off = len(buf)
        buf += body
        payload_locs.append((off, len(body), name))
    idx_off = len(buf)
    for i, (off, size, name) in enumerate(payload_locs):
        buf += struct.pack('<qIII', off, i + 1, 0, size)
    names_off = len(buf)
    for name in (n for _, _, n in payload_locs):
        rec = bytearray(forge.NAME_REC_V27)
        nb = name.encode('latin1')
        rec[forge.NAME_AT:forge.NAME_AT + len(nb)] = nb
        buf += rec
    tab_off = len(buf)
    buf += struct.pack('<IIqqIIqq', len(items), 2, idx_off, -1, 0, len(items) - 1, names_off, 0)
    struct.pack_into('<I', buf, hdr_pos, len(items))
    struct.pack_into('<I', buf, hdr_pos + 0x20, 1)
    struct.pack_into('<q', buf, hdr_pos + 0x24, tab_off)
    return bytes(buf)


def make_nvn_blob(nctl=0x880, code_magic=forge.GFX_MAGIC, code_len=0x100):
    ctl = bytearray(nctl)
    ctl[0:4] = forge.CTL_MAGIC
    struct.pack_into('<I', ctl, 0x20, nctl)
    struct.pack_into('<I', ctl, 0x704, code_len)
    code = bytearray(code_len)
    code[0:4] = code_magic
    return bytes(ctl), bytes(code)


class ForgeTests(unittest.TestCase):
    def test_scimitar_v31_and_v25_roundtrip(self):
        for ver in (25, 31):
            b0 = make_scimitar_block([(5, b'hello'), (6, b'XX')])
            b1 = make_scimitar_block([(4, b'test')], typ=4)
            f = make_scimitar_forge(ver, [('mat_a', b0), ('mat_b', b1)])
            self.assertTrue(forge.is_forge(f))
            self.assertEqual(forge.version(f), ver)
            ents = forge.entries(f)
            self.assertEqual([e[2] for e in ents], ['mat_a', 'mat_b'])
            got0 = forge.read(f, ents[0][0], ents[0][1], lambda c, n: c * (n // len(c)))
            self.assertEqual(got0, [b'helloXXXXXX'])
            got1 = forge.read(f, ents[1][0], ents[1][1], lambda c, n: c)
            self.assertEqual(got1, [b'test'])

    def test_scimitar_v27_layout_and_lzo_blocks(self):
        b0 = make_scimitar_block([(5, b'hello'), (2, b'XX')], typ=0)
        b1 = make_scimitar_block([(4, b'test')], typ=0)
        f = make_scimitar_forge_v27([('mat_a', b'\0' * 8 + b0), ('mat_b', b'\0' * 8 + b1)])
        self.assertTrue(forge.is_forge(f))
        self.assertEqual(forge.version(f), 27)
        ents = forge.entries(f)
        self.assertEqual([e[2] for e in ents], ['mat_a', 'mat_b'])
        self.assertEqual(ents[0][1], 8 + len(b0))
        self.assertEqual(forge.read(f, ents[0][0], ents[0][1], lambda c, n: (_ for _ in ()).throw(AssertionError('oodle called'))),
                         [b'helloXX'])
        self.assertEqual(forge.read(f, ents[1][0], ents[1][1], lambda c, n: c), [b'test'])
        # Block version 2 (Rogue) uses u32 chunk sizes; stored chunks still decode directly.
        b2 = make_scimitar_block([(5, b'hello'), (2, b'XX')], typ=0, ver=2)
        f2 = make_scimitar_forge_v27([('rogue', b'\0' * 8 + b2)])
        e2 = forge.entries(f2)[0]
        self.assertEqual(forge.read(f2, e2[0], e2[1], lambda c, n: c), [b'helloXX'])
        # The shared LZO1X decoder (liblzo2 when present, else hvp.lzo1x) decodes a real stream.
        self.assertEqual(forge.lzo1x(bytes([21]) + b'abcd' + b'\x6c\0\x11\0\0', 8), b'abcdabcd')

    def test_nvn_shaders_gfx_compute_and_bad(self):
        ctl1, code1 = make_nvn_blob(0x880, forge.GFX_MAGIC, 0x80)
        ctl2, code2 = make_nvn_blob(0x780, forge.CS_MAGIC, 0x40)
        # False-positive magic with invalid length (0x10) should be skipped silently
        fake = bytearray(0x800)
        fake[0:4] = forge.CTL_MAGIC
        struct.pack_into('<I', fake, 0x20, 0x10)
        # Valid control length with missing code area should be reported in bad
        ctl_bad, _ = make_nvn_blob(0x880, forge.GFX_MAGIC, 0x200)
        blob = b'\0' * 12 + ctl1 + code1 + bytes(fake) + ctl2 + code2 + ctl_bad + b'\0' * 16
        good, bad = forge.nvn_shaders(blob)
        self.assertEqual(len(good), 2)
        self.assertEqual(good[0][1], ctl1)
        self.assertEqual(good[0][2], code1)
        self.assertEqual(good[1][1], ctl2)
        self.assertEqual(good[1][2], code2)
        self.assertEqual(len(bad), 1)

    def test_error_cases(self):
        with self.assertRaises(ValueError):
            forge.version(b'notforge00000000')
        with self.assertRaises(ValueError):
            forge.entries(forge.MAGIC + struct.pack('<Iq', 99, 0x20) + b'\0' * 64)
        # Truncated block
        with self.assertRaises(ValueError):
            forge.blocks(forge.BLOCK + b'\0' * 4, 0, len(forge.BLOCK) + 4)
        # A block type this reader does not know
        with self.assertRaises(ValueError):
            forge.blocks(make_scimitar_block([(4, b'BNSH')], typ=9), 0, 30)


    def test_scimitar_records_in_main(self):
        """ssr_scimitar_main (a reader of main, shader_readers.py MAIN) takes each record by its header, at unaligned offsets, and leaves a record whose header is wrong"""
        from types import SimpleNamespace
        import ssr_scimitar_main

        def make_rec(nctl, code_len, stage_id, code_magic=None):
            ctl = bytearray(nctl)
            ctl[0:4] = forge.CTL_MAGIC
            struct.pack_into('<I', ctl, 0x20, nctl)
            struct.pack_into('<I', ctl, 0x704, code_len)
            # NVN stage in control section (+0x6f8) for glslc_stage fallback on headerless compute
            struct.pack_into('<I', ctl, 0x6f8, stage_id)
            code = bytearray(code_len)
            if code_magic is not None:
                code[0:4] = code_magic
                # NVN SPH type/stage at code +0x30 (byte 0 bits 0..4: 1=vs, 5=ps)
                code[0x30] = (stage_id & 0x1f) | 0x20
            hdr = bytearray(0x34)
            struct.pack_into('<III', hdr, 0x04, nctl, nctl, code_len)
            struct.pack_into('<I', hdr, 0x24, 0x34 + nctl + code_len)
            return bytes(hdr) + bytes(ctl) + bytes(code), bytes(ctl), bytes(code)

        # Unaligned pixel shader (offset % 4 == 1) and headerless compute shader (offset % 4 == 3)
        rec_ps, ctl_ps, code_ps = make_rec(0x880, 0x100, 5, forge.GFX_MAGIC)
        rec_cs, ctl_cs, code_cs = make_rec(0x880, 0x200, 6, None)
        # Corrupted header (wrong total end) must be rejected
        bad_rec = bytearray(rec_ps)
        struct.pack_into('<I', bad_rec, 0x24, 0x1234)
        blob = b'\0' * 17 + rec_ps + b'\0' * 6 + rec_cs + b'\0' * 5 + bytes(bad_rec)
        ss = SimpleNamespace(check=lambda *a, **kw: None, glslc_stage=lambda c, k: 'cs' if k[:4] != forge.GFX_MAGIC else 'ps')
        got = ssr_scimitar_main.scan_main(ss, blob, 'main')
        ps_at, cs_at = 17 + 0x34, 17 + len(rec_ps) + 6 + 0x34
        self.assertEqual(got, [(f'main#SCIMITAR@{ps_at:#x}', 'ps', ctl_ps, code_ps), (f'main#SCIMITAR@{cs_at:#x}', 'cs', ctl_cs, code_cs)])
        self.assertEqual(ssr_scimitar_main.scan_main(None, bytes(0x1000), 'main'), [], 'a main with no control section asks nothing of the split')

    def test_scimitar_vertex_shaders_are_single_stage(self):
        """Each Scimitar record is one stage (SINGLE_STAGE): its vertex shaders are paired with the pixel cover, from a forge or from main; another source is not"""
        import os
        os.environ.setdefault('DM_GAME', '010015100B514000')
        import shader_split as ss
        keys = {'v_forge': ('/AC2/DataNX.forge#SCIMITAR:@0x1150f', 'vs', None, None), 'v_main': ('main#SCIMITAR@0x3e8', 'vs', None, None),
                'v_other': ('/data/shaders.bin', 'vs', None, None), 'p': ('/AC2/DataNX.forge#SCIMITAR:@0x13099', 'ps', None, {0, 1})}
        orig = ss.pixel_input_cover
        try:
            ss.pixel_input_cover = lambda reads: sorted(reads)
            pairs, cover = ss.separable_pairs(keys)
        finally:
            ss.pixel_input_cover = orig
        self.assertEqual(cover, ['p'])
        self.assertEqual(pairs, {('v_forge', 'p'), ('v_main', 'p')})

    def test_a_forge_job_goes_through_its_reader(self):
        """ssr_forge.jobs makes the jobs, and scan_file hands each to ssr_forge (shader_readers.py), which decodes its entries"""
        import os, tempfile
        os.environ.setdefault('DM_GAME', '010015100B514000')
        import shader_split as ss, ssr_forge
        ctl, code = make_nvn_blob()
        f = make_scimitar_forge(31, [('mat_a', make_scimitar_block([(len(ctl + code), ctl + code)]))])
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, 'DataNX.forge')
            with open(path, 'wb') as out: out.write(f)
            jobs, taken = ssr_forge.jobs(ss._SS, [(path, 'AC2/DataNX.forge')])
            self.assertEqual(taken, {path})
            self.assertEqual([j[2][:2] for j in jobs], [(ssr_forge.JOB, 31)])
            self.assertIn(('Scimitar forge', '#SCIMITAR:'), ss.shader_readers.KINDS, 'the shader map\'s kind line names the forge reader')
            orig = ss.oodle, ss.check, ss.glslc_stage
            try:
                ss.oodle, ss.check, ss.glslc_stage = (lambda c, n: c), (lambda *a: None), (lambda c, k: 'ps')
                rel, keys, _, _ = ss.scan_file(jobs[0])
            finally:
                ss.oodle, ss.check, ss.glslc_stage = orig
        self.assertEqual(rel, 'AC2/DataNX.forge')
        self.assertEqual(len(keys), 1)
        self.assertIn('/AC2/DataNX.forge#SCIMITAR:mat_a@0x0', str(keys))


if __name__ == '__main__':
    unittest.main()
