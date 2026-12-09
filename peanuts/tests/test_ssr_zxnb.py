#!/usr/bin/env python3
"""dm/gfx/tools/ssr_zxnb.py: MonoGame XNB effects wrapped in raw DEFLATE (.zxnb) and their MGFX version 10 shaders. Synthetic effects only, no game data: one
vertex and one pixel shader read back whole; a truncated one, a wrong stage and a short count give nothing; a .zxnb sound is no effect and is not read further;
MGFX 8 in the same wrapper still goes to the split's own reader."""
import atexit, os, shutil, struct, sys, tempfile, unittest, zlib
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / 'dm' / 'gfx' / 'tools'
sys.path.insert(0, str(TOOLS))

_PROFILE = Path(tempfile.mkdtemp(prefix='ssr-zxnb-profile-'))
atexit.register(shutil.rmtree, _PROFILE, ignore_errors=True)
(_PROFILE / 'testzxnb').mkdir()
(_PROFILE / 'testzxnb' / 'game.tsv').write_text('shader_groups\t\nshader_note\t\n')
_SAVED = {k: os.environ.pop(k, None) for k in ('DM_GAME', 'DM_GAMES_DIR')}
os.environ['DM_GAMES_DIR'], os.environ['DM_GAME'] = str(_PROFILE), 'testzxnb'
import shader_split as ss
import shader_readers as sr
import ssr_zxnb, ssr_mgfx10_main
for k, v in _SAVED.items():
    if v is None: os.environ.pop(k, None)
    else: os.environ[k] = v

CTL_LEN = 0x880


def shader(vs, fill):
    """One MGFX 10 shader record: the vertex flag, its size, the control section's size, a control section and a code area of that stage, then a sampler and an
    attribute list the reader steps over by the next control magic"""
    code = bytearray(0x80); code[:4] = ss.GFX_MAGIC
    struct.pack_into('<I', code, 0x30, (1 << 10 | 1) if vs else (5 << 10))   # SPH word 0: shader type 1 (vertex) or 5 (pixel)
    code[0x40:] = bytes([fill]) * 0x40
    ctl = bytearray(CTL_LEN); ctl[:4] = ss.CTL_MAGIC
    struct.pack_into('<I', ctl, 0x704, len(code))
    body = bytes(ctl) + struct.pack('<I', len(code)) + bytes(code)
    return struct.pack('<BII', vs, 4 + len(body), len(ctl)) + body + b'\0\0'   # + no samplers, no attributes (u8 counts)


def effect(shaders, count=None):
    """An MGFX 10 effect: the header, one constant buffer of one parameter, the shader count and the shaders"""
    buf = bytes([4]) + b'Main' + struct.pack('<hI', 16, 1) + struct.pack('<IH', 0, 0)
    n = len(shaders) if count is None else count
    return b'MGFX' + b'\x0a\x28' + struct.pack('<I', 0x1234) + struct.pack('<I', 1) + buf + struct.pack('<I', n) + b''.join(shaders)


def xnb(payload, reader=b'Microsoft.Xna.Framework.Content.EffectReader'):
    """An uncompressed XNB of one reader holding payload; its size at +6 counts the whole file"""
    body = bytes([1, len(reader)]) + reader + struct.pack('<i', 0) + b'\0' + b'\1' + struct.pack('<I', len(payload)) + payload
    size = 10 + len(body)
    return b'XNBS' + bytes([5, 0]) + struct.pack('<I', size) + body


def deflate(d):
    c = zlib.compressobj(9, zlib.DEFLATED, -zlib.MAX_WBITS)
    return c.compress(d) + c.flush()


