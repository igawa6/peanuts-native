package dev.peanuts.ui;

import android.app.Activity;
import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.LayerDrawable;
import android.text.TextUtils;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;

import dev.peanuts.app.R;

import java.util.ArrayList;
import java.util.List;

/**
 * Square Home view (HomeViews.SQUARE):
 * Sits cleanly beneath Peanuts Native's own official Home header bar (badge, title, HomeBar capsule with
 * Find, Sort, View, Builds, FAQ, Settings and Profile) without duplicating system chrome or OS status widgets.
 * 1) Center stage: floating game title tracking the selected tile's horizontal position above an equal-sized
 *    square software row ({@link SwitchShelf}) with smooth zoom and soft drop shadow.
 * 2) Footer bar: subtle inset hairline, library counter on the left, and controller button prompts
 *    (L Filter, Y Options, X Settings, A Start) on the right.
 */
final class SwitchHome {
    private SwitchHome() {}

    /** Callbacks provided by Library so SwitchHome stays decoupled from Library's internals */
    interface Host {
        void onSettings();
        void onFilterClick();
        boolean hasFilterTabs();
    }

    /** Metadata for the selected game shown in the floating title header and footer */
    static final class Selection {
        final String title, subtitle, primaryLabel, secondLabel;
        final int subtitleColor;
        final boolean readyDot, plays;
        final Runnable primaryAction, secondAction;

        Selection(String title, String subtitle, int subtitleColor, boolean readyDot,
                  String primaryLabel, Runnable primaryAction, boolean plays,
                  String secondLabel, Runnable secondAction) {
            this.title = title;
            this.subtitle = subtitle;
            this.subtitleColor = subtitleColor;
            this.readyDot = readyDot;
            this.primaryLabel = primaryLabel;
            this.primaryAction = primaryAction;
            this.plays = plays;
            this.secondLabel = secondLabel;
            this.secondAction = secondAction;
        }
    }

    /** Handle returned to Library so it can update selection, title tracking and footer in place */
    static final class ViewHolder {
        final LinearLayout root;
        final SwitchShelf shelf;
        final FrameLayout titleBar;
        final LinearLayout titleBlock;
        final TextView titleView, subtitleView, countView;
        final View readyIcon;
        final LinearLayout footerHints;
        private final Activity a;
        private final Host host;
        private final int gameCount;
        private float lastAnchorX = -1f;
        private int cachedTitleW = -1, cachedBarW = -1;

        ViewHolder(Activity a, Host host, LinearLayout root, SwitchShelf shelf,
                   FrameLayout titleBar, LinearLayout titleBlock,
                   TextView titleView, TextView subtitleView, View readyIcon,
                   TextView countView, LinearLayout footerHints, int gameCount) {
            this.a = a;
            this.host = host;
            this.root = root;
            this.shelf = shelf;
            this.titleBar = titleBar;
            this.titleBlock = titleBlock;
            this.titleView = titleView;
            this.subtitleView = subtitleView;
            this.readyIcon = readyIcon;
            this.countView = countView;
            this.footerHints = footerHints;
            this.gameCount = gameCount;
        }

        void showSelection(Selection s, int index) {
            if (s == null) return;
            titleView.setText(s.title);
            if (s.subtitle != null && !s.subtitle.isEmpty()) {
                subtitleView.setVisibility(View.VISIBLE);
                subtitleView.setText(s.subtitle);
                subtitleView.setTextColor(s.subtitleColor == R.color.pn_accent ? SwitchAccent.color(a) : PUi.col(a, s.subtitleColor));
            } else {
                subtitleView.setVisibility(View.GONE);
            }
            readyIcon.setVisibility(s.readyDot ? View.VISIBLE : View.GONE);
            if (gameCount > 0 && index < gameCount) {
                countView.setText((index + 1) + " / " + gameCount);
            } else if (gameCount > 0) {
                countView.setText((index + 1) + " / " + shelf.count());
            } else {
                countView.setText("");
            }
            cachedTitleW = -1;
            rebuildFooter(s.primaryLabel, s.primaryAction, s.plays, s.secondLabel, s.secondAction);
            alignTitleTo(lastAnchorX);
        }

