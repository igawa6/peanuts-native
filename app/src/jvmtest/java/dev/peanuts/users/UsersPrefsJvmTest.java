package dev.peanuts.users;

import android.content.Context;
import android.content.SharedPreferences;
import java.util.HashMap;
import java.util.Map;

/** JVM check for UsersPrefs.alwaysCount and UsersPrefs.clearAlways (run by tests/test_users_page.py). */
public final class UsersPrefsJvmTest {
    private static final class MemPrefs implements SharedPreferences {
        final Map<String, Object> data = new HashMap<>();

        @Override public Map<String, ?> getAll() { return new HashMap<>(data); }
        @Override public int getInt(String k, int d) { Object v = data.get(k); return v instanceof Integer ? (Integer) v : d; }
        @Override public String getString(String k, String d) { Object v = data.get(k); return v instanceof String ? (String) v : d; }

        @Override public Editor edit() {
            return new Editor() {
                final Map<String, Object> puts = new HashMap<>();
                final Map<String, Boolean> removes = new HashMap<>();

                @Override public Editor putInt(String k, int v) { puts.put(k, v); removes.remove(k); return this; }
                @Override public Editor putString(String k, String v) { puts.put(k, v); removes.remove(k); return this; }
                @Override public Editor remove(String k) { removes.put(k, Boolean.TRUE); puts.remove(k); return this; }
                @Override public void apply() {
                    for (String k : removes.keySet()) data.remove(k);
                    data.putAll(puts);
                }
            };
        }
    }

    private static final class MemContext extends Context {
        final MemPrefs prefs = new MemPrefs();
        @Override public SharedPreferences getSharedPreferences(String name, int mode) {
            if (!"peanuts_users".equals(name)) throw new AssertionError("unexpected prefs name: " + name);
            return prefs;
        }
    }

    private static void eq(Object a, Object b, String msg) {
        if (a == null ? b != null : !a.equals(b)) throw new AssertionError(msg + ": got " + a + ", want " + b);
    }

    public static void main(String[] args) {
        MemContext c = new MemContext();
        eq(UsersPrefs.alwaysCount(c), 0, "empty alwaysCount");
        UsersPrefs.clearAlways(c);
        eq(UsersPrefs.alwaysCount(c), 0, "clearAlways on empty");

        UsersPrefs.whoMode(c, WhoPlays.ASK);
        UsersPrefs.last(c, "01001", "u1");
        UsersPrefs.last(c, "01002", "u2");
        UsersPrefs.always(c, "01001", "u1");
        UsersPrefs.always(c, "01002", "u2");
        eq(UsersPrefs.alwaysCount(c), 2, "two games skipped");
        eq(UsersPrefs.always(c, "01001"), "u1", "always 01001");

        // Clearing one game leaves the other
        UsersPrefs.always(c, "01001", null);
        eq(UsersPrefs.alwaysCount(c), 1, "one game skipped");
        eq(UsersPrefs.always(c, "01001"), null, "01001 cleared");

        // clearAlways wipes remaining always_* keys without touching who_plays or last_*
        UsersPrefs.always(c, "01003", "u3");
        eq(UsersPrefs.alwaysCount(c), 2, "two games skipped again");
        UsersPrefs.clearAlways(c);
        eq(UsersPrefs.alwaysCount(c), 0, "all always cleared");
        eq(UsersPrefs.always(c, "01002"), null, "01002 cleared");
        eq(UsersPrefs.always(c, "01003"), null, "01003 cleared");
        eq(UsersPrefs.whoMode(c), WhoPlays.ASK, "who_plays preserved");
        eq(UsersPrefs.last(c, "01001"), "u1", "last 01001 preserved");
        eq(UsersPrefs.last(c, "01002"), "u2", "last 01002 preserved");

        System.out.println("PASS");
    }
}
