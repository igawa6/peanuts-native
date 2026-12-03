# LEGO DC Super-Villains (`010070D009FEC000`)

The base game, build IDs below, SDK 4.4.0. TT Games' own engine (Nu2: DAT archives, NuUbershader), the engine of [LEGO CITY UNDERCOVER](../010085500130A000/README.md#for-the-next-tt-games-title) and [LEGO MARVEL Super Heroes](../01006F600FFC8000/README.md), on NVN. Modules `main`, `subsdk0` (GLSLC, NVN's run-time GLSL compiler), `subsdk1` (NintendoSDK_movie) and `sdk`.

**Status (current): provisional profile, not run yet.** It is the survey's guess (`dm/games/profile_guess.py`) plus the shader tables. No phone run has been made; this note is updated with the first one.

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

No frame rate key is set. LEGO CITY UNDERCOVER and LEGO MARVEL Super Heroes offer the launcher's frame limit (`fps_limit_present 1`, `fps_limit_max 120`) because their engine steps by measured frame time (`GameFramework`, which `main` has here too). Whether this build does is not checked. After a run at 60 shows normal game speed, add the keys and the game's ID to `OWNED_BEFORE` in `dm/tools/tests/test_android_stats_cap.py`.

## Open

- **Open: nothing has been run.** Boot, the audio renderer (SDK 4.4.0 may need the host's renderer service, [An SDK with no renderer of its own](../../../docs/reference/audio.md#an-sdk-with-no-renderer-of-its-own)), the opening movie, textures and the frame rate are all untested.
- **Open: the display version** of the dump, and whether `PATCH.DAT` is an update's.

## Found on this game

- [BNSH files in TT Games' DAT archives](../../../docs/reference/shaders.md#bnsh-files-in-tt-games-dat-archives): index version -12.
