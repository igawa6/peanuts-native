<!-- PEANUTS: Android profile and bring-up note for Persona 5 Tactica. -->
# Persona 5 Tactica

The base title ID is `010087701B092000`. The profile targets update 1.1.0 (`v262144`), using Unity 2021.3.23f1 (`IL2CPP` + Burst), CRIWARE (ADX/USM), FMOD, Nintendo SDK 16.2.0, and NVN. It loads `main`, `subsdk0` (`NintendoSDK_movie`), and `sdk`.

## Status

Playable on an **AYN Thor** (Snapdragon 8 Gen 2 / Adreno 740, 12 GB RAM, Android 13) with **Turnip T30** (`PurpleVK 26.3.0-devel`, `git-62ac221a33`, driver ID 18, Vulkan 1.4.359) at its native **30 fps** cap: `43,783` frames counted across menus, animated cutscenes, tutorials, battles, and post-battle results with flawless `1920x1080` visuals, `1x` speed, zero crashes, zero non-stub `[RED]` lines, and zero audio underruns (`156,000+` callbacks). Re-verified on the rebased `0.2.1-dev` (`5acca05b`, `40c25ee1`, `v-cbe3ef255d8a` shaders, `baseline 2`, `address_space 39`) build under `device_smoke.py` (`smoke.tsv`, `--order AB`) at current defaults (`Turnip T30`, Game owned `30 fps`): **PASS** (`1/1 -> 1/1` reach at frame `2,673` / `2,699`, `29.9 fps`, `0` crashes, `0 [RED]`, `0` missing shaders, `alias region 64.00 GB`). Qualcomm's system driver (`69e13475cb`, driver ID 8, version `0x802a4035`) ran stably at `29.9 fps` over `30,590` frames with zero crashes or `[RED]` lines, but showed considerable graphical glitches on 2D assets, so `game.tsv` recommends Turnip (`driver=18`) on that driver version.

| Driver & Mode | Scope | FPS (median / max) | Frame Time (`p50` / `p95`) | GPU Busy (`p50` / `p90`) | Peak Memory (Process / GPU) | Outcome |
|---|---|---|---|---|---|---|
| Turnip T30, native `30 fps` (263 five-second windows in `43,783`-frame run) | Cold cache -> title -> cutscenes -> tutorials -> battles -> results | `29.9` / `30.1` | `33.48` / `33.59 ms` (`33.48` / `33.57 ms` settled) | `3.7` / `3.7 ms` (max `6.4` / `6.5 ms`) | `3,394` / `1,162 MiB` (`+7.01 GB` alias VA, `1.76 GB` mapped) | Flawless `1920x1080` visuals, `1x` speed, `0` crashes, `0 [RED]`, `474` pipeline keys saved (`442` gfx + `246` compute, `0` failed) |
| Turnip T30 (`0.2.1-dev` defaults, `device_smoke.py` `AB`) | Fresh save -> boot -> opening movie -> title (`2,673` / `2,699` frames in `90 s` x2, `1500@75` reached `1/1 -> 1/1`, 4 DLCs) | `29.9` / `29.9` | `33.47` / `33.84 ms` (`33.49` / `33.78 ms` run 2) | `1.3` / `2.5 ms` | `2,281` / `862 MiB` (`+4.76 GB` / `64.00 GB` alias) | `PASS`, `0` crashes, `0 [RED]`, `0` missing shaders, `Settings changed from defaults: none` |
| Turnip T30, tested `60 fps` override (`14` five-second windows before reverting to `30`) | Same Turnip run with display-paced `60` override enabled temporarily | `59.3` / `59.7` | `16.74` / `16.82 ms` | `4.5` / `4.7 ms` (max `4.8` / `4.9 ms`) | Same run (`3,394` / `1,162 MiB`) | Unintended `2x` gameplay speed + high device temps; reverted profile to native `30 fps` (Game owned) |
| System Qualcomm `0x802a4035`, `30 fps` (203 five-second windows, `30,590` frames) | Cold cache -> title -> cutscenes -> tutorials -> battle | `29.9` / `30.1` | `33.48` / `33.61 ms` | `4.6` / `4.7 ms` (max `23.3` / `23.9 ms`) | `2,675` / `1,112 MiB` (`+6.51 GB` alias VA, `1.77 GB` mapped) | `0` crashes, `0 [RED]`, `0` audio underruns (`116,000+` callbacks), `267` gfx + `216` compute pipelines; considerable glitches on 2D assets |

## Tested on

- AYN Thor: Snapdragon 8 Gen 2 (Adreno 740), 12 GB RAM, Android 13.
- Drivers: Turnip T30 (`PurpleVK 26.3.0-devel`, `git-62ac221a33`, driver ID 18, Vulkan 1.4.359) and Qualcomm system driver (`69e13475cb`, driver ID 8, version `0x802a4035`).
- Peanuts test app (`dev.nxnative.android.peanutstest`), pack built on Windows from `.nup` (`v262144` + 4 DLCs).
- Played: boot, title, animated cutscenes, tutorials, tactical combat, Persona skills, and post-battle results screen (`30 fps` and temporary `60 fps` speed check).

