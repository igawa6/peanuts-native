# LEGO DC Super-Villains (`010070D009FEC000`)

The base game, build IDs below, SDK 4.4.0. TT Games' own engine (Nu2: DAT archives, NuUbershader), the engine of [LEGO CITY UNDERCOVER](../010085500130A000/README.md#for-the-next-tt-games-title) and [LEGO MARVEL Super Heroes](../01006F600FFC8000/README.md), on NVN. Modules `main`, `subsdk0` (GLSLC, NVN's run-time GLSL compiler), `subsdk1` (NintendoSDK_movie) and `sdk`.

**Status (current): plays on an Odin 2 Portal (Snapdragon 8 Gen 2, Adreno 740, Turnip T30), checked 2026-12-04.** It boots, runs the menus and the first mission (a new game), and the launcher's frame limit gives 60 fps: median 59.8 to 60.1 fps, game speed 0.98 of real time (the sound follows the game's pace line), dips to 54 to 55 fps in dense areas (about 2,700 draws, GPU busy p50 10 ms, p90 20 ms). The system driver has not been run. A save made on PC does not load (below).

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
- The shaders are single stage BNSH files in the DAT archives' `.nnx_shaders` resources, read as for LEGO CITY UNDERCOVER ([BNSH files in TT Games' DAT archives](../../../docs/reference/shaders.md#bnsh-files-in-tt-games-dat-archives)). This game's archives have index version -12, which the reader did not know: `shader_split.py` on the RomFS and `main`: 13,959 shaders (pixel 10,589, vertex 3,370), 13,498 from the DATs and 461 from `main`'s GLSLC outputs; no variation pairs, no `[RED]` line.
- As in the other TT Games titles, the engine can compile a shader its caches lack at run time through `subsdk0`'s GLSLC; such a key would be missing from the shader map.

## Memory

The survey's guess: `main` sets a heap of at most the pool minus 64 MB (`mem_reserve 0x100000000`, `app_pool 0xCD500000`); the NPDM declares no system resource (`sys_resource 0x0`). Not measured.

## Frame rate

The game presents at 30 (present interval 2) with the GPU about half busy (p50 8.5 ms). The profile offers the launcher's frame limit as LEGO CITY UNDERCOVER and LEGO MARVEL Super Heroes do (`fps_limit_present 1`, `fps_limit_max 120`), and the launcher starts this game at 60. At 60 the median is 59.8 fps with the game's speed at 0.98 of real time. The game is listed in `OWNED_BEFORE` in `dm/tools/tests/test_android_stats_cap.py`, which lists the games that start at 60.

## Saves

The game writes its saves under `save:/slot1/` (`game01`, `dlc01` to `dlc10`, `slotoptions1.save`, `slot1guid.throwaway`, `slot1.containerinfo`, and a `time` file the host side gives it) and `slot5/` (options). Each file has a header: u32 1, u32 0x8f12f25b, an 8 byte value, a u32 checksum (not a plain CRC32 over the payload; not found), the payload length; `game01`'s payload starts with 0x4dee7e53 and a version at +4.

- **Open: a save made on PC does not load.** A PC save (the `SLOT1` folder, file names in capitals with a `.SAVEGAMEDATA` extension, October 2018) copied in under the Switch names (lower case, no extension) shows its progress on the slot (33%), but Continue starts the first mission, and the game's next autosave overwrites `game01` with a fresh save. Its header differs from this build's own saves: the version at payload +4 is 28 (this build writes 27), the payload is 20 bytes longer (147,939 against 147,919), and the 8 byte value differs. The version difference is the likely cause; it is not isolated, and the checksum could not be reproduced, so a converted file cannot be written yet. The symbols in `main` are present (`LegoSaveGame::Serialise`, `NuSaveCore_HighestSlotSaveVersion`, one `SaveVersion` per subsystem), which is where to look.

## Open

- **Open: a PC save does not load** ([Saves](#saves)).
- **Open: refused joins of the big pool.** A few `[RED] vk: memory pool …: … (a command naming an address in a shader-code pool) lies across 2 of its parts, …, which are not joined (more than DM_VK_PLACE_JOIN_MB)` lines per run (8 in a 4 minute run at the default cap), with ranges of 1.5 MB or less that lie across the end of a segment the earlier joins had already made. With `DM_VK_PLACE_JOIN_MB=512` there were 5, and the refused runs had grown to 640 and 832 MB, so a larger cap only delays them and makes each join longer; no `place_join_mb` key is set. The growth is the one described in [Joins for textures grow one segment until a join is refused](../../../docs/reference/memory.md#joins-for-textures-grow-one-segment-until-a-join-is-refused-android), here reached through commands and a buffer to texture copy's destination. No glitch was looked for on screen.
- **Open: 60 fps in dense areas** dips to 54 to 55 fps (GPU p90 20 ms); the open world (the hub) has not been played, since no save reaches it yet.
- **Open: the system driver** has not been run.
- **Open: the display version** of the dump, and whether `PATCH.DAT` is an update's.

## Found on this game

- [BNSH files in TT Games' DAT archives](../../../docs/reference/shaders.md#bnsh-files-in-tt-games-dat-archives): index version -12.
