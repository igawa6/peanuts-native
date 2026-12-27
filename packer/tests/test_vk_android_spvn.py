"""the native post-passes (vk_android_spvn.py, libdmsh_spvn from vk_android_spv_native/spvn.c) write the same modules as vk_android_spv.py. Real translated
modules (tests/fixtures/spvn: Yoshi's Crafted World, Trails in the Sky 1st Chapter, Hyrule Warriors: Age of Calamity; every stage the builds have and the
rewrites that fire on them) go through finish()'s steps with both, and every step's result and the module's bytes after it must be equal; the steps the library
does not make raise Fallback (finish() then makes the shader with the Python), and DMSH_VK_SPVN=0 turns the library off."""
import os
import struct
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'packer'))
import vk_android_spv as spv  # noqa: E402
import vk_android_spvn as spvn  # noqa: E402

FIXTURES = ROOT / 'tests/fixtures/spvn'


def steps(S, data, stage):
    """finish()'s calls of the passes (vk_android_build.py finish_with), the reflection's bindings made up → [(step, result, module bytes after it)]"""
    log = []
    m = S.Module(data)
    def rec(name, v): log.append((name, v, m.data()))
    if stage == 'vs': rec('integer_only_inputs', S.integer_only_inputs(m))
    rec('private_viewport_mask', stage == 'gs' and S.private_viewport_mask(m))
    rec('strip_unused_caps', S.strip_unused_caps(m))
    rec('formatless_storage_caps', S.formatless_storage_caps(m))
    rec('extended_format_caps', S.extended_format_caps(m))
    rec('workgroup_plain_arrays', S.workgroup_plain_arrays(m))
    rec('precise_minmax', S.precise_minmax(m))
    rec('txq_extra_components', S.txq_extra_components(m))
    hmma = stage == 'cs' and S.hmma_lds(m); rec('hmma_lds', hmma)
    if not hmma:
        S.promote_locals(m); rec('promote_locals', None)
        rec('loop_pool_search', S.loop_pool_search(m))
    rec('buffer_textures_split', S.buffer_textures_split(m))
    rec('nonuniform_arrays', S.nonuniform_arrays(m))
    rs = m.resources(); rec('resources', rs)
    for i, r in enumerate(sorted(rs, key=lambda e: e['binding'])): m.set_binding(r['id'], 1, 100 + i)
    rec('set_binding', None)
    rec('cache_raw_loads', S.cache_raw_loads(m, set()))
    if stage == 'vs': rec('init_outputs', S.init_outputs(m, {0, 1, 2, 3, 5, 9, 12}))
    elif stage == 'ps': rec('io', set(m.io(spv.SC_INPUT)))
    if stage in ('vs', 'ds', 'gs'): rec('gl_depth', S.gl_depth(m, 5))
    if stage == 'ps':
        rec('alpha_test', S.alpha_test(m, 6))
        fl = {l for l, (_, t) in m.io(spv.SC_OUTPUT).items() if not m.int_type(m.scalar_of(t))}
        fi = S.int_outputs(m); rec('outputs', (fl, fi, S.const_written_outputs(m)))
        for name, locs in (('retype_outputs', fl), ('retype_outputs mixed', fi & fl)):
            u = S.Module(m.data()); log.append((name, S.retype_outputs(u, locs), u.data()))
        d = S.Module(m.data()); log.append(('dual_source', S.dual_source(d), d.data()))
    if stage == 'cs':
        x = S.Module(m.data()); log.append(('shuffle_lds', S.shuffle_lds(x, 32768), x.data()))
    rec('facts', (sorted(set(m.caps)), sorted(set(m.exts)), S.functions_named(m), S.subgroup_used(m), S.has_spec_id(m, 5)))
    rec('block_rows', [S.block_rows(m, r['id']) for r in rs])
    return log


def ins(op, *w): return [(1 + len(w)) << 16 | op, *w]


def module(words, bound):
    flat = [v for x in words for v in x]
    return struct.pack('<%dI' % (5 + len(flat)), spv.MAGIC, 0x10300, 0, bound, 0, *flat)


def with_helper(op_in_helper, name='helper'):
    """A vertex module with one helper function (named name) holding op_in_helper"""
    return module([ins(17, 1), ins(14, 0, 1), ins(15, 0, 20, *spv.lit_string('main')), ins(5, 30, *spv.lit_string(name)),
                   ins(19, 1), ins(33, 2, 1),
                   ins(54, 1, 30, 0, 2), ins(248, 31), op_in_helper, ins(253), ins(56),
                   ins(54, 1, 20, 0, 2), ins(248, 21), ins(57, 1, 22, 30), ins(253), ins(56)], 40)


