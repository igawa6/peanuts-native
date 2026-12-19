package dev.peanuts.ui;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.ImageDecoder;
import android.graphics.drawable.AnimatedImageDrawable;
import android.graphics.drawable.Drawable;
import android.net.Uri;
import android.widget.Toast;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;

import dev.peanuts.companion.OledAnimation;
import dev.peanuts.PeanutsPrefs;

/**
 * Settings › Screens › Animation: OLED protection's animation on the companion's black screen, one for every game. The ring (the default), or your own
 * animated GIF or WebP, picked with Android's file picker and copied into the app's files (OledAnimation.FILE): Peanuts reads it once, and checks it there,
 * off the UI thread: at most 10 MB, animated, one Android plays. A file that is mostly bright is taken with a warning (it lights the screen OLED protection
 * keeps dark). The companion plays it from the next game start (CompanionPage.loadAnimation). The picker's answer comes back through
 * MainActivity.onActivityResult → LibrarySettings.result → {@link #result}.
 */
public final class OledAnimationUi {
    private OledAnimationUi() {}

    public static final int REQ_FILE = 96;   // free in MainActivity.onActivityResult (test_request_codes)
    private static boolean waiting;
    private static PUi.Setting shown;   // the Animation row, to show the new choice

    /** The row's value: "Ring", or the file's name */
    public static String label(Context c) {
        String name = PeanutsPrefs.companionOledAnimation(c);
        return name != null && file(c).isFile() ? name : "Ring";
    }

    static File file(Context c) { return new File(c.getFilesDir(), OledAnimation.FILE); }

    /** The row's tap: Ring, the file in use (when there is one), or another file */
    public static void choose(Activity a, PUi.Setting row) {
        shown = row;
        String name = PeanutsPrefs.companionOledAnimation(a);
        boolean has = name != null && file(a).isFile();
        String[] words = has ? new String[] {"Ring", name, "Choose another file…"} : new String[] {"Ring", "Choose a file…"};
        new Sheet(a).setTitle("Animation")
                .setSingleChoiceItems(words, has ? 1 : 0, (d, w) -> {
                    d.dismiss();
                    if (w == 0) { PeanutsPrefs.companionOledAnimation(a, null); row.value("Ring"); }
                    else if (w == words.length - 1) pick(a);
                })
                .setNegativeButton("Cancel", null)
                .show();
    }

    private static void pick(Activity a) {
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("image/*")
                .putExtra(Intent.EXTRA_MIME_TYPES, new String[] {"image/gif", "image/webp"});
        try { waiting = true; a.startActivityForResult(i, REQ_FILE); }
        catch (android.content.ActivityNotFoundException e) { waiting = false; Toasts.makeText(a, "This device has no file picker.", Toast.LENGTH_LONG).show(); }
    }

    /** LibrarySettings.result: the file picked for Animation; true when it was this row's */
    public static boolean result(Activity a, int request, int result, Intent data) {
        if (request != REQ_FILE || !waiting) return false;
        waiting = false;
        if (result != Activity.RESULT_OK || data == null || data.getData() == null) return true;
        Uri u = data.getData();
        Context app = a.getApplicationContext();
        new Thread(() -> {
            String[] out = take(app, u);   // {name or null, message}
            a.runOnUiThread(() -> {
                if (a.isFinishing() || a.isDestroyed()) return;
                if (out[0] != null && shown != null) shown.value(out[0]);
                new Sheet(a).setTitle(out[0] != null ? "Animation" : "Not this file").setMessage(out[1]).setPositiveButton("OK", null).show();
            });
        }, "oled-animation").start();
        return true;
    }

