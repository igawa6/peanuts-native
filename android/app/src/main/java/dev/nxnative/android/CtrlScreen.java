package dev.nxnative.android;

import android.os.Handler;
import android.os.Looper;
import android.view.View;
import android.widget.FrameLayout;

import java.nio.charset.StandardCharsets;

/**
 * The controller applet's join screen (nn::hid::ShowControllerSupport; the host's nxhost_ctrl_callback, through nxlaunch.c), drawn as the Players window
 * (dev.peanuts.controllers.JoinScreen): one card per player the game asks for, filled as controllers press L and R together; A on a joined controller ends it
 * once enough have joined, B cancels, as on the console. The host takes the pad keys while it shows (input_android.c), so this is an overlay that never takes the
 * keys' focus: the cards follow the host's state (Native.ctrlState), read every 100 ms. Its own buttons are for touch: Cancel, Continue, and, with no gamepad
 * connected, Play with touch (the on-screen controls as player 1). Back cancels it, and so does the game's screen closing for good. The game waits until it ends.
 */
final class CtrlScreen {
    private CtrlScreen() {}

    private static final Handler UI = new Handler(Looper.getMainLooper());
    private static GameActivity screen;   // UI thread
    private static View view;             // the overlay shown, or null
    private static volatile boolean open;

    /** From nxlaunch.c (a thread of its own), when the host's join screen opens (true) and ends (false); returns at once */
    @SuppressWarnings("unused")
    static void changed(boolean on) { open = on; UI.post(CtrlScreen::sync); }

    static void screen(GameActivity a) { screen = a; open = state().startsWith("open"); sync(); }

    static void gone(GameActivity a) {
        if (screen != a) return;
        hide(); screen = null;
        if (open && a.isFinishing()) { Native.note("[RED] controller applet: the game's screen closed while it was up: the game gets a cancel"); Native.ctrlButton(0); }
    }

    /** Back: cancels the screen while it shows; false when it does not */
    static boolean back() { if (!open) return false; Native.ctrlButton(0); return true; }

    private static String state() { byte[] b = Native.ctrlState(); return b == null ? "closed" : new String(b, StandardCharsets.UTF_8); }

    private static void sync() {   // UI thread
        if (!open || screen == null || screen.isFinishing() || screen.isDestroyed()) { hide(); return; }
        if (view == null) show(screen);
    }

    private static void hide() {
        if (view == null) return;
        UI.removeCallbacks(TICK);
        if (view.getParent() instanceof FrameLayout) ((FrameLayout) view.getParent()).removeView(view);
        view = null;
        join = null;
    }

    private static dev.peanuts.controllers.JoinScreen join;

    private static void show(GameActivity a) {
        join = new dev.peanuts.controllers.JoinScreen(a, a.game().name, new dev.peanuts.controllers.JoinScreen.Actions() {
            @Override public void cancel() { Native.ctrlButton(0); }
            @Override public void ok() { Native.ctrlButton(1); }
            @Override public void touch() { Native.ctrlButton(2); }
        });
        FrameLayout root = a.rootView();
        int at = root.indexOfChild(a.panelView());   // under the in-game panel, so Stop stays reachable
        root.addView(join, at < 0 ? root.getChildCount() : at, new FrameLayout.LayoutParams(FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));
        view = join;
        TICK.run();
    }

    private static final Runnable TICK = new Runnable() {
        @Override public void run() {
            if (view == null) return;
            String raw = state();
            dev.peanuts.controllers.JoinState s = dev.peanuts.controllers.JoinState.parse(raw);
            if (s != null && join != null) join.update(s, raw, screen != null && !screen.gamepadConnected());   // closed: the host's close follows
            UI.postDelayed(this, 100);
        }
    };
}
