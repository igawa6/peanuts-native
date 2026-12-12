package dev.nxnative.android;

/** Proper rotations for controller motion; apply the same frame to acceleration and angular velocity. */
final class PadMotionAxes {
    private PadMotionAxes() {}
    // hid-nintendo's integrated controller sensors retain the half turn from #117. Separate raw IMUs
    // put physical pitch on Y and need a quarter turn instead. Both are proper rotations about Z.
    static final int NINTENDO_VENDOR = 0x057e;
    static int frame(int vendor, boolean separateSensor) {
        return vendor != NINTENDO_VENDOR ? 0 : separateSensor ? 2 : 1;
    }
    // A separate raw IMU reports physical pitch on Y. Preserve the existing integrated-sensor frame.
    static float x(int frame, float x, float y) { return frame == 2 ? -y : frame == 1 ? -x : x; }
    static float y(int frame, float x, float y) { return frame == 2 ? x : frame == 1 ? -y : y; }
}
