package dev.peanuts;

import android.app.Activity;
import android.graphics.Rect;
import android.util.Log;
import android.view.SurfaceView;
import android.view.View;
import android.view.ViewGroup;

/**
 * The game's picture on a TV, monitor, or high-resolution device screen (Play on the TV, GitHub issue #358; Full HD output). GameActivity asks at its start
 * and whenever its display or layout changes (a TV came or went, Android moved the game, or CompanionBeside resized the game surface):
 * <ul>
 * <li>On a TV/monitor, or on a device screen when Full HD output is enabled, the game surface is capped at 1080 lines on the short side with the window's
 *     (or layout's) aspect ratio (ScreenRole.cappedSurface). On a 4K TV or QHD+ panel the display hardware (HWC / SurfaceFlinger) scales it up, so the GPU
 *     does not shade a 3840x2160 or 3120x1440 picture each frame. The present fits the game's 16:9 picture into the surface as on any screen (vka_present.c).</li>
 * <li>On a TV/monitor, the window asks for the TV's game mode (Window.setPreferMinimalPostProcessing: Auto Low Latency Mode over HDMI), so the TV does not add
 *     its picture processing and the lag that comes with it.</li>
 * <li>The refresh rate: RunningDisplayMode asks for 60 Hz when the TV runs 30 or 50 Hz (RunningDisplayPolicy.tvMode).</li>
 * </ul>
 * On 1080p or smaller screens, or when Full HD output is turned off on a device screen, the surface follows the window layout.
 */
public final class TvPicture {
    private TvPicture() {}

    /** GameActivity.onCreate, onConfigurationChanged, and CompanionBeside layout updates */
    public static void fit(Activity a) {
        try {
            boolean tv = Screens.onTv(a);
            a.getWindow().setPreferMinimalPostProcessing(tv);
            SurfaceView v = surface(a.getWindow().getDecorView());
            if (v == null) return;
            Rect b = a.getWindowManager().getCurrentWindowMetrics().getBounds();
            ViewGroup.LayoutParams lp = v.getLayoutParams();
            int bw = lp != null && lp.width > 0 && lp.height > 0 ? lp.width : b.width();
            int bh = lp != null && lp.width > 0 && lp.height > 0 ? lp.height : b.height();
            boolean cap = tv || PeanutsPrefs.fullHdOutput(a);
            int[] size = ScreenRole.cappedSurface(bw, bh, cap);
            String was = asked.get(v), now = size == null ? "window" : size[0] + "x" + size[1];
            if (now.equals(was)) return;
            asked.put(v, now);
            if (size == null) v.getHolder().setSizeFromLayout();
            else v.getHolder().setFixedSize(size[0], size[1]);
            if (size != null || tv || was != null) Log.i(Companion.TAG, "the game's picture: " + (size == null ? "the window's size, " + bw + "x" + bh : now + " in a " + bw + "x" + bh + " window")
                    + (tv ? ", the TV's game mode asked" + (a.getDisplay() != null && a.getDisplay().isMinimalPostProcessingSupported() ? "" : " (it has none)") : ""));
        } catch (RuntimeException e) {
            Log.w(Companion.TAG, "the game's picture was not fitted to its display: " + e);
        }
    }

    /** What each game surface was last given ("window" or the fixed size), so a configuration change that keeps the display asks nothing again */
    private static final java.util.Map<SurfaceView, String> asked = new java.util.WeakHashMap<>();

    private static SurfaceView surface(View v) {
        if (v instanceof SurfaceView) return (SurfaceView) v;
        if (v instanceof ViewGroup) {
            ViewGroup g = (ViewGroup) v;
            for (int i = 0; i < g.getChildCount(); i++) { SurfaceView s = surface(g.getChildAt(i)); if (s != null) return s; }
        }
        return null;
    }
}
