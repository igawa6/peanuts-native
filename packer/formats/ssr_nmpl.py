# The Nmpl engine's NMPL_NVN shader records (Village in the Shade) and Falcom's FAFULLFS archives (Ys VIII: .nvn GLSLC members).
# A reader of shader_split.py: shader_readers.py has the contract and the order
import re
import struct

MAGICS = ((0, b'FAFULLFS'),)
JOB = None
TAG = '#NMPL@'
SINGLE_STAGE = (TAG,)
NMPL = b'NMPL_NVN'
CHUNK = 1 << 24


def takes(ss, path, rel, head, args):
    return head[:8] == b'FAFULLFS' or rel.lower().endswith('.nro')


def records(ss, d, label):
    out = []
    for m in re.finditer(NMPL, d):
        h = m.start()
        if d[h + 10:h + 16] != b'SHADER': continue
        oc, og, _, nc, ng = ss.field(d, '<5I', h + 0x14, f'{label} NMPL @{h:#x}')
        ctl, code = ss.span(d, h + oc, nc, f'{label} NMPL @{h:#x} control section'), ss.span(d, h + og, ng, f'{label} NMPL @{h:#x} code area')
        st = ss.glslc_stage(ctl, code); why = ss.check(label, st, ctl, code) if st else 'no stage'
        if why: ss.red(f'{label} NMPL @{h:#x}: {why}')
        out.append((f'{label}{TAG}{h:#x}', st, ctl, code))
    return out


def _scan_fafullfs_nvn(ss, f, rel, found, trees):
    f.seek(0)
    hdr = f.read(32)
    if len(hdr) < 32 or hdr[:8] != b'FAFULLFS': return None
    _, n, toc_off, toc_len = struct.unpack('<8s3Q', hdr)
    if not n or not toc_len or toc_off < n * 48: return None
    f.seek(toc_off - n * 48)
    tbl = f.read(n * 48)
    if len(tbl) < n * 48: return None
    f.seek(toc_off)
    toc = f.read(toc_len)
    if len(toc) < toc_len: return None
    for i in range(n):
        _, noff, zsz, sz, off, _ = struct.unpack_from('<6Q', tbl, i * 48)
        if noff >= toc_len or zsz or not sz: continue
        end = toc.find(b'\x00', noff)
        if end < 0: continue
        member = toc[noff:end].decode('utf-8', 'replace')
        if not member.lower().endswith('.nvn'): continue
        f.seek(off)
        blob = f.read(sz)
        if len(blob) < sz:
            ss.red(f'/{rel}/{member}: truncated FAFULLFS member')
            continue
        ss.glslc_shaders(blob, f'/{rel}/{member}', need=False, sink=found)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees


def scan(ss, path, rel, head, args, found, trees):
    with ss.open(path, 'rb') as f:   # through the split's open: a file inside a .nup (the phone's Prepare) has no descriptor to map
        if head[:8] == b'FAFULLFS':
            res = _scan_fafullfs_nvn(ss, f, rel, found, trees)
            if res is not None: return res
            f.seek(0)
        tail = b''
        while chunk := f.read(CHUNK):   # looked for in pieces first: the engine's texture archive is most of the RomFS, and has no record
            if NMPL in tail + chunk: break
            tail = chunk[-len(NMPL) + 1:]
        else: return None
        f.seek(0); d = f.read()
    got = records(ss, d, '/' + rel)
    if not got: return None
    found += got
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
