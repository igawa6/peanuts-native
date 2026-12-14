# MARVEL ULTIMATE ALLIANCE 3: The Black Order (`010060700AC50000`)

Update 4.0.1 (`v524288`) over the base game, SDK 6.5.0. Koei Tecmo (Team Ninja) on the older KTGL engine on NVN, as Fire Emblem: Three Houses (`010055D009F78000`): the `sdk`, GLSLC and NintendoSDK_movie modules have the same build IDs. Modules `main`, `subsdk0` (NintendoSDK_movie), `subsdk1` (GLSLC, NVN's runtime shader compiler) and `sdk`.

## Status

Playable on Android with Turnip and the Level lighting fix on (recommended there): the levels, the heroes and the effects draw lit, at the game's own 30 fps. A 30-minute run on the AYN Thor went from the Kree ship through the first boss fight and the Sandman fight to the Avengers base, with no crash. Without the option the levels are dark ([Rendering](#rendering)). Qualcomm's system driver was not run.

## Tested on

- **AYN Thor** (Qualcomm QCS8550, Adreno 740, Android 13), Peanuts test build `peanuts-native-0.2.0-dev`, Turnip T30 (PurpleVK 26.3.0-devel `git-62ac221a33`, driver version `0x6802063`), 2026-12-12, update 4.0.1 (`main` build `e853c44fdf18b88f435925ba22ead115` in the log), an existing save:
  - With `DM_VK_RC_GPU=1`: 1,823 s of play (frame 53,943), the 5 s pace lines at 28.4–29.6 fps (median 29.6, 120 lines; the game presents at interval 2), GPU busy p50 / p90 13.5 / 27.1 ms in the Kree ship. No crash. Red lines: 8 shaders not in the shader library (stage 0), one "indirect draws of quads … read their record on the CPU", one "more than 256 raw global memory write logs in flight".
  - A second run with only `DM_VK_RC_GPU=1` and GLSLC capture set (no other switch): the Avengers base with the full team on screen drew as in the first run, 29.4–29.7 fps, one red line (the indirect quads line).
- Not run: Qualcomm's system driver, another phone, a fresh save.

## Builds

| Version | Package | Main build | Evidence |
|---|---|---|---|
| 4.0.1 | `v524288` | `e853c44fdf18b88f435925ba22ead115` | The runs above (AYN Thor, Turnip T30). |
| 1.0.0 | `v0` | `f6a5b20e04316d196dc07c9fbf44cdf5` | Listed for the shader split (`shader_versions v0`); not played. |

## What it needs

No rewriter cuts of its own and no `patches.py`.

| Setting | Where | Why |
|---|---|---|
| Option **Level lighting fix** (`DM_VK_RC_GPU`), recommended on Turnip | [`game.tsv`](game.tsv) `option` / `recommend` rows | the GPU decides the game's render conditions; see [Rendering](#rendering) |
| GLSLC capture (`/glslc_capture/=runtime` in `shader_groups`) | `game.tsv` | the game compiles some shaders with its own GLSLC at run time, as Three Houses |
| 4 GB layout: `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | `game.tsv` | measured on the Thor (two runs, 30 min and ~2.8 h): one 3.10 GB heap in a 3.25 GB heap region, no alias-region maps reaching 0.25 GB, nothing mapped past the pool; footprint at the peak PSS 3,971 MiB (2,662 MiB graphics), VmHWM 2,763 MiB. `mem_stack` and `app_pool` are the defaults |

## Rendering

- **Resolved with the option: dark levels.** The rooms drew almost black: the lights had no surfaces to light, and the heroes showed their far faces. The rt log (`DM_VK_RT_LOG`) of a frame in the Kree ship showed about 335 draws of the G-buffer pass (colour targets serials 22–26) "skipped by a render condition" a frame. The game wraps its level geometry in `SetRenderEnableConditional` on counters that its own GPU work writes, which the replay decided at record time before that work had run. With `DM_VK_RC_GPU=1` ([rendering.md, Render conditions on counters GPU work writes](../../../peanuts-docs/reference/rendering.md)) the GPU decides them in queue order: 0 draws skipped, the level and the heroes lit, the frame rate unchanged (29.6 fps before and after). The hero faces came right with it; no change of cull mode or winding was needed.
- This is also the phone check that rendering.md lists as pending for `DM_VK_RC_GPU` (found on Portal 2 on the Mac).

## Frame rate

The game presents at interval 2: 30 fps, as on the Switch. A 60 fps mode is not made yet; Three Houses (same engine) has one through rewriter cuts.

## Open

- Qualcomm's system driver: not run, with or without the option.
- The smoke route ([`smoke.tsv`](smoke.tsv)) was recorded on a phone and replayed there once; not run on the Mac host.
- 8 shaders reported as not in the shader library in a 30-minute run (stage 0).
- The option is a repair: it goes once `DM_VK_RC_GPU` is the default for every game.
