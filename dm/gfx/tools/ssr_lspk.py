# Larian LSPK v13 packages and BSHD shader records (Divinity: Original Sin 2).
# Ported from seedds/nxnative (MIT, commit 72047f1a); package layout agrees with LSLib's PackageFormat.cs / PackageReader.cs.
# The v13 package header sits at the end of the file, followed by its size (40) and the b'LSPK' magic; its LZ4-compressed file table names
# stored, zlib or LZ4 members across optional numbered continuation parts (<stem>_1.pak, ...). Only .bshd members are read, so multi-GB
# sound/video packs and continuation parts need no whole-file scan.
# A reader of shader_split.py: shader_readers.py has the contract and the order
import struct
import zlib

MAGICS = ()
JOB = b'LSPK'

MAGIC = b'LSPK'
GLSLC_MAGIC = b'\x91\x68\x86\x19'
ENTRY_SIZE = 280
MAX_TABLE = 256 << 20
MAX_MEMBER = 256 << 20
BSHD_STAGES = {1: 'vs', 3: 'ps', 4: 'cs'}


def _range(offset, size, end, what):
    if offset < 0 or size < 0 or offset > end or size > end - offset:
        raise ValueError(f'{what}: range {offset:#x}+{size:#x} exceeds {end:#x} bytes')


def _decode(data, size, method, what):
    if size > MAX_MEMBER:
        raise ValueError(f'{what}: decoded size exceeds {MAX_MEMBER} bytes')
    if method == 0:
        out = data
    elif method == 1:
        dec = zlib.decompressobj()
        try:
            out = dec.decompress(data, size + 1)
        except zlib.error as e:
            raise ValueError(f'{what}: damaged zlib stream: {e}') from e
        if not dec.eof or dec.unused_data or dec.unconsumed_tail:
            raise ValueError(f'{what}: incomplete or oversized zlib stream')
    elif method == 2:
        import lz4.block
        try:
            out = lz4.block.decompress(data, uncompressed_size=size)
        except lz4.block.LZ4BlockError as e:
            raise ValueError(f'{what}: damaged LZ4 block: {e}') from e
    else:
        raise ValueError(f'{what}: unsupported compression {method}')
    if len(out) != size:
        raise ValueError(f'{what}: decoded size {len(out)} differs from {size}')
    return out


def package(ss, path):
    """None for another format, else (part paths, entries).

    An entry is (name, part path, offset, stored length, decoded length, method).
    Footer recognition is independent of file names; recognized invalid packages raise ValueError.
    """
    with ss.open(path, 'rb') as f:
        f.seek(0, 2)
        size = f.tell()
        if size < 8:
            return None
        f.seek(size - 8)
        hsize, magic = struct.unpack('<I4s', f.read(8))
        if magic != MAGIC:
            return None
        if hsize != 40 or size < hsize:
            raise ValueError(f'{path}: invalid LSPK header size {hsize}')
        header = size - hsize
        f.seek(header)
        version, offset, stored, parts, flags, _ = struct.unpack('<IIIHBB', f.read(16))
        if version != 13:
            raise ValueError(f'{path}: unsupported LSPK version {version}')
        if not parts or flags & 4:
            raise ValueError(f'{path}: invalid part count or unsupported solid LSPK')
        _range(offset, stored, header, f'{path}: LSPK file table')
        if stored < 4 or stored > MAX_TABLE:
            raise ValueError(f'{path}: invalid LSPK table size {stored}')
        f.seek(offset)
        count = struct.unpack('<I', f.read(4))[0]
        if count > MAX_TABLE // ENTRY_SIZE:
            raise ValueError(f'{path}: LSPK file count {count} is too large')
        table = _decode(f.read(stored - 4), count * ENTRY_SIZE, 2, f'{path}: LSPK file table')
    stem, ext = ss.os.path.splitext(path)
    paths = [path] + [f'{stem}_{i}{ext}' for i in range(1, parts)]
    lengths = [offset] + [ss.os.path.getsize(p) for p in paths[1:]]
    out = []
    for i in range(count):
        row = table[i * ENTRY_SIZE:(i + 1) * ENTRY_SIZE]
        end = row.find(b'\0', 0, 256)
        if end <= 0:
            raise ValueError(f'{path}: LSPK member {i} has an invalid name')
        name = row[:end].decode('utf-8')
        at, n, raw, part, comp, _ = struct.unpack_from('<6I', row, 256)
        if part >= parts:
            raise ValueError(f'{path}/{name}: invalid LSPK part {part}')
        _range(at, n, lengths[part], f'{path}/{name}')
        out.append((name, paths[part], at, n, raw if comp & 15 else n, comp & 15))
    return paths, out


