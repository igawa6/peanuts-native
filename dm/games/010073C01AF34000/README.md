# LEGO Horizon Adventures (`010073C01AF34000`)

Guerrilla / Studio Gobo. **Unreal Engine 5.3.2** (`UnrealEngine-5_3_2` in `main`), SDK 16.2.0, NVN, Wwise sound. Modules `main`, `subsdk0` (NintendoSDK_movie) and `sdk`; the RomFS has no NRO. The NPDM asks for 20 MB of system resource.

## Status

**Plays on Android on Turnip.** The survey (`scripts/build_ipa_from_nsp.py`, `dm/games/profile_guess.py`) wrote the profile from a `.nup` of the base game, the update and both add-ons (`010073C01AF35001`, `010073C01AF35002`). By hand: the memory keys (see [Memory](#memory)) and the frame-rate rows. It has not run on a Mac.

2026-12-03, Lenovo TB520FU, Turnip, handheld (1280x720), a test build of `dev` with the pull requests this profile needs (see [Found on this game](#found-on-this-game)), a fresh pipeline cache: about 19 minutes of play through the village and into the first level, loading zones included, no crash. The log's `[RED]` lines are the counters the Vulkan replay does not keep on Android (`not yet on Android`). The cap was changed while playing, about 2.5 minutes each (`[nvn] timing` lines, the first block after each change left out):

| Cap | Frames | Frame time median | p95 (median of blocks) | Slowest | fps median (min) | Sound: game pace / tempo |
|---|---|---|---|---|---|---|
| 60 | 8,400 | 16.7 ms | 19.0 ms | 923 ms | 59.7 (59.5) | 1.000 / 1.000 |
| 45 | 6,300 | 22.3 ms | 25.2 ms | 129 ms | 44.8 (44.6) | 1.004 / 1.000 |
| 40 | 5,700 | 25.2 ms | 31.4 ms | 422 ms | 39.8 (38.3) | 0.996 / 1.000 |
| 30 | 4,200 | 33.4 ms | 39.1 ms | 169 ms | 29.9 (29.7) | 1.000 / 0.998 |
| 60 again | 8,700 | 16.8 ms | 18.6 ms | 1,266 ms | 59.8 (56.8) | 0.994 / 0.999 |

- The slowest frames (0.4 to 1.3 s) are area loads: the game's GameThread busy and files read, then 64 to 93 new textures uploaded; none made a pipeline.
- Game speed: from the same spot in the village, the left stick held forward for 3.0 s (`DM_CTL` `LUp~3`) at 30 fps and at 60 fps ended at the same place in open ground (the screenshots after each walk match). Unreal steps by the time a frame took, so the speed holds at every cap.
- Memory: the footprint peaked at 3,150 MiB, the Unreal heap at 1.00 GB in use.
- Heat: thermal status 3 (severe) from the first 60 fps part on, headroom 0.86 to 1.31, as in the earlier handheld run.

Earlier sessions on the same tablet and driver (test builds of 2026-11-29 and 2026-11-30, the same profile):

- Docked, 60 fps: 11 minutes of play (38,351 frames on screen, 479 dropped), no `[RED]` line and no crash. Frame rate min / median / max 26.5 / 59.9 / 60.5 over 45 readings; 667 frames over the long-frame mark (the worst 1.3 s); the memory footprint up to 3.0 GB and the Unreal heap up to 0.75 GB. Both add-ons were reported as owned and mounted (`aoc: reporting 2 add-on contents`).
- Handheld (1280x720), 60 fps: about 10 minutes (33,300 frames), no `[RED]` line and no crash, but 3,488 frames dropped and 1,940 long frames, nearly all after about 2.5 minutes, when the tablet's thermal status went to 3 (severe) and stayed with cores capped. The long frames were the replay's recording and GPU time, not new pipelines or uploads. The memory footprint reached 3.1 GB.
- 45 fps, standing still in the village centre for 6 minutes: 44.8 fps median; each frame about 2,700 draws in 76 render passes, GPU busy 7.4 ms of the 22.2 ms period. The heat is CPU work: the game's own threads used about 1.17 cores (GameThread 0.28, RenderThread 0.25, RHIThread 0.17) and did not spin, the host's replay and encoder about 0.3 core each.

## Tested on

- Lenovo TB520FU (Snapdragon SM8650, 16 GB, Android 17), Turnip (Mr Purple T30-toasted). The pack was built on the tablet from the `.nup`.
- Not on Qualcomm's driver (see [Open](#open)).

## Builds

| Version | Display | `main` | `subsdk0` | `sdk` |
|---|---|---|---|---|
| `v262144` | 1.4.0 | `c6f56735e3837278923ce2bde4ce275a` | `ff0149d0b5e882b87c2f06a981302b13` | `3053b22935e32ddf15ef81997603e5c2` |

The base game alone (v0) has no build row: the update must be in the build.

## Shaders

Both shader libraries are in IoStore. The update's `Glow/Content/Paks/Glow-Switch_0_P.utoc` patches the base's `Glow-Switch.utoc` ([IoStore patch containers](../../../docs/reference/shaders.md#iostore-patch-containers-keep-their-shader-groups-in-the-base-container)); their tables and groups are Oodle-compressed.

- The split found 20,880 shaders (compute 368, pixel 18,684, vertex 1,828) and 1,828 vertex / pixel pairs. `pso_pairs.tsv` is a header only.
- `shader_files.tsv` is a header only: every shader comes from the IoStore shader archives (`/ue_shaders/ShaderArchive-IoStore-*`), which the targeted split finds from `shader_map.tsv` itself, as for the other Unreal profiles with one.
- Split on the tablet with the app's own Python and `dm/gfx/tools/shader_split.py` of `dev`, 6 workers: the full split (`DM_SPLIT_FILES`) took 49 s, the targeted split (`DM_SPLIT_TARGETED=1`) of the same build 10 s, and their `shader_map.tsv`, `shader_facts.tsv`, `shader_pairs.tsv` and `pso_pairs.tsv` are byte-identical.

## Memory

The rewriter's engine-wide Unreal steps find this `main` without a build ID:

- `dm/tools/ue_region.py`: `nninitStartup` (`main+0x11d90`) reserves the engine region at `main+0x12170`, with its size stored from x1 at `main+0x1216c` (the `csel` form of UE 4.27 and 5). [Unreal's engine address region](../../../docs/reference/memory.md#unreals-engine-address-region-and-its-options).
- `dm/tools/ue_malloc.py`: FMallocBinned3 with the UE 5 slot layout (name getter slot 22). Its constructor is at `main+0x8d290`, called at `main+0x1218c`, with the vtable at `main+0x7e5b598`.

`mem_reserve 0xF0000000` and `mem_alias 0xC8000000` are the survey's guess for this engine: Demon Slayer 2's and Double Dragon Revive's Android sizes (Demon Slayer 2 is the same engine version and nearly the same SDK). They were not measured on this game; with them the Unreal region got 2.81 GB at alias +0.06 GB.

## Found on this game

Each is in its own pull request, which this profile needs first:

- **64 KB alignment for page-aligned blocks of 64 KB and more** in the host's Unreal heap, for Wwise's rpmalloc (pull request 1607, memory.md "Wwise's rpmalloc spans need 64 KB from the host's Unreal heap"). Without it the game faults about 1 s in, at `main+0x515d3d0`.
- **40 and 45 fps for an Unreal game the host caps** (pull request 1606, `hle_fpslock.c` `row_rate_ok`). Without it a cap of 40 or 45 stays at 30.
- **The sound held 1 % slow at 40 and 45** (pull request 1603, audio.md "Sound held 1 % slow in an Unreal game under a cap the engine holds (Android)").

## Open

- A run on Qualcomm's driver.
- The memory sizes are not measured (see [Memory](#memory)).
- The add-ons' content in game was not played.
- The keys file is of handheld play on Turnip only (the village and the first level).
- `tex_dyn_slots` is off. FINAL FANTASY RESONANCE and OCTOPATH TRAVELER 0 need it for Unreal's particle vertex factories; Double Dragon Revive and Demon Slayer 2 do not set it.
