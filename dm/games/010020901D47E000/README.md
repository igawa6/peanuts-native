# LUNARiA -Virtualized Moonchild- (`010020901D47E000`)

Visual novel by Key / Prototype. Base game 1.0.0 (`v0`), Nintendo SDK 16.2.4, NVN. 64-bit; modules `main`, `subsdk0`, and `sdk`.

## Status

**Plays on Android.** Tested on an AYN Odin2 Portal (QCS8550 / Adreno 740, 12 GB RAM, Android 13 SDK 33) with Turnip 27.0.0-R2 using the recommended **Start the SDK first** (`DM_INIT_ORDER_REVERSE=1`) option, the `patches.tsv` timed-wait cut at `main+0x203f18`, and `baseline 2` defaults (`DM_VK_IMG_DECL_REMAKE=1`, `DM_VK_IMG_DEAD=1`, `DM_VK_TEX_LINGER_FRESH=1`). Reaches menus, dialogue, and VP9 video playback at a median 59.3 fps (p50 16.86 ms, p95 17.90 ms, 39,585 on-screen frames over 11.1 min, 35 dropped, peak footprint 2,228 MiB, 0 crashes) on commit `bfc25de7e560`. With the `patches.tsv` cut, steady-state SoC temperature during 75 s A/B dialogue runs dropped from 65-78 C (build A, zero timeout) to 51-53 C (build B, 1.05 ms timeout) at ~2.12 GiB RSS.

## Tested on

AYN Odin2 Portal (Snapdragon QCS8550 / Adreno 740, 12 GB RAM / `MemTotal 11265 MiB`, Android 13 SDK 33, 60.00 Hz panel), build 1.0.0 (`v0`, `EB351BC21D51D107`).

| Driver | What was played | Frame time / FPS (300-frame windows) | Memory / thermal |
|---|---|---|---|
| Turnip 27.0.0-R2 (`Mesa 27.0.0-devel git-2648b2059f`, ID 18, `0x6863063`), commit `bfc25de7e560`, `DM_INIT_ORDER_REVERSE=1`, `patches.tsv` cut, `baseline 2` switches | menus, opening, dialogue (11.1 min, 132 windows, 39,585 on-screen frames, 35 dropped) | median 59.3 fps, p50 16.86 ms (16.80-16.91), p95 17.90 ms (17.07-20.35), worst 312.59 ms (frame 732 at 14.59 s) | footprint 1,500 / 2,108 / 2,228 MiB, GPU memory peak 2,139 MiB, thermal status 0; 16 prewarm keys (fresh cache) |
| Turnip 27.0.0-R2 (`Mesa 27.0.0-devel git-2648b2059f`, ID 18, `0x6863063`), commit `bfc25de7e560`, `DM_INIT_ORDER_REVERSE=1`, with `patches.tsv` cut | menus, opening, dialogue (3.5 min, 42 windows, 12,587 on-screen frames, 3 dropped) | median 59.3 fps, p50 16.84 ms (16.80-16.89), p95 18.19 ms (17.54-20.20), worst 283.85 ms (frame 1700 at 31.07 s) | footprint 1,499 / 2,074 / 2,211 MiB, GPU memory peak 1,677 MiB, thermal status 0; 9 prewarm keys |
| Turnip 27.0.0-R2 (A/B, build A without `patches.tsv` cut, `DM_INIT_ORDER_REVERSE=1`) | 75 s dialogue sample (51 windows, 15,287 on-screen frames, 6 dropped) | median 59.3 fps, p50 16.86 ms, p95 17.65 ms, worst 308.5 ms | SoC 65-78 C, RSS 2,113-2,137 MiB (HWM 2,273 MiB), footprint peak 2,212 MiB, thermal status 0 |
| Turnip 27.0.0-R2 (A/B, build B with `patches.tsv` cut, `DM_INIT_ORDER_REVERSE=1`) | 75 s dialogue sample (same session as row 1) | median 59.3 fps | SoC 51-53 C, RSS 2,113-2,136 MiB (HWM 2,264 MiB), thermal status 0 |
| Turnip 27.0.0-R2 (earlier long run, pre-cut) | menus, dialogue, VP9 clips (10 min 35 s, 37,500 frames) | median 59.3 fps, 0.9 ms GPU busy, 0.6 ms replay CPU | pre-patch SoC >70 C (prime core 3.187 GHz in 110/126 samples) |

