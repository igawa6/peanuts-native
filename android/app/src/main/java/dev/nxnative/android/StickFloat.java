package dev.nxnative.android;

/**
 * Sticks: Floating and Hidden, the pure rule (TouchControls): which stick a new touch takes. It runs the host's own hit test first (input_map.c hit(): the control
 * nearest in its radii within its grab, 1 for a button, 1.3 for the D-pad, 1.4 for a stick), so the launcher never floats a touch the host gives a button or the D-pad.
 * Otherwise the touch floats the nearest free stick whose zone holds it: Floating, ZONE radii around the stick; Hidden, the stick's half of the view. TouchControls then
 * sends that pointer shifted by (stick centre − touch-down point), so the host sees it come down on the stick's centre and tilts the stick from there: no host change,
 * every host build takes it.
 * Plain Java, no Android: dm/tools/tests/test_android_sticks.py runs StickFloatJvmTest on it.
 */
final class StickFloat {
    static final int STICK = 1, DPAD = 2;   // input_map.h NXT_*
    // ponytail: a fixed zone, in the stick's radii; it takes touches that would otherwise be the game's touchscreen. Widen it if thumbs miss the stick, narrow it if a game loses its touchscreen near the edges
    static final float ZONE = 2.5f;
    private StickFloat() {}

    /** The control (index) a touch down at (x, y) floats, or -1 (the host picks a button or the D-pad, or no free stick's zone holds it). taken[s]: the pointer
     *  floating stick s (0 left, 1 right), -1 when it is free. mid: Hidden, the view's middle (a stick takes every touch on its side of it); 0, Floating (ZONE radii) */
    static int pick(int n, int[] kind, int[] stick, float[] cx, float[] cy, float[] r, int[] taken, float x, float y, float mid) {
        int host = -1, best = -1; float hd = 0, bd = 0;
        for (int i = 0; i < n; i++) {
            float d = (float) Math.hypot(x - cx[i], y - cy[i]) / r[i];
            float grab = kind[i] == STICK ? 1.4f : kind[i] == DPAD ? 1.3f : 1f;
            if (d <= grab && (host < 0 || d < hd)) { host = i; hd = d; }
            boolean in = mid > 0 ? (x < mid) == (cx[i] < mid) : d <= ZONE;
            if (kind[i] == STICK && taken[stick[i]] < 0 && in && (best < 0 || d < bd)) { best = i; bd = d; }
        }
        return host >= 0 && kind[host] != STICK ? -1 : best;
    }
}
