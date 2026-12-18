package dev.peanuts.app;

import static dev.peanuts.ui.AppText.ui;

import android.app.AlertDialog;
import android.content.Context;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.util.List;

/**
 * Folders… of one game (its Manage sheet, or Settings › Folders, which asks which game when there are several): the game folder, the pack folder (pack.tsv and
 * shaders/) and the save folder, each picked with the system folder picker and kept per title ID in the app's preferences (Prefs.folder), so an APK update keeps them
 * and the user never has to pick or pack again. Unset = the defaults: the best pack PackFind finds (the app's storage, packs/<id>, AppStorage, first, then
 * beside the game, then <id>-work/<any name> in the game's folder and up to three folders above it); the save in the app's storage (saves/<id>), into which an older version's save beside the game
 * (<Switch2 root>/saves(-test)/<id>) is copied at the game's next start (SaveMigrate; until then that folder is the save). A picked save folder is given to the
 * host as it is (GameActivity.saveDir); when it is empty and the current one has a save, the user is asked before anything is copied, and nothing is ever deleted
 * or moved.
 */
final class Folders {
    static final int PICK_PACK = 20, PICK_SAVE = 21;

    /** The game whose folders the dialog shows: the pickers' results (activityResult) are for it */
    private static Game current;

    private Folders() {}

    /** The pack folder the user picked for a title (null: none). The older single-game key "pack" still counts for the title whose pack it holds */
    static String pickedPack(Context a, String id) {
        String p = Prefs.folder(a, "pack_" + id);
        if (p != null) return p;
        String old = Prefs.folder(a, "pack");
        try {
            if (old != null && Pack.read(new File(old)).titleId.equals(id)) return old;
        } catch (IOException e) {
            // no longer a pack
        }
        return null;
    }

    static void pickedPack(Context a, String id, String path) { Prefs.folder(a, "pack_" + id, path); }

    /**
     * The pack folder for a game folder: the best pack PackFind finds (the picked folder, the app's packs/&lt;id&gt;, beside and inside the game, then &lt;id&gt;-work/&lt;any&gt;
     * in the game's folder and its ancestors) that plays now or after the automatic shader update; else, as before, the picked one when it is a pack of this title,
     * else the app's, else Pack.find's (Prepare then redoes what does not fit there). null when there is no pack of this title at all. Reads pack.tsv files and the
     * game's module headers: call it off the main thread
     */
    static File packFor(Context a, File game, String id) {
        String p = pickedPack(a, id);
        File picked = p != null && isPackOf(new File(p), id) ? new File(p) : null;   // a picked folder that lost its pack is not looked at
        PackFind.Found f = find(a, picked, game, id);
        if (f != null) return f.dir;
        return picked != null ? picked : oldDefault(a, game, id);
    }

    /**
     * A card whose remembered pack folder is gone (GameFile.packFix): the pack the usual search finds instead (app storage first), else the app's packs/&lt;id&gt;; a
     * picked pack folder that is gone is forgotten. The list entry is updated; returns the card as it is now. Reads packs: off the main thread
     */
    static Game repack(Context a, Game g) {
        File pd = new File(g.packDir);
        boolean there = new File(pd, "pack.tsv").isFile();
        if (there || !android.os.Environment.isExternalStorageManager() && !CopyPlan.inApp(AppStorage.root(a), g.packDir)) return g;   // there, or not to be told without access
        String picked = Prefs.folder(a, "pack_" + g.titleId);
        if (picked != null && !new File(picked).exists()) pickedPack(a, g.titleId, null);   // a picked pack folder that is gone: the search below takes over
        File found = packFor(a, new File(g.gameDir), g.titleId);
        String fix = GameFile.packFix(g.packDir, false, found != null && isPackOf(found, g.titleId) ? found.getPath() : null, AppStorage.pack(a, g.titleId).getPath());
        if (fix == null) return g;
        android.util.Log.i("nxnative", g.titleId + ": the pack folder " + g.packDir + " is gone; using " + fix);
        Game n = new Game(g.titleId, g.name, g.gameDir, fix, g.used);
        synchronized (Game.class) {
            List<Game> list = Game.load(a);
            int i = GameFile.index(list, g.gameDir);
            if (i >= 0 && list.get(i).packDir.equals(g.packDir)) { list.set(i, new Game(g.titleId, g.name, g.gameDir, fix, list.get(i).used)); Game.save(a, list); }
        }
        return n;
    }

