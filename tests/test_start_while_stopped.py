"""Home (or the screen off) while the start waits for the readiness check: the game that starts afterwards is behind the home screen, and is suspended there as a
game that was left (GameActivity's onStop had no host to tell yet, so hostSetup tells it).

Real code, cut out of the sources at test time:
- GameActivity.java: onStart, onResume, onPause, onStop, attach and unpause whole; of readinessHold what waits for the check's answer; the end of start(); of hostSetup
  what tells the host about the screen (between the controllers and the audio).
- input_android.c: the section "Lifecycle" (nxhost_lifecycle, suspend_apply, nxhost_paused).
ScreenHarness runs the first in the order Android calls them, over stand-ins of Android and of the app's other parts, and prints each call the host gets; the C program
hands those calls to the second, over stand-ins that keep what the clock, graphics, guest threads and audio were told. Skipped without a JDK or a C compiler."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
NX = REPO / 'app/src/main/java/dev/peanuts/app'
GAME = NX / 'GameActivity.java'
INPUT = REPO / 'engine/host/android/input_android.c'

STUBS = {
    'dev/peanuts/companion/Companion.java': '''package dev.peanuts.companion;
public class Companion { public static void back(Object a) {} public static void away() {} }
''',
    'dev/peanuts/local/LocalStart.java': '''package dev.peanuts.local;
public class LocalStart { public static boolean room; public static boolean active() { return room; } }
''',
    'dev/peanuts/build/ShaderCapture.java': '''package dev.peanuts.build;
public class ShaderCapture { public static boolean on; public static boolean active(Object a) { return on; } }
''',
    'dev/peanuts/ingame/Pop.java': '''package dev.peanuts.ingame;
public class Pop { public static boolean showing() { return false; } }
''',
    'dev/peanuts/controllers/PadPrefs.java': '''package dev.peanuts.controllers;
public class PadPrefs { public static long pageLeftAt(Object a) { return 0; } }
''',
    'android/os/SystemClock.java': '''package android.os;
public class SystemClock { public static long elapsedRealtime() { return System.nanoTime() / 1000000; } }
''',
}

HARNESS = '''package dev.peanuts.app;

import java.util.*;
import java.util.concurrent.*;

/** What Android and the app's other parts are to the cut code */
class Screen {
    static class View { static final int VISIBLE = 0, GONE = 8; int shown = GONE; void setVisibility(int v) { shown = v; } void setText(String s) {} }
    static class Controls { void releaseTimed() {} Object pictureRect() { return null; } boolean editing() { return false; } void setPicture(boolean s, int z) {} }
    static class Sensors { void pause() {} void resume() {} void now() {} void reroute(Object p) {} void focus(boolean f) {} void clear(Object a) {} }
    static class Intent { boolean noPause; boolean getBooleanExtra(String k, boolean d) { return k.equals("no_pause") ? noPause : d; } }
    static class Prefs { static boolean pauseOnReturn; static boolean pauseOnReturn(Object a, String id) { return pauseOnReturn; } }
    static class GameCapture { static void keepFrame(Object a, Object s, Object r, String id) {} }
    static class Audio { int getMode() { return 0; } }
    /** The UI thread's queue: the test takes what is posted and runs it. What is delayed waits until the test says that its time is up */
    static class Handler {
        final BlockingQueue<Runnable> posted = new LinkedBlockingQueue<>(); final Map<Long, Runnable> delayed = new HashMap<>();
        void post(Runnable r) { posted.add(r); }
        void postDelayed(Runnable r, long ms) { delayed.put(ms, r); }
        void runPosted() throws Exception { Runnable r = posted.poll(60, TimeUnit.SECONDS); if (r == null) throw new AssertionError("nothing was posted"); r.run(); }
    }
    /** The host: each call it gets is printed for the C program */
    static class Native {
        static final StringBuilder told = new StringBuilder(); static int paused; static CountDownLatch check;
        static void lifecycle(int e) { told.append(" L").append(e); if (e == 4) paused = 1; if (e == 5) paused = 0; }
        static int paused() { return paused; }
        static boolean hasInput() { return true; }
        static String readiness(String[] env) { try { check.await(); } catch (InterruptedException e) { } return "facts"; }
        static void motionStart() {} static void motionStop() {} static void note(String s) {} static void audioInterrupt(boolean on) {}
    }
    protected void onStart() {} protected void onResume() {} protected void onPause() {} protected void onStop() {}
    boolean changing;
    final Intent intent = new Intent();
    boolean isChangingConfigurations() { return changing; }
    boolean isFinishing() { return false; }
    boolean hasWindowFocus() { return true; }
    Intent getIntent() { return intent; }
}

public class ScreenHarness extends Screen {
    static final long READINESS_WAIT_MS = 8000;
    final Handler ui = new Handler();
    final View overlay = new View(), pausedView = new View();
    final Controls controls = new Controls();
    final Sensors rotationWatch = new Sensors(), runningDisplayMode = new Sensors(), padMotion = new Sensors(), rumble = new Sensors(), usbPads = new Sensors();
    final Set<Integer> pads = new HashSet<>();
    final Audio audio = null; final Object focus = null, audioMode = null, gameSurface = null;
    static final boolean runStretch = false; static final int runPictureSize = 0; static final long CONTROLLERS_NO_PAUSE_MS = 0;
    long controllersOpenAt; Object log; String name = "Game";
    volatile String probeFacts; volatile boolean probeDone; boolean readinessDone;
    boolean input, started;
    boolean paused, stopped;
    boolean resumedNow;
    static boolean hostInBackground;
    final AudioFocus focusState = new AudioFocus();
    boolean requestFocus() { return true; }
    String titleId() { return "0100000000010000"; }
    void padSetup(int id) {} void pinStart() {} void skipStart() {} void prewarmTick() {} void tail() {} void fpsTick() {}
    void readinessDecide(String id, String facts) { readinessDone = true; start(); }   // a phone that is ready

    void start() {
        if (readinessHold(titleId(), new String[0])) return;
        Native.told.append(" S");   // Native.start
%(end)s
    }
    boolean readinessHold(String id, String[] denv) {
        if (readinessDone) return false;
%(hold)s
    }
    void hostSetup() {
%(setup)s
    }
%(methods)s

    // ---- the test ----
    /** Android's order: start() is called in onCreate, before the first onStart */
    static ScreenHarness open() { Native.check = new CountDownLatch(1); ScreenHarness s = new ScreenHarness(); s.start(); s.front(); return s; }
    void front() { onStart(); onResume(); }
    void home() { onPause(); onStop(); }
    void answer() throws Exception { Native.check.countDown(); ui.runPosted(); }
    void look(String when) { Native.told.append(" ?").append(when).append(pausedView.shown == View.VISIBLE ? ":Paused" : ":"); }

    interface Run { void run() throws Exception; }
    static void run(String name, boolean pauseOnReturn, Run r) throws Exception {
        Native.told.setLength(0); Native.paused = 0; hostInBackground = false; dev.peanuts.local.LocalStart.room = false; dev.peanuts.build.ShaderCapture.on = false; Prefs.pauseOnReturn = pauseOnReturn;
        r.run();
        System.out.println(name + Native.told);
    }

    public static void main(String[] args) throws Exception {
        for (boolean pause : new boolean[] {true, false}) {
            String p = pause ? "pause_on_return." : "no_pause_on_return.";
            run(p + "home_in_check", pause, () -> {
                ScreenHarness s = open(); s.home(); s.answer(); s.look("away"); s.front(); s.look("back"); s.unpause(); s.look("tapped");
            });
            run(p + "home_and_back_in_check", pause, () -> {
                ScreenHarness s = open(); s.home(); s.front(); s.answer(); s.look("started"); s.home(); s.look("away"); s.front(); s.look("back");
            });
            run(p + "home_after_start", pause, () -> {
                ScreenHarness s = open(); s.answer(); s.look("started"); s.home(); s.look("away"); s.front(); s.look("back"); s.unpause(); s.look("tapped");
            });
            run(p + "screen_destroyed_in_check", pause, () -> {   // Android ended the screen, not the process, while another app was in front
                ScreenHarness s = open(); s.home(); s.answer(); s.look("away");
                ScreenHarness n = new ScreenHarness(); n.attach(); n.front(); n.look("back"); n.unpause(); n.look("tapped");
            });
        }
        run("no_answer_in_8_s", true, () -> { ScreenHarness s = open(); s.home(); s.ui.delayed.get(READINESS_WAIT_MS).run(); s.look("away"); });
        run("started_with_no_pause", true, () -> {
            ScreenHarness s = open(); s.intent.noPause = true; s.home(); s.answer(); s.look("away"); s.front(); s.look("back");
        });
        run("local_room", true, () -> {
            ScreenHarness s = open(); dev.peanuts.local.LocalStart.room = true; s.home(); s.answer(); s.look("away"); s.front(); s.look("back");
        });
        run("preparation_boot", true, () -> {   // ShaderCapture.intent: no_pause too
            dev.peanuts.build.ShaderCapture.on = true; ScreenHarness s = open(); s.intent.noPause = true; s.home(); s.answer(); s.look("away"); s.front(); s.look("back");
        });
        run("covered_not_stopped", true, () -> { ScreenHarness s = open(); s.onPause(); s.answer(); s.look("covered"); s.onResume(); s.look("back"); });
        run("stopped_to_be_made_again", true, () -> {   // a stop for a configuration change is no trip to the background
            ScreenHarness s = open(); s.changing = true; s.home(); if (hostInBackground) throw new AssertionError("counted as the background");
        });
        System.exit(0);   // the check that never answered has its thread still waiting
    }
}
'''

HOST = '''#include <dirent.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#define LOG(...) ((void)0)
enum { DM_PLAYERS = 8, DM_HAPTICS_INTERRUPTED = 1, DM_HAPTICS_INACTIVE = 2 };
static pthread_mutex_t g_mu = PTHREAD_MUTEX_INITIALIZER;
static struct { int owner[DM_PLAYERS]; } g_slots; static struct { int map; } g_pad[DM_PLAYERS];
static int map_for(int owner) { return owner; }
static void dm_pad_set_player(int p, int a, int b, int c, int d, int e) { (void)p; (void)a; (void)b; (void)c; (void)d; (void)e; }
static void touch_release_all(void) {}
static void dm_haptics_suspend(unsigned reason, int on) { (void)reason; (void)on; }
static void dm_audio_reset(void) {}
static uint64_t now_ns(void) { return 1; }
static int s_audio, s_clock, s_graphics, s_threads, s_focus = 1;   // what the parts of the host were told last; the game starts in focus (hle_oe.c g_focus)
static void dm_audio_suspend(int on) { s_audio = on; }
static void guest_clock_freeze_for(int reason, int on) { (void)reason; s_clock = on; }
static void dm_gfx_suspend(int on) { s_graphics = on; }
static void dm_guest_suspend(int on) { s_threads = on; }
static void crash_watch_hold(int on) { (void)on; }
static void dm_focus_set(int st) { s_focus = st; }
LIFECYCLE
void peanuts_lifecycle(int suspended) { (void)suspended; }
void vka_pso_pause(int on) { (void)on; }

int main(void) {   // a line: the case, then S (the host started), L<n> (Native.lifecycle(n)), ?<when> (say how the game is)
    char line[1024];
    while (fgets(line, sizeof line, stdin)) {
        g_bg = g_intr = g_pause = g_susp = g_resumed = 0; s_audio = s_clock = s_graphics = s_threads = 0; s_focus = 1;
        int up = 0; const char *name = strtok(line, " \\n");
        for (char *t; (t = strtok(NULL, " \\n"));) {
            if (*t == 'S') up = 1;
            else if (*t == 'L') { if (!up) { printf("%s told=before_the_start\\n", name); return 1; } nxhost_lifecycle(atoi(t + 1)); }
            else if (*t == '?') {
                int n = s_audio + s_clock + s_graphics + s_threads;
                printf("%s.%s %s focus=%d\\n", name, t + 1, n == 0 ? "runs" : n == 4 ? "suspended" : "half suspended", s_focus);
            }
        }
    }
    return 0;
}
'''

AWAY = 'suspended focus=3'
FRONT = 'runs focus=1'


def between(src, first, last):
    """The text from the line that starts with first to the line that starts with last, both included"""
    i = src.index('\n' + first) + 1
    j = src.index('\n' + last, i) + 1
    return src[i:src.index('\n', j)]


def method(src, head):
    """The text of the method that starts with head, to its closing brace at the same indent"""
    i = src.index('\n    ' + head) + 1
    return src[i:src.index('\n    }\n', i) + 6]


def screen_parts(src):
    """The cut code of GameActivity.java, for HARNESS"""
    setup = method(src, 'private void hostSetup() {')
    setup = setup[setup.index('        usbPads.start();\n') + len('        usbPads.start();\n'):setup.index('        audio = (AudioManager) getSystemService(')]
    heads = ('private void attach() {', 'private void unpause() {', '@Override protected void onStart() {', '@Override protected void onResume() {',
             '@Override protected void onPause() {', '@Override protected void onStop() {')
    return {'setup': setup,
            'hold': between(method(src, 'private boolean readinessHold('), '        final boolean[] answered = ', '        return true;'),
            'end': between(src, '            input = Native.hasInput();', '            ui.postDelayed(this::fpsTick, 500);'),
            'methods': '\n'.join(method(src, h) for h in heads)}


def screen_calls(tmp, source=GAME):
    """The harness's lines: per case the calls the host got and the looks"""
    files = {'dev/peanuts/app/ScreenHarness.java': HARNESS % screen_parts(source.read_text(encoding='utf-8')), **STUBS}
    for rel, text in files.items():
        f = Path(tmp) / 'src' / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding='utf-8')
    out = Path(tmp) / 'classes'
    done = subprocess.run(['javac', '-encoding', 'UTF-8', '-d', str(out), str(NX / 'AudioFocus.java'), *(str(Path(tmp) / 'src' / r) for r in files)],
                          capture_output=True, text=True)
    if done.returncode:
        raise AssertionError('the cut code does not compile over the stand-ins of this test:\n' + done.stderr)
    done = subprocess.run(['java', '-cp', str(out), 'dev.peanuts.app.ScreenHarness'], capture_output=True, text=True, timeout=300)
    if done.returncode:
        raise AssertionError(done.stdout + done.stderr)
    return done.stdout


