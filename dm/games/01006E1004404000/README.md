# Ben 10

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Outright Games' Ben 10 (2017), Unity 5.5.0p1 (IL2CPP, FMOD) on NVN, SDK 1.6.0.

## Status

- Plays: the logo movies, the title screen, loading and levels (2026-12-08). I played it and found it working well.
- 60 fps by default (`present_interval display`, `fps_limit 60`). In my longest run, about 12 minutes, 141 of 147 five-second windows were at 59 fps or more (lowest 41.6), with the GPU busy at most 7.3 ms a frame at p90.
- Peak footprint in the host's log: 1,584 MiB.

## Tested on

AYN Odin 2 Portal (Snapdragon 8 Gen 2, 8 GB, Android 13), Mesa Turnip T30, docked mode.

## Builds

| Version | Display | `main` build ID |
|---|---|---|
| `v0` | 1.0.0 | `312a6760655ac64a8e768e25a310dac8` |

My dump is the base game with update v131072 already applied, so it is registered as `v0`.

## Resolution

The game draws 1280x720 in both console modes. Unity keeps its Switch resolution rule in `Data/rawsettings` (`UNX0`), at offset `0x18`: 0, fixed 1280x720, here. With 1 it follows the console mode, 1920x1080 docked. The profile leaves the game's own value; I change it with a settings mod on my device.

## Open

- 30 fps has not been timed, and the game's speed at 60 has only been judged by playing.
- The Qualcomm system driver, Turnip 27.0.0-R2 and handheld mode have not been run for any length.
- `NVN address lookup of an unknown name: nvnDeviceWaitForError` is logged twice at boot; nothing was seen to come of it.
- The DirectX variant of the one compute shader is skipped; the NVN one is used.

## Found on this game

- Unity 5.5 Shader objects, and a DirectX compute variant (its reference entry comes with the fix\'s own pull request)
- The movie player constructs its first message at address 0 (its reference entry comes with the fix\'s own pull request)
- No input at all when docked: the game takes no full-key controller (its reference entry comes with the fix\'s own pull request)
