"""engine/peanuts/mods/companion_shaders.py: the shaders a companion changes. Its package names shaders of the game's files and the bits it writes into their code; the tool
makes each changed copy from the game's own shader and hands them, with the shaders themselves, to vk_android_build.py with tables of their own. A game without those shaders
gets the "none" answer, a package that asks for something else than bits of a shader's code is refused. The build is stood in for (it needs the translator). No game files:
a synthetic RomFS, profile and package."""
import io
import json
import os
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / 'engine/peanuts/mods'), str(REPO / 'tests'), str(REPO / 'packer')]
import companion_shaders as cs   # noqa: E402
import mod_shaders as ms   # noqa: E402
import test_mod_shaders as tms   # noqa: E402  (its synthetic shaders and archives)
import test_shader_reuse as tsr   # noqa: E402  (its small libraries, write_lib)

FILE = 'Course/Kirby/Model.bfres'
AT = 0xb8   # the last instruction word of tms.stage's code area


def word(st, at=AT): return struct.unpack_from('<Q', st[1], at)[0]


def with_word(st, value, at=AT):   # the shader with another instruction word, as the companion leaves it in memory
    code = bytearray(st[1]); struct.pack_into('<Q', code, at, value)
    return st[0], bytes(code)


class CompanionShaders(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='companion_shaders_')); self.addCleanup(shutil.rmtree, self.tmp, True)
        self.prof = self.tmp / 'profiles' / tms.GAME; self.prof.mkdir(parents=True)
        (self.prof / 'game.tsv').write_text(f'title_id\t{tms.GAME}\nshader_groups\t/Course/=course\nshader_note\tTest shaders\n', encoding='utf-8')
        for t in ms.TABLES: (self.prof / t).write_text('# the game\'s own\n', encoding='utf-8')
        self.rom = self.tmp / 'romfs'
        self.vs, self.ps, self.other = tms.vs(1), tms.ps(0x1122334455667788), tms.ps(2)
        p = self.rom / FILE; p.parent.mkdir(parents=True); p.write_bytes(tms.bnsh(self.vs, self.ps) + bytes(-len(tms.bnsh(self.vs, self.ps)) % 0x1000) + tms.bnsh(tms.vs(3), self.other))
        self.pkg = self.tmp / 'peanuts/KirbyTest'; (self.pkg / 'dualscreen').mkdir(parents=True)
        self.out = self.pkg / 'shaders'
        self.lib_dir = self.out / ('v-' + ms.chain_version())
        p = mock.patch.dict(os.environ, {'DM_GAME': str(self.prof), 'J': '1', 'TMPDIR': str(self.tmp)}); p.start(); self.addCleanup(p.stop)
        sys.modules.pop('shader_split', None)   # it takes the profile when it is imported; the app's runner forgets it after a run too
        self.builds = []

    def package(self, shaders, **top): (self.pkg / cs.CHANGES).write_text(json.dumps({'format': 1, 'shaders': shaders, **top}), encoding='utf-8')

    def shader(self, **kw): return {'file': FILE, 'shader': tms.key(self.ps), 'words': [[AT, '00000000ffff0000']], 'changes': [['12340000'], ['56780000']], **kw}

    def fake_build(self, argv, env):
        prof = Path(env['DM_GAME'])
        self.builds.append({'keys': argv[4:], 'map': (prof / 'shader_map.tsv').read_text(encoding='utf-8'), 'pairs': (prof / 'shader_pairs.tsv').read_text(encoding='utf-8'),
                            'pkg': b''.join(p.read_bytes() for p in sorted(Path(argv[2]).glob('*.bin')))})
        tsr.write_lib(Path(argv[3]) / ('v-' + ms.chain_version()) / 'dmsh_vk.lib', [(k, tsr.spirv_of(k)) for k in argv[4:]], 'companion', ms.chain_version(), tms.GAME)
        return 0

    def run_tool(self):
        with mock.patch.object(ms, 'run_build', self.fake_build):
            return cs.main([str(self.pkg), str(self.rom), '-', str(self.out)])

    def test_changed_copies(self):
        self.package([self.shader()])
        self.assertEqual(self.run_tool(), 0)
        b, = self.builds
        w = word(self.ps)
        copies = [with_word(self.ps, w & ~0xffff0000 | v) for v in (0x12340000, 0x56780000)]
        self.assertEqual(b['keys'], sorted([tms.key(self.ps)] + [tms.key(c) for c in copies]))   # the shader itself too, not the file's others
        for c in copies:
            self.assertIn(c[1], b['pkg'])   # the code as the companion leaves it in memory: only the masked bits differ
            self.assertIn(f'{tms.key(self.vs)}\t{tms.key(c)}\n', b['pairs'])   # drawn with the same vertex shader
        self.assertIn(f'/{FILE}#BNSH@0x0#var0#change1', b['map'])
        self.assertTrue((self.lib_dir / 'dmsh_vk.lib').is_file())
        self.assertFalse((self.lib_dir / 'none').exists())

    def test_a_change_that_is_the_games_own_look(self):   # one row leaves the shader as it is, two rows are the same: one copy
        self.package([self.shader(changes=[[f'{word(self.ps) & 0xffff0000:x}'], ['12340000'], ['12340000']])])
        self.assertEqual(self.run_tool(), 0)
        self.assertEqual(len(self.builds[0]['keys']), 2)

    def test_another_version_of_the_game(self):   # neither the shader nor the file: nothing to translate, and that is an answer
        self.lib_dir.mkdir(parents=True); (self.lib_dir / 'dmsh_vk.lib').write_bytes(b'an earlier answer')
        for gone in (self.shader(shader='00000000000000aa'), self.shader(file='Course/Gone.bfres')):
            with self.subTest(**{k: gone[k] for k in ('file', 'shader')}):
                self.package([gone])
                self.assertEqual(self.run_tool(), 0)
                self.assertEqual(self.builds, [])
                self.assertTrue((self.lib_dir / 'none').is_file())
                self.assertFalse((self.lib_dir / 'dmsh_vk.lib').exists())

    def test_failed_build_leaves_no_answer(self):
        self.package([self.shader()])
        with mock.patch.object(ms, 'run_build', lambda argv, env: 1):
            self.assertEqual(cs.main([str(self.pkg), str(self.rom), '-', str(self.out)]), 1)
        self.assertEqual(sorted(os.listdir(self.lib_dir)), [])

    def test_other_containers(self):   # the scan is the game's build's: a member of a SARC, one of an archive read in ranges (zip_jobs), with and without a map of the game's shaders
        import zipfile
        (self.rom / 'Pack').mkdir()
        (self.rom / 'Pack/Hero.sarc').write_bytes(tms.sarc([(b'Model/Hero.bfsha', tms.bnsh(tms.vs(5), tms.ps(5)))]))
        with zipfile.ZipFile(self.rom / 'game.zip', 'w') as z: z.writestr('shaders/hero.bin', tms.bnsh(tms.vs(6), tms.ps(6)))
        self.package([self.shader(file=f, shader=tms.key(tms.ps(n)), words=[[AT, 'ff']], changes=[['70']]) for f, n in (('Pack/Hero.sarc', 5), ('game.zip', 6))])
        for known in (True, False):
            with self.subTest(map=known):
                if not known: (self.prof / 'shader_map.tsv').unlink(); sys.modules.pop('shader_split', None)
                self.builds.clear()
                self.assertEqual(self.run_tool(), 0)
                self.assertEqual(self.builds[0]['keys'], sorted({tms.key(s) for n in (5, 6) for s in (tms.ps(n), with_word(tms.ps(n), 0x70))}))
                self.assertIn(f"{tms.key(tms.vs(6))}\t{tms.key(with_word(tms.ps(6), 0x70))}\n", self.builds[0]['pairs'])

    def test_list_and_check(self):   # the author's commands: no translator
        def run(*argv):
            with mock.patch('sys.stdout', new_callable=io.StringIO) as o: return cs.main([str(a) for a in argv]), o.getvalue()
        code, text = run('--list', self.rom, f'/{FILE}#BNSH@0x0#var0', self.tmp / 'dump')   # a source of shader_map.tsv as it is
        self.assertEqual((code, text.splitlines()[0]), (0, 'file\t' + FILE))
        self.assertIn(f'{tms.key(self.ps)}\tpixel\t{len(self.ps[1]):#x}\t/{FILE}#BNSH@0x0#var0\n', text)
        self.assertEqual((self.tmp / 'dump' / f'{tms.key(self.ps)}.code').read_bytes(), self.ps[1])
        self.assertEqual(run('--list', self.rom, 'Course/Gone.bfres')[0], 1)
        (self.rom / 'a.sarc').write_bytes(tms.sarc([(b'Model/Hero.bfsha', tms.bnsh(tms.vs(5), tms.ps(5)))]))   # a member's source names the archive's file
        self.assertEqual(run('--list', self.rom, '/a.sarc/Model/Hero.bfsha#BNSH@0x0#var0')[1].splitlines()[0], 'file\ta.sarc')
        self.package([self.shader()])
        code, text = run('--check', self.pkg, self.rom)
        self.assertEqual(code, 0)
        self.assertIn(f'  change 1\t{tms.key(with_word(self.ps, word(self.ps) & ~0xffff0000 | 0x56780000))}\n', text)
        self.package([self.shader(), self.shader(shader='00000000000000aa')])
        code, text = run('--check', self.pkg, self.rom)
        self.assertEqual(code, 1)
        self.assertIn(f'00000000000000aa\t{FILE}\t[RED] not in the game', text)
        self.assertEqual(self.builds, [])

    def test_refused_packages(self):
        bad = {'a path out of the RomFS': self.shader(file='../../data/secret'), 'an absolute path': self.shader(file='/etc/passwd'), 'no key': self.shader(shader='purple'),
               'an odd offset': self.shader(words=[[4, 'ff']]), 'the same word twice': self.shader(words=[[8, 'ff'], [8, 'ff00']], changes=[['0', '0']]),
               'a mask of more than 64 bits': self.shader(words=[[8, '1' + '0' * 16]]), 'no words': self.shader(words=[], changes=[]),
               'bits outside the mask': self.shader(changes=[['1']]), 'too few values': self.shader(changes=[[]]),
               'too many changes': self.shader(changes=[[f'{i:x}0000'] for i in range(cs.MAX_CHANGES + 1)])}
        for what, s in bad.items():
            with self.subTest(what):
                self.package([s])
                with self.assertRaises(SystemExit) as e: self.run_tool()
                self.assertIn('[RED] companion shaders: ' + cs.CHANGES, str(e.exception))
        self.package([self.shader(words=[[0x8000, 'ff']], changes=[['1']])])   # known only once the shader is read
        with self.assertRaises(SystemExit) as e: self.run_tool()
        self.assertIn('a word lies outside', str(e.exception))
        self.package([self.shader()], format=2)
        with self.assertRaises(SystemExit) as e: self.run_tool()
        self.assertIn('format 2', str(e.exception))
        self.assertEqual(self.builds, [])


if __name__ == '__main__':
    unittest.main()
