"""Read Android source with the default display text for checks of English copy and its call site."""
from functools import lru_cache
from pathlib import Path
import re
import xml.etree.ElementTree as ET


@lru_cache(maxsize=1)
def default_strings():
    root = Path(__file__).resolve().parents[2] / "app/src/main/res/values"
    return {s.get("name"): s.text.removeprefix('"').removesuffix('"').replace("\\'", "'").replace("\\u0020", " ")
            for path in root.glob("*.xml") for s in ET.parse(path).findall("string") if s.text}


def with_labels(source):
    """Resolve fixed labels and simple one-argument templates at their use site.

    Leave other Java expressions intact so their wiring can be checked directly.
    """
    strings = default_strings()

    def resolve(match):
        key, argument = match.groups()
        if key not in strings:
            return match[0]
        text = strings[key]
        if not argument:
            return '"' + text + '"'
        parts = re.split(r'%1\$[sd]', text)
        if len(parts) != 2 or re.search(r'%[2-9]\$', text):
            return match[0]
        before, after = parts
        return (('"' + before + '" + ') if before else '') + argument + ((' + "' + after + '"') if after else '')

    return re.sub(r'\bui\([\w.]+(?:\(\))?, R\.string\.(\w+)(?:, ([\w.]+(?:\([^()\n]*\))?))?\)', resolve, source)


def android_stubs(folder):
    """Provide the app resource IDs and UI entry point to isolated javac tests without Gradle."""
    src = Path(folder)
    app = Path(__file__).resolve().parents[2] / "app/src/main/res/values"
    ids = [i.get("name") for path in app.glob("*.xml")
           for i in ET.parse(path).findall("item") if i.get("type") == "id"]
    r = src / "R.java"
    r.write_text("package dev.peanuts.app;\npublic final class R {\n"
                 "  public static class string { public static int " + ", ".join(default_strings()) + "; }\n"
                 "  public static class id { public static int " + ", ".join(ids) + "; }\n"
                 "}\n", encoding="utf-8")
    ui = src / "AppText.java"
    ui.write_text("""package dev.peanuts.ui;
public final class AppText {
    public static String ui(android.content.Context c, int id, Object... args) {
        return c.getString(id, args);
    }
    public static String display(android.content.Context c, String english) { return english; }
}
""", encoding="utf-8")
    return [str(r), str(ui)]
