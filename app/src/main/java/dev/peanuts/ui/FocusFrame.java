package dev.peanuts.ui;

import android.content.Context;
import android.content.res.ColorStateList;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.ColorFilter;
import android.graphics.Paint;
import android.graphics.PixelFormat;
import android.graphics.Rect;
import android.graphics.RectF;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.LayerDrawable;
import android.graphics.drawable.RippleDrawable;
import android.view.View;
import android.view.ViewTreeObserver;

import dev.peanuts.app.R;

/**
 * The controller's focus frame (upstream's PadFocus.frame, put on the focused view as its foreground by PadFocus.watch) where the view is on screen. A view
 * draws its foreground in its scrolled coordinates, and a one-line text with its gravity centred scrolls far: a TextView lays a single line out on a very
 * wide line and scrolls to its middle. So on every button (Ui.button, PUi.button), every tab of a Segmented and every chip, all one-line and centred, the
 * frame was drawn far off to the right and only the background's faint focus tint, or Android's grey default highlight, showed: Check for updates on About
 * showed nothing at all. Here the frame follows the view's scroll back. It also says it shows the focus, so Android adds no grey highlight of its own.
 */
public final class FocusFrame extends Drawable {
    private final View view;
    private final Drawable frame;

    private FocusFrame(View view, Drawable frame) {
        this.view = view;
        this.frame = frame;
    }

    // the watcher by its window's decor; held weakly both ways (the observer holds the watcher, and the watcher reaches the decor through the view it lit)
    private static final java.util.Map<View, java.lang.ref.WeakReference<ViewTreeObserver.OnGlobalFocusChangeListener>> WATCHERS = new java.util.WeakHashMap<>();

    /**
     * PadFocus.watch (hook): its focus watcher on a window, in place of the one an earlier activity left there. Android keeps the window when it
     * makes an activity again for a change of look (Activity.recreate after a theme is chosen), so its decor still held the old activity's watcher.
     * Each watcher puts back the foreground it found, and the second one found the first one's frame: every view the focus passed kept its frame
     */
    public static void watch(View decor, ViewTreeObserver.OnGlobalFocusChangeListener l) {
        ViewTreeObserver o = decor.getViewTreeObserver();
        java.lang.ref.WeakReference<ViewTreeObserver.OnGlobalFocusChangeListener> was = WATCHERS.put(decor, new java.lang.ref.WeakReference<>(l));
        ViewTreeObserver.OnGlobalFocusChangeListener before = was == null ? null : was.get();
        if (before != null && o.isAlive()) o.removeOnGlobalFocusChangeListener(before);
        o.addOnGlobalFocusChangeListener(l);
    }

    /** PadFocus.watch (hook): the frame for this view, drawn where the view shows */
    public static Drawable at(View view, Drawable frame) {
        if (frame == null) return null;
        if (ThemeParts.slimFocus(view.getContext())) {
            return new FocusFrame(view, new SlimFocusDrawable(view));
        }
        return new FocusFrame(view, frame);
    }

    @Override public void draw(Canvas canvas) {
        int sx = view.getScrollX(), sy = view.getScrollY();
        if (sx == 0 && sy == 0) { frame.draw(canvas); return; }
        int save = canvas.save();
        canvas.translate(sx, sy);
        frame.draw(canvas);
        canvas.restoreToCount(save);
    }

    @Override protected void onBoundsChange(Rect bounds) { frame.setBounds(bounds); }

    // the focus shows (View.isDefaultFocusHighlightNeeded asks the foreground): no grey default highlight over the frame
    @Override public boolean isStateful() { return true; }
    @Override public boolean hasFocusStateSpecified() { return true; }
    @Override protected boolean onStateChange(int[] state) { return false; }

    @Override public void setAlpha(int alpha) { frame.setAlpha(alpha); }
    @Override public void setColorFilter(ColorFilter cf) { frame.setColorFilter(cf); }
    @Override public int getOpacity() { return PixelFormat.TRANSLUCENT; }

    /**
     * Sleek, thin focus outline (ThemeParts.Focus.SLIM) that matches the focused view's exact corner radius
     * and adapts automatically to any light or dark theme ground. Adds a hairline inner contrast edge only on
     * selected or strongly filled primary controls so the outline remains legible on every accent colour.
     */
    private static final class SlimFocusDrawable extends Drawable {
        private final View view;
        private final Paint fillPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Paint strokePaint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final RectF rect = new RectF();
        private int drawAlpha = 255;

        SlimFocusDrawable(View view) {
            this.view = view;
            fillPaint.setStyle(Paint.Style.FILL);
            strokePaint.setStyle(Paint.Style.STROKE);
        }

