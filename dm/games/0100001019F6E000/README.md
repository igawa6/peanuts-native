# Horizon Chase 2 (`0100001019F6E000`)

Update 1.6.9 (v524288; the update package holds the full RomFS), SDK 14.3.1. Aquiris, published by Epic Games: Unreal Engine 4 (4.26 / 4.27 by its pak and config layout; `main` has no version string; `SF_GLSL_SWITCH_MOBILE` shaders), NVN, FMOD sound (`Master.bank`), one MP4 intro movie. Modules `main`, `subsdk0` (NintendoSDK_movie, which `main` imports from) and `sdk`. Five NROs in `nro/`, loaded through `nn::ro`: the Epic Online Services SDK (refused by the host, as for every game) and four KITT modules (rewritten with the pack).

## Status

**Plays on Android with Turnip: the title, menus and World Tour races (Florida, Saint Augustine; Vermont, Sunset at the Lake, Autumn Roads and Downtown Jam) draw right; every cap from 20 to 120 holds its frame rate (table below).** Made on a Windows PC on 2026-12-02 from the survey (`dm/games/profile_guess.py`). Boot to the title in about 20 s, no crash at the old 2.7 s point (the online subsystem cut works), the game plays offline (the Epic Online Services platform is refused; no sign-in asked), 0 shaders missing. A new game starts at the game's End-User License Agreement. The system driver draws the same picture; it crashed in both of its races on 2026-12-02, and a later run raced about 5 min with no crash (see Open).

Frame-rate caps on the Retroid Pocket Nova with Turnip T30, in a race, with the rows as shipped (2026-12-02 and 2026-12-03). Frame times are the medians of the host's 300-frame timing blocks and the slowest frame in the window. Game speed is the HUD race clock against the wall clock over about 35 s. The race clock shows about 0.96 of real time in every mode, Game owned included. Two public recordings from Nintendo Switch hardware show the same ratio (0.961), so this is how the game works, not a fault of the port. The caps do not change the game speed, so the column also gives it against Game owned. 20 to 45: live cap switches; 60: the cold start of that launch; 90 and 120: cold starts of their own:

| Cap | fps | Median / slowest frame | Game speed (against Game owned) | Run |
|---|---|---|---|---|
| 20 | 20.0 | 50.10 / 51.8 ms | 0.963 (1.001) | live switch, Fit |
| 30 | 29.9 | 33.40 / 43.6 ms | 0.962 (1.000) | live switch, Fit |
| 40 | 39.8 | 25.03 / 34.1 ms | 0.963 (1.001) | live switch, Fit |
| 45 | 44.8 | 22.22 / 34.3 ms | 0.962 (1.000) | live switch, Fit |
| 60 (default) | 59.7 | 16.70 / 24.8 ms | 0.961 (0.999) | cold start, Fit |
| 90 | 89.2 | 11.11 / 33.1 ms | 0.959 (0.997) | cold start, Full screen and Fill, panel at 119.7 Hz |
| 120 | 118.2-118.5 | 8.35 / 29.4-37.6 ms | 0.958 (0.996) | 3 cold starts, Full screen and Fill, panel at 119.7 Hz, 164 s of racing each (the race stutter below) |
| 120, Race stutter fix on | 118.7 | 8.35 / 17.8-18.0 ms | 0.958 (0.996) | 2 cold starts, as the row above |
| Game owned | 29.9 | 33.34 / 41.7 ms | 0.962 (1) | cold start, Fit |

The live switches ran on 2026-12-02 with the three rows set by an environment override. From the switch to 30 on, the panel stayed at 59.9 Hz in that run (see Open), so the 30, 40 and 45 rows and the game speed at 90 and 120 give the game's own rate. How 30, 40 and 45 look on a 120 Hz panel was not measured; the on-screen cadence was measured at 60, 90 and 120.

## Tested on

Retroid Pocket Nova (Qualcomm QCS8550, Adreno 740, 8 GB, Android 13):

| Driver | Where | Frame rate | GPU p50 | PSS |
|---|---|---|---|---|
| Turnip T30 (PurpleVK 26.3.0-devel git-62ac221a33, driver version 0x6802063) | races, every cap (above); two 10-minute sessions | as above | 3.1-4.3 ms | peak 2.69 GB (10 min at 120), 2.73 GB (10.6 min at 60, cold pipeline cache), 2.56-2.62 GB (120 with Full screen and Fill, Race stutter fix off; 2.55-2.61 GB with it on) |
| Qualcomm system (Driver Build 69e13475cb, driver version 0x802a4035) | title, first race (2026-12-02, crashed); title, menus and about 5 min of a 3-lap race on Vermont › Downtown Jam at 60 from an empty pipeline cache (2026-12-03, no crash) | 59.5-59.7 fps; 59.4-60.0 fps | 6.3-7.8 ms; 5.7-11.6 ms | 2.26 GB before the crash (VmHWM 1.73 GB), 1.83 GB at the title; 2.25-2.28 GB (VmHWM 1.72 GB) |

