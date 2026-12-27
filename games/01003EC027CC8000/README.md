# Deep Rock Galactic: Survivor (`01003EC027CC8000`)
<!-- games table row: build=1.0.3 (v196608) | sdk=21.4.11 | engine=Unity 6000.4.12f1 IL2CPP, FMOD | comment=PEANUTS: Peanuts-only profile, Retroid Pocket 5 Turnip T30 playable -->

Update 1.0.3 (`v196608`) over the base game, Nintendo SDK 21.4.11. **Unity 6000.4.12f1** (IL2CPP, Universal Render Pipeline) with FMOD, rendering with **NVN**, 64-bit. Modules `main`, `subsdk0` (NintendoSDK_movie) and `sdk`.

## Status

Verified playable with full 3D rendering on **Retroid Pocket 5** (`SM8250`, Snapdragon 865 / Adreno 650, 7.5 GiB RAM, Android 13) using **Turnip T30** (`MrPurple666/purple-turnip`, `26.3.0-T30-1.4.359`): passed Readiness check (`PASS`) and Graphics self-test (`PASS`), and ran **11.1 minutes (39,507 frames, 664.95 s)** on branch commit `f96994422890` (`60.0 fps` median, `0.37 %` dropped frames, `0` missing shaders) alongside a **308 s / 17,746+ frame** interactive dive session on `8d8214e7` (menus, Cavernas Cristalinas combat, XP pickup, level-up, weapon stats, `15` inspected screenshots, audio, live controller input, and transactional saves).

- **Smoke route** ([`smoke.tsv`](smoke.tsv)): cold empty save through the title screen, Main Missions (Elimination, Sector 01, Crystalline Caverns), Scout (Classic), Hazard I, dive load, and early combat movement. Verified on Retroid Pocket 5 (Turnip T30) with `scripts/device_smoke.py` (`--order AB`, `f96994422890`): both runs reached `frame 5213` / `5189` (`1/1`), `59.67 fps` in window (`70..90 s`), `p50/p95` `17.0/24.25 ms` and `16.88/25.01 ms`, `0` missing shaders, and no new `[RED]` kinds.

Qualcomm's Adreno 650 Android 13 system driver (`Vulkan 1.1.128`) and Samsung Galaxy A51's ARM Mali-G72 system driver (`Vulkan 1.1.213`) both lack Vulkan 1.3 and required descriptor/timeline/dynamic-rendering features; both reach Stage 8 (frame loop) at 57 to 60 fps with draws disabled (`nothing is drawn`). Adreno 7xx/8xx and Qualcomm Vulkan 1.3 system drivers remain untested.

## Tested on

