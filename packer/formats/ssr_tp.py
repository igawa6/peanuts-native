# Spike Chunsoft TP v1 archives (Danganronpa: Trigger Happy Havoc and Danganronpa 2 Anniversary Edition .tp packs):
# 3-byte magic 'TP\x01', u32 toc_size (byte length of the TOC starting at offset 7, including the 4-byte count),
# u32 count, then count entries of (u8 name_len, UTF-8 name, u32 offset, u32 size, 16-byte MD5).
# Members that start with 'UnityFS\0' are scanned one at a time as Unity asset bundles without loading the whole archive into memory.
# A reader of shader_split.py: shader_readers.py has the contract and the order
import struct

MAGICS = ((0, b'TP\x01'),)
JOB = None
UNITY_MAGIC = b'UnityFS\0'


def entries(stream):
    """Parse a TP v1 TOC from stream and return [(name, offset, size), ...], or None if invalid."""
    stream.seek(0, 2)
    file_size = stream.tell()
    if file_size < 11:
        return None
    stream.seek(0)
    hdr = stream.read(11)
    if len(hdr) < 11 or hdr[:3] != b'TP\x01':
        return None
    toc_size, count = struct.unpack_from('<II', hdr, 3)
    data_start = 7 + toc_size
    if toc_size < 4 or data_start > file_size:
        return None
    toc = stream.read(toc_size - 4)
    if len(toc) != toc_size - 4:
        return None
    out = []
    pos = 0
    end = len(toc)
    for _ in range(count):
        if pos >= end:
            return None
        nlen = toc[pos]
        pos += 1
        if pos + nlen + 24 > end:
            return None
        name = toc[pos:pos + nlen].decode('utf-8', 'replace')
        pos += nlen
        off, size = struct.unpack_from('<II', toc, pos)
        pos += 24   # u32 offset, u32 size, 16-byte MD5
        if off < data_start or off + size > file_size:
            return None
        out.append((name, off, size))
    if pos != end:
        return None
    return out


def _scan_member(ss, f, rel, name, off, size, found, use_trees):
    large = ss.LARGE_LOCK is not None and size >= ss.LARGE_FILE
    if large:
        ss.LARGE_LOCK.acquire()
    try:
        f.seek(off)
        blob = f.read(size)
        if len(blob) != size:
            return set()
        return ss.unity_shaders(blob, f'/{rel}:{name}', found, use_trees)
    finally:
        if large:
            ss.LARGE_LOCK.release()


def scan(ss, path, rel, head, args, found, trees):
    import unityfs
    with ss.open(path, 'rb') as f:
        members = entries(f)
        if members is None:
            return None
        pairs = set()
        use_trees = trees if not ss.TREES else dict(ss.TREES)
        trees_before = len(use_trees)
        pending = []
        for name, off, size in members:
            if size < len(UNITY_MAGIC):
                continue
            f.seek(off)
            if f.read(len(UNITY_MAGIC)) != UNITY_MAGIC:
                continue
            try:
                pairs |= _scan_member(ss, f, rel, name, off, size, found, use_trees)
            except unityfs.NoTree:
                pending.append((name, off, size))
        if pending:
            if len(use_trees) == trees_before:
                return rel, {}, set(), 'defer'
            while pending:
                next_pending = []
                progressed = False
                for name, off, size in pending:
                    t_before = len(use_trees)
                    try:
                        pairs |= _scan_member(ss, f, rel, name, off, size, found, use_trees)
                        progressed = True
                    except unityfs.NoTree:
                        if len(use_trees) > t_before:
                            progressed = True
                        next_pending.append((name, off, size))
                if not progressed:
                    return rel, {}, set(), 'defer'
                pending = next_pending
    return rel, ss.uniq_keys(found), ss.var_pairs(found) | {(a, b, 'prog') for a, b in pairs}, trees