    /** A picked save folder that is gone (GameFile.saveGone), else null */
    static File goneSave(Context a, Game g) {
        String s = Prefs.folder(a, "save_" + g.titleId);
        boolean readable = android.os.Environment.isExternalStorageManager() || (s != null && CopyPlan.inApp(AppStorage.root(a), s));
        return GameFile.saveGone(s, s != null && new File(s).isDirectory(), readable) ? new File(s) : null;
    }

    /** PEANUTS: why the saves folder of Settings › Library cannot be used for this game now (AppStorage.saveFolderProblem), null when it can or the game has
     *  a save folder of its own: the card says it before Play, as for a picked save folder that is gone */
    static String savesFolderProblem(Context a, Game g) {
        if (g == null || Prefs.folder(a, "save_" + g.titleId) != null) return null;
        return AppStorage.saveFolderProblem(a, g.titleId);
    }

    /** PEANUTS: the saves folder out of reach (savesFolderProblem): try again once it is back; for a game whose own folder in it is gone, the app's own copy
     *  (or a new save) put there instead, the player's choice */
    static void savesFolderDialog(MainActivity a, Game g, String why) {
        String root = dev.peanuts.PeanutsPrefs.saveDir(a);
        if (DefaultSaves.unreachable(a, root) != null) {
            Ui.explain(a, ui(a, R.string.home_saves_folder_out_of_reach), why, root).setPositiveButton(ui(a, R.string.home_try_again), (x, w) -> a.refresh()).setNegativeButton(ui(a, R.string.look_cancel), null).show();
            return;
        }
        File app = AppStorage.appSave(a, g.titleId);
        boolean has = SavesFolder.holds(app);
        String more = has ? ui(a, R.string.files_or_play_the_apps_own_copy, DefaultSaves.when(SaveCompare.newest(app)))
                : ui(a, R.string.files_or_start_a_new_save_there);
        Ui.explain(a, ui(a, R.string.home_games_save_folder_gone), why + "\n\n" + more, root)
                .setPositiveButton(ui(a, R.string.home_try_again), (x, w) -> a.refresh())
                .setNeutralButton(has ? ui(a, R.string.files_use_the_apps_copy) : ui(a, R.string.files_start_a_new_save), (x, w) -> DefaultSaves.refill(a, g.titleId, a::refresh))
                .setNegativeButton(ui(a, R.string.look_cancel), null).show();
    }

    /** The picked save folder that is gone: the app's own save from now on (the picked one is forgotten), or the folder picker */
    static void saveGoneDialog(MainActivity a, Game g, File gone) {
        Ui.explain(a, ui(a, R.string.home_save_folder_gone), GameFile.saveGoneText(gone.getName()), gone.getPath())
                .setPositiveButton(ui(a, R.string.files_use_the_apps_save), (x, w) -> { Prefs.folder(a, "save_" + g.titleId, null); a.refresh(); })
                .setNeutralButton(ui(a, R.string.files_pick_the_folder), (x, w) -> { current = g; a.pickFolder(PICK_SAVE, ui(a, R.string.files_pick_the_folder_for_s_save, g.name)); })
                .setNegativeButton(ui(a, R.string.look_cancel), null).show();
    }

    /** The default pack folder (the Folders "Default" button): packFor without the picked folder */
    static File defaultPack(Context a, File game, String id) {
        PackFind.Found f = find(a, null, game, id);
        return f != null ? f.dir : oldDefault(a, game, id);
    }

