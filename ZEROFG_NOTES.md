# ZeroFG integration notes

Working log for adding ZeroFG as a second frame generation backend next to LSFG. Newest entries go at the bottom.
Everything about ZeroFG is from its own README and docs (tag `v1.3.0`) unless marked "checked here".
Nothing is built or run on a device yet.

Source: https://github.com/hy300leosquizz-ctrl/ZeroFG (cloned to `<scratch dir>/zerofg-src`, outside the repo).

## 1. What it is

- Vulkan frame **interpolation** engine for mobile, x2/x3/x4. Pipeline per its README: image pyramid, HUD shield,
  whole-frame camera-shift search, coarse-to-fine motion estimation, scene-cut detection, phase-weighted blend, cleanup.
- The shipped engine runs no neural network. GLSL shaders, shipped as prebuilt SPIR-V in `shaders/prebuilt`.
- Build: CMake, static lib `zerofg::zerofg`. API is C++ (`include/zerofg/zerofg.h`).
- Small project (about 27 stars, one author). Pin the tag, not `main`.

## 2. Licence

- `Apache-2.0 OR GPL-2.0-or-later`. Peanuts is already GPL-3.0-or-later (LSFG), and Apache-2.0 is compatible with GPL-3.
- Three Xenia/XenDroid-derived files are BSD-3-Clause. `legacy/rc4` and `legacy/bacteria` are MIT.
  Any of these that get vendored need an entry in `android/NOTICE.md`.
- The LICENSE-GPL-2.0 text and `ATTRIBUTION.md` have not been read.

## 3. Difference from the current LSFG

- LSFG reads its shaders at run time from the user's own `Lossless.dll` (Lossless Scaling, purchased), never bundled
  (`dm/gfx/vk_android/lsfg/lsfg_dll.c`). ZeroFG ships its own shaders, so nothing needs to be bought. This is the main reason to add it.
- Both interpolate 2x to 4x. ZeroFG lists extras LSFG here lacks: HUD protection (optional, needs the host to draw the HUD twice,
  probably not possible in a Switch replay), camera-shift search, scene-cut detection.
- Quality and cost against LSFG on the target device: not measured.

## 4. Target device

- Retroid Pocket 6 (Snapdragon 8 Gen 2, Adreno 740). Single screen, so the dual-screen companion can't run on it.
  Frame generation is host-side, so it can still be developed and tested there.
- ZeroFG's published numbers are from an Adreno 840 (faster). Expect less headroom on the 740.
- Checked here, system driver, via `adb shell cmd gpu vkjson`: Vulkan 1.3 (apiVersion decodes to 1.3.0 and 1.3.128),
  `synchronization2` = 1, `VK_KHR_synchronization2` listed, `shaderStorageImageExtendedFormats` = 1.
  These are hardware flags. ZeroFG needs them **enabled on Peanuts' logical device**, which is not checked yet (`vka_dev.c`).
- The test runs below used a custom Turnip driver, not this system driver: the system driver was only checked with `vkjson`, no ZeroFG run on it.

## 5. API contract (`INTEGRATION.md`)

- The host owns device, queue, images, command buffers, sync and presenting. ZeroFG only records into the command buffer it is given.
  It never submits, waits or presents. This matches how LSFG sits in `vka_framegen.c`.
- Per frame: `Interpolate(cmd, frame_context_index, previous, current, phase, output)`.
  Phases: 0.5 for x2, 1/3 and 2/3 for x3, 0.25/0.5/0.75 for x4.
- Frame contexts: at least N+1 for xN, at most 8. Never reuse an index before its submission completes.
- One queue, in order. `Image::sequence` must be strictly increasing, or 0 for unknown.
- Output is written directly only as `A2B10G10R10_UNORM_PACK32` with `STORAGE` usage. Anything else goes through an internal image and a blit.
- `Resize` allocates and builds pipelines: call it outside the hot path.
- Docs are stale in one place: the CMake snippet says `GIT_TAG v1.2.0`, the tag is `v1.3.0`.

## 6. Pacing (`host/inline/README.md`)

