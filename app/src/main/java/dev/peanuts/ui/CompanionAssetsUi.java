package dev.peanuts.ui;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.provider.DocumentsContract;
import android.widget.TextView;
import android.widget.Toast;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

import dev.peanuts.companion.CompanionAssets;
import dev.peanuts.companion.Installer;

/**
 * UI and picker flow for importing or removing custom companion art ("user:&lt;path&gt;" assets)
 * for a game. Shown as a row in {@link KitRows} whenever a companion is installed, and wired
 * into {@link LibrarySettings#result} on request codes {@link #REQ_ZIP} (98) and {@link #REQ_FOLDER} (99).
 */
final class CompanionAssetsUi {
    static final int REQ_ZIP = 98, REQ_FOLDER = 99;
    private static final String PREFS = "companion_assets", KEY_TITLE = "title_id", KEY_NAME = "game_name";
    private static Runnable onChanged;

    private CompanionAssetsUi() {}

    /** Builds the "Companion art" row for a game; caller controls visibility alongside the companion toggle. */
    static PUi.Setting row(Activity a, String titleId, String name, Runnable refresh) {
        PUi.Setting[] holder = new PUi.Setting[1];
        Runnable update = () -> {
            refreshValue(a, holder[0], titleId);
            if (refresh != null) refresh.run();
        };
        PUi.Setting r = new PUi.Setting(a, "", "Companion art", Haptics.on(Haptics.Word.TICK, v -> openSheet(a, titleId, name, update)))
                .value("None")
                .chevron(a);
        Icons.tile((TextView) r.view.getChildAt(0), "screens_cover");
        holder[0] = r;
        refreshValue(a, r, titleId);
        return r;
    }

    /** Refreshes the row's subtitle off the main thread. */
    static void refreshValue(Activity a, PUi.Setting row, String titleId) {
        if (row == null) return;
        Context c = a.getApplicationContext();
        new Thread(() -> {
            CompanionAssets.Stats s = CompanionAssets.stats(CompanionAssets.dirFor(c.getFilesDir(), titleId));
            String text = CompanionAssets.summary(s);
            a.runOnUiThread(() -> {
                if (!a.isFinishing() && !a.isDestroyed()) row.value(text);
            });
        }, "companion-assets-stat").start();
    }

    private static void openSheet(Activity a, String titleId, String name, Runnable refresh) {
        Context c = a.getApplicationContext();
        new Thread(() -> {
            CompanionAssets.Stats s = CompanionAssets.stats(CompanionAssets.dirFor(c.getFilesDir(), titleId));
            a.runOnUiThread(() -> {
                if (a.isFinishing() || a.isDestroyed()) return;
                showSheet(a, titleId, name, s, refresh);
            });
        }, "companion-assets-sheet").start();
    }

    private static void showSheet(Activity a, String titleId, String name, CompanionAssets.Stats s, Runnable refresh) {
        Sheet.Body box = new Sheet.Body(a);
        AlertDialog[] dialog = new AlertDialog[1];
        box.text("Import custom art files for this game's companion (for example, map or item icons). "
                + "Files are stored privately for the companion and used the next time the game starts.");
        if (s.files > 0) {
            box.note("Installed now: " + CompanionAssets.summary(s) + ". Importing replaces the art currently installed for this game.");
        }

        PUi.Setting zipRow = new PUi.Setting(a, "", "Import from .zip", Haptics.on(Haptics.Word.TICK, v -> {
            if (dialog[0] != null) dialog[0].dismiss();
            if (refuseIfRunning(a)) return;
            pickZip(a, titleId, name, refresh);
        })).value("Pick a .zip archive with art files").chevron(a);
        Icons.tile((TextView) zipRow.view.getChildAt(0), "folder");
        box.row(zipRow.view);

        PUi.Setting folderRow = new PUi.Setting(a, "", "Import from folder", Haptics.on(Haptics.Word.TICK, v -> {
            if (dialog[0] != null) dialog[0].dismiss();
            if (refuseIfRunning(a)) return;
            pickFolder(a, titleId, name, refresh);
        })).value("Pick an unzipped folder on this device").chevron(a);
        Icons.tile((TextView) folderRow.view.getChildAt(0), "folder");
        box.row(folderRow.view);

        if (s.files > 0) {
            PUi.Setting removeRow = new PUi.Setting(a, "", "Remove art", Haptics.on(Haptics.Word.TICK, v -> {
                if (dialog[0] != null) dialog[0].dismiss();
                confirmRemove(a, titleId, name, refresh);
            })).value("Delete imported art for this game");
            Icons.tile((TextView) removeRow.view.getChildAt(0), "close");
            box.row(removeRow.view);
        }

        dialog[0] = new Sheet(a)
                .icon("screens_cover")
                .setTitle("Companion art")
                .setView(box)
                .setNegativeButton("Close", null)
                .create();
        dialog[0].show();
    }

