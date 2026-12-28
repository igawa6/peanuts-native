# Firaxis' CIVBSF shader bundles (Sid Meier's Civilization VII: ShaderAutoGen_Linux_NVN_FinalRelease.bs at the RomFS root, 805 shaders: 704 graphics, 101 compute).
# Little-endian, absolute offsets: 'CIVBSF\0\0', the file's size at +0xC, the offsets of 8 tables at +0x20 (u64) and their counts at +0x68 (u32). Table 0 holds the
# shaders, 0x50-byte records {u64 the shader's pragma strings (or its blob when it has none), u64 its blob, u64 its name, ...}; a blob is {u64 data, u64 data length}
# followed by the name, and the data {u32 0xff00ff00, u32 code length, u32 control length, u32 ?, code area, control section}, the records back to back.
# Each shader is a stage of its own, bound with the others per draw: the shaders are single-stage programs (SINGLE_STAGE).
# A file whose table does not read goes on to the other readers.
# A reader of shader_split.py: shader_readers.py has the contract and the order
import struct

MAGICS = ((0, b'CIVBSF\0\0'),)
JOB = None
TAG = '#CIVBSF@'
SINGLE_STAGE = (TAG,)
DATA = 0xff00ff00


def shaders(d):
    """[(index, name, control, code)] of a CIVBSF bundle d; ValueError when it does not read as one"""
    if d[:8] != MAGICS[0][1] or len(d) < 0x88 or struct.unpack_from('<I', d, 0xC)[0] != len(d): raise ValueError('no CIVBSF header of the file\'s size')
    table, n = struct.unpack_from('<Q', d, 0x20)[0], struct.unpack_from('<I', d, 0x68)[0]
    out = []
    for i in range(n):
        try:
            blob, at = struct.unpack_from('<2Q', d, table + i * 0x50 + 8)
            data, size = struct.unpack_from('<2Q', d, blob)
            name = d[at:d.index(b'\0', at)].decode('ascii')
            magic, ncode, nctl, _ = struct.unpack_from('<4I', d, data)
        except (struct.error, ValueError, UnicodeDecodeError): raise ValueError(f'shader {i}: its record does not read') from None
        if magic != DATA or size != 16 + ncode + nctl or data + size > len(d): raise ValueError(f'shader {i} ({name}): its data does not read')
        out.append((i, name, d[data + 16 + ncode:data + size], d[data + 16:data + 16 + ncode]))
    return out


def scan(ss, path, rel, head, args, found, trees):
    with ss.open(path, 'rb') as f: d = f.read()
    try: recs = shaders(d)
    except ValueError as e:
        print(f'[RED] /{rel}: {e}; scanned as a plain file', flush=True)
        return None
    for i, name, ctl, code in recs:
        where, st = f'/{rel}#CIVBSF@{i}:{name}', ss.glslc_stage(ctl, code)
        why = 'no NVN stage in its code area' if st is None else ss.check(where, st, ctl, code)
        if why: print(f'[RED] {where}: {why}; left out', flush=True)
        else: found.append((where, st, ctl, code))
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
