package dev.peanuts.app;

import android.content.Intent;
import android.os.Handler;
import android.os.Looper;

import java.util.concurrent.CountDownLatch;

import dev.peanuts.mii.MiiEditor;

/** One game process, one Mii editor. Only the helper thread in nxlaunch waits for the activity result. */
final class MiiApplet {
    private MiiApplet() {}

    static final int REQUEST = 0x4d49;
    private static final Handler UI = new Handler(Looper.getMainLooper());
    private static GameActivity screen;   // UI thread only, as is pending
    private static Request pending;

    private static final class Request {
        final CountDownLatch done = new CountDownLatch(1);
        byte[] result;
    }

    /** From nxlaunch.c. A null input creates a Mii. A null result cancels either operation. */
    static byte[] ask(byte[] initial) {
        Request r = new Request();
        if (!UI.post(() -> open(r, initial))) return null;
        // The native caller must not resume behind a still-open editor.
        boolean interrupted = false;
        for (;;) {
            try { r.done.await(); break; }
            catch (InterruptedException e) { interrupted = true; }
        }
        if (interrupted) Thread.currentThread().interrupt();
        return r.result;
    }

    private static void open(Request r, byte[] initial) {
        GameActivity a = screen;
        if (pending != null || a == null || a.isFinishing() || a.isDestroyed()) { r.done.countDown(); return; }
        pending = r;
        try {
            a.startActivityForResult(MiiEditor.forGame(a, initial), REQUEST);
        } catch (RuntimeException e) {
            Native.note("[RED] Mii editor: cannot open the editor, cancelling: " + e);
            finish(null);
        }
    }

    static void screen(GameActivity a) { screen = a; }
    static boolean editing() { return pending != null; }

    static void gone(GameActivity a) {
        if (screen != a) return;
        screen = null;
        // A recreated GameActivity inherits the result. Do not open another editor or release the caller in between.
        if (a.isFinishing()) finish(null);
    }

    static void result(int code, Intent data) { finish(MiiEditor.gameResult(code, data)); }

    private static void finish(byte[] info) {
        Request r = pending;
        if (r == null) return;
        pending = null;
        r.result = info;
        r.done.countDown();
    }
}
