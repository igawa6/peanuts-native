"""Binary in-memory batch wire protocol (DMXL1 / DMXR1) for libdmsh_xlate (packer/dmsh_xlate_android/NativeBatch.cs).

Eliminates per-shader temporary files (.bin, job.json, .spv, .res.json, log.txt) and System.Text.Json
serialization/deserialization between vk_android_build.py and libdmsh_xlate while keeping output SPIR-V
and reflection metadata byte-identical to dmsh_xlate_main.
"""
import ctypes
import struct

REQ_MAGIC = b'DMXL1\x00\x00\x00'
RESP_MAGIC = b'DMXR1\x00\x00\x00'

STAGE_TO_ID = {'vs': 0, 'hs': 1, 'ds': 2, 'gs': 3, 'ps': 4, 'cs': 5, 'ts': 6, 'ms': 7}
ID_TO_STAGE = {v: k for k, v in STAGE_TO_ID.items()}
SAMPLER_TYPE_TO_CODE = {
    '2d': 0, '1d': 1, '1darray': 2, 'buffer': 3, '2darray': 4,
    '2dms': 5, '2dmsarray': 6, '3d': 7, 'cube': 8, 'cubearray': 9,
}
ATTR_TYPE_TO_CODE = {'float': 0, 'sint': 1, 'uint': 2}

FLAG_ARCH_SM86 = 1 << 0
FLAG_DEBUG = 1 << 1
FLAG_REDUCED = 1 << 2
FLAG_EARLY_FRAG = 1 << 3
FLAG_GS_PASSTHROUGH = 1 << 4
FLAG_HAS_SSBO_ALIGN = 1 << 5
FLAG_HAS_GEOM_TOPO = 1 << 6
FLAG_SOFTFLOAT64 = 1 << 7

_JOB_FIXED = struct.Struct('<BI12i')
_RESP_HEAD = struct.Struct('<8sIII')
_CBUF = struct.Struct('<3i')
_SBUF = struct.Struct('<5i')
_TEX_HEAD = struct.Struct('<7iBH')


def _pack_str16(buf, s):
    b = s.encode('utf-8') if s else b''
    if len(b) > 0xFFFF: b = b[:0xFFFF]
    buf += struct.pack('<H', len(b))
    buf += b


def _pack_i32_list16(buf, arr):
    if not arr:
        buf += b'\x00\x00'
        return
    buf += struct.pack(f'<H{len(arr)}i', len(arr), *arr)


