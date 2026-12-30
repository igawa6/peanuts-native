#!/usr/bin/env python3
"""The shader split reads Falcom's packages (GitHub issue #4092: The Legend of Heroes: Trails into Reverie, "The app found no shaders in the game files"): the .pkg
files, and the .pka archive that keeps each file of its packages once, with entries stored, as an LZ4 block or as a zstd frame. The effects in them are Phyre RYHP files that
wrap whole GLSLC outputs. The map's source labels are fixed here too: a kit's shader_map.tsv has them, and the app refuses a build whose shaders do not match it.
Synthetic archives, no game data."""
import atexit
import contextlib
import hashlib
import io
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import lz4.block

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'packer'))
GAME = '0100F00DF00D0000'   # a profile only this test has
BUILD = bytes(range(0x10, 0x20))
PROFILES = Path(tempfile.mkdtemp(prefix='split-falcom-'))
atexit.register(shutil.rmtree, PROFILES, ignore_errors=True)
PROFILE = PROFILES / GAME
PROFILE.mkdir()
(PROFILE / 'game.tsv').write_text(f'title_id\t{GAME}\nbuild\tv0\t1.0.0\tmain={BUILD.hex()}\nshader_groups\t/data/=data\nshader_note\tTest shaders\n')
with mock.patch.dict(os.environ, {'DM_GAMES_DIR': str(PROFILES), 'DM_GAME': GAME}):   # shader_split loads a profile at import
    import shader_split as ss
import romfs   # noqa: E402  after the path above

ZSTD = ss.zstd_mod()
PKA = bytes.fromhex('0dcff77f')
STORED, LZ4, ZSTD_FRAME, OUTSIDE = 0, 1, 0x10, 9   # an entry's flags; OUTSIDE: its data is in another file
TABLES = ('shader_map.tsv', 'shader_facts.tsv', 'shader_pairs.tsv', 'pso_pairs.tsv')
BROKEN = b'\xffnot a frame or a block'


def stage(sph, n):
    """(control section, code area) of one stage, with n in an instruction word: each n is another shader"""
    code = ss.GFX_MAGIC + bytes(0x2c) + struct.pack('<I', sph) + bytes(0x4c) + bytes.fromhex('0f00000000000000') * 7 + struct.pack('<Q', n)
    ctl = bytearray(0x880); ctl[:4] = ss.CTL_MAGIC
    struct.pack_into('<I', ctl, 0x20, len(ctl)); struct.pack_into('<I', ctl, 0x704, len(code))
    return bytes(ctl), code


def vs(n): return stage(0x0461, n)
def ps(n): return stage(0x1462, n)


def glslc(shader):
    """A GLSLC output of one stage: +0x44 its length, +0x4c one section, the section's header at +0x90, its control section and code area at +0x120"""
    ctl, code = shader
    d = bytearray(0x120); d[:4] = bytes.fromhex('91688619')
    struct.pack_into('<I', d, 0x44, 0x120 + len(ctl) + len(code)); struct.pack_into('<I', d, 0x4c, 1)
    struct.pack_into('<III', d, 0x90, len(ctl) + len(code), 0x120, 0); struct.pack_into('<4I', d, 0xc0, 0, len(ctl), len(code), len(ctl))
    return bytes(d) + ctl + code


def effect(*shaders):
    """A Phyre effect that wraps whole GLSLC outputs, the first at +0x40"""
    return b'RYHP' + bytes(0x3c) + b''.join(glslc(s) for s in shaders)


def bnsh(shader):
    """A BNSH file of one vertex shader"""
    ctl, code = shader
    d = bytearray(0x300); d[:8] = b'BNSH\0\0\0\0'; d[0x60:0x64] = b'grsc'
    struct.pack_into('<I', d, 0x1c, len(d) + len(ctl) + len(code))
    struct.pack_into('<IQ', d, 0x7c, 1, 0x100); struct.pack_into('<Q', d, 0x110, 0x140); struct.pack_into('<Q', d, 0x148, 0x200)
    struct.pack_into('<QQII', d, 0x208, len(d), len(d) + len(ctl), len(code), len(ctl))
    return bytes(d) + ctl + code


def pack(data, flags):
    return lz4.block.compress(data, store_size=False) if flags == LZ4 else ZSTD.compress(data) if flags == ZSTD_FRAME else b'' if flags == OUTSIDE else data


