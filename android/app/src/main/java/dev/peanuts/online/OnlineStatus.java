package dev.peanuts.online;

import java.util.Locale;

/**
 * PEANUTS: whether a game can start online on Nextendo Network, and why not (Play together, peanuts/docs/PLAY-TOGETHER.md, contract 2): what
 * {@link Nextendo#status} answers the frontend. Plain Java: the decision is {@link #decide} on facts Nextendo gathers, so the JVM test can check every case.
 */
public final class OnlineStatus {
    /** Why online play is not available for a start; AVAILABLE when it is */
    public enum Reason {
        AVAILABLE,
        NO_APPLICATION,       // this build has no Nextendo application (-PnxNextendoClientId): it cannot sign in
        SIGNED_OUT,
        NOT_VERIFIED,         // online play is not verified for this game
        NEEDS_UPDATE,         // verified for this game, at another version: requiredVersion
        BUILD_UNKNOWN,        // verified for this game, but the launcher does not know the installed build yet (the dump not scanned)
        APP_SUSPENDED,        // Nextendo refused this application, or the account's access to it
        DISCORD_NOT_LINKED,   // Nextendo needs a linked Discord account (and a verified e-mail address) to play online
        NO_GAME_TOKEN,        // signed in, but no game token with 4 hours left (prepare() gets one; offline until then)
    }

    /**
     * The game builds online play is verified on: title ID, the version Nextendo serves it at, main's build ID (its first 16 bytes) and the name. The host's
     * g_verified (dm/peanuts/net/pn_net.c) has the same builds and keeps every other one offline; peanuts/tests/test_online_verified.py keeps the two lists the same.
     */
    static final String[][] VERIFIED = {
        {"0100152000022000", "4.0.1", "158c0c7399aabd7bf83795c2ef3484c7", "Mario Kart 8 Deluxe"},
        {"01006F8002326000", "3.0.3", "ff1d1c05670db6021c85b624a710b963", "Animal Crossing: New Horizons"},
    };
    /** A game token with less than this left is not handed to a start (#1195: at least 4 h, else the start is offline) */
    public static final long MIN_TOKEN_MS = 4 * 3600_000L;

    public final Reason reason;
    public final String requiredVersion;   // the version online play needs (NEEDS_UPDATE, and every verified game); null for a game that is not verified
    public final String game;              // the game's name in the verified list; null when it is not there
    public final String detail;            // Nextendo's own words for a refusal, when it gave some; null otherwise

    private OnlineStatus(Reason r, String version, String game, String detail) { reason = r; requiredVersion = version; this.game = game; this.detail = detail; }

    public boolean available() { return reason == Reason.AVAILABLE; }

    /** The verified entry for a title, or null */
    static String[] verified(String titleId) {
        if (titleId == null) return null;
        for (String[] v : VERIFIED) if (v[0].equalsIgnoreCase(titleId)) return v;
        return null;
    }

    /**
     * The decision. configured: the build has a Nextendo application; signedIn: a refresh token is kept; build: main's build ID as the launcher knows it
     * (PN_BUILD_ID, 16 to 64 hex digits; null when unknown); tokenMsLeft: the kept game token's time left (0 without one); refused: the last refusal Nextendo
     * gave this account (APP_SUSPENDED, DISCORD_NOT_LINKED) since its last game token, else null, with its words in detail.
     */
    public static OnlineStatus decide(boolean configured, boolean signedIn, String titleId, String build, long tokenMsLeft, Reason refused, String detail) {
        String[] v = verified(titleId);
        String version = v == null ? null : v[1], game = v == null ? null : v[3];
        if (!configured) return new OnlineStatus(Reason.NO_APPLICATION, version, game, null);
        if (!signedIn) return new OnlineStatus(Reason.SIGNED_OUT, version, game, null);
        if (v == null) return new OnlineStatus(Reason.NOT_VERIFIED, null, null, null);
        String b = build == null ? "" : build.trim().toLowerCase(Locale.ROOT);
        if (b.length() < 16) return new OnlineStatus(Reason.BUILD_UNKNOWN, version, game, null);
        if (!(b.length() >= 32 ? b.startsWith(v[2]) : v[2].startsWith(b))) return new OnlineStatus(Reason.NEEDS_UPDATE, version, game, null);
        if (refused == Reason.APP_SUSPENDED || refused == Reason.DISCORD_NOT_LINKED) return new OnlineStatus(refused, version, game, detail);
        if (tokenMsLeft < MIN_TOKEN_MS) return new OnlineStatus(Reason.NO_GAME_TOKEN, version, game, detail);
        return new OnlineStatus(Reason.AVAILABLE, version, game, null);
    }

    /** What a refusal of /api/nex-token (HTTP status and Nextendo's error words) means for the status: APP_SUSPENDED, DISCORD_NOT_LINKED, or null for any other */
    static Reason refusal(int http, String words) {
        String w = words == null ? "" : words.toLowerCase(Locale.ROOT);
        if (w.contains("discord") || w.contains("e-mail") || w.contains("email") || w.contains("dev_conditions")) return Reason.DISCORD_NOT_LINKED;
        if (w.contains("suspend") || w.contains("banned") || w.contains("disabled") || w.contains("revoked") || w.contains("application")) return Reason.APP_SUSPENDED;
        return null;
    }

    @Override public String toString() {
        return reason + (requiredVersion != null ? " (needs " + requiredVersion + ")" : "") + (detail != null ? ": " + detail : "");
    }
}
