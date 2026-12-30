package dev.peanuts.ui;

import android.content.res.Resources;
import android.content.res.XmlResourceParser;

import dev.peanuts.app.R;

import org.xmlpull.v1.XmlPullParserException;

import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

/** The same locale-config the Android settings screen reads, including on Android 12. */
final class AppLanguageCatalog {
    private static AppLanguagePolicy policy;

    private AppLanguageCatalog() {}

    static synchronized AppLanguagePolicy get(Resources resources) {
        if (policy != null) return policy;
        List<String> tags = new ArrayList<>();
        try (XmlResourceParser xml = resources.getXml(R.xml.ui_locales)) {
            while (xml.next() != XmlResourceParser.END_DOCUMENT) {
                if (xml.getEventType() == XmlResourceParser.START_TAG && "locale".equals(xml.getName()))
                    tags.add(xml.getAttributeValue("http://schemas.android.com/apk/res/android", "name"));
            }
        } catch (IOException | XmlPullParserException e) {
            throw new IllegalStateException("Invalid launcher locale list", e);
        }
        policy = new AppLanguagePolicy(tags);
        return policy;
    }
}
