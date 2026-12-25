package dev.peanuts.companion;

/**
 * Your own animation for OLED protection (Settings › Screens › Animation, dev.peanuts.ui.OledAnimationUi), played in place of the ring on the companion's black
 * screen (CompanionPage). One file for every game: an animated GIF or WebP of at most {@link #MAX_BYTES}, copied into the app's own files ({@link #FILE}) so it
 * plays though the one picked is moved or deleted. Android plays it (AnimatedImageDrawable); this reads what Android does not say: how many frames it has
 * and how long one play-through lasts ({@link #read}), which sets the loop's length (CompanionIdle.fileLoopMs), and how much of a frame is lit
 * ({@link #litShare}): a mostly bright file keeps the panel's pixels on, which OLED protection is there to turn off.
 * <p>
 * Pure Java: the JVM test OledAnimationJvmTest checks it.
 */
public final class OledAnimation {
    private OledAnimation() {}

    /** The largest file taken: 10 MB */
    public static final int MAX_BYTES = 10 * 1024 * 1024;
    /** In the app's files folder (Context.getFilesDir), which the game's process reads too */
    public static final String FILE = "oled/animation";
    /** Above this share of lit pixels in its first frame Settings warns: it lights the screen OLED protection keeps dark */
    public static final float LIT_WARN = 0.25f;
    /** A pixel this bright or more (0 to 255, its luma) is lit; below it, as near black as a panel shows */
    static final int LIT_LUMA = 24;

    /** What a file is: "gif" or "webp", its frames, and one play-through in milliseconds (0 when its frames give no time) */
    public static final class Info {
        public final String format;
        public final int frames;
        public final long ms;
        Info(String format, int frames, long ms) { this.format = format; this.frames = frames; this.ms = ms; }
        /** More than one frame: it moves */
        public boolean animated() { return frames > 1; }
    }

    /** The file's format, frames and length, from its bytes; null when it is neither a GIF nor a WebP, or is cut short */
    public static Info read(byte[] b) {
        if (b == null) return null;
        try {
            if (b.length >= 13 && b[0] == 'G' && b[1] == 'I' && b[2] == 'F') return gif(b);
            if (b.length >= 12 && ascii(b, 0, "RIFF") && ascii(b, 8, "WEBP")) return webp(b);
        } catch (IndexOutOfBoundsException cut) {
            return null;
        }
        return null;
    }

    /** GIF: each image's delay from the Graphic Control Extension just before it, in hundredths of a second */
    private static Info gif(byte[] b) {
        int at = 6;
        int packed = b[at + 4] & 0xFF;
        at += 7;
        if ((packed & 0x80) != 0) at += 3 * (1 << ((packed & 7) + 1));   // the global colour table
        int frames = 0;
        long ms = 0, delay = 0;
        while (at < b.length) {
            int block = b[at++] & 0xFF;
            if (block == 0x3B) break;   // the trailer
            if (block == 0x21) {   // an extension
                int label = b[at++] & 0xFF;
                if (label == 0xF9 && (b[at] & 0xFF) >= 4) delay = ((b[at + 2] & 0xFF) | (b[at + 3] & 0xFF) << 8) * 10L;
                at = skipSubBlocks(b, at);
            } else if (block == 0x2C) {   // an image: its descriptor, its own colour table, its data
                int flags = b[at + 8] & 0xFF;
                at += 9;
                if ((flags & 0x80) != 0) at += 3 * (1 << ((flags & 7) + 1));
                at++;   // the LZW code size
                at = skipSubBlocks(b, at);
                frames++;
                ms += delay;
                delay = 0;
            } else {
                break;   // not a GIF block: what came before stands
            }
        }
        if (frames == 0) return null;
        return new Info("gif", frames, ms);
    }

    private static int skipSubBlocks(byte[] b, int at) {
        while (true) {
            int n = b[at] & 0xFF;
            at += 1 + n;
            if (n == 0) return at;
        }
    }

    /** WebP: each ANMF chunk is a frame, its duration in milliseconds (24 bits) at byte 12 of the chunk; a still WebP is one frame */
    private static Info webp(byte[] b) {
        int at = 12, frames = 0;
        long ms = 0;
        boolean still = false;
        while (at + 8 <= b.length) {
            int size = (b[at + 4] & 0xFF) | (b[at + 5] & 0xFF) << 8 | (b[at + 6] & 0xFF) << 16 | (b[at + 7] & 0xFF) << 24;
            if (size < 0) return null;
            int data = at + 8;
            if (ascii(b, at, "ANMF")) {
                frames++;
                ms += (b[data + 12] & 0xFF) | (b[data + 13] & 0xFF) << 8 | (b[data + 14] & 0xFF) << 16;
            } else if (ascii(b, at, "VP8 ") || ascii(b, at, "VP8L")) {
                still = true;
            }
            at = data + size + (size & 1);   // chunks are padded to an even size
        }
        if (frames == 0) return still ? new Info("webp", 1, 0) : null;
        return new Info("webp", frames, ms);
    }

    private static boolean ascii(byte[] b, int at, String s) {
        if (at + s.length() > b.length) return false;
        for (int i = 0; i < s.length(); i++) if (b[at + i] != s.charAt(i)) return false;
        return true;
    }

    /** The share (0 to 1) of pixels that are lit: as bright as {@link #LIT_LUMA} or more and not see-through (a clear pixel shows the black under it).
     *  argb: Bitmap.getPixels' colours */
    public static float litShare(int[] argb) {
        if (argb == null || argb.length == 0) return 0f;
        int lit = 0;
        for (int c : argb) {
            int a = c >>> 24, r = c >> 16 & 0xFF, g = c >> 8 & 0xFF, bl = c & 0xFF;
            int luma = (r * 299 + g * 587 + bl * 114) / 1000 * a / 255;
            if (luma >= LIT_LUMA) lit++;
        }
        return lit / (float) argb.length;
    }

    /** How one play-through reads: "2.4 s"; unknown: "" */
    public static String lengthLabel(long ms) {
        if (ms <= 0) return "";
        return (ms / 100) / 10 + "." + (ms / 100) % 10 + " s";
    }
}