        /** Moves the floating title horizontally so it sits centered right above the selected tile, clamped to viewport edges */
        void alignTitleTo(float centerX) {
            lastAnchorX = centerX;
            int barW = titleBar.getWidth();
            if (barW <= 0 || centerX < 0f) return;
            if (cachedTitleW <= 0 || cachedBarW != barW) {
                titleBlock.measure(
                        View.MeasureSpec.makeMeasureSpec(barW, View.MeasureSpec.AT_MOST),
                        View.MeasureSpec.makeMeasureSpec(0, View.MeasureSpec.UNSPECIFIED));
                cachedTitleW = titleBlock.getMeasuredWidth();
                if (cachedTitleW <= 0) cachedTitleW = titleBlock.getWidth();
                cachedBarW = barW;
            }
            if (cachedTitleW <= 0) return;
            int margin = PUi.dp(a, 24);
            float tx = centerX - cachedTitleW / 2f;
            float maxTx = Math.max(margin, barW - margin - cachedTitleW);
            tx = Math.max(margin, Math.min(maxTx, tx));
            titleBlock.setTranslationX(tx);
        }

        /** Shows or hides the floating game title */
        void setTitleVisible(boolean visible) {
            titleBlock.setVisibility(visible ? View.VISIBLE : View.INVISIBLE);
        }

        void rebuildFooter(String primary, Runnable primaryAction, boolean plays, String second, Runnable secondAction) {
            footerHints.removeAllViews();
            if (host.hasFilterTabs()) {
                addPrompt(a, footerHints, "L", "Filter", host::onFilterClick, false);
            }
            if (second != null && secondAction != null) {
                addPrompt(a, footerHints, "Y", second, secondAction, false);
            }
            addPrompt(a, footerHints, "X", "Settings", host::onSettings, false);
            if (primary != null && primaryAction != null) {
                addPrompt(a, footerHints, "A", primary, primaryAction, plays);
            }
        }
    }