def read_entry(ss, entry):
    name, path, offset, size, raw, method = entry
    if size > MAX_MEMBER:
        raise ValueError(f'{name}: stored size exceeds {MAX_MEMBER} bytes')
    with ss.open(path, 'rb') as f:
        f.seek(offset)
        data = f.read(size)
    if len(data) != size:
        raise ValueError(f'{name}: truncated LSPK member')
    return _decode(data, raw, method, name)


def bshd_sections(data, label):
    """BSHD v1 -> [(engine stage, compiled program)].

    A big-endian length prefixes each record; its top bit selects zlib. The decoded record has a version, count, then
    byte/u32/u32 stage/range entries. NX records hold GLSLC; other platforms' records are left to their readers.
    """
    if len(data) < 4:
        raise ValueError(f'{label}: truncated BSHD length')
    word = int.from_bytes(data[:4], 'big')
    data = _decode(data[4:], word & 0x7fffffff, 1 if word >> 31 else 0, label)
    if len(data) < 6 or data[:5] != b'\xff\xff\xff\xff\x01':
        raise ValueError(f'{label}: unsupported BSHD header')
    count = data[5]
    start = 6 + 9 * count
    if not count or start > len(data):
        raise ValueError(f'{label}: truncated BSHD stage table')
    out = []
    for i in range(count):
        stage, offset, size = struct.unpack_from('<BII', data, 6 + i * 9)
        if offset < start or not size:
            raise ValueError(f'{label}: invalid BSHD stage {i} range')
        _range(offset, size, len(data), f'{label}: BSHD stage {i}')
        out.append((stage, data[offset:offset + size]))
    return out


def bshd_shaders(ss, data, label):
    """Larian's per-program BSHD records: NX stages are GLSLC outputs; the same archives also carry other platforms' compiled stages."""
    out = []
    for stage, program in bshd_sections(data, label):
        if program[:4] != GLSLC_MAGIC:
            continue
        expected = BSHD_STAGES.get(stage)
        stages = ss.glslc_shaders(program, label, need=True)
        if len(stages) != 1 or stages[0][1] != expected:
            ss.red(f'{label}: BSHD stage {stage} disagrees with its GLSLC program')
        _, st, ctl, code = stages[0]
        out.append((f'{label}#BSHD#var', st, ctl, code))
    return out


def jobs(ss, files, parts=64):
    """Larian LSPK v13 packages among files ((path, rel), ...) -> (jobs, consumed paths).

    Reads package indices only and schedules balanced jobs for .bshd members; non-shader assets and numbered continuation parts
    need no whole-file scan.
    """
    found, consumed, errors = [], set(), []
    for p, r in files:
        if p in consumed or not p.lower().endswith('.pak'):
            continue
        try:
            parsed = package(ss, p)
        except (ValueError, OSError, struct.error) as e:
            errors.append((p, r, (JOB, None, str(e))))
            consumed.add(p)
            continue
        if parsed is None:
            continue
        paths, entries = parsed
        consumed.update(paths)
        found.append((p, r, [e for e in entries if e[0].lower().endswith('.bshd')]))
    out_jobs = errors
    step = max(sum(e[3] for _, _, es in found for e in es) // parts, 1)
    for p, r, entries in found:
        cur, size = [], 0
        for e in entries:
            cur.append(e)
            size += e[3]
            if size >= step:
                out_jobs.append((p, r, (JOB, tuple(cur))))
                cur, size = [], 0
        if cur:
            out_jobs.append((p, r, (JOB, tuple(cur))))
    return out_jobs, consumed


def scan(ss, path, rel, head, args, found, trees):
    if args[2][1] is None:
        ss.red(args[2][2])
    for e in args[2][1]:
        found.extend(bshd_shaders(ss, read_entry(ss, e), f'/{rel}/{e[0]}'))
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
