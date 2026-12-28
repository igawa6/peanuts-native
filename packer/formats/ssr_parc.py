# RGG Studio's PARC archives (Yakuza Kiwami): whole GLSLC outputs (.fxo / .vso / .pso entries, SLLZ-compressed) in data/shader/*.par.
# A reader of shader_split.py: shader_readers.py has the contract and the order
import struct

MAGICS = ((0, b'PARC'),)
JOB = None
PARC_SHADERS = ('.fxo', '.vso', '.pso')   # GSFX effects (a vertex and a pixel output each), GSVS and GSPS programs (one output each)


def parc_members(ss, d, label):
    """A PARC archive's files: a 32-byte header {'PARC', u8 platform, u8 byte order (1: big endian), u16, u32 version, u32 data length, u32 folder count, u32 folder table offset,
    u32 file count, u32 file table offset}, the 64-byte names of the folders then of the files from +0x20, 32-byte folders {u32 subfolder count, first subfolder, file count,
    first file, attributes, padding} and 32-byte files {u32 flags (bit 31: SLLZ), decoded length, stored length, offset, attributes, offset bits 32..63, u64 time}.
    Folder 0 ('.') is the root; every folder and file must be in one, each folder's files following the previous folder's → [(path, compressed, decoded length, stored length, offset)]"""
    e = '>' if d[5] else '<'
    nd, dt, nf, ft = ss.field(d, e + '4I', 0x10, label)
    if not nd or 0x20 + 64 * (nd + nf) > min(dt, ft) or max(dt + 32 * nd, ft + 32 * nf) > len(d): ss.red(f'{label}: {nd} folders at {dt:#x}, {nf} files at {ft:#x}: not a PARC table')
    name = lambda i: bytes(d[0x20 + 64 * i:0x60 + 64 * i]).split(b'\0', 1)[0].decode('utf-8', 'replace')
    paths, out = {0: ''}, []
    for i in range(nd):
        if i not in paths: ss.red(f'{label}: folder {i} is in no folder')
        subs, sub0, files, file0 = struct.unpack_from(e + '4I', d, dt + 32 * i)
        if sub0 + subs > nd or file0 + files > nf: ss.red(f'{label}: folder {i} lists folders or files past the table')
        if file0 != len(out): ss.red(f'{label}: folder {i} lists files from {file0}, its folders before it {len(out)}')
        for j in range(sub0, sub0 + subs): paths[j] = paths[i] + name(j) + '/'
        for j in range(file0, file0 + files):
            flags, n, stored, off, _, hi = struct.unpack_from(e + '6I', d, ft + 32 * j)
            out.append((paths[i] + name(nd + j), bool(flags >> 31), n, stored, hi << 32 | off))
    if len(out) != nf: ss.red(f'{label}: its folders list {len(out)} of its {nf} files')
    return out


def sllz_head(d, h=0):
    """The header of an SLLZ stream at h: {'SLLZ', u8 byte order (0: little endian), u8 version, u16 header length, u32 decoded length, u32 stored length (with the header)}
    → (decoded length, stored length) of a version 1 stream with a 16-byte header and lengths its LZ77 can give, else None"""
    if len(d) < h + 16 or d[h:h + 4] != b'SLLZ' or d[h + 4] > 1 or d[h + 5] != 1: return None
    hl, n, stored = struct.unpack_from('>HII' if d[h + 4] else '<HII', d, h + 6)
    body = stored - 16
    return (n, stored) if hl == 16 and body > 0 and body * 8 // 9 - 8 <= n <= body * 144 // 17 + 18 else None


def sllz(ss, d, label):
    """An SLLZ stream (sllz_head) of exactly its stored length → the decoded bytes. Version 1 is LZ77: flag bytes read from their top bit, each bit a literal byte (0) or a u16 copy
    (1: (v >> 4) + 1 bytes back, (v & 0xf) + 3 bytes long). The next flag byte comes as soon as a flag byte's last bit is taken, before that bit's literal or copy."""
    head = sllz_head(d)
    if not head or head[1] != len(d): ss.red(f'{label}: not a version 1 SLLZ stream of {len(d)} bytes (header {bytes(d[:16]).hex()})')
    n = head[0]
    out, i, flags, bits = bytearray(), 17, d[16], 8
    try:
        while len(out) < n:
            copy, flags, bits = flags & 0x80, flags << 1 & 0xff, bits - 1
            if not bits: flags, i, bits = d[i], i + 1, 8
            if not copy: out.append(d[i]); i += 1; continue
            v = d[i] | d[i + 1] << 8; i += 2
            back, k = (v >> 4) + 1, (v & 0xf) + 3
            if back > len(out): ss.red(f'{label}: an SLLZ copy reaches {back} bytes back at {len(out)}')
            s = len(out) - back
            out += out[s:s + k] if back >= k else (out[s:] * (k // back + 1))[:k]
    except IndexError: ss.red(f'{label}: the SLLZ stream ends at {len(out)} of {n} bytes')
    if len(out) != n or i != len(d): ss.red(f'{label}: the SLLZ stream decodes to {len(out)} bytes of {n}, ending at {i} of {len(d)}')
    return bytes(out)


def parc_shaders(ss, path, rel, found):
    """The GLSLC outputs of a PARC archive's shader entries (parc_members, PARC_SHADERS), each decoded (sllz) and holding at least one. Only those entries are decoded: other
    archives (textures, models, sound and nested archives) only have their tables read. An entry whose stored bytes another entry of the archive already had is not decoded again.
    One entry that cannot be read leaves the archive out (scan_file)."""
    decoded = {}
    d = ss.open(path, 'rb').read()
    for name, comp, n, stored, off in parc_members(ss, d, '/' + rel):
        if not name.lower().endswith(PARC_SHADERS): continue
        label = f'/{rel}/{name}'
        m = ss.span(d, off, stored, label)
        if comp: m = decoded[m] if m in decoded else decoded.setdefault(m, sllz(ss, m, label))
        if len(m) != n: ss.red(f'{label}: {len(m)} bytes, its entry says {n}')
        found += ss.glslc_shaders(m, label)


def scan(ss, path, rel, head, args, found, trees):
    try:
        parc_shaders(ss, path, rel, found)
    except SystemExit as e:
        print(e, flush=True)
        return None
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
