# Haven (`0100E2600DBAA000`)

The base game, build IDs below, SDK 10.4.1. Unity 2019.4.12f1 IL2CPP with Wwise and FMOD, on NVN. Modules `main`, `subsdk0` (NintendoSDK_movie) and `sdk`; no GLSLC module.

**Status (current): runs on the phone.** The profile is the survey's guess (`dm/games/profile_guess.py`) plus the shader tables and a frame rate guess, and the guesses held. I test on the phone with a Turnip driver (2026-12-06): the game boots and plays, the keyboard input works, at 60 fps, and at full 1080p docked once the launcher's resolution scale is 1.0 (below).

## Builds

| Module | Build ID |
|---|---|
| `main` | `8ccf811806bd1a46974e0ade176524b6` |
| `subsdk0` | `84e50460493a12f26100e5150fbff271` |
| `sdk` | `d9add76fc264863d85fbbd1d70076c76` |

`subsdk0` and `sdk` are the builds Alba: A Wildlife Adventure ships too. The dump has no control data, so the display version is not known (`?` in the `build` row).

## Files and shaders

- The dump's RomFS is the Unity `Data` folder: 26,763 files, 4.57 GB, 26,750 of them under `Data/StreamingAssets` (Addressables bundles in `aa/Switch`), plus `level0`, `resources.assets`, `globalgamemanagers` and the managed folder. `romfs_marker` is an Addressables bundle, since there is no `data.unity3d`.
- The shaders are Shader objects in the bundles and serialized files, read through `unityfs.py`: `shader_split.py` finds 36,752 (vertex 20,990, pixel 11,769, hull 1,322, domain 1,322, geometry 1,321, compute 28), 36,741 from the data and 11 from `main`; no `[RED]` line. The table carries 3 variation pairs and 28 compute answers.
- Hull, domain and geometry stages are in the library in numbers like the vertex ones, so the game uses tessellation or geometry shaders widely. I play with them and see nothing wrong; I have not looked at a frame for these stages one by one.

## Shaders at run time

- **Current:** the library holds all 36,752 shaders (every one translated). In the first run the log (`shader parts: not in the cache … program not in the lists`) names 50 vertex / pixel pairs, all of whose shaders are in the library, that had no pipeline yet: the host links one from the shader parts the first time the pair is drawn, so the draw waits a few frames and later draws do not. The profile lists only 3 variation pairs and has no pairing from the PC version, so the preparing step cannot build the rest ahead. The host logs the first 60 only. The pairs a run learns go to `pso_user.tsv`, so a later run links fewer. **Open:** adding the learned pairs to the profile's list would remove the first-use link.

## Frame rate and resolution

- **Current:** `present_interval display` and `fps_limit 60`, taken from Alba, the other Unity 2019.4 game with these keys: one frame per display tick, and the launcher's frame limit lowers it. I test it at 60 fps and it works.
- **Current:** the game asks for 1920x1080 targets docked, and the log shows them as 1920x1080 (`target 1920x1080`) when the launcher's resolution scale is 1.0; at the scale 0.75 they are made at 1440x810 (`res scale: x0.75 … a 1920x1080 target: 1440x810`). No game-side option is needed: set the resolution scale to 1.0 for Haven. I test it docked at full resolution and it plays well.

## Memory

The survey's guess for a game with virtual address memory (16 MB of system resource) that sets a heap: `mem_reserve 0x140000000`, `mem_alias 0x118000000`. The heap check on the Mac was skipped, so these are not measured.

## Open

- **Open:** a long session. The first runs were short; the audio (Wwise and FMOD), the movies and a save across sessions are not checked one by one.
- **Open: the display version** of the dump.
