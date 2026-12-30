"""Swap screens: the launcher's page is back on the second screen once the game there has ended, however it ended. The in-game Stop, a restart and a crash end the
game's process at once, so the launcher gets no word of the end. The real BottomScreen, GameReturn and InternalBroadcast run here on the JVM, with the real
Companion.tell for what a game does say, against a small stand-in of Android: a clock, two displays, the app's processes and Home's lifecycle. Skipped without a JDK."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
JAVA = REPO / 'app/src/main/java/dev/peanuts'
REAL = ['ui/BottomScreen.java', 'GameReturn.java', 'InternalBroadcast.java', 'ctl/ExitRecord.java', 'launch/PlayLedger.java']


def companion():
    """Companion.STATE and Companion.tell as they are, in a class of their own"""
    src = (JAVA / 'companion/Companion.java').read_text(encoding='utf-8')
    tell = src[src.index('    public static final String STATE = '):src.index('    /** Until decide()')]
    return ('package dev.peanuts.companion;\nimport android.app.Activity;\nimport android.view.Display;\npublic final class Companion {\n    public static final String TAG = "peanuts";\n'
            + tell + '    public static void say(android.content.Context c, String state) { tell(c, state); }\n}\n')


STAND_INS = {
    'android/content/Context.java': '''package android.content;
public class Context {
    public static final String DISPLAY_SERVICE = "display";
    public static final int MODE_PRIVATE = 0, RECEIVER_NOT_EXPORTED = 4;
    public Object getSystemService(String n) { return android.hardware.display.DisplayManager.the; }
    public <T> T getSystemService(Class<T> c) { return c.cast(new android.app.ActivityManager()); }
    public SharedPreferences getSharedPreferences(String n, int mode) { throw new AssertionError("not asked for here"); }
    public java.io.File getFilesDir() { throw new AssertionError("not asked for here"); }
    public String getPackageName() { return "app"; }
    public Context getApplicationContext() { return this; }
    static final java.util.Map<String, BroadcastReceiver> RECEIVERS = new java.util.HashMap<>();
    public Intent registerReceiver(BroadcastReceiver r, IntentFilter f, int flags) { RECEIVERS.put(f.action, r); return null; }
    public Intent registerReceiver(BroadcastReceiver r, IntentFilter f, String permission, android.os.Handler h) { throw new AssertionError("Android 12's call"); }
    /** to the launcher's process, on its main thread */
    public void sendBroadcast(Intent i) { new android.os.Handler(null).post(() -> RECEIVERS.get(i.action).onReceive(this, i)); }
}''',
    'android/content/BroadcastReceiver.java': 'package android.content;\npublic abstract class BroadcastReceiver { public abstract void onReceive(Context c, Intent i); }',
    'android/content/IntentFilter.java': 'package android.content;\npublic class IntentFilter { final String action; public IntentFilter(String a) { action = a; } }',
    'android/content/SharedPreferences.java': '''package android.content;
public interface SharedPreferences {
    String getString(String k, String d);
    int getInt(String k, int d);
    Editor edit();
    interface Editor { Editor putString(String k, String v); Editor putInt(String k, int v); void apply(); }
}''',
    'android/content/Intent.java': '''package android.content;
public class Intent {
    public static final String ACTION_MAIN = "main", CATEGORY_LAUNCHER = "launcher";
    final String action;
    final java.util.Map<String, Object> extras = new java.util.HashMap<>();
    public Intent() { this(null); }
    public Intent(String a) { action = a; }
    public Intent setPackage(String p) { return this; }
    public Intent setClassName(Context c, String n) { return this; }
    public Intent putExtra(String k, String v) { extras.put(k, v); return this; }
    public Intent putExtra(String k, int v) { extras.put(k, v); return this; }
    public String getStringExtra(String k) { return (String) extras.get(k); }
    public int getIntExtra(String k, int d) { return extras.containsKey(k) ? (Integer) extras.get(k) : d; }
    public boolean getBooleanExtra(String k, boolean d) { return extras.containsKey(k) ? (Boolean) extras.get(k) : d; }
    public String getAction() { return action; }
    public boolean hasCategory(String c) { return false; }
    public android.os.Bundle getExtras() { return null; }
}''',
    'android/app/Activity.java': '''package android.app;
public class Activity extends android.content.Context {
    public android.view.Display display;
    private final android.view.Window window = new android.view.Window();
    public android.view.Display getDisplay() { return display; }
    public android.view.Window getWindow() { return window; }
    public Application getApplication() { return Application.the; }
    public boolean hasWindowFocus() { return true; }
    public boolean isFinishing() { return false; }
    public boolean isDestroyed() { return false; }
    public void startActivity(android.content.Intent i) { throw new AssertionError("not asked for here"); }
}''',
    'android/app/Application.java': '''package android.app;
public class Application extends android.content.Context {
    public static final Application the = new Application();
    public ActivityLifecycleCallbacks life;
    public void registerActivityLifecycleCallbacks(ActivityLifecycleCallbacks c) { life = c; }
    public interface ActivityLifecycleCallbacks {
        void onActivityCreated(Activity a, android.os.Bundle b);
        void onActivityStarted(Activity a);
        void onActivityResumed(Activity a);
        void onActivityPaused(Activity a);
        void onActivityStopped(Activity a);
        void onActivitySaveInstanceState(Activity a, android.os.Bundle b);
        void onActivityDestroyed(Activity a);
    }
}''',
    'android/app/ActivityManager.java': '''package android.app;
public class ActivityManager {
    public static class RunningAppProcessInfo { public String processName; public int pid; }
    /** the app's own processes that run now */
    public java.util.List<RunningAppProcessInfo> getRunningAppProcesses() {
        java.util.List<RunningAppProcessInfo> l = new java.util.ArrayList<>();
        dev.peanuts.ui.Phone.processes.forEach((pid, name) -> { RunningAppProcessInfo p = new RunningAppProcessInfo(); p.pid = pid; p.processName = name; l.add(p); });
        return l;
    }
}''',
    'android/graphics/Bitmap.java': 'package android.graphics;\npublic class Bitmap {}',
    'android/graphics/drawable/Drawable.java': 'package android.graphics.drawable;\npublic class Drawable {}',
    'android/hardware/display/DisplayManager.java': '''package android.hardware.display;
public class DisplayManager {
    public static final DisplayManager the = new DisplayManager();
    public interface DisplayListener { void onDisplayAdded(int id); void onDisplayRemoved(int id); void onDisplayChanged(int id); }
    public void registerDisplayListener(DisplayListener l, android.os.Handler h) {}
    public void unregisterDisplayListener(DisplayListener l) {}
}''',
    'android/os/Build.java': 'package android.os;\npublic class Build { public static class VERSION { public static int SDK_INT = 34; } }',
    'android/os/Bundle.java': 'package android.os;\npublic class Bundle { public boolean isEmpty() { return true; } }',
    'android/os/Looper.java': 'package android.os;\npublic class Looper { public static Looper getMainLooper() { return null; } }',
    'android/os/SystemClock.java': 'package android.os;\npublic class SystemClock { public static long uptimeMillis() { return Handler.now; } }',
    'android/os/Handler.java': '''package android.os;
/** The launcher's main thread, and the clock: what is posted runs in the order of its time */
public class Handler {
    public static long now;
    private static final class Post { final long at; final Runnable r; Post(long at, Runnable r) { this.at = at; this.r = r; } }
    private static final java.util.List<Post> posts = new java.util.ArrayList<>();
    public Handler(Looper l) {}
    public boolean post(Runnable r) { return postDelayed(r, 0); }
    public boolean postDelayed(Runnable r, long ms) { posts.add(new Post(now + ms, r)); return true; }
    public void removeCallbacks(Runnable r) { posts.removeIf(p -> p.r == r); }
    public static void run(long ms) {
        for (long end = now + ms; ; ) {
            Post next = null;
            for (Post p : posts) if (p.at <= end && (next == null || p.at < next.at)) next = p;
            if (next == null) { now = end; return; }
            posts.remove(next);
            now = Math.max(now, next.at);
            next.r.run();
        }
    }
}''',
    'android/util/Log.java': '''package android.util;
public class Log {
    public static int i(String t, String m) { return 0; }
    public static int w(String t, String m) { return 0; }
}''',
    'android/view/Display.java': '''package android.view;
public class Display {
    public static final int INVALID_DISPLAY = -1, DEFAULT_DISPLAY = 0, STATE_OFF = 1, STATE_ON = 2;
    private final int id;
    public Display(int id) { this.id = id; }
    public int getDisplayId() { return id; }
    public boolean isValid() { return true; }
    public int getState() { return STATE_ON; }
}''',
    'android/view/View.java': 'package android.view;\npublic class View { public ViewTreeObserver getViewTreeObserver() { return new ViewTreeObserver(); } }',
    'android/view/ViewTreeObserver.java': '''package android.view;
public class ViewTreeObserver {
    public interface OnWindowFocusChangeListener { void onWindowFocusChanged(boolean f); }
    public void addOnWindowFocusChangeListener(OnWindowFocusChangeListener l) {}
}''',
    'android/view/Window.java': 'package android.view;\npublic class Window { public View getDecorView() { return new View(); } }',
    'dev/peanuts/app/R.java': 'package dev.peanuts.app;\npublic class R { public static class color { public static final int pn_accent = 1, pn_bg = 2; } }',
    'dev/peanuts/app/MainActivity.java': 'package dev.peanuts.app;\npublic class MainActivity extends android.app.Activity {}',
    'dev/peanuts/PeanutsPrefs.java': 'package dev.peanuts;\npublic class PeanutsPrefs { public static boolean bottomScreen(android.content.Context c) { return true; } }',
    'dev/peanuts/mods/CheatsPage.java': 'package dev.peanuts.mods;\npublic class CheatsPage { public static void left() {} }',
    'dev/peanuts/screens/Screens.java': '''package dev.peanuts.screens;
import android.view.Display;
public class Screens {
    public static Display deviceScreen(android.content.Context c, android.hardware.display.DisplayManager m, int own) { return own == 4 ? null : dev.peanuts.ui.Phone.BOTTOM; }
    public static void log(android.content.Context c, String why) {}
    public static boolean startOn(android.app.Activity a, android.content.Intent i, int id) { throw new AssertionError("not asked for here"); }
}''',
    'dev/peanuts/ui/AppScreens.java': '''package dev.peanuts.ui;
class AppScreens {
    static final String STATE = "page";
    static boolean isPage(android.app.Activity a) { return false; }
    static String key(android.app.Activity a) { return ""; }
}''',
    'dev/peanuts/ui/BackgroundFlow.java': '''package dev.peanuts.ui;
class BackgroundFlow { static void field(android.view.Display t, android.view.Display b) {} static void clear() {} static void stale() {} }''',
    'dev/peanuts/ui/BottomPanel.java': '''package dev.peanuts.ui;
import android.content.Context;
import android.graphics.Bitmap;
/** The launcher's page on the second display: only whether it shows */
class BottomPanel {
    static final int EXPLAIN = 1, VIEW = 2, BUILD = 3;
    static class KeyGlyph extends android.graphics.drawable.Drawable { KeyGlyph(Context c, String key, int a, int b, int dp) {} }
    private final android.view.Display display;
    private boolean shown;
    BottomPanel(android.app.Activity a, android.view.Display d) { display = d; }
    android.view.Display getDisplay() { return display; }
    boolean isShowing() { return shown; }
    void show() { shown = true; Phone.page(true); }
    void hide() { shown = false; Phone.page(false); }
    void dismiss() { hide(); }
    void setOnDismissListener(java.util.function.Consumer<Object> l) {}
    void fadeOut(Runnable end) { end.run(); }
    void appear() {}
    int page() { return 0; }
    boolean fits() { return true; }
    void dim(boolean on) {}
    void setPad(boolean on) {}
    void setActive(boolean on) {}
    void icon(String id, Bitmap b) {}
    void showLogo(boolean hint) {}
    void showCard(BottomScreen.Card c) {}
    void showBuild(BottomScreen.BuildInfo b) {}
    void updateBuild(BottomScreen.BuildInfo b) {}
    void showExplain(BottomScreen.Explain e) {}
    void showLaunch(String id, String name, Bitmap icon, String text) {}
}''',
    'dev/peanuts/ui/CardRooms.java': 'package dev.peanuts.ui;\nclass CardRooms { static void browse(android.content.Context c, String id, Runnable r) {} }',
    'dev/peanuts/ui/Cracked.java': '''package dev.peanuts.ui;
public class Cracked { static void settle(android.app.Activity a) {} public static void starting(android.content.Context c, String id) {} }''',
    'dev/peanuts/ui/GameArt.java': 'package dev.peanuts.ui;\nclass GameArt { static void focus(String id) {} }',
    'dev/peanuts/ui/GamePage.java': 'package dev.peanuts.ui;\nclass GamePage { static void left() {} }',
    'dev/peanuts/ui/Library.java': '''package dev.peanuts.ui;
/** Home's covers: drawn for one screen or for two, as the last call found it */
class Library { static boolean two; static void screensChanged() { two = BottomScreen.twoScreens(Phone.home); } }''',
    'dev/peanuts/ui/Pads.java': '''package dev.peanuts.ui;
class Pads { static boolean connected(android.content.Context c) { return true; } static void watch(android.content.Context c, Runnable r) {} }''',
    'dev/peanuts/ui/PUi.java': 'package dev.peanuts.ui;\nclass PUi { static int col(android.content.Context c, int id) { return id; } }',
    'dev/peanuts/ui/SettingsPage.java': 'package dev.peanuts.ui;\nclass SettingsPage { static void homeBuilt() {} }',
    'dev/peanuts/ui/Phone.java': '''package dev.peanuts.ui;
import android.app.Activity;
import android.os.Handler;
import android.view.Display;
import dev.peanuts.companion.Companion;
/** A handheld with two screens, Swap screens on: Home on the top one, games on the bottom one */
public class Phone {
    static final Display TOP = new Display(0);
    public static final Display BOTTOM = new Display(4);
    public static final java.util.Map<Integer, String> processes = new java.util.TreeMap<>();
    static final Activity home = new dev.peanuts.app.MainActivity();
    static final long NEVER = 10 * 60 * 1000;
    static boolean shows, over;   // the launcher's page shows on the bottom screen; it was there while a game that had said where it is ran there
    static Activity game;
    static int pids = 100;
    static boolean said;

    static void page(boolean on) { shows = on; over |= on && said && game != null; }

    /** Home comes to the front of the top screen, or something covers it. It stays started while a game runs on the other screen only */
    static void front(boolean on) {
        android.app.Application.ActivityLifecycleCallbacks l = home.getApplication().life;
        if (on) { l.onActivityStarted(home); l.onActivityResumed(home); } else { l.onActivityPaused(home); l.onActivityStopped(home); }
    }

    static void starts(Display on) {
        processes.put(++pids, "app:game");
        game = new Activity();
        game.display = on;
        said = false;
    }

    static void says(String state) { Companion.say(game, state); said = true; Handler.run(0); over = false; }

    /** Stop the game, a restart's first half, a crash, a kill: the process is gone, and with it everything it would have said */
    static void dies() { processes.values().remove("app:game"); game = null; }

    /** Play on Home; companion: it covers Home on the top screen */
    static void play(boolean companion) {
        BottomScreen.launching("0100000000001000", "A game", null, true);
        Handler.run(100);
        starts(BOTTOM);
        Handler.run(700);
        says("free");
        if (companion) front(false);
        says(companion ? "shown" : "none");
        Handler.run(60000);
        say("in_game", shows ? "page" : "game");
    }

    static void say(String key, Object value) { System.out.println(key + "=" + value); }

    /** The time until the launcher's page is on the bottom screen, and how Home is drawn then */
    static void back(String key) {
        long from = Handler.now;
        Handler.run(0);
        while (!shows && Handler.now - from < NEVER) Handler.run(50);
        Handler.run(0);
        say(key, shows ? Handler.now - from + " ms" : "never");
        say(key + "_home_for", Library.two ? "two screens" : "one screen");
    }

    public static void main(String[] a) {
        processes.put(1, "app");
        home.display = TOP;
        BottomScreen.home(home, () -> {});
        front(true);
        Handler.run(6000);
        say("before", shows ? "page" : "empty");
        boolean companion = a[1].equals("companion");
        play(companion);
        switch (a[0]) {
            case "told":   // the game's screen is closed before its process ends, so it says so
                says("stopped");
                dies();
                if (companion) front(true);
                back("back");
                break;
            case "dies":   // Stop the game in the game menu, a crash, a kill
                dies();
                if (companion) front(true);
                back("back");
                break;
            case "slow":   // Android takes the crashed game's screens away first, its process ends 3 s later
                if (companion) front(true);
                Handler.run(3000);
                say("while_it_ends", shows ? "page" : "game");
                dies();
                back("back");
                break;
            case "restart":   // the Mods tab's restart: the process ends, the next one starts 0.8 s later on the same screen
            case "at_once":   // the next one has started and told where it is before the launcher looks again
                dies();
                if (companion) front(true);
                Handler.run(a[0].equals("restart") ? 800 : 20);
                starts(BOTTOM);
                Handler.run(a[0].equals("restart") ? 700 : 20);
                says("free");
                if (companion) front(false);
                says(companion ? "shown" : "none");
                for (int i = 0; i < 600; i++) Handler.run(1000);
                say("next_game", shows || over ? "page over the game" : "game");
                dies();
                if (companion) front(true);
                back("back");
                break;
            case "runs":   // ten minutes of play; Home leaves the front and comes back
                for (int i = 0; i < 600; i++) { Handler.run(1000); if (i == 300) front(false); if (i == 400) front(true); }
                say("ten_minutes", shows || over ? "page over the game" : "game");
                break;
            default: throw new AssertionError(a[0]);
        }
    }
}''',
}


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class GameEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='game_end_')
        cls.addClassCleanup(cls.tmp.cleanup)
        src, cls.out = Path(cls.tmp.name) / 'src', Path(cls.tmp.name) / 'out'
        files = {**STAND_INS, 'dev/peanuts/companion/Companion.java': companion()}
        for name, text in files.items():
            (src / name).parent.mkdir(parents=True, exist_ok=True)
            (src / name).write_text(text, encoding='utf-8')
        r = subprocess.run(['javac', '-encoding', 'UTF-8', '-nowarn', '-d', str(cls.out), *(str(src / n) for n in files), *(str(JAVA / n) for n in REAL)],
                           capture_output=True, text=True)
        if r.returncode:
            raise AssertionError(r.stdout + r.stderr)

    def phone(self, what, top):
        """top: what the top screen shows beside the game, its companion or Home"""
        r = subprocess.run(['java', '-Xshare:auto', '-cp', str(self.out), 'dev.peanuts.ui.Phone', what, top], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        got = dict(line.split('=', 1) for line in r.stdout.splitlines())
        self.assertEqual((got.pop('before'), got.pop('in_game')), ('page', 'game'), 'the page before Play, the game alone while it runs')
        return got

    def ends(self, what, top, within, **also):
        with self.subTest(what, top=top):
            got = self.phone(what, top)
            back = got.pop('back')
            if back == 'never':
                self.fail('ten minutes after the game ended the bottom screen is still empty, and Home is drawn for ' + got['back_home_for'])
            self.assertLessEqual(int(back.split()[0]), within)
            self.assertEqual(got, {'back_home_for': 'two screens', **also})

    def test_a_game_that_says_it_stops(self):
        self.ends('told', 'companion', 0)
        self.ends('told', 'home', 0)

    def test_stop_or_a_crash_ends_the_process_without_a_word(self):
        self.ends('dies', 'companion', 0)
        self.ends('dies', 'home', 1000)

    def test_a_crashed_process_that_takes_a_while_to_end(self):
        self.ends('slow', 'companion', 1000, while_it_ends='game')

    def test_a_restarted_game_keeps_its_screen_and_gives_it_back(self):
        for what in ('restart', 'at_once'):
            self.ends(what, 'companion', 0, next_game='game')
            self.ends(what, 'home', 1000, next_game='game')

    def test_a_running_game_keeps_its_screen(self):
        self.assertEqual(self.phone('runs', 'home'), {'ten_minutes': 'game'})


if __name__ == '__main__':
    unittest.main()
