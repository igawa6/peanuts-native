# Blind Squirrel's shadercache.nx: zlib blocks whose NVN records can cross block boundaries.
# A reader of shader_split.py; shader_readers.py has the contract and the order.
import os
import struct
import zlib

MAGICS = ((0, struct.pack('<I', 13)), (0, struct.pack('<I', 28)))
JOB = None


def takes(ss, path, rel, head, args):
    if os.path.basename(rel) not in ('shadercache.nx', 'startupshadercache.nx') or len(head) < 8:
        return False
    version, count = struct.unpack_from('<II', head)
    return version in (13, 28) and 1 <= count <= 1 << 20


def framing(d, version, count):
    """Return the block header width only when every zlib stream fits and fills the file."""
    if version not in (13, 28) or not 1 <= count <= 1 << 20:
        return None
    width = 4 if version == 13 else 8
    at = 8
    for _ in range(count):
        if at + width + 8 > len(d):
            return None
        stored = struct.unpack_from('<I', d, at)[0]
        if width == 8 and not 1 <= struct.unpack_from('<I', d, at + 4)[0] <= 1 << 24:
            return None
        body = at + width
        if stored < 8 or body + stored > len(d):
            return None
        cmf, flg = d[body:body + 2]
        if cmf & 15 != 8 or cmf >> 4 > 7 or (cmf << 8 | flg) % 31:
            return None
        at = body + stored
    return width if at == len(d) else None


def records(ss, d, label):
    if len(d) < 8:
        ss.red(f'{label}: shader cache header is truncated')
    version, count = struct.unpack_from('<II', d)
    width = framing(d, version, count)
    if width is None:
        ss.red(f'{label}: version {version}, {count} blocks do not fill the file')
    at, parts = 8, []
    for i in range(count):
        stored = struct.unpack_from('<I', d, at)[0]
        raw = struct.unpack_from('<I', d, at + 4)[0] if width == 8 else None
        try:
            decoder = zlib.decompressobj()
            block = decoder.decompress(d[at + width:at + width + stored], 1 << 24)
        except zlib.error as e:
            ss.red(f'{label}: block {i} at {at:#x} is not a zlib stream ({e})')
        if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
            ss.red(f'{label}: block {i} at {at:#x} is not exactly one complete zlib stream')
        if raw is not None and len(block) != raw:
            ss.red(f'{label}: block {i} expands to {len(block)} bytes, expected {raw}')
        parts.append(block)
        at += width + stored
    stream = b''.join(parts)
    found, off = [], 0
    while (ctl_at := stream.find(ss.CTL_MAGIC, off)) >= 0:
        off = ctl_at + len(ss.CTL_MAGIC)
        if ctl_at + 0x708 > len(stream):
            break
        code_len = struct.unpack_from('<I', stream, ctl_at + 0x704)[0]
        code_at = ctl_at - code_len
        if code_len < 0x40 or code_at < 16:
            continue
        control_len, recorded_code_len = struct.unpack_from('<II', stream, code_at - 16)
        if recorded_code_len != code_len or not 0x880 <= control_len <= 0x1000 or ctl_at + 0x880 > len(stream):
            continue
        code, control = stream[code_at:ctl_at], stream[ctl_at:ctl_at + 0x880]
        if code[:4] != ss.GFX_MAGIC:
            continue
        stage = ss.sph_stage(code)
        if stage is None or stage == 'cs':
            ss.red(f'{label}: NVN record at {ctl_at:#x} has graphics stage {stage}')
        why = ss.check(label, stage, control, code)
        if why:
            ss.red(f'{label}: NVN record at {ctl_at:#x}: {why}')
        found.append((f'{label}#NXBLK@0x{ctl_at:x}', stage, control, code))
    if not found:
        ss.red(f'{label}: {count} decoded blocks hold no NVN records')
    return found


def scan(ss, path, rel, head, args, found, trees):
    with ss.open(path, 'rb') as f:
        data = f.read()
    found += records(ss, data, '/' + rel)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
