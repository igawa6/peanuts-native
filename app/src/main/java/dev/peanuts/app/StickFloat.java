package dev.peanuts.app;

/**
 * Sticks: Floating and Hidden, the pure rule (TouchControls): which stick a new touch takes. It runs the host's own hit test first (input_map.c hit(): the control
 * nearest in its radii within its grab, 1.5 for a button, 1.3 for the D-pad, 1.4 for a stick), so the launcher never floats a touch the host gives a button or the D-pad.
 * Otherwise the touch floats the nearest free stick whose zone holds it: Floating, ZONE radii around the stick; Hidden and Swipe, the stick's half of the view.
 * Each stick has its own mode (the layout's stick "mode": fixed, floating, hidden, swipe; swipe for the right stick only). In these modes
 * TouchControls gives the host the sticks parked off the view and sends that pointer shifted by (parked centre − touch-down point), so the host sees it come down on
 * the stick's centre and tilts the stick from there: no host change, every host build takes it.
 * A floated touch waits for its first move (settle()): once it moves it is the stick, and a tap, lifted before it moves, goes to the game's touchscreen where it came
 * down (no stick there for the host), also on a stick's own spot. So Floating and Hidden take no tap from the game.
 * Swipe (the right stick, a camera): the stick follows how far the finger moves, not where it is, and the camera turns as far at every speed (Swipe).
 * Plain Java, no Android: packer/tests/test_android_sticks.py runs StickFloatJvmTest on it.
 */
final class StickFloat {
    static final int STICK = 1, DPAD = 2;   // input_map.h NXT_*
    /** A button and the ring around it (1.5 radii, the touch feel of #2303: the middle between two buttons pressed together, else the game's touch screen)
     *  never float a stick, so a stick and the buttons next to it feel the same */
    static final float BUTTON_GRAB = 1.5f;
    // shortcut: a fixed zone, in the stick's radii; a hold or a drag that starts in it is the stick's, not the game's touchscreen (a tap still reaches the game)
    // Widen it if thumbs miss the stick, narrow it if a game loses touch drags near the edges
    static final float ZONE = 2.5f;
    static final int WAIT = 0, FLOAT = 1, TAP = 2, NONE = 3;   // settle()
    /** A stick's mode, at its index in MODES (the format's names, ControlsDoc.MODES) */
    static final int FIXED = 0, FLOATING = 1, HIDDEN = 2, SWIPE = 3;
    static final String[] MODES = {"fixed", "floating", "hidden", "swipe"};
    // shortcut: a fixed scale; a finger moving one stick radius in about 100 ms (0.15 radii a 16 ms frame) tilts it fully at sensitivity 1, change it if swipes
    // feel slow or jumpy on most phones
    static final float SWIPE_SCALE = 0.15f;
    /** The time SWIPE_SCALE is measured over: a frame at 60 Hz, in ms */
    static final float SWIPE_FRAME_MS = 1000 / 60f;
    /** The shortest and the longest time between two movements Swipe counts: event times are whole ms, so a shorter one says little; a longer one is a rest */
    static final long SWIPE_MIN_MS = 4, SWIPE_MAX_MS = 60;
    // shortcut: fixed too, no game says what its dead zone is. Raise SWIPE_LEAST if slow swipes do nothing in many games, lower it if they turn the camera in steps
    /** The least tilt Swipe gives: past the host's dead spot (input_map.c STICK_DEAD, 0.1) and a small dead zone of the game's own */
    static final float SWIPE_LEAST = 0.2f;
    /** ... and for how long at least: a frame at 30 fps, so a game that reads the stick once a frame sees it */
    static final long SWIPE_PULSE_MS = 33;
    /** The most Swipe keeps for later, in ms of full tilt: the longest the camera turns on after the finger stopped or lifted */
    static final float SWIPE_OWED_MS = 250;
    private StickFloat() {}

