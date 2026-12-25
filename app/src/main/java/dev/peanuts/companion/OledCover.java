package dev.peanuts.companion;

import android.content.Context;
import android.graphics.drawable.AnimatedImageDrawable;
import android.graphics.drawable.Drawable;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.View;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.TextView;

import dev.peanuts.PeanutsPrefs;

/**
 * OLED protection's black screen (CompanionIdle): pure black (the panel's pixels off), its line and its animation in the centre, round after round. The
 * animation is the white ring (CompanionRing), or your own GIF or WebP (Settings › Screens › Animation, OledAnimation) once {@link #loadAnimation} has it.
 * Shared by the companion's page (CompanionPage: after its wait, a tap brings the page back) and Settings' preview (dev.peanuts.ui.OledPreview: at once), so
 * the preview is what the companion shows. Its owner keeps the time and the touches; {@link #frame} draws a moment of the round. The UI thread
 */
public final class OledCover extends FrameLayout {
    /** Your animation's box in the centre: it fits inside, its shape kept */
    public static final int ANIM_DP = 160;

    private final TextView text;
    private final CompanionRing ring;
    private ImageView anim;
    private AnimatedImageDrawable animDrawable;

    public OledCover(Context c) {
        super(c);
        setBackgroundColor(0xFF000000);
        setVisibility(View.GONE);
        text = new TextView(c);
        text.setText(CompanionIdle.TEXT);
        text.setTextColor(0xFFE0E0E0);   // a light grey, easy to read at the screen's own brightness; it shows four seconds a round
        text.setTextSize(16);
        text.setAlpha(0f);
        text.setGravity(Gravity.CENTER);
        addView(text, new LayoutParams(LayoutParams.WRAP_CONTENT, LayoutParams.WRAP_CONTENT, Gravity.CENTER));
        ring = new CompanionRing(c);
        ring.setAlpha(0f);
        int size = Math.round(CompanionRing.SIZE_DP * c.getResources().getDisplayMetrics().density);
        addView(ring, new LayoutParams(size, size, Gravity.CENTER));
    }

    /** The screen goes black from here: shown, its line and animation not yet */
    public void begin() {
        setAlpha(0f);
        text.setAlpha(0f);
        ring.setAlpha(0f);
        if (anim != null) anim.setAlpha(0f);
        setVisibility(View.VISIBLE);
    }

    /** The round since ms after the screen went black: the cover fades in, then the line and the animation take turns */
    public void frame(CompanionIdle idle, long since, boolean fades) {
        setAlpha(CompanionIdle.coverAlpha(since, fades));
        text.setAlpha(idle.textAlpha(since, fades));
        float ra = idle.ringAlpha(since, fades);
        if (animDrawable != null) {   // your animation: it plays from its start while it shows, and stops (no work) while it does not
            anim.setAlpha(ra);
            if (ra > 0f && !animDrawable.isRunning()) animDrawable.start();
            else if (ra == 0f && animDrawable.isRunning()) animDrawable.stop();
            return;
        }
        ring.setAlpha(ra);
        if (ra > 0f) ring.at(idle.ringMs(since));
    }

    /** The page comes back (or the preview closes): your animation stops */
    public void stopAnimation() { if (animDrawable != null) animDrawable.stop(); }

    /** What a loaded animation tells its owner: the file's name, frames and one play-through, which sets the loop (CompanionIdle.loopMs) */
    public interface Loaded { void loaded(String name, OledAnimation.Info info); }

    /** Your own animation, when Settings › Screens › Animation names one: read and made ready off the UI thread, then it takes the ring's place and loaded
     *  hears of it on the UI thread. A file that is gone or does not play leaves the ring. False: there is none to load */
    public boolean loadAnimation(Loaded loaded) {
        Context c = getContext();
        String name = PeanutsPrefs.companionOledAnimation(c);
        java.io.File f = new java.io.File(c.getFilesDir(), OledAnimation.FILE);
        if (name == null || !f.isFile()) return false;
        int box = Math.round(ANIM_DP * c.getResources().getDisplayMetrics().density);
        Handler ui = new Handler(Looper.getMainLooper());
        new Thread(() -> {
            try {
                OledAnimation.Info info = OledAnimation.read(java.nio.file.Files.readAllBytes(f.toPath()));
                Drawable d = android.graphics.ImageDecoder.decodeDrawable(android.graphics.ImageDecoder.createSource(f), (dec, inf, src) -> {
                    int w = inf.getSize().getWidth(), h = inf.getSize().getHeight(), big = Math.max(w, h);
                    if (big > box) dec.setTargetSize(Math.max(1, w * box / big), Math.max(1, h * box / big));   // no bigger than it shows: less memory
                });
                if (info == null || !(d instanceof AnimatedImageDrawable)) { android.util.Log.w("peanuts", "OLED protection's animation does not play: the ring"); return; }
                AnimatedImageDrawable ad = (AnimatedImageDrawable) d;
                ad.setRepeatCount(AnimatedImageDrawable.REPEAT_INFINITE);
                ui.post(() -> {
                    anim = new ImageView(c);
                    anim.setScaleType(ImageView.ScaleType.FIT_CENTER);
                    anim.setImageDrawable(ad);
                    anim.setAlpha(0f);
                    addView(anim, new LayoutParams(box, box, Gravity.CENTER));
                    ring.setVisibility(View.GONE);
                    animDrawable = ad;
                    loaded.loaded(name, info);
                });
            } catch (java.io.IOException | RuntimeException e) {
                android.util.Log.w("peanuts", "OLED protection's animation could not be read (" + e + "): the ring");
            }
        }, "oled-animation").start();
        return true;
    }
}
