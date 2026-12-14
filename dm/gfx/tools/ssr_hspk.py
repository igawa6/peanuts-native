# HSPK shader packages (Sega's Fenrir engine): a chunk tree whose KSPP chunk lists each technique's vertex and pixel shaders, each one NSGZ blob ('NSGZ' + 4 spaces,
# u32 stored length, u32 0, then gzip) holding one BNSH file of one shader. A loose HSPK file is claimed by its magic here; an HSPK file inside an archive (a CPK
# entry) reaches hspk_shaders through shader_split.py scan_blob. Labels: <file>#HSPK#<technique>#var<n>, one per vertex / pixel pair of the technique's variants.
# A blob that no variant names is left out, and counted in one line per file.
# A reader of shader_split.py: shader_readers.py has the contract and the order
import struct, zlib

MAGICS = ((0, b'HSPK'),)
JOB = None
TAG = '#HSPK#'
KIND = 'HSPK shader packages'
HSPK, KSPP, NSGZ = b'HSPK', b'KSPP', b'NSGZ    '
STAGE = {1: 'vs', 2: 'ps'}


def nsgz(ss, d, o, label):
    """The BNSH file in the NSGZ blob at o"""
    if d[o:o + 8] != NSGZ: ss.red(f'{label}: no NSGZ blob at {o:#x}')
    n = struct.unpack_from('<I', d, o + 8)[0]
    try: return zlib.decompress(d[o + 0x10:o + 0x10 + n], 31)
    except zlib.error as e: ss.red(f'{label}: NSGZ blob at {o:#x}: {e}')


def one(ss, bnsh, label):
    sh = ss.bnsh_shaders(bnsh, 0, label)
    if len(sh) != 1: ss.red(f'{label}: a BNSH of {len(sh)} shaders, not one')
    return sh[0][1:]   # (stage, control, code)


def hspk_shaders(ss, d, label):
    """Chunk header 0x20: {magic, u32 payload length, u32 header length, u32 flags, u32 depth, u32 data length}; HSPK holds KSPK and KSPP. KSPP data: {u32 version 4,
    u32 techniques, u64 table}; technique 0x40: {u64 name hash, u64 name, u32, u32 stages, u64 stage table}; stage 0x40: {u32 stage (1 vertex, 2 pixel), u32, u32 variants,
    u32 blobs, u64 variant -> blob index (u32 each), u64 blob table}; blob 0x40: {u32 stored length, ..., +0x10 u64 NSGZ offset}; offsets from the start of the KSPP data.
    Variant i draws vertex blob index_vs[i] with pixel blob index_ps[i]: one '#var' label per pair (var_pairs). The pairs are kept by technique index: two
    techniques of one name keep their own pairs"""
    if d[:4] != HSPK: ss.red(f'{label}: not HSPK')
    if len(d) < 0x20: ss.red(f'{label}: HSPK cut short')
    o, end = 0x20, 0x20 + struct.unpack_from('<I', d, 4)[0]
    base = None
    while o + 0x20 <= min(end, len(d)):
        mg, size, hsz = struct.unpack_from('<4sII', d, o)
        if mg == KSPP: base = o + hsz; break
        if hsz + size <= 0: ss.red(f'{label}: HSPK chunk {mg!r} at {o:#x} of length 0')
        o += hsz + size
    if base is None: ss.red(f'{label}: HSPK with no KSPP chunk')
    u32 = lambda x: ss.field(d, '<I', base + x, f'{label} KSPP')[0]
    u64 = lambda x: ss.field(d, '<Q', base + x, f'{label} KSPP')[0]
    ver, cnt, tab = u32(0), u32(4), u64(8)
    if ver != 4: ss.red(f'{label}: KSPP version {ver}, not 4')
    out, pairs, unused = [], {}, {'vs': [], 'ps': []}
    for t in range(cnt):
        e = tab + 0x40 * t
        name = d[base + u64(e + 8):base + u64(e + 8) + 0x100].split(b'\0')[0].decode('ascii', 'replace')
        per = {}
        for s in range(u32(e + 20)):
            r = u64(e + 24) + 0x40 * s
            st, nvar, nblob, pidx, pblob = u32(r), u32(r + 8), u32(r + 12), u64(r + 16), u64(r + 24)
            if st not in STAGE: ss.red(f'{label}#{name}: stage {st}')
            got = [one(ss, nsgz(ss, d, base + u64(pblob + 0x40 * i + 0x10), f'{label}#{name}'), f'{label}{TAG}{name}') for i in range(nblob)]
            if any(g[0] != STAGE[st] for g in got): ss.red(f'{label}#{name}: a {STAGE[st]} record holds another stage')
            per[STAGE[st]] = (ss.field(d, f'<{nvar}I', base + pidx, f'{label}#{name} variants'), got)
        if set(per) != {'vs', 'ps'} or len(per['vs'][0]) != len(per['ps'][0]): ss.red(f'{label}#{name}: not one vertex and one pixel table of the same variants')
        for a, b in zip(per['vs'][0], per['ps'][0]):
            if a >= len(per['vs'][1]) or b >= len(per['ps'][1]): ss.red(f'{label}#{name}: a variant names vertex blob {a} / pixel blob {b}, past the blobs there are')
            if (t, a, b) not in pairs:
                pairs[(t, a, b)] = n = len(pairs)
                for st in ('vs', 'ps'):
                    _, c, k = per[st][1][a if st == 'vs' else b]
                    out.append((f'{label}{TAG}{name}#var{n}', st, c, k))
        for st in ('vs', 'ps'): unused[st] += [f'{name} {st} {i}' for i in sorted(set(range(len(per[st][1]))) - set(per[st][0]))]
    if unused['vs'] or unused['ps']:   # counted, not silent: no Fenrir package seen so far has one
        print(f'hspk: {label}: {len(unused["vs"])} vertex and {len(unused["ps"])} pixel blob(s) that no variant names, left out (first: {(unused["vs"] + unused["ps"])[0]})', flush=True)
    return out


def scan(ss, path, rel, head, args, found, trees):
    with ss.open(path, 'rb') as f: d = f.read()   # through the split's open: a file inside a .nup (the phone's Prepare) has no descriptor to map
    found += hspk_shaders(ss, d, '/' + rel)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
