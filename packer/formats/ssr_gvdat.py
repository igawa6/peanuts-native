# GO VACATION's resource archives (DISC.DAT, SHD/SHD.DAT): files one after another with no header or magic, each stored as it is or as one zlib stream (78 da), at any offset. The table
# of contents is not in the file, so the streams are found by their header and proved by zlib's own checksum. The stored files are scanned in place, as any file's are.
# A reader of shader_split.py: shader_readers.py has the contract and the order
import mmap, os, zlib

MAGICS = ()
JOB = None
NAMES = ('DISC.DAT', 'SHD.DAT', 'RIZ.DAT')
MARKS = (b'BNSH\0\0\0\0', b'BAHS', b'VFXB', b'\x91\x68\x86\x19')   # what scan_blob and glslc_shaders find shaders by
STEP = 1 << 20


def takes(ss, path, rel, head, args): return len(args) < 3 and os.path.basename(rel) in NAMES and (head == bytes(16) or head[:4] == b'FRES')


def streams(d):
    """(offset, bytes) of every zlib stream in d"""
    p = 0
    while (p := d.find(b'\x78\xda', p)) >= 0:
        z, q, out = zlib.decompressobj(), p, bytearray()
        try:
            while not z.eof and q < len(d): out += z.decompress(d[q:q + STEP]); q += STEP
        except zlib.error: p += 1; continue
        if not z.eof: p += 1; continue
        yield p, bytes(out)
        p = min(q, len(d)) - len(z.unused_data)


def scan(ss, path, rel, head, args, found, trees):
    def blob(b, label):
        n = len(found); ss.scan_blob(b, label, found)
        if len(found) == n and MARKS[3] in b: found.extend(ss.glslc_shaders(b, label, need=False))
    with open(path, 'rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as d:
        if any(d.find(m) >= 0 for m in MARKS[:3]): blob(d[:], '/' + rel)
        for o, b in streams(d):
            if any(m in b for m in MARKS): blob(b, f'/{rel}#z{o:#x}')
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
