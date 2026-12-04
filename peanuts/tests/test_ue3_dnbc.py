"""Tests for UE3 LZ4 chunks, whole-file compressed .xxx packages, and DNBC shader blocks in shader_split.py."""
import os
import struct
import sys
import unittest
from pathlib import Path

import lz4.block

REPO = Path(__file__).resolve().parents[2]
os.environ.setdefault('DM_GAME', '0100D560102C8000')
sys.path.insert(0, str(REPO / 'dm/gfx/tools'))
import shader_split as sp


def _make_nvn_shader(stage_bits: int, code_size: int = 0x100, ctl_size: int = 0x880):
    code = bytearray(code_size)
    code[0:4] = sp.GFX_MAGIC
    # sph_stage reads (u32 at +0x30 >> 10) & 0xf: 1=vs, 5=fs
    struct.pack_into('<I', code, 0x30, stage_bits << 10)
    ctl = bytearray(ctl_size)
    ctl[0:4] = sp.CTL_MAGIC
    struct.pack_into('<I', ctl, 0x20, ctl_size)
    struct.pack_into('<I', ctl, 0x704, code_size)
    return bytes(ctl), bytes(code)


def _make_dnbc_blob(ctl: bytes, code: bytes, extra: bytes = b'\x00' * 16) -> bytes:
    coff = 0
    ctloff = len(code)
    xoff = ctloff + len(ctl)
    hdr = struct.pack('<4s7I', b'DNBC', 1, len(code), coff, len(ctl), ctloff, len(extra), xoff)
    return hdr + code + ctl + extra


def _make_ue3_chunk(payload: bytes, block_size: int = 0x20000) -> bytes:
    blocks = []
    for off in range(0, len(payload), block_size):
        raw = payload[off:off + block_size]
        comp = lz4.block.compress(raw, store_size=False)
        if len(comp) >= len(raw):
            blocks.append((len(raw), len(raw), raw))
        else:
            blocks.append((len(comp), len(raw), comp))
    total_c = sum(c for c, _, _ in blocks)
    out = bytearray(struct.pack('<4sIII', sp.UE3_TAG, block_size, total_c, len(payload)))
    for c, u, _ in blocks:
        out += struct.pack('<II', c, u)
    for _, _, b in blocks:
        out += b
    return bytes(out)


class TestUe3Dnbc(unittest.TestCase):
    def test_ue3_package_detection(self):
        # Standard UE3 package version (e.g. 0x360)
        self.assertTrue(sp.ue3_package(sp.UE3_TAG + struct.pack('<HH', 0x360, 0)))
        # Whole-file compressed UE3 .xxx package (block size 0x10000 / 0x20000 / 0x40000)
        for bs in (0x10000, 0x20000, 0x40000):
            self.assertTrue(sp.ue3_package(sp.UE3_TAG + struct.pack('<I', bs)))
        # UE4 negative legacy version (-7)
        self.assertFalse(sp.ue3_package(sp.UE3_TAG + struct.pack('<i', -7)))

    def test_ue3_body_summary_plus_lz4_and_zero_tail(self):
        summary = sp.UE3_TAG + struct.pack('<HH', 0x2dc, 0) + b'SUMMARY_DATA' * 8
        payload = b'BIOSHOCK_UE3_BODY_' * 100
        pkg = summary + _make_ue3_chunk(payload) + b'\x00' * 0x8000
        self.assertEqual(sp.ue3_body(pkg, 'test.xxx'), summary + payload)

    def test_ue3_body_whole_file_lz4(self):
        payload = sp.UE3_TAG + struct.pack('<HH', 0x2dc, 0) + (b'STARTUP_PKG_' * 200)
        pkg = _make_ue3_chunk(payload, block_size=0x20000) + b'\x00' * 0x4000
        self.assertEqual(sp.ue3_body(pkg, 'Startup.xxx'), payload)

    def test_ue3_dnbc_lz4_and_raw(self):
        vs_ctl, vs_code = _make_nvn_shader(1)
        fs_ctl, fs_code = _make_nvn_shader(5)
        blob1 = _make_dnbc_blob(vs_ctl, vs_code)
        blob2 = _make_dnbc_blob(fs_ctl, fs_code)
        # LZ4-compressed DNBC block with {u32 uncomp, u32 comp} prefix (BioShock Infinite format)
        comp1 = lz4.block.compress(blob1, store_size=False)
        buf = b'BMSG' + b'\x00' * 12 + struct.pack('<II', len(blob1), len(comp1)) + comp1
        # Second DNBC block stored raw
        buf += b'\x00' * 16 + blob2
        got = sp.ue3_shaders(buf, 'GlobalShaderCache-NX.bin')
        self.assertEqual(len(got), 2)
        self.assertEqual([s[1] for s in got], ['vs', 'ps'])
        self.assertEqual(got[0][2], vs_ctl)
        self.assertEqual(got[0][3], vs_code)
        self.assertEqual(got[1][2], fs_ctl)
        self.assertEqual(got[1][3], fs_code)

    def test_ue3_dnbc_direct(self):
        vs_ctl, vs_code = _make_nvn_shader(1)
        fs_ctl, fs_code = _make_nvn_shader(5)
        blob1 = _make_dnbc_blob(vs_ctl, vs_code)
        blob2 = _make_dnbc_blob(fs_ctl, fs_code)
        comp1 = lz4.block.compress(blob1, store_size=False)
        off1 = 16 + 8
        buf = b'BMSG' + b'\x00' * 12 + struct.pack('<II', len(blob1), len(comp1)) + comp1
        off2 = len(buf) + 16
        buf += b'\x00' * 16 + blob2
        full = sp.ue3_shaders(buf, '/GlobalShaderCache-NX.bin')
        # DIRECT_FORMS must match the emitted #UE3@<off>+<inner> labels and extract the same offsets
        offs = []
        for where, _, _, _ in full:
            m = sp.DIRECT_FORMS.search(where)
            self.assertIsNotNone(m, f'DIRECT_FORMS did not match {where}')
            offs.append(int(m.group(5), 16))
        self.assertEqual(offs, [off1, off2])
        direct = sp.ue3_dnbc_direct(buf, '/GlobalShaderCache-NX.bin', offs)
        self.assertEqual(direct, full)


if __name__ == '__main__':
    unittest.main()
