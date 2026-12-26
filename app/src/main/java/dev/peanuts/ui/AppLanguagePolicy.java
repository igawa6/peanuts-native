package dev.peanuts.ui;

import java.util.List;
import java.util.Locale;

/** Launcher language selection. The picker order never determines the stored tag or fallback. */
final class AppLanguagePolicy {
    static final String SYSTEM = "", ENGLISH = "en";
    final List<String> tags;

    AppLanguagePolicy(List<String> tags) {
        this.tags = List.copyOf(tags);
    }

    String valid(String tag) { return tag != null && tags.contains(tag) ? tag : SYSTEM; }

    int index(String tag) { return tag == null ? 0 : tags.indexOf(tag) + 1; }

    String supported(Locale locale) {
        if (locale == null) return SYSTEM;
        String language = locale.getLanguage();
        String script = locale.getScript();
        String country = locale.getCountry();
        if ("zh".equals(language) && script.isEmpty())
            script = "TW".equals(country) || "HK".equals(country) || "MO".equals(country) ? "Hant" : "Hans";
        String exact = valid(locale.toLanguageTag());
        if (!exact.isEmpty()) return exact;
        if (!script.isEmpty()) {
            String scripted = valid(language + "-" + script);
            if (!scripted.isEmpty()) return scripted;
        }
        if (!country.isEmpty()) {
            String region = valid(language + "-" + country);
            if (!region.isEmpty()) return region;
        }
        return valid(language);
    }

    String resolve(String choice, Iterable<Locale> system) {
        String selected = valid(choice);
        if (!selected.isEmpty()) return selected;
        for (Locale locale : system) {
            String match = supported(locale);
            if (!match.isEmpty()) return match;
        }
        return ENGLISH;
    }
}
