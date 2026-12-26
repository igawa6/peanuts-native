"""App-language policy and language isolation checks for Peanuts Native."""
import re
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
APP = REPO / "app/src/main/java/dev/peanuts/app"
UI = REPO / "app/src/main/java/dev/peanuts/ui"
JAVA_TEST = REPO / "app/src/jvmtest/java/dev/peanuts/ui/AppLanguagePolicyJvmTest.java"


@unittest.skipUnless(shutil.which("javac") and shutil.which("java"), "no JDK")
class Policy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = tempfile.mkdtemp(prefix="app_language_")
        subprocess.run(["javac", "-encoding", "UTF-8", "-Xlint:all", "-Werror", "-d", cls.out,
                        str(UI / "AppLanguagePolicy.java"), str(JAVA_TEST)], check=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.out, ignore_errors=True)

    def test_locale_matrix(self):
        config = ET.parse(REPO / "app/src/main/res/xml/ui_locales.xml")
        tags = [x.attrib["{http://schemas.android.com/apk/res/android}name"] for x in config.findall("locale")]
        result = subprocess.run(["java", "-cp", self.out, "dev.peanuts.ui.AppLanguagePolicyJvmTest", *tags],
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "ok 45")


class Source(unittest.TestCase):
    def read(self, base, file):
        return (base / file).read_text(encoding="utf-8")

    def test_app_choice_uses_native_api_33_and_legacy_api_31(self):
        source = self.read(UI, "AppLanguage.java")
        self.assertIn("Build.VERSION.SDK_INT >= 33", source)
        self.assertIn("lm.getApplicationLocales()", source)
        self.assertIn("lm.setApplicationLocales(LocaleList.forLanguageTags(choice))", source)
        self.assertIn('getSharedPreferences("peanuts_ui_language"', source)
        self.assertIn("a.recreate()", source)
        self.assertIn("AppLanguage.migrate(this)", self.read(APP, "MainActivity.java"))

    def test_game_and_metadata_use_actual_system_locales(self):
        language = self.read(UI, "AppLanguage.java")
        self.assertIn("lm.getSystemLocales()", language)
        self.assertIn("Resources.getSystem().getConfiguration().getLocales()", language)
        self.assertIn("static String phoneTag() { return dev.peanuts.ui.AppLanguage.phoneTag(PathUtil.app); }",
                      self.read(APP, "GameSettings.java"))
        metadata = self.read(APP, "GameMeta.java")
        self.assertIn("String language = GameSettings.phoneTag()", metadata)
        self.assertIn("Nacp.read(control, language)", metadata)
        self.assertNotIn("Nacp.phoneLanguage()", metadata)
        android = "{http://schemas.android.com/apk/res/android}"
        manifest = ET.parse(REPO / "app/src/main/AndroidManifest.xml")
        game = manifest.find(f".//activity[@{android}name='.GameActivity']")
        self.assertIsNotNone(game)
        self.assertIn("|locale|layoutDirection", game.get(android + "configChanges"))

    def test_ui_choice_leaves_console_and_game_choices_alone(self):
        language = self.read(UI, "AppLanguage.java")
        self.assertNotIn("Prefs.consoleLang(", language)
        self.assertNotIn("Prefs.gameLang(", language)
        self.assertNotIn("Locale.setDefault(", language)
        self.assertIn("return own != null ? own : consoleLang(c);", self.read(APP, "Prefs.java"))
        game = self.read(APP, "GameActivity.java")
        self.assertIn("GameLanguage.env(Prefs.gameLang(this, id), GameSettings.phoneTag(), langs)", game)

    def test_language_row_has_stable_identity_and_multilingual_search(self):
        look = self.read(UI, "LookText.java")
        self.assertIn('row.view.setTag(R.id.settings_identity, key)', look)
        self.assertIn("terms.append(' ').append(languages)", look)
        page = self.read(UI, "SettingsPage.java")
        self.assertIn("LookText.identity(v)", page)
        self.assertIn("LookText.help(a, x.title)", page)
        self.assertIn("LookText.search(translations, x.title", page)
        self.assertIn("LookText.heading(a, label)", page)


