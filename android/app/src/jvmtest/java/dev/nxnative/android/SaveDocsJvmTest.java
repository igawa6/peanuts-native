// PEANUTS: new file. The saves as documents (issue #1790) on the JVM, run by peanuts/tests/test_saves_provider.py with SaveStore, UserSaveDirs and SaveDocs.
package dev.nxnative.android;

import java.io.File;
import java.io.FileNotFoundException;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * What the picker lists (the save folders, never what lies beside them), the ids (by title ID; one that leaves its save is refused), and a write: a clean close
 * commits it, a failed one leaves the save untouched, a running game or another app's write refuses it, "rwt" truncates only the copy, a stop before the swap's
 * marker leaves the save as it was and the next write clears the copy, a stop after it is finished by the next start, another user's save holds the game's lock
 * too, and a read opened during a commit waits for it. Prints "PASS" and the number of checks.
 */
public final class SaveDocsJvmTest {
    private static int checks;

    private static void check(boolean ok, String what) {
        checks++;
        if (!ok) throw new AssertionError(what);
    }

    private static final String ID = "0100ABF008968000", ID2 = "01008DB008C2C000", UID = "0123456789abcdef0123456789abcdef";

    public static void main(String[] args) throws Exception {
        File t = Files.createTempDirectory("savedocs").toFile();
        try {
            File root = new File(t, "Switch Saves");
            File save = new File(root, "Pokémon Sword [" + ID + "]"), shield = new File(root, "Pokémon Shield [" + ID2 + "]");
            write(new File(save, "main"), "sword v1");
            write(new File(save, "backup/old"), "old");
            write(new File(SaveStore.device(save), "dev.bin"), "device");
            write(new File(save.getPath() + SaveStore.USER_SUFFIX + UID, "main"), "user v1");
            new File(save.getPath() + SaveStore.LOCK_SUFFIX).createNewFile();
            new File(save.getPath() + ".work").mkdirs();
            write(new File(save.getPath() + ".work", "junk"), "junk");
            shield.mkdirs();   // a game with an empty save
            List<SaveDocs.GameSave> list = new ArrayList<>();
            list.add(new SaveDocs.GameSave(ID, "Pokémon Sword [" + ID + "]", save));
            list.add(new SaveDocs.GameSave(ID2, "Pokémon Shield [" + ID2 + "]", shield));
            list.add(new SaveDocs.GameSave("0100000000010000", "Gone [0100000000010000]", new File(root, "never made")));
            SaveDocs docs = new SaveDocs(() -> list);
            listing(docs);
            ids(docs, save);
            writes(docs, save);
        } finally {
            SaveStore.deleteTree(t);
        }
        System.out.println("PASS " + checks);
    }

    private static void listing(SaveDocs docs) throws IOException {
        List<String> names = new ArrayList<>(), ids = new ArrayList<>();
        for (SaveDocs.Doc d : docs.children(SaveDocs.ROOT)) { names.add(d.name); ids.add(d.id); }
        check(names.equals(Arrays.asList("Pokémon Sword [" + ID + "]", "Pokémon Sword [" + ID + "]_device", "Pokémon Sword [" + ID + "]_user_" + UID,
                "Pokémon Shield [" + ID2 + "]")), "the root lists each save folder by its name, nothing beside them: " + names);
        check(ids.equals(Arrays.asList(ID, ID + "_device", ID + "_user_" + UID, ID2)), "ids are the title ID's: " + ids);
        List<String> in = new ArrayList<>();
        for (SaveDocs.Doc d : docs.children(ID)) in.add(d.id + (d.dir() ? "/" : ""));
        check(in.equals(Arrays.asList(ID + "/backup/", ID + "/main")), "a save folder lists its files: " + in);
        check(docs.children(ID + "/backup").get(0).id.equals(ID + "/backup/old"), "a folder inside a save lists its files");
        check(docs.children(ID2).isEmpty(), "an empty save lists nothing");
        check(docs.isChild(SaveDocs.ROOT, ID + "/backup/old") && docs.isChild(ID, ID + "/main") && !docs.isChild(ID + "_device", ID + "/main")
                && !docs.isChild(ID, ID2) && !docs.isChild(ID, SaveDocs.ROOT), "isChild follows the tree");
    }

