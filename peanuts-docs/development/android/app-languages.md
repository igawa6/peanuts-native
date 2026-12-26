# Android app languages

Settings › App › Look › **App language** changes the text Peanuts Native displays. The game keeps its own
language setting. This guide explains how to register a language and migrate launcher settings to Android resources.

## Current behavior

The launcher offers **System default**, **English**, **简体中文**, **繁體中文**, **日本語**, **한국어**,
**Español**, **Français**, **Deutsch** and **Português (Brasil)**. The translations cover the same resource keys as the English defaults. These include first run,
Home, library, game details, settings, dialogs, the quick menu, the screen companion, users, themes,
controllers, drivers, builds, updates, help and diagnostics. Game names, file paths, device and driver
names and player-provided text retain their original values.

The [status log](../../project/status-log.md) separates the four-language checks on Android 12 and 14
emulators from the earlier English and Simplified Chinese checks on the AYANEO Pocket FIT. Check the quick
menu during gameplay and the companion on a physical second display separately.

| Concern | Current implementation |
|---|---|
| Language choice | [AppLanguage](../../../app/src/main/java/dev/peanuts/ui/AppLanguage.java) stores the choice in launcher preferences on Android 12 and 12L. Android 13 and later use `LocaleManager`. [AppLanguageCatalog](../../../app/src/main/java/dev/peanuts/ui/AppLanguageCatalog.java) reads the registered tags from the [Android locale list](../../../app/src/main/res/xml/ui_locales.xml) for both the picker and the matching policy. |
| System default | [AppLanguagePolicy](../../../app/src/main/java/dev/peanuts/ui/AppLanguagePolicy.java) scans the system language list in order. English is the fallback when none matches. An empty choice follows the system. |
| Labels and search | [LookText](../../../app/src/main/java/dev/peanuts/ui/LookText.java) uses [Android resources](../../../app/src/main/res/values/look.xml) for the Look group and the global frame rate cap. [App settings](../../../app/src/main/res/values/settings.xml) cover the Feel group and audio sharing. [AppText](../../../app/src/main/java/dev/peanuts/ui/AppText.java) maps fixed model labels and help to [resource IDs](../../../app/src/main/res/xml/ui_labels.xml). Settings search indexes labels and values in every registered language. It also recognizes the language names in the picker. |
| Game language | [GameSettings.phoneTag](../../../app/src/main/java/dev/peanuts/app/GameSettings.java) reads the device locale through `AppLanguage.phoneTag`. [GameLanguage](../../../app/src/main/java/dev/peanuts/app/GameLanguage.java) honors the per-game choice, then **Console language**, then the device language. The game's supported languages still determine the final fallback. [GameMeta](../../../app/src/main/java/dev/peanuts/app/GameMeta.java) uses the device locale to select and cache title metadata. |

Keep the language paths independent. Android can change the process default locale when the app language changes.
When both game and console choices are automatic, use the actual system locale. Title metadata uses the device locale. Leave the saved game preference,
game files, native language mapping and build outputs alone. Translate text owned by the APK, including its
in-game panel. Preserve game content, user names, file paths, device names, environment variables and raw logs.

## Migration progress

Phase 1 covers the locale list and Graphics › **Frame rate cap**. Phase 2 adds paired resources for the
launcher, settings, first run, library, builds, game pages, controls, users, drivers, mods, the quick menu,
second display, updates, help and error messages. Phase 3 adds Traditional Chinese and Japanese to the same screens.
Keep the same numbered arguments in each translation, including their types. Use Android plural
resources for counts so the language can select a complete phrase. See
[ui_counts.xml](../../../app/src/main/res/values/ui_counts.xml) and the translated files below.

Use the setting key or view ID for navigation, actions and controller focus. Keep game titles, file paths,
device names, driver identifiers, protocol values, logs and user content intact. The model label adapter
is for fixed app phrases only. Check populated game pages, the quick menu during play and a physical second
display separately from the empty launcher.

