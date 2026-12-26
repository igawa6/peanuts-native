package dev.peanuts.app;

import android.app.Activity;

/** Conservative per-game baseline for Mali-G615 MC2-class mobile GPUs. */
final class MaliGpuPreset {
    private MaliGpuPreset() {}

    static void confirm(Activity activity, Game game, Runnable refresh) {
        new dev.peanuts.ui.Sheet(activity).setTitle("Mali-G615 MC2 preset · " + game.name)
                .setMessage("Apply this balanced profile to this game only? It sets 0.75x render scale, SGSR 1 upscaling, a 60 FPS target and background pipeline compilation. These are compatibility-conscious settings, not a guaranteed frame rate. Existing values for these four settings on this game will be replaced; other settings stay unchanged. Render scale applies on the next game start.")
                .setPositiveButton("Apply preset", (d, w) -> {
                    String id = game.titleId;
                    ResScale.set(activity, id, 3); // 0.75x
                    GameUpscaler.mode(activity, id, GameUpscaler.MODE_DEFAULT); // SGSR 1
                    Prefs.fpsCap(activity, id, 60);
                    Prefs.psoAsync(activity, id, true);
                    refresh.run();
                    d.dismiss();
                })
                .setNegativeButton("Cancel", null).show();
    }
}
