# LEGO Star Wars: The Skywalker Saga

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Base game `v0` (1.0.0) and update `v589824` (1.0.9), SDK 12.3.6. TT Games' own engine (Nu2: DAT archives), the engine of [LEGO CITY UNDERCOVER](../010085500130A000/README.md#for-the-next-tt-games-title) and [LEGO MARVEL Super Heroes](../01006F600FFC8000/README.md), on **NVN**. Modules `main`, `subsdk0`, `subsdk1` and `sdk`. This profile is set up for the base game `v0` (`package v0`).

## Status

- **Current: boots and runs, but the picture has glitches. Open for other developers.** On an Odin 2 Portal (Snapdragon 8 Gen 2, 8 GB, Android 13) with Turnip T30 (driver ID 18) the base game reaches the menus at a median of 60.1 fps (2026-12-03: title screen and the Accessibility menu, no `CRASH`, no `[RED]` line, about 1.6 GB of memory). The title screen and the menus draw cleanly.
- **Glitches (open):** cinematics and 3D scenes show wrong colours and brightness (too bright, pink and cyan noise) and smudged textures. This is a texture and render target problem that is not solved. Leads are under Open.
- **Frame rate:** the game presents at interval 2 (30 fps) and steps by measured frame time, like the other Nu2 titles. The profile opens the frame limit above 60 (`fps_limit_max`, `fps_limit_present`) and starts at 60 fps (`fps_limit 60`); 30 fps is a choice. The speed of the game's logic at each limit was not timed.
- **Not tested:** the system GPU driver, the update `v589824` (not listed in the profile, the tables are of `v0`), play past the menus on the last run, DLC, a Mac or iOS run.

## Builds

| Version | Display | `main` build ID |
|---|---|---|
| `v0` | 1.0.0 | `1b491b73b256295c0d30ca4bacace396` |

Only `v0` is listed in the profile. The update `v589824` (1.0.9) has `main` build ID `ec593a5f9552100a9fe95c4ca9e34873` and the same `subsdk0`, `subsdk1` and `sdk`; it is not set up, and its tables were not made. `package` and `shader_versions` are `v0`.

## Shaders

- **Current:** 2,484 shaders (1,068 vertex, 1,362 pixel, 54 compute). 589 come from `main` (the split finds them by their code), and 1,895 were captured at run time with `DM_NVN_SHDUMP` (`/nvn_shdump/` in the `source` column of `shader_map.tsv`).
- **Why a capture:** the base game's DAT archives use index version -13, with the archive codes in the top bits of the offsets, and `ttdat.py` reads only version -11, so the split of the RomFS finds none of the archives' shaders. The capture folder grows over several runs, and the tables were extended until a run showed no missing shader.
- **Open:** a clean checkout cannot rebuild these tables (the `source` column names capture files that are not in the repository), as for [Fire Emblem: Three Houses](../010055D009F78000/README.md). A scene that was not played may compile a shader the library lacks. The real fix is a `ttdat.py` reader for index version -13, which would let the split find them all.

## Memory

A command names an address in the game's shader code pool across several placed parts of it (up to 6). With a 256 MB join cap those draws were skipped (`[RED] vk: memory pool ... lies across N of its parts, which are not joined`). The profile key I used for it is retired on `dev`; this has not been run again since.

## Open

- **Glitchy picture (cinematics, 3D scenes).** What was learned, so another developer can continue:
  - Background pipelines skip a draw whose pipeline is still being made. In this game the skipped passes leave stale or blown-out data in the targets: with them on, the title screen smeared like ink and the cinematic was far too bright. The profile recommends `pso_async=off` (`recommend any pso_async=off`), and the title screen then draws right.
  - A NaN scan (`DM_VK_NANSCAN=1`) found that from about frame 2910 the main HDR target (format 0x29, 1600 x 904) fills with NaN and Inf and feeds back every frame. The first Inf came from fragment `d62f224fda4bdee0` (vertex `b2c2dfb9d7c9cdfa`) with clean inputs, so the shader or its exposure or luminance input produces it. Not resolved.
  - The game puts image IDs above 262,000 into storage image slots. A larger image table (`DM_VK_IMG_SLOTS`) and a split of the block linear write back were tried locally and did not visibly fix the picture alone. They are not in this change.
  - Conditional rendering (`render_cond`) was tried and made no difference.
- **Base `v0` vs the update:** the work was done on `v0`. The update's tables were not rebuilt.

## Found on this game

- The shader code pool across several placed parts (see Memory).
- A TT Games DAT archive index (version -13) the split cannot read: Open above.