@unittest.skipUnless(spvn.available, f'no libdmsh_spvn: {spvn.WHY}')
class NativeSameAsPython(unittest.TestCase):
    def test_fixtures_step_by_step(self):
        files = sorted(FIXTURES.glob('*.spv'))
        self.assertGreaterEqual(len(files), 10)
        for f in files:
            key, stage = f.name.split('.')[:2]
            with self.subTest(fixture=f.name):
                data = f.read_bytes()
                py, nat = steps(spv, data, stage), steps(spvn, data, stage)
                self.assertEqual([s for s, _, _ in py], [s for s, _, _ in nat])
                for (s, a, ab), (_, b, bb) in zip(py, nat):
                    self.assertEqual(a, b, f'{s}: result')
                    self.assertEqual(ab, bb, f'{s}: module bytes')

    def test_rewrites_fire(self):
        """The fixtures change modules in every common pass (so the comparison above is not of untouched modules)"""
        fired = set()
        for f in sorted(FIXTURES.glob('*.spv')):
            stage = f.name.split('.')[1]
            log = steps(spv, f.read_bytes(), stage); before = f.read_bytes()
            for s, v, after in log:
                if after != before or (v and s not in ('resources', 'io', 'outputs', 'facts', 'block_rows')): fired.add(s)
                before = after
        for s in ('strip_unused_caps', 'formatless_storage_caps', 'precise_minmax', 'promote_locals', 'set_binding', 'init_outputs', 'gl_depth', 'alpha_test',
                  'retype_outputs', 'retype_outputs mixed'):
            self.assertIn(s, fired)

    def test_synthetic(self):
        """The rewrites no fixture needs, on the other tests' modules: a descriptor array at a computed index (test_vk_android_nonuniform)"""
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import test_vk_android_nonuniform as nu
        data = nu.module().data()
        for stage in ('ps', 'vs', 'cs'):
            with self.subTest(stage=stage):
                py, nat = steps(spv, data, stage), steps(spvn, data, stage)
                self.assertEqual(py, nat)
                self.assertNotEqual(dict((s, b) for s, _, b in py)['nonuniform_arrays'], dict((s, b) for s, _, b in py)['buffer_textures_split'])

    def test_fallbacks(self):
        """What the library does not make: the GlobalToStorage raw helpers (an OpConvertUToPtr outside the entry point), the HMMA helper, a module it cannot read"""
        raw = spvn.Module(with_helper(ins(120, 3, 32, 33)))
        with self.assertRaises(spvn.Fallback): spvn.promote_locals(raw)
        hm = spvn.Module(with_helper(ins(249, 31), name=spv.HMMA_NAME))
        with self.assertRaises(spvn.Fallback): spvn.hmma_lds(hm)
        self.assertEqual(spvn.functions_named(hm), spv.functions_named(spv.Module(with_helper(ins(249, 31), name=spv.HMMA_NAME))))
        with self.assertRaises(spvn.Fallback): spvn.Module(b'\x03\x02\x23\x07' + b'\0' * 15)
        ok = with_helper(ins(249, 31))   # no raw helper: the same as the Python
        p, n = spv.Module(ok), spvn.Module(ok)
        spv.promote_locals(p); spvn.promote_locals(n)
        self.assertEqual(p.data(), n.data())

    def test_in_the_digest(self):
        """The library makes the modules too, so its sources move DMSH_VK_CHAIN as vk_android_spv.py does (peanuts-docs/development/android/SHADERS.md, Versions)"""
        src = (ROOT / 'packer/vk_android_build.py').read_text()
        for f in ('packer/vk_android_spvn.py', 'packer/vk_android_spv_native/spvn.c'): self.assertIn(f"'{f}'", src)
        self.assertIn("include 'packer/vk_android_spv_native/spvn.c'", (ROOT / 'app/build.gradle').read_text())

    def test_fused_and_batched_match_step_by_step(self):
        """Fused run_common_passes, batched set_bindings/image_flags/block_rows, and C clone() match step-by-step Python bytes on every fixture."""
        for f in sorted(FIXTURES.glob('*.spv')):
            _, stage = f.name.split('.')[:2]
            with self.subTest(fixture=f.name):
                data = f.read_bytes()
                # Reference Python sequence
                py = spv.Module(data)
                p_vcull = stage == 'gs' and spv.private_viewport_mask(py)
                if stage == 'vs': spv.split_input_arrays(py)
                p_drop = spv.strip_unused_caps(py)
                p_add = spv.formatless_storage_caps(py) + spv.extended_format_caps(py)
                spv.workgroup_plain_arrays(py)
                p_prec = spv.precise_minmax(py)
                spv.txq_extra_components(py)
                spv.promote_locals(py)
                spv.loop_pool_search(py)
                spv.buffer_textures_split(py)
                spv.nonuniform_arrays(py)
                p_rs = py.resources()
                for i, r in enumerate(sorted(p_rs, key=lambda e: e['binding'])):
                    py.set_binding(r['id'], 1, 100 + i)
                p_rows = [spv.block_rows(py, r['id']) for r in p_rs]
                # Fused native sequence
                nat = spvn.Module(data)
                n_vcull, n_prec, n_drop, n_add = spvn.run_common_passes(nat, stage)
                self.assertEqual((n_vcull, n_prec, n_drop, n_add), (p_vcull, p_prec, p_drop, p_add))
                n_rs = nat.resources()
                self.assertEqual(n_rs, p_rs)
                triples = [(r['id'], 1, 100 + i) for i, r in enumerate(sorted(n_rs, key=lambda e: e['binding']))]
                spvn.set_bindings_batch(nat, triples)
                self.assertEqual(nat.data(), py.data())
                self.assertEqual(spvn.all_block_rows(nat, [r['id'] for r in n_rs]), p_rows)
                img_vids = [r['id'] for r in n_rs if r['desc'] in (spv.VK_STORAGE_IMAGE, spv.VK_STORAGE_TEXEL)]
                if img_vids:
                    self.assertEqual(
                        spvn.image_flags_batch(nat, img_vids),
                        [(nat.image_atomic(v), nat.image_writes(v)) for v in img_vids],
                    )
                # Direct C clone() must produce identical bytes and remain independent
                cl = nat.clone()
                self.assertEqual(cl.data(), nat.data())
                if stage == 'ps':
                    p_dual = spv.Module(py.data())
                    self.assertEqual(spvn.dual_source(cl), spv.dual_source(p_dual))
                    self.assertEqual(cl.data(), p_dual.data())

    def test_native_new_passes_synthetic(self):
        """Native C ports of private_viewport_mask, split_input_arrays, dual_source, and per_primitive_inputs match Python byte-for-byte."""
        # 1. private_viewport_mask on a geometry shader with BuiltIn ViewportMaskNV (5253)
        gs_mod = module([
            ins(17, 2), ins(17, 5255), ins(10, *spv.lit_string('SPV_NV_viewport_array2')),
            ins(14, 0, 1), ins(15, 3, 20, *spv.lit_string('main'), 10),
            ins(71, 10, 11, 5253),
            ins(19, 1), ins(33, 2, 1), ins(21, 3, 32, 1), ins(21, 4, 32, 0),
            ins(43, 4, 5, 1), ins(28, 6, 3, 5), ins(32, 7, 3, 6), ins(32, 8, 3, 3),
            ins(59, 7, 10, 3), ins(43, 3, 11, 0), ins(43, 3, 12, 0xffffffff),
            ins(54, 1, 20, 0, 2), ins(248, 21),
            ins(65, 8, 22, 10, 11), ins(62, 22, 12), ins(61, 3, 23, 22),
            ins(218), ins(253), ins(56),
        ], 30)
        py, nat = spv.Module(gs_mod), spvn.Module(gs_mod)
        self.assertEqual(spvn.private_viewport_mask(nat), spv.private_viewport_mask(py))
        self.assertEqual(nat.data(), py.data())
        self.assertNotIn(5255, nat.caps)

        # 2. split_input_arrays on a vertex shader with vec4[4] Input at location 2 (plus a Position output decoration)
        vs_arr = module([
            ins(17, 1), ins(14, 0, 1), ins(15, 0, 20, *spv.lit_string('main'), 10, 12),
            ins(71, 10, 30, 2), ins(71, 12, 11, 0),
            ins(19, 1), ins(33, 2, 1), ins(22, 3, 32), ins(23, 4, 3, 4),
            ins(21, 5, 32, 0), ins(43, 5, 6, 4), ins(28, 7, 4, 6),
            ins(32, 8, 1, 7), ins(32, 9, 1, 4), ins(32, 13, 3, 4),
            ins(59, 8, 10, 1), ins(59, 13, 12, 3),
            ins(43, 5, 11, 1),
            ins(54, 1, 20, 0, 2), ins(248, 21),
            ins(65, 9, 22, 10, 11), ins(61, 4, 23, 22), ins(62, 12, 23), ins(253), ins(56),
        ], 30)
        py, nat = spv.Module(vs_arr), spvn.Module(vs_arr)
        self.assertEqual(spvn.split_input_arrays(nat), spv.split_input_arrays(py))
        self.assertEqual(nat.data(), py.data())

        # 3. dual_source (float vec4 whole-store rewrite)
        fs_dual = module([
            ins(17, 1), ins(14, 0, 1), ins(15, 4, 20, *spv.lit_string('main'), 10, 11),
            ins(71, 10, 30, 0), ins(71, 11, 30, 1),
            ins(19, 1), ins(33, 2, 1), ins(22, 3, 32), ins(23, 4, 3, 4),
            ins(32, 5, 3, 4), ins(32, 6, 3, 3), ins(21, 7, 32, 1), ins(43, 7, 8, 0), ins(43, 3, 9, 0x3f800000),
            ins(59, 5, 10, 3), ins(59, 5, 11, 3),
            ins(54, 1, 20, 0, 2), ins(248, 21),
            ins(65, 6, 22, 11, 8), ins(62, 22, 9), ins(253), ins(56),
        ], 30)
        py, nat = spv.Module(fs_dual), spvn.Module(fs_dual)
        self.assertEqual(spvn.dual_source(nat), spv.dual_source(py))
        self.assertEqual(nat.data(), py.data())

        # 4. per_primitive_inputs + buffer_block_to_storage (SPIR-V 1.3 -> 1.4 upgrade)
        fs_prim = module([
            ins(17, 1), ins(14, 0, 1), ins(15, 4, 30, *spv.lit_string('main'), 15, 16),
            ins(71, 15, 30, 0), ins(71, 16, 30, 1),
            ins(71, 8, 3), ins(71, 12, 34, 0), ins(71, 12, 33, 0),
            ins(19, 1), ins(33, 2, 1), ins(22, 3, 32), ins(23, 4, 3, 4), ins(21, 5, 32, 1), ins(43, 5, 6, 0),
            ins(29, 7, 3), ins(30, 8, 7), ins(32, 9, 2, 8), ins(32, 10, 2, 3),
            ins(59, 9, 12, 2), ins(32, 13, 1, 4), ins(59, 13, 15, 1), ins(59, 13, 16, 1),
            ins(54, 1, 30, 0, 2), ins(248, 31),
            ins(65, 10, 32, 12, 6, 6), ins(61, 3, 33, 32), ins(253), ins(56),
        ], 40)
        py, nat = spv.Module(fs_prim), spvn.Module(fs_prim)
        self.assertEqual(spvn.per_primitive_inputs(nat, {0, 5}), spv.per_primitive_inputs(py, {0, 5}))
        self.assertEqual(nat.data(), py.data())


