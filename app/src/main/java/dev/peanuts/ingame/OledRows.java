package dev.peanuts.ingame;

import android.app.Activity;
import android.graphics.Color;
import android.graphics.Typeface;
import android.view.View;
import android.widget.CheckBox;
import android.widget.LinearLayout;
import android.widget.RadioButton;
import android.widget.RadioGroup;
import android.widget.TextView;

import java.util.function.IntConsumer;
import java.util.function.IntFunction;

/**
 * The quick menu's Display tab: the companion's OLED protection for the running game, while its companion has a screen of its own
 * (dev.peanuts.companion.Companion.oledOffered). Three rows, this game's own choices, applied at once: On (off while the screen is black brings the page back), Black
 * after (dev.peanuts.companion.CompanionIdle.MINUTES) and Animation loops (CompanionIdle.LOOPS). The tab's own look (dev.peanuts.app.SidePanel's heading and
 * note, HudSettings' row of choices), which PanelPolish gives the menus; SidePanel.display calls it before the CRT filter.
 */
public final class OledRows {
    private OledRows() {}

    public static void rows(Activity a, LinearLayout box) {
        if (!dev.peanuts.companion.Companion.oledOffered(a)) return;
        TextView h = new TextView(a);
        h.setText("OLED protection");
        h.setTypeface(Typeface.DEFAULT_BOLD);
        h.setTextSize(15);
        h.setPadding(0, Math.round(18 * a.getResources().getDisplayMetrics().density), 0, 0);
        box.addView(h);

        CheckBox on = new CheckBox(a);
        on.setText("On");
        on.setChecked(dev.peanuts.companion.Companion.oled(a));
        box.addView(on);
        RadioGroup minutes = choice(a, box, "Black after", dev.peanuts.companion.CompanionIdle.MINUTES, m -> m + " min",
                dev.peanuts.companion.Companion.oledMinutes(a), m -> dev.peanuts.companion.Companion.oledMinutes(a, m));
        RadioGroup loops = choice(a, box, "Animation loops", dev.peanuts.companion.CompanionIdle.LOOPS, String::valueOf,
                dev.peanuts.companion.Companion.oledLoops(a), n -> dev.peanuts.companion.Companion.oledLoops(a, n));
        enable(minutes, on.isChecked());
        enable(loops, on.isChecked());
        on.setOnCheckedChangeListener((b, checked) -> {
            dev.peanuts.companion.Companion.oled(a, checked);
            enable(minutes, checked);
            enable(loops, checked);
        });

        TextView n = new TextView(a);
        n.setText("The companion's screen goes black after that long without a touch on it, and a tap brings it back. The ring plays that many times between the lines. For this game, at once and at its next starts.");
        n.setTextSize(12);
        n.setTextColor(Color.LTGRAY);
        box.addView(n);
    }

    /** A title and a row of choices (HudSettings' look): values[i] shows as label(values[i]); now is checked; store gets the one picked */
    private static RadioGroup choice(Activity a, LinearLayout box, String title, int[] values, IntFunction<String> label, int now, IntConsumer store) {
        TextView t = new TextView(a);
        t.setText(title);
        box.addView(t);
        RadioGroup g = new RadioGroup(a);
        g.setOrientation(RadioGroup.HORIZONTAL);
        for (int v : values) {
            RadioButton b = new RadioButton(a);
            b.setId(View.generateViewId());
            b.setText(label.apply(v));
            b.setTag(v);
            g.addView(b);
            if (v == now) g.check(b.getId());
        }
        g.setOnCheckedChangeListener((gr, id) -> {
            View b = gr.findViewById(id);
            if (b != null && b.getTag() instanceof Integer) store.accept((Integer) b.getTag());
        });
        box.addView(g);
        return g;
    }

    private static void enable(RadioGroup g, boolean on) {
        g.setEnabled(on);
        for (int i = 0; i < g.getChildCount(); i++) g.getChildAt(i).setEnabled(on);
    }
}
