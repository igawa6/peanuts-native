package dev.peanuts.ui;

import java.util.Arrays;
import java.util.Collections;
import java.util.Locale;

public final class AppLanguagePolicyJvmTest {
    private static int count;
    private static AppLanguagePolicy policy;

    private static void equal(String expected, String actual) {
        count++;
        if (!expected.equals(actual)) throw new AssertionError("Expected " + expected + ", got " + actual);
    }

    private static String resolve(String choice, String... tags) {
        return policy.resolve(choice, Arrays.stream(tags).map(Locale::forLanguageTag).toList());
    }

    public static void main(String[] args) {
        policy = new AppLanguagePolicy(Arrays.asList(args));
        equal("", policy.valid(null));
        equal("en", resolve(null));
        equal("zh-Hans", resolve(null, "zh-CN"));
        equal("zh-Hans", resolve("", "zh-CN"));
        equal("zh-Hans", resolve(null, "zh"));
        equal("zh-Hans", resolve(null, "zh-SG"));
        equal("zh-Hans", resolve(null, "zh-Hans-SG"));
        equal("zh-Hans", resolve(null, "zh-Hans-TW"));
        equal("zh-Hans", resolve(null, "ar", "zh-Hans", "en-US"));
        equal("en", resolve(null, "it", "ar"));
        equal("zh-Hant", resolve(null, "zh-TW"));
        equal("zh-Hant", resolve(null, "zh-Hant"));
        equal("zh-Hant", resolve(null, "zh-MO"));
        equal("zh-Hant", resolve("unknown", "zh-TW"));
        equal("en", resolve("en", "zh-CN"));
        equal("zh-Hans", resolve("zh-Hans", "en-US"));
        equal("en", resolve("en"));
        equal("zh-Hans", resolve("zh-Hans"));
        equal("zh-Hant", resolve(null, "zh-HK", "en-US"));
        equal("zh-Hant", resolve(null, "zh-Hant-CN", "zh-SG"));
        equal("zh-Hant", resolve(null, "zh-Hant-CN", "en-US"));
        equal("zh-Hant", resolve("zh-Hant", "ja-JP"));
        equal("zh-Hans", resolve(null, "zh-Hans-HK"));
        equal("ja", resolve(null, "it-IT", "ja-JP", "zh-TW"));
        equal("ja", resolve("ja", "zh-Hans"));
        equal("ja", resolve("", "ja-Jpan-JP"));
        equal("en", resolve("en", "ja-JP"));
        equal("ja", resolve("unknown", "ja"));
        equal("ko", resolve(null, "ko-KR"));
        equal("es", resolve(null, "es-MX"));
        equal("fr", resolve(null, "fr-FR"));
        equal("de", resolve(null, "de-DE"));
        equal("pt-BR", resolve(null, "pt-BR"));
        for (String tag : args) {
            if (!policy.tags.get(policy.index(tag) - 1).equals(tag)) throw new AssertionError(tag);
        }
        policy = new AppLanguagePolicy(Arrays.asList("en", "zh-Hans"));
        equal("en", resolve(null, "zh-TW", "en-US"));
        equal("zh-Hans", resolve(null, "zh-Hant-CN", "zh-SG"));
        policy = new AppLanguagePolicy(Arrays.asList("zh-Hans", "ja", "zh-Hant", "en"));
        equal("en", resolve("en", "ja"));
        equal("zh-Hans", resolve("zh-Hans", "en"));
        equal("ja", resolve(null, "it", "ja-JP"));
        equal("zh-Hant", resolve(null, "zh-TW", "en-US"));
        equal("zh-Hant", resolve(null, "zh-Hant-CN"));
        equal("zh-Hans", resolve(null, "zh-Hans-TW"));
        equal("en", resolve(null, "fr"));
        equal("4", String.valueOf(policy.index("en")));
        equal("0", String.valueOf(policy.index("unknown")));
        Locale.setDefault(Locale.forLanguageTag("zh-Hans"));
        equal("en", policy.resolve("", Collections.singletonList(Locale.forLanguageTag("en-US"))));
        System.out.println("ok " + count);
    }
}
