<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->
# SD GUNDAM BATTLE ALLIANCE (`01002BE016054000`)

Update 1.0.1 (v65536) over the base game 1.0.0 (v0), SDK 13.3.5. Bandai Namco / Artdink, Unreal Engine 4 (project `Gus`), NVN, CRIWARE sound through one 6-channel AudioOut. Modules `main`, `subsdk0` (NintendoSDK_movie, VP9 movies) and `sdk`. No add-on content in the dump this profile was made from. No companion.

## Status

**Current: plays on an AYN Thor (Turnip) at 60 fps.** From a new save, played by hand: the logos, the first-start brightness screen, the opening movie, the title and the privacy policy, a new game, the first mission (the Break Out) with its story scenes and movies, and the headquarters after it. No visual problem was seen, no crash, and no `[RED]` line besides the `not yet on Android` statistics counters. The game saved as it went (nine commits), and it paused and resumed six times (the app sent to the background and back).

**Frame rate:** the game's own pacing (Game owned): 60 fps at interval 1, which it holds, so the profile offers no cap. Over 134,057 frames on screen: 59.7 fps median of the 5-second windows (5th percentile 58.9; the 13 below 55 hold a load, single frames of 0.3 to 1.4 s, or a pause and resume), frame time p50 16.77 ms, 112 frames dropped (0.08 %), GPU busy 6.1 ms p50 (9.3 ms the busiest window), up to 719 draws a frame in the mission. Game speed was not measured.

## Tested on

The test app (`-PnxApp=peanuts -PnxAppId=peanutstest -PnxGames=01002BE016054000`) built from Peanuts Native 0.1.9 (commit `eb40bc6b`, shader chain `f36b2a1bcf19`, Vulkan chain `c1eff1d2d8c1`), the pack made on a PC (x86-64 Linux) from the `.nup` of the base game and 1.0.1. The run's build IDs are the `build` row's (`PN_BUILD_ID` `0B9F1B33…`). The tables of this profile, remade with the `dev` tools, are the run's byte for byte, and its shader inputs digest is the same (`c0a5da0def00`).

| Device | Driver | Readiness | Result |
|---|---|---|---|
| AYN Thor (Snapdragon 8 Gen 2, Adreno 740, 11.0 GiB, Android 13) | Turnip Balemuni Apex v2 Ultimate (Mesa 26.3.0-devel, `b9a2bf3`; driver version 0x6802063; Vulkan 1.4.359) | passes | a new save played by hand through the first mission to the headquarters: about 37 minutes in the foreground (134,057 frames) in a 94-minute session with six pauses; 59.7 fps median, frame time p50 16.77 ms, 0.08 % of frames dropped, footprint 1.37 GiB peak (1.09 GiB median), no crash |

The rewrite needs nothing of this game's own: the engine-wide Unreal rules found the allocator (`FMallocBinned3`, the UE 4.26 / 4.27 slot layout, constructor `main+0xfbeb24`, called at `main+0xf5b8dc`), the engine region (`main+0xf5b178`) and the console variables `t.MaxFPS`, `rhi.SyncInterval` and `r.Streaming.PoolSize`, and the `sdk` got the function-matched node area and region alignment cuts.

## Builds

| Version | Module | Build ID |
|---|---|---|
| 1.0.1 (v65536) | `main` | `0b9f1b331a7d6e73bdacc80200e272e5` |
| | `subsdk0` | `d0f13015e5badf2243d60a2bc9b978dd` |
| | `sdk` | `3644a6760469451cabc99f00c540acc2` |

The display version is the update's control data's. The profile covers 1.0.1 only (`android_builds v65536`, `shader_versions v65536`); later updates (the game reached 1.40) need their own build rows and tables.

## Memory

The layout is the survey's guess: a 64 GB alias region (`mem_reserve 0x1028000000`, `mem_alias 0x1000000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`), as CRISIS CORE –FINAL FANTASY VII– REUNION (Unreal Engine 4.27, SDK 13.3.0); address space only on Android. The NPDM declares 80 MB of system resource (`sys_resource 0x5000000`). Measured in the run above, through the first mission: the Unreal heap (the host's allocator) up to 0.5 GB, the alias region mapped up to +1.50 GB, the app's footprint 1.37 GiB at its peak.

## Files and shaders

- RomFS of 1.0.1: 107 files, 13.68 GB: 100 version 11 paks under `Gus/Content/Paks/`, every index AES-encrypted with the key in `main`, the files Oodle Kraken in 256 KB blocks; two of them are the update's patch paks (`pakchunk0-Switch_0_P.pak`, `pakchunk6-Switch_0_P.pak`). No IoStore container and no shader code archive: every material keeps its shaders in its own cooked package, and the engine's global shaders are in `Engine/GlobalShaderCache-SF_GLSL_SWITCH.bin`, as on OCTOPATH TRAVELER II (`shader_split.py` `ue_legacy_jobs`).
- 29,055 unique shaders: 8,488 vertex, 19,825 pixel, 694 compute, 48 geometry (game 26,002, global 1,554, engine 1,499). Every vertex shader is paired with one pixel shader cover (`separable_pairs`). 29,050 translate and pass `spirv-val` (Vulkan 1.3); 5 pixel shaders have more than 64 bindings in one stage.
- 42 pixel shaders are first found in the patch paks, which the split reads only with the deletion-record fix of pull request [#1264](https://github.com/igawa6/peanuts-native/pull/1264) (the patch paks list 3 and 11 files that 1.0.1 deletes).
- **How the tables were made:** on a PC with the open-source ooz decoder (`DM_OODLE_OOZ`) in place of the game's own Oodle, on x86-64 Linux, reading the `.nup` in place. It needs a fix of its own to decode this game (a Kraken block with more than 32 entropy arrays overflowed the worker; the patch is in [#1264](https://github.com/igawa6/peanuts-native/pull/1264)'s description), after which 262,841 Kraken streams decoded with no failure and two splits gave the same tables. The phone's Prepare decodes with the game's own Oodle and needs no such fix.
- **Fast Prepare:** `shader_files.tsv` names the 29 of 107 RomFS files that hold shaders. A full split with `DM_SPLIT_FILES` took 397 s and a targeted one (`DM_SPLIT_TARGETED=1`) 266 s on the PC (16 jobs, with another job running), and their `shader_map.tsv`, `shader_facts.tsv`, `shader_pairs.tsv` and `pso_pairs.tsv` match byte for byte.

## Open

- Qualcomm's own driver; Turnip 27.0.0-R2.
- Game speed; the missions after the first, co-op and the online modes.
- A second start (a warm pipeline cache), and a run killed by Android and resumed.
- The touchscreen, the other languages, the Mac and iPhone.