    /** Builds the modular Square Home stage (floating title + square shelf + clean footer) beneath Peanuts Native's official HomeBar */
    static ViewHolder build(Activity a, List<View> coverViews, int chosenIndex, int tileDp, boolean upright,
                            SwitchShelf.Listener shelfListener, Host host) {
        int gameCount = coverViews.size();
        int accent = SwitchAccent.color(a);
        List<View> allTiles = new ArrayList<>(coverViews);
        while (allTiles.size() < SwitchShelf.MIN_VISUAL_SLOTS) {
            allTiles.add(emptySlotTile(a));
        }

        LinearLayout root = new LinearLayout(a);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setClipChildren(false);
        root.setClipToPadding(false);

        int shelfId = View.generateViewId();

        // ---- 1. Center Stage (Floating Tracking Title + Equal-Sized Square Tile Row) ----
        LinearLayout stage = new LinearLayout(a);
        stage.setOrientation(LinearLayout.VERTICAL);
        stage.setGravity(Gravity.CENTER_VERTICAL);
        stage.setClipChildren(false);
        stage.setClipToPadding(false);

        FrameLayout titleBar = new FrameLayout(a);
        titleBar.setClipChildren(false);
        titleBar.setClipToPadding(false);

        LinearLayout titleBlock = new LinearLayout(a);
        titleBlock.setOrientation(LinearLayout.VERTICAL);
        titleBlock.setGravity(Gravity.CENTER_HORIZONTAL);

        LinearLayout titleLine = PUi.row(a);
        titleLine.setGravity(Gravity.CENTER_VERTICAL);

        ImageView readyIcon = new ImageView(a);
        Drawable cardGlyph = CoverMarks.icon(a, "cartridge", accent);
        if (cardGlyph != null) readyIcon.setImageDrawable(cardGlyph);
        readyIcon.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        readyIcon.setVisibility(View.GONE);
        LinearLayout.LayoutParams rlp = new LinearLayout.LayoutParams(PUi.dp(a, 16), PUi.dp(a, 16));
        rlp.setMarginEnd(PUi.dp(a, 6));
        titleLine.addView(readyIcon, rlp);

        TextView titleView = PUi.text(a, "", upright ? 18 : 20, R.color.pn_accent, 700);
        titleView.setTextColor(accent);
        titleView.setSingleLine(true);
        titleView.setEllipsize(TextUtils.TruncateAt.END);
        titleView.setMaxWidth(PUi.dp(a, upright ? 300 : 480));
        titleView.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        titleLine.addView(titleView, PUi.wrap());
        titleBlock.addView(titleLine, PUi.wrap());

        TextView subtitleView = PUi.text(a, "", 12, R.color.pn_text_2, 600);
        subtitleView.setSingleLine(true);
        subtitleView.setEllipsize(TextUtils.TruncateAt.END);
        subtitleView.setMaxWidth(PUi.dp(a, upright ? 300 : 480));
        subtitleView.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        LinearLayout.LayoutParams slp = PUi.wrap();
        slp.topMargin = PUi.dp(a, 2);
        titleBlock.addView(subtitleView, slp);

        titleBar.addView(titleBlock, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        LinearLayout.LayoutParams tblp = PUi.fill();
        tblp.bottomMargin = PUi.dp(a, 6);
        stage.addView(titleBar, tblp);

        SwitchShelf shelf = new SwitchShelf(a, shelfListener);
        shelf.setId(shelfId);
        // D-pad UP naturally enters Peanuts Native's official HomeBar or filter tabs; D-pad DOWN stays on the shelf
        shelf.setNextFocusDownId(shelfId);
        int tilePx = PUi.dp(a, tileDp);
        int gapPx = PUi.dp(a, upright ? 12 : 16);
        shelf.set(allTiles, Math.max(0, Math.min(allTiles.size() - 1, chosenIndex)), tilePx, gapPx);
        shelf.setFocusedByDefault(true);
        stage.addView(shelf, PUi.fill());

        root.addView(stage, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));

        // ---- 2. Bottom Footer Bar (Inset Hairline, Counter, Button Prompts) ----
        LinearLayout footer = new LinearLayout(a);
        footer.setOrientation(LinearLayout.HORIZONTAL);
        footer.setGravity(Gravity.CENTER_VERTICAL);
        footer.setMinimumHeight(PUi.dp(a, 40));
        footer.setPadding(PUi.dp(a, upright ? 4 : 8), PUi.dp(a, 6), PUi.dp(a, upright ? 4 : 8), PUi.dp(a, 4));
        footer.setBackground(footerHairline(a, 0));

        HandheldView handheld = new HandheldView(a);
        LinearLayout.LayoutParams hlp = new LinearLayout.LayoutParams(PUi.dp(a, 34), PUi.dp(a, 18));
        hlp.setMarginEnd(PUi.dp(a, 10));
        footer.addView(handheld, hlp);

        TextView countView = PUi.text(a, "", 12.5f, R.color.pn_text_2, 600);
        countView.setSingleLine(true);
        countView.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        footer.addView(countView, PUi.wrap());

        footer.addView(PUi.spacer(a));

        LinearLayout footerHints = PUi.row(a);
        footerHints.setGravity(Gravity.CENTER_VERTICAL | Gravity.END);
        footer.addView(footerHints, PUi.wrap());

        root.addView(footer, PUi.fill());

        return new ViewHolder(a, host, root, shelf, titleBar, titleBlock, titleView, subtitleView,
                readyIcon, countView, footerHints, gameCount);
    }

    /** Empty square placeholder slot: follows ThemeParts cover corner radius and adapts to light or dark theme grounds */
    private static View emptySlotTile(Context c) {
        View v = new View(c);
        boolean dark = Color.luminance(PUi.col(c, R.color.pn_bg)) < 0.5f;
        float r = ThemeParts.radius(c, ThemeParts.Part.COVER, PUi.dp(c, 10));
        int outerFill = dark ? 0xE02D2F3B : 0xEAE6E9F0;
        int outerStroke = dark ? 0xFF5A5E73 : 0xFFC2C8D4;
        int innerStroke = dark ? 0x28FFFFFF : 0x44FFFFFF;
        GradientDrawable base = PUi.round(outerFill, r, outerStroke, Math.max(1, PUi.dp(c, 1.2f)));
        GradientDrawable inner = PUi.round(Color.TRANSPARENT, Math.max(0f, r - PUi.dp(c, 2)), innerStroke, Math.max(1, PUi.dp(c, 1)));
        LayerDrawable ld = new LayerDrawable(new Drawable[] {base, inner});
        int in = PUi.dp(c, 3);
        ld.setLayerInset(1, in, in, in, in);
        v.setBackground(ld);
        return v;
    }

