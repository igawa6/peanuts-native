# SnowRunner (`0100FBD013AB6000`)

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Update 1.0.38 (v2228224) over the base game. SDK 10.4.1. Saber Interactive's own engine with Havok, on NVN. Modules `main` and `sdk` only; no `subsdk`, no NRO files.

**Status (current): provisional, not run.** The profile is the survey's guess plus a shader split that finds the game's shaders. Nothing has been booted on a device or in a host, so no frame rate, driver or crash result exists.

**Tested on:** nothing. Only the PC split of the `.nup` ran (macOS, `shader_split.py`).

## Builds

| Module | Build ID |
|---|---|
| `main` | `53531030a4199b74e82b9c30a808ad9c` |
| `sdk` | `d9add76fc264863d85fbbd1d70076c76` |

Only v2228224 is listed, and it is the package build. The base game (v0) was not surveyed.

## What it needs

The profile is the survey's guess ([`game.tsv`](game.tsv)); no value has been measured:

| Setting | Where | Why |
|---|---|---|
| `sys_resource 0x0` | `game.tsv` | the NPDM declares no system resource, so no virtual address memory, as [Celeste](../01002B30028F6000/README.md) |
| `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | `game.tsv` | the 4 GB layout of the sibling profiles; `main` sets a heap of at most the pool − 64 MB (a 3328 MB region), the survey's guess |
| `romfs_marker paks/Diff/shared.pak` | `game.tsv` | the guess's pick among the RomFS files; not checked |
| `shader_groups /Media/=media /paks/=paks` | `game.tsv` | the guess lists every RomFS top folder; the shaders are in `paks` only |

## Files and shaders

- RomFS: 702 files, 13.28 GB. `paks/*.pak` and `paks/Diff/*.pak` (156 zip archives, 11.64 GB), 430 `.opus` and two `.bfsar` sound files.
- **Current:** `shader_split.py` found 3,087 shaders (2,507 pixel, 580 vertex), all in `paks/shader.pak`, no `[RED]` line. They are in Saber's `.sdc` shader caches: 2,930 entries in `shaders_cache_mr/shadercachenx.sdc` and 162 in the nine `common_nx64_*.sdc` prebuild files (five are repeats, hence 3,087).
- Each shader is one stage, so there are no variation pairs; the host pairs them at draw time.
- `shader_files.tsv` names `paks/shader.pak` alone. Full split (all 702 files): 32.8 s. Targeted split: 0.9 s, and its four tables match the full split's byte for byte.
- Not checked: that every shader decodes in the host (SDK 10 object sizes, bindings), and that the cache holds every shader the game asks for. The base game's own `paks` were not compared with the update's; the split read the update's files.

## Rewrite census

From the survey, before any rewrite:

- `main`: 7,919,656 instructions, 392 undecodable words, 11,697 `x18` uses, 55 `mrs tpidr_el0`, 126 `svc`.
- `sdk`: 1,443,983 instructions, 273 undecodable words, 11,659 `x18` uses, 60 `mrs tpidrro_el0`, 61 `svc`, 33 `mrs cntpct_el0`.

## Found on this game

General mechanisms first needed here; each applies to every game:

- **Stored zip members with trailing bytes.** A pak whose stored members have a larger packed size than file size is plain data, not a chunk chain; `zip_member` reads it with `zipfile` first and falls back to the chain reader only when the CRC fails.
- **Saber `.sdc` shader caches**, read by `sdc_shaders` in `shader_split.py`.

## Open

- Everything on a device: boot, build ID in the log (`53531030a4199b74e82b9c30a808ad9c` expected), both drivers, frame rate, memory, crash status.
- Memory keys are the survey's guess; the heap check did not run.
- Frame rate: no `fps_*` or `present_interval` row, so no cap is offered and the engine's own pacing applies (`FPS-METHODS.md` method J, unmeasured).
- Not surveyed: the base game's build (v0), the DLC (42 DLC stubs exist, not imported).
- No companion known for this title.
