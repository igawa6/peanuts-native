# The Expanse: A Telltale Series - Deluxe Edition (`01001DD020796000`)

Base game 1.0.0 (`v0`), no update known; the game's own build string (its settings screen) is `hh6.202506101521T`. SDK 17.5.8. Deck Nine's port for Telltale on Unreal Engine 4 (IoStore containers beside `.pak` archives, Oodle), with Wwise sound and NVN graphics. Modules `main`, `subsdk0` (NintendoSDK_movie, the `.mp4` cinematics) and `sdk`.

## Status

Plays on Android. On Turnip and on the system driver, one run per driver from a fresh pipeline cache (2026-12-04, about 2 minutes each), it boots, passes the title and the menus, and plays the opening scenes of Episode 1 (the airlock) with sound and subtitles, with no crash and no missing shader. The game keeps its own pacing at 60 fps (present interval 1); the profile sets no frame-rate key, and no cap was measured.

- **Turnip T30:** median 60 fps; frame time p50 16.72 ms, p95 18.95 ms (per 300-frame window: 16.59 to 16.88 ms and 17.22 to 40 ms). 6,257 frames, 37 dropped. Slowest frame 1,350 ms at frame 4 (startup, 2.4 s). GPU busy p50 3.9 ms. Memory footprint peak 2,677 MiB, GPU memory peak 1,439 MiB. The only `[RED]` lines are the `mtl_*` statistics that are not on Android yet.
- **System driver:** median 59.8 fps; frame time p50 16.72 ms, p95 18.52 ms (per window: 16.64 to 16.85 ms and 18.12 to 35.41 ms). 5,067 frames, 23 dropped. Slowest frame 1,432 ms at frame 4 (startup, 2.3 s). Memory footprint peak 5,260 MiB, GPU memory peak 1,264 MiB. Besides the `mtl_*` statistics, three `[RED] vk: graphics pipeline library (pre-rasterization): -13; the whole pipeline is made instead` lines at startup; see [Open](#open). The log digest's `game-catchup-stall` rule fired once (the game's threads held one frame for 200 ms or more).

A longer Turnip T30 run from a fresh cache (2026-12-04): 13.9 minutes (50,048 frames), into Episode 1 past the opening scene. Median 59.9 fps over 56 readings (highest 60.3; the lowest, 3, at startup); frame time p50 16.73 ms (16.59 to 17.07 ms per 300-frame window), p95 18.76 ms (17.83 to 34.15 ms); 29 frames dropped. Slowest frame 1,489 ms at frame 4 (startup, 2.5 s); 321 long frames by the log digest's count. Memory footprint peak 3,129 MiB, GPU memory peak 1,775 MiB; thermal status 0 throughout. No crash, no missing shader, no `[RED]` line beyond the `mtl_*` statistics; the `game-catchup-stall` rule fired once.

Two long Turnip T30 sessions at the default resolution scale (1x), from the pipeline cache of earlier runs, same test app and host (2026-12-06 and 2026-12-09): about 139 minutes (499,576 frames) and 96 minutes (344,508 frames), through Episodes 1 and 2 and into Episode 3. No crash and no Vulkan error in either. Median 60 fps in both; frame time p50 16.70 and 16.71 ms, p95 18.62 and 18.73 ms; 273 and 240 frames dropped. Memory footprint peak 3,969 and 3,954 MiB, GPU memory peak 1,825 and 2,533 MiB; thermal status 0 throughout, with one `heat-throttle` overlay warning in the first session. The two worst frames (876 s and 319 s) are the game paused in the background, not stalls. In the first session Bluetooth headphones connected and dropped: four `[RED] audio #0: the AAudio stream did not stop (state AAUDIO_STREAM_STATE_DISCONNECTED): closing it` and one `the device has not called back for 50 ms while playing`, after which the sound went on with no gap the player noticed.

## Tested on

- Lenovo Legion Y700 Gen 5 (TB323FU): Snapdragon 8 Elite Gen 5 (Adreno 840), 16 GB, Android 16.
- Drivers: Turnip Adreno Driver T30 by Mr. Purple (PurpleVK 26.3.0-devel, git-62ac221a33, Vulkan 1.4.359, driver ID 18), and the system driver (Qualcomm Adreno Vulkan Driver 842.31, build 2c410f6f5c, Vulkan 1.4.295).
- The Peanuts test app (`dev.nxnative.android.peanutstest`, host commit `abd711aff1ff`), pack built on an arm64 Mac.
- The pack was built on an arm64 Mac with `pack_android.py` and sent with `push-pack.py`, as `peanuts/docs/NEW-GAME.md` describes; the game was not added through the app's import and Prepare.
- Firmware 23.5.0's shared fonts in the app.
- Played: boot, title, menus and the opening scenes of Episode 1 on both drivers; on Turnip T30, Episodes 1 and 2 through and into Episode 3 (about 4 hours at 1x).

## Builds

| Version | Display | `main` | `subsdk0` | `sdk` |
|---|---|---|---|---|
| `v0` | `1.0.0` | `5e86684668ef555975a39c536bf1eb8a` | `29b829cc3bb8021bbd447c98f71a66f2` | `71b1a025aa30641a53aa4fc53ca742a6` |

## What it needs

| Setting | Where | Why |
|---|---|---|
| `mem_reserve 0x1028000000`, `mem_alias 0x1000000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | `game.tsv` | the survey's guess for Unreal 4 (`nninitStartup` reserves a 62 GB region for `FMallocBinned3`; the rewriter cuts the allocator, `dm/tools/ue_malloc.py`), as Octopath Traveler 0's; not measured |
| `sys_resource 0x5000000` | `game.tsv` | the NPDM's 80 MB of system resource |
| `romfs_marker Artemis/Content/Paks/pakchunk0-Switch.ucas`, `zip_store .mp4:.pak:.ttf:.ucas` | `game.tsv` | the survey's; `.metallib` taken out (not an Android key) |

## Files and shaders

- RomFS: 31 files, 6.44 GB. `Artemis/Content/Paks`: six `pakchunk*-Switch.pak` archives, each with its IoStore `.utoc` / `.ucas` pair, plus `global.utoc` / `.ucas`; three `.mp4` cinematics.
- `shader_split.py`, with the PC builder's ooz worker (`DM_OODLE_OOZ`, `dm/third_party/ooz`) for the Oodle streams, found 9,930 shaders: 907 compute, 23 geometry, 7,724 pixel, 1,276 vertex, and 1,276 variation pairs, with no `[RED]` line and no key conflict. They are not in shader code archives: 1,553 come from Unreal's global shader cache (`Engine/GlobalShaderCache-SF_GLSL_SWITCH.bin` in `pakchunk0-Switch.pak`) and 8,377 inline from the cooked packages of the six IoStore containers (`pakchunk0` 5,105, `pakchunk3` 1,107, `pakchunk5` 938, `pakchunk4` 664, `pakchunk1` 321, `pakchunk2` 242).
- `shader_files.tsv` (a full split with `DM_SPLIT_FILES`) lists the seven files holding shaders. On an arm64 Mac the full split took 15.0 s and the targeted split (`DM_SPLIT_TARGETED=1`) 12.4 s; the targeted split's `shader_map.tsv`, `shader_facts.tsv`, `shader_pairs.tsv` and `pso_pairs.tsv` match the full split's byte for byte.
- `pack_android.py`: 11,321 SPIR-V modules, every one valid for `spirv-val --target-env vulkan1.3`; a 160.0 MB shader library (522.8 MB of SPIR-V before compression), a 275.8 MiB pack.

## Found on this game

- **Turnip T30 loses the device at a resolution scale above 1x.** With `DM_RES_SCALE=2` (render targets at 3840x2160 for 1920x1080) two runs lost the device 36 s and 29 s in (frames 2,142 and 1,750), and with `DM_RES_SCALE=1.5` one run 20 s in (frame 1,202): `[RED] vk: GPU hang: vkWaitSemaphores -4 (the device is lost)`, a submission of 490 to 690 draws handed to the queue about 0.8 s before, then the host exits. 3 of 3 runs, with the pipeline cache of earlier runs (2026-12-06); at 1x no loss in about 4 hours. Not tried on the system driver or another Turnip; the cause is open.

## Open

- Memory layout not measured (the survey's guess); the footprint peaks are from the runs above.
- Game speed not measured; no frame-rate cap offered (the game keeps its own 60 fps pacing).
- The system driver's run was about 2 minutes; the long runs are all on Turnip T30, and none on the current head or on Turnip 27.0.0-R2.
- Episodes 4 and 5 and the bonus episode ARCHANGEL not played, Episode 3 only in part; whether the 9,930 shaders are every shader the game draws with beyond the opening is not checked.
- `main` imports `nn::ssl`, `nn::ec`, `nn::friends` and `nn::web`; no network sign-in was asked for in the part played.
- On the system driver, three `[RED] vk: graphics pipeline library (pre-rasterization): -13` lines at startup (`VK_ERROR_UNKNOWN`; the host makes the whole pipeline instead). Qualcomm's Adreno 840 driver refuses every pre-rasterization library this way, as tracked under [Pipelines made on the frame path on the Vulkan replay](../../../docs/reference/rendering.md#pipelines-made-on-the-frame-path-on-the-vulkan-replay) (found on Donkey Kong Bananza); not specific to this game.
- Not run on the Mac or an iPhone.
- No dual-screen companion.
