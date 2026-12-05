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

The game writes its saves under `save:/slot1/` (`game01`, `dlc01` to `dlc10`, `slotoptions1.save`, `slot1guid.throwaway`, `slot1.containerinfo`, and a `time` file the host side gives it) and `slot5/` (options). Every file but the small ones is a container:

| Offset | Field |
|---|---|
| 0x00 | u32 1, u32 0x8f12f25b |
| 0x08 | 8 byte id: a u32 value and a hash of it (the same hash as the checksum's, over the value's 3 low bytes, then `eon` with its top byte); it differs per file type and per user |
| 0x10 | u32 checksum |
| 0x14 | u32 length of what follows the checksum field, from 0x18 |
| 0x18 | 8 bytes, then the payload from 0x20 (`game01` starts with 0x4dee7e53, then a u32 save version) |

The checksum is `~h` where `h` starts at 0xFFFFFFFF and, for each byte from 0x18 to the end of the length, is `h = (h * 0x01000193) ^ byte` (FNV-1 with that start). It is in `NuSaveCore::WriteSaveData` (0x1451818) and matches all ten files I compared, from the Switch build and from PC. It does not cover the id.

- **Open: a save made on PC does not load.** I copied a PC save (the `SLOT1` folder, October 2018, file names in capitals with a `.SAVEGAMEDATA` extension) in under the Switch names (lower case, no extension). The slot menu shows its progress (33%) only while `game01` keeps its PC id, which it shares with `dlc02` and `dlc03`; with this build's id patched in, the slot shows the new game's 0.7% instead. But Continue starts the first mission and the file is left as it was, so the loader rejects it after the menu has read it. The PC save's version is 28 and this build writes 27; its body is 20 bytes longer, before the end marker 0x075BCD15 (the 3,792 bytes after the marker are the same size in both). Setting the version to 27 and recomputing the checksum was not enough, so the body's layout changed too. `LegoSaveGame::Serialise` (0xba5fdc) reads a section through `cLoadSaveManager::LoadSaveGame` (0xc6a0ec), which looks each record's handler up by id and skips an unknown one by its size, then the game-specific loader (virtual 0x198), then the marker. What is left is to find which handler reads more in version 28 (the character customiser's records are a candidate; the PC save has several characters). The symbols in `main` are present.

## Open

- **Open: a PC save does not load** ([Saves](#saves)): the container and its checksum are solved, the version 28 body is not.
- **Open: refused joins of the big pool.** A few `[RED] vk: memory pool …: … (a command naming an address in a shader-code pool) lies across 2 of its parts, …, which are not joined (more than DM_VK_PLACE_JOIN_MB)` lines per run (8 in a 4 minute run at the default cap), with ranges of 1.5 MB or less that lie across the end of a segment the earlier joins had already made. With `DM_VK_PLACE_JOIN_MB=512` there were 5, and the refused runs had grown to 640 and 832 MB, so a larger cap only delays them and makes each join longer; no `place_join_mb` key is set. The growth is the one described in [Joins for textures grow one segment until a join is refused](../../../docs/reference/memory.md#joins-for-textures-grow-one-segment-until-a-join-is-refused-android), here reached through commands and a buffer to texture copy's destination. No glitch was looked for on screen.
- **Open: 60 fps in dense areas** dips to 54 to 55 fps (GPU p90 20 ms); the open world (the hub) has not been played, since no save reaches it yet.
- **Open: the system driver** has not been run.
- **Open: the display version** of the dump, and whether `PATCH.DAT` is an update's.

## Found on this game

- [BNSH files in TT Games' DAT archives](../../../docs/reference/shaders.md#bnsh-files-in-tt-games-dat-archives): index version -12.
