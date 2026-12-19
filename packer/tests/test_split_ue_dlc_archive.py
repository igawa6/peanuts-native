"""Unreal Engine 4 add-ons with shader code archives of their own (The Outer Worlds: each story add-on's Gorgonpakchunk0-Switch.pak / Eridanospakchunk0-Switch.pak holds a
version 1 ShaderArchive-<plugin>-GLSL_SWITCH.ushaderbytecode): shader_split decodes them as it decodes the game's (uepak.v1_archives), and their rows name the add-on
(/ue_shaders/aoc/<index>/<archive>). And a version 8 pak whose footer names LZ4 'lz4' (The Outer Worlds' paks): the names are FNames, compared without case, so uepak.Pak.read
decodes its LZ4 files. Synthetic paks, no game files or keys."""
import hashlib
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_split_targeted as T   # its synthetic stages, and shader_split (as T.ss)

REPO = T.REPO
sys.path.insert(0, str(REPO / 'packer'))
import uepak

GAME = '0100F00DF00F0000'   # a profile only this test has (DM_GAMES_DIR)
BUILD = bytes(range(0x30, 0x40))


def fstr(s):
    b = s.encode() + b'\0'
    return struct.pack('<i', len(b)) + b


def lslg(tag, ctl, code):
    """A decoded Switch shader as uepak.lslg reads it: 'LSLG', the stage tag, a header, u32 code length, the code area, u32 control length, the control section, a tail"""
    return b'LSLG' + tag + bytes(10) + struct.pack('<I', len(code)) + code + struct.pack('<I', len(ctl)) + ctl + bytes(24)


def archive_v1(records):
    """A version 1 archive (test_uepak_v1's layout): u32 1, i32 count, per shader {hash 20, u64 offset, u32 size, u32 raw size, u8 frequency}, then the zlib-compressed code"""
    head, code = bytearray(struct.pack('<Ii', 1, len(records))), bytearray()
    for raw, fr in records:
        stored = zlib.compress(raw)
        head += hashlib.sha1(raw).digest() + struct.pack('<QIIB', len(code), len(stored), len(raw), fr)
        code += stored
    return bytes(head + code)


def pak_v8(path, files, methods, mount='../../../'):
    """A version 8 pak, index not encrypted: {name: (method or '', [stored blocks], raw size)}, each file's FPakEntry (53 bytes, + 4 + 16 per block) in front of its blocks
    (test_uepak_zstd's layout), with the footer's method names as given"""
    data, index = b'', b''
    for name, (method, blocks, raw) in files.items():
        off, meth = len(data), methods.index(method) + 1 if method else 0
        head = 53 + (4 + 16 * len(blocks) if meth else 0)
        spans, at = [], head
        for b in blocks: spans.append((at, at + len(b))); at += len(b)
        data += bytes(head) + b''.join(blocks)
        index += fstr(name) + struct.pack('<qqqi', off, sum(map(len, blocks)), raw, meth) + bytes(20)
        if meth: index += struct.pack('<i', len(spans)) + b''.join(struct.pack('<qq', s, t) for s, t in spans)
        index += struct.pack('<BI', 0, 0x10000 if meth else 0)
    index = fstr(mount) + struct.pack('<i', len(files)) + index
    ioff = len(data); data += index
    names = b''.join(m.encode().ljust(32, b'\0') for m in methods).ljust(32 * 5, b'\0')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data + bytes(16) + b'\x00' + struct.pack('<IIQQ', uepak.PAK_MAGIC, 8, ioff, len(index)) + bytes(20) + names)


class LowerCaseMethod(unittest.TestCase):
    def test_lz4_named_in_lower_case_is_read(self):
        import lz4.block
        raw = b'cooked package ' * 40
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'pakchunk1-Switch.pak'
            pak_v8(path, {'Maps/A.uexp': ('lz4', [lz4.block.compress(raw, store_size=False)], len(raw)),
                          'Maps/B.uexp': ('Zlib', [zlib.compress(raw)], len(raw))}, ('Zlib', 'lz4'))
            p = uepak.Pak(str(path))
            try:
                self.assertEqual(p.files['Maps/A.uexp']['method'], 'lz4')
                self.assertEqual(p.read('Maps/A.uexp'), raw)
                self.assertEqual(p.read('Maps/B.uexp'), raw)
            finally: p.f.close()


class AddOnArchive(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()); self.addCleanup(lambda: shutil.rmtree(self.tmp))
        prof = self.tmp / 'profiles' / GAME; prof.mkdir(parents=True)
        (prof / 'game.tsv').write_text(f'title_id\t{GAME}\nbuild\tv0\t1.0.0\tmain={BUILD.hex()}\nshader_groups\tShaderArchive-=game\nshader_note\tTest shaders\n')
        self.main = self.tmp / 'v0' / 'exefs' / 'main'; self.main.parent.mkdir(parents=True)
        self.main.write_bytes(b'NSO0' + bytes(0x3c) + BUILD + bytes(0x100 - 0x50))
        (self.tmp / 'v0' / 'romfs' / 'Game').mkdir(parents=True); (self.tmp / 'v0' / 'romfs' / 'Game' / 'readme.txt').write_bytes(b'no shaders here')
        (vc, vk), (pc, pk) = T.vs(1), T.ps(1)
        body = archive_v1([(lslg(b'SV', vc, vk), 0), (lslg(b'SP', pc, pk), 3)])
        self.name = 'ShaderArchive-Plugin-GLSL_SWITCH.ushaderbytecode'
        pak_v8(self.tmp / 'aoc' / 'romfs' / 'Content' / 'Paks' / 'Switch' / 'Pluginpakchunk0-Switch.pak',
               {f'Game/Plugins/Plugin/Content/{self.name}': ('Zlib', [zlib.compress(body)], len(body))}, ('Zlib', 'lz4'))

    def test_the_add_on_archive_is_decoded(self):
        out = self.tmp / 'out'
        env = dict(os.environ, DM_GAME=GAME, DM_GAMES_DIR=str(self.tmp / 'profiles'), J='1', DM_SPLIT_SELECTED='0')
        for k in ('DM_SPLIT_RESUME', 'DM_SPLIT_TARGETED', 'DM_SPLIT_FILES', 'DM_SPLIT_DIRECT', 'DM_SPLIT_DIFF_DIR', 'DM_UE_SHADERS'): env.pop(k, None)
        r = subprocess.run([sys.executable, REPO / 'packer/shader_split.py', self.tmp / 'v0' / 'romfs', self.main, out / 'pkg', *[out / t for t in T.TABLES],
                            f'1={self.tmp / "aoc" / "romfs"}'], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        rows = [ln.split('\t') for ln in (out / 'shader_map.tsv').read_text().splitlines() if ln and not ln.startswith(('#', 'package'))]
        self.assertEqual(sorted(c[4] for c in rows), [f'/ue_shaders/aoc/1/{self.name}#UE0', f'/ue_shaders/aoc/1/{self.name}#UE1'])
        self.assertEqual(sorted(c[2] for c in rows), ['pixel', 'vertex'])


if __name__ == '__main__':
    unittest.main()
