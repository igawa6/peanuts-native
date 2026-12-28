"""The shaders only the installed game version has (peanuts-docs/development/android/SHADERS.md "Shaders of a version the profile does not know"): a build made with Try
anyway translates the shaders of its split that the profile does not list into dmsh_vk_own.lib beside the game's library (engine/peanuts/reuse/own_shaders.py), the pack
takes it along (scripts/pack_android.py pack_shaders), and the host searches it first (vka_shader.c lib_find). A made-up game: the profile lists A, B and D, the
installed version has A, B and C. vk_android_build.py is stood in for (it needs the translator); the host's lookup is its own code, compiled here."""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / p) for p in ('engine/peanuts/reuse', 'engine/peanuts/mods', 'tests', 'packer', 'scripts')]
import mod_shaders as ms   # noqa: E402
import own_shaders as own   # noqa: E402
import pack_android   # noqa: E402
import test_mod_shaders as tms   # noqa: E402  (its synthetic shaders and SPIR-V)
import test_shader_reuse as tsr   # noqa: E402  (its small libraries)

GAME, OLD, NEW = tms.GAME, '11' * 16, '22' * 16   # OLD: the main build the profile lists
VS, PS, PS2, PS3 = tms.vs(1), tms.ps(1), tms.ps(2), tms.ps(3)
A, B, C, D = (tms.key(s) for s in (VS, PS, PS2, PS3))   # a vertex shader and the pixel shaders drawn with it: B in both versions, C the new one's, D the old one's
READS = {B: [0], C: [0, 3], D: [0]}   # the locations each pixel shader reads; A writes 0
VERSION = ms.chain_version()


def text(name): return (REPO / name).read_text(encoding='utf-8')


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='own_shaders_')); self.addCleanup(shutil.rmtree, self.tmp, True)