    /** PackFind over this game's candidates, with PackCheck.blocking as the judge of the code */
    static PackFind.Found find(Context a, File picked, File game, String id) {
        List<File> c = PackFind.candidates(picked, AppStorage.pack(a, id), game, id, PackFind.volumeRoot(game));
        for (File dir : dev.peanuts.PeanutsPrefs.buildGameDirs(a, id)) {   // PEANUTS: look for existing packs in all configured Build folders
            File pack = new File(dir, "pack");
            if (!c.contains(pack) && new File(pack, "pack.tsv").isFile()) c.add(pack);
        }
        return PackFind.best(c, id, Pack.isDump(game), p -> PackCheck.blocking(a, p, game));
    }

    /** The app's packs/&lt;id&gt; when it holds this title's pack, else the older places beside the game (Pack.find) */
    private static File oldDefault(Context a, File game, String id) {
        File app = AppStorage.pack(a, id);
        return isPackOf(app, id) ? app : Pack.find(game, id);
    }

    private static boolean isPackOf(File dir, String id) {
        try {
            return Pack.read(dir).titleId.equals(id);
        } catch (IOException e) {
            return false;
        }
    }

    /**
     * The save folder the next start of the game uses (the host's DM_SAVE: GameActivity.saveDir): the picked one, else the app's saves/<id>, except while an older
     * version's save beside the game waits to be copied in (SaveMigrate.needed): then that one, which the next start copies, and which Back up / Restore use until then
     */
    static File save(Context a, Game g) { return g == null ? null : save(a, g.titleId, g.gameDir); }

    static File save(Context a, String titleId, String gameDir) {   // PEANUTS: the control interface's status file names it too (GamePagePort.saveFolder)
        String s = Prefs.folder(a, "save_" + titleId);
        if (s != null) return new File(s);
        File app = AppStorage.save(a, titleId), old = Prefs.oldSaveDefault(new File(gameDir), titleId);
        return Prefs.migratedFrom(a, titleId) == null && SaveMigrate.needed(old, app) ? old : app;
    }

    /** The default save folder's state in words: in app storage (and copied there from where), or still beside the game until the next start copies it */
    static String saveState(Context a, Game g, File save) {
        File app = AppStorage.save(a, g.titleId);
        if (!SaveStore.same(save, app)) return ui(a, R.string.files_default_your_save_from_an_earlier, app);
        if (!SaveStore.same(app, AppStorage.appSave(a, g.titleId)))   // PEANUTS: Settings › Library › Saves folder (DefaultSaves)
            return ui(a, R.string.files_default_in_the_saves_folder_set);
        String from = Prefs.migratedFrom(a, g.titleId);
        if (dev.peanuts.PeanutsPrefs.saveDir(a) != null)
            return ui(a, R.string.files_default_in_the_apps_storage_a);
        return ui(a, R.string.files_default_in_the_apps_storage, (from != null ? ui(a, R.string.files_copied_from_which_is_kept_as, from) : ""), (SaveUi.exports(a, g) ? ui(a, R.string.files_back_up_saves_makes_a_zip)
                : ui(a, R.string.files_back_up_saves_puts_copies_in, SaveUi.backups(g))));
    }

    /** Settings › Folders: the only game's folders, else the user picks the game first */
    static void dialog(MainActivity a) {
        List<Game> list = Game.load(a);
        if (list.isEmpty()) { a.error(ui(a, R.string.files_no_games_yet_add_game_first)); return; }
        if (list.size() == 1) { dialog(a, list.get(0)); return; }
        String[] names = new String[list.size()];
        for (int i = 0; i < names.length; i++) names[i] = list.get(i).name + "  (" + list.get(i).titleId + ")";
        new dev.peanuts.ui.Sheet(a).setTitle(ui(a, R.string.files_folders_of_which_game)).setItems(names, (d, w) -> dialog(a, list.get(w))).setNegativeButton(ui(a, R.string.look_cancel), null).show();
    }

