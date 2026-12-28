"""Rumble on the controller only (GitHub issue #1834), a switch on the Controllers page that keeps the game's rumble off the phone's motor: which motor a
player's rumble moves with it off (as before) and on, on the JVM (RumbleJvmTest: the real Rumble over stand-ins of Android and the host), and the places
that have the setting. The JVM part is skipped without a JDK."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
APP = REPO / 'app/src'
CTL = APP / 'main/java/dev/peanuts/controllers'
NX = APP / 'main/java/dev/peanuts/app'

# What Rumble reads of Android, and of this app's classes that need a device: the host's calls are kept in Native.SAID, a vibrator that runs in RumbleJvmTest.moved
STUBS = {
    'android/content/Context': '''package android.content;
public class Context {
    private final android.os.VibratorManager vibrators;
    public Context(android.os.Vibrator own) { vibrators = new android.os.VibratorManager(own); }
    public Context getApplicationContext() { return this; }
    public <T> T getSystemService(Class<T> c) { return c.cast(vibrators); }
}
''',
    'android/os/Build': '''package android.os;
public final class Build { public static final class VERSION { public static final int SDK_INT = Integer.parseInt("36"); } }
''',
    'android/os/VibrationAttributes': '''package android.os;
public final class VibrationAttributes {
    public static final int USAGE_MEDIA = 0x13;
    public static final class Builder {
        public Builder setUsage(int u) { return this; }
        public VibrationAttributes build() { return new VibrationAttributes(); }
    }
}
''',
    'android/os/VibrationEffect': '''package android.os;
public final class VibrationEffect { public static VibrationEffect createOneShot(long ms, int amp) { return new VibrationEffect(); } }
''',
    'android/os/Vibrator': '''package android.os;
public final class Vibrator {
    private final String name; private final java.util.List<String> moved;
    public Vibrator(String name, java.util.List<String> moved) { this.name = name; this.moved = moved; }
    public boolean hasVibrator() { return true; }
    public boolean hasAmplitudeControl() { return true; }
    public void vibrate(VibrationEffect e) { moved.add(name); }
    public void vibrate(VibrationEffect e, VibrationAttributes a) { moved.add(name); }
    public void cancel() { }
}
''',
    'android/os/VibratorManager': '''package android.os;
public final class VibratorManager {
    private final Vibrator own;
    public VibratorManager(Vibrator own) { this.own = own; }
    public Vibrator getDefaultVibrator() { return own; }
    public int[] getVibratorIds() { return own == null ? new int[0] : new int[] {0}; }
}
''',
    'android/view/InputDevice': '''package android.view;
public final class InputDevice {
    private static final java.util.Map<Integer, InputDevice> ALL = new java.util.HashMap<>();
    private final String name; private final int vendor; private final boolean external; private final android.os.VibratorManager vibrators;
    private InputDevice(String name, int vendor, boolean external, android.os.Vibrator own) {
        this.name = name; this.vendor = vendor; this.external = external; vibrators = new android.os.VibratorManager(own);
    }
    public static void add(int id, String name, int vendor, boolean external, android.os.Vibrator own) { ALL.put(id, new InputDevice(name, vendor, external, own)); }
    public static InputDevice getDevice(int id) { return ALL.get(id); }
    public String getName() { return name; }
    public int getVendorId() { return vendor; }
    public int getProductId() { return 1; }
    public boolean isExternal() { return external; }
    public android.os.VibratorManager getVibratorManager() { return vibrators; }
}
''',
    'dev/peanuts/app/Native': '''package dev.peanuts.app;
final class Native {
    static final java.util.Map<Integer, Integer> PLAYER = new java.util.HashMap<>();
    static final java.util.List<String> SAID = new java.util.ArrayList<>();
    static String routed;   // the last player told to the host, + with a motor
    static void reset() { PLAYER.clear(); SAID.clear(); routed = null; }
    static boolean setRumbleListener(Object l) { return true; }
    static void rumbleRoute(int player, boolean on) { SAID.add("route " + player + " " + on); routed = player + (on ? "+" : "-"); }
    static int devicePlayer(int device) { return PLAYER.getOrDefault(device, -1); }
    static void note(String s) { SAID.add(s); }
}
''',
    'dev/peanuts/app/Prefs': '''package dev.peanuts.app;
final class Prefs { static boolean controllerOnly; static boolean rumbleControllerOnly(android.content.Context c) { return controllerOnly; } }
''',
    'dev/peanuts/controllers/PadPrefs': '''package dev.peanuts.controllers;
public final class PadPrefs {
    public static PadKind kind(android.view.InputDevice d) { return PadKind.of(d.getVendorId(), d.getProductId(), d.getName(), d.isExternal()); }
    public static PadSetup get(android.content.Context c, android.view.InputDevice d) { return new PadSetup(); }
}
''',
}


class Source(unittest.TestCase):
    def test_off_unless_the_player_turns_it_on(self):
        prefs = (NX / 'Prefs.java').read_text(encoding='utf-8')
        self.assertIn('static boolean rumbleControllerOnly(Context c) { return of(c).getBoolean("rumble_controller_only", false); }', prefs)
        self.assertIn('of(c).edit().putBoolean("rumble_controller_only", on).commit();', prefs, 'the game reads it in its own process')

    def test_the_page_has_the_switch(self):
        page = (CTL / 'ControllersActivity.java').read_text(encoding='utf-8')
        both, only, mapping = (page.index(s) for s in ('"Rumble in games"', '"Rumble on the controller only"', '"Button mapping for every game"'))
        self.assertTrue(both < only < mapping, 'under the switch it belongs to')
        self.assertIn('only.toggle(this, ControllersBridge.rumbleControllerOnly(this), (b, on) -> { ControllersBridge.rumbleControllerOnly(this, on);', page)

    def test_a_running_game_takes_the_change(self):
        game = (NX / 'GameActivity.java').read_text(encoding='utf-8')
        back = game[game.index('protected void onResume()'):]
        self.assertIn('if (rumble != null) rumble.reroute(pads);', back[:back.index('\n    }\n')], 'back from the Controllers page')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.dir.cleanup)
        src = Path(cls.dir.name, 'src')
        for name, text in STUBS.items():
            f = src / f'{name}.java'
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text, encoding='utf-8')
        files = [*src.rglob('*.java'), NX / 'Rumble.java', CTL / 'PadKind.java', CTL / 'PadSetup.java', APP / 'jvmtest/java/dev/peanuts/app/RumbleJvmTest.java']
        c = subprocess.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', cls.dir.name, *map(str, files)], capture_output=True, text=True)
        if c.returncode: raise AssertionError(c.stdout + c.stderr)

    def go(self, what):
        r = subprocess.run(['java', '-cp', self.dir.name, 'dev.peanuts.app.RumbleJvmTest', what], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout.strip(), 'ok')

    def test_off_nothing_changes(self): self.go('default')

    def test_on_the_phone_stays_still(self): self.go('only')


if __name__ == '__main__':
    unittest.main()
