# An Unreal Engine 3 global shader cache (BMSG) or package (ue3_body, ue3_shaders: Batman: Arkham Knight; unified_shaders: XCOM 2 Collection's UniShaderBuffer).
# A reader of shader_split.py: shader_readers.py has the contract and the order
import struct

MAGICS = ((0, b'BMSG'), (0, bytes.fromhex('c1832a9e')))
JOB = None
UNIFIED = '#UE3U@'   # a shader of the paired arrays (unified_shaders), labelled by its control section's offset in the decoded package: '#UE' keeps it a single-stage program
                     # (shader_split.SINGLE_STAGE), and it is not the targeted scan's '#UE3@' direct form (DIRECT_FORMS), so a targeted scan reads such a file whole


def takes(ss, path, rel, head, args):
    return head[:4] == b'BMSG' or ss.ue3_package(head)   # a package: the tag and a positive file version (UE3), or a whole-file chunk block size


def unified_shaders(ss, d, label, refused=()):
    """XCOM 2 Collection (Firaxis's Unreal Engine 3, package version 846, licensee 108): UniShaderBuffer-NX64.upk keeps every shader of the game in two byte arrays of one export,
    {u32 length, the control sections} then {u32 length, the code areas}, the i-th control section's code area being the i-th code area (32,947 of each in the base game's).
    Each control section is GLSLC's 0x880 bytes (its own length at +0x20, its code area's length at +0x704), followed by the engine's entries for it (12 bytes each, and a u32 0
    after some), so the next one starts at the next control magic; a code area has a graphics header, or none for a compute shader (glslc_stage). The arrays are taken only when
    their lengths fit the package and the code areas, walked by the controls' lengths, end exactly at the end of the second array; refused: (offset, length) ranges of the decoded
    package a decoder could not fill (zeros there), which neither array may touch. → [(label, stage, control section, code area), ...]"""
    out, at = [], 0
    while (c0 := d.find(ss.CTL_MAGIC, at)) >= 4:
        alen = struct.unpack_from('<I', d, c0 - 4)[0]
        a_end = c0 + alen
        if not (0x880 <= alen and a_end + 4 <= len(d)): at = c0 + 4; continue
        blen = struct.unpack_from('<I', d, a_end)[0]
        b0 = a_end + 4; b_end = b0 + blen
        if not (blen and b_end <= len(d) and (d[b0:b0 + 4] in (ss.GFX_MAGIC, ss.CS_MAGIC) or ss.sched_word(d[b0:b0 + 8]))):
            at = c0 + 4; continue   # not two arrays of this form: a control magic of something else
        ctls, p = [], c0
        while 0 <= p < a_end:
            ctls.append(p); p = d.find(ss.CTL_MAGIC, p + 0x880, a_end)
        if any(o < b_end and c0 - 4 < o + n for o, n in refused):
            ss.red(f'{label}: its paired shader arrays at {c0 - 4:#x}..{b_end:#x} lie over a block the decoder could not decode')
        pos, got = b0, []
        for c in ctls:
            ctl = d[c:c + 0x880]
            if len(ctl) < 0x880 or struct.unpack_from('<I', ctl, 0x20)[0] != 0x880: ss.red(f'{label}: control section at {c:#x} is not 0x880 bytes (+0x20)')
            n = struct.unpack_from('<I', ctl, 0x704)[0]
            code = d[pos:pos + n]
            if pos + n > b_end: ss.red(f'{label}: the code area of the control section at {c:#x} runs past the code array ({pos:#x} + {n:#x} > {b_end:#x})')
            st = ss.glslc_stage(ctl, code)
            why = ss.check(label, st, ctl, code) if st else 'no stage in the code area or the control section'
            if why: ss.red(f'{label}: shader of the control section at {c:#x} ({st}): {why}')
            got.append((f'{label}{UNIFIED}{c:x}', st, ctl, code)); pos += n
        if pos != b_end: ss.red(f'{label}: the code areas of its {len(ctls)} control sections end at {pos:#x}, not at the end of the code array {b_end:#x}')
        out += got; at = b_end
    return out


def plain_block(blk, u):
    """A chunk block _ue3_block_decode decodes itself (zlib, an LZ4 block of the raw length), in the same order, or None for one it gives the Oodle decoder"""
    import zlib
    if blk[:1] == b'\x78':
        try: return zlib.decompress(blk)
        except zlib.error: pass
    try:
        import lz4.block
        dec = lz4.block.decompress(blk, uncompressed_size=u)
        if len(dec) == u: return dec
    except Exception: pass
    return None


def tolerant_body(ss, d, label):
    """ue3_body with every block a decoder refuses (the ooz worker has no decoder of its type: XCOM 2's first block of UniShaderBuffer-NX64.upk, Oodle type 2, 282 bytes) left as zeros.
    → (the body, [(offset in the body, length), ...] of those blocks). A decoder that is gone, a chunk that is not one: red, as ue3_body"""
    tag = ss.UE3_TAG
    whole = len(d) >= 16 and d[:4] == tag and struct.unpack_from('<I', d, 4)[0] in ss.UE3_WHOLE_BLOCKS
    i = 0 if whole else d.find(tag, 4)
    if i < 0: return d, []
    out, size, refused = ([] if whole else [d[:i]]), (0 if whole else i), []
    while i < len(d):
        if d[i:i + 4] != tag:
            if not any(d[i:]): break
            ss.red(f'{label}: no compressed chunk at {i:#x} (the chunks do not run to the end of the package)')
        if i + 16 > len(d): ss.red(f'{label}: truncated compressed chunk at {i:#x}')
        bs, cs, us = struct.unpack_from('<III', d, i + 4)
        if not bs: ss.red(f'{label}: chunk at {i:#x} has block size 0')
        nb = (us + bs - 1) // bs; o = i + 16 + 8 * nb
        for k in range(nb):
            c, u = struct.unpack_from('<II', d, i + 16 + 8 * k)
            blk = ss.span(d, o, c, f'{label} chunk at {i:#x} block {k}')
            data = blk if c == u else plain_block(blk, u)
            if data is None:   # an Oodle block, as _ue3_block_decode sends it on, but one the decoder refuses is kept as zeros
                data, gone = ss.oodle_ask(blk, u)
                if data is None:
                    if gone: ss.oodle_red(blk, u)
                    refused.append((size, u)); data = bytes(u)
            out.append(data); size += len(data); o += c
        i = o
    return b''.join(out), refused


def scan(ss, path, rel, head, args, found, trees):
    with ss.open(path, 'rb') as f: d = f.read()
    label = '/' + rel
    if d[:4] != ss.UE3_TAG:
        found += ss.ue3_shaders(d, label)
        return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
    try: body = ss.ue3_body(d, label)
    except SystemExit as e:
        # a block the decoder refused costs the file, unless the file is XCOM 2's paired arrays and the refused blocks lie outside them (unified_shaders checks every record)
        if 'failed on a' not in str(e): raise
        body, refused = tolerant_body(ss, d, label)
        got = unified_shaders(ss, body, label, refused) if refused else []
        if not got: raise
        print(f'{label}: {len(refused)} block(s) the decoder refused ({", ".join(f"{n} bytes at {o:#x}" for o, n in refused)}) lie outside its paired shader arrays; '
              f'{len(got)} shaders read', flush=True)
        found += got
        return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
    found += ss.ue3_shaders(body, label) or unified_shaders(ss, body, label)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