- Peanuts generates inside the game's present, which ZeroFG calls the "inline" scheme and the lesser option.
  Their measurement (ARMSX2, Adreno 840, 30 fps game, x2, 120 Hz): real age p50 about 64 ms inline, 55-60 ms with their
  Independent Presenter, about 31 ms with no frame generation.
- Inline cannot keep up when the GPU is the limit. Generated frames run on the game's queue behind the game's work, so under load
  the pacer skips them or latency climbs to a 60 ms cap. A game that already saturates the Adreno 740 is that case.
- Their fix for that (own queue or device at higher GPU priority) needs a KGSL priority patch on Turnip: `host/xendroid/adrenotools`.
- Other lessons that apply: present from a thread (see section 7), one queue and one lock, hold repeated frames back,
  treat a gap over 100 ms as a break (`Reset()`), plan on the refresh the panel really runs (`RefreshMeter`),
  count presents by `actualPresentTime`.
- `tools/inline_pacer_check.cc` builds with plain `clang++ -std=c++17 -I include` and prints "inline pacer: all checks passed".
  Ran it here. It tests planning logic only, with no GPU, so it says nothing about shader cost or smoothness.

## 7. What Peanuts already has (checked here, grep only)

- Present thread: `dm/gfx/vk_android/vka_present.c` has a `"vk-present"` thread (line 1157) fed by a ticket queue, and the queue lock
  `V.qmu` is taken around submit and `vkQueuePresentKHR` (lines 1075-1142). Frame generation runs in `present_one`.
  So the Turnip/KGSL present stall that ZeroFG's README describes should not apply.
- C++ is already built into the host: `dm/peanuts/rt/` is C++ and linked into every host (CMake line 99), `LINKER_LANGUAGE CXX`
  at lines 167 and 200, `.cpp` files under `dm/third_party/`. `project(nxhost C ASM)` (line 10) does not list CXX, so a new `.cc`
  may need `enable_language(CXX)` earlier. A `.cc` plus a small `extern "C"` wrapper is the likely shape.
- `vka_framegen.c` and the call site in `vka_present.c` are read, see section 8. Not read: `lsfg_chain.c` internals, the body of
  `present_one`, `vka_fg_pace.h` beyond its call, `vka_dev.c`.

## 8. How LSFG is wired in today, and the ZeroFG mapping (checked here, from `vka_framegen.c` and `vka_present.c`)

How it works now:
- The present thread calls `vka_fg_frame(...)` once per game frame, before presenting it (`vka_present.c:1169`). It returns `ng` generated
  images (`gen[]`), a `hold` per image, and an `out_period`. The present then calls `present_one` for each generated image, then for the game frame
  (`vka_present.c:1180`). Generated frames are plain `vka_img`s shown the way the window texture is (blit or rotated copy).
- Per game frame, one command buffer on the replay's queue: `vka_barrier`, copy or blit the window texture's crop into the chain's input, shared passes
  (only when `warm`), one `lsfg_chain_generate` per generated frame, `vka_barrier`. The submit waits on the game frame's timeline value (`V.tl`)
  and takes `V.qmu`. `NFG = 3` command buffer/fence slots rotate, and a slot's fence is waited before reuse.
- The generated frames do **not** acquire swapchain images or get their own present semaphores here. That is a difference from the scheme
  ZeroFG's inline kit assumes (section 6).
- Outputs: `F.out[0..2]`, RGBA8 images (STORAGE | SAMPLED | TRANSFER_SRC | TRANSFER_DST), created once per size by `out_new`.
- `device_ok()` checks the **physical** device's features: `shaderFloat16`, `shaderStorageImageExtendedFormats`, `shaderStorageImageWriteWithoutFormat`,
  null descriptors, and R8/RGBA8/RGBA16F storage formats.

