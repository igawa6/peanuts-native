package dev.peanuts.ui;

import android.content.Context;
import android.content.res.Resources;
import android.graphics.Color;

import dev.peanuts.PeanutsPrefs;
import dev.peanuts.app.R;

import java.util.Locale;

/**
 * User-selectable system-wide Neon accent colour (ThemePage > Accent colour).
 * Applies across the entire app (buttons, focus rings, cards, switches, Settings, GamePage, and Switch Home)
 * via PeanutsNeon.<Key>Dark/Light style overlays in Themes.apply, while keeping bright electric neon buttons,
 * swatches, and borders on both Dark and Light themes with WCAG-safe contrast.
 */
public final class SwitchAccent {
    private SwitchAccent() {}

    public static final String DEFAULT = "default";
    public static final String[] KEYS = {
            DEFAULT,
            "cyan", "aqua", "blue", "indigo", "purple", "magenta", "pink",
            "red", "coral", "orange", "gold", "yellow", "lime", "green", "white"
    };
    public static final String[] NAMES = {
            "Default",
            "Neon Cyan", "Neon Aqua", "Electric Blue", "Neon Indigo", "Neon Purple", "Neon Magenta", "Hot Pink",
            "Neon Red", "Neon Coral", "Neon Orange", "Neon Gold", "Neon Yellow", "Neon Lime", "Neon Green", "Neon White"
    };

    /** Vivid neon colours on dark grounds (matches PeanutsNeon.*Dark) */
    private static final int[] DARK = {
            0,
            0xFF00F5FF, 0xFF00FFCC, 0xFF3DA6FF, 0xFF7C8BFF, 0xFFC473FF, 0xFFFF4DF0, 0xFFFF45A1,
            0xFFFF4D5E, 0xFFFF7252, 0xFFFF9914, 0xFFFFCC00, 0xFFF4FF2B, 0xFF9EFF00, 0xFF00FF6A, 0xFFFFFFFF
    };
    /** Bright electric neon pulse peaks on dark grounds */
    private static final int[] DARK_PEAK = {
            0,
            0xFFB8FFFF, 0xFFB8FFEE, 0xFFB8E2FF, 0xFFD0D6FF, 0xFFE8CCFF, 0xFFFFBDF9, 0xFFFFB8DB,
            0xFFFFB8BF, 0xFFFFC7B8, 0xFFFFD8A3, 0xFFFFED99, 0xFFFCFFB8, 0xFFDCFF99, 0xFFB3FFD2, 0xFFFFFFFF
    };
    /** Vivid electric neon colours on light grounds (matches PeanutsNeon.*Light pnPrimary for bright swatches, buttons, and glowing borders) */
    private static final int[] LIGHT = {
            0,
            0xFF00E5FF, 0xFF00F5B8, 0xFF1261FF, 0xFF4350FF, 0xFF9300F5, 0xFFFF00E5, 0xFFFF3B9C,
            0xFFFF2E4C, 0xFFFF5733, 0xFFFF9100, 0xFFFFCC00, 0xFFE6FF00, 0xFF76FF03, 0xFF00E676, 0xFF263238
    };
    /** Bright electric neon pulse peaks on light grounds */
    private static final int[] LIGHT_PEAK = {
            0,
            0xFF8CFFFF, 0xFF8CFFDF, 0xFF70A5FF, 0xFF919BFF, 0xFFCB80FF, 0xFFFF8AF5, 0xFFFF94CB,
            0xFFFF8FA0, 0xFFFFA38C, 0xFFFFC675, 0xFFFFE57F, 0xFFF7FF8C, 0xFFBDFF80, 0xFF80FFBA, 0xFF546E7A
    };

    public static String current(Context c) {
        String k = c == null ? DEFAULT : PeanutsPrefs.switchAccent(c);
        for (String a : KEYS) if (a.equals(k)) return a;
        return DEFAULT;
    }

    public static void choose(Context c, String key) {
        String pick = DEFAULT;
        for (String a : KEYS) if (a.equals(key)) { pick = a; break; }
        PeanutsPrefs.switchAccent(c, pick);
    }

    /** Style resource name ("PeanutsNeon.<Key>Dark" or "Light") for Themes.apply, or null when Default is selected */
    static String styleName(String key, boolean light) {
        int i = indexOf(key);
        if (i <= 0) return null;
        String k = KEYS[i];
        return "PeanutsNeon." + k.substring(0, 1).toUpperCase(Locale.ROOT) + k.substring(1) + (light ? "Light" : "Dark");
    }

    private static int indexOf(String key) {
        for (int i = 0; i < KEYS.length; i++) if (KEYS[i].equals(key)) return i;
        return 0;
    }

    /** Swatch preview colour for ThemePage (Default always shows the active theme's built-in accent, unoverridden) */
    public static int swatch(Context c, String key) {
        int i = indexOf(key);
        boolean dark = Color.luminance(PUi.col(c, R.color.pn_bg)) < 0.5f;
        if (i == 0) {
            Resources.Theme th = c.getResources().newTheme();
            th.setTo(c.getTheme());
            if (Themes.colours(c, th, Themes.current(c))) return c.getResources().getColor(R.color.pn_accent, th);
            return PUi.col(c, R.color.pn_accent);
        }
        return dark ? DARK[i] : LIGHT[i];
    }

    /** Readable text/icon accent colour (always passes WCAG contrast on pn_bg and pn_card) */
    public static int color(Context c) {
        return PUi.col(c, R.color.pn_accent);
    }

    /** Bright electric neon border/glow/badge colour (stays vividly illuminated even on Light Switch) */
    public static int borderColor(Context c) {
        if (!Themes.SWITCH.equals(Themes.current(c))) return PUi.col(c, R.color.pn_primary);
        int i = indexOf(current(c));
        boolean dark = Color.luminance(PUi.col(c, R.color.pn_bg)) < 0.5f;
        if (i == 0) return PUi.col(c, R.color.pn_primary);
        return dark ? DARK[i] : LIGHT[i];
    }

    /** Active bright pulse-peak colour for Switch 1's animated neon selection border */
    public static int peak(Context c) {
        int i = indexOf(current(c));
        boolean dark = Color.luminance(PUi.col(c, R.color.pn_bg)) < 0.5f;
        if (i == 0) return dark ? 0xFF99FFF8 : 0xFF47C5FF;
        return dark ? DARK_PEAK[i] : LIGHT_PEAK[i];
    }

    public static String name(Context c, String key) {
        return NAMES[indexOf(key)];
    }
}
