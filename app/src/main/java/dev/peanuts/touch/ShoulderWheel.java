package dev.peanuts.touch;

import java.util.Arrays;
import java.util.List;

/**
 * A wheel owns the finger that pressed it until lift, even while crossing other controls.
 * The host sees a stationary shoulder and a second pointer for the selected direction,
 * stick or face button. Try uses the same gestures without sending any host events.
 */
public final class ShoulderWheel {
    public enum Mode {
        NORMAL("normal", "Normal"), DPAD("dpad", "D-pad"), LEFT("left", "Left stick"),
        RIGHT("right", "Right stick"), ACTION("action", "Action (XYAB)");

        public final String key, label;
        Mode(String key, String label) { this.key = key; this.label = label; }
        public boolean stick() { return this == LEFT || this == RIGHT; }
        static Mode read(Object key) {
            for (Mode m : values()) if (m.key.equals(key)) return m;
            return NORMAL;
        }
    }

    public static boolean eligible(List<String> keys) {
        if (keys == null || keys.size() != 1) return false;
        String key = keys.get(0);
        return "r".equals(key) || "l".equals(key) || "zr".equals(key) || "zl".equals(key);
    }

    // Clockwise from up. Slots 0..3 are X A B Y, then a D-pad and the two sticks.
    public static final String[] FACES = {"X", "A", "B", "Y"};
    public static final int[] DX = {0, 1, 0, -1}, DY = {-1, 0, 1, 0};
    private static final int PAD = 4, LEFT = 5, RIGHT = 6;
    private static final int[] BITS = {4, 1, 2, 8, 0xf000, 0, 0};

    private static int targets(Mode mode) {
        switch (mode) {
            case ACTION: return 15;
            case DPAD: return 1 << PAD;
            case LEFT: return 1 << LEFT;
            case RIGHT: return 1 << RIGHT;
            default: return 0;
        }
    }

    /** Reserve even hidden controls, as the editor does, so Show all always works.
     * A stick already in the layout supplies its own slot even when hidden. */
    public static int slots(List<ControlsDoc.Control> controls) { return slots(controls, -1, null); }

    // For a proposed change, count the replacement instead of the old wheel. An index of -1 adds a button.
    static int slots(List<ControlsDoc.Control> controls, int index, Mode replacement) {
        int count = index < 0 && replacement != null ? 1 : 0;
        int mask = replacement == null ? 0 : targets(replacement), sticks = 0;
        for (int i = 0; i < controls.size(); i++) {
            ControlsDoc.Control c = controls.get(i);
            if (c.host()) count++;
            if (i != index) mask |= targets(c.wheel);
            if (ControlsDoc.STICK.equals(c.kind)) sticks |= 1 << ("left".equals(c.stick) ? LEFT : RIGHT);
        }
        return count + Integer.bitCount(mask & ~sticks);
    }

    public static String shortage(int slots) {
        int missing = slots - ControlsDoc.HOST_MAX;
        return "This layout needs " + missing + " more control slot" + (missing == 1 ? "" : "s")
                + ". Remove a button or change a wheel to Normal. The limit is " + ControlsDoc.HOST_MAX + ".";
    }

    public enum Event { DOWN, MOVE, UP }
    public interface Sink { void touch(Event event, int pointer, float x, float y); }

    // Native.touchControlsSet: kind, bits, stick number, normalized x, y and radius (in screen heights).
    // Use the actual stick when present: the host gives it to the first finger only. Park
    // missing targets above the view, away from both the picture and floated sticks.
    private final int[] offset = new int[BITS.length];
    private float[] layout;
    private float aspect;
    private final Sink sink;
    private final Gesture[] active = new Gesture[ControlsDoc.HOST_MAX];
    private static final long PULSE_MS = 72;

    public ShoulderWheel(Sink sink) { this.sink = sink; }

    public float[] configure(List<ControlsDoc.Control> controls, float[] base, int width, int height) {
        cancel();
        aspect = (float) width / height;
        int mask = 0;
        for (ControlsDoc.Control c : controls) if (c.shown) mask |= targets(c.wheel);
        for (int i = 0; i < base.length; i += 6) {
            if (base[i] != 1) continue;
            int k = base[i + 2] == 0 ? LEFT : RIGHT;
            offset[k] = i;
            mask &= ~(1 << k);
        }
        layout = mask == 0 ? base : Arrays.copyOf(base, base.length + 6 * Integer.bitCount(mask));
        int next = base.length;
        for (int k = 0; k < offset.length; k++) {
            if ((mask & (1 << k)) == 0) continue;
            offset[k] = next;
            layout[next] = k < PAD ? 0 : k == PAD ? 2 : 1;
            layout[next + 1] = BITS[k];
            layout[next + 2] = k == RIGHT ? 1 : 0;
            layout[next + 3] = 0.5f;
            layout[next + 4] = -2 - k;
            layout[next + 5] = 0.05f;
            next += 6;
        }
        return layout;
    }

