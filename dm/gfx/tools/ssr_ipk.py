# A UbiArt IPK archive (Ubisoft's UbiArt: Rayman Legends: Definitive Edition, version 7; Just Dance 2022, version 5): only the GLSLC outputs in the engine's .fxb
# effect files (enginedata/shaders/compiled/nx: renderpct, afterfx, font, movie, ...), zlib or stored. shaders_dev/ holds a development build of the same effects
# with other keys, which the game does not ask for, and the .ckd cooked assets hold none: neither is read.
# A reader of shader_split.py: shader_readers.py has the contract and the order
import struct, zlib

UBIART_IPK = bytes.fromhex('50ec12ba')
MAGICS = ((0, UBIART_IPK),)
JOB = None


def entries(ss, f, label):
    """(name, offset from the base, size, compressed size or 0) of every entry, and the base. Big-endian: magic, version, platform, +0xc base offset (the
    data start), +0x10 file count; version 7 has a 0x38-byte header and stores directory then name, version 5 a 0x30-byte one and name then directory. Each
    entry from the header end: u32 offset count, u32 size, u32 compressed size (0: stored), u64 time, u64 offset × count (from the base; the first is read),
    two u32+string fields, u32 CRC/path ID, u32 flags"""
    h = f.read(0x30)
    if len(h) < 0x30: ss.red(f'{label}: {len(h)} bytes, shorter than a UbiArt IPK header (0x30)')
    ver, _plat, base, n = struct.unpack_from('>IIII', h, 4)
    if ver not in (5, 7): ss.red(f'{label}: UbiArt IPK version {ver} (only versions 5 and 7 are read)')
    hdr_len = 0x30 if ver == 5 else 0x38
    if hdr_len > 0x30:
        h += f.read(hdr_len - 0x30)
        if len(h) < hdr_len: ss.red(f'{label}: {len(h)} bytes, shorter than a UbiArt IPK header ({hdr_len:#x})')
    t = f.read(max(base - hdr_len, 0))
    if base < hdr_len or len(t) != base - hdr_len: ss.red(f'{label}: the IPK header puts its data at {base:#x}, outside the file')
    out, p = [], 0
    for i in range(n):
        try:
            noff, size, csize = struct.unpack_from('>III', t, p); p += 20
            if p + 8 * noff > len(t): raise struct.error('offset list truncated')
            off = struct.unpack_from('>Q', t, p)[0] if noff else 0; p += 8 * noff
            l1, = struct.unpack_from('>I', t, p)
            if p + 4 + l1 > len(t): raise struct.error('entry string 1 truncated')
            s1 = t[p + 4:p + 4 + l1].decode('latin1'); p += 4 + l1
            l2, = struct.unpack_from('>I', t, p)
            if p + 4 + l2 + 8 > len(t): raise struct.error('entry string 2 or trailer truncated')
            s2 = t[p + 4:p + 4 + l2].decode('latin1'); p += 4 + l2 + 8
        except struct.error:
            ss.red(f'{label}: entry {i} of {n} runs past the IPK table ({len(t) + hdr_len:#x} bytes): not the layout of a version {ver} archive')
        d, fname = (s2, s1) if ver == 5 else (s1, s2)
        out.append((f'{d}/{fname}' if d and not d.endswith('/') else d + fname, off, size, csize))
    return out, base


def scan(ss, path, rel, head, args, found, trees):
    label = '/' + rel
    with open(path, 'rb') as f:
        table, base = entries(ss, f, label)
        for name, off, size, csize in table:
            if not name.endswith('.fxb') or '/shaders_dev/' in '/' + name: continue
            f.seek(base + off); b = f.read(csize or size)
            if len(b) != (csize or size): ss.red(f'{label}/{name}: the entry at {base + off:#x} runs past the end of the archive')
            if csize:
                try: b = zlib.decompress(b)
                except zlib.error as e: ss.red(f'{label}/{name}: invalid zlib stream ({e})')
            if len(b) != size: ss.red(f'{label}/{name}: {len(b)} bytes decoded, the entry says {size}')
            one = []
            ss.scan_blob(b, f'{label}/{name}', one)
            if not one: one = ss.glslc_shaders(b, f'{label}/{name}', need=False)
            found += one
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