def pkg(*entries, gap=0):
    """A .pkg of (name, data, flags[, the stored bytes instead of the packed data])"""
    table, data = b'', bytes(gap)
    start = 8 + 0x50 * len(entries)
    for name, raw, flags, *stored in entries:
        raw_stored = stored[0] if stored else pack(raw, flags)
        table += name.encode().ljust(0x40, b'\0') + struct.pack('<4I', len(raw), len(raw_stored), start + len(data), flags)
        data += raw_stored
    return struct.pack('<II', 0, len(entries)) + table + data


def pka(packages, files):
    """A .pka of packages {name: [(entry name, file key)]} over files {key: (data, flags[, stored bytes])}, in the files' order"""
    sha = lambda key: hashlib.sha256(key.encode()).digest()
    d = PKA + struct.pack('<I', len(packages))
    for name, entries in packages.items():
        d += name.encode().ljust(0x20, b'\0') + struct.pack('<I', len(entries)) + b''.join(n.encode().ljust(0x40, b'\0') + sha(k) for n, k in entries)
    d += struct.pack('<I', len(files))
    table, data, start = b'', b'', len(d) + 0x34 * len(files)
    for key, (raw, flags, *stored) in files.items():
        raw_stored = stored[0] if stored else pack(raw, flags)
        table += sha(key) + struct.pack('<Q3I', start + len(data), len(raw_stored), len(raw), flags)
        data += raw_stored
    return d + table + data


class Direct(io.RawIOBase):
    """A file as a direct NSP or XCI build gives it (nsp_romfs._NspFile): reads and seeks only; its fileno(), where that class would copy the whole file, is an error"""
    copies_on_fileno = True
    reads: list = []   # (offset, length) of every read, all files together
    def __init__(self, path): self.b = io.BytesIO(Path(path).read_bytes())
    def readable(self): return True
    def seekable(self): return True
    def seek(self, *a): return self.b.seek(*a)
    def tell(self): return self.b.tell()
    def readinto(self, m):
        at = self.b.tell(); n = self.b.readinto(m); Direct.reads.append((at, n))
        return n
    def fileno(self): raise AssertionError('a copy of the whole file')


class Files(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix='split-falcom-')); self.addCleanup(shutil.rmtree, self.dir)

    def file(self, rel, data):
        p = self.dir / 'romfs' / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data)
        return str(p), rel

    def scan(self, *files, want=None):
        """The split's own way over files: its jobs, then each job's scan → ({source label: key}, the reasons of what could not be read, what was printed)"""
        got, bad = {}, []
        with contextlib.redirect_stdout(io.StringIO()) as log:
            big, rest = ss.scan_jobs(list(files), want)
            self.jobs, self.rest = big, rest
            for job in big + rest:
                _, keys, _, extra = ss.scan_file(job)
                for key, v in keys.items(): got.setdefault(v[0], key)
                if isinstance(extra, tuple): bad.append(extra[1])
        return got, bad, log.getvalue()


