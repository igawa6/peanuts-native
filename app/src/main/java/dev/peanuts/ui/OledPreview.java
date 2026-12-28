package dev.peanuts.ui;

import android.app.Activity;
import android.app.Dialog;
import android.os.SystemClock;
import android.view.MotionEvent;

import dev.peanuts.companion.CompanionIdle;
import dev.peanuts.companion.OledCover;
import dev.peanuts.PeanutsPrefs;

/**
 * Settings › Screens › Preview: OLED protection's black screen now, on this screen, without the wait: the same cover the companion shows (OledCover), with
 * Settings' Animation loops and Animation (the ring or your own file), round after round. A tap or Back closes it. Black after is not waited for: it is
 * the one thing the preview skips
 */
public final class OledPreview {
    private OledPreview() {}

    public static void show(Activity a) {
        if (a.isFinishing() || a.isDestroyed()) return;
        long start = SystemClock.elapsedRealtime();
        CompanionIdle idle = new CompanionIdle(start - CompanionIdle.MINUTES[0] * 60_000L, CompanionIdle.MINUTES[0], PeanutsPrefs.companionOledLoops(a));   // its wait already over
        OledCover cover = new OledCover(a);
        Dialog d = new Dialog(a, android.R.style.Theme_Black_NoTitleBar_Fullscreen);
        d.setContentView(cover);
        boolean[] open = {true};
        cover.loadAnimation((name, info) -> idle.loopMs(info.ms));
        cover.setOnTouchListener((v, e) -> {
            if (e.getActionMasked() == MotionEvent.ACTION_DOWN) d.dismiss();
            return true;
        });
        Runnable[] tick = new Runnable[1];
        tick[0] = () -> {
            if (!open[0]) return;
            long now = SystemClock.elapsedRealtime();
            idle.tick(now);
            cover.frame(idle, idle.coveredFor(now), android.animation.ValueAnimator.areAnimatorsEnabled());
            cover.postOnAnimation(tick[0]);
        };
        d.setOnDismissListener(x -> { open[0] = false; cover.stopAnimation(); android.util.Log.i("peanuts", "OLED protection: preview closed"); });
        d.show();
        SystemBars.watch(d.getWindow());   // the bars as on every launcher window (SystemBars decides): hidden in landscape, so the whole screen is black there
        idle.tick(start);
        cover.begin();
        cover.postOnAnimation(tick[0]);
        android.util.Log.i("peanuts", "OLED protection: preview, " + idle.loops() + " loops a round, " + PeanutsPrefs.companionOledAnimation(a));
    }
}
