# SD GUNDAM BATTLE ALLIANCE (`01002BE016054000`)

Update 1.0.1 (v65536) over the base game 1.0.0 (v0), SDK 13.3.5. Bandai Namco / Artdink, Unreal Engine 4 (project `Gus`), NVN, CRIWARE sound through one 6-channel AudioOut. Modules `main`, `subsdk0` (NintendoSDK_movie, VP9 movies) and `sdk`. No add-on content in the dump this profile was made from. No companion.

## Status

**Current: plays on an AYN Thor at 60 fps on Turnip 27.0.0-R2 and on Qualcomm's own driver.** The test app built at `555b9022` on `dev` `ba7e3151` (the logs' host commit `555b9022cb11`, Vulkan chain `cbe3ef255d8a`). Every run started from a fresh pipeline cache and a new save, with every default gate on (no `[gate]` line):

- **Turnip 27.0.0-R2, one session of 16.6 minutes** (998 s), with the pack the phone's own Prepare made (below): the smoke route's keys to the Break Out canyon, then the first two missions played by hand, without a pause. 55,483 frames on screen: 59.1 fps median, frame time p50 16.91 ms and p95 19.8 ms (medians of the 300-frame windows), 844 frames dropped (1.5 %). Footprint 2.55 GiB at its peak, PSS (`dumpsys meminfo`, every 2 minutes) 2.32 GB at 2 minutes, 3.12 GB at its peak (10 minutes), 3.09 GB at the end. Frames over 0.3 s, each a load: the startup (1.64 s and 0.81 s), after the opening movie (0.51 s), after a save between the missions (0.50 s) and after a later movie (0.30 s). Still running when stopped by hand.
- **Turnip 27.0.0-R2, the smoke route, 600 s,** with the pack made on a PC: the route from a new save into the Break Out mission, then the mission's first minutes. 32,381 frames: 59.1 fps median, frame time p50 16.91 ms and p95 19.5 ms, 601 frames dropped (1.9 %). Footprint 2.39 GiB at its peak, PSS 2.88 GB. The first start prepares the shaders before the first frame (8,488 programs in 44.6 s). Frames over 0.3 s: two in the startup load (1.67 s and 0.87 s) and the load after the opening movie (0.49 s).
- **Qualcomm's driver (676.53, Vulkan 1.3.128), the smoke route, 468 s,** with the PC's pack (stopped by hand in the mission): 27,285 frames: 59.1 fps median, frame time p50 16.89 ms and p95 19.3 ms, 763 frames dropped (2.8 %). Footprint 1.39 GiB at its peak, PSS 1.92 GB. The app leaves out the shader preparation on this driver version (`DM_VK_PREWARM=0`), so the first frame comes at 5 s. Frames over 0.3 s: two in the startup load (1.22 s and 0.56 s), one at the logos while pipelines were made (0.34 s) and the load after the opening movie (0.48 s).

In each: no crash, no `[RED]` line, no device lost and no Vulkan error, the mission's screenshots drawn right; 6 or 7 audio underruns (100 to 110 ms in all) while the game starts, none after.

**Frame rate:** the game's own pacing (Game owned): 60 fps at interval 1, which it holds, so the profile offers no cap. Game speed was not measured.

**Prepare on the phone:** the test app's Build, from the base game's `.xci` and the 1.0.1 `.nsp` on the SD card, took 18 min 54 s to Ready: the import 9 min 33 s (14 GB, 24.5 MB/s), the code 2 min 33 s, the targeted split 50 s (29 of 107 RomFS files, 773 of the paks' 221,695 members; its tables the profile's byte for byte), the shaders 5 min 18 s on 4 workers. The first shader pass stops on the 5 pixel shaders with more than 64 bindings (below); the app then takes Try anyway by itself, and the build ends with "ready to play. 5 of its 29,055 shaders could not be made, so some effects may not show". The library it wrote is the PC pack's (29,050 shaders, 55,844 modules, inputs `c0a5da0def00`), and the 16.6-minute session above played from it. None of the 5 shaders shows in any run's log.

## Tested on

The test app (`-PnxApp=peanuts -PnxAppId=peanutstest -PnxGames=01002BE016054000`, `peanuts-native-0.2.1-dev`, with the on-device packer) built at `555b9022` on `dev` `ba7e3151`; the packs made at the same commit on a PC (x86-64 Linux) from the `.nup` of the base game and 1.0.1, and by the phone's Prepare (Status). The tables of this profile, remade with the same tools, are the pack's byte for byte, and its shader inputs digest is the same (`c0a5da0def00`).

