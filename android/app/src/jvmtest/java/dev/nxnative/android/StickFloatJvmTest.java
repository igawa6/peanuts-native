package dev.nxnative.android;

/** StickFloat (Sticks: Floating and Hidden, the pure rule); prints "ok" */
public final class StickFloatJvmTest {
    static void check(boolean c, String what) { if (!c) { System.err.println("FAIL: " + what); System.exit(1); } }

    // left stick, D-pad under it, A, right stick under A (pixels in an 800-wide view, as TouchControls lays them out)
    static final int[] KIND = {StickFloat.STICK, StickFloat.DPAD, 0, StickFloat.STICK}, STICK = {0, 0, 0, 1};
    static final float[] CX = {100, 100, 700, 700}, CY = {300, 450, 300, 450}, R = {60, 50, 25, 54};
    static int pick(int[] taken, float x, float y, float mid) { return StickFloat.pick(4, KIND, STICK, CX, CY, R, taken, x, y, mid); }

    public static void main(String[] a) {
        int[] free = {-1, -1}, leftHeld = {7, -1};
        // Floating (mid 0): ZONE radii around each stick
        check(pick(free, 100, 300, 0) == 0, "on the left stick's centre");
        check(pick(free, 220, 300, 0) == 0, "2 radii out: past the host's grab, inside the zone");
        check(pick(free, 100 + 60 * 2.6f, 300, 0) == -1, "past the zone");
        check(pick(free, 100, 450, 0) == -1, "on the D-pad: the host's, never floated");
        check(pick(free, 100, 386, 0) == -1, "in the stick's zone but the D-pad's grab (1.28 radii): the host gives it the D-pad");
        check(pick(free, 100, 375, 0) == 0, "in the stick's grab, past the D-pad's (1.5 radii): the stick");
        check(pick(free, 700, 300, 0) == -1, "on A");
        check(pick(free, 800, 450, 0) == 3, "near the right stick");
        check(pick(leftHeld, 100, 300, 0) == -1, "a stick held by another finger is not taken again");
        check(pick(leftHeld, 800, 450, 0) == 3, "the other stick still floats");
        check(pick(free, 400, 100, 0) == -1, "far from everything: the touchscreen's");
        // Hidden (mid 400): each stick takes its half of the view
        check(pick(free, 390, 100, 400) == 0, "anywhere on the left half: the left stick");
        check(pick(free, 410, 100, 400) == 3, "anywhere on the right half: the right stick");
        check(pick(free, 100, 450, 400) == -1, "the D-pad still wins on its own half");
        check(pick(free, 700, 300, 400) == -1, "A still wins");
        check(pick(leftHeld, 300, 200, 400) == -1, "a second finger on a held stick's half is not taken");
        System.out.println("ok");
    }
}
