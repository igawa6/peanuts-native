# A VFS3 archive (version 16): Level-5's layout (vfs3_members: its shader members, each checked against its extension) and Falcom's (falcom_members).
# A reader of shader_split.py: shader_readers.py has the contract and the order
import io, struct

MAGICS = ((0, b'VFS3\x10\0\0\0\x01\0\0\0'),)
JOB = None

# Falcom's layout (the data.vfs of Ys IX: Monstrum Nox). The same 16-byte header and 28-byte folder records {hash, folder ID, parent folder (-1: the root), ...} as
# Level-5's, but the 40-byte member records are <QQQIIII> {offset, stored, raw, hash, file ID, codec, parent folder}, and the index ends with two offsets
# {chunk table, name table}: no dictionary table. The chunk table {u32 its size, then per file ID a u32-length list of i32 block sizes, negative: a stored
# block} and the name table {files, folders} are as in Level-5's. The header does not tell the two apart, their tails do (falcom_layout).
FALCOM_SHADERS = ('.shd',)   # its shader members: one GLSLC output each, whose stage the output says
FALCOM_STORED, FALCOM_ZSTD = 32, 35   # the codecs: stored, zstd blocks without a dictionary
MAX_TABLE = 16 << 20   # the largest table or shader read, as vfs3_members'


def falcom_layout(f):
    """(folder count, member count, chunk table, name table, payload base) of an archive in Falcom's layout, or None: the layout whose tail offsets lead to a
    name table of this member count is the archive's, Level-5's first (neither: vfs3_members then says what is wrong)"""
    size = f.seek(0, 2)
    def u32(o):
        if not 0 <= o <= size - 4: return None
        f.seek(o); return int.from_bytes(f.read(4), 'little')
    nd = u32(12); nf = u32(16 + 28 * nd) if nd is not None else None
    if nf is None: return None
    tail = 20 + 28 * nd + 40 * nf
    f.seek(tail); t = f.read(24)
    if len(t) < 24: return None
    chunks, dictionaries, names = struct.unpack('<3Q', t)
    if (tail + 24 + 15) & ~15 <= chunks <= dictionaries <= names <= size and u32(names) == nf: return None   # Level-5's
    chunks, names = struct.unpack_from('<2Q', t)
    base = (tail + 16 + 15) & ~15
    if not base <= chunks <= names <= size or u32(names) != nf or u32(chunks) != names - chunks - 4: return None
    return nd, nf, chunks, names, base


def falcom_members(ss, f, label, layout):
    """(path in the archive, data) of each shader member (FALCOM_SHADERS), in the order of the paths: its folders' names and its own"""
    nd, nf, chunks, names, base = layout
    size = f.seek(0, 2)
    def take(stream, n):
        if n > MAX_TABLE: ss.red(f'{label}: oversized VFS3 table or shader')
        b = stream.read(n)
        if len(b) != n: ss.red(f'{label}: truncated VFS3 table or shader')
        return b
    def u32(stream): return int.from_bytes(take(stream, 4), 'little')
    def strings(stream, count):
        if u32(stream) != count: ss.red(f'{label}: VFS3 string count mismatch')
        return [take(stream, u32(stream)).decode('utf-8') for _ in range(count)]

    f.seek(16); parents = [p for _, _, p, *_ in struct.iter_unpack('<7i', take(f, 28 * nd))]
    f.seek(20 + 28 * nd); records = take(f, 40 * nf)
    f.seek(names); table = io.BytesIO(take(f, size - names))
    files, folders = strings(table, nf), strings(table, nd)
    if table.tell() != size - names: ss.red(f'{label}: trailing VFS3 names')
    f.seek(chunks); table = io.BytesIO(take(f, names - chunks)); u32(table)   # its size: falcom_layout checked it
    blocks = []
    for _ in range(nf):
        n = u32(table)
        if n % 4: ss.red(f'{label}: invalid VFS3 chunk list length')
        blocks.append(take(table, n))
    if table.tell() != names - chunks: ss.red(f'{label}: trailing VFS3 chunk lists')

    def path_of(folder, name):
        parts = [name]
        while folder >= 0:
            if folder >= nd or len(parts) > nd: ss.red(f'{label}: invalid VFS3 folder parents')
            parts.append(folders[folder]); folder = parents[folder]
        return '/'.join(p for p in reversed(parts) if p)   # the root has no name

    seen = set(); members = []
    for off, stored, raw, _, fid, codec, parent in struct.iter_unpack('<QQQIIII', records):
        if fid >= nf or fid in seen or parent >= nd or codec not in (FALCOM_STORED, FALCOM_ZSTD): ss.red(f'{label}: invalid VFS3 member metadata')
        seen.add(fid)
        if base + off + stored > chunks: ss.red(f'{label}: invalid VFS3 member range')
        if files[fid].lower().endswith(FALCOM_SHADERS): members.append((path_of(parent, files[fid]), off, stored, raw, fid, codec))
    for path, off, stored, raw, fid, codec in sorted(members):
        if raw > MAX_TABLE: ss.red(f'{label}/{path}: oversized VFS3 shader')
        f.seek(base + off); data = take(f, stored)
        if codec == FALCOM_ZSTD and stored != raw:
            frame = bytearray(b'\x28\xb5\x2f\xfd\x00\x88'); pos = 0   # a zstd frame around its blocks, as vfs3_members makes one
            for (block,) in struct.iter_unpack('<i', blocks[fid]):
                n = abs(block)
                if not 0 < n <= 131072 or pos + n > stored: ss.red(f'{label}/{path}: invalid VFS3 block range')
                frame += ((n << 3) | (4 if block > 0 else 0)).to_bytes(3, 'little') + data[pos:pos + n]; pos += n
            if pos != stored: ss.red(f'{label}/{path}: VFS3 block sizes do not cover member')
            dec = ss.zstd_mod().ZstdDecompressor()
            data = dec.decompress(frame + b'\x01\0\0', raw + 1)
            if not dec.eof: ss.red(f'{label}/{path}: VFS3 decompressed size mismatch')
        if len(data) != raw: ss.red(f'{label}/{path}: VFS3 decompressed size mismatch')
        yield path, data


def scan(ss, path, rel, head, args, found, trees):
    with ss.open(path, 'rb') as f:
        if layout := falcom_layout(f):
            for name, data in falcom_members(ss, f, rel, layout):
                label = f'/{rel}/{name}'; shaders = ss.glslc_shaders(data, label)
                if len(shaders) != 1: ss.red(f'{label}: {len(shaders)} shaders in a VFS3 shader member')
                found.extend(shaders)
            return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
        for name, data in ss.vfs3_members(f, rel):
            label = f'/{rel}/{name}'; shaders = ss.glslc_shaders(data, label)
            if len(shaders) != 1 or shaders[0][1] != ss.VFS3_STAGES[ss.os.path.splitext(name)[1].lower()]: ss.red(f'{label}: VFS3 shader stage mismatch')
            found.extend(shaders)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
