package dev.peanuts.app;

import java.util.Locale;
import java.util.function.Function;

/**
 * Which title ID's per-game pick applies to a run: a game's own, else the collection application's when the game is one of its programs. A program's
 * title ID is the application's with the program index in its low byte (Edition, NUP.md), so program 3 of 010049900F546000 is 010049900F546003. Kept
 * free of Android classes so the JVM test runs it (DriverChoiceJvmTest).
 */
final class DriverChoice {
    private DriverChoice() {}

    /** The application a program's title ID belongs to: the same ID for program 0, null for null. Only a 16-hex-digit ID whose low byte is a
     *  program index (1-15) is a program; a title ending 0x10 to 0xFF is its own. */
    static String application(String titleId) {
        if (titleId == null || titleId.length() != 16) return titleId;
        try {
            long v = Long.parseUnsignedLong(titleId, 16);
            int n = (int) (v & 0xFF);
            return n < 1 || n > 15 ? titleId : String.format(Locale.ROOT, "%016X", v & ~0xFFL);
        } catch (NumberFormatException e) {
            return titleId;
        }
    }

    /** The title ID whose pick applies: the game's own when it has one, else its application's when that has one, else the game's own key */
    static String choiceId(String titleId, Function<String, String> choice) {
        if (choice.apply(titleId) != null) return titleId;
        String app = application(titleId);
        return app != null && !app.equals(titleId) && choice.apply(app) != null ? app : titleId;
    }
}