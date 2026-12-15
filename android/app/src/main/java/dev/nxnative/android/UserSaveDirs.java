package dev.nxnative.android;
// PEANUTS: new file. The saves of a game's users as folders (issue #422), without Android classes, so the JVM test (UserSavesJvmTest) runs it with SaveStore.
// Each user has a save of their own (Users.saveDir, hle_account.c dm_account_save_dir): the first user's is the game's save folder, another user's is
// <save>_user_<uid> beside it, their account save alone (the device save is the game's: SaveStore.userOf). A user removed in Settings › Users leaves their
// folders; they are listed here so they can still be backed up, given to a user or deleted. It lives in this package because SaveStore is package-private;
// UserSaves is its Android side, and GameActivity finishes a stopped restore into any user's save at a game's start (recoverUsers).

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;

final class UserSaveDirs {
    private UserSaveDirs() {}

    private static final Pattern UID = Pattern.compile("[0-9a-f]{32}");

    /** The other users' save folders beside base (&lt;base&gt;_user_&lt;uid&gt;, folders only), by uid in name order: today's users and removed ones */
    static Map<String, File> others(File base) {
        Map<String, File> out = new LinkedHashMap<>();
        File p = base.getAbsoluteFile().getParentFile();
        String[] l = p == null ? null : p.list();
        if (l == null) return out;
        Arrays.sort(l);
        String pre = base.getName() + SaveStore.USER_SUFFIX;
        for (String n : l) {
            if (!n.startsWith(pre) || n.length() != pre.length() + 32 || !UID.matcher(n.substring(pre.length())).matches()) continue;
            File d = new File(p, n);
            if (d.isDirectory()) out.put(n.substring(pre.length()), d);
        }
        return out;
    }

    /** The uids of folders beside base that hold a save (a file somewhere in them) but are none of the users': the saves of removed users */
    static List<String> removed(File base, List<String> users) {
        List<String> out = new ArrayList<>();
        for (Map.Entry<String, File> e : others(base).entrySet()) if (!users.contains(e.getKey()) && SaveStore.hasFiles(e.getValue())) out.add(e.getKey());
        return out;
    }

    /**
     * Finishes what a stop left of a restore into another user's save (SaveStore's journal: its set file or a marker), as GameActivity does for the game's own save
     * at every start: a game may switch to any of its users (the user selector), so each is whole before it runs. The caller holds base's lock (the game's start),
     * which every backup or restore of another user's save holds as well (UserSaves.locked). A folder whose journal SaveStore refuses to finish is left as it is,
     * as SaveStore leaves it, and named in the note: it stops no start, as the game may never open that user's save (a removed user's never). The note for the
     * game's log, null when there was nothing
     */
    static String recoverUsers(File base) {
        List<String> done = new ArrayList<>(), left = new ArrayList<>();
        for (File d : others(base).values()) {
            if (!SaveStore.pending(d)) continue;
            try {
                if (SaveStore.recoverLocked(d)) done.add(d.getName());
            } catch (IOException | RuntimeException e) {
                left.add(d.getName() + " (" + e.getMessage() + ")");
            }
        }
        if (done.isEmpty() && left.isEmpty()) return null;
        return (done.isEmpty() ? "" : "a stopped restore into another user's save was finished first: " + String.join(", ", done))
                + (done.isEmpty() || left.isEmpty() ? "" : "; ") + (left.isEmpty() ? "" : "left as it is, its restore cannot be finished: " + String.join(", ", left));
    }

    // PEANUTS begin: a save folder that shows only the saves. A game's start leaves the host's working copy beside each part of its save (<part>.work, hle_fs.c:
    // made again from the save at every start, its writes the game never committed thrown away then), and earlier versions left <part>.lock there (the lock files are
    // in .peanuts/locks now: SaveStore.lockFile). Once the game no longer runs they are moved into <parent>/.peanuts/trash under the game's lock (renames: the lock is
    // held for milliseconds, so a game starting meanwhile is not turned away for long) and deleted after it (emptyTrash). A part with an unfinished swap is left as it is
    // (its .new is the swap's: SaveStore.recover finishes it), and so is a legacy lock file another process holds (an earlier version running that game)

    /** What tidy would move for this game: each part's .work (with a stopped reclone's journal), a .new no marker names, an earlier version's lock file */
    static List<File> leftovers(File base) {
        List<File> out = new ArrayList<>();
        List<File> parts = new ArrayList<>();
        parts.add(base);
        parts.add(SaveStore.device(base));
        parts.addAll(others(base).values());
        for (File p : parts) {
            File legacy = SaveStore.legacyLockFile(p);
            if (legacy.isFile()) out.add(legacy);
            if (SaveStore.pending(p)) continue;
            for (String x : new String[] {".work", ".work.pend1", ".work.pend2", ".work.re", ".new"}) {
                File f = new File(p.getAbsolutePath() + x);
                if (java.nio.file.Files.exists(f.toPath(), java.nio.file.LinkOption.NOFOLLOW_LINKS)) out.add(f);
            }
        }
        return out;
    }

    static File trash(File base) { return new File(new File(base.getAbsoluteFile().getParentFile(), SaveStore.HIDDEN), "trash"); }

    /** Moves this game's leftovers into the trash; the caller holds base's lock (the game does not run). The names moved */
    static List<String> tidy(File base) throws IOException {
        List<String> moved = new ArrayList<>();
        for (File f : leftovers(base)) if (tidyOne(base, f)) moved.add(f.getName());
        return moved;
    }

    /**
     * Moves one leftover into the trash; the caller holds base's lock. False when it is left (an earlier version's lock file another process holds).
     * UserSaves.tidyAll takes the lock for each one: a folder's rename on shared storage (FUSE) is the slow part, so the lock is held for one rename at a time
     */
    static boolean tidyOne(File base, File f) throws IOException {
        // The candidate list may predate a game start or a save commit. Revalidate under the lock.
        if (!leftovers(base).contains(f)) return false;
        if (f.getName().endsWith(SaveStore.LOCK_SUFFIX) && !freeLegacy(f)) return false;
        File trash = trash(base);
        if (!trash.isDirectory() && !trash.mkdirs()) throw new IOException("cannot create " + trash);
        File to = new File(trash, f.getName() + "-" + System.nanoTime());
        if (!f.renameTo(to)) throw new IOException("cannot move " + f + " to " + to);
        return true;
    }

    /** Whether no process holds an earlier version's lock file (taken and let go at once: no one in this process ever holds one) */
    private static boolean freeLegacy(File f) {
        try (java.io.RandomAccessFile r = new java.io.RandomAccessFile(f, "rw"); java.nio.channels.FileLock l = r.getChannel().tryLock()) {
            return l != null;
        } catch (IOException | java.nio.channels.OverlappingFileLockException e) {
            return false;
        }
    }

    /** Deletes what tidy moved, outside the lock */
    static void emptyTrash(File base) {
        File t = trash(base);
        if (t.isDirectory()) SaveStore.deleteTree(t);
    }
    // PEANUTS end

    /** A user's name in a zip's file name: letters, digits, '.', '_' and '-' kept, every other character '_', at most 32; "" for none */
    static String fileName(String name) {
        String s = name.trim().replaceAll("[^0-9A-Za-z._-]", "_");
        return s.length() > 32 ? s.substring(0, 32) : s;
    }
}
