# Iconoclasts (`0100BC60099FE000`)

Update 1.15p (v65536) over the base game, SDK 5.3.0, NVN 53.209. Konjak's own engine; modules `main` and `sdk`. The profile is nxnative's Mac profile for this update, brought to Peanuts with Android keys only (no `.metallib` in `zip_store`, no Mac pipeline manifest). Only this update is registered.

Run on Android only from this profile ([Tested on Android](#tested-on-android)).

## What it needs

| Setting | Where | Why |
|---|---|---|
| 2.75 GB heap region: `mem_reserve 0xe0000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | [`game.tsv`](game.tsv) | the Mac profile's layout. The loader counts `main`'s 582 MiB of bss as used memory, and the game sets a 2.58 GB heap in the 2.75 GB heap region (the Android log's `[mem] heap 2.58 GB (heap region 2.75 GB)`) |
| `sys_resource 0x0` | `game.tsv` | the NPDM declares no system resource |
| `shader_groups /Assets.dat=other` | `game.tsv` | every shader is a GLSLC vertex/pixel program inside the root `Assets.dat` |

No `mem_used` row: the game reached play without one.

## Files

- RomFS: 653 files; the shaders are all in `Assets.dat`.

## Shaders

- **Current:** 182 shaders (91 vertex, 91 pixel), 91 GLSLC vertex/pixel programs in `Assets.dat`, read by the existing GLSLC scanner with no change. On Android all 182 translate and pass `spirv-val` (Vulkan 1.3); the library is 0.4 MB.

## Tested on Android

The test app with this profile only (`-PnxGames=0100BC60099FE000`), the pack made on a Mac from the `.nup` of the base and the update; the build IDs are the `build` row's (`main` `4e1c4993…`, `sdk` `2871b9db…`). Of what a readiness row could ask for, it needs shader draw parameters (91 vertex modules) (`dm/tools/library_caps.py` on the v65536 Android library, 182 modules: 91 vertex, 91 pixel); no module uses more than Vulkan's minimum shared memory.

| Device | Driver | Readiness | Result |
|---|---|---|---|
| AYN Odin 2 (Snapdragon 8 Gen 2, Adreno 740, 11.0 GiB, Android 13) | Qualcomm (Driver Build 1a285a84ae, I2991b7e11e, dated 06/04/23; compiler E031.41.03.36; driver version 0x802a4000, 512.676) | passes | a new save, Standard Mode, the title, the opening cutscene and play up to the first save point: about 1.8 minutes, 60 fps median (frame time p50 16.67 ms, p95 window median 16.83 ms, worst 17.05 ms; slowest 45 ms at the first load), 0 of 6,588 frames dropped, footprint 528 MiB typical and 550 MiB peak, no crash |
| AYN Odin 2 | Turnip T30 (PurpleVK 26.3.0-devel, git-62ac221a33; package 26.3.0-T30-1.4.359; driver version 0x6802063) | passes | from that save on, played by hand through Blockrock to getting the wrench (25 %): 13.6 minutes, 60 fps median (frame time p50 16.66 ms, p95 window median 16.76 ms, worst 17.72 ms; lowest fps report 60.0; slowest 31 ms at the first load), 3 of 48,882 frames dropped (0.01 %), footprint 954 MiB typical and 972 MiB peak, no crash. A second session after a reload (the game-speed check, mostly standing still and in the menu): 22.2 minutes, 60 fps, 7 of 79,774 frames dropped, 976 MiB peak, no crash |

Neither driver's runs have a `[RED]` line besides the Mac-only counters that are not on Android. Input was the Odin 2's built-in controls; the touchscreen was not used.

**Frame rate.** The game presents at 60 fps on its own and held it on both drivers; the host's present cap does not apply (`this main has neither a frame step nor an engine frame limit`), so the profile offers no cap and the game keeps its own pacing.

**Game speed.** Measured on Turnip with the play-time clock in the game's menu (it stops while the menu is open). With the menu at 00:13:25, it was closed, the game played, and the menu opened again at 00:15:28: 123 game seconds (122 to 124 with whole-second readings). A screen recording of the whole interval (180 s by the recording, 180.2 s by the device's uptime) has the clock panel leaving at 3.50 s and returning at 127.57 s, 124.05 s, which includes the menu press just before the panel appears. Game speed 0.99 (0.98 to 1.00), full speed within the clock's resolution. Robin's idle loop also repeated steadily every 2.117 s over an 8-second recording.

**Memory.** The peak footprint was 550 MiB (Qualcomm's driver, a short run) and 976 MiB (Turnip) on the 11.0 GiB Odin 2.

**Fast Prepare.** [`shader_files.tsv`](shader_files.tsv) names the 1 of 653 RomFS files that holds shaders (`Assets.dat`). On a Mac, a full split of 1.15p (with `DM_SPLIT_FILES`) took 1.2 s and a targeted one (`DM_SPLIT_TARGETED=1`) 1.0 s; both found the same 182 shaders and wrote the same `shader_map.tsv`, `shader_facts.tsv`, `shader_pairs.tsv` and `pso_pairs.tsv`, byte for byte, and they are the profile's.

## Open

- **Android, not checked.** Qualcomm's driver past the first save point (1.8 minutes only); the game past getting the wrench (later areas, bosses, checkpoint reload after a death); the base game without the update; Turnip or Qualcomm's driver on any other device; phones with less than 11.0 GiB `totalMem`; a run killed by Android and resumed; the touchscreen and remapped controls; the other languages.
- Mac and iPhone: not built or run from this profile.
