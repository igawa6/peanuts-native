# Valkyria Chronicles 4 (`01005C600AC68000`)

Base game 1.0.0 (v0), SDK 4.5.0. Sega's Fenrir engine on NVN, with CRIWARE (CPK archive, USM movies through NintendoSDK_movie). Modules `main`, `subsdk0` and `sdk`.

## Status

1.0.0 boots on a Retroid Pocket Nova with Turnip 27.0.0-R2 and with Qualcomm's own driver (676.53) through the intro movie, the title, New Game, the opening movie and the briefing to the first player control in the first battle's tutorial (Action Mode), at the game's own 30 fps. From boot to that point the log has 0 "not in the shader library" lines and the host dumped no new shader (`DM_NVN_SHDUMP`), on both drivers. No crash, no `[RED]` line, no device lost.

A real play on Turnip 27.0.0-R2 with a fresh pipeline cache and the phone's own pad: a new game (Normal) through the opening, the prologue battle and a second battle, both played to the end and won. 44 minutes in the frame loop, about 21 to 28 minutes of them in 3D battle scenes. 0 "not in the shader library" lines, no crash, no `[RED]` line, no device lost.

On Qualcomm's own driver a shorter play from a save (about 8.5 minutes in the second battle after the map load) held the same 30 fps with the same zero error counts.

These two plays ran on build 8252d18e, before the branch was rebased onto a newer `dev`. The profile files and the shader library are the same in that build and in the rebased build 6f3b30db. The rebased build ran the smoke route on both drivers (see Tested on).

## Tested on

- Retroid Pocket Nova (QCS8550, Adreno 740, 8 GB; the log says 7.0 GiB RAM, Android 13 / SDK 33). Console mode: the default (Docked); the game draws 1280x720.
- Turnip 27.0.0-R2 (Mesa 27.0.0-devel git-2648b2059f, driver ID 18), build 8252d18e (before the rebase), fresh pipeline cache, the 12 add-ons given to the game (`aoc: reporting 12 add-on contents`), the phone's own buttons and sticks (no `DM_CTL` press in the log). A new game through two battles played to the end, 43.9 minutes in the frame loop. Over the 39 minutes after the opening movie:
  - 29.9 fps median (the slowest 5 s window 28.3 fps);
  - frame time p50 33.4 ms, p95 36.3 ms (median of 300-frame windows); the slowest frame 173 ms, at a battle map load;
  - frame interval p99 median 38.1 ms; GPU busy p90 median 8.7 ms, at most 14.8 ms (up to 2,010 draws a frame);
  - 342 graphics pipelines, 0 failed;
  - memory footprint peak 1,397 MiB, late in the second battle;
  - no frame over 500 ms after the boot (one 1,063 ms frame at frame 25, the boot load).
- Same phone, Qualcomm's own driver (Adreno Vulkan driver build 69e13475cb, compiler E031.41.03.47, 676.53, driver ID 8), build 8252d18e (before the rebase), fresh pipeline cache, the 12 add-ons, the phone's own pad. The game started on a save made on Turnip and played the second battle for about 8.5 minutes after the map load:
  - 29.9 fps median (the slowest 5 s window 28.4 fps);
  - frame time p50 33.4 ms, p95 36.0 ms; the slowest frame 158 ms, at the map load;
  - GPU busy p90 median 9.8 ms, at most 15.2 ms;
  - 159 graphics pipelines, 0 failed;
  - memory footprint peak 1,121 MiB.
- Boot to the first player control in the first battle's tutorial, presses through `DM_CTL`, no add-ons, fresh pipeline cache: Turnip 737 s (29.9 fps median, frame interval p99 median 38.4 ms, slowest frame 132.8 ms, 205 graphics pipelines, 0 failed, footprint peak 1,324 MiB); Qualcomm 528 s (29.9 fps median, p99 median 38.7 ms, slowest frame 133.5 ms, 123 pipelines, 0 failed, footprint peak 1,070 MiB).
- Smoke route (`smoke.tsv`) on the rebased build 6f3b30db, the 12 add-ons, a new save (an empty save folder, `android_save new`):
  - Turnip 27.0.0-R2: `device_smoke.py` with the same APK as baseline and candidate, runs A (cold cache) and B (warm), 400 s each: PASS; frame 11,997 / 11,994, 29.9 fps, frame time p50/p95 33.4/36.0 ms and 33.4/36.2 ms, footprint peak 1,301 / 1,284 MiB; 0 shaders not in the library.
  - Qualcomm 676.53: the same route (the same empty save folder and the same presses), started by hand with "Play anyway", cold cache. `device_smoke.py` cannot start this run: the app shows a "Turnip recommended" sheet for the system driver, and the control door's `play` stops there. Frame 11,653 at 395 s, 30.0 fps, frame time p50/p95 33.4/35.8 ms, footprint peak 1,050 MiB; 0 shaders not in the library.
  - Both drivers: 12 of 12 add-ons mounted, 0 `[RED]` lines, no crash, no device lost.

