package dev.peanuts.ui;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.RectF;
import android.net.Uri;
import android.util.Log;
import android.widget.LinearLayout;
import android.widget.Toast;

import dev.peanuts.PeanutsPrefs;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.Locale;

/**
 * Game options › Pictures: a game's cover and its banner, chosen from the device. The game itself only brings a square cover (control data, one per
 * language; Peanuts keeps the English one as files/icons/&lt;title ID&gt;.png). A cover the player chooses takes that file's place, so Home, the game page,
 * the bottom screen's card, the start ring, the in-game menu and the home-screen shortcut all show it with no change of their own; the game's cover is
 * kept beside it and comes back with "From the game". A banner is a wide picture Game art shows behind both screens instead of the blurred cover.
 * Everything stays in the app's storage, per game (files/peanuts-pictures/&lt;title ID&gt;/).
 */
public final class GamePictures {
    private GamePictures() {}

    /** MainActivity's pickers (LibrarySettings.result) */
    static final int REQ_COVER = 88, REQ_BANNER = 89;
    private static final int COVER_PX = 512, BANNER_PX = 1920, MAX_BYTES = 40 << 20;
    private static final String TAG = "PeanutsPictures";

    private static File dir(Context c, String id) { return new File(new File(c.getFilesDir(), "peanuts-pictures"), id.toUpperCase(Locale.ROOT)); }

    static File banner(Context c, String id) { return new File(dir(c, id), "banner.jpg"); }

    /** The game's own cover while one of the player's stands in for it */
    private static File gameCover(Context c, String id) { return new File(dir(c, id), "game-cover.png"); }

    private static File shown(Context c, String id) { return new File(PeanutsPrefs.iconsDir(c), id.toUpperCase(Locale.ROOT) + ".png"); }

    public static boolean ownCover(Context c, String id) { return gameCover(c, id).isFile(); }

    /** The group at the top of Game options (GamePage): Cover and Banner, each opening its choice */
    static void rows(Activity a, LinearLayout body, String id, Runnable again) {
        PUi.add(body, PUi.section(a, "Pictures"), body.getChildCount() == 0 ? 6 : 18);
        LinearLayout card = PUi.add(body, PUi.listCard(a), 6);
        PUi.Setting cover = new PUi.Setting(a, "", "Cover", Haptics.on(Haptics.Word.TICK, v -> coverChoice(a, id, again)))
                .value(ownCover(a, id) ? "Your picture" : "From the game").chevron(a);
        look(cover.view, "picture");
        card.addView(cover.view);
        PUi.Setting banner = new PUi.Setting(a, "", "Banner", Haptics.on(Haptics.Word.TICK, v -> bannerChoice(a, id, again)))
                .value(banner(a, id).isFile() ? "Your picture, behind both screens in Game art" : "None").chevron(a);
        look(banner.view, "screen_landscape");
        card.addView(banner.view);
        PUi.add(body, PUi.small(a, "Pictures from this device. They stay in the app and only change how the game is shown."), 6);
    }

    /** A row in the game page's measures, with one of the app's icons (as CheatsPage's rows) */
    private static void look(LinearLayout r, String icon) {
        Context c = r.getContext();
        android.view.View tile = r.getChildAt(0);
        android.view.ViewGroup.LayoutParams lp = tile.getLayoutParams();
        lp.width = lp.height = PUi.dp(c, 36);
        tile.setLayoutParams(lp);
        tile.setBackground(PUi.round(PUi.col(c, dev.nxnative.android.R.color.bn_tint), PUi.dp(c, 11), 0, 0));
        r.setPadding(PUi.dp(c, 10), PUi.dp(c, 7), PUi.dp(c, 10), PUi.dp(c, 7));
        r.setMinimumHeight(PUi.dp(c, 52));
        r.setFocusable(true);
        LinearLayout col = (LinearLayout) r.getChildAt(1);
        col.setPadding(PUi.dp(c, 12), 0, PUi.dp(c, 8), 0);
        ((android.widget.TextView) col.getChildAt(0)).setTextSize(15);
        Icons.tile((android.widget.TextView) tile, icon);
    }

    private static void coverChoice(Activity a, String id, Runnable again) {
        boolean own = ownCover(a, id);
        String[] items = own ? new String[] {"Choose a picture…", "From the game"} : new String[] {"Choose a picture…"};
        new AlertDialog.Builder(a).setTitle("Cover").setItems(items, (d, which) -> {
            if (which == 0) pick(a, id, REQ_COVER);
            else work(a, again, () -> fromGame(a, id), null);
        }).show();
    }

    private static void bannerChoice(Activity a, String id, Runnable again) {
        boolean has = banner(a, id).isFile();
        String[] items = has ? new String[] {"Choose a picture…", "Remove"} : new String[] {"Choose a picture…"};
        new AlertDialog.Builder(a).setTitle("Banner").setItems(items, (d, which) -> {
            if (which == 0) pick(a, id, REQ_BANNER);
            else work(a, again, () -> { Files.deleteIfExists(banner(a, id).toPath()); GameArt.pictureChanged(id); }, null);
        }).show();
    }

    private static String pending;
    private static Runnable pendingAgain;

    private static void pick(Activity a, String id, int request) {
        pending = id;
        pendingAgain = GamePage.again();
        PeanutsPrefs.pictureFor(a, id);   // Android may make the app anew while the picker shows
        try { a.startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("image/*"), request); }
        catch (android.content.ActivityNotFoundException e) { Toast.makeText(a, "No app on this device can pick a picture.", Toast.LENGTH_LONG).show(); }
    }

    /** MainActivity.onActivityResult through LibrarySettings.result: the picked picture becomes the game's cover or banner */
    static boolean result(Activity a, int request, int result, Intent data) {
        if (request != REQ_COVER && request != REQ_BANNER) return false;
        Uri uri = result == Activity.RESULT_OK && data != null ? data.getData() : null;
        String id = pending != null ? pending : PeanutsPrefs.pictureFor(a);
        Runnable again = pendingAgain;
        pending = null;
        pendingAgain = null;
        if (uri == null || id == null || id.isEmpty()) return true;
        work(a, again, () -> {
            try (InputStream in = a.getContentResolver().openInputStream(uri)) {
                if (in == null) throw new IOException("no stream");
                if (request == REQ_COVER) setCover(a, id, in); else setBanner(a, id, in);
            }
        }, "That file is not a picture this phone can read.");
        return true;
    }

    private interface Job { void run() throws IOException; }

    /** Off the main thread; then the game page again (it reads the pictures anew), or a short note when the file could not be read */
    private static void work(Activity a, Runnable again, Job job, String failed) {
        new Thread(() -> {
            boolean ok = true;
            try { job.run(); } catch (IOException | RuntimeException e) { Log.w(TAG, "pictures: " + e); ok = false; }   // a SecurityException too: a picker grant gone
            boolean done = ok;
            a.runOnUiThread(() -> {
                if (!done && failed != null) Toast.makeText(a, failed, Toast.LENGTH_LONG).show();
                if (again != null && !a.isFinishing()) again.run();
            });
        }, "peanuts-pictures").start();
    }

    /** A picture as the cover: cut square from its middle, COVER_PX wide, in the place the app reads covers from (the game's own kept first) */
    static void setCover(Context c, String id, InputStream in) throws IOException {
        Bitmap b = decode(in, COVER_PX);
        int s = Math.min(b.getWidth(), b.getHeight());
        Bitmap sq = Bitmap.createBitmap(COVER_PX, COVER_PX, Bitmap.Config.ARGB_8888);
        new Canvas(sq).drawBitmap(b, new android.graphics.Rect((b.getWidth() - s) / 2, (b.getHeight() - s) / 2, (b.getWidth() + s) / 2, (b.getHeight() + s) / 2),
                new RectF(0, 0, COVER_PX, COVER_PX), new Paint(Paint.FILTER_BITMAP_FLAG));
        File shown = shown(c, id), kept = gameCover(c, id);
        kept.getParentFile().mkdirs();
        if (!kept.isFile() && shown.isFile()) Files.copy(shown.toPath(), kept.toPath());   // the game's cover, once: "From the game" brings it back
        write(sq, Bitmap.CompressFormat.PNG, shown);
        changed(c, id, sq);
    }

    /** The game's own cover back in its place */
    static void fromGame(Context c, String id) throws IOException {
        File kept = gameCover(c, id), shown = shown(c, id);
        if (!kept.isFile()) return;
        Files.move(kept.toPath(), shown.toPath(), StandardCopyOption.REPLACE_EXISTING);
        changed(c, id, BitmapFactory.decodeFile(shown.getPath()));
    }

    static void setBanner(Context c, String id, InputStream in) throws IOException {
        Bitmap b = Shade.fit(decode(in, BANNER_PX), BANNER_PX);
        File f = banner(c, id);
        f.getParentFile().mkdirs();
        write(b, Bitmap.CompressFormat.JPEG, f);
        GameArt.pictureChanged(id);
    }

    private static void changed(Context c, String id, Bitmap b) {
        Library.coverChanged(id.toUpperCase(Locale.ROOT), b);
        GameArt.pictureChanged(id);
    }

    /** A picture read whole (at most MAX_BYTES), decoded at about max px on its long side; never null */
    private static Bitmap decode(InputStream in, int max) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buf = new byte[65536];
        int n;
        while ((n = in.read(buf)) > 0) {
            out.write(buf, 0, n);
            if (out.size() > MAX_BYTES) throw new IOException("larger than " + (MAX_BYTES >> 20) + " MB");
        }
        byte[] data = out.toByteArray();
        BitmapFactory.Options o = new BitmapFactory.Options();
        o.inJustDecodeBounds = true;
        BitmapFactory.decodeByteArray(data, 0, data.length, o);
        if (o.outWidth <= 0 || o.outHeight <= 0) throw new IOException("not a picture");
        o.inJustDecodeBounds = false;
        o.inSampleSize = 1;
        while (Math.min(o.outWidth, o.outHeight) / (o.inSampleSize * 2) >= max) o.inSampleSize *= 2;
        Bitmap b = BitmapFactory.decodeByteArray(data, 0, data.length, o);
        if (b == null) throw new IOException("not a picture");
        return b;
    }

    /** A whole file or none: written beside, then moved over */
    private static void write(Bitmap b, Bitmap.CompressFormat f, File to) throws IOException {
        File tmp = new File(to.getPath() + ".new");
        to.getParentFile().mkdirs();
        try (OutputStream out = new FileOutputStream(tmp)) { if (!b.compress(f, 90, out)) throw new IOException("compress"); }
        Files.move(tmp.toPath(), to.toPath(), StandardCopyOption.REPLACE_EXISTING);
    }
}
