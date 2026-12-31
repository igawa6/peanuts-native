package dev.peanuts.controllers;

import android.view.InputDevice;
import android.view.KeyEvent;

/** Normalizes only events from the identified external USB joystick. */
public final class MicrontekEvents {
    private MicrontekEvents() {}

    public static KeyEvent normalize(KeyEvent event) {
        InputDevice d = event.getDevice();
        if (d == null || d.isVirtual()) return event;
        int key = MicrontekButtons.translate(d.getVendorId(), d.getProductId(), d.isExternal(),
                d.supportsSource(InputDevice.SOURCE_JOYSTICK), event.getKeyCode());
        if (key == event.getKeyCode()) return event;
        return new KeyEvent(event.getDownTime(), event.getEventTime(), event.getAction(), key,
                event.getRepeatCount(), event.getMetaState(), event.getDeviceId(), event.getScanCode(),
                event.getFlags(), InputDevice.SOURCE_GAMEPAD);
    }
}
