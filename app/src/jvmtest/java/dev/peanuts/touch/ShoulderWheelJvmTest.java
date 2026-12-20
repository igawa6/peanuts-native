package dev.peanuts.touch;

import java.io.ByteArrayOutputStream;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import dev.peanuts.touch.ShoulderWheel.Event;
import dev.peanuts.touch.ShoulderWheel.Gesture;
import dev.peanuts.touch.ShoulderWheel.Mode;

/** Exercise the same six-float layout and pointer stream the launcher passes to the host. */
public final class ShoulderWheelJvmTest {
    private static void check(boolean ok, String why) { if (!ok) throw new AssertionError(why); }
    private static boolean near(float a, float b) { return Math.abs(a - b) < 0.0001f; }

    private static final class Pad implements ShoulderWheel.Sink {
        final Map<Integer, Integer> held = new HashMap<>();
        final ShoulderWheel wheels = new ShoulderWheel(this);
        float[] layout;
        float dx, dy;

        @Override public void touch(Event event, int pointer, float x, float y) {
            check(pointer > 33, "collides with a real finger or floated tap");
            if (event == Event.UP) {
                check(held.remove(pointer) != null, "unmatched up");
                return;
            }
            if (event == Event.DOWN) {
                check(!held.containsKey(pointer), "duplicate down");
                for (int i = 0; i < layout.length; i += 6) {
                    if (Math.hypot(2 * (x - layout[i + 3]), y - layout[i + 4]) <= layout[i + 5]) {
                        held.put(pointer, i);
                        break;
                    }
                }
            }
            check(held.containsKey(pointer), "missed target");
            int i = held.get(pointer);
            dx = 2 * (x - layout[i + 3]) / layout[i + 5];
            dy = (y - layout[i + 4]) / layout[i + 5];
        }

        int buttons() {
            int bits = 0;
            for (int i : held.values()) bits |= (int) layout[i + 1];
            return bits;
        }

        Gesture start(int index, Mode mode, int finger, float x, float y) {
            check(wheels.down(index, mode, finger, x, y, 100, 1000, 500), "down");
            return wheels.finger(finger);
        }
    }

    private static void actions() {
        Pad p = new Pad();
        ShoulderWheel w = p.wheels;
        ControlsDoc.Control r = ControlsDoc.control("r", 0.2f, 0.5f);
        r.wheel = Mode.ACTION;
        float[] base = {0, 128, 0, 0.2f, 0.5f, 0.05f, 0, 128, 0, 0.8f, 0.5f, 0.05f};
        p.layout = w.configure(List.of(r, r.copy()), base, 1000, 500);
        check(p.layout.length == 6 * 6, "two wheels share four offscreen buttons");
        int[] bits = {4, 1, 2, 8};
        for (int i = 0; i < 4; i++) {
            Gesture g = p.start(0, Mode.ACTION, 0, 500, 250);
            float x = 500 + 60 * ShoulderWheel.DX[i], y = 250 + 60 * ShoulderWheel.DY[i];
            w.move(g, x, y);
            check(p.buttons() == 128 && g.pick == i, "slide only highlights");
            w.up(g, x, y, 10);
            check(w.finger(0) == null && p.buttons() == (128 | bits[i]), "lift presses the pair");
            check(w.tick(81) == 82 && w.tick(82) == 0 && p.held.isEmpty(), "pulse duration");
        }
        Gesture g = p.start(0, Mode.ACTION, 7, 980, 15);
        check(g.x < 980 && g.y > 15, "drawn inside");
        w.move(g, 980, 5);
        check(g.pick == 0, "up near the top right");
        w.move(g, 994, 15);
        check(g.pick == 1, "right at the edge, regardless of drawing centre");
        w.up(g, 980, 15, 1);
        check(p.held.isEmpty(), "return to cancel");
        w.up(p.start(0, Mode.ACTION, 0, 500, 250), 501, 252, 1);
        check(p.held.isEmpty(), "tap");
        Gesture first = p.start(0, Mode.ACTION, 1, 200, 250);
        Gesture second = p.start(1, Mode.ACTION, 2, 800, 250);
        w.up(second, 800, 180, 30);
        check(w.tick(102) == 0 && p.held.size() == 1 && w.finger(1) == first, "independent R buttons");
        w.up(first, 300, 250, 120);
        w.up(p.start(1, Mode.ACTION, 1, 800, 250), 800, 170, 135);
        check(w.tick(160) == 192 && p.buttons() == 133 && w.tick(192) == 207 && p.buttons() == 132, "overlapping pulses");
        p.start(1, Mode.ACTION, 1, 800, 250);
        check(p.buttons() == 128 && w.tick(207) == 0, "retouch during pulse");
        w.cancel();
        check(p.held.isEmpty(), "cancel releases every pointer");
        r.wheel = Mode.DPAD;
        ControlsDoc.Control other = r.copy();
        other.wheel = Mode.ACTION;
        p.layout = w.configure(List.of(r, other), base, 500, 1000);
        check(p.layout.length == 7 * 6, "portrait targets");
        w.down(0, Mode.DPAD, 2, 200, 600, 90, 500, 1000);
        w.move(w.finger(2), 200, 680);
        w.down(1, Mode.ACTION, 3, 481, 850, 90, 500, 1000);
        w.move(w.finger(3), 481, 775);
        check(w.finger(3).pick == 0, "portrait edge");
        w.release(w.finger(3));
        check(p.held.size() == 2 && w.finger(2).pick == 2, "palm rejection leaves the other R held");
        w.down(1, Mode.ACTION, 3, 481, 850, 90, 500, 1000);
        w.up(w.finger(3), 481, 775, 50);
        check(w.tick(122) == 0 && p.held.size() == 2 && p.buttons() == (128 | 0xf000), "direction survives R + X");
        w.cancel();
        check(p.held.isEmpty(), "no held direction after interruption");
    }

