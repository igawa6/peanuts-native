package dev.peanuts.app;

import android.content.Context;
import android.os.Handler;
import android.os.Looper;
import android.widget.Toast;

import java.util.concurrent.atomic.AtomicBoolean;

/**
 * Horizon's exit request before the game's process ends (issue #3023; nxnative's fix for the Mac, d36f4a1, issue #4008). A game inside its exit
 * request handling section (nn::oe::EnterExitRequestHandlingSection, Horizon's LockExit) is not ended at once on a console when the player closes it: it gets
 * AppletMessage 4 (Exit) and up to 15 s to leave the section. Kingdom Hearts II Final Mix keeps its save in memory between periodic writes and writes it then,
 * so ending the process at once lost every save made since the last periodic write.
 *
 * Every way the game's process ends on purpose (Stop in the in-game menu, the control door's stop, Back without a panel, a Mods restart, the game's task removed from
 * Recents) goes through {@link #then}: the host (input_android.c nxhost_request_exit) answers at once for a game outside the section, which is every game but the
 * few that use it, and otherwise waits on this class's own thread until the game has left it (or 15 s), with the game running again if it was suspended.
 * Only then does the caller's end run, on the main thread. The program switch (oe::ExecuteProgram) is no stop: the host ends that process itself ({@link #skip}).
 */
public final class ExitRequest {
    /** Horizon's wait before it ends a game that does not leave the section */
    static final int TIMEOUT_MS = 15000;
    private static final AtomicBoolean asked = new AtomicBoolean();
    private static volatile boolean busy;

    private ExitRequest() {}

    /** Whether a stop is waiting for the game: the game's foreground service (dev.peanuts.GameHold) stays up meanwhile, so Android keeps the process */
    public static boolean busy() { return busy; }

    /** Whether a stop already went through here (or was skipped): a screen destroyed afterwards starts no second one */
    static boolean asked() { return asked.get(); }

    /** The process ends some other way (the program switch, where the host exits by itself): nothing to ask */
    static void skip() { asked.set(true); }

    /**
     * Asks the game to finish (message 4 when it holds the exit lock) and runs end on the main thread once it has, at once when it holds no lock, or after
     * 15 s. A second call while the first one waits does nothing: the first one's end runs. A host without the entry point (an older library) ends at once
     */
    public static void then(Context c, Runnable end) {
        if (!asked.compareAndSet(false, true)) return;
        busy = true;
        Context app = c.getApplicationContext();
        Handler ui = new Handler(Looper.getMainLooper());
        Runnable notice = () -> dev.peanuts.ui.Toasts.makeText(app, "Saving before the game stops\u2026", Toast.LENGTH_SHORT).show();
        ui.postDelayed(notice, 400);   // only a game that takes a while shows it
        Thread t = new Thread(() -> {
            int r;
            try { r = Native.requestExit(TIMEOUT_MS); } catch (Throwable e) { r = -1; }   // UnsatisfiedLinkError: a launcher library without requestExit
            if (r > 0) Native.note(r == 1 ? "stop: the game wrote what it holds (exit request handling section left)" : "stop: the game did not leave the exit request handling section within 15 s");
            ui.removeCallbacks(notice);
            ui.post(end);
        }, "exit-request");
        t.setDaemon(true);
        t.start();
    }

    /** The usual end of a stop: the process goes */
    static void kill() { android.os.Process.killProcess(android.os.Process.myPid()); }
}
