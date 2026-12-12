package dev.nxnative.android;

import java.util.List;

/** Pair a motion-less gamepad proxy with an unambiguous same-name sensor-only device. No Android dependency. */
final class PadMotionDevices {
    private PadMotionDevices() {}
    static final class Device {
        final int id; final String name; final boolean buttons, motion;
        Device(int id, String name, boolean buttons, boolean motion) {
            this.id = id; this.name = name; this.buttons = buttons; this.motion = motion;
        }
    }
    static int sibling(int buttonId, String name, List<Device> devices) {
        if (name == null || name.trim().isEmpty()) return -1;
        int buttons = 0, sensors = 0, match = -1;
        boolean found = false;
        for (Device d : devices) {
            if (!name.equals(d.name)) continue;
            if (d.buttons) { buttons++; if (d.id == buttonId) found = true; }
            else if (d.motion) { sensors++; match = d.id; }
        }
        return found && buttons == 1 && sensors == 1 ? match : -1;
    }
}