class Tool(Case):
    def setUp(self):
        super().setUp()
        self.prof = self.tmp / 'profiles' / GAME; self.prof.mkdir(parents=True)
        (self.prof / 'game.tsv').write_text(f'title_id\t{GAME}\nshader_groups\t/Course/=course\nshader_note\tTest shaders\nbuild\tv0\t1.0.0\tmain={OLD}\n', encoding='utf-8')
        p = mock.patch.dict(os.environ, {'DM_GAME': str(self.prof), 'J': '1', 'TMPDIR': str(self.tmp), 'DMSH_VK_RESULTS': str(self.tmp / 'game-results')})
        p.start(); self.addCleanup(p.stop)
        self.split(self.prof, PS3); shutil.rmtree(self.prof / 'pkg')
        self.dir = self.tmp / 'job/split'; self.split(self.dir, PS2)
        self.facts(self.prof, {A: 'game', B: 'game', D: 'game'}); self.facts(self.dir, {A: 'split', C: 'split'})
        self.lib = self.tmp / f'job/lib/v-{VERSION}/dmsh_vk.lib'
        tsr.write_lib(self.lib, [(A, tms.spirv(0, 3, [0])), (B, tms.spirv(4, 1, READS[B]))], 'game', VERSION, GAME)
        self.own = self.lib.with_name('dmsh_vk_own.lib')
        self.builds, self.code = [], 0

    def split(self, out, other):   # shader_split.py's own scan of a version that draws A with B and with other
        rom = self.tmp / ('romfs-' + out.name); out.mkdir(parents=True, exist_ok=True)
        for i, p in enumerate((PS, other)):
            f = rom / f'Course/{i}/m.szs'; f.parent.mkdir(parents=True); f.write_bytes(tms.sarc([(b'model.bfres', tms.bnsh(VS, p))]))
        with mock.patch.dict(os.environ): ms.scan(str(rom), str(out))

    def facts(self, d, of): (d / 'shader_facts.tsv').write_text('# facts\n' + ''.join(f'{k}\t{{"from":"{v}"}}\n' for k, v in sorted(of.items())), encoding='utf-8')

    def fake_build(self, argv, env):   # a vertex shader is padded for the pixel shaders the profile pairs it with, as vk_android_build.py pads
        prof = Path(env['DM_GAME'])
        self.builds.append((argv[4:], env, own.rows(prof / 'shader_facts.tsv')))
        if self.code: return self.code
        pairs = ms.pairs_of(prof)
        out = [(k, tms.spirv(4, 1, READS[k]) if k in READS else tms.spirv(0, 3, sorted({0}.union(*(READS[p] for v, p in pairs if v == k))))) for k in argv[4:]]
        tsr.write_lib(Path(argv[3]) / ('v-' + VERSION) / 'dmsh_vk.lib', out, 'own', VERSION, GAME)
        return 0

    def run_tool(self, build):
        main = self.tmp / 'main'; main.write_bytes(b'NSO0' + bytes(0x3c) + bytes.fromhex(build) + bytes(0x40))
        before = self.lib.read_bytes()
        with mock.patch.object(ms, 'run_build', self.fake_build): code = own.main([str(self.dir), str(self.lib), str(main)])
        self.assertEqual(self.lib.read_bytes(), before)   # the game's library is never touched
        self.assertEqual([p.name for p in self.tmp.glob('own_shaders-*')], [])   # the work folder goes
        self.assertEqual(sorted(p.name for p in self.lib.parent.iterdir()), sorted({'dmsh_vk.lib'} | ({'dmsh_vk_own.lib'} if self.own.exists() else set())))
        return code

    def test_an_unknown_version_gets_its_own_shaders(self):
        self.assertEqual(self.run_tool(NEW), 0)
        self.assertEqual([keys for keys, _, _ in self.builds], [[C], sorted([A, C])])   # A again: C reads location 3, which the game's A does not write
        self.assertEqual(ms.library_keys(str(self.own)), {A, C})
        self.assertEqual(ms.modules_io(str(self.own), {A}, 3), {A: {0, 3}})
        _, env, facts = self.builds[0]
        self.assertEqual([ln.split('\t') for ln in facts], [[k, f'{{"from":"{v}"}}'] for k, v in sorted({A: 'game', B: 'game', D: 'game', C: 'split'}.items())])
        self.assertNotEqual(env['DMSH_VK_RESULTS'], os.environ['DMSH_VK_RESULTS'])   # never the results of the game's library
        self.assertEqual((env['DMSH_VK_REQUIRE_ALL'], env['DMSH_VK_DELTA_FROM'], env['DMSH_VK_ABSENT_FILE']), ('0', '', ''))

    def test_a_listed_version_gets_none(self):
        self.own.write_bytes(b'an earlier build of another version')
        self.assertEqual(self.run_tool(OLD), 0)
        self.assertEqual(self.builds, []); self.assertFalse(self.own.exists())

    def test_a_version_registered_without_its_shaders(self):   # game.tsv shader_versions: the build row is there for the rewriter only
        with open(self.prof / 'game.tsv', 'a', encoding='utf-8') as f: f.write(f'build\tv1\t1.1.0\tmain={NEW}\nshader_versions\tv0\n')
        self.assertEqual(self.run_tool(NEW), 0)
        self.assertTrue(self.own.is_file())

    def test_nothing_new(self):
        shutil.rmtree(self.tmp / 'romfs-split'); shutil.rmtree(self.dir); self.split(self.dir, PS3)
        self.assertEqual(self.run_tool(NEW), 0)
        self.assertEqual(self.builds, []); self.assertFalse(self.own.exists())

    def test_a_split_that_kept_selected_shaders_only(self):
        (self.dir / 'pkg/selected.txt').write_text(f'{A}\n{B}\n', encoding='utf-8')
        self.assertEqual(self.run_tool(NEW), 0)
        self.assertEqual(self.builds, []); self.assertFalse(self.own.exists())

    def test_a_failed_build_leaves_none(self):
        self.own.write_bytes(b'an earlier one'); self.code = 1
        self.assertEqual(self.run_tool(NEW), 1)
        self.assertFalse(self.own.exists())


class PackStep(Case):
    def test_it_goes_into_the_pack_and_out_again(self):
        lib = self.tmp / 'cache/v-test'; lib.mkdir(parents=True); dst = self.tmp / 'pack/shaders/v-test'
        (lib / 'dmsh_vk.lib').write_bytes(b'the game\'s'); (lib / 'dmsh_vk_own.lib').write_bytes(b'its own')
        pack_android.dmsh_chain.write_stamp(str(lib), 'test', 'x')
        g = argparse.Namespace(id='test', dir=self.tmp / 'profile')
        def pack(cache):
            args = argparse.Namespace(shader_cache=cache, shader_pkg=None, shader_python=None, in_process=False, J=1)
            with mock.patch.multiple(pack_android, require_shaders=lambda g: None, vk_chain=lambda: 'test', library_current=lambda *a: True), \
                 mock.patch.object(pack_android.dmsh_chain, 'inputs', lambda g: 'x'):
                pack_android.pack_shaders(args, g, self.tmp / 'game', self.tmp / 'pack', self.tmp / 'v')
        pack(lib.parent)
        self.assertEqual((dst / 'dmsh_vk_own.lib').read_bytes(), b'its own')
        pack(dst.parent)   # only the code made again: the pack's own shaders folder is the cache
        self.assertEqual((dst / 'dmsh_vk_own.lib').read_bytes(), b'its own')
        (lib / 'dmsh_vk_own.lib').unlink(); pack(lib.parent)
        self.assertFalse((dst / 'dmsh_vk_own.lib').exists())
        self.assertEqual((dst / 'dmsh_vk.lib').read_bytes(), b'the game\'s')