- **Moorechip Retroid Pocket 5 (`SM8250`, Adreno 650, `MemTotal` 7,700 MiB, Android 13 SDK 33):**
  - **Turnip `26.3.0-T30-1.4.359` (`PurpleVK 26.3.0-devel git-62ac221a33`, `driverID 18`, `0x6802063`, `Vulkan 1.4.359`, `Turnip_Adreno_Driver_T30_Mr_Purple_666_`):**
    - On commit `f96994422890` (`origin/dev` branch, shader chain `077302b21a05`, `PN_BUILD_ID 84CA95B165E778E3`):
      - `device_smoke.py` (`--order AB`, 92 s/run): `1/1 -> 1/1` reach (`5213`, `5189` frames), `59.67 fps` in window, `0 -> 0` missing shaders; screenshots confirm dive ready screen (`shot-55.png`) and live combat (`shot-88.png`).
      - 11.1-minute Tier B scripted session (`664.95 s`, `39,507` frames): Readiness `PASS`; `132` pace readings (`30.0 / 60.0 / 60.2 fps`), `44` game fps readings (`1.7 / 59.9 / 60.2`), `p50` median `16.80 ms` (`16.51` to `17.97 ms`), `p95` median `23.07 ms` (`21.14` to `27.65 ms`, startup worst `2,335.84 ms`), `143` of `39,092` on-screen frames dropped (`0.37 %`).
      - Active combat in that scripted run covered frames `3,062` to `10,535` (`158` to `324` draws/frame, `56.0` to `60.2 fps`, `GPU 15.78 ms` at `196` draws on frame `10,564`); after ~`frame 10,820`, the remaining ~8 minutes ran on post-run menu UI (`67` draws/frame at `60.0 fps`).
      - Pipelines & audio: `119` graphics + `4` compute pipelines built with `0` failed (`129` prewarm keys written to `vk_pipelines.keys` `33,216` B and `vk_pipelines.keys.programs2` `7,296` B), `0` missing shaders, `176,000` audio callbacks (`0` underruns).
      - `[RED]` lines: `vk: ADPF session of 1 threads not made` (2x; Turnip uses KGSL GPU clock floor) and `nvnTextureViewCompare` (464x; non-fatal). Two `[game-catchup-stall]` lines occurred at startup (`frame 3`, `3.74 s`).
    - Earlier interactive session on `8d8214e7` (`Turnip T30`): Readiness `PASS` (all 13 checks), Graphics self-test `0` (`PASS`, `600` frames), and **308 s / 17,746+ frames** interactive dive gameplay (`DM_WATCH_STALL=25`) across `pt-BR` menus, `Cavernas Cristalinas`, Scout (`Clássico`), drop-pod landing, movement, combat, Nitra/Gold/XP collection, `Subida de nível` upgrade screen, and weapon stats (`58.39 fps` avg, `1% low 28.99 fps`, `197` to `251` draws/frame, `0` depth/Z-fighting/shader issues across 15 inspected PNG screenshots).
  - **Qualcomm System Driver (`Adreno (TM) 650`, `Vulkan 1.1.128`, version `0x802ea000`, tested on `8d8214e7`):**
    - Readiness check `FAIL` (`vk.api 1.1.128 < 1.3`, timeline semaphores, dynamic rendering, texture tables; placed memory supported via `memory.fdAlias=1`). Graphics self-test returned `1` (`FAIL: device Adreno (TM) 650 is Vulkan 1.1: the replay needs 1.3`).
    - `Try anyway` reached Stage 8 (frame loop, `461+` frames at `60.0 fps`) with draws disabled.
- **Samsung Galaxy A51 (`SM-A515F`, Exynos 9611 ARMv8.0-A, ARM Mali-G72 `OpenGL ES 3.2 v1.r38p1`, `Vulkan 1.1.213`, `0x9801000`, system driver, 3.5 GiB RAM, Android 13 SDK 33, tested on `8d8214e7`):**
  - Readiness check `FAIL` (`1.1.213 < 1.3`, timeline semaphores, dynamic rendering, `VK_KHR_map_memory2`, `VK_EXT_map_memory_placed`, descriptor indexing); Graphics self-test returned `1`.
  - `Start anyway (black screen)` (`DM_WATCH_STALL=25`) reached **Stage 8 (frame loop)** for **4,800 frames (~129.9 s)** at `57.1` to `60.0 fps` (`p50 16.57` to `16.75 ms`, `p95 18.36` to `27.94 ms`), `.nup` `rom:` mount (`98` entries), `nnSdk-21_4_11-Release` (`0` stubs), NVN `55.15`, AAudio `48000 Hz`, `DM_CTL` input, and `PlayerPrefs.bin` + `saves/save_slot1.dat` (`2,288` B) saves, with draws off.
  - Diagnostic check `DM_NVN_TSV_CALLS=1` hit `SIGILL` at `libnxhost.so+0x57278c` (`nvnth_6`: `stadd x17, [x16]`) because `nvn_thunks.S` emits ARMv8.1-A LSE atomics unsupported on Exynos 9611 (ARMv8.0-A).

## Builds

| Version | Module | Build ID |
|---|---|---|
| 1.0.3 (`v196608`) | `main` | `84ca95b165e778e31a812f5e361d5845` |
| 1.0.3 (`v196608`) | `subsdk0` | `ad9ab2f4d3a3f5beff99d002777afa57` |
| 1.0.3 (`v196608`) | `sdk` | `f1dac4718472539c213a4892547608a5` |

The display version is `1.0.3` (`v196608`); `build`, `package` and `shader_versions` all use `v196608`. The base game (`v0`) is not registered separately.

## Shaders

