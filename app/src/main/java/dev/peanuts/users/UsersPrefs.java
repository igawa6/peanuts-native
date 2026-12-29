package dev.peanuts.users;

import android.content.Context;
import android.content.SharedPreferences;
import java.util.Map;

/** Settings › Users' own preferences: the "Who's playing?" setting, and for each game the user who played it last and its "Always X for this game" */
public final class UsersPrefs {
    private static final String ALWAYS_PREFIX = "always_";

    private UsersPrefs() {}

    static SharedPreferences of(Context c) { return c.getSharedPreferences("peanuts_users", Context.MODE_PRIVATE); }

    /** Off until the player turns it on in Settings › Users: a prompt nobody chose would stop frontend and shortcut starts for anyone with two users */
    public static int whoMode(Context c) { return of(c).getInt("who_plays", WhoPlays.DONT_ASK); }
    public static void whoMode(Context c, int mode) { of(c).edit().putInt("who_plays", mode).apply(); }

    /** Who played the game last; null if nobody yet */
    public static String last(Context c, String titleId) { return of(c).getString("last_" + titleId, null); }
    public static void last(Context c, String titleId, String uid) { of(c).edit().putString("last_" + titleId, uid).apply(); }

    /** The game's "Always X" user; null when it asks */
    public static String always(Context c, String titleId) { return of(c).getString(ALWAYS_PREFIX + titleId, null); }
    public static void always(Context c, String titleId, String uid) {
        SharedPreferences.Editor e = of(c).edit();
        if (uid == null) e.remove(ALWAYS_PREFIX + titleId); else e.putString(ALWAYS_PREFIX + titleId, uid);
        e.apply();
    }

    /** How many games have a saved "Always X" choice */
    public static int alwaysCount(Context c) {
        int n = 0;
        Map<String, ?> all = of(c).getAll();
        if (all != null) {
            for (Map.Entry<String, ?> e : all.entrySet()) {
                if (e.getKey() != null && e.getKey().startsWith(ALWAYS_PREFIX) && e.getValue() instanceof String && !((String) e.getValue()).isEmpty()) n++;
            }
        }
        return n;
    }

    /** Clears every game's saved "Always X" choice so "Who's playing?" asks again, leaving who_plays and last_* intact */
    public static void clearAlways(Context c) {
        Map<String, ?> all = of(c).getAll();
        if (all == null) return;
        SharedPreferences.Editor e = null;
        for (String k : all.keySet()) {
            if (k != null && k.startsWith(ALWAYS_PREFIX)) {
                if (e == null) e = of(c).edit();
                e.remove(k);
            }
        }
        if (e != null) e.apply();
    }
}
