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

    /** A Swipe stick as TouchControls has it (send, turn, restStick, stopSwipe), and what the game sees of it: whole ms as an event's time, a 150 px stick, a touch that waits
     *  for its first 24 px, the timer that ends a tilt, and the host's pointer. The host takes a tilt under 0.1 for the centre (input_map.c STICK_DEAD) */
    private static final class Camera {
        final StickFloat.Swipe s = new StickFloat.Swipe();
        final float sens;
        long now, over, event;       // the timer's time (0: not set), the finger's last event
        boolean pointer;             // the host has the stick's pointer down
        int came;                    // how often it came down
        double x, y, turned;         // the tilt the host has, and how far the camera turned, in ms of full tilt (to the right: +)
        long tilted;                 // until when the stick was tilted
        Camera(float sens) { this.sens = sens; }

        void turn() {
            over = s.hold > 0 ? now + s.hold : 0;
            int act = s.tell();
            check(act != StickFloat.Swipe.DOWN || !pointer, "a pointer that is down does not come down again");
            check(act != StickFloat.Swipe.MOVE && act != StickFloat.Swipe.UP || pointer, "only a pointer that is down moves or lifts");
            if (act == StickFloat.Swipe.DOWN) came++;
            if (act != StickFloat.Swipe.NOTHING) { pointer = act != StickFloat.Swipe.UP; x = pointer ? s.x : 0; y = pointer ? s.y : 0; }
            double m = Math.hypot(x, y);
            check(m <= 1 + 1e-5 && (m == 0 || m >= StickFloat.SWIPE_LEAST - 1e-5), "no tilt, or one a game sees (" + m + ")");
            check(pointer == (m > 0) && pointer == (over > 0) && over <= now + StickFloat.SWIPE_OWED_MS, "tilted only with its pointer down and a time set to end it, SWIPE_OWED_MS at most");
        }
        void stop() { s.rest(); turn(); }   // the timer, and whatever lets go of every finger
        void to(long t) {
            for (; now < t; now++) {
                if (over > 0 && now >= over) stop();
                if (pointer) { turned += x; tilted = now + 1; check(now < event + StickFloat.SWIPE_OWED_MS, "never tilted SWIPE_OWED_MS after the finger's last event"); }
            }
        }
        /** A finger comes down now, seen at hz it moves dist pixels to the right (below 0: left) at v pixels a second, and lifts or stays down. The time is then that of its last movement */
        void swipe(int hz, double v, double dist, boolean lift) {
            long down = now, end = down + Math.round(Math.abs(dist) / v * 1000);
            boolean waits = true;
            double at = 0;
            for (long i = 1; now < end; i++) {
                to(Math.min(end, down + i * 1000 / hz));
                double px = now == end ? dist : Math.signum(dist) * v * (now - down) / 1000;
                boolean up = lift && now == end;
                event = now;
                if (waits) {
                    if (StickFloat.settle((float) px, 0, now - down, up, 24, 400) != StickFloat.FLOAT) continue;
                    waits = false; s.from(0, 0, down);
                }
                if (up) s.lift((float) px, 0, now, 150, sens); else if (px != at) s.move((float) px, 0, now, 150, sens);
                at = px;
                turn();
            }
        }
    }
    /** How far the camera turns for one swipe, and in ranOn how long it still turns after the finger's last movement */
    private static double turned(int hz, double v, double dist, float sens, boolean lift) {
        Camera c = new Camera(sens);
        c.swipe(hz, v, dist, lift);
        long end = c.now;
        c.to(end + 1000);
        ranOn = Math.max(0, c.tilted - end);
        return c.turned;
    }
    private static long ranOn;
    /** The same for a finger that turns as far as it moved: SWIPE_FRAME_MS for each SWIPE_SCALE of the stick's radius */
    private static double worth(double dist, float sens) { return sens * dist / 150 / StickFloat.SWIPE_SCALE * StickFloat.SWIPE_FRAME_MS; }
    private static StickFloat.Swipe moved(float dx, float dy, long ms, float r, float sens) { StickFloat.Swipe s = new StickFloat.Swipe(); s.move(dx, dy, ms, r, sens); return s; }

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
        StickFloat.Swipe v = moved(6, 0, 16, 100, 1);
        check(Math.abs(v.x - 0.4167f) < 1e-3 && v.y == 0, "6 px right in 16 ms on a 100 px stick at 1x: 0.42 right (" + v.x + ")");
        v = moved(0, 6, 16, 100, 2);
        check(Math.abs(v.y + 0.8333f) < 1e-3 && v.x == 0, "6 px down at 2x: 0.83 down, y up is positive (" + v.y + ")");
        v = moved(30, 40, 16, 100, 1);
        check(Math.abs(Math.hypot(v.x, v.y) - 1) < 1e-5 && Math.abs(v.x / v.y + 0.75f) < 1e-5 && v.y < 0, "a fast swipe: full tilt in its direction");
        // a late event (a busy UI thread) holds more movement over more time: the same tilt
        check(Math.abs(moved(3, 0, 16, 100, 1).x - moved(6, 0, 32, 100, 1).x) < 1e-5, "two events in one: the same tilt");
        // the first movement after a rest: its time does not count the rest
        check(moved(9, 0, 5000, 100, 1).x == moved(9, 0, StickFloat.SWIPE_MAX_MS, 100, 1).x, "after a long rest: as after SWIPE_MAX_MS");
        v = moved(1, 0, 0, 100, 1);
        check(v.x > 0 && v.x <= 1, "no time between two events: no division by zero, never past full tilt (" + v.x + ")");
        // the same distance turns the camera as far at every finger speed and touch rate, whether the finger stays down or lifts at its end (450 px: 333 ms of full tilt). By speed
        // alone a finger under 135 px a second turned nothing (the host's dead spot), and one of 3,000 px a second 60 % (past full tilt, the rest was forgotten)
        for (int hz : new int[] {60, 90, 120, 144, 240}) for (int px : new int[] {30, 60, 100, 130, 200, 270, 500, 900, 1350, 2000, 3000}) for (boolean lift : new boolean[] {false, true}) {
            double t = turned(hz, px, 450, 1, lift), w = worth(450, 1);
            String is = "450 px at " + px + " px a second, " + hz + " Hz, " + (lift ? "lifted" : "down") + ": ";
            check(Math.abs(t / w - 1) < 0.055, is + Math.round(t) + " ms of full tilt, not " + Math.round(w));
            check(ranOn <= (px <= 1350 ? 45 : StickFloat.SWIPE_OWED_MS), is + "the camera stops with the finger (a tilt's shortest time later at most), or once what it owes is turned (" + ranOn + " ms)");
        }
        // ... and by the sensitivity's share of it, 25 to 300 %, while full tilt is enough for that
        for (float sens : new float[] {0.25f, 0.5f, 2, 3}) for (int px : new int[] {60, 130, 400}) for (boolean lift : new boolean[] {false, true}) {
            double t = turned(120, px, 900, sens, lift), w = worth(900, sens);
            check(Math.abs(t / w - 1) < 0.055, "900 px at " + px + " px a second, sensitivity " + sens + ": " + Math.round(t) + " ms of full tilt, not " + Math.round(w));
        }
        // a flick: far more than full tilt can turn while it lasts. The camera turns on after the lift, for SWIPE_OWED_MS at most
        for (float sens : new float[] {1, 3}) for (int ms : new int[] {100, 150, 250}) {
            double t = turned(120, 450000. / ms, 450, sens, true), full = Math.min(worth(450, sens), ms + StickFloat.SWIPE_OWED_MS);
            check(t > full - 20 && t < full + 20, "450 px in " + ms + " ms, lifted, sensitivity " + sens + ": " + Math.round(t) + " ms of full tilt, not " + Math.round(full));
            check(ranOn <= StickFloat.SWIPE_OWED_MS && (sens < 3 || ranOn > 230), "on for " + ranOn + " ms");
        }
        // flick after flick, the next finger down before the last one's turn is over: every flick counts in full, and the stick's pointer stays down from one to the next
        for (int gap : new int[] {10, 40, 80}) {
            Camera c = new Camera(1);
            for (int i = 0; i < 4; i++) { c.swipe(120, 3000, 300, true); c.to(c.now + gap); }
            check(c.came == 1, "gaps of " + gap + " ms: one turn, not " + c.came);
            c.to(c.now + 1000);
            double w = Math.min(4 * worth(300, 1), 4 * 100 + 3 * gap + StickFloat.SWIPE_OWED_MS);
            check(Math.abs(c.turned / w - 1) < 0.055, "gaps of " + gap + " ms: " + Math.round(c.turned) + " ms of full tilt, not " + Math.round(w));
        }
        // the next finger the other way: what the first one is owed is dropped once it moves, not when it comes down
        Camera c = new Camera(1);
        c.swipe(120, 3000, 450, true);
        double before = c.turned;
        c.to(c.now + 20);
        check(c.turned > before + 19, "a finger that waits does not disturb the turn");
        c.swipe(120, 1000, -30, false);
        check(c.x < 0, "turned back with the new finger (" + c.x + ")");
        // lifted with nothing owed: the centre at once, not when the tilt's time is over
        c = new Camera(1);
        c.swipe(120, 500, 200, false);
        check(c.pointer && c.over > c.now + 9, "a finger that goes on moving: the tilt lasts until its next movement");
        c.to(c.now + 9);
        c.s.lift(200, 0, c.now, 150, 1); c.turn();
        check(!c.pointer, "nothing owed: the pointer goes up with the finger");
        c.swipe(120, 60, 100, false); c.to(c.now + 500);
        c.s.lift(100, 0, c.now, 150, 1); c.turn();
        check(!c.pointer && c.over == 0, "lifted after a rest: nothing");
        // a last step back as the finger leaves the glass is no turning back; the movement of a touch that has no other event is its lift's
        c = new Camera(1);
        c.swipe(120, 3000, 450, false);
        c.s.lift(448, 0, c.now, 150, 1); c.turn();
        check(c.x == 1 && c.over > c.now + 150, "2 px back at the lift: turns on (" + (c.over - c.now) + " ms)");
        c = new Camera(1);
        c.s.from(0, 0, 0); c.to(30); c.event = 30; c.s.lift(-90, 0, 30, 150, 1); c.turn();
        check(c.x == -1 && c.over > c.now + 60, "90 px in one event with the lift: turned after it");
        // whatever lets go of every finger (TouchControls.stopSwipe) ends the turn at once: while the finger moves, while it is still, after the lift, and with the next finger waiting.
        // What was owed does not come back with the next movement
        for (int when = 0; when < 4; when++) {
            c = new Camera(3);
            c.swipe(120, 3000, 450, when > 1);
            if (when % 2 == 1) c.to(c.now + 100);
            if (when == 3) c.s.from(0, 0, c.now);
            check(c.pointer && c.x == 1, "still turning");
            before = c.turned;
            c.stop();
            check(!c.pointer && c.x == 0 && c.over == 0, "let go: the pointer is up and nothing runs");
            c.stop();
            c.to(c.now + 500);
            check(c.turned == before && c.s.tell() == StickFloat.Swipe.NOTHING, "and it stays so");
            c.event = c.now; c.s.from(0, 0, c.now - 8); c.s.move(0, 5, c.now, 150, 1); c.turn();
            check(c.pointer && c.x == 0 && c.y < 0, "the next movement counts on its own");
        }
        // any order of events: the checks in Camera
        java.util.Random n = new java.util.Random(2594);
        for (int run = 0; run < 200; run++) {
            c = new Camera(0.25f + n.nextFloat() * 2.75f);
            float fx = 0, fy = 0;
            boolean down = false;
            for (int i = 0; i < 500; i++) {
                c.to(c.now + (n.nextInt(20) == 0 ? n.nextInt(400) : n.nextInt(12)));
                int k = n.nextInt(40);
                if (k == 0) { c.stop(); continue; }
                float to = n.nextInt(4) == 0 ? 200 : 12;
                if (!down) { c.s.from(fx, fy, c.now); down = true; continue; }
                fx += (n.nextFloat() - 0.3f) * to; fy += (n.nextFloat() - 0.5f) * to;
                c.event = c.now;
                if (k < 4) { c.s.lift(fx, fy, c.now, 150, c.sens); down = false; } else c.s.move(fx, fy, c.now, 150, c.sens);
                c.turn();
            }
            c.to(c.now + (long) StickFloat.SWIPE_OWED_MS + 1);
            check(!c.pointer, "at rest in the end");
        }
        // turning back turns the camera back at once, whatever it still owed
        v = new StickFloat.Swipe();
        for (int i = 1; i <= 50; i++) v.move(60 * i, 0, 8 * i, 150, 3);
        check(v.x == 1, "full tilt");
        v.move(60 * 50 - 3, 0, 8 * 51, 150, 3);
        check(v.x < 0 && v.hold < 40, "turned back: the camera follows at once (" + v.x + ")");
        // a slow finger's first movements add up; the tilt they make lasts a frame at 30 fps at least. A rest ends it, with nothing left over
        v = new StickFloat.Swipe();
        int i = 0;
        for (; i < 100 && v.hold == 0; i++) { check(v.x == 0, "too little for a tilt yet"); v.move(0.5f * (i + 1), 0, 8 * (i + 1), 150, 1); }
        check(Math.abs(v.x - StickFloat.SWIPE_LEAST) < 1e-5 && v.hold >= StickFloat.SWIPE_PULSE_MS && v.hold < 40, "then the least tilt, " + v.hold + " ms");
        v.rest();
        check(v.x == 0 && v.y == 0 && v.hold == 0, "at rest: the centre");
        v.move(0.5f * (i + 1), 0, 8 * (i + 1), 150, 1);
        check(v.hold == 0 && v.x == 0, "and nothing owed");
        System.out.println("ok");
    }
}
