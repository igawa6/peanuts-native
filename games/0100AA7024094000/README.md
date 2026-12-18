# MLB The Show 26 (`0100AA7024094000`)
<!-- games table row: sdk=19.3.11 | engine=San Diego Studio's engine | comment=PEANUTS: Peanuts-only profile; runs on Turnip, system driver hangs entering 3D -->

Update 1.0.17 (`v1114112`) over the base game (`v65536`), with DLC `0100AA7024095001`; the shader tables are built against 1.0.17. SDK 19.3.11 (same `sdk` binary as [Pokémon Legends: Z-A](../0100F43008C44000/README.md)). San Diego Studio's proprietary engine on NVN graphics. Modules `main` and `sdk` (no NROs, no runtime GLSLC).

## Status

Boots and plays on Android with a Turnip driver (with the prerequisite AudioOut and NVN/Vulkan fixes): verified from cold boot through intro movies, save creation, menus, Create-a-Player, and 3D gameplay with default settings (no per-game environment overrides). No shader was missing from the library and 0 `[RED]` lines were logged in the clean Turnip run. On Qualcomm's system driver, the game boots through menus and hits a GPU hang (`VK_ERROR_DEVICE_LOST`) when entering 3D player rendering.

- **Frame rate.** No frame-rate key is set yet (the game requests present interval 1, 60 fps target, Game owned). In the verified 9,595-frame Turnip T30 run: 13 readings, 28 / 49 / 63.4 fps (min / median / max; 54.5 fps during 3D rendering at 708 draws); frame time p50 16.46 / 18.36 / 27.2 ms, p95 17.41 / 25.45 / 40.22 ms, worst 714.68 ms (scene load at frame 3,428); 2,800 of 9,587 frames dropped. Game speed at lower caps was not measured, so no cap is offered.
- **Memory.** Footprint peaked at 3,143 MiB (median 3,063 MiB); GPU memory peaked at 1,709 MiB (median 1,219 MiB). `mem_used 0x5e00000` (94 MiB) is measured from the rewritten 1.0.17 modules (`main` `0x4c04000` + `sdk` `0xd1c000` = `0x5a00000`, 90 MiB). `mem_reserve`, `mem_alias`, `mem_stack`, and `app_pool` are survey estimates (`games/profile_guess.py`), not runtime-measured.

## Tested on

- **Device:** AYN Thor, Snapdragon 8 Gen 2 (Adreno 740), 15,255 MiB (~16 GB) RAM, Android 13 (SDK 33).
- **Turnip driver:** PurpleVK public driver (`PurpleVK 26.3.0-devel`, `git-62ac221a33`, Mr Purple T30, driver ID 18, Vulkan 1.4.359) — menus, intro FMV, saves, Create-a-Player (licensed faces, uniforms, and CAP faces/arms), and 3D gameplay (`9,595` frames, 0 `[RED]` lines, `main` build ID `71E86C764751F768`, shader chain `f36b2a1bcf19`).
- **Qualcomm system driver:** driver ID 8 (`69e13475cb`, Vulkan 1.3.128) — boots cleanly through menus (~59.4 fps, 2,085 frames, 1,502 MiB footprint peak) and hits a GPU hang (`VK_ERROR_DEVICE_LOST` / `-4`, fence 2309, frame 2308, 309 draws) when entering 3D player rendering.
- **Build:** source-built test APK (`dev.nxnative.android.peanutstest`) with the prerequisite AudioOut and NVN/Vulkan fixes, packed from a standalone 1.0.17 `.nup`.

## Builds

| Version | `main` | `sdk` |
|---|---|---|
| 1.0.17 (`v1114112`) | `71e86c764751f768e61acbaf7a20919e` | `df7a3960c74c3a4803f826c587153252` |

Only 1.0.17 was run.

## What it needs

Profile keys in [`game.tsv`](game.tsv):

