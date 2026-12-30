# Falcom's package archives (The Legend of Heroes: Trails into Reverie): .pkg, one package, and .pka, many packages over one deduplicated file table. Their effects are Phyre RYHP
# files that wrap whole GLSLC outputs; other Falcom ports keep BNSH files in them. Only the index and one entry at a time are read, never a whole archive: Reverie's assets.pka is
# 8.09 GB, and a direct NSP or XCI build has no copy of it. The labels are nxnative's (its falcom_pkg_shaders and falcom_pka_shaders), which the kits' shader maps carry:
# /<file>/<entry> and /<file>/<package>/<entry>, then the tag of the reader that finds the shader.
# A reader of shader_split.py: shader_readers.py has the contract and the order
#
# .pkg, no magic: u32 0, u32 n, n x 0x50 bytes {char name[0x40], u32 length, u32 stored length, u32 offset in the file, u32 flags}, then the data: the first entry's right after the table.
# .pka: PKA, u32 packages, each {char name[0x20], u32 n, n x {char name[0x40], u8 sha256[32]}}, u32 files, each {u8 sha256[32], u64 offset, u32 stored length, u32 length, u32 flags},
# then the data. One file is stored once, however many packages name it.
import collections
import struct

PKA = bytes.fromhex('0dcff77f')
MAGICS = ((0, PKA),)
JOB = None      # a .pkg, or a .pka no job was made for, is a file job; a .pka's entries come in archive jobs (jobs) under TAG
TAG = 'FALCOM PKA'

PKG_ENT, PKA_PKG, PKA_NAME, PKA_FILE = 0x50, 0x24, 0x60, 0x34   # the lengths of the tables' records
STORED, LZ4, ZSTD = 0, 1, 0x10   # an entry's flags; 9 with no stored bytes: the data is in another file
SKIP = ('.dds.phyre', '.dae.phyre', '.xml')   # textures, meshes and asset lists: no shader in them


def text(raw):
    return raw.split(b'\0', 1)[0].decode('utf-8', 'replace')


def wanted(name):
    return not name.lower().endswith(SKIP)


def takes(ss, path, rel, head, args):
    """A job of jobs(), a file with the .pka magic, or a .pkg by its layout: only a file that starts with a zero word, a count and a name is opened for the first entry's offset"""
    if len(args) > 2: return args[2][0] == TAG
    if head[:4] == PKA: return True
    if len(head) < 16 or head[:4] != bytes(4) or head[8] < 0x20: return False
    n = struct.unpack_from('<I', head, 4)[0]
    if not n: return False
    with ss.open(path, 'rb') as f:
        f.seek(8 + 0x48); at = f.read(4)
    return len(at) == 4 and struct.unpack('<I', at)[0] == 8 + PKG_ENT * n


def pkg_index(f):
    """The package's entries that hold data and may hold a shader -> [(name, offset, stored length, length, flags)]; ValueError when one is not inside the file"""
    f.seek(0, 2); size = f.tell(); f.seek(0)
    n = struct.unpack('<II', f.read(8))[1]
    start = 8 + PKG_ENT * n
    if start > size: raise ValueError(f'its table of {n} entries runs past the end of the file')
    table, out = f.read(PKG_ENT * n), []
    for i, o in enumerate(range(0, len(table), PKG_ENT)):
        usz, csz, off, flags = struct.unpack_from('<4I', table, o + 0x40)
        if not csz: continue
        name = text(table[o:o + 0x40])
        if not start <= off <= size - csz: raise ValueError(f'entry {i} ({name}, {csz:#x} bytes at {off:#x}) lies outside its data ({start:#x}..{size:#x})')
        if wanted(name): out.append((name, off, csz, usz, flags))
    return out


def pka_index(f):
    """As pkg_index for a .pka, in the file table's order; the name is '<package>/<entry>' of the first package that lists the file"""
    f.seek(0, 2); size = f.tell(); f.seek(0)

    def take(n, each, what):   # n records of each bytes, once they are known to fit in the file
        if n * each > size - f.tell(): raise ValueError(f'{what}: {n} records are more than fit in the archive')
        raw = f.read(n * each)
        if len(raw) != n * each: raise ValueError(f'{what}: read {len(raw):#x} of {n * each:#x} bytes')
        return raw

    def word(what):
        return struct.unpack('<I', take(1, 4, what))[0]

    take(1, 4, 'the magic')
    names = {}
    for i in range(word('the package count')):
        head = take(1, PKA_PKG, f'package {i}')
        package = text(head[:0x20])
        entries = take(struct.unpack_from('<I', head, 0x20)[0], PKA_NAME, f'package {package}')
        for o in range(0, len(entries), PKA_NAME):
            name = text(entries[o:o + 0x40])
            if wanted(name): names.setdefault(entries[o + 0x40:o + PKA_NAME], f'{package}/{name}')
    table = take(word('the file count'), PKA_FILE, 'the file table')
    start, out = f.tell(), []
    for i, o in enumerate(range(0, len(table), PKA_FILE)):
        off, csz, usz, flags = struct.unpack_from('<Q3I', table, o + 0x20)
        if not csz: continue
        if not start <= off <= size - csz: raise ValueError(f'file {i} ({csz:#x} bytes at {off:#x}) lies outside the data ({start:#x}..{size:#x})')
        if name := names.get(table[o:o + 0x20]): out.append((name, off, csz, usz, flags))
    return out


