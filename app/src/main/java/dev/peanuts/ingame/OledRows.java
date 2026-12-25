package dev.peanuts.ingame;

import android.app.Activity;

import dev.peanuts.companion.Companion;
import dev.peanuts.companion.CompanionIdle;

/**
 * The quick menu's Display tab: the companion's OLED protection for the running game, while its companion has a screen of its own (Companion.oledOffered).
 * Three rows, this game's own choices, applied at once: On (off while the screen is black brings the page back), Black after (CompanionIdle.MINUTES) and
 * Animation loops (CompanionIdle.LOOPS). dev.peanuts.app.SidePanel's display() calls it before the Filter section.
 */
public final class OledRows {
    private OledRows() {}

    public static void rows(Activity a, Cards k) {
        if (!Companion.oledOffered(a)) return;
        k.section("OLED protection");
        boolean now = Companion.oled(a);
        Row[] under = new Row[2];
        k.toggle(0, "sleep", "On", "The companion's screen goes black while nobody touches it. A tap brings it back. For this game.", now, on -> {
            Companion.oled(a, on);
            for (Row r : under) r.setEnabled(on);
        });
        int[] minutes = CompanionIdle.MINUTES, loops = CompanionIdle.LOOPS;
        under[0] = k.choice(0, "clock", "Black after", "How long without a touch.", names(minutes, " min"), at(minutes, Companion.oledMinutes(a)), i -> Companion.oledMinutes(a, minutes[i]));
        under[1] = k.choice(0, "motion", "Animation loops", "How many times it plays between the lines.", names(loops, ""), at(loops, Companion.oledLoops(a)), i -> Companion.oledLoops(a, loops[i]));
        for (Row r : under) r.setEnabled(now);
    }

    private static String[] names(int[] values, String unit) {
        String[] n = new String[values.length];
        for (int i = 0; i < n.length; i++) n[i] = values[i] + unit;
        return n;
    }

    private static int at(int[] values, int now) {
        for (int i = 0; i < values.length; i++) if (values[i] == now) return i;
        return 0;
    }
}
