# Deep Rock Galactic: Survivor (`01003EC027CC8000`)

Update 1.0.3 (`v196608`) over the base game, Nintendo SDK 21.4.11. **Unity 6000.4.12f1** (IL2CPP, Universal Render Pipeline) with FMOD, rendering with **NVN**, 64-bit. Modules `main`, `subsdk0` (NintendoSDK_movie) and `sdk`.

## Status

Verified playable with full 3D rendering on **Retroid Pocket 5** (Snapdragon 865 / Adreno 650, 7.5 GiB RAM, Android 13) using **Turnip T30** (`MrPurple666/purple-turnip`, `26.3.0-T30-1.4.359`): passed Readiness check and Graphics self-test (`PASS`), rendered menus, mission/class selection, drop-rig load, movement, combat, XP pickup, and level-up across **308 s / 17,746+ frames** (`58.39 fps` average, `28.99 fps` 1% low, `59–60 fps` steady combat) with audio, live controller input, and transactional saves.

Qualcomm's Adreno 650 Android 13 system driver (`Vulkan 1.1.128`) and Samsung Galaxy A51's ARM Mali-G72 system driver (`Vulkan 1.1.213`) both lack Vulkan 1.3 and required descriptor/timeline/dynamic-rendering features; both reach Stage 8 (frame loop) at 57–60 fps with draws disabled (`nothing is drawn`). Adreno 7xx/8xx and Qualcomm Vulkan 1.3 system drivers remain untested.

## Tested on

- **Moorechip Retroid Pocket 5 (`QTI SM8250`, Adreno 650, 7.5 GiB RAM, Android 13 SDK 33):**
  - **Turnip `26.3.0-T30-1.4.359` (`PurpleVK 26.3.0-devel git-62ac221a33`, `driverID 18`, `Vulkan 1.4.359`, `Turnip_Adreno_Driver_T30_Mr_Purple_666_`):**
    - Readiness check `PASS` (all 13 checks including `VK_EXT_map_memory_placed`, timeline semaphores, dynamic rendering, descriptor indexing). Graphics self-test returned `0` (`PASS`, 600 frames presented).
    - Ran **308 s / 17,746+ frames** cleanly (`DM_WATCH_STALL=25`) before stopped via `adb control`: title screen (`pt-BR` localization), main menu, mission/sector/biome (`Cavernas Cristalinas`), class/mod selection, drop-pod landing, live analog movement, combat, Nitra/Gold/XP collection, level-up (`Subida de nível`), and weapon stats screens (`1920x1080`, `depth mode near=0`, zero depth/Z-fighting/shader artifacts across 15 inspected screenshots).
    - Performance & pipelines: `58.39 fps` average (`1% low 28.99 fps`, `p50` `16.69–17.97 ms`, `197–251` draws/frame in combat, `0` draws skipped once cached, `122` graphics/compute pipelines built with `0` failed; `vk_pipelines.keys` `31,368` B and `vk_pipelines.keys.programs2` `7,040` B generated).
    - `[RED]` lines: `ADPF session of 1 threads not made` (2×; Turnip uses KGSL GPU clock floor `100 %`) and `nvnTextureViewCompare` (209×; non-fatal). One `[game-catchup-stall]` occurred during level load at frame 9,144 (`449.9 ms`).
  - **Qualcomm System Driver (`Adreno (TM) 650`, `Vulkan 1.1.128`, version `0x802ea000`):**
    - Readiness check `FAIL` (`vk.api 1.1.128 < 1.3`, timeline semaphores, dynamic rendering, texture tables; placed memory supported via `memory.fdAlias=1`). Graphics self-test returned `1` (`FAIL: device Adreno (TM) 650 is Vulkan 1.1: the replay needs 1.3`).
    - `Try anyway` reached Stage 8 (frame loop, `461+` frames at `60.0 fps`) with draws disabled.
