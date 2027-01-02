package dev.peanuts.app;

/** StickFloat (Sticks: Floating and Hidden, the pure rule); prints "ok" */
public final class StickFloatJvmTest {
    static void check(boolean c, String what) { if (!c) { System.err.println("FAIL: " + what); System.exit(1); } }

    // left stick, D-pad under it, A, right stick under A, L3 at the left stick's lower right as TouchControls.layout puts it (lx + diag, diag = (60 + 17 + 6) * 0.7071)
    // (pixels in an 800-wide view, as TouchControls lays them out)
    static final int[] KIND = {StickFloat.STICK, StickFloat.DPAD, 0, StickFloat.STICK, 0}, STICK = {0, 0, 0, 1, 0};
    static final float[] CX = {100, 100, 700, 700, 158.7f}, CY = {300, 450, 300, 450, 358.7f}, R = {60, 50, 25, 54, 17};
    static final int[] FLOATING = {StickFloat.FLOATING, StickFloat.FLOATING}, HIDDEN = {StickFloat.HIDDEN, StickFloat.HIDDEN};
    // mid 0: both sticks Floating; mid > 0: both Hidden, mid the view's middle (as the tests had it before each stick had its own mode)
    static int pick(int[] taken, float x, float y, float mid) { return StickFloat.pick(5, KIND, STICK, CX, CY, R, taken, x, y, mid > 0 ? HIDDEN : FLOATING, mid > 0 ? mid : 400); }
    static int pick(int[] taken, float x, float y, int[] modes) { return StickFloat.pick(5, KIND, STICK, CX, CY, R, taken, x, y, modes, 400); }
    static int hit(float x, float y) { return StickFloat.hit(5, KIND, CX, CY, R, x, y); }