Before `DM_INIT_ORDER_REVERSE=1`, both the stock Qualcomm driver and PurpleVK T30 reproduced the same startup crash at `sdk+0x50e504`. Post-fix gameplay runs above were on Turnip 27.0.0-R2 only. One non-fatal `[RED]` line was logged once per run: `WriteTexels deswizzle failed (format 0x25 target 1)`.

## Builds

| Version | Module | Build ID |
|---|---|---|
| 1.0.0 (v0) | `main` | `eb351bc21d51d1079d59564f4293a60f` |
| 1.0.0 (v0) | `subsdk0` | `091bc184412bfb0ec5e395eafa4f7dd1` |
| 1.0.0 (v0) | `sdk` | `12f161039300861f1054371f0e36b8c9` |

## What it needs

| Setting | Where | Why |
|---|---|---|
| `option DM_INIT_ORDER_REVERSE` + `recommend any option.DM_INIT_ORDER_REVERSE=on` | `game.tsv` | `main`'s static constructor writes to `std::cout` before `sdk`'s `DT_INIT` initializes its streams |
| `cut` at `main+0x203f18` (`e1031faa` -> `0102a0d2`) | `patches.tsv` | lets worker thread `0x1002` sleep up to 1,048,576 ns on timed LightEvent waits instead of polling with timeout 0 |
| `mem_reserve 0xe0000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`, `sys_resource 0x0` | `game.tsv` | verified on Odin2 Portal (`[mem] heap 2.53 GB`, `[game] Heap 55MB/160MB`, peak footprint 2,211 MiB) |
| `shader_groups /SHADER.PAK=shader` | `game.tsv` | all 52 shaders live in `SHADER.PAK` |

No frame rate rows: the game runs at its own 60 fps (59.3 fps on the Odin2 Portal panel).

## Files and shaders

- RomFS: 31 files; marker `SHADER.PAK`.
- `shader_split.py` finds 52 shaders (41 pixel, 11 vertex), all in `SHADER.PAK`.
- `shader_files.tsv` lists `SHADER.PAK` (1 of 31 files). The targeted split (`DM_SPLIT_TARGETED=1`) reproduces the full split's tables byte for byte.
- Android Vulkan library (`chain 077302b21a05`, `Vulkan chain cbe3ef255d8a`, `inputs 0738f936ba9c`): 52 shaders, 54 modules (52 base, 2 uint), 0.1 MB, every module valid under `spirv-val --target-env vulkan1.3`. Prewarm list: 16 keys (`vk_pipelines.keys` captured from a fresh cache on Turnip 27.0.0-R2 over 11.1 min).

## Found on this game

- **Guest constructors run before the SDK initializes its streams** ([peanuts-docs/reference/rewriter.md](../../../peanuts-docs/reference/rewriter.md#guest-constructors-run-before-the-sdk-initializes-its-streams)): `main`'s static constructor passes `std::cout` to `basic_ostream::write` at `main+0x1957b8` before `sdk`'s `DT_INIT` has run, faulting at `sdk+0x50e504` on both stock and custom Vulkan drivers. Enabling `DM_INIT_ORDER_REVERSE=1` (**Start the SDK first**) runs `DT_INIT` from `sdk` to `main` and resolves the crash.
- **High SoC temperature from zero-timeout LightEvent poll**: A timed dialogue sample used 59.86 CPU seconds in 43.4 s of play, with guest thread `0x1002` (`Thread_0`) consuming 39.35 CPU seconds (91% of one core). Stack samples placed `0x1002` in address arbitration from `main+0x5ed68`, calling Prototype's LightEvent wrapper at `main+0x203f0c` which discards the timeout argument and passes `0` (`mov x1, xzr` at `main+0x203f18`) to the SDK timed wait. Replacing `main+0x203f18` with `movz x1, #16, lsl #16` (1,048,576 ns) in `patches.tsv` lets the worker sleep between signals while waking immediately when signaled. In 75 s A/B runs on the Odin2 Portal (Turnip 27.0.0-R2, both with `DM_INIT_ORDER_REVERSE=1`), SoC temperature dropped from 65-78 C (build A) to 51-53 C (build B) at 59.3 fps.

## Open

- Stock Qualcomm driver gameplay run after enabling `DM_INIT_ORDER_REVERSE=1` not yet recorded.
- Save/load round-trip and full movie presentation coverage not yet recorded.