    /** Inset top hairline for the footer bar */
    private static Drawable footerHairline(Context c, int insetDp) {
        int col = (PUi.col(c, R.color.pn_text_2) & 0x00FFFFFF) | 0x4D000000;
        GradientDrawable line = new GradientDrawable();
        line.setColor(col);
        LayerDrawable d = new LayerDrawable(new Drawable[] {line});
        d.setLayerGravity(0, Gravity.TOP | Gravity.FILL_HORIZONTAL);
        d.setLayerHeight(0, Math.max(1, PUi.dp(c, 1)));
        int inset = PUi.dp(c, insetDp);
        d.setLayerInset(0, inset, 0, inset, 0);
        return d;
    }

    /** Adds one controller prompt glyph + label to the footer bar (also tappable by touch) */
    private static void addPrompt(Activity a, LinearLayout row, String key, String label, Runnable action, boolean heavy) {
        LinearLayout h = PUi.row(a);
        h.setGravity(Gravity.CENTER_VERTICAL);
        h.setPadding(PUi.dp(a, 9), PUi.dp(a, 4), PUi.dp(a, 9), PUi.dp(a, 4));
        int accent = SwitchAccent.borderColor(a);
        boolean lightGround = Color.luminance(PUi.col(a, R.color.pn_bg)) > 0.5f;
        TextView badge = new TextView(a);
        badge.setText(key);
        badge.setGravity(Gravity.CENTER);
        badge.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, key.length() > 1 ? 10f : 11.5f);
        badge.setTypeface(android.graphics.Typeface.DEFAULT_BOLD);
        badge.setTextColor(Color.luminance(accent) > 0.42f ? 0xFF141414 : 0xFFFFFFFF);
        GradientDrawable bg = new GradientDrawable();
        bg.setShape(GradientDrawable.OVAL);
        bg.setColor(accent);
        if (lightGround && Color.luminance(accent) > 0.55f) bg.setStroke(Math.max(1, PUi.dp(a, 1)), 0x3A000000);
        badge.setBackground(bg);
        badge.setIncludeFontPadding(false);
        badge.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        int sz = PUi.dp(a, 20);
        h.addView(badge, new LinearLayout.LayoutParams(sz, sz));
        TextView t = PUi.text(a, label, 13.5f, R.color.pn_text, 600);
        t.setSingleLine(true);
        LinearLayout.LayoutParams tl = PUi.wrap();
        tl.setMarginStart(PUi.dp(a, 6));
        h.addView(t, tl);
        h.setFocusable(false);
        h.setClickable(true);
        h.setContentDescription(label);
        h.setOnClickListener(v -> {
            Haptics.play(v, heavy ? Haptics.Word.HEAVY : Haptics.Word.CLICK);
            action.run();
        });
        row.addView(h, PUi.wrap());
    }

    /** Crisp handheld silhouette for the footer's left edge */
    private static final class HandheldView extends View {
        private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final RectF r = new RectF();

        HandheldView(Context c) {
            super(c);
            setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
        }

        @Override protected void onDraw(Canvas c) {
            float w = getWidth(), h = getHeight(), d = getResources().getDisplayMetrics().density;
            int ink = PUi.col(getContext(), R.color.pn_text);
            int bg = PUi.col(getContext(), R.color.pn_bg);
            float pad = 1.2f * d;
            float sideW = w * 0.24f;
            float screenL = sideW + 1.2f * d, screenR = w - sideW - 1.2f * d;
            float cr = h * 0.28f;

            p.setStyle(Paint.Style.FILL);
            p.setColor(ink);
            p.setAlpha(215);
            r.set(pad, pad, sideW, h - pad);
            c.drawRoundRect(r, cr, cr, p);

            r.set(w - sideW, pad, w - pad, h - pad);
            c.drawRoundRect(r, cr, cr, p);

            p.setStyle(Paint.Style.STROKE);
            p.setStrokeWidth(1.4f * d);
            r.set(screenL, pad + 0.5f * d, screenR, h - pad - 0.5f * d);
            c.drawRoundRect(r, 1.5f * d, 1.5f * d, p);

            p.setStyle(Paint.Style.FILL);
            p.setColor(bg);
            c.drawCircle((pad + sideW) / 2f, h * 0.38f, 1.5f * d, p);
            c.drawCircle(w - (pad + sideW) / 2f, h * 0.62f, 1.5f * d, p);
        }
    }
}