def encode_batch_request(items):
    """Encode [(job_dict, code_bytes, c1_bytes), ...] into a DMXL1 binary request buffer."""
    out = bytearray(REQ_MAGIC)
    out += struct.pack('<I', len(items))
    for job, code, c1 in items:
        _pack_str16(out, job['key'])
        stage = STAGE_TO_ID[job['stage']]
        flags = 0
        if job.get('arch') == 'sm86': flags |= FLAG_ARCH_SM86
        if job.get('debug', True) is not False: flags |= FLAG_DEBUG
        if job.get('reduced'): flags |= FLAG_REDUCED
        if job.get('early_fragment_tests'): flags |= FLAG_EARLY_FRAG
        if job.get('gs_passthrough', True) is not False: flags |= FLAG_GS_PASSTHROUGH
        has_ssbo = job.get('ssbo_align') is not None
        if has_ssbo: flags |= FLAG_HAS_SSBO_ALIGN
        has_gtopo = job.get('geometry_topology') is not None
        if has_gtopo: flags |= FLAG_HAS_GEOM_TOPO
        if job.get('softfloat64'): flags |= FLAG_SOFTFLOAT64

        loc = job.get('local') or ()
        lx = int(loc[0]) if len(loc) > 0 else 1
        ly = int(loc[1]) if len(loc) > 1 else 1
        lz = int(loc[2]) if len(loc) > 2 else 1

        out += _JOB_FIXED.pack(
            stage, flags,
            int(job.get('subgroup_size', 32)),
            int(job['ssbo_align']) if has_ssbo else 16,
            int(job.get('shared', 0) or 0),
            int(job.get('shared_max', 0) or 0),
            int(job.get('gather_bias', 0) or 0),
            int(job['stage_bank']) if job.get('stage_bank') is not None else -1,
            int(job['geometry_topology']) if has_gtopo else 3,
            int(job.get('mesh_topology', 3)),
            int(job['gl_depth_spec']) if job.get('gl_depth_spec') is not None else -1,
            lx, ly, lz,
        )
        out += struct.pack('<I', len(code)); out += code
        out += struct.pack('<I', len(c1)); out += c1

        tex = job.get('tex') or {}
        tex_entries = []
        for k, v in tex.items():
            tstr = v.get('type') if isinstance(v, dict) else v
            if tstr is not None:
                tex_entries.append((int(k), SAMPLER_TYPE_TO_CODE.get(tstr, 0)))
        out += struct.pack('<H', len(tex_entries))
        for slot, tc in tex_entries:
            out += struct.pack('<iB', slot, tc)

        img = job.get('img') or {}
        out += struct.pack('<H', len(img))
        for k, v in img.items():
            if isinstance(v, dict):
                tstr = v.get('type')
                tc = 0xFF if tstr is None else SAMPLER_TYPE_TO_CODE.get(tstr, 0)
                fmt = v.get('fmt') or ''
            else:
                tc = 0xFF if v is None else SAMPLER_TYPE_TO_CODE.get(v, 0)
                fmt = ''
            out += struct.pack('<iB', int(k), tc)
            _pack_str16(out, fmt)

        attr = job.get('attr') or {}
        out += struct.pack('<B', len(attr))
        for k, v in attr.items():
            out += struct.pack('<BB', int(k), ATTR_TYPE_TO_CODE.get(v, 0))

        fout = job.get('fout') or {}
        out += struct.pack('<B', len(fout))
        for k, v in fout.items():
            out += struct.pack('<BB', int(k), ATTR_TYPE_TO_CODE.get(v, 0))

        _pack_i32_list16(out, job.get('nvn2_cs'))
        _pack_i32_list16(out, job.get('mesh'))
        _pack_i32_list16(out, job.get('stage_memory'))
    return bytes(out)


def _read_tex_list(mv, pos):
    count, = struct.unpack_from('<H', mv, pos); pos += 2
    out = []
    for _ in range(count):
        binding, typ, cbuf_slot, handle, arr, flags, tbx, sep, flen = _TEX_HEAD.unpack_from(mv, pos)
        pos += _TEX_HEAD.size
        fmt = bytes(mv[pos:pos + flen]).decode('utf-8', 'replace'); pos += flen
        entry = {
            'binding': binding, 'type': typ, 'format': fmt, 'cbuf_slot': cbuf_slot,
            'handle': handle, 'array': arr, 'separate': bool(sep), 'flags': flags,
        }
        if tbx >= 0: entry['tbx'] = tbx
        out.append(entry)
    return out, pos