| Phase | Scope | Evidence to move on |
|---|---|---|
| 1. Language selection and resources | The picker and policy use the Android locale list. The global frame rate cap uses resource IDs. | [Device and emulator results](../../project/status-log.md) cover upgrades, cold starts, a renamed English label and focus across a language change. |
| 2. Complete the existing screens | English, Simplified Chinese, Traditional Chinese and Japanese resources cover launcher screens, dialogs and game controls. Player data, system prompts and technical identifiers remain unchanged. | The launcher probes cover switching, search, focus and relaunch. Check the quick menu during play, populated game pages and screen placement on a physical dual-screen companion. |
| 3. Add languages | The app includes Korean (`ko`), Spanish (`es`), French (`fr`), German (`de`) and Brazilian Portuguese (`pt-BR`). | Verify script matching, cross-language search, cold starts, unchanged game arguments and layout on both displays. |
| 4. Maintain coverage | Automate the checks below and report gaps per language and module. | A missing string, a malformed placeholder and a new hardcoded label each produce an actionable finding in a test fixture. |

### Keep language choices stable

Use the supported tags in `ui_locales.xml` to populate the picker and pass the list to the platform-independent
matching policy. Display each language in its own language. Keep **System default** as a separate choice that
clears the override. Persist tags, so reordering the picker cannot change an existing selection.

Preserve the one-time migration from Android 12. Import a valid legacy choice only when Android has no app
override. Remove the consumed preference so a subsequent system reset stays reset. Keep the current guard
against switching in the app during a build or running game. Refresh localized resources when the activity
changes, including when Android 12 reuses the window.

Match an explicit script first. Without a script, Chinese as used in Taiwan, Hong Kong and Macao
selects Traditional Chinese. Other Chinese regions default to Simplified Chinese. For example,
`zh-TW, en-US` resolves to `zh-Hant`, `zh-Hans-TW` stays Simplified Chinese and `ja-JP` selects `ja`.

### Migrate one setting

Use the global frame rate cap and **Play with other apps' sound** as complete examples. Keep each setting's English
command as an alias for its stable key.

1. Give the row a stable key in [SettingKeys](../../../app/src/main/java/dev/peanuts/ui/SettingKeys.java).
   The cap uses `graphics.frame_rate_cap` and accepts the old command `Frame rate cap`.
   [SettingsSections](../../../app/src/main/java/dev/peanuts/ui/SettingsSections.java) places the row
   in Graphics › Speed. [SettingsPage](../../../app/src/main/java/dev/peanuts/ui/SettingsPage.java)
   and [PagePlace](../../../app/src/main/java/dev/peanuts/ui/PagePlace.java) use its identity for
   navigation, help and focus.
2. Provide the title, help, value and accessibility text in every resource directory below.
   [SettingsText](../../../app/src/main/java/dev/peanuts/ui/SettingsText.java) formats the numeric
   cap for the row and picker. It updates the accessible description alongside the visible value.
   Preserve positional arguments such as `%1$d` when translating.
3. Index the old command and all translations. Check that **Frame rate cap**, **帧率上限**,
   **影格率上限** and **フレームレート上限** reach the same row. In landscape the field and close button share one line. The keyboard's Search action hides
   the keyboard to make room for the results.
4. Test with a temporary resource override that changes only the English title. Check the original command,
   the stable key and all search languages. Change the value, focus the row with the D-pad, then switch the
   app language. Confirm that focus, the current value and the localized description agree. Restore the normal
   resources and repeat the build.

For a setting with two states, use `SettingsText.Choice`. Bind the row to its key before Settings collects it.
Pass the saved preference to `update` when the page opens and after a change. Search uses the current value's
resource ID to look up that value in every registered language. The default stays separate from the current value.

