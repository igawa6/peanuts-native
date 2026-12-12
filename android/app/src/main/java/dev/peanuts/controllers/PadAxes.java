package dev.peanuts.controllers;

import java.util.function.IntPredicate;

/**
 * Where a controller's right stick and triggers are, from the axes it has (InputDevice.getMotionRange), as the host reads them in a game (input_map.c,
 * nxin_pad_axes), so the page shows what a game gets. The right stick is on Z / RZ when it has them (Android's key layouts, with the triggers on LTRIGGER /
 * RTRIGGER), else on RX / RY (generic HID pads). But RX, RY, Z and RZ with none of LTRIGGER, RTRIGGER, BRAKE and GAS is Linux's xpad layout (an Xbox pad
 * Android has no key layout for, through its Generic.kl: "Generic X-Box pad"): RX / RY are its right stick and Z / RZ its triggers, centred axes that read
 * -1 released. Plain Java, so ControllerPageJvmTest checks it on the JVM.
 */
public final class PadAxes {
    // MotionEvent's AXIS_* (input_map.h's AA_*)
    static final int Z = 11, RX = 12, RY = 13, RZ = 14, LTRIGGER = 17, RTRIGGER = 18, GAS = 22, BRAKE = 23;

    private PadAxes() {}

    /** Z / RZ are the triggers: the xpad layout (RX, RY, Z and RZ, and no trigger axis) */
    public static boolean zTriggers(IntPredicate has) {
        return has.test(RX) && has.test(RY) && has.test(Z) && has.test(RZ) && !has.test(LTRIGGER) && !has.test(RTRIGGER) && !has.test(BRAKE) && !has.test(GAS);
    }

    /** The right stick is on Z / RZ: the controller has either and is not the xpad layout. Else it is on RX / RY */
    public static boolean zStick(IntPredicate has) { return (has.test(Z) || has.test(RZ)) && !zTriggers(has); }

    /** A trigger on Z / RZ: -1..1 as 0..1, so a released one (-1) reads 0 */
    public static float trigger(float v) { return (Math.max(-1f, Math.min(1f, v)) + 1) / 2; }
}
