package dev.peanuts.ui;

import android.app.Activity;
import android.app.Application;
import android.content.Context;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageManager;
import android.content.res.Resources;
import android.os.Bundle;

import dev.peanuts.PeanutsPrefs;

/**
 * The app's themes (Settings › App › Look › Theme): the background and the colours. Games never change.
 *
 * Banana's 15 bn_* colours are, in the Peanuts overlay, colour lists that read the theme attributes of values/peanuts_themes.xml, so every view that
 * reads R.color.bn_* takes the theme from its context's Resources.Theme. {@link #start} puts the chosen PeanutsColors style on the application's theme
 * and on every activity's theme before its views are made ({@link ThemeStart}, a provider per process); the Peanuts presentations call {@link #apply}
 * themselves, since a Presentation's context starts from the display's, not the activity's. The resources are looked up by name, so a build without
 * the Peanuts overlay keeps Banana's colours and nothing here does anything.
 */
public final class Themes {
    private Themes() {}

    public static final String CLASSIC = "classic", BLACK = "black", AURORA = "aurora", CONTOURS = "contours", HORIZON = "horizon", PAPER = "paper";
    /** In the order the Theme page shows them */
    public static final String[] ALL = {CLASSIC, BLACK, AURORA, CONTOURS, HORIZON, PAPER};

    private static volatile String key;

    /** The chosen theme's key (one of {@link #ALL}; an unknown one reads as Classic) */
    public static String current(Context c) {
        String k = key;
        if (k == null) key = k = known(PeanutsPrefs.theme(c));
        return k;
    }

    /** Chooses a theme for this process and the next ones. The caller recreates what shows (ThemePage) */
    public static void choose(Context c, String k) {
        k = known(k);
        PeanutsPrefs.theme(c, k);
        key = k;
        Context app = c.getApplicationContext();
        apply(app, app.getTheme(), false);
    }

    /** The theme's name on screen */
    public static String name(String k) {
        switch (known(k)) {
            case BLACK: return "Black";
            case AURORA: return "Aurora";
            case CONTOURS: return "Contours";
            case HORIZON: return "Horizon";
            case PAPER: return "Paper";
            default: return "Classic";
        }
    }

    /** One line on what the theme is (the Theme page and the bottom screen's preview) */
    public static String line(String k) {
        switch (known(k)) {
            case BLACK: return "True black, and nothing moves.";
            case AURORA: return "Northern lights moving slowly over both screens.";
            case CONTOURS: return "The lines of a map, standing still.";
            case HORIZON: return "Sky above, hills below. Small stars drift slowly.";
            case PAPER: return "Light and calm, the same day and night.";
            default: return "Peanuts drifting across both screens. Follows Android’s dark mode.";
        }
    }

    static String known(String k) {
        if (k != null) for (String a : ALL) if (a.equals(k)) return a;
        return CLASSIC;
    }

    /** Whether the theme's ground is light whatever Android's dark mode says (only Paper) */
    public static boolean light(String k) { return PAPER.equals(k); }

    // ---- The app's mark ----

    /** The app's mark in the chosen theme (drawable pn_icon_<theme>, with its own disc and rim); Classic's is PUi.badge's peanut in the leaf circle */
    public static android.widget.ImageView badge(Context c, int sizeDp) {
        int id = markOf(c);
        if (id == 0) return PUi.badge(c, sizeDp);
        android.widget.ImageView v = new android.widget.ImageView(c);
        v.setImageDrawable(c.getDrawable(id));
        v.setScaleType(android.widget.ImageView.ScaleType.FIT_CENTER);
        v.setLayoutParams(new android.widget.LinearLayout.LayoutParams(PUi.dp(c, sizeDp), PUi.dp(c, sizeDp)));
        v.setImportantForAccessibility(android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        return v;
    }

    /** Home's header (Library.homeHeader): upstream's badge (an image on a leaf-green oval) shows the theme's mark instead */
    static void markIn(android.view.ViewGroup header) {
        int id = markOf(header.getContext());
        if (id == 0) return;
        for (int i = 0; i < header.getChildCount(); i++) {
            android.view.View v = header.getChildAt(i);
            if (v instanceof android.widget.ImageView && v.getBackground() instanceof android.graphics.drawable.GradientDrawable) {
                ((android.widget.ImageView) v).setImageDrawable(header.getContext().getDrawable(id));
                v.setBackground(null);
                return;
            }
        }
    }

    private static int markOf(Context c) {
        String k = current(c);
        return CLASSIC.equals(k) ? 0 : id(c, "pn_icon_" + k, "drawable");
    }

    // ---- Putting it on a theme ----

    /** A context's own theme (a Presentation's, before its views): the chosen theme's colours */
    public static void apply(Context c) { apply(c, c.getTheme(), false); }

    private static void apply(Context c, Resources.Theme t, boolean bars) {
        if (t == null) return;
        String k = current(c);
        int colors = id(c, "PeanutsColors." + name(k), "style");
        if (colors == 0) return;   // a build without the Peanuts overlay
        t.applyStyle(colors, true);
        if (bars && !CLASSIC.equals(k)) {
            int b = id(c, light(k) ? "PeanutsBars.Light" : "PeanutsBars.Dark", "style");
            if (b != 0) t.applyStyle(b, true);
        }
    }

    /** ThemeStart: the application's theme now, every activity's before its onCreate */
    static void start(Application app) {
        apply(app, app.getTheme(), false);
        int banana = id(app, "Theme.Banana", "style");
        app.registerActivityLifecycleCallbacks(new Application.ActivityLifecycleCallbacks() {
            @Override public void onActivityPreCreated(Activity a, Bundle saved) { apply(a, a.getTheme(), banana != 0 && themeOf(a) == banana); }
            @Override public void onActivityCreated(Activity a, Bundle saved) {}
            @Override public void onActivityStarted(Activity a) {}
            @Override public void onActivityResumed(Activity a) {}
            @Override public void onActivityPaused(Activity a) {}
            @Override public void onActivityStopped(Activity a) {}
            @Override public void onActivitySaveInstanceState(Activity a, Bundle out) {}
            @Override public void onActivityDestroyed(Activity a) {}
        });
    }

    /** The style an activity names in the manifest: only Banana's own screens get the theme's status bar icons (a game keeps its own window) */
    private static int themeOf(Activity a) {
        try {
            ActivityInfo i = a.getPackageManager().getActivityInfo(a.getComponentName(), 0);
            return i.getThemeResource();
        } catch (PackageManager.NameNotFoundException | RuntimeException e) { return 0; }
    }

    static int id(Context c, String name, String type) {
        return c.getResources().getIdentifier(name, type, c.getPackageName());
    }
}
