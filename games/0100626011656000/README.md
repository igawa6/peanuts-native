<!-- new profile (not in Banana Native), provisional -->
# The Outer Worlds (`0100626011656000`)
<!-- games table row: build=1.0.5 (provisional; plays on Android with Turnip, Qualcomm's driver with push descriptors off) | sdk=8.3.3 | engine=Unreal Engine 4 (Obsidian), Wwise | comment=PEANUTS: Peanuts-only profile, provisional -->

Update `v327680` (display version 1.0.5) with both story add-ons, Peril on Gorgon (`0100626011657001`) and Murder on Eridanos (`0100626011657002`), Nintendo SDK 8.3.3, Obsidian's Unreal Engine 4 on NVN (pak version 8), Wwise for the sound and the SDK's movie player (`subsdk0`, H.264) for the cinematics. Make the `.nup` with `nximport_cli nup` from the base game, the update and the two add-ons ([NEW-GAME.md](../../peanuts-docs/development/NEW-GAME.md#1-the-nup)). Modules `main`, `subsdk0` and `sdk`.

## Status

**Provisional.** Plays from a new game through character creation, the opening cinematics and the landing into Emerald Vale with player control, walking and a fight, on Turnip; on Qualcomm's driver with push descriptors off it loads that save and plays. The long runs are of the host build `5b779348` with this profile's tables and pack (shader chain `077302b21a05`), before its frame-rate and graphics rows; two short runs of this branch's head build (`6623a553`), with the rows, confirm them.

- **Turnip, PurpleVK 26.3.0-devel (2026-12-19, handheld, from a fresh pipeline cache):** 27 minutes: the title, a new game (difficulty, subtitles, character creation), the opening cinematic, the landing, then about 15 minutes in Emerald Vale with walking, the camera and a fight; no crash, stopped from the app. Every cap measured (see Frame rate). At the 30 cap: 29.8 fps median, frame time p50 33.55 ms, p95 35.4 ms. Footprint up to 2.88 GB, GPU memory up to 1.27 GB, thermal status 0, SoC peak 71 C. 865 pipelines made in the run.
- **Qualcomm's driver 676.53, push descriptors on (2026-12-19, from a fresh pipeline cache):** the title, a new game and character creation at 29.8 fps; the character's face was drawn with blocky patches of light (right on Turnip); then a `SIGSEGV` in the driver at the first level's load (see Open).
- **Qualcomm's driver 676.53, push descriptors off (`DM_VK_PUSH_DESC=0`, 2026-12-19):** 12 minutes: the title, the Turnip run's save loaded, then 10 minutes in Emerald Vale with walking and the camera swept across Hawthorne's ship; no crash, stopped from the app. At the 30 cap 29.8 fps, GPU busy about 23 ms a frame and replay recording about 25 ms (Turnip: 7 and 11). At the 60 cap 45 to 59 fps while sweeping across the ship (frame time p50 16.7 to 22.7 ms, p95 17.6 to 31.4 ms). Footprint up to 2.24 GB, thermal status 0, SoC peak 75 C.
- **Head build `6623a553`, Turnip (2026-12-19):** 4 minutes from the title to the save in Emerald Vale, walking and the camera; no crash; the launcher shows Turnip as recommended.
- **Head build `6623a553`, Qualcomm's driver (2026-12-19, 30 cap):** 4 minutes, the same route; the profile's row turned push descriptors off (`DM_VK_PUSH_DESC=0 because … the profile's push_desc_qcom_old off`), no crash, 29.8 fps median, SoC peak 64 C. The trees' foliage was drawn broken (see Open).
- **Test build with the engine fixes under Open, Turnip, 20 and 30 caps (2026-12-22):** every opening movie, then Emerald Vale from the landing through the cave: Guard Pelham's conversation with its skill checks, the canisters shot open, slow motion, healing, a fight with marauders, death and continue, the inventory, journal, map and character pages, manual saves and loads. No crash with all the fixes in. Docked at the 20 cap about 9 minutes at 19.9 fps, and shortly at 30 at 29.8 fps (GPU busy p50 11.4 to 12.6 ms): footprint 2.72 GB, SoC peak 71 C.
- All runs: no `not in the shader library` line, no low-memory kill.

## Tested on

- AYN Thor: QCS8550 (Adreno 740), 12 GB, Android 13.
- Turnip: PurpleVK 26.3.0-devel (`git-62ac221a33`, driver ID 18, driver version `0x6802063`), picked in the launcher.
- Qualcomm's driver: Adreno Vulkan driver 676.53, Vulkan 1.3.128 (build `69e13475cb`).

## Builds

| Version | Display | `main` build ID | `subsdk0` build ID | `sdk` build ID |
|---|---|---|---|---|
| `v327680` | 1.0.5 | `761cd556ab357c874d140963278ba6f8` | `87a23da43d5578d6bbfe9051522bc961` | `b540b7722bf411f8d8a41e6c1457b73a` |

The add-ons tested are Peril on Gorgon `v65536` and Murder on Eridanos `v458752`; the title menu shows both as owned. Their stories were not played.

## Frame rate

`fps_target 30`, the Switch rate. The rewriter finds `rhi.SyncInterval` and `t.MaxFPS` by name (`packer/ue_cvar.py`) and the host writes the present interval for the cap, from the launcher or live from the in-game panel ([frame-rate.md](../../peanuts-docs/reference/frame-rate.md)). Unreal steps the game by the time that really passed, so a missed frame does not slow the game. Turnip, handheld, in Emerald Vale (frame times from the host's 300-frame windows; game speed not measured):

| Cap | fps (median) | Frame time p50 / p95 (median of the windows) | GPU busy p50 |
|---|---|---|---|
| 15 | 14.9 | 67.1 / 69.1 ms | 7.1 ms |
| 20 | 19.9 | 50.3 / 52.5 ms | 8.3 ms |
| 30 | 29.8 | 33.6 / 35.1 ms | 6.6 to 7.9 ms |
| 40, 45 | 59.6 (not held) | 16.8 / 17.9 ms | 6.9 to 7.0 ms |
| 60 | 59.6 | 16.7 / 20.1 ms (a fight) | 7.1 ms |

The 60 cap held in the field and in a fight, but warms the phone more than 30. Caps 40 and 45 are not held: `rhi.SyncInterval` takes only whole vsyncs, the host leaves the interval to the game, and the game then runs at interval 1, about 60 fps, and `t.MaxFPS`, 0 in this game, is not written; an engine fix that writes it makes both hold (see Open). The loading screens and the cinematics present at 30 whatever the cap.

## Shaders

- Every shader is in Unreal Engine 4 version 1 shader code archives: `ShaderArchive-Global-GLSL_SWITCH` and `ShaderArchive-Indiana-GLSL_SWITCH` in `pakchunk0`, and each add-on's own (`ShaderArchive-Gorgon-…`, `ShaderArchive-Eridanos-…`) in its pak. The split reads the add-ons' archives too ([An Unreal add-on's own shader code archives](../../peanuts-docs/reference/shaders.md#an-unreal-add-ons-own-shader-code-archives)).
- The version 8 paks name LZ4 `lz4` in lower case ([Unreal pak compression names are compared without case](../../peanuts-docs/reference/shaders.md#unreal-pak-compression-names-are-compared-without-case)).
- 70,484 shaders: 57,175 of the game, 6,741 of Peril on Gorgon, 6,568 of Murder on Eridanos. The targeted split reads none of the RomFS files and gives the same tables byte for byte.
- The Android library: 155,620 modules, every one valid for `spirv-val --target-env vulkan1.3`, 1,489 MB.

## Memory

`mem_reserve 0x1028000000` and `mem_alias 0x1000000000` are the Switch's own 64 GB alias region, the size the other 64 GB Unreal profiles use; a run that played every opening movie reached its end, where the game went back to freed addresses, with no failed reservation; `sys_resource 0x4000000` is the NPDM's 64 MB of system resource, `address_space 39` its. Unreal's FMallocBinned3 constructor is inlined into the function that makes the allocator, so the rewriter leaves the game's own allocator in place ([memory.md](../../peanuts-docs/reference/memory.md)). The runs' footprint peaked at 2.88 GB, with no low-memory kill.

## Open

- **Qualcomm's driver 676.53 with push descriptors on:** `SIGSEGV` reading `0xa8` at `vulkan.adreno.so+0x1ed124`, from a host thread, at the first level's load after the opening cinematic, with descriptor writes one thread at a time (`DM_VK_DESC_LOCK` on, 47,782 writes through the lock); the same address as TRIANGLE STRATEGY's crash ([Push descriptors corrupt deferred UBO updates inside a render pass on Qualcomm's driver](../../peanuts-docs/reference/rendering.md#push-descriptors-corrupt-deferred-ubo-updates-inside-a-render-pass-on-qualcomms-driver-android)). So for this game the lock alone did not stop it. With push descriptors off the level loaded and played 10 minutes with no crash. One run each.
- **Qualcomm's driver draws wrong, so the launcher suggests Turnip:** the character's face in character creation had blocky patches of light, and the trees' foliage in Emerald Vale was broken into blotches with pieces missing. Turnip drew both right. The red light on the rocks by Hawthorne's ship is the game's own: Turnip draws it too.
- **Fixed by engine changes that are not in this profile's pull request**, each run on the AYN Thor in one test build with this profile. Without them the game has these faults:
  - A story movie stays black after one that played to its end, until A is held to skip it ([movies.md](../../peanuts-docs/reference/movies.md)). With the fix all five opening movies play.
  - The first manual save is written with a cut thumbnail, and opening the save or load list after it crashes (2 of 2 tries); the autosaves are not affected. The host's 64 KB alignment leaves no room in the game's 2 MB `malloc` heap ([memory.md](../../peanuts-docs/reference/memory.md)); `DM_ALLOC_BIG_ALIGN=0` avoids it without the fix. With the fix saving, the lists and loading work. A save made before it keeps its cut thumbnail and still crashes the list.
  - Caps 40 and 45 run at about 60 fps (see Frame rate). With the fix they give 39.8 and 44.4 to 44.8 fps.
  - Qualcomm's driver draws the foliage broken and the faces with blocky patches. With the fix both match Turnip.
- The add-ons' stories, anything past the first field and cave of Emerald Vale, and a 60 fps run longer than a few minutes were not tested. No fight was won in the tests: the player was driven through the screen's buttons.
