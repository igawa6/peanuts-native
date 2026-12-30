# id Tech 6 and 7 IDCL v12 .resources archives (Wolfenstein II: The New Colossus: base/gameresources.resources, base/patch_<n>.resources and its .pack sound banks;
# DOOM Eternal: base/gameresources*.resources and level .resources): the NVN GLSLC outputs of their renderProgResource entries (jobs, idcl_shaders). A reader of
# shader_split.py: shader_readers.py has the contract and the order. The id Tech 6 layout and its labels are nxnative's (dm/gfx/tools/idcl.py, commits 3c5f81037 and 22dd3354e)
#
# Header (LE): 'IDCL', u32 version (12), then, in id Tech 7's (0x7c bytes), +0x20 {u32 nfiles, u32 ndep, u32 ndepidx, u32 nstridx},
# +0x40 a_str, +0x48 the string table's end, +0x50 a_files (0x7c), +0x58 a_deps, +0x60 a_depidx, +0x68 a_data. id Tech 6's (0x78 bytes) has the same fields 8 bytes later (layout).
# String table: u64 ns, ns x u64 offsets into the strings, the strings. String index table: nstridx x u64 at a_depidx + ndepidx * 4.
# File table: nfiles x 0x90 bytes; +0x20 u64 si -> type = strs[idx[si]], name = strs[idx[si + 1]]; +0x38 {u64 doff, u64 csz, u64 usz}.
# When csz != usz, the entry is Oodle Kraken compressed. Only 'renderProgResource' entries hold NVN GLSLC outputs.
import functools
import struct

IDCL = b'IDCL'
IDCL_HDR_LEN = 0x7c    # id Tech 7's header, and where its file table starts
IDCL6_HDR_LEN = 0x78   # id Tech 6's header
IDCL6_LATER = 8        # its fields are this much later
IDCL_ENT_LEN = 0x90
MAGICS = ()     # an IDCL archive is jobs' only (scan_jobs leaves it out of the plain files), never a file job
JOB = 'IDCL'    # job tag of a range of an IDCL archive's renderProgResource entries (jobs)


def layout(hdr):
    """How much later than in id Tech 7's header the fields of this one are: 0, or IDCL6_LATER in id Tech 6's. The u64 at +0x50 says which: in id Tech 7's it is the file
    table's start, right after the 0x7c header bytes. In id Tech 6's it is the string table's end, never under 0x80: its 0x78 header bytes and the table's own count are before it"""
    return 0 if struct.unpack_from('<Q', hdr, 0x50)[0] == IDCL_HDR_LEN else IDCL6_LATER


