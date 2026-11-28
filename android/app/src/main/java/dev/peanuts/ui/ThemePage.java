package dev.peanuts.ui;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.res.Resources;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.util.Log;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;
import android.widget.GridLayout;
import android.widget.LinearLayout;
import android.widget.TextView;

import dev.nxnative.android.BananaBackgroundView;
import dev.nxnative.android.R;

/**
 * Settings › App › Look › Theme: one card per theme, each a small picture of the theme (its background and its colours). A tap or A uses the theme at
 * once and the page comes back in it; Back leaves. Settings is made again in the chosen theme when the page closes (LibrarySettings.result).
 */
public final class ThemePage extends Activity {
    public static final int REQUEST = 87;
    private static final String TAG = "PeanutsThemes", CHANGED = "changed";

    public static void open(Activity a) { a.startActivityForResult(new Intent(a, ThemePage.class), REQUEST); }

    /** Settings after a theme was chosen: made again, so every view reads the new colours */
    static void recreate(Activity a) { a.recreate(); }

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        if (getIntent().getBooleanExtra(CHANGED, false)) setResult(RESULT_OK);
        FrameLayout frame = new FrameLayout(this);
        frame.setBackgroundColor(PUi.col(this, R.color.bn_bg));
        frame.addView(new BananaBackgroundView(this), new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        setContentView(frame);
        LinearLayout content = PUi.page(this, frame, 900);
        ((View) content.getParent()).setFocusable(false);
        content.addView(PUi.header(this, PUi.back(this, v -> finish()), "Theme", "The background and the colours. Games never change.", null));
        boolean wide = getResources().getConfiguration().screenWidthDp >= 600;
        GridLayout grid = new GridLayout(this);
        grid.setColumnCount(wide ? 3 : 2);
        String now = Themes.current(this);
        View first = null;
        for (String k : Themes.ALL) {
            View card = card(k, k.equals(now));
            GridLayout.LayoutParams lp = new GridLayout.LayoutParams(GridLayout.spec(GridLayout.UNDEFINED), GridLayout.spec(GridLayout.UNDEFINED, 1f));
            lp.width = 0;
            int m = PUi.dp(this, 6);
            lp.setMargins(m, m, m, m);
            grid.addView(card, lp);
            if (k.equals(now)) first = card;
        }
        PUi.add(content, grid, 12);
        TextView hint = PUi.small(this, "A tap uses the theme at once. Classic is the app's own look.");
        PUi.add(content, hint, 12);
        if (first != null) first.setFocusedByDefault(true);
        try {   // a controller: Settings' focus frame (PadFocus, package-private)
            java.lang.reflect.Method m = Class.forName("dev.nxnative.android.PadFocus").getDeclaredMethod("watch", android.view.Window.class);
            m.setAccessible(true);
            m.invoke(null, getWindow());
        } catch (ReflectiveOperationException | RuntimeException e) { Log.w(TAG, "focus frame: " + e); }
    }