The two 10-minute sessions (2026-12-02) ran before the `rhi.SyncSlackMS` row was dropped and before the Full screen option; the 120 runs with Full screen and Fill ran on 2026-12-03 with the frame-rate rows and the game code as shipped.

## Builds

| Version | Build | `main` build ID | Shaders |
|---|---|---|---|
| 1.6.9 (`v524288`) | update | `e13f632fc2a66eebf39cb8e1a57fa417` | the tables are this version's |

## Open

- System driver (blocks every system-driver number, also for the frame-rate caps and Fill): two of two races crashed, after about 14 s and about 95 s of racing, both in the same function called from `main+0x2779ab8` on the render thread (a loop that releases reference-counted objects from an inline array whose data pointer is corrupt), both with the same bad pointer `0x100000004`: `CRASH sig=11 addr=0x100000004 pc=main+0x2773948`, and `CRASH sig=11 addr=0xfffffff4 pc=libc.so+0x44034` called from `main+0x27739a8` with x19 `0x100000004`. Every race run with Turnip T30 in these tests ended without a crash. Cause not found. A later run (2026-12-03, a newer host on `dev` and the pack and APK of this profile as committed, World Tour › Vermont › Downtown Jam, from an empty pipeline cache) raced about 5 min (lap 3 of 3) with no crash and 0 `CRASH` or `FATAL` lines; whether the crash depends on the track, the host change or timing is not known.
- Settings panel after a few minutes in the menus (a texture eviction that re-uploads GPU-written textures from stale memory would show the menu through it): the Settings panel of the race's pause menu drew right about 6 min after the start (Turnip); the main menu's Settings after a long stay not looked at.
- Race effects: speed lines, sparks and the wheel spray drew right in the first race with 0 `[RED]` texel-buffer lines in every launch (Florida and Vermont); not inspected frame by frame.
- Later tracks: races run on Florida (Saint Augustine) and Vermont (Sunset at the Lake, Autumn Roads, Downtown Jam) only; Tournament and other modes not looked at.
- The first seconds after the start of World Tour > United States > Vermont > Autumn Roads (GPU particle simulations in compute shaders): seen right on the Nova with Turnip T30 (2026-12-03); not looked at with the system driver.
- Shader stutter on a cold cache: a 10.6-minute session at 60 from an empty pipeline cache (Turnip T30) made 428 pipelines, 13 of them on the frame path; its slowest race frame was 49 ms against about 30 ms warm. Pipeline keys from an empty cache were recorded for both drivers on 2026-12-03 with one host build (startup, menus and a race on Vermont › Downtown Jam at 60): Turnip T30 410 pipelines, the system driver 342.
- Frame rate: a frame limit of 20 to 120 fps, 60 by default, Game owned (the game's own 30) as a choice. Reviewed memory rows for main 1.6.9 hold `t.MaxFPS` at the cap and `rhi.SyncInterval` at 1 (60 / cap below 60), and set `r.GTSyncType` 1 (Unreal's frame-offset pacer waits on a 60 Hz interval; without that row 120 stopped at about 82 fps on the Nova). A fourth row for `rhi.SyncSlackMS` changed no cap's frame rate or game speed from 20 to 120 and is not shipped. Measured with Turnip T30 only (Status). At 90 a 120 Hz panel shows the frames for one and two refreshes in turn (about 66 % and 34 %), so 90 looks uneven. After a live change of the cap from 30 back to 120 in the in-game panel, the panel stayed at 60 Hz (59.87 Hz) for the minute watched: the game ran about 118 fps and the screen showed at most 60 (a host or launcher matter, cause not found); a start with the cap at 120 gets a 120 Hz panel.
- Race stutter at 120 fps: Game settings › Game options › **Race stutter fix** (off by default; applies at the next start) passes `DM_VK_PLACE_SHADER_POOLS=1`, which places the game's shader-code pools for their address again and so turns the [file-backed pools](../../../docs/reference/memory.md#pools-the-gpu-never-reads-cost-zram-android)' shader kind off (on by default only on a phone with less than 9 GiB of RAM). On the Retroid Pocket Nova (8 GB, Turnip T30, 2026-12-03), at 120 with Full screen and Fill, cold starts, the same 164 s of racing on World Tour › Vermont › Sunset at the Lake each:

  | Run | Stutter clusters / min | Frames held 4+ refreshes / min | Frames > 25 ms / min (present trace) | fps (median) | PSS peak |
  |---|---|---|---|---|---|
  | Option off (3 runs) | 3.7-5.8 | 1.1-3.0 | 13.5-17.2 | 118.2-118.5 | 2.56-2.62 GB |
  | `DM_MEM_FILEBACK=0` | 0 | 0 | 1.1 | 118.7 | 2.60 GB |
  | Race stutter fix on (2 runs) | 0 | 0 | 0.0 | 118.7 | 2.55-2.61 GB |

  With the option off, 98-100 % of the race's 20-50 ms frames came with a file-backed pool placement or a burst of major page faults; with the option there were none, the panel stayed at 119.7 Hz and the [RED] lines were the same 14. Two measured runs with the switch on (the first set by an environment override, the second passed by the launcher): 0 stutter clusters a minute in both, and no memory difference seen against the option off; a hand test on the Nova passed (2026-12-03). Measured on one 8 GB phone only; not measured on a phone with 9 GB or more, where file-backed pools are off by default and no benefit is expected. So the option ships off; whether it should be on by default is left open. The host's note says a picture that differs with this switch is the check for a shader reading data in such a pool; none seen in this race.
