package dev.peanuts.ui;

import android.content.Context;
import android.content.res.Resources;
import android.content.res.XmlResourceParser;

import dev.peanuts.app.R;

import org.xmlpull.v1.XmlPullParserException;

import java.io.IOException;
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Fixed launcher copy only. The original labels also identify settings in navigation and search. */
public final class AppText {
    private AppText() {}

    /** Localize the APK's own text, including dialogs and services outside the main activity on Android 12. */
    public static String ui(Context c, int id) {
        return AppLanguage.resources(c).getString(id);
    }

    public static String ui(Context c, int id, Object... args) {
        return AppLanguage.resources(c).getString(id, args);
    }

    public static String quantity(Context c, int id, int number) {
        return AppLanguage.resources(c).getQuantityString(id, number, number);
    }

    public static String quantity(Context c, int id, int number, Object... args) {
        return AppLanguage.resources(c).getQuantityString(id, number, args);
    }

    private static volatile Map<String, Integer> dictionary;
    private static final Pattern STEP = Pattern.compile("Step ([0-9]+) of ([0-9]+)");
    private static final Pattern FOUND = Pattern.compile("([0-9]{1,9}) games? found");
    // Separators in the launcher's original English values.
    private static final char MIDDLE_DOT = '\u00b7';
    private static final String SEPARATOR = " " + MIDDLE_DOT + " ";
    private static final Pattern OVERLAY = Pattern.compile("On" + SEPARATOR + "([0-9]+) of ([0-9]+) items");
    private static final Pattern SCANNING = Pattern.compile("Looking in ([0-9]{1,9}) folders?…");
    private static final Pattern SCANNED = Pattern.compile("Done: ([0-9]{1,9}) games? in your library[.] Tap to read the folders again[.]");
    private static final Pattern FRAME_RATE = Pattern.compile("([0-9]{1,4}) fps");
    private static final Pattern COUNT = Pattern.compile("([0-9]{1,9}) (seconds?|saves?|Miis?, shared by every user)");

    private static Map<String, Integer> terms(Resources r) {
        Map<String, Integer> ready = dictionary;
        if (ready != null) return ready;
        synchronized (AppText.class) {
            if (dictionary != null) return dictionary;
            Map<String, Integer> values = new HashMap<>();
            try (XmlResourceParser xml = r.getXml(R.xml.ui_labels)) {
                while (xml.next() != XmlResourceParser.END_DOCUMENT) {
                    if (xml.getEventType() != XmlResourceParser.START_TAG) continue;
                    String key = xml.getAttributeValue(null, "key");
                    if (key == null) continue;
                    values.put(key, xml.getAttributeResourceValue(null, "text", 0));
                    int help = xml.getAttributeResourceValue(null, "help", 0);
                    if (help != 0) values.put("help/" + key, help);
                }
            } catch (IOException | XmlPullParserException e) {
                throw new IllegalStateException("Invalid launcher translations", e);
            }
            dictionary = Collections.unmodifiableMap(values);
            return dictionary;
        }
    }

    // Only use this adapter for the fixed names and messages returned by the platform-independent models.
    // File paths, user input, game titles and hardware names go straight to the view.
    public static String display(Context c, String english) {
        if (english == null || english.isEmpty()) return english;
        return display(AppLanguage.resources(c), english);
    }

    private static String display(Resources r, String english) {
        Integer id = terms(r).get(english);
        if (id != null) return r.getString(id);
        String prefix = "Phone's language" + SEPARATOR;
        if (english.startsWith(prefix))
            return r.getString(R.string.ui_device_language, display(r, english.substring(prefix.length())));
        Matcher m = FRAME_RATE.matcher(english);
        if (m.matches()) return r.getString(R.string.setting_frame_rate_value, Integer.parseInt(m.group(1)));
        m = COUNT.matcher(english);
        if (m.matches()) {
            String unit = m.group(2);
            return count(r, unit.startsWith("second") ? R.plurals.ui_seconds
                    : unit.startsWith("save") ? R.plurals.ui_saves : R.plurals.ui_miis, m.group(1));
        }
        m = STEP.matcher(english);
        if (m.matches()) return r.getString(R.string.look_setup_step, m.group(1), m.group(2));
        m = FOUND.matcher(english);
        if (m.matches()) return count(r, R.plurals.ui_found, m.group(1));
        m = OVERLAY.matcher(english);
        if (m.matches()) return r.getString(R.string.ui_overlay_items, m.group(1), m.group(2));
        m = SCANNING.matcher(english);
        if (m.matches()) return count(r, R.plurals.ui_scanning, m.group(1));
        m = SCANNED.matcher(english);
        if (m.matches()) return count(r, R.plurals.ui_scanned, m.group(1));
        if (english.startsWith("What is new in ")) return r.getString(R.string.ui_whats_new, english.substring("What is new in ".length()));
        if (english.startsWith("Peanuts Native ") && english.endsWith(SEPARATOR + "release app only"))
            return r.getString(R.string.ui_release_only, english.substring(0, english.lastIndexOf(SEPARATOR)));
        if (english.startsWith("Firmware added from ")) return r.getString(R.string.ui_firmware_source, english.substring("Firmware added from ".length()));
        if (english.startsWith("On" + SEPARATOR)) return r.getString(R.string.ui_on_detail, english.substring(2 + SEPARATOR.length()));
        return english;
    }

    private static String count(Resources r, int id, String number) {
        return r.getQuantityString(id, Integer.parseInt(number), number);
    }

    public static String[] labels(Context c, String[] english) {
        String[] out = english.clone();
        for (int i = 0; i < out.length; i++) out[i] = display(c, out[i]);
        return out;
    }

    static String position(Context c, String place) {
        int at = place.indexOf(" of ");
        return at < 0 ? place : ui(c, R.string.library_position, place.substring(0, at), place.substring(at + 4));
    }

    static String help(Context c, String key, String fallback) {
        Resources r = AppLanguage.resources(c);
        Integer id = terms(r).get("help/" + key);
        return id == null ? fallback : r.getString(id);
    }

    static String search(Resources r, String key, String section, String group, CharSequence value) {
        Map<String, Integer> words = terms(r);
        StringBuilder text = new StringBuilder();
        for (String word : new String[]{key, section, group, "help/" + key}) {
            Integer id = words.get(word);
            if (id != null) text.append(' ').append(r.getString(id));
        }
        if (value != null && value.length() != 0) text.append(' ').append(display(r, value.toString()));
        return text.toString();
    }
}
