# A Short Hike (`01004890117B2000`)
<!-- games table row: sdk=12.3.9 | engine=Unity 2019.4.29f1 IL2CPP, FMOD -->

Update 1.9.211 (v524288) over base v0, SDK 12.3.9, Unity 2019.4.29f1 IL2CPP with FMOD, NVN. Modules `main`, `subsdk0` (`NintendoSDK_movie`) and `sdk`.

## Status

Playable on Android past initial level load on both Turnip and the Qualcomm system driver with zero crashes, zero Vulkan/device-lost errors, zero audio underruns, and working atomic saves. Frame pacing is left Game-owned at native 60 fps (`interval 1` 100%); game speed was checked against 30 s screen recordings of summit gameplay and boot-to-play (10 s wall-clock = 10 s in-game animation, dialogue, and audio at 1.0x).

`shader_files.tsv` lists the 11 RomFS files holding shaders; targeted and full splits produce matching profile tables with 0 runtime shaders missing.

## Tested on

OnePlus 13R (`CPH2691`, Snapdragon 8 Gen 3, Adreno 750, 12 GB / 11.0 GiB usable RAM, Android 17 / SDK 37), `peanuts-native-0.1.11-dev` (`4fbabed0de37`), `sgsr1`, `DM_VK_PSO_ASYNC=2`, fresh pipeline cache, no Extra environment overrides:

- **Qualcomm system driver** (`512.762.49`, `0x802fa031`, Vulkan 1.3.128): 36.8 min (`131,879` frames), 60.00 fps median (59.84 mean), 1.0x game speed; frame time median p50 16.48 ms / p95 21.60 ms / slowest 230.3 ms (scene load at frame 2,010); footprint peak 1,105 MiB (PSS `523,418` → `941,770 kB`).
- **Turnip `27.0.0-R2`** (`Mesa 27.0.0-devel (git-2648b2059f)`, `0x6863063`, Vulkan 1.4.367, GPL on): 33.7 min (`120,025` frames), 59.95 fps median (59.39 mean), 1.0x game speed; frame time median p50 16.48 ms / p95 22.49 ms / slowest 418.0 ms (scene load at frame 1,100); footprint peak 1,115 MiB (PSS `613,518` → `979,977 kB`).

## Builds

- `v524288` (1.9.211): `main=a09a7fe78f579b4ca7f97b8a8b9c27cf`, `subsdk0=be1ee79a9968a35a6b63fc8f1036a6d4`, `sdk=e8cdceb1e77a8465fe20f21928e8d296`

## Open

- Memory pool sizes (`mem_reserve`, `mem_alias`, `sys_resource`) are still the survey's guess and have not been tuned down against the ~1.1 GiB measured peak.
- Frame rate caps below 60 fps (e.g. `present_interval display`) and timed game-speed checks per cap have not been tested; pacing stays Game-owned at native 60 fps.
- Not tested on AYN Thor (Adreno 740 / dual-screen companion), Qualcomm `512.800+`, or builds other than `v524288` (1.9.211).