HARNESS = r'''
#include "vka_shlib.h"
#include "../nvn/dmsh_chain.h"
#include "../nvn/dmsh_chain_vk.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#define DM_GAME_ID getenv("GAME")
#define VRED(...) (printf("[RED] "), printf(__VA_ARGS__), printf("\n"))
#define VLOG(...) (printf(__VA_ARGS__), printf("\n"))
size_t ZSTD_decompress(void *d, size_t n, const void *s, size_t m) { (void)d; (void)n; (void)s; (void)m; return 0; }
unsigned ZSTD_isError(size_t r) { (void)r; return 1; }
const char *ZSTD_getErrorName(size_t r) { (void)r; return "none here"; }
static vka_shlib g_lib; static char g_lib_path[1024];
@CODE@
static int lib_load(void) { return 1; }
@ID@
int main(int n, char **a) {
    char err[256] = "";
    snprintf(g_lib_path, sizeof g_lib_path, "%s", a[1]);
    if (!vka_shlib_open(&g_lib, a[1], DMSH_CHAIN, DMSH_VK_CHAIN, DM_GAME_ID, DMSH_VK_ABI, err, sizeof err)) { printf("game library: %s\n", err); return 1; }
    own_lib_load(); mod_libs_load();
    for (int i = 2; i < n; i++) {
        const vka_shlib *L; const dmsh_vk_entry *e = lib_find(strtoull(a[i], NULL, 16), &L);
        if (!e) printf("%s none\n", a[i]);
        else if (L == &g_own) printf("%s own\n", a[i]);
        else if (L == &g_lib) printf("%s game\n", a[i]);
        else printf("%s mod%d\n", a[i], (int)(L - g_mlib));
    }
    printf("library id %016llx\n", (unsigned long long)vka_shader_lib_id());
    return 0;
}
'''


@unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
class Host(Case):
    def setUp(self):
        super().setUp()
        src = text('engine/gfx/vk_android/vka_shader.c')
        code = src[src.index('#define VKA_MOD_LIBS'):]
        code = code[:code.index('\n}\n', code.index('*lib_find(')) + 3]
        ident = src[src.index('uint64_t vka_shader_lib_id(void) {'):]; ident = ident[:ident.index('\n}\n') + 3]
        vka = REPO / 'engine/gfx/vk_android'
        (self.tmp / 't.c').write_text(HARNESS.replace('@CODE@', code).replace('@ID@', ident), encoding='utf-8')
        subprocess.run(['cc', '-std=gnu11', '-D_GNU_SOURCE', '-g', '-Wall', '-Wno-unused-function', '-I', str(vka), '-I', str(REPO / 'engine/host'), '-o', str(self.tmp / 't'),
                        str(self.tmp / 't.c'), str(vka / 'vka_shlib.c')], check=True)
        self.lib = self.write('pack/shaders/v-x/dmsh_vk.lib', ['a1', 'b1'])

    def write(self, name, keys, answers=64):   # a library of this tree's versions; answers: the subgroup size its header names
        p = self.tmp / name
        tsr.write_lib(p, [(k.zfill(16), tsr.spirv_of(k)) for k in keys], 'x', VERSION, GAME)
        d = bytearray(p.read_bytes())
        d[8:24] = re.search(r'#define DMSH_CHAIN "(\w+)"', text('engine/gfx/nvn/dmsh_chain.h'))[1].encode().ljust(16, b'\0')
        at = tsr.delta.HEAD.size - 12 - 4   # subgroup_size, ssbo_align (two bytes each), abi: the header's last fields
        self.assertEqual(int.from_bytes(d[at:at + 2], 'little'), 64)
        d[at:at + 2] = answers.to_bytes(2, 'little'); p.write_bytes(d)
        return p

    def find(self, *keys, mods=()):
        r = subprocess.run([str(self.tmp / 't'), str(self.lib), *keys], capture_output=True, text=True, env=dict(os.environ, GAME=GAME, DM_VK_SHLIB_MODS=':'.join(map(str, mods))))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return dict(ln.split() for ln in r.stdout.splitlines() if len(ln.split()) == 2), r.stdout

    def test_searched_first_and_no_place_of_a_mod(self):
        self.write('pack/shaders/v-x/dmsh_vk_own.lib', ['a1', 'c1', 'd1'])
        mods = [self.write(f'mod{i}/dmsh_vk.lib', ['c1', f'e{i}']) for i in range(8)]
        got, out = self.find('a1', 'b1', 'c1', 'd1', 'e0', 'e7', 'f1', mods=mods)
        self.assertEqual(got, {'a1': 'own', 'b1': 'game', 'c1': 'own', 'd1': 'own', 'e0': 'mod0', 'e7': 'mod7', 'f1': 'none'})
        self.assertNotIn('[RED]', out)

    def test_without_one_nothing_changes(self):
        got, out = self.find('a1', 'c1', mods=[self.write('mod/dmsh_vk.lib', ['a1', 'c1'])])
        self.assertEqual(got, {'a1': 'game', 'c1': 'mod0'})
        self.assertNotIn('dmsh_vk_own.lib', out)

    def test_the_caches_stamp_names_both_libraries(self):   # a shader made again in it has the game library's key: the start's lists are walked again (vka_pso.c)
        def ident(): return self.find()[1].split('library id ')[1].split()[0]
        h = 1469598103934665603
        for b in self.lib.read_bytes()[:tsr.delta.HEAD.size]: h = (h ^ b) * 1099511628211 % (1 << 64)
        ids = [ident()]
        self.assertEqual(ids[0], f'{h:016x}')   # without one: the number every other build had before, so no cache of theirs is walked again
        for keys in (['a1'], ['a1', 'c1']):
            self.write('pack/shaders/v-x/dmsh_vk_own.lib', keys); ids.append(ident())
        self.assertEqual(len(set(ids)), 3, ids)

    def test_other_translator_answers_are_refused(self):
        self.write('pack/shaders/v-x/dmsh_vk_own.lib', ['a1', 'c1'], answers=32)
        got, out = self.find('a1', 'c1')
        self.assertEqual(got, {'a1': 'game', 'c1': 'none'})
        self.assertIn('[RED] shader library', out)


class Wiring(unittest.TestCase):
    def test_names_agree(self):
        name = 'dmsh_vk_own.lib'
        self.assertEqual((own.OWN, pack_android.OWN_LIB), (name, name))
        self.assertIn(f'#define VKA_OWN_LIB_FILE "{name}"', text('engine/gfx/vk_android/vka_shlib.h'))
        for f in ('app/ShaderLibs', 'build/ShaderUpgrade'): self.assertIn(f'String OWN = "{name}"', text(f'app/src/main/java/dev/peanuts/{f}.java'))

    def test_the_host_opens_it_with_the_library(self):
        src = text('engine/gfx/vk_android/vka_shader.c')
        load = src[src.index('static int lib_load(void)'):]
        self.assertLess(load.index('snprintf(g_lib_path'), load.index('own_lib_load();'))

    def test_the_shaders_step_of_a_try_anyway_build(self):
        svc = text('app/src/ondevice/java/dev/peanuts/app/PackService.java')
        self.assertIn("include 'engine/peanuts/reuse/*.py'", text('app/build.gradle'))   # the tool reaches the phone in tools.zip
        self.assertIn('OWN_SHADERS = "engine/peanuts/reuse/own_shaders.py"', svc)
        step = svc[svc.index('private String step('):]
        call = step.index('if (s.equals("shaders") && !checking && !engine.simulated() && !ownShaders(j, split, upMain, lib)) return "interrupted";')
        self.assertLess(step.index('code = engine.run(tool, argv, log.getPath());'), call)   # after the game's library, and only when that is made
        self.assertLess(step.index('if (code != 0) {'), call)
        body = svc[svc.index('private boolean ownShaders('):]; body = body[:body.index('\n    }\n')]
        self.assertLess(body.index('own.delete();'), body.index('if (!j.tryAnyway()) return true;'))   # a stale one goes in every build
        self.assertLess(body.index('if (!j.tryAnyway()) return true;'), body.index('engine.run('))
        self.assertIn('new Tail(j, "shaders", log, false)', body)   # its progress, not its counts: the card's "not in this game version" stays about the profile's list


if __name__ == '__main__':
    unittest.main()