    private static void confirmRemove(Activity a, String titleId, String name, Runnable refresh) {
        if (refuseIfRunning(a)) return;
        new Sheet(a)
                .icon("close")
                .setTitle("Remove companion art?")
                .setMessage("This deletes the custom companion art imported for " + displayGame(name, titleId) + ".")
                .setNegativeButton("Cancel", null)
                .setPositiveButton("Remove", (d, w) -> {
                    if (refuseIfRunning(a)) return;
                    Context c = a.getApplicationContext();
                    new Thread(() -> {
                        try {
                            CompanionAssets.clear(c.getFilesDir(), titleId);
                            a.runOnUiThread(() -> {
                                if (a.isFinishing() || a.isDestroyed()) return;
                                if (refresh != null) refresh.run();
                                Toasts.makeText(a, "Removed companion art.", Toast.LENGTH_SHORT).show();
                            });
                        } catch (IOException e) {
                            showError(a, e.getMessage());
                        }
                    }, "companion-assets-clear").start();
                })
                .show();
    }

    private static void pickZip(Activity a, String titleId, String name, Runnable refresh) {
        saveTarget(a, titleId, name, refresh);
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT)
                .addCategory(Intent.CATEGORY_OPENABLE)
                .setType("*/*")
                .putExtra(Intent.EXTRA_MIME_TYPES, new String[] {"application/zip", "application/x-zip-compressed", "application/x-zip", "application/octet-stream"});
        i.putExtra(DocumentsContract.EXTRA_INITIAL_URI, Uri.parse("content://com.android.externalstorage.documents/document/primary%3A"));
        try {
            a.startActivityForResult(i, REQ_ZIP);
        } catch (ActivityNotFoundException e) {
            Toasts.makeText(a, "This device has no file picker.", Toast.LENGTH_LONG).show();
        }
    }

    private static void pickFolder(Activity a, String titleId, String name, Runnable refresh) {
        saveTarget(a, titleId, name, refresh);
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);
        i.putExtra(DocumentsContract.EXTRA_INITIAL_URI, Uri.parse("content://com.android.externalstorage.documents/document/primary%3A"));
        try {
            a.startActivityForResult(i, REQ_FOLDER);
        } catch (ActivityNotFoundException e) {
            Toasts.makeText(a, "This device has no folder picker.", Toast.LENGTH_LONG).show();
        }
    }

    private static void saveTarget(Activity a, String titleId, String name, Runnable refresh) {
        onChanged = refresh;
        a.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
                .putString(KEY_TITLE, titleId)
                .putString(KEY_NAME, name)
                .apply();
    }

    /** Handles {@link #REQ_ZIP} and {@link #REQ_FOLDER} from {@link LibrarySettings#result}. */
    static boolean result(Activity a, int request, int result, Intent data) {
        if (request != REQ_ZIP && request != REQ_FOLDER) return false;
        Runnable refresh = onChanged;
        onChanged = null;
        if (result != Activity.RESULT_OK || data == null || data.getData() == null) return true;
        if (refuseIfRunning(a)) return true;

        String titleId = a.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(KEY_TITLE, null);
        String name = a.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(KEY_NAME, null);
        if (CompanionAssets.normalizeTitleId(titleId) == null) {
            showError(a, "Could not tell which game to import art for. Try again from the game's Companion section.");
            return true;
        }
        Uri uri = data.getData();
        if (request == REQ_ZIP) {
            importZip(a, titleId, name, uri, refresh);
        } else {
            importFolder(a, titleId, name, uri, refresh);
        }
        return true;
    }

    private static void importZip(Activity a, String titleId, String name, Uri uri, Runnable refresh) {
        Toasts.makeText(a, "Importing companion art…", Toast.LENGTH_SHORT).show();
        Context c = a.getApplicationContext();
        new Thread(() -> {
            File tmp = null;
            try {
                if (Installer.gameRunning(c)) {
                    throw new IOException("Close the game first. Companion art cannot be changed while the game runs.");
                }
                tmp = copyZipToCache(c, uri);
                CompanionAssets.Stats s = CompanionAssets.installZip(c.getFilesDir(), titleId, tmp);
                finishSuccess(a, name, titleId, s, refresh);
            } catch (IOException e) {
                showError(a, e.getMessage());
            } finally {
                if (tmp != null) tmp.delete();
            }
        }, "companion-assets-zip").start();
    }

    private static void importFolder(Activity a, String titleId, String name, Uri tree, Runnable refresh) {
        String path = Upstream.treeToPath(tree);
        if (path == null) {
            showError(a, Upstream.refused(tree));
            return;
        }
        Toasts.makeText(a, "Importing companion art…", Toast.LENGTH_SHORT).show();
        Context c = a.getApplicationContext();
        new Thread(() -> {
            try {
                if (Installer.gameRunning(c)) {
                    throw new IOException("Close the game first. Companion art cannot be changed while the game runs.");
                }
                CompanionAssets.Stats s = CompanionAssets.installFolder(c.getFilesDir(), titleId, new File(path));
                finishSuccess(a, name, titleId, s, refresh);
            } catch (IOException e) {
                showError(a, e.getMessage());
            }
        }, "companion-assets-folder").start();
    }

    private static File copyZipToCache(Context c, Uri uri) throws IOException {
        File dir = new File(c.getCacheDir(), "companion-assets");
        if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException("Could not create cache folder.");
        File to = new File(dir, "picked-" + System.nanoTime() + ".zip");
        try (InputStream in = c.getContentResolver().openInputStream(uri);
             OutputStream out = new FileOutputStream(to)) {
            if (in == null) throw new IOException("The file picker returned no file.");
            byte[] buf = new byte[8192];
            long total = 0;
            int n;
            while ((n = in.read(buf)) > 0) {
                total += n;
                if (total > CompanionAssets.MAX_TOTAL_BYTES) {
                    throw new IOException("The selected zip exceeds the 512 MB limit.");
                }
                out.write(buf, 0, n);
            }
        } catch (IOException | RuntimeException e) {
            to.delete();
            throw e instanceof IOException ? (IOException) e : new IOException("Could not read the selected file.", e);
        }
        return to;
    }

    private static void finishSuccess(Activity a, String name, String titleId, CompanionAssets.Stats s, Runnable refresh) {
        a.runOnUiThread(() -> {
            if (a.isFinishing() || a.isDestroyed()) return;
            if (refresh != null) refresh.run();
            new Sheet(a)
                    .icon("screens_cover")
                    .setTitle("Companion art imported")
                    .setMessage("Imported " + CompanionAssets.summary(s) + " for " + displayGame(name, titleId)
                            + ". It will be used the next time the game starts.")
                    .setPositiveButton("OK", null)
                    .show();
        });
    }

    private static boolean refuseIfRunning(Activity a) {
        if (!Installer.gameRunning(a)) return false;
        showError(a, "Close the game first. Companion art cannot be changed while the game runs.");
        return true;
    }

    private static void showError(Activity a, String msg) {
        String text = msg == null || msg.isEmpty() ? "Could not import companion art." : msg;
        a.runOnUiThread(() -> {
            if (a.isFinishing() || a.isDestroyed()) return;
            new Sheet(a)
                    .icon("info")
                    .setTitle("Companion art")
                    .setMessage(text)
                    .setPositiveButton("OK", null)
                    .show();
        });
    }

    private static String displayGame(String name, String titleId) {
        return name != null && !name.isEmpty() ? name : titleId;
    }
}
