package dev.nxnative.android;
// PEANUTS: new file. Import save… from the save folder of a Switch emulator (issue #375). An emulator keeps every game's save in one tree,
// [nand/]user/save/0000000000000000/<user, 32 hex digits>/<title ID>/, and Import save… takes the picked folder as the save itself: a player who picked the
// user's folder (or the tree above it) got a save folder full of other games' folders, and the game started with no save. find() looks in what was picked for
// the folder named by this game's title ID, one for each user of the emulator that has one, and SaveUi restores from the one found (or the one the player picks).
// No Android classes: peanuts/tests/test_emulator_save.py runs EmulatorSaveJvmTest on the JVM.

import java.io.File;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Locale;

final class EmulatorSave {
    private EmulatorSave() {}

    /** How far below the picked folder a game's folder is looked for: nand/user/save/0000000000000000/&lt;user&gt;/&lt;title ID&gt; */
    static final int DEPTH = 6;

    /** One user's save of the game inside the picked folder */
    static final class Found {
        final File dir;
        /** The emulator's name of the user's folder (32 hex digits), "" when the game's folder is not inside one */
        final String user;
        final int files;
        final long bytes, newest;
        Found(File dir, String user, int files, long bytes, long newest) { this.dir = dir; this.user = user; this.files = files; this.bytes = bytes; this.newest = newest; }
    }

    /** What the picked folder holds */
    static final class Look {
        /** This game's save folders with a file in them, the newest first */
        final List<Found> found = new ArrayList<>();
        /** Folders of other title IDs on the way (other games' saves) */
        int others;
    }

    static boolean titleId(String n) { return n.matches("[0-9A-Fa-f]{16}") && !n.equals("0000000000000000"); }

    private static boolean user(String n) { return n.matches("[0-9A-Fa-f]{32}"); }

    /** The folders of an emulator's tree that lead to the users' folders */
    private static boolean way(String n) {
        String l = n.toLowerCase(Locale.ROOT);
        return l.equals("nand") || l.equals("user") || l.equals("save") || l.equals("saves") || n.equals("0000000000000000") || user(n);
    }

    static Look look(File from, String titleId) {
        Look out = new Look();
        walk(from, titleId, "", 0, out);
        out.found.sort((a, b) -> Long.compare(b.newest, a.newest));
        return out;
    }

    private static void walk(File d, String titleId, String user, int depth, Look out) {
        File[] l = d.listFiles();
        if (l == null || depth >= DEPTH) return;
        for (File f : l) {
            if (!f.isDirectory()) continue;
            String n = f.getName();
            if (n.equalsIgnoreCase(titleId)) {
                long[] s = new long[3];
                measure(f, s);
                if (s[0] > 0 && !user.matches("0{32}")) out.found.add(new Found(f, user, (int) s[0], s[1], s[2]));   // the all-zero user's folder is the device save
            } else if (titleId(n)) out.others++;
            else if (way(n)) walk(f, titleId, user(n) ? n : user, depth + 1, out);
        }
    }

    /** s: files, bytes, the newest file's time */
    private static void measure(File d, long[] s) {
        File[] l = d.listFiles();
        if (l == null) return;
        for (File f : l) {
            if (f.isDirectory()) { measure(f, s); continue; }
            s[0]++; s[1] += f.length(); s[2] = Math.max(s[2], f.lastModified());
        }
    }

    /**
     * Why the picked folder is not this game's save though nothing of the game was found in it: it holds other games' folders and no file of its own (a user's
     * folder of an emulator without this game, or another game's tree). null when the folder may be the save itself
     */
    static String refuse(File from, Look look, String titleId) {
        if (!look.found.isEmpty() || look.others == 0) return null;
        File[] l = from.listFiles();
        if (l != null) for (File f : l) if (f.isFile()) return null;
        return "the folder holds the saves of " + look.others + " other game" + (look.others == 1 ? "" : "s") + " and none of this game (" + titleId
                + "): pick the folder named " + titleId + ", in the emulator's folder of the user who played it";
    }

    /** A row of the list the player picks from */
    static String label(Found f) {
        String who = f.user.isEmpty() ? "Save" : "User " + f.user.substring(0, 8).toUpperCase(Locale.ROOT) + "…";
        return who + "\n" + f.files + (f.files == 1 ? " file, " : " files, ") + SaveStore.size(f.bytes)
                + (f.newest > 0 ? ", last saved " + new SimpleDateFormat("yyyy-MM-dd HH:mm", Locale.ROOT).format(new Date(f.newest)) : "");
    }
}
