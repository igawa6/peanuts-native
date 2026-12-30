package dev.peanuts.ui;

import android.content.Context;
import android.content.res.Resources;
import android.view.View;

import dev.peanuts.app.R;

/** Render the same setting state for the row, its accessible description, help and search. */
public final class SettingsText {
    private SettingsText() {}

    public static String capTitle(Context c) {
        return AppLanguage.resources(c).getString(R.string.setting_frame_rate_cap_title);
    }

    public static String capLabel(Context c, int fps) {
        return capLabel(AppLanguage.resources(c), fps);
    }

    private static String capLabel(Resources r, int fps) {
        if (fps < 0) return r.getString(R.string.setting_frame_rate_default);
        if (fps == 0) return r.getString(R.string.setting_frame_rate_own);
        return r.getString(R.string.setting_frame_rate_value, fps);
    }

    public static String updateCap(View row, int fps) {
        Resources r = AppLanguage.resources(row.getContext());
        String value = capLabel(r, fps);
        row.setTag(R.id.settings_cap_fps, fps);
        row.setContentDescription(r.getString(R.string.setting_frame_rate_description,
                r.getString(R.string.setting_frame_rate_cap_title), value));
        return value;
    }

    static SettingsHelp.Help capHelp(Context c) {
        Resources r = AppLanguage.resources(c);
        return new SettingsHelp.Help(r.getString(R.string.setting_frame_rate_cap_help), capLabel(r, 60));
    }

    static String capTerms(Resources r, View row) {
        Object fps = row.getTag(R.id.settings_cap_fps);
        return r.getString(R.string.setting_frame_rate_cap_title) + " " + r.getString(R.string.setting_frame_rate_cap_help)
                + (fps instanceof Integer ? " " + capLabel(r, (int) fps) : "");
    }

    // The preference selects the value. Search renders that same value in every registered language.
    static final class Choice {
        final String key;
        final int title, help, defaultLabel, whenFalse, whenTrue;

        Choice(String key, int title, int help, int defaultLabel, int whenFalse, int whenTrue) {
            this.key = key;
            this.title = title;
            this.help = help;
            this.defaultLabel = defaultLabel;
            this.whenFalse = whenFalse;
            this.whenTrue = whenTrue;
        }

        PUi.Setting row(Context c, View.OnClickListener click) {
            PUi.Setting row = new PUi.Setting(c, "", AppLanguage.resources(c).getString(title), click);
            row.view.setTag(R.id.settings_identity, key);
            return row;
        }

        void update(PUi.Setting row, boolean flag) {
            Resources r = AppLanguage.resources(row.view.getContext());
            int id = flag ? whenTrue : whenFalse;
            String value = r.getString(id);
            row.view.setTag(R.id.settings_choice_value, id);
            row.view.setContentDescription(r.getString(R.string.setting_choice_description, r.getString(title), value));
            row.value(value);
        }

        SettingsHelp.Help help(Resources r) {
            return new SettingsHelp.Help(r.getString(help), r.getString(defaultLabel));
        }

        String terms(Resources r, View row) {
            Object value = row.getTag(R.id.settings_choice_value);
            return r.getString(title) + " " + r.getString(help) + " " + r.getString(defaultLabel)
                    + (value instanceof Integer ? " " + r.getString((int) value) : "");
        }
    }

    static final Choice HAPTICS = new Choice(SettingKeys.HAPTICS, R.string.setting_haptics_title,
            R.string.setting_haptics_help, R.string.setting_system, R.string.setting_haptics_system, R.string.setting_haptics_off);
    static final Choice MOTION = new Choice(SettingKeys.MOTION, R.string.setting_motion_title,
            R.string.setting_motion_help, R.string.setting_system, R.string.setting_motion_system, R.string.setting_motion_reduced);
    static final Choice SOUNDS = new Choice(SettingKeys.SOUNDS, R.string.setting_sounds_title,
            R.string.setting_sounds_help, R.string.setting_off, R.string.setting_sounds_off, R.string.setting_sounds_on);
    static final Choice MIX_AUDIO = new Choice(SettingKeys.MIX_AUDIO, R.string.setting_mix_audio_title,
            R.string.setting_mix_audio_help, R.string.setting_off, R.string.setting_mix_audio_off, R.string.setting_mix_audio_on);

    static Choice choice(String key) {
        switch (key) {
            case SettingKeys.HAPTICS: return HAPTICS;
            case SettingKeys.MOTION: return MOTION;
            case SettingKeys.SOUNDS: return SOUNDS;
            case SettingKeys.MIX_AUDIO: return MIX_AUDIO;
            default: return null;
        }
    }
}
