"""shader_split.sead_prim_shaders: sead's primitive drawer file, four u32 offsets and then a vertex and a pixel shader, as Switch 1 games hold it (New Super Mario Bros. U Deluxe's
System/PrimitiveRenderer/primitive_drawer_nvn_shader.bin). Without it the game's filled rectangles are missing: coins keep every frame drawn before, window panels lose their shape."""
import os, struct, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import shader_split as ss


def ctl(n, code):
    b = bytearray(n)
    b[:4] = ss.CTL_MAGIC; struct.pack_into('<I', b, 4, 1)
    struct.pack_into('<I', b, 0x20, n); struct.pack_into('<I', b, 0x704, len(code))
    return bytes(b)


def code(sph, n):
    b = bytearray(n); b[:4] = ss.GFX_MAGIC; struct.pack_into('<I', b, 0x30, sph); b[0x80:] = bytes(i & 0xff for i in range(n - 0x80))
    return bytes(b)


VS, PS = code(1 << 10, 0x300), code(5 << 10, 0x100)


def prim(nv=0xb31, np=0x87f, vs=VS, ps=PS):
    cv, cp = ctl(nv, vs), ctl(np, ps)
    b = bytearray(0x1c00); at = (0x10, 0xb48, 0x1400, 0x1700)
    struct.pack_into('<4I', b, 0, *at)
    for a, d in zip(at, (cv, cp, vs, ps)): b[a:a + len(d)] = d
    return bytes(b), cv, cp


class SeadPrim(unittest.TestCase):
    def test_switch_1_file(self):
        d, cv, cp = prim()
        self.assertEqual(ss.sead_prim_shaders(d, '/p.bin'), [('/p.bin#SEADPRIM@0x10', 'vs', cv, VS), ('/p.bin#SEADPRIM@0xb48', 'ps', cp, PS)])

    def test_stages_swapped_is_another_file(self):
        self.assertEqual(ss.sead_prim_shaders(prim(vs=code(5 << 10, 0x300))[0], '/p.bin'), [])

    def test_cut_file(self):
        d = prim()[0]
        for n in (0, 0xf, 0x700, 0x1500, 0x17ff): self.assertEqual(ss.sead_prim_shaders(d[:n], '/p.bin'), [], hex(n))

    def test_length_out_of_the_file(self):
        d = bytearray(prim()[0]); struct.pack_into('<I', d, 0x10 + 0x20, 0x7fffffff)
        self.assertEqual(ss.sead_prim_shaders(bytes(d), '/p.bin'), [])


if __name__ == '__main__': unittest.main()
