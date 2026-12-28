# Ubisoft Scimitar .forge archives (Assassin's Creed: The Ezio Collection v25/v31; Black Flag and Rogue v27): jobs makes ranges of each archive's entries of about
# equal stored size, and scan decodes a range's blocks (forge.py; Oodle through ss.oodle: the ooz worker, DM_OODLE_OOZ; v27's LZO1X blocks through forge.lzo1x).
# Versions 25/31 hold control section / code area pairs; v27 entries hold whole BNSH shader archives, scanned through ss.scan_blob. The Scimitar records in
# main are ssr_scimitar_main's.
# A reader of shader_split.py: shader_readers.py has the contract and the order

MAGICS = ()
JOB = 'Scimitar forge'
TAG = '#SCIMITAR:'
KIND = 'Scimitar forge'
SINGLE_STAGE = (TAG,)


def red(e):
    """One [RED] line for a forge error, and the split goes on: the tree's red() already prefixes its own message"""
    m = str(e)
    print(m if m.startswith('[RED]') else '[RED] ' + m, flush=True)


def jobs(ss, files, parts=64):
    """The entries of each .forge in files in ranges of about equal stored size → ([(forge path, rel, (JOB, version, entries)), …], the forge paths taken)"""
    import forge
    from romfs import mmap
    out, taken, ents = [], set(), []
    for p, r in files:
        if not p.endswith('.forge'): continue
        with ss.open(p, 'rb') as f:
            h = f.read(13)
            if not forge.is_forge(h): continue
            taken.add(p)
            try:
                ver = forge.version(h, '/' + r)
                with mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as d:
                    es = forge.entries(d, '/' + r)
            except ValueError as e:
                red(e); continue
            ents.append((p, r, ver, es))
    if not ents: return out, taken
    step = sum(s for _, _, _, e in ents for _, s, _ in e) / parts
    for p, r, ver, e in ents:
        cur, size = [], 0
        for x in e:
            cur.append(x); size += x[1]
            if size >= step: out.append((p, r, (JOB, ver, tuple(cur)))); cur, size = [], 0
        if cur: out.append((p, r, (JOB, ver, tuple(cur))))
    return out, taken


def shaders(ss, path, rel, ver, ents, out):
    """Decode a range of forge entries: v25/v31 adjacent control section / code area pairs in Oodle blocks; v27 BNSH shader archives in LZO1X blocks"""
    import forge
    from romfs import mmap
    with ss.open(path, 'rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as d:
        for off, size, name in ents:
            label = f'/{rel}{TAG}{name}'
            try: blobs = forge.read(d, off, size, ss.oodle, label)
            except (ValueError, SystemExit) as e: red(e); continue
            for b in blobs:
                if ver == 27 and b'BNSH\0\0\0\0' in b:
                    ss.scan_blob(b, label, out)
                    continue
                found, bad = forge.nvn_shaders(b)
                for c, why in bad: print(f'[RED] {label}@{c:#x}: {why}; left out', flush=True)
                for c, ctl, code in found:
                    st = ss.glslc_stage(ctl, code)
                    why = ss.check(label, st, ctl, code) if st else 'no stage in the code area header'
                    if why: print(f'[RED] {label}@{c:#x}: {why}; left out', flush=True); continue
                    out.append((f'{label}@{c:#x}', st, ctl, code))


def scan(ss, path, rel, head, args, found, trees):
    shaders(ss, path, rel, args[2][1], args[2][2], found)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
