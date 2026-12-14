# LEGO DC Super-Villains (`010070D009FEC000`)

The base game, build IDs below, SDK 4.4.0. TT Games' own engine (Nu2: DAT archives, NuUbershader), the engine of [LEGO CITY UNDERCOVER](../010085500130A000/README.md#for-the-next-tt-games-title) and [LEGO MARVEL Super Heroes](../01006F600FFC8000/README.md), on NVN. Modules `main`, `subsdk0` (GLSLC, NVN's run-time GLSL compiler), `subsdk1` (NintendoSDK_movie) and `sdk`.

## Status

- Plays: it boots, runs the menus and the first mission of a new game (2026-12-04).
- 60 fps with the launcher's frame limit: median 59.8 to 60.1 fps, game speed 0.98 of real time (the sound follows the game's pace line), dips to 54 to 55 fps in dense areas (about 2,700 draws, GPU busy p50 10 ms, p90 20 ms).
- 30 fps is the game's own rate (present interval 2), with the GPU about half busy (p50 8.5 ms).

## Tested on

AYN Odin 2 Portal (Snapdragon 8 Gen 2, Adreno 740, 8 GB, Android 13), Mesa Turnip T30.

## Builds

| Module | Build ID |
|---|---|
| `main` | `711c52fc37606d4594ffef32c9d9ce40` |
| `subsdk0` | `3758eb95355911f578cd54846e006a5a` |
| `subsdk1` | `b9f54e24ea38aa8a4971f3ca35d60955` |
| `sdk` | `9de92bad67c4150268943ab4843ace65` |

The dump has no control data, so the display version is not known (`?` in the `build` row). Its RomFS holds `PATCH.DAT` beside `GAME.DAT` to `GAME5.DAT`, so it may already be an update; the build IDs are what the profile is keyed by.

## Files and shaders

- RomFS: `GAME.DAT`, `GAME0.DAT` to `GAME5.DAT` and `PATCH.DAT` (11.3 GB together); no loose files.
- The shaders are single stage BNSH files in the DAT archives' `.nnx_shaders` resources, read as for LEGO CITY UNDERCOVER ([BNSH files in TT Games' DAT archives](../../../peanuts-docs/reference/shaders.md#bnsh-files-in-tt-games-dat-archives)). This game's archives have index version -12, which the reader did not know: `shader_split.py` on the RomFS and `main`: 13,959 shaders (pixel 10,589, vertex 3,370), 13,498 from the DATs and 461 from `main`'s GLSLC outputs; no variation pairs, no `[RED]` line.
- As in the other TT Games titles, the engine can compile a shader its caches lack at run time through `subsdk0`'s GLSLC; such a key would be missing from the shader map.

## Open

- Rates above 60 are offered by `fps_limit_max 120` as experimental (`fps_limit_present 1`) and are not measured.
- A save made on PC does not load. The container and its checksum are understood; the PC body (save version 28, this build writes 27) is not.
- Refused joins of the big pool. A few `[RED] vk: memory pool …: … (a command naming an address in a shader-code pool) lies across 2 of its parts, …, which are not joined (more than DM_VK_PLACE_JOIN_MB)` lines per run (8 in a 4 minute run at the default cap), with ranges of 1.5 MB or less that lie across the end of a segment the earlier joins had already made. With `DM_VK_PLACE_JOIN_MB=512` there were 5, and the refused runs had grown to 640 and 832 MB, so a larger cap only delays them and makes each join longer; no `place_join_mb` key is set. The growth is the one described in [Joins for textures grow one segment until a join is refused](../../../peanuts-docs/reference/memory.md#joins-for-textures-grow-one-segment-until-a-join-is-refused-android), here reached through commands and a buffer to texture copy's destination. No glitch was looked for on screen.
- 60 fps dips in dense areas; the open world (the hub) has not been played.
- The Qualcomm system driver has not been run.
- The display version of the files, and whether `PATCH.DAT` is an update's, are not known.

## Found on this game

- [BNSH files in TT Games' DAT archives](../../../peanuts-docs/reference/shaders.md#bnsh-files-in-tt-games-dat-archives): index version -12.
