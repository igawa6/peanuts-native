package dev.peanuts.ui;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.drawable.Drawable;
import android.os.Bundle;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.VelocityTracker;
import android.view.View;
import android.view.ViewConfiguration;
import android.view.ViewGroup;
import android.view.accessibility.AccessibilityNodeInfo;
import android.widget.OverScroller;

import dev.peanuts.app.R;

import java.util.ArrayList;
import java.util.List;

/**
 * Nintendo Switch 1 horizontal software row (HomeViews.SWITCH):
 * - Equal-sized crisp square game tiles (2 dp micro-corners), plus empty matte placeholder slots when a library
 *   has fewer than 4 titles.
 * - Authentic Switch 1 pulsing cyan/aqua (Basic Black) or sky-blue (Basic White) selection border drawn around
 *   the selected square tile with a crisp 2.5 dp background gap between the artwork and the glowing frame.
 *   Stops under Reduced Motion.
 * - Reports the selected item's live horizontal center X so SwitchHome floats the game title directly above it.
 */
final class SwitchShelf extends ViewGroup implements FocusGlide.Part {
    interface Listener {
        void chosen(int index, boolean byUser);
        void tap(int index);
        void hold(int index);
        CharSequence describe(int index);
        /** Called whenever the selected tile moves on screen so the floating title can stay centered over it */
        void anchorX(float centerX);
    }

    static final int MIN_VISUAL_SLOTS = 6;
    private static final float SELECTED_SCALE = 1.11f;

    private final Listener listener;
    private final List<View> tiles = new ArrayList<>();
    private final OverScroller flinger;
    private int tilePx, gapPx, padTopPx, padBottomPx;
    private int sel;
    private float scrollX, scrollTarget;
    private boolean scrollChasing, animating, heldKey;
    private long lastFrameNs;
    private boolean showSelection = true;

    private final Paint rimPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint shadowBmpPaint = new Paint(Paint.FILTER_BITMAP_FLAG);
    private final RectF ringRect = new RectF();
    private final RectF shadowRect = new RectF();
    private Bitmap shadowBmp;
    private int shadowTilePx;
    private boolean shadowDark;
    private float shadowCoverR = -1f, shadowPadPx;
    private final int slop, minFling;
    private VelocityTracker tracker;
    private float downX, downY, downScroll;
    private boolean dragging, pressed;
    private int detent = -1;
    private final Runnable longPress;
    private final Runnable frameTick = this::stepFrame;

    SwitchShelf(Context c, Listener l) {
        super(c);
        this.listener = l;
        this.flinger = new OverScroller(c);
        setFocusable(true);
        setFocusableInTouchMode(false);
        setClipChildren(false);
        setClipToPadding(false);
        setWillNotDraw(false);
        setDescendantFocusability(FOCUS_BLOCK_DESCENDANTS);
        setDefaultFocusHighlightEnabled(false);
        setChildrenDrawingOrderEnabled(true);

        rimPaint.setStyle(Paint.Style.STROKE);

        ViewConfiguration vc = ViewConfiguration.get(c);
        slop = vc.getScaledTouchSlop();
        minFling = vc.getScaledMinimumFlingVelocity();
        longPress = () -> {
            if (!pressed || dragging) return;
            pressed = false;
            int i = under(downX, downY);
            if (i < 0) return;
            performHapticFeedback(android.view.HapticFeedbackConstants.LONG_PRESS);
            if (i != sel) choose(i, true, true);
            listener.hold(i);
        };
    }