class Switch(unittest.TestCase):
    def test_off(self):
        env = dict(os.environ, DMSH_VK_SPVN='0')
        r = subprocess.run([sys.executable, '-c', 'import vk_android_spvn as s; print(s.available, s.WHY)'], cwd=ROOT / 'packer', env=env,
                           capture_output=True, text=True, check=True)
        self.assertEqual(r.stdout.strip(), 'False DMSH_VK_SPVN=0')

    def test_other_sources_refused(self):
        """A library whose embedded SHA-256 is not spvn.c's is not used (the Python runs)"""
        if not spvn.available: self.skipTest(spvn.WHY)
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            ext = '.dll' if sys.platform == 'win32' else '.so'
            lib = os.path.join(d, 'libother' + ext)
            cc = spvn.find_cc()
            flags = ['-shared', '-O2', '-std=c11', '-DSPVN_SOURCE="0000"'] if sys.platform == 'win32' else ['-shared', '-fPIC', '-O2', '-DSPVN_SOURCE="0000"']
            subprocess.run([cc, *flags, '-o', lib, spvn.SOURCE], check=True, capture_output=True)
            env = dict(os.environ, DMSH_VK_SPVN=lib)
            r = subprocess.run([sys.executable, '-c', 'import vk_android_spvn as s; print(s.available)'], cwd=ROOT / 'packer', env=env,
                               capture_output=True, text=True, check=True)
            self.assertEqual(r.stdout.strip(), 'False')


if __name__ == '__main__':
    unittest.main()
