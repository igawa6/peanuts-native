# Build kits

A game's build kit is what the app needs to build that one game: its profile's tables (`dm/games/<title ID>/`: `shader_map.tsv`,
`shader_pairs.tsv`, `game.tsv`, `patches.py` and the rest) and its play files (`profiles/<title ID>.profile.bin`, `.seed`, `.programs`).
Most of the APK used to be these tables, for every game, whether the player had the game or not.

## Two kinds of APK

| | `-PnxKits=bundled` | `-PnxKits=remote` |
|---|---|---|
| Default for | every build but the release: dev, test, CI, `-PnxGames` bring-up apps, the fake engine | `-PnxRelease` |
| `tools.zip` | every game's `dm/games/<title ID>/` | each game's `game.tsv` only (`PackCheck`), and every `patches.py` (`patch_nso.py` loads them all) |
| A build | reads the tables from `tools.zip` | gets the game's kit first, then reads it |
| Settings › App | as before | **Build kits** under Updates |

A remote APK is about 59 MB smaller for 95 games, and a game added later costs about 6 KB in it.

## The kit and the manifest

`./gradlew nxKits` (in `android/app`, with the release's `-PnxGames` and `-PnxVersion`) writes into `build/nxkits`:

- `kit-<title ID>-<first 12 hex digits of its SHA-256>.zip`: the game's files at the paths a bundled APK has them, and `kit.tsv`
  (format, title ID, the profile's schema, the build and play digests, each file's SHA-256). Fixed entry times and no app version or commit
  in it: the same files make the same bytes, so a kit that did not change between two releases keeps its name and is not downloaded again.
- `kits-<version>.tsv`, the manifest: a first line `# build kits`, `format 1`, `app <version>`, `commit <commit>`, then one row a game:
  title ID, rev, file, size, SHA-256. A remote APK carries it as `assets/kits/manifest.tsv`.

The app uses a manifest only when it is well formed and for its own version. A fetched one (a fix) comes before the APK's.

## Publishing

`peanuts/scripts/release-kits.sh <version>` puts the kits and the manifest on the `kits` pre-release of this repository. It uploads only
kits that are not there yet and gives a changed kit the next rev. A fix of a game's tables is a new `nxKits` run from the release's tree
with the fixed profile, then the script again: the new manifest replaces the old one, and phones use it at their next build. A fix must not
change the tools, since the app version's own tools and host read the kit.

## In the app (`dev.peanuts.build.Kits`)

- **Build**: before anything is imported, `Kits.fetch` gets this version's newest manifest (four seconds at most, the one in hand
  otherwise), then the game's kit when the cache lacks it, from
  `https://github.com/igawa6/peanuts-native/releases/download/kits/<file>`. The SHA-256 must match the manifest's, or the file is not used.
  A failure stops the build before anything is written (`BuildListener.NO_KIT`): the card offers **Try again** and **Use a kit file…**.
- **The packer**: `Kits.place` puts the kit's `dm/games/<title ID>/` over the game's folder of the unpacked tools before the first step, so
  every tool finds the profile where it looks.
- **The launcher's readers** (`RuntimeShaders`, `Prepare`) read `Kits.tables`: the kit, or `tools.zip` in a bundled APK.
- **Play** needs no kit: the build keeps the game's pairs, the kit's `profile.bin`, seed and programs, and which kit it was (`kit.tsv`) in
  `<pack>/kit/` (`Kits.keep`), and `GenericProfile` plays with them; a mod build's own `<pack>/profile.bin` still comes first.
- **Fixes**: each manifest row has two digests, one over what a build reads (`dm/games/`) and one over what play reads (`profiles/`).
  Once a start, when a game is built, the app fetches this version's newest manifest (`KitsAhead`). A newer kit that changes only the
  play files is applied at once (`<pack>/kit/` replaced). One that changes what a build reads shows on the cover, "A fix is ready", and a tap
  asks: **Rebuild now** (Prepare redoes code and shaders, which keep what did not change) or **Play now**, which asks again the next day.
- **More versions without an app update**: with the manifest the app fetches this version's game index (`kits-index-<version>.tsv`: the
  `NX_PROFILES` rows). Its rows replace the APK's rows of the same games (`Kits.index`, read by `Profile.all` in every process from the next
  start), so a fix that adds a build row to a game's `game.tsv` makes that game version buildable and playable at once. It never adds a game.
- **What's new**: the app fetches `kits-history.tsv` too (the APK carries one), and the game sheet's Build kit row and the fix question
  show a game's kits, newest first, with what each changed and the one its pack was built with.
- **Build all** fetches the kits of every queued game in one go before the first build.
- **Builds with mods** get the game's kit first too.
- **Ready ahead** (`KitsAhead`, Settings › App › Build kits): **For my games** (the default) keeps the library's games' kits on the
  phone, **For all games** every game's, **Only when I build** none. A daily check on Wi-Fi, or on any network with **Use mobile data**,
  and one check when a scan finds a new game.
- **Use a kit file…**: a kit downloaded on another device. It is checked when the APK's manifest or the last one fetched names its
  SHA-256. A file no manifest names is taken only when it holds no Python at all and has the app's own `game.tsv` and play files byte for
  byte, so only the tables differ: a kit's `patches.py` runs inside the app, and `game.tsv`'s rows become the game's environment. It is
  "Not checked": builds of the game use it and say so, no fix is asked about meanwhile, and Settings › App › Build kits stops using it.
- The cache is `files/peanuts/kits/<sha256>.zip`. After an app update, kits no manifest of the new version names are removed.
- **A pack made on a computer** (`peanuts/scripts/peanuts_build.py`) gets `<pack>/kit/pairs.bin` from the checkout's tables, with the same rule, so
  a remote app plays it with the whole preparing list and no kit.

## Privacy

GitHub sees the phone's address and which kits it downloads. The manifest is the same file for everyone. Nothing is uploaded.