    private static void ids(SaveDocs docs, File save) throws IOException {
        check(docs.resolve(ID + "/main").file.equals(new File(save, "main")), "an id names its file");
        check(docs.resolve(ID).name.equals("Pokémon Sword [" + ID + "]"), "a save folder shows the game's name");
        for (String bad : new String[] {ID + "/../x", ID + "/..", ID + "/./main", ID + "//main", ID + "/", ID.toLowerCase() + "/main", "0100ABF008968001/main",
                ID + ".lock", ID + ".work", ID + ".work/junk", ID + "_user_" + UID.toUpperCase(), ID + "_device/../" + save.getName() + ".work/junk", ID + "/nothing",
                "0100000000010000", "/etc/passwd", "../" + ID, ID + "\\..\\x", ""})
            check(refused(docs, bad), "refused: " + bad);
        File outside = new File(save.getParentFile(), "outside");
        write(new File(outside, "secret"), "secret");
        try {
            Files.createSymbolicLink(new File(save, "link").toPath(), outside.toPath());
            check(refused(docs, ID + "/link/secret") && refused(docs, ID + "/link"), "a link inside a save leads nowhere");
            for (SaveDocs.Doc d : docs.children(ID)) check(!d.id.contains("link"), "a link is not listed");
            Files.delete(new File(save, "link").toPath());
        } catch (UnsupportedOperationException | IOException e) {
            System.out.println("links not checked: " + e);
        }
    }

    private static boolean refused(SaveDocs docs, String id) {
        try { docs.resolve(id); return false; } catch (FileNotFoundException e) { return true; }
    }

