package dev.peanuts.app;

import static dev.peanuts.ui.AppText.quantity;
import static dev.peanuts.ui.AppText.ui;

import android.app.Activity;
import android.app.ActivityManager;
import android.app.AlertDialog;
import android.content.Context;
import android.widget.CheckBox;
import android.widget.TextView;

import java.io.File;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * Settings › Storage: lists what the app wrote that can go (StorageScan), grouped by kind with each item's size and the total, and removes only what the player ticks
 * and confirms. A game's pack and shaders go only through its "Remove game data…", which names every folder first. Saves are never listed or removed (StorageScan's
 * guard; the save folders of every game, picked or default, are added to it here). Refused while a game, Prepare, a copy, a save backup or a pack export runs.
 */
final class StorageUi {
    private StorageUi() {}

    /** Why nothing may be scanned now, or null */
    private static String busy(Context c, List<Game> games) {
        ActivityManager am = (ActivityManager) c.getSystemService(Context.ACTIVITY_SERVICE);
        List<ActivityManager.RunningAppProcessInfo> l = am == null ? null : am.getRunningAppProcesses();
        if (l != null) for (ActivityManager.RunningAppProcessInfo p : l) {
            if (p.processName == null) continue;
            if (p.processName.endsWith(":game")) return ui(c, R.string.files_a_game_is_running_stop_it);
            if (p.processName.endsWith(":pack")) return ui(c, R.string.files_prepare_is_running_wait_for_it);
        }
        if (GameCopy.running()) return ui(c, R.string.files_a_copy_into_the_app_is);
        for (Game g : games) if (SaveUi.busy(g.titleId) || PackUi.busy(g.titleId)) return ui(c, R.string.files_a_save_backup_or_a_pack, g.name);
        return null;
    }

    /** The app's folders, with every save folder the app knows of protected */
    static StorageScan.Roots roots(Context c, List<Game> games) {
        StorageScan.Roots r = new StorageScan.Roots(AppStorage.root(c), c.getFilesDir(), c.getCacheDir(), c.getNoBackupFilesDir());
        Set<String> ids = new LinkedHashSet<>();
        for (Profile p : Profile.all()) ids.add(p.titleId);
        for (Game g : games) {
            ids.add(g.titleId);
            r.save(Folders.save(c, g));
            r.save(Prefs.oldSaveDefault(new File(g.gameDir), g.titleId));
        }
        for (String id : ids) {
            String picked = Prefs.folder(c, "save_" + id);
            if (picked != null) r.save(new File(picked));
            r.save(AppStorage.save(c, id));
            r.save(AppStorage.appSave(c, id));   // PEANUTS: with a save folder set (DefaultSaves) the app's own copy is protected too
            java.io.File def = AppStorage.defaultSaveDir(c, id);
            if (def != null) r.save(def);
        }
        return r;
    }

    static List<StorageScan.Listed> listed(List<Game> games) {
        List<StorageScan.Listed> l = new ArrayList<>();
        for (Game g : games) l.add(new StorageScan.Listed(g.titleId, g.gameDir, g.packDir));
        return l;
    }

    static void dialog(MainActivity a) {
        List<Game> games = Game.load(a);
        String why = busy(a, games);
        if (why != null) { a.error(why); return; }
        AlertDialog wait = new dev.peanuts.ui.Sheet(a).setMessage(ui(a, R.string.files_looking_at_the_apps_storage)).setCancelable(false).show();
        Context app = a.getApplicationContext();
        new Thread(() -> {
            StorageScan.Roots r = roots(app, games);
            List<StorageScan.Item> items = StorageScan.scan(r, listed(games), BuildConfig.NX_DMSH_VK_CHAIN, Updater.pending());
            a.runOnUiThread(() -> {
                wait.dismiss();
                if (!gone(a)) show(a, r, games, items);
            });
        }, "nxstorage-scan").start();
    }

    private static boolean gone(Activity a) { return a.isFinishing() || a.isDestroyed(); }

