package dev.peanuts.ui;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapShader;
import android.graphics.BlurMaskFilter;
import android.graphics.Canvas;
import android.graphics.LinearGradient;
import android.graphics.Matrix;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RadialGradient;
import android.graphics.RectF;
import android.graphics.Shader;
import android.os.SystemClock;
import android.view.View;
import android.view.animation.AnimationUtils;

import dev.peanuts.PeanutsPrefs;

import java.util.Random;

/**
 * The themes' backgrounds, drawn by Banana's BananaBackgroundView (three PEANUTS lines: {@link #draw}, {@link #moves}, {@link #taps}), so every place
 * that shows the peanut field shows the theme's instead without being touched. Classic answers draw false and the peanuts draw as before.
 * One field over both screens: the view finds its place in BackgroundFlow's field (on one screen the view is the field). Everything is in dp of
 * that field. Still themes draw once per layout; Aurora and Horizon's stars move with the view's own frames, and stand still under reduced motion.
 * Game art (GameArt) and Custom (CustomTheme) draw pictures and ask the views to draw again when the picture changes.
 */
public final class Backdrop {
    private Backdrop() {}

    /** Horizon over two screens: the horizon a little above the top screen's lower edge, so its sun and first ridge show there whole, not cut by the edge */
    private static final float HORIZON_ON_TOP = 0.85f;

    /** The views that drew a theme's background, drawn again when Game art's or Custom's picture changes ({@link #redraw}) */
    private static final java.util.Set<View> SHOWN = java.util.Collections.newSetFromMap(new java.util.WeakHashMap<>());

    /** BananaBackgroundView.onDraw's first line: true when the theme drew the background (then the peanuts are not drawn) */
    public static boolean draw(View v, Canvas c) {
        String k = Themes.current(v.getContext());
        if (Themes.CLASSIC.equals(k)) return false;
        SHOWN.add(v);
        int w = v.getWidth(), h = v.getHeight();
        if (w == 0 || h == 0) return true;
        float d = v.getResources().getDisplayMetrics().density;
        float[] f = BackgroundFlow.place(v);
        float ox = 0, oy = 0, fw = w / d, fh = h / d, hz = fh * 0.56f;
        if (f != null) { ox = f[0]; oy = f[1]; fw = f[2]; fh = f[3]; hz = f[4] * HORIZON_ON_TOP; }
        paint(c, v.getContext(), k, ox, oy, fw, fh, hz, w / d, h / d, d, AnimationUtils.currentAnimationTimeMillis() / 1000.0);
        return true;
    }

    /** A view that draws a theme's field itself (the Theme page's previews): drawn again with the others ({@link #redraw}) */
    static void watch(View v) { SHOWN.add(v); }

    private static final android.os.Handler MAIN = new android.os.Handler(android.os.Looper.getMainLooper());

    /** Every view showing a theme's background draws again (Game art's picture or one of Custom's settings changed); from any thread */
    static void redraw() {
        if (android.os.Looper.myLooper() != android.os.Looper.getMainLooper()) { MAIN.post(Backdrop::redraw); return; }
        for (View v : SHOWN) v.invalidate();
    }

    /** One theme's field, its part at (ox, oy) of vw x vh dp, on a canvas in pixels of density d (the Theme page's previews draw it too) */
    static void paint(Canvas c, Context ctx, String k, float ox, float oy, float fw, float fh, float hz, float vw, float vh, float d, double t) {
        c.save();
        c.scale(d, d);
        c.translate(-ox, -oy);
        switch (k) {
            case Themes.AURORA: aurora(c, fw, fh, t); break;
            case Themes.CONTOURS: contours(c, fw, fh); break;
            case Themes.HORIZON: horizon(c, fw, fh, hz, t); break;
            case Themes.PAPER: paper(c, ox, oy, vw, vh, d); break;
            case Themes.BLACK: FILL.setColor(0xFF000000); c.drawRect(ox, oy, ox + vw, oy + vh, FILL); break;
            case Themes.MONO: mono(c, ox, oy, fh, vw, vh, d); break;
            case Themes.FROST: frost(c, fw, fh, t); break;
            case Themes.IRIDESCENT: iridescent(c, fw, fh, t); break;
            case Themes.GAMEART: GameArt.paint(c, ctx, fw, fh); break;
            case Themes.CUSTOM: CustomTheme.paint(c, ctx, ox, oy, fw, fh, vw, vh); break;
            default: break;
        }
        c.restore();
    }

