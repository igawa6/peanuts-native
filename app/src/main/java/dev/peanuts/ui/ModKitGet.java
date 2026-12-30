package dev.peanuts.ui;

import dev.peanuts.app.R;
import static dev.peanuts.ui.AppText.ui;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;

import java.io.IOException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.function.Consumer;

import dev.peanuts.build.BuildLogBundle;
import dev.peanuts.build.Kits;
import dev.peanuts.build.KitsAhead;
import dev.peanuts.build.ModKits;
import dev.peanuts.mods.ModPort;

/**
 * The mod kit of a mod that is being added or converted (peanuts-docs/development/BUILD-KITS.md, "Mod kits"): the newest one this app can run, from the releases when the player
 * allowed downloads, else from this device. Called by the worker that installs the mod, which waits here for the player's answer when there is something to ask:
 * whether to download (a kit is 64 KB), or what to do when that failed. Nothing is fetched before the yes.
 */
public final class ModKitGet {
    private ModKitGet() {}

    /** No kit, and why, in player words: nothing was installed or changed */
    public static final class NoKit extends IOException { NoKit(String why) { super(why); } }

    private enum Answer { ALLOW, HERE, FILE, AGAIN, CANCEL }

    private static boolean offered;   // in this run of the app, the player kept to the kit that is here: not asked again at the next mod
    private static Activity asking;   // the page whose question, or whose picker for a kit file, waits for the player (the main thread only)

    /** Whether an install waits for the player on this page (Add mod's: that install ends with the page, Gone, and must not be saved as one that goes on). Main thread */
    public static boolean asks(Activity a) { return a == asking; }

    /** Off the UI thread. say: what goes on, for the row or the dialog that shows the install */
    public static ModPort port(Activity a, ModKits.Mod mod, Consumer<String> say) throws NoKit {
        Context app = a.getApplicationContext();
        Kits.Log log = s -> android.util.Log.i("peanuts", s);
        boolean picked = false;   // the player gave a kit file: that is the kit then
        while (true) {
            String failed = null;
            boolean may = ModKits.fetches() && Kits.allowed(app);
            if (may) {
                say.accept(ui(a, R.string.build_getting_the_mod_kit));
                ModKits.refresh(app, log);
                ModKits.Kit k = ModKits.newest(app, mod.titleId, mod.port, false);
                if (k != null && !ModKits.here(app, k)) {
                    try { ModKits.download(app, k); } catch (IOException e) { failed = e.getMessage() == null ? ui(a, R.string.build_no_internet) : e.getMessage(); log.line("mod kit " + k + ": " + failed); }
                }
            }
            ModKits.Kit newest = ModKits.newest(app, mod.titleId, mod.port, false);
            if (newest == null) throw new NoKit(ui(a, R.string.build_the_mod_kit_of_needs_a, mod.name));
            ModPort here = ModKits.here(app, mod.titleId, mod.port, log);
            boolean ask = here == null || !may && ModKits.fetches() && !offered && !picked;
            if (!ask) { say.accept(ui(a, R.string.build_mod_kit, here.version)); return here; }
            switch (ask(a, mod, newest, here, may, failed)) {
                case ALLOW: Kits.allow(app, true); KitsAhead.schedule(app); break;
                case HERE: offered = true; break;
                case FILE: picked = true; break;   // its pick has ended: the loop looks whether the kit is here now
                case AGAIN: break;
                default: throw new NoKit(ui(a, R.string.build_was_made_for_another_version_of, mod.name));
            }
        }
    }

    /** The question, on the UI thread, and the player's answer, after Use a kit file… at the pick's end; a page that goes away under it is a Cancel */
    private static Answer ask(Activity a, ModKits.Mod mod, ModKits.Kit k, ModPort here, boolean may, String failed) {
        CompletableFuture<Answer> answer = new CompletableFuture<>();   // the first one counts
        a.runOnUiThread(() -> {
            if (a.isFinishing() || a.isDestroyed()) { answer.complete(Answer.CANCEL); return; }
            boolean[] picks = {false};
            Gone gone = new Gone(answer, picks);
            a.registerActivityLifecycleCallbacks(gone);
            asking = a;
            answer.thenRun(() -> { asking = null; a.unregisterActivityLifecycleCallbacks(gone); });
            Sheet.Body box = new Sheet.Body(a);
            String size = BuildLogBundle.size(k.size);
            box.text(here != null ? ui(a, R.string.build_installs_with_its_mod_kit_version, mod.name, here.version)
                    : !ModKits.fetches() ? ui(a, R.string.build_was_made_for_another_version_of_2, mod.name)
                    : !may ? ui(a, R.string.build_was_made_for_another_version_of_3, mod.name, size)
                    : ui(a, R.string.build_version_of_s_mod_kit_could, k.version, mod.name, (failed == null ? "." : " (" + failed + ").")));
            box.note(ui(a, R.string.build_kits_come_from_peanuts_natives_releases));
            AlertDialog.Builder d = PUi.sheet(a, here != null ? ui(a, R.string.build_s_mod_kit, mod.name) : may ? ui(a, R.string.build_mod_kit_not_downloaded) : ui(a, R.string.build_needs_its_mod_kit, mod.name), box);
            if (ModKits.fetches()) d.setPositiveButton(may ? ui(a, R.string.home_try_again) : ui(a, R.string.build_allow_downloads), Feel.confirm((x, w) -> answer.complete(may ? Answer.AGAIN : Answer.ALLOW)));
            if (here != null) d.setNegativeButton(ui(a, R.string.build_use, here.version), (x, w) -> answer.complete(Answer.HERE));
            else {
                d.setNeutralButton(ui(a, R.string.home_use_a_kit_file), (x, w) -> { picks[0] = true; KitImportUi.pick(a, null, () -> answer.complete(Answer.FILE)); });
                d.setNegativeButton(ui(a, R.string.look_cancel), (x, w) -> answer.complete(Answer.CANCEL));
            }
            d.setOnDismissListener(x -> { if (!picks[0]) answer.complete(here != null ? Answer.HERE : Answer.CANCEL); });   // after a button's own answer, which is the first
            d.show();
        });
        try { return answer.get(); }
        catch (InterruptedException e) { Thread.currentThread().interrupt(); return Answer.CANCEL; }
        catch (ExecutionException e) { throw new IllegalStateException(e); }   // never: an answer is only ever completed
    }

    /**
     * The page goes under its question: Android takes a destroyed page's dialogs away without their dismiss listener, so nothing else would end the wait, and with it
     * the install. Under the file picker the launcher's page may be made again, and the new one gets the file (LibrarySettings.result): the wait goes on for it. Add mod's
     * page made again starts over
     */
    private static final class Gone implements android.app.Application.ActivityLifecycleCallbacks {
        private final CompletableFuture<Answer> answer;
        private final boolean[] picks;
        Gone(CompletableFuture<Answer> answer, boolean[] picks) { this.answer = answer; this.picks = picks; }
        @Override public void onActivityDestroyed(Activity x) {
            if (!picks[0] || x.isFinishing() || x instanceof dev.peanuts.mods.ModShareActivity) answer.complete(Answer.CANCEL);
        }
        @Override public void onActivityCreated(Activity x, android.os.Bundle b) {}
        @Override public void onActivityStarted(Activity x) {}
        @Override public void onActivityResumed(Activity x) {}
        @Override public void onActivityPaused(Activity x) {}
        @Override public void onActivityStopped(Activity x) {}
        @Override public void onActivitySaveInstanceState(Activity x, android.os.Bundle b) {}
    }
}
