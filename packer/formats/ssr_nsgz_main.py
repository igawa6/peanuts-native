# NSGZ shader blobs in main's data (scan_main; Sega's Fenrir engine): 'NSGZ' + 4 spaces, u32 stored length, u32 0, then gzip of one BNSH file of one shader.
# One stage each (SINGLE_STAGE: the vertex shaders get the pixel cover). The blobs come in the order vertex, pixel, vertex, pixel ...; each vertex shader is also
# paired with the pixel shader after it (a '#var' label of its own, var_pairs). That pairing is inferred from the order the game first used them in (each vertex
# shader it asked for at boot was followed by the pixel shader after it in main), not read from a table. On a device, builds with these pairs had no
# 'not in the shader library' line (Valkyria Chronicles 4: a smoke run on Turnip 27.0.0-R2 and on Qualcomm 676.53, and 44 min and 8.5 min of play).
# A reader of main's data for shader_split.py: shader_readers.py has the contract (MAIN)
import struct, zlib

TAG = '#NSGZ@'
KIND = 'NSGZ shaders in main'
SINGLE_STAGE = (TAG,)
NSGZ = b'NSGZ    '


def scan_main(ss, img, label):
    if NSGZ not in img: return []
    out, pos = [], 0
    while (o := img.find(NSGZ, pos)) >= 0:
        pos = o + 8
        if o + 0x10 > len(img): break
        n, z = struct.unpack_from('<II', img, o + 8)
        if z or img[o + 0x10:o + 0x12] != b'\x1f\x8b' or o + 0x10 + n > len(img): continue
        try: bnsh = zlib.decompress(bytes(img[o + 0x10:o + 0x10 + n]), 31)
        except zlib.error: continue
        if bnsh[:4] != b'BNSH': continue
        for _, st, c, k in ss.bnsh_shaders(bnsh, 0, f'{label}{TAG}{o:x}'):
            out.append((f'{label}{TAG}{o:x}', st, c, k))
    var = [(f'{a[0]}#var', st, c, k) for a, b in zip(out, out[1:]) if a[1] == 'vs' and b[1] == 'ps' for _, st, c, k in (a, b)]
    return var + out   # main's entries are the last copy of each key (last_entries): the plain label, which the cover takes