class Mgfx10(unittest.TestCase):
    def test_vertex_and_pixel(self):
        d = b'\0' * 7 + effect([shader(1, 0xaa), shader(0, 0xbb)])
        out = ssr_mgfx10_main.mgfx10_shaders(ss, d, 7, '/fx.zxnb')
        self.assertEqual([(w, st) for w, st, _, _ in out], [('/fx.zxnb#MGFX@0x7#0', 'vs'), ('/fx.zxnb#MGFX@0x7#1', 'ps')])
        for _, st, ctl, code in out:
            self.assertEqual(len(ctl), CTL_LEN); self.assertEqual(len(code), 0x80); self.assertIsNone(ss.check('t', st, ctl, code))

    def test_truncated_gives_nothing(self):
        d = effect([shader(1, 0xaa), shader(0, 0xbb)])
        self.assertEqual(ssr_mgfx10_main.mgfx10_shaders(ss, d[:-0x30], 0, '/fx.zxnb'), [])

    def test_wrong_stage_gives_nothing(self):
        s = bytearray(shader(1, 0xaa)); s[0] = 0   # flagged pixel, its code a vertex shader
        self.assertEqual(ssr_mgfx10_main.mgfx10_shaders(ss, effect([bytes(s)]), 0, '/fx.zxnb'), [])

    def test_fewer_shaders_than_declared_gives_nothing(self):
        self.assertEqual(ssr_mgfx10_main.mgfx10_shaders(ss, effect([shader(1, 0xaa)], count=2), 0, '/fx.zxnb'), [])

    def test_other_versions_are_not_read_here(self):
        d = bytearray(effect([shader(1, 0xaa)])); d[4] = 8
        self.assertEqual(ssr_zxnb.effect_shaders(ss, bytes(d), '/fx.zxnb'), [])   # mgfx_effect's own: no version 8 effect in these bytes


class Main(unittest.TestCase):
    def test_effects_in_main(self):
        img = bytes(0x100) + effect([shader(1, 0xaa), shader(0, 0xbb)]) + bytes(0x40) + effect([shader(0, 0xcc)]) + bytes(0x100)
        out = ssr_mgfx10_main.scan_main(ss, img, 'main')
        self.assertEqual([(w, st) for w, st, _, _ in out], [('main#MGFX@0x100#0', 'vs'), ('main#MGFX@0x100#1', 'ps'), (f'main#MGFX@{0x100 + len(effect([shader(1, 0xaa), shader(0, 0xbb)])) + 0x40:#x}#0', 'ps')])

    def test_through_the_registry(self):
        img = bytes(0x10) + effect([shader(1, 0xaa)])
        self.assertEqual(len(sr.scan_main(ss._SS, img, 'main')), 1)


class Zxnb(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix='ssr-zxnb-')); self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)

    def scan(self, name, data):
        p = self.dir / name; p.write_bytes(data)
        return ss.scan_file((str(p), name))

    def test_effect_through_the_split(self):
        rel, keys, pairs, _ = self.scan('fx.zxnb', deflate(xnb(effect([shader(1, 0xaa), shader(0, 0xbb)]))))
        self.assertEqual(rel, 'fx.zxnb'); self.assertEqual(len(keys), 2)

    def test_a_sound_is_no_effect(self):
        self.assertEqual(self.scan('sfx.zxnb', deflate(xnb(b'MGFX' + bytes(64), reader=b'Microsoft.Xna.Framework.Content.SoundEffectReader'))), ('sfx.zxnb', {}, set(), {}))

    def test_an_effect_without_shaders_is_unreadable(self):   # scan_file turns a reader's red line into an unreadable file the split reports
        _, keys, _, extra = self.scan('bad.zxnb', deflate(xnb(b'nothing here')))
        self.assertEqual(keys, {}); self.assertEqual(extra[0], 'unreadable'); self.assertIn('without a supported MGFX effect', extra[1])

    def test_an_incomplete_effect_is_unreadable(self):
        _, keys, _, extra = self.scan('cut.zxnb', deflate(xnb(effect([shader(1, 0xaa)])))[:-40])
        self.assertEqual(keys, {}); self.assertEqual(extra[0], 'unreadable'); self.assertIn('incomplete XNB effect', extra[1])

    def test_claimed_by_name_only(self):
        r = next(x for x in sr.READERS if x.name == 'zxnb')
        self.assertTrue(r.takes(ss._SS, '/a/b.zxnb', 'b.zxnb', bytes(16), ('/a/b.zxnb', 'b.zxnb')))
        self.assertFalse(r.takes(ss._SS, '/a/b.xnb', 'b.xnb', bytes(16), ('/a/b.xnb', 'b.xnb')))


if __name__ == '__main__':
    unittest.main()
