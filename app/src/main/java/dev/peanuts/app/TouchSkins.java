package dev.peanuts.app;

import static dev.peanuts.ui.AppText.ui;

import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.database.Cursor;
import android.graphics.Bitmap;
import android.graphics.drawable.BitmapDrawable;
import android.net.Uri;
import android.os.Bundle;
import android.provider.OpenableColumns;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;
import android.widget.LinearLayout;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.util.Map;

import dev.peanuts.touch.ControllerSettings;
import dev.peanuts.touch.SkinZip;
import dev.peanuts.ui.PUi;

/**
 * Settings › Controls › On-screen controller › Skin: the skins on this device (SkinZip, Skins), for all games (pref "skin") or, opened from a game's page,
 * for that game (pref "skin@&lt;title ID&gt;", one of ControllerSettings.PER_GAME). A preview at the top shows the skin in use. Default draws the controls
 * without a skin; on a game's page As for all games removes its own. A skin's row shows its preview picture, name, author, image count and version; a tap
 * gives Use and Delete. Import a skin (.zip) reads one from the device's storage, checks it before anything is kept, asks before it replaces a skin of the
 * same name, and uses it at once. No skin is fetched from anywhere.
 */
public final class TouchSkins extends Activity {
    private static final int IMPORT = 1;

    private TouchControls preview;
    private LinearLayout rows;
    private String titleId;

    static void open(Activity a, String titleId, String name) {
        a.startActivity(new Intent(a, TouchSkins.class).putExtra("title_id", titleId).putExtra("name", name));
    }

    private SharedPreferences prefs() { return Prefs.open(this, "touch_controls"); }
    private String key() { return ControllerSettings.gameKey("skin", titleId); }

    /** The On-screen controller page's Skin row: the skin in use, or on a game's page "As for all games" with the one for all games */
    static String label(Activity a, String titleId) {
        SharedPreferences p = Prefs.open(a, "touch_controls");
        String all = name(a, p.getString("skin", ""));
        if (titleId == null) return all;
        String own = p.getString(ControllerSettings.gameKey("skin", titleId), null);
        return own == null ? ui(a, R.string.controls_as_for_all_games_2, all) : name(a, own);
    }

    private static String name(Activity a, String folder) {
        SkinZip.Skin s = folder == null || folder.isEmpty() ? null : SkinZip.load(Skins.root(a), folder);
        return s == null ? ui(a, R.string.setting_frame_rate_default) : s.name;
    }

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        FrameLayout frame = new FrameLayout(this);
        frame.setBackgroundColor(PUi.col(this, R.color.pn_bg));
        frame.addView(new PeanutBackgroundView(this), new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        setContentView(frame);
        LinearLayout content = PUi.page(this, frame, 900);
        titleId = getIntent().getStringExtra("title_id");
        String game = getIntent().getStringExtra("name");
        content.addView(PUi.header(this, PUi.back(this, v -> finish()), ui(TouchSkins.this, R.string.controls_skin),
                titleId == null ? ui(TouchSkins.this, R.string.controls_for_all_games) : game != null ? ui(TouchSkins.this, R.string.controls_its_own, game) : ui(TouchSkins.this, R.string.controls_this_games_own), null));
        preview = TouchControls.withoutHost(this);
        if (titleId != null) preview.setGame(titleId);
        PUi.add(content, TouchPage.previewBox(this, preview), 8);
        PUi.add(content, PUi.small(this, ui(TouchSkins.this, R.string.controls_a_skin_changes_how_the_controls)), 6);
        rows = new LinearLayout(this);
        rows.setOrientation(LinearLayout.VERTICAL);
        content.addView(rows);
        fill();
        PadFocus.watch(getWindow());
    }

