# Divinity: Original Sin 2 - Definitive Edition (`010027400CDC6000`)

Update 1.0.12 (`v786432`), SDK 9.3.0, NVN, Larian's engine and Wwise. Modules `main`, `subsdk0` and `sdk`; the two SDK modules carry the same build ID. Adapted from `seedds/nxnative` (MIT, commit `72047f1a`).

## Status

Plays on a Samsung Galaxy S25 Ultra (Snapdragon 8 Elite, Adreno 830, 12 GB RAM) on Turnip (`Turnip_Adreno_Driver_T31v2_Mr_Purple_666_`, Mesa 27.0.0-devel `4679de8e41`) at both the game's native 30 fps and display-paced 60 fps (`present_interval display`, `fps_limit 60`, `baseline 3`): title screen, New Game, character creation, opening ship gameplay, dialogue, movement and 31 atomic save commits over an 11.4-minute play session, with 0 `[RED]` lines, 0 missing shaders, and 0 pipeline failures ([Tested on](#tested-on)). Requires the Larian LSPK v13 shader reader (`dm/gfx/tools/ssr_lspk.py`) and process-local IPv4 UDP loopback offline (`dm/host/hle_net.c`).

## Tested on

- 2026-12-15, Samsung Galaxy S25 Ultra (`SM-S938B`, Snapdragon 8 Elite, Adreno 830, Android 17 / SDK 37, 12 GB RAM), test app `dev.nxnative.android.peanutstest`, pack prepared on-device (12,329 shaders, 12,403 modules, 45.2 MB, chain `077302b21a05`, Vulkan chain `cbe3ef255d8a`), build ID `4979B200D53BB282` in the log:

  | Driver | Run | Frames / time | Frame time p50 / p95 (median of 300-frame windows) | Memory | Result |
  |---|---|---|---|---|---|
  | Turnip T31v2 Mr. Purple (`4679de8e41`, driver ID 18) | New Game through character creation to opening ship (`0.1-bringup-r2`, `6fe9eee6beca`, native 30 fps) | 5,643 / 3.1 min (30.0 fps median, 29.6 to 30.1) | 33.34 / 35.45 ms (worst 444.17 ms during load) | footprint 1,854 MiB median, 1,875 MiB max; GPU memory 536 to 836 MiB; alias up to +1.02 GB | 0 `[RED]` lines, 0 missing shaders, 170 pipelines (0 failed), thermal status 0, 10 atomic save commits |
  | Turnip T31v2 Mr. Purple (`4679de8e41`, driver ID 18) | Fresh save through character creation and 11.4 min opening ship play (`0.1-bringup-r3`, `d2862ce8f23d`, `present_interval display`, `fps_limit 60`, `baseline 3`, `DM_REC`) | 36,304 / 11.4 min (57.5 fps median, 37.6 to 61.7; 60.0 fps in menus/interiors, 46 to 60 fps in heavy ship scenes with ~2,180 draws) | 16.65 / 19.34 ms (worst 353.2 ms during load) | footprint 1,490 MiB median, 1,803 MiB max; GPU memory 536 to 865 MiB; alias up to +1.02 GB | 0 `[RED]` lines, 0 missing shaders, 209 pipelines (0 failed, 204 prewarm keys), thermal status 0 to 2, 31 atomic save commits |

  The smoke route (`smoke.tsv`) was recorded with `DM_REC` during the 11.4-minute 60 fps run from a fresh save through character creation into player movement on the opening ship.

## Builds

| Version | Display | `main` build ID | `subsdk0` build ID | `sdk` build ID |
|---|---|---|---|---|
| v786432 (update) | 1.0.12 | `4979b200d53bb282e0d11871613286da` | `230994acc1eb0f13878dd155361beff3` | `230994acc1eb0f13878dd155361beff3` |

## Frame rate

- **Display pacing (method A):** `present_interval display`, `fps_limit 60`, `fps_limit_max 120`. The game creates an interval-2 swapchain (30 fps) but steps by elapsed time: measured at 30.0 fps (`p50 33.34 ms` / `p95 35.45 ms`) and 60 fps (`p50 16.65 ms` / `p95 19.34 ms`, median 57.5 fps across heavy ship scenes) with normal movement and animation speed.

## Files and shaders

- The RomFS stores Larian LSPK v13 `.pak` archives under `Data/`.
- Shaders (12,329 total: 6,132 vertex, 6,192 pixel, 5 compute; 6,147 pairs): 73 from `main` and 12,256 from `Data/CommunityMods.pak`, `Data/Engine.pak`, `Data/EngineShaders.pak` and `Data/Materials.pak`. See [Larian LSPK packages and BSHD programs](../../../peanuts-docs/reference/shaders.md#larian-lspk-packages-and-bshd-programs).
- On-device Prepare built all 12,329 shaders into 12,403 modules (45.2 MB); all 6,147 profile shader-part pairs compiled in 14.7 s with 0 failures and 0 missing shaders at runtime.
- `depth_mode zero`: the game sets NVN near = 0 before creating its programs.

## Memory

- The NPDM declares 2 MB of system resource (`sys_resource 0x200000`).
- Measured heap request at boot is 2.96 GB (`0xbd400000`) within the 3.00 GB heap region (`mem_reserve 0x140000000`, `mem_alias 0x60000000`, `mem_stack` and `app_pool` at profile defaults).
- Across the 11.4-minute Galaxy S25 Ultra run (`baseline 3`), the alias region peaked at +1.02 GB (of 1.50 GB) and process footprint stayed between 1,258 and 1,803 MiB (1,490 MiB median).

## Open

- Optional Qualcomm system driver run.
- Longer play past Fort Joy and later acts, combat stress, and 90/120 fps cap measurements.
- Automated `device_smoke.py` replay verification of `smoke.tsv`.
- Desktop full vs targeted `shader_split.py` timing comparison on update 1.0.12.
- Base game (`v0`) without update 1.0.12 is untested.