- **Samsung Galaxy A51 (`SM-A515F`, Exynos 9611 ARMv8.0-A Cortex-A73/A53, ARM Mali-G72 `OpenGL ES 3.2 v1.r38p1`, `Vulkan 1.1.213`, version `0x9801000`, system driver, 3.5 GiB RAM, Android 13 SDK 33):**
  - Readiness check `FAIL` (`1.1.213 < 1.3`, timeline semaphores, dynamic rendering, `VK_KHR_map_memory2`, `VK_EXT_map_memory_placed`, descriptor indexing); Graphics self-test returned `1`.
  - `Start anyway (black screen)` (`DM_WATCH_STALL=25`) reached **Stage 8 (frame loop)** for **4,800 frames (~129.9 s)** at 57.1–60.0 fps (`p50 16.57–16.75 ms`, `p95 18.36–27.94 ms`), `.nup` `rom:` mount (`98` entries), `nnSdk-21_4_11-Release` (`0` stubs), NVN `55.15`, AAudio `48000 Hz`, `DM_CTL` input, and `PlayerPrefs.bin` + `saves/save_slot1.dat` (`2,288` B) saves, with draws off.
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
- `shader_files.tsv` records the 23 RomFS files holding shaders. A targeted split (`DM_SPLIT_TARGETED=1`) produces `shader_map.tsv`, `shader_facts.tsv`, `shader_pairs.tsv` and `pso_pairs.tsv` identical byte for byte to the full split (full split: 2.84 s, targeted split: 3.08 s on x86-64 Linux).
- `vk_android_build.py` translates all 10,155 shaders into 13,875 SPIR-V modules (10,155 base, 1,577 `MOD_UINT`, 938 `MOD_UINT_MIXED`, 1,205 `MOD_SHUFFLE_LDS`; 58.3 MB compressed, 185.1 MB uncompressed), all valid under `spirv-val --target-env vulkan1.3`.

## Memory

- `mem_reserve 0x140000000` (5 GB), `mem_alias 0x118000000` (4.375 GB), `sys_resource 0x1000000` (16 MB), and `address_space 39` (64 GB Switch alias VA) match the survey from `main.npdm` (`0.12 GB` heap region, `0.25 GB` stack region).
- On Retroid Pocket 5 (7.5 GiB RAM) with Turnip T30 through mission load and active combat, the game mapped up to `1.51 GB` in the alias region (`+3.00 GB` VA of `64.00 GB`), peaked at `597 MB` placed GPU memory and `250 MB` images (`676` tracked; `88`–`107 MiB` working set), and reached `dumpsys meminfo` peak `TOTAL PSS` `2,181,769 KB` (~2.08 GiB) / `TOTAL RSS` `2,293,048 KB` (~2.19 GiB) with `2,966–2,985 MiB` of `7,700 MiB` free and zero memory pressure.
- On Samsung Galaxy A51 (3.5 GiB RAM, draws off), alias mapping reached `1.26 GB` (`+2.51 GB` VA) and `TOTAL PSS` `1,184,646 KB` (~1.13 GiB) / `TOTAL RSS` `1,256,462 KB` (~1.20 GiB).

## Open

- Longer multi-stage / later-biome runs, Extraction / Boss encounters, Adreno 7xx/8xx and Qualcomm Vulkan 1.3 system drivers, `smoke.tsv`, and attaching `vk_pipelines.keys` for prewarm seed generation (`vk_pipelines.keys` and `vk_pipelines.keys.programs2` captured from Turnip T30).
- `[RED] NVN unimplemented function called: nvnTextureViewCompare` occurred 209 times during the 308 s RP5 run (57 times on A51; shared Unity 6 NVN host issue also seen in `0100C9302832C000` and `0100D5B026844000`, did not crash either run).
- `baseline 2` epoch 2 default gates (`DM_VK_IMG_DEAD`, `DM_VK_IMG_DECL_REMAKE`, `DM_VK_TEX_LINGER_FRESH`) ran cleanly on RP5 + Turnip T30 without visual or memory-eviction regressions (`finalized pool ... evicted 2 images` freed `12.0 MiB`, zero texture corruption observed).
- On ARMv8.0-A CPUs (observed on Exynos 9611 / Galaxy A51): `DM_NVN_TSV_CALLS=1` hits `SIGILL` on `stadd` in `nvn_thunks.S` (shared host diagnostic thunk issue).
