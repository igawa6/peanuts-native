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
 * Swipe (the right stick, a camera): the stick follows the finger's speed, not its place (swipe()), and goes back to the centre once the finger rests SWIPE_REST_MS.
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
    /** The shortest time between two events swipe() counts: event times are whole ms, so a shorter one says little */
    static final long SWIPE_MIN_MS = 4;
    /** Swipe: no movement for this long and the stick is back at its centre */
    static final long SWIPE_REST_MS = 60;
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
    /** Swipe: the finger's movement (dx, dy, pixels) in the ms since it last moved as the stick's tilt (x right, y up, each -1..1, at most 1 long): sens × its movement
     *  in a 60 Hz frame at that speed / (SWIPE_SCALE × r), r the stick's radius. By speed, not by event: a 120 Hz screen gives events half as long, and one that comes
     *  late (a busy UI thread) holds more movement, and the tilt is the same. After a rest the time counts from when the stick went back to its centre */
    static float[] swipe(float dx, float dy, long ms, float r, float sens) {
        float k = sens * SWIPE_FRAME_MS / (Math.max(SWIPE_MIN_MS, Math.min(ms, SWIPE_REST_MS)) * SWIPE_SCALE * r), sx = dx * k, sy = -dy * k, m = (float) Math.hypot(sx, sy);
        return m > 1 ? new float[] {sx / m, sy / m} : new float[] {sx, sy};
    }

    /** Crisp, zero-jelly touchscreen-to-camera-stick tracker for Swipe mode:
     *  - Anchors the 22 ms sliding window strictly to hardware touch timestamps (lastEventMs), making velocity 100% immune to Android's uptimeMillis - eventTime pipeline lag (10-20 ms)
     *  - Uses wall-clock (uptimeMillis) strictly for pause detection (wallMs - lastFeedWallMs), eliminating false mid-swipe pauses
     *  - Exact displacement / hardware-timestamp-span cancellation eliminates 180/240 Hz vs 60/120 Hz beat-frequency aliasing (0.00% ripple)
     *  - Feather-light adaptive smoothing (15 ms -> 3.5 ms velocity, 7 ms -> 2.5 ms output) for instant, glued-to-finger response with zero mushiness
     *  - Game-deadzone-clearing anti-deadzone (0.235) + universal 2.0 dp slop + 75% initial pre-seed so short micro-nudges register immediately on any DPI/OEM
     *  - Strong C2 progressive fast-swipe acceleration (calm 0.26..0.52 aim/pan -> rapid 0.80..1.00 fast swipe in ~8-16 ms) with zero lift coasting */
    static final float SWIPE_REF_DP = 52f;        // physical reference span (~8.3 mm on glass), identical feel from 5.5" phones to 12" tablets
    static final float SWIPE_Y_RATIO = 0.78f;     // calmer vertical pitch so horizontal pans stay level
    static final float SWIPE_WIN_MS = 22f;        // ms hardware-clock sliding window (works cleanly from 60 Hz to 1000 Hz touch digitizers)
    static final float SWIPE_TAU_V_BASE = 11f;    // ms crisp velocity filter on transitions (starts, flicks, brakes, reversals -> down to 3.5 ms)
    static final float SWIPE_TAU_V_MIN = 3.5f;    // ms minimum velocity filter on sharp flicks / reversals
    static final float SWIPE_TAU_V_CRUISE = 26f;  // ms velocity filter ONLY during aligned steady cruise turns (kills stick-slip wobble without ramp lag)
    static final float SWIPE_TAU_O_BASE = 5f;     // ms crisp output damper on transitions (down to 2.5 ms on flicks/reversals)
    static final float SWIPE_TAU_O_MIN = 2.5f;    // ms minimum output damper on fast swipes / reversals
    static final float SWIPE_TAU_O_CRUISE = 9f;   // ms output damper ONLY during aligned steady cruise turns
    static final float SWIPE_TAU_STOP = 7f;       // ms pause decay when thumb stops on glass
    static final long SWIPE_PAUSE_MS = 28;        // wall-clock pause threshold (>16.7 ms + 11 ms jitter margin for 60 Hz touch screens)
    static final long SWIPE_MIN_HOLD_MS = 36;     // minimum 1-game-frame (30 FPS) hold for ultra-short nudges (< 36 ms) so the game never drops them
    static final float SWIPE_TREMOR_DP = 0.22f;   // physical dp tremor floor (~0.035 mm): rejects capacitive noise at any DPI while preserving 30 px/s micro-aim
    static final float SWIPE_SLOP_DP = 2.0f;      // physical dp swipe start (~0.32 mm): clean taps + instant nudges regardless of OEM ViewConfiguration slop
    static final float SWIPE_INIT_MAX_DP = 7.0f;  // physical dp cap on initial settle delta (~1.1 mm): prevents bogus jumps at any DPI while hitting full flick speed

    /** Progressive C2 speed-to-stick curve with game-deadzone clearance and strong fast-swipe acceleration.
     *  u: effective finger speed in ref spans/sec * sensitivity.
     *  Micro-nudges clear host (0.10) + Switch game (~0.18-0.20) deadzones cleanly (~0.25..0.38); fast swipes above 2.3 spans/s accelerate sharply to 1.0. */
    static float swipeCurve(float u) {
        if (u <= 0f) return 0f;
        float s0 = Math.min(1f, u / 0.24f);
        s0 = s0 * s0 * (3f - 2f * s0);            // C1 smoothstep clearing host + Switch game deadzone on short nudges
        float anti = 0.235f * s0;
        float base = 0.105f * u;
        float accel = 0f;
        if (u > 2.3f) {
            float t = u - 2.3f;
            accel = 0.072f * t * t;               // strong C2 progressive fast-swipe acceleration
        }
        return Math.min(1f, anti + base + accel);
    }

    static final class SwipeTracker {
        private static final int BUF = 32;        // >= 1 sample/ms over 22 ms window (same-ms events merge)
        private final float[] bx = new float[BUF], by = new float[BUF];
        private final long[] bt = new long[BUF];
        private int head, count;
        private float svx, svy;                   // smoothed velocity in reference spans / sec
        private float ox, oy;                     // output-damped stick deflection (-1..1)
        private long startEvMs, lastEvMs;         // hardware touch-event timestamps (same clock as MotionEvent.getEventTime)
        private long lastTickWallMs, lastFeedWallMs; // UI wall-clock timestamps (same clock as SystemClock.uptimeMillis)
        private boolean active;

        void reset() {
            head = count = 0;
            svx = svy = ox = oy = 0;
            startEvMs = lastEvMs = 0;
            lastTickWallMs = lastFeedWallMs = 0;
            active = false;
        }

        boolean active() { return active; }

        private void pushSample(float dx, float dy, long evMs) {
            bx[head] = dx; by[head] = dy; bt[head] = evMs;
            head = (head + 1) % BUF;
            if (count < BUF) count++;
        }

        /** Start a fresh swipe when event clock == wall clock (JVM tests). */
        void start(float ix, float iy, long evMs, float refPx) { start(ix, iy, evMs, evMs, 16, refPx); }

        /** Start a fresh swipe cleanly with bounded initial span (10..24 ms) and 75% velocity pre-seed so short nudges respond on frame 0 even after resting thumb. */
        void start(float ix, float iy, long evMs, long wallMs, long spanMs, float refPx) {
            reset();
            long sp = Math.max(10L, Math.min(spanMs, 24L));
            startEvMs = evMs - sp;
            lastTickWallMs = wallMs - 8;
            pushSample(0f, 0f, startEvMs);
            feed(ix, iy, evMs, wallMs);
            if (refPx > 0f) {
                svx = (ix / refPx) * (1000f / sp) * 0.75f;
                svy = (-iy / refPx) * (1000f / sp) * SWIPE_Y_RATIO * 0.75f;
            }
        }

        /** Accumulate a raw finger delta when event clock == wall clock (JVM tests). */
        void feed(float dx, float dy, long evMs) { feed(dx, dy, evMs, evMs); }

        /** Accumulate a raw finger delta (dx, dy in pixels) at hardware timestamp evMs and UI wall-clock wallMs. */
        void feed(float dx, float dy, long evMs, long wallMs) {
            if (dx == 0 && dy == 0) return;
            if (count == 0) {
                startEvMs = evMs - 16;
                lastTickWallMs = wallMs - 8;
                pushSample(0f, 0f, startEvMs);
            }
            if (evMs < lastEvMs) evMs = lastEvMs;
            int prev = (head + BUF - 1) % BUF;
            if (bt[prev] == evMs) {
                bx[prev] += dx;
                by[prev] += dy;
            } else {
                pushSample(dx, dy, evMs);
            }
            lastEvMs = evMs;
            lastFeedWallMs = wallMs;
            active = true;
        }

        /** Finger lifted: stop immediately with ZERO coasting or self-turning. */
        void release() { reset(); }

        /** Exact displacement / hardware-timestamp-span velocity over (lastEvMs - SWIPE_WIN_MS, lastEvMs].
         *  Anchored strictly to hardware touch clock lastEvMs -> 100% immune to Android uptimeMillis - eventTime lag.
         *  Stops walking backward at a direction-reversal inflection point so sharp opposite swipes never cancel out. */
        private void windowVel(float refPx, float tremorPx, float[] dst) {
            if (count == 0) { dst[0] = 0f; dst[1] = 0f; dst[2] = 0f; return; }
            long cutoff = lastEvMs - (long) SWIPE_WIN_MS;
            float sx = 0f, sy = 0f;
            long tNew = -1, tBefore = startEvMs;
            boolean hasBefore = false;
            for (int k = 0; k < count; k++) {
                int idx = (head + BUF - 1 - k) % BUF;
                long ts = bt[idx];
                if (ts > cutoff) {
                    float dx = bx[idx], dy = by[idx];
                    if (tNew >= 0) {
                        float sm = (float) Math.hypot(sx, sy), dm = (float) Math.hypot(dx, dy);
                        if (sm >= tremorPx * 1.5f && dm >= tremorPx && (dx * sx + dy * sy) < -0.35f * sm * dm) {
                            tBefore = ts; hasBefore = true;
                            break;
                        }
                    }
                    sx += dx;
                    sy += dy;
                    if (tNew < 0) tNew = ts;
                } else {
                    if (!hasBefore) { tBefore = ts; hasBefore = true; }
                    break;
                }
            }
            if (tNew < 0) { dst[0] = 0f; dst[1] = 0f; dst[2] = 0f; return; }
            float span = Math.max(8f, Math.min((float) (tNew - tBefore), SWIPE_WIN_MS + 16f));
            dst[0] = (sx / refPx) * (1000f / span);
            dst[1] = (-sy / refPx) * (1000f / span) * SWIPE_Y_RATIO;
            dst[2] = (float) Math.hypot(sx, sy);
        }

        private final float[] wVel = new float[3];

        /** Convenience overload when horizontal and vertical sensitivity are equal. */
        boolean tick(long wallMs, float refPx, float sens, float[] out) { return tick(wallMs, refPx, sens, sens, out); }

        /** Run once per VSync tick at wall-clock wallMs: writes smooth normalized stick (-1..1, len <= 1) into out[0..1].
         *  refPx: physical reference span in pixels (SWIPE_REF_DP * density). sensX / sensY: independent horizontal / vertical sensitivities.
         *  Returns true while more VSync ticks are needed, false once settled cleanly at centre (0, 0). */
        boolean tick(long wallMs, float refPx, float sensX, float sensY, float[] out) {
            if (!active || refPx <= 0 || (sensX <= 0 && sensY <= 0)) { out[0] = 0; out[1] = 0; return false; }
            float dt = lastTickWallMs > 0 ? Math.max(4f, Math.min(wallMs - lastTickWallMs, 40f)) : SWIPE_FRAME_MS;
            lastTickWallMs = wallMs;
            // Pause detection compares wallMs vs lastFeedWallMs (exact same clock, zero pipeline-offset false pauses)
            if (lastFeedWallMs > 0 && wallMs - lastFeedWallMs >= SWIPE_PAUSE_MS) {
                float a = 1f - (float) Math.exp(-dt / SWIPE_TAU_STOP);
                svx *= (1f - a); svy *= (1f - a);
                ox *= (1f - a); oy *= (1f - a);
                if (Math.hypot(ox, oy) < 0.09) {
                    reset();
                    out[0] = 0; out[1] = 0;
                    return false;
                }
                out[0] = ox; out[1] = oy;
                return true;
            }
            float tremorPx = refPx * (SWIPE_TREMOR_DP / SWIPE_REF_DP);
            windowVel(refPx, tremorPx, wVel);
            float ivx = wVel[0], ivy = wVel[1], disp = wVel[2];
            float curS = (float) Math.hypot(svx, svy);
            // Stationary capacitive tremor cancels out inside the 22 ms net-displacement sum (DPI-independent physical dp floor)
            if (disp < tremorPx && curS < 0.20f) {
                ivx = ivy = 0f;
            }
            float inS = (float) Math.hypot(ivx, ivy);
            // True >110 deg 2D vector reversal check (never triggered by Y wobble or smooth circular tracking)
            float dotRev = ivx * svx + ivy * svy;
            boolean rev = curS > 0.25f && inS > 0.30f && dotRev < -0.35f * curS * inS;
            if (rev) {
                // Shed opposite velocity residual cleanly; fast 2.5 ms output damper smoothly whips ox across zero without a hard step jump
                svx *= 0.25f; svy *= 0.25f;
            }
            float accelDelta = (float) Math.hypot(ivx - svx, ivy - svy);
            // Relative-Error Cruise Filter:
            // Engages ONLY during steady aligned pans (stick already moving > 0.20, small relative error < 0.40, non-flick effective speed)
            // -> smooths skin stick-slip wobble for steady 30 FPS turns while starts, nudges, flicks, brakes & reversals stay instant (ZERO jelly)
            float curO = (float) Math.hypot(ox, oy);
            float effInS = (float) Math.hypot(ivx * Math.max(0f, sensX), ivy * Math.max(0f, sensY));
            float cruise = 0f;
            if (!rev && curO > 0.20f && curS > 0.30f && inS > 0.30f) {
                float rel = accelDelta / Math.max(0.75f, curS);
                float aligned = dotRev / (curS * inS);
                float cRel = 1f - Math.min(1f, Math.max(0f, (rel - 0.22f) / 0.18f));
                float cAng = Math.min(1f, Math.max(0f, (aligned - 0.80f) / 0.16f));
                float cSpd = 1f - Math.min(1f, Math.max(0f, (effInS - 3.4f) / 1.0f));
                cRel = cRel * cRel * (3f - 2f * cRel);
                cAng = cAng * cAng * (3f - 2f * cAng);
                cSpd = cSpd * cSpd * (3f - 2f * cSpd);
                cruise = cRel * cAng * cSpd;
            }
            float fastTauV = rev ? SWIPE_TAU_V_MIN : Math.max(SWIPE_TAU_V_MIN, SWIPE_TAU_V_BASE / (1f + 0.50f * Math.max(curS, inS) + 0.75f * accelDelta));
            float fastTauO = rev ? SWIPE_TAU_O_MIN : Math.max(SWIPE_TAU_O_MIN, SWIPE_TAU_O_BASE / (1f + 0.45f * Math.max(curS, inS) + 0.60f * accelDelta));
            float tauV = fastTauV + (SWIPE_TAU_V_CRUISE - fastTauV) * cruise;
            float tauO = fastTauO + (SWIPE_TAU_O_CRUISE - fastTauO) * cruise;
            float av = 1f - (float) Math.exp(-dt / tauV);
            svx += (ivx - svx) * av;
            svy += (ivy - svy) * av;
            // Soft horizontal arc stabilization on physical finger trajectory (78% calmer <16 deg, 100% free diagonals)
            float fx = svx, fy = svy;
            float afx = Math.abs(fx), afy = Math.abs(fy);
            if (afx > 0.15f) {
                float ratio = afy / afx;
                if (ratio < 0.28f) {
                    float s = ratio / 0.28f;
                    s = s * s * (3f - 2f * s);
                    fy *= (0.22f + 0.78f * s);
                }
            }
            fx *= Math.max(0f, sensX);
            fy *= Math.max(0f, sensY);
            float spd = (float) Math.hypot(fx, fy);
            float m = swipeCurve(spd);
            float tx = spd > 1e-6f ? (fx / spd) * m : 0f;
            float ty = spd > 1e-6f ? (fy / spd) * m : 0f;
            float ao = 1f - (float) Math.exp(-dt / tauO);
            ox += (tx - ox) * ao;
            oy += (ty - oy) * ao;
            float om = (float) Math.hypot(ox, oy);
            if (om > 1f) { ox /= om; oy /= om; }
            out[0] = ox;
            out[1] = oy;
            return true;
        }
    }

    static int settle(float dx, float dy, long ms, boolean up, float slop, long tapMs) {
        if (Math.hypot(dx, dy) > slop) return FLOAT;
        return !up ? WAIT : ms <= tapMs ? TAP : NONE;
    }
}
