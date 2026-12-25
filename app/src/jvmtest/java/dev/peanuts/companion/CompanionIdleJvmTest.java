// CompanionIdle on the JVM (tests/test_companion_oled.py): OLED protection's timing and the line's places; prints "ok <n>" or throws
package dev.peanuts.companion;

public final class CompanionIdleJvmTest {
    private static int n;

    private static void eq(Object want, Object got) {
        n++;
        if (!String.valueOf(want).equals(String.valueOf(got))) throw new AssertionError("\nwant: " + want + "\n got: " + got);
    }

    private static void yes(boolean b, String what) { n++; if (!b) throw new AssertionError(what); }

    public static void main(String[] a) {
        final long t0 = 1_000_000L, idle = new CompanionIdle(t0).idleMs();
        eq(60_000L, idle);   // a minute by default

        // on by default on the AYN Thor only (android.os.Build: MANUFACTURER "AYN", MODEL "AYN Thor" on the device)
        eq(true, CompanionIdle.onByDefault("AYN", "AYN Thor"));
        eq(true, CompanionIdle.onByDefault(" ayn ", "Thor"));
        eq(false, CompanionIdle.onByDefault("AYN", "Odin 2"));
        eq(false, CompanionIdle.onByDefault("Google", "Thor"));
        eq(false, CompanionIdle.onByDefault("AYANEO", "AYN Thor"));
        eq(false, CompanionIdle.onByDefault(null, "AYN Thor"));
        eq(false, CompanionIdle.onByDefault("AYN", null));

        // a minute without a touch covers the screen, not a moment before
        CompanionIdle c = new CompanionIdle(t0);
        eq(false, c.tick(t0 + idle - 1));
        eq(true, c.tick(t0 + idle));
        eq(0L, c.coveredFor(t0 + idle));

        // a touch at 59 s starts the minute over
        c = new CompanionIdle(t0);
        eq(false, c.touched(t0 + 59_000));
        eq(false, c.tick(t0 + idle));
        eq(false, c.tick(t0 + 59_000 + idle - 1));
        eq(true, c.tick(t0 + 59_000 + idle));

        // the tap that wakes the screen says so (it goes no further), and the next minute starts from it
        long woke = t0 + idle + 5_000;
        eq(true, c.touched(woke));
        eq(false, c.covered());
        eq(-1L, c.coveredFor(woke));
        eq(false, c.touched(woke + 10));   // a touch on the page itself is passed on
        eq(false, c.tick(woke + 10 + idle - 1));
        eq(true, c.tick(woke + 10 + idle));

        // shown again: the page, and a whole minute
        c.reset(woke + 100_000);
        eq(false, c.covered());
        eq(false, c.tick(woke + 100_000 + idle - 1));

        // the cover fades in, then is black; without animations at once
        eq(0f, CompanionIdle.coverAlpha(0, true));
        eq(0.5f, CompanionIdle.coverAlpha(CompanionIdle.COVER_FADE_MS / 2, true));
        eq(1f, CompanionIdle.coverAlpha(CompanionIdle.COVER_FADE_MS, true));
        eq(1f, CompanionIdle.coverAlpha(0, false));
        eq(0f, CompanionIdle.coverAlpha(-1, true));

        // a round: 9,900 ms; the line in 250 ms, held 4 s, out 250 ms, then the ring for 5,400 ms; then the line again
        long f = CompanionIdle.COVER_FADE_MS, tf = CompanionIdle.TEXT_FADE_MS, hold = CompanionIdle.TEXT_HOLD_MS, text = CompanionIdle.TEXT_MS;
        long rf = CompanionIdle.RING_FADE_MS, ring = CompanionIdle.RING_MS;
        CompanionIdle r1 = new CompanionIdle(0);   // the defaults: one loop a round
        long cycle = r1.cycleMs();
        eq(9_900L, cycle);
        yes(ring > CompanionIdle.TEXT_MS, "the line, which stands still, shows less than half the time");
        eq(4_500L, text);
        eq(cycle, text + ring);
        // the line: none while the cover fades in, then in, held, out
        eq(0f, r1.textAlpha(f - 1, true));
        eq(-1L, r1.phase(f - 1));
        eq(0L, r1.phase(f));
        eq(0f, r1.textAlpha(f, true));
        eq(0.5f, r1.textAlpha(f + tf / 2, true));
        eq(1f, r1.textAlpha(f + tf, true));
        eq(1f, r1.textAlpha(f + tf + hold, true));
        eq(0.5f, r1.textAlpha(f + tf + hold + tf / 2, true));
        eq(0f, r1.textAlpha(f + text, true));
        // the ring: none with the line, then in, drawing and clearing, out, and gone before the line comes back
        eq(0f, r1.ringAlpha(f + text - 1, true));
        eq(-1L, r1.ringMs(f + text - 1));
        eq(0L, r1.ringMs(f + text));
        eq(0f, r1.ringAlpha(f + text, true));
        eq(0.5f, r1.ringAlpha(f + text + rf / 2, true));
        eq(1f, r1.ringAlpha(f + text + ring / 2, true));
        eq(ring / 2, r1.ringMs(f + text + ring / 2));
        eq(0.5f, r1.ringAlpha(f + text + ring - rf / 2, true));
        yes(r1.ringAlpha(f + cycle - 1, true) < 0.01f, "the ring has faded out at the round's end");
        for (long t = f; t < f + 3 * cycle; t += 7)   // never both at once
            yes(r1.textAlpha(t, true) == 0f || r1.ringAlpha(t, true) == 0f, "the line or the ring at " + t);
        // round after round
        eq(0L, r1.phase(f + cycle));
        eq(0f, r1.ringAlpha(f + cycle, true));
        eq(1f, r1.textAlpha(f + cycle + tf, true));   // the line again
        eq(1f, r1.ringAlpha(f + 2 * cycle + text + ring / 2, true));
        // without animations the line shows and goes at once for its time, and there is no ring
        eq(1f, r1.textAlpha(f, false));
        eq(1f, r1.textAlpha(f + tf + hold - 1, false));
        eq(0f, r1.textAlpha(f + tf + hold, false));
        eq(0f, r1.ringAlpha(f + text + ring / 2, false));

        // the ring's arc: a spin grows from nothing at the top to a full circle at half time, then its tail catches up until nothing is left, and the whole
        // ring turns once meanwhile; three spins a loop
        long spin = CompanionIdle.RING_SPIN_MS;
        eq(1_800L, spin);
        eq(3 * spin, ring);
        eq("[0.0, 0.0]", java.util.Arrays.toString(CompanionIdle.ringArc(0)));
        for (int k = 0; k < 3; k++) {
            eq("[90.0, 180.0]", java.util.Arrays.toString(CompanionIdle.ringArc(k * spin + spin / 4)));   // a quarter turn, half drawn
            eq("[180.0, 360.0]", java.util.Arrays.toString(CompanionIdle.ringArc(k * spin + spin / 2)));
            eq("[450.0, 180.0]", java.util.Arrays.toString(CompanionIdle.ringArc(k * spin + spin * 3 / 4)));
            eq("[0.0, 0.0]", java.util.Arrays.toString(CompanionIdle.ringArc(k * spin)));   // each spin starts from nothing at the top
        }
        float head = -1f, tail = -1f;
        for (long t = 0; t < spin; t += 10) {
            float[] r = CompanionIdle.ringArc(t);
            yes(r[1] >= 0f && r[1] <= 360f, "no more than a circle, at " + t);
            yes(r[0] > tail && r[0] + r[1] > head, "both ends always move on, at " + t);
            tail = r[0];
            head = r[0] + r[1];
        }
        yes(CompanionIdle.ringArc(spin - 1)[1] < 1f, "a spin ends empty");
        eq(0f, CompanionIdle.ringArc(ring)[1]);   // past its time: cleared
        eq(0f, CompanionIdle.ringArc(ring + 500)[1]);
        eq(0f, CompanionIdle.ringArc(-5)[1]);

        // Black after: 1, 2, 5 or 10 minutes; anything else stored is the default
        eq("[1, 2, 5, 10]", java.util.Arrays.toString(CompanionIdle.MINUTES));
        for (int m : CompanionIdle.MINUTES) {
            long wait = m * 60_000L;
            CompanionIdle w = new CompanionIdle(t0, m, 1);
            eq(wait, w.idleMs());
            eq(false, w.tick(t0 + wait - 1));
            eq(true, w.tick(t0 + wait));
            // a touch just before the end starts the whole wait over
            w = new CompanionIdle(t0, m, 1);
            eq(false, w.touched(t0 + wait - 1_000));
            eq(false, w.tick(t0 + wait));
            eq(false, w.tick(t0 + wait - 1_000 + wait - 1));
            eq(true, w.tick(t0 + wait - 1_000 + wait));
        }
        eq(60_000L, new CompanionIdle(t0, 3, 1).idleMs());   // not a choice
        eq(60_000L, new CompanionIdle(t0, 0, 1).idleMs());
        eq(1, CompanionIdle.minutes(-4));
        eq(10, CompanionIdle.minutes(10));
        eq("1 minute", CompanionIdle.minutesLabel(1));
        eq("10 minutes", CompanionIdle.minutesLabel(10));

        // Animation loops: 1, 2, 3 or 5 rings between two showings of the line; anything else stored is the default
        eq("[1, 2, 3, 5]", java.util.Arrays.toString(CompanionIdle.LOOPS));
        eq(1, new CompanionIdle(t0, 1, 4).loops());
        eq(1, CompanionIdle.loops(0));
        eq("1 loop", CompanionIdle.loopsLabel(1));
        eq("3 loops", CompanionIdle.loopsLabel(3));
        for (int k : CompanionIdle.LOOPS) {
            CompanionIdle l = new CompanionIdle(0, 1, k);
            eq(text + k * ring, l.cycleMs());
            long r0 = f + text;   // where the ring starts in the first round
            eq(0f, l.ringAlpha(r0 - 1, true));
            eq(1f, l.ringAlpha(r0 + rf, true));
            for (int i = 0; i < k; i++) {
                long at = r0 + i * ring;
                eq(0L, l.ringMs(at));   // each loop starts from nothing
                eq(ring / 2, l.ringMs(at + ring / 2));
                eq(0f, l.textAlpha(at + ring / 2, true));   // no line between the loops
                if (i > 0) eq(1f, l.ringAlpha(at, true));   // no fade between two loops: the ring is empty there anyway
            }
            eq(0.5f, l.ringAlpha(r0 + k * ring - rf / 2, true));   // it fades out after the last loop only
            eq(0f, l.ringAlpha(f + l.cycleMs(), true));
            eq(1f, l.textAlpha(f + l.cycleMs() + tf, true));   // then the line again
            for (long t = f; t < f + 2 * l.cycleMs(); t += 7)
                yes(l.textAlpha(t, true) == 0f || l.ringAlpha(t, true) == 0f, k + " loops: the line or the ring at " + t);
        }

        // The in-game menu's Display tab: new choices while the page shows, as stored; whether they differ
        CompanionIdle s = new CompanionIdle(0, 1, 1);
        yes(!s.set(1, 1), "the same choices: no change");
        yes(s.set(5, 3), "new choices: a change");
        eq(300_000L, s.idleMs());
        eq(3, s.loops());
        yes(!s.set(5, 3), "set again: no change");
        yes(s.set(7, 9), "values of another app: the defaults, a change from 5 and 3");
        eq(60_000L, s.idleMs());
        eq(1, s.loops());
        s.reset(1_000);
        yes(!s.tick(1_000 + 59_999), "the new wait from the reset");
        yes(s.tick(1_000 + 60_000), "black after the new wait");

        // Your own animation: one loop is the file played through, again up to 2 s at least, 30 s at most; an unknown length is the ring's
        eq(CompanionIdle.RING_MS, new CompanionIdle(0).loopMs());
        eq(CompanionIdle.RING_MS, CompanionIdle.fileLoopMs(0));
        eq(2_400L, CompanionIdle.fileLoopMs(2_400));
        eq(2_000L, CompanionIdle.fileLoopMs(2_000));
        eq(2_100L, CompanionIdle.fileLoopMs(700));   // three plays of 0.7 s
        eq(2_000L, CompanionIdle.fileLoopMs(100));
        eq(30_000L, CompanionIdle.fileLoopMs(45_000));
        CompanionIdle file = new CompanionIdle(0, 1, 3);
        file.loopMs(2_400);
        eq(text + 3 * 2_400L, file.cycleMs());
        long s0 = f + text;
        eq(0L, file.ringMs(s0));
        eq(0L, file.ringMs(s0 + 2_400));   // each loop starts the file again
        eq(1_000L, file.ringMs(s0 + 2 * 2_400 + 1_000));
        eq(1f, file.ringAlpha(s0 + 2_400, true));
        eq(0f, file.ringAlpha(s0 + 3 * 2_400, true));
        eq(1f, file.textAlpha(s0 + 3 * 2_400 + tf, true));   // then the line
        file.set(2, 1);
        eq(2_400L, file.loopMs());   // the in-game menu's choices keep the file's loop

        System.out.println("ok " + n);
    }
}