class Pkg(Files):
    def test_every_kind_of_entry(self):
        got, bad, log = self.scan(self.file('data/a.pkg', pkg(
            ('asset_NX.xml', b'<xml/>', ZSTD_FRAME, BROKEN), ('tex.dds.phyre', b'x' * 64, ZSTD_FRAME, BROKEN), ('mesh.DAE.phyre', b'x' * 64, LZ4, BROKEN),   # not read: no shader in them
            ('outside.bin', b'x' * 64, OUTSIDE),
            ('stored.bnsh', bnsh(vs(1)), STORED), ('lz4.bnsh', bnsh(vs(2)), LZ4), ('zstd.bnsh', bnsh(vs(3)), ZSTD_FRAME),
            ('ed8_chr.fx#1.phyre', effect(vs(4), ps(5)), ZSTD_FRAME), ('ed8.fx.phyre', effect(ps(6)), LZ4), ('bare.glslc', glslc(ps(7)), STORED))))
        second = 0x40 + len(glslc(vs(4)))
        self.assertEqual((bad, log), ([], ''))
        self.assertEqual(got, {
            '/data/a.pkg/stored.bnsh#BNSH@0x0#var0': ss.skey(*vs(1)), '/data/a.pkg/lz4.bnsh#BNSH@0x0#var0': ss.skey(*vs(2)), '/data/a.pkg/zstd.bnsh#BNSH@0x0#var0': ss.skey(*vs(3)),
            '/data/a.pkg/ed8_chr.fx#1.phyre#GLSLC@0x40': ss.skey(*vs(4)), f'/data/a.pkg/ed8_chr.fx#1.phyre#GLSLC@{second:#x}': ss.skey(*ps(5)),
            '/data/a.pkg/ed8.fx.phyre#GLSLC@0x40': ss.skey(*ps(6)), '/data/a.pkg/bare.glslc#GLSLC@0x0': ss.skey(*ps(7))})

    def test_an_entry_past_the_end(self):
        data = pkg(('a.fx.phyre', effect(vs(1)), ZSTD_FRAME), ('b.bnsh', bnsh(vs(2)), STORED))
        for what, cut in (('the last entry', data[:-1]), ('the table', data[:0x60])):
            with self.subTest(what):
                got, bad, log = self.scan(self.file('data/cut.pkg', cut))
                self.assertEqual(got, {})
                self.assertEqual(len(bad), 1)   # counted: the build says the file could not be read
                self.assertRegex(bad[0], r'^/data/cut\.pkg: its index cannot be read: (entry 1 \(b\.bnsh, .*\) lies outside its data|its table of 2 entries runs past the end)')
                self.assertTrue(log.startswith('[RED] /data/cut.pkg: '), log)

    def test_a_file_that_only_starts_like_one(self):
        """A file of another kind goes on to the scan of whole files, as before"""
        data = pkg(('a', bnsh(vs(1)), STORED), gap=0x10)   # the first entry not right after the table
        got, bad, log = self.scan(self.file('data/a.bin', data), self.file('data/cut.bin', pkg(('a', bnsh(vs(2)), STORED), ('b', b'x' * 9, STORED))[:-1]))
        self.assertEqual((bad, log), ([], ''))
        self.assertEqual(got, {f'/data/a.bin#BNSH@{8 + 0x50 + 0x10:#x}#var0': ss.skey(*vs(1)), f'/data/cut.bin#BNSH@{8 + 2 * 0x50:#x}#var0': ss.skey(*vs(2))})

    def test_damaged_entries_are_named(self):
        bomb = bytearray(pkg(('a', b'x', LZ4, b'\0'))); struct.pack_into('<I', bomb, 8 + 0x40, 0x20000000)
        huge = bytearray(pkg(('a', b'x', ZSTD_FRAME))); struct.pack_into('<I', huge, 8 + 0x40, 0xffffffff)
        frame = ZSTD.compress(b'12345678')
        for what, data, why in (
                ('an LZ4 block', pkg(('a', bytes(64), LZ4, BROKEN)), 'invalid LZ4 block'),
                ('an LZ4 block that cannot hold its length', bytes(bomb), 'more than an LZ4 block can'),
                ('a length no entry has', bytes(huge), 'more than the split decodes'),
                ('a zstd frame', pkg(('a', bytes(64), ZSTD_FRAME, BROKEN)), 'invalid zstd frame'),
                ('a zstd frame cut short', pkg(('a', b'12345678', ZSTD_FRAME, frame[:-2])), 'invalid zstd frame'),
                ('a zstd frame that holds more', pkg(('a', b'1234', ZSTD_FRAME, frame)), 'the index says 0x4 bytes, it holds more'),
                ('a zstd frame that holds less', pkg(('a', bytes(9), ZSTD_FRAME, frame)), 'the index says 0x9 bytes, it holds 0x8'),
                ('stored bytes', pkg(('a', bytes(9), STORED, b'1234')), 'the index says 0x9 bytes, it holds 0x4')):
            with self.subTest(what), mock.patch.object(lz4.block, 'decompress', wraps=lz4.block.decompress) as decoded:
                got, bad, _ = self.scan(self.file('data/bad.pkg', data))
                self.assertEqual((got, len(bad)), ({}, 1))
                self.assertTrue(bad[0].startswith('/data/bad.pkg/a: '), bad[0]); self.assertIn(why, bad[0])
                if data in (bytes(bomb), bytes(huge)): decoded.assert_not_called()   # refused by its length, before any memory is taken for it

    def test_storage_flags_it_does_not_know(self):
        got, bad, log = self.scan(self.file('data/mix.pkg', pkg(('a.bnsh', bnsh(vs(1)), LZ4), ('b', b'1234', 4), ('c', b'1234', 4))))
        self.assertEqual((list(got), bad), (['/data/mix.pkg/a.bnsh#BNSH@0x0#var0'], []))
        self.assertEqual(log, '[RED] /data/mix.pkg: 2 entries not read: storage flags 0x4 (2)\n')


