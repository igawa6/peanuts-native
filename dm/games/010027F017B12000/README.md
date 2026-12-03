# Inscryption (`010027F017B12000`)

Update 1.41.2 (v196608) over the base game, SDK 14.3.0, NVN. Unity 2019.4.39f1 (IL2CPP), with FMOD; modules `main`, `subsdk0` (NintendoSDK_movie) and `sdk`. A new profile: no profile for this game existed in Peanuts, Banana Native or nxnative. It was made from the survey with `dm/games/profile_guess.py`, with no Mac build. Only this update is registered. `subsdk0` and `sdk` are the same builds as PICROSS S9's ([`010021A0197BA000`](../010021A0197BA000/README.md)), another Unity 2019.4 game on SDK 14.3.0.

Run on Android only from this profile ([Tested on Android](#tested-on-android)).

## What it needs

| Setting | Where | Why |
|---|---|---|
| `mem_reserve 0x140000000`, `mem_alias 0x118000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | [`game.tsv`](game.tsv) | the survey's guess: the NPDM declares virtual address memory and `main` sets a heap. It held: the game's address region reached 3.51 GB of the 4.38 GB alias region (the Android log's `[mem] alias region mapped up to +3.51 GB`). PICROSS S9 needed 8 GB more alias region than its guess; this game did not |
| `sys_resource 0x1000000` | `game.tsv` | the NPDM declares 16 MB of system resource |
| `shader_groups /Data/=data` | `game.tsv` | every shader is a Unity Shader object in the UnityFS data under `Data/` |

No `mem_used` row: the game reached play without one.

## Files

- RomFS: 111 files, 3.09 GB; the shaders are in 6 of them (Addressables bundles under `Data/StreamingAssets/aa/Switch/`, `resources.assets`, `sharedassets0.assets` and Unity's built-in resources).

## Shaders

- **Current:** 74,397 shaders (39,194 vertex, 35,121 pixel, 58 compute, 24 geometry) from the UnityFS data, read by `unityfs.py` with no change, plus 11 GLSLC outputs in `main` (Unity's player's own). On Android all 74,397 translate and pass `spirv-val` (Vulkan 1.3); the library is 320.6 MB.

## Tested on Android

The test app with this profile only (`-PnxGames=010027F017B12000`), the pack made on a Mac from the `.nup` of the base and the update; the build IDs are the `build` row's (`main` `036a768c…`, `subsdk0` `c781dd63…`, `sdk` `2aef2cff…`). Of what a readiness row could ask for, it needs shader draw parameters (39,194 vertex modules), geometry shaders (24 modules) and storage image write without format (28 modules) (`dm/tools/library_caps.py` on the v196608 Android library, 74,397 modules); no module uses more than Vulkan's minimum shared memory.

| Device | Driver | Readiness | Result |
|---|---|---|---|
| AYN Odin 2 (Snapdragon 8 Gen 2, Adreno 740, 11.0 GiB, Android 13) | Qualcomm (Driver Build 1a285a84ae, I2991b7e11e, dated 06/04/23; compiler E031.41.03.36; driver version 0x802a4000, 512.676) | passes | a new save: the opening, the first and second card battles, the map and the first items. About 22 minutes, 30 fps median (frame time p50 33.33 ms, p95 window median 34.03 ms, worst 34.52 ms; slowest 609 ms at the first load), 5 of 40,188 frames dropped (0.01 %), footprint 1,895 MiB typical and 1,948 MiB peak, no crash |
| AYN Odin 2 | Turnip T30 (PurpleVK 26.3.0-devel, git-62ac221a33; package 26.3.0-T30-1.4.359; driver version 0x6802063) | passes | from that save on, a fresh pipeline cache: further across the map, more battles, sacrificing creatures and their effects. About 20 minutes, 30 fps median (frame time p50 33.33 ms, p95 window median 33.76 ms, worst 34.21 ms; slowest 524 ms at the first load, the only fps report under 29.6 being 21.0 during that load), 4 of 36,586 frames dropped (0.01 %), footprint 2,486 MiB typical and 2,503 MiB peak, no crash |

Neither driver's runs have a `[RED]` line. The overlay is drawn by the present on both drivers. Input was the Odin 2's built-in controls; the touchscreen was not used.

**Frame rate.** The game sets its present interval from 1 to 2 itself soon after boot (`the game sets present interval 1 → 2`), so it runs at 30 fps on the 60 Hz panel, and it held 30 fps on both drivers. The host's present cap does not apply (`this main has neither a frame step nor an engine frame limit`), so the profile offers no cap and the game keeps its own pacing.

**Game speed.** Measured on Turnip with an idle loop. The game was left untouched on a card battle and the screen recorded for 60 s (`screenrecord`; 60.3 s by the device's uptime). The eyes in the dark behind the table repeat a sequence every 300 frames: its cycle starts at 0.090, 10.089, 20.088, 30.087, 40.086 and 50.085 s of the recording, a period of 10.000 s. Read as a 10-second loop in game time, game speed is 1.00. The one assumption is that the loop is meant to last 10 s; a game running off speed would not land on a round period this exactly. The game has no clock to check it against.

**Memory.** The peak footprint was 1,948 MiB (Qualcomm's driver) and 2,503 MiB (Turnip) on the 11.0 GiB Odin 2.

**Fast Prepare.** [`shader_files.tsv`](shader_files.tsv) names the 6 of 111 RomFS files that hold shaders. On a Mac, a full split of 1.41.2 (with `DM_SPLIT_FILES`) took 20.0 s and a targeted one (`DM_SPLIT_TARGETED=1`) 7.8 s; both found the same 74,397 shaders and wrote the same `shader_map.tsv`, `shader_facts.tsv`, `shader_pairs.tsv` and `pso_pairs.tsv`, byte for byte, and they are the profile's.

## Open

- **Android, not checked.** The game past the early part of Act 1 (later Act 1 areas, the bosses, Acts 2 and 3, whose styles differ); the base game without the update; Turnip or Qualcomm's driver on any other device; phones with less than 11.0 GiB `totalMem`; a run killed by Android and resumed; the touchscreen and remapped controls; the other languages.
- Mac and iPhone: not built or run from this profile.