    /** Reads, checks and copies the file: {its name, what to say} when it is taken, {null, why} when not */
    private static String[] take(Context c, Uri u) {
        String name = name(c, u);
        byte[] b;
        try (InputStream in = c.getContentResolver().openInputStream(u)) {
            if (in == null) return new String[] {null, "Android could not open " + name + "."};
            b = readAtMost(in, OledAnimation.MAX_BYTES + 1);
        } catch (IOException | SecurityException e) {
            return new String[] {null, "Android could not read " + name + "."};
        }
        if (b.length > OledAnimation.MAX_BYTES) return new String[] {null, name + " is over 10 MB. Pick a smaller animated GIF or WebP."};
        OledAnimation.Info info = OledAnimation.read(b);
        if (info == null) return new String[] {null, name + " is not a GIF or WebP. Pick an animated GIF or WebP."};
        if (!info.animated()) return new String[] {null, name + " is a still picture. A still picture on the black screen marks the panel as the page would: pick an animated GIF or WebP."};
        float lit;
        try {
            Drawable d = ImageDecoder.decodeDrawable(ImageDecoder.createSource(java.nio.ByteBuffer.wrap(b)));
            if (!(d instanceof AnimatedImageDrawable)) return new String[] {null, "Android does not play " + name + " as an animation."};
            Bitmap first = ImageDecoder.decodeBitmap(ImageDecoder.createSource(java.nio.ByteBuffer.wrap(b)), (dec, inf, src) -> {
                int w = inf.getSize().getWidth(), h = inf.getSize().getHeight(), big = Math.max(w, h);
                if (big > 128) dec.setTargetSize(Math.max(1, w * 128 / big), Math.max(1, h * 128 / big));
                dec.setAllocator(ImageDecoder.ALLOCATOR_SOFTWARE);
            });
            int[] px = new int[first.getWidth() * first.getHeight()];
            first.getPixels(px, 0, first.getWidth(), 0, 0, first.getWidth(), first.getHeight());
            lit = OledAnimation.litShare(px);
        } catch (IOException | RuntimeException e) {
            return new String[] {null, "Android could not play " + name + "."};
        }
        File f = file(c), tmp = new File(f.getPath() + ".new");
        f.getParentFile().mkdirs();
        try (FileOutputStream o = new FileOutputStream(tmp)) { o.write(b); }
        catch (IOException e) { tmp.delete(); return new String[] {null, "Peanuts could not keep a copy of " + name + "."}; }
        if (!tmp.renameTo(f)) { f.delete(); if (!tmp.renameTo(f)) { tmp.delete(); return new String[] {null, "Peanuts could not keep a copy of " + name + "."}; } }
        PeanutsPrefs.companionOledAnimation(c, name);
        android.util.Log.i("peanuts", "OLED protection: animation set, " + info.format + ", " + info.frames + " frames, " + info.ms + " ms, " + Math.round(lit * 100) + " % lit");
        String len = OledAnimation.lengthLabel(info.ms);
        String said = "OLED protection plays " + name + (len.isEmpty() ? "" : " (" + len + ")") + " in place of the ring, from the next game start.";
        if (lit > OledAnimation.LIT_WARN) said += "\n\nMost of its first frame is not black (" + Math.round(lit * 100) + " %). It keeps those pixels lit, which OLED protection is there to turn off. An animation on a black background protects the screen best.";
        return new String[] {name, said};
    }

    private static byte[] readAtMost(InputStream in, int most) throws IOException {
        java.io.ByteArrayOutputStream o = new java.io.ByteArrayOutputStream();
        byte[] buf = new byte[64 * 1024];
        int n;
        while (o.size() < most && (n = in.read(buf, 0, Math.min(buf.length, most - o.size()))) > 0) o.write(buf, 0, n);
        return o.toByteArray();
    }

    private static String name(Context c, Uri u) {
        try (android.database.Cursor q = c.getContentResolver().query(u, new String[] {android.provider.OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (q != null && q.moveToFirst() && q.getString(0) != null) return q.getString(0);
        } catch (RuntimeException ignored) { }
        String last = u.getLastPathSegment();
        return last != null ? last : "the file";
    }
}
