"""The collection's process relay and launch-parameter transport: host callback wiring (hle_oe.c, hle_svc.c, nxlaunch.c), ProgramSwitchActivity,
GameActivity.executeProgram, MainActivity's one-time handoff and Edition.program; and LaunchParam's byte-source precedence on the JVM. Skipped JVM part
without a JDK."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
JAVA = REPO / 'app/src/main/java/dev/peanuts/app'
JNI = REPO / 'app/src/main/cpp/nxlaunch.c'
HOST = REPO / 'engine/host'
TEST = REPO / 'app/src/jvmtest/java/dev/peanuts/app/LaunchParamJvmTest.java'
PLAN_TEST = REPO / 'app/src/jvmtest/java/dev/peanuts/app/ProgramPlanJvmTest.java'
ONDEVICE = REPO / 'app/src/ondevice/java/dev/peanuts/app'


class Wiring(unittest.TestCase):
    def test_manifest_has_the_relay(self):
        m = (REPO / 'app/src/main/AndroidManifest.xml').read_text(encoding='utf-8')
        row = next(l for l in m.splitlines() if 'android:name=".ProgramSwitchActivity"' in l)
        self.assertIn('android:exported="false"', row)
        self.assertIn('android:noHistory="true"', row)
        self.assertNotIn('android:process=', row)   # the launcher's process

    def test_host_callback_and_launch_parameter(self):
        oe = (HOST / 'hle_oe.c').read_text(encoding='utf-8')
        h = (HOST / 'android/input_android.h').read_text(encoding='utf-8')
        s = (HOST / 'hle_svc.c').read_text(encoding='utf-8')
        self.assertIn('nxhost_exec_program_fn', h)
        self.assertIn('void nxhost_exec_program_callback', oe)
        self.assertIn('__attribute__((weak)) void plat_after_ns', oe)
        self.assertIn('DM_LAUNCH_PARAM', oe)
        self.assertIn('DM_PREV_PROGRAM', oe)
        self.assertIn('static _Atomic int popped', oe)
        self.assertIn('case 0x07:', s)
        self.assertIn('dm_program_return(0)', s)
        self.assertIn('DM_GAME_PROGRAM_ID', s)

    def test_jni_bridge(self):
        n = JNI.read_text(encoding='utf-8')
        self.assertIn('#pragma weak nxhost_exec_program_callback', n)
        self.assertIn('"dev/peanuts/app/GameActivity"', n)
        self.assertIn('"executeProgram", "(I[B)Z"', n)
        self.assertIn('exec_program_setup(env);', n)
        self.assertIn('exit_append("state=stopped\\n", 14);', n)

    def test_jni_names_match_the_native_class(self):
        n = JNI.read_text(encoding='utf-8')
        self.assertNotIn('Java_dev_nxnative_android_Native_', n)
        self.assertNotIn('dev/nxnative/android/', n)
        for m in ('webMessage', 'webEnded', 'webFailed', 'ctrlState'):
            self.assertIn(f'Java_dev_peanuts_app_Native_{m}', n)
        self.assertIn('dev/peanuts/app/WebPause', n)

    def test_game_activity_pack_html_root(self):
        g = (JAVA / 'GameActivity.java').read_text(encoding='utf-8')
        self.assertIn('new File(packDir.getCanonicalFile(), "html")', g)
        self.assertLess(g.index('"DM_HTML=" + htmlDir'), g.index('env.addAll(user)'), 'DM_HTML is set by the launcher before the user lines')
        prot = next(l for l in g.splitlines() if 'static final java.util.Set<String> PROTECTED' in l)
        self.assertIn('"DM_HTML"', prot)
        self.assertIn("DM_SAVE, DM_ROMFS, DM_TEMP, DM_ROOT, DM_AOC_DIR, HOME) and online play's keys", g)

    def test_game_activity_relay_and_precedence(self):
        g = (JAVA / 'GameActivity.java').read_text(encoding='utf-8')
        self.assertIn('static boolean executeProgram(int index, byte[] param)', g)
        self.assertIn('dev.peanuts.build.ShaderCapture.active(a) || dev.peanuts.local.LocalStart.active()', g)
        self.assertIn('oe-launch-" + android.os.Process.myPid()', g)
        self.assertIn('saveLock.close()', g)
        self.assertIn('.putExtra("old_pid", android.os.Process.myPid())', g)
        self.assertIn('.putExtra("from_program", (int) (Long.parseUnsignedLong(cur.getStringExtra("title_id"), 16) & 0xF))', g)
        self.assertIn('.putExtra("param_file", paramFile)', g)
        self.assertIn('ProgramSwitchActivity.class', g)
        env_pos = g.index('String oeParam = getIntent().getStringExtra("oe_launch_param");')
        self.assertGreater(env_pos, g.index('env.addAll(user);'), 'the launch parameter comes after user lines so none replaces it')
        self.assertIn('env.add("DM_LAUNCH_PARAM=" + oeParam)', g)
        self.assertIn('if (activeInstance == this) activeInstance = null;', g)
        prot = next(l for l in g.splitlines() if 'static final java.util.Set<String> PROTECTED' in l)
        self.assertIn('"DM_LAUNCH_PARAM"', prot)

    def test_relay_resolution_and_one_time_handoff(self):
        p = (JAVA / 'ProgramSwitchActivity.java').read_text(encoding='utf-8')
        self.assertIn('Edition.program(this, card, to)', p)
        self.assertIn('PackCheck.blocking(this, p, game)', p)
        self.assertIn('Pack.playableLibrary(packDir, target.titleId)', p)
        self.assertIn('Profile.missing(target.titleId, target.name)', p)
        self.assertIn('handed.compareAndSet(start, null)', p)
        self.assertIn('putExtra(TOKEN, start.token)', p)
        self.assertIn('Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_NO_ANIMATION', p)
        self.assertIn('STATE_LAUNCHED', p)
        self.assertIn('onSaveInstanceState', p)
        self.assertIn('catch (RuntimeException e)', p)

    def test_main_activity_takes_the_handoff_first(self):
        m = (JAVA / 'MainActivity.java').read_text(encoding='utf-8')
        f = m[m.index('private void fromIntent(Intent i)'):]
        take = f.index('ProgramSwitchActivity.take(i)')
        self.assertLess(take, f.index('Ondevice.fromIntent(this, i)'))
        self.assertIn('startWithDriver(switched.game, switched)', f[:f.index('Ondevice.fromIntent(this, i)')])
        self.assertIn('intent.putExtra("oe_launch_param", switched.paramFile)', m)
        self.assertIn('intent.putExtra("oe_prev_program", switched.fromProgram)', m)
        self.assertIn('switched.who', m)

    def test_edition_resolves_programs(self):
        e = (JAVA / 'Edition.java').read_text(encoding='utf-8')
        self.assertIn('static String programId(File game, int n)', e)
        self.assertIn('static String nupProgramId(File nup, int n)', e)
        self.assertIn('Nup.isNup(dump) ? nupProgramId(dump, n) : programId(dump, n)', e)
        self.assertIn('static Game program(Context c, Game card, int n)', e)
        self.assertIn('p != null && !p.name.isEmpty() ? p.name : card.name + " (program " + n + ")"', e)

    def test_aarch32_is_a_capability_result(self):
        o = (ONDEVICE / 'Ondevice.java').read_text(encoding='utf-8')
        s = (ONDEVICE / 'PackService.java').read_text(encoding='utf-8')
        d = (ONDEVICE / 'DumpCheck.java').read_text(encoding='utf-8')
        layout = (JAVA / 'DumpLayout.java').read_text(encoding='utf-8')
        pack = (JAVA / 'Pack.java').read_text(encoding='utf-8')
        self.assertIn('ProgramPlan.queue', o)
        self.assertIn('ProgramPlan.prepare', o)
        self.assertIn('externalPack', o)
        self.assertIn('ProgramPlan.queue', s)
        self.assertIn('is 32-bit ARM: its pack must be made on a computer; skipped', s)
        self.assertIn('private int jobArch(Job j)', s)
        self.assertIn('int arch = go ? jobArch(j) : Pack.ARCH_A64;', s)
        self.assertIn('arch == Pack.ARCH_A32', s)
        self.assertIn('r.arch32 = f.aarch32', d)
        self.assertIn('archProgram', d)
        self.assertIn('ARCH_UNKNOWN', d)
        self.assertIn('r.arch32 && f.pack != null && f.build == null', o)
        self.assertIn('DumpCheck.check(dump, false, any)', o)
        self.assertIn('f.existing == null && (f.pack == null || f.build != null)', o)
        self.assertIn('static boolean aarch32(File dump, long v)', layout)
        self.assertIn('static boolean aarch32(byte[] head)', pack)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class ProgramPlanJvm(unittest.TestCase):
    def test_decisions(self):
        with tempfile.TemporaryDirectory(prefix='programplan_') as t:
            subprocess.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t,
                            str(JAVA / 'ProgramPlan.java'), str(PLAN_TEST)], check=True, capture_output=True, text=True)
            r = subprocess.run(['java', '-cp', t, 'dev.peanuts.app.ProgramPlanJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class LaunchParamJvm(unittest.TestCase):
    def test_precedence_and_env_lines(self):
        with tempfile.TemporaryDirectory(prefix='launchparam_') as t:
            subprocess.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t, str(JAVA / 'LaunchParam.java'), str(TEST)], check=True, capture_output=True, text=True)
            r = subprocess.run(['java', '-cp', t, 'dev.peanuts.app.LaunchParamJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.stdout.strip(), 'ok', r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
