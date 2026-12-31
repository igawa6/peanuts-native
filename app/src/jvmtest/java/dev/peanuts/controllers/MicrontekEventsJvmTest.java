package dev.peanuts.controllers;

import android.view.InputDevice;
import android.view.KeyEvent;

public final class MicrontekEventsJvmTest {
    private static final int[] MAPPED = {99, 97, 96, 100, 102, 103, 104, 105, 109, 108, 106, 107};

    public static void main(String[] args) {
        InputDevice.clear();
        int[] ids = {13, 16, 20, 21};
        for (int id : ids) InputDevice.add(new InputDevice(id, 0x79, 6, true, InputDevice.SOURCE_JOYSTICK, false));
        for (int id : ids) for (int i = 0; i < MAPPED.length; i++) for (int action : new int[]{0, 1}) {
            KeyEvent original = new KeyEvent(10, 11, action, 188 + i, 0, 2, id, 290 + i, 8, 0x101);
            KeyEvent result = MicrontekEvents.normalize(original);
            check(result.getDeviceId() == id && result.getAction() == action && result.getKeyCode() == MAPPED[i], "button mapping and device id");
            check(result.getDownTime() == 10 && result.getEventTime() == 11 && result.getRepeatCount() == 0, "event timing");
            check(result.getMetaState() == 2 && result.getScanCode() == 290 + i && result.getFlags() == 8, "event metadata");
            check(result.getSource() == InputDevice.SOURCE_GAMEPAD, "normalized source");
        }

        KeyEvent unchanged = new KeyEvent(1, 2, 0, 190, 0, 0, 1, 0, 0, 0x101);
        check(MicrontekEvents.normalize(unchanged) == unchanged, "unknown device");
        InputDevice.add(new InputDevice(2, 0x78, 6, true, InputDevice.SOURCE_JOYSTICK, false));
        InputDevice.add(new InputDevice(3, 0x79, 7, true, InputDevice.SOURCE_JOYSTICK, false));
        InputDevice.add(new InputDevice(4, 0x79, 6, false, InputDevice.SOURCE_JOYSTICK, false));
        InputDevice.add(new InputDevice(5, 0x79, 6, true, InputDevice.SOURCE_KEYBOARD, false));
        InputDevice.add(new InputDevice(6, 0x79, 6, true, InputDevice.SOURCE_JOYSTICK, true));
        for (int id : new int[]{2, 3, 4, 5, 6}) {
            KeyEvent event = new KeyEvent(1, 2, 0, 190, 0, 0, id, 0, 0, 0x101);
            check(MicrontekEvents.normalize(event) == event, "unrelated device");
        }
        for (int key : new int[]{187, 200}) {
            KeyEvent event = new KeyEvent(1, 2, 0, key, 0, 0, 13, 0, 0, 0x101);
            check(MicrontekEvents.normalize(event) == event, "unrelated key");
        }
        System.out.println("ok");
    }

    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }
}
