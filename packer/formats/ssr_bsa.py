# Bethesda archives (The Elder Scrolls V: Skyrim's Switch release, version 105, the Special Edition layout): only their compiled effect files (.fxp) are
# parsed; the meshes, textures and sounds, most of the RomFS, are skipped by name from the archive's own file table.
# The technique tables that say which vertex and pixel shaders the engine combines are not read, so every shader is a program of one stage.
# A reader of shader_split.py: shader_readers.py has the contract and the order
import struct

MAGICS = ((0, b'BSA\0'),)
JOB = None
TAG = '#FXP@'
SINGLE_STAGE = (TAG,)
FXP = bytes.fromhex('44332211')   # an effect record's magic (u32 0x11223344), read only inside an .fxp member
PARAMS = {'vs': 0x20, 'ps': 0x48, 'cs': 0x28}   # the bytes of each stage's parameter block


def bsa_files(ss, f, label):
    """The files of a version 105 archive -> ([(path, offset, size, compressed)], whether a name stands before each file's data).
    Header {'BSA\\0', u32 version, u32 folder records offset, u32 flags, u32 folders, u32 files, u32 folder names length, u32 file names length, u32 file flags};
    24-byte folder records {u64 hash, u32 files, u32 0, u64 its block's offset + file names length}; each block {u8 length, folder name with its NUL (flag 1),
    16-byte file records {u64 hash, u32 size, u32 offset}}; then the file names, NUL-terminated, in record order (flag 2). Bit 30 of a size inverts the
    archive's compression flag (4) for that file; flag 0x100 puts a u8-length path before each file's data, inside its size"""
    def read(n, what):
        d = f.read(n)
        if len(d) != n: ss.red(f'{label}: the BSA {what} is cut short')
        return d
    f.seek(0); _, ver, at, flags, nfold, nfile, _, nnames, _ = struct.unpack('<4s8I', read(0x24, 'header'))
    if ver != 105 or not flags & 1 or not flags & 2: ss.red(f'{label}: BSA version {ver} flags {flags:#x}: only version 105 with folder and file names is read')
    f.seek(at); folds = list(struct.iter_unpack('<QIIQ', read(24 * nfold, 'folder table')))
    recs = []
    for _, n, _, off in folds:
        if off < nnames: ss.red(f'{label}: a BSA folder block offset {off:#x} before the archive')
        f.seek(off - nnames); ln = read(1, 'folder block')[0]; d = read(ln, 'folder name').rstrip(b'\0').decode('latin-1').replace('\\', '/')
        recs += [(d, size, o) for _, size, o in struct.iter_unpack('<QII', read(16 * n, 'file records'))]
    names = read(nnames, 'file names').split(b'\0')
    if len(recs) != nfile or len(names) - 1 < nfile: ss.red(f'{label}: BSA lists {nfile} files, its folders hold {len(recs)} and its name table {len(names) - 1}')
    return [(f'{d}/{nm.decode("latin-1")}', off, size & 0x3FFFFFFF, bool(flags & 4) != bool(size & 0x40000000)) for (d, size, off), nm in zip(recs, names)], bool(flags & 0x100)


def fxp_shaders(ss, d, label):
    """A compiled effect file (Skyrim: shadersfx/shaders011.fxp in Data/Skyrim - Shaders.bsa, 23,082 records). Groups back to back to the end: a graphics group
    {u32 vertex count, u32 pixel count, its vertex records, its pixel records} or a compute group {u32 count, its compute records}. A record is
    {u32 0x11223344, u32 blob length, the stage's parameter block (PARAMS), the blob {u32 0x10, u32 control length, u32 code offset (0x10 + control length),
    u32 code length, control section, code area}}; each shader's stage must be the one its place in the group names"""
    p = 0
    while p < len(d):
        if p + 8 > len(d): ss.red(f'{label} @{p:#x}: a group header cut short')
        a, b = struct.unpack_from('<II', d, p)
        cs = d[p + 4:p + 8] == FXP
        p, groups = (p + 4, (('cs', a),)) if cs else (p + 8, (('vs', a), ('ps', b)))
        for want, n in groups:
            for _ in range(n):
                if d[p:p + 4] != FXP: ss.red(f'{label} @{p:#x}: no effect record (0x11223344) where its group says one is')
                c = p + 8 + PARAMS[want] + 0x10
                if c > len(d): ss.red(f'{label} @{p:#x}: a record cut short')
                size, hdr = struct.unpack_from('<I', d, p + 4)[0], struct.unpack_from('<4I', d, c - 0x10); nctl, ncode = hdr[1], hdr[3]
                if hdr != (0x10, nctl, 0x10 + nctl, ncode) or size != 0x10 + nctl + ncode or c + nctl + ncode > len(d):
                    ss.red(f'{label} @{p:#x}: blob header {hdr} does not match the record length {size:#x}')
                ctl, code = d[c:c + nctl], d[c + nctl:c + nctl + ncode]
                st = ss.glslc_stage(ctl, code); why = ss.check(label, st, ctl, code) if st == want else f'stage {st}, its group says {want}'
                if why: ss.red(f'{label} @{p:#x}: {why}')
                yield f'{label}{TAG}{p:#x}', st, ctl, code
                p = c + nctl + ncode


def scan(ss, path, rel, head, args, found, trees):
    with ss.open(path, 'rb') as f:   # through the split's open: the phone reads the archive inside the .nup
        files, named = bsa_files(ss, f, '/' + rel)
        for nm, off, size, packed in files:
            if not nm.lower().endswith('.fxp'): continue
            label = f'/{rel}/{nm}'
            if packed: ss.red(f'{label}: a compressed effect file, which this reader does not unpack')
            f.seek(off); m = f.read(size)
            if len(m) != size: ss.red(f'{label}: the archive ends inside the file')
            found.extend(fxp_shaders(ss, m[1 + m[0]:] if named and m else m, label))
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