    static void dialog(MainActivity a, Game g) {
        current = g;
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        AlertDialog[] d = new AlertDialog[1];

        String pack = pickedPack(a, g.titleId);
        String lp = Pack.libraryProblem(new File(g.packDir), g.titleId);
        String packState = "\n" + (lp == null ? ui(a, R.string.files_shader_library_present, BuildConfig.NX_DMSH_VK_CHAIN) : lp);
        File save = save(a, g);
        String saveKey = "save_" + g.titleId;

        row(a, box, Nup.isNup(new File(g.gameDir)) ? ui(a, R.string.files_game_nup_file) : ui(a, R.string.setting_library_game_folder_title), g.gameDir, ui(a, R.string.files_pick), v -> { d[0].dismiss(); a.addGame(); }, null, null);
        boolean inApp = SaveStore.inside(new File(g.packDir), AppStorage.packs(a));
        row(a, box, ui(a, R.string.files_pack_and_shader_folder_pack_tsv), g.packDir + (pack != null ? ui(a, R.string.files_picked) : inApp ? ui(a, R.string.files_default_in_the_apps_storage_2) : ui(a, R.string.files_default_beside_the_game)) + packState,
                ui(a, R.string.files_pick), v -> { d[0].dismiss(); a.pickFolder(PICK_PACK, ui(a, R.string.home_pick_the_pack_folder_the_one)); },
                pack == null ? null : ui(a, R.string.setting_frame_rate_default), v -> {
                    d[0].dismiss();
                    pickedPack(a, g.titleId, null);
                    if (pack.equals(Prefs.folder(a, "pack"))) Prefs.folder(a, "pack", null);   // the older single-game key, when it was this game's
                    File f = defaultPack(a, new File(g.gameDir), g.titleId);
                    if (f != null) setPack(a, g.titleId, f);
                    dialog(a, g);
                });
        boolean savePicked = Prefs.folder(a, saveKey) != null;
        row(a, box, ui(a, R.string.files_save_folder), save.getPath() + (savePicked ? ui(a, R.string.files_picked) : saveState(a, g, save)),
                ui(a, R.string.files_pick), v -> { d[0].dismiss(); a.pickFolder(PICK_SAVE, ui(a, R.string.files_pick_the_folder_for_s_save, g.name)); },
                savePicked ? ui(a, R.string.setting_frame_rate_default) : null, v -> { d[0].dismiss(); Prefs.folder(a, saveKey, null); dialog(a, g); });
        box.note(ui(a, R.string.files_these_are_kept_when_the_app));
        d[0] = Ui.sheet(a, ui(a, R.string.files_folders, g.name), box).setPositiveButton(ui(a, R.string.label_done), null).show();
    }

    /** One folder: a soft card with its name, its path (selectable) and its buttons */
    private static void row(MainActivity a, dev.peanuts.ui.Sheet.Body box, String title, String value, String b1, View.OnClickListener l1, String b2, View.OnClickListener l2) {
        LinearLayout c = Ui.inner(a, R.color.pn_tint);
        c.addView(Ui.text(a, title, 16, R.color.pn_text, 700));
        TextView v = Ui.small(a, value);
        v.setTextIsSelectable(true);
        Ui.add(c, v, 4);
        LinearLayout r = Ui.row(a);
        r.addView(Ui.button(a, b1, Ui.Kind.PRIMARY, l1));
        if (b2 != null) {
            LinearLayout.LayoutParams lp = Ui.wrap();
            lp.leftMargin = Ui.dp(a, 10);
            r.addView(Ui.button(a, b2, Ui.Kind.QUIET, l2), lp);
        }
        Ui.add(c, r, 10);
        box.group(c);
    }

    /** Every list entry of this title uses the pack folder from now on */
    static void setPack(MainActivity a, String id, File pack) {
        List<Game> list = Game.load(a);
        for (int i = 0; i < list.size(); i++) {
            Game x = list.get(i);
            if (x.titleId.equals(id)) list.set(i, new Game(x.titleId, x.name, x.gameDir, pack.getPath()));
        }
        Game.save(a, list);
        a.refresh();
    }