- `shader_split.py` finds 10,155 stage shaders (compute 1,412, geometry 1, pixel 4,369, vertex 4,373): 10,144 from Unity Shader/ComputeShader objects across `Data/` (41 UnityFS bundles and serialized `Data/*.assets` / `Data/Resources/*` files, `shader_groups /Data/=data`) and 11 whole GLSLC outputs in `main`, with 1,412 compute answers and 4,373 variation pairs.
- `shader_files.tsv` records the 23 RomFS files holding shaders. A targeted split (`DM_SPLIT_TARGETED=1`) matches the full split byte for byte on `shader_map.tsv`, `shader_facts.tsv`, `shader_pairs.tsv` and `pso_pairs.tsv` (verified on `origin/dev`: 3.23 s targeted).
- `vk_android_build.py` translates all 10,155 shaders into 13,875 SPIR-V modules (10,155 base, 1,577 `MOD_UINT`, 938 `MOD_UINT_MIXED`, 1,205 `MOD_SHUFFLE_LDS`; 58.3 MB compressed, 185.1 MB uncompressed), all valid under `spirv-val --target-env vulkan1.3`.

## Memory

- `mem_reserve 0x140000000` (5 GB), `mem_alias 0x118000000` (4.375 GB), `sys_resource 0x1000000` (16 MB), and `address_space 39` (64 GB Switch alias VA) match the `main.npdm` survey (`0.12 GB` heap region, `0.25 GB` stack region).
- On Retroid Pocket 5 (`7,700 MiB` RAM) with Turnip T30 at commit `f96994422890`, the game mapped up to `1.51 GB` in the alias region (`+3.01 GB` VA of `64.00 GB`), peaked at `597 MB` placed GPU memory (`215 MB` images / `608` tracked), `memory footprint` `1,457 / 1,754 / 1,780 MiB`, `GPU memory` `503 / 801 / 839 MiB`, and `dumpsys meminfo` (`640 s`, `pid 15322`) `TOTAL PSS 2,115,803 KB` (~2.02 GiB) / `TOTAL RSS 2,226,412 KB` (~2.12 GiB). (Earlier `8d8214e7` Turnip T30 dive session recorded `TOTAL PSS 2,181,769 KB` / `250 MB` images / `676` tracked.)
- On Samsung Galaxy A51 (3.5 GiB RAM, draws off, `8d8214e7`), alias mapping reached `1.26 GB` (`+2.51 GB` VA) and `TOTAL PSS` `1,184,646 KB` (~1.13 GiB) / `TOTAL RSS` `1,256,462 KB` (~1.20 GiB).

## Open

- Longer continuous active gameplay past wave 1 (Extraction, Boss fights, later stages and biomes; in the 11.1-minute `f96994422890` scripted run, active combat stopped after ~3 min at frame `10,820` before menu idle).
- Adreno 7xx/8xx and Qualcomm Vulkan 1.3 system drivers not tested (`f96994422890` ran Turnip T30 only; Qualcomm system driver Vulkan 1.1.128 and Mali-G72 Vulkan 1.1.213 were only tested on `8d8214e7` and lack Vulkan 1.3).
- Prewarm seed (`vk_prewarm.bin`) not yet generated from the attached `vk_pipelines.keys` (`33,216` B) and `vk_pipelines.keys.programs2` (`7,296` B).
- Standalone SurfaceFlinger frame-latency check (`dumpsys SurfaceFlinger --latency`), base game (`v0`) without update `1.0.3`, and save persistence across Android process kill / relaunch not yet checked.
- `[RED] NVN unimplemented function called: nvnTextureViewCompare` occurred 464 times during the 11.1-minute RP5 run (57 times on A51; shared Unity 6 NVN host issue also seen in `0100C9302832C000` and `0100D5B026844000`, non-fatal).
- `baseline 2` epoch 2 default gates ran cleanly on RP5 + Turnip T30 without visual or memory-eviction regressions (`finalized pool ... evicted 2 images` freed `12.0 MiB`, zero texture corruption observed).
- On ARMv8.0-A CPUs (observed on Exynos 9611 / Galaxy A51): `DM_NVN_TSV_CALLS=1` hits `SIGILL` on `stadd` in `nvn_thunks.S` (shared host diagnostic thunk issue).
