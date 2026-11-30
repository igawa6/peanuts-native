# Ys X: Nordics (`0100BAC01E57E000`)

<!-- PEANUTS: Peanuts-only profile (Banana Native has none for this title); Android device runs on a Retroid Pocket Nova -->

Falcom's *Ys X: Nordics* (US release, NIS America), on Falcom's own engine (fdk), SDK `17.5.8`, NVN. The shaders are GLSLC files in `asset/nx/shader` of the RomFS, plus some in `main`. The add-on content has no code and no shaders.

## Status

Played on Android with the Vulkan host, on one phone (Tested on), with Turnip. Boot, the title menus, Load, a field (Haagen Highway: walking, a fight that ended in Game Over, camera pans) and a town (Carnac: walking and camera pans). No crash in 15 launches on Turnip. One run held 10.3 minutes of play in Carnac at the 30 fps cap, with its log. On Qualcomm's driver the game reached the title and Load, then stopped with a GPU hang while it loaded Carnac (Open).

Per cap, measured with `DM_VK_PRESENT_TRACE=1` (game present intervals and the panel's present times), Draw distance at Very high:

| Cap | Scene, length | Frame time median | Slowest frame | Shown on the panel | Game speed |
|---|---|---|---|---|---|
| 30 (default) | Carnac, 170 s / field, 85 s | 33.4 ms | 40.9 ms (field 36.4 ms) | 100 % for 33.4 ms (the panel ran at 60 Hz) | 1.000 (36.65 s) |
| 40 | Carnac, 170 s / field, 85 s | 25.1 ms | 27.2 ms (field 33.7 ms) | 100 % for 25.0 ms (three refreshes at 120 Hz) | 0.997 (36.75 s) |
| 60 | Carnac, 170 s / field, 85 s | 16.7 ms | 25.8 ms (field 41.4 ms) | 100 % for 16.7 ms (two refreshes at 120 Hz) | 0.997 (36.75 s) |

- Game speed: the shot lengths of the New Game intro (four scene cuts at 20 Hz, ±0.05 s per cut) against 36.65 s, the same shots at the game's own 30 fps. 10 game seconds take 10 s at each cap within that precision.
- Memory peak: total PSS 2.66 GiB (2,792,294 kB) (`dumpsys meminfo`, sampled every 2 to 3 minutes and at the end of each run). The phone has 8 GB.
- The 10.3-minute Carnac run at 30: frame time median 33.4 ms, p99 of each 300 frames at most 35.6 ms, 13 red lines (the start-up `not yet on Android` lines only).

## Tested on

- Retroid Pocket Nova, Qualcomm QCS8550 (Snapdragon 8 Gen 2 class, Adreno 740), 8 GB RAM (7.0 GiB to Android), Android 13 (SDK 33). Panel at 120 Hz.
- Turnip T30: PurpleVK 26.3.0-devel (`git-62ac221a33`), `26.3.0-T30-1.4.359`, driver ID 18, driver version `0x6802063`, picked in the app (`DM_VK_DRIVER`).
- Qualcomm's driver (the system's): driver ID 8, version `0x802a4035` (512.676.53), build `69e13475cb`, compiler E031.41.03.47, Vulkan 1.3.128; started with Play anyway from the Turnip recommended dialog.
- APK built from `dev` at `d5126244` with this profile; the pack built on Windows by `scripts/pack_android.py` (Vulkan chain `64c452c06378`).

## Builds

| Version | Display | `main` | `subsdk0` (`NintendoSDK_movie`) | `sdk` |
|---|---|---|---|---|
| `v196608` | `1.0.3` | `c55f6b8aefa54324c8e3debe0912c57c` | `29b829cc3bb8021bbd447c98f71a66f2` | `71b1a025aa30641a53aa4fc53ca742a6` |

Only the update 1.0.3 was tested; the base game (`v0`) is not listed.

## Shaders and Fast Prepare

3,136 shaders after the split (vertex 1,228, pixel 1,867, compute 41; 3,118 from `asset`, 18 from `main`), 41 compute facts, 2,456 vertex/pixel pairs. `shader_files.tsv` lists the 9,039 RomFS files that hold shaders. On Windows: a full split with `DM_SPLIT_FILES` read 52,781 files in 81.2 s; a targeted split with `DM_SPLIT_TARGETED=1` read 9,039 files in 13.8 s (the files were in the disk cache after the full split) and wrote `shader_map.tsv`, `shader_facts.tsv`, `shader_pairs.tsv` and `pso_pairs.tsv` byte for byte the same as the full split and the profile.

## Memory

Start-up (`main+0x8c26f0`) sets the heap to the free memory, rounded down to 2 MiB, less `0x42800000`. The `0xCD500000` pool bounds that request at about `0x8AC00000`. Separately, the engine allocator (`main+0x8c65d8`) requests `10 × 0x42800000` = `0x299000000` bytes (10.39 GiB) of address space with `AllocateAddressRegion`; `main+0x8c5290` sets the `0x42800000` block size. The SDK also takes its node area (about 1 GiB) at the start of the alias region. The profile uses the same partition as the Trails in the Sky profiles (same engine): 16 GiB of alias and a 2.25 GiB heap region. These are reservation sizes; the physical peak is in Status.

<!-- PEANUTS begin: Android -->
## Texture pools (`tex_pool_range`)