- Memory keys are the survey's guess (not checked by a heap run); PSS peaks are in Tested on (no heap high-water measured).
- Screen shape: Game settings › Game options › **Full screen** (off by default; applies at the next start; its setting is still `DM_HC2_WIDESCREEN`) and Display › Fill together give the game the screen's shape at height 1080 (4:3: 1440x1080). With Full screen on, [`patches.py`](patches.py) and the option's three code words (`option_patch`) make the game's `nn::oe::GetDefaultDisplayResolution` import stub answer 1920x1080 itself, which the Fill row (`aspect_plan`) rewrites; with Fit the picture is 16:9 as before. With Full screen off the stub calls the host as shipped; Fill then still starts, but the game keeps its 16:9 size and the picture is squeezed to the screen's shape (inferred from the present code, not seen). Fill with Full screen on was seen right on the Nova's 4:3 screen with Turnip T30 (2026-12-03: title, menus, World Tour map, car select, race HUD, pause, Settings), so the row is no longer marked untested; other screen shapes not seen; the third track card of a track list sits under the right-hand panel at 4:3 (cosmetic). Fill needs a pack prepared with this profile: an older pack fails the row's expected-word check and the start stops.
- Handheld (Console mode): with Full screen on, the stub answers 1920x1080 in both modes, so Handheld draws 1080p (with the game's handheld device profile, inferred) and is no lighter on the GPU than Docked. With Full screen off the host answers 1280x720 in Handheld, as before.
- Prepare on a phone from the game files (no pack made on a PC) not tried: every device run here used a pack prepared on the PC.

## Files and shaders

- One pak, `HorizonChase2/Content/Paks/HorizonChase2-Switch.pak` (2.27 GB, version 11, index not encrypted).
- The shaders are in two shader code archives inside it, `ShaderArchive-Global-SF_GLSL_SWITCH_MOBILE.ushaderbytecode` (588 shaders) and `ShaderArchive-HorizonChase2-SF_GLSL_SWITCH_MOBILE.ushaderbytecode` (2,836), each shader LZ4-compressed, so `uepak.py` decodes them without the game's Oodle (`shader_groups ShaderArchive-Global-=global ShaderArchive-=game`).
- **How the tables were made:** on a Windows PC, `shader_split.py` with `DM_UE_DECODE` on the update's RomFS and `main` read from the `.nup`, `J=8`: 3,313 shaders (compute 158, pixel 2,115, vertex 1,040; game 2,715, global 585, other 13), about 15 s. Run again with the current `shader_split.py` (2026-12-03): the four tables are the same, byte for byte.
- **Fast Prepare:** `shader_files.tsv` lists the two RomFS files the full split found shaders in (the KITT NROs; the Unreal archives are read from the decoded `ue_shaders` folder, not from a RomFS file). Full split with `DM_SPLIT_FILES` 17.0 s, targeted split with `DM_SPLIT_TARGETED=1` 1.6 s, both with the archives already decoded; the targeted split's four tables are the full split's, byte for byte.

## Memory

The survey's guess for Unreal 4 (as [LEGO 2K Drive](../0100739018020000/README.md)): `mem_reserve 0x1028000000`, `mem_alias 0x1000000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`; the NPDM declares 80 MB of system resource (`sys_resource 0x5000000`). Not checked by a heap run.

## Found on this game

- **Wheel spray drawn as noise (`sparse_plain_all on`).** In the first race the dust and grass spray behind the wheels drew as black and cream (or grey and cyan) noise on both drivers. The game streams uncompressed `SPARSE` textures in plain pools (for example a 128x512 and a 1024x256 texture of format 0x1, a 256x256 of format 0x29), which the default tracking (block-compressed formats only) fills once at first use. With `sparse_plain_all on` they are tracked (log: `sparse-flagged texture serial … in a plain pool … tracked`) and the spray is soft and translucent. A/B on the Nova with Turnip T30, same route and the same frame, contrast between neighbouring pixels in the spray band: off 7.08 (3.8 % dark pixels), on 0.58 (0 %), a frame with no spray 0.33. `DM_VK_SPARSE_PLAIN_ALL=0` turns it off.

- **Online subsystem fallback (cut, not yet seen on this host).** The host refuses the Epic Online Services SDK, so Unreal's default online subsystem is not made, and `LoadDefaultSubsystem` falls back to the subsystem named `NULL`, which this game does not link: the caller then loads through a null pointer at `main+0x14f71dc` (seen about 2.7 s after the start in an earlier port of this game). [`patches.py`](patches.py) (build `e13f632f…`) makes the fallback name `Switch` (Unreal's `FOnlineSubsystemSwitch`, which the game links) with three words at `main+0x1195798`; the original words were checked against the original `main` by disassembly.
