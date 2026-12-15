<!-- PEANUTS: new profile (not in Banana Native), added 2026-12-16 -->
# Pummel Party (`01007BA01B9B2000`)

Update v65536 over the base game (no control data in the dump folder, so the display version is unknown). SDK 16.2.4, **Unity 2021.3.30f1 IL2CPP**, rendering with **NVN**, FMOD. Modules `main`, `subsdk0` (NintendoSDK_movie, the movie playback module) and `sdk`. The profile started from the NSP script's provisional one, whose survey ran on Linux, so the heap check did not run and the memory keys are still the survey's guess ([Memory](#memory)).

## Status

Surveyed and split, not yet run on a device.

- **Not booted yet.** No phone run, no Mac host run: `baseline` is not set, there is no `smoke.tsv` and no measured `mem_used`. The first device run decides all of these ([Open](#open)).
- **Frame rate** rows are the Unity 2021 defaults written the way Contra: Operation Galuga (Unity 2021.3.29f1, same SDK 16.2.4) is paced: `present_interval display`, `fps_limit 60`, `fps_limit_max 120`, `fps_limit_min 30`, `fps_limit_present 1`. Nothing was measured on this game yet.

## Tested on

Not run on a device yet.

## Builds

| Build | Display version | `main` | `subsdk0` | `sdk` |
|---|---|---|---|---|
| v65536 (package) | ? | `7fb67aa2…` | `091bc184…` | `12f16103…` |

The base game alone (v0) is listed in the package but was not surveyed.

## Files and shaders

- NPDM: program ID `01007BA01B9B2000`, 64-bit, 16 MB of system resource (virtual address memory), 39-bit address space; `main` sets a 5 GB block with a large alias region. SDK 16.2.4 (NVN 16.2.4, OpenSSL, curl, zlib, movie; NPLN components are linked in but the game has no online account calls in its imports).
- RomFS is 1.63 GB over 4,168 files, all under `Data/`: 3,855 UnityFS `.bundle` files under `Data/StreamingAssets/aa/Switch` (Addressables), plus the player's serialized files (`globalgamemanagers`, `resources.assets`, `sharedassets0.assets`, `level0`) and `Data/Managed/Metadata/global-metadata.dat`.
- The split reads the bundles and the player's serialized files with `unityfs.py` and finds **276,367 stage shaders** (138,129 vertex, 138,133 pixel, 9 geometry, 96 compute; 276,356 in `Data/`, 11 in `main`), with 138,045 vertex–pixel variation pairs, 96 compute answers and 3 single-stage vertex covers (`pso_pairs.tsv`).
- Fast Prepare: `shader_files.tsv` comes from one full split with `DM_SPLIT_FILES` — **163 of the 4,168 files** hold shaders. The full split took about 2 minutes on this Linux machine.

## Memory

- The NPDM declares 16 MB of system resource, which selects virtual address memory, and a 39-bit address space. `main` sets a 5 GB block with a large alias region, so `mem_reserve 0x140000000` and `mem_alias 0x118000000` are the survey's guess and are **not measured**; the heap check has not run.
- `mem_used` is left at the host default: not measured.

## Open

- **First device run**: boot, picture, the boot-time `[RED]` lines, missing shaders, frame rate and memory footprint.
- **The memory keys** are the survey's guess (`mem_reserve`, `mem_alias`), and `mem_used` is unmeasured.
- **Game speed per cap** was not measured, so every cap is experimental (`fps_limit_present 1`); 30, 90 and 120 are only checked when a run compares them.
- **The smoke route** is not written yet.
- **The prewarm seed** is not attached: no `.keys` file from a device.
- **Qualcomm's driver** was not run.