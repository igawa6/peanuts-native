# Monster Hunter Stories 2: Wings of Ruin (`0100E21011446000`)

<!-- PEANUTS: Peanuts-only profile; whole file Peanuts' own -->

Update 1.5.2 (v589824) over base v0, SDK 9.6.0, Capcom MT Framework (ARC archives + SPK shader package), NVN. Modules `main`, `subsdk0` (`NintendoSDK_movie`) and `sdk`.

## Status

Playable on Android past initial level load on both Qualcomm system drivers (with `vk_enc_qcom_old off`, #1454) and Turnip Mr. Purple T30 with zero crashes, working atomic saves, and normal 1x game speed across `30 / 40 / 45 / 60` fps (`fps_limit 30`, `fps_limit_min 30`; `20` fps excluded). Requires `mem_used 0x5000000` (modules take 68 MB, above the 64 MB default), `depth_mode zero`, and `ikb_appear_delay 25` + `ikb_word_guard on` (#1586) for inline keyboard character naming.

Visuals show black briefly while pipelines are being built, then render cleanly. Cutscene audio desync and post-drop audio slowdown are resolved by setting `PN_AUDIO_FOLLOW=0` in Extra environment settings (verified on both OnePlus 13R and AYN Thor).

`shader_split.py` extracted 36,366 shaders (18,183 vertex, 18,183 pixel; 36,366 variation pairs, all from `nativeNXx64/`). On-device packing produced 37,558 SPIR-V modules (157.7 MB compressed); Turnip T30 prepared all 36,366 profile shader parts in 5.7 s. `shader_files.tsv` lists the 2 of 18,485 RomFS files that hold shaders; a full split took 5m 10.2s and a targeted split (`DM_SPLIT_TARGETED=1`) took 33.0s, producing identical `shader_map.tsv`, `shader_facts.tsv`, `shader_pairs.tsv`, and `pso_pairs.tsv` byte for byte.

Memory layout values (`mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`, `sys_resource 0x0`) are the survey's guess.

## Tested on

- **OnePlus 13R** (`CPH2691`, Snapdragon 8 Gen 3, Adreno 750, 12 GB / 11.0 GiB usable RAM, Android 17 / SDK 37), `peanuts-native-0.1.10-dev` (`sgsr1`, `DM_VK_PSO_ASYNC=2`, with #1454 + #1586):
  - **Qualcomm system driver** (`Qualcomm Technologies Inc. Adreno Vulkan Driver`, build `fbaa41a131`, `Ib9ac275061`, Date `07/31/26`, compiler `E031.45.02.43`, driver ID 8, `0x802fa031`, Vulkan 1.3.128), `PN_AUDIO_FOLLOW=0`, `vk_enc_qcom_old off`: ~19.7 min (40,889 frames), 1,644 graphics / 0 compute pipelines (0 failed), peak footprint 1,782 MiB, 48 atomic saves, 4 boot audio underruns then 0 across 312,000 callbacks, normal 1x game speed and clean audio across all caps:
    - **30 fps (default):** 30.00 fps median (29.12 mean), frame p50 33.30 ms / p95 33.43 ms / slowest 2,724.2 ms (transition/load), GPU p50 7.30 ms / p90 8.60 ms, 43/22,188 dropped (0.19%).
    - **40 fps:** 40.00 fps median (37.14 mean), frame p50 25.00 ms / p95 25.09 ms / slowest 230.1 ms, GPU p50 11.40 ms / p90 11.90 ms, 214/4,196 dropped (5.10%).
    - **45 fps:** 45.00 fps median (41.87 mean), frame p50 22.22 ms / p95 22.30 ms / slowest 502.7 ms, GPU p50 6.70 ms / p90 7.20 ms, 317/5,392 dropped (5.88%).
    - **60 fps:** 60.10 fps median (57.85 mean), frame p50 16.65 ms / p95 16.73 ms / slowest 343.3 ms, GPU p50 6.80 ms / p90 7.70 ms, 242/8,698 dropped (2.78%).
  - **Turnip Mr. Purple T30** (`PurpleVK 26.3.0-devel (git-62ac221a33)`, driver ID 18, `0x6802063`, Vulkan 1.4.359): ~7.0 min (23,725 frames) at 60 fps (60.10 fps median / 58.03 mean, frame p50 16.63 ms / p95 20.49 ms / slowest 687.8 ms, GPU p50 5.50 ms / p90 6.00 ms, 27/23,668 dropped (0.11%), 1,760 graphics pipelines / 0 failed, peak footprint 2,720 MiB, 9 atomic saves, 4 boot underruns then 0).
- **AYN Thor** (Adreno 740, 14.9 GiB RAM, Android 13 / SDK 33, tested by Mr Bare Bones), `peanuts-native-0.1.10-dev` (`sgsr1`, `DM_VK_PSO_ASYNC=2`):
  - **Turnip Mr. Purple T30** (`PurpleVK 26.3.0-devel (git-62ac221a33)`, driver ID 18, `0x6802063`, Vulkan 1.4.359):
    - Long run (~23.5 min, 63,649 frames, 2,362 graphics pipelines / 0 failed, peak footprint 2,955 MiB, 34 atomic saves, 4 boot underruns then 0 across 380,000 callbacks): **30 fps** (30.00 med, p50 33.34 / p95 33.65 / slowest 129.3 ms, GPU 9.70 ms), **45 fps** (45.00 med, p50 22.22 / p95 22.26 / slowest 4,721.8 ms during `swkbd` entry, GPU 7.10 ms), **60 fps** (60.00 med, p50 16.67 / p95 16.71 / slowest 239.1 ms, GPU 6.20 ms).
    - `PN_AUDIO_FOLLOW=0` run (~9.2 min, 32,215 frames, 2,020 pipelines, peak 2,749 MiB): 60.00 fps med (p50 16.67 / p95 18.11 / slowest 509.9 ms, GPU 6.20 ms); cutscene and gameplay audio fully synced with no slowdown on drops.
    - `PN_AUDIO_FOLLOW=2` run (~10.6 min, 35,582 frames, 2,610 pipelines, peak 3,470 MiB): **40 fps** (39.10 med, p50 24.99 / p95 37.96 / slowest 156.4 ms) and **60 fps** (60.00 med, p50 16.67 / p95 16.70 / slowest 3,896.4 ms).

## Builds

- `v589824` (1.5.2): `main=e0ccc6bb309ebb8d80976a2b5d419a00`, `subsdk0=3ab92c3444d4ece2f52417b5d8ee86eb`, `sdk=95832210b36121e88b4f9b7b66239dad`

## Open

- Depends on #1454 (`vk_enc_qcom_old`) and #1586 (`InlineKeyboard` UTF-8 callbacks + `ikb_appear_delay` + `ikb_word_guard`): add `vk_enc_qcom_old off`, `ikb_appear_delay 25`, and `ikb_word_guard on` to `game.tsv` once both land on `dev`.
- Turnip `27.0.0-R2` has not been tested (tested on Turnip Mr. Purple T30 and Qualcomm system driver `512.762.49`).
- Memory pool sizes are still the survey's guess and have not been tuned down.
- Not tested on Qualcomm `512.800+` drivers or builds other than `v589824` (`1.5.2`).
