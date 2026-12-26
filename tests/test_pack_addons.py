"""A pack made without an add-on that the game's .nup now holds is not up to date (#2157): the .nup was replaced outside the app, so no import marked the pack, and
Build answered "Already built" while each start's log said "the pack has no aoc row for add-on 1 (Build again after adding DLC)".
Pack.addonsWithoutRow on the JVM (javac/java only, the pattern of test_reimport.py) with .nup files that packer/nup_pack.py makes here, against the aoc rows that
scripts/pack_android.py writes for the same files: after a build none is left, so Build cannot ask for another one at every tap. The source checks say that both
of Prepare's "nothing to do" answers ask it. No game files needed."""
import hashlib
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / 'packer'), str(REPO / 'scripts')]
import nup   # noqa: E402
import pack_android   # noqa: E402
import pack_dump   # noqa: E402

JAVA = REPO / 'app/src/main/java/dev/peanuts'
SRC = [JAVA / f'app/{n}.java' for n in ('Nup', 'Nsp', 'Zstd', 'Pack', 'DumpLayout', 'BuildCheck', 'RomfsCheck', 'Profile', 'ShaderLibs', 'PickedPath', 'CopyPlan')]
TID = 0x040074A01BF12000
CONFIG = '''package dev.peanuts.app;
public final class BuildConfig {
    public static final String NX_PROFILES = "040074A01BF12000\\tGame\\t22852\\tabcdef012345\\t458752 main=aa";
    public static final String NX_DMSH_VK_CHAIN = "6607c8d19abc";
    public static final String NX_DMSH_VK_ABI = "01b52a48538b";
    public static final String NX_DMSH_VK_ABI_COMPAT = "";
}
'''
RUNNER = '''package dev.peanuts.app;
import java.io.File;
public final class PackAddonsTest {
    /** <pack folder> <game>, any number of them: a line for each, the add-ons of the game file that the pack has no row for */
    public static void main(String[] a) throws Exception {
        for (int i = 0; i < a.length; i += 2) System.out.println(Pack.read(new File(a[i])).addonsWithoutRow(new File(a[i + 1])));
    }
}
'''


def npdm(tid):
    d = bytearray(0x100)
    d[:4] = b'META'
    struct.pack_into('<II', d, 0x70, 0x80, 0x20)
    d[0x80:0x84] = b'ACI0'
    struct.pack_into('<Q', d, 0x90, tid)
    return bytes(d)