    public static final class Gesture {
        public final Mode mode;
        public final int control;
        public final float x, y, radius;
        private final float startX, startY, reach, width, height;
        private int finger;
        public int pick = -1;
        public float dx, dy;
        private long until;

        Gesture(int control, Mode mode, int finger, float x, float y, float reach, int w, int h) {
            this.control = control; this.mode = mode; this.finger = finger;
            startX = x; startY = y; this.reach = reach; width = w; height = h;
            // Only the drawing moves inward. The thumb never has to find its new centre.
            radius = Math.min(reach, Math.min(w, h) / 3f);
            float margin = radius * 1.45f;
            this.x = Math.max(margin, Math.min(w - margin, x));
            this.y = Math.max(margin, Math.min(h - margin, y));
        }

        private void track(float x, float y) {
            float u = x - startX, v = y - startY, d = (float) Math.hypot(u, v);
            pick = -1; dx = dy = 0;
            if (d == 0) return;
            // Shorten the travel along a ray that runs into the bezel.
            float span = reach;
            if (u != 0) span = Math.min(span, d * (u < 0 ? startX : width - startX) / Math.abs(u));
            if (v != 0) span = Math.min(span, d * (v < 0 ? startY : height - startY) / Math.abs(v));
            span = Math.max(reach * 0.25f, span);
            if (mode.stick()) {
                float gain = Math.min(1, Math.max(0, (d / span - 0.15f) / 0.85f)) / d;
                dx = u * gain; dy = v * gain;
            } else if (d >= span * 0.34f) {
                pick = Math.abs(u) > Math.abs(v) ? (u > 0 ? 1 : 3) : (v > 0 ? 2 : 0);
            }
        }

        // Android pointer ids are 0..31 and floated taps use 32 and 33. These ids
        // survive a lift until the game has had time to poll the button pair.
        private int id() { return 64 + control * 2; }
    }

    public Gesture at(int control) { return active[control]; }

    public Gesture finger(int id) {
        for (Gesture g : active) if (g != null && g.finger == id) return g;
        return null;
    }

    private void send(Event event, int id, int at, float dx, float dy) {
        float radius = layout[at + 5];
        sink.touch(event, id, layout[at + 3] + dx * radius / aspect, layout[at + 4] + dy * radius);
    }

    public boolean down(int control, Mode mode, int finger, float x, float y, float reach, int w, int h) {
        Gesture last = active[control];
        if (last != null && last.finger >= 0) return false;
        if (last != null) release(last);
        Gesture g = new Gesture(control, mode, finger, x, y, reach, w, h);
        active[control] = g;
        send(Event.DOWN, g.id(), control * 6, 0, 0);
        if (mode.stick()) send(Event.DOWN, g.id() + 1, offset[mode == Mode.LEFT ? LEFT : RIGHT], 0, 0);
        return true;
    }

    public void move(Gesture g, float x, float y) {
        int before = g.pick;
        g.track(x, y);
        if (g.mode.stick()) {
            // input_map.c: full tilt at 0.8 radii.
            send(Event.MOVE, g.id() + 1, offset[g.mode == Mode.LEFT ? LEFT : RIGHT], 0.8f * g.dx, 0.8f * g.dy);
        } else if (g.mode == Mode.DPAD && before != g.pick) {
            // A fresh press also changes direction when D-pad slide is off.
            if (before >= 0) sink.touch(Event.UP, g.id() + 1, 0, 0);
            if (g.pick >= 0) send(Event.DOWN, g.id() + 1, offset[PAD], DX[g.pick] * 0.6f, DY[g.pick] * 0.6f);
        }
    }

    public void up(Gesture g, float x, float y, long now) {
        if (g.mode == Mode.ACTION) g.track(x, y);
        if (g.mode == Mode.ACTION && g.pick >= 0) {
            send(Event.DOWN, g.id() + 1, offset[g.pick], 0, 0);
            g.finger = -1;
            g.until = now + PULSE_MS;
        } else release(g);
    }

    /** Release just this finger, including when Android rejects a palm on POINTER_UP. */
    public void release(Gesture g) {
        if (g.mode.stick() || g.mode == Mode.DPAD && g.pick >= 0 || g.until != 0)
            sink.touch(Event.UP, g.id() + 1, 0, 0);
        sink.touch(Event.UP, g.id(), 0, 0);
        active[g.control] = null;
    }

    /** Release expired pairs and return the next deadline, or zero. */
    public long tick(long now) {
        long next = 0;
        for (Gesture g : active) if (g != null && g.until != 0) {
            if (g.until <= now) release(g);
            else if (next == 0 || g.until < next) next = g.until;
        }
        return next;
    }

    public void cancel() {
        for (Gesture g : active) if (g != null) release(g);
    }
}
