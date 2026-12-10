# SnowRunner (`0100FBD013AB6000`)

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Update 1.0.38 (v2228224) over the base game. SDK 10.4.1. Saber Interactive's own engine with Havok, on NVN. Modules `main` and `sdk` only; no `subsdk`, no NRO files.

**Status (current): boots to gameplay.** Retroid Pocket 6 (Adreno 740, Balemuni Apex v2 driver; the tester reports every driver they tried gives the same picture), build `53531030a4199b74e82b9c30a808ad9c`: title screen, menus and a drive in the first map draw, no crash across about 8,000 frames (about 350 s, from the log). Frame rate, from the log's pace lines (watched live, about a minute each): 30.0 to 30.4 fps at render scale 1 (GPU about 13 ms a frame) and 29.4 to 30.2 fps at 2x (GPU 16 to 18 ms); at 2x without the limiter 22.8 to 30.2 fps. Without the limiter and with `present_interval display` it ran about 60 fps at 1x and the device got dangerously hot, so the default is 30. Shadows were near-black until `zero_white_lo`/`zero_white_hi` (see Found on this game).

**Tested on:** Retroid Pocket 6, Balemuni Apex v2, 2026-12-04 and 2026-12-05. The profile is the survey's guess plus the shader split; memory keys are still unmeasured.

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
- **Current:** `shader_split.py` found 4,957 shaders (4,058 pixel, 899 vertex), all in `paks/shader.pak`, no `[RED]` line. They are in Saber's `.sdc` shader caches: 2,930 entries in `shaders_cache_mr/shadercachenx.sdc` and about 2,000 in the nine `common_nx64_*.sdc` prebuild files (repeats are counted once).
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
- **Saber `.sdc` shader caches**, read by `sdc_shaders` in `shader_split.py`. A prebuild file (`common_nx64_*.sdc`) holds one zlib stream per effect, back to back: reading only the first left 34 of the shaders the menu binds out of the library (a black screen).
- **The out-of-control-memory callback event.** The game's memory callback (`main+0x1a42900`) keeps a vector of control blocks and pushes one on `OUT_OF_CONTROL_MEMORY`; its next recording starts from the first block. The host never sent that event, so the vector stayed empty and the reset after the first submit read null (`CRASH sig=11 addr=0 pc=main+0x1a77048`, identical on both drivers). `nvnCommandBufferBeginRecording` now sends the event once to a command buffer that has a callback and no control memory, as hardware does (`dm/gfx/tests/t_nvn.c` covers it).
- **A colour texture nothing writes.** The terrain material scales its cube-map ambient by `S = clamp(vertex.z + tex.a)`, and reads the alpha of 1302x1302 and 1240x1240 BGRA8 textures (GPU content, `CPU_NO_ACCESS` pools) that no draw, dispatch, clear or copy in the replay targets (0 dispatches, 0 clears, 0 buffer-to-texture copies over about 1,000 gameplay frames), so they stayed zero and every shadow was black. The profile's `zero_white_lo 1240` / `zero_white_hi 1302` start them white; the real content on hardware is not known, so white is a stand-in. Needs the `zero_white` profile keys.

## Open

- Known visual issues, not investigated (tester's report, Retroid Pocket 6): water does not appear to flow and the animated location indicator is not visible, so some animation is missing. Cause unknown; candidates are other GPU-written textures the replay never fills (like the two `zero_white` ones), a time constant that does not advance, or constant-buffer writes the replay misses. Not yet tested: two stationary screenshots of water a few seconds apart.
- Faint horizontal bands at fixed screen rows across distant haze (Retroid Pocket 6, Turnip T30; the tester saw the same on other drivers and at 1× and 2×): most likely the game's own haze, not a replay fault. Skipping the haze dome's pixel shader `e9dde31ae628c6e5` (one draw, vertex shader `29eb00662f7c1f6d`) removes them; skipping each of the other scene and post-process pixel shaders tried does not. The vertex shader normalizes the view direction per vertex and the pixel shader shades from the interpolated direction, so the colour creases along the dome's rings of triangles. Ruled out: render scale, driver, large never-written images (`DM_VK_BIGIMG_MB=8`: none), samplers (`DM_VK_SAMP_LOG`), and the R11G11B10 scene format (a diagnostic build storing it as RGBA16F kept the bands). Not compared with a Switch.
- Two shaders still missing from the library at the title screen; not yet traced.
- Turnip was not tried by me. The median and slowest frame times and the game speed at each cap were not measured: only the pace lines above. 45 and 60 were not measured for speed; 60 is marked experimental (`fps_limit_present 1`) and ran normally in a short drive.
- Memory keys are the survey's guess; the heap check did not run.
- Frame rate: `present_interval display`, `fps_limit 30`, `fps_modes 30,60`, `fps_limit_present 1` (method: host limiter, `FPS-METHODS.md`). Whether the logic steps by elapsed time was not tested with the 3-second walk at 30 and 60.
- Not surveyed: the base game's build (v0), the DLC (42 DLC stubs exist, not imported).
- No companion known for this title.
