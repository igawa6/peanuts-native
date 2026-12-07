package dev.peanuts.ui;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.drawable.GradientDrawable;
import android.widget.ImageView;
import dev.nxnative.android.BuildConfig;

/** Vault Native presentation only; leave the inherited runtime and storage identity intact. */
public final class VaultStyle {
    private VaultStyle() {}
    public static boolean active() { return "dev.nxnative.android.peanutsbl2".equals(BuildConfig.APPLICATION_ID); }

    public static String buildName(String upstream) {
        return active() && upstream.startsWith("peanuts-native-")
                ? "Vault Native " + upstream.substring("peanuts-native-".length()) : upstream;
    }

    public static boolean badge(Context c, ImageView image) {
        if (!active()) return false;
        int id = c.getResources().getIdentifier("vault_logo", "drawable", c.getPackageName());
        if (id == 0) return false;
        image.setImageDrawable(c.getDrawable(id));
        image.setBackground(null);
        image.setScaleType(ImageView.ScaleType.FIT_CENTER);
        return true;
    }

    public static void panel(GradientDrawable g, int fill, float radiusPx) {
        if (!active() || fill != 0xff1e4f7a) return;
        g.setColors(new int[] {0xff286894, 0xff1e4f7a, 0xff173d60});
        g.setOrientation(GradientDrawable.Orientation.TOP_BOTTOM);
        g.setCornerRadius(radiusPx * 0.26f);
    }

    /** A still, faint Vault stencil: no animation or game rendering work. */
    public static void backdrop(Canvas c, float ox, float oy, float vw, float vh) {
        Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        p.setColor(0xff171b22);
        c.drawRect(ox, oy, ox + vw, oy + vh, p);
        p.setColor(0x175ba8df);
        p.setStyle(Paint.Style.STROKE);
        p.setStrokeWidth(2.4f);
        p.setStrokeCap(Paint.Cap.ROUND);
        p.setStrokeJoin(Paint.Join.ROUND);
        Path mark = new Path();
        mark.moveTo(-10, 10); mark.lineTo(0, -13); mark.lineTo(10, 10);
        int row0 = (int)Math.floor(oy / 80) - 1;
        int row1 = (int)Math.ceil((oy + vh) / 80) + 1;
        int col0 = (int)Math.floor(ox / 88) - 1;
        int col1 = (int)Math.ceil((ox + vw) / 88) + 1;
        for (int row = row0; row <= row1; row++) {
            for (int col = col0; col <= col1; col++) {
                c.save();
                c.translate(col * 88 + ((row & 1) != 0 ? 44 : 0), row * 80);
                c.rotate(((row + col) & 1) == 0 ? -16 : 12);
                c.drawCircle(0, 0, 16, p);
                c.drawPath(mark, p);
                c.restore();
            }
        }
    }
}
