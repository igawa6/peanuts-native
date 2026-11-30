# dev.peanuts.ui — the library inside Banana's Home

Banana's Home (`dev.nxnative.android.MainActivity`) is the one home: its game box is filled by `Library.fill`, its Settings page starts with `LibrarySettings.add`,
its pickers' results pass through `LibrarySettings.result`, its Manage sheet has one Peanuts row (`GameSheet.open`). The look comes from `PUi`, a verbatim copy of
upstream's package-private `Ui` on the same `R.color`/`R.drawable` resources (`diff Ui.java PUi.java | grep -v '^[<>] *\(package\|import dev\|public\)'` is the
drift check; re-copy when upstream changes `Ui.java`). The five `dev.peanuts.ui.Feel` lines of `Ui.java` (marked `PEANUTS`) are not copied: Peanuts' screens
call `Haptics` themselves, and both would play.

## Upstream hooks (each one line, tagged `PEANUTS`)

| File | Hook |
|---|---|
| `MainActivity.build()` | `Ui.page(this, frame, 900)` — 640 → 900 dp: four covers per row on a handheld |
| `MainActivity.buildSettings()` | `dev.peanuts.ui.LibrarySettings.add(this, content);` before the Updates section |
| `MainActivity.buildSettings()` | `dev.peanuts.ui.SettingsPage.lay(this, content);` last: the rows into the ten sections (`SettingsSections`), a sidebar or a drawer of them |
| `MainActivity.refresh()` | `dev.peanuts.ui.Library.fill(this, gameBox, games, Ondevice.cardView(), Ondevice::shows, this::gameCard, this::manage, this::refresh);` in place of the "Your games" block |
| `MainActivity.manage()` | the `🔨 Build again` row → `dev.peanuts.ui.GameSheet.open(this, g.titleId)` |
| `MainActivity.onActivityResult()` | `if (dev.peanuts.ui.LibrarySettings.result(this, request, result, data)) return;` first (requests 60–66) |
| `AndroidManifest.xml` | `CatalogActivity` under `@style/Theme.Banana`; no Peanuts launcher entry (MainActivity keeps LAUNCHER) |
| `src/ondevice/AndroidManifest.xml` | the `BuildService` line (import → Prepare → companion) |

`gameCard`, `manage`, `refresh` stay private in MainActivity: the hook passes them as method references (`addGame` stays in MainActivity, unused by Home since SPEC3).

## Pieces

- `HomeViews`, `HomeShelf`, `HomeDock`, `CoverMarks`, `Hammer` — Home's five views (Grid, Row, Compact, Carousel, Covers), Row's and Carousel's strip, the
  phone's dock (Find's field, the pinned tabs, the view's name, Covers' name bar), the covers' marks (the building pill with the hammer, the NO SUPPORT
  tape). `MainActivity.buildHome`'s Peanuts block adds `Library.headerTools` (Find, Sort, View, Build all) before Screens off.
