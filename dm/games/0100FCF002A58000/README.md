# Ultimate Chicken Horse (`0100FCF002A58000`)

Update 1.13.13.765 (v1507328) over the base game, SDK 18.3.5, NVN. Unity 2021.3.45f1 (IL2CPP) with Wwise; modules `main`, `subsdk0` (NintendoSDK_movie) and `sdk`. Made from the survey with `dm/games/profile_guess.py`, with no Mac build. Only this update is registered. `subsdk0` and `sdk` are the same builds as Monster Train 2 ([`010051701FB46000`](../010051701FB46000/README.md)).

Run on Android only from this profile ([Tested on](#tested-on)).

## Status

- **Android (AYN Thor, 2026-12-11):** plays at 60 fps (the game's own interval 1 at 1920x1080) on Turnip Gen8 V39, Turnip T30, and Qualcomm's system driver. On Turnip Gen8 V39: 10 minutes played (Treehouse and solo play), 59.4 fps median (frame time p50 16.84 ms, p95 17.20 ms, worst 817.54 ms at boot load), 47 of 35,974 frames dropped (0.13 %), 1,732 MiB peak footprint (763 MiB GPU), 0 audio underruns across 81 summaries, no crash, no `[RED]` line. Turnip T30 and Qualcomm's system driver also reach gameplay at 59.3 to 59.4 fps (p50 16.84 ms) with 0 audio underruns and 0 `[RED]` lines.

## Tested on

Test app built with this profile (`-PnxGames=0100FCF002A58000`, `-PnxAppId=peanutstest`), pack built on macOS from the `.nup` of base + update `v1507328` (`main` `e72a1d5d...`, `subsdk0` `8a72a4dc...`, `sdk` `60751516...`). Of what a readiness row could ask for, the 1,023-module Vulkan library needs `shaderDrawParameters` (481 vertex modules), `geometryShader` (1 module) and `shaderStorageImageWriteWithoutFormat` (1 module); max shared memory stays within Vulkan's 16 KiB minimum, with 0 mesh/task programs (`dm/tools/library_caps.py`).

| Device | Driver | Readiness | Result |
|---|---|---|---|
| AYN Thor (Snapdragon 8 Gen 2, Adreno 740, 14.9 GiB, Android 13) | Turnip Gen8 V39 (`Mesa 27.0.0-devel git-2648b2059f`, driver ID 18, `0x6863063`) | passes | 10 minutes of play from a fresh cache: 59.4 fps median (58.9 avg, 1% low 51 fps; p50 16.84 ms, p95 17.20 ms, worst 817.54 ms at boot), 47 of 35,974 frames dropped (0.13 %), 1,732 MiB peak footprint (763 MiB GPU), 0 audio underruns, 0 `[RED]` lines, peak SoC 76 C |
| AYN Thor | Turnip T30 (`PurpleVK 26.3.0-devel git-62ac221a33`, driver ID 18, `0x6802063`) | passes | ~45 s run: 59.4 fps (p50 16.84 ms, p95 17.44 ms, worst 843.57 ms at boot), 11 of 2,388 frames dropped, 1,587 MiB peak footprint (777 MiB GPU), 0 audio underruns, 0 `[RED]` lines |
| AYN Thor | Qualcomm system driver (`Driver Build: 69e13475cb`, `12/27/23`, `E031.41.03.47`, driver ID 8, `0x802a4035`) | passes | ~26 s run, clean exit: 59.3 fps (p50 16.84 ms, p95 17.86 ms, worst 833.26 ms at boot), 12 of 1,188 frames dropped, 1,249 MiB peak footprint (797 MiB GPU), 0 audio underruns, 0 `[RED]` lines |

**Frame rate.** The game sets present interval 1 (`1920x1080`) and holds the Thor's 59.37 Hz panel refresh (59.4 fps) on all three drivers. No custom frame cap is configured in the profile yet; the game keeps its own pacing.

**Fast Prepare.** [`shader_files.tsv`](shader_files.tsv) names the 8 of 2,006 RomFS files that hold shaders. On macOS, a full split took 3.91 s and a targeted split (`DM_SPLIT_TARGETED=1`) took 1.41 s; both found the same 1,023 shaders and wrote identical `shader_map.tsv`, `shader_facts.tsv`, `shader_pairs.tsv` and `pso_pairs.tsv` byte for byte.

## What it needs

| Setting | Where | Why |
|---|---|---|
| `mem_reserve 0x140000000`, `mem_alias 0x118000000` | [`game.tsv`](game.tsv) | standard 5 GB block paired with `address_space 39`; measured peak 1.51 GB committed of the 3.21 GB `app_pool`, 1,732 MiB footprint |
| `sys_resource 0x1000000` | `game.tsv` | the NPDM declares 16 MB of system resource |
| `address_space 39` | `game.tsv` | the NPDM declares a 39-bit address space; the game maps up to `+5.25 GB` inside the 64 GB alias region |
| `shader_groups /Data/=data` | `game.tsv` | every RomFS shader is a Unity Shader or ComputeShader object under `Data/` |

## Shaders

- **Current:** 1,023 shaders (56 compute, 1 geometry, 485 pixel, 481 vertex) from `Data/` (1,012 across 8 files in [`shader_files.tsv`](shader_files.tsv)) plus 11 GLSLC outputs in `main` (Unity's player's own), read by `unityfs.py` with no change. All 1,023 translate (1,048 modules) and pass `spirv-val --target-env vulkan1.3`; `dmsh_vk.lib` is 2.7 MB.

## Builds

| Version | Display | `main` | `subsdk0` | `sdk` |
|---|---|---|---|---|
| `v1507328` | `1.13.13.765` | `e72a1d5df09fe121b364a159584219de` | `8a72a4dcbfd375d2952288284259da94` | `6075151627016eef437c1312f2e3ed56` |

## Open

- Formal timed game-speed measurement (10 s idle/clock check) and testing lower/higher frame rate caps (`30`/`120` fps).
- Long runs on Qualcomm's system driver and Turnip T30, multi-controller Party mode, custom levels, and on-device Prepare.
- Boot smoke route ([`smoke.tsv`](smoke.tsv)) written from boot timings; automated `device_smoke.py` pass not yet run.
- Base game (`v0`) without the update is not registered; Mac and iPhone builds not tested.