    /** A card: the theme's picture, its name, and the app's ready mark on the one in use */
    private View card(String k, boolean inUse) {
        Context c = this;
        LinearLayout card = new LinearLayout(c);
        card.setOrientation(LinearLayout.VERTICAL);
        GradientDrawable bg = new GradientDrawable();
        bg.setCornerRadius(PUi.dp(c, 16));
        bg.setColor(PUi.col(c, R.color.bn_card));
        bg.setStroke(PUi.dp(c, 1), PUi.col(c, R.color.bn_card_stroke));
        card.setBackground(bg);
        card.setClipToOutline(true);
        card.setFocusable(true);
        card.setClickable(true);
        card.setContentDescription(Themes.name(k) + (inUse ? ", in use" : ""));
        card.addView(new Preview(c, k), new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, PUi.dp(c, 104)));
        LinearLayout row = PUi.row(c);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setPadding(PUi.dp(c, 12), PUi.dp(c, 9), PUi.dp(c, 12), PUi.dp(c, 10));
        TextView name = PUi.text(c, Themes.name(k), 15, R.color.bn_text, 700);
        row.addView(name, PUi.weight());
        if (inUse) row.addView(readyMark(c), new LinearLayout.LayoutParams(PUi.dp(c, 20), PUi.dp(c, 20)));
        card.addView(row);
        TextView line = PUi.text(c, Themes.line(k), 12.5f, R.color.bn_text_2, 400);
        line.setPadding(PUi.dp(c, 12), 0, PUi.dp(c, 12), PUi.dp(c, 12));
        card.addView(line);
        card.setOnClickListener(Haptics.on(Haptics.Word.CLICK, v -> use(k)));
        return card;
    }

    /** The app's ready mark: a check in a round leaf circle */
    private static View readyMark(Context c) {
        View v = new View(c) {
            private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
            private final android.graphics.Path check = new android.graphics.Path();
            @Override protected void onDraw(Canvas cv) {
                float w = getWidth(), h = getHeight();
                p.setStyle(Paint.Style.FILL);
                p.setColor(PUi.col(c, R.color.bn_leaf));
                cv.drawCircle(w / 2, h / 2, Math.min(w, h) / 2, p);
                check.reset();
                check.moveTo(w * 0.28f, h * 0.52f);
                check.lineTo(w * 0.44f, h * 0.68f);
                check.lineTo(w * 0.73f, h * 0.36f);
                p.setStyle(Paint.Style.STROKE);
                p.setStrokeWidth(w * 0.12f);
                p.setStrokeCap(Paint.Cap.ROUND);
                p.setStrokeJoin(Paint.Join.ROUND);
                p.setColor(PUi.col(c, R.color.bn_on_leaf));
                cv.drawPath(check, p);
            }
        };
        v.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        return v;
    }

    /** Uses a theme: chosen for the app, then this page again in it, with a fade (Settings learns of it through the result) */
    private void use(String k) {
        if (k.equals(Themes.current(this))) return;
        Themes.choose(this, k);
        BottomScreen.restyle();
        Intent again = new Intent(getIntent()).putExtra(CHANGED, true).addFlags(Intent.FLAG_ACTIVITY_FORWARD_RESULT);
        startActivity(again);
        finish();
        int in = Themes.id(this, "peanuts_fade_in", "anim"), out = Themes.id(this, "peanuts_fade_out", "anim");
        overridePendingTransition(in, out);
    }

    /** A card's picture: the theme's field at the card's size, and a little of its Home (a title, three covers, a button) in its own colours */
    private static final class Preview extends View {
        private final String key;
        private final int bg, tint, text, accent, banana;
        private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Drawable peanut;

        Preview(Context c, String k) {
            super(c);
            key = k;
            Resources.Theme th = c.getResources().newTheme();
            th.setTo(c.getTheme());
            int style = Themes.id(c, "PeanutsColors." + Themes.name(k), "style");
            if (style != 0) th.applyStyle(style, true);
            Resources r = c.getResources();
            bg = r.getColor(R.color.bn_bg, th);
            tint = r.getColor(R.color.bn_tint, th);
            text = r.getColor(R.color.bn_text, th);
            accent = r.getColor(R.color.bn_accent, th);
            banana = r.getColor(R.color.bn_banana, th);
            peanut = Themes.CLASSIC.equals(k) ? c.getDrawable(R.drawable.ic_banana) : null;
            setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
        }

        @Override protected void onDraw(Canvas c) {
            int w = getWidth(), h = getHeight();
            float d = getResources().getDisplayMetrics().density, vw = w / d, vh = h / d;
            c.drawColor(bg);
            if (peanut != null) {   // Classic: a few of its peanuts, as faint as on Home (BananaBackgroundView: 40 at night, 72 by day)
                int s = Math.round(26 * d);
                int layer = c.saveLayerAlpha(0, 0, w, h, Color.luminance(bg) < 0.5f ? 40 : 72);
                for (int y = -s / 3, row = 0; y < h; y += s, row++)
                    for (int x = (row % 2) * s / 2 - s / 3; x < w; x += s) { peanut.setBounds(x, y, x + s, y + s); peanut.draw(c); }
                c.restoreToCount(layer);
            } else Backdrop.paint(c, key, 0, 0, vw, vh, vh * 0.62f, vw, vh, d, 0);
            float u = d;
            p.setColor(text);
            p.setAlpha(220);
            c.drawRoundRect(new RectF(10 * u, 10 * u, 58 * u, 16 * u), 3 * u, 3 * u, p);
            p.setAlpha(255);
            p.setColor(accent);
            c.drawRoundRect(new RectF(10 * u, 21 * u, 26 * u, 23 * u), u, u, p);
            for (int i = 0; i < 3; i++) {
                RectF r = new RectF((10 + i * 40) * u, 32 * u, (44 + i * 40) * u, 66 * u);
                p.setColor(tint);
                c.drawRoundRect(r, 7 * u, 7 * u, p);
                if (i == 0) {
                    p.setStyle(Paint.Style.STROKE);
                    p.setStrokeWidth(2 * u);
                    p.setColor(accent);
                    r.inset(-3 * u, -3 * u);
                    c.drawRoundRect(r, 9 * u, 9 * u, p);
                    p.setStyle(Paint.Style.FILL);
                }
            }
            p.setColor(banana);
            c.drawRoundRect(new RectF(w - 58 * u, h - 24 * u, w - 10 * u, h - 10 * u), 7 * u, 7 * u, p);
        }
    }
}