    /** The host's own hit test (input_map.c hit()): the control nearest in its radii within its grab (BUTTON_GRAB for a button, 1.3 for the D-pad, 1.4 for a stick), or -1, the
     *  game's touchscreen */
    static int hit(int n, int[] kind, float[] cx, float[] cy, float[] r, float x, float y) {
        int host = -1; float hd = 0;
        for (int i = 0; i < n; i++) {
            float d = (float) Math.hypot(x - cx[i], y - cy[i]) / r[i], grab = kind[i] == STICK ? 1.4f : kind[i] == DPAD ? 1.3f : BUTTON_GRAB;
            if (d <= grab && (host < 0 || d < hd)) { host = i; hd = d; }
        }
        return host;
    }

    /** A mode's name (the layout's) as its index; Fixed for one this version does not know */
    static int mode(String name) {
        for (int i = 0; i < MODES.length; i++) if (MODES[i].equals(name)) return i;
        return FIXED;
    }

    /** The control (index) a touch down at (x, y) floats, or -1 (the host picks a button or the D-pad, or no free stick's zone holds it). taken[s]: the pointer
     *  floating stick s (0 left, 1 right), -1 when it is free. modes[s]: stick s's mode: Floating takes ZONE radii around it, Hidden and Swipe every touch on its
     *  side of mid (the view's middle), Fixed none (the host's own grab) */
    static int pick(int n, int[] kind, int[] stick, float[] cx, float[] cy, float[] r, int[] taken, float x, float y, int[] modes, float mid) {
        int host = hit(n, kind, cx, cy, r, x, y), best = -1; float bd = 0;
        if (host >= 0 && kind[host] != STICK) return -1;
        for (int i = 0; i < n; i++) {
            if (kind[i] != STICK) continue;
            float d = (float) Math.hypot(x - cx[i], y - cy[i]) / r[i];
            int md = modes[stick[i]];
            boolean in = md == FLOATING ? d <= ZONE : (md == HIDDEN || md == SWIPE) && (x < mid) == (cx[i] < mid);
            if (kind[i] == STICK && taken[stick[i]] < 0 && in && (best < 0 || d < bd)) { best = i; bd = d; }
        }
        return best;
    }

    /** A waiting touch (see above), now (dx, dy) from where it came down, ms after: FLOAT once it has moved past slop (the stick, tilted from where it came down);
     *  lifted (up) before that, TAP within tapMs (the game's touchscreen gets the tap) or NONE later (a thumb that rested and lifted: nothing); else WAIT */
    static int settle(float dx, float dy, long ms, boolean up, float slop, long tapMs) {
        if (Math.hypot(dx, dy) > slop) return FLOAT;
        return !up ? WAIT : ms <= tapMs ? TAP : NONE;
    }

    /**
     * Swipe, one stick: the finger's movement as the stick's tilt. A camera turns by tilt × time, so that is what a movement is worth: sens × SWIPE_FRAME_MS of full
     * tilt for each SWIPE_SCALE × r the finger moved (r the stick's radius), at every speed and touch rate. Mostly the tilt is the finger's speed. What does not fit
     * into that is owed and turned later: the part of a fast movement past full tilt, for SWIPE_OWED_MS at most, whether the finger goes on, stays down or lifts, and
     * slow movements, which no game would see as a tilt of their own, added up until they make SWIPE_LEAST for SWIPE_PULSE_MS.
     * The next finger goes on from what the last one left. Turning back drops it: the camera turns back with the finger at once.
     * The stick is tilted for hold ms and no longer: after each call here the caller tells the host (tell()) and, hold not 0, calls rest() once that time is over.
     * Whatever lets go of every finger calls rest() at once
     */
    static final class Swipe {
        /** The stick's tilt now, x right, y up, at most 1 long */
        float x, y;
        /** How long that tilt lasts if nothing else comes, in ms, SWIPE_OWED_MS at most; 0: the stick is at its centre */
        long hold;
        private float ox, oy;   // tilt × ms the finger moved and the stick has not turned yet; below 0 in the finger's direction: the last tilt was held for too long
        private long at;        // since when the stick is tilted as it is (event time)
        private float fx, fy;   // where the finger was last, and when
        private long ft;
        private boolean first;  // the finger's next movement is its first
        private boolean down;   // the host has this stick's pointer (tell)

