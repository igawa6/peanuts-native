# A Short Hike (`01004890117B2000`)

<!-- PEANUTS: Peanuts-only profile; whole file Peanuts' own -->

Update 1.9.211 (v524288) over base v0, SDK 12.3.9, Unity 2019.4.29f1 IL2CPP with FMOD, NVN. Modules `main`, `subsdk0` (`NintendoSDK_movie`) and `sdk`.

## Status

Playable on Android past initial level load on both Turnip and the Qualcomm system driver with zero crashes, zero audio underruns, and working atomic saves. Frame pacing is left Game-owned at native 60 fps (`interval 1` 100%).

`shader_split.py` extracted 3,905 shaders (20 compute, 1 geometry, 1,743 pixel, 2,141 vertex; 3,894 from `/Data/`, 11 from `main`; 4,004 SPIR-V modules valid for `spirv-val --target-env vulkan1.3`, 13.6 MB compressed / 42.9 MB raw). On-device targeted split scanned 8 of 77 RomFS files and matched the profile tables byte for byte (54 s initial build, 34 s incremental rebuild, 0 runtime shaders missing).

Memory layout values (`mem_reserve 0x140000000`, `mem_alias 0x118000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`, `sys_resource 0x1000000`) are the survey's guess.

## Tested on

OnePlus 13R (`CPH2691`, Snapdragon 8 Gen 3, Adreno 750, 12 GB / 11.0 GiB usable RAM, Android 16 / SDK 36), `peanuts-native-0.1.9-dev` (`211589a160d8`), `sgsr1`, `DM_VK_PSO_ASYNC=2`, no Extra environment overrides:

- **Turnip Mr. Purple T30** (`PurpleVK 26.3.0-devel (git-62ac221a33)`, driver ID 18, `0x6802063`, Vulkan 1.4.359): ~18.1 min (~65,154 frames) in gameplay; 59.92 fps mean / 60.00 fps median (min 57.40 fps); frame time median p50 16.49 ms, p95 21.69 ms, slowest 216.5 ms (scene load at frame 1,127; steady-state p99 25.18 ms); GPU busy p50 2.10 ms / p90 2.20 ms; replay recording 1.40 ms/frame; 134 / 65,061 frames dropped (0.21%); GPL active (2,238 profile shader parts prepared in 2.4 s, 502 graphics + 20 compute pipelines, 0 failed); memory footprint median 1,009 MiB / peak 1,089 MiB; 0 red thermal transitions; 0 audio underruns across 288,000 callbacks; 8 atomic saves.
- **Qualcomm system driver** (`Qualcomm Technologies Inc. Adreno Vulkan Driver`, build `f6b5df5188`, Date `09/19/25`, compiler `E031.45.02.26`, driver ID 8, `0x802fa029`, Vulkan 1.3.128): ~19.9 min (~69,886 frames) in gameplay; 58.83 fps mean / 59.60 fps median (24.40 fps dip / 3,583.4 ms spike at frame 61,841 during a brief background/window-loss event; slowest active gameplay frame 197.6 ms during scene load at frame 1,742); frame time median p50 16.56 ms, p95 21.52 ms; GPU busy p50 4.70 ms / p90 5.10 ms; replay recording 2.80 ms/frame; 1,284 / 69,854 frames dropped (1.84%); 330 graphics / 0 compute pipelines (0 failed); memory footprint median 892 MiB / peak 911 MiB; 27 red thermal-throttle transitions; 0 audio underruns across 314,000 callbacks; 8 atomic saves.

## Builds

- `v524288` (1.9.211): `main=a09a7fe78f579b4ca7f97b8a8b9c27cf`, `subsdk0=be1ee79a9968a35a6b63fc8f1036a6d4`, `sdk=e8cdceb1e77a8465fe20f21928e8d296`

## Open

- Memory pool sizes are still the survey's guess and have not been tuned down.
- Frame rate caps below 60 fps (e.g. `present_interval display`) and timed game-speed checks per cap have not been tested; pacing stays Game-owned at native 60 fps.
- Not tested on AYN Thor (Adreno 740 / dual-screen companion), Qualcomm `512.800+`, or builds other than `v524288` (1.9.211).