REL = 'data/asset/nx/assets.pka'
PACKAGES = {'C_CHR000.pkg': [('tex.dds.phyre', 'tex'), ('ed8_chr.fx#1.phyre', 'fx1')],
            'C_CHR001.pkg': [('ed8_chr.fx#1.phyre', 'fx1'), ('ed8_map.fx#1.phyre', 'fx2'), ('b.bnsh', 'bnsh')],
            'M_T0000.pkg': [('ed8_map.fx#1.phyre', 'fx2'), ('notes.bin', 'big')]}
FILES = {'bnsh': (bnsh(vs(1)), LZ4), 'tex': (b'x' * 64, ZSTD_FRAME, BROKEN), 'fx2': (effect(vs(2), ps(3)), ZSTD_FRAME),
         'big': (bytes(0x40000), STORED), 'fx1': (effect(ps(3), ps(4)), STORED)}
AT = f'{0x40 + len(glslc(vs(2))):#x}'
SOURCES = {f'/{REL}/C_CHR001.pkg/b.bnsh#BNSH@0x0#var0': vs(1), f'/{REL}/C_CHR001.pkg/ed8_map.fx#1.phyre#GLSLC@0x40': vs(2),
           f'/{REL}/C_CHR001.pkg/ed8_map.fx#1.phyre#GLSLC@{AT}': ps(3), f'/{REL}/C_CHR000.pkg/ed8_chr.fx#1.phyre#GLSLC@{AT}': ps(4)}


class Pka(Files):
    def test_each_file_once_under_its_first_package(self):
        got, bad, log = self.scan(self.file(REL, pka(PACKAGES, FILES)))
        self.assertEqual((bad, log, self.rest), ([], '', []))
        self.assertGreater(len(self.jobs), 1)   # ranges of the archive, for the pool's workers
        first = {}   # the split keeps the first source of a key, in the jobs' order
        for label, key in got.items(): first.setdefault(key, label)
        self.assertEqual(first, {ss.skey(*s): label for label, s in SOURCES.items()})
        self.assertEqual(set(got) - set(SOURCES), {f'/{REL}/C_CHR000.pkg/ed8_chr.fx#1.phyre#GLSLC@0x40'})   # ps(3) again

    def test_a_pka_under_another_name(self):
        got, bad, _ = self.scan(self.file('data/assets.bin', pka(PACKAGES, FILES)))
        self.assertEqual((set(got.values()), bad), ({ss.skey(*s) for s in SOURCES.values()}, []))

    def test_a_damaged_index_is_named(self):
        good = pka({'A.pkg': [('a.fx.phyre', 'fx')]}, {'fx': (effect(vs(1)), ZSTD_FRAME)})
        entry = 8 + 0x24 + 0x60 + 4 + 0x20   # the only file's offset
        for what, data, why in (
                ('cut in its header', good[:6], 'the package count'),
                ('more packages than fit', PKA + struct.pack('<I', 1 << 28) + good[8:], 'more than fit in the archive'),
                ('more entries than fit', good[:8 + 0x20] + struct.pack('<I', 1 << 28) + good[8 + 0x24:], 'package A.pkg: 268435456 records are more than fit'),
                ('more files than fit', good[:entry - 0x24] + struct.pack('<I', 1 << 28) + good[entry - 0x20:], 'the file table: 268435456 records are more than fit'),
                ('a file past the end', good[:-1], 'file 0 .* lies outside the data'),
                ('a file inside the index', good[:entry] + struct.pack('<Q', 8) + good[entry + 8:], 'file 0 .* lies outside the data')):
            with self.subTest(what):
                got, bad, log = self.scan(self.file(REL, data))
                self.assertEqual((got, len(bad), self.rest), ({}, 1, []))
                self.assertRegex(bad[0], rf'^/{REL}: its index cannot be read: .*{why}')
                self.assertTrue(log.startswith(f'[RED] /{REL}: '), log)

    def test_it_is_read_by_the_entry(self):
        """Neither the split's plan nor a job copies the archive or reads all of it (Reverie's is 8.09 GB, and a direct NSP or XCI build has it only inside the encrypted file)"""
        data = pka(PACKAGES, {**FILES, 'tex': (b'x', STORED, bytes(0x200000))})
        p, r = self.file(REL, data)
        Direct.reads = []
        with mock.patch.object(ss, 'open', lambda path, mode='r', *a, **k: io.BufferedReader(Direct(path)) if 'b' in mode else romfs.open(path, mode, *a, **k)):
            got, bad, _ = self.scan((p, r))
        self.assertEqual((set(got.values()), bad), ({ss.skey(*s) for s in SOURCES.values()}, []))
        self.assertLess(max(n for _, n in Direct.reads), 0x50000)   # its largest entry that is read is 0x40000 bytes
        self.assertLess(sum(n for _, n in Direct.reads), 0x200000)

    def test_a_targeted_scan_reads_the_entries_the_map_names(self):
        p, r = self.file(REL, pka(PACKAGES, FILES))
        sources = {label[1:] for label in SOURCES if '#BNSH@' not in label}
        with mock.patch.object(ss, 'map_sources', lambda: sources): got, bad, log = self.scan((p, r), want={r})
        self.assertEqual((bad, log), ([], ''))
        self.assertEqual(set(got.values()), {ss.skey(*s) for s in (vs(2), ps(3), ps(4))})   # not vs(1), whose entry the map does not name
        with mock.patch.object(ss, 'map_sources', lambda: sources | {f'{r}/C_CHR009.pkg/gone.fx#1.phyre#GLSLC@0x40'}): got, bad, log = self.scan((p, r), want={r})
        self.assertEqual(set(got.values()), {ss.skey(*s) for s in SOURCES.values()})
        self.assertEqual((bad, log), ([], f'split: /{r} has not every entry the shader map names: all 4 are read\n'))


