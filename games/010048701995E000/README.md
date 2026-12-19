# Luigi's Mansion 2 HD (`010048701995E000`)
<!-- games table row: sdk=16.2.4 | engine=Next Level Games' engine, 32-bit -->

The base game, 1.0.0 (`v0`), SDK 16.2.4. A **32-bit** (AArch32) game on Next Level Games' engine, the second one
here after Pikmin 3 Deluxe. Prepare translates its modules with the a32 translator
([`packer/a32`](../../packer/a32/README.md)) and the app's host runs them through `engine/host/a32`. Modules `main`, `subsdk0` (GLSLC, the
game's own shader compiler), `subsdk1` (its movie player) and `sdk`.

## Status

Playable on one phone: title, file select, saving, the whole opening, the bunker, the Front Yard, the garage and the first
rooms of Gloomy Manor, with sound. 30 fps, the game's own rate. The Guide's tip clips play.

## Tested on

2026-12-16, Retroid Pocket Duo (Adreno 722, 8 GB, Android 16), Turnip Duo v5.1 (Mesa 27.0.0-devel). The phone's own
Prepare made the pack from a `.nup` in about 12 min: 11 for the code, under 1 for the split and the shaders. On that
pack the title, the bunker, the Front Yard and the Guide's clips ran at 30 fps. A session of more than 10 min into the
mansion was played on a build before it, with the pack made on a PC: no crash, 1.65 GB of memory (PSS) after 10 min.

The capture start was run by hand with the same save, switches and buttons the app uses, and Prepare's second pass
took what it caught. The app's own Build from dumps, which chains the two, was not run.

## Builds

| Version | `main` | State |
|---|---|---|
| 1.0.0 (`v0`) | `a71ec0b9ff4f54cb41a5de4cf7472d89` | plays; the package the shader tables come from |

Updates are not listed and were not tried.

## Open

- Later missions and mansions, the bosses, a run of an hour or more.
- The ScareScraper, local and online.
- Languages other than English.
- Other phones, and Qualcomm's driver.

## What it needs

| Setting | Where | Why |
|---|---|---|
| `modules main subsdk0 subsdk1 sdk` | [`game.tsv`](game.tsv) | `main` imports from all of them |
| `baseline 4` | `game.tsv` | the current defaults |
| `shader_groups`, `capture_keys` | `game.tsv` | the clip player's two shaders are compiled by the game at the first tip clip, see below |
| `romfs_marker filemap.txt` | `game.tsv` | a file at the top of the RomFS |
| memory rows | `game.tsv` | the 64-bit layout's defaults; the 32-bit host lays out its own regions below 4 GB and does not read them |

The shader library is built from the tables here: 987 shaders (3 geometry, 492 vertex, 492 pixel). 985 come from
`materials/material_new.data`, whose programs hold all their stages together ('HSOG' blocks). The other two are the clip
player's.

The story scenes are drawn live. The only movies are 24 small clips (`art/movies`), shown in Pause, Guide. Their two shaders are
compiled at run time, so after Prepare the build starts the game once to catch them. On an empty save the opening
cannot be skipped, so this start takes about five minutes; the game finds its own way to the Guide
(`capture_keys`). Without the two shaders the clips stay grey and everything else is drawn.

## Found on this game

- [A capture start that ended before the game compiled its shaders](../../peanuts-docs/reference/packing.md#a-capture-start-that-ended-before-the-game-compiled-its-shaders-android)
