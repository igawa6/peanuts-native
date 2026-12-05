package dev.nxnative.android;
// PEANUTS: new file. Two saves of one game compared when Settings › Library › Save folder changes (DefaultSaves): the place a game moves to may hold a save
// already, the app's own from before the folder was set (Turn off), or a folder's from an earlier pick. Without Android classes, so the JVM test
// (SaveCompareJvmTest, run by peanuts/tests/test_save_folder.py) runs it with SaveStore.

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.util.Map;

final class SaveCompare {
    private SaveCompare() {}

    enum Which {
        /** the same files (paths, sizes, SHA-256): nothing to choose */
        SAME,
        /** they differ, and the save the game played until now has the newer file: the one in the new place is older */
        FROM_NEWER,
        /** they differ, and the one in the new place has the newer file (or as new) */
        THERE_NEWER
    }

    /** from: the save the game played until now; there: the one in the place it moves to. Both are whole saves (main, and the device save beside it) */
    static Which compare(File from, File there) throws IOException {
        if (SaveStore.scanParts(SaveStore.parts(from)).diff(SaveStore.scanParts(SaveStore.parts(there))) == null) return Which.SAME;
        return newest(from) > newest(there) ? Which.FROM_NEWER : Which.THERE_NEWER;
    }

    /** Another user's save (&lt;save&gt;_user_&lt;uid&gt;: their account save alone, no device save) */
    static Which compareUser(File from, File there) throws IOException {
        if (SaveStore.scan(from).diff(SaveStore.scan(there)) == null) return Which.SAME;
        return newestIn(from) > newestIn(there) ? Which.FROM_NEWER : Which.THERE_NEWER;
    }

    /** The time of a save's newest file, its device save's included; 0 for none */
    static long newest(File save) {
        long t = 0;
        for (Map.Entry<String, File> e : SaveStore.parts(save).entrySet()) t = Math.max(t, newestIn(e.getValue()));
        return t;
    }

    /** The newest file's time below a folder, 0 for none (folders alone do not count: a commit leaves them with the time of its rename) */
    static long newestIn(File dir) {
        long t = 0;
        String[] l = dir.list();
        if (l == null) return 0;
        for (String n : l) {
            File f = new File(dir, n);
            if (Files.isSymbolicLink(f.toPath())) continue;
            t = Math.max(t, Files.isDirectory(f.toPath(), LinkOption.NOFOLLOW_LINKS) ? newestIn(f) : f.lastModified());
        }
        return t;
    }
}