        /** A new finger, down at (px, py) at t: its movements count from there. The stick stays as it is */
        void from(float px, float py, long t) { fx = px; fy = py; ft = t; first = true; }

        boolean still(float px, float py) { return px == fx && py == fy; }

        /** The finger moved to (px, py) at t (event times): the new tilt and its time */
        void move(float px, float py, long t, float r, float sens) {
            float k = sens * SWIPE_FRAME_MS / (SWIPE_SCALE * r), mx = (px - fx) * k, my = (fy - py) * k, ms = Math.max(SWIPE_MIN_MS, Math.min(t - ft, SWIPE_MAX_MS));
            fx = px; fy = py; ft = t; first = false;
            pay(t);
            if (mx * x + my * y < 0) ox = oy = 0;   // turned back
            float vx = mx / ms + ox / SWIPE_MAX_MS, vy = my / ms + oy / SWIPE_MAX_MS, v = (float) Math.hypot(vx, vy);   // the finger's speed, and what is owed on top
            ox += mx; oy += my;
            float o = (float) Math.hypot(ox, oy);
            if (o > SWIPE_OWED_MS) { ox *= SWIPE_OWED_MS / o; oy *= SWIPE_OWED_MS / o; o = SWIPE_OWED_MS; }
            boolean slow = v < SWIPE_LEAST;
            if (vx * mx + vy * my <= 0 || slow && (ox * mx + oy * my <= 0 || hold == 0 && o < SWIPE_LEAST * SWIPE_PULSE_MS)) { x = y = 0; hold = 0; return; }   // nothing to turn, or too little yet
            if (slow) { x = ox / o * SWIPE_LEAST; y = oy / o * SWIPE_LEAST; }
            else { x = vx / Math.max(1, v); y = vy / Math.max(1, v); }
            float owed = (ox * x + oy * y) / (x * x + y * y);   // ms at this tilt
            hold = (long) Math.ceil(Math.min(SWIPE_OWED_MS, slow ? owed : Math.max(owed, ms + SWIPE_FRAME_MS)));   // the finger's next movement may come a frame late: the tilt stays until then
        }

        /** The finger lifted at (px, py): the stick stays tilted until what is owed is turned; nothing owed, it goes to its centre now */
        void lift(float px, float py, long t, float r, float sens) {
            if (first || (px - fx) * x + (fy - py) * y > 0) move(px, py, t, r, sens);   // a small step back as the finger leaves the glass is no turning back
            pay(t);
            float o = (float) Math.hypot(ox, oy), m = (float) Math.hypot(x, y);
            if (m == 0 || ox * x + oy * y <= 0) { rest(); return; }
            x = ox / o * m; y = oy / o * m;
            hold = (long) Math.ceil(Math.min(SWIPE_OWED_MS, o / m));
        }

        /** What the stick turned since its tilt was last set is no longer owed */
        private void pay(long t) { long had = Math.min(t - at, hold); ox -= x * had; oy -= y * had; at = t; }

        /** The tilt's time is over, or every finger is let go: the centre, and nothing owed */
        void rest() { x = y = ox = oy = 0; hold = 0; }

        static final int NOTHING = -1, MOVE = 2, DOWN = 5, UP = 6;   // tell(): as MotionEvent's actions
        /** What the host has to hear of this stick's own pointer: it is down only while the stick is tilted, so a stick at its centre holds nothing in the host */
        int tell() { boolean was = down; down = hold > 0; return down ? was ? MOVE : DOWN : was ? UP : NOTHING; }
    }
}