def host_answers(tmp, calls, cc, flags=()):
    """{case.when:Paused?: how the game is}, from the host's own lifecycle code given the harness's lines"""
    src = INPUT.read_text(encoding='utf-8')
    i = src.index('\n// ---- Lifecycle ----\n')
    end = src.index('\n}\n', src.index('\nint nxhost_paused(void) {', i)) + 3
    c, exe = Path(tmp) / 'host.c', Path(tmp) / 'host'
    c.write_text(HOST.replace('\nLIFECYCLE\n', src[i:end]), encoding='utf-8')
    done = subprocess.run([cc, '-std=gnu11', '-g', *flags, str(c), '-o', str(exe), '-lpthread'], capture_output=True, text=True)
    if done.returncode:
        raise AssertionError('the lifecycle section does not compile over the stand-ins of this test:\n' + done.stderr)
    done = subprocess.run([str(exe)], input=calls, capture_output=True, text=True, timeout=300)
    if done.returncode:
        raise AssertionError(done.stdout + done.stderr)
    return dict(line.split(' ', 1) for line in done.stdout.splitlines())


CC = os.environ.get('CC') or shutil.which('cc') or shutil.which('clang') or shutil.which('gcc')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'needs a JDK')
@unittest.skipUnless(CC, 'needs a C compiler')
class StartWhileStopped(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            cls.calls = screen_calls(tmp)
            cls.game = host_answers(tmp, cls.calls, CC)

    def check(self, case, **looks):
        got = {k: v for k, v in self.game.items() if k.startswith(case + '.')}
        want = {f'{case}.{when}:{"Paused" if paused else ""}': how for when, (how, paused) in looks.items()}
        self.assertEqual(got, want, 'the calls: ' + next(c for c in self.calls.splitlines() if c.startswith(case + ' ')))

    def test_home_while_the_check_runs(self):
        """The game that starts behind the home screen is suspended, and the return is the one from any trip to the background"""
        self.check('pause_on_return.home_in_check', away=(AWAY, False), back=(AWAY, True), tapped=(FRONT, False))
        self.check('no_pause_on_return.home_in_check', away=(AWAY, False), back=(FRONT, False), tapped=(FRONT, False))
        self.check('no_answer_in_8_s', away=(AWAY, False))

    def test_no_pause_on_return_where_there_is_none(self):
        """A start with no_pause and a local room are not paused on the return, but are suspended while away"""
        self.check('started_with_no_pause', away=(AWAY, False), back=(FRONT, False))
        self.check('local_room', away=(AWAY, False), back=(FRONT, False))

    def test_a_build_goes_on_with_the_screen_off(self):
        """The start in which a build collects a game's shaders is not the player's game: its shaders come also when the screen went off before it started"""
        self.check('preparation_boot', away=(FRONT, False), back=(FRONT, False))

    def test_back_before_the_check_answers(self):
        """The game starts on the screen and runs, with no Paused over a game that was never left; the next Home is an ordinary one"""
        self.check('pause_on_return.home_and_back_in_check', started=(FRONT, False), away=(AWAY, False), back=(AWAY, True))
        self.check('no_pause_on_return.home_and_back_in_check', started=(FRONT, False), away=(AWAY, False), back=(FRONT, False))

    def test_the_screen_is_made_again_on_the_return(self):
        """Android destroyed the stopped screen: the new one takes the game over as after any trip to the background"""
        self.check('pause_on_return.screen_destroyed_in_check', away=(AWAY, False), back=(AWAY, True), tapped=(FRONT, False))
        self.check('no_pause_on_return.screen_destroyed_in_check', away=(AWAY, False), back=(FRONT, False), tapped=(FRONT, False))

    def test_the_other_starts_are_as_before(self):
        self.check('pause_on_return.home_after_start', started=(FRONT, False), away=(AWAY, False), back=(AWAY, True), tapped=(FRONT, False))
        self.check('no_pause_on_return.home_after_start', started=(FRONT, False), away=(AWAY, False), back=(FRONT, False), tapped=(FRONT, False))
        self.check('covered_not_stopped', covered=(FRONT, False), back=(FRONT, False))   # in view beside or under another window: it runs


if __name__ == '__main__':
    unittest.main()