## Builds

| Version | Build | `main` build ID | `subsdk0` build ID | `sdk` build ID |
|---|---|---|---|---|
| 1.1.0 (`v262144`) | update | `b6333790be11542c03ff0ae1d550f34b` | `ff0149d0b5e882b87c2f06a981302b13` | `3053b22935e32ddf15ef81997603e5c2` |

## Code, memory, and settings

- `main` imports `subsdk0` (`NintendoSDK_movie`) and `sdk` (`nnSdk-16_2_0-Release`). Both `subsdk0` and `sdk` match [Sea of Stars](../01008C0016544000/README.md) and [My Time at Sandrock](../0100B63016916000/README.md).
- `dm/tools/sdk_patches.py`'s SDK-wide rules match `sdk` build `3053b22935e32ddf15ef81997603e5c2` (`0x134728`/`0x1347bc` for the 62 MB node area and `0x134914`/`0x13491c`/`0x134920` for 2 MB large-region alignment).
- The NPDM declares 16 MiB of system resource (`sys_resource 0x1000000`, enabling virtual address memory) and 39-bit address space (`address_space 39`, giving Horizon's 64 GiB alias region via `dm/host/guest_layout.h` with zero physical RAM overhead). On Turnip T30, alias virtual address space reached **`+7.01 GB`** (with `1.76 GB` physical mapped), so the profile sets `address_space 39` alongside `mem_reserve 0x1B0000000`, `mem_alias 0x118000000`, the 2 GiB Horizon stack region (`mem_stack 0x80000000`), and `app_pool 0xCD500000` (giving 64 GiB alias + 2 GiB stack without hand-sizing `mem_alias`), and sets `baseline 2`.
- `depth_mode zero` records NVN's `depth mode near=0 (as D3D / Metal)`.
- `recommend driver.id=8,driver.version=0x802a4035 driver=18` prefers Turnip over Qualcomm `69e13475cb` due to the 2D asset glitches on the system driver.

## Shaders and Fast Prepare

- RomFS (`9,451` files, `6.88 GB`) stores Unity's `Shader` and `ComputeShader` objects in `Data/globalgamemanagers.assets`, `Data/resources.assets`, `Data/Resources/unity default resources`, `Data/Resources/unity_builtin_extra`, and `562` `.bundle` containers in `Data/StreamingAssets/aa/Switch/`, plus `11` GLSLC outputs in `main`. `unityfs.py` read every Unity `2021.3.23f1` shader object with zero `NoTree` or omitted-kernel warnings.
- Full `shader_split.py` scan (`9,669` RomFS + DLC files, `124.92 s`) found `44,277` shaders (`5,056` compute, `1` geometry, `19,612` pixel, `19,608` vertex; `44,266` from `data` and `11` from `main`), `5,056` compute shader answers, and `18,987` variation pairs with zero `[RED]` lines. All `51,765` Vulkan 1.3 SPIR-V modules (`281.2 MB` `dmsh_vk.lib`) passed `spirv-val`.
- **Fast Prepare:** `shader_files.tsv` lists `566` RomFS files (`562` `.bundle` files plus the 4 `Data/` asset files). On a PC from the `.nup`, the targeted split (`DM_SPLIT_TARGETED=1`) finished in `21.92 s` vs `124.92 s` for the full scan (`targeted split: its tables are the profile's, byte for byte`).

## Add-on content

- Tested packed in the `.nup` with 4 DLC packages: `010087701B093001` (*Repaint Your Heart* Challenge Pack, `index 1`, `41.5 MiB` holding `214` `.bundle` files and `1` check token), `010087701B093002` (`index 2`), `010087701B093003` (`index 3`), and `010087701B093005` (`index 5`), all requiring game version `0`. Scanning all 4 DLC RomFS roots during `shader_split.py` found `0` additional shaders.
- Both System Qualcomm and Turnip T30 runs linked `1.nup`, `2.nup`, `3.nup`, `5.nup` in `DM_AOC_DIR`, reported `aoc: reporting 4 add-on contents {1,2,3,5}`, and mounted all 4 `fs NUP` add-on containers cleanly.

## Frame rate caps

- Switch release targets `30 fps`. Although [FPSLocker Warehouse (`v4`)](https://github.com/masagrator/FPSLocker-Warehouse/blob/v4/README.md) lists `B6333790BE11542C` (`1.1.0`) as needing no patch (`◯`), overriding presentation to `60 fps` on the AYN Thor ran gameplay at unintended **`2x` speed** (`59.3` median fps) with high device temperatures, meaning the Switch build steps logic per frame rather than purely by elapsed time.
- The profile therefore keeps **Game owned** (Method J: no `present_interval` / `fps_limit*` rows), running locked `29.9 fps` at `1x` speed with `3.7 ms` median GPU busy time.

## Open

- Progression past early battles (later kingdoms/chapters, saves across sessions), in-game access to the *Repaint Your Heart* (`010087701B093001`) DLC campaign/content, newer Qualcomm Adreno system drivers, and any future speed-decoupled 60 fps patch.
