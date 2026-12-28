# Level-5 HBH1 shader files (Yo-kai Watch 4, Yo-kai Gakuen Y): one NVN stage per file in an NXGL block. Loose files are read here; HBH1
# entries decoded from CRI CPK archives go through scan_blob's HBH1 branch in shader_split.py. A stage names no partner, so every one is
# a program of one stage and gets the pixel input cover from SINGLE_STAGE.
# A reader of shader_split.py: shader_readers.py has the contract and the order

MAGICS = ((0, b'HBH1'),)
JOB = None
SINGLE_STAGE = ('#HBH1@',)


def scan(ss, path, rel, head, args, found, trees):
    with ss.open(path, 'rb') as f:   # through the split's open: a file inside a .nup has no descriptor to map
        d = f.read()
    found.append(ss.hbh1_shader(d, '/' + rel))
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
