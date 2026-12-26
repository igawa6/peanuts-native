"""A build finished with Try anyway is not asked for again for the shaders its game files do not have (GitHub issue #2675). Prepare's own methods (the pack's note
of a finished job and the check that asks for the shaders again) are taken from Prepare.java and run on a plain JVM with the real PackNote and RuntimeShaderMap;
the job, the pack, the kit's tables and the app's version are small stand-ins (javac/java only, the pattern of test_reimport.py)."""
import shutil
import struct
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
BUILD = REPO / 'app/src/main/java/dev/peanuts/build'
TITLE = '0100000000000001'
MAIN, OTHER = 'main=' + 'a' * 32, 'main=' + 'b' * 32

STUBS = {
    'dev/peanuts/app/BuildConfig.java': '''package dev.peanuts.app;
public final class BuildConfig { public static String VERSION_NAME = "0.2.3", NX_COMMIT = "abc", NX_DMSH_VK_CHAIN = "1"; }
''',
    'org/json/JSONArray.java': '''package org.json;
public final class JSONArray {
    private final long[] v;
    public JSONArray(long... v) { this.v = v; }
    public long optLong(int i) { return i < v.length ? v[i] : 0; }
}
''',
    'org/json/JSONObject.java': '''package org.json;
public final class JSONObject {
    private final java.util.Map<String, JSONArray> rows = new java.util.HashMap<>();
    public JSONObject put(String k, long n, long of) { rows.put(k, new JSONArray(n, of)); return this; }
    public JSONArray optJSONArray(String k) { return rows.get(k); }
    public boolean optBoolean(String k) { return k.equals("try_anyway"); }
}
''',
    'dev/peanuts/build/Kits.java': '''package dev.peanuts.build;
final class Kits {
    static java.io.File tools;
    static java.io.InputStream tables(Object c, String titleId) throws java.io.IOException { return new java.io.FileInputStream(tools); }
}
''',
    'dev/peanuts/build/Upstream.java': '''package dev.peanuts.build;
final class Upstream {
    static String version = "v200", builds;
    static Object packRead(java.io.File dir) throws ReflectiveOperationException { return dir; }
    static Object get(Object pack, String field) throws ReflectiveOperationException { return field.equals("version") ? version : java.util.Arrays.asList(builds); }
}
''',
}

RUNNER = '''package dev.peanuts.build;
import java.io.File;
import java.io.IOException;
import org.json.JSONObject;
/** One phone: each argument is a step, and each check prints what it finds */
final class TryAnyway {
    static final class Log { static void w(String tag, String s) { throw new IllegalStateException(s); } }
    private static final String TAG = "";
    private final Object c = null;
    private File game;
    private void log(String s) { }
%s
    public static void main(String[] a) throws Exception {
        TryAnyway p = new TryAnyway();
        File pack = null;
        for (String step : a) {
            String[] s = step.split(" ");
            switch (s[0]) {
                case "tools": Kits.tools = new File(s[1]); break;
                case "pack": pack = new File(s[1]); break;
                case "game": p.game = new File(s[1]); break;
                case "app": dev.peanuts.app.BuildConfig.VERSION_NAME = s[1]; break;
                case "build": Upstream.version = s[1]; Upstream.builds = s[2]; break;
                case "again": PackNote.markStale(pack); break;   // the game file was imported again
                case "done": {   // done [<not in the game files> <failed> <total>]: a finished job; without the counts its shaders step did not run
                    JSONObject o = new JSONObject();
                    if (s.length > 1) o.put("shaders_missing", Long.parseLong(s[1]), Long.parseLong(s[3])).put("shaders_failed", Long.parseLong(s[2]), Long.parseLong(s[3]));
                    note(pack, o);
                    %s
                    break;
                }
                case "check": System.out.println(p.needsShaderRepair(pack, "%s") ? "again" : "fits"); break;
                default: throw new IllegalArgumentException(step);
            }
        }
    }
}
'''


