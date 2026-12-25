package dev.peanuts.companion;

/**
 * OLED protection for a companion on a screen of its own (CompanionPage; Settings › Screens › OLED protection, on by default on the AYN Thor
 * ({@link #onByDefault}), off elsewhere; the in-game menu's Display tab sets it, its wait and its loops for one game). A companion page holds
 * still for minutes while a game is played on the controller, which marks an OLED panel. After the wait Settings › Screens › Black after sets
 * ({@link #MINUTES}, a minute by default) without a touch on the page the screen goes black (pure black: an OLED panel's pixels are off) and the same round
 * comes again and again, as the Persona 5 Royal companion's own OLED protection does: a short line in the centre that says how to bring the page back fades
 * in, stays and fades out, then a white ring spins ({@link #ringArc}) as many loops as Settings › Screens › Animation loops says
 * ({@link #LOOPS}, once by default), and the line comes back ({@link #cycleMs} a round). Only touches on the page count; the controller belongs to the game.
 * Each touch starts the wait over. The first tap on the black screen brings the page back and goes no further, so it presses nothing on the page.
 * <p>
 * Pure Java, times in milliseconds of one clock (SystemClock.elapsedRealtime on the device): the JVM test CompanionIdleJvmTest checks it.
 */
public final class CompanionIdle {
    /** Black after: the waits without a touch to choose from, in minutes; the first is the default */
    public static final int[] MINUTES = {1, 2, 5, 10};
    /** Animation loops: how many times the ring plays before the line comes back; the first is the default */
    public static final int[] LOOPS = {1, 2, 3, 5};
    /** The black cover's fade in */
    public static final long COVER_FADE_MS = 300L;
    /** The line's fades (in, and out) and the time it stays between them */
    public static final long TEXT_FADE_MS = 250L, TEXT_HOLD_MS = 4_000L;
    /** The ring after the line: its fades (before its first loop and after its last), one spin, and one loop of three spins. The spin is quick; the loop is
     *  longer than the line's showing, so the line, which stands still, is not lit most of the time */
    public static final long RING_FADE_MS = 250L, RING_SPIN_MS = 1_800L, RING_MS = 3 * RING_SPIN_MS;
    /** The line's whole showing, fades included */
    public static final long TEXT_MS = TEXT_FADE_MS + TEXT_HOLD_MS + TEXT_FADE_MS;
    public static final String TEXT = "OLED protection. Tap to resume.";
    /** Your own animation (Settings › Screens › Animation, OledAnimation) in place of the ring: one loop is the file played through, again until it is at
     *  least MIN_LOOP_MS (a short spinner is not a flash), and no more than MAX_LOOP_MS (a long clip is cut there, under the fade) */
    public static final long MIN_LOOP_MS = 2_000L, MAX_LOOP_MS = 30_000L;

    private long idleMs;
    private int loops;
    private long loopMs = RING_MS;   // one loop of the animation: the ring's, or your file's (loopMs)
    private long touchedAt;
    private long coveredAt = -1;

    /** The setting's default for a device (android.os.Build.MANUFACTURER and MODEL): on for the AYN Thor, whose second screen is an OLED panel that shows the
     *  companion for hours, off for any other device. Null or blank names are another device */
    public static boolean onByDefault(String maker, String model) {
        if (maker == null || model == null) return false;
        return maker.trim().equalsIgnoreCase("AYN") && model.toLowerCase(java.util.Locale.ROOT).contains("thor");
    }

    /** A stored Black after: one of {@link #MINUTES}, else the default (a value of an older or newer app) */
    public static int minutes(int stored) { return pick(MINUTES, stored); }

    /** A stored Animation loops: one of {@link #LOOPS}, else the default */
    public static int loops(int stored) { return pick(LOOPS, stored); }

    private static int pick(int[] choices, int stored) {
        for (int c : choices) if (c == stored) return c;
        return choices[0];
    }

    /** How a wait reads: "1 minute", "5 minutes" */
    public static String minutesLabel(int minutes) { return minutes + (minutes == 1 ? " minute" : " minutes"); }

    /** How a number of loops reads: "1 loop", "3 loops" */
    public static String loopsLabel(int loops) { return loops + (loops == 1 ? " loop" : " loops"); }

    /** The defaults: a minute, one loop */
    public CompanionIdle(long now) { this(now, MINUTES[0], LOOPS[0]); }

    /** minutes and loops as stored (out-of-range values become the defaults) */
    public CompanionIdle(long now, int minutes, int loops) {
        set(minutes, loops);
        touchedAt = now;
    }

    /** New choices while the page shows (the in-game menu's Display tab), as stored. True when they differ from the ones it had; the caller starts the wait over */
    public boolean set(int minutes, int loops) {
        long ms = minutes(minutes) * 60_000L;
        int n = loops(loops);
        boolean changed = ms != idleMs || n != this.loops;
        idleMs = ms;
        this.loops = n;
        return changed;
    }

