"""Unreal Engine 3 shader caches (Batman: Arkham Knight, BioShock Infinite, XCOM 2 Collection), without game data: package chunks (Oodle, zlib, LZ4, a whole-file chunk), shader records,
DNBC blocks, the paired control and code arrays (ssr_ue3.unified_shaders) and the key mask (shader_key_skip)."""
import os
from pathlib import Path
import struct
import sys
import unittest
import zlib

os.environ.setdefault('DM_GAME', '010015100B514000')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import shader_split
import ssr_ue3


def shader(seed, code_len=0x100):
    """A pixel shader: a code area (graphics header, SPH stage 5) and its 0x880-byte control section"""
    code = bytearray(code_len); code[:4] = shader_split.GFX_MAGIC; struct.pack_into('<I', code, 0x30, 5 << 10); code[0x80:0x84] = struct.pack('<I', seed)
    ctl = bytearray(0x880); ctl[:4] = shader_split.CTL_MAGIC; struct.pack_into('<I', ctl, 0x704, code_len); ctl[0x7d0:0x7e8] = bytes([seed & 0xff]) * 0x18
    return bytes(code), bytes(ctl)


def record(code, ctl, extra=False):
    """A cache record: u32 length, u32 code area length, u32 control length (one more u32 in the global cache), the code area, then the control section"""
    head = struct.pack('<III', len(code) + len(ctl) + 0x10, len(code), len(ctl)) + (b'\0\0\0\0' if extra else b'')
    return head + code + ctl


def dnbc(code, ctl, extra=bytes(16)):
    """BioShock Infinite's DNBC block: 'DNBC', u32 version 1, then (size, offset) of the code area, the control section and an extra area, offsets from +0x20"""
    return struct.pack('<4s7I', b'DNBC', 1, len(code), 0, len(ctl), len(code), len(extra), len(code) + len(ctl)) + code + ctl + extra


def lz4_chunk(body, block=0x20000):
    """One compressed chunk of LZ4 blocks (a block LZ4 cannot shrink is stored whole)"""
    import lz4.block
    blocks = [body[i:i + block] for i in range(0, len(body), block)]
    stored = [c if len(c := lz4.block.compress(b, store_size=False)) < len(b) else b for b in blocks]
    return shader_split.UE3_TAG + struct.pack('<III', block, sum(map(len, stored)), len(body)) + b''.join(struct.pack('<II', len(s), len(b)) for s, b in zip(stored, blocks)) + b''.join(stored)


def package(body, block=0x40, compress=None):
    """An Unreal Engine 3 package of file version 864: a summary, then one compressed chunk of the body in blocks of `block` bytes"""
    blocks = [body[i:i + block] for i in range(0, len(body), block)]
    stored = [compress(b) if compress else b for b in blocks]
    chunk = shader_split.UE3_TAG + struct.pack('<III', block, sum(map(len, stored)), len(body)) + b''.join(struct.pack('<II', len(s), len(b)) for s, b in zip(stored, blocks))
    summary = shader_split.UE3_TAG + struct.pack('<HH', 864, 0x80e3) + b'summary.'
    return summary + chunk + b''.join(stored), summary


def unified(shaders, tails=None):
    """XCOM 2's paired arrays: {u32 length, the control sections, each followed by its engine entries} then {u32 length, the code areas in the same order}"""
    tails = tails or [b''] * len(shaders)
    a = b''.join(ctl + t for (_, ctl), t in zip(shaders, tails))
    b = b''.join(code for code, _ in shaders)
    return struct.pack('<I', len(a)) + a + struct.pack('<I', len(b)) + b


def headerless_cs(seed, code_len=0x80):
    """A compute shader whose code area has no header (instructions from +0: a scheduling word first) and whose control section names its thread group (+0x748)"""
    code = bytearray(code_len); struct.pack_into('<Q', code, 0, 0x001f8000fc0007e0 + seed)
    ctl = bytearray(0x880); ctl[:4] = shader_split.CTL_MAGIC; struct.pack_into('<I', ctl, 0x20, 0x880); struct.pack_into('<I', ctl, 0x704, code_len)
    struct.pack_into('<3I', ctl, 0x748, 64, 1, 1)
    return bytes(code), bytes(ctl)