    /** The shapes made for a field's size (the bands, the rings, the ridges, the gradients), kept for the last few sizes: the page and its previews */
    private static final java.util.LinkedHashMap<String, Object> MADE = new java.util.LinkedHashMap<String, Object>(16, 0.75f, true) {
        @Override protected boolean removeEldestEntry(java.util.Map.Entry<String, Object> e) { return size() > 24; }
    };

    @SuppressWarnings("unchecked")
    private static <T> T made(String what, float a, float b, float c2, java.util.function.Supplier<T> make) {
        String key = what + ':' + a + 'x' + b + 'x' + c2;
        Object o = MADE.get(key);
        if (o == null) { o = make.get(); MADE.put(key, o); }
        return (T) o;
    }

    /** BananaBackgroundView.running(): whether the background animates. Classic's drift and the moving themes stop under reduced motion */
    public static boolean moves(View v) {
        Context c = v.getContext();
        String k = Themes.current(c);
        if (Themes.GAMEART.equals(k)) return GameArt.fading();
        if (!(Themes.CLASSIC.equals(k) || Themes.AURORA.equals(k) || Themes.HORIZON.equals(k) || Themes.FROST.equals(k) || Themes.IRIDESCENT.equals(k))) return false;
        return !reduced(c);
    }

    /** BananaBackgroundView.popAt's first line: only Classic's peanuts crack on a tap (Peanuts cracked counts them) */
    public static boolean taps(View v) { return Themes.CLASSIC.equals(Themes.current(v.getContext())); }

    private static long strainedAt;
    private static boolean strained;

    /** The app's Motion: Reduced, battery saver, heat or a screen reader (asked at most every 2 s: running() asks on every frame) */
    static boolean reduced(Context c) {
        if (PeanutsPrefs.motionReduced(c)) return true;
        long now = SystemClock.uptimeMillis();
        if (now - strainedAt > 2000) { strained = Haptics.strained(c); strainedAt = now; }
        return strained;
    }

    private static final Paint FILL = new Paint(Paint.ANTI_ALIAS_FLAG), LINE = new Paint(Paint.ANTI_ALIAS_FLAG), BITMAP = new Paint(Paint.FILTER_BITMAP_FLAG);
    static { LINE.setStyle(Paint.Style.STROKE); LINE.setStrokeCap(Paint.Cap.ROUND); }

    // ---- Aurora: bands of light that move across the field, and still stars ----

    private static final float[][] STARS = stars(30, 11, 0.62f);

    private static void aurora(Canvas c, float fw, float fh, double t) {
        FILL.setShader(made("aurora-sky", fw, fh, 0, () -> new LinearGradient(0, 0, 0, fh, new int[] {0xFF0B1C27, 0xFF071219, 0xFF040B10}, new float[] {0, 0.5f, 1}, Shader.TileMode.CLAMP)));
        c.drawRect(0, 0, fw, fh, FILL);
        FILL.setShader(null);
        Bitmap bands = made("aurora-bands", fw, fh, 0, () -> auroraBands(fw, fh));
        BitmapShader tiles = made("aurora-tiles", fw, fh, 0, () -> new BitmapShader(bands, Shader.TileMode.REPEAT, Shader.TileMode.CLAMP));
        float shift = (float) ((t / 60.0) % 1.0) * fw, sway = (float) (6 * Math.sin(t * 2 * Math.PI / 45));
        BANDS_AT.setScale(fw / bands.getWidth(), fh / bands.getHeight());
        BANDS_AT.postTranslate(-shift, sway);
        tiles.setLocalMatrix(BANDS_AT);   // repeated by the shader, so the filtering wraps too: no seam where the bands meet themselves
        BITMAP.setShader(tiles);
        c.drawRect(0, 0, fw, fh, BITMAP);
        BITMAP.setShader(null);
        FILL.setColor(0xFFD8ECFF);
        for (float[] s : STARS) { FILL.setAlpha((int) (s[3] * 255)); c.drawCircle(s[0] * fw, s[1] * fh, s[2], FILL); }
        FILL.setAlpha(255);
    }

    private static final Matrix BANDS_AT = new Matrix();

