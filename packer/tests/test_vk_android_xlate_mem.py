"""Tests for the zero-temp binary batch translator protocol (vk_android_xlate_mem.py and dmsh_xlate_android/NativeBatch.cs).

Verifies:
  1. Binary request/response encoding and decoding across all shader stages and optional metadata fields.
  2. End-to-end bit-for-bit SPIR-V and reflection equivalence between dmsh_xlate_batch_mem (in-memory binary,
     both single-threaded and multi-threaded) and legacy dmsh_xlate_main (JSON + temp files) when DMSH_TEST_XLATE_LIB
     points to a built libdmsh_xlate shared library.
"""
import ctypes
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / 'packer'
sys.path.insert(0, str(TOOLS))
import vk_android_xlate_mem as xmem  # noqa: E402

# Minimal Ampere SM86 instructions (from test_dmsh_base_instance.py)
EXIT = (0x000fea0003800000, 0x000000000000794d)
STG = (0x000fe2000c101904, 0x0000000002007986)


def sm86_inst(hi, lo): return struct.pack('<QQ', lo, hi)
def sm86_mov_c0(offset): return sm86_inst(0x000fe20000000f00, 0x0000000000007a02 | (offset // 4) << 40)
def sm86_vs_program(offset=0x644): return bytes(0x80) + sm86_mov_c0(offset) + sm86_inst(*STG) + sm86_inst(*EXIT)


class BinaryCodec(unittest.TestCase):
    def test_encode_request_all_fields(self):
        job = {
            'key': '0123456789abcdef', 'stage': 'ms', 'arch': 'sm86', 'debug': True, 'reduced': True,
            'early_fragment_tests': False, 'gs_passthrough': False, 'subgroup_size': 64, 'ssbo_align': 64,
            'shared': 4096, 'shared_max': 32768, 'gather_bias': 8, 'stage_bank': 3, 'mesh_topology': 3,
            'gl_depth_spec': 0, 'local': [32, 1, 1],
            'tex': {'0': '2d', '3': {'type': 'cube'}},
            'img': {'0': {'type': '3d', 'fmt': 'Rgba16f'}, '1': {'fmt': 'R32ui'}},
            'attr': {'0': 'uint', '2': 'sint'},
            'fout': {'0': 'float', '1': 'uint'},
            'nvn2_cs': [1, 2, 3, 4, 5, 6, 7],
            'mesh': [64, 64, 128, 0, 1, 2, 3, 4, 5, 6, 7, -1, 8],
            'stage_memory': [1, 2],
        }
        req = xmem.encode_batch_request([(job, b'\x11\x22\x33\x44', b'\xaa\xbb')])
        self.assertTrue(req.startswith(xmem.REQ_MAGIC))
        self.assertEqual(struct.unpack_from('<I', req, 8)[0], 1)

    def test_decode_response_ok_and_error(self):
        # Craft a synthetic DMXR1 response with 1 ok shader (with mesh, shared_spill, fetch1d, textures) and 1 error shader
        buf = bytearray(xmem.RESP_MAGIC)
        buf += struct.pack('<III', 2, 1, 1)
        # Job 0: ok
        spv_bytes = b'\x03\x02\x23\x07' + bytes(16)
        buf += struct.pack('<B', 0)
        buf += struct.pack('<I', len(spv_bytes)) + spv_bytes
        buf += struct.pack('<I', 0)  # no reader_spv
        buf += struct.pack('<iBi', 0, 1, 0x3)  # geometry_stride, uses_frag_coord, frag_out_map
        buf += struct.pack('<H3i', 1, 1, 0, 64)  # 1 cbuf
        buf += struct.pack('<H5i', 1, 2, 0, 0, 16, 1)  # 1 sbuf
        # 1 texture with tbx=2
        fmt = b'R8G8B8A8Unorm'
        buf += struct.pack('<H7iBH', 1, 3, 2, 2, 0x20, 1, 0, 2, 0, len(fmt)) + fmt
        buf += struct.pack('<H', 0)  # 0 images
        note = b'test note'
        buf += struct.pack('<HH', 1, len(note)) + note
        buf += struct.pack('<B2i', 1, 2048, 512)  # shared_spill
        buf += struct.pack('<H2i', 2, 0, 5)  # fetch1d
        buf += struct.pack('<B2iHiHi', 1, 64, 32, 1, 0, 1, 1)  # mesh
        # Job 1: error
        err = b'InvalidOperationException: bad code'
        buf += struct.pack('<BH', 1, len(err)) + err

        jobs = [{'key': 'a' * 16, 'stage': 'ms'}, {'key': 'b' * 16, 'stage': 'ps'}]
        ok, bad, res = xmem.decode_batch_response(bytes(buf), jobs)
        self.assertEqual((ok, bad), (1, 1))
        self.assertTrue(res[0][0])
        self.assertEqual(res[0][1], spv_bytes)
        r0 = res[0][2]
        self.assertEqual(r0['key'], 'a' * 16)
        self.assertEqual(r0['stage'], 'ms')
        self.assertTrue(r0['uses_frag_coord'])
        self.assertEqual(r0['frag_out_map'], 3)
        self.assertEqual(r0['cbufs'], [{'binding': 1, 'slot': 0, 'fixed': 64}])
        self.assertEqual(r0['sbufs'], [{'binding': 2, 'slot': 0, 'cb_slot': 0, 'cb_offset': 16, 'flags': 1}])
        self.assertEqual(r0['textures'][0]['tbx'], 2)
        self.assertEqual(r0['notes'], ['test note'])
        self.assertEqual(r0['shared_spill'], {'bytes': 2048, 'workgroup': 512})
        self.assertEqual(r0['fetch1d'], [0, 5])
        self.assertEqual(r0['mesh'], {'max_vertices': 64, 'max_primitives': 32, 'vertex_locations': [0], 'primitive_locations': [1]})
        self.assertEqual(res[1], (False, 'InvalidOperationException: bad code', None, None))

    def test_truncated_response_rejected(self):
        with self.assertRaises(ValueError):
            xmem.decode_batch_response(b'DMXR1', [{'key': 'k', 'stage': 'vs'}])


@unittest.skipUnless(os.environ.get('DMSH_TEST_XLATE_LIB'), 'set DMSH_TEST_XLATE_LIB to a built libdmsh_xlate shared library')
class NativeLibraryEquivalence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib_path = os.environ['DMSH_TEST_XLATE_LIB']
        cls.cdll = ctypes.CDLL(cls.lib_path)
        cls.main_fn = cls.cdll.dmsh_xlate_main
        cls.main_fn.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_char_p), ctypes.c_char_p]
        cls.main_fn.restype = ctypes.c_int
        cls.mem = xmem.bind_mem_api(cls.cdll)

    def test_abi_exported(self):
        self.assertIsNotNone(self.mem, 'library must export dmsh_xlate_abi / dmsh_xlate_batch_mem / dmsh_xlate_free_buf')

    def test_bit_identical_to_legacy_main_and_parallel_deterministic(self):
        offsets = [0x644, 0x640, 0x648, 0x100, 0x120, 0x140, 0x200, 0x240]
        items = []
        with tempfile.TemporaryDirectory(prefix='xmem_eq_') as d:
            jobs_json = []
            for idx, off in enumerate(offsets):
                key = f'{idx + 1:016x}'
                code = sm86_vs_program(off)
                c1 = struct.pack('<4I', 0x10, 0x20, 0x30, 0x40)
                cp = os.path.join(d, key + '.bin')
                with open(cp, 'wb') as f: f.write(code)
                job = {
                    'key': key, 'stage': 'vs', 'code': cp, 'arch': 'sm86',
                    'tex': {}, 'img': {}, 'attr': {}, 'fout': {}, 'c1': c1.hex(),
                    'debug': True, 'reduced': True, 'subgroup_size': 64, 'ssbo_align': 64,
                    'gs_passthrough': False, 'shared_max': 32768, 'gather_bias': 8,
                }
                jobs_json.append(job)
                items.append((job, code, c1))

            jp = os.path.join(d, 'jobs.json')
            with open(jp, 'w') as f: json.dump(jobs_json, f)
            out_dir = os.path.join(d, 'out')
            log_path = os.path.join(d, 'log.txt')
            argv = (ctypes.c_char_p * 2)(jp.encode(), out_dir.encode())
            rc_legacy = self.main_fn(2, argv, log_path.encode())
            self.assertEqual(rc_legacy, 0)

            rc_seq, dec_seq = xmem.call_batch_mem(*self.mem, items, threads=1)
            rc_par, dec_par = xmem.call_batch_mem(*self.mem, items, threads=4)
            self.assertEqual((rc_seq, rc_par), (0, 0))
            self.assertEqual(dec_seq, dec_par, 'parallel translation must be bit-identical to single-threaded')

            for job, (ok, spv_bytes, res_dict, reader) in zip(jobs_json, dec_seq):
                self.assertTrue(ok)
                self.assertIsNone(reader)
                key = job['key']
                legacy_spv = Path(out_dir, key + '.spv').read_bytes()
                legacy_res = json.loads(Path(out_dir, key + '.res.json').read_text())
                self.assertEqual(spv_bytes, legacy_spv, f'{key}: SPIR-V bytes differ')
                self.assertEqual(res_dict, legacy_res, f'{key}: reflection JSON differs')


if __name__ == '__main__':
    unittest.main()