        @Override public void draw(Canvas c) {
            Rect b = getBounds();
            float w = b.width(), h = b.height();
            if (w <= 0f || h <= 0f) return;
            Context ctx = view.getContext();
            float d = ctx.getResources().getDisplayMetrics().density;
            boolean light = Color.luminance(PUi.col(ctx, R.color.pn_bg)) > 0.5f;
            int accent = SwitchAccent.color(ctx);
            float r = Math.min(viewCornerRadius(view, ctx), Math.min(w, h) / 2f);
            boolean strongFill = hasStrongFill(view, light);

            if (!strongFill) {
                int fillA = Math.round((light ? 0x16 : 0x1E) * (drawAlpha / 255f));
                fillPaint.setColor((accent & 0x00FFFFFF) | (fillA << 24));
                rect.set(b.left, b.top, b.right, b.bottom);
                c.drawRoundRect(rect, r, r, fillPaint);
            }

            float strokeW = 1.5f * d;
            float half = strokeW / 2f;
            int baseStroke = light ? 0xD01A1E28 : 0xE6FFFFFF;
            int strokeA = Math.round(Color.alpha(baseStroke) * (drawAlpha / 255f));
            strokePaint.setStrokeWidth(strokeW);
            strokePaint.setColor((baseStroke & 0x00FFFFFF) | (strokeA << 24));
            rect.set(b.left + half, b.top + half, b.right - half, b.bottom - half);
            float outerR = Math.max(0f, r - half);
            c.drawRoundRect(rect, outerR, outerR, strokePaint);

            if (strongFill) {
                float innerW = 0.85f * d;
                float inset = strokeW + innerW / 2f;
                int baseInner = light ? 0xD8FFFFFF : 0xCC0A0A10;
                int innerA = Math.round(Color.alpha(baseInner) * (drawAlpha / 255f));
                strokePaint.setStrokeWidth(innerW);
                strokePaint.setColor((baseInner & 0x00FFFFFF) | (innerA << 24));
                rect.set(b.left + inset, b.top + inset, b.right - inset, b.bottom - inset);
                float innerR = Math.max(0f, r - inset);
                c.drawRoundRect(rect, innerR, innerR, strokePaint);
            }
        }

        private static Drawable unwrapBackground(View v) {
            Drawable d = v.getBackground();
            if (d instanceof RippleDrawable && ((RippleDrawable) d).getNumberOfLayers() > 0) {
                d = ((RippleDrawable) d).getDrawable(0);
            }
            if (d instanceof LayerDrawable && ((LayerDrawable) d).getNumberOfLayers() > 0) {
                d = ((LayerDrawable) d).getDrawable(0);
            }
            return d;
        }

        private static float viewCornerRadius(View v, Context ctx) {
            float r = -1f;
            if (v instanceof FocusGlide.Part) {
                r = ((FocusGlide.Part) v).focusRadius();
            } else {
                Drawable d = unwrapBackground(v);
                if (d instanceof GradientDrawable) {
                    GradientDrawable gd = (GradientDrawable) d;
                    try { r = gd.getCornerRadius(); } catch (RuntimeException ignored) {}
                    if (r <= 0f) {
                        try {
                            float[] radii = gd.getCornerRadii();
                            if (radii != null && radii.length > 0) r = radii[0];
                        } catch (RuntimeException ignored) {}
                    }
                } else if (d instanceof Glass.Shape) {
                    r = ((Glass.Shape) d).rad;
                }
            }
            return r >= 0f ? r : PUi.dp(ctx, 10);
        }

        private static boolean hasStrongFill(View v, boolean light) {
            if (v.isSelected()) return true;
            Drawable d = unwrapBackground(v);
            if (!(d instanceof GradientDrawable)) return false;
            ColorStateList csl = ((GradientDrawable) d).getColor();
            if (csl == null) return false;
            int col = csl.getDefaultColor();
            if (Color.alpha(col) < 160) return false;
            float lum = (0.299f * Color.red(col) + 0.587f * Color.green(col) + 0.114f * Color.blue(col)) / 255f;
            return light ? lum < 0.35f : lum > 0.45f;
        }

        @Override public void setAlpha(int alpha) { drawAlpha = alpha; invalidateSelf(); }
        @Override public void setColorFilter(ColorFilter cf) {
            fillPaint.setColorFilter(cf);
            strokePaint.setColorFilter(cf);
            invalidateSelf();
        }
        @Override public int getOpacity() { return PixelFormat.TRANSLUCENT; }
    }
}
