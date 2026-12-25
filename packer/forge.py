#!/usr/bin/env python3
"""Ubisoft's Scimitar .forge archives on the Switch, versions 25, 27 and 31 (Assassin's Creed: The Ezio Collection: 31 for AC II in AC2/, 25 for Brotherhood in its first
DLC's ACB/; Black Flag and Rogue: 27): 'scimitar\\0', u32 version, i64 file data header offset. Versions 25 and 31 have the table offset at +0x20, 16-byte index rows
{i64 offset, u32 id, u32 size: what follows the entry's 0x1b8-byte FILEDATA header} and 0xbc-byte name records (NUL-terminated name at +0x2c). Version 27 has the table offset
at +0x24, 20-byte index rows {i64 offset, u32 id, u32 flags, u32 full entry size}, and 0xc0-byte name records (same name at +0x2c). Each chained table {u32 entry count, u32,
i64 index offset, i64 next (-1), u32 first, u32 last, i64 name table offset, i64 raw data offset}. Each entry's compressed blocks have magic 33 AA FB 57 99 FA 04 10, u16
version 1 or 2, u8 type (0 LZO1X, 4 Mermaid, 6 Leviathan), u16 0x8000, u16 0x8000, u16 chunk count, {u16 raw size, u16 stored size} (u32 each in block version 2) per chunk, then per chunk u32 checksum and stored
bytes; equal sizes are stored, the others are decoded by the block type's decoder. Versions 25/31 decoded material templates hold NVN control sections (+0x20 its length, 0x880)
each followed directly by its code area (length at control +0x704); version 27 entries hold whole BNSH shader archives (ssr_forge.py scans their decoded blobs).
Used by ssr_forge.py (jobs, shaders), a reader of shader_split.py."""
import ctypes, ctypes.util, struct

MAGIC, BLOCK = b'scimitar\0', bytes.fromhex('33aafb5799fa0410')
SCIMITAR_VERSIONS = frozenset((25, 27, 31))
OODLE = {4: 'Mermaid', 6: 'Leviathan'}   # block types: Oodle compressors (stored chunks in either)
LZO = 0   # version 27's block type: LZO1X (whole BNSH archives in material templates/world data)
BLOCK_TYPES = {LZO: 'LZO1X', **OODLE}
NAME_REC, NAME_AT = 0xbc, 0x2c
NAME_REC_V27 = 0xc0
ENTRY_HEAD = 0x1b8   # the entry's FILEDATA header, which the version 25/31 index's size leaves out
CTL_MAGIC, GFX_MAGIC, CS_MAGIC = bytes.fromhex('34127698'), bytes.fromhex('78563412'), bytes.fromhex('79563412')
_LZO_NATIVE = None
_LZO_CHECKED = False


def _lzo_native():
    """ctypes binding to liblzo2's lzo1x_decompress_safe (fast path; falls back to hvp.lzo1x when absent)"""
    global _LZO_NATIVE, _LZO_CHECKED
    if _LZO_CHECKED: return _LZO_NATIVE
    _LZO_CHECKED = True
    for name in (ctypes.util.find_library('lzo2'), 'liblzo2.so.2', 'liblzo2.so', 'liblzo2.dylib', 'lzo2.dll'):
        if not name: continue
        try:
            lib = ctypes.CDLL(name)
            fn = lib.lzo1x_decompress_safe
            fn.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.POINTER(ctypes.c_size_t), ctypes.c_void_p]
            fn.restype = ctypes.c_int
            _LZO_NATIVE = fn
            break
        except (OSError, AttributeError):
            continue
    return _LZO_NATIVE


def lzo1x(src, size, label='LZO1X'):
    """Decode one LZO1X stream to exactly size bytes: liblzo2 when present, else hvp.py's pure-Python decoder"""
    fn = _lzo_native()
    if fn is not None:
        out = ctypes.create_string_buffer(size)
        outlen = ctypes.c_size_t(size)
        inp = ctypes.create_string_buffer(bytes(src), len(src))
        rc = fn(inp, len(src), out, ctypes.byref(outlen), None)
        if rc != 0 or outlen.value != size:
            raise ValueError(f'{label}: LZO1X stream failed (liblzo2 error {rc}, decoded {outlen.value:#x} of {size:#x} bytes)')
        return out.raw[:size]
    import hvp
    return hvp.lzo1x(src, size, label)


def is_forge(head): return head[:len(MAGIC)] == MAGIC


def version(d, what='forge'):
    """The u32 forge format version after the 'scimitar\\0' magic."""
    if not is_forge(d[:len(MAGIC)]): raise ValueError(f'{what}: not a Scimitar forge (magic {bytes(d[:9]).hex()})')
    if len(d) < 13: raise ValueError(f'{what}: the header runs past the end')
    return struct.unpack_from('<I', d, 9)[0]


