# Borderlands 2 (`010096F00FF22000`)

<!-- games table row: sdk=9.3.0 | engine=Unreal Engine 3 -->

Game of the Year Edition `v983036` (`1.0.2`). SDK 9.3.0. Unreal Engine 3 with NVN graphics and Oodle-compressed `.xxx` packages.

## Status

Boots and plays on Android. On a Retroid Pocket 5 (Snapdragon 865, Adreno 650) with Mesa Turnip it boots, passes the title screen, and plays the opening gameplay at 30 fps with all 57,486 shaders compiled. Not run on Mac.

## Tested on

- Retroid Pocket 5 (Snapdragon 865, Adreno 650, 8 GB RAM, Android 13) with Mesa Turnip and Qualcomm system driver.

## Builds

| Module | Build ID |
| --- | --- |
| `main` | `f7c233489f20ee5f2383f3cd5bcf7758` |
| `sdk` | `230994acc1eb0f13878dd155361beff3` |

## What it needs

The profile was written from the survey and shader split:

| Setting | Where | Why |
| --- | --- | --- |
| `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | `game.tsv` | Standard UE3 memory layout |
| `modules main sdk` | `game.tsv` | Two modules in the NSO set |
| `shader_groups /WillowGame/CookedSwitch/GlobalShaderCache=global /WillowGame/CookedSwitch/=willow /WillowGame/DLC/=dlc` | `game.tsv` | Groups the global shader cache, base game packages, and DLC packages |

## Files and shaders

- RomFS: 2,949 files, 14.39 GiB. Unreal Engine 3 DNBC shader caches inside `GlobalShaderCache-Switch.bin` and Oodle-compressed (`0x8C06`) `.xxx` packages under `WillowGame/CookedSwitch/` and `WillowGame/DLC/`.
- `shader_split.py` with `unoodle` (`DM_OODLE_OOZ`) found 57,486 shaders: 53,058 pixel, 4,428 vertex. By source: `dlc` 29,306, `willow` 27,981, `global` 199. It found 8,856 variation pairs and 0 compute shaders.

## Frame rate

- **Current (Turnip, opening area):** locks to 30 fps (`present_interval = 2`) with frame times around 18-22 ms (1% low 28 fps) on Retroid Pocket 5.

## Open

- Tested on Turnip (plays at 30 fps); the system Adreno driver (Snapdragon 865 / Android 13) produces a black screen without creating Vulkan pipelines. Later campaign areas and DLCs remain untested.
