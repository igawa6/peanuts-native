# Burnout Paradise Remastered (`0100DBF01000A000`)

Base game 1.0.0 (v0), SDK 9.3.0. Criterion's engine (ported by Stellar Entertainment, as [Need for Speed: Hot Pursuit Remastered](../010029B0118E8000/README.md)) on NVN, with Criterion's Bundle 2 files (`.BNDL`, `.BIN`, `.BUNDLE`) and MP4 movies (NintendoSDK_movie). Modules `main`, `subsdk0` (NintendoSDK_movie) and `sdk`.

## Status

Draft. On current `dev` the game has 138 of its 376 shaders: the other 238 are in `SHADERS.BNDL`, a Criterion Bundle 2 of version 2, which `shader_split.py` reads with version 3's layout (#2045). Without them races draw next to nothing. It also aborts right after its intro movie when the player's user has no picture (#2046; set one in Settings › Users meanwhile).

With both met outside the repository (the bundle rewritten into the layout the reader knows, and a user picture), it plays on Android at its own 60 fps with picture and sound as on the Switch ([Tested on](#tested-on)).

## Tested on

- 2026-12-06, x86-64 Linux (WSL2): import, survey, shader split, `main`, `subsdk0` and `sdk` rewritten for Android, the Vulkan library (376 shaders from the rewritten bundle, 387 modules, all valid for `spirv-val`), the pack and a test APK built.
- 2026-12-06, Retroid Pocket G2 (Snapdragon G2 Gen 2, Adreno 735, Android 15, 8 GB), test app `dev.nxnative.android.peanutstest`, Turnip T30 (26.3.0-T30-1.4.359), build ID `74570fa2…` in the log. That APK also had replay performance changes that are not part of any pull request.
  - Without a user picture: the intro movie, then `Break` in `nn::image::JpegDecoder::Decode` (#2046).
  - With one: about 9 minutes, the menus, Paradise City and races, no crash and no shader missing; 60 fps throughout (the game's own pacing: it presents every frame, interval 1), GPU 4 to 11 ms and the replay's recording 5 to 8 ms a frame at 2,000 to 4,500 draws, footprint peak 2,695 MiB. The player confirmed picture, speed and sound.

## Builds

| Version | Display | `main` build ID | `subsdk0` build ID | `sdk` build ID |
|---|---|---|---|---|
| v0 (base) | 1.0.0 | `74570fa2709ed714006cd65c42a97dc6` | `7040311f0662e3519cf01fdaca364112` | `230994acc1eb0f13878dd155361beff3` |

## Files and shaders

- RomFS: 8,152 files, 3.96 GB: Criterion's Bundle 2 files (2,882, all version 2: vehicles, wheels, the world, `GUIAPT`, `SHADERS.BNDL`), streamed sound (`.sns`), Lua scripts and five MP4 movies (`VIDEOS/`).
- `main` holds 138 whole GLSLC outputs, which the split finds (71 pixel, 67 vertex). `shader_files.tsv` lists no RomFS file for them; full split 12.5 s, targeted split 0.6 s (x86-64 Linux, WSL2), the four tables of the two the same, byte for byte, and the profile's.
- **Not read: `SHADERS.BNDL`.** Its 337 resources hold 242 GLSLC outputs (type 0x12, block 1), 238 shaders once split. Version 2 has three blocks (offsets at +0x18, flags at +0x24) and 0x40-byte entries; the reader takes four blocks and 0x50-byte entries for both versions, so every one of the 2,882 bundles is refused (#2045). The tables are written again once it reads them.

## Frame rate

- 60 fps, the game's own: it presents every frame (interval 1) and paces itself; the profile only sets `present_interval display`. The player found the game's speed right at 60.

## Memory

- The memory keys are the survey's (`dm/games/profile_guess.py`); the NPDM declares 0 MB of system resource. Footprint peak 2,695 MiB in races.

## Open

- #2045 and #2046; then the tables written again and a run on a build of `dev`.
- The runs the profile rules ask for: 10 minutes or more on each driver, Qualcomm's driver, Turnip 27.0.0-R2.
