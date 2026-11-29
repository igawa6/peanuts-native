package dev.peanuts.ui;

import java.util.ArrayList;
import java.util.List;

/**
 * Settings › Screens' picture of this device (ScreensCard) as data: the kind of device (the picture's shape and Screens' icon), its screens and a TV in a
 * picture twice as wide as it is high, what each one shows while a game with a companion plays as the settings are now, and the group of Screens each one
 * leads to. Plain Java, no Android: DeviceScreensJvmTest runs it.
 */
public final class DeviceScreens {
    private DeviceScreens() {}

    /** Screens' groups (SettingsSections), where a screen of the picture leads */
    public static final String SECOND = "Second screen", COMPANION = "Companion", TV = "TV", DISPLAY = "Display";

    /** The kind of device: its name, Screens' icon on it, and the word the page uses for it ("this phone") */
    public enum Kind {
        TWO_SCREENS("Two screens", "companion", "device"),
        FOLDABLE("Foldable", "foldable", "foldable"),
        HANDHELD("Handheld", "handheld", "handheld"),
        TABLET("Tablet", "tablet", "tablet"),
        PHONE("Phone", "phone", "phone");
        public final String label, icon, noun;
        Kind(String label, String icon, String noun) { this.label = label; this.icon = icon; this.noun = noun; }
    }

    /**
     * secondScreen: a second screen of the device's own (Companion.hasSecondDisplay); hinge: Android lists a hinge angle sensor; builtInPad: a gamepad that is
     * part of the device, not plugged in or paired; smallestDp and largestDp: the screen's sides. A hinge alone is no foldable: Android's emulator lists one
     * for every phone, and a foldable closed or a flip open is used as a phone. Open like a book its screen is nearly square
     */
    public static Kind kind(boolean secondScreen, boolean hinge, boolean builtInPad, int smallestDp, int largestDp) {
        if (secondScreen) return Kind.TWO_SCREENS;
        if (hinge && largestDp * 2 <= smallestDp * 3) return Kind.FOLDABLE;
        if (builtInPad) return Kind.HANDHELD;
        return smallestDp >= 600 ? Kind.TABLET : Kind.PHONE;
    }

    /** What a box of the picture is: the device's body, a screen with the game, the companion, Android or nothing on it, no TV, a TV's stand, a fold */
    public enum Look { SHELL, GAME, COMPANION, ANDROID, OFF, NO_TV, STAND, FOLD }

    /** One box of the picture: where (fractions of the picture's width and height), what it is, its word, the group it leads to (null: none), and what is said for it */
    public static final class Box {
        public final float l, t, r, b;
        public final Look look;
        public final String word, group, says;
        Box(float l, float t, float r, float b, Look look, String word, String group, String says) {
            this.l = l; this.t = t; this.r = r; this.b = b; this.look = look; this.word = word; this.group = group; this.says = says;
        }
        @Override public String toString() { return look + (word != null ? " " + word : "") + (group != null ? " > " + group : "") + " at " + Math.round(l * W) + "," + Math.round(t * H); }
    }

    /** The settings the picture follows, and whether a TV or monitor is connected */
    public static final class State {
        public boolean swap, tv, tvPlay, tvCompanion, beside, bottomScreen, inGames, stats;
    }

    // The picture is 200 x 100 units: the device on the left, the TV on the right. Each one-screen device: its body, then its screen
    private static final float W = 200, H = 100;
    private static final float[] TOP = {14, 4, 104, 52}, BOTTOM = {36, 58, 82, 96}, TV_AT = {138, 22, 196, 55};
    private static final float[][] BODY = {
            null,                       // TWO_SCREENS: two screens, no body around them
            {10, 6, 116, 94},           // FOLDABLE: open like a book
            {2, 20, 122, 84},           // HANDHELD: a wide body with its grips
            {4, 10, 120, 90},           // TABLET: sideways
            {4, 26, 120, 78}};          // PHONE: sideways
    private static final float[][] SCREEN = {null, {13, 9, 113, 91}, {24, 27, 100, 77}, {8, 14, 116, 86}, {7, 29, 117, 75}};

    private static Box box(float[] at, Look look, String word, String group, String says) {
        return new Box(at[0] / W, at[1] / H, at[2] / W, at[3] / H, look, word, group, says);
    }

    private static boolean gameOnTv(State s) { return s.tv && s.tvPlay; }

    /** Companion on a TV takes a connected TV only while the game is not there (Companion.companionOnTv) */
    private static boolean companionOnTv(State s) { return s.tv && s.tvCompanion && !s.tvPlay; }

