// PEANUTS: SettingsSections on the JVM (tests/test_settings_sections.py); prints "ok <n>" or throws
package dev.peanuts.ui;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class SettingsSectionsJvmTest {
    private static int n;

    private static void eq(Object want, Object got) {
        n++;
        if (!String.valueOf(want).equals(String.valueOf(got))) throw new AssertionError("\nwant: " + want + "\n got: " + got);
    }

    private static void yes(boolean b, String what) { n++; if (!b) throw new AssertionError(what); }

    public static void main(String[] a) {
        // the ten sections, in the sidebar's order, each with its icon
        List<String> labels = new ArrayList<>();
        for (SettingsSections.Section s : SettingsSections.ALL) {
            labels.add(s.label);
            yes(s.icon != null && !s.icon.isEmpty(), s.key + " has an icon");
            yes(s.line != null && !s.line.isEmpty(), s.key + " has a line under its title");
            yes(!SettingsSections.summary(s, DeviceScreens.Kind.TWO_SCREENS).equals(s.line), s.key + " has a few words of what it holds (a tablet's tile)");
            for (DeviceScreens.Kind k : DeviceScreens.Kind.values())   // PEANUTS: only Screens shows the kind of device
                eq(s.key.equals("screens") ? k.icon : s.icon, SettingsSections.icon(s, k));
            eq(s.icon, SettingsSections.icon(s, DeviceScreens.Kind.TWO_SCREENS));
        }
        eq("[Library, Console, Graphics, Controls, Screens, Users, App, Help, Developer, About]", labels);
        eq(labels, SettingsSections.names());
        eq("graphics/Speed", SettingsSections.find(" FRAME RATE CAP "));
        eq("gauge", SettingsSections.place(SettingKeys.FRAME_RATE_CAP, null).icon);
        eq(0, SettingsSections.order(SettingsSections.section("graphics"), "Speed", SettingKeys.FRAME_RATE_CAP));

        // the rows of the long page, by the heading they were built under
        eq("library/Folders", SettingsSections.place("Game folder", "Library"));
        // PEANUTS: every folder a row of its kind, then Add folder, then the per-game Folders and Rescan (issue #546)
        eq("library/Folders", SettingsSections.place("Update and DLC folder", "Library"));
        eq("library/Folders", SettingsSections.place("Build folder", "Library"));
        eq("library/Folders", SettingsSections.place("Add folder", "Library"));
        SettingsSections.Section lib = SettingsSections.section("library");
        String[] folderOrder = {"Game folder", "Update and DLC folder", "Build folder", "Add folder", "Folders", "Rescan"};
        for (int i = 1; i < folderOrder.length; i++)
            yes(SettingsSections.order(lib, "Folders", folderOrder[i - 1]) < SettingsSections.order(lib, "Folders", folderOrder[i]), folderOrder[i - 1] + " before " + folderOrder[i]);
        eq("addons", SettingsSections.place("Update and DLC folder", "Library").icon);   // PEANUTS: its own folder icon (pi_addons)
        eq("add", SettingsSections.place("Add folder", "Library").icon);
        eq("library/Space", SettingsSections.place("Storage", "System"));
        eq("console/Keys and firmware", SettingsSections.place("Keys", "Library"));
        eq("console/Keys and firmware", SettingsSections.place("Firmware", "Library"));
        eq("console/Clock", SettingsSections.place("Time of day", "System"));
        eq("graphics/Driver", SettingsSections.place("GPU driver", "System"));
        eq("graphics/Speed", SettingsSections.place(SettingKeys.FRAME_RATE_CAP, "Performance and picture"));
        eq("graphics/Speed", SettingsSections.find(SettingKeys.FRAME_RATE_CAP));
        eq("graphics/Speed", SettingsSections.find("Frame rate cap"));
        eq("graphics.frame_gen_options", SettingKeys.id("Frame generation options"));
        eq("Frame generation options", SettingKeys.alias("graphics.frame_gen_options"));
        eq("graphics/Speed", SettingsSections.find("graphics.frame_gen_options"));
        eq("graphics/Picture", SettingsSections.place("Upscaler", "Performance and picture"));
        eq("graphics/Speed", SettingsSections.place("Overlay", "Display"));
        eq("screens/Second screen", SettingsSections.place("Swap screens", "Library"));
        eq("screens/Second screen", SettingsSections.place("Match main screen brightness", "Library"));   // #1666
        eq("sun", SettingsSections.place("Match main screen brightness", "Library").icon);
        eq("screens/Display", SettingsSections.place("Keep the screen on while preparing", "System"));
        // PEANUTS: the Xbox button label swap row is removed (owner 2026-11-26)
        eq("users/Users", SettingsSections.place("Users", "System"));
        eq("users/Miis", SettingsSections.place("Miis", "Library"));
        eq("app/Feel", SettingsSections.place("Haptics", "Library"));
        eq("app/In-game panel", SettingsSections.place("Mods tab", "Library"));   // PEANUTS: not under Controls, which is the controller's
        eq("app/Updates", SettingsSections.place("Check for updates", "Updates"));
        eq("app/Extras", SettingsSections.place("Smooth Experience", "Library"));   // PEANUTS: Smooth Experience (dev.peanuts.smooth), built with Library's rows
        eq("app/Extras", SettingsSections.place("Start screen", "Library"));   // its parts right under it
        eq("app/Extras", SettingsSections.place("Play with other apps' sound", "Library"));   // PEANUTS: #819, built with Library's rows
        for (String[] item : new String[][] {
                {"app.haptics", "Haptics", "Feel"}, {"app.motion", "Motion", "Feel"},
                {"app.sounds", "Sounds", "Feel"}, {"app.mix_audio", "Play with other apps' sound", "Extras"}}) {
            String key = item[0], alias = item[1], group = item[2];
            eq(key, SettingKeys.id(alias));
            eq(alias, SettingKeys.alias(key));
            eq("app/" + group, SettingsSections.find(" " + key.toUpperCase(java.util.Locale.ROOT) + " "));
            eq("app/" + group, SettingsSections.find(alias));
            eq(SettingsSections.place(alias, null).icon, SettingsSections.place(key, null).icon);
            eq(SettingsSections.order(SettingsSections.section("app"), group, alias),
                    SettingsSections.order(SettingsSections.section("app"), group, key));
        }
        eq("audio", SettingsSections.place("Play with other apps' sound", null).icon);
        eq("developer/Testing", SettingsSections.place("Developer view", "Library"));
        eq("help/Questions and logs", SettingsSections.place("Questions and answers", "Updates"));
        eq("help/Questions and logs", SettingsSections.place("Share log", "Help"));
        eq("developer/Testing", SettingsSections.place("Advanced", "System"));
        eq("developer/Testing", SettingsSections.place("ADB control (debug)", "Help"));
        eq("graphics", SettingsSections.place("Upscaler", null).section.key);   // the title decides, whatever the heading
        eq("upscale", SettingsSections.place("Upscaler", null).icon);   // PEANUTS: the game page's icon for it

        // a row the table does not know: the section of its heading, in More, no icon (its emoji stays)
        eq("screens/More", SettingsSections.place("A new display row", "Display"));
        eq("graphics/More", SettingsSections.place("A new picture row", "performance and picture"));
        eq("app/More", SettingsSections.place("A row under a new heading", "Somewhere new"));
        eq("app/More", SettingsSections.place("A row with no heading", null));
        eq("null", SettingsSections.place("A row with no heading", null).icon);

        // no title in two places, every group has rows, More comes last
        Set<String> seen = new HashSet<>(), keys = new HashSet<>();
        for (SettingsSections.Section s : SettingsSections.ALL) {
            List<String> order = SettingsSections.groupOrder(s);
            eq(SettingsSections.MORE, order.get(order.size() - 1));
            for (SettingsSections.Group g : s.groups) {
                yes(!g.rows.isEmpty(), s.key + "/" + g.label + " has rows");
                for (SettingsSections.Row r : g.rows) {
                    yes(seen.add(r.title), r.title + " is in one place only");
                    yes(keys.add(r.key), "duplicate key " + r.key);
                    yes(r.key.startsWith(s.key + "."), "key in wrong section " + r.key);
                    eq(r.title, SettingKeys.alias(r.key));
                    eq(r.key, SettingKeys.id(r.title));
                    eq(s.key + "/" + g.label, SettingsSections.find(r.key));
                    eq(SettingsSections.followsValue(r.title), SettingsSections.followsValue(r.key));
                    eq(SettingsSections.icon(SettingsSections.place(r.key, null), r.title, "Off", null),
                            SettingsSections.icon(SettingsSections.place(r.key, null), r.key, "Off", null));
                    yes(r.icon != null && !r.icon.isEmpty(), r.title + " has an icon");
                    eq(g.rows.indexOf(r), SettingsSections.order(s, g.label, r.title));
                }
            }
        }
        eq(Integer.MAX_VALUE, SettingsSections.order(SettingsSections.section("graphics"), "Picture", "Not in the table"));

        // the control interface's names: a section (label or key), a group, an old heading
        eq("graphics/null", SettingsSections.find("Graphics"));
        eq("graphics/null", SettingsSections.find("  graphics "));
        eq("graphics/Picture", SettingsSections.find("picture"));
        eq("graphics/null", SettingsSections.find("Performance and picture"));
        eq("console/null", SettingsSections.find("System"));
        eq("app/Updates", SettingsSections.find("Updates"));   // a group of App now, and the old heading's rows are there
        eq("screens/Display", SettingsSections.find("Display"));   // the old heading Display is a group of Screens now
        eq("null", SettingsSections.find("Nowhere"));
        eq("null", SettingsSections.find(null));

        // icons that show what a row is set to: its value line's first word(s), or its switch
        SettingsSections.Place screens = SettingsSections.place("Bottom screen", null);
        eq("companion", SettingsSections.icon(screens, "Bottom screen", "On: a second screen shows the game you are on", null));
        eq("screens-android", SettingsSections.icon(screens, "Bottom screen", "Off: a second screen shows Android's own launcher", null));
        eq("swap-on", SettingsSections.icon(screens, "Swap screens", "On: games start on the other screen", null));
        eq("swap-off", SettingsSections.icon(screens, "Swap screens", "Off: games start on this screen", null));
        eq("swap-off", SettingsSections.icon(SettingsSections.place("Swap screens", null), "Swap screens", "Onward", null));   // a word, not a prefix: the table's icon
        eq("screens-cover", SettingsSections.icon(screens, "Games without a companion", "The game's cover stays on the second screen", null));
        eq("screens-android", SettingsSections.icon(screens, "Games without a companion", "Needs Bottom screen on.", null));
        eq("screen-rotate", SettingsSections.icon(screens, "Screen rotation", "Automatic: the game follows the phone's rotation", null));
        eq("screen-landscape", SettingsSections.icon(screens, "Screen rotation", "Landscape: the game window stays horizontal", null));
        eq("screen-landscape", SettingsSections.icon(screens, "Screen rotation", "Landscape (fixed): the game window keeps one landscape side", null));
        eq("screen-landscape-reverse", SettingsSections.icon(screens, "Screen rotation", "Reverse landscape (fixed): the game window keeps the other", null));
        eq("awake", SettingsSections.icon(screens, "Keep the screen on while preparing", "While Home shows a game being prepared", true));
        eq("sleep", SettingsSections.icon(screens, "Keep the screen on while preparing", "While Home shows a game being prepared", false));
        SettingsSections.Place mode = SettingsSections.place("Console mode", null);
        eq("docked", SettingsSections.icon(mode, "Console mode", "Docked", null));
        eq("console", SettingsSections.icon(mode, "Console mode", "Handheld", null));
        eq("touch-controls", SettingsSections.icon(SettingsSections.place("On-screen controller", null), "On-screen controller", null, null));   // its own page
        eq("controls/Touch", SettingsSections.place("On-screen controller", null));
        eq("docked", SettingsSections.icon(mode, "Console mode", "Each game's own (most: Docked)", null));   // PEANUTS: no word of its own: the table's
        eq("upscale", SettingsSections.icon(SettingsSections.place("Upscaler", null), "Upscaler", "FSR", null));   // PEANUTS: a row that does not follow its value
        eq("null", String.valueOf(SettingsSections.icon(SettingsSections.place("Not in the table", null), "Not in the table", "On", null)));
        yes(SettingsSections.followsValue("Swap screens") && !SettingsSections.followsValue("Upscaler"), "followsValue");
        yes(!SettingsSections.summary(SettingsSections.section("screens"), DeviceScreens.Kind.PHONE).contains("Both"), "one screen: Screens' tile says nothing of two");
        // PEANUTS: Screens' groups: the second screen's rows, then where the companion goes, the TV, the display
        eq("[Second screen, Companion, TV, Display, More]", SettingsSections.groupOrder(SettingsSections.section("screens")));
        eq("screens/Companion", SettingsSections.place("Companion beside the game", null));
        eq("screens/Companion", SettingsSections.place("Companion on a TV", null));
        eq("app/For your games", SettingsSections.place("Companions", null));
        eq("app/For your games", SettingsSections.place("Build kits", null));
        eq("screens/TV", SettingsSections.place("TV and monitors", null));
        eq("beside", SettingsSections.icon(SettingsSections.place("Companion beside the game", null), "Companion beside the game", "On", true));
        eq("screen-landscape", SettingsSections.icon(SettingsSections.place("Companion beside the game", null), "Companion beside the game", "Off", false));
        eq("tv-companion", SettingsSections.icon(SettingsSections.place("Companion on a TV", null), "Companion on a TV", "On", true));
        eq("tv", SettingsSections.icon(SettingsSections.place("Companion on a TV", null), "Companion on a TV", "Off", false));

        // a phone's cards (SettingsPage's overview): the values a section is set to, short ones only; else its few words
        java.util.Map<String, String> now = new java.util.HashMap<>();
        now.put("GPU driver", "System");
        now.put(SettingKeys.FRAME_RATE_CAP, "60 fps");
        now.put("Theme", "Classic");
        now.put("Home view", "Grid");
        now.put("Button mapping", "Default");
        now.put("Played", "Needed to build a game (Build asks for them). Tap to pick it.");   // a sentence about the row, not a value
        List<String> shown = new ArrayList<>();
        for (String[] f : SettingsSections.glance(SettingsSections.section("graphics"), now::get)) shown.add(f[0] + ": " + f[1]);
        eq("[Driver: System, Frame rate: 60 fps]", shown);
        shown.clear();
        for (String[] f : SettingsSections.glance(SettingsSections.section("app"), now::get)) shown.add(f[0] + ": " + f[1]);
        eq("[Theme: Classic, Home: Grid]", shown);
        eq(0, SettingsSections.glance(lib, now::get).size());   // too long: Library says its few words
        // real values: a custom driver's label (GpuDriver.label) and the Played total line (PlayTime.totalLine) are shortened, not dropped
        now.put("GPU driver", "Turnip v27.0.0-R3 (Vulkan 1.4.368)");
        now.put("Played", "Less than a minute across 1 game");
        shown.clear();
        for (String[] f : SettingsSections.glance(SettingsSections.section("graphics"), now::get)) shown.add(f[0] + ": " + f[1]);
        eq("[Driver: Turnip v27.0.0-R3, Frame rate: 60 fps]", shown);
        now.put("GPU driver", "Mesa Turnip Adreno Custom Build v27.0.0-R3 (Vulkan 1.4.368)");
        eq("Driver: Mesa Turnip Adreno Custom\u2026", SettingsSections.glance(SettingsSections.section("graphics"), now::get).get(0)[0] + ": " + SettingsSections.glance(SettingsSections.section("graphics"), now::get).get(0)[1]);
        eq("Played: Less than a minute", SettingsSections.glance(lib, now::get).get(0)[0] + ": " + SettingsSections.glance(lib, now::get).get(0)[1]);
        now.put("Played", "12 h 40 min across 10 games");
        eq("12 h 40 min", SettingsSections.glance(lib, now::get).get(0)[1]);
        now.put("GPU driver", "System");
        now.put("Played", "Needed to build a game (Build asks for them). Tap to pick it.");
        eq(0, SettingsSections.glance(SettingsSections.section("screens"), now::get).size());   // no Bottom screen row (one screen)
        for (SettingsSections.Section s : SettingsSections.ALL) {
            String b = SettingsSections.brief(s);
            yes(!b.equals(s.line) && b.length() <= SettingsSections.GLANCE_LONGEST + 4, s.key + " has its fewest words for a phone's card: " + b);
        }

        System.out.println("ok " + n);
    }
}
