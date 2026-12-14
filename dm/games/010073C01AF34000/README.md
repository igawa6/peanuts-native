# LEGO Horizon Adventures (`010073C01AF34000`)

Guerrilla / Studio Gobo. **Unreal Engine 5.3.2** (`UnrealEngine-5_3_2` in `main`), SDK 16.2.0, NVN, Wwise sound. Modules `main`, `subsdk0` (NintendoSDK_movie) and `sdk`; the RomFS has no NRO. The NPDM asks for 20 MB of system resource.

## Status

**Plays on Android on Turnip; Qualcomm's drivers have open faults (see [Open](#open)).** It has not run on a Mac.

2026-12-07, AYANEO Pocket FIT (Snapdragon 8 Gen 3, 16 GB, Android 14), handheld, a build of `dev` (52920ba1) with only pull requests 1607, 1606 and 1603 and this profile, the pack prepared by that build on the device. The cap at 60 (the profile's default), the AYANEO Gaming preset with the fan at high and no other cooling. Each driver started from an empty pipeline cache; the game process's total PSS was sampled every 2 minutes (`dumpsys meminfo`). The route: the village (the game starts there and returns there between levels) and levels 5 to 7 of a save.

| Driver | Played | Dropped | Frame time p50 / p95 (median of blocks) | Slowest | PSS (every 2 min, from the second minute) | Result |
|---|---|---|---|---|---|---|
| Turnip 27.0.0-R2 | 33 min (117,508 frames) | 239 | 16.7 / 18.4 ms | 938 ms (an area load) | 3.08 to 3.74 GiB, up and down with the areas (3.73 at the end) | no crash, no Vulkan or device-lost line; 5 audio underruns, all in the first 41 s |
| Qualcomm 886.6 (StevenMXZ) | 32 min (about 114,800 frames) | 203 | 16.7 / 18.4 ms | 1,064 ms (an area load) | 3.61 GiB, rising at every sample to 7.11 GiB | no crash, no Vulkan or device-lost line; 5 audio underruns, all in the first 22 s; drawing faults (see [Open](#open)) |
| Qualcomm system driver (07/17/24, compiler E031.45.02.16) | none | | | | | crashes about 4.3 s after start, 3 starts of 3 (see [Open](#open)) |

- Heat: thermal status 3 (severe) from about the second minute on, with both drivers; battery 30 to 37 degrees C on R2.
- The smoke route (`smoke.tsv`) is from a scripted boot of the same build on R2: `DM_KEYS=f1550:A` takes Continue, and Aloy was in the village under control by frame 2,643 at 50 s with a warm pipeline cache.

The per-cap measurements are from an earlier build. 2026-12-03, Lenovo TB520FU, Turnip, handheld (1280x720), a test build of `dev` with the pull requests this profile needs (see [Found on this game](#found-on-this-game)), a fresh pipeline cache: about 19 minutes of play through the village and into the first level, loading zones included, no crash. The log's `[RED]` lines are the counters the Vulkan replay does not keep on Android (`not yet on Android`). The cap was changed while playing, about 2.5 minutes each (`[nvn] timing` lines, the first block after each change left out):

| Cap | Frames | Frame time median | p95 (median of blocks) | Slowest | fps median (min) | Sound: game pace / tempo |
|---|---|---|---|---|---|---|
| 60 | 8,400 | 16.7 ms | 19.0 ms | 923 ms | 59.7 (59.5) | 1.000 / 1.000 |
| 45 | 6,300 | 22.3 ms | 25.2 ms | 129 ms | 44.8 (44.6) | 1.004 / 1.000 |
| 40 | 5,700 | 25.2 ms | 31.4 ms | 422 ms | 39.8 (38.3) | 0.996 / 1.000 |
| 30 | 4,200 | 33.4 ms | 39.1 ms | 169 ms | 29.9 (29.7) | 1.000 / 0.998 |
| 60 again | 8,700 | 16.8 ms | 18.6 ms | 1,266 ms | 59.8 (56.8) | 0.994 / 0.999 |

- The slowest frames (0.4 to 1.3 s) are area loads: the game's GameThread busy and files read, then 64 to 93 new textures uploaded; none made a pipeline.
- The cap does not decide how long an area load takes. Each is two long frames (the GameThread busy with 25 to 33 MB read, then the uploads): 1.54, 1.07 and 1.97 s in all at 60, and 1.02 s (421 + 603 ms) for the one in a later 30 fps part of the same run, which is not in the table. The table's 30 fps part had no area load.
- Game speed: from the same spot in the village, the left stick held forward for 3.0 s (`DM_CTL` `LUp~3`) at 30 fps and at 60 fps ended at the same place in open ground (the screenshots after each walk match). Unreal steps by the time a frame took, so the speed holds at every cap.
- Memory: the footprint peaked at 3,150 MiB, the Unreal heap between 1.00 and 1.25 GB in use.
- Heat: thermal status 3 (severe) from the first 60 fps part on, headroom 0.86 to 1.31.

An earlier session on the same tablet and driver (a test build of 2026-11-29 or 2026-11-30, the same profile); docked was not rerun:

- Docked, 60 fps: 11 minutes of play (38,351 frames on screen, 479 dropped), no `[RED]` line and no crash. Frame rate min / median / max 26.5 / 59.9 / 60.5 over 45 readings; 667 frames over the long-frame mark (the worst 1.3 s); the memory footprint up to 3.0 GB and the Unreal heap up to 0.75 GB. Both add-ons were reported as owned and mounted (`aoc: reporting 2 add-on contents`).

`baseline 3` (2026-12-13), Lenovo TB520FU (Snapdragon 8 Gen 3, 16 GB, Android 17), Turnip (Mr Purple T30), cap 45: a build of `dev` (c149a92a) with pull requests 1607 and 1606, this profile and two other pending ones (1601 and 2802, neither switched on), the pack built earlier on the tablet. From the title to the hub and 5 minutes there, once with the newest defaults (no `[gate]` line) and once with the four gated switches set to their old defaults: both 44.8 fps, 1 % low 39.8 and 39.3, peak PSS 3.45 and 3.43 GiB, no crash and no `[RED]` line in either.

## Tested on

- AYANEO Pocket FIT (Snapdragon 8 Gen 3, 16 GB, Android 14): Turnip 27.0.0-R2 plays; Qualcomm 886.6 plays with drawing faults; the Qualcomm system driver crashes at start (see [Open](#open)). The pack was prepared on the device.
- Lenovo TB520FU (Snapdragon SM8650, 16 GB, Android 17), Turnip (Mr Purple T30-toasted). The pack was built on the tablet from the `.nup`.

## Builds

| Version | Display | `main` | `subsdk0` | `sdk` |
|---|---|---|---|---|
| `v262144` | 1.4.0 | `c6f56735e3837278923ce2bde4ce275a` | `ff0149d0b5e882b87c2f06a981302b13` | `3053b22935e32ddf15ef81997603e5c2` |

The base game alone (v0) has no build row: the update must be in the build.

## Shaders

Both shader libraries are in IoStore. The update's `Glow/Content/Paks/Glow-Switch_0_P.utoc` patches the base's `Glow-Switch.utoc` ([IoStore patch containers](../../../peanuts-docs/reference/shaders.md#iostore-patch-containers-keep-their-shader-groups-in-the-base-container)); their tables and groups are Oodle-compressed.

- The split found 20,880 shaders (compute 368, pixel 18,684, vertex 1,828) and 1,828 vertex / pixel pairs. `pso_pairs.tsv` is a header only.
- `shader_files.tsv` is a header only: every shader comes from the IoStore shader archives (`/ue_shaders/ShaderArchive-IoStore-*`), which the targeted split finds from `shader_map.tsv` itself, as for the other Unreal profiles with one.
- Split on the tablet with the app's own Python and `dm/gfx/tools/shader_split.py` of `dev`, 6 workers: the full split (`DM_SPLIT_FILES`) took 49 s, the targeted split (`DM_SPLIT_TARGETED=1`) of the same build 10 s, and their `shader_map.tsv`, `shader_facts.tsv`, `shader_pairs.tsv` and `pso_pairs.tsv` are byte-identical.

## Memory

`mem_reserve 0xF0000000` and `mem_alias 0xC8000000` (the rewriter's Unreal steps are in `game.tsv`'s comments): in the 2026-12-07 runs the alias region (3.12 GB) was mapped past +1.25 GB but not to +1.50 GB with both drivers (`hle_svc.c` logs each 256 MB crossed), so Unreal's 2.81 GB region (from +0.06 GB) used under 1.44 GB of it; the Unreal heap, a host malloc zone outside it, stayed between 1.00 and 1.25 GB in use. The sizes stay, as the region is address space reserved without memory behind it.

## Found on this game

Each is in its own pull request, which this profile needs first:

- **64 KB alignment for page-aligned blocks of 64 KB and more** in the host's Unreal heap, for Wwise's rpmalloc (pull request 1607, memory.md "Wwise's rpmalloc spans need 64 KB from the host's Unreal heap"). Without it the game faults about 1 s in, at `main+0x515d3d0`.
- **40 and 45 fps for an Unreal game the host caps** (pull request 1606, `hle_fpslock.c` `row_rate_ok`). Without it a cap of 40 or 45 stays at 30.
- **The sound held 1 % slow at 40 and 45** (pull request 1603, audio.md "Sound held 1 % slow in an Unreal game under a cap the engine holds (Android)").

## Open

- Qualcomm's system driver on the AYANEO Pocket FIT (07/17/24, compiler E031.45.02.16) crashes about 4.3 s after start, every time (3 starts): SIGSEGV, a read of 0x48 at `libllvm-qgl.so+0x463ae4` (lr `+0x2ec048`), inside the driver's shader compiler on a host thread, not a guest thread; the log's last lines before it are pipelines being made. The shader chain is not changed by this profile or the pull requests it needs.
- Qualcomm 886.6 (StevenMXZ): objects and patches of ground turn black and back, even standing still, and whether they do changes with small moves of the character; some fire lights draw as a hard square on the ground, not on every fire and not always on the same one. Both with every pipeline in the cache (a later start skipped 0 draws), so not pipelines still being made. Turnip R2 shows neither. The game's PSS rose at every sample, from 3.61 GiB at the second minute to 7.11 GiB at the thirtieth (Turnip R2: between 3.08 and 3.74 GiB).
- The add-ons' content in game was not played.
- The smoke route has not run on a Mac.