| English command | Stable key | Values for false and true |
|---|---|---|
| Haptics | `app.haptics` | System, Off |
| Motion | `app.motion` | System, Reduced |
| Sounds | `app.sounds` | Off, On |
| Play with other apps' sound | `app.mix_audio` | Off, On |

## Registering a language

The picker displays each language in its own script. Use the existing resource directories as examples.

| Directory under [main resources](../../../app/src/main/res/) | Tag | Value of `ui_language_title` |
|---|---|---|
| `values/` | `en` | **App language** |
| `values-b+zh+Hans/` | `zh-Hans` | **应用语言** |
| `values-b+zh+Hant/` | `zh-Hant` | **應用程式語言** |
| `values-ja/` | `ja` | **アプリの言語** |
| `values-ko/` | `ko` | **한국어** |
| `values-es/` | `es` | **Español** |
| `values-fr/` | `fr` | **Français** |
| `values-de/` | `de` | **Deutsch** |
| `values-b+pt+BR/` | `pt-BR` | **Português (Brasil)** |

1. Create a resource directory using the Android locale qualifier. Mirror the translatable strings,
   arrays and plurals in the default resources, including the
   [in-game strings](../../../app/src/main/res/values/peanuts_ingame.xml). Keep styles in the default directory.
2. Translate complete messages, preserving argument positions and types. Check the fallback with one
   entry temporarily omitted in a test build. Restore it before review. An empty value produces a blank label.
3. Register the language tag in `ui_locales.xml` and set `ui_language_name` in the translated `look.xml`.
   Update the policy matrix and resource tests. Check that Android settings and the in-app picker agree.
4. Test a device using the new language with an English app and the reverse combination. Have a fluent
   reader check terminology, line breaks and button labels in context.

## Verification and recovery

Run the existing checks from the repository root with Python and a JDK available.

```sh
python -m unittest packer.tests.test_android_applanguage packer.tests.test_android_gamelanguage
python -m unittest tests.test_settings_search tests.test_settings_sections tests.test_settings_explain
python -m unittest tests.test_ui_sounds packer.tests.test_android_audiofocus
```

The [language tests](../../../packer/tests/test_android_applanguage.py) include the
[JVM policy matrix](../../../app/src/jvmtest/java/dev/peanuts/ui/AppLanguagePolicyJvmTest.java).
The tests compare translatable keys, array lengths, numbered arguments and escaped percent signs across
resource directories. They check for blank entries and duplicate keys within each file. Resource parity
alone cannot detect untranslated model labels or hardcoded UI text. Review those separately.

| Check | Expected result |
|---|---|
| Switching and upgrade | On Android 12 and 13 or later, change languages in both directions and return to **System default**. Cold-start after each choice. Re-selecting the same language leaves the activity in place. Test the Android override and legacy migration separately. |
| Navigation and display | Touch and controller input reach the same setting. Focus and section survive switching. Inspect long translations and larger fonts on the handheld and second display. Buttons remain readable and reachable. |
| Game isolation | Hold the device locale fixed and compare the saved console and game settings, automatic and explicit `DM_LANG` values and title metadata across UI languages. With an English US device and Chinese UI expect `en-US` on automatic. With a Simplified Chinese device and English UI expect `zh-Hans`. Set **Console language** to French and verify that a game on **Default** inherits French. A game pinned to Japanese keeps its own choice. Use a test case that supports each language. |
| Busy state | The in-app picker asks the user to wait during a build or a game. Check that an external Android locale change leaves a running session intact. |

Follow the [device testing guide](TESTING.md) and [project rules](../../../AGENTS.md) for real-device checks.
Record device, OS, driver, build, observation window and crash status. If a game runs, include its title and
logged build ID. Record launcher-only checks separately from gameplay results.

If a translation fails, switch to **English** or **System default** and revert the affected resource batch.
Before withdrawing a published locale, test an upgrade that maps the old choice to a supported selection and
clears a stale override. Preserve user data, game settings and existing builds.
