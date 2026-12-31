"""The 0079:0006 USB pad's numbered keys become ordinary gamepad buttons."""

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'app/src/main/java/dev/peanuts'
CTL = APP / 'controllers'
TEST = ROOT / 'app/src/jvmtest/java/dev/peanuts/controllers/MicrontekEventsJvmTest.java'

STUBS = {
    'InputDevice': '''package android.view;
import java.util.HashMap;
import java.util.Map;
public final class InputDevice {
    public static final int SOURCE_KEYBOARD = 0x00000101;
    public static final int SOURCE_JOYSTICK = 0x01000010;
    public static final int SOURCE_GAMEPAD = 0x00000401;
    private static final Map<Integer, InputDevice> DEVICES = new HashMap<>();
    private final int id, vendor, product, sources;
    private final boolean external, virtual;
    public InputDevice(int id, int vendor, int product, boolean external, int sources, boolean virtual) {
        this.id = id; this.vendor = vendor; this.product = product; this.external = external;
        this.sources = sources; this.virtual = virtual;
    }
    public static void clear() { DEVICES.clear(); }
    public static void add(InputDevice device) { DEVICES.put(device.id, device); }
    public static InputDevice getDevice(int id) { return DEVICES.get(id); }
    public int getVendorId() { return vendor; }
    public int getProductId() { return product; }
    public boolean isExternal() { return external; }
    public boolean isVirtual() { return virtual; }
    public boolean supportsSource(int source) { return (sources & source) == source; }
}
''',
    'KeyEvent': '''package android.view;
public final class KeyEvent {
    private final long downTime, eventTime;
    private final int action, keyCode, repeatCount, metaState, deviceId, scanCode, flags, source;
    public KeyEvent(long downTime, long eventTime, int action, int keyCode, int repeatCount, int metaState,
                    int deviceId, int scanCode, int flags, int source) {
        this.downTime=downTime; this.eventTime=eventTime; this.action=action; this.keyCode=keyCode;
        this.repeatCount=repeatCount; this.metaState=metaState; this.deviceId=deviceId;
        this.scanCode=scanCode; this.flags=flags; this.source=source;
    }
    public InputDevice getDevice() { return InputDevice.getDevice(deviceId); }
    public long getDownTime() { return downTime; }
    public long getEventTime() { return eventTime; }
    public int getAction() { return action; }
    public int getKeyCode() { return keyCode; }
    public int getRepeatCount() { return repeatCount; }
    public int getMetaState() { return metaState; }
    public int getDeviceId() { return deviceId; }
    public int getScanCode() { return scanCode; }
    public int getFlags() { return flags; }
    public int getSource() { return source; }
}
''',
}


class Source(unittest.TestCase):
    def test_setup_and_game_normalize_before_reading_keys(self):
        controllers = (CTL / 'ControllersActivity.java').read_text(encoding='utf-8')
        game = (APP / 'app/GameActivity.java').read_text(encoding='utf-8')
        setup = controllers[controllers.index('@Override public boolean dispatchKeyEvent(KeyEvent e) {'):]
        gameplay = game[game.index('@Override public boolean dispatchKeyEvent(KeyEvent e) {'):]
        self.assertLess(setup.index('MicrontekEvents.normalize(e)'), setup.index('InputDevice d = active();'))
        self.assertLess(gameplay.index('MicrontekEvents.normalize(e)'), gameplay.index('InGamePanel.minusKey('))
        self.assertLess(gameplay.index('MicrontekEvents.normalize(e)'), gameplay.index('int k = e.getKeyCode();'))


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_numbered_buttons_keep_device_and_down_up(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d, 'src/android/view')
            src.mkdir(parents=True)
            for name, text in STUBS.items():
                (src / f'{name}.java').write_text(text, encoding='utf-8')
            files = [*src.glob('*.java'), CTL / 'MicrontekButtons.java', CTL / 'MicrontekEvents.java', TEST]
            compiled = subprocess.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, *map(str, files)],
                                      capture_output=True, text=True)
            self.assertEqual(compiled.returncode, 0, compiled.stdout + compiled.stderr)
            result = subprocess.run(['java', '-cp', d, 'dev.peanuts.controllers.MicrontekEventsJvmTest'],
                                    capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(result.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
