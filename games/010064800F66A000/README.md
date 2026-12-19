# Borderlands: Game of the Year Edition (`010064800F66A000`)

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Update `v131072` (`1.0.2`). SDK 9.3.0. Unreal Engine 3 with NVN graphics and Oodle-compressed `.xxx` packages.

**Status (current):** boots and plays on Android. On a Retroid Pocket 5 (Snapdragon 865, Adreno 650) with Turnip it boots, passes the title screen, and plays the opening gameplay at 30 fps with all 28,479 shaders compiled, but saving fails (`nn::fs::SetFileSize` / `ftruncate fd failed errno=9`, `Result=0x2a2`). Not run on Mac.

## Builds

| Module | Build ID |
| --- | --- |
| `main` | `1c37c3673e0e4e7aadf7868078d55f63` |
| `sdk` | `230994acc1eb0f13878dd155361beff3` |

## What it needs

The profile was written from the survey and shader split:

| Setting | Where | Why |
| --- | --- | --- |
| `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | `game.tsv` | Standard UE3 memory layout |
| `modules main sdk` | `game.tsv` | Two modules in the NSO set |
| `shader_groups /WillowGame/CookedSwitch/GlobalShaderCache=global /WillowGame/CookedSwitch/=willow /WillowGame/DLC/=dlc` | `game.tsv` | Groups the global shader cache and CookedSwitch packages |

## Files and shaders

- RomFS: 1,173 files in update `131072`. Unreal Engine 3 DNBC shader caches inside `GlobalShaderCache-Switch.bin` and Oodle-compressed (`0x8C06`) `.xxx` packages under `WillowGame/CookedSwitch/`.
- `shader_split.py` with `unoodle` (`DM_OODLE_OOZ`) found 28,479 shaders: 27,227 pixel, 1,252 vertex. By source: `willow` 28,265, `global` 214. It found 2,504 variation pairs and 0 compute shaders.

## Frame rate

- **Current (Turnip, opening area):** locks to 30 fps (`present_interval = 2`) on Retroid Pocket 5.

## Open

- Saving fails when `nn::fs::SetFileSize` calls `ftruncate` (`fs ftruncate fd failed errno=9`, `err::ShowError Result=0x2a2 (module 162, description 1)`), causing a crash on save commit.
- System Adreno driver run and later campaign areas/DLCs remain untested.