- `Library` — Home's game box (SPEC3): the filter row (All · Building · Ready · Build needed · Not Supported Yet, Find; Building only while a build or
  upstream's Prepare runs, its count in banana), then one cover grid (PUi.tile at cell size with the NACP icon, four columns on a handheld, the state on the cover,
  the name under it; Building → Ready by last played → Build needed A–Z → Not Supported Yet A–Z, no sections). Tap = Play (`Upstream.launch`, Banana's
  `MainActivity.launch` by reflection) for a ready listed game, the sheet otherwise; long press / Y = Banana's Manage (listed) or the sheet (scanned); L/R shoulders
  = previous/next filter. The Building filter holds the full cards (the build card, upstream's Ondevice card) two per row; in All the building game is a cover with
  a progress strip and a `Building · N %` chip that opens that filter. The first-run card when no game folder is set; the scan (`LibraryScanner`) and the catalog
  (`CompanionPort`) off the main thread; a scanned game that is ready goes into upstream's list (`Upstream.addToList`) so Play and Manage are Banana's own.
- `GameSheet` — the game's dialog: Base / Update / DLC / Companion rows, Build or Rebuild, Import again… for a game whose base is a .nup (the .nup made anew from the dumps, `dev.peanuts.build.Reimport`), Add keys… when prod.keys are missing. Its Choose/Add pickers come back
  through `LibrarySettings.result` (requests 65, 66).
- `LibrarySettings` — Settings › Library: folders, keys, firmware, Rescan, Haptics (System / Off), Motion (System / Reduced), Companions; the pickers
  (also the first-run card's and the sheet's).
- `SettingsPage`, `SettingsSections`, `Icons` — Settings in ten sections: the table of which row goes where (by title; a row it does not know goes to
  the section of its old heading, under More), the page that shows one section (a sidebar on a window 600 dp wide or more, a drawer on a phone), and the
  Peanuts icons (`pi_*` drawables, their two colours from a style; found by name, so a build without the Peanuts resources keeps its emoji).
- `SettingsHelp` — what each Settings row does and its app default, for the second display's explanation of the row the focus is on
  (`BottomScreen.explain`, `BottomPanel`'s explanation page).
- `AboutPage`, `AboutData`, `Cracked`, `CrackedCount`, `CrackedPeanut`, `Crack`, `PeanutArt` — Settings › About and Peanuts cracked: the four tabs, the
  count and its rules (upstream's tap counter plus builds, shaders, play time and firsts), the app's peanut (PrepareCover's, shared), cracked open on About
  and on a tapped background peanut (`BananaBackgroundView.drawBanana`'s one PEANUTS line).
- `SettingsSearch`, `AdvancedPort` — Settings' one search: the matching and order (Advanced's rule over every row), and Advanced's own search and page
  reached by reflection (`AdvancedSettings.table`, `AdvancedTable.visible`, `MainActivity.openAdvanced`).
- `Haptics`, `Motion`: the launcher's feedback, six haptic words (TICK, CLICK, HEAVY, EDGE, DONE, REJECT) and six motion tokens (SNAP, FOCUS, ENTER, EXIT,
  EMPHASIS, PROGRESS), called from `Library`, `GameSheet`, `LibrarySettings` and `CompanionVersions`, never from inside `PUi` (it stays a verbatim copy). No
  upstream hook: the D-pad's focus haptic rides on the key listeners the library's own views have, the app-in-front flag and the focus after a game on
  activity lifecycle callbacks `Library.fill` registers, and the sheet and launch animations are resources in `src/peanuts/res` found by name. Animations
  write alpha, translation and scale only, and none runs while a direction is held. `Library.render` skips a rebuild that would show the same thing, and a
  rebuild keeps the focus (by title ID) and the scroll position.
- `Feel`: the same words and tokens for the pages upstream draws (a game's page, held cover; Settings and Home's cards through the same widgets), called from
  marked one-line hooks in upstream's `Ui`, `PadFocus`, `MainActivity` and `GameSettings` and from `dev.peanuts.settings`. The table: `dev/peanuts/settings/HOOKS.md`,
  section 4. `Haptics` and `Motion` themselves still take no upstream hook.
- `LibraryScanner`, `Upstream`, `CompanionPort`, `ImporterPort` — as before (reflection into upstream and the sibling Peanuts packages).
- `Themes`, `ThemeStart`, `Backdrop`, `ThemePage`, `ThemeRing` — Settings › App › Look › Theme. `Themes` holds the chosen theme and puts its
  `PeanutsColors.*` style (src/peanuts/res/values/peanuts_themes.xml) on a theme; `ThemeStart` (a provider per process) does it for every activity
  before its views, the Peanuts presentations call `Themes.apply` themselves. Banana's `bn_*` colours are theme colour lists in the overlay, so `Ui` and
  `PUi` stay as they are. `Backdrop` draws the theme's background in `BananaBackgroundView` (three PEANUTS lines) as one field over both screens
  (`BackgroundFlow.place`); `ThemePage` is the page of cards (the bottom screen stays with it, `AppScreens`, and is made again in a chosen theme,
  `BottomScreen.restyle`); `ThemeRing` the round ring of a starting game (StartView). `peanuts/tests/test_themes.py`.
- `GameArt`, `CustomTheme`, `Shade`, `GamePictures` — the Game art and Custom themes and a game's own pictures. `GameArt` hears the focused cover from
  `BottomScreen.focus` (else the game played last, `RecentGames.latest`) and gives `Backdrop` its blurred, dimmed picture; `CustomTheme` keeps Custom's
  picture or colour, ground, accent, dim and both-screens switch (its own preferences, `peanuts_custom`), and `Themes.colours` puts its ground and accent
  styles on (`PeanutsGround.*`, `PeanutsAccent.*`); `Shade` reads, blurs and measures the pictures (quiet text 4.5 : 1 on every part). `GamePictures` is
  Game options › Pictures (`GamePage`, Game options area): a chosen cover takes the place of `files/icons/<title ID>.png`, the game's own kept beside
  it; its picker results come back through `LibrarySettings.result` (88, 89). One upstream line: `InGamePanel` keeps a chosen cover over the game's own icon.
- `Winter`, `ThemeUnlock` — Winter, the limited theme. `ThemeUnlock` reads the file Theme › Import takes (a zip with `peanuts-unlock.txt`, made by
  `peanuts/scripts/theme_unlock.py`) and checks its code against the SHA-256 in `KNOWN`; `Themes.unlock` keeps it (`peanuts_unlocks`) and `Themes.shown`
  puts the unlocked theme first on the Theme page. `Winter` draws its snowy night for `Backdrop` (and a puff of snow at a tap, `Backdrop.taps`), its
  wreath for `ThemeRing` and its candy-cane fill for `Strip`.

## Launching a Ready game

Upstream's own card (Play → `MainActivity.launch`). `GameEnv.ensureFonts`/`ensureBuildId` run for every ready game after each scan, so the env is set before Play.
