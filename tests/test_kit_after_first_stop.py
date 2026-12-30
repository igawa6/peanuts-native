"""A build stopped, and its Retry has another .pnk kit than it started with (every game), on the JVM: the steps it had finished are made again, and the pack names
the kit its code was made with. PackService's own code runs, cut out of work(): its look at the kit, the loop of the steps, and the pack's record at the end;
with the real Job (and its job.json), Outputs, PrepareText and PnkStore. Stand-ins: Android and org.json (those of test_mod_build_cancel.py), the tools
(step() below: the rewrite writes the name of the kit in use where the game's code goes), and a kit's import, of which only its .installed.json is there.

Before the fix a first build without a kit left no record in its pack, so a Retry after the kit was installed kept the code made without it."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import test_mod_build_cancel as cancel

SERVICE = (cancel.ONDEVICE / 'PackService.java').read_text(encoding='utf-8')
REAL = [cancel.ONDEVICE / (n + '.java') for n in ('Job', 'Outputs', 'PackPolicy')] + [cancel.MAIN / 'app/PrepareText.java']
REAL += [cancel.MAIN / 'build' / (n + '.java') for n in ('PnkStore', 'PnkImporter', 'PnkNative')]


def between(s, a, b):
    """The text from a up to b, b with it"""
    i = s.index(a)
    return s[i:s.index(b, i) + len(b)]


NEXT_STEP = between(SERVICE, '    private int nextStep(Job j) {', '\n    }\n')
WORK = between(SERVICE, '            String kitNow = ', '                ranNow.add(s);\n') + '                save(j, true);\n            }\n'
WORK += '            if (j.next() < 0) {\n' + between(SERVICE, '                dev.peanuts.build.PnkStore.recordBuilt(j.pack(), kitNow);', '                j.state("done", null, null);\n') + '            }\n'

STUBS = {n: s for n, s in cancel.STUBS.items() if n.startswith(('android/', 'org/json/'))}
STUBS.update({'dev/peanuts/' + n: cancel.STUBS['dev/peanuts/' + n] for n in (
    'app/BuildConfig', 'app/Profile', 'app/Prefs', 'app/Pack', 'app/DumpCheck', 'build/NspDirect', 'build/ShaderUpgrade')})
STUBS['dev/peanuts/app/KitRetry'] = '''
import android.util.Log; import dev.peanuts.build.PnkStore; import java.io.*; import java.nio.charset.StandardCharsets; import java.nio.file.Files; import java.util.*;
public final class KitRetry extends android.content.Context {
    static final String ID = "0100000000010000", TAG = "nxpack", BESIDE = "beside";
    static final int MAX_STARTS = 3;
    final Object beside = null;                    // the rewrite runs in the loop, not beside the split and the shaders
    String stopReason, autoReason;                 // no Pause, no heat
    PrepareText.Failure failure;
    final List<String> ranNow = new ArrayList<>();
    String stopsAt;                                // the step that fails in this start, null: none
    static File job;

    void stepLog(Job j, String line) { Log.i(TAG, line); }
    void save(Job j, boolean now) throws IOException { j.save(); }
    boolean waitWhileAuto(Job j) { return true; }
    String readings() { return ""; }
    String joinBeside(Job j) { throw new IllegalStateException(); }
    boolean besideFailed(Job j, String step) { return false; }

    /** The tools: the rewrite makes the code with the kit of this start, and the pack step keeps the code that is there (pack_android.py --keep-code) */
    String step(Job j, int i) throws IOException {
        String s = Job.STEPS[i];
        if (s.equals(stopsAt)) return "the tool stopped";
        if (s.equals("rewrite")) write(new File(j.pack(), "main" + Outputs.CODE), PnkStore.identity(PnkStore.dir(this), ID));
        if (s.equals("pack")) write(new File(j.pack(), "pack.tsv"), "");
        return null;
    }
    static void write(File f, String s) throws IOException { f.getParentFile().mkdirs(); Files.write(f.toPath(), s.getBytes(StandardCharsets.UTF_8)); }

    // PackService's own
@NEXT_STEP@
    void work(Job j) throws IOException {
@WORK@
    }

    /** One start of the packer on the job as it is on the disk: Build, then Retry. The steps it ran to their end */
    static String start(String stopsAt) throws IOException {
        KitRetry k = new KitRetry();
        k.stopsAt = stopsAt;
        Job j = Job.read(job);
        k.work(j);
        if (!j.state().equals(stopsAt == null ? "done" : "failed")) throw new AssertionError(j.state() + " " + j.error());
        return String.join(" ", k.ranNow);
    }
    /** The player installs a kit, or removes the one there ("none") */
    static void kit(String version) throws IOException {
        File root = PnkStore.dir(new KitRetry());
        if (version.equals("none")) PnkStore.remove(root, ID);
        else write(new File(PnkStore.kitDir(root, ID), ".installed.json"), "{\\"title_id\\":\\"" + ID + "\\",\\"id\\":\\"kit\\",\\"version\\":\\"" + version + "\\",\\"tier\\":\\"verified\\",\\"content_sha256\\":\\"sha\\"}");
    }

    /** a: a folder, the kit at the first start, the step that stops it, the kit at the Retry. Prints the steps the Retry ran, the kit in the code and in the pack's record, and whether the app asks for a build */
    public static void main(String[] a) throws Exception {
        File root = new File(a[0]);
        files = new File(root, "files");
        DumpCheck.Result r = new DumpCheck.Result();
        r.titleId = ID; r.dump = new File(root, "game.nup"); r.work = new File(root, "work");
        Job j = Job.create(r, new File(root, "packs/" + ID));
        j.save();
        job = j.file;
        if (!a[1].equals("none")) kit(a[1]);
        start(a[2]);
        if (!a[3].equals(a[1])) kit(a[3]);
        System.out.println(start(null));
        System.out.println(new String(Files.readAllBytes(new File(j.pack(), "main" + Outputs.CODE).toPath()), StandardCharsets.UTF_8));
        System.out.println(PnkStore.builtWith(j.pack()));
        System.out.println(PnkStore.changedSince(PnkStore.dir(new KitRetry()), ID, j.pack()) ? "build again" : "up to date");
    }
}'''.replace('@NEXT_STEP@', NEXT_STEP).replace('@WORK@', WORK)

ALL, REST = 'identify rewrite split shaders pack', 'rewrite split shaders pack'
KIT = 'kit 1.0.0 sha'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class KitAfterFirstStop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='kit_after_first_stop_')
        cls.addClassCleanup(cls.tmp.cleanup)
        d = Path(cls.tmp.name)
        for name, code in STUBS.items():
            f = d / 'src' / (name + '.java')
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(f'package {name.rpartition("/")[0].replace("/", ".")};\n{code}\n', encoding='utf-8')
        c = subprocess.run(['javac', '-encoding', 'UTF-8', '-proc:none', '-nowarn', '-d', str(d / 'classes')] + [str(d / 'src' / (n + '.java')) for n in STUBS] + [str(p) for p in REAL],
                           capture_output=True, text=True)
        if c.returncode:
            raise AssertionError(c.stderr)
        cls.classes = d / 'classes'

    def retry(self, first, stops_at, then):
        """A build that starts with the kit first and stops in a step, then its Retry with the kit then: what the Retry did"""
        with tempfile.TemporaryDirectory(prefix='kit_after_first_stop_') as d:
            r = subprocess.run(['java', '-cp', str(self.classes), 'dev.peanuts.app.KitRetry', d, first, stops_at, then], capture_output=True, text=True, timeout=180)
        self.assertEqual(r.returncode, 0, r.stderr)
        return dict(zip(('the Retry ran', 'the code was made with', 'the pack says', 'the app says'), r.stdout.splitlines(), strict=True))

    def check(self, got, ran, kit):
        self.assertEqual(got, {'the Retry ran': ran, 'the code was made with': kit, 'the pack says': kit, 'the app says': 'up to date'})

    def test_a_kit_installed_after_a_first_build_without_one_stopped(self):
        self.check(self.retry('none', 'shaders', '1.0.0'), REST, KIT)

    def test_a_kit_removed_after_the_first_build_stopped(self):
        self.check(self.retry('1.0.0', 'shaders', 'none'), REST, 'none')

    def test_a_retry_with_nothing_changed_goes_on(self):
        self.check(self.retry('none', 'shaders', 'none'), 'shaders pack', 'none')
        self.check(self.retry('1.0.0', 'shaders', '1.0.0'), 'shaders pack', KIT)

    def test_a_kit_installed_after_a_stop_before_any_step_was_done(self):
        self.check(self.retry('none', 'identify', '1.0.0'), ALL, KIT)


if __name__ == '__main__':
    unittest.main()
