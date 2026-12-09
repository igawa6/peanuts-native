# MonoGame MGFX version 10 effects (mgfx10_shaders), and those of main's own data (scan_main: MonoGame's built-in effects, SpriteEffect and the like, which
# Teenage Mutant Ninja Turtles: Shredder's Revenge links into main: 64 shaders). Version 10 has 32-bit buffer, parameter and shader counts where version 8,
# which the split's own mgfx_effect reads, has 8- and 16-bit ones. ssr_zxnb.py reads the version 10 effects of .zxnb files with mgfx10_shaders.
# A reader of main's data for shader_split.py: shader_readers.py has the contract (MAIN)
import struct

TAG = '#MGFX@'
MGFX10 = b'MGFX\x0a\x28'   # magic, version 10, profile 0x28


def mgfx10_shaders(ss, d, p, label):
    """The NVN shaders of the MGFX version 10 effect at d[p:]: 'MGFX', u8 version 10, u8 profile 0x28, u32 effect key; u32 constant buffer count, each {name, i16 size,
    u32 parameter count, {u32 parameter, u16 offset} each}; u32 shader count, each {u8 vertex (1) or pixel (0), u32 size, u32 control size, the control section,
    u32 code size, the code area} followed by its sampler and attribute lists, so the next shader is found by its control magic. Version 8 has 8-bit counts and
    16-bit sizes there. [] unless every declared shader is read, its lengths add up and its stage is the code's"""
    r = ss._Rd(d, p + 10)
    try:
        buffers = r.un('<I')
        if buffers > 255: return []
        for _ in range(buffers):
            r.str()
            r.raw(2)
            params = r.un('<I')
            if params > 255: return []
            r.raw(6 * params)
        count = r.un('<I')
    except (IndexError, struct.error):
        return []
    if not 0 < count <= 255 or d[r.p + 9:r.p + 13] != ss.CTL_MAGIC: return []
    out, cursor = [], r.p
    for i in range(count):
        ctl_at = d.find(ss.CTL_MAGIC, cursor + 9)
        if ctl_at < 0 or ctl_at + 4 > len(d): break
        shader_at = ctl_at - 9
        vs, size, ctl_size = struct.unpack_from('<BII', d, shader_at)
        end = shader_at + 5 + size
        code_size_at = ctl_at + ctl_size
        if vs > 1 or code_size_at + 4 >= end or end > len(d): break
        code_size, = struct.unpack_from('<I', d, code_size_at)
        if code_size_at + 4 + code_size != end: break
        ctl, code = d[ctl_at:code_size_at], d[code_size_at + 4:end]
        stage = ('ps', 'vs')[vs]
        if code[:4] != ss.GFX_MAGIC or ss.sph_stage(code) != stage or ss.check(label, stage, ctl, code): break
        out.append((f'{label}#MGFX@{p:#x}#{i}', stage, ctl, code))
        cursor = end
    return out if len(out) == count else []


def scan_main(ss, img, label):
    """Every MGFX 10 effect in main's data; nothing is read from a main without one"""
    out, p = [], img.find(MGFX10)
    while p >= 0:
        out += mgfx10_shaders(ss, img, p, label)
        p = img.find(MGFX10, p + 4)
    return out
