# ASSASSIN'S CREED: THE EZIO COLLECTION

## Status

Plays from the collection menu at the recommended cap of 60 fps. On 2026-12-10, update 1.3.0 ran for 30 minutes of play on
Turnip `27.0.0-R2` and for 30 minutes on the Qualcomm system driver: no crash, no stall, no missing shader, and no wrong
picture seen. That build had the dependencies in Open and `baseline 3`; the profile has `baseline 1`.

### Frame rate

The game asks for present interval 2 (30 fps) and its 3D play steps by elapsed time, so display pacing gives it every cap
(`present_interval display`, `fps_limit 30`); `recommend any fps_cap=60` makes 60 the default.

At 60, in the two 30-minute runs (build `580c167b0f25`, 1.3.0). Frame times are from the host's `[nvn] timing` lines over the
whole log (the median of the 300-frame windows' medians, and the slowest frame); fps is from the 5-second `[vk] pace` windows
of the walk.

| Driver | Frames | Median | Slowest | Windows with a frame over 50 ms | fps median / lowest |
|---|---|---|---|---|---|
| Turnip `27.0.0-R2` | 117,900 | 16.65 ms | 144.2 ms | 9 of 393 | 60.1 / 58.4 |
| Qualcomm `676.53` | 117,000 | 16.65 ms | 344.4 ms | 19 of 390 | 60.0 / 53.2 |

The other caps and the game speed, measured standing still on an earlier build (host `8258583569af`, 1.0.0). Game speed is from
Ezio's idle animation filmed with no input (`screenrecord`): its loop takes 2.98 to 3.02 s at every cap.

| Driver | Cap | Median | Slowest | Game speed |
|---|---|---|---|---|
| Turnip `26.3.0-T30-1.4.359` | 60 | the runs above | | 1.00 (2.99 s loop) |
| Turnip T30 | 45 | 22.22 ms | 24.5 ms | 1.00 (2.99 s) |
| Turnip T30 | 40 | 25.00 ms | 25.9 ms | 1.00 (2.99 s) |
| Turnip T30 | 30 | 33.30 ms | 34.6 ms | 1.00 (3.01 s) |
| Turnip T30 | 20 | 49.95 ms | 50.7 ms | 1.00 (2.98 s) |
| Qualcomm `676.53` | 60 | the runs above | | 1.00 (2.99 s) |
| Qualcomm `676.53` | 30 | 33.30 ms | 34.6 ms | 1.00 (2.99 to 3.02 s) |

## Tested on

- AYN Thor: Snapdragon 8 Gen 2 (Adreno 740), 16 GB, Android 13.
- Update `1.3.0` (`v196608`, `PN_BUILD_ID=824B38A2…`), from the collection's `.nup` (base, 1.3.0 and the two add-ons) as one
  library card.
- Turnip `27.0.0-R2` (Mesa `27.0.0-devel`, `git-2648b2059f`) and the Qualcomm system driver `676.53`. The system driver first
  shows the launcher's "Turnip recommended" question; "Play anyway" starts the game.
- Each run: started from the library card, the collection menu, Assassin's Creed II, a save in Florence, then 30 minutes of
  scripted walking and camera turns. No env file and no Extra environment or Advanced override (the four `[adv]` font and Mii
  path lines are the app's own, `GameEnv.java`). A fresh pipeline cache (`temp/` of all three title IDs deleted first).
- Texel buffers: the Qualcomm log has three `tbuf storage shadow … routed through an aligned shadow buffer` lines (offsets 40,
  16 and 56 mod 64); the Turnip log has none.
- On-phone Prepare of 1.3.0 (an earlier build, `78f854721223`): the targeted split read 22 of 306 RomFS files, its tables
  matched the profile's for `v196608`, and Play started with no question.

## Builds

| Version | Display | `main` | `sdk` |
|---|---|---|---|
| `v0` | `1.0.0` | `a929cac9a1c0084eaa13b6b869b34f45` | `4fd34bc96c00201c47cd7ba4c71b41e3` |
| `v196608` | `1.3.0` | `824b38a25986b2abf5b3a356430ee6b3` | `4fd34bc96c00201c47cd7ba4c71b41e3` |

- Nintendo SDK 11.4.3, NVN. Ubisoft's Scimitar engine; Havok and Wwise are linked in `main`.
- The RomFS is 106 files, 6.67 GB: `AC2/` holds 26 `.forge` archives (5.54 GB, magic `scimitar`), 75 `.bk2` Bink videos
  and two Wwise `.pck` banks. No system resource (the NPDM declares 0 MB).
- Update 1.3.0 (`v196608`) has the same `sdk` and a new `main`. Its RomFS has 110 files, 6.71 GB. Against the base's 106, 13
  files differ or are new (`AC2/DataNX.forge`, `AC2/DataNX_LegacyLauncher.forge`, the two Wwise banks `sounds_eng.pck` and
  `sounds_sfx.pck`, `localization.lang`, `scimitar.ini`, six new `Epilepsy` videos and `AC2_PATCH/DataNX_FireFont.forge`), three
  base `Epilepsy.bk2` videos (dn, jp, nw) are gone, and the update's patch maps the other 97 files to the base byte for byte. `package v196608`: the shader tables are for the newest build
  (`peanuts/scripts/check-profiles.sh` wants `package` to be the highest build). The collection's one `.nup` takes one update for
  all three programs, and Brotherhood and Revelations are profiled for 1.3.0's programs only, so a player of the collection needs 1.3.0.

## Launch

With no launch parameter, program 0 shows the collection's menu. Choosing a game there calls `oe::ExecuteProgram(n, parameter)`:
Assassin's Creed II is `ExecuteProgram(0, "/launcher:off /gamesoundlanguage:<lang> /gamemenulanguage:<lang> /gamerewardsPurchased:0
 /world:TitleScreen")` (100 bytes in English, no terminating zero), Brotherhood and Revelations are programs 1 and 2 with the same
parameter without `/world:TitleScreen`. The host starts the program in a new process and hands the parameter over once
([Starting another program of the application](../../../peanuts-docs/reference/services.md#starting-another-program-of-the-application)).
The game's language comes from the menu's two language options.

`patches.tsv` caps the game's TaskThread workers at 2. The game clamps its `/maxthread` launch value to 1..3, compared
unsigned (main+0xfd3814), so no `/maxthread` gives 3 workers. On the AYN Thor, 3 to 2 workers cut the game's CPU from
86.9 % to 73.2 % and the temperature by 4 C; the third worker was mostly idle polling. The cut is keyed by each build's `main`:
1.0.0 at `main+0xfd381c`, 1.3.0 at `main+0xfe18c0`, the same `mov w8, #3` (`68008052` to `48008052`) in the same code
(read from the decompressed 1.3.0 `main`: `csinc` at `+0xfe18bc`, `csel w26, w10, w8, lo` at `+0xfe18ec`). The measurement is of 1.0.0.

The way back works too (Turnip `27.0.0-R2`, build `78f854721223`, 1.3.0): menu, Brotherhood, QUIT, menu, Revelations, QUIT, menu,
60 fps on each screen, no crash and no missing shader.

## Shaders

- 20,581: 19,031 pixel, 1,543 vertex, 7 compute, the union of 1.0.0 and 1.3.0. 20,417 come from the Scimitar version 31
  forges (Oodle Leviathan blocks; the Scimitar reader of #2036, the ooz worker through `DM_OODLE_OOZ`), the same keys in both versions: 1.3.0 changes `DataNX.forge` and `DataNX_LegacyLauncher.forge`
  without changing a shader. 164 more are Scimitar records in `main` (read by #2036 too): 160 in each version, and 1.3.0's
  `main` rebuilds 4 of 1.0.0's.
- Each build alone has 20,577 (19,028 pixel, 1,542 vertex, 7 compute). The 4 that differ are 1.0.0's `ps_main` 74, 83, 84 and
  `vs_main` 14 (`060833a136e9e4a7`, `8bd9dce8d6cdbf21`, `c180cab96e5f548e`, `774aecb924610fbe`, at `main+0x2670324`, `0x267a3ed`,
  `0x267b430`, `0x26cbdef`) and 1.3.0's own `177849834df1178f`, `cf0ede09101b3c1e`, `32d96010c5f11d22`, `330b51b1fa2c1e31` (at
  `main+0x26629f4`, `0x266ca6b`, `0x266da5c`, `0x26be377`). They are the tables' last rows (`ps_main` 125 to 127, `vs_main` 28,
  tagged `main@v196608`), so 1.0.0's rows keep their package indices, and [`shader_optional.tsv`](shader_optional.tsv) names the 8 so
  that a dump of one build, which lacks the other's 4, passes. The new vertex shader adds two rows to `shader_pairs.tsv`, one
  for each cover.
- Made on a PC with `shader_split.py` and `DM_GAME=0100670014482000`, `J=4`, `DM_OODLE_OOZ` set and `DM_SPLIT_FILES`, RomFS and
  `main` as comma-separated lists, 1.0.0 first: the base `.nup`'s RomFS and `main`, then 1.3.0's RomFS (the update's patch
  applied over the base; the 13 changed files checked block by block against the update's own hash level) and its `main`. A split of 1.3.0
  alone is the 20,577 above; the four tables of the union are the profile's, byte for byte.
- Targeted split (`DM_SPLIT_TARGETED=1`, [`shader_files.tsv`](shader_files.tsv) from a full split with `DM_SPLIT_FILES`): 22 of
  the 106 RomFS files (the 22 forges with shaders), 56.8 s and 61.0 s in two runs, against 81.3 s for the full split, on a PC
  with 4 workers (`J=4`); those are 1.0.0's. The four tables of both splits are the profile's, byte for byte. With the union
  tables, a targeted split of 1.0.0 alone (22 of 106 files) and one of 1.3.0 alone (22 of 110) each match the profile less the 4
  shaders of the other build; `shader_files.tsv` lists the 22 forges for 1.0.0 and again with the `v196608/` tag for 1.3.0.
- Every forge shader is one stage: the split pairs each vertex shader with the pixel cover (with #2036,
  `SINGLE_STAGE` takes the Scimitar labels), so every vertex shader is padded for any pixel shader. Without that, a draw whose
  pixel shader reads an input its vertex shader does not write fails its pipeline on Android.
- Five entries in three forges (`DataNX`, `DataNX_Venezia`, `DataNX_Wetlands`) hold streams the ooz worker fails on (33 or
  more Oodle entropy arrays, more than its 32-slot array: issue #2013). They hold no NVN shader, so the map is complete.

## Collection menu

On Qualcomm `676.53` a cold pipeline cache skips the menu's one-shot compute dispatch `2405a4193559eaec` while its pipeline
compiles in the background, which leaves the menu black. `DM_VK_CS_WARM` is recommended on Qualcomm (`driver.id=8`) to prepare
compute pipelines before play. The library has seven compute shaders, at most about 42 MB on older Qualcomm drivers.
With the recommendation the menu drew right on all three Qualcomm starts of 2026-12-10, each from a fresh cache.

## Memory

- The NPDM declares no system resource (`sys_resource 0x0`), so `IsVirtualAddressMemoryEnabled` is false and the guest gets the
  4 GB block of the other games without virtual address memory (`mem_reserve 0x100000000`): a 256 MB alias region
  (`mem_alias 0x10000000`), a 256 MB stack region (`mem_stack 0x10000000`) and a 3.25 GB heap region.
- `app_pool 0xCD500000` is the standard 3285 MiB application pool of a 4 GB Switch. `nninitStartup` sets a heap of the pool
  minus the used memory, and the game maps it as it touches it: the log has `[mem] heap 3.13 GB (heap region 3.25 GB)`
  (3285 − 80 MiB).
- `mem_used 0x5000000` (80 MiB): the rewritten `main` and `sdk` take 74.8 MiB (`module arena … +0x4acc000`), so the heap and
  the modules fit in the pool.
- Measured in the 30-minute runs (16 `dumpsys meminfo` samples, about every 2 minutes): the whole process peaked at 3.12 GiB
  total PSS on Turnip `27.0.0-R2` (Graphics 2.11 GiB) and 3.13 GiB on the Qualcomm driver (Graphics 1.79 GiB). The total was
  level at the end on Turnip; on Qualcomm the last sample was the peak.

## Found on this game

- The occlusion culling pixel shader `f17624f1613d0321` writes visibility flags into three rotating 16 KiB R32UI storage
  texel buffers at offsets 40, 16 and 56 (mod 64). Without a view the floors and walls were culled. Two default gates fix it
  (#2062 and #2035, not on dev yet; the profile takes `baseline 3` when they land): the views at the device's own alignment (`DM_VK_TBUF_ALIGN`; Turnip takes one texel, so the
  views bind in place) and, where the device still refuses the offset (Qualcomm's driver: 64 bytes), the aligned shadow
  buffers (`DM_VK_TBUF_STORAGE_SHADOW`); the reference notes for both come with #2062 and #2035.
- The shaders are in `.forge` archives; the reference note on the format comes with #2036.
- The collection's menu starts each game as another program: [Starting another program of the application](../../../peanuts-docs/reference/services.md#starting-another-program-of-the-application).

## Open

- Dependencies not on dev yet: #2062 and #2035 (texel buffer views at the device's alignment and the aligned shadow; without
  them floors and walls are culled wrong), #2036 (the Scimitar `.forge` reader that Prepare uses to make the shader tables),
  #2037 (a BindProgram record keeps its own copy of the program; fixes a replay crash seen in Brotherhood), #2126 (the guard
  for command handles that name no record) and #2127 (swapchain recovery after repeated acquire timeouts). The 30-minute
  Qualcomm runs with #2126 and #2127 had no crash and no stall.
- `baseline` is 1 (`DM_VK_IMG_DECL_REMAKE`, dev's newest gate; dev's `game.py` refuses a higher one). It becomes 3 in a rebase
  once #2062 and #2035 land. The runs of 2026-12-10 had 3.
- No run of the profile's head: the runs are of a test build on an earlier dev.
- Game speed was not measured at any cap on 1.3.0 or on the build of the 30-minute runs. Game owned (the game's own 30 fps) was
  not measured at all. The caps below 60 were not measured in play; 45, 40 and 20 were not measured on Qualcomm.
- The worker cap's CPU saving is not measured on 1.3.0, and 1.3.0's worker threads were not counted.
- Base 1.0.0 alone was not run on the build of the 30-minute runs.
- The runs stayed in Florence, near the save's place.
- The shared fix for the black menu (wait once for the missing pipeline instead of skipping a one-shot dispatch) is core fix
  request #2145; the `DM_VK_CS_WARM` rows go when it lands.
- The smoke route (`smoke.tsv`) stops at the collection's game list. `scripts/regress.py` runs it on the Mac host, which has
  no `ExecuteProgram` launcher (`hle_oe.c`: the call is logged and the game carries on), and the texel buffer views and
  shadows are in the Android replay only. So neither the program hand-off nor the culling fix is covered by the route.
- Member tiles from a direct NSP/XCI import are #2120 (open), with #2142 for their save.