    /** The bands, blurred once at half a pixel per dp; seamless across the field's width, so they can wrap */
    private static Bitmap auroraBands(float fw, float fh) {
        float q = 0.5f;
        Bitmap b = Bitmap.createBitmap(Math.max(1, Math.round(fw * q)), Math.max(1, Math.round(fh * q)), Bitmap.Config.ARGB_8888);
        Canvas c = new Canvas(b);
        c.scale(q, q);
        Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        p.setStyle(Paint.Style.STROKE);
        p.setStrokeCap(Paint.Cap.ROUND);
        p.setMaskFilter(new BlurMaskFilter(22, BlurMaskFilter.Blur.NORMAL));
        float s = fh / 822f;
        band(c, p, fw, 110 * s, 34 * s, 0.4, 0xFF7B5CE0, 0.36f, 44 * s);
        band(c, p, fw, 200 * s, 46 * s, 1.7, 0xFF2BD49A, 0.42f, 74 * s);
        band(c, p, fw, 305 * s, 40 * s, 3.1, 0xFF17AFC0, 0.28f, 52 * s);
        band(c, p, fw, 545 * s, 36 * s, 0.9, 0xFF2BD49A, 0.14f, 70 * s);
        band(c, p, fw, 690 * s, 28 * s, 2.4, 0xFF7B5CE0, 0.12f, 50 * s);
        return b;
    }

    private static void band(Canvas c, Paint p, float fw, float y, float amp, double phase, int color, float alpha, float width) {
        Path path = new Path();
        for (int i = -64; i <= 128; i++) {   // three widths: the blur at each edge sees the band that wraps in there
            float x = fw * i / 64f;
            double a = 2 * Math.PI * i / 64.0;
            float yy = y + (float) (amp * Math.sin(a + phase) + amp * 0.4 * Math.sin(2 * a + phase * 1.7));
            if (i == -64) path.moveTo(x, yy); else path.lineTo(x, yy);
        }
        p.setColor(color);
        p.setAlpha(Math.round(alpha * 255));
        p.setStrokeWidth(width);
        c.drawPath(path, p);
    }

    // ---- Contours: the rings of one hill, its peak in the field's middle (on the hinge on a Thor) ----

    private static void contours(Canvas c, float fw, float fh) {
        Path[] rings = made("rings", fw, fh, 0, () -> rings(fw, fh));
        for (int i = 0; i < rings.length; i++) {
            boolean index = i % 5 == 4;
            LINE.setColor(index ? 0xFF35434B : 0xFF263037);
            LINE.setStrokeWidth(index ? 1.8f : 1.3f);
            c.drawPath(rings[i], LINE);
        }
    }

    private static Path[] rings(float fw, float fh) {
        Path blob = new Path();
        blob.moveTo(100, 0);
        blob.cubicTo(100, 48, 66, 98, 12, 102);
        blob.cubicTo(-44, 106, -98, 66, -104, 12);
        blob.cubicTo(-110, -46, -74, -96, -20, -104);
        blob.cubicTo(38, -112, 100, -58, 100, 0);
        blob.close();
        float sc = (float) Math.hypot(fw, fh) / 1100f, cx = fw * 0.52f, cy = fh * 0.572f;
        Path[] out = new Path[18];
        Matrix m = new Matrix();
        for (int i = 0; i < out.length; i++) {
            m.reset();
            m.postScale((0.30f + 0.34f * i) * sc, (0.30f + 0.34f * i) * sc);
            m.postRotate(6 * i);
            m.postTranslate(cx - 2 * i * sc, cy - 2 * i * sc);
            out[i] = new Path();
            blob.transform(m, out[i]);
        }
        return out;
    }

    // ---- Horizon: the sky on the first screen, hills on the second, the sun on the hinge; small stars drift slowly ----

    private static final float[][] HSTARS = stars(40, 23, 0.72f);
    private static final int[] HILLS = {0xFF3A2140, 0xFF2A1631, 0xFF1F1026, 0xFF170C1D};

    private static void horizon(Canvas c, float fw, float fh, float hz, double t) {
        float s = fw / 731f;
        FILL.setShader(made("sky", fw, hz, 0, () -> new LinearGradient(0, 0, 0, hz, new int[] {0xFF140C26, 0xFF2C1740, 0xFF4B2247, 0xFF62304B}, new float[] {0, 0.55f, 0.85f, 1}, Shader.TileMode.CLAMP)));
        c.drawRect(0, 0, fw, hz + 2, FILL);
        FILL.setShader(made("glow", fw, hz, 0, () -> new RadialGradient(fw * 0.74f, hz, 210 * s, 0x4DFF9A5C, 0x00FF9A5C, Shader.TileMode.CLAMP)));
        c.drawRect(0, hz - 210 * s, fw, hz + 210 * s, FILL);
        FILL.setShader(null);
        FILL.setColor(0xFFF4E4F0);
        for (int i = 0; i < HSTARS.length; i++) {
            float[] st = HSTARS[i];
            float x = (float) ((st[0] * fw + t * 2.2) % fw), y = st[1] * hz;
            FILL.setAlpha((int) (255 * st[3] * (0.75 + 0.25 * Math.sin(t * 0.7 + i))));
            c.drawCircle(x, y, st[2] * 0.8f, FILL);
        }
        FILL.setAlpha(255);
        FILL.setColor(0xEBFFB36B);
        c.drawCircle(fw * 0.74f, hz + 1, 30 * s, FILL);
        Path[] hills = made("hills", fw, fh, hz, () -> hills(fw, fh, hz));
        FILL.setColor(0xFF150B1B);
        c.drawRect(0, hz + 19 * s, fw, Math.max(fh, hz + 20), FILL);
        for (int i = 0; i < hills.length; i++) { FILL.setColor(HILLS[i]); c.drawPath(hills[i], FILL); }
    }