    /** Pick a pack folder for whichever game it holds (Prepare's "Pick another pack folder"), not for the game the dialog showed last */
    static void pickPack(MainActivity a) {
        current = null;
        a.pickFolder(PICK_PACK, ui(a, R.string.home_pick_the_pack_folder_the_one));
    }

    static boolean activityResult(MainActivity a, int request, File dir) {
        if (request == PICK_PACK) { packPicked(a, dir); return true; }
        if (request == PICK_SAVE) { savePicked(a, dir); return true; }
        return false;
    }

    private static void packPicked(MainActivity a, File dir) {
        Pack p;
        try {
            p = Pack.read(dir);
        } catch (IOException e) {
            a.error(ui(a, R.string.files_not_a_pack_folder, e.getMessage()));
            return;
        }
        String why = Profile.missing(p.titleId, p.name);
        if (why != null) { a.error(why); return; }
        Game g = current;
        if (g != null && !p.titleId.equals(g.titleId)) { a.error(ui(a, R.string.files_that_pack_is_for_not, p.titleId, g.name, g.titleId)); return; }
        pickedPack(a, p.titleId, dir.getPath());
        setPack(a, p.titleId, dir);
        String lp = Pack.libraryProblem(dir, p.titleId);
        // PEANUTS: plain words first (build-text-style.md); the folder and the technical sentence behind Details
        Ui.explain(a, ui(a, R.string.files_build_folder_set), lp == null ? ui(a, R.string.files_it_has_this_app_versions_shaders) : Pack.libraryText(dir, p.titleId),
                ui(a, R.string.files_build_folder, dir, (lp == null ? ui(a, R.string.files_shaders_v, BuildConfig.NX_DMSH_VK_CHAIN) : "\n" + lp)))
                .setPositiveButton(ui(a, R.string.label_ok), (x, w) -> { if (g != null) dialog(a, g); }).show();
    }

    private static void savePicked(MainActivity a, File dir) {
        Game g = current;
        if (g == null) return;
        String key = "save_" + g.titleId;
        File old = save(a, g);
        if (old != null && old.getAbsolutePath().equals(dir.getAbsolutePath())) { dialog(a, g); return; }
        if (isEmpty(dir) && old != null && !isEmpty(old)) {
            new dev.peanuts.ui.Sheet(a).setTitle(ui(a, R.string.files_copy_the_save))
                    .setMessage(ui(a, R.string.files_the_folder_you_picked_is_empty, old, dir))
                    .setPositiveButton(ui(a, R.string.files_copy_and_use), (x, w) -> new Thread(() -> {
                        String err = null;
                        try {
                            copyTree(old, dir);
                        } catch (IOException | RuntimeException e) {
                            err = e.getMessage();
                        }
                        String fe = err;
                        a.runOnUiThread(() -> {
                            if (fe != null) { a.error(ui(a, R.string.files_the_copy_failed_the_save_folder, fe)); return; }
                            Prefs.folder(a, key, dir.getPath());
                            dialog(a, g);
                        });
                    }, "nx-save-copy").start())
                    .setNeutralButton(ui(a, R.string.files_use_it_empty), (x, w) -> { Prefs.folder(a, key, dir.getPath()); dialog(a, g); })
                    .setNegativeButton(ui(a, R.string.look_cancel), null).show();
            return;
        }
        Prefs.folder(a, key, dir.getPath());
        dialog(a, g);
    }

    private static boolean isEmpty(File d) { String[] l = d.list(); return l == null || l.length == 0; }

    /** Copies, never overwrites: a file already in the target stays */
    private static void copyTree(File from, File to) throws IOException {
        if (from.isDirectory()) {
            if (!to.isDirectory() && !to.mkdirs()) throw new IOException("cannot create " + to);
            File[] l = from.listFiles();
            if (l != null) for (File f : l) copyTree(f, new File(to, f.getName()));
        } else if (!to.exists()) Files.copy(from.toPath(), to.toPath());   // no attributes: FUSE /sdcard has no xattrs
    }
}
