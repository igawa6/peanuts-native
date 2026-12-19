package dev.peanuts.companion;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.RectF;
import android.view.View;

/**
 * The ring of OLED protection's round (CompanionIdle, after the line): a thin white circle that draws itself from the top round and clears the same way
 * (CompanionIdle.ringArc), in the centre of the black screen. Only white, a hairline stroke with round ends, nothing else lit. Its clock is the page's
 * (CompanionPage protect, every frame of the page while it shows): {@link #at} draws it as it is that long into its showing.
 */
final class CompanionRing extends View {
    /** The ring's size and its line, in dp */
    static final float SIZE_DP = 56f, STROKE_DP = 2f;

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
        c.drawArc(oval, arc[0] - 90f, arc[1], false, paint);   // Android's 0 degrees is at the right; the ring's start is the top
    }
}
