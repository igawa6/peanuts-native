// PEANUTS: new file. Two saves of one game compared when the save folder changes (SaveCompare), on the JVM, run by peanuts/tests/test_save_folder.py with SaveStore.
package dev.nxnative.android;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

/**
 * The same save (same files, whatever their times) is SAME; a different one is FROM_NEWER or THERE_NEWER by the newest file, the device save's included;
 * folders' own times do not count; another user's save is compared alone. Prints "PASS" and the number of checks.
 */
public final class SaveCompareJvmTest {
    private static int checks;

    private static void check(boolean ok, String what) {
        checks++;
        if (!ok) throw new AssertionError(what);
    }

    public static void main(String[] args) throws Exception {
        File t = Files.createTempDirectory("savecompare").toFile();
        try {
            long old = 1_700_000_000_000L, mid = old + 3_600_000L, now = old + 7_200_000L;
            File app = new File(t, "app/0100152000022000"), folder = new File(t, "Switch Saves/Mario Kart 8 Deluxe [0100152000022000]");
            write(new File(app, "userdata.dat"), "v1", old);
            write(new File(folder, "userdata.dat"), "v1", now);
            check(SaveCompare.compare(folder, app) == SaveCompare.Which.SAME, "the same files are the same save, whatever their times");

            // Turn off: the folder played on since it was set, the app keeps the save from before
            write(new File(folder, "userdata.dat"), "v2", now);
            check(SaveCompare.compare(folder, app) == SaveCompare.Which.FROM_NEWER, "the save played until now is newer than the app's old one");
            check(SaveCompare.compare(app, folder) == SaveCompare.Which.THERE_NEWER, "and the other way round, the one there is newer");
            check(SaveCompare.newest(folder) == now && SaveCompare.newest(app) == old, "the newest file's time: " + SaveCompare.newest(folder));

            // the device save counts too
            write(new File(SaveStore.device(app), "rp.dat"), "replay", now + 1000);
            check(SaveCompare.compare(folder, app) == SaveCompare.Which.THERE_NEWER, "a newer device save makes the save newer");
            check(SaveCompare.newest(app) == now + 1000, "the device save's time");

            // a folder's own time does not count (a commit's rename sets it)
            File empty = new File(t, "e/0100000000010000"), other = new File(t, "o/0100000000010000");
            write(new File(empty, "File1.bin"), "a", old);
            new File(empty, "sub").mkdirs();
            new File(empty, "sub").setLastModified(now);
            write(new File(other, "File1.bin"), "b", mid);
            check(SaveCompare.newestIn(empty) == old, "a folder alone is not a newer file");
            check(SaveCompare.compare(other, empty) == SaveCompare.Which.FROM_NEWER, "so the other save is newer");

            // another user's save, alone
            File ua = new File(app.getPath() + SaveStore.USER_SUFFIX + "0123456789abcdef0123456789abcdef"), ub = new File(folder.getPath() + SaveStore.USER_SUFFIX + "0123456789abcdef0123456789abcdef");
            write(new File(ua, "userdata.dat"), "anna", old);
            write(new File(ub, "userdata.dat"), "anna", mid);
            check(SaveCompare.compareUser(ub, ua) == SaveCompare.Which.SAME, "another user's same save");
            write(new File(ub, "userdata.dat"), "anna 2", mid);
            check(SaveCompare.compareUser(ub, ua) == SaveCompare.Which.FROM_NEWER, "another user's newer save");
            check(SaveCompare.newestIn(new File(t, "nothing")) == 0, "no folder: 0");
        } finally {
            SaveStore.deleteTree(t);
        }
        System.out.println("PASS " + checks);
    }

    private static void write(File f, String s, long time) throws IOException {
        File p = f.getParentFile();
        if (p != null) p.mkdirs();
        try (FileOutputStream o = new FileOutputStream(f)) { o.write(s.getBytes(StandardCharsets.UTF_8)); }
        if (!f.setLastModified(time)) throw new IOException("cannot set the time of " + f);
    }
}
