package dev.peanuts.ui;

import android.app.Activity;
import android.content.Context;
import android.content.SharedPreferences;
import android.content.res.Configuration;
import android.content.res.Resources;
import android.os.Build;
import android.os.LocaleList;

import dev.peanuts.app.R;
import dev.peanuts.GameReturn;
import dev.peanuts.build.BuildPipeline;

import java.util.ArrayList;
import java.util.List;

/** Launcher text only. The game and its metadata always use the actual system language. */
public final class AppLanguage {
    private AppLanguage() {}

    static final String SYSTEM = AppLanguagePolicy.SYSTEM;
    private static final String CHOICE = "choice";

    private static AppLanguagePolicy policy(Context c) { return AppLanguageCatalog.get(c.getResources()); }

    private static SharedPreferences legacy(Context c) {
        return c.getSharedPreferences("peanuts_ui_language", Context.MODE_PRIVATE);
    }

    private static String legacyChoice(Context c) {
        Object choice = legacy(c).getAll().get(CHOICE);
        return choice instanceof String ? policy(c).valid((String) choice) : SYSTEM;
    }

    // Android 12 has no application locale override. On 13+ the process default may be the UI language.
    static LocaleList systemLocales(Context c) {
        if (Build.VERSION.SDK_INT >= 33 && c != null) {
            android.app.LocaleManager lm = c.getSystemService(android.app.LocaleManager.class);
            if (lm != null) return lm.getSystemLocales();
        }
        return Resources.getSystem().getConfiguration().getLocales();
    }

    public static String phoneTag(Context c) {
        LocaleList system = systemLocales(c);
        return system.isEmpty() ? "en-US" : system.get(0).toLanguageTag();
    }

    static String selected(Context c) {
        if (Build.VERSION.SDK_INT >= 33) {
            android.app.LocaleManager lm = c.getSystemService(android.app.LocaleManager.class);
            if (lm != null) {
                LocaleList locales = lm.getApplicationLocales();
                return locales.isEmpty() ? SYSTEM : policy(c).supported(locales.get(0));
            }
        }
        return legacyChoice(c);
    }

    static java.util.Locale locale(Context c) {
        return resources(c).getConfiguration().getLocales().get(0);
    }

    static List<Resources> searchResources(Context c) {
        List<Resources> translations = new ArrayList<>();
        for (String tag : policy(c).tags) translations.add(resources(c, tag));
        return translations;
    }

    // A saved Android 12 choice is consumed once. A later system reset must stay reset.
    public static void migrate(Activity a) {
        if (Build.VERSION.SDK_INT < 33 || !legacy(a).contains(CHOICE)) return;
        android.app.LocaleManager lm = a.getSystemService(android.app.LocaleManager.class);
        if (lm == null) return;
        String previous = legacyChoice(a);
        if (!previous.isEmpty() && lm.getApplicationLocales().isEmpty())
            lm.setApplicationLocales(LocaleList.forLanguageTags(previous));
        legacy(a).edit().remove(CHOICE).apply();
    }

    private static String resolve(Context c, String choice, LocaleList system) {
        List<java.util.Locale> locales = new ArrayList<>(system.size());
        for (int i = 0; i < system.size(); i++) locales.add(system.get(i));
        return policy(c).resolve(choice, locales);
    }

    // Limit the override to a resource context. In particular, do not change Locale.getDefault().
    private static Context localized(Context c, String tag) {
        Configuration override = new Configuration();
        override.setLocales(LocaleList.forLanguageTags(tag));
        return c.createConfigurationContext(override);
    }

    // Existing launcher strings use Activity.getString(). On Android 12 keep their locale local to that activity.
    public static Context launcherContext(Context base) {
        if (Build.VERSION.SDK_INT >= 33) return base;
        String choice = legacyChoice(base);
        return choice.isEmpty() ? base : localized(base, choice);
    }

    static Resources resources(Context c, String tag) { return localized(c, tag).getResources(); }

    // Android 12 can retain the decor view across recreate(). Only its original activity may
    // reuse the cached resource context, otherwise the new language would appear one launch late.
    private static final class WindowResources {
        final java.lang.ref.WeakReference<Context> owner;
        final Resources resources;
        WindowResources(Context c, Resources resources) {
            this.owner = new java.lang.ref.WeakReference<>(c);
            this.resources = resources;
        }
    }

    static Resources resources(Context c) {
        android.view.View decor = c instanceof dev.peanuts.app.MainActivity || c instanceof ThemePage
                ? ((Activity) c).getWindow().peekDecorView() : null;
        if (decor != null) {
            WindowResources cached = (WindowResources) decor.getTag(R.id.ui_language_resources);
            if (cached != null && cached.owner.get() == c) return cached.resources;
        }
        Resources r = resources(c, resolve(c, selected(c), systemLocales(c)));
        if (decor != null) decor.setTag(R.id.ui_language_resources, new WindowResources(c, r));
        return r;
    }

    public static String value(Context c) {
        String tag = selected(c);
        return tag.isEmpty() ? resources(c).getString(R.string.ui_language_system) : autonym(c, tag);
    }

    private static String autonym(Context c, String tag) {
        return resources(c, tag).getString(R.string.ui_language_name);
    }

    static String[] labels(Context c) {
        List<String> tags = policy(c).tags;
        String[] out = new String[tags.size() + 1];
        out[0] = resources(c).getString(R.string.ui_language_system);
        for (int i = 0; i < tags.size(); i++) out[i + 1] = autonym(c, tags.get(i));
        return out;
    }

    public static void show(Activity a) {
        AppLanguagePolicy catalog = policy(a);
        Resources r = resources(a);
        new Sheet(a).setTitle(r.getString(R.string.ui_language_picker))
                .setSingleChoiceItems(labels(a), catalog.index(selected(a)), (dialog, which) -> {
                    dialog.dismiss();
                    choose(a, which == 0 ? SYSTEM : catalog.tags.get(which - 1));
                }).setNegativeButton(r.getString(R.string.look_cancel), null).show();
    }

    static void choose(Activity a, String choice) {
        if (!policy(a).valid(choice).equals(choice) || choice.equals(selected(a))) return;
        if (BuildPipeline.busy() || GameReturn.processAlive(a, a.getPackageName() + ":game", -1)) {
            Toasts.makeText(a, resources(a).getString(R.string.ui_language_busy), android.widget.Toast.LENGTH_LONG).show();
            return;
        }
        if (Build.VERSION.SDK_INT >= 33) {
            android.app.LocaleManager lm = a.getSystemService(android.app.LocaleManager.class);
            if (lm != null) {
                lm.setApplicationLocales(LocaleList.forLanguageTags(choice));
                return; // Android delivers the configuration change.
            }
        }
        legacy(a).edit().putString(CHOICE, choice).apply();
        a.recreate();
    }
}