    /** The stick's tilt times its time over a swipe of len ms at px pixels a ms, a finger seen at hz, on a 100 px stick: how far the camera turns */
    private static double turned(int hz, float px, int len) {
        double sum = 0;
        long last = 0;
        for (int i = 1; i * 1000L / hz <= len; i++) {
            long t = i * 1000L / hz;   // whole ms, as an event's time
            sum += StickFloat.swipe((t - last) * px, 0, t - last, 100, 1)[0] * (t - last);
            last = t;
        }
        return sum;
    }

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
        check(pick(free, 158.7f, 358.7f, 0) == -1, "on L3, inside the stick's grab too: L3, the nearer control, is the host's button");
        check(pick(free, 158.7f, 358.7f, 400) == -1, "on L3 under Hidden: still L3");
        // Hidden (mid 400): each stick takes its half of the view
        check(pick(free, 390, 100, 400) == 0, "anywhere on the left half: the left stick");
        check(pick(free, 410, 100, 400) == 3, "anywhere on the right half: the right stick");
        check(pick(free, 100, 450, 400) == -1, "the D-pad still wins on its own half");
        check(pick(free, 700, 300, 400) == -1, "A still wins");
        check(pick(leftHeld, 300, 200, 400) == -1, "a second finger on a held stick's half is not taken");
        // hit: the host's own choice with the sticks where they are drawn (pick's first step; -1: the game's touchscreen)
        check(hit(100, 300) == 0, "the left stick's centre");
        check(hit(100 + 60 * 1.35f, 300) == 0, "inside the stick's grab (1.35 radii): still the stick");
        check(hit(220, 300) == -1, "2 radii out: the touchscreen's");
        check(hit(300, 200) == -1, "Hidden's open half: the touchscreen's");
        check(hit(700, 300) == 2, "A");
        check(hit(158.7f, 358.7f) == 4, "L3, nearer than the stick");
        // settle: slop 24 px, a tap at most 400 ms
        check(StickFloat.settle(0, 0, 50, false, 24, 400) == StickFloat.WAIT, "down and still: waits");
        check(StickFloat.settle(10, 10, 2000, false, 24, 400) == StickFloat.WAIT, "a resting thumb that wobbles: still waits, never times out to the touchscreen");
        check(StickFloat.settle(30, 0, 30, false, 24, 400) == StickFloat.FLOAT, "moved past slop: the stick");
        check(StickFloat.settle(0, -25, 3000, false, 24, 400) == StickFloat.FLOAT, "rested, then moved: the stick");
        check(StickFloat.settle(5, 5, 120, true, 24, 400) == StickFloat.TAP, "lifted quickly without moving: a tap for the game");
        check(StickFloat.settle(0, 0, 400, true, 24, 400) == StickFloat.TAP, "lifted at the tap limit: still a tap");
        check(StickFloat.settle(0, 0, 900, true, 24, 400) == StickFloat.NONE, "rested and lifted without moving: nothing");
        check(StickFloat.settle(40, 0, 100, true, 24, 400) == StickFloat.FLOAT, "lifted after moving past slop in one step: the stick");
        // a button reaches 1.5 radii (#2303's feel): a touch there is the button's, never a floated stick, also on Hidden's open half
        check(hit(700 + 25 * 1.4f, 300) == 2, "1.4 radii from A: still A");
        check(pick(free, 700 + 25 * 1.4f, 300, 400) == -1, "and Hidden does not take it for the right stick");
        check(hit(700 + 25 * 1.6f, 300) == -1 && pick(free, 700 + 25 * 1.6f, 300, 400) == 3, "1.6 radii from A: the right stick's half");
        // each stick its own mode: the left Fixed takes nothing of its own, the right Hidden its half; Swipe takes its half as Hidden does
        int[] fixedHidden = {StickFloat.FIXED, StickFloat.HIDDEN}, floatSwipe = {StickFloat.FLOATING, StickFloat.SWIPE};
        check(pick(free, 220, 300, fixedHidden) == -1, "left Fixed: 2 radii out is the touchscreen's");
        check(pick(free, 100, 300, fixedHidden) == -1, "left Fixed: its centre is the host's own stick, not floated");
        check(pick(free, 410, 100, fixedHidden) == 3, "right Hidden: its half");
        check(pick(free, 220, 300, floatSwipe) == 0, "left Floating: its zone");
        check(pick(free, 390, 100, floatSwipe) == -1, "left Floating: not its whole half");
        check(pick(free, 600, 100, floatSwipe) == 3, "right Swipe: its half");
        check(pick(free, 700, 300, floatSwipe) == -1, "right Swipe: A still wins");
        check(pick(free, 100, 300, new int[] {StickFloat.FIXED, StickFloat.FIXED}) == -1, "both Fixed: nothing floats");
        check(StickFloat.mode("floating") == StickFloat.FLOATING && StickFloat.mode("swipe") == StickFloat.SWIPE && StickFloat.mode("nonsense") == StickFloat.FIXED
                && StickFloat.mode(null) == StickFloat.FIXED, "the layout's names");
        // swipe: the finger's speed, scaled by the stick's radius and the sensitivity, never past full tilt
        float[] v = StickFloat.swipe(6, 0, 16, 100, 1);
        check(Math.abs(v[0] - 0.4167f) < 1e-3 && v[1] == 0, "6 px right in 16 ms on a 100 px stick at 1x: 0.42 right (" + v[0] + ")");
        v = StickFloat.swipe(0, 6, 16, 100, 2);
        check(Math.abs(v[1] + 0.8333f) < 1e-3 && v[0] == 0, "6 px down at 2x: 0.83 down, y up is positive (" + v[1] + ")");
        v = StickFloat.swipe(30, 40, 16, 100, 1);
        check(Math.abs(Math.hypot(v[0], v[1]) - 1) < 1e-5 && Math.abs(v[0] / v[1] + 0.75f) < 1e-5 && v[1] < 0, "a fast swipe: full tilt in its direction");
        v = StickFloat.swipe(0, 0, 16, 100, 1);
        check(v[0] == 0 && v[1] == 0, "no movement: centre");
        // the same swipe turns the camera as far at every touch rate: 200 px in 1 s, each event's tilt held until the next one (60 Hz's 33 px of tilt x time; dev had 0.42 of it at 144 Hz)
        double at60 = turned(60, 0.2f, 1000);
        for (int hz : new int[] {90, 120, 144, 165, 240}) {
            double at = turned(hz, 0.2f, 1000);
            check(Math.abs(at / at60 - 1) < 0.05, "a slow swipe turns as far at " + hz + " Hz as at 60 (" + at + ", " + at60 + ")");
        }
        // a late event (a busy UI thread) holds more movement over more time: the same tilt
        check(Math.abs(StickFloat.swipe(3, 0, 16, 100, 1)[0] - StickFloat.swipe(6, 0, 32, 100, 1)[0]) < 1e-5, "two events in one: the same tilt");
        // the first movement after a rest: its time counts from when the stick went back to its centre, not from when the finger stopped
        check(StickFloat.swipe(3, 0, 5000, 100, 1)[0] == StickFloat.swipe(3, 0, StickFloat.SWIPE_REST_MS, 100, 1)[0], "after a long rest: as after SWIPE_REST_MS");
        // two events with one time stamp: no division by zero, never past full tilt
        v = StickFloat.swipe(1, 0, 0, 100, 1);
        check(v[0] > 0 && v[0] <= 1, "no time between two events (" + v[0] + ")");
        // SwipeTracker v6: zero-jelly response, Android clock-offset immunity, short-nudge deadzone clearance, fast-swipe acceleration, 2D reversal, zero beat aliasing
        StickFloat.SwipeTracker st = new StickFloat.SwipeTracker();
        float[] out = new float[2];
        // Short gentle nudge immediately clears host + Switch game deadzone (>0.24) on frame 0
        st.start(5, 0, 100, 116, 20, 140);
        check(st.tick(116, 140, 1f, out) && out[0] > 0.24f && out[0] < 0.60f && out[1] == 0, "short nudge clears game deadzone on frame 0 (" + out[0] + ")");
        st.release();
        check(!st.active(), "lift stops immediately with zero self-turning");
        // Stationary thumb with +/-0.35 px capacitive tremor stays dead still (0.0)
        st.start(0.3f, -0.3f, 500, 140); st.tick(500, 140, 1f, out);
        float maxTremor = 0;
        for (int i = 1; i <= 20; i++) {
            float sign = (i & 1) == 0 ? 1f : -1f;
            st.feed(0.30f * sign, -0.30f * sign, 500 + i * 8L);
            st.tick(500 + i * 8L, 140, 1f, out);
            maxTremor = Math.max(maxTremor, (float) Math.hypot(out[0], out[1]));
        }
        check(maxTremor < 0.05f, "stationary capacitive tremor stays silent (" + maxTremor + ")");
        st.release();
        // Smooth steady pan with horizontal arc stabilization + immunity to a single late packet + Android +16 ms clock lag, then crisp pause stop
        st.start(2.4f, -0.24f, 1000, 1016, 16, 140); st.tick(1016, 140, 1f, out);
        float prev = out[0];
        for (int i = 1; i <= 10; i++) {
            long ev = 1000 + i * 8L, wall = ev + 16;
            if (i != 6) st.feed(i == 7 ? 4.8f : 2.4f, i == 7 ? -0.48f : -0.24f, ev, wall);
            check(st.tick(wall, 140, 1f, out), "steady pan active at tick " + i);
            if (i == 6) check(Math.abs(out[0] - prev) < 0.02f, "single late packet glides without dip (" + out[0] + " vs " + prev + ")");
            check(Math.abs(out[1]) < out[0] * 0.08f, "horizontal pan suppresses accidental vertical arc (" + out[0] + ", " + out[1] + ")");
            prev = out[0];
        }
        int stopTicks = 0;
        while (st.tick(1096 + (++stopTicks) * 16L, 140, 1f, out) && stopTicks < 8) {}
        check(stopTicks <= 5 && !st.active() && out[0] == 0, "thumb pause on glass stops crisply in " + stopTicks + " ticks");
        // Fast-swipe acceleration under realistic Android +16 ms clock offset: calm pan (~0.45) rockets to >0.95 in 16 ms
        st.start(2.4f, 0, 1500, 1516, 16, 140); st.tick(1516, 140, 1f, out);
        for (int i = 1; i <= 12; i++) { long ev = 1500 + i * 8L; st.feed(2.4f, 0, ev, ev + 16); st.tick(ev + 16, 140, 1f, out); }
        float calmOut = out[0];
        for (int i = 13; i <= 15; i++) { long ev = 1500 + i * 8L; st.feed(7.0f, 0, ev, ev + 16); st.tick(ev + 16, 140, 1f, out); }
        float fastOut = out[0];
        check(calmOut > 0.35f && calmOut < 0.58f && fastOut > 0.92f, "fast swipe accelerates immediately under +16ms clock lag (" + calmOut + " -> " + fastOut + ")");
        st.release();
        // Sharp back-and-forth reversal inside 22 ms window (+15 px right then -15 px left) never cancels to zero
        st.start(5, 0, 1900, 1916, 12, 140); st.tick(1916, 140, 1f, out);
        st.feed(5, 0, 1904, 1920); st.feed(5, 0, 1908, 1924); st.tick(1924, 140, 1f, out);
        st.feed(-5, 0, 1912, 1928); st.feed(-5, 0, 1916, 1932);
        check(st.tick(1932, 140, 1f, out) && out[0] < -0.50f, "sharp opposite swipe inside window flips immediately without cancellation (" + out[0] + ")");
        st.release();
        // Mid-swipe reversal turns around cleanly without snap-jerk
        st.start(3.6f, 0, 2000, 140); st.tick(2000, 140, 1f, out);
        for (int i = 1; i <= 8; i++) { st.feed(3.6f, 0, 2000 + i * 8L); st.tick(2000 + i * 8L, 140, 1f, out); }
        st.feed(-3.6f, 0, 2072); st.tick(2072, 140, 1f, out);
        st.feed(-3.6f, 0, 2080); st.tick(2080, 140, 1f, out);
        st.feed(-3.6f, 0, 2088);
        check(st.tick(2088, 140, 1f, out) && out[0] < 0, "reversal flips direction cleanly (" + out[0] + ")");
        st.release();
        // Independent horizontal vs vertical swipe sensitivity
        st.start(3f, -3f, 2200, 140); st.tick(2200, 140, 2f, 0.5f, out);
        for (int i = 1; i <= 12; i++) { st.feed(3f, -3f, 2200 + i * 8L); st.tick(2200 + i * 8L, 140, 2f, 0.5f, out); }
        check(out[0] > 0.85f && out[1] < 0.30f, "high horizontal / low vertical sensitivity (" + out[0] + ", " + out[1] + ")");
        st.release();
        st.start(3f, -3f, 2350, 140); st.tick(2350, 140, 0.5f, 2f, out);
        for (int i = 1; i <= 12; i++) { st.feed(3f, -3f, 2350 + i * 8L); st.tick(2350 + i * 8L, 140, 0.5f, 2f, out); }
        check(out[1] > 0.80f && out[0] < 0.40f, "low horizontal / high vertical sensitivity (" + out[0] + ", " + out[1] + ")");
        st.release();
        // 45-deg diagonal look stays completely free (preserving SWIPE_Y_RATIO = 0.78)
        st.start(2.8f, -2.8f, 2500, 140); st.tick(2500, 140, 1f, out);
        for (int i = 1; i <= 12; i++) { st.feed(2.8f, -2.8f, 2500 + i * 8L); st.tick(2500 + i * 8L, 140, 1f, out); }
        check(out[0] > 0.30f && Math.abs(out[1] / out[0] - StickFloat.SWIPE_Y_RATIO) < 0.03f, "45-deg diagonal aim stays pure (" + out[0] + ", " + out[1] + ")");
        st.release();
        // 180 Hz touch IC vs 60 Hz VSync beat-frequency anti-aliasing under +16 ms clock lag: steady-state ripple < 0.01
        st.start(2, 0, 3000, 3016, 16, 140); st.tick(3016, 140, 1f, out);
        double tt = 3000, vt = 3016, lx = 0; float lo = 1, hi = 0;
        for (int f = 0; f < 16; f++) {
            vt += 16.667;
            while (tt + 5.556 <= vt - 16) { tt += 5.556; double nx = (tt - 3000) * 0.35; long ev = Math.round(tt); st.feed((float) (nx - lx), 0, ev, ev + 16); lx = nx; }
            check(st.tick(Math.round(vt), 140, 1f, out), "180Hz pan active");
            if (f >= 6) { if (out[0] < lo) lo = out[0]; if (out[0] > hi) hi = out[0]; }
        }
        check(hi - lo < 0.01f, "180Hz/60Hz beat aliasing ripple under 0.01 (" + lo + ".." + hi + ")");
        // Universal physical invariance: identical 120 dp/s finger swipe yields identical stick tilt across tablet (1.5x/60Hz), 1080p (2.75x/240Hz), and 1440p (3.5x/180Hz)
        float[] densities = {1.5f, 2.0f, 2.75f, 3.5f};
        int[] touchHz = {60, 120, 240, 180}, dispHz = {60, 90, 120, 144};
        float minDev = 1f, maxDev = 0f;
        for (int d = 0; d < densities.length; d++) {
            float dens = densities[d], rpx = StickFloat.SWIPE_REF_DP * dens, pxPerMs = 0.12f * dens;
            st.start(pxPerMs * 16f, 0, 4000, 4016, 16, rpx); st.tick(4016, rpx, 1f, out);
            double tc = 4000, vc = 4016, lastX = 0, tStep = 1000.0 / touchHz[d], vStep = 1000.0 / dispHz[d];
            while (vc < 4320) {
                vc += vStep;
                while (tc + tStep <= vc - 16) { tc += tStep; double nx = (tc - 4000) * pxPerMs; long ev = Math.round(tc); st.feed((float) (nx - lastX), 0, ev, ev + 16); lastX = nx; }
                st.tick(Math.round(vc), rpx, 1f, out);
            }
            if (out[0] < minDev) minDev = out[0];
            if (out[0] > maxDev) maxDev = out[0];
        }
        check(maxDev - minDev < 0.02f && minDev > 0.40f, "universal DPI/Hz invariance across devices (" + minDev + ".." + maxDev + ")");
        System.out.println("ok");
    }
}