    void set(List<View> views, int chosen, int tileSizePx, int gapSizePx) {
        stopMotion();
        dragging = false;
        pressed = false;
        heldKey = false;
        removeCallbacks(longPress);
        if (tracker != null) { tracker.recycle(); tracker = null; }
        removeAllViews();
        tiles.clear();
        tiles.addAll(views);
        tilePx = tileSizePx;
        gapPx = gapSizePx;
        padTopPx = PUi.dp(getContext(), 16);
        padBottomPx = PUi.dp(getContext(), 18);
        for (View v : views) {
            v.setClickable(false);
            v.setFocusable(false);
            v.setLongClickable(false);
            v.setPivotX(tilePx / 2f);
            v.setPivotY(tilePx / 2f);
            v.setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);
            addView(v, new LayoutParams(tilePx, tilePx));
        }
        sel = tiles.isEmpty() ? 0 : Math.max(0, Math.min(tiles.size() - 1, chosen));
        detent = sel;
        applyZoom(false);
        requestLayout();
        post(() -> {
            scrollX = targetScrollFor(sel);
            scrollTarget = scrollX;
            place();
            describe();
        });
    }

    int chosen() { return sel; }
    int count() { return tiles.size(); }
    int tileSize() { return tilePx; }
    View tileAt(int i) { return i >= 0 && i < tiles.size() ? tiles.get(i) : null; }

    /** Whether the selected tile is zoomed in (off when focus moves to top bar) */
    void setSelectionActive(boolean active) {
        if (showSelection == active) return;
        showSelection = active;
        applyZoom(true);
        invalidate();
    }

    void choose(int i, boolean animate, boolean byUser) {
        if (tiles.isEmpty()) return;
        i = Math.max(0, Math.min(tiles.size() - 1, i));
        boolean changed = i != sel;
        sel = i;
        detent = i;
        flinger.forceFinished(true);
        float target = targetScrollFor(sel);
        if (animate && Motion.on()) {
            scrollTarget = target;
            scrollChasing = Math.abs(scrollX - target) > 0.35f;
            applyZoom(true);
            if (!scrollChasing) place();
        } else {
            scrollChasing = false;
            scrollX = target;
            scrollTarget = target;
            applyZoom(false);
            place();
        }
        describe();
        invalidate();
        if (changed) listener.chosen(i, byUser);
    }

    /** Smoothly zooms the selected tile up and returns unselected tiles to 1.0x in the unified VSync loop */
    private void applyZoom(boolean animate) {
        boolean smooth = animate && Motion.on();
        boolean needsTick = false;
        for (int i = 0; i < tiles.size(); i++) {
            View v = tiles.get(i);
            v.setPivotX(tilePx / 2f);
            v.setPivotY(tilePx / 2f);
            float target = (showSelection && i == sel) ? SELECTED_SCALE : 1.0f;
            if (!smooth) {
                v.setScaleX(target);
                v.setScaleY(target);
            } else if (Math.abs(v.getScaleX() - target) > 0.0008f) {
                needsTick = true;
            }
        }
        if (needsTick || scrollChasing || !flinger.isFinished()) startTick();
    }

    private void startTick() {
        if (animating) return;
        animating = true;
        lastFrameNs = 0L;
        postOnAnimation(frameTick);
    }

    private void stopMotion() {
        scrollChasing = false;
        flinger.forceFinished(true);
        if (animating) {
            removeCallbacks(frameTick);
            animating = false;
            lastFrameNs = 0L;
        }
    }

    /** Single VSync-locked frame loop: drives OverScroller fling, critically-damped scroll chase and tile zoom together */
    private void stepFrame() {
        if (!isAttachedToWindow()) {
            animating = false;
            lastFrameNs = 0L;
            return;
        }
        long now = System.nanoTime();
        float dt = lastFrameNs == 0L ? (1f / 60f) : Math.min(0.05f, Math.max(0.001f, (now - lastFrameNs) / 1e9f));
        lastFrameNs = now;

        boolean keepGoing = false;
        if (!flinger.isFinished()) {
            if (flinger.computeScrollOffset()) {
                scrollX = flinger.getCurrX();
                checkDetent();
                keepGoing = !flinger.isFinished();
            }
            if (flinger.isFinished()) keepSelectionVisible();
        } else if (scrollChasing) {
            float diff = scrollTarget - scrollX;
            if (Math.abs(diff) < 0.35f) {
                scrollX = scrollTarget;
                scrollChasing = false;
            } else {
                float rate = heldKey ? 24f : 16.5f;
                scrollX += diff * (1f - (float) Math.exp(-rate * dt));
                keepGoing = true;
            }
        }

        float zoomK = 1f - (float) Math.exp(-20f * dt);
        for (int i = 0; i < tiles.size(); i++) {
            View v = tiles.get(i);
            float target = (showSelection && i == sel) ? SELECTED_SCALE : 1.0f;
            float sc = v.getScaleX();
            float d = target - sc;
            if (Math.abs(d) > 0.0008f) {
                float next = sc + d * zoomK;
                v.setScaleX(next);
                v.setScaleY(next);
                keepGoing = true;
            } else if (sc != target) {
                v.setScaleX(target);
                v.setScaleY(target);
            }
        }

        place();
        if (keepGoing) {
            postOnAnimation(frameTick);
        } else {
            animating = false;
            lastFrameNs = 0L;
        }
    }

    @Override protected int getChildDrawingOrder(int childCount, int drawingPosition) {
        if (!showSelection || sel < 0 || sel >= childCount) return drawingPosition;
        if (drawingPosition == childCount - 1) return sel;
        return drawingPosition >= sel ? drawingPosition + 1 : drawingPosition;
    }

    /** Horizontal left edge of interactive item i in content coordinates (before scrollX) */
    private float itemX(int i) {
        return slotX(i);
    }

    /** Horizontal left edge of visual slot s in content coordinates (before scrollX) */
    private float slotX(int s) {
        return startInset() + s * (float) (tilePx + gapPx);
    }

    /** Left inset matching Nintendo Switch 1's classic generous side margin */
    private float startInset() {
        int w = getWidth();
        if (w <= 0) return padTopPx;
        if (w < tilePx * 2) return Math.max(padTopPx, (w - tilePx) / 2f);
        return Math.max(padTopPx, PUi.dp(getContext(), 40));
    }

    private float maxScroll() {
        if (tiles.isEmpty() || getWidth() <= 0) return 0f;
        float contentEnd = itemX(tiles.size() - 1) + tilePx + startInset();
        return Math.max(0f, contentEnd - getWidth());
    }

    /** Camera scroll matching Switch 1: stays still while comfortably inside the viewport, glides smoothly near margins */
    private float targetScrollFor(int i) {
        int w = getWidth();
        if (w <= 0 || tiles.isEmpty()) return 0f;
        float max = maxScroll();
        if (max <= 0f) return 0f;
        float x = itemX(i);
        if (w < tilePx * 2) return Math.max(0f, Math.min(max, x - (w - tilePx) / 2f));
        float leftComfort = startInset();
        float rightComfort = Math.max(leftComfort, w - startInset() - tilePx);
        float base = scrollChasing ? scrollTarget : scrollX;
        float screenX = x - base;
        float target = base;
        if (screenX < leftComfort) target = x - leftComfort;
        else if (screenX > rightComfort) target = x - rightComfort;
        return Math.max(0f, Math.min(max, target));
    }

    @Override protected void onMeasure(int w, int h) {
        int width = MeasureSpec.getSize(w);
        int spec = MeasureSpec.makeMeasureSpec(tilePx, MeasureSpec.EXACTLY);
        for (View v : tiles) v.measure(spec, spec);
        setMeasuredDimension(width, tilePx + padTopPx + padBottomPx);
    }

    @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
        for (View v : tiles) v.layout(0, padTopPx, tilePx, padTopPx + tilePx);
        if (changed) {
            scrollX = targetScrollFor(sel);
            scrollTarget = scrollX;
        }
        place();
    }

    private void place() {
        int w = getWidth();
        if (w == 0 || tilePx == 0) return;
        for (int i = 0; i < tiles.size(); i++) {
            View v = tiles.get(i);
            float tx = itemX(i) - scrollX;
            v.setTranslationX(tx);
            boolean on = tx + tilePx > -tilePx && tx < w + tilePx;
            v.setVisibility(on ? VISIBLE : INVISIBLE);
        }
        if (!tiles.isEmpty()) {
            float centerX = itemX(sel) - scrollX + tilePx / 2f;
            listener.anchorX(centerX);
        }
        invalidate();
    }

    /** FocusGlide.Part: lets the Glass gliding ring hug the zoomed selected tile cleanly outside its artwork */
    @Override public boolean focusRect(RectF out) {
        if (tiles.isEmpty()) return false;
        View v = tiles.get(sel);
        float sc = showSelection ? v.getScaleX() : 1f;
        float cx = v.getLeft() + v.getTranslationX() + tilePx / 2f;
        float cy = v.getTop() + v.getTranslationY() + tilePx / 2f;
        float half = (tilePx * sc) / 2f;
        out.set(cx - half, cy - half, cx + half, cy + half);
        return true;
    }

    @Override public float focusRadius() {
        float sc = (!tiles.isEmpty() && showSelection) ? tiles.get(sel).getScaleX() : 1f;
        return ThemeParts.radius(getContext(), ThemeParts.Part.COVER, PUi.dp(getContext(), 10)) * sc;
    }

    /** Suppress default PadFocus foreground on the whole strip: SwitchShelf draws its own zoomed tile focus */
    @Override public void setForeground(Drawable d) { /* handled by dispatchDraw */ }

    /** Bakes one cached half-res Gaussian drop-shadow bitmap per tile size and theme ground (0 per-frame Scratch FBO blurs) */
    private Bitmap ensureShadow(float d, boolean darkGround, float coverR) {
        if (shadowBmp != null && shadowTilePx == tilePx && shadowDark == darkGround && Math.abs(shadowCoverR - coverR) < 0.25f) {
            return shadowBmp;
        }
        shadowTilePx = tilePx;
        shadowDark = darkGround;
        shadowCoverR = coverR;
        shadowPadPx = (float) Math.ceil(26f * d);
        float q = 0.5f;
        int bw = Math.max(1, Math.round((tilePx + 2f * shadowPadPx) * q));
        int bh = bw;
        Bitmap bmp = Bitmap.createBitmap(bw, bh, Bitmap.Config.ARGB_8888);
        Canvas sc = new Canvas(bmp);
        Paint sp = new Paint(Paint.ANTI_ALIAS_FLAG);
        sp.setStyle(Paint.Style.FILL);
        sp.setColor(darkGround ? 0xFF14151C : 0xFFE6E9F0);
        sp.setShadowLayer(14f * d * q, 0f, 6.8f * d * q, darkGround ? 0xD8000000 : 0x56000000);
        float pad = shadowPadPx * q;
        float size = tilePx * q;
        sc.drawRoundRect(pad + 0.5f * d * q, pad + 0.5f * d * q, pad + size - 0.5f * d * q, pad + size - 0.5f * d * q, coverR * q, coverR * q, sp);
        shadowBmp = bmp;
        return bmp;
    }

    @Override protected void dispatchDraw(Canvas c) {
        Context ctx = getContext();
        float d = getResources().getDisplayMetrics().density;
        int bg = PUi.col(ctx, R.color.pn_bg);
        boolean darkGround = Color.luminance(bg) < 0.5f;
        float coverR = ThemeParts.radius(ctx, ThemeParts.Part.COVER, PUi.dp(ctx, 10));

        // Draw ONE silky cached drop shadow beneath every visible tile (scales cleanly with zoom, 0 GPU Scratch blurs)
        if (tilePx > 0) {
            Bitmap sb = ensureShadow(d, darkGround, coverR);
            for (int i = 0; i < tiles.size(); i++) {
                View tv = tiles.get(i);
                if (tv.getVisibility() != VISIBLE) continue;
                float sc = tv.getScaleX();
                float cx = tv.getLeft() + tv.getTranslationX() + tilePx / 2f;
                float cy = tv.getTop() + tv.getTranslationY() + tilePx / 2f;
                float half = (tilePx * sc) / 2f + shadowPadPx * sc;
                float tZoom = Math.max(0f, Math.min(1f, (sc - 1f) / (SELECTED_SCALE - 1f)));
                float dropY = 2.2f * d * tZoom;
                shadowBmpPaint.setAlpha(Math.round(255f * (0.78f + 0.22f * tZoom)));
                shadowRect.set(cx - half, cy - half + dropY, cx + half, cy + half + dropY);
                c.drawBitmap(sb, null, shadowRect, shadowBmpPaint);
            }
            shadowBmpPaint.setAlpha(255);
        }

        super.dispatchDraw(c);
        if (tiles.isEmpty() || !showSelection) return;
        if (ThemeParts.glides(ctx) && isFocused() && !isInTouchMode()) return;
        View v = tiles.get(sel);
        if (v.getVisibility() != VISIBLE) return;
        float sc = v.getScaleX();
        float cx = v.getLeft() + v.getTranslationX() + tilePx / 2f;
        float cy = v.getTop() + v.getTranslationY() + tilePx / 2f;
        float half = (tilePx * sc) / 2f;

        // Clean, subtle non-saturated crisp hairline framing the zoomed tile, matching its exact corner radius
        float strokeW = 1.8f * d;
        float rimR = coverR * sc + strokeW / 2f;
        rimPaint.setStrokeWidth(strokeW);
        rimPaint.setColor(darkGround ? 0xD8FFFFFF : 0x55181C24);
        ringRect.set(cx - half - strokeW / 2f, cy - half - strokeW / 2f, cx + half + strokeW / 2f, cy + half + strokeW / 2f);
        c.drawRoundRect(ringRect, rimR, rimR, rimPaint);
    }

    @Override protected void onAttachedToWindow() {
        super.onAttachedToWindow();
        applyZoom(false);
    }

    @Override protected void onDetachedFromWindow() {
        stopMotion();
        heldKey = false;
        shadowBmp = null;
        removeCallbacks(longPress);
        if (tracker != null) { tracker.recycle(); tracker = null; }
        super.onDetachedFromWindow();
    }

    @Override protected void onFocusChanged(boolean gained, int direction, android.graphics.Rect previous) {
        super.onFocusChanged(gained, direction, previous);
        setSelectionActive(gained || isInTouchMode());
        if (gained && !tiles.isEmpty()) listener.chosen(sel, false);
        invalidate();
    }

    // ---- Controller keys ----

    @Override public boolean onKeyDown(int code, KeyEvent e) {
        switch (code) {
            case KeyEvent.KEYCODE_DPAD_LEFT:
                if (sel > 0) {
                    heldKey = e.getRepeatCount() > 0;
                    Motion.held(heldKey);
                    Haptics.play(this, Haptics.Word.TICK);
                    choose(sel - 1, true, true);
                } else if (e.getRepeatCount() == 0) {
                    Haptics.play(this, Haptics.Word.EDGE);
                }
                return true;
            case KeyEvent.KEYCODE_DPAD_RIGHT:
                if (sel < tiles.size() - 1) {
                    heldKey = e.getRepeatCount() > 0;
                    Motion.held(heldKey);
                    Haptics.play(this, Haptics.Word.TICK);
                    choose(sel + 1, true, true);
                } else if (e.getRepeatCount() == 0) {
                    Haptics.play(this, Haptics.Word.EDGE);
                }
                return true;
            case KeyEvent.KEYCODE_DPAD_CENTER:
            case KeyEvent.KEYCODE_ENTER:
            case KeyEvent.KEYCODE_BUTTON_A:
                if (e.getRepeatCount() == 0 && !tiles.isEmpty()) {
                    pressTile(sel);
                    listener.tap(sel);
                }
                return true;
            default:
                return super.onKeyDown(code, e);
        }
    }

    @Override public boolean onKeyUp(int code, KeyEvent e) {
        if (code == KeyEvent.KEYCODE_DPAD_LEFT || code == KeyEvent.KEYCODE_DPAD_RIGHT) {
            heldKey = false;
            Motion.held(false);
            return true;
        }
        return super.onKeyUp(code, e);
    }

    private void pressTile(int index) {
        if (index < 0 || index >= tiles.size() || !Motion.on()) return;
        View v = tiles.get(index);
        v.setPivotX(tilePx / 2f);
        v.setPivotY(tilePx / 2f);
        float rest = (showSelection && index == sel) ? SELECTED_SCALE : 1.0f;
        v.animate().scaleX(rest * 0.94f).scaleY(rest * 0.94f).setDuration(Motion.SNAP)
                .withEndAction(() -> { if (v.isAttachedToWindow()) v.animate().scaleX(rest).scaleY(rest).setDuration(Motion.SNAP).start(); })
                .start();
    }

    // ---- Touch drag, fling, tap, long-press ----

    @Override public boolean onTouchEvent(MotionEvent e) {
        if (tiles.isEmpty()) return false;
        if (tracker == null) tracker = VelocityTracker.obtain();
        tracker.addMovement(e);
        switch (e.getActionMasked()) {
            case MotionEvent.ACTION_DOWN:
                downX = e.getX();
                downY = e.getY();
                scrollChasing = false;
                if (!flinger.isFinished()) flinger.abortAnimation();
                dragging = false;
                downScroll = scrollX;
                pressed = under(downX, downY) >= 0;
                removeCallbacks(longPress);
                if (pressed) postDelayed(longPress, ViewConfiguration.getLongPressTimeout());
                return true;
            case MotionEvent.ACTION_MOVE: {
                float dx = e.getX() - downX, dy = e.getY() - downY;
                if (!dragging && Math.abs(dx) > slop && Math.abs(dx) > Math.abs(dy)) {
                    dragging = true;
                    pressed = false;
                    removeCallbacks(longPress);
                    if (getParent() != null) getParent().requestDisallowInterceptTouchEvent(true);
                    downX = e.getX();
                    downScroll = scrollX;
                    dx = 0;
                }
                if (!dragging && Math.abs(dy) > slop) {
                    pressed = false;
                    removeCallbacks(longPress);
                }
                if (dragging) {
                    float max = maxScroll();
                    float s = downScroll - dx;
                    if (s < 0) s /= 3f;
                    else if (s > max) s = max + (s - max) / 3f;
                    scrollX = s;
                    place();
                    checkDetent();
                    return true;
                }
                return false;
            }
            case MotionEvent.ACTION_UP: {
                removeCallbacks(longPress);
                if (dragging) {
                    tracker.computeCurrentVelocity(1000);
                    float vx = tracker.getXVelocity();
                    finishDrag(Math.abs(vx) < minFling ? 0f : -vx);
                    return true;
                }
                if (pressed && e.getEventTime() - e.getDownTime() < ViewConfiguration.getLongPressTimeout()) {
                    pressed = false;
                    if (tracker != null) { tracker.recycle(); tracker = null; }
                    int i = under(e.getX(), e.getY());
                    if (i >= 0) {
                        setSelectionActive(true);
                        if (i == sel) {
                            pressTile(i);
                            listener.tap(i);
                        } else {
                            Haptics.play(this, Haptics.Word.CLICK);
                            choose(i, true, true);
                        }
                    }
                    return true;
                }
                pressed = false;
                if (tracker != null) { tracker.recycle(); tracker = null; }
                return false;
            }
            case MotionEvent.ACTION_CANCEL:
                removeCallbacks(longPress);
                pressed = false;
                if (dragging) finishDrag(0f);
                else if (tracker != null) { tracker.recycle(); tracker = null; }
                return false;
            default:
                return dragging;
        }
    }

    private void checkDetent() {
        float step = Math.max(1f, tilePx + gapPx);
        int near = Math.max(0, Math.min(tiles.size() - 1, Math.round(scrollX / step)));
        if (detent >= 0 && near != detent) Haptics.play(this, Haptics.Word.TICK);
        detent = near;
    }

    private void finishDrag(float velocityPx) {
        dragging = false;
        if (tracker != null) { tracker.recycle(); tracker = null; }
        float max = maxScroll();
        int maxInt = Math.round(max);
        scrollChasing = false;
        flinger.forceFinished(true);
        if (!Motion.on()) {
            scrollX = Math.max(0f, Math.min(max, scrollX));
            place();
            keepSelectionVisible();
            return;
        }
        if (scrollX < 0f || scrollX > max) {
            flinger.springBack(Math.round(scrollX), 0, 0, maxInt, 0, 0);
            startTick();
        } else if (Math.abs(velocityPx) >= minFling) {
            flinger.fling(Math.round(scrollX), 0, Math.round(velocityPx), 0, 0, maxInt, 0, 0, Math.round(tilePx * 0.22f), 0);
            startTick();
        } else {
            place();
            keepSelectionVisible();
        }
    }

    /** After a touch swipe/fling, if the selected tile scrolled off-screen, bring selection to the nearest visible tile */
    private void keepSelectionVisible() {
        int w = getWidth();
        if (w <= 0 || tiles.isEmpty()) return;
        float selScreenLeft = itemX(sel) - scrollX;
        if (selScreenLeft >= 0f && selScreenLeft + tilePx <= w) return;
        int best = sel;
        float bestDist = Float.MAX_VALUE;
        float center = w / 2f;
        for (int i = 0; i < tiles.size(); i++) {
            float left = itemX(i) - scrollX;
            if (left + tilePx < 0f || left > w) continue;
            float dist = Math.abs((left + tilePx / 2f) - center);
            if (dist < bestDist) { bestDist = dist; best = i; }
        }
        if (best != sel) {
            sel = best;
            detent = best;
            applyZoom(true);
            describe();
            place();
            listener.chosen(sel, true);
        }
    }

    private int under(float x, float y) {
        if (y < padTopPx || y > padTopPx + tilePx) return -1;
        for (int i = 0; i < tiles.size(); i++) {
            View v = tiles.get(i);
            if (v.getVisibility() != VISIBLE) continue;
            float left = v.getLeft() + v.getTranslationX();
            if (x >= left && x <= left + tilePx) return i;
        }
        return -1;
    }

    // ---- TalkBack ----

    private void describe() {
        if (tiles.isEmpty()) return;
        CharSequence d = listener.describe(sel);
        setContentDescription(d + ", " + (sel + 1) + " of " + tiles.size());
    }

    @Override public void onInitializeAccessibilityNodeInfo(AccessibilityNodeInfo info) {
        super.onInitializeAccessibilityNodeInfo(info);
        info.setClickable(true);
        info.setLongClickable(true);
        if (sel > 0) info.addAction(AccessibilityNodeInfo.AccessibilityAction.ACTION_SCROLL_BACKWARD);
        if (sel < tiles.size() - 1) info.addAction(AccessibilityNodeInfo.AccessibilityAction.ACTION_SCROLL_FORWARD);
    }

    @Override public boolean performAccessibilityAction(int action, Bundle args) {
        if (action == AccessibilityNodeInfo.ACTION_SCROLL_FORWARD && sel < tiles.size() - 1) { choose(sel + 1, true, true); return true; }
        if (action == AccessibilityNodeInfo.ACTION_SCROLL_BACKWARD && sel > 0) { choose(sel - 1, true, true); return true; }
        if (action == AccessibilityNodeInfo.ACTION_CLICK && !tiles.isEmpty()) { listener.tap(sel); return true; }
        if (action == AccessibilityNodeInfo.ACTION_LONG_CLICK && !tiles.isEmpty()) { listener.hold(sel); return true; }
        return super.performAccessibilityAction(action, args);
    }

    @Override public CharSequence getAccessibilityClassName() { return android.widget.HorizontalScrollView.class.getName(); }
}
