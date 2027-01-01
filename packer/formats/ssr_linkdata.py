# A range of LINKDATA entries (linkdata_jobs, linkdata_shaders: Fire Emblem: Three Houses' DATA0.bin / DATA1.bin). The catch-all of archive jobs: every job no reader before it took.
# A reader of shader_split.py: shader_readers.py has the contract and the order

import io
import struct
import zlib

MAGICS = ()
JOB = '*'   # any archive job


def scan(ss, path, rel, head, args, found, trees):
    ss.linkdata_shaders(path, rel, args[2], found)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees


BLOCK = 32 << 10
MAX_EXPANDED = 128 << 20   # per worker, one decoded entry at a time (Attack on Titan 2's largest is 97 MiB)


def sector_entries(ss, path):
    """LINKDATA with a 0x77df9 index inside (Attack on Titan 2). Normalize sector records to linkdata_shaders' byte ranges.
    An empty slot still counts for the #entry in a shader source. The four-byte fill records in LINKDATA_B.BIN are empty too."""
    if not path.lower().endswith('.bin'): return None
    with ss.open(path, 'rb') as f:
        head = f.read(16)
        if len(head) != 16: return None
        magic, count, sector, reserved = struct.unpack('<4I', head)
        if (magic, sector, reserved) != (0x77df9, 256, 0): return None
        size = ss.os.path.getsize(path)
        end = 16 + 16 * count
        if not count or end > size: ss.damaged(path, f'LINKDATA index of {count} entries')
        if count > 100000: ss.red(f'{path}: too many LINKDATA entries ({count})')
        table = f.read(16 * count)
        if len(table) != 16 * count: ss.damaged(path, 'short LINKDATA index')
        entries = []
        for i, (start, stored, expanded) in enumerate(struct.iter_unpack('<QII', table)):
            off = start * sector
            if stored:
                if off < end or off + stored > size: ss.damaged(path, f'LINKDATA entry {i} at {off:#x}, size {stored:#x}')
                end = off + stored
            elif expanded: ss.damaged(path, f'empty compressed LINKDATA entry {i}')
            if stored == 4 and expanded == 0x01010101:
                f.seek(off)
                if f.read(4) != b'\x01' * 4: ss.red(f'{path}: invalid LINKDATA placeholder at entry {i}')
                stored = expanded = 0
            if expanded:
                blocks = (expanded + BLOCK - 1) // BLOCK
                if expanded > MAX_EXPANDED or not 8 + blocks * 5 <= stored <= 8 + blocks * (4 + 2 * BLOCK):
                    ss.red(f'{path}: invalid LINKDATA entry {i} sizes ({stored} stored, {expanded} expanded)')
            entries.append((off, expanded or stored, stored, int(bool(expanded))))
    return entries, inflate_sectors


def inflate_sectors(d, n):
    """A repeated expanded length, then length-prefixed zlib streams without padding and a zero terminator.
    Each stream must end at both its stored and its expanded boundary, including the last, possibly short block."""
    if not 0 < n <= MAX_EXPANDED or len(d) < 12 or struct.unpack_from('<I', d)[0] != n: return None
    out, pos = io.BytesIO(), 4
    while pos + 4 <= len(d):
        size = struct.unpack_from('<I', d, pos)[0]; pos += 4
        if not size: return out.getvalue() if pos == len(d) and out.tell() == n else None
        if out.tell() == n or size > 2 * BLOCK or pos + size > len(d): return None
        want = min(BLOCK, n - out.tell())
        z = zlib.decompressobj()
        try: part = z.decompress(d[pos:pos + size], want + 1)
        except zlib.error: return None
        if not z.eof or z.unused_data or z.unconsumed_tail or len(part) != want: return None
        out.write(part)
        pos += size
    return None