    /** The rows, built again after each change */
    private void fill() {
        rows.removeAllViews();
        SharedPreferences p = prefs();
        String now = p.getString(key(), null);   // a game's page: null is as for all games
        LinearLayout list = TouchPage.card(this, rows, ui(TouchSkins.this, R.string.controls_skins));
        if (titleId != null)
            list.addView(TouchPage.row(this, "undo", ui(TouchSkins.this, R.string.controls_as_for_all_games), null, v -> use(null)).value(PUi.joined(now == null ? ui(TouchSkins.this, R.string.controls_in_use) : null, name(this, p.getString("skin", "")))).view);
        boolean plain = now != null ? now.isEmpty() : titleId == null;
        list.addView(TouchPage.row(this, "touch_controls", ui(TouchSkins.this, R.string.setting_frame_rate_default), null, v -> use("")).value(PUi.joined(plain ? ui(TouchSkins.this, R.string.controls_in_use) : null, ui(TouchSkins.this, R.string.controls_without_a_skin))).view);
        for (SkinZip.Skin s : SkinZip.list(Skins.root(this))) {
            String[] about = s.parts();
            PUi.Setting row = TouchPage.row(this, "picture", s.name, null, v -> sheet(s)).value(PUi.joined(s.folder.equals(now) ? ui(TouchSkins.this, R.string.controls_in_use) : null, about[0], about[1], about[2])).chevron(this);
            thumb(row, s);
            list.addView(row.view);
        }
        LinearLayout add = TouchPage.card(this, rows, ui(TouchSkins.this, R.string.game_add));
        add.addView(TouchPage.row(this, "download", ui(TouchSkins.this, R.string.controls_import_a_skin_zip), ui(TouchSkins.this, R.string.controls_a_zip_with_skin_json_and), v -> startActivityForResult(
                new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"), IMPORT)).view);
        preview.reload();
    }

    /** A skin's row shows its preview picture (else its first one) in a wider tile */
    private void thumb(PUi.Setting row, SkinZip.Skin s) {
        String f = s.images.containsKey(SkinZip.PREVIEW) ? s.images.get(SkinZip.PREVIEW) : s.images.values().iterator().next();
        Bitmap b = Skins.decode(new File(new File(Skins.root(this), s.folder), f), 256);
        if (b == null) return;
        View tile = row.view.getChildAt(0);
        int w = PUi.dp(this, 72), h = PUi.dp(this, 40), pad = PUi.dp(this, 3);
        float k = Math.min((w - 2f * pad) / b.getWidth(), (h - 2f * pad) / b.getHeight());
        BitmapDrawable d = new BitmapDrawable(getResources(), Bitmap.createScaledBitmap(b, Math.max(1, Math.round(b.getWidth() * k)), Math.max(1, Math.round(b.getHeight() * k)), true));
        d.setGravity(Gravity.CENTER);
        tile.getLayoutParams().width = w;
        tile.setForeground(d);
    }

    private void sheet(SkinZip.Skin s) {
        new dev.peanuts.ui.Sheet(this).setTitle(s.name).setMessage(PUi.joined(s.parts()))
                .setPositiveButton(ui(TouchSkins.this, R.string.controls_use), (d, b) -> use(s.folder))
                .setNeutralButton(ui(TouchSkins.this, R.string.home_delete), (d, b) -> Ui.confirmDanger(this, ui(TouchSkins.this, R.string.files_delete, s.name),
                        ui(TouchSkins.this, R.string.controls_the_skin_goes_from_this_device), ui(TouchSkins.this, R.string.home_delete), () -> delete(s)))
                .setNegativeButton(ui(TouchSkins.this, R.string.look_cancel), null).show();
    }

    /** A skin's folder in use here ("" the default look; null on a game's page: as for all games) */
    private void use(String folder) {
        SharedPreferences.Editor e = prefs().edit();
        (folder == null ? e.remove(key()) : e.putString(key(), folder)).commit();   // commit: a game's process reads it
        fill();
    }

    /** A skin removed, and every pref that used it (the one for all games: the default look; a game's: as for all games) */
    private void delete(SkinZip.Skin s) {
        SharedPreferences.Editor e = prefs().edit();
        for (Map.Entry<String, ?> k : prefs().getAll().entrySet())
            if ((k.getKey().equals("skin") || k.getKey().startsWith("skin@")) && s.folder.equals(k.getValue())) e.remove(k.getKey());
        e.commit();
        SkinZip.delete(Skins.root(this), s.folder);
        fill();
    }

    // ---- Import ----
    @Override protected void onActivityResult(int req, int res, Intent data) {
        super.onActivityResult(req, res, data);
        Uri uri = data == null ? null : data.getData();
        if (req != IMPORT || res != RESULT_OK || uri == null) return;
        String file = fileName(uri);
        File root = Skins.root(this);
        new Thread(() -> {   // up to 16 MB read and written: not on the page's thread
            SkinZip.Skin s = null;
            String why = null;
            try (InputStream in = getContentResolver().openInputStream(uri)) {
                if (in == null) throw new IOException("no stream");
                s = SkinZip.unpack(in, root, file);
                Skins.check(new File(root, SkinZip.INSTALLING), s);
            } catch (IllegalArgumentException e) {
                why = e.getMessage();
            } catch (IOException | SecurityException e) {
                android.util.Log.w("nxnative", "on-screen controls: skin import failed: " + e);
                why = ui(TouchSkins.this, R.string.controls_it_could_not_be_read_as);
            }
            if (why != null) SkinZip.discard(root);
            SkinZip.Skin got = s;
            String w = why;
            runOnUiThread(() -> {
                if (isDestroyed()) { SkinZip.discard(root); return; }
                if (w != null) failed(w); else place(got);
            });
        }, "skin-import").start();
    }

    /** The picked file's name without .zip: the skin's name when its skin.json has none */
    private String fileName(Uri uri) {
        String n = null;
        try (Cursor c = getContentResolver().query(uri, new String[] {OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (c != null && c.moveToFirst()) n = c.getString(0);
        } catch (RuntimeException e) {
            android.util.Log.w("nxnative", "on-screen controls: no name for the skin file: " + e);
        }
        return n == null ? null : n.replaceFirst("(?i)\\.zip$", "");
    }

    /** A checked skin into its folder; one of the same name is replaced only after a question */
    private void place(SkinZip.Skin s) {
        File root = Skins.root(this);
        SkinZip.Skin old = SkinZip.installed(root, s.folder) ? SkinZip.load(root, s.folder) : null;
        if (old == null) { keep(s); return; }
        new dev.peanuts.ui.Sheet(this).setTitle(ui(TouchSkins.this, R.string.home_replace, old.name))
                .setMessage(ui(TouchSkins.this, R.string.controls_the_skin_on_this_device_becomes, old.name, (old.version != null ? " " + old.version : ""), s.name, (s.version != null ? " " + s.version : "")))
                .setPositiveButton(ui(TouchSkins.this, R.string.home_replace_2), (d, b) -> keep(s))
                .setNegativeButton(ui(TouchSkins.this, R.string.look_cancel), null)
                .setOnDismissListener(d -> SkinZip.discard(root))   // kept: nothing is left to throw away
                .show();
    }

    private void keep(SkinZip.Skin s) {
        File root = Skins.root(this);
        try { SkinZip.commit(root, s); }
        catch (IOException e) {
            android.util.Log.w("nxnative", "on-screen controls: skin not kept: " + e);
            SkinZip.discard(root);
            failed(ui(TouchSkins.this, R.string.controls_it_could_not_be_kept_on, e.getMessage()));
            return;
        }
        use(s.folder);
        dev.peanuts.ui.Toasts.makeText(this, ui(TouchSkins.this, R.string.controls_imported_and_in_use, s.name), android.widget.Toast.LENGTH_SHORT).show();
    }

    private void failed(String why) {
        new dev.peanuts.ui.Sheet(this).setTitle(ui(TouchSkins.this, R.string.controls_the_skin_was_not_imported)).setMessage(ui(TouchSkins.this, R.string.controls_nothing_was_changed, why)).setPositiveButton(ui(TouchSkins.this, R.string.label_ok), null).show();
    }
}
