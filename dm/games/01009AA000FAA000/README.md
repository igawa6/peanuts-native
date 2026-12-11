# Sonic Mania (`01009AA000FAA000`)

The base game v0 (the NACP's display version is 1.0), SDK 1.5.0, and update v131072 (1.04, **Sonic Mania Plus**, SDK 4.5.0) with the Encore DLC (`01009AA000FAB001`), **NVN**. Retro Engine v5: the game data in `Data.rsdk`, eight screen shaders in `Shaders/`. v0 loads six modules (`main`, `subsdk0` NintendoSDK_libcurl, `subsdk1` NintendoSDK_NVN, `subsdk2`, `subsdk3` nn::sf, `sdk`); v131072 three (`main`, `subsdk0`, `sdk`).

## Status

Written from a survey of the game files on macOS (Apple silicon) with `dm/games/profile_guess.py`, then played on an AYN Thor.

- **Boots and plays on Android** (AYN Thor, Adreno 740, 12 GB, Android 13; Turnip 27.0.0-R2, `Mesa 27.0.0-devel (git-2648b2059f)`; 2026-12-09, 3 minutes from an empty pipeline cache, into Green Hill Zone): `[mem] heap 1.75 GB (heap region 3.25 GB)`; no crash; 4 graphics pipelines, none failed; median 59.4 fps with each frame two refreshes of the 118.7 Hz panel (frame time p50 16.84 ms, p95 at most 20.4 ms), 25 of 11,089 frames dropped; footprint up to 0.50 GB. The picture drew right (Green Hill Zone, act 1).
- **12 minutes on Turnip 27.0.0-R2** (the same phone and driver, from an empty pipeline cache; Green Hill Zone and on): no crash, median 59.4 fps over 49 readings (frame time p50 16.84 ms, p95 at most 17.09 ms), 362 of 43,189 frames dropped; footprint up to 0.51 GB. The session report (`files/reports/latest.txt`, a 2-minute run) gave 59.3 fps on average, 1% low 55 fps, 5 stutters, SoC peak 68 °C.
- **12 minutes on Qualcomm's driver** (build `69e13475cb`, from an empty cache): no crash, median 59.4 fps (p50 16.84 ms, p95 at most 17.07 ms), 1,363 of 43,187 frames dropped; footprint up to 0.60 GB. The picture drew right (Green Hill Zone, the Mean Bean Machine).
- **Sonic Mania Plus (v131072, 1.04) with the Encore DLC** (the same phone, 2026-12-09, from an empty pipeline cache): `PN_BUILD_ID 03FD1524E17A841C…`, `[mem] heap 1.75 GB (heap region 3.25 GB)`, no `[RED]` line at all. Turnip 27.0.0-R2, 12 minutes (Encore Mode included: Ray and Mighty in Angel Island Zone): no crash, median 59.4 fps (lowest 54.7), frame time p50 16.84 ms, p95 at most 17.06 ms, 2,012 of 43,189 frames dropped; footprint up to 0.56 GB. Qualcomm's driver, 12 minutes: no crash, median 59.4 fps, p95 at most 17.06 ms, 564 of 43,187 frames dropped; footprint up to 0.65 GB. The session report (2-minute smoke run): 59.3 fps on average, 1% low 56 fps, 4 stutters, SoC peak 70 °C.
- **One host gap (v0 only):** `[RED] NVN address lookup of an unknown name: nvnDeviceWaitForError`, once at the start. The game asks the host's NVN for an entry point it does not have; nothing failed for it in play. A host matter (the NVN layer), not this profile's.
- **Frame rate: Game owned** ([Frame rate](#frame-rate)).

## Tested on

| Device | Driver | Result |
|---|---|---|
| AYN Thor (Adreno 740), Android 13 | Turnip 27.0.0-R2 (`git-2648b2059f`) | boots; 3 minutes, 60 fps, no crash, picture right |
| AYN Thor (Adreno 740), Android 13 | Turnip 27.0.0-R2 (`git-2648b2059f`) | 12 minutes, 59.4 fps, no crash, picture right |
| AYN Thor (Adreno 740), Android 13 | Qualcomm's driver, build `69e13475cb` | 12 minutes, 59.4 fps, no crash, picture right; 3.2 % of frames dropped (Turnip 0.8 %) |
| AYN Thor (Adreno 740), Android 13 | Turnip 27.0.0-R2 | v131072 (Plus, Encore DLC): 12 minutes, 59.4 fps, no crash, Encore Mode drawn right; 4.7 % of frames dropped |
| AYN Thor (Adreno 740), Android 13 | Qualcomm's driver, build `69e13475cb` | v131072 (Plus, Encore DLC): 12 minutes, 59.4 fps, no crash; 1.3 % of frames dropped |

## Builds

| Build | Display version | `main` | `subsdk1` (NVN) | `sdk` |
|---|---|---|---|---|
| v0 | 1.0 | `e3d99d48…` | `a779e369…` | `b1f0fdd7…` |
| v131072 (package) | 1.04 | `03fd1524…` | (none) | `d9554752…` |

v0's `subsdk2` has the same build ID as its `sdk` (`b1f0fdd7…`). v131072's `subsdk0` and `sdk` are both `d9554752…`. `modules` lists v0's six; each `build` row names the modules of its build, and `pack_android.py` (`dump_modules`) loads those of the row a dump matches. The Encore DLC holds one file, `addon_key` (4 KB): its content is in v131072's `Data.rsdk`.

## What was found

- **SDK 1.5.0** (v0). The game carries its own copy of NVN (`subsdk1`).
- **NPDM.** 64-bit, address space type 3 (`address_space 39`), no system resource: the game sets a heap (1.75 GB of the 3.25 GB heap region).
- **Modules.** The rewritten modules fit the default 64 MB of used memory (`profile_guess.mem_used` gives none), so there is no `mem_used` row.
- **RomFS.** 9 files, 0.17 GB: `Data.rsdk` (the Retro Engine data pack, 170 MB) and `Shaders/`.

## Shaders

- `shader_versions v0 v131072`: the tables are the union of both builds, `shaders: 25 (pixel 16, vertex 9)`. v0's eight `.bnsh` files in `Shaders/` (CRT-Yee64, CRT-Yeetron, Clean, None, rgb-image and the three YUV video shaders) hold 16, v131072's eight files of the same names 9 others; no shader is in both. No `[RED]` line.
- The union split takes v0's RomFS, then v131072's from a folder named `v131072`, so the rows only v131072 has are tagged `/v131072/Shaders/…` (`shader_split.py`, several versions). v0's rows, the first version's, carry no tag, so `shader_optional.tsv` lists each key as `(v0) only` or `(v131072) only`. `pack_android.py` of each build's `.nup` takes the targeted split, and its tables match the profile less the other build's shaders (16 left out of v131072, 9 of v0), with no `[RED]` line. `shader_files.tsv` (`DM_SPLIT_FILES`) names the eight shader files of each build, never `Data.rsdk`. The full scan of either build takes about a second on an M-series Mac.

## Smoke route

`smoke.tsv`: a fresh save; A every 45 frames (0.75 s) from frame 150 (`DM_KEYS=f150:A*40/45`) answers the autosave notice and starts a new game through the menus, the intro plays by about 30 s and Green Hill Zone act 1 is in play by about 59 s. Measured on the Thor (Turnip 27.0.0-R2, an empty save folder through `DM_SAVE`, 2026-12-09) on both builds: v0 frame 3369 at 57.6 s and 3785 at 64.7 s; v131072 3459 at 59.2 s and 3875 at 66.2 s; the route asks for 4500 by 100 s. No crash. Recorded before the frame count fix of #2479 (a phone counted each frame twice for `f<frame>` steps) and halved with `smoke_halve.py`; the frames reached are the log's, counted once. Not run on the Mac host the harness uses.

## Frame rate

- **Game owned:** the game counts frames, so no frame rate rows. It asks for present interval 1 (60 fps) itself.
- **Measured with the game's own clock** (v0) (Turnip 27.0.0-R2, 2026-12-09, a test build with `fps_modes 30,60`, caps set live, the HUD's TIME read from screenshots): at 60, 20.06 game seconds in 20.46 s; at 30, 10.13 game seconds in 20.34 s, so the whole game ran at half speed. A cap below 60 slows it, and one above 60 would speed it up. v131072 runs the same engine and was not measured again.
- **Not done:** a rewriter frame step (`patches.tsv`, FPS-METHODS.md method F) would let a 30 fps cap keep the game's speed. The FPSLocker Warehouse has no entry for this title. Rates above 60 would need the engine to draw between its fixed 1/60 s steps.

## Memory

| Key | Value | Where it comes from |
|---|---|---|
| `mem_reserve`, `mem_alias` | 4 GB block, 256 MB alias region | the survey's guess (Open); the pool and the stack region are the defaults. The game sets a 1.75 GB heap of the 3.25 GB heap region, with no refusal, on both builds |
| `sys_resource` | `0x0` | the NPDM |
| `address_space` | `39` | the NPDM (type 3) |

## Open

- `mem_reserve` and `mem_alias`: the survey's values, not measured against a smaller layout (the footprint stays under 0.7 GB).
- The `nvnDeviceWaitForError` entry point the host lacks (Status).
- A 30 fps mode through a frame step (Frame rate).
- Companion: none in eden-duo-companions.
