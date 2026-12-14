# Metal Gear Solid 4's shader archives (Master Collection Vol. 2: common/shaders/vfp_Switch.<n>.pak, 'VPAK' version 3, named entries such as
# shaders/nx/r_sna01.nvnsl.vfp). The shaders inside are stored raw, one after another and repeated in each archive that needs them: a GLSLC code area (it
# starts with the graphics magic 0x12345678, or the compute one) directly followed by its control section (it starts with the control magic and names its
# own length at +0x20, 0x880 in the game), the code area a whole number of 256-byte blocks. The game compiles nothing at run time: every shader it draws
# with is in these files, so a library made from captures alone lacked whatever the player had not drawn yet (Snake's suit seen from another camera).
# A reader of shader_split.py: shader_readers.py has the contract and the order

MAGICS = ((0, b'VPAK'),)
JOB = None


def shaders(ss, d):
    """(control, code, code offset) of each shader in an archive's bytes, in file order, each key once. A control section's code area is the nearest code
    magic before it, after the previous control section, whose distance is a multiple of 256"""
    codes = []
    for m in (ss.GFX_MAGIC, ss.CS_MAGIC):
        i = d.find(m)
        while i >= 0: codes.append(i); i = d.find(m, i + 1)
    codes.sort()
    out, seen, prev_end, ci, i = [], set(), 0, 0, d.find(ss.CTL_MAGIC)
    while i >= 0:
        while ci < len(codes) and codes[ci] < i: ci += 1
        j, q = ci - 1, None
        while j >= 0 and codes[j] >= prev_end:
            if (i - codes[j]) % 256 == 0: q = codes[j]; break
            j -= 1
        n = int.from_bytes(d[i + 0x20:i + 0x24], 'little') if i + 0x24 <= len(d) else 0
        if q is not None and 0x24 <= n <= 0x10000 and i + n <= len(d):
            ctl, code = bytes(d[i:i + n]), bytes(d[q:i])
            k = ss.skey(ctl, code)
            if k not in seen: seen.add(k); out.append((ctl, code, q))
            prev_end = i + n
        else: prev_end = i + 4
        i = d.find(ss.CTL_MAGIC, i + 4)
    return out


def scan(ss, path, rel, head, args, found, trees):
    with ss.open(path, 'rb') as f: d = f.read()
    bad = {}
    for ctl, code, off in shaders(ss, d):
        where = f'/{rel}#VPAK@{off:#x}'
        st = ss.glslc_stage(ctl, code)
        why = 'no stage' if not st else ss.check(where, st, ctl, code)
        if why: bad[why] = bad.get(why, 0) + 1; continue
        found.append((where, st, ctl, code))
    for why, n in bad.items(): print(f'[RED] /{rel}: {n} VPAK shaders with {why}, left out', flush=True)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