def write(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class AddonsWithoutRow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = Path(tempfile.mkdtemp(prefix='packaddons_'))
        cls.addClassCleanup(shutil.rmtree, cls.t, ignore_errors=True)
        (cls.t / 'BuildConfig.java').write_text(CONFIG, encoding='utf-8')
        (cls.t / 'PackAddonsTest.java').write_text(RUNNER, encoding='utf-8')
        r = subprocess.run(['javac', '-encoding', 'UTF-8', '-d', str(cls.t / 'classes'), *map(str, SRC), str(cls.t / 'BuildConfig.java'), str(cls.t / 'PackAddonsTest.java')],
                           capture_output=True, text=True)
        if r.returncode: raise AssertionError(r.stdout + r.stderr)
        cls.folder = cls.t / 'Game'
        for v, d in ((0, 'base'), (1, 'updates/458752')):
            write(cls.folder / d / 'exefs/main', b'NSO0' + bytes(60) + bytes([v + 1]) * 32)
            write(cls.folder / d / 'exefs/main.npdm', npdm(TID))
            write(cls.folder / d / 'romfs/a.bin', b'romfs %d' % v)
        cls.none = cls.make('none.nup')
        for i in (1, 2): write(cls.folder / f'dlc/{TID + 0x1000 + i:016x}/0/romfs/dlc.bin', b'dlc %d' % i)
        cls.both = cls.make('both.nup')

    @classmethod
    def make(cls, name):
        out = cls.t / name
        subprocess.run([sys.executable, '-I', str(REPO / 'packer/nup_pack.py'), str(cls.folder), str(out), '--raw'], check=True, capture_output=True, text=True)
        return out

    def changed(self, name, field, value):
        """both.nup with one field of its last add-on's package record changed (nup.PKG), and the TOC's SHA-256 made to match"""
        d = bytearray(self.both.read_bytes())
        sb = list(nup.SB.unpack_from(d, 0))
        toc, size = sb[3], sb[4]
        at = toc + nup.TOC.size + nup.PKG.size * nup.open_nup(self.both).packages[-1].index
        rec = list(nup.PKG.unpack_from(d, at))
        rec[field] = value(rec[field])
        nup.PKG.pack_into(d, at, *rec)
        sb[5] = hashlib.sha256(d[toc:toc + size]).digest()
        nup.SB.pack_into(d, 0, *sb)
        out = self.t / name
        out.write_bytes(d)
        return out

    def pack(self, name, aoc=(), tid=TID):
        p = self.t / 'packs' / name
        write(p / 'main.patched.bin', b'\0')
        rows = [('format', '1'), ('target', 'android'), ('title_id', f'{tid:016X}'), ('name', 'Game'), ('version', '458752'), ('romfs', 'updates/458752/romfs'), ('modules', 'main'), *(('aoc', r) for r in aoc)]
        write(p / 'pack.tsv', ''.join(f'{k}\t{v}\n' for k, v in rows).encode())
        return p

    def built(self, name, game, tid=TID):
        """a pack with the aoc rows a build of that file writes (pack_android.py's pack.tsv)"""
        app, _, dlc = pack_dump.scan(game)
        return self.pack(name, [f'{i}\t{p.relative_to(game.parent).as_posix()}' for i, p in pack_android.indexed_aoc(dlc, app)], tid)

    def missing(self, *pairs):
        r = subprocess.run(['java', '-cp', str(self.t / 'classes'), 'dev.peanuts.app.PackAddonsTest', *(str(x) for p in pairs for x in p)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout.split('\n')[:-1]

    def test_an_add_on_the_pack_was_made_without(self):
        self.assertEqual(self.missing((self.pack('bare'), self.both), (self.pack('one', ['1\tboth.nup:addon/040074a01bf13001/romfs']), self.both),
                                      (self.pack('folder', ['2\tdlc/040074A01BF13002/0/romfs']), self.both), (self.pack('program', tid=TID + 1), self.both)),
                         ['[1, 2]', '[2]', '[1]', '[1, 2]'], 'the add-ons with no aoc row, whatever the rows that are there name, and for the pack of another program too')

    def test_a_build_of_the_file_settles_it(self):
        other = self.changed('platform.nup', 0, lambda tid: tid & 0x00FF_FFFF_FFFF_FFFF | 0x0100_0000_0000_0000)   # a Switch 2 Edition's add-on keeps the application's 01...
        packs = [(self.built('b-both', self.both), self.both), (self.built('b-platform', other), other), (self.built('b-program', self.both, TID + 1), self.both), (self.built('b-none', self.none), self.none)]
        self.assertEqual([(p / 'pack.tsv').read_text().count('\naoc\t') for p, _ in packs], [2, 2, 2, 0])
        self.assertEqual(self.missing(*packs, (self.pack('bare-platform'), other)), ['[]'] * 4 + ['[1, 2]'], 'the rows of a finished build leave nothing to ask for')

    def test_nothing_to_ask_for(self):
        bare = self.pack('bare2')
        gone = self.t / 'gone.nup'
        self.assertEqual(self.missing((bare, self.none), (bare, self.folder), (bare, gone)), ['[]'] * 3, 'no add-on, a folder game, a file that is not there')
        # files the packer refuses as a whole: a build of them stops, so it must not be asked for
        for name, field, value in (('no-romfs.nup', 3, lambda d: nup.NONE), ('foreign.nup', 0, lambda tid: tid + 0x10_0000)):
            bad = self.changed(name, field, value)
            with self.assertRaises(pack_dump.Error): pack_dump.scan(bad)
            self.assertEqual(self.missing((bare, bad)), ['[]'], name)


class Wiring(unittest.TestCase):
    def test_both_nothing_to_do_answers_ask(self):
        src = (JAVA / 'build/Prepare.java').read_text(encoding='utf-8')
        run = src[src.index('private File run0('):src.index('File runModded(')]
        self.assertIn('&& current(Upstream.jobPack(existing), dumpR, id)', run[:run.index('"Already built");')])
        current = src[src.index('private boolean current(File packDir'):]
        self.assertIn('&& Upstream.packAddons(pack, dump) == null', current[:current.index('catch (')], 'and "Build all that need it" (upToDate) with it')
        ask, sh, nothing = run.index('if (shaders == null) shaders = Upstream.packAddons(pack, dumpR);'), run.index('sh = shaders != null || stale'), run.index('nothing to do");')
        self.assertLess(ask, sh, 'the shaders and the pack are made again')
        self.assertLess(sh, nothing)
        up = (JAVA / 'build/Upstream.java').read_text(encoding='utf-8')
        self.assertIn('call(k("Pack"), pack, "addonsWithoutRow", new Class<?>[] {File.class}, game)', up)
        self.assertIn('    List<Integer> addonsWithoutRow(File game) {', (JAVA / 'app/Pack.java').read_text(encoding='utf-8'), 'the name Upstream reaches by reflection')


if __name__ == '__main__':
    unittest.main()
