package dev.peanuts.ui;

import android.content.Context;
import android.content.res.Resources;
import android.view.View;
import android.widget.TextView;

import dev.peanuts.app.R;

import java.util.List;

/** The Look group's stable keys are shared with SettingsSections and the existing navigation commands. */
final class LookText {
    private LookText() {}

    static final String HOME = SettingKeys.HOME, THEME = SettingKeys.THEME, LANGUAGE = SettingKeys.LANGUAGE, GROUP = "Look";

    static int titleId(String key) {
        key = SettingKeys.id(key);
        SettingsText.Choice choice = SettingsText.choice(key);
        if (choice != null) return choice.title;
        switch (key) {
            case HOME: return R.string.look_home;
            case THEME: return R.string.look_theme;
            case LANGUAGE: return R.string.ui_language_title;
            case SettingKeys.FRAME_RATE_CAP: return R.string.setting_frame_rate_cap_title;
            case "Frame rate": return R.string.setting_frame_rate_title;
            default: return 0;
        }
    }

    static String text(Context c, int id) { return AppLanguage.resources(c).getString(id); }

    static String title(Context c, String key) {
        int id = titleId(key);
        return id == 0 ? AppText.display(c, SettingKeys.alias(key)) : text(c, id);
    }

    static PUi.Setting row(Context c, String key, View.OnClickListener open) {
        key = SettingKeys.id(key);
        PUi.Setting row = new PUi.Setting(c, "", title(c, key), open).chevron(c);
        row.view.setTag(R.id.settings_identity, key);
        return row;
    }

    static TextView heading(Context c, String group) {
        TextView view = PUi.section(c, group(c, group));
        view.setTag(R.id.settings_identity, group);
        return view;
    }

    static String identity(View view) {
        Object o = view.getTag(R.id.settings_identity);
        return o instanceof String ? (String) o : null;
    }

    static String group(Context c, String group) {
        return GROUP.equals(group) ? text(c, R.string.look_group) : AppText.display(c, group);
    }

    static String section(Context c, SettingsSections.Section section) {
        return "app".equals(section.key) ? text(c, R.string.look_app) : AppText.display(c, section.label);
    }

    static String description(Context c, SettingsSections.Section section) {
        return "app".equals(section.key) ? text(c, R.string.look_app_line) : AppText.display(c, section.line);
    }

    static SettingsHelp.Help help(Context c, String key) {
        if (titleId(key) == 0) {
            SettingsHelp.Help h = SettingsHelp.of(key);
            return h == null ? null : new SettingsHelp.Help(AppText.help(c, SettingKeys.alias(key), h.text), AppText.display(c, h.deflt));
        }
        key = SettingKeys.id(key);
        Resources r = AppLanguage.resources(c);
        SettingsText.Choice choice = SettingsText.choice(key);
        if (choice != null) return choice.help(r);
        switch (key) {
            case SettingKeys.FRAME_RATE_CAP: return SettingsText.capHelp(c);
            case HOME: return new SettingsHelp.Help(r.getString(R.string.look_home_help), r.getStringArray(R.array.look_home_options)[0]);
            case THEME: return new SettingsHelp.Help(r.getString(R.string.look_theme_help), theme(c, Themes.CLASSIC));
            case LANGUAGE: return new SettingsHelp.Help(r.getString(R.string.ui_language_hint), r.getString(R.string.ui_language_system));
            default: return null;
        }
    }

    // Search every registered translation while keeping the original command and keywords.
    static String search(List<Resources> translations, String key, String section, String group,
                         CharSequence value, View row, String languages) {
        key = SettingKeys.id(key);
        String alias = SettingKeys.alias(key);
        StringBuilder terms = new StringBuilder(SettingsSearch.text(alias, section, group, value));
        int id = titleId(key);
        SettingsText.Choice choice = SettingsText.choice(key);
        for (Resources r : translations) {
            terms.append(' ').append(AppText.search(r, alias, section, group, value));
            if (SettingKeys.FRAME_RATE_CAP.equals(key)) {
                terms.append(' ').append(SettingsText.capTerms(r, row));
            } else if (choice != null) {
                terms.append(' ').append(choice.terms(r, row));
            } else if (id != 0) {
                terms.append(' ').append(r.getString(id));
                if (HOME.equals(key) || THEME.equals(key) || LANGUAGE.equals(key)) {
                    int help = HOME.equals(key) ? R.string.look_home_help
                            : THEME.equals(key) ? R.string.look_theme_help : R.string.ui_language_hint;
                    terms.append(' ').append(r.getString(R.string.look_group))
                            .append(' ').append(r.getString(R.string.look_app)).append(' ').append(r.getString(help));
                }
                if (LANGUAGE.equals(key)) terms.append(' ').append(r.getString(R.string.ui_language_system));
            }
        }
        if (LANGUAGE.equals(key)) terms.append(' ').append(languages);
        return terms.toString();
    }

    static String home(Context c, int position) {
        return AppLanguage.resources(c).getStringArray(R.array.look_home_options)[position];
    }

    static String theme(Context c, String key) { return themeCard(c, key)[0]; }

    // One entry per theme, with the name and the preview description kept together.
    static String[] themeCard(Context c, String key) {
        int id;
        switch (key) {
            case Themes.CLASSIC: id = R.array.look_theme_classic; break;
            case Themes.BLACK: id = R.array.look_theme_black; break;
            case Themes.AURORA: id = R.array.look_theme_aurora; break;
            case Themes.CONTOURS: id = R.array.look_theme_contours; break;
            case Themes.HORIZON: id = R.array.look_theme_horizon; break;
            case Themes.PAPER: id = R.array.look_theme_paper; break;
            case Themes.MONO: id = R.array.look_theme_mono; break;
            case Themes.FROST: id = R.array.look_theme_frost; break;
            case Themes.IRIDESCENT: id = R.array.look_theme_iridescent; break;
            case Themes.GLASS: id = R.array.look_theme_glass; break;
            case Themes.GAMEART: id = R.array.look_theme_gameart; break;
            case Themes.CUSTOM: id = R.array.look_theme_custom; break;
            case Themes.WINTER: id = R.array.look_theme_winter; break;
            default: return new String[]{Themes.name(key), Themes.line(key)};
        }
        return AppLanguage.resources(c).getStringArray(id);
    }
}
