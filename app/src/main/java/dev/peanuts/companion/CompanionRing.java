package dev.peanuts.companion;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.SweepGradient;
import android.view.View;

/**
 * The ring of OLED protection's round (CompanionIdle, after the line): a white arc that spins, growing to a circle and closing again
 * (CompanionIdle.ringArc), in the centre of the black screen. Its head is white and it fades out toward its tail; nothing else is lit. Its clock is the page's
 * (CompanionPage protect, every frame of the page while it shows): {@link #at} draws it as it is that long into its showing.
 */
final class CompanionRing extends View {
    /** The ring's size and its line, in dp */
    static final float SIZE_DP = 64f, STROKE_DP = 3f;
    /** White at the head (the end of the turn), nothing a whole turn behind it. The first hundredth is white too: the head's round end reaches past it */
    private static final int[] COLORS = {0xFFFFFFFF, 0xFFFFFFFF, 0x00FFFFFF, 0x59FFFFFF, 0xFFFFFFFF};
    private static final float[] AT = {0f, 0.01f, 0.011f, 0.5f, 1f};

    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF oval = new RectF();
    private long ms;

    CompanionRing(Context c) {
        super(c);
        paint.setColor(0xFFFFFFFF);
        paint.setStyle(Paint.Style.STROKE);
        paint.setStrokeCap(Paint.Cap.ROUND);
        paint.setStrokeWidth(STROKE_DP * c.getResources().getDisplayMetrics().density);
    }

    @Override protected void onSizeChanged(int w, int h, int oldW, int oldH) { paint.setShader(new SweepGradient(w / 2f, h / 2f, COLORS, AT)); }

    /** The ring as it is ms into its showing */
    void at(long ms) {
        if (ms == this.ms) return;
        this.ms = ms;
        invalidate();
    }

    @Override protected void onDraw(Canvas c) {
        float inset = paint.getStrokeWidth() / 2f + 1f;
        oval.set(inset, inset, getWidth() - inset, getHeight() - inset);
        if (oval.width() <= 0 || oval.height() <= 0) return;
        float[] arc = CompanionIdle.ringArc(ms);
        if (arc[1] < 0.5f) return;   // nothing drawn yet, or all cleared: no dot of a round cap
        c.rotate(arc[0] + arc[1] - 90f, getWidth() / 2f, getHeight() / 2f);   // the fade turns with the head. Android's 0 degrees is at the right, the ring's the top
        c.drawArc(oval, -arc[1], arc[1], false, paint);
    }
}
