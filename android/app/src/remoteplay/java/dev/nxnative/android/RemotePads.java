package dev.nxnative.android;

import android.util.Log;
import android.view.KeyEvent;
import android.view.MotionEvent;

import io.github.rasulnurmamedow.moonlighthost.GamepadState;

/**
 * PEANUTS: Remote Play's controllers. Each Moonlight controller is a device of its own for the host (Native.deviceAdded), so the host's slot arbitration
 * (input_android.c, pad_slots) gives it the next free player, P2 when the Retroid's own controller is P1, and it never writes into another player's state.
 * Its buttons go in as the Android key codes of the same position (Moonlight sends an Xbox layout: A is the bottom face button), its sticks and triggers as
 * the axes a gamepad's MotionEvent carries, so Peanuts maps them as it maps a Bluetooth controller. Guide (Home) is not passed on: the remote player does
 * not reach the console's menu. Called on the host library's input thread; the host's input calls take their own lock.
 */
final class RemotePads {
    private static final String TAG = RemotePlay.TAG;
    /** Device IDs for the remote controllers: far above the small IDs Android gives its input devices */
    private static final int DEVICE_BASE = 0x7E5D0000, MAX = 16;
    /** Moonlight button bit, Android key code */
    private static final int[] KEYS = {
            GamepadState.A, KeyEvent.KEYCODE_BUTTON_A, GamepadState.B, KeyEvent.KEYCODE_BUTTON_B,
            GamepadState.X, KeyEvent.KEYCODE_BUTTON_X, GamepadState.Y, KeyEvent.KEYCODE_BUTTON_Y,
            GamepadState.LB, KeyEvent.KEYCODE_BUTTON_L1, GamepadState.RB, KeyEvent.KEYCODE_BUTTON_R1,
            GamepadState.LS_CLICK, KeyEvent.KEYCODE_BUTTON_THUMBL, GamepadState.RS_CLICK, KeyEvent.KEYCODE_BUTTON_THUMBR,
            GamepadState.START, KeyEvent.KEYCODE_BUTTON_START, GamepadState.BACK, KeyEvent.KEYCODE_BUTTON_SELECT,
            GamepadState.UP, KeyEvent.KEYCODE_DPAD_UP, GamepadState.DOWN, KeyEvent.KEYCODE_DPAD_DOWN,
            GamepadState.LEFT, KeyEvent.KEYCODE_DPAD_LEFT, GamepadState.RIGHT, KeyEvent.KEYCODE_DPAD_RIGHT,
    };
    private static final int[] AXES = {MotionEvent.AXIS_X, MotionEvent.AXIS_Y, MotionEvent.AXIS_Z, MotionEvent.AXIS_RZ,
            MotionEvent.AXIS_LTRIGGER, MotionEvent.AXIS_RTRIGGER};
    private static final float[] REST = new float[AXES.length];

    private final boolean[] added = new boolean[MAX];
    private final int[] held = new int[MAX];

    synchronized void state(GamepadState p) {
        int i = p.index;
        if (i < 0 || i >= MAX) return;
        int device = DEVICE_BASE + i;
        if (!added[i]) {
            int player = Native.deviceAdded(device, "Moonlight " + (i + 1), false);
            added[i] = true;
            Log.i(TAG, "remote controller " + i + " is player " + (player + 1));
        }
        int buttons = p.buttons & ~GamepadState.GUIDE, changed = buttons ^ held[i];
        for (int k = 0; k < KEYS.length; k += 2) {
            if ((changed & KEYS[k]) != 0) Native.key(device, KEYS[k + 1], (buttons & KEYS[k]) != 0);
        }
        held[i] = buttons;
        // Moonlight's sticks are XInput's (y up, -32768..32767), its triggers 0..255; Android's y is down
        Native.axes(device, AXES, new float[]{p.leftStickX / 32767f, -p.leftStickY / 32767f, p.rightStickX / 32767f, -p.rightStickY / 32767f,
                p.leftTrigger / 255f, p.rightTrigger / 255f});
    }

    /** The controller left (or its session ended): nothing stays held, and its player is free again */
    synchronized void remove(int i) {
        if (i < 0 || i >= MAX || !added[i]) return;
        int device = DEVICE_BASE + i;
        for (int k = 0; k < KEYS.length; k += 2) if ((held[i] & KEYS[k]) != 0) Native.key(device, KEYS[k + 1], false);
        Native.axes(device, AXES, REST);
        Native.deviceRemoved(device);
        held[i] = 0;
        added[i] = false;
        Log.i(TAG, "remote controller " + i + " removed");
    }

    synchronized void removeAll() {
        for (int i = 0; i < MAX; i++) remove(i);
    }
}