def render_progs(ss, path):
    """The archive's renderProgResource entries -> [(name, data_offset, comp_size, uncomp_size)], in index order; None when path is not IDCL v12"""
    with ss.open(path, 'rb') as f:
        hdr = f.read(IDCL_HDR_LEN)
        if len(hdr) < IDCL_HDR_LEN or hdr[:4] != IDCL or struct.unpack_from('<I', hdr, 4)[0] != 12: return None
        later = layout(hdr)
        nfiles, _, ndepidx, nstridx = struct.unpack_from('<4I', hdr, 0x20 + later)
        a_str, str_end, a_files, a_deps, a_depidx, a_data = struct.unpack_from('<6Q', hdr, 0x40 + later)
        a_sidx = a_depidx + ndepidx * 4
        f.seek(0, 2); fsize = f.tell()
        if later:
            # the tables, in their order. An id Tech 7 header read 8 bytes late never has it, wherever its file table starts: that start would be the end of a string table that
            # starts where the real one ends, and the file table is before the string table
            if not (IDCL6_HDR_LEN <= a_files <= a_files + nfiles * IDCL_ENT_LEN <= a_str < a_str + 8 <= str_end <= a_depidx and a_sidx + nstridx * 8 <= min(a_data, fsize)):
                raise ValueError("its header is neither id Tech 6's nor id Tech 7's, or its tables are not inside the archive")
        else:
            str_end = a_deps
            if a_str >= fsize or a_deps > fsize or a_files + nfiles * IDCL_ENT_LEN > fsize:
                raise ValueError('IDCL header table extends past end of archive')
        f.seek(a_str); ns = struct.unpack('<Q', f.read(8))[0]
        if a_str + 8 + ns * 8 > str_end: raise ValueError(f'IDCL string table has no room for {ns} offsets')
        offs = struct.unpack(f'<{ns}Q', f.read(8 * ns))
        blob = f.read(str_end - f.tell())
        if a_sidx + nstridx * 8 > fsize: raise ValueError('IDCL string index table extends past end of archive')
        f.seek(a_sidx); idx_arr = struct.unpack(f'<{nstridx}Q', f.read(8 * nstridx))
        f.seek(a_files); ftbl = f.read(nfiles * IDCL_ENT_LEN)

    @functools.cache
    def string(i):   # only the strings an entry needs are looked at: the types, and the names of the render programs
        end = blob.find(0, offs[i])
        if end < 0: raise ValueError(f'IDCL string {i} does not end inside the string table')
        return blob[offs[i]:end].decode('utf-8', 'replace')

    out = []
    for i in range(nfiles):
        base = i * IDCL_ENT_LEN
        si = struct.unpack_from('<Q', ftbl, base + 0x20)[0]
        t_idx, n_idx = idx_arr[si:si + 2] if si + 1 < nstridx else (ns, ns)
        if later and (t_idx >= ns or (n_idx >= ns and string(t_idx) == 'renderProgResource')): raise ValueError(f'IDCL entry {i} has no type or no name in the string table')
        if t_idx >= ns or n_idx >= ns or string(t_idx) != 'renderProgResource': continue
        doff, csz, usz = struct.unpack_from('<3Q', ftbl, base + 0x38)
        if doff + csz > fsize: raise ValueError(f'IDCL entry {string(n_idx)} extends past end of archive')
        out.append((string(n_idx), doff, csz, usz))
    return out


def read(f, doff, csz, usz, decode):
    """Read and, when stored compressed, Oodle-decode one IDCL entry"""
    f.seek(doff); raw = f.read(csz)
    if len(raw) != csz: raise ValueError(f'short IDCL read ({len(raw)} of {csz} bytes)')
    return raw if csz == usz else decode(raw, usz)


def jobs(ss, files, parts=64):
    """Every renderProgResource entry of every IDCL v12 .resources archive in ranges of about equal stored length. All IDCL archives (including level archives with no
    renderProgResource entries) are returned in the claimed set so the fallback blob scanner does not read gigabytes of non-shader resources."""
    arcs, claimed = [], set()
    for p, r in files:
        try: es = render_progs(ss, p)
        except OSError: continue
        except (ValueError, struct.error) as e: claimed.add(p); print(f'[RED] /{r}: the IDCL index cannot be read ({e}); skipped', flush=True); continue
        if es is None: continue
        claimed.add(p)
        if es: arcs.append((p, r, es))
    out, step = [], max(sum(e[2] for _, _, es in arcs for e in es) / parts, 1)
    for p, r, es in arcs:
        cur, size = [], 0
        for e in es:
            cur.append(e); size += e[2]
            if size >= step: out.append((p, r, (JOB, tuple(cur)))); cur, size = [], 0
        if cur: out.append((p, r, (JOB, tuple(cur))))
    return out, claimed


def idcl_shaders(ss, path, rel, ents, out):
    """A range of an IDCL archive's renderProgResource entries (jobs), each Oodle-decoded when compressed and scanned for NVN GLSLC outputs.
    The labels are the ones the games' shader maps have: a build whose map differs is refused"""
    with ss.open(path, 'rb') as f:
        id6 = layout(f.read(IDCL_HDR_LEN))
        for name, doff, csz, usz in ents:
            label = f'/{rel}#{name}@{doff:#x}' if id6 else f'/{rel}/{name}'
            d = read(f, doff, csz, usz, ss.oodle)
            if len(d) != usz: ss.red(f'{label}: {len(d)} bytes decoded, the entry says {usz}')
            ss.glslc_shaders(d, label, need=False, sink=out, wide=True)


def scan(ss, path, rel, head, args, found, trees):
    idcl_shaders(ss, path, rel, args[2][1], found)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