    /** The boxes of the picture, back to front */
    public static List<Box> picture(Kind k, State s) {
        List<Box> out = new ArrayList<>();
        if (k == Kind.TWO_SCREENS) {
            if (gameOnTv(s)) {   // the game on the TV, the companion on the second screen, the built-in one black (Companion.cover)
                out.add(box(TOP, Look.OFF, "Off", TV, "Top screen: off while the game is on the TV"));
                out.add(box(BOTTOM, Look.COMPANION, "Companion", COMPANION, "Bottom screen: the companion"));
            } else {
                float[] game = s.swap ? BOTTOM : TOP, other = s.swap ? TOP : BOTTOM;
                String gameIs = s.swap ? "Bottom screen" : "Top screen", otherIs = s.swap ? "Top screen" : "Bottom screen";
                out.add(box(game, Look.GAME, "Game", SECOND, gameIs + ": the game"));
                if (companionOnTv(s)) {
                    String w = !s.bottomScreen || !s.inGames ? "Android" : s.stats ? "Stats" : "Cover";
                    out.add(box(other, Look.ANDROID, w, SECOND, otherIs + ": " + (w.equals("Android") ? "Android's own screen" : w.equals("Stats") ? "the game's stats" : "the game's cover")));
                } else out.add(box(other, Look.COMPANION, "Companion", COMPANION, otherIs + ": the companion"));
            }
        } else {
            float[] body = BODY[k.ordinal()], screen = SCREEN[k.ordinal()];
            String here = "This " + k.noun;
            out.add(box(body, Look.SHELL, null, null, null));
            if (gameOnTv(s)) out.add(box(screen, Look.COMPANION, "Companion", COMPANION, here + ": the companion"));
            else if (s.beside && !companionOnTv(s)) {   // CompanionBeside, as BesideLayout lays it out: side by side, or on a foldable stacked
                float gx = k == Kind.FOLDABLE ? screen[2] : screen[0] + Math.round((screen[2] - screen[0]) * 0.61f);
                float gy = k == Kind.FOLDABLE ? screen[1] + Math.round((screen[2] - screen[0]) * 9 / 16f) : screen[3];
                out.add(box(new float[] {screen[0], screen[1], gx, gy}, Look.GAME, "Game", DISPLAY, here + ": the game"));
                float[] page = k == Kind.FOLDABLE ? new float[] {screen[0], gy + 1, screen[2], screen[3]} : new float[] {gx + 1, screen[1], screen[2], screen[3]};
                out.add(box(page, Look.COMPANION, "Companion", COMPANION, here + ": the companion beside the game, with a controller"));
            } else out.add(box(screen, Look.GAME, "Game", DISPLAY, here + ": the game"));
            if (k == Kind.FOLDABLE) out.add(box(new float[] {62.5f, screen[1], 63.5f, screen[3]}, Look.FOLD, null, null, null));
        }
        if (!s.tv) out.add(box(TV_AT, Look.NO_TV, "No TV", TV, "No TV or monitor connected"));
        else {
            out.add(box(new float[] {163, 55, 171, 63}, Look.STAND, null, null, null));
            out.add(box(new float[] {153, 62, 181, 66}, Look.STAND, null, null, null));
            if (gameOnTv(s)) out.add(box(TV_AT, Look.GAME, "Game", TV, "TV: the game"));
            else if (companionOnTv(s)) out.add(box(TV_AT, Look.COMPANION, "Companion", COMPANION, "TV: the companion"));
            else out.add(box(TV_AT, Look.ANDROID, "Android", TV, "TV: what Android sends it"));
        }
        return out;
    }

    /** One sentence of what the picture shows */
    public static String line(Kind k, State s) {
        String here = "this " + k.noun;
        if (k == Kind.TWO_SCREENS) {
            if (gameOnTv(s)) return "While you play, the game is on the TV and its companion on the bottom screen. The top screen is off.";
            String game = s.swap ? "bottom" : "top", other = s.swap ? "top" : "bottom";
            if (companionOnTv(s)) return "While you play, the game is on the " + game + " screen and its companion on the TV.";
            return "While you play, the game is on the " + game + " screen and its companion on the " + other + " one.";
        }
        if (gameOnTv(s)) return "While you play, the game is on the TV and its companion on " + here + ".";
        if (companionOnTv(s)) return "While you play, the game is on " + here + " and its companion on the TV.";
        if (s.beside) return "With a controller connected, the game shares the screen with its companion. Without one, the game has the whole screen and "
                + "Companion in the in-game menu opens the companion over it.";
        return "The game has the whole screen. Companion in the in-game menu opens its companion over it.";
    }

    /** The line at the end of Screens about the rows a device without a second screen does not show; null on a device with one */
    public static String missing(Kind k) {
        if (k == Kind.TWO_SCREENS) return null;
        return "Bottom screen, Games without a companion and Swap screens are for a second screen built into the device. This " + k.noun + " has none.";
    }
}