The game makes three texture pools of 1,048,576 entries and uses one each frame, in turn. On an earlier host, whose texture table dropped registrations past 2^20 IDs, pools #2 and #3 lost their textures and single frames showed other textures while walking (65 bad frames in a 30-s walk at 30 fps). The profile has no `tex_pool_range` row: on this host, without the key (`DM_NVN_TEXPOOL_RANGE=0`) and with `tex_pool_range 16384` (the build under test still had the row), a 30-s walk at 30 fps showed 0 bad frames in both legs, twice each in Carnac and in the field (screen recordings, frames compared with their neighbours), and no red line.

## Frame rate

The game holds itself to 30 fps. `fdk::Framework` (pointer at `main+0xc50788`) keeps the target rate at `+0x34` and the lowest rate at `+0x30` (both 60 in the constructor). The game writes 30 to `+0x34` and 15 to `+0x30`, and calls the render device's `SetFrameRate(30)` (`main+0x8aa314`), which sets the present interval to 60 / rate (2). Some states use 15 instead of 30 (`main+0x229f50`, `+0x22b41c`).

Unlock (main 1.0.3 only): one reviewed `fpslocker` row writes the frame limit to `Framework+0x34` every frame (`target_i32`). The launcher then presents at interval 1, and the host's frame limiter holds the rate. The choices are 30 (the default, the game's own rate), 40, 60, and Game owned.

The frame step (`main+0x8678b0`) is the measured time, clamped to [1 / `+0x34`, 1 / `+0x30`] seconds, so the game runs on elapsed time. At 60 the game thread often starts a step a few ms after a long one; the floor counted each short step as 16.7 ms, and the game clock ran 1.03 to 1.19 of real time (a probe of the step, on an earlier host). The 40 and 60 caps therefore start a variant of `main` (`patches.py` `VARIANT_CUTS['60']`) without the floor: the step is the measured time, at most 1/15 s. 30 runs the game's own code. Status has the game speed per cap on this host.

40 fps: on a 120 Hz panel, 40 is three refreshes a frame; on a 60 Hz panel it alternates 16.7 and 33.3 ms.

## Draw distance

Each map's scene file has a Clip block with per-platform ratios. The Switch values (`lod_ratio_nx`, `far_clip_ratio_nx`) are lower than the PS4 ones in many towns and fields, for example 0.5 instead of 1.0 in `mp_t1200` (Carnac) and `mp_t1250`. The scene loader (`main+0x3ddb08`) stores them at scene `+0x734` / `+0x738`.

Characters (NPCs, monsters, mounts and the player) have their own draw distance. The `CBasicChr` far fade (`main+0x244630`) fades a character out beyond a fixed 24 m from the camera target, or 2000 m on the sea map.

Game options › **Draw distance** is one choice (`option_group ysx_draw`). Each tier puts a floor under both Clip ratios and sets the character distance:

| Tier | Clip ratio floor | Characters | Words |
|---|---|---|---|
| Default | as shipped | 24 m | 0 |
| High | 1.0 (the PS4 level): `fmaxnm` at `+0x3de8b4` and `+0x3deedc` | 48 m | 6 |
| Very high | 1.5: also the default constants at `+0x3de87c` and `+0x3deea4`, and the path for scenes without a Clip block at `+0x3de5a4` and `+0x3de5a8` | 72 m, plus bit 17 | 14 |
| Ultra (experimental) | 2.0: the same words as Very high | 96 m, plus bit 17 | 14 |

Characters: every tier rewrites the four words `+0x244824`, `+0x24482c`, `+0x244830` and `+0x24483c`, so the radius is selected in integer registers. The sea case keeps 2000 m.

Bit 17: Very high and Ultra replace the four `tbnz w,#17` at `+0x760c`, `+0x15bad0`, `+0x1605b0` and `+0x490494` with `nop`. Models whose `LOD_ysx` flags have bit 17 (15 models, among them the Carnac tree `o_m10plt41` and the ship hulls) otherwise skip `lod_ratio`, so their LOD distance did not scale.

The tiers are restart options. The loader checks every expected word before it writes any (log: `selected option code patches: 14 words` at Very high, seen in this round's runs). On an earlier host build, in Carnac at 60 fps: all tiers 59.9 fps; GPU time p50 4.40 (Default), 4.90 (High), 5.40 (Very high), 5.63 ms (Ultra); High and Ultra show NPCs and stalls beyond 24 m that Default does not show.
<!-- PEANUTS end -->

## Open

- One phone (8 GB) only; no phone with 12 GB or more.
- Qualcomm's driver: one run from a fresh cache; the title screen and Load worked, then `[RED] vk: GPU hang: a submission returned -4 (the device is lost)` at frame 2,892 while Carnac loaded, and the game closed ("The GPU driver stopped responding"). The driver reports no fault details. Not looked into; Turnip is the driver this profile was tested on.
- 40 fps without even frame pacing: on the 120 Hz panel 40 showed every frame for three refreshes (25.0 ms) in the scenes above, which stayed below the GPU limit. In a scene where a frame misses its refresh, 40 is expected to show uneven 25 / 33 ms frames until the host paces presents evenly (a later host pull request); such a scene was not measured here.
- Not run: long combat, area changes, other towns (Reda), the ship deck, cutscene voice timing at 40 and 60 beyond the intro shots, Draw distance tiers other than Very high on this host, the base game `v0`.
- The code has many constants of 1/30 s; not all are reviewed for the 40 and 60 caps.
- `nvnCommandBufferResolveDepthBuffer` is a no-op on the host; no visible error was seen.