| Setting | Where | Why |
|---|---|---|
| `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | `game.tsv` | survey estimates (`profile_guess.py`), not runtime-measured |
| `mem_used 0x5e00000` | `game.tsv` | measured: rewritten modules (`main` `0x4c04000` + `sdk` `0xd1c000` = `0x5a00000`, 90 MiB) exceed the 64 MiB (`0x4000000`) default; without it `nninitStartup` asks `SetHeapSize(0xc9400000)` and aborts with `Result 0x1003` at `main+0x5b1b60` |
| `sys_resource 0x0` | `game.tsv` | no system resource declared in `main.npdm` |
| `modules main sdk` | `game.tsv` | no subsdk or NRO modules |
| `shader_groups` | `game.tsv` | all shaders come from `/NSW/SHADERS/` |

## Shaders

- RomFS: 85,389 files, 35.02 GB. Precompiled shaders live as uncompressed GLSLC outputs (`0x19866891` + NVN `0x98761234` control sections) inside `.fxbnvn` files under `NSW/SHADERS/BANK_STANDARD/` and `NSW/SHADERS/BANK_DEFERRED/` (~180 MB total).
- `shader_split.py` found 3,445 shaders: 244 compute, 1,757 pixel, 1,444 vertex (all `nsw`), 5,776 variation pairs, 244 compute facts, 0 conflicts, 0 `[RED]` lines.
- All 3,445 / 3,445 shaders translated to SPIR-V (5,381 modules, 69.1 MB Vulkan library) and passed `spirv-val --target-env vulkan1.3` with 0 undecoded bindings and 0 FP64 left.
- `shader_files.tsv` lists the 438 RomFS files that hold shaders so on-device Prepare skips the other 84,951 files.
- Split verification on 1.0.17 `.nup` (Linux x86-64, `J=8`): full scan of 85,389 files took **94.21 s**; targeted scan (`DM_SPLIT_TARGETED=1`) of the 438 files in `shader_files.tsv` took **2.38 s**; `shader_map.tsv`, `shader_facts.tsv`, `shader_pairs.tsv`, and `pso_pairs.tsv` match byte for byte.
- `pso_manifest.tsv` has no rows (no Mac recording). A Turnip T30 run's `vk_pipelines.keys` (205,864 bytes) is attached to the pull request for the prewarm seed.

## Rewrite census

From the survey, before any rewrite:

- `main`: 7,374,194 instructions (2 undecodable), 15,782 `x18` uses, 2,543 `mrs tpidr_el0`.
- `sdk`: 1,652,874 instructions (2 undecodable), 14,860 `x18` uses, 123 `mrs tpidrro_el0`, 58 `svc`, 40 `mrs cntpct_el0`, 3 `msr tpidr_el0`, 2 `mrs tpidr_el0`.

## Found on this game

- **Resolved (`game.tsv`): `nninitStartup` aborts on `SetHeapSize` with `Result 0x1003` at `main+0x5b1b60`.** Rewritten modules occupy `0x5a00000` (90 MiB), exceeding the default 64 MiB `mem_used`. Setting `mem_used 0x5e00000` (94 MiB) fixes the reported used size.
- **Resolved (prerequisite AudioOut PR):** clock-paced AAudio feeder ring and startup hold-off (fixes splash-screen hang in `NCA::PumpThread`), unopened AudioOut getter fallback, and `nn::audio::ContainsAudioOutBuffer` (fixes FMV `SIGSEGV` at `sdk+0x1e7e24`).
- **Resolved (prerequisite NVN/Vulkan PR):** split >32 command-buffer handle binds (eliminated 35,846 dropped 119/121-handle binds), unaligned storage texel buffer scratch bounce in compute dispatches (fixes skinned player meshes), packed `RGB10A2` integer/scaled vertex formats, 1M bindless storage image slot cap, cube-compatible `2D_ARRAY`/`CUBEMAP` target sharing (fixes black IBL reflections/uniforms), multi-mip BC alias sync (fixes composited player faces), aliased GPU image lookup in `nvnTextureReadTexels` (fixes Create-a-Player face skin tone). The Turnip format-list drop for `STORAGE_BIT` images with sRGB views is dropped: on the full stack the Create-a-Player arms and hands are normal without it, and the drop never fired.

- **Current (`game.tsv`): `baseline 5`.** The game takes the four default gates its NVN / Vulkan fixes ship behind: `DM_VK_CUBE_SHARE`, `DM_VK_BC_ALIAS_LEVELS` and `DM_VK_READTEXELS_ALIAS` (epoch 4: HDR cubemaps shared between `2D_ARRAY` and `CUBEMAP`, face textures alias-synced across mip counts, `nvnTextureReadTexels` finding the aliased image), `DM_VK_IMG_SLOTS` (5: a 262,144-entry storage image table). A run with a gate set to 0 in `env.txt` shows what it changes. Not yet run on a device with the gates on: the lines above were measured with the original combined change, and the "prerequisite NVN/Vulkan PR" line describes it (the storage texel buffer bounce is withdrawn pending a test with the alignment rule of #2062, and the storage image table is 1 << 18 here).

## Open

- Depends on the prerequisite AudioOut and NVN/Vulkan pull requests landing on `dev`.
- **Qualcomm system driver (`driver_id=8`, `69e13475cb`, Vulkan 1.3.128, Adreno 740):** GPU hang (`VK_ERROR_DEVICE_LOST`, fence 2309, frame 2308, 309 draws) when entering 3D player rendering; root cause not yet isolated.
- Not yet tested on Turnip 27.0.0-R2 (tested on Mr Purple T30) or on another Android phone.
- Game speed at 30/40/60 fps caps and an extended 10+ minute full-inning gameplay session on `dev` were not measured yet.
- Base build `v65536` (without update 1.0.17) was not run.
- `mem_reserve`, `mem_alias`, `mem_stack`, and `app_pool` remain survey estimates, not runtime-measured.
