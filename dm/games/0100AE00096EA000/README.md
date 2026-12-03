# Hyrule Warriors: Definitive Edition (`0100AE00096EA000`)

Update 1.0.1 (v65536) over the base game, SDK 3.5.1 (OCTOPATH TRAVELER's `sdk` and movie library builds; NVN API 53). Koei Tecmo's KTGL engine on NVN. Modules `main`, `subsdk0` (GLSLC, NVN's run-time shader compiler), `subsdk1` (the movie library, NintendoSDK_movie 3.5.1) and `sdk`. Started from the NSP script's provisional profile.

Status: plays on the Mac (2026-10-31): the first-run questions, the title over its movie, the mode menu, Legend Mode's opening movie, the loading screen and the first battle, The Armies of Ruin, with its in-engine cutscenes, at 60 fps (the game's own choice, see [Frame rate](#frame-rate)) with no red line; 200 KOs and more fought through. Not yet seen: the sound (runs were headless, `DM_AUDIO` off; the renderer produces non-silent PCM), a whole battle to its end, the other modes, the iPhone.

## What it needs

| Setting | Where | Why |
|---|---|---|
| SDK 3's `movie::Decoder(type, format)` taken over | `dm/host/hle_movie.c` (general) | the title's background and every movie; see [Movies](#movies) |
| Short timed waits as polls | `dm/host/hle_thread.c` (general) | two KTGL loops waited out every frame with waits of 30 and 500 ns; see [Power](#power) |
| 4 GB layout: `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`, `sys_resource 0x0` | [`game.tsv`](game.tsv) | the NPDM declares no system resource (META +0x14 = 0): no virtual address memory; `nninitStartup` sets a heap of the pool − used memory. The provisional profile's guess, not measured further |
| `pad_layout full` | `game.tsv` | the 3D gamepad layout: the camera is on the right stick |
| GLSLC capture | NSP script | 7 built-in shaders exist only as compiles of the game's own GLSLC at boot ([Built-in shaders compiled with the game's own GLSLC](../../../peanuts-docs/reference/shaders.md#built-in-shaders-compiled-with-the-games-own-glslc)); the script captures them in its `GLSLC capture` stage (about 30 s) |

## Frame rate

- The game sets present interval 1 for its menus and battles and 2 for its movies (the log's `the game sets present interval` lines), so with the default pacing its battles run at 60 fps on the Mac. Whether the Switch reaches 60 in battle was not checked; it asks for it.
- **Checked: the battles step by the time that passed.** The pause menu's mission clock went from 0:53 to 1:52 over 60.0 s of real time at 60 fps, and the same 3 s stick hold from the battle's start (the same route at 60 fps and with `DM_PRESENT_HZ=30`) put Link at the same spot of the field. No frame-step cut is needed.
- **Android, update 1.0.1 (`v65536`):** The profile offers **Game owned** and **20, 30, 40, 45, and 60 fps**. The numeric caps use the host limiter and keep the game's present intervals. Use 60 fps by default: it held approximately 60 fps in combat on the tested device and passed the mission-clock check. The system driver has not been tested.
- **Extended Android session, Game owned:** The same Thor and driver ran for 10 min 14 s from launch. The tester played Skyloft, Death Mountain, and Adventure Mode. The median of the 300-frame timing windows' medians was 16.78 ms. The slowest frame was 165.02 ms. The highest sampled memory footprint was 3,117 MiB. No pipelines failed. A transient black artifact on the first use of an attack was consistent with background pipeline compilation skipping draws. This run does not establish 10 minutes of play past the first scene.
- **Before the timing patch:** The transition from the first visible pause menu frame to the first green selection highlight took approximately 0.48 s at 60 fps and 0.97 s at 30 fps. Each result occurred twice in the same recording. The result is consistent with a menu animation that counts frames.
- **Initial `menu30` experiment:** The pause-menu trace found two frame-based delays. The animation group advanced by one animation frame per update. The opening sequence started one menu element every two updates. The prototype variant advanced the animation by two frames and started one element per update at every cap. The live patch below replaced this variant.
- **Measured on the Thor:** From the first visible pause-menu frame to the green selection highlight, the variant took approximately 0.50 s at 30 fps (one complete opening). It took approximately 0.25 s at 60 fps (two openings after changing the cap during the same run). The launch log confirmed that the variant was active. The original code took approximately 0.97 s at 30 fps and 0.48 s at 60 fps. These tests do not verify other menus or battle timing.
- **Live cap test on the Thor:** The tester switched from 60 to 30 fps and back to 60 during the same battle. The pause menu took about the same time to open at each cap. The rebuilt pack contained the live patch. The run log showed both cap changes. The tester did not measure the opening times for this build.
- **Before the shared layout patch:** In Legend Mode, opening Select Scenario, selecting a mission, and returning to Select Mode were slow at 30 fps. In Free Mode, opening Select Scenario and selecting a mission, character, or weapon were slow. In Adventure Mode, map movement and selection were slow.
- **Menu call-site test:** With the patch at the selected call sites, the following still ran slowly at 30 fps on the Thor: the transition to weapon selection, movement between Adventure Mode tiles, the return to Select Mode, Gallery, Settings, and Challenge Mode.
- **Shared layout animation test:** This patch replaces the call-site patch. At the selected 30 fps cap, it changes a one-frame step to a two-frame step in the shared layout animation routine. It keeps other step values unchanged. This includes battle HUD animations that use the same routine. The patch does not change the engine clock or input handling. It keeps the separate pause-menu opening counter fix.
- **Thor result with the shared patch:** The tester reported normal speed in the menus checked except for movement between Adventure Mode map tiles. Cutscenes that normally run at 30 fps did not appear to run faster. The run log confirms update 1.0.1 and live switches between 30 and 60 fps. A separate cursor patch resolved the remaining difference.
- **Adventure Mode cursor:** With the shared patch, the user reported that both a single move and movement while holding a direction were slower at 30 fps. In the recording, repeated short periods of visible map movement lasted about 0.12–0.15 s at 60 fps and about 0.23 s at 30 fps. The recording does not show whether held directions use a separate repeat timer.
- **Adventure Mode cursor test patch:** The cursor uses a separate timer to move between tiles. The patch advances that timer by two ticks instead of one at the selected 30 fps cap. It does not change button input or repeat settings. The tester confirmed the fix on the Thor. The new transition times were not measured.
- **120 fps experiment:** On the Thor with frame generation off, `DM_PRESENT_HZ=120`, `DM_VSYNC_HZ=120`, and `DM_FPS_LIMIT=120` preserved the game's present intervals. The panel measured approximately 119 Hz. Menus reached approximately 119 presented frames per second and moved too fast. Active combat held at 59.7 fps without a logged interval change at entry to combat. Combat frame-time medians were 16.72 to 16.79 ms across four 300-frame samples. GPU time medians were 6.12 to 6.42 ms, but the 95th percentiles were 12.27 to 13.22 ms. These results do not distinguish a battle timing limit from a performance limit. A 90 fps cap has not been tested.
- **Resolution-scale check at 120 Hz:** With `DM_RES_SCALE=0.5`, combat still ran at 59.7 fps in a five-second sample. The renderer reported zero scaled images. Thus this run did not lower the render workload. The stable combat timing is not sufficient to identify a fixed 60 fps limit.
- **Battle frame trace:** The frame loop at `main+0x2ad584` calls the event wait at `main+0x2acd7c` from one site. The wait checks for frame work to complete. This function does not have a 16.67 ms deadline. Five consecutive entry and return pairs on the main guest thread measured 14.6–19.7 ms after the first pair. Six subsequent five-second combat samples held at 59.7 fps. The reported acquire pacing period was 8.403 ms. The trace did not identify which operation controlled the event. Do not remove the event wait to test a higher cap.
- **Combat test without Vulkan draws at 120 Hz:** The renderer skipped draws and dispatches for seven seconds but continued to signal events, counters, and fences. Median GPU busy time fell from 8.7 ms to 1.7 ms in the five-second sample. Combat presentation stayed at 59.7 fps before, during, and after the test. The live control log confirms that the renderer restored draws. GPU draw time does not explain the observed limit.
- **Battle worker trace:** Guest thread `0x1016` signals the same event that the main thread polls. It starts after worker `0x1015` signals a separate event. The trace shows six starts about 16.7 ms apart. After each start, worker `0x1016` reached the completion signal in about 0.6–0.9 ms.
- **Battle deadline:** Worker `0x1015` calls the deadline helper at `main+0x459dd4` from `main+0x2ad0f4`. This is its only direct caller. The helper calculates the next deadline from the last tick, the frame interval and a fixed rate of 59.831 Hz. It sleeps if the deadline is in the future. The trace recorded the worker returning from this helper in battle. The diagnostic run then stopped with a fault after a probe ran at a branch instruction.
- **High-cap results on the Thor:** An experimental patch changed the deadline at native interval 1. At the 120 fps cap, five-second combat samples showed approximately 111 to 119 fps. Combat did not hold 120 fps. The GPU busy-time 90th percentile reached 16.2 ms. The tester reported that the mission clock stopped counting down above 60 fps. The profile does not include that patch or offer 90 and 120 fps.
- **UI timing at lower caps:** The shared layout routine replaces an exact one-frame animation step with `60 / cap` at 20, 30, 40, or 45 fps. It does not scale other steps or scale a child layout twice. The pause-menu opening sequence and Adventure Mode cursor keep fractional ticks when the cap changes during play. The pause menu can start two elements in one update at 20 fps without skipping an element.

### Android combat timing by cap

The tester measured 10 seconds on the mission clock in 10 real seconds at 20, 30, 40, 45, and 60 fps and in Game owned. The frame-time pass used an AYN Thor (16 GB, Android 13), Turnip v27.0.0-R2, update 1.0.1, and frame generation off. The tester changed the numeric caps during the same battle in ascending order. The tester restarted the game to test Game owned and entered combat approximately 26 seconds after launch.

The table uses complete 300-frame windows from steady combat. The median column is the median of the window medians. The slowest column is the largest frame time in those windows. The FPS range uses the log's five-second samples. It does not measure how evenly the panel displayed frames.

| Cap | Steady combat | Measured FPS | Frame time median | Slowest frame |
|---|---:|---:|---:|---:|
| 20 | 60 s | 19.8 | 50.43 ms | 50.59 ms |
| 30 | 55 s | 29.8–30.2 | 33.28 ms | 35.28 ms |
| 40 | 65 s | 40.0 | 25.00 ms | 26.01 ms |
| 45 | 55 s | 45.0 | 22.22 ms | 22.80 ms |
| 60 | 65 s | 59.6–59.7 | 16.73 ms | 19.56 ms |
| Game owned | 65 s | 59.5–59.8 | 16.80 ms | 19.32 ms |

The highest sampled memory footprint was 3,093 MiB in the numeric-cap run and 3,078 MiB in the Game owned run. The panel measured about 119 Hz at the 20 fps cap and about 60 Hz at the other tested numeric caps. At 40 and 45 fps, the 99th-percentile interval between displayed frames was about 33.3 ms.

### Extended Android test at 60 fps

The tester held the stick in the same direction for three seconds from the same starting point at 30 and 60 fps. Link reached the same spot at both caps.

The tester then played at 60 fps until the battle timer passed 11 minutes. The test log (`0100AE00096EA000-20261202-204219.log`) records live changes to 30 and back to 60 fps, then 11 min 35 s of complete five-second samples at 60 fps before a normal exit. The test used the AYN Thor (Snapdragon 8 Gen 2, Adreno 740, 16 GB, Android 13), Turnip v27.0.0-R2, update 1.0.1, and frame generation off.

After the switch back to 60 fps, the median of the five-second FPS samples was 59.7. The median of the frame-time medians from complete 300-frame windows was 16.72 ms. The slowest frame in those windows took 49.57 ms. The highest sampled memory footprint was 3,101 MiB. No pipelines failed. The log records 24 draw calls skipped while background pipelines compiled. The tester reported no visible issues in this run.

## Movies

- **Resolved: a call through a null pointer in the host's `movie::Decoder::Configure` when the title's background movie started** (`CRASH … pc=0 lr=h_movie_Configure+0x2fc`): [SDK 3's `movie::Decoder` constructor takes a type and a format only](../../../peanuts-docs/reference/movies.md#sdk-3s-moviedecoder-constructor-takes-a-type-and-a-format-only).
- The movies are MP4 (`movie/*.mp4`, 69 files, 3.9 GB; the title's and the opening's are H.264 Main profile, 1280×720), decoded by VideoToolbox in CPU mode as NV12 (`hle_movie_avc.c`); the game makes no audio decoder for them. The game draws the pictures itself; the title screen's background is a movie.

## Power

- **Resolved: the first battle took a host core and a third on the Mac** (CPU 102% of a core, 4.6 W of CPU energy, 358,000 wakeups a second, the main thread's 1,010,651 yields per 300 frames, none of them a back-off sleep). Two KTGL loops wait for their frame's event with waits a thousand times shorter than they look:
  - the main thread (`main+0x2acd7c`, called once a frame from `main+0x2ad8a4`): `TimedWaitEvent(event, 30 ns)`, then until the event comes, `SleepThread(1 µs)` and `TimedWaitEvent(event, 30 ns)` in turn (`main+0x2acdc0`–`0x2ace00`; `main+0x459d28` is `SleepThread(30 ns)` for the later loop at `main+0x2ace18`);
  - the update thread (`0x1015`, `main+0x2ad1e4`): `TimedWaitEvent(event, 500 ns)` in a loop (`mov w20,#0x1f4` at `main+0x2ad200`), 370 ms of CPU a second.
  The host made the 1 µs sleeps yields with a back-off, but each condition-variable wait was another SVC between them, so no run of yields lasted, and the waits of the update thread had no yield at all: [Short timed waits are polls](../../../peanuts-docs/reference/threads.md#short-timed-waits-are-polls).
- **Current:** the same battle at 60 fps: CPU 27% of a core, 1.5 W, 72,000 wakeups a second, the update thread 67 ms/s; frame time p50 16.70 / p95 16.94 ms. With only the yields' part of the change (a timed-out wait continued the run between yields), 3.1 W and 69%, the update thread still 370 ms/s.

## Files and shaders

- RomFS: 8,698 files, 12.75 GB, loose: `data/` (models, motions, effects, stages, UI textures as `GT1G0600`), `movie/*.mp4` and the music in `sound/BGMProduct.g1l` (the profile's `romfs_marker`). The `.gz` names hold no compressed data: the files are tables of entries (u32 count, then {offset, length} pairs) or plain `GT1G` / `MDLK` data; none starts with a zlib stream.
- Shaders: 1,004 GLSLC outputs: KTGL's G2S containers (`_S2G3000`) stored plainly in the shader tables (`data/action/shader/Normal.bin.gz` 266, `data/deferred/DeferredShader.bin.gz` 235, the stages' terrain and `StageShader.bin.gz`, `data/effect/g1s.bin`, `data/shadow/ShadowShader.bin.gz`), the `_SPK4100` post-effect packages (`data/posteffect/*.kps`) and the 7 captured built-in shaders. `shader_split.py` finds them all by the GLSLC magic, with no reader of its own. All 1,004 build for the Mac.
- The game compiles 7 GLSL sources with its own GLSLC (`subsdk0`) at boot: 2D primitives, particles (`__PARTICLE_TYPE_SPRITE__`, `__PARTICLE_TYPE_RECT__`) and the like; the outputs are captured into `<build>/extract/v65536/glslc_capture` and land in `ps_other` / `vs_other`.

## Mac routes

- Work folder `<NSP folder>/0100AE00096EA000-work/run`: `boot.sh <log> [secs] VAR=…` (the host copied to `build/hwhost`), `ctl.sh` and `see.sh` for driving a run through `DM_CTL`, `to_battle.sh <log>` (from a copy of `save_sys` into the first battle, about 75 s) and `ab_walk.sh <log> [VAR=…]` (the stick-hold check above).
- A fresh save asks two first-run questions (Easy mode? No; control style: Warriors) every boot until the game saves; A, A answers them. Then A at the title, A on Legend Mode, + and Left, A to skip the opening movie; the loading screen's "Continue" is the + button (A does nothing there). At 30 fps the menus take longer, so fixed waits drift.

## Found on this game

General host changes first needed here; each applies to every game:

- **Movies:** [SDK 3's `movie::Decoder` constructor takes a type and a format only](../../../peanuts-docs/reference/movies.md#sdk-3s-moviedecoder-constructor-takes-a-type-and-a-format-only).
- **Power:** [Short timed waits are polls](../../../peanuts-docs/reference/threads.md#short-timed-waits-are-polls).
- **amiibo:** [NFC initialization beside the amiibo library](../../../peanuts-docs/reference/services.md#nfc-initialization-beside-the-amiibo-library): entering amiibo from the title screen aborted in `nn::nfc::Initialize` (GitHub issue #708); the game now shows its "NFC is disabled" message.

## Open

- The iPhone: not built or tested yet (no iOS shader libraries).
- The sound was not listened to.
- The memory layout is the provisional profile's guess (it boots and plays; about 3.4 GB resident and 1.9 GB of Metal allocations on the Mac in the first battle).