def method(src, head):
    """A method of Prepare.java by the start of its line, '' when it has none"""
    i = src.find('    ' + head)
    if i < 0: return ''
    line = src[i:src.index('\n', i) + 1]
    return line if line.rstrip().endswith('}') else src[i:src.index('\n    }\n', i) + 7]


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class TryAnywayEnds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='try_anyway_')
        cls.root = Path(cls.tmp.name)
        src = (BUILD / 'Prepare.java').read_text(encoding='utf-8')
        heads = ('private static void note(', 'private void noteAbsent(', 'private String countedWith(', 'private static File library(', 'private boolean needsShaderRepair(')
        absent = 'p.noteAbsent(pack, "%s", o);' % TITLE if method(src, heads[1]) else ''
        files = dict(STUBS, **{'dev/peanuts/build/TryAnyway.java': RUNNER % (''.join(method(src, h) for h in heads), absent, TITLE)})
        for name, text in files.items():
            (cls.root / name).parent.mkdir(parents=True, exist_ok=True)
            (cls.root / name).write_text(text, encoding='utf-8')
        subprocess.run(['javac', '-encoding', 'UTF-8', '-d', str(cls.root / 'out'), *(str(cls.root / n) for n in files), str(BUILD / 'PackNote.java'), str(BUILD / 'RuntimeShaderMap.java')], check=True)
        # the kit's list: six shaders of files, one the game makes at run time, one only version 1.0.0 has
        cls.tools = cls.root / 'tools.zip'
        with zipfile.ZipFile(cls.tools, 'w') as z:
            z.writestr(f'games/{TITLE}/shader_map.tsv', ''.join(f'vs_file.bin\t{k}\tvertex\t{k}\t/data/file{k}\n' for k in range(1, 7))
                       + 'vs_runtime.bin\t0\tvertex\t7\t/glslc_capture/boot.glslc\nvs_file.bin\t9\tvertex\t8\t/v100/old\n')
            z.writestr(f'games/{TITLE}/game.tsv', f'build\tv100\t1.0.0\t{OTHER}\nbuild\tv200\t2.0.0\t{MAIN}\npackage\tv200\nshader_versions\tv100 v200\n')

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(dir=self.root))
        self.pack, self.nup = self.dir / 'pack', self.dir / 'game.nup'
        self.pack.mkdir()
        self.nup.write_bytes(b'n' * 100)
        (self.pack / 'pack.tsv').write_text('')

    def library(self, *keys):
        """The pack's shader library with these shaders"""
        header = bytearray(128)
        struct.pack_into('<II', header, 0, 0x4B56534D, 1)
        header[40:56] = TITLE.encode('ascii')
        struct.pack_into('<II', header, 72, len(keys), 128)
        rows = bytearray()
        for k in keys:
            entry = bytearray(64)
            struct.pack_into('<Q', entry, 0, k)
            entry[17] = 1
            rows += entry
        lib = self.pack / 'shaders/v-1/dmsh_vk.lib'
        lib.parent.mkdir(parents=True, exist_ok=True)
        lib.write_bytes(header + rows)
        return lib

    def run_steps(self, *steps):
        r = subprocess.run(['java', '-cp', str(self.root / 'out'), 'dev.peanuts.build.TryAnyway', f'tools {self.tools}', f'pack {self.pack}', f'game {self.nup}', f'build v200 {MAIN}', *steps],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.split()

    def row(self):
        f = self.pack / 'peanuts-pack.tsv'
        return next((l.split('\t')[1:3] for l in f.read_text().splitlines() if l.startswith('absent\t')), None) if f.is_file() else None

    def test_the_check_ends_after_one_build(self):
        self.library(1, 2, 3, 4)   # the game files have no file5 and file6
        self.assertEqual(self.run_steps('check'), ['again'], 'a pack from before the row is asked for once')
        self.assertEqual(self.run_steps('done 2 0 6', 'check', 'check'), ['fits', 'fits'])
        self.assertEqual(self.run_steps('check'), ['fits'], 'and at the next start')
        self.assertEqual(self.run_steps('done', 'check'), ['fits'], 'a job that made only the code keeps the row')

    def test_a_real_loss_is_still_repaired(self):
        self.library(1, 2, 3, 4)
        self.assertEqual(self.run_steps('done 2 0 6', 'check'), ['fits'])
        lib = self.library(1, 2, 3)
        self.assertEqual(self.run_steps('check'), ['again'], 'one shader more is gone')
        lib.write_bytes(lib.read_bytes()[:-1])
        self.assertEqual(self.run_steps('check'), ['again'], 'a cut library')
        self.library(1, 2, 3, 4)
        self.assertEqual(self.run_steps('check'), ['fits'])

    def test_the_row_has_only_shaders_the_check_counts(self):
        self.library(1, 2, 3, 4)
        self.assertEqual(self.run_steps('done 4 0 8', 'check'), ['fits'])   # the job's count also has the run-time shader and 1.0.0's
        self.assertEqual(self.row(), ['2', '8'])
        self.library(1, 2, 3)
        self.assertEqual(self.run_steps('check'), ['again'], 'the two others hide no loss')

    def test_with_shaders_that_failed(self):
        self.library(1, 2, 3)
        self.assertEqual(self.run_steps('done 2 1 6', 'check', 'check'), ['fits', 'fits'], '4 could not be made, 5 and 6 are not in the game files')
        self.assertEqual(self.row(), ['2', '6'])
        self.library(1, 2)
        self.assertEqual(self.run_steps('check'), ['again'])

    def test_what_can_find_more_shaders_asks_once_more(self):
        self.library(1, 2, 3, 4)
        self.assertEqual(self.run_steps('done 2 0 6', 'check', 'app 0.2.4', 'check', 'done 2 0 6', 'check'), ['fits', 'again', 'fits'], 'another app')
        self.assertEqual(self.run_steps('done 2 0 6', 'check', 'again', 'done', 'check', 'done 2 0 6', 'check'), ['fits', 'again', 'fits'], 'an import again')
        self.assertEqual(self.run_steps('build v100 ' + MAIN, 'check', 'build v200 ' + MAIN, 'check'), ['again', 'fits'], 'the row of another version of the game')
        self.nup.write_bytes(b'n' * 101)
        self.assertEqual(self.run_steps('check', 'done 2 0 6', 'check'), ['again', 'fits'], 'another .nup put in its place')
        dump = self.dir / 'dump'
        (dump / 'base').mkdir(parents=True)
        self.assertEqual(self.run_steps(f'game {dump}', 'done 2 0 6', 'check'), ['fits'])
        (dump / 'dlc/1').mkdir(parents=True)
        self.assertEqual(self.run_steps(f'game {dump}', 'check', 'done 2 0 6', 'check'), ['again', 'fits'], 'an add-on put in the dump folder')

    def test_a_build_with_every_shader_removes_the_row(self):
        self.library(1, 2, 3, 4)
        self.run_steps('done 2 0 6')
        self.assertEqual(self.row(), ['2', '6'])
        self.library(1, 2, 3, 4, 5, 6)
        self.assertEqual(self.run_steps('done 0 0 6', 'check'), ['fits'])
        self.assertIsNone(self.row())
        self.library(1, 2, 3, 4)
        self.assertEqual(self.run_steps('check'), ['again'])

    def test_a_damaged_row_says_nothing(self):
        self.library(1, 2, 3, 4)
        for row in ('absent\tmany\n', 'absent\t2\t6\n', 'absent\n'):
            (self.pack / 'peanuts-pack.tsv').write_text(row)
            self.assertEqual(self.run_steps('check'), ['again'], row)


class Wiring(unittest.TestCase):
    def test_a_finished_build_writes_the_row(self):
        src = (BUILD / 'Prepare.java').read_text(encoding='utf-8')
        done = src[src.index('log("prepare: the job is done");'):]
        self.assertLess(done.index('note(Upstream.jobPack(j), o);'), done.index('noteAbsent(Upstream.jobPack(j), id, o);'), 'after the row of the shaders that failed')
        self.assertLess(done.index('noteAbsent(Upstream.jobPack(j), id, o);'), done.index('return Upstream.jobPack(j);'))
        for head in ('File run(File dump,', 'boolean upToDate(File packDir,'):
            self.assertIn('        game = dump;\n', method(src, head), 'the build and the check count with the same game files')


if __name__ == '__main__':
    unittest.main()
