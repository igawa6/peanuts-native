# LEGO MARVEL Super Heroes 2 (`01007690040A0000`)

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Update 1.0.7 (v458752) over the base game 1.0.0 (v0), SDK 4.4.0. TT Games' own engine (Nu2: DAT archives, NuUbershader), the engine of [LEGO MARVEL Super Heroes](../01006F600FFC8000/README.md) and [LEGO CITY UNDERCOVER](../010085500130A000/README.md#for-the-next-tt-games-title), on NVN. Modules `main`, `subsdk0` (GLSLC, NVN's run-time GLSL compiler), `subsdk1` (NintendoSDK_movie) and `sdk`.

## Status

Plays on Android on Turnip: boot, the title, the menus and the start of the first level, with no crash, in three runs of about 3, 8 and 7 minutes (2026-12-08). Nothing drew wrong. The profile is the survey's guess (`dm/games/profile_guess.py`) plus the frame rate keys; the shader tables are the split's.

- At 30 (Game owned, the game's own present interval 2): frame time p50 33.0 ms, p95 33.1-33.2 ms over 21 windows of 300 frames; the slowest frame 403 ms, at a load.
- At a cap of 60 (Game settings, frame limit; `fps_limit_present`): 60.6 fps presented, frame time p50 16.50 ms, p95 16.55-16.57 ms, max 16.6 ms in play over 88 windows of 300 frames (about 7 minutes); the slowest frame 446 ms, at a load. GPU busy p50 about 12.5 ms in the level. The game's speed looked normal in play at 60; a timed comparison (10 game seconds against 10 s) was not made.
- Memory: footprint at most 2,892 MiB.

## Tested on

- AYN Odin3: Snapdragon 8 Elite (CQ8725S, Adreno 830), 16 GB, Android 15.
- Driver: Turnip Gen8 V39 (Mesa 27.0.0-devel, git-2648b2059f, Vulkan 1.4.367), picked in the launcher. The system driver was not run.
- The Peanuts test app (`dev.nxnative.android.peanutstest`), host builds `663e598b` (0.1.11) and `db30d45f` (`dev`), pack built on Windows from the `.nup` of 1.0.7.
- Played: boot, title, menus, a new save, the start of the first level.

## Builds

| Module | Build ID |
|---|---|
| `main` | `794534b11cf3be40a1bf048a62200a89` |
| `subsdk0` (GLSLC) | `3758eb95355911f578cd54846e006a5a` |
| `subsdk1` (movie) | `b9f54e24ea38aa8a4971f3ca35d60955` |
| `sdk` | `9de92bad67c4150268943ab4843ace65` |

The app builds 1.0.7 only (`android_builds v458752`).

## Files and shaders

- RomFS: `GAME.DAT`, `GAME0.DAT` to `GAME4.DAT` and the update's `PATCH.DAT` (24.5 GiB in the `.nup` with the update); no loose files.
- The DAT index is version -12, which `ttdat.py` reads like -11 ([BNSH files in TT Games' DAT archives](../../../docs/reference/shaders.md#bnsh-files-in-tt-games-dat-archives)). The shaders are single-stage BNSH files in the `.nnx_shaders` resources.
- `shader_split.py` on the update's RomFS and `main`, `J=8`: 14,148 shaders (pixel 11,539, vertex 2,609), 13,719 from the DATs and 429 from `main`'s GLSLC outputs; no variation pairs, no `[RED]` line. The Android library: 18,326 modules, every one valid for `spirv-val`, 79.7 MB.
- `shader_files.tsv` lists the 6 of the 7 archives that hold shaders. On Windows (8 threads) the full split took 83 s and the targeted split (`DM_SPLIT_TARGETED=1`) 82 s, with tables identical byte for byte.
- As in the other Nu2 games, the engine can compile a shader its caches lack at run time through `subsdk0`'s GLSLC; such a key would be missing from the shader map. None was reported in these runs.

## Frame rate

The game presents at 30 (present interval 2). Its engine is the Nu2 `GameFramework` of LEGO MARVEL Super Heroes and LEGO CITY UNDERCOVER, which step by measured frame time, so the profile offers the launcher's frame limit as experimental: `fps_limit_present 1` with `fps_limit_max 120`. The game starts Game owned (30) until the player picks a rate. Measured numbers are under Status.

## Memory

The survey's guess: `main` sets a heap of at most the pool − 64 MB (`mem_reserve 0x100000000`, `app_pool 0xCD500000`); the NPDM declares no system resource (`sys_resource 0x0`). No heap check was run (the PC has no Mac host); the runs peaked at a 2,892 MiB footprint.

## Open

- The system driver was not run; only Turnip Gen8 V39.
- Game speed away from 30 not timed (it looked normal at 60); caps of 90 and 120 not measured.
- Memory rows are the survey's guess, not measured with a heap check.
- `[RED]` lines seen, not looked into: `vk: shader … binding … texture ID … has no view of shape …: it reads as unbound` (8 in the 7-minute run) and `vk: buffer → texture copy source … is not in placed guest RAM` (1 to 5 a run, as on [LEGO MARVEL Super Heroes](../01006F600FFC8000/README.md#open)). Nothing looked wrong on screen.
- Only the start of the first level was played: later levels, the open-world hub and two players were not.
- The base game alone (1.0.0) and other updates are not supported.
- No dual-screen companion.

## Found on this game

- [BNSH files in TT Games' DAT archives](../../../docs/reference/shaders.md#bnsh-files-in-tt-games-dat-archives): the DAT index version -12, which the split did not read (only `main`'s 429 shaders were found until `ttdat.py` took it).
