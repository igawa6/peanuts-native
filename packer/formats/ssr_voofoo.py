# A VooFoo .vfs archive (Pure Pool): u32 count, then count records of 24 bytes {u32 hash, u32 A, u32 B, u32 C, u32 D, u32 0},
# then one zlib stream per record. B is the compressed offset, cumulative from data_start = 4 + count * 24, C the
# uncompressed size and D the compressed size. A is not understood and not needed. A member holds shader records
# {u32 total, u32 control length, control section, code area}: the control section starts with the Maxwell control
# magic and names its own length at +0x20, the code length is at control +0x704, total = control length + code length
# + 0xC, and the code area is at control + 4 + the record's control length. Pure Pool has three of its 212 pixel
# records whose stored control block is 0x400 bytes longer than the control's own length (+0x20); those are taken
# too, and any other difference is left out. The file is given back when its table or a member does not hold together.
# A reader of shader_split.py: shader_readers.py has the contract and the order
import struct
import zlib

MAGICS = ((12, b'\0\0\0\0'),)   # no magic of its own: its first member's B is 0; takes() asks for a .vfs and a sane count
JOB = None
SINGLE_STAGE = ('#VOOFOO@',)

ENTRY = struct.Struct('<6I')
CTL_MAGIC = b'\x34\x12\x76\x98'
MAX_MEMBERS = 1000000
MIN_MEMBER = 0x710   # the shortest member that can hold a record: its header, the control magic and the ncode word


def takes(ss, path, rel, head, args):
    return rel.lower().endswith('.vfs') and 0 < struct.unpack_from('<I', head)[0] <= MAX_MEMBERS


def _record(ss, d, c):
    """(control section, code area, stage) of the shader record whose control magic is at c, or None"""
    if c < 8 or c + 0x708 > len(d): return None
    total, ctl_field = struct.unpack_from('<2I', d, c - 8)
    own = struct.unpack_from('<I', d, c + 0x20)[0]
    ncode = struct.unpack_from('<I', d, c + 0x704)[0]
    # Pure Pool: 3 of its 212 pixel records store a control block 0x400 bytes longer than the control's own length (+0x20)
    if ctl_field not in (own, own + 0x400) or total != ctl_field + ncode + 0xC: return None
    at = c + 4 + ctl_field
    if at + ncode > len(d) or c + ctl_field + 4 > len(d): return None
    if struct.unpack_from('<I', d, c + ctl_field)[0] != ncode: return None
    ctl, code = d[c:c + ctl_field], d[at:at + ncode]
    stage = ss.glslc_stage(ctl, code)
    return None if stage is None else (ctl, code, stage)


def scan(ss, path, rel, head, args, found, trees):
    with ss.open(path, 'rb') as f:
        size = f.seek(0, 2)
        f.seek(0)
        first = f.read(4)
        if len(first) != 4: return None
        count = struct.unpack('<I', first)[0]
        if not 0 < count <= MAX_MEMBERS: return None
        table = f.read(count * ENTRY.size)
        if len(table) != count * ENTRY.size: return None
        entries = [ENTRY.unpack_from(table, i * ENTRY.size) for i in range(count)]
        data_start, expect = 4 + count * ENTRY.size, 0
        for _, _, b, _, dd, zero in entries:
            if zero or b != expect or data_start + b + dd > size: return None
            expect = b + dd
        out, left_out = [], 0
        for i, (_, _, b, c, dd, _) in enumerate(entries):
            if c < MIN_MEMBER: continue
            f.seek(data_start + b)
            try: d = zlib.decompress(f.read(dd))
            except zlib.error: return None
            if len(d) != c: return None
            at = 0
            while (cpos := d.find(CTL_MAGIC, at)) >= 0:
                at = cpos + 4
                rec = _record(ss, d, cpos)
                if rec is None:
                    left_out += 1
                    continue
                ctl, code, stage = rec
                where = f'/{rel}#VOOFOO@{i}:{cpos:x}'
                if (why := ss.check(where, stage, ctl, code)):
                    left_out += 1
                    continue
                out.append((where, stage, ctl, code))
        if out:
            print(f'/{rel}: VooFoo .vfs: {len(out)} shaders taken, {left_out} control magic hits left out', flush=True)
        found += out
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