| LSFG today (`vka_framegen.c`) | ZeroFG equivalent |
| --- | --- |
| `lsfg_dll_load` in `load()`, `DM_LSFG_DLL`, "no Lossless.dll" state | Gone. No DLL, no launcher lookup. `Interpolator::Create(info)` with `Capabilities` instead |
| `device_ok()` | Replace with ZeroFG's needs (Vulkan 1.3, `synchronization2`, extended formats, optional `shaderFloat16`), as **enabled** on the logical device |
| `lsfg_chain_new(mods, extent, flow, outs, views)` in `rebuild_now` | `Interpolator::Create` once, `Resize(w, h, input_format, output_format)` on size or format change, outside a frame. `rebuild` already wraps this in `vka_gate_host_stall` |
| `DM_LSFG_FLOW` / `flow_pct` | No ZeroFG equivalent found. Drop or ignore for this backend |
| `lsfg_chain_input(count)` plus the copy/blit of the crop | ZeroFG needs two real frames (`previous`, `current`) that stay alive until the last phase completes. Peanuts must keep its own two-image ring and copy the crop into the slot for `count`. The existing copy/blit code and the `own_fmt` bit-copy path can be reused |
| `lsfg_chain_shared(cb, count)` when `warm` | No separate call. The first `Interpolate` of a pair does the shared work. Set `Image::sequence = count` so history is reused only for consecutive pairs |
| `lsfg_chain_generate(cb, count, ng, g)` | `Interpolate(cb, ctx, previous, current, phase, out[g])` with `phase = (g + 1) / (ng + 1)`: 0.5 at x2, 1/3 and 2/3 at x3, 0.25/0.5/0.75 at x4 |
| `lsfg_pacer` + `vka_fg_pace_step` (ng, warm, hold, interval) | Keep. ZeroFG does not need its own pacer here, see below |
| `teardown()` (`vka_queue_idle`, free chain, drop outputs) | Same order: idle the queue, then destroy the `Interpolator` (its docs require no submission still running) |
| `DM_LSFG_DUMP` / `lsfg_chain_debug_images` | No equivalent. ZeroFG's intermediates are internal |
| Final `vka_barrier` before the presents read the outputs | Keep. It covers ZeroFG's "inputs visible, output not in use, wait before sampling" rules because everything is one queue in order |

Consequences:
- **Only the engine maps over.** ZeroFG's `InlinePacer`, `InlineReadiness` and present thread (`host/inline/`) assume generated frames are
  acquired and presented as swapchain images with per-pair fences. Peanuts presents generated frames through `present_one` on its existing
  present thread instead. So keep `lsfg_pacer` / `vka_fg_pace_step` and take only `Interpolator`. The `RefreshMeter` idea may still be worth a look,
  since `vka_refresh_ns()` is the existing equivalent.
- **Same GPU-bound weakness as ZeroFG's inline scheme.** The generation is recorded on the replay's queue behind the game's own work, so ZeroFG's
  warning about GPU-limited games applies here too, and the existing display-backpressure handling stays relevant.
- **Frame context limit.** ZeroFG needs one context per phase of a pair (at least N+1 for xN) and allows at most 8. Peanuts rotates `NFG = 3`
  slots, each up to 3 generated frames, which is 9 indices if all three slots are in flight at x4. Either use 2 slots for this backend or index
  contexts so that a slot's fence is waited before its contexts are reused (it already is, at `vka_framegen.c:313`). Needs a decision.
- **Output format.** Today's outputs are RGBA8, which takes ZeroFG's "internal image plus blit" path (it needs `TRANSFER_DST`, which these have).
  Direct write needs `A2B10G10R10_UNORM_PACK32` with STORAGE, which `present_one`/`vka_fmt` would have to show. Start with RGBA8.
- **Where to switch.** The front half of `vka_fg_frame` (settings, window texture acquire, crop, format checks, pacing) is backend-independent.
  The backend differs in three places: load/device check, rebuild, and the record step. Choose between a branch at those points
  inside this file and a second file with the same `vka_fg_frame` signature behind its own CMake option (licence reasons, see open question 5).

## Open questions

1. Answered (checked here, `vka_dev.c`): the device is created with the whole feature set the GPU reports. It queries
   `vkGetPhysicalDeviceFeatures2` with the 1.1/1.2/1.3 structs and passes that same chain to `vkCreateDevice` (lines 319-347), clearing only a few
   robustness, fault and mesh-query bits. So `synchronization2`, `shaderFloat16` and `shaderStorageImageExtendedFormats` are enabled whenever the
   hardware has them, which the RP6's system driver does (section 4). The replay already refuses to start below Vulkan 1.3 (instance line 176,
   device line 202). The `Capabilities` struct can be filled from the same queried values. Still unknown: the subgroup properties and
   `VK_EXT_filter_cubic` (both optional for ZeroFG).
   One constraint: the device has exactly one queue (`queueCount = 1`, line 346), so ZeroFG's recommended own-queue-with-priority setup is not available.
