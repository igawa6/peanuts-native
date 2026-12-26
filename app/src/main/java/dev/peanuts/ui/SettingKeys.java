package dev.peanuts.ui;

/** Stable settings keys and the English names accepted by existing commands. */
public final class SettingKeys {
    public static final String FRAME_RATE_CAP = "graphics.frame_rate_cap";
    public static final String FRAME_GEN_OPTIONS = "graphics.frame_gen_options";
    static final String HAPTICS = "app.haptics";
    static final String MOTION = "app.motion";
    static final String SOUNDS = "app.sounds";
    static final String MIX_AUDIO = "app.mix_audio";

    static final String HOME = "app.home_view", THEME = "app.theme", LANGUAGE = "app.language";

    // These aliases are also accepted by existing command clients. The display title comes from Android.
    private static final String[][] COMMANDS = {
            {"library.game_folder", "Game folder"},
            {"library.update_and_dlc_folder", "Update and DLC folder"},
            {"library.build_folder", "Build folder"},
            {"library.saves_folder", "Saves folder"},
            {"library.frontend_pictures", "Frontend pictures"},
            {"library.frontend_folder", "Frontend folder"},
            {"library.add_folder", "Add folder"},
            {"library.folders", "Folders"},
            {"library.rescan", "Rescan"},
            {"library.only_while_charging", "Only while charging"},
            {"library.overnight", "Overnight"},
            {"library.ignore_pcs", "Ignore PCs"},
            {"library.direct_load", "Load NSP / XCI directly"},
            {"library.free_up_space", "Free up space"},
            {"library.storage", "Storage"},
            {"library.played", "Played"},
            {"console.keys", "Keys"},
            {"console.firmware", "Firmware"},
            {"console.console_language", "Console language"},
            {"console.time_of_day", "Time of day"},
            {"graphics.gpu_driver", "GPU driver"},
            {"graphics.console_mode", "Console mode"},
            {"graphics.resolution", "Resolution"},
            {"graphics.resolution_scale", "Resolution scale"},
            {"graphics.upscaler", "Upscaler"},
            {"graphics.fsr_sharpness", "FSR sharpness"},
            {"graphics.crt_filter", "CRT filter"},
            {"graphics.bottom_crt", "CRT filter on the bottom screen"},
            {"graphics.dynamic_resolution", "Dynamic resolution"},
            {FRAME_RATE_CAP, "Frame rate cap"},
            {"graphics.frame_generation", "Frame generation"},
            {FRAME_GEN_OPTIONS, "Frame generation options"},
            {"graphics.use_fast_cores", "Use fast cores"},
            {"graphics.learn_shaders", "Learn shaders while playing"},
            {"graphics.overlay", "Overlay"},
            {"controls.controllers", "Controllers"},
            {"controls.on_screen_controller", "On-screen controller"},
            {"controls.controller_in_game_panel", "Controller: in-game panel"},
            {"controls.quick_menu_button", "Quick menu button"},
            {"screens.bottom_screen", "Bottom screen"},
            {"screens.games_without_a_companion", "Games without a companion"},
            {"screens.swap_screens", "Swap screens"},
            {"screens.match_main_screen_brightness", "Match main screen brightness"},
            {"screens.companion_beside_the_game", "Companion beside the game"},
            {"screens.companion_on_a_tv", "Companion on a TV"},
            {"screens.dual_screen_companions", "Dual-screen companions"},
            {"screens.tv_and_monitors", "TV and monitors"},
            {"screens.screen_rotation", "Screen rotation"},
            {"screens.arrange_screens", "Arrange screens"},
            {"screens.stay_awake", "Keep the screen on while preparing"},
            {"users.users", "Users"},
            {"users.miis", "Miis"},
            {"users.amiibo", "amiibo"},
            {"users.amiibo_pictures", "amiibo pictures"},
            {HOME, "Home view"},
            {THEME, "Theme"},
            {LANGUAGE, "App language"},
            {HAPTICS, "Haptics"},
            {MOTION, "Motion"},
            {SOUNDS, "Sounds"},
            {"app.pop_ups", "Pop-ups"},
            {"app.place_in_games", "Place in games"},
            {"app.pop_up_time", "Pop-up time"},
            {"app.pop_up_size", "Pop-up size"},
            {"app.pop_ups_at_once", "Pop-ups at once"},
            {"app.pop_up_sound", "Pop-up sound"},
            {"app.mods_tab", "Mods tab"},
            {"app.app_update", "App update"},
            {"app.check_for_updates", "Check for updates"},
            {"app.changelog", "Changelog"},
            {"app.beta_updates", "Beta updates"},
            {"app.build_kits", "Build kits"},
            {"app.mod_kits", "Mod kits"},
            {"app.site_link", "peanuts-native.dev"},
            {"app.my_reports", "My reports"},
            {"app.report_updates", "Report updates"},
            {"app.smooth_experience", "Smooth Experience"},
            {"app.start_screen", "Start screen"},
            {"app.preparing_graphics_notice", "Preparing graphics notice"},
            {"app.graphics_driver_notice", "Graphics driver notice"},
            {MIX_AUDIO, "Play with other apps' sound"},
            {"help.readiness_check", "Readiness check"},
            {"help.graphics_self_test", "Graphics self-test"},
            {"help.questions_and_answers", "Questions and answers"},
            {"help.share_log", "Share log"},
            {"help.send_log", "Send log"},
            {"developer.advanced", "Advanced"},
            {"developer.tester_settings", "Tester settings"},
            {"developer.adb_control", "ADB control (debug)"},
            {"developer.developer_view", "Developer view"},
    };

    private static final java.util.Map<String, String> commands = new java.util.HashMap<>();
    private static final java.util.Map<String, String> aliases = new java.util.HashMap<>();
    static {
        for (String[] row : COMMANDS) {
            commands.put(row[0], row[0]);
            commands.put(row[1].toLowerCase(java.util.Locale.ROOT), row[0]);
            aliases.put(row[0], row[1]);
        }
    }

    private SettingKeys() {}

    static String commandKey(String name) {
        return name == null ? null : commands.get(name.toLowerCase(java.util.Locale.ROOT));
    }

    static String id(String name) {
        String key = commandKey(name);
        return key != null ? key : name;
    }

    static String alias(String key) {
        return aliases.getOrDefault(key, key);
    }
}
