# Ubisoft Scimitar NVN shader records in main's data (scan_main: Assassin's Creed: The Ezio Collection), one stage each. The records in .forge archives are ssr_forge's.
# A reader of main's data for shader_split.py: shader_readers.py has the contract (MAIN)
import re
import struct

TAG = '#SCIMITAR@'
SINGLE_STAGE = (TAG,)
CTL_MAGIC = b'\x34\x12\x76\x98'


def scan_main(ss, img, label):
    """A record is a header of 0x34 bytes (AC II and Brotherhood; 0x30 on Revelations) holding u32 control length, u32 code offset (equal to the control length) and
    u32 code length at -0x30..-0x24 (-0x2c..-0x20) and u32 record end (header + control + code) at -0x10, followed directly by the control section and its code area,
    at unaligned offsets (headerless compute shaders too). split_once passes the control sections found here to raw_shaders as known, so it does not take them again.
    Nothing is read from a main that holds no control section"""
    if CTL_MAGIC not in img: return []
    out = []; end = 0
    for m in re.finditer(re.escape(CTL_MAGIC), img):
        c = m.start()
        if c < end or c < 0x30 or c + 0x708 > len(img): continue   # end: a control magic inside the record before is not a record
        nctl, n = struct.unpack_from('<I', img, c + 0x20)[0], struct.unpack_from('<I', img, c + 0x704)[0]
        if not (0x760 <= nctl <= 0x880 and 0x80 <= n and c + nctl + n <= len(img)): continue
        hdr = next((h for h in (0x34, 0x30) if c >= h and struct.unpack_from('<III', img, c - (h - 4)) == (nctl, nctl, n)
                    and struct.unpack_from('<I', img, c - 0x10)[0] == h + nctl + n), 0)
        if not hdr: continue
        ctl, code = img[c:c + nctl], img[c + nctl:c + nctl + n]
        st = ss.glslc_stage(ctl, code)
        if not st or ss.check(label, st, ctl, code): continue
        out.append((f'{label}{TAG}{c:#x}', st, ctl, code))
        end = max(end, c + nctl + n)
    return out
