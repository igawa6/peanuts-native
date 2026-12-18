package dev.peanuts.companion;

import dev.peanuts.app.R;
import static dev.peanuts.ui.AppText.ui;

import android.app.Activity;
import android.app.AlertDialog;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import dev.peanuts.ui.PUi;

import java.io.File;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/**
 * Companions (Settings › Screens › Companions): the catalog of Eden Duo companion packages, a Banana page (PUi.page, a header with Back) of list cards: the games in
 * the launcher's list first, with Install / Update / Remove, then every other companion. A package installs beside the game's pack (<title ID>-work/peanuts/<Name>/);
 * the game picks it up at its next start. Games without a pack yet are listed but cannot take a package. Install from file puts in a .dsmod.zip from the
 * device without the catalog (CompanionImport, the same installer); a game's Companion section opens this page for that with {@link #EXTRA_TITLE}.
 */
public final class CatalogActivity extends Activity {
    private final Handler ui = new Handler(Looper.getMainLooper());
    private LinearLayout list;
    private TextView status;
    private List<Games.Entry> games = new ArrayList<>();
    private List<Catalog.Item> items = new ArrayList<>();

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        FrameLayout frame = new FrameLayout(this);
        frame.setBackgroundColor(PUi.col(this, dev.peanuts.app.R.color.pn_bg));
        setContentView(frame);
        LinearLayout content = PUi.page(this, frame, 640);
        content.addView(PUi.header(this, PUi.back(this, v -> finish()), ui(CatalogActivity.this, R.string.setting_screens_dual_screen_companions_title), PUi.button(this, ui(CatalogActivity.this, R.string.screens_refresh), PUi.Kind.TONAL, v -> load())));
        // Install from file: a .dsmod.zip on the device, for when the catalog cannot be reached (it shows with the catalog or without it)
        LinearLayout fileCard = PUi.add(content, PUi.listCard(this), 12);
        PUi.Setting file = new PUi.Setting(this, "", "Install from file", v -> pickFile()).value(ui(CatalogActivity.this, R.string.screens_a_dsmod_zip_on_this_device)).chevron(this);
        dev.peanuts.ui.Icons.tile((TextView) file.view.getChildAt(0), "pack-in");
        fileCard.addView(file.view);
        status = PUi.small(this, "");
        PUi.add(content, status, 12);
        list = new LinearLayout(this);
        list.setOrientation(LinearLayout.VERTICAL);
        PUi.add(content, list, 8);
        forTitle = getIntent().getStringExtra(EXTRA_TITLE);
        if (forTitle == null) load();
        else {   // opened by a game's Companion section for its Install from file: the picker at once, and back to the game when it is done
            status.setText(ui(CatalogActivity.this, R.string.screens_pick_the_companions_dsmod_zip_file));
            if (saved == null) pickFile();
        }
    }

    // ---- Install from file (CompanionImport: the catalog install's own checks and swap, Installer.installFile) ----

    /** A game's Companion section opens this page with its title ID: the picked file must be that game's companion, and the page closes when it is done */
    public static final String EXTRA_TITLE = "dev.peanuts.companion_title";
    private static final int REQ_FILE = 1;
    private static final String[] ZIP_TYPES = {"application/zip", "application/x-zip-compressed", "application/x-zip", "application/octet-stream"};   // a .dsmod.zip is often octet-stream
    private String forTitle;

    private void pickFile() {
        android.content.Intent i = new android.content.Intent(android.content.Intent.ACTION_OPEN_DOCUMENT).addCategory(android.content.Intent.CATEGORY_OPENABLE)
                .setType("*/*").putExtra(android.content.Intent.EXTRA_MIME_TYPES, ZIP_TYPES);
        try { startActivityForResult(i, REQ_FILE); }
        catch (android.content.ActivityNotFoundException e) { dev.peanuts.ui.Toasts.makeText(this, ui(CatalogActivity.this, R.string.build_this_device_has_no_file_picker), Toast.LENGTH_LONG).show(); if (forTitle != null) finish(); }
    }

    @Override protected void onActivityResult(int request, int code, android.content.Intent data) {
        super.onActivityResult(request, code, data);
        if (request != REQ_FILE) return;
        android.net.Uri uri = code == RESULT_OK && data != null ? data.getData() : null;
        if (uri == null) { if (forTitle != null) finish(); return; }   // cancelled
        status.setText(ui(CatalogActivity.this, R.string.screens_reading_the_file));
        new Thread(() -> {
            File zip = null; String err = null;
            String name = CompanionImport.displayName(this, uri);
            try { zip = CompanionImport.copy(this, uri); } catch (java.io.IOException e) { err = ui(CatalogActivity.this, R.string.screens_the_file_could_not_be_read, e.getMessage()); }
            final File fzip = zip; final String ferr = err;
            ui.post(() -> {
                if (isFinishing() || isDestroyed()) { if (fzip != null) fzip.delete(); return; }
                if (ferr != null) fileDone(ui(CatalogActivity.this, R.string.game_not_installed_2), ferr, false);
                else installFile(fzip, name, false);
            });
        }, "peanuts-companion-file").start();
    }

    /** Installs the copied file (deleted at the end, also when the answer is No to an older version) */
    private void installFile(File zip, String name, boolean allowOlder) {
        status.setText(ui(CatalogActivity.this, R.string.screens_installing_from_the_file));
        new Thread(() -> {
            CompanionImport.Done done = null; String err = null, older = null;
            try {
                done = CompanionImport.install(this, zip, name, forTitle, allowOlder, (what, n, total) -> ui.post(() -> status.setText(ui(CatalogActivity.this, R.string.screens_installing_from_the_file_2, (total > 0 ? (n * 100 / total) + " %" : ui(CatalogActivity.this, R.string.screens_files, n))))));
            } catch (CompanionFile.Refused e) {
                if (CompanionFile.Refused.OLDER.equals(e.code)) older = e.getMessage(); else err = e.getMessage();
            } catch (java.io.IOException | RuntimeException e) { err = e.getMessage() == null ? e.toString() : e.getMessage(); }
            if (older == null) zip.delete();
            final CompanionImport.Done fdone = done; final String ferr = err, folder = older;
            ui.post(() -> {
                if (isFinishing() || isDestroyed()) { zip.delete(); return; }
                if (folder != null) {
                    new dev.peanuts.ui.Sheet(this).setTitle(ui(CatalogActivity.this, R.string.screens_install_an_older_version)).setMessage(ui(CatalogActivity.this, R.string.screens_install_it_anyway_the_installed_version, folder))
                            .setPositiveButton(ui(CatalogActivity.this, R.string.screens_install_older), (d, w) -> installFile(zip, name, true))
                            .setNegativeButton(ui(CatalogActivity.this, R.string.look_cancel), (d, w) -> { zip.delete(); fileDone(null, null, false); })
                            .setOnCancelListener(d -> { zip.delete(); fileDone(null, null, false); }).show();
                    return;
                }
                if (ferr != null) fileDone(ui(CatalogActivity.this, R.string.game_not_installed_2), ferr, false);
                else fileDone(fdone.result.changed() ? ui(CatalogActivity.this, R.string.screens_companion_installed) : ui(CatalogActivity.this, R.string.screens_already_installed), fdone.message(), true);
            });
        }, "peanuts-companion-file").start();
    }

    /** The answer in a dialog (title null: none, the user said No); a game's section gets its page back after it */
    private void fileDone(String title, String message, boolean ok) {
        status.setText("");
        if (title == null) { if (forTitle != null) finish(); else load(); return; }
        if (ok) dev.peanuts.ui.Feel.accepted(this); else dev.peanuts.ui.Feel.refused(this);
        new dev.peanuts.ui.Sheet(this).setTitle(title).setMessage(message).setPositiveButton(ui(CatalogActivity.this, R.string.label_ok), null)
                .setOnDismissListener(d -> { if (forTitle != null) finish(); else load(); }).show();
    }

    private void load() {
        status.setText(ui(CatalogActivity.this, R.string.screens_loading_the_catalog));
        list.removeAllViews();
        new Thread(() -> {
            List<Games.Entry> g = Games.load(this);
            List<Catalog.Item> it; String err = null;
            try { it = Catalog.fetch(); } catch (Exception e) { it = new ArrayList<>(); err = e.toString(); }
            final List<Catalog.Item> fit = it; final String ferr = err;
            ui.post(() -> { games = g; items = fit; status.setText(ferr != null ? ui(CatalogActivity.this, R.string.screens_the_catalog_could_not_be_loaded) : PUi.joined(ui(CatalogActivity.this, R.string.screens_dual_screen_companions_in_the_catalog, fit.size()), g.size() + (g.size() == 1 ? " game" : " games") + ui(CatalogActivity.this, R.string.screens_in_your_list))); render(); });
        }, "peanuts-catalog").start();
    }

    private void render() {
        list.removeAllViews();
        // The user's games first, then every other companion
        List<Catalog.Item> rest = new ArrayList<>(items);
        if (!games.isEmpty()) {
            PUi.add(list, PUi.section(this, ui(CatalogActivity.this, R.string.label_your_games)), 0);
            LinearLayout card = PUi.add(list, PUi.listCard(this), 8);
            for (Games.Entry g : games) {
                Catalog.Item hit = null;
                for (Catalog.Item i : items) if (i.titleId.equalsIgnoreCase(g.titleId)) { hit = i; rest.remove(i); }
                card.addView(row(g, hit));
            }
        }
        if (!rest.isEmpty()) {
            PUi.add(list, PUi.section(this, ui(CatalogActivity.this, R.string.screens_for_games_you_have_not_added)), games.isEmpty() ? 0 : PUi.SECTION_GAP);
            LinearLayout card = PUi.add(list, PUi.listCard(this), 8);
            for (Catalog.Item i : rest) card.addView(row(null, i));
        }
        if (games.isEmpty() && items.isEmpty()) PUi.add(list, PUi.body(this, ui(CatalogActivity.this, R.string.screens_nothing_to_show)), 0);
    }

    private LinearLayout row(Games.Entry g, Catalog.Item item) {
        String name = g != null ? g.name : item.gameName;
        File root = g != null ? g.companionRoot() : null;
        String installed = root != null && item != null ? Installer.installedVersion(root, item.packageName) : null;
        String first = g != null && root == null ? ui(CatalogActivity.this, R.string.screens_build_the_game_first) : null;
        CharSequence line = item == null ? PUi.joined(ui(CatalogActivity.this, R.string.screens_no_dual_screen_companion_for_this_2), first)
                    : installed == null ? PUi.joined(item.version, String.format(Locale.US, "%.0f KB", item.size / 1024.0), first)
                    : installed.equals(item.version) ? PUi.joined(ui(CatalogActivity.this, R.string.screens_installed, installed), ui(CatalogActivity.this, R.string.screens_up_to_date), first) : PUi.joined(ui(CatalogActivity.this, R.string.screens_installed, installed), ui(CatalogActivity.this, R.string.home_update, item.version), first);
        boolean hasVersions = item != null && root != null;
        PUi.Setting s = new PUi.Setting(this, "", name, !hasVersions ? null : v -> dev.peanuts.ui.CompanionVersions.open(this, item.titleId, this::render)).value(line);
        dev.peanuts.ui.Icons.tile((TextView) s.view.getChildAt(0), "companion");
        if (hasVersions) s.chevron(this);
        if (item != null && root != null) {
            boolean remove = installed != null && installed.equals(item.version);
            Button b = PUi.button(this, installed == null ? ui(CatalogActivity.this, R.string.build_install) : remove ? ui(CatalogActivity.this, R.string.cheats_remove) : ui(CatalogActivity.this, R.string.label_update_2), remove ? PUi.Kind.DANGER : PUi.Kind.TONAL, null);
            File froot = root;
            b.setOnClickListener(v -> {
                if (remove) {
                    PUi.confirmDanger(this, ui(CatalogActivity.this, R.string.screens_remove_the_companion), ui(CatalogActivity.this, R.string.screens_s_dual_screen_companion_is_deleted, name), ui(CatalogActivity.this, R.string.cheats_remove), () -> {
                        new Thread(() -> {   // off the UI thread: the delete walks shared storage and waits for the package's lock
                            String err = null;
                            try { Installer.remove(froot, item.packageName, this); }   // ctx = this: refuses while the game is running (found in review)
                            catch (java.io.IOException | RuntimeException e) { err = e.getMessage() == null ? e.toString() : e.getMessage(); }
                            final String ferr = err;
                            ui.post(() -> {
                                if (isFinishing() || isDestroyed()) return;
                                dev.peanuts.ui.Toasts.makeText(this, ferr == null ? ui(CatalogActivity.this, R.string.screens_removed) : ui(CatalogActivity.this, R.string.screens_remove_failed, ferr), ferr == null ? Toast.LENGTH_SHORT : Toast.LENGTH_LONG).show();
                                render();
                            });
                        }, "peanuts-companion-remove").start();
                    });
                    return;
                }
                b.setEnabled(false);
                install(item, froot);
            });
            s.view.addView(b);
        }
        return s.view;
    }

    private void install(Catalog.Item item, File root) {
        status.setText(ui(CatalogActivity.this, R.string.screens_installing_2, item.packageName, item.version));
        new Thread(() -> {
            String err = null;
            try {
                if (!root.isDirectory() && !root.mkdirs()) throw new java.io.IOException("cannot create " + root);
                Installer.install(item, root, getCacheDir(), (what, done, total) -> ui.post(() -> status.setText(what + " " + (total > 0 ? (done * 100 / total) + " %" : ui(CatalogActivity.this, R.string.screens_files, done)))), null, this);   // ctx = this: refuses while the game is running
            } catch (Exception e) { err = e.getMessage() == null ? e.toString() : e.getMessage(); }
            final String ferr = err;
            ui.post(() -> {
                if (isFinishing() || isDestroyed()) return;   // the screen closed during the download: no dialog on a gone window
                if (ferr == null) { status.setText(ui(CatalogActivity.this, R.string.screens_installed_into, item.packageName, item.version, root)); dev.peanuts.ui.Toasts.makeText(this, ui(CatalogActivity.this, R.string.screens_start_the_game_to_use_it), Toast.LENGTH_LONG).show(); }
                else new dev.peanuts.ui.Sheet(this).setTitle(ui(CatalogActivity.this, R.string.screens_install_failed)).setMessage(ferr).setPositiveButton(ui(CatalogActivity.this, R.string.label_ok), null).show();
                render();
            });
        }, "peanuts-install").start();
    }
}