    /** Four ridges, drawn for a 731 dp wide field whose horizon is at 411 dp, stretched to this field */
    private static Path[] hills(float fw, float fh, float hz) {
        float[][] tops = {
            {-200, 432, 0, 418, 80, 404, 170, 412, 260, 420, 330, 428, 420, 414, 510, 400, 600, 397, 700, 408, 760, 414, 800, 420, 931, 416},
            {-200, 500, 40, 470, 140, 462, 260, 486, 360, 503, 450, 520, 560, 492, 640, 472, 720, 458, 800, 470, 860, 474, 900, 476, 931, 476},
            {-200, 610, 60, 580, 200, 600, 320, 590, 420, 575, 520, 560, 640, 590, 710, 605, 780, 620, 860, 610, 900, 604, 920, 601, 931, 600},
            {-200, 722, 100, 700, 250, 730, 400, 712, 520, 701, 650, 690, 800, 703, 860, 708, 900, 712, 920, 714, 931, 715, 931, 715, 931, 715}};
        float sx = fw / 731f, below = Math.max(1, fh - hz) / 411f;
        Path[] out = new Path[tops.length];
        for (int i = 0; i < tops.length; i++) {
            float[] p = tops[i];
            Path path = new Path();
            path.moveTo(p[0] * sx, hz + (p[1] - 411) * below);
            for (int j = 2; j + 5 < p.length; j += 6)
                path.cubicTo(p[j] * sx, hz + (p[j + 1] - 411) * below, p[j + 2] * sx, hz + (p[j + 3] - 411) * below, p[j + 4] * sx, hz + (p[j + 5] - 411) * below);
            path.lineTo(931 * sx, hz + 700 * below);
            path.lineTo(-200 * sx, hz + 700 * below);
            path.close();
            out[i] = path;
        }
        return out;
    }

    // ---- Paper: a faint dot every 22 dp, one grid over both screens ----

    private static void paper(Canvas c, float ox, float oy, float vw, float vh, float d) {
        FILL.setShader(made("dots", d, 0, 0, () -> {
            int px = Math.max(1, Math.round(22 * d));
            Bitmap tile = Bitmap.createBitmap(px, px, Bitmap.Config.ARGB_8888);
            Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
            p.setColor(0xFFCFC5B3);
            new Canvas(tile).drawCircle(px / 2f, px / 2f, 1.1f * d, p);
            BitmapShader dots = new BitmapShader(tile, Shader.TileMode.REPEAT, Shader.TileMode.REPEAT);
            Matrix m = new Matrix();
            m.setScale(1 / d, 1 / d);
            dots.setLocalMatrix(m);
            return dots;
        }));
        c.drawRect(ox, oy, ox + vw, oy + vh, FILL);
        FILL.setShader(null);
    }

    // ---- Monochrome: a grey that darkens toward the bottom of the field, and a fine still grain ----

    private static void mono(Canvas c, float ox, float oy, float fh, float vw, float vh, float d) {
        FILL.setShader(made("mono", fh, 0, 0, () -> new LinearGradient(0, 0, 0, fh, 0xFF1A1A1A, 0xFF0B0B0B, Shader.TileMode.CLAMP)));
        c.drawRect(ox, oy, ox + vw, oy + vh, FILL);
        FILL.setShader(made("grain", d, 0, 0, () -> {
            int px = Math.max(1, Math.round(96 * d));
            Bitmap tile = Bitmap.createBitmap(px, px, Bitmap.Config.ARGB_8888);
            Random r = new Random(5);
            int[] grain = new int[px * px];
            for (int i = 0; i < grain.length; i++) grain[i] = (r.nextInt(14) << 24) | (r.nextBoolean() ? 0xFFFFFF : 0x000000);
            tile.setPixels(grain, 0, px, 0, 0, px, px);
            BitmapShader s = new BitmapShader(tile, Shader.TileMode.REPEAT, Shader.TileMode.REPEAT);
            Matrix m = new Matrix();
            m.setScale(1 / d, 1 / d);
            s.setLocalMatrix(m);
            return s;
        }));
        c.drawRect(ox, oy, ox + vw, oy + vh, FILL);
        FILL.setShader(null);
    }