| Device | Driver | Build | Result |
|---|---|---|---|
| AYN Thor (Snapdragon 8 Gen 2, Adreno 740, 11.0 GiB, Android 13) | Turnip 27.0.0-R2 (Mesa 27.0.0-devel `2648b2059f`, version 0x6863063, Vulkan 1.4.367) | `555b9022cb11` | see Status |
| | Qualcomm 676.53 (build `69e13475cb`, version 0x802a4035, Vulkan 1.3.128) | `555b9022cb11` | see Status |

The rewrite needs nothing of this game's own: the engine-wide Unreal rules found the allocator (`FMallocBinned3`, the UE 4.26 / 4.27 slot layout, constructor `main+0xfbeb24`, called at `main+0xf5b8dc`), the engine region (`main+0xf5b178`) and the console variables `t.MaxFPS`, `rhi.SyncInterval` and `r.Streaming.PoolSize`, and the `sdk` got the function-matched node area and region alignment cuts.

## Builds

| Version | Module | Build ID |
|---|---|---|
| 1.0.1 (v65536) | `main` | `0b9f1b331a7d6e73bdacc80200e272e5` |
| | `subsdk0` | `d0f13015e5badf2243d60a2bc9b978dd` |
| | `sdk` | `3644a6760469451cabc99f00c540acc2` |

The display version is the update's control data's. The profile covers 1.0.1 only (`android_builds v65536`, `shader_versions v65536`); later updates (the game reached 1.40) need their own build rows and tables. A player with 1.40, or with the base game alone, sees that version's card marked Untested and Build off ("Untested game version"); Build anyway, under More ways, tries it after a question. Seen on the phone with the base game alone; no 1.40 dump was at hand.

## Memory

The layout is the survey's guess: a 64 GB alias region (`mem_reserve 0x1028000000`, `mem_alias 0x1000000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`), as CRISIS CORE –FINAL FANTASY VII– REUNION (Unreal Engine 4.27, SDK 13.3.0); address space only on Android. The NPDM declares 80 MB of system resource (`sys_resource 0x5000000`). Measured in the runs above: the Unreal heap (the host's allocator) up to 0.5 GB, the alias region mapped up to 0.52 GB, the app's footprint 2.55 GiB at its peak on Turnip and 1.39 GiB on Qualcomm's driver.

## Files and shaders

- RomFS of 1.0.1: 107 files, 13.68 GB: 100 version 11 paks under `Gus/Content/Paks/`, every index AES-encrypted with the key in `main`, the files Oodle Kraken in 256 KB blocks; two of them are the update's patch paks (`pakchunk0-Switch_0_P.pak`, `pakchunk6-Switch_0_P.pak`). No IoStore container and no shader code archive: every material keeps its shaders in its own cooked package, and the engine's global shaders are in `Engine/GlobalShaderCache-SF_GLSL_SWITCH.bin`, as on OCTOPATH TRAVELER II (`shader_split.py` `ue_legacy_jobs`).
- 29,055 unique shaders: 8,488 vertex, 19,825 pixel, 694 compute, 48 geometry (game 26,002, global 1,554, engine 1,499). Every vertex shader is paired with one pixel shader cover (`separable_pairs`). 29,050 translate and pass `spirv-val` (Vulkan 1.3); 5 pixel shaders have more than 64 bindings in one stage.
- 42 pixel shaders are first found in the patch paks, which the split reads only with the deletion-record fix of pull request [#1264](https://github.com/igawa6/peanuts-native/pull/1264) (the patch paks list 3 and 11 files that 1.0.1 deletes).
- **How the tables were made:** on a PC (x86-64 Linux) with the open-source ooz decoder (`DM_OODLE_OOZ`) in place of the game's own Oodle, reading the `.nup` in place. Some of this game's Kraken blocks hold more than 32 entropy arrays, which ooz decodes with `dm/third_party/ooz/ooz-multiarrays.patch` (#2370); the first split decoded 262,841 Kraken streams with no failure. The phone's Prepare decodes with the same ooz worker.
- **Fast Prepare:** `shader_files.tsv` names the 29 of 107 RomFS files that hold shaders. At `555b9022`, on the PC (16 jobs), a full split with `DM_SPLIT_FILES` took 543 s and a targeted one (`DM_SPLIT_TARGETED=1`, which read 773 of the paks' 221,695 members) 16 s; both wrote this profile's `shader_map.tsv`, `shader_facts.tsv`, `shader_pairs.tsv` and `pso_pairs.tsv` byte for byte.

## Open

- A session of 30 minutes or more at this commit, and the headquarters after the missions.
- Game speed; the missions after the second, co-op and the online modes.
- Update 1.40 (no dump at hand): its build rows and shader tables.
- A second start (a warm pipeline cache), and a run killed by Android and resumed.
- The touchscreen, the other languages, the Mac and iPhone.
