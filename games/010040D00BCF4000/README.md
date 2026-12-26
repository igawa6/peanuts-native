# Storm Boy (`010040D00BCF4000`)
<!-- games table row: sdk=5.5.0 | engine=Unity 2018.1.9f1 IL2CPP, FMOD | comment=PEANUTS: Peanuts-only profile -->

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

A narrative adventure (Switch, base v0, SDK 5.5.0). Unity 2018.1.9f1 IL2CPP, rendering with NVN; FMOD for audio;
`subsdk0` is NintendoSDK_movie. The RomFS is 90 files, 0.29 GB: UnityFS bundles, sharedassets and resources under
`Data/`, FMOD banks, and the shaders as Shader objects in the bundles.

## Status

Plays (2026-12-07) at 60 fps on the Lenovo Legion TB321FU (Adreno 750, the system's Vulkan driver): the
title screen, the menu's New Game and the first in-level scene — the boy in the coastal scrub with the caption "Storm
Boy lived with Hide-Away Tom, his father." — render correctly at 59.8–60.3 fps, with no flicker and no crash. The
profile is provisional; 4417 shaders split; pack 89 MB (library 12.3 MB, inputs `8a8bdfb5761b`).
Checked at the newest default-gate epoch (baseline 3, `DM_VK_IMG_GPU_ONCE`) on 2026-12-13: the title, New Game and the
first in-level scene at 59.8–60.1 fps on Turnip, with no `[gate]` fallback line and no crash.

| | |
|---|---|
| Title ID | `010040D00BCF4000` |
| Version | v0 (base dump only) |
| SDK | 5.5.0 (`nnSdk-5_5_0`) |
| Engine | Unity 2018.1.9f1 IL2CPP, NVN; FMOD |
| Modules | `main`, `subsdk0` (NintendoSDK_movie), `sdk` |
| RomFS | 90 files, 0.29 GB |
| Graphics | NVN through the Vulkan layer; shaders split from the UnityFS bundles (`shader_split.py` through `unityfs.py`) |
| Memory | `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`, `mem_used 0x5200000`, `sys_resource 0x0` |
| Frame rate | the game's own loop at 60 fps |

## Tested on

| Device | Chip | RAM | Driver | Date |
|---|---|---|---|---|
| Lenovo Legion TB321FU | Snapdragon 8 Gen 3 (Adreno 750) | 11.0 GiB | Qualcomm system driver (driver ID 8) | 2026-12-07 |
| Lenovo Legion TB321FU | Snapdragon 8 Gen 3 (Adreno 750) | 11.0 GiB | Turnip Gen8 V39 (Mesa 27.0.0-devel, driver ID 18) | 2026-12-10, 2026-12-11 |

## Builds

| Module | Build ID |
|---|---|
| `main` | `62ce8555e1f4ea49a60bc0a7e7d12690` |
| `subsdk0` | `66ce9a2e7c75fc6d0a7fe1b5d6d5baee` |
| `sdk` | `5afd9bdf1a579f10081d2ba1c4f9c7ac` |

## Open

- `Data/Resources/unity default resources` holds ComputeShader objects that no bundle lends a type tree to (class 72); the split leaves their kernels out with one `[RED]` line. Nothing drawn with them was seen to go missing in the runs so far.

## What it needed

- **`mem_used 0x5200000` (resolved).** The rewritten modules are 82 MB, more than the 64 MB of used memory the host
  reports by default. `nninitStartup` asks `SetHeapSize(pool − 64 MB)` = `0xc9400000`; the host checks a heap request
  against the real module size and refuses it (`[mem] SetHeapSize 0xc9400000 + modules 0x4e00000 > app pool 0xcd500000`,
  used memory reported `0x4000000`), and the SDK falls back to a tiny heap (`[mem] heap 0.03 GB`). main's init then
  hits an undefined instruction (`Break#1 reason=0x80000007`, `CRASH sig=4 pc=main+0x143dac4`). The value is
  `games/profile_guess.py`'s `mem_used` for these modules (image + 4 MB); this profile was made by hand and missed
  the step the NSP script does after the rewrite ([Heap sized from the application pool less used
  memory](../../peanuts-docs/reference/memory.md#heap-sized-from-the-application-pool-less-used-memory)). With the key the game
  asks `pool − mem_used` = `0xc8300000`, the host accepts it and the heap is 3.13 GB.
- **The shader split**: 4417 shaders as Shader objects in the UnityFS bundles, read through `unityfs.py`; the pack's
  Android library is 12.3 MB.
- **Nothing else game-specific** in the host.

## Input

On the title screen **A** starts, and on the menu **A** selects New Game (one press each); the game then opens the
first scene with its caption. The check used two A presses and did not need the sticks.

## Logs and runs

- 2026-12-07, Lenovo Legion TB321FU, the system Vulkan driver, test app `dev.nxnative.android.peanutstest`, pack 89 MB,
  library `v-35ab6d63d120` (12.3 MB, inputs `8a8bdfb5761b`): title → New Game → the first scene, about 20 s. 60 fps
  (59.8–60.3, 16.6–16.7 ms). No crash, no `Break#`, no diag abort. Flicker: a 3 s recording, 89 frames, luma
  77.7025–78.3965, largest step 0.0696.
- 2026-12-10, the upstream engine (this pull request's base, `ce817d3f4`), test app `dev.nxnative.android` on the
  Lenovo Legion TB321FU with Turnip Gen8 V39 (Mesa 27.0.0-devel, driver ID 18): title → New Game → the first scene,
  about 20 s. 59.8–60.1 fps. No crash, no `Break#`, no diag abort. Flicker: a 3 s recording, 180 frames, luma
  80.7–81.1, largest step 0.03. The pack built with the upstream tools, library `v-67daf7a35f16`, inputs
  `8a8bdfb5761b`.
- The local run's one `[RED]` line is `vk: ADPF graphics pipeline session of 2 threads not made (16): a plain one` —
  the driver's ADPF session is not created; it does not affect rendering. The upstream run's `[RED]` lines are the
  `mtl_* not yet on Android` notes only.
- Before `mem_used`, the first run crashed at startup with `CRASH sig=4 pc=main+0x143dac4` (above).
- 2026-12-11, `pr/storm-boy` (this pull request, rebased on dev `2c27d56e1`), test app
  `dev.nxnative.android.peanutstest`, Lenovo Legion TB321FU, Turnip Gen8 V39 (Mesa 27.0.0-devel git-2648b2059f,
  driver ID 18), pack rebuilt with the current chain (107.7 MB, library `v-35ab6d63d120`): title ("Press any
  button") → A → menu → Left (New Game) → A → the first in-level scene, about 60 s. 59.9–60.4 fps; no crash, no
  `Break#`. The run's video and full log are attached to the pull request.
- 2026-12-13, `pr/storm-boy` (this pull request, rebased on dev `975bfd72c`, `baseline 3`), test app
  `dev.nxnative.android.peanutstest`, Lenovo Legion TB321FU, Turnip Gen8 V39 (driver ID 18), pack rebuilt from the
  current dev tools (91.0 MiB, 0 `[RED]` lines): title → New Game → the first in-level scene, about 60 s.
  59.8–60.1 fps; no crash, no `Break#`, no `[gate]` line (the profile is at the newest epoch, so every gate keeps its
  new default). One `[RED]` line came from a malformed live-control line of the test script (`DM_KEYS unknown key
  name`), not the game.

## Found on this game

- A hand-made profile without `mem_used` when the modules exceed 64 MB: the startup heap request is refused and main's
  init hits an undefined instruction ([Heap sized from the application pool less used
  memory](../../peanuts-docs/reference/memory.md#heap-sized-from-the-application-pool-less-used-memory)).
