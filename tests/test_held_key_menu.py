"""A button that closes an in-game menu or the amiibo card belongs to it until the player lets go. Android sends a held key's DOWN again and again: such a
repeat reached the game as a press once the menu was closed, while the release still went to the menu, so the button stayed pressed in the game. The other way
round, the amiibo card took the repeats of a button the game held, and then its release.

The real code on the JVM, cut out of its files: GameActivity.dispatchKeyEvent and what it calls, InGamePanel's keys and menus, what GameMenu does on A and B
and how it closes, SidePanel's keys; PadPanel, PadMap, PadOrder, BackAsMinus and AmiiboWatch are compiled whole. The test's own are the parts of Android and
of the app around them (ANDROID, AROUND, the first lines of each class in sources(): menus without looks, open or closed at once) and the player (PLAYER). The player's hand also stands for Android's key repeat: the key pressed last is sent again after 400 ms
and then every 50 ms, with a repeat count above 0, until it comes up or another key goes down. Skipped without a JDK."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
JAVA = REPO / 'app/src/main/java/dev/peanuts'
WHOLE = [JAVA / p for p in ('app/PadPanel.java', 'app/PadMap.java', 'app/PadOrder.java', 'controllers/BackAsMinus.java', 'controllers/PadKind.java',
                            'controllers/PadSetup.java', 'amiibo/AmiiboWatch.java')]


def member(src, start):
    """The field or method of a class whose line starts with start, as it stands in the file"""
    a = src.index('\n    ' + start) + 1
    line = src[a:src.index('\n', a) + 1]
    return line if line.count('{') == line.count('}') else src[a:src.index('\n    }\n', a) + 7]


def members(path, *starts):
    src = (JAVA / path).read_text(encoding='utf-8')
    return '\n'.join(member(src, s) for s in starts)


def line(path, start):
    """One statement of a method, as it stands in the file"""
    return re.search(r'^ *' + re.escape(start) + r'.*$', (JAVA / path).read_text(encoding='utf-8'), re.M)[0]


# The parts of Android the code meets. One clock and one queue for all of it; a view's animation is its end action after its duration
ANDROID = r'''
// android/os/Handler
package android.os;
import java.util.*;
public class Handler {
    static final class Job { final Runnable r; final long at; Job(Runnable r, long at) { this.r = r; this.at = at; } }
    private static final List<Job> JOBS = new ArrayList<>();
    public Handler(Looper l) {}
    public boolean postAtTime(Runnable r, long at) { synchronized (JOBS) { JOBS.add(new Job(r, at)); } return true; }
    public boolean postDelayed(Runnable r, long ms) { return postAtTime(r, SystemClock.now + ms); }
    public boolean post(Runnable r) { return postDelayed(r, 0); }
    public void removeCallbacks(Runnable r) { synchronized (JOBS) { JOBS.removeIf(j -> j.r == r); } }
    public static boolean waiting() { synchronized (JOBS) { return !JOBS.isEmpty(); } }
    public static void due() {
        for (;;) {
            Job next = null;
            synchronized (JOBS) { for (Job j : JOBS) if (j.at <= SystemClock.now && (next == null || j.at < next.at)) next = j; JOBS.remove(next); }
            if (next == null) return;
            next.r.run();
        }
    }
}
// android/os/Looper
package android.os;
public class Looper { public static Looper getMainLooper() { return null; } }
// android/os/SystemClock
package android.os;
public class SystemClock { public static long now = 1000; public static long uptimeMillis() { return now; } public static long elapsedRealtime() { return now; } }
// android/os/Bundle
package android.os;
public class Bundle {}
// android/util/Log
package android.util;
public class Log {
    public static int i(String t, String s) { return 0; }
    public static int w(String t, String s, Throwable e) { throw new IllegalStateException(s, e); }
}
// android/graphics/Bitmap
package android.graphics;
public class Bitmap {}
// android/content/Context
package android.content;
public class Context { public Context getApplicationContext() { return this; } public java.io.File getFilesDir() { return null; } }
// android/content/Intent
package android.content;
public class Intent { public String getStringExtra(String k) { return "title_id".equals(k) ? "0100000000001000" : null; } }
// android/app/Application
package android.app;
public class Application {
    public interface ActivityLifecycleCallbacks {
        void onActivityCreated(Activity a, android.os.Bundle b); void onActivityStarted(Activity a); void onActivityResumed(Activity a); void onActivityPaused(Activity a);
        void onActivityStopped(Activity a); void onActivitySaveInstanceState(Activity a, android.os.Bundle b); void onActivityDestroyed(Activity a);
    }
}
// android/app/Activity
package android.app;
public class Activity extends android.content.Context {
    public Application.ActivityLifecycleCallbacks screen;
    public android.content.Intent getIntent() { return new android.content.Intent(); }
    public void registerActivityLifecycleCallbacks(Application.ActivityLifecycleCallbacks c) { screen = c; }
    public boolean dispatchKeyEvent(android.view.KeyEvent e) { return false; }
}
// android/view/View
package android.view;
public class View {
    public static final int VISIBLE = 0, GONE = 8;
    private static final android.os.Handler UI = new android.os.Handler(null);
    public static final class Moving {
        private long ms; private Runnable end;
        public Moving cancel() { if (end != null) UI.removeCallbacks(end); end = null; return this; }
        public Moving setDuration(long d) { ms = d; return this; }
        public Moving withEndAction(Runnable r) { end = r; return this; }
        public Moving alpha(float v) { return this; }
        public Moving translationX(float v) { return this; }
        public Moving setInterpolator(Object o) { return this; }
        public Moving withLayer() { return this; }
        public void start() { if (end != null) UI.postDelayed(end, ms); }
    }
    private final Moving moving = new Moving();
    public Moving animate() { return moving; }
    public boolean post(Runnable r) { return UI.post(r); }
    public boolean removeCallbacks(Runnable r) { UI.removeCallbacks(r); return true; }
    public void setVisibility(int v) {}
    public void setAlpha(float a) {}
    public void setTranslationX(float x) {}
    public void clearFocus() {}
    public View findFocus() { return this; }
    public boolean requestFocusFromTouch() { return true; }
    public boolean isInTouchMode() { return false; }
    public android.content.Context getContext() { return null; }
}
// android/widget/FrameLayout
package android.widget;
public class FrameLayout extends android.view.View {
    public static class LayoutParams { public static final int MATCH_PARENT = -1; public LayoutParams(int w, int h) {} }
    public void addView(android.view.View v, LayoutParams p) {}
}
// android/view/KeyCharacterMap
package android.view;
public class KeyCharacterMap { public static final int VIRTUAL_KEYBOARD = -1; }
// android/view/MotionEvent
package android.view;
public class MotionEvent { public static final int AXIS_X = 0, AXIS_Y = 1; }
// android/view/InputDevice
package android.view;
public final class InputDevice {
    public static final int SOURCE_GAMEPAD = 0x401, SOURCE_JOYSTICK = 0x1000010, SOURCE_DPAD = 0x201;
    private final int id;
    private InputDevice(int id) { this.id = id; }
    public static InputDevice getDevice(int id) { return new InputDevice(id); }
    public static int[] getDeviceIds() { return new int[] {1, 2}; }
    public int getId() { return id; }
    public String getName() { return "controller " + id; }
    public String getDescriptor() { return "c" + id; }
    public int getVendorId() { return 0x45e; }
    public boolean isVirtual() { return false; }
    public boolean isExternal() { return true; }
    public boolean supportsSource(int s) { return true; }
    public Object getMotionRange(int axis, int source) { return this; }
    public boolean[] hasKeys(int... k) { boolean[] r = new boolean[k.length]; java.util.Arrays.fill(r, true); return r; }
}
// android/view/KeyEvent
package android.view;
public class KeyEvent {
    public static final int ACTION_DOWN = 0, ACTION_UP = 1, FLAG_CANCELED = 0x20, FLAG_FALLBACK = 0x400, KEYCODE_BACK = 4, KEYCODE_DPAD_UP = 19, KEYCODE_DPAD_DOWN = 20,
            KEYCODE_DPAD_LEFT = 21, KEYCODE_DPAD_RIGHT = 22, KEYCODE_DPAD_CENTER = 23, KEYCODE_ENTER = 66, KEYCODE_BUTTON_A = 96, KEYCODE_BUTTON_B = 97, KEYCODE_BUTTON_L1 = 102,
            KEYCODE_BUTTON_R1 = 103, KEYCODE_BUTTON_START = 108, KEYCODE_BUTTON_SELECT = 109, KEYCODE_BUTTON_MODE = 110;
    private final long down, at; private final int action, code, repeat, meta, device, scan, flags, source;
    public KeyEvent(long down, long at, int action, int code, int repeat, int meta, int device, int scan, int flags, int source) {
        this.down = down; this.at = at; this.action = action; this.code = code; this.repeat = repeat; this.meta = meta; this.device = device; this.scan = scan;
        this.flags = flags; this.source = source;
    }
    public static boolean isGamepadButton(int k) { return k >= 96 && k <= 110; }
    public long getDownTime() { return down; }
    public long getEventTime() { return at; }
    public int getAction() { return action; }
    public int getKeyCode() { return code; }
    public int getRepeatCount() { return repeat; }
    public int getMetaState() { return meta; }
    public int getDeviceId() { return device; }
    public int getScanCode() { return scan; }
    public int getFlags() { return flags; }
    public int getSource() { return source; }
    public boolean isCanceled() { return (flags & FLAG_CANCELED) != 0; }
    public InputDevice getDevice() { return InputDevice.getDevice(device); }
}
'''

# The app around the code under test: what it asks answers "nothing special", and Native.key is where a key reaches the game
AROUND = r'''
// dev/peanuts/app/Native
package dev.peanuts.app;
import java.util.*;
class Native {
    static final class Held { long since = -1, ms; int presses; }
    static final Map<String, Held> GAME = new TreeMap<>();   // what the game has of each controller's key
    static boolean key(int device, int code, boolean down) {
        Held h = GAME.computeIfAbsent(device + ":" + code, x -> new Held());
        if (down && h.since < 0) { h.since = android.os.SystemClock.now; h.presses++; }
        if (!down && h.since >= 0) { h.ms += android.os.SystemClock.now - h.since; h.since = -1; }
        return true;
    }
    static boolean axes(int device, int[] axes, float[] v) { return true; }
    static byte[] ctrlState() { return null; }
    static void lifecycle(int e) {}
    static void motionStart() {}
    static void motionStop() {}
}
// dev/peanuts/app/Prefs
package dev.peanuts.app;
class Prefs { static String padMap(android.app.Activity a, String id) { return ""; } }
// dev/peanuts/app/Parts
package dev.peanuts.app;
class TouchControls { void releaseTimed() {} void setGamepad(boolean on) {} }
class PadMotion { void pause() {} void resume() {} void attach(int id) {} }
class Rumble { void stopAll() {} void route(int id) {} }
class UsbPad { PadOrder.Pad pad(int id) { return null; } }
class CtrlScreen { static boolean key(android.view.KeyEvent e) { return false; } }
class ModsPanel { static boolean padKey(int k, android.view.View f, int confirm) { return false; } }
class Rail { void buttons() {} void step(int by) {} void game() {} android.view.View firstGameRow() { return null; } }
class GameRows { void refresh() {} }
// dev/peanuts/PeanutsPrefs
package dev.peanuts;
public class PeanutsPrefs {
    public static final int LAYOUT_TWO = 0, LAYOUT_RIGHT = 1, AMIIBO_LIGHT = 1, AMIIBO_AUTO = 2;
    public static int layout;
    public static int quickKey(android.app.Activity a) { return 0; }
    public static int menuLayout(android.app.Activity a) { return layout; }
    public static int amiiboWhen(android.app.Activity a) { return 0; }
}
// dev/peanuts/Bridge
package dev.peanuts;
public class Bridge {
    public static final int AMIIBO_OFF = -1, AMIIBO_NO_HOST = -2;
    public static int amiiboWaitLibSafe(int was, int ms) { if (was == 0) return 1; try { Thread.sleep(ms); } catch (InterruptedException e) { } return was; }
}
// dev/peanuts/build/ShaderCapture
package dev.peanuts.build;
public class ShaderCapture { public static boolean active(android.app.Activity a) { return false; } }
// dev/peanuts/companion/CompanionBeside
package dev.peanuts.companion;
public class CompanionBeside { public static void gamepad(android.app.Activity a, boolean on) {} }
// dev/peanuts/controllers/PadPrefs
package dev.peanuts.controllers;
public class PadPrefs { public final String map = ""; public static PadPrefs get(android.app.Activity a, android.view.InputDevice d) { return new PadPrefs(); } }
// dev/peanuts/ui/QuickButton
package dev.peanuts.ui;
public class QuickButton { public static boolean fromController(android.view.KeyEvent e) { return true; } public static boolean moves(int k) { return false; } }
// dev/peanuts/ui/StartCover
package dev.peanuts.ui;
public class StartCover { public static boolean takesPad() { return false; } }
// dev/peanuts/ui/MenuFeel
package dev.peanuts.ui;
public class MenuFeel { public static void select(Object v) {} public static void back(Object v) {} public static void open(Object v) {} }
// dev/peanuts/ui/AmiiboShow
package dev.peanuts.ui;
public class AmiiboShow {
    private Runnable done;
    public static AmiiboShow play(android.view.View root, android.graphics.Bitmap b, String name, Runnable crack, Runnable done) { AmiiboShow s = new AmiiboShow(); s.done = done; return s; }
    public void skip() { new android.os.Handler(null).postDelayed(done, 280); }
}
// dev/peanuts/amiibo/AmiiboCard
package dev.peanuts.amiibo;
import java.util.*;
class AmiiboCard extends android.widget.FrameLayout {
    interface Act { void place(AmiiboStore.Own o); void choose(); void notNow(); }
    final Map<String, android.graphics.Bitmap> pictures = new HashMap<>();
    private final Act act; private final List<AmiiboStore.Own> own; private boolean leaving;
    AmiiboCard(android.app.Activity a, List<AmiiboStore.Own> own, AmiiboDb db, String id, int fits, boolean pad, Act act) { this.act = act; this.own = own; }
    void show() {}
    void hide(Runnable r) { leaving = true; }
    boolean leaving() { return leaving; }
    boolean key(int what) { if (what == AmiiboWatch.K_A) act.place(own.get(0)); else if (what == AmiiboWatch.K_B) act.notNow(); return true; }
}
// dev/peanuts/amiibo/AmiiboDb
package dev.peanuts.amiibo;
class AmiiboDb { String title() { return "one"; } AmiiboDb get(String id) { return this; } List fitting(String id) { return null; } interface List {} }
// dev/peanuts/amiibo/AmiiboStore
package dev.peanuts.amiibo;
import java.util.*;
public class AmiiboStore {
    public static final class Own { final String id = "one", key = "one"; }
    static Own find(java.io.File d, String k) { return new Own(); }
    static List<Own> list(java.io.File d) { return new ArrayList<>(Collections.singletonList(new Own())); }
    static List<Own> forGame(List<Own> l, String id, Set<String> fits) { return l; }
    static long[] placedIn(Own o, String id) { return new long[] {0}; }
    static Own listed(java.io.File d, String id) throws java.io.IOException { return new Own(); }
    static Own fromList(java.io.File d, String id) throws java.io.IOException { return new Own(); }
}
// dev/peanuts/amiibo/AmiiboStand
package dev.peanuts.amiibo;
public class AmiiboStand {
    static final String TAG = "";
    public static long since = -1;   // since when the game searches, -1: it does not
    static final class Status {
        final boolean lib = true; final int state = since < 0 ? 0 : 1, search = 1; final long searchingMs = since < 0 ? 0 : android.os.SystemClock.now - since;
        final String on = "", ready = "";
        boolean searching() { return state == 1; }
        boolean onStand() { return false; }
    }
    static Status parse(String s) { return new Status(); }
    static Status now() { return new Status(); }
    static AmiiboDb db(android.app.Activity a) { return new AmiiboDb(); }
    static void seen(java.io.File d, String id) {}
    static int place(android.app.Activity a, AmiiboStore.Own o, String id) { return 1; }
    static void remove() {}
}
// dev/peanuts/amiibo/Pages
package dev.peanuts.amiibo;
class AmiiboPage { static java.util.Set<String> ids(AmiiboDb.List l) { return new java.util.HashSet<>(); } }
class AmiiboPictures { static java.io.File file(Object c, String id) { return null; } static android.graphics.Bitmap decode(java.io.File f, int px) { return null; } }
class AmiiboSwitch { static boolean on(android.app.Activity a, String id) { return true; } static boolean picturesOn(android.app.Activity a) { return true; } }
'''

# The player: presses, waits and lets go; then what the game had of each button is told
PLAYER = r'''
package dev.peanuts.app;

import android.os.Handler;
import android.os.SystemClock;
import android.view.KeyEvent;
import dev.peanuts.PeanutsPrefs;
import dev.peanuts.amiibo.AmiiboStand;
import dev.peanuts.amiibo.AmiiboWatch;

public class Player {
    static final int A = KeyEvent.KEYCODE_BUTTON_B, B = KeyEvent.KEYCODE_BUTTON_A;   // the Switch's A and B by position, as PadPanel.confirmBack finds them without a map
    static final int R = KeyEvent.KEYCODE_BUTTON_R1, MINUS = KeyEvent.KEYCODE_BUTTON_SELECT, PLUS = KeyEvent.KEYCODE_BUTTON_START, HOME = KeyEvent.KEYCODE_BUTTON_MODE;
    static GameActivity game;
    static int lastPad, lastKey, repeats;
    static long lastDown = -1;   // Android repeats one key, the one pressed last

    static void send(int pad, int k, int action, int repeat, long down) {
        game.dispatchKeyEvent(new KeyEvent(down, SystemClock.now, action, k, repeat, 0, pad, 0, 0, android.view.InputDevice.SOURCE_GAMEPAD));
        Handler.due();
    }
    static void down(int pad, int k) { lastPad = pad; lastKey = k; repeats = 0; lastDown = SystemClock.now; send(pad, k, KeyEvent.ACTION_DOWN, 0, lastDown); }
    static void up(int pad, int k) { if (pad == lastPad && k == lastKey) lastDown = -1; send(pad, k, KeyEvent.ACTION_UP, 0, SystemClock.now); }
    static void pass(long ms) {
        for (long end = SystemClock.now + ms; SystemClock.now < end; ) {
            SystemClock.now += 10;
            Handler.due();
            long held = lastDown < 0 ? -1 : SystemClock.now - lastDown - 400;
            if (held >= 0 && held % 50 == 0) send(lastPad, lastKey, KeyEvent.ACTION_DOWN, ++repeats, lastDown);
        }
    }
    static void press(int k, long ms) { down(1, k); pass(ms); up(1, k); }
    /** The next moment to look: 3 s later */
    static void tell(String what) {
        pass(3000);
        StringBuilder s = new StringBuilder(what).append(':');
        Native.GAME.forEach((k, h) -> {
            if (h.presses > 0) s.append(' ').append(name(k)).append(' ').append(h.presses).append('x').append(h.ms + (h.since < 0 ? 0 : SystemClock.now - h.since)).append("ms").append(h.since < 0 ? "" : ",down");
        });
        System.out.println(s);
        Native.GAME.clear();
    }
    static String name(String padAndKey) {
        int pad = Integer.parseInt(padAndKey.split(":")[0]), k = Integer.parseInt(padAndKey.split(":")[1]);
        return (k == A ? "A" : k == B ? "B" : k == R ? "R" : k == MINUS ? "minus" : k == PLUS ? "plus" : "key" + k) + (pad == 1 ? "" : "/pad" + pad);
    }

    public static void main(String[] a) throws Exception {
        PeanutsPrefs.layout = a[0].equals("one") ? PeanutsPrefs.LAYOUT_RIGHT : PeanutsPrefs.LAYOUT_TWO;
        game = new GameActivity();
        InGamePanel.attach(game, game.panel);
        AmiiboWatch.attach(game, new android.widget.FrameLayout(), InGamePanel.amiiboHost(game));
        while (!Handler.waiting()) Thread.sleep(1);   // the watch's own thread told that the game opened its amiibo library
        Handler.due();
        game.screen.onActivityResumed(game);
        if (a[0].equals("amiibo")) amiibo(); else menus(a[0].equals("one"));
    }

    static void menus(boolean one) {
        press(R, 1000); tell("held in the game");
        press(HOME, 100); pass(500); press(B, 100); tell("B tapped closes the menu");
        press(HOME, 100); pass(500); press(B, 1000); tell("B held closes the menu");
        press(HOME, 100); pass(500); down(1, B); pass(200); down(2, B); pass(100); up(2, B); pass(200); up(1, B); tell("B closes the menu, B of a second controller in the game");
        press(HOME, 100); pass(500);
        down(1, MINUS); down(1, PLUS); pass(600); up(1, MINUS); up(1, PLUS);
        tell("minus and plus held close the menu");
        press(MINUS, 100); press(PLUS, 100); tell("then minus and plus tapped in the game");
        if (one) return;   // Game's rows are views of the panel there
        press(HOME, 100); pass(500); press(A, 1000); tell("A held on Back to the game");
        press(HOME, 100); pass(500); press(KeyEvent.KEYCODE_DPAD_DOWN, 100); press(A, 1000); tell("A held on Pause the game");
        System.out.println("paused: " + game.paused);
        press(PLUS, 100); tell("plus tapped goes on");
        System.out.println("paused: " + game.paused);
        game.panel.open(); pass(500); press(B, 1000); tell("B held closes the quick menu");
        game.input = false;
        down(1, R); pass(300); game.input = true; pass(700); up(1, R); tell("held since before the game takes input");
    }

    static void amiibo() {
        down(1, R); pass(500); AmiiboStand.since = SystemClock.now; pass(1000);   // the card comes 0.4 s after the search begins
        System.out.println("card: " + AmiiboWatch.up());
        up(1, R); tell("held as the card comes");
        press(B, 1000); System.out.println("card: " + AmiiboWatch.up()); tell("B held closes the card");
    }
}
'''


def sources():
    """Every file of the program, by its path"""
    files = {}
    for part in re.split(r'^// (?=[\w/]+\n)', ANDROID + AROUND, flags=re.M)[1:]:
        name, text = part.split('\n', 1)
        files[name] = text
    files['dev/peanuts/app/Player'] = PLAYER
    files['dev/peanuts/ingame/Look'] = ('package dev.peanuts.ingame;\npublic class Look {\n    public static final Object IN = null, OUT = null;\n'
                                        + members('ingame/Look.java', 'public static final int OPEN_MS')
                                        + '    public static int dp(Object c, int v) { return v; }\n}\n')
    files['dev/peanuts/app/GameActivity'] = (
        'package dev.peanuts.app;\nimport android.app.Activity;\nimport android.os.*;\nimport android.view.*;\nimport java.util.*;\n'
        'public class GameActivity extends Activity {\n'
        '    SidePanel panel = new SidePanel(this);\n    boolean paused, input = true, started = true, resumedNow = true;\n    Object prewarmCover;\n'
        '    View pausedView = new View();\n    TouchControls controls = new TouchControls();\n    PadMotion padMotion;\n    Rumble rumble;\n    UsbPad usbPads;\n'
        '    HashSet<Integer> pads = new HashSet<>();\n    HashMap<Integer, int[]> deviceAxes = new HashMap<>();\n    Handler ui = new Handler(null);\n'
        '    PadOrder order = new PadOrder(new PadOrder.Host() {\n'
        '        public int add(PadOrder.Pad p) { return p.id - 1; }\n        public int first(PadOrder.Pad p) { return -1; }\n'
        '        public int player(int id) { return id - 1; }\n        public void release(int id) {}\n    }, "", false);\n'
        '    { panel.onOpen = this::releaseGameInput; }\n'
        + members('app/GameActivity.java', 'private PadPanel.Combo combo', 'private final HashMap<Integer, HashSet<Integer>> gameKeys', 'private final HashSet<Integer> panelKeys',
                  'private final Runnable comboHeld', 'private void releaseGameInput()', 'void pause()', 'private void unpause()', 'private static boolean gamepad(int source)',
                  'private static PadOrder.Pad pad(InputDevice d)', 'private static boolean padKey(int code)', 'private void padConnected(int id)',
                  '@Override public boolean dispatchKeyEvent(KeyEvent e)')
        + '}\n')
    files['dev/peanuts/app/InGamePanel'] = (
        'package dev.peanuts.app;\nimport android.app.Activity;\nimport android.os.Handler;\nimport android.view.*;\nimport dev.peanuts.controllers.BackAsMinus;\n'
        'import dev.peanuts.ingame.GameMenu;\nimport java.util.*;\n'
        'public final class InGamePanel {\n'
        '    private static final Handler UI = new Handler(null);\n    private static final Map<SidePanel, Rail> rails = new HashMap<>();\n'
        '    private static SidePanel bottomPanel, rightPanel;\n    private static GameRows rightRows = new GameRows();\n    private static boolean bottomKeys, backingUp;\n'
        '    private static GameMenu.Item backupRow;\n    private static boolean padAttached() { return true; }\n'
        '    static boolean bottomMode(Activity a) { return false; }\n    static void openBottom(Activity a, boolean onGame, boolean pad) {}\n'
        '    static void openRight(Activity a, boolean onGame, boolean pad) { if (!rightPanel.isOpen()) show(rightPanel, rightRows, onGame, pad); }\n'
        '    static void attach(Activity a, SidePanel panel) {\n        panelOf = panel;\n        rightPanel = new SidePanel(a);\n        rightPanel.onOpen = panel.onOpen;\n'
        '        for (SidePanel p : new SidePanel[] {panel, rightPanel}) p.padKeysOf = device -> keys(a, device);\n        menu = new GameMenu();\n'
        '        List<GameMenu.Item> rows = menu.items;\n'
        + '\n'.join(line('app/InGamePanel.java', f'rows.add(new GameMenu.Item("{icon}", ') for icon in ('play', 'pause')) + '\n    }\n'
        '    static dev.peanuts.amiibo.AmiiboWatch.Host amiiboHost(Activity a) {\n        return new dev.peanuts.amiibo.AmiiboWatch.Host() {\n'
        '            public boolean menuOpen() { return false; }\n            public void openTab() {}\n            public void closeMenus() {}\n'
        '            public int[] keys() { return InGamePanel.keys(a); }\n            public void lit(boolean on) {}\n        };\n    }\n'
        + members('app/InGamePanel.java', 'private static GameMenu menu;', 'private static SidePanel panelOf;', 'private static boolean fromGame;', 'private static boolean padOpened;',
                  'private static SidePanel panel(Activity a)', 'private static GameMenu.Item quickRow;', 'private static boolean homeHeld;', 'private static Runnable holdRun;',
                  'static int key(Activity a, ', 'private static int quickKey ', 'static boolean quickKey(', 'private static void held(', 'private static boolean backDown, backHeld;',
                  'private static Runnable backRun;', 'static boolean backKey(', 'private static final BackAsMinus MINUS', 'static KeyEvent minusKey(',
                  'static boolean backBelongsElsewhere(', 'private static boolean ctrlAppletOpen(', 'static void toggle(', 'private static void quick(Activity a, ',
                  'private static final HashSet<Integer> taken', 'private static int heldDir', 'private static Runnable repeat;', 'static boolean menuKey(', 'private static void press(int dir)',
                  'private static void release()', 'private static void step(int dir)', 'private static SidePanel shownPanel(', 'static int[] keys(Activity a) ',
                  'static int[] keys(Activity a, int device)', 'static void panelBack(', 'private static SidePanel one()', 'static boolean oneMode(', 'static boolean rightMode(',
                  'private static void openOne(', 'private static void show(SidePanel p, ')
        + member((JAVA / 'app/InGamePanel.java').read_text(encoding='utf-8'), 'private static void openGame(').replace('lastBackup(a)', '""')
        + '}\n')
    files['dev/peanuts/app/SidePanel'] = (
        'package dev.peanuts.app;\nimport android.app.Activity;\nimport android.view.*;\n'
        'class SidePanel extends View {\n'
        '    static final String[] TAB_NAMES = {"Performance", "Display"};\n    private final Activity act;\n    private final View sheet = new View();\n    private int tab;\n'
        '    Runnable onOpen;\n    java.util.function.IntFunction<int[]> padKeysOf;\n    SidePanel(Activity a) { act = a; }\n'
        '    @Override public android.content.Context getContext() { return act; }\n    private int[] padButtons(KeyEvent e) { return padKeysOf.apply(e.getDeviceId()); }\n'
        '    private void ensureFocus() {}\n    private void activate() {}\n    private void showTab(int t) { tab = t; }\n    private void press(int dir) {}\n    private void release(int dir) {}\n'
        '    void open() { if (open) return; open = true; if (onOpen != null) onOpen.run(); }\n    void close() { open = false; }\n'
        + members('app/SidePanel.java', 'private boolean open;', 'boolean isOpen()', 'void padToggle()', 'boolean padKey(KeyEvent e)')
        + '}\n')
    files['dev/peanuts/ingame/GameMenu'] = (
        'package dev.peanuts.ingame;\nimport android.view.View;\nimport dev.peanuts.ui.MenuFeel;\nimport java.util.*;\n'
        'public final class GameMenu extends View {\n'
        '    public static final class Item { final Runnable run; public Item(String icon, String title, boolean chevron, Runnable run) { this.run = run; } public void value(String v, boolean bad) {} }\n'
        '    public final List<Item> items = new ArrayList<>();\n    private final View scrim = new View(), sheet = new View();\n    private final int widthPx = 300;\n'
        '    private Item stop;\n    private int sel, askSel;\n    private boolean open, asking, pad;\n    public Runnable onClosed;\n    private void paint() {}\n    private void reveal() {}\n'
        '    private void cancelStop() {}\n    private void askStop() {}\n    public void at(Item it) {}\n    public void open(boolean withPad) { open = true; pad = withPad; sel = 0; }\n'
        '    public void move(boolean up, boolean down, boolean left, boolean right) { if (down) sel++; }\n'
        + members('ingame/GameMenu.java', 'private void press(Item it)', 'public void confirm()', 'public void back()', 'public boolean isOpen()', 'public void close(Runnable then)')
        + '}\n')
    return files


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class HeldKey(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='held_key_menu_')
        cls.addClassCleanup(cls.tmp.cleanup)
        d = Path(cls.tmp.name)
        for name, text in sources().items():
            f = d / 'src' / f'{name}.java'
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text, encoding='utf-8')
        c = subprocess.run(['javac', '-nowarn', '-encoding', 'UTF-8', '-d', str(d / 'out'), *map(str, sorted((d / 'src').rglob('*.java'))), *map(str, WHOLE)],
                           capture_output=True, text=True)
        if c.returncode: raise AssertionError(c.stdout + c.stderr)

    def play(self, how):
        r = subprocess.run(['java', '-cp', str(Path(self.tmp.name, 'out')), 'dev.peanuts.app.Player', how], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout.splitlines()

    def check(self, how, expected):
        self.maxDiff = None
        self.assertEqual('\n'.join(self.play(how)), '\n'.join(expected))

    # A line: what the player did, then each button the game saw pressed: how many times, for how long, and "down" when it is still pressed 3 s after the player let go
    IN_BOTH = ['held in the game: R 1x1000ms',
               'B tapped closes the menu:',
               'B held closes the menu:',
               'B closes the menu, B of a second controller in the game: B/pad2 1x100ms',
               'minus and plus held close the menu:',
               'then minus and plus tapped in the game: plus 1x100ms minus 1x100ms']

    def test_game_menu(self):
        self.check('two', self.IN_BOTH + ['A held on Back to the game:',
                                          'A held on Pause the game:',
                                          'paused: true',
                                          'plus tapped goes on:',
                                          'paused: false',
                                          'B held closes the quick menu:',
                                          'held since before the game takes input: R 1x600ms'])

    def test_one_menu_at_the_right(self):
        self.check('one', self.IN_BOTH)

    def test_amiibo_card(self):
        self.check('amiibo', ['card: true',
                              'held as the card comes: R 1x1500ms',
                              'card: false',
                              'B held closes the card:'])


if __name__ == '__main__':
    unittest.main()