class Resources(unittest.TestCase):
    RES = REPO / "app/src/main/res"
    TRANSLATIONS = ("values-b+zh+Hans", "values-b+zh+Hant", "values-ja",
                    "values-ko", "values-es", "values-fr", "values-de", "values-b+pt+BR")

    def entries(self, folder, file="look.xml"):
        root = ET.parse(self.RES / folder / file).getroot()
        out = {}
        for item in root:
            if item.tag not in ("string", "string-array", "plurals") or item.get("translatable") == "false":
                continue
            name = item.attrib["name"]
            self.assertNotIn(name, out)
            values = list(item) if item.tag in ("string-array", "plurals") else [item]
            self.assertTrue(values, name)
            self.assertTrue(all((v.text or "").strip() for v in values), name)
            self.assertFalse(any("\ufffd" in v.text for v in values), name)
            formats = [sorted(re.findall(r"%\d+\$[a-zA-Z]|%%", v.text)) for v in values]
            if item.tag == "plurals":
                self.assertIn("other", [v.attrib["quantity"] for v in values], name)
                self.assertTrue(all(args == formats[0] for args in formats), name)
                formats = formats[:1]
            out[name] = (item.tag, formats)
        return out

    def test_screen_text_and_format_arguments(self):
        defaults = {file.name for file in (self.RES / "values").glob("*.xml")
                    if any(el.tag in ("string", "string-array", "plurals") and el.get("translatable") != "false"
                           for el in ET.parse(file).getroot())}
        for folder in self.TRANSLATIONS:
            self.assertEqual(defaults, {file.name for file in (self.RES / folder).glob("*.xml")}, folder)
            for name in sorted(defaults):
                with self.subTest(locale=folder, file=name):
                    self.assertEqual(self.entries("values", name), self.entries(folder, name))

    def test_count_labels_use_android_plural_rules(self):
        for folder in ("values", *self.TRANSLATIONS):
            with self.subTest(locale=folder):
                counts = self.entries(folder, "ui_counts.xml")
                for key in ("cheats", "mods", "files", "groups", "phone_problems", "remove_items"):
                    self.assertEqual(counts["ui_" + key], ("plurals", [["%1$s"]]))
                self.assertEqual(counts["ui_miis_in_file"], ("plurals", [["%1$s", "%2$s"]]))

    def test_actions_are_bound_to_callbacks(self):
        src = REPO / "app/src/main/java/dev/peanuts"
        ask = (src / "ui/KitAsk.java").read_text(encoding="utf-8")
        self.assertIn("sheet.setPositiveButton(yes, (d, w) ->", ask)
        self.assertIn("sheet.setNeutralButton(mid, (d, w) ->", ask)
        self.assertNotIn("getText()", ask)
        self.assertIn("reset.setId(R.id.game_reset)", (src / "app/GameSettings.java").read_text(encoding="utf-8"))
        self.assertIn("v.getId() == R.id.game_reset", (src / "ui/GamePage.java").read_text(encoding="utf-8"))

    def test_game_controls_keep_their_identity_across_languages(self):
        src = REPO / "app/src/main/java/dev/peanuts"
        game = (src / "ui/GamePage.java").read_text(encoding="utf-8")
        settings = (src / "app/GameSettings.java").read_text(encoding="utf-8")
        for name in ("game_recommend_card", "game_shader_card"):
            self.assertIn(f"card.setId(R.id.{name})", settings)
            self.assertIn(f"card.getId() == R.id.{name}", game)
        panel = (src / "app/InGamePanel.java").read_text(encoding="utf-8")
        self.assertIn("it == quickRow", panel)
        self.assertNotIn(".equals(it.title())", panel)
        self.assertIn("v.getId() == R.id.panel_handle", panel)
        self.assertIn("handle.setId(R.id.panel_handle)", (src / "app/GameActivity.java").read_text(encoding="utf-8"))

    def test_resource_keys_arrays_and_format_arguments(self):
        english = self.entries("values")
        for folder in self.TRANSLATIONS:
            self.assertEqual(english, self.entries(folder), folder)
        self.assertEqual(len(english["look_home_options"][1]), 5)
        for key, (kind, values) in english.items():
            if kind == "string-array" and key.startswith("look_theme_"):
                self.assertEqual(len(values), 2, key)

    def test_frame_rate_cap_formats_the_numeric_value_and_accessible_label(self):
        for folder in ("values", *self.TRANSLATIONS):
            strings = self.entries(folder)
            self.assertEqual(strings["setting_frame_rate_value"], ("string", [["%1$d"]]))
            self.assertEqual(strings["setting_frame_rate_description"], ("string", [["%1$s", "%2$s"]]))
            for suffix in ("cap_title", "cap_help", "default", "own"):
                self.assertIn("setting_frame_rate_" + suffix, strings)
        source = (APP / "MainActivity.java").read_text(encoding="utf-8")
        self.assertIn("capRow.view.setTag(R.id.settings_identity, SettingKeys.FRAME_RATE_CAP)", source)
        self.assertIn("SettingsText.updateCap(capRow.view, Prefs.fpsCap(this))", source)
        render = (UI / "SettingsText.java").read_text(encoding="utf-8")
        self.assertIn("row.setTag(R.id.settings_cap_fps, fps)", render)
        self.assertIn("row.setContentDescription(r.getString(R.string.setting_frame_rate_description", render)

    def test_app_choices_have_both_values_help_and_accessible_text(self):
        english = self.entries("values", "settings.xml")
        for folder in self.TRANSLATIONS:
            self.assertEqual(english, self.entries(folder, "settings.xml"), folder)
        self.assertEqual(english["setting_choice_description"], ("string", [["%1$s", "%2$s"]]))
        for choice, states in {
                "haptics": ("system", "off"), "motion": ("system", "reduced"),
                "sounds": ("off", "on"), "mix_audio": ("off", "on")}.items():
            for suffix in ("title", "help", *states):
                self.assertIn(f"setting_{choice}_{suffix}", english)
        text = (UI / "SettingsText.java").read_text(encoding="utf-8")
        self.assertIn("row.view.setTag(R.id.settings_identity, key)", text)
        self.assertIn("row.view.setContentDescription(r.getString(R.string.setting_choice_description", text)
        self.assertIn("row.view.setTag(R.id.settings_choice_value, id)", text)
        look = (UI / "LookText.java").read_text(encoding="utf-8")
        self.assertIn("for (Resources r : translations)", look)
        self.assertIn("choice.terms(r, row)", look)

    def test_zh_settings_and_main_entries(self):
        root = ET.parse(self.RES / "xml/ui_labels.xml")
        rows = root.findall("label")
        names = {e.attrib["key"]: e.attrib["text"] for e in rows}
        self.assertEqual(len(rows), len(names))
        hints = {e.attrib["key"]: e.attrib["help"] for e in rows if "help" in e.attrib}
        translations = {}
        for file in (self.RES / "values-b+zh+Hans").glob("*.xml"):
            for item in ET.parse(file).findall("string"):
                key = "@string/" + item.attrib["name"]
                self.assertNotIn(key, translations)
                self.assertTrue((item.text or "").strip(), key)
                self.assertNotIn("\ufffd", item.text, key)
                translations[key] = item.text
        labels = {key: translations[ref] for key, ref in names.items()}
        self.assertFalse(set(hints.values()) - translations.keys())
        migrated = {"Theme", "Home view", "App language", "Haptics", "Motion", "Sounds",
                    "Play with other apps' sound", "Frame rate cap"}
        self.assertFalse(migrated & hints.keys())
        sections = (UI / "SettingsSections.java").read_text(encoding="utf-8")
        for regex in (r'new Section\("[^"]+", "([^"]+)"', r'new Group\("([^"]+)"', r'\br\("([^"]+)"'):
            keys = set(re.findall(regex, sections))
            self.assertTrue(keys)
            self.assertFalse(keys - labels.keys() - migrated)
        source = (UI / "SettingsHelp.java").read_text(encoding="utf-8")
        titles = set(re.findall(r'put\(m, "([^"]+)"', source))
        self.assertEqual(titles - migrated, hints.keys())
        self.assertFalse(titles - names.keys())
        for key in titles - migrated:
            self.assertEqual(hints[key], names[key].removesuffix("_title") + "_help")
        for file in ("settings_rows.xml", "ui_labels.xml", "ui_formats.xml"):
            self.assertEqual(self.entries("values", file), self.entries("values-b+zh+Hans", file))
        names = (APP / "GameLanguage.java").read_text(encoding="utf-8").split("String[] NAMES = {", 1)[1].split("};", 1)[0]
        self.assertFalse(set(re.findall(r'"([^"]+)"', names)) - labels.keys())
        self.assertIn("Phone's language", labels)
        for key in ["Find", "Sort", "View", "Build all", "Settings", "FAQ", "Set up", "Continue"]:
            self.assertRegex(labels[key], "[一-鿿]", key)

    def test_existing_strings_and_ingame_strings(self):
        for folder in self.TRANSLATIONS:
            self.assertEqual(self.entries("values", "strings.xml"), self.entries(folder, "strings.xml"), folder)
        def keys(folder):
            return {x.get("name") for x in ET.parse(self.RES / folder / "peanuts_ingame.xml").findall("string")}
        for folder in self.TRANSLATIONS:
            self.assertEqual(keys("values"), keys(folder), folder)

    def test_advertised_app_locales(self):
        android = "{http://schemas.android.com/apk/res/android}"
        app = ET.parse(self.RES.parent / "AndroidManifest.xml").find("application")
        ref = app.attrib[android + "localeConfig"].removeprefix("@")
        config = ET.parse(self.RES / (ref + ".xml"))
        self.assertEqual([x.attrib[android + "name"] for x in config.findall("locale")],
                         ["en", "zh-Hans", "zh-Hant", "ja", "ko", "es", "fr", "de", "pt-BR"])

    def test_language_autonyms_are_stable(self):
        for folder, name in [("values", "English"), ("values-b+zh+Hans", "简体中文"),
                             ("values-b+zh+Hant", "繁體中文"), ("values-ja", "日本語"),
                             ("values-ko", "한국어"), ("values-es", "Español"),
                             ("values-fr", "Français"), ("values-de", "Deutsch"),
                             ("values-b+pt+BR", "Português (Brasil)")]:
            root = ET.parse(self.RES / folder / "look.xml")
            self.assertEqual(root.find("string[@name='ui_language_name']").text, name)
        catalog = (UI / "AppLanguageCatalog.java").read_text(encoding="utf-8")
        self.assertIn("resources.getXml(R.xml.ui_locales)", catalog)
        picker = (UI / "AppLanguage.java").read_text(encoding="utf-8")
        self.assertIn("catalog.tags.get(which - 1)", picker)
        self.assertIn("catalog.index(selected(a))", picker)