def named(entries, sources):
    """The entries a map's sources are in (each source: '<package>/<entry>#<the reader's tag>...', and an entry's own name may hold a '#'), or None when a source has none"""
    names, keep = {e[0] for e in entries}, set()
    for s in sources:
        hits = {s[:i] for i, c in enumerate(s) if c == '#'} & names
        if not hits: return None
        keep |= hits
    return [e for e in entries if e[0] in keep]


def map_entries(ss, files):
    """{.pka file: the shader map's sources in it, each from after '<file>/'}, for a targeted scan"""
    pkas, out = {r for _, r in files if r.lower().endswith('.pka')}, {}
    for s in ss.map_sources() if pkas else ():
        r = ss.source_file(s, pkas)
        if r and s[len(r):len(r) + 1] == '/': out.setdefault(r, set()).add(s[len(r) + 1:])
    return out


def jobs(ss, files, targeted=False, parts=64):
    """The entries of every .pka file in ranges of about equal stored length -> ([(path, rel, (TAG, entries, None)), ...], the .pka paths). An index that does not read is a job that says
    why, so the split counts the file as unreadable. targeted: only the entries the profile's shader map names, or all when the archive lacks one of them"""
    sources = map_entries(ss, files) if targeted else {}
    found, out, claimed = [], [], set()
    for p, r in files:
        if not r.lower().endswith('.pka'): continue
        with ss.open(p, 'rb') as f:
            if f.read(4) != PKA: continue
            claimed.add(p)
            try: entries = pka_index(f)
            except (OSError, ValueError, struct.error) as e: out.append((p, r, (TAG, (), str(e)))); continue
        if r in sources:
            if (some := named(entries, sources[r])) is not None: entries = some
            else: print(f'split: /{r} has not every entry the shader map names: all {len(entries):,} are read', flush=True)
        found.append((p, r, entries))
    step = max(sum(e[2] for _, _, es in found for e in es) / parts, 1)
    for p, r, es in found:
        cur, size = [], 0
        for e in es:
            cur.append(e); size += e[2]
            if size >= step: out.append((p, r, (TAG, tuple(cur), None))); cur, size = [], 0
        if cur: out.append((p, r, (TAG, tuple(cur), None)))
    return out, claimed


def unpack(ss, raw, usz, flags, where):
    """One entry's bytes, or None for flags this reader does not know. The length the index gives is checked before anything is decoded to it"""
    if flags not in (STORED, LZ4, ZSTD): return None
    if flags != STORED and usz > max(ss.GZIP_FLOOR, ss.NEST * len(raw)): ss.red(f'{where}: the index says its {len(raw):#x} bytes hold {usz:#x}, more than the split decodes')
    if flags == STORED: d = raw
    elif flags == LZ4:
        import lz4.block
        if usz > 255 * len(raw): ss.red(f'{where}: the index says its {len(raw):#x} bytes hold {usz:#x}, more than an LZ4 block can')
        try: d = lz4.block.decompress(raw, uncompressed_size=usz)
        except lz4.block.LZ4BlockError as e: ss.red(f'{where}: invalid LZ4 block ({e})')
    else:
        try: d = ss.zstd_bounded(raw, usz, None)   # at most one byte more than the index says
        except ss.zstd_mod().ZstdError as e: ss.red(f'{where}: invalid zstd frame ({e})')
    if len(d) != usz: ss.red(f'{where}: the index says {usz:#x} bytes, it holds {"more" if len(d) > usz else format(len(d), "#x")}')
    return d


def shaders(ss, f, rel, entries, out):
    """The shaders of a range of entries, each read and decoded on its own, then scanned like a loose file"""
    unknown = collections.Counter()
    for name, off, csz, usz, flags in entries:
        label = f'/{rel}/{name}'
        f.seek(off); raw = f.read(csz)
        if len(raw) != csz: ss.red(f'{label}: read {len(raw):#x} of its {csz:#x} bytes')
        d = unpack(ss, raw, usz, flags, label)
        if d is None: unknown[flags] += 1; continue
        if d[:4] == b'RYHP' and (sh := ss.phyre_shaders(d, label) or ss.glslc_shaders(d, label, need=False)): out += sh; continue
        had = len(out)
        ss.scan_blob(d, label, out)
        if len(out) == had and d[:4] == b'\x91\x68\x86\x19': out += ss.glslc_shaders(d, label, need=False)   # a bare GLSLC output
    if unknown:
        print(f'[RED] /{rel}: {sum(unknown.values())} entries not read: storage flags ' + ', '.join(f'{k:#x} ({n})' for k, n in sorted(unknown.items())), flush=True)


def scan(ss, path, rel, head, args, found, trees):
    with ss.open(path, 'rb') as f:
        if len(args) > 2:
            _, entries, why = args[2]
            if why: ss.red(f'/{rel}: its index cannot be read: {why}')
        else:
            try: entries = pka_index(f) if head[:4] == PKA else pkg_index(f)
            except (ValueError, struct.error) as e:
                if head[:4] != PKA and not rel.lower().endswith('.pkg'): return None   # a file of another kind that starts like a package
                ss.red(f'/{rel}: its index cannot be read: {e}')
        shaders(ss, f, rel, entries, found)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
