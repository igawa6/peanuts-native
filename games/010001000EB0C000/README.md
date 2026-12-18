# Circuit Superstars (`010001000EB0C000`)
<!-- games table row: sdk=14.3.1 | engine=Unity 2020.3.40f1 IL2CPP, FMOD -->

Update 1.6.0 (v65536), the newest; the `.nup` carries the whole game in the update. SDK 14.3.1, Unity 2020.3.40f1 (IL2CPP) on NVN, FMOD for sound. Modules `main`, `subsdk0` (the movie module) and `sdk`; the `sdk` and `subsdk0` builds are [SPY×ANYA: Operation Memories](../010089B01AB44000/README.md)'. The two add-ons, Top Gear Time Attack (`010001000EB0D001`) and Top Gear: The Stig Challenge (`010001000EB0D002`), hold only a `key.dlc` each.

## Status

Current: plays on Turnip at 60 fps, the game's own pace (present interval 1), through the title menus and a race. The profile offers no cap.

## Tested on

2026-12-17, Retroid Pocket 5 (Snapdragon 865, Adreno 650, 7.5 GiB, Android 13), 1.6.0 (`game build ID: 20A4A02ED64CCCB6`), both add-ons in the `.nup` (the main menu lists Top Gear Time Attack and Top Gear: The Stig Challenge), started from the library on a new save, handheld:

| Driver | Result |
|---|---|
| TurnipZ v0.5.0 (Mesa 27.0.0-devel `052b2a04bc`) with `VK_KHR_map_memory2` turned on by a local patch | The privacy dialog, the menus and one race, no crash in 280 s. 60 fps: frame p50 16.6 to 17.0 ms in every 300-frame window after loading; p95 18 to 20 ms in the menus and 21 to 24 ms in the race; 37 of 15,584 frames dropped. Loads hold the game's main thread for up to 1.9 s in the first 24 s, 0.35 s as the race loads and 0.21 s at its end. Footprint peak 2,296 MiB, GPU memory 1,538 MiB, at most 2.25 GB of the 3.21 GB application pool mapped, thermal status 0, no audio underrun |

## Builds

| Version | `main` | `subsdk0` | `sdk` |
|---|---|---|---|
| 1.6.0 (`v65536`) | `20a4a02ed64cccb6a1f21fc631a7301f` | `75c83c09e25f9a4e60bd960815722e86` | `2587a39ac2547a780ec0e4b77e22afab` |

## What it needs

The survey's guess (`games/profile_guess.py`, on Linux). No code is cut and no run-time key is set.

| Setting | Why |
|---|---|
| `mem_reserve 0x140000000`, `mem_alias 0x118000000` | the survey's guess for a game with virtual address memory; the game maps its memory in the 64 GB alias region (`address_space 39`) |
| `sys_resource 0x1000000`, `address_space 39` | from the NPDM |
| no `mem_used` | the rewritten modules take 130 MB, but the game sets no heap with `SetHeapSize`, so `GetInfo(UsedMemorySize)` sizes nothing |
| `depth_mode zero` | the game sets near = 0 (`[nvn] depth mode near=0`); the host follows the game's call either way |

## Shaders

74,003 shaders (36,975 pixel, 36,971 vertex, 56 compute, 1 geometry): Unity `Shader` objects in 52 files (`shader_files.tsv`), 47 of them Addressables bundles under `Data/StreamingAssets/aa/Switch`, read with `unityfs.py`'s Unity 2020.3 layout, and 11 GLSLC outputs in `main`. All translate, and every one of the 93,617 modules is valid for `spirv-val`. The library is 709 MB, the pack 802 MB.

## Open

- The system driver (Vulkan 1.1 on this phone, so the readiness check stops it), a Turnip build without the local patch, and other phones.
- Tier B (10 minutes of play), the other modes and the two Top Gear modes (listed, not played), docked mode, the base game 1.0.0 and the updates between.
- `mem_reserve` and `mem_alias` are the survey's guess.
