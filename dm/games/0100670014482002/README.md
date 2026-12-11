# ASSASSIN'S CREED REVELATIONS

Program 2 of *Assassin's Creed: The Ezio Collection* (application `0100670014482000`, notes in
its own profile folder, `dm/games/0100670014482000/`). Ubisoft's Scimitar (AnvilNext) engine, Havok, Wwise,
Nintendo SDK 11.4.3, NVN.

## Status

Starts from the collection menu and plays at the recommended cap of 60 fps on Turnip. On 2026-12-10 it ran for 30 minutes of
play on Turnip `27.0.0-R2` and for 30 minutes on the Qualcomm system driver: no crash, no stall and no missing shader. Turnip
held a median of 60 fps and drew right. The Qualcomm driver held a median of 54 fps and drew specks on plants and ground
(Open).

### Frame rate

The launcher offers the caps own, 60, 45, 40, 30 and 20 (display pacing; `fps_limit 30` is the default, `recommend any
fps_cap=60`). Display pacing is marked experimental (`fps_limit_present 1`).

At 60, in the two 30-minute runs (build `580c167b0f25`). Frame times are from the host's `[nvn] timing` lines over the whole
log (the median of the 300-frame windows' medians, and the slowest frame); fps is from the 5-second `[vk] pace` windows of the
walk.

| Driver | Frames | Median | Slowest | Windows with a frame over 50 ms | fps median / lowest |
|---|---|---|---|---|---|
| Turnip `27.0.0-R2` | 117,600 | 16.65 ms | 64.6 ms | 2 of 392 | 60.1 / 49.7 |
| Qualcomm `676.53` | 110,100 | 16.75 ms | 364.2 ms | 5 of 367 | 54.4 / 38.8 |

On the Qualcomm driver 127 of 368 of the 5-second windows were under 50 fps.

The other caps, at the title screen only, on an earlier build (host `a09816bb290b`, Turnip `26.3.0-T30-1.4.359`):

| Cap | Frames | Median | Slowest |
|---|---|---|---|
| 60 | 1,500 | 16.64 ms | 23.9 ms |
| 45 | 1,200 | 22.22 ms | 24.0 ms |
| 40 | 600 | 25.00 ms | 26.0 ms |
| 30 (default) | 600 | 33.30 ms | 34.2 ms |
| 20 | 300 | 49.94 ms | 50.2 ms |
| Game owned | | not measured | |

Game speed at 60, on an earlier build (`4a7b483e9127`, Turnip T30): the same as at the game's own 30. Ezio standing still in
Constantinople, filmed 12 s at each cap (`screenrecord`): the scene has no repeating idle loop, so the measure is how fast the
picture changes, the mean frame difference over lags up to 1 s (the overlay cut out). At 60 it changes 0.71 times as fast as at
30; a game that counts frames would give 2.

## Tested on

- AYN Thor: Snapdragon 8 Gen 2 (Adreno 740), 16 GB, Android 13.
- Program 2 of update `1.3.0` (`v196608`, build `0AE4D1770B196094`) with the add-on `0100670014483002`, from the collection's
  `.nup` as one library card.
- Turnip `27.0.0-R2` (Mesa `27.0.0-devel`, `git-2648b2059f`) and the Qualcomm system driver `676.53`. The system driver first
  shows the launcher's "Turnip recommended" question; "Play anyway" starts the game.
- Each run: started from the library card, the collection menu, Revelations (`oe::ExecuteProgram(2, 80 bytes)`), a save in
  Constantinople, then 30 minutes of scripted walking and camera turns. No env file and no Extra environment or Advanced
  override (the four `[adv]` font and Mii path lines are the app's own, `GameEnv.java`). Cap 60. A fresh pipeline cache
  (`temp/` of all three title IDs deleted first).
- Each log has `[RED] nvnDeviceGetInteger unknown item 0x60, returning 0` to `0x65`, once each. The symptom guide records no
  visible fault for this line.
- No texel buffer alignment line on either driver, with the gates of #2062 and #2035 off.

## Builds

| Version | Display | `main` | `sdk` |
|---|---|---|---|
| `v196608` | `1.3.0` | `0ae4d1770b196094da98418a04c69031` | `4fd34bc96c00201c47cd7ba4c71b41e3` |

The game's data is in the collection's add-on `0100670014483002`; the program reads it as its own
add-on content (`pack_android.py --aoc`, `dm/peanuts/peanuts_nsp.c`).

## Launch

The collection menu (program 0) starts this program with `oe::ExecuteProgram(2, parameter, 80)`, and the program
reads the parameter with `oe::TryPopLaunchParameter` (`peanuts-docs/reference/services.md`, "Starting another program of the
application"). The parameter has no `/maxthread`, so the game's own clamp gives 3 TaskThreads; `patches.tsv` caps the
clamp at 2 (thread count checked on the AYN Thor, 2026-12-04). The game's
"back to the collection" starts program 0 again the same way (checked on build `78f854721223`, Turnip `27.0.0-R2`).

Game files: the collection's `.nup` gives one library card (#2368, on dev). Its menu starts this program with
`ExecuteProgram`, and the phone prepares the program after the menu. Member tiles from a direct NSP/XCI import are #2120 (open),
and #2142 gives such a tile the collection's application save.

## Shaders

32,591 (27,477 pixel, 5,114 vertex, no compute): 32,402 from the add-on's 39 Scimitar v25 `.forge`
archives and 189 in `main` (`0ae4d177…`). Every forge shader is one stage (with #2036, `SINGLE_STAGE` takes the Scimitar
labels).
- Targeted split (`DM_SPLIT_TARGETED=1`, [`shader_files.tsv`](shader_files.tsv) from a full split with `DM_SPLIT_FILES`): 34 of
  the 108 RomFS files, 64 s against 96 s for the full split, on an AYN Thor that reads the add-on from its `.nsp`
  (`nsp-direct.tsv`). The four tables of both splits are the profile's, byte for byte.

GLSLC put a 0x100-aligned constant segment between 478 vertex shaders' VertexA and VertexB parts. `dmsh_build.py`
`vertex_ab` on dev reads VertexB past that one page and keeps the segment as c1 (#2371).

## Memory

- The NPDM declares no system resource (`sys_resource 0x0`): the guest gets the 4 GB block without virtual address memory (`mem_reserve`,
  `mem_alias`, `mem_stack`; 3.25 GB heap region).
- `app_pool 0xCD500000` is the standard 3285 MiB application pool of a 4 GB Switch. `nninitStartup` sets a heap of the pool
  minus the used memory, and the game maps it as it touches it: the log has `[mem] heap 3.12 GB (heap region 3.25 GB)`
  (3285 − 88 MiB).
- `mem_used 0x5800000` (88 MiB): the rewritten `main` and `sdk` take 83.6 MiB (`module arena … +0x539c000`), so the heap and
  the modules fit in the pool.
- Measured in the 30-minute runs (16 `dumpsys meminfo` samples, about every 2 minutes): the whole process peaked at 2.84 GiB
  total PSS on Turnip `27.0.0-R2` (Graphics 1.42 GiB) and 2.27 GiB on the Qualcomm driver (Graphics 0.93 GiB).

## Open

- Dependencies not on dev yet: #2036 (the Scimitar `.forge` reader that Prepare uses to make the shader tables), #2037 (a
  BindProgram record keeps its own copy of the program; fixes a replay crash), #2038 (`nvnEventGetMemoryPool` and
  `nvnEventGetMemoryOffset`; the game crashes without them), #2126 (the guard for command handles that name no record; without
  it one Qualcomm session of this game crashed in the replay), #2127 (swapchain recovery after repeated acquire timeouts) and
  #1570 (the phone's Build passes the add-on content of a `.nup` or folder). The 30-minute Qualcomm runs with #2126 and #2127
  had no crash and no stall.
- #2062 and #2035 (texel buffer views at the device's alignment and the aligned shadow) are not needed here: the profile has
  `baseline 1` (`DM_VK_IMG_DECL_REMAKE`), so their gates are off, and the runs had no texel buffer alignment line.
- No run of the profile's head: the runs are of a test build on an earlier dev.
- Qualcomm driver: grey and white square specks on plants and ground (screenshots `walk-909s-game.png`, `walk-1039s-game.png`
  and `walk-1169s-game.png` of the Qualcomm run; not attached, available), and a median of 54 fps with a lowest 5-second window
  of 39 fps (127 of 368 under 50). Cause not known; Turnip `27.0.0-R2` draws right.
- The shader tables name the add-on files as `aoc/2/`, the form the direct NSP/XCI route gives. The PC packer's folder and
  `.nup` route tags add-ons `aoc/romfs/` (noted on #1570).
- Game speed was not measured on the build of the 30-minute runs, and only at 60 against 30 before it. The caps below 60 were
  not measured in play or on Qualcomm, each held 15 to 27 s at the title screen, and Game owned not at all.
- The worker cap's CPU saving is not measured on this game.
- The way back to the collection menu was not taken in the 30-minute runs.
- The runs stayed in Constantinople, near the save's place.
- Versions. The build row is update 1.3's program 2 (`v196608`, `main` `0ae4d177…`); the shader tables are from that `main`
  and the add-on (`shader_versions v196608`). The base package's program 2 has another `main`, `f95c6bff…`, which no row lists:
  a dump with the base alone is not a supported build. With the base and 1.3 in a dump folder, the launcher takes program 2
  from the newest version that has it (`DumpLayout.programDir`): 1.3's.
- The smoke route (`smoke.tsv`) starts this program directly and stops at its title screen, so it covers neither the menu's
  hand-off nor play. No Mac run has checked it.