class Ue3CacheTests(unittest.TestCase):
    def setUp(self):
        self.real_oodle, self.real_skip = shader_split.oodle, shader_split.KEY_SKIP
        self.calls = []
        def fake_oodle(comp, n):   # stands in for the game's decoder in the Mac host (DM_OODLE_SERVE): the "compressed" block is the raw one behind a two-byte header
            self.calls.append(len(comp)); self.assertEqual(comp[:2], b'\x8c\x0a'); return comp[2:2 + n]
        shader_split.oodle = fake_oodle

    def tearDown(self):
        shader_split.oodle, shader_split.KEY_SKIP = self.real_oodle, self.real_skip

    def test_package_tag_tells_ue3_from_ue4(self):
        self.assertTrue(shader_split.ue3_package(shader_split.UE3_TAG + struct.pack('<HH', 864, 0x80e3)))
        self.assertFalse(shader_split.ue3_package(shader_split.UE3_TAG + struct.pack('<i', -7)))   # Unreal Engine 4's legacy file version
        for bs in (0x10000, 0x20000, 0x40000, 0x200000):   # BioShock Infinite, XCOM 2 (0x200000): a package compressed whole, its first chunk at 0 (the block size after the tag)
            self.assertTrue(shader_split.ue3_package(shader_split.UE3_TAG + struct.pack('<I', bs)))

    def test_chunks_zlib_stored_and_oodle(self):
        body = b''.join(record(*shader(i)) for i in range(3))
        for compress, oodle_calls in ((zlib.compress, 0), (None, 0), (lambda b: b'\x8c\x0a' + b + b'pad', None)):
            self.calls.clear()
            d, summary = package(body, compress=compress)
            self.assertEqual(shader_split.ue3_body(d, 'p.xxx'), summary + body)
            if oodle_calls is not None: self.assertEqual(len(self.calls), oodle_calls)
            else: self.assertTrue(self.calls)

    def test_chunks_must_run_to_the_end(self):
        d, _ = package(record(*shader(1)))
        with self.assertRaisesRegex(SystemExit, 'no compressed chunk'):
            shader_split.ue3_body(d + b'trailing', 'p.xxx')

    def test_lz4_chunks_and_zero_padding(self):
        summary = shader_split.UE3_TAG + struct.pack('<HH', 0x2dc, 0) + b'summary.' * 8
        body = b'BIOSHOCK_UE3_BODY_' * 100
        self.assertEqual(shader_split.ue3_body(summary + lz4_chunk(body) + bytes(0x8000), 'p.xxx'), summary + body)
        self.assertEqual(self.calls, [], 'LZ4 blocks are not sent to the Oodle decoder')

    def test_whole_file_package(self):
        body = shader_split.UE3_TAG + struct.pack('<HH', 0x2dc, 0) + b'STARTUP_PKG_' * 200
        self.assertEqual(shader_split.ue3_body(lz4_chunk(body) + bytes(0x4000), 'Startup.xxx'), body)

    def test_dnbc_blocks_lz4_raw_and_direct(self):
        import lz4.block
        (vc, vk), (pc, pk) = shader(1), shader(2)
        vc = vc[:0x30] + struct.pack('<I', 1 << 10) + vc[0x34:]   # a vertex shader (SPH stage 1)
        b1, b2 = dnbc(vc, vk), dnbc(pc, pk)
        z1 = lz4.block.compress(b1, store_size=False)
        d = b'BMSG' + bytes(12) + struct.pack('<II', len(b1), len(z1)) + z1 + bytes(16) + b2   # an LZ4 block with its sizes before it, then a stored block
        got = shader_split.ue3_shaders(d, '/GlobalShaderCache-NX.bin')
        self.assertEqual([(st, ctl, code) for _, st, ctl, code in got], [('vs', vk, vc), ('ps', pk, pc)])
        offs = [int(shader_split.DIRECT_FORMS.search(w).group(5), 16) for w, *_ in got]
        self.assertEqual(offs, [24, 24 + len(z1) + 16])
        self.assertEqual(shader_split.ue3_dnbc_direct(d, '/GlobalShaderCache-NX.bin', offs), got)

    def test_records_of_both_caches(self):
        shaders = [shader(i, 0x100 + 0x80 * (i % 2)) for i in range(4)]
        d = b'BMSG' + b'\0' * 12 + b''.join(record(c, k, extra=i % 2 == 0) for i, (c, k) in enumerate(shaders))
        got = shader_split.ue3_shaders(d, 'g.bin')
        self.assertEqual([(st, ctl, code) for _, st, ctl, code in got], [('ps', k, c) for c, k in shaders])
        self.assertTrue(all('#UE3@' in w for w, *_ in got))   # single-stage programs (separable_pairs)

    def _xcom_shaders(self):
        out = []
        for i in range(3):
            code, ctl = shader(i, 0x100 + 0x80 * i)
            ctl = bytearray(ctl); struct.pack_into('<I', ctl, 0x20, 0x880); out.append((code, bytes(ctl)))
        return out + [headerless_cs(7)]

    def test_unified_arrays(self):
        shaders = self._xcom_shaders()
        tails = [struct.pack('<3I', 0x20000d, 0, 1) * 2, b'', struct.pack('<3I', 0x20000c, 8, 1) + bytes(4), b'']   # the engine's entries after some control sections
        body = b'names and exports' + unified(shaders, tails) + b'more export data'
        got = ssr_ue3.unified_shaders(shader_split, body, '/UniShaderBuffer-NX64.upk')
        self.assertEqual([(st, ctl, code) for _, st, ctl, code in got], [('ps', k, c) for c, k in shaders[:3]] + [('cs', shaders[3][1], shaders[3][0])])
        self.assertTrue(all(ssr_ue3.UNIFIED in w and not shader_split.DIRECT_FORMS.search(w) for w, *_ in got))
        self.assertTrue(all(any(t in w for t in shader_split.SINGLE_STAGE) for w, *_ in got))   # single-stage programs (separable_pairs)

    def test_unified_arrays_must_end_together(self):
        shaders = self._xcom_shaders()
        arr = bytearray(unified(shaders)); struct.pack_into('<I', arr, len(arr) - sum(len(c) for c, _ in shaders) - 4, sum(len(c) for c, _ in shaders) + 0x40)
        with self.assertRaisesRegex(SystemExit, 'not at the end of the code array'):
            ssr_ue3.unified_shaders(shader_split, bytes(arr) + bytes(0x40), '/u.upk')
        self.assertEqual(ssr_ue3.unified_shaders(shader_split, b'no shaders here' * 8, '/u.upk'), [])

    def test_refused_block_outside_the_arrays(self):
        """XCOM 2: the ooz worker refuses the package's first block (its tables, Oodle type 2); the arrays after it are read. A refused block inside them costs the file"""
        import tempfile
        arrays = unified(self._xcom_shaders())
        head = b'\x8c\x02' + b'T' * 0x3d   # the block of the tables, which the decoder refuses (shorter than its raw 0x40 bytes: not a stored block)
        def fake_ask(comp, n): return (None, False) if comp[:2] == b'\x8c\x02' else (comp[2:2 + n], False)
        def fake_oodle(comp, n):
            s, _ = fake_ask(comp, n)
            if s is None: shader_split.red(f'the ooz worker failed on a {len(comp)} → {n} byte stream')
            return s
        real_ask = shader_split.oodle_ask
        shader_split.oodle, shader_split.oodle_ask = fake_oodle, fake_ask
        try:
            for refused_at, ok in ((0, True), (0x40 + 0x880, False)):
                body = bytes(0x40) + arrays
                blocks = [body[i:i + 0x40] for i in range(0, len(body), 0x40)]
                stored = [(head if i * 0x40 == refused_at else b'\x8c\x0a' + b + b'pad') for i, b in enumerate(blocks)]
                chunk = shader_split.UE3_TAG + struct.pack('<III', 0x40, sum(map(len, stored)), len(body)) + b''.join(struct.pack('<II', len(s), len(b)) for s, b in zip(stored, blocks))
                d = shader_split.UE3_TAG + struct.pack('<HH', 846, 108) + b'summary.' + chunk + b''.join(stored)
                with tempfile.TemporaryDirectory() as t:
                    path = os.path.join(t, 'UniShaderBuffer-NX64.upk')
                    with open(path, 'wb') as f: f.write(d)
                    found = shader_split.Shaders()
                    if ok:
                        rel, keys, *_ = ssr_ue3.scan(shader_split, path, 'UniShaderBuffer-NX64.upk', d[:16], (path, 'UniShaderBuffer-NX64.upk'), found, {})
                        self.assertEqual(len(keys), 4)
                    else:
                        with self.assertRaisesRegex(SystemExit, 'decoder could not decode'):
                            ssr_ue3.scan(shader_split, path, 'UniShaderBuffer-NX64.upk', d[:16], (path, 'UniShaderBuffer-NX64.upk'), found, {})
        finally:
            shader_split.oodle_ask = real_ask

    def test_whole_file_package_of_2mb_blocks(self):
        body = shader_split.UE3_TAG + struct.pack('<HH', 846, 108) + b'XCOM_ENGINE_' * 200
        self.assertEqual(shader_split.ue3_body(lz4_chunk(body, block=0x200000), 'Engine.xxx'), body)

    def test_key_skip_masks_the_compile_information(self):
        (c1, k1), (_, k2) = shader(1), shader(2)
        k2 = k1[:0x7d0] + k2[0x7d0:0x7e8] + k1[0x7e8:]   # the same section but its compile information
        shader_split.KEY_SKIP = (0, 0)
        self.assertNotEqual(shader_split.skey(k1, c1), shader_split.skey(k2, c1))
        self.assertFalse(shader_split.same_shader((k1, c1), (k2, c1)))
        shader_split.KEY_SKIP = (0x7d0, 0x18)
        self.assertEqual(shader_split.skey(k1, c1), shader_split.skey(k2, c1))
        self.assertTrue(shader_split.same_shader((k1, c1), (k2, c1)))
        self.assertEqual(shader_split.skey(k1, c1), shader_split.hashlib.sha256(k1[:0x7d0] + bytes(0x18) + k1[0x7e8:] + c1).hexdigest()[:16])


if __name__ == '__main__':
    unittest.main()
