"""A controller that goes while one of its buttons is held is not connected again when an in-game menu opens (GameActivity.releaseGameInput): the host gives any
device that sends a key a player, so the late release made a player of a controller that is not there.

The screen's own code and the host's own code run together. Compiled whole: UsbPad, Xbox360Report, PadOrder, PadKind and input_map.c. Cut out of GameActivity.java:
the controllers' part of hostSetup, the last part of dispatchKeyEvent (what goes to the game), releaseGameInput, the listener for devices that come and go, and their
helpers; cut out of input_android.c: everything on controllers, up to the text input. Stand-ins: Android (views, USB), and Native, which sends each call to the host's
code in a process of its own. Skipped without a JDK or a C compiler."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / 'app/src/main/java/dev/peanuts'
HOST = ROOT / 'engine/host'

# The host's side: one command a line on stdin, one number back
HOST_C = r'''
#include <math.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "front.h"
#include "pad_slots.h"
#include "pad_join.h"
#include "android/input_android.h"
#include "android/pad_motion.h"
#define LOG(fmt, ...) ((void)fprintf(stderr, "[dm] " fmt "\n", ##__VA_ARGS__))
static uint32_t connected, usable = 0xff; static uint64_t buttons[DM_PLAYERS];   // what the game is given
void dm_pad_players(uint32_t m) { connected = m; }
uint32_t dm_pad_usable(void) { return usable; }
void dm_pad_set_player(int p, uint64_t b, int32_t lx, int32_t ly, int32_t rx, int32_t ry) { buttons[p] = b; }
void dm_pad_usable_callback(void (*fn)(void)) {}
void dm_pad_assign_callback(void (*fn)(int, int, int)) {}
void dm_motion_clear(int p) {}
void dm_input_set(uint64_t b, int32_t lx, int32_t ly, int32_t rx, int32_t ry) {}
void dm_touch_set(const dm_touch *t, int n) {}
uint64_t now_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1000000000ull + t.tv_nsec; }
@CUT@
int main(void) {
    for (char line[256], op[16], name[64]; fgets(line, sizeof line, stdin);) {
        int a = 0, b = 0, c = 0, r = 0; *name = 0;
        sscanf(line, "%15s %d %d %d", op, &a, &b, &c); sscanf(line, "%*s %*d %63[^\n]", name);
        if (!strcmp(op, "added")) r = nxhost_input_device_added(a, name, 0);
        else if (!strcmp(op, "first")) r = nxhost_input_device_first(a, name);
        else if (!strcmp(op, "removed")) nxhost_input_device_removed(a);
        else if (!strcmp(op, "player")) r = nxhost_input_device_player(a);
        else if (!strcmp(op, "key")) r = nxhost_input_key(a, b, c);
        else if (!strcmp(op, "connected")) r = (int)connected;
        else if (!strcmp(op, "buttons")) r = (int)buttons[a];
        else if (!strcmp(op, "usable")) usable = (uint32_t)a;
        else return 1;
        printf("%d\n", r); fflush(stdout);
    }
    return 0;
}
'''

# Android's and the app's classes around the code under test: as much of each as that code uses
STUBS = {
    'android/content/Context': '''public class Context {
    public <T> T getSystemService(Class<T> c) { return c.cast(android.hardware.usb.UsbManager.ONE); }
    public String getPackageName() { return "app"; }
    public void unregisterReceiver(BroadcastReceiver r) {}
}''',
    'android/content/BroadcastReceiver': 'public abstract class BroadcastReceiver { public abstract void onReceive(Context c, Intent i); }',
    'android/content/IntentFilter': 'public class IntentFilter { public IntentFilter(String a) {} public void addAction(String a) {} }',
    'android/content/Intent': '''public class Intent {
    private final String action; private Object extra;
    public Intent(String a) { action = a; }
    public Intent(String a, Object x) { action = a; extra = x; }
    public String getAction() { return action; }
    public Intent setPackage(String p) { return this; }
    @SuppressWarnings("unchecked") public <T> T getParcelableExtra(String n) { return (T) extra; }
    public boolean getBooleanExtra(String n, boolean d) { return d; }
}''',
    'android/app/Activity': 'public class Activity extends android.content.Context { public boolean hasWindowFocus() { return true; } }',
    'android/app/PendingIntent': '''public class PendingIntent {
    public static final int FLAG_MUTABLE = 1, FLAG_UPDATE_CURRENT = 2;
    public static PendingIntent getBroadcast(android.content.Context c, int r, android.content.Intent i, int f) { return null; }
}''',
    'android/os/SystemClock': '''public class SystemClock {
    public static long uptimeMillis() { return System.nanoTime() / 1000000; }
    public static void sleep(long ms) { try { Thread.sleep(ms); } catch (InterruptedException e) { throw new RuntimeException(e); } }
}''',
    # the UI thread is the test's: it runs what was posted while it waits for something
    'android/os/Handler': '''public class Handler {
    private final java.util.concurrent.LinkedBlockingQueue<Runnable> q = new java.util.concurrent.LinkedBlockingQueue<>();
    public boolean post(Runnable r) { return q.add(r); }
    public boolean postDelayed(Runnable r, long ms) { return true; }
    public void until(java.util.function.BooleanSupplier done) throws InterruptedException {
        for (long end = System.nanoTime() + 60_000_000_000L; !done.getAsBoolean();) {
            if (System.nanoTime() > end) throw new IllegalStateException("not within 60 s");
            Runnable r = q.poll(5, java.util.concurrent.TimeUnit.MILLISECONDS);
            if (r != null) r.run();
        }
    }
}''',
    'android/hardware/usb/UsbConstants': 'public class UsbConstants { public static final int USB_CLASS_VENDOR_SPEC = 255, USB_ENDPOINT_XFER_INT = 3, USB_DIR_IN = 128; }',
    'android/hardware/usb/UsbEndpoint': '''public class UsbEndpoint {
    public int getType() { return UsbConstants.USB_ENDPOINT_XFER_INT; } public int getDirection() { return UsbConstants.USB_DIR_IN; } public int getMaxPacketSize() { return 32; }
}''',
    'android/hardware/usb/UsbInterface': '''public class UsbInterface {
    public int getInterfaceClass() { return 255; } public int getInterfaceSubclass() { return 0x5d; } public int getInterfaceProtocol() { return 1; }
    public int getEndpointCount() { return 1; } public UsbEndpoint getEndpoint(int i) { return new UsbEndpoint(); }
}''',
    # a wired controller: its reports come out as sent; with the cable out every read fails, and nothing says that a button came up
    'android/hardware/usb/UsbDevice': '''public class UsbDevice {
    final int id; final java.util.concurrent.LinkedBlockingQueue<byte[]> reports = new java.util.concurrent.LinkedBlockingQueue<>(); volatile boolean out;
    public UsbDevice(int id) { this.id = id; }
    public void hold(boolean a) { byte[] r = new byte[20]; r[1] = 0x14; r[3] = (byte) (a ? 0x10 : 0); reports.add(r); }
    public void unplug() { out = true; }
    public int getDeviceId() { return id; } public String getDeviceName() { return "/dev/bus/usb/001/" + id; } public String getProductName() { return "Wired pad"; }
    public String getSerialNumber() { return null; } public int getVendorId() { return 0x3537; } public int getProductId() { return 1; }
    public int getInterfaceCount() { return 1; } public UsbInterface getInterface(int i) { return new UsbInterface(); }
}''',
    'android/hardware/usb/UsbDeviceConnection': '''public class UsbDeviceConnection {
    private final UsbDevice d;
    UsbDeviceConnection(UsbDevice d) { this.d = d; }
    public boolean claimInterface(UsbInterface f, boolean force) { return true; } public boolean releaseInterface(UsbInterface f) { return true; } public void close() {}
    public int bulkTransfer(UsbEndpoint e, byte[] b, int n, int ms) {
        try {
            byte[] r = d.out ? null : d.reports.poll(ms, java.util.concurrent.TimeUnit.MILLISECONDS);
            if (r == null) return -1;
            System.arraycopy(r, 0, b, 0, r.length);
            return r.length;
        } catch (InterruptedException x) { return -1; }
    }
}''',
    'android/hardware/usb/UsbManager': '''public class UsbManager {
    public static final String ACTION_USB_DEVICE_ATTACHED = "in", ACTION_USB_DEVICE_DETACHED = "out", EXTRA_DEVICE = "device", EXTRA_PERMISSION_GRANTED = "granted";
    public static final UsbManager ONE = new UsbManager();
    public final java.util.HashMap<String, UsbDevice> devices = new java.util.HashMap<>();
    public java.util.HashMap<String, UsbDevice> getDeviceList() { return devices; }
    public boolean hasPermission(UsbDevice d) { return true; }
    public void requestPermission(UsbDevice d, android.app.PendingIntent p) {}
    public UsbDeviceConnection openDevice(UsbDevice d) { return new UsbDeviceConnection(d); }
}''',
    'android/view/InputDevice': '''public class InputDevice {
    public static final int SOURCE_GAMEPAD = 0x401, SOURCE_JOYSTICK = 0x1000010, SOURCE_DPAD = 0x201;
    public static final java.util.TreeMap<Integer, InputDevice> ALL = new java.util.TreeMap<>();
    private final int id, vendor; private final String name; private final boolean external;
    public InputDevice(int id, String name, boolean external, int vendor) { this.id = id; this.name = name; this.external = external; this.vendor = vendor; ALL.put(id, this); }
    public static int[] getDeviceIds() { return ALL.keySet().stream().mapToInt(i -> i).toArray(); }
    public static InputDevice getDevice(int id) { return ALL.get(id); }
    public int getId() { return id; } public int getVendorId() { return vendor; } public int getProductId() { return 2; }
    public String getName() { return name; } public String getDescriptor() { return "key-" + name; }
    public boolean isExternal() { return external; } public boolean isVirtual() { return false; } public boolean supportsSource(int s) { return true; }
    public boolean[] hasKeys(int... k) { boolean[] r = new boolean[k.length]; java.util.Arrays.fill(r, true); return r; }
    public Object getMotionRange(int axis, int source) { return this; }
}''',
    'android/view/KeyEvent': '''public class KeyEvent {
    public static final int ACTION_DOWN = 0, ACTION_UP = 1, KEYCODE_DPAD_UP = 19, KEYCODE_DPAD_DOWN = 20, KEYCODE_DPAD_LEFT = 21, KEYCODE_DPAD_RIGHT = 22, KEYCODE_DPAD_CENTER = 23,
            KEYCODE_BUTTON_A = 96, KEYCODE_BUTTON_B = 97;
    private final int action, code, device, source;
    public KeyEvent(long down, long at, int action, int code, int repeat, int meta, int device, int scan, int flags, int source) {
        this.action = action; this.code = code; this.device = device; this.source = source;
    }
    public static boolean isGamepadButton(int k) { return k >= 96 && k <= 110; }
    public int getAction() { return action; } public int getKeyCode() { return code; } public int getDeviceId() { return device; } public int getSource() { return source; }
    public InputDevice getDevice() { return InputDevice.getDevice(device); }
}''',
    'android/view/MotionEvent': '''public class MotionEvent {
    public static final int ACTION_MOVE = 2, TOOL_TYPE_UNKNOWN = 0, AXIS_X = 0, AXIS_Y = 1;
    public static class PointerProperties { public int id, toolType; }
    public static class PointerCoords { public void setAxisValue(int a, float v) {} }
    public static MotionEvent obtain(long d, long t, int a, int n, PointerProperties[] p, PointerCoords[] c, int m, int b, float x, float y, int id, int e, int s, int f) { return new MotionEvent(); }
    public void recycle() {}
}''',
    'dev/peanuts/InternalBroadcast': '''public class InternalBroadcast {
    public static android.content.BroadcastReceiver usb;
    public static void register(android.content.Context c, android.content.BroadcastReceiver r, android.content.IntentFilter f) { usb = r; }
}''',
    'dev/peanuts/ingame/Pop': '''public class Pop {
    public static boolean showing() { return false; } public static void feed(android.view.KeyEvent e) {} public static void feed(android.view.MotionEvent e) {}
}''',
    'dev/peanuts/companion/CompanionBeside': 'public class CompanionBeside { public static void gamepad(android.app.Activity a, boolean on) {} }',
    'dev/peanuts/app/CtrlScreen': 'class CtrlScreen { static boolean key(android.view.KeyEvent e) { return false; } }',
    'dev/peanuts/app/Prefs': 'class Prefs { static String padFirst(android.app.Activity a) { return ""; } }',
    'dev/peanuts/app/Rumble': '''class Rumble {
    interface Motor { void vibrate(int amp); void cancel(); }
    void route(int id) {} void reroute(java.util.Collection<Integer> pads) {}
}''',
    'dev/peanuts/app/PadMotion': 'class PadMotion { void attach(int id) {} void detach(int id) {} }',
    'dev/peanuts/app/Native': '''class Native {
    private static java.io.BufferedReader in; private static java.io.PrintStream to;
    static void start() throws java.io.IOException {   // a run of the game: a host of its own
        Process p = new ProcessBuilder(System.getProperty("host")).redirectError(ProcessBuilder.Redirect.INHERIT).start();
        in = new java.io.BufferedReader(new java.io.InputStreamReader(p.getInputStream())); to = new java.io.PrintStream(p.getOutputStream(), true);
    }
    static int ask(String line) { to.println(line); try { return Integer.parseInt(in.readLine()); } catch (java.io.IOException e) { throw new RuntimeException(e); } }
    static int deviceAdded(int id, String name, boolean labelled) { return ask("added " + id + " " + name); }
    static int deviceFirst(int id, String name) { return ask("first " + id + " " + name); }
    static void deviceRemoved(int id) { ask("removed " + id); }
    static int devicePlayer(int id) { return ask("player " + id); }
    static boolean key(int id, int code, boolean down) { return ask("key " + id + " " + code + " " + (down ? 1 : 0)) != 0; }
    static boolean axes(int id, int[] axes, float[] v) { throw new IllegalStateException("no stick moves here"); }
    static void note(String s) {}
}''',
}

# The game's screen: the cut parts, and the fields and helpers they use
SCREEN = '''package dev.peanuts.app;
import android.view.*;
import java.util.*;
class GameActivity extends android.app.Activity {
    static class Controls { void releaseTimed() {} void setGamepad(boolean on) {} }
    static class Inputs { int[] getInputDeviceIds() { return InputDevice.getDeviceIds(); } }
    static class Turns { Runnable displaysChanged; }
    final android.os.Handler ui = new android.os.Handler();
    final Controls controls = new Controls(); final Inputs inputManager = new Inputs(); final Turns rotationWatch = new Turns(); final Runnable padPlayers = () -> {};
    final HashSet<Integer> pads = new HashSet<>(); final boolean input = true; final Rumble rumble = new Rumble(); final PadMotion padMotion = new PadMotion();
    PadOrder order; UsbPad usbPads; boolean tv;
    final Runnable onOpen = this::releaseGameInput;   // as onCreate gives it to the panel: both in-game menus run it when they open
    boolean onTv() { return tv; }
    void padSetup(int id) {}
    void dispatchGenericMotionEvent(MotionEvent e) {}
    void hostSetup() {
@SETUP@
    }
    boolean dispatchKeyEvent(KeyEvent e) {
        int k = e.getKeyCode(); boolean down = e.getAction() == KeyEvent.ACTION_DOWN;
@KEY@
        return false;
    }
@METHODS@
}
'''

# What the player does
PLAY = '''package dev.peanuts.app;
import android.hardware.usb.*;
import android.view.*;
class Play {
    static final int A = KeyEvent.KEYCODE_BUTTON_A;
    static GameActivity g;
    static void start() throws Exception { Native.start(); g = new GameActivity(); g.hostSetup(); }
    static void usb(UsbDevice d, boolean in) {
        if (in) UsbManager.ONE.devices.put(d.getDeviceName(), d); else { d.unplug(); UsbManager.ONE.devices.remove(d.getDeviceName()); }
        dev.peanuts.InternalBroadcast.usb.onReceive(g, new android.content.Intent(in ? UsbManager.ACTION_USB_DEVICE_ATTACHED : UsbManager.ACTION_USB_DEVICE_DETACHED, d));
    }
    static void key(int device, boolean down) { g.dispatchKeyEvent(new KeyEvent(0, 0, down ? KeyEvent.ACTION_DOWN : KeyEvent.ACTION_UP, A, 0, 0, device, 0, 0, InputDevice.SOURCE_GAMEPAD)); }
    static void menuOpens() { g.onOpen.run(); }
    static void say(String run, String what, Object v) { System.out.println(run + "." + what + "=" + v); }
    static String connected() { String s = ""; for (int m = Native.ask("connected"), p = 0; p < 8; p++) if ((m >> p & 1) != 0) s += p + 1; return s.isEmpty() ? "none" : s; }
    static boolean down() { return Native.ask("buttons 0") != 0; }   // player 1 holds a button in the game
    static int player(int device) { return Native.devicePlayer(device) + 1; }

    /** A wired controller Peanuts reads itself (UsbPad) is unplugged, a menu opens, it is plugged in again; then a friend's controller connects in a two-player game */
    static void wired(String run, boolean held) throws Exception {
        start();
        UsbDevice d = new UsbDevice(2);
        usb(d, true);
        d.hold(true);
        g.ui.until(() -> down());
        if (!held) { d.hold(false); g.ui.until(() -> !down()); }
        usb(d, false);
        say(run, "unplugged", connected());
        menuOpens();
        say(run, "menu", connected());
        UsbDevice again = new UsbDevice(3);   // Android numbers a controller anew each time it is plugged in
        usb(again, true);
        say(run, "back", connected());
        say(run, "back_is", player(UsbPad.ID_BASE | 3));
        Native.ask("usable 3");   // the game reads players 1 and 2
        InputDevice f = new InputDevice(7, "Friend's pad", true, 0x045e);
        g.onInputDeviceAdded(7);
        key(7, true);
        say(run, "friend_is", player(7));
        say(run, "friend_plays", Native.ask("buttons 1") != 0);
        usb(again, false);
        InputDevice.ALL.clear();
    }

    /** A handheld with a controller: docked to a TV with a button of its own held, it lets its player go (PadOrder.tv); then a menu opens */
    static void docked() throws Exception {
        new InputDevice(3, "Handheld", false, 0x2022); new InputDevice(7, "Controller", true, 0x045e);
        start();
        key(3, true);
        say("docked", "in_the_hands", connected());
        g.tv = true; g.rotationWatch.displaysChanged.run();
        say("docked", "at_the_tv", connected());
        key(3, false);
        menuOpens();
        say("docked", "menu", connected());
        InputDevice.ALL.clear();
    }

    /** What the release is for: a button held while a menu opens comes up in the game, its controller stays connected */
    static void stays() throws Exception {
        new InputDevice(7, "Controller", true, 0x045e);
        start();
        key(7, true);
        say("stays", "down", down());
        menuOpens();
        say("stays", "down_in_the_menu", down());
        say("stays", "connected", connected());
        InputDevice.ALL.clear();
    }

    public static void main(String[] a) throws Exception { wired("held", true); wired("not_held", false); docked(); stays(); }
}
'''


def cut(text, start, end, after=0):
    """The source from start up to end, end itself left out"""
    i = text.index(start, after)
    return text[i:text.index(end, i)]


def method(text, head):
    return '    ' + cut(text, head, '\n    }\n') + '\n    }\n'


def screen():
    t = (JAVA / 'app/GameActivity.java').read_text(encoding='utf-8')
    setup = cut(t, 'order = new PadOrder(new PadOrder.Host() {', 'usbPads.start();') + 'usbPads.start();'
    key = cut(t, 'PadOrder.Pad usb = usbPads == null', 'return super.dispatchKeyEvent(e);', t.index('public boolean dispatchKeyEvent(KeyEvent e) {'))
    fields = [cut(t, f'private final HashMap<Integer, {v}> {n} =', '\n') + '\n' for v, n in (('HashSet<Integer>', 'gameKeys'), ('int[]', 'deviceAxes'))]
    heads = ('private void releaseGameInput() {', 'private static boolean gamepad(int source) {', 'private static boolean gamepadLike(InputDevice d) {', 'private static PadOrder.Pad pad(InputDevice d) {',
             'private static boolean padKey(int code) {', 'public void onInputDeviceAdded(int id) {', 'public void onInputDeviceRemoved(int id) {', 'private void padConnected(int id) {')
    return SCREEN.replace('@SETUP@', setup).replace('@KEY@', key).replace('@METHODS@', ''.join(fields) + ''.join(method(t, h) for h in heads))


@unittest.skipUnless(shutil.which('javac') and shutil.which('java') and shutil.which('cc'), 'no JDK or no C compiler')
class PadGoneButtonHeld(unittest.TestCase):
    maxDiff = None

    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            host = (HOST / 'android/input_android.c').read_text(encoding='utf-8')
            (d / 'host.c').write_text(HOST_C.replace('@CUT@', cut(host, 'static pthread_mutex_t g_mu =', '// ---- Text input:')), encoding='utf-8')
            cls.run_ok(['cc', '-std=gnu11', '-O1', '-w', '-pthread', '-I', str(HOST), str(d / 'host.c'), str(HOST / 'android/input_map.c'), '-lm', '-o', str(d / 'host')])
            files = [JAVA / 'app' / f'{n}.java' for n in ('UsbPad', 'Xbox360Report', 'PadOrder')] + [JAVA / 'controllers/PadKind.java']
            for name, text in {**{n: f'package {n.rpartition("/")[0].replace("/", ".")};\n{s}\n' for n, s in STUBS.items()},
                               'dev/peanuts/app/GameActivity': screen(), 'dev/peanuts/app/Play': PLAY}.items():
                f = d / 'src' / f'{name}.java'
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(text, encoding='utf-8')
                files.append(f)
            cls.run_ok(['javac', '-nowarn', '-encoding', 'UTF-8', '-d', str(d / 'out'), *map(str, files)])
            r = cls.run_ok(['java', '-cp', str(d / 'out'), f'-Dhost={d / "host"}', 'dev.peanuts.app.Play'])
            cls.log, cls.runs = r.stderr, {}
            for line in r.stdout.splitlines():
                run, _, what = line.partition('.')
                cls.runs.setdefault(run, []).append(what)

    @staticmethod
    def run_ok(args):
        r = subprocess.run(args, capture_output=True, text=True, timeout=300)
        if r.returncode:
            raise AssertionError(r.stdout + r.stderr)
        return r

    def test_unplugged_with_a_button_held(self):
        self.assertEqual(self.runs['held'], ['unplugged=none', 'menu=none', 'back=1', 'back_is=1', 'friend_is=2', 'friend_plays=true'], self.log)

    def test_unplugged_with_no_button_held(self):
        self.assertEqual(self.runs['not_held'], ['unplugged=none', 'menu=none', 'back=1', 'back_is=1', 'friend_is=2', 'friend_plays=true'], self.log)

    def test_docked_with_a_button_of_the_handheld_held(self):
        self.assertEqual(self.runs['docked'], ['in_the_hands=12', 'at_the_tv=1', 'menu=1'], self.log)

    def test_a_held_button_is_still_let_go(self):
        self.assertEqual(self.runs['stays'], ['down=true', 'down_in_the_menu=false', 'connected=1'], self.log)


if __name__ == '__main__':
    unittest.main()