def entries(d, what='forge'):
    """A .forge file's entries in index order: [(offset, full entry size, name)]. Raises ValueError on an unknown version or an out-of-bounds table or entry."""
    ver = version(d, what)
    if len(d) < 0x15: raise ValueError(f'{what}: the header runs past the end')
    if ver not in SCIMITAR_VERSIONS: raise ValueError(f'{what}: forge version {ver} is not known (known: {sorted(SCIMITAR_VERSIONS)})')
    if ver == 27:
        tab_off, row, name_stride, entry_head = 0x24, struct.Struct('<qIII'), NAME_REC_V27, 0
    else:
        tab_off, row, name_stride, entry_head = 0x20, struct.Struct('<qII'), NAME_REC, ENTRY_HEAD
    hdr = struct.unpack_from('<q', d, 13)[0]
    if not 0x15 <= hdr <= len(d) - tab_off - 8: raise ValueError(f'{what}: the file data header at {hdr:#x} is outside the file')
    count, tab = struct.unpack_from('<I', d, hdr)[0], struct.unpack_from('<q', d, hdr + tab_off)[0]
    out, seen = [], set()
    while tab != -1:
        if tab in seen or not 0 <= tab <= len(d) - 0x30: raise ValueError(f'{what}: a table at {tab:#x} is outside the file or read twice')
        seen.add(tab)
        n, _, idx, nxt, _, _, names, _ = struct.unpack_from('<IIqqIIqq', d, tab)
        if not (0 <= idx and idx + row.size * n <= len(d) and 0 <= names and names + name_stride * n <= len(d)):
            raise ValueError(f'{what}: the {n} entries of the table at {tab:#x} run past the end')
        for i in range(n):
            vals = row.unpack_from(d, idx + row.size * i); off, size = vals[0], vals[-1] + entry_head
            if not 0 <= off <= len(d) - size: raise ValueError(f'{what}: entry {len(out)} ({off:#x}, {size:#x} bytes) is outside the file')
            rec = d[names + name_stride * i:names + name_stride * (i + 1)]
            out.append((off, size, bytes(rec[NAME_AT:]).split(b'\0')[0].decode('latin1')))
        tab = nxt
    if len(out) != count: raise ValueError(f'{what}: {len(out)} entries in the tables, the header counts {count}')
    return out


def blocks(d, off, size, what='entry'):
    """The Scimitar compressed blocks of the entry at off: [(type, [(raw size, stored size, offset of the stored bytes)])]"""
    if not (0 <= off and 0 <= size <= len(d) - off): raise ValueError(f'{what}: {size:#x} bytes at {off:#x} run past the forge')
    p, end, out = off, off + size, []
    while (p := d.find(BLOCK, p, end)) >= 0:
        if p + 17 > end: raise ValueError(f'{what}: a block header at {p - off:#x} runs past the entry')
        ver, typ, _, _, n = struct.unpack_from('<HBHHH', d, p + 8)
        if ver not in (1, 2) or typ not in BLOCK_TYPES:
            raise ValueError(f'{what}: a block at {p - off:#x} of version {ver}, type {typ} (known: versions [1, 2], types {sorted(BLOCK_TYPES)})')
        # Block version 1 (Black Flag) stores each chunk as <u16 raw, u16 stored>; version 2 (Rogue) uses <u32 raw, u32 stored>.
        cw = 4 if ver == 1 else 8
        q = p + 17 + cw * n
        if q > end: raise ValueError(f'{what}: the chunk table of the block at {p - off:#x} runs past the entry')
        chunks = []
        for i in range(n):
            raw, stored = struct.unpack_from('<HH' if ver == 1 else '<II', d, p + 17 + cw * i)
            if q + 4 + stored > end: raise ValueError(f'{what}: chunk {i} of the block at {p - off:#x} runs past the entry')
            chunks.append((raw, stored, q + 4)); q += 4 + stored
        out.append((typ, chunks)); p = q
    return out


def read(d, off, size, decode, what='entry'):
    """The entry's compressed blocks decoded with decode (Oodle: the game's own compressor), one bytes each"""
    out = []
    for typ, chunks in blocks(d, off, size, what):
        b = bytearray()
        for raw, stored, at in chunks:
            c = bytes(d[at:at + stored])
            if raw == stored: got = c
            elif typ == LZO: got = lzo1x(c, raw, f'{what}: {BLOCK_TYPES[typ]} chunk')
            else: got = decode(c, raw)
            if len(got) != raw: raise ValueError(f'{what}: a {BLOCK_TYPES[typ]} chunk decoded to {len(got):#x} bytes, not {raw:#x}')
            b += got
        out.append(bytes(b))
    return out


def nvn_shaders(b):
    """The NVN shaders in a decoded Scimitar block: [(offset, control section, code area)] and [(offset, why)] for control sections without their code area. A control magic whose length
    (+0x20) is no control section's (0x760..0x880, shader_split.py ctl_len) is other data and passed over"""
    out, bad, c = [], [], b.find(CTL_MAGIC)
    while c >= 0:
        if c + 0x708 <= len(b) and 0x760 <= (nctl := struct.unpack_from('<I', b, c + 0x20)[0]) <= 0x880:
            n, k = struct.unpack_from('<I', b, c + 0x704)[0], c + nctl
            if k <= len(b) and b[k:k + 4] in (GFX_MAGIC, CS_MAGIC) and k + n <= len(b):
                out.append((c, b[c:k], b[k:k + n])); c = b.find(CTL_MAGIC, k + n); continue
            bad.append((c, f'no code area of {n:#x} bytes right after its {nctl:#x}-byte control section'))
        c = b.find(CTL_MAGIC, c + 4)
    return out, bad
