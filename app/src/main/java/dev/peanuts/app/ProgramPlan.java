package dev.peanuts.app;

/**
 * What the launcher may do with a game's code, kept free of Android classes so the JVM test (app/src/jvmtest) runs it: a 32-bit ARM program cannot be
 * converted by this app on the phone, so its code comes from a pack made on a computer; a fitting pack is still adopted.
 */
final class ProgramPlan {
    static final int NONE = 0;       // nothing to do
    static final int BUILD = 1;      // this app may build the code
    static final int EXTERNAL = 2;   // 32-bit ARM: take a pack made on a computer
    static final int ADOPT = 3;      // a fitting pack, no code work

    private ProgramPlan() {}

    /** A queued program n > 0 of a .nup: build it, skip it for an external pack, or nothing when it is not a candidate or already has a pack */
    static int queue(boolean ok, boolean arch32, boolean hasPack) {
        if (!ok) return NONE;
        if (arch32) return hasPack ? NONE : EXTERNAL;
        return BUILD;
    }

    /** The Prepare flow: adopt a fitting pack first, even over an older job; otherwise refuse code work that needs a computer, or start the job */
    static int prepare(boolean arch32, boolean hasUsablePack, boolean needsCode, boolean hasExistingJob) {
        if (hasUsablePack && !needsCode) return ADOPT;
        if (arch32 && (hasExistingJob || needsCode || !hasUsablePack)) return EXTERNAL;
        return BUILD;
    }
}