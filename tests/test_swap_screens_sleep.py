"""Swap screens and a second screen that goes away (GitHub issue #1568). In sleep Android loses a clip-on screen, moves the game to the built-in one, and the screen
comes back seconds after the wake as a new display. The real Companion, ScreenPlace, Screens and ScreenRole run here on the JVM against a small stand-in of Android:
its displays, the game's task that moves between them (its screen made again on the way or not, as the two screens' touch input differs or not), a clock, and the
windows on each display. Skipped without a JDK."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
JAVA = REPO / 'app/src/main/java/dev/peanuts'
REAL = ['companion/Companion.java', 'companion/ScreenPlace.java', 'companion/ScreenTurn.java', 'screens/Screens.java', 'screens/ScreenRole.java']

STAND_INS = {
    'android/content/Context.java': '''package android.content;
public class Context {
    public static final String DISPLAY_SERVICE = "display";
    public Object getSystemService(String n) { return android.hardware.display.DisplayManager.the; }
    @SuppressWarnings("unchecked") public <T> T getSystemService(Class<T> c) {
        return (T) (c == android.app.ActivityManager.class ? new android.app.ActivityManager() : (Object) android.hardware.display.DisplayManager.the);
    }
    public void sendBroadcast(Intent i) { test.Phone.told = (Integer) i.extras.get("game_display"); }
    public String getPackageName() { return "app"; }
    public Context getApplicationContext() { return this; }
}''',
    'android/content/Intent.java': '''package android.content;
public class Intent {
    public static final int FLAG_ACTIVITY_NEW_TASK = 1, FLAG_ACTIVITY_REORDER_TO_FRONT = 2, FLAG_ACTIVITY_NO_ANIMATION = 4;
    public final java.util.Map<String, Object> extras = new java.util.HashMap<>();
    public Class<?> of;
    public int flags;
    public Intent(String action) {}
    public Intent(Context c, Class<?> of) { this.of = of; }
    public Intent(Intent i) { of = i.of; flags = i.flags; extras.putAll(i.extras); }
    public Intent addFlags(int f) { flags |= f; return this; }
    public Intent setPackage(String p) { return this; }
    public Intent putExtra(String k, String v) { extras.put(k, v); return this; }
    public Intent putExtra(String k, int v) { extras.put(k, v); return this; }
    public Intent putExtra(String k, boolean v) { extras.put(k, v); return this; }
    public String getStringExtra(String k) { return (String) extras.get(k); }
    public boolean getBooleanExtra(String k, boolean d) { return extras.containsKey(k) ? (Boolean) extras.get(k) : d; }
}''',
    'android/content/res/Resources.java': '''package android.content.res;
public class Resources {
    public static Resources getSystem() { return new Resources(); }
    public int getIdentifier(String a, String b, String c) { return 1; }
    public boolean getBoolean(int id) { return true; }
}''',
    'android/app/Activity.java': '''package android.app;
public class Activity extends android.content.Context {
    public android.view.Display display;
    public android.content.Intent intent;
    public boolean root, destroyed;
    public android.view.Display getDisplay() { return display; }
    public android.content.Intent getIntent() { return intent; }
    public boolean isFinishing() { return false; }
    public boolean isDestroyed() { return destroyed; }
    public boolean isTaskRoot() { return root; }
    public void startActivity(android.content.Intent i) { test.Phone.start(i, display.getDisplayId()); }
    public void startActivity(android.content.Intent i, android.os.Bundle b) { test.Phone.start(i, b.display); }
    public boolean dispatchKeyEvent(android.view.KeyEvent e) { return true; }
    public boolean dispatchGenericMotionEvent(android.view.MotionEvent e) { return true; }
    public void onBackPressed() {}
}''',
    'android/app/ActivityManager.java': '''package android.app;
public class ActivityManager { public boolean isActivityStartAllowedOnDisplay(android.content.Context c, int id, android.content.Intent i) { return true; } }''',
    'android/app/ActivityOptions.java': '''package android.app;
public class ActivityOptions {
    private final android.os.Bundle b = new android.os.Bundle();
    public static ActivityOptions makeBasic() { return new ActivityOptions(); }
    public ActivityOptions setLaunchDisplayId(int id) { b.display = id; return this; }
    public android.os.Bundle toBundle() { return b; }
}''',
    'android/hardware/display/DeviceProductInfo.java': '''package android.hardware.display;
public class DeviceProductInfo { public String getManufacturerPnpId() { return "CLP"; } public String getName() { return "clip-on"; } }''',
    'android/hardware/display/DisplayManager.java': '''package android.hardware.display;
import android.view.Display;
public class DisplayManager {
    public static final String DISPLAY_CATEGORY_PRESENTATION = "presentation";
    public static final DisplayManager the = new DisplayManager();
    public interface DisplayListener { void onDisplayAdded(int id); void onDisplayRemoved(int id); void onDisplayChanged(int id); }
    public final java.util.Map<Integer, Display> displays = new java.util.TreeMap<>();
    public final java.util.List<DisplayListener> listeners = new java.util.ArrayList<>();
    public Display getDisplay(int id) { return displays.get(id); }
    public Display[] getDisplays() { return displays.values().toArray(new Display[0]); }
    public Display[] getDisplays(String category) { return displays.values().stream().filter(d -> d.getDisplayId() != 0).toArray(Display[]::new); }
    public void registerDisplayListener(DisplayListener l, android.os.Handler h) { listeners.add(l); }
    public void unregisterDisplayListener(DisplayListener l) { listeners.remove(l); }
}''',
    'android/os/Build.java': '''package android.os;
public class Build { public static final String HARDWARE = "qcom", FINGERPRINT = "x"; public static class VERSION { public static final int SDK_INT = 33; } }''',
    'android/os/Bundle.java': 'package android.os; public class Bundle { public int display; }',
    'android/os/Looper.java': 'package android.os; public class Looper { public static Looper getMainLooper() { return null; } }',
    'android/os/SystemClock.java': '''package android.os;
public class SystemClock { public static long now = 1000; public static long uptimeMillis() { return now; } public static long elapsedRealtime() { return now; } }''',
    'android/os/Handler.java': '''package android.os;
public class Handler {
    private static final class Due { long at; Runnable r; Handler h; }
    private static final java.util.List<Due> due = new java.util.ArrayList<>();
    public Handler(Looper l) {}
    public boolean postDelayed(Runnable r, long ms) { Due d = new Due(); d.at = SystemClock.now + ms; d.r = r; d.h = this; due.add(d); return true; }
    public void removeCallbacks(Runnable r) { due.removeIf(d -> d.h == this && d.r == r); }
    public void removeCallbacksAndMessages(Object token) { due.removeIf(d -> d.h == this); }
    /** The main thread for ms */
    public static void run(long ms) {
        long end = SystemClock.now + ms;
        while (true) {
            Due next = null;
            for (Due d : due) if (d.at <= end && (next == null || d.at < next.at)) next = d;
            if (next == null) break;
            due.remove(next);
            SystemClock.now = Math.max(SystemClock.now, next.at);
            next.r.run();
        }
        SystemClock.now = end;
    }
}''',
    'android/util/Log.java': '''package android.util;
public class Log {
    public static int i(String t, String m) { System.err.println(android.os.SystemClock.now + " " + m); return 0; }
    public static int w(String t, String m) { return i(t, m); }
    public static int w(String t, String m, Throwable e) { return i(t, m + " " + e); }
}''',
    'android/util/DisplayMetrics.java': 'package android.util; public class DisplayMetrics { public int widthPixels, heightPixels; public float xdpi, ydpi; }',
    'android/view/KeyEvent.java': 'package android.view; public class KeyEvent {}',
    'android/view/MotionEvent.java': 'package android.view; public class MotionEvent {}',
    'android/view/WindowManager.java': '''package android.view;
public class WindowManager { public static class InvalidDisplayException extends RuntimeException { private static final long serialVersionUID = 1; } }''',
    'android/view/Display.java': '''package android.view;
public class Display {
    public static final int INVALID_DISPLAY = -1, DEFAULT_DISPLAY = 0, STATE_OFF = 1, FLAG_PRIVATE = 4, FLAG_PRESENTATION = 8;
    private final int id;
    public boolean valid = true;
    public Display(int id) { this.id = id; }
    public int getDisplayId() { return id; }
    public boolean isValid() { return valid; }
    public int getState() { return 2; }
    public int getFlags() { return id == 0 ? 0 : FLAG_PRESENTATION; }
    public int getType() { return id == 0 ? 1 : id == 9 ? 3 : 2; }   // built in, a wireless TV, on a cable
    public String getName() { return id == 0 ? "Built-in Screen" : "Clip-on"; }
    public android.hardware.display.DeviceProductInfo getDeviceProductInfo() { return new android.hardware.display.DeviceProductInfo(); }
    public void getRealMetrics(android.util.DisplayMetrics m) { m.widthPixels = id == 0 ? 1240 : 1920; m.heightPixels = 1080; m.xdpi = m.ydpi = 400; }
    public Mode getMode() { return new Mode(); }
    public static class Mode { public float getRefreshRate() { return 60; } }
}''',
    'dev/peanuts/Bridge.java': '''package dev.peanuts;
public class Bridge { public static final int RT_PENDING = 0, RT_LOADED = 1, RT_NONE = 2, RT_FAILED = 3; public static int state; public static int rtStateSafe() { return state; } public static void present(boolean on) {} }''',
    'dev/peanuts/GameHold.java': 'package dev.peanuts; public class GameHold { public static void start(android.content.Context c, String n) {} public static void stop(android.content.Context c) {} }',
    'dev/peanuts/GameReturn.java': 'package dev.peanuts; public class GameReturn { public static int display = -1; public static void startedOn(android.content.Context c, int id) { display = id; } }',
    'dev/peanuts/PeanutsPrefs.java': '''package dev.peanuts;
import android.content.Context;
public class PeanutsPrefs {
    public static boolean swap;
    public static boolean swapScreens(Context c) { return swap; }
    public static boolean tv;
    public static boolean tvPlay(Context c) { return tv; }
    public static boolean tvCompanion(Context c) { return false; }
    public static boolean bottomScreen(Context c) { return true; }
    public static boolean bottomScreenInGames(Context c) { return true; }
    public static boolean developerReadout(Context c) { return false; }
}''',
    'dev/peanuts/pack/PackUpgrade.java': 'package dev.peanuts.pack; public class PackUpgrade { public static void atGameStart(android.app.Activity a) {} }',
    'dev/peanuts/settings/CompanionSection.java': '''package dev.peanuts.settings;
public class CompanionSection { public static final String OFF = "off"; public static String secondScreen(android.content.Context c, String id) { return "on"; } public static Object packageFor(java.io.File dir, String id) { return null; } }''',
    'dev/peanuts/screens/TvPicture.java': 'package dev.peanuts.screens; public class TvPicture { public static void fit(android.app.Activity a) {} }',
    'dev/peanuts/ui/LaunchLift.java': 'package dev.peanuts.ui; public class LaunchLift { public static boolean go(android.app.Activity a, android.content.Intent i) { return false; } public static void cancel() {} public static void transition(android.app.Activity a) {} }',
    'dev/peanuts/users/WhoPlaysActivity.java': 'package dev.peanuts.users; public class WhoPlaysActivity { public static boolean ask(android.app.Activity a, android.content.Intent i) { return false; } }',
    'dev/peanuts/ui/GameScreen.java': '''package dev.peanuts.ui;
import android.view.Display;
public class GameScreen {
    public static final int LOADING = 0, PLAYING = 1;
    public static int on = -1;   // the display Peanuts' page is on
    private static int mode = -1;
    public static RuntimeException open(android.app.Activity g, Display d, String id, String n, int m) { on = d.getDisplayId(); mode = m; return null; }
    public static int mode() { return mode; }
    public static void away() {}
    public static void back() {}
    public static void close() { on = mode = -1; }
    public static void closeSoon() { close(); }
}''',
    'dev/peanuts/companion/CompanionBeside.java': '''package dev.peanuts.companion;
class CompanionBeside { static void update() {} static void stop() {} static boolean on() { return false; } }''',
    'dev/peanuts/companion/CompanionDialog.java': '''package dev.peanuts.companion;
class CompanionDialog { CompanionDialog(android.app.Activity a, String n) {} void setOnDismissListener(java.util.function.Consumer<Object> l) {} void show() {} void dismiss() {} }''',
    'dev/peanuts/companion/CompanionPresentation.java': '''package dev.peanuts.companion;
public class CompanionPresentation {
    public static CompanionPresentation up;
    private final android.view.Display d;
    CompanionPresentation(android.content.Context c, android.view.Display d, String n) { this.d = d; }
    void show() { up = this; }
    void hide() { if (up == this) up = null; }
    void dismiss() { hide(); }
    void refused() {}
    boolean isShowing() { return up == this; }
    public android.view.Display getDisplay() { return d; }
}''',
    'dev/peanuts/companion/CompanionScreen.java': '''package dev.peanuts.companion;
public class CompanionScreen extends android.app.Activity {
    static CompanionScreen current;
    /** Companion started it */
    public static void started(android.view.Display d) { if (!Companion.screenWanted()) return; current = new CompanionScreen(); current.display = d; }
    static boolean inFront() { return current != null; }
    static boolean onTop() { return false; }
    static void close() { current = null; }
    /** The companion's page is up on the built-in display */
    public static boolean page() { return current != null && Companion.screenPage(); }
}''',
    'test/GameActivity.java': 'package test; public class GameActivity extends android.app.Activity {}',
    'test/Phone.java': '''package test;
import android.content.Intent;
import android.hardware.display.DisplayManager;
import android.hardware.display.DisplayManager.DisplayListener;
import android.os.Handler;
import android.view.Display;
import dev.peanuts.Bridge;
import dev.peanuts.GameReturn;
import dev.peanuts.PeanutsPrefs;
import dev.peanuts.companion.Companion;
import dev.peanuts.companion.CompanionPresentation;
import dev.peanuts.companion.CompanionScreen;
import dev.peanuts.screens.Screens;
import dev.peanuts.ui.GameScreen;

/** A handheld whose second screen clips on: arguments, then "ok" or what is wrong */
public class Phone {
    static final DisplayManager dm = DisplayManager.the;
    static boolean again, companion, refuses;   // Android makes the game's screen again on another display; the game has a companion; Android ignores a move of the game
    static boolean asleep, pendingAgain;
    static GameActivity game;
    static int moves;
    public static int told = -1;   // the game's display as Home's bottom screen knows it

    /** Activity.startActivity */
    public static void start(Intent i, int display) {
        if (i.of == CompanionScreen.class) { CompanionScreen.started(dm.getDisplay(display)); return; }
        if (game == null) { make(i, dm.getDisplay(display), (i.flags & Intent.FLAG_ACTIVITY_NEW_TASK) != 0); return; }   // without a task of its own it shares Home's
        moves++;
        if (!refuses && game.display.getDisplayId() != display) move(dm.getDisplay(display));
    }

    static void make(Intent i, Display d, boolean root) {
        game = new GameActivity();
        game.intent = i; game.display = d; game.root = root;
        Companion.start(game, "Game");
    }

    static void move(Display d) {
        game.display = d;
        if (again) { if (asleep) pendingAgain = true; else remake(); }   // a stopped activity is made again when it is next visible
    }

    static void remake() {
        pendingAgain = false;
        GameActivity old = game;
        Companion.stop();
        old.destroyed = true;
        make(old.intent, old.display, old.root);
    }

    static void sleep() { asleep = true; Companion.away(); Handler.run(500); }
    static void wake() { asleep = false; if (pendingAgain) remake(); else Companion.back(game); Handler.run(2000); }

    static void gone(int id) {
        Display d = dm.displays.remove(id);
        d.valid = false;
        if (GameScreen.on == id) GameScreen.on = -1;
        boolean moved = game.display == d;
        if (moved && order.equals("move first")) move(dm.getDisplay(0));
        for (DisplayListener l : dm.listeners.toArray(new DisplayListener[0])) l.onDisplayRemoved(id);
        if (moved && order.equals("told first")) move(dm.getDisplay(0));   // Android moves its task to the built-in display
        Handler.run(2000);
    }

    static void came(int id) {
        dm.displays.put(id, new Display(id));
        for (DisplayListener l : dm.listeners.toArray(new DisplayListener[0])) l.onDisplayAdded(id);
        Handler.run(1000);
    }

    static String order = "told first";

    static void check(boolean ok, String what) {
        if (ok) return;
        System.out.println(what + ": the game is on display " + game.display.getDisplayId() + ", the companion on "
                + (CompanionScreen.page() ? "0" : CompanionPresentation.up != null ? "" + CompanionPresentation.up.getDisplay().getDisplayId() : "none") + ", Peanuts' page on " + GameScreen.on
                + ", Home was told " + told + ", moves " + moves);
        System.exit(1);
    }

    /** The game is on the second screen, its companion on the built-in one, and nothing of Peanuts' over the game */
    static void swapped(int id, String when) {
        check(game.display.getDisplayId() == id, when);
        check(CompanionPresentation.up == null && GameScreen.on != id, when + ", nothing over the game");
        check(CompanionScreen.page() == companion, when + ", the companion");
        check(told == id && GameReturn.display == id, when + ", Home and the app's icon know");
    }

    /** The game is on the built-in screen, its companion or Peanuts' page on the second one */
    static void plain(int id, String when) {
        check(game.display.getDisplayId() == 0, when);
        check(!CompanionScreen.page() && (companion ? CompanionPresentation.up != null && CompanionPresentation.up.getDisplay().getDisplayId() == id : GameScreen.on == id), when + ", the companion");
    }

    static void play(boolean swap, int... displays) {
        PeanutsPrefs.swap = swap;
        for (int id : displays) dm.displays.put(id, new Display(id));
        Bridge.state = companion ? Bridge.RT_LOADED : Bridge.RT_NONE;
        android.app.Activity launcher = new android.app.Activity();
        launcher.display = dm.getDisplay(0);
        Screens.startGame(launcher, new Intent(launcher, GameActivity.class).putExtra("title_id", "0100000000000001"));
        Handler.run(5000);
    }

    public static void main(String[] a) {
        again = a[1].equals("again");
        companion = a[2].equals("companion");
        order = a[3];
        switch (a[0]) {
            case "after": case "same":   // the screen is back after the game is in front again; as a new display, or with its old number
                play(true, 0, 4);
                swapped(4, "at the start");
                sleep(); gone(4); wake();
                check(game.display.getDisplayId() == 0, "Android moved the game");
                came(a[0].equals("same") ? 4 : 5); Handler.run(4000);
                swapped(a[0].equals("same") ? 4 : 5, "after the wake");
                check(moves == 1, "one move");
                sleep(); gone(a[0].equals("same") ? 4 : 5); wake(); came(6); Handler.run(4000);
                swapped(6, "after a second sleep");
                break;
            case "before":   // the screen is back before the game is
                play(true, 0, 4);
                sleep(); gone(4); came(5);
                check(moves == 0, "nothing is started from the background");
                wake(); Handler.run(4000);
                swapped(5, "after the wake");
                break;
            case "flicker":   // it goes again before the game got there
                play(true, 0, 4);
                sleep(); gone(4); wake(); refuses = true; came(5); refuses = false; gone(5); came(6); Handler.run(4000);
                swapped(6, "after the second try");
                break;
            case "refused":   // Android does not move the game: the companion takes the screen that came, once and for all
                play(true, 0, 4);
                sleep(); gone(4); wake(); refuses = true; came(5); Handler.run(4000);
                plain(5, "the move refused");
                check(moves == 1, "asked once");
                sleep(); wake(); remake(); Handler.run(4000);
                plain(5, "later");
                check(moves == 1, "not asked again");
                break;
            case "off":   // without Swap screens the game's place is the built-in screen
                play(false, 0, 4);
                plain(4, "at the start");
                sleep(); gone(4); wake(); came(5); Handler.run(4000);
                plain(5, "after the wake");
                check(moves == 0, "not moved");
                break;
            case "late":   // Swap screens on, but the second screen was not there at the start: from the next start
                play(true, 0);
                came(4); Handler.run(4000);
                plain(4, "a screen that came later");
                check(moves == 0, "not moved");
                break;
            case "tv":   // Play on the TV took the game meanwhile: it stays there
                play(true, 0, 4);
                PeanutsPrefs.tv = true;
                sleep(); gone(4); wake(); came(9); Handler.run(4000);
                check(game.display.getDisplayId() == 9, "on the TV");
                came(5); Handler.run(4000);
                check(game.display.getDisplayId() == 9 && moves == 1, "still on the TV");
                break;
            case "recents":   // Recents moved the game while its screen is there: back at once, as before
                play(true, 0, 4);
                if (again) break;   // Companion starts anew on the built-in screen then
                move(dm.getDisplay(0)); Companion.gameOnTop(game); Handler.run(4000);
                swapped(4, "after Recents");
                check(moves == 1, "one move");
                break;
            default: throw new AssertionError(a[0]);
        }
        System.out.println("ok");
    }
}''',
}


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class SleepAndWake(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='swap_')
        cls.addClassCleanup(cls.tmp.cleanup)
        src, cls.out = Path(cls.tmp.name) / 'src', Path(cls.tmp.name) / 'out'
        for name, text in STAND_INS.items():
            (src / name).parent.mkdir(parents=True, exist_ok=True)
            (src / name).write_text(text, encoding='utf-8')
        r = subprocess.run(['javac', '-encoding', 'UTF-8', '-nowarn', '-d', str(cls.out), *(str(src / n) for n in STAND_INS), *(str(JAVA / n) for n in REAL)],
                           capture_output=True, text=True)
        if r.returncode:
            raise AssertionError(r.stdout + r.stderr)

    def phone(self, what):
        for again in ('kept', 'again'):
            for companion in ('companion', 'none'):
                for order in ('told first', 'move first'):
                    with self.subTest(what, screen=again, companion=companion, order=order):
                        r = subprocess.run(['java', '-Xshare:auto', '-cp', str(self.out), 'test.Phone', what, again, companion, order], capture_output=True, text=True)
                        self.assertEqual(r.stdout.strip(), 'ok', r.stderr)

    def test_the_game_goes_back_to_the_screen_that_came_back(self):
        self.phone('after')

    def test_a_display_with_its_old_number(self):
        self.phone('same')

    def test_the_screen_is_back_before_the_game(self):
        self.phone('before')

    def test_a_screen_that_goes_again_at_once(self):
        self.phone('flicker')

    def test_android_refuses_the_move(self):
        self.phone('refused')

    def test_without_swap_screens_the_game_stays(self):
        self.phone('off')

    def test_a_game_on_the_tv_stays_there(self):
        self.phone('tv')

    def test_recents_with_both_screens_there(self):
        self.phone('recents')

    def test_a_screen_that_was_not_there_at_the_start(self):
        self.phone('late')


if __name__ == '__main__':
    unittest.main()
