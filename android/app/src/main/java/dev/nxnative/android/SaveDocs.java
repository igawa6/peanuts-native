package dev.nxnative.android;
// PEANUTS: new file. The saves as documents (issue #1790): what SavesProvider shows in the system file picker and how another app's write reaches a save, without
// Android classes, so the JVM test (SaveDocsJvmTest, run by peanuts/tests/test_saves_provider.py) runs it with SaveStore and UserSaveDirs.

import java.io.File;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Every game's save as a tree of documents: the root, then each game's save folders, then their files.
 * <ul>
 * <li><b>The folders</b>: the game's save (the first user's: Folders.save, so a save folder picked for the game or in Settings › Library is the one shown), its
 *     device save (&lt;save&gt;_device) and the other users' saves (&lt;save&gt;_user_&lt;uid&gt;, UserSaveDirs). Only the folders themselves: what lies beside them
 *     (.lock, .work, .new, .restore, .pend*, …) is never listed, and no id can name it. .lock matters most: a POSIX record lock goes when its process closes ANY
 *     descriptor of the file (SaveStore.Lock).</li>
 * <li><b>Ids</b> are built from the title ID, never the game's name: &lt;ID&gt;, &lt;ID&gt;_device, &lt;ID&gt;_user_&lt;uid&gt;, then /&lt;path inside&gt;. Other
 *     apps store them, so they outlive a rename and a change of save folder. They come from other apps too, so each one is checked to stay inside its save
 *     folder ({@link #resolve}).</li>
 * <li><b>A read</b> is the file itself, read-only; it may stay open while the game runs. One opened while a write of that save folder is open or being committed
 *     waits for it ({@link #awaitWrite}), so the other app can read its write back: the commit runs after the other app's close() has returned.</li>
 * <li><b>A write</b> ({@link #beginWrite}) never touches the save until it is done: under the game's lock (the first user's, as UserSaves.locked; and a user's own
 *     too, as SaveStore.restore takes it) a stopped swap is finished first, the save folder is copied to &lt;folder&gt;.restore beside it and the other app writes
 *     to its file there ("rwt" truncates that copy, never the save). A clean close commits it ({@link Write#commit}: the file synced, then SaveStore.swap, the
 *     host's roll-forward journal); a failed one ({@link Write#abort}) deletes the copy. Killed before the swap's marker, nothing names the copy and the save is
 *     untouched (the next write or restore clears the copy); after it, the next game start or write finishes the swap. A game that runs, a backup or restore that
 *     works, or another app's write of the same save, refuses the write with a sentence the other app can show.</li>
 * </ul>
 */
final class SaveDocs {
    static final String ROOT = "root";

    /** One game in the picker: its title ID (upper case), the folder name it shows ("Name [ID]") and its save folder (the first user's) */
    static final class GameSave {
        final String id, label;
        final File save;

        GameSave(String id, String label, File save) { this.id = id; this.label = label; this.save = save; }
    }

    /** The games, read anew for each request (a game added or a save folder changed shows at once) */
    interface Games { List<GameSave> list(); }

    private final Games games;

    SaveDocs(Games games) { this.games = games; }

    /** A document: the root (game null), a save folder (rel ""), or a file or folder inside one */
    static final class Doc {
        final String id, name;
        final GameSave game;
        final File part, file;   // the save folder (main, device or a user's) and the document's own file
        final String rel;

        Doc(String id, String name, GameSave game, File part, File file, String rel) { this.id = id; this.name = name; this.game = game; this.part = part; this.file = file; this.rel = rel; }

        boolean dir() { return game == null || Files.isDirectory(file.toPath(), LinkOption.NOFOLLOW_LINKS); }
        boolean root() { return game == null; }
        long size() { return dir() ? 0 : file.length(); }
        long modified() { return game == null ? 0 : file.lastModified(); }
    }

    private static final Pattern FOLDER = Pattern.compile("([0-9A-F]{16})(" + SaveStore.DEVICE_SUFFIX + "|" + SaveStore.USER_SUFFIX + "[0-9a-f]{32})?");

    /** The document an id names; FileNotFoundException when it names nothing, or anything outside a game's save folders */
    Doc resolve(String id) throws FileNotFoundException {
        if (id == null) throw new FileNotFoundException("no document id");
        if (id.equals(ROOT)) return new Doc(ROOT, "", null, null, null, "");
        int slash = id.indexOf('/');
        String folder = slash < 0 ? id : id.substring(0, slash), rel = slash < 0 ? "" : id.substring(slash + 1);
        Matcher m = FOLDER.matcher(folder);
        if (!m.matches()) throw new FileNotFoundException(id + ": not a save");
        GameSave g = game(m.group(1));
        if (g == null) throw new FileNotFoundException(id + ": no game with this title ID");
        String suffix = m.group(2) == null ? "" : m.group(2);
        File part = new File(g.save.getPath() + suffix);
        if (!Files.isDirectory(part.toPath(), LinkOption.NOFOLLOW_LINKS)) throw new FileNotFoundException(id + ": this save is not there");
        if (slash >= 0) {
            if (rel.isEmpty()) throw new FileNotFoundException(id + ": not a save");
            for (String s : rel.split("/", -1)) if (s.isEmpty() || s.equals(".") || s.equals("..") || s.indexOf('\\') >= 0 || s.indexOf('\0') >= 0) throw new FileNotFoundException(id + ": not a save");
        }
        File f = rel.isEmpty() ? part : new File(part, rel);
        if (!SaveStore.inside(f, part)) throw new FileNotFoundException(id + ": outside its save");
        for (Walk p = new Walk(part, rel); p != null; p = p.parent()) if (Files.isSymbolicLink(p.file.toPath())) throw new FileNotFoundException(id + ": a link");
        if (!Files.exists(f.toPath(), LinkOption.NOFOLLOW_LINKS)) throw new FileNotFoundException(id + ": not there");
        String name = rel.isEmpty() ? g.label + suffix : f.getName();
        return new Doc(id, name, g, part, f, rel);
    }

    /** rel's path below part, walked up to part itself, for the link check */
    private static final class Walk {
        final File part, file;
        final String rel;

        Walk(File part, String rel) { this.part = part; this.rel = rel; file = rel.isEmpty() ? part : new File(part, rel); }

        Walk parent() {
            if (rel.isEmpty()) return null;
            int i = rel.lastIndexOf('/');
            return new Walk(part, i < 0 ? "" : rel.substring(0, i));
        }
    }

    private GameSave game(String id) {
        for (GameSave g : games.list()) if (g.id.equals(id)) return g;
        return null;
    }

    /** A folder's documents: the root's are every game's save folders (main, device, each other user's) that are there; a folder's, its files and folders by name */
    List<Doc> children(String parentId) throws FileNotFoundException {
        Doc p = resolve(parentId);
        List<Doc> out = new ArrayList<>();
        if (p.root()) {
            Set<String> seen = new HashSet<>();
            for (GameSave g : games.list()) {
                if (!seen.add(g.id)) continue;
                List<String> ids = new ArrayList<>();
                ids.add(g.id);
                ids.add(g.id + SaveStore.DEVICE_SUFFIX);
                for (String uid : UserSaveDirs.others(g.save).keySet()) ids.add(g.id + SaveStore.USER_SUFFIX + uid);
                for (String i : ids) {
                    try { out.add(resolve(i)); } catch (FileNotFoundException e) { /* that save is not there */ }
                }
            }
            return out;
        }
        if (!p.dir()) throw new FileNotFoundException(parentId + ": not a folder");
        String[] l = p.file.list();
        if (l == null) return out;
        Arrays.sort(l);
        for (String n : l) {
            try { out.add(resolve(p.id + "/" + n)); } catch (FileNotFoundException e) { /* a link, or gone meanwhile */ }
        }
        return out;
    }

    /** Whether doc is below parent (DocumentsProvider.isChildDocument: what makes the root grantable as a tree) */
    boolean isChild(String parentId, String docId) {
        try {
            Doc p = resolve(parentId), d = resolve(docId);
            if (d.root()) return false;
            return p.root() || d.id.startsWith(p.id + "/");
        } catch (FileNotFoundException e) {
            return false;
        }
    }

    // ---- Writes ----

    /** The save folders with a write open or being committed, by canonical path: a read of one waits for it (the close listener may run after the reader's open) */
    private final Map<String, CountDownLatch> committing = new HashMap<>();
    /** The games with a write open now (their first user's folder, canonical): a second write of the same game is refused with its own sentence */
    private final Set<String> writing = new HashSet<>();

    static final String RUNNING = "The game is running, or a backup or restore of its save is working: close the game first, then save again",
            BUSY = "Another app is saving this game's save: try again when it is done";

    /** A write in progress: the other app writes {@link #file}, a copy of the save folder's file in &lt;folder&gt;.restore */
    final class Write {
        final Doc doc;
        final File file;
        private final File copy;
        private final List<SaveStore.Lock> locks;
        private final String key;
        private final CountDownLatch done = new CountDownLatch(1);
        private boolean over;

        private Write(Doc doc, File copy, List<SaveStore.Lock> locks, String key) {
            this.doc = doc;
            this.copy = copy;
            this.locks = locks;
            this.key = key;
            file = new File(copy, doc.rel);
        }

        /** The other app closed it cleanly: the file synced, then swapped into the save folder (SaveStore.swap). Releases the locks either way */
        void commit() throws IOException {
            synchronized (this) { if (over) return; over = true; }
            try {
                try (FileChannel c = FileChannel.open(file.toPath(), StandardOpenOption.WRITE)) { c.force(true); }
                SaveStore.swap(copy, doc.part);
            } finally {
                release();
            }
        }

        /** The other app failed (closeWithError, or it died): the copy goes, the save was never touched */
        void abort() {
            synchronized (this) { if (over) return; over = true; }
            try { SaveStore.deleteTree(copy); } finally { release(); }
        }

        /** The test's stop of the launcher's process: the locks go (as the process ending releases them), nothing else happens */
        void killed() {
            synchronized (this) { over = true; }
            release();
        }

        private void release() {
            for (int i = locks.size() - 1; i >= 0; i--) locks.get(i).close();
            synchronized (SaveDocs.this) {
                writing.remove(key);
                committing.remove(SaveStore.canon(doc.part), done);
            }
            done.countDown();
        }
    }

    /**
     * Starts a write of a file document: the game's lock (and the user's own for another user's save), a stopped swap finished, the save folder copied beside
     * it. IOException with the sentence for the other app when it is refused: the game runs, a backup or restore works, or another app is writing that save
     */
    Write beginWrite(String id) throws IOException {
        Doc d = resolve(id);
        if (d.root() || d.rel.isEmpty() || d.dir()) throw new FileNotFoundException(id + ": not a file");
        String key = SaveStore.canon(d.game.save);
        synchronized (this) {
            if (writing.contains(key)) throw new IOException(BUSY);
            writing.add(key);
        }
        List<SaveStore.Lock> locks = new ArrayList<>();
        File copy = new File(d.part.getAbsoluteFile().getParentFile(), d.part.getName() + SaveStore.RESTORE_SUFFIX);
        boolean ok = false;
        try {
            SaveStore.Lock l = SaveStore.tryLock(d.game.save);
            if (l == null) throw new IOException(RUNNING);
            locks.add(l);
            boolean user = SaveStore.accountOnly(d.part);
            if (user) {
                SaveStore.Lock u = SaveStore.tryLock(d.part);
                if (u == null) throw new IOException(RUNNING);
                locks.add(u);
            }
            SaveStore.recoverLocked(d.game.save);
            if (user) SaveStore.recoverLocked(d.part);
            if (copy.exists()) SaveStore.deleteTree(copy);   // left by a write or restore stopped before its marker: nothing names it (recovered just now)
            if (copy.exists()) throw new IOException("cannot clear " + copy);
            SaveStore.copyTree(d.part, copy);
            String diff = SaveStore.scan(d.part).diff(SaveStore.scan(copy));
            if (diff != null) throw new IOException("the copy of the save does not match it (" + diff + ")");
            Write w = new Write(d, copy, locks, key);
            synchronized (this) { committing.put(SaveStore.canon(d.part), w.done); }
            ok = true;
            return w;
        } finally {
            if (!ok) {
                if (copy.exists() && !SaveStore.pending(d.part)) SaveStore.deleteTree(copy);
                for (int i = locks.size() - 1; i >= 0; i--) locks.get(i).close();
                synchronized (this) { writing.remove(key); }
            }
        }
    }

    /** A read of a save folder waits for a write of it that is open or being committed, at most ms; true when none is pending (any more) */
    boolean awaitWrite(Doc d, long ms) {
        if (d.root()) return true;
        CountDownLatch l;
        synchronized (this) { l = committing.get(SaveStore.canon(d.part)); }
        if (l == null) return true;
        try {
            return l.await(ms, TimeUnit.MILLISECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return false;
        }
    }
}
