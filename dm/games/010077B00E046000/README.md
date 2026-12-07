<!-- PEANUTS: Peanuts-only profile, provisional -->
# Spyro Reignited Trilogy (`010077B00E046000`)

Switch update 1.01 (`v65536`) over the base game 1.0 (`v0`), SDK 6.4.0. Toys for Bob's game on Unreal Engine 4.20 with NVN and Wwise. The registered modules are `main`, `subsdk0` (NintendoSDK_movie) and `sdk`. The base game alone is not registered.

## Status

Provisional. On an AYN Thor with Turnip, the game builds on the phone, boots, plays its logo movies and the title screen's movie, and plays past the title screen into gameplay. Frame times, game speed and the memory peak were not measured, so the profile offers no frame rate caps (the game's own pacing).

## Tested on

- AYN Thor: Qualcomm QCS8550 (Adreno 740), 14.9 GiB of reported RAM, Android 13.
- Turnip: PurpleVK T30 (26.3.0-devel, `git-62ac221a33`, driver `0x6802063`). Boot, the title screen and gameplay.
- Qualcomm's own driver (Adreno build `69e13475cb`): boot, the title screen and gameplay, about 6,000 frames at 30 fps, the GPU busy 20.6 ms p50 a frame (Turnip about 10 ms); the picture has a doubled motion blur (Open).

## Builds

| Version | Display | `main` build ID |
|---|---|---|
| `v65536` | 1.01 | `d2775fafcf4835cbd8f3742fed923e8b` |

The update NSP (9.4 GB) cannot be used alone: its RomFS is a patch (BKTR) over the base game's. Import both NSPs into one `.nup` ([NEW-GAME.md](../../../peanuts/docs/NEW-GAME.md) step 1); the result holds the update's whole RomFS, 15.1 GB.

## What it needs

| Setting | Where | Why |
|---|---|---|
| `movie_eos_last_time on` | `game.tsv` | The game sends each movie's end-of-stream packet with time 0, and its movie player (`main+0x2e88930`) starts the next movie's clock from the difference between that output's time and the last picture's. After the logo movie (last picture at 3.28 s) the title screen's movie had every frame 3.28 s early, read unsigned as never due: it took 16 frames, showed none, and the screen stayed black. With the row, the picture-less end-of-stream output keeps the last picture's time (`hle_movie.c` `md_out_pts`) |

## Shaders

The RomFS has three version 7 paks (`Falcon/Content/Paks/pakchunk0-2-Switch.pak`, 12.6 GB, index not encrypted, Zlib blocks) and 77 `.mp4` movies. The shader code is in two version 1 shader code archives in `pakchunk0-Switch.pak`, not inline in the cooked packages:

- `ShaderArchive-Global-GLSL_SWITCH.ushaderbytecode`: 5.6 MB, 1,303 shaders.
- `ShaderArchive-Falcon-GLSL_SWITCH.ushaderbytecode`: 287 MB, 56,353 shaders.

Each shader is one zlib stream holding an LSLG record. The split decodes them itself (`dm/gfx/tools/uepak.py` `v1_archives`), so no game decoder or Mac host is needed, on the PC or on the phone. The split gave 56,983 shaders (52,605 pixel, 3,874 vertex, 463 compute, 41 geometry; 55,698 game, 1,285 global) and 3,874 variation pairs, in 3 minutes 39 seconds on a Windows PC from the `.nup`. `shader_files.tsv` lists no RomFS files: the shaders come from the paks' archives, which the split reads whole.

## Memory

The survey's Unreal preset (64 GB alias region). `main` imports `AllocateAddressRegion`, `IsVirtualAddressMemoryEnabled` and `SetMemoryHeapSize`; the NPDM declares 16 MB of system resource. Not measured on a device.

## Found on this game

- The rewriter stopped at `AssertionError: jump table 22eb86c` in `main`: a `br x18` table reached by two `b.ls` and a fall-through, each after `cmp w18,#4`, with the index copied before them all (`patch_nso.py` `jump_guarded_paths`).
- The split gave 0 shaders: version 1 shader code archives were not read (`uepak.py` `v1_archives`).
- The black title screen after the logo movie (`movie_eos_last_time`, above).

## Open

- Frame times and game speed at each cap the profile could offer, and the memory peak.
- The pipeline keys of a fresh-cache run per driver for the prewarm seed (one Turnip keys file from a boot to the title screen is attached to the pull request).
- Qualcomm's own driver draws a heavy doubled motion blur over everything but Spyro and Sparx; Turnip draws the same scenes clean (screenshots in the pull request).
- The targeted split time beside the full split's.
- The base game alone (`v0`).