    private static void show(MainActivity a, StorageScan.Roots r, List<Game> games, List<StorageScan.Item> items) {
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        TextView total = box.text("");
        List<CheckBox> boxes = new ArrayList<>();
        List<StorageScan.Item> order = new ArrayList<>();
        Runnable sum = () -> {
            long n = 0;
            for (int i = 0; i < boxes.size(); i++) if (boxes.get(i).isChecked()) n += order.get(i).bytes;
            total.setText(ui(a, R.string.files_found_that_can_go_ticked_saves, StorageScan.bytes(StorageScan.total(items)), StorageScan.bytes(n)));
        };
        if (items.isEmpty()) box.note(ui(a, R.string.files_nothing_to_clean_up));
        for (Map.Entry<StorageScan.Kind, List<StorageScan.Item>> e : StorageScan.byKind(items).entrySet()) {
            StorageScan.Kind k = e.getKey();
            box.group(Ui.section(a, k.title + " \u00b7 " + StorageScan.bytes(StorageScan.total(e.getValue()))));
            box.note(k.about);
            for (StorageScan.Item it : e.getValue()) {
                CheckBox cb = new CheckBox(a);
                cb.setText(it.label + " · " + StorageScan.bytes(it.bytes));
                cb.setChecked(k.preselected);
                cb.setOnCheckedChangeListener((b, on) -> sum.run());
                box.add(cb, it == e.getValue().get(0) ? dev.peanuts.ui.Sheet.LABEL : 0);   // the kind's check boxes: one block under its heading
                boxes.add(cb);
                order.add(it);
            }
        }
        sum.run();
        if (!games.isEmpty()) {
            box.group(Ui.section(a, ui(a, R.string.files_a_games_data)));
            box.note(ui(a, R.string.files_a_games_pack_and_shaders_are));
        }
        AlertDialog[] d = {null};
        for (Game g : games) box.under(Ui.button(a, ui(a, R.string.files_remove_data, g.name), Ui.Kind.TONAL, v -> { d[0].dismiss(); gameData(a, r, games, g); }));
        AlertDialog.Builder b = Ui.sheet(a, ui(a, R.string.setting_library_storage_title), box).setNegativeButton(ui(a, R.string.look_close), null);
        if (!items.isEmpty()) b.setPositiveButton(ui(a, R.string.files_remove_ticked), (x, w) -> {
            List<StorageScan.Item> pick = new ArrayList<>();
            for (int i = 0; i < boxes.size(); i++) if (boxes.get(i).isChecked()) pick.add(order.get(i));
            if (pick.isEmpty()) return;
            confirm(a, r, quantity(a, R.plurals.ui_remove_items, pick.size()), pick, null);
        });
        d[0] = b.show();
    }

    private static void gameData(MainActivity a, StorageScan.Roots r, List<Game> games, Game g) {
        List<StorageScan.Item> l = StorageScan.gameData(r, listed(List.of(g)).get(0), listed(games));
        if (l.isEmpty()) { a.error(ui(a, R.string.files_has_no_data_in_the_apps, g.name)); return; }
        confirm(a, r, ui(a, R.string.files_remove_data_2, g.name), l, ui(a, R.string.files_the_game_stays_in_your_list));
    }

    /** Names exactly what goes, then removes it off the UI thread (each item checked by the guard again) */
    private static void confirm(MainActivity a, StorageScan.Roots r, String title, List<StorageScan.Item> pick, String note) {
        List<StorageScan.Item> l = StorageScan.distinct(pick);
        StringBuilder m = new StringBuilder();
        for (StorageScan.Item it : l) m.append("· ").append(it.label).append(" (").append(StorageScan.bytes(it.bytes)).append(")\n");
        m.append("\n").append(StorageScan.bytes(StorageScan.total(l))).append(ui(a, R.string.files_in_all_this_cannot_be_undone));
        if (note != null) m.append(" ").append(note);
        else m.append(ui(a, R.string.files_saves_are_never_removed));
        Ui.confirmDanger(a, title, m, ui(a, R.string.cheats_remove), () -> {
            String why = busy(a, Game.load(a));   // something may have started while the list showed
            if (why != null) { a.error(why); return; }
            AlertDialog wait = new dev.peanuts.ui.Sheet(a).setMessage(ui(a, R.string.files_removing)).setCancelable(false).show();
            new Thread(() -> {
                StorageScan.Result res = StorageScan.delete(r, l);
                a.runOnUiThread(() -> {
                    wait.dismiss();
                    if (gone(a)) return;
                    a.refresh();
                    String done = ui(a, R.string.files_freed, StorageScan.bytes(res.freed));
                    if (res.problems.isEmpty()) new dev.peanuts.ui.Sheet(a).setMessage(done).setPositiveButton(ui(a, R.string.label_ok), null).show();
                    else Ui.explain(a, ui(a, R.string.files_not_everything_was_removed), done, String.join("\n", res.problems)).setPositiveButton(ui(a, R.string.label_ok), null).show();
                });
            }, "nxstorage-remove").start();
        });
    }
}
