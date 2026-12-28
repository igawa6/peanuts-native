package dev.peanuts.companion;

import java.io.ByteArrayOutputStream;

/** OledAnimation on the JVM: GIF and WebP frames and lengths from their bytes, files it refuses, and the lit share of a frame */
public final class OledAnimationJvmTest {
    private static int n;
    private static void eq(Object want, Object got) {
        n++;
        if (want == null ? got != null : !want.equals(got)) throw new AssertionError("want " + want + ", got " + got);
    }
    private static void yes(boolean b, String what) { n++; if (!b) throw new AssertionError(what); }

    /** A GIF of frames with these delays (hundredths of a second; -1: no Graphic Control Extension), a global colour table and a NETSCAPE loop block */
    static byte[] gif(int... delays) {
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        o.writeBytes("GIF89a".getBytes());
        o.writeBytes(new byte[] {2, 0, 2, 0, (byte) 0x80, 0, 0});   // 2 x 2, a global table of 2 colours
        o.writeBytes(new byte[] {0, 0, 0, (byte) 255, (byte) 255, (byte) 255});
        o.writeBytes(new byte[] {0x21, (byte) 0xFF, 11});
        o.writeBytes("NETSCAPE2.0".getBytes());
        o.writeBytes(new byte[] {3, 1, 0, 0, 0});
        for (int d : delays) {
            if (d >= 0) o.writeBytes(new byte[] {0x21, (byte) 0xF9, 4, 0, (byte) (d & 0xFF), (byte) (d >> 8), 0, 0});
            o.writeBytes(new byte[] {0x2C, 0, 0, 0, 0, 2, 0, 2, 0, (byte) 0x80});   // a local colour table of 2 too
            o.writeBytes(new byte[] {0, 0, 0, 1, 1, 1});
            o.writeBytes(new byte[] {2, 2, 0x4C, 0x01, 0});
        }
        o.write(0x3B);
        return o.toByteArray();
    }

    /** An animated WebP of frames with these durations (ms); each ANMF chunk an odd size, so its padding byte is read past */
    static byte[] webp(int... durations) {
        ByteArrayOutputStream body = new ByteArrayOutputStream();
        body.writeBytes("WEBP".getBytes());
        chunk(body, "VP8X", new byte[10]);
        chunk(body, "ANIM", new byte[6]);
        for (int d : durations) {
            byte[] f = new byte[17];
            f[12] = (byte) (d & 0xFF); f[13] = (byte) (d >> 8 & 0xFF); f[14] = (byte) (d >> 16 & 0xFF);
            chunk(body, "ANMF", f);
        }
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        o.writeBytes("RIFF".getBytes());
        le(o, body.size());
        o.writeBytes(body.toByteArray());
        return o.toByteArray();
    }
    private static void chunk(ByteArrayOutputStream o, String id, byte[] data) {
        o.writeBytes(id.getBytes());
        le(o, data.length);
        o.writeBytes(data);
        if ((data.length & 1) != 0) o.write(0);
    }
    private static void le(ByteArrayOutputStream o, int v) { o.write(v); o.write(v >> 8); o.write(v >> 16); o.write(v >> 24); }

    public static void main(String[] a) {
        OledAnimation.Info g = OledAnimation.read(gif(10, 20, 30));
        eq("gif", g.format);
        eq(3, g.frames);
        eq(600L, g.ms);
        yes(g.animated(), "three frames move");
        eq(0L, OledAnimation.read(gif(-1, -1)).ms);   // no delays: no time (the ring's loop then)
        eq(2, OledAnimation.read(gif(-1, -1)).frames);
        yes(!OledAnimation.read(gif(5)).animated(), "one frame is a still picture");
        byte[] cut = gif(10, 20);
        eq(null, OledAnimation.read(java.util.Arrays.copyOf(cut, cut.length - 12)) == null ? null : "read");   // cut short in its last frame: refused, no crash

        OledAnimation.Info w = OledAnimation.read(webp(100, 250, 40));
        eq("webp", w.format);
        eq(3, w.frames);
        eq(390L, w.ms);
        ByteArrayOutputStream still = new ByteArrayOutputStream();
        still.writeBytes("RIFF".getBytes()); le(still, 4 + 8 + 10); still.writeBytes("WEBP".getBytes()); chunk(still, "VP8 ", new byte[10]);
        eq(1, OledAnimation.read(still.toByteArray()).frames);   // a still WebP

        eq(null, OledAnimation.read("\u0089PNG\r\n\u001a\n0000000000".getBytes(java.nio.charset.StandardCharsets.ISO_8859_1)));   // not a GIF or WebP
        eq(null, OledAnimation.read(new byte[0]));
        eq(null, OledAnimation.read(null));
        eq(10 * 1024 * 1024, OledAnimation.MAX_BYTES);

        int black = 0xFF000000, white = 0xFFFFFFFF, clearWhite = 0x00FFFFFF, dim = 0xFF101010;
        eq(0f, OledAnimation.litShare(new int[] {black, black, black, black}));
        eq(1f, OledAnimation.litShare(new int[] {white, white}));
        eq(0f, OledAnimation.litShare(new int[] {clearWhite, dim}));   // see-through shows the black under it; near black is not lit
        eq(0.25f, OledAnimation.litShare(new int[] {white, black, black, black}));
        eq(0f, OledAnimation.litShare(new int[0]));
        yes(OledAnimation.litShare(new int[] {white, white, black, black}) > OledAnimation.LIT_WARN, "half bright warns");
        yes(!(OledAnimation.litShare(new int[] {white, black, black, black, black}) > OledAnimation.LIT_WARN), "a fifth does not");

        eq("2.4 s", OledAnimation.lengthLabel(2_450));
        eq("0.6 s", OledAnimation.lengthLabel(600));
        eq("", OledAnimation.lengthLabel(0));
        System.out.println("ok " + n);
    }
}