    private static void sustained() {
        Pad p = new Pad();
        ShoulderWheel w = p.wheels;
        ControlsDoc.Control l = ControlsDoc.control("l", 0.2f, 0.5f);
        float[] base = {0, 64, 0, 0.2f, 0.5f, 0.05f};
        l.wheel = Mode.DPAD;
        p.layout = w.configure(List.of(l), base, 1000, 500);
        Gesture g = p.start(0, l.wheel, 3, 200, 250);
        w.move(g, 200, 170);
        check(p.held.size() == 2 && p.dy < 0 && p.buttons() == (64 | 0xf000), "up held");
        w.move(g, 130, 250);
        check(p.held.size() == 2 && p.dx < 0 && near(p.dy, 0), "switch to left");
        w.move(g, 200, 250);
        check(p.buttons() == 64, "centre holds only L");
        w.move(g, 200, 330);
        w.up(g, 200, 330, 5);
        check(p.held.isEmpty(), "D-pad up");
        for (Mode m : List.of(Mode.LEFT, Mode.RIGHT)) {
            l.wheel = m;
            int side = m == Mode.LEFT ? 0 : 1;
            ControlsDoc.Control stick = ControlsDoc.control(side == 0 ? "stick_l" : "stick_r", 0.8f, 0.5f);
            stick.shown = false;
            List<ControlsDoc.Control> list = List.of(l, stick);
            p.layout = w.configure(list, base, 1000, 500);
            check(ShoulderWheel.slots(list) == 2 && p.layout.length == 12 && p.layout[8] == side, "hidden stick");
            g = p.start(0, m, 0, 200, 250);
            w.move(g, 205, 252);
            check(near(p.dx, 0) && near(p.dy, 0), "stick dead zone");
            w.move(g, 260, 170);
            check(near(p.dx, 0.48f) && near(p.dy, -0.64f), "full diagonal tilt");
            stick.shown = true;
            float[] parked = {0, 64, 0, 0.2f, 0.5f, 0.05f, 1, 0, side, -3.2f, 0.5f, 0.1f};
            p.layout = w.configure(list, parked, 1000, 500);
            check(p.held.isEmpty() && p.layout == parked, "relayout cancels and reuses floating stick");
            g = p.start(0, m, 0, 200, 250);
            w.move(g, 250, 250);
            check(p.dx > 0 && p.dx < 0.8f && near(p.dy, 0), "partial tilt");
            w.up(g, 250, 250, 0);
            check(p.held.isEmpty(), "stick up");
        }
    }