class OtherGames(Files):
    def test_no_other_file_is_opened(self):
        """A game without such archives: the plan opens nothing for them, and a file job is judged by the 16 bytes the scan has read already"""
        reader = next(x for x in ss.shader_readers.READERS if x.name == 'falcom')
        with mock.patch.object(ss, 'open', side_effect=AssertionError('opened')):
            self.assertEqual(reader.module.jobs(ss._SS, [('/sample/a.pkg', 'a.pkg'), ('/sample/b.pak', 'b.pak')], targeted=True), ([], set()))
            for head in (bytes(16), b'BNSH' + bytes(12), bytes(4) + b'\1\0\0\0' + bytes(8), bytes(8) + b'name\0\0\0\0', b'\1\0\0\0\1\0\0\0name\0\0\0\0', b''):
                self.assertFalse(reader.takes(ss._SS, '/sample/a.pkg', 'a.pkg', head, ('/sample/a.pkg', 'a.pkg')), head)


class WholeSplit(Files):
    def split(self, name, targeted):
        out = self.dir / name
        env = dict(os.environ, DM_GAME=GAME, DM_GAMES_DIR=str(self.dir / 'profiles'), J='2', DM_SPLIT_SELECTED='0', **({'DM_SPLIT_TARGETED': '1'} if targeted else {}))
        for k in ('DM_SPLIT_RESUME', 'DM_SPLIT_FILES', 'PN_REUSE_DIR', *(() if targeted else ('DM_SPLIT_TARGETED',))): env.pop(k, None)
        r = subprocess.run([sys.executable, REPO / 'packer/shader_split.py', self.dir / 'romfs', self.dir / 'main', out / 'pkg', *[out / t for t in TABLES]], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return out, r.stdout

    def test_full_then_targeted(self):
        self.file(REL, pka(PACKAGES, FILES)); self.file('data/asset/nx/loose.pkg', pkg(('ed8_chr.fx#2.phyre', effect(ps(5)), ZSTD_FRAME))); self.file('data/notes.txt', b'no shaders')
        (self.dir / 'main').write_bytes(b'NSO0' + bytes(0x3c) + BUILD + bytes(0x100 - 0x50))
        prof = self.dir / 'profiles' / GAME; prof.parent.mkdir(); shutil.copytree(PROFILE, prof)
        full, said = self.split('full', False)
        self.assertNotIn('[RED]', said)
        rows = [ln.split('\t') for ln in (full / 'shader_map.tsv').read_text().splitlines() if not ln.startswith('#')]
        self.assertEqual({c[4]: c[3] for c in rows if c[0].endswith('.bin')},
                         {k: ss.skey(*s) for k, s in {**SOURCES, '/data/asset/nx/loose.pkg/ed8_chr.fx#2.phyre#GLSLC@0x40': ps(5)}.items()})
        for t in TABLES: shutil.copyfile(full / t, prof / t)   # a kit's tables, made from the same labels
        targeted, said = self.split('targeted', True)
        self.assertIn('targeted split: 2 of 3 RomFS files hold the shaders', said)
        self.assertIn("targeted split: its tables are the profile's, byte for byte", said)
        for t in TABLES: self.assertEqual((full / t).read_bytes(), (targeted / t).read_bytes(), t)


if __name__ == '__main__':
    unittest.main()
