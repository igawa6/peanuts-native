# PAK2 archives (PackData/*.pak2: Teenage Mutant Ninja Turtles: Splintered Fate, 01005CF01E784000).
# A reader of shader_split.py: shader_readers.py has the contract and the order
#
# A PAK2 archive is a 48-byte header (<4sHHQQQ: PAK2, version 1, flags, entry count, footer
# offset, field6), the entries, then a footer of 32-byte records: {u64 hash, u32 offset, u32
# compressed size, u32 span, u32 decompressed size, 7 zero bytes, u8 compression type at +31}
# (0 = stored, 1 = zlib). Most entries are RSC0 resources: a 32-byte header (RSC0, u32 payload
# length = entry length - 0x20, u32 uncompressed length, u32 flag, zeros) then a payload. Flag 0
# is a raw descriptor (a CFF0 material record); flag 1 is a second zlib layer over a whole
# pre-compiled GLSLC output, which a scan of the outer entry alone never sees. Each such output
# is scanned like a loose file, as zip_shaders scans a member.
import struct
import zlib

MAGICS = ((4, b'\x01\x00'),)   # version 1 after the PAK2 tag (the tag itself is ssr_heaps' claim; scan checks the whole header)
JOB = None


def _entries(data):
    """[(index, decompressed bytes)] of a PAK2 archive, or None when the header does not read"""
    if len(data) < 48:
        return None
    magic, _ver, _flags, count, footer_off, _h = struct.unpack_from('<4sHHQQQ', data, 0)
    if magic != b'PAK2' or footer_off + count * 32 > len(data):
        return None
    out = []
    for i in range(count):
        r = data[footer_off + i * 32: footer_off + (i + 1) * 32]
        _hash, off, csize, _span, dsize = struct.unpack_from('<QIIII', r, 0)
        if off + csize > len(data):
            continue
        comp = r[31]
        if comp == 1:
            try:
                blob = zlib.decompress(data[off:off + csize])
            except zlib.error:
                continue
        elif comp == 0:
            blob = data[off:off + csize]
        else:
            continue
        if len(blob) != dsize:
            continue
        out.append((i, blob))
    return out


def _rsc0_payload(blob):
    """The payload of an RSC0 entry, inflated when its flag says zlib, or None"""
    if len(blob) < 0x20 or blob[:4] != b'RSC0':
        return None
    payload_len, uncompressed_len, flag = struct.unpack_from('<III', blob, 4)
    if payload_len != len(blob) - 0x20:
        return None
    payload = blob[0x20:]
    if flag == 1:
        try:
            inflated = zlib.decompress(payload)
        except zlib.error:
            return None
        return inflated if len(inflated) == uncompressed_len else None
    if flag == 0:
        return payload
    return None


def scan(ss, path, rel, head, args, found, trees):
    with ss.open(path, 'rb') as f:
        data = f.read()
    entries = _entries(data)
    if entries is None:
        return None
    for i, blob in entries:
        payload = _rsc0_payload(blob)
        if not payload or b'\x91\x68\x86\x19' not in payload:
            continue
        label = f'/{rel}/{i}'
        n = len(found)
        ss.scan_blob(payload, label, found)
        if len(found) == n:
            found += ss.glslc_shaders(payload, label, need=False)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