    /** No touch on the page this long: the screen goes black */
    public long idleMs() { return idleMs; }

    public int loops() { return loops; }

    /** One loop of the animation: the ring's ({@link #RING_MS}) unless {@link #loopMs(long)} set your file's */
    public long loopMs() { return loopMs; }

    /** Your animation's own length (OledAnimation.Info.ms) as one loop ({@link #fileLoopMs}); 0 or less: the ring's */
    public void loopMs(long fileMs) { loopMs = fileLoopMs(fileMs); }

    /** One loop for a file that plays fileMs: played through as many times as it takes to reach {@link #MIN_LOOP_MS}, at most {@link #MAX_LOOP_MS};
     *  an unknown length (0 or less) is the ring's */
    public static long fileLoopMs(long fileMs) {
        if (fileMs <= 0) return RING_MS;
        long times = (MIN_LOOP_MS + fileMs - 1) / fileMs;
        return Math.min(MAX_LOOP_MS, fileMs * Math.max(1, times));
    }

    /** The page is shown again (its window made or started again): uncovered, and the wait starts over */
    public void reset(long now) { touchedAt = now; coveredAt = -1; }

    /** A touch on the page or on the black screen. True when it uncovered the screen: that touch goes no further */
    public boolean touched(long now) {
        touchedAt = now;
        if (coveredAt < 0) return false;
        coveredAt = -1;
        return true;
    }

    /** Called with the page's frames: covers the screen once the page has gone {@link #idleMs} without a touch. Returns whether it is covered */
    public boolean tick(long now) {
        if (coveredAt < 0 && now - touchedAt >= idleMs) coveredAt = now;
        return coveredAt >= 0;
    }

    public boolean covered() { return coveredAt >= 0; }

    /** How long the screen has been covered, -1 when it is not */
    public long coveredFor(long now) { return coveredAt < 0 ? -1 : Math.max(0, now - coveredAt); }

    /** The black cover's opacity this long after it came; without animations (the system's animator scale 0) it is black at once */
    public static float coverAlpha(long since, boolean fades) {
        if (since < 0) return 0f;
        if (!fades || since >= COVER_FADE_MS) return 1f;
        return since / (float) COVER_FADE_MS;
    }

    /** One round: the line, then the ring's loops; then the line again */
    public long cycleMs() { return TEXT_MS + loopMs * loops; }

    /** How far into its round this is, -1 before the first */
    public long phase(long since) { return since < COVER_FADE_MS ? -1 : (since - COVER_FADE_MS) % cycleMs(); }

    /** The line's opacity this long after the cover came: in, held, out, then nothing while the ring shows. Without animations it shows and goes at once */
    public float textAlpha(long since, boolean fades) {
        long t = phase(since);
        if (t < 0 || t >= TEXT_MS) return 0f;
        if (!fades) return t < TEXT_FADE_MS + TEXT_HOLD_MS ? 1f : 0f;
        return fade(t, TEXT_MS, TEXT_FADE_MS);
    }

    /** The ring's opacity: after the line, in, its loops, out. Without animations (the system's animator scale 0) there is no ring, only the line */
    public float ringAlpha(long since, boolean fades) {
        long t = phase(since) - TEXT_MS;
        if (since < COVER_FADE_MS || t < 0 || !fades) return 0f;
        return fade(t, loopMs * loops, RING_FADE_MS);
    }

    /** How long the animation has shown in its loop now (the ring's drawing's clock, {@link #ringArc}), -1 while it does not show */
    public long ringMs(long since) {
        long t = phase(since) - TEXT_MS;
        return since < COVER_FADE_MS || t < 0 ? -1 : t % loopMs;
    }

    /** The ring's arc ms into a loop, in degrees clockwise from the top: {start (its tail), sweep}; its head is at start + sweep. In the first half of a
     *  spin the head runs ahead to a full circle, in the second the tail catches up until nothing is left, both eased, while the whole ring turns once at
     *  an even speed, so it never stands still. A spin ends empty at the top, so the next one starts clean */
    public static float[] ringArc(long ms) {
        if (ms <= 0 || ms >= RING_MS) return new float[] {0f, 0f};
        float x = ms % RING_SPIN_MS / (float) RING_SPIN_MS, turn = 360f * x;
        if (x < 0.5f) return new float[] {turn, 360f * ease(2f * x)};
        float e = ease(2f * x - 1f);
        return new float[] {turn + 360f * e, 360f * (1f - e)};
    }

    /** A little slower at both ends (smoothstep) */
    static float ease(float x) {
        x = Math.max(0f, Math.min(1f, x));
        return x * x * (3f - 2f * x);
    }

    /** Opacity at t of something shown for length with a fade of fadeMs at each end */
    private static float fade(long t, long length, long fadeMs) {
        if (t < 0 || t >= length) return 0f;
        if (t < fadeMs) return t / (float) fadeMs;
        if (t > length - fadeMs) return (length - t) / (float) fadeMs;
        return 1f;
    }
}
