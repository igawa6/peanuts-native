# 11 bit studios' Liquid Engine archives: a .dat holds each file in its own zstd frame (stored raw when the sizes match), its .idx lists the entries
# (u32 id, u64 stored size, u64 raw size, u64 stored offset, u8 flags) and its .str (u32 id, u32 name length, name) names them. The engine's shaders are
# .vs_5_0/.ps_5_0/.hs_5_0/.ds_5_0/.gs_5_0/.cs_5_0 members of an archive, each a 0x24-byte wrapper (magic 0xcdbe5660, version 4, code length at +0x1c)
# around a standard NVN code area followed by its control section (magic 0x98761234). The archives hold no program pairing; every shader is a single-stage program.
# A reader of shader_split.py: shader_readers.py has the contract and the order
import posixpath
import struct

MAGICS = ()
JOB = 'LIQUID'
SINGLE_STAGE = ('#LIQUID/',)

MAGIC = b'\x00\x05\x02'
ENTRY_SIZE = 29
WRAPPER_MAGIC = 0xcdbe5660
SHADER_STAGE = {'.vs_5_0': 'vs', '.hs_5_0': 'hs', '.ds_5_0': 'ds', '.gs_5_0': 'gs', '.ps_5_0': 'ps', '.cs_5_0': 'cs'}
MAX_RAW = 512 << 20


def _names(base):
    """The archive triple's shader members (id -> (name, stage)) and its .idx bytes, plus entry count; None when base is not a Liquid triple"""
    try:
        with open(base + '.str', 'rb') as f: st = f.read()
        with open(base + '.idx', 'rb') as f: ix = f.read()
    except OSError:
        return None
    if len(st) < 11 or len(ix) < 11 or st[:3] != MAGIC or ix[:3] != MAGIC:
        return None
    n, ni = struct.unpack_from('<Q', st, 3)[0], struct.unpack_from('<Q', ix, 3)[0]
    if not n or n != ni or n > 1 << 24 or len(ix) != 11 + ENTRY_SIZE * n:
        return None
    names, o = {}, 11
    for _ in range(n):
        if o + 8 > len(st):
            return None
        id_, ln = struct.unpack_from('<II', st, o); o += 8
        if o + ln > len(st):
            return None
        nm = st[o:o + ln].decode('utf-8', 'replace'); o += ln
        stg = SHADER_STAGE.get(posixpath.splitext(nm)[1].lower())
        if stg:
            names[id_] = (nm, stg)
    return names, ix, n


def jobs(ss, files):
    """Every Liquid .dat/.idx/.str triple (all three claimed out of the loose scan) -> a job per archive that has shader members"""
    out, claimed = [], set()
    for path, rel in files:
        if not path.endswith('.dat'):
            continue
        base = path[:-4]
        parsed = _names(base)
        if parsed is None:
            continue
        claimed.update((path, base + '.idx', base + '.str'))
        if parsed[0]:
            out.append((path, rel, (JOB,)))
    return out, claimed


def liquid_shaders(ss, path, rel, found):
    """Read the shaders of one Liquid archive job (JOB): each selected member is a stored or bounded-zstd member holding a version 4 0xcdbe5660 wrapper"""
    parsed = _names(path[:-4])
    if parsed is None:
        return
    names, ix, n = parsed
    with open(path, 'rb') as f:
        for i in range(n):
            b = ix[11 + ENTRY_SIZE * i:11 + ENTRY_SIZE * (i + 1)]
            id_ = struct.unpack_from('<I', b, 0)[0]
            if id_ not in names:
                continue
            nm, want = names[id_]
            stored, rawlen, off = struct.unpack_from('<QQQ', b, 4)
            label = f'/{rel}#LIQUID/{nm}'
            if rawlen < 0x24 or rawlen > MAX_RAW:
                print(f'[RED] {label}: raw size {rawlen:#x} outside the supported wrapper range; left out', flush=True); continue
            f.seek(off); comp = f.read(stored)
            if len(comp) != stored:
                print(f'[RED] {label}: stored range lies past the .dat; left out', flush=True); continue
            if stored == rawlen:
                raw = comp
            else:
                try:
                    raw = ss.zstd_bounded(comp, rawlen, None)
                except Exception as e:
                    print(f'[RED] {label}: zstd frame did not decompress ({e}); left out', flush=True); continue
                if raw is None or len(raw) != rawlen:
                    print(f'[RED] {label}: decoded size does not match its index entry ({rawlen:#x}); left out', flush=True); continue
            magic, ver, _, _, _, code_len, _ = struct.unpack_from('<IIQQIII', raw, 0)
            if magic != WRAPPER_MAGIC or ver != 4 or 0x24 + code_len > len(raw):
                print(f'[RED] {label}: not a version 4 Liquid shader wrapper; left out', flush=True); continue
            code, ctl_all = raw[0x24:0x24 + code_len], raw[0x24 + code_len:]
            if len(ctl_all) < 0x24 or ctl_all[:4] != ss.CTL_MAGIC:
                print(f'[RED] {label}: no NVN control section after its code area; left out', flush=True); continue
            ctl = ctl_all[:ss.ctl_len(ctl_all)]
            st = ss.glslc_stage(ctl, code)
            why = 'no NVN stage' if st is None else f'its SPH stage {st} does not match its name ({want})' if st != want else ss.check(label, st, ctl, code)
            if why:
                print(f'[RED] {label}: {why}; left out', flush=True); continue
            found.append((label, st, ctl, code))


def scan(ss, path, rel, head, args, found, trees):
    liquid_shaders(ss, path, rel, found)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