def decode_batch_response(data, jobs):
    """Decode a DMXR1 binary response buffer -> (ok_count, bad_count, [(ok, spv_or_err, res_dict, reader_spv)])."""
    mv = memoryview(data)
    if len(mv) < _RESP_HEAD.size:
        raise ValueError('truncated DMXR1 response header')
    magic, count, ok_count, bad_count = _RESP_HEAD.unpack_from(mv, 0)
    if magic != RESP_MAGIC or count != len(jobs):
        raise ValueError(f'bad DMXR1 header (magic={magic!r}, count={count}, expected={len(jobs)})')
    pos = _RESP_HEAD.size
    results = []
    for job in jobs:
        status = mv[pos]; pos += 1
        if status != 0:
            elen, = struct.unpack_from('<H', mv, pos); pos += 2
            err = bytes(mv[pos:pos + elen]).decode('utf-8', 'replace'); pos += elen
            results.append((False, err, None, None))
            continue
        spv_len, = struct.unpack_from('<I', mv, pos); pos += 4
        spv_bytes = bytes(mv[pos:pos + spv_len]); pos += spv_len
        r_len, = struct.unpack_from('<I', mv, pos); pos += 4
        reader_spv = bytes(mv[pos:pos + r_len]) if r_len else None; pos += r_len
        gstride, uses_fc, frag_map = struct.unpack_from('<iBi', mv, pos); pos += 9

        ncbuf, = struct.unpack_from('<H', mv, pos); pos += 2
        cbufs = []
        for _ in range(ncbuf):
            b, s, fx = _CBUF.unpack_from(mv, pos); pos += _CBUF.size
            cbufs.append({'binding': b, 'slot': s, 'fixed': fx})

        nsbuf, = struct.unpack_from('<H', mv, pos); pos += 2
        sbufs = []
        for _ in range(nsbuf):
            b, s, cs, co, fl = _SBUF.unpack_from(mv, pos); pos += _SBUF.size
            sbufs.append({'binding': b, 'slot': s, 'cb_slot': cs, 'cb_offset': co, 'flags': fl})

        textures, pos = _read_tex_list(mv, pos)
        images, pos = _read_tex_list(mv, pos)

        nnotes, = struct.unpack_from('<H', mv, pos); pos += 2
        notes = []
        for _ in range(nnotes):
            nlen, = struct.unpack_from('<H', mv, pos); pos += 2
            notes.append(bytes(mv[pos:pos + nlen]).decode('utf-8', 'replace')); pos += nlen

        res = {
            'key': job['key'], 'stage': job['stage'], 'notes': notes,
            'cbufs': cbufs, 'sbufs': sbufs, 'textures': textures, 'images': images,
            'geometry_stride': gstride, 'uses_frag_coord': bool(uses_fc), 'frag_out_map': frag_map,
        }

        has_spill = mv[pos]; pos += 1
        if has_spill:
            sbytes, swg = struct.unpack_from('<2i', mv, pos); pos += 8
            res['shared_spill'] = {'bytes': sbytes, 'workgroup': swg}

        nf1d, = struct.unpack_from('<H', mv, pos); pos += 2
        if nf1d:
            res['fetch1d'] = list(struct.unpack_from(f'<{nf1d}i', mv, pos)); pos += 4 * nf1d

        has_mesh = mv[pos]; pos += 1
        if has_mesh:
            mv_max, mp_max = struct.unpack_from('<2i', mv, pos); pos += 8
            nv, = struct.unpack_from('<H', mv, pos); pos += 2
            vlocs = list(struct.unpack_from(f'<{nv}i', mv, pos)) if nv else []; pos += 4 * nv
            np_, = struct.unpack_from('<H', mv, pos); pos += 2
            plocs = list(struct.unpack_from(f'<{np_}i', mv, pos)) if np_ else []; pos += 4 * np_
            res['mesh'] = {
                'max_vertices': mv_max, 'max_primitives': mp_max,
                'vertex_locations': vlocs, 'primitive_locations': plocs,
            }

        results.append((True, spv_bytes, res, reader_spv))
    return ok_count, bad_count, results


def bind_mem_api(cdll):
    """Attach dmsh_xlate_batch_mem bindings if the library exports ABI >= 1 -> (batch_fn, free_fn) or None."""
    try:
        abi_fn = cdll.dmsh_xlate_abi
        batch_fn = cdll.dmsh_xlate_batch_mem
        free_fn = cdll.dmsh_xlate_free_buf
    except AttributeError:
        return None
    abi_fn.argtypes, abi_fn.restype = [], ctypes.c_int
    if abi_fn() < 1:
        return None
    batch_fn.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_int)]
    batch_fn.restype = ctypes.c_int
    free_fn.argtypes, free_fn.restype = [ctypes.c_void_p], None
    return batch_fn, free_fn


def call_batch_mem(batch_fn, free_fn, items, threads=1):
    """Translate [(job, code, c1), ...] in memory via dmsh_xlate_batch_mem -> (rc, [(ok, spv_or_err, res, reader_spv)])."""
    req = encode_batch_request(items)
    out_ptr = ctypes.c_void_p()
    out_len = ctypes.c_int(0)
    rc = batch_fn(req, len(req), max(1, int(threads)), ctypes.byref(out_ptr), ctypes.byref(out_len))
    try:
        if rc not in (0, 1) or not out_ptr.value or out_len.value <= 0:
            return rc, None
        raw = ctypes.string_at(out_ptr.value, out_len.value)
    finally:
        if out_ptr.value:
            free_fn(out_ptr.value)
    _, _, decoded = decode_batch_response(raw, [it[0] for it in items])
    return rc, decoded