    private static void layouts() throws Exception {
        String shape = "20x9", game = "0100000000000000";
        ControlsDoc doc = new ControlsDoc();
        doc.screens.put(shape, Defaults.controls(true));
        String old = doc.write();
        check(!old.contains("wheel") && ControlsDoc.read(old).write().equals(old), "default layout unchanged");
        check(!ShoulderWheel.eligible(List.of("x")) && !ShoulderWheel.eligible(List.of("r", "x")), "regular buttons");
        for (String key : List.of("l", "r", "zl", "zr")) {
            EditorModel copies = new EditorModel(doc.screens.get(shape), false);
            int first = copies.add(List.of(key), 0.2f, 0.5f);
            int second = copies.add(List.of(key), 0.8f, 0.5f);
            copies.setWheel(first, Mode.LEFT, 70);
            copies.setWheel(second, Mode.RIGHT, 140);
            copies.setShown(first, false);
            check(copies.get(first).wheel == Mode.LEFT && copies.get(second).shown, "independent visibility " + key);
            copies.begin();
            check(copies.remove(first) && copies.get(first).wheel == Mode.RIGHT && copies.undo(), "remove one " + key);
            check(copies.get(first).wheelRange == 70 && !copies.get(first).shown && copies.get(second).wheelRange == 140, "undo " + key);
        }
        EditorModel e = new EditorModel(doc.screens.get(shape), false);
        int a = e.add(List.of("r"), 0.8f, 0.3f);
        e.setWheel(a, Mode.ACTION, 85);
        e.begin();
        int b = e.add(List.of("r"), 0.8f, 0.6f);
        e.setWheel(b, Mode.DPAD, 120);
        check(e.get(e.index("r")).wheel == Mode.NORMAL && e.get(a).wheel == Mode.ACTION, "three independent R buttons");
        e.openBar(b);
        e.setPresses(b, List.of("r", "x"));
        check(e.get(b).wheel == Mode.NORMAL && e.get(b).bits() == 132, "fixed combo");
        e.cancelBar();
        check(e.get(b).wheel == Mode.DPAD && e.get(b).wheelRange == 120, "cancel");
        ControlsDoc perGame = new ControlsDoc();
        perGame.screens.put(shape, e.controls());
        Pnc.Bundle bundle = new Pnc.Bundle();
        bundle.layout = doc;
        bundle.games.put(game, perGame);
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        Pnc.write(bundle, out);
        Pnc.Bundle back = Pnc.read(List.of(new Pnc.Input("layout.pnc", out.toByteArray())), shape, 800, 440);
        check(back.games.get(game).screens.equals(perGame.screens) && back.layout.write().equals(old), "per-game export");
        check(e.undo() && e.controls().size() == b && e.get(a).wheelRange == 85, "undo one copy");
        e.openBar(a);
        e.reset(a, true);
        e.okBar();
        check(e.get(a).wheel == Mode.NORMAL && e.undo() && e.get(a).wheel == Mode.ACTION, "reset and undo");
        while (e.add(List.of("zl"), 0.5f, 0.5f) >= 0) { }
        check(ShoulderWheel.slots(e.controls()) == 24 && e.buttonSlots(-1, Mode.ACTION) == 25, "capacity");
        check(e.buttonSlots(a, Mode.DPAD) == 21, "replacement frees the old targets");
        check(e.buttonSlots(e.index("l"), Mode.ACTION) == 24, "one more wheel sharing the same targets");
        e.setWheel(e.index("l"), Mode.DPAD, 100);
        check(e.get(e.index("l")).wheel == Mode.NORMAL, "refuse over capacity");
        ControlsDoc tooMany = new ControlsDoc();
        tooMany.screens.put(shape, ControlsDoc.copy(e.controls()));
        tooMany.screens.get(shape).get(e.index("l")).wheel = Mode.DPAD;
        try {
            ControlsDoc.read(tooMany.write());
            throw new AssertionError("over-capacity import");
        } catch (IllegalArgumentException ex) {
            check(ex.getMessage().contains("1 more control slot"), "explain shortage");
        }
    }

    public static void main(String[] args) throws Exception {
        actions();
        sustained();
        layouts();
        System.out.println("ok");
    }
}
