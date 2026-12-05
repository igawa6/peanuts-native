# DAEMON X MACHINA

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Update `v786432` (1.4.2), SDK 5.3.0. **Unreal Engine 4.16** (pak version 5) with CRIWARE, on **NVN**. Modules `main`, `subsdk0` and `sdk`. The profile's tables and this note were made on the update with its own RomFS (`turtle/Content/Paks/turtle-Switch.pak`); the base game's `exefs` was not needed.

## Status

- **Current:** plays on an Odin 2 Portal (Snapdragon 8 Gen 2, 8 GB, Android 13) on the Mesa Turnip driver (T30, driver ID 18). A run of 2026-12-02 lasted about 19 minutes of play: boots to the frame loop, median 59.6 fps (142 readings), frame time p50 16.65 ms, memory footprint about 2.5 GB and GPU memory about 1.4 GB, no `CRASH` and no `[RED]` line.
- **Playable:** completely playable. Further performance improvements are possible (the GPU is busy about 8 ms of each 16.6 ms frame in a busy scene, and the replay spends about 11 ms a frame recording draws and preparing textures), and are not done yet.
- **Frame rate:** 60 fps by default. The game's own start-up command caps it at 30 (see Frame rate), and the profile's `fps_limit 60` lets the launcher offer 60, 45, 40 and 30.
- **Not tested:** the system GPU driver (left out on purpose), the base game's RomFS, a Mac or iOS run, DLC (the game sees none).

## Builds

| Version | Display | `main` build ID |
|---|---|---|
| `v786432` | 1.4.2 | `937209e79e2e0e5ddcaf0bb2505e90c8` |

`package` is `v786432`. One build was on hand: the rewriter cut below is keyed to its build ID, so another build runs at the game's own 30 fps until its address is carried over (`dm/tools/nso_fnmap.py`).

## Shaders

- **Current:** 6,686 shaders (1,082 vertex, 5,191 pixel, 3 geometry, 410 compute), all in the shader code archives of `turtle-Switch.pak`. The tables are the split's run over the pak (`shader_groups /turtle/=game`).
- **Rebuilt from the repository:** the split run from a clean checkout (Python 3.14 with `lz4` and `capstone`, the update's RomFS and `main`) gives all four tables byte for byte as committed.
- **Not read:** three pak members are compressed with Oodle or LZ5 (`Model/BG/CLASS/City/ST/ST_UdGateAH_300.uexp` and two particle system `.uasset` files) and the split reports them unreadable without the Mac host's decoder. They are not shader code archives by name, but they were not decoded, so this is marked open.
- **The pak:** version 5, which `uepak.py` did not read: its footer is version 4's, and its compression blocks are relative to the entry (`LEGACY` in `dm/gfx/tools/uepak.py`). The new reader's test builds a version 5 pak.

## Memory

An Unreal title: `nninitStartup` reserves a 62 GB address region and its allocator takes 37 GB of it, so the profile keeps a 64 GB alias region (`mem_reserve`, `mem_alias`) and the rewriter cuts the allocator (`dm/tools/ue_malloc.py`, `ue_region.py`), as for SpongeBob SquarePants: Titans of the Tide.

## Frame rate

- **Cause (30 fps):** the game runs the start-up console command `t.MaxFPS 30` through the world's Exec (the function at `main+0xf1d730`, the UTF-16 literal at `main+0x61038ec`). It presents at interval 1 already.
- **Why a cut:** this is an Unreal 4.16 build, and the rewriter's console variable finder (`dm/tools/ue_cvar.py`) does not find `t.MaxFPS` in it, so the host cannot write the limit.
- **Fix:** `patches.py` changes the literal's `30` to `60` (four bytes, the same command with 60), keyed to the build ID and recorded in `BINDING` ([game-patches.md](../../../docs/agents/game-patches.md)). This is a workaround for a missing general finder, marked open: a finder for this registration pattern would replace it.
- **Not checked:** whether the game's logic stays at the right speed at 30 fps through the launcher's limit (it is meant to step by time).

## Open

- The console variable finder does not read this Unreal 4.16 build, so the 60 fps is a build keyed cut and not a general rule.
- Three pak members the split cannot decode (above).
- One build, one driver, one phone.

## Found on this game

- Unreal pak version 5 in `uepak.py` (`LEGACY`), tested in `dm/tools/tests/test_uepak_v7.py`.
