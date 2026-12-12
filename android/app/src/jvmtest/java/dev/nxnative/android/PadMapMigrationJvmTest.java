package dev.nxnative.android;

import android.content.Context;
import android.content.SharedPreferences;
import java.lang.reflect.Proxy;
import java.util.HashMap;
import java.util.Map;

/** Runs against the compiled test launcher with run-pad-map-migration.sh. */
public final class PadMapMigrationJvmTest extends Context {
    private final Map<String, Object> values = new HashMap<>();

    @Override
    public SharedPreferences getSharedPreferences(String name, int mode) {
        return (SharedPreferences) Proxy.newProxyInstance(getClass().getClassLoader(),
            new Class<?>[]{SharedPreferences.class}, (proxy, method, args) -> switch (method.getName()) {
                case "getAll" -> new HashMap<>(values);
                case "getString", "getInt" -> values.getOrDefault(args[0], args[1]);
                case "contains" -> values.containsKey(args[0]);
                case "edit" -> editor();
                default -> throw new AssertionError(method.getName());
            });
    }

    private SharedPreferences.Editor editor() {
        return (SharedPreferences.Editor) Proxy.newProxyInstance(getClass().getClassLoader(),
            new Class<?>[]{SharedPreferences.Editor.class}, (proxy, method, args) -> {
                switch (method.getName()) {
                    case "putString" -> values.put((String) args[0], args[1]);
                    case "remove" -> values.remove(args[0]);
                    case "commit" -> { return true; }
                    default -> throw new AssertionError(method.getName());
                }
                return proxy;
            });
    }

    private static void expect(String label, String expected, String actual) {
        if (!expected.equals(actual)) {
            throw new AssertionError(label + " expected [" + expected + "], got [" + actual + "]");
        }
        System.out.printf("%s: [%s]%n", label, actual);
    }

    public static void main(String[] args) {
        Profile profile = Profile.first();
        String title = profile.titleId;
        profile.padMap = "BUTTON_A=A,BUTTON_B=B,BUTTON_X=Y,BUTTON_Y=X";

        PadMapMigrationJvmTest prefs = new PadMapMigrationJvmTest();
        expect("Test launcher default", "", Prefs.padMap(prefs));
        expect("Fresh title profile", profile.padMap, Prefs.padMap(prefs, title));

        PadMap global = PadMap.parse(Prefs.padMap(prefs), 0);
        int[] original = global.target.clone();
        PadMapUi.saveChanges(original, global, spec -> Prefs.padMapDefault(prefs, spec));
        expect("Profile after saving unchanged global mapping", profile.padMap, Prefs.padMap(prefs, title));

        global.assign(PadMap.source("BUTTON_X"), PadMap.switchButton("Y"));
        PadMapUi.saveChanges(original, global, spec -> Prefs.padMapDefault(prefs, spec));
        expect("Profile after reselecting an inherited global button", profile.padMap, Prefs.padMap(prefs, title));

        global.assign(PadMap.source("BUTTON_X"), PadMap.switchButton("X"));
        global.assign(PadMap.source("BUTTON_X"), PadMap.switchButton("Y"));
        PadMapUi.saveChanges(original, global, spec -> Prefs.padMapDefault(prefs, spec));
        expect("Profile after undoing a global swap", profile.padMap, Prefs.padMap(prefs, title));

        global.assign(PadMap.source("BUTTON_X"), PadMap.switchButton("X"));
        PadMapUi.saveChanges(original, global, spec -> Prefs.padMapDefault(prefs, spec));
        expect("Edited global mapping takes precedence", global.spec(), Prefs.padMap(prefs, title));
        Prefs.padMapReset(prefs);
        expect("Global reset restores profile mapping", profile.padMap, Prefs.padMap(prefs, title));

        PadMap game = PadMap.parse(Prefs.padMap(prefs, title), 0);
        int[] current = game.target.clone();
        game.assign(PadMap.source("BUTTON_X"), PadMap.switchButton("Y"));
        PadMapUi.saveChanges(current, game, spec -> Prefs.padMap(prefs, title, spec));
        if (Prefs.ownPadMap(prefs, title)) throw new AssertionError("Reselecting a profile button saved a game override");

        String legacyKey = "xbox_buttons@" + title;
        prefs.values.put(legacyKey, 2);
        Prefs.dropXboxSwap(prefs);
        expect("Migrated legacy swap", "BUTTON_A=A,BUTTON_B=B", Prefs.padMap(prefs, title));
        if (prefs.values.containsKey(legacyKey)) throw new AssertionError("Legacy swap key remains");
    }
}