2. Which format is the Peanuts output image? Direct write needs `A2B10G10R10_UNORM_PACK32` with `STORAGE`.
3. Mostly answered by section 8: keep `lsfg_pacer.c` / `vka_fg_pace_step` (decoupled mode, `DM_LSFG_MIN_FPS`) and take only the engine,
   since generated frames go through `present_one`, not swapchain acquires. Still open: whether ZeroFG's readiness model adds anything.
4. Does the engine fit the Adreno 740's budget at x2 on a GPU-bound game? Needs an on-device measurement.
5. Own build switch for ZeroFG next to `NX_LSFG`, so its licence does not change the licence of `libnxhost.so`.
6. Frame context count versus the 3 command-buffer slots (section 8): 2 slots for this backend, or per-slot indexing?
   How to decide: `zerofg.h` (lines 173-176) says each phase of a pair needs its own `frame_context_index`, with `frame_context_count`
   at least N + 1 for xN (x2: 3, x3: 4, x4: 5), maximum 8 (`src/zerofg.cc:25`). A context may be reused only after the submission that used
   it has completed. So the slot count that matters is how many game frames' generation is actually in flight at once. That is measurable with
   today's LSFG code: at the top of `vka_fg_frame`, count slots whose fence is unsignaled (`vkGetFenceStatus`) and log the maximum, and how often the
   fence wait at `vka_framegen.c:313` actually blocks, over a gameplay run on the RP6. Not measured yet.
   The counter is in `vka_framegen.c` as an uncommitted block marked `TEMP(zerofg-notes, open question 6)`, just before that wait. Every 600
   generating frames it logs `frame generation slots (xN, ...): busy on arrival 0:.. 1:.. 2:.. 3:.., wait blocked ..`. Delete the block after the run.
   Not compiled yet: this Mac has no Vulkan headers, so it needs an Android build.
   Built and installed 2026-12-13 as `dev.nxnative.android.personal` ("Mani Native", `-PnxAppId=personal -PnxLabel="Mani Native"`, Breath of the
   Wild and SnowRunner hosts, `-PnxPackEngine=fake`, 16.6 MB, old 112 MB APK backed up in the scratch folder). The counter string is in `libnxhost.so`.
   **First run, no data:** Breath of the Wild at x2, x3 and x4 on the RP6 (custom Turnip driver (Turnip Adreno Driver T30, 26.3.0-T30-1.4.359; the host reports PurpleVK public driver, Vulkan 1.4.359)) logged `frame generation unavailable: no Lossless.dll`, so
   LSFG never generated and the counter never fired. The slot count cannot be measured on this phone without the user's own `Lossless.dll`.
   Side observation from the same log: with frame generation unavailable, the game ran 60 fps at first and then 37-43 fps for the rest of the
   run. That is a GPU-loaded game on the Adreno 740, the case ZeroFG's inline-scheme warning is about.
   **Second run (log 20:17-20:18):** `Lossless.dll` found this time (25 shaders loaded in 3.8 ms, chain 1920x1080, flow 960x540). Frame generation
   still almost never generated: `not generating, the display runs at 60 Hz: no refresh left for a generated frame`, and one
   `first 1 generated frame(s), game frame interval 32.7 ms`. 7 fps lines say "not generating", none say "generating". Counter lines: 0, because it
   logs only after 600 generating frames. At x3 and x4 the same. The game itself ran 63 fps, then 40-44 fps. Cause: the panel is on 60 Hz and
   LSFG needs output rate above it, so x2 needs a game at 30 fps or less, x3 and x4 need a faster panel mode. Not yet checked: the panel's refresh
   modes on the RP6 and whether Android holds it at 60 Hz; `DM_VK_FG_REFRESH_CAP=0` turns the cap off (for a driver whose timing misreports the refresh).
   **Third run (log 20:19, game capped at 30 fps, x2, custom Turnip driver (Turnip Adreno Driver T30, 26.3.0-T30-1.4.359; the host reports PurpleVK public driver, Vulkan 1.4.359), Breath of the Wild, Mani Native build):** generating works, 29.6-33 game fps and
   59-63 presented. Slot counter, three windows of 600 frames each (1800 frames): `busy on arrival 0:600 1:0 2:0 3:0, wait blocked 0` every time.
   So at x2 the previous frame's generation was always finished before the next game frame arrived, and the fence wait never blocked: one slot
   was enough here. Limits of this result: x2 only, a 30 fps game, the GPU not saturated by generation. x3 and x4 are not measured (they need a
   faster panel mode), and the 3 slots x 3 generated frames = 9 question at x4 stays open.
   **Same session, later:** x2 reached 5 windows (3000 frames), all `busy 0:600 ... blocked 0`. Then the cap went to 20 fps and x3 (2 generated,
   19.8 game fps, 59-60 presented): one window of 600 frames, `busy on arrival 0:600 1:0 2:0 3:0, wait blocked 0`. Still one slot in use at
   x3 on a 60 Hz panel. x4 (needs 15 fps) not measured. At 20 fps x3 and 30 fps x2 the output is 60 Hz either way, so the GPU time between
   game frames is long; these numbers say nothing about a game that is GPU-bound with generation running.
   **120 Hz panel, same log:** x4 at a 20 fps cap (3 generated, 80 presented): one window, `busy 0:600 1:0 2:0 3:0, wait blocked 0`. The cap was
   then raised to 30 fps at x4, which presents 120.0 fps (log line `30.0 game frames a second, 120.0 presented`). Later read: four x4 windows
   (2400 frames), all `busy 0:600 1:0 2:0 3:0, wait blocked 0`; the fps lines for the last stretch hold 29-30 game fps and 119-120 presented. The
   windows are not labelled by cap, so which of them ran at 30 fps is not separable from the log, only that the later ones did.
   **C wrapper drafted** (untracked, not in CMake): `dm/gfx/vk_android/zerofg/zerofg_c.h` and `zerofg_c.cc`. Four calls: `zfg_create`,
   `zfg_resize`, `zfg_interpolate`, `zfg_destroy`. Create and resize retry once on the portable backend, as `INTEGRATION.md` says. Syntax-checked
   with the NDK's aarch64 clang and clang++ (C11 and C++17, `-Wall -Wextra`, ZeroFG's headers from the scratch clone); never linked against
   the ZeroFG library or run. Not wired in: `vka_framegen.c` does not call it, and no CMake target builds ZeroFG yet.
   **Wired in (uncommitted, built, not run):** `vka_framegen.c` (ZeroFG path under `#ifdef NX_ZEROFG`, chosen by `DM_FG_BACKEND=zerofg`, read once at start),
   `android/host/CMakeLists.txt` (`-DNX_ZEROFG_DIR=<checkout>`, `nxhost_zerofg()` called from both host functions) and `android/app/build.gradle`
   (`-PnxZerofgDir=`). Default off and nothing vendored. Build with `-PnxZerofgDir=<scratch>/zerofg-src` succeeded (36 s, 16.8 MB, strings in
   `libnxhost.so`); the build without it still succeeds. Design points: LSFG's pacer, hold and present path unchanged; ring of two RGBA8 images
   for the last two game frames (sequence = frame + 1); outputs are the existing RGBA8 `F.out[]`; 2 command-buffer slots (`ZFG_SLOTS`), context
   index `slot * 3 + g`, 6 contexts; economy engine (`ReallyZero`); no `Lossless.dll` needed. Limits: needs `NX_LSFG` too, no switching while the
   game runs, `DM_LSFG_DUMP` does nothing with ZeroFG, `DM_LSFG_FLOW` is ignored.
   **First ZeroFG run (log 20:34, RP6, custom Turnip driver (Turnip Adreno Driver T30, 26.3.0-T30-1.4.359; the host reports PurpleVK public driver, Vulkan 1.4.359), Breath of the Wild, 120 Hz panel, `env-01007EF00011E000.txt` = `DM_FG_BACKEND=zerofg`):**
   ZeroFG made at 1920x1080 in 178.2 ms, no `Lossless.dll` used, and it generated. The user only chose x2; the first seconds ran at x4 because
   the app still held x4 from the earlier LSFG runs (121.5 presented at 33 game fps, then `frame generation: on, x2`). So x4 is seen only at
   the start of the run, not tested on purpose. At x2 and 30 fps: 59.9 presented, steady for the rest of the run, no crash and no `ZeroFG failed to record`. Four `display backpressure detected` lines at the
   start, the pacer's existing handling. Not checked: how the frames look (artifacts, HUD), GPU cost against LSFG, latency, an uncapped game,
   other games. The launcher printed `[RED] DM_FG_BACKEND ... is not a switch of this build` because the switch was not in
   `peanuts-docs/reference/env_switches.tsv`; a row is added there now. `dm/tools/tests/test_env_switches.py` fails for other reasons
   (a long list of switches quoted in docs but read nowhere, and `DM_VK_ZERO_WHITE` without a meaning); `DM_FG_BACKEND` is not among them.
   **ZeroFG x4 at a 30 fps cap (same log):** `on, x3` then `on, x4`; one fps line `30.0 game fps, 120.0 presented`, then 105.4 and 114.7 (the game
   dipped to 26-28 fps), then 59-60 presented at 30 game fps. The log's `panel` lines say the panel measured 60.36 Hz from frame 6900 on, so
   the pacer fitted one generated frame, not three: the panel left 120 Hz (cause not found; Android's refresh policy is the likely one). No ZeroFG failure.
   So x4 with ZeroFG held for a short time at 120 Hz and its sustained behaviour at x4 is still unmeasured.
   **ZeroFG x4 retry, panel on 120 Hz (same log, frames 10200-11700):** `panel` lines hold 120.88-120.91 Hz at frames 10500, 10800, 11100, 11400, 11700.
   fps lines: 121.9, 112.9, 119.7 presented at 31, 28, 29.9 game fps (the 112.9 line is a game dip to 28 fps, 4 x 28 = 112). `ZeroFG failed to record`: 0.
   So x4 holds on ZeroFG at 120 Hz over about 700 frames and 3 fps lines. Short run; no visual check, no GPU-cost or latency comparison with LSFG.
   **Picture checked by the user (x2 and x4): looks fine.** Selector added (uncommitted): `Lsfg.zerofg(c)` (pref `fg_backend`, only when
   `BuildConfig.NX_ZEROFG`, set by `-PnxZerofgDir`), `DM_FG_BACKEND=zerofg` in `Lsfg.env`, a "Frame generator" radio row in `Lsfg.rows` (Settings dialog and the
   in-game panel, shown with frame generation on, restart-only), and `peanuts/tests/test_frame_generation_backend.py` (3 tests, pass). Builds with and without
   `-PnxZerofgDir` succeed (17.6 MB with). Caveat: `env-<title ID>.txt` lines win over the launcher's, so the `env-01007EF00011E000.txt` made for testing
   has to be removed on the phone or it overrides the selector.
   **Per-game page row (user could not find the selector before starting a game):** `GameSettings.java` now has a "Frame generator" row under Speed, next to
   Frame generation, with a Sheet chooser (`generator()`); the choice is still one value for every game (`Lsfg.zerofg(c, v)`), applied at the next start.
   Test extended (4 tests, pass); builds with and without ZeroFG succeed (17.6 MB with). Not yet installed or seen on the phone.
   **Closed 2026-12-13.** Measurement stopped after x2 and x3. The TEMP counter is removed from `vka_framegen.c` (`git diff` on it is empty).
   Mani Native on the RP6 still runs the counter build until it is reinstalled. Decision for the design: 2 slots for ZeroFG (2 x 3 = 6 contexts at x4, limit 8).
7. What replaces `DM_LSFG_FLOW` in the launcher's in-game settings for ZeroFG, if anything? `nxhost_framegen_set` takes `flow_pct`.

## Verification still owed (per `CLAUDE.md`)

Device, GPU driver (system or Turnip + version), title and build ID, measured frame rate or crash-free window,
and which drivers were and were not tried. None of it exists yet.