    // ---- Liquid frost: pale ice, and soft light shapes that flow slowly over the whole field ----

    /** Each shape: its colour at the middle, where it circles (centre x, y and reach x, y as parts of the field), its two periods in s, its radius as a part */
    private static final float[][] FLOWS = {
            {0.28f, 0.22f, 0.20f, 0.12f, 61, 47, 0.55f}, {0.74f, 0.38f, 0.18f, 0.16f, 53, 71, 0.48f}, {0.40f, 0.66f, 0.22f, 0.14f, 67, 43, 0.50f},
            {0.78f, 0.80f, 0.16f, 0.10f, 49, 59, 0.42f}, {0.18f, 0.88f, 0.14f, 0.08f, 73, 37, 0.40f}};
    private static final int[] FLOW_COLOURS = {0xCCFFFFFF, 0x99C2DDF2, 0x8CD9D3F2, 0x8CCDEDE5, 0xB3FFFFFF};
    private static final Matrix AT = new Matrix();

    private static void frost(Canvas c, float fw, float fh, double t) {
        FILL.setShader(made("frost", fw, fh, 0, () -> new LinearGradient(0, 0, fw * 0.4f, fh, new int[] {0xFFF0F5FA, 0xFFDCE7F0, 0xFFE3E1F1}, null, Shader.TileMode.CLAMP)));
        c.drawRect(0, 0, fw, fh, FILL);
        float side = Math.min(fw, fh);
        for (int i = 0; i < FLOWS.length; i++) {
            float[] f = FLOWS[i];
            float x = fw * (f[0] + f[2] * (float) Math.sin(2 * Math.PI * t / f[4] + i)), y = fh * (f[1] + f[3] * (float) Math.cos(2 * Math.PI * t / f[5] + 1.3 * i));
            float r = side * f[6];
            int col = FLOW_COLOURS[i];
            RadialGradient g = made("flow" + i, 0, 0, 0, () -> new RadialGradient(0, 0, 1, new int[] {col, col & 0x66FFFFFF, col & 0x00FFFFFF}, new float[] {0, 0.55f, 1}, Shader.TileMode.CLAMP));
            AT.setScale(r, r);
            AT.postTranslate(x, y);
            g.setLocalMatrix(AT);
            FILL.setShader(g);
            c.drawCircle(x, y, r, FILL);
        }
        FILL.setShader(null);
    }

    // ---- Iridescent: bands of a soap bubble's colours drifting across a night field, faint enough that quiet text stays readable on them ----

    private static final Matrix SHEEN_AT = new Matrix();

    private static void iridescent(Canvas c, float fw, float fh, double t) {
        FILL.setColor(0xFF0E0B16);
        c.drawRect(0, 0, fw, fh, FILL);
        LinearGradient sheen = made("sheen", fw, fh, 0, () -> new LinearGradient(0, 0, fw * 0.9f, fh * 0.5f,
                new int[] {0x00F0A8E8, 0x40F0A8E8, 0x40B9A4FF, 0x408FE3E0, 0x40C6F0A8, 0x00C6F0A8}, null, Shader.TileMode.MIRROR));
        float along = (float) ((t / 70.0) % 2.0) * fw * 0.9f;
        SHEEN_AT.setRotate((float) (6 * Math.sin(t * 2 * Math.PI / 90)), fw / 2, fh / 2);
        SHEEN_AT.preTranslate(along, along * 0.55f);
        sheen.setLocalMatrix(SHEEN_AT);
        FILL.setShader(sheen);
        c.drawRect(0, 0, fw, fh, FILL);
        FILL.setShader(made("sheen-glow", fw, fh, 0, () -> new RadialGradient(fw * 0.5f, fh * 0.42f, Math.max(fw, fh) * 0.7f, 0x00000000, 0x660E0B16, Shader.TileMode.CLAMP)));
        c.drawRect(0, 0, fw, fh, FILL);
        FILL.setShader(null);
    }

    /** n stars: {x, y as parts of the field (y up to maxY), radius dp, alpha}, the same every time */
    private static float[][] stars(int n, long seed, float maxY) {
        Random r = new Random(seed);
        float[][] out = new float[n][];
        for (int i = 0; i < n; i++)
            out[i] = new float[] {r.nextFloat(), r.nextFloat() * maxY, 0.6f + r.nextFloat() * 0.7f, 0.4f + r.nextFloat() * 0.45f};
        return out;
    }
}