## Builds

| Version | Display | `main` build ID | `subsdk0` build ID | `sdk` build ID |
|---|---|---|---|---|
| v0 (base) | 1.0.0 | `3758602aa47add37a4a44b2ec770adce` | `73f98f5f7a34d4c520bda7c1a19cd9bd` | `d95547528dcd684e2813ec83d338a472` |

## What it needs

| Setting | Where | Why |
|---|---|---|
| `address_space 39` | `game.tsv` | The NPDM declares a 39-bit address space (flags byte 0x07). |
| `mem_reserve`, `mem_alias` | `game.tsv` | The survey's values (`dm/games/profile_guess.py`). The runs above used them with no memory fault; they are not sized from a measurement. |

## Frame rate

Game owned: the game sets its present interval to 2 itself (log: `the game sets present interval 1 → 2 (from main+0x64c2f8)`) and presents at 30 fps on both drivers. The profile has no frame-rate row. The host's 60 fps present cap is not applied: `present cap 60 fps not applied: this main has neither a frame step nor an engine frame limit the host writes that fixes the rate, so the game's own present interval stays`.

At 30 fps (Turnip, 39 minutes past the opening movie): frame time median 33.4 ms, p95 36.3 ms, slowest 173 ms (a map load). Qualcomm: median 33.4 ms, p95 36.0 ms, slowest 158 ms (a map load). Game speed: the log shows 30.0 game frames a second; the player judged camera turns, movement and cutscenes as normal speed on both drivers (by feel, not timed).

## Files and shaders

- RomFS: `FEN_0000.CPK` (11.45 GB, 27,458 entries, most CRILAYLA-compressed) and three small CPKs.
- `shader_split.py`: 6,870 shaders (3,435 vertex, 3,435 pixel), 0 `[RED]` lines: 6,712 in `FENRIR_SHADER_NEW_NX64_.HSG` (an HSPK package; each shader is an NSGZ blob, a gzip stream of one BNSH file; `ssr_hspk.py`) and 158 in `main` (the same NSGZ blobs; `ssr_nsgz_main.py`). 3,593 vertex / pixel pairs: 3,356 from the package's technique tables, 79 neighbour pairs in `main`, plus a pixel cover for `main`'s vertex shaders. `shader_files.tsv`: `FEN_0000.CPK`.
- The full split from the dump took 379 s on the PC (J=8). The targeted split (`DM_SPLIT_TARGETED=1`) took 2 s; its four tables match the full split's byte for byte.
- The pack translated all 6,870 shaders; `spirv-val` passed every module (7,193); library 49.1 MB.
- The 12 add-ons hold one CPK each with no shaders (every entry decoded: no NSGZ, HSPK or BNSH).

## Open

- Known issue: with the 12 add-ons, 1 boot of 11 stopped on the first "Now Loading" screen (Qualcomm's own driver, cold cache, build 8252d18e). The game mounted 10 of the 12 add-ons and then did nothing more. Stop the game and start it again: the next boots were normal. The other 4 boots on that driver and all 6 on Turnip were normal. The cause is not known.
- Handheld mode: not played. Only the default Console mode (Docked) ran.
- The add-ons: the game reports and mounts all 12; an add-on item in the game's menus was not opened.
- Game speed: judged by feel, not timed.
- Qualcomm's own driver: about 8.5 minutes of play, less than the Turnip run.
- 60 fps: not offered (a later change).
- Memory keys under `# guess`: the runs above did not measure them.
- The neighbour pairs in `main`: inferred from the order the game first used its shaders. In 44 minutes of play no shader was missing; later chapters are not checked.