    private static void writes(SaveDocs docs, File save) throws Exception {
        File main = new File(save, "main"), copy = new File(save.getPath() + SaveStore.RESTORE_SUFFIX);
        // a clean close: the copy is written ("rwt" truncates it, never the save), then swapped in
        SaveDocs.Write w = docs.beginWrite(ID + "/main");
        check(w.file.equals(new File(copy, "main")) && read(w.file).equals("sword v1"), "the app writes a copy of the save's file");
        check(SaveStore.inUse(save), "the game's lock is held while the app writes: the game cannot start");
        try (RandomAccessFile f = new RandomAccessFile(w.file, "rw")) { f.setLength(0); }
        check(read(main).equals("sword v1"), "truncating the copy leaves the save");
        write(w.file, "sword v2");
        expectRefused(docs, ID + "/main", SaveDocs.BUSY, "a second write of the same game");
        expectRefused(docs, ID + "_device/dev.bin", SaveDocs.BUSY, "a write of its device save meanwhile");
        w.commit();
        check(read(main).equals("sword v2") && read(new File(save, "backup/old")).equals("old"), "a clean close commits the file and keeps the rest of the save");
        check(!copy.exists() && !SaveStore.pending(save) && !SaveStore.inUse(save), "nothing is left behind and the lock is released");
        check(read(new File(SaveStore.device(save), "dev.bin")).equals("device"), "the device save is untouched");

        // a failed close: the save was never touched
        w = docs.beginWrite(ID + "/main");
        write(w.file, "half");
        w.abort();
        check(read(main).equals("sword v2") && !copy.exists() && !SaveStore.inUse(save), "a failed close leaves the save and deletes the copy");

        // the game runs (or a backup or restore works): refused before anything is copied
        try (SaveStore.Lock game = SaveStore.lock(save)) {
            expectRefused(docs, ID + "/main", SaveDocs.RUNNING, "a write while the game runs");
            check(!copy.exists(), "nothing was copied for a refused write");
        }

        // killed before the swap's marker: the save is as it was, the next write clears the copy
        w = docs.beginWrite(ID + "/main");
        write(w.file, "lost");
        w.killed();
        check(read(main).equals("sword v2") && copy.isDirectory() && !SaveStore.pending(save), "a stop before the marker leaves the save");
        check(!SaveStore.recover(save) && read(main).equals("sword v2"), "a game start does not take an unnamed copy");
        w = docs.beginWrite(ID + "/main");
        check(read(w.file).equals("sword v2"), "the next write starts from the save, not the stopped copy");
        write(w.file, "sword v3");
        w.commit();
        check(read(main).equals("sword v3"), "and commits");

        // killed after the marker: the next game start finishes the swap
        w = docs.beginWrite(ID + "/main");
        write(w.file, "sword v4");
        Files.write(SaveStore.marker(save, 1).toPath(), copy.getAbsolutePath().getBytes(StandardCharsets.UTF_8));   // what SaveStore.swap writes first
        w.killed();
        check(SaveStore.pending(save), "the marker names the copy");
        check(SaveStore.recover(save) && read(main).equals("sword v4") && !copy.exists() && !SaveStore.pending(save), "a game start after the marker finishes the swap");

        // another user's save: the game's lock and the user's own
        File user = new File(save.getPath() + SaveStore.USER_SUFFIX + UID);
        w = docs.beginWrite(ID + "_user_" + UID + "/main");
        check(SaveStore.inUse(save) && SaveStore.inUse(user), "another user's write holds the game's lock and the user's");
        write(w.file, "user v2");
        w.commit();
        check(read(new File(user, "main")).equals("user v2") && read(main).equals("sword v4"), "another user's save is written, the first user's is not");
        check(!new File(user.getPath() + SaveStore.RESTORE_SUFFIX).exists(), "its copy is gone");

        // the device save
        w = docs.beginWrite(ID + "_device/dev.bin");
        write(w.file, "device v2");
        w.commit();
        check(read(new File(SaveStore.device(save), "dev.bin")).equals("device v2"), "the device save is written");

        // a read opened while a write is open waits for its commit
        SaveDocs.Doc d = docs.resolve(ID + "/main");
        check(docs.awaitWrite(d, 10), "no write: a read goes at once");
        SaveDocs.Write open = docs.beginWrite(ID + "/main");
        write(open.file, "sword v5");
        check(!docs.awaitWrite(d, 50), "a read waits while the write is open");
        AtomicBoolean seen = new AtomicBoolean();
        Thread reader = new Thread(() -> {
            if (docs.awaitWrite(d, 10_000)) {
                try { seen.set(read(main).equals("sword v5")); } catch (IOException e) { /* fails below */ }
            }
        });
        reader.start();
        Thread.sleep(100);
        open.commit();
        reader.join(10_000);
        check(seen.get(), "the read after the close sees the write");

        // a folder is never written
        check(refusedWrite(docs, ID) && refusedWrite(docs, ID + "/backup") && refusedWrite(docs, SaveDocs.ROOT), "folders and the root are not written");
    }

    private static void expectRefused(SaveDocs docs, String id, String why, String what) {
        try {
            docs.beginWrite(id).abort();
            check(false, what + " was not refused");
        } catch (IOException e) {
            check(why.equals(e.getMessage()), what + " is refused with its sentence: " + e.getMessage());
        }
    }

    private static boolean refusedWrite(SaveDocs docs, String id) {
        try { docs.beginWrite(id).abort(); return false; } catch (IOException e) { return true; }
    }

    private static void write(File f, String s) throws IOException {
        File p = f.getParentFile();
        if (p != null) p.mkdirs();
        try (FileOutputStream o = new FileOutputStream(f)) { o.write(s.getBytes(StandardCharsets.UTF_8)); }
    }

    private static String read(File f) throws IOException { return new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8); }
}
