package dev.nxnative.android;

import android.content.Context;

import java.io.File;

/**
 * The app's own data root: getExternalFilesDir(null) (/storage/emulated/0/Android/data/&lt;package&gt;/files; the app's private folder when shared storage is not
 * there), as Eden keeps its user folder. Each app (test, play, release) has its own. It holds:
 * <ul>
 * <li>{@code saves/<title ID>} (and its device save {@code saves/<title ID>_device}): a game's save when no save folder was picked in Folders (Folders.save,
 *     GameActivity.saveDir; an older version's save beside the game is copied in once: SaveMigrate)</li>
 * <li>{@code packs/<title ID>/}: the pack Prepare makes (pack.tsv, the modules, shaders/v-&lt;V&gt;/), and the one Import pack… puts in (PackZip); Folders.packFor
 *     looks here after a picked pack folder and before the older places beside the game (Pack.find), which keep working</li>
 * </ul>
 * The host gets these as plain paths (DM_SAVE, the pack folder), as before. Android removes the folder with the app; the manifest's hasFragileUserData lets the user
 * keep it on uninstall. Save backups stay on shared storage (&lt;Switch2&gt;/save-backups/&lt;id&gt;: Prefs.backupsDir), so they outlive an uninstall either way.
 */
// PEANUTS: class and pack() made public (was package-private) so dev.peanuts.build.ModdedBuild/Prepare can ask for a modded variant's own pack
// folder by its variant id, the same call every other pack lookup already goes through (AppStorage.pack(c, titleId) - here titleId is a variant id
// like "<TITLEID>-mod-<hash>", ModStore.variantId, which this method treats as an ordinary title id: it only ever builds a path and recovers a swap).
public final class AppStorage {
    private AppStorage() {}

    static File root(Context c) {
        File f = c.getExternalFilesDir(null);
        return f != null ? f : c.getFilesDir();
    }

    /** A game's save in app storage, whatever Settings › Library › Save folder says */
    static File appSave(Context c, String titleId) { return new File(root(c), "saves/" + titleId); }

    /**
     * A game's default save (no folder picked for it in Folders): {@code <save folder>/<title ID>} when Settings › Library › Save folder is set (PEANUTS,
     * PeanutsPrefs.saveDir), else the app's saves/&lt;id&gt;. The app's save keeps playing while it holds a save and the save folder's does not (DefaultSaves.pick):
     * setting the folder never hides a save, and DefaultSaves copies the saves across when it is set. Without All files access the folder cannot be written, so
     * the app's save plays until the access is given
     */
    static File save(Context c, String titleId) { return save(c, titleId, null); }

    /** save, with the game's name when the caller has it (a new folder's name; else it is looked up only when the folder has to be named: nameOf) */
    static File save(Context c, String titleId, String name) {
        File app = appSave(c, titleId), def = defaultSaveDir(c, titleId, name);
        if (def == null) return app;
        if (!android.os.Environment.isExternalStorageManager() && !SaveStore.inside(def, root(c))) return app;
        return DefaultSaves.pick(app, def);
    }

    /**
     * Why the save folder set in Settings › Library cannot be used now, null when it can (or none is set): the app lost All files access, or the folder is gone
     * (an SD card that is out, a folder renamed or moved). save then falls back to the app's own save, which is the one from before the folder was set: a game's
     * start refuses instead (GameActivity.saveDir), as it does for a game's own folder that is gone, so no game starts on older progress and splits the two
     */
    static String saveFolderProblem(Context c) {
        String root = dev.peanuts.PeanutsPrefs.saveDir(c);
        if (root == null || root.isEmpty()) return null;
        File r = new File(root);
        if (!android.os.Environment.isExternalStorageManager() && !SaveStore.inside(r, root(c)))
            return "The save folder " + root + " needs All files access, which the app does not have now. Allow it (Settings › Library › Allow file access), "
                    + "or turn the save folder off (Settings › Library › Saves › Turn off, which copies the saves back first). The game was not started, so it "
                    + "does not start on an older save.";
        if (!r.isDirectory())
            return "The save folder " + root + " cannot be reached: an SD card that is out, or a folder renamed or moved? Put it back, or pick where it is now "
                    + "(Settings › Library › Saves › Pick another). The game was not started, so it does not start on an older save.";
        return null;
    }

    /**
     * A game's folder in Settings › Library › Save folder (PEANUTS), null when none is set: the folder there already that ends in "[&lt;TITLE ID&gt;]" (or is named
     * the title ID alone), so renaming the name part changes nothing; else a new "&lt;game name&gt; [&lt;TITLE ID&gt;]" (DefaultSaves.folderIn), the name from the
     * game list, else the game's profile, else the title ID alone
     */
    static File defaultSaveDir(Context c, String titleId) { return defaultSaveDir(c, titleId, null); }

    static File defaultSaveDir(Context c, String titleId, String name) {
        String root = dev.peanuts.PeanutsPrefs.saveDir(c);
        if (root == null || root.isEmpty() || !dev.peanuts.PeanutsPrefs.validTitleId(titleId)) return null;
        String id = titleId.toUpperCase(java.util.Locale.ROOT);
        // the name only when no folder of the game is there yet (nameOf reads the game list and the profiles: once per call, never for a folder found by its ID)
        return DefaultSaves.folderIn(new File(root), id, () -> name != null && !name.isEmpty() ? name : nameOf(c, id));
    }

    private static String nameOf(Context c, String id) {
        for (Game g : Game.load(c)) if (g.titleId.equalsIgnoreCase(id) && g.name != null && !g.name.isEmpty()) return g.name;
        for (Profile p : Profile.all()) if (p.titleId.equalsIgnoreCase(id) && p.name != null && !p.name.isEmpty()) return p.name;
        return null;
    }

    /** The folder that holds the packs (packs/&lt;title ID&gt;) */
    static File packs(Context c) { return new File(root(c), "packs"); }

    /** A game's pack folder: in app storage when it is there already, else the build folder's {@code <title ID>/pack} when the user set one (Settings ›
     *  Library › Build folder) — a new build then lands there instead of the app's own storage, organized by title ID; an existing pack already in app
     *  storage keeps using it, so setting the folder later never moves anything. A swap that stopped part way (PackZip.swapIn) is put back first. */
    public static File pack(Context c, String titleId) {
        File p = new File(packs(c), titleId);
        if (!new File(p, "pack.tsv").isFile()) {   // PEANUTS: no pack in app storage yet; a build folder, if set, is where a NEW one goes (PeanutsPrefs.buildPackDir)
            File build = dev.peanuts.PeanutsPrefs.buildPackDir(c, titleId);
            if (build != null) p = build;
        }
        PackZip.recover(p);
        return p;
    }
}
