# Mortal Kombat 1 (`01006560184E6000`)

Update 1.29.0 (`v1900544`), SDK 15.3.2. Unreal Engine 4 on NVN, with Wwise. Modules `main`, `subsdk0` (NintendoSDK_movie) and `sdk`.

## Status

Story fights, the menus, the intro and the Bink cinematics were run on an AYN Thor with Turnip on the fork's earlier builds (2026-11-28 to 2026-12-06). The profile has not been run on the current host yet.

- **Frame rate:** Game owned (`fps_target 0`): the game picks 60 fps in fights and 30 in menus itself. One 16-minute run without a crash. Forced to 60 everywhere it crashed twice (a GPU hang 20 minutes in, a null vtable read 11 minutes in); held at 30 its fights ran at half speed. The intro held 59.9 fps with a 4 ms replay delay. Median and slowest frame times per cap are still to measure.
- **Video:** the keys in the Video section below cut the shaking frames from 20-80 a minute to about 4.
- **Memory:** with `tex_soft on` and `pso_prep_mem_mb 99999`, resident 4.63 GB in a fight on the 15 GB Thor; without them Android's memory killer closed the game.
- **Turnip GPU hangs** (device lost) were seen in 60 fps fights; the cause was not found.

The keys `replay_delay_ms`, `tex_settle`, `bc1_alpha` and `pso_prep_mem_mb` come from the pull requests this profile depends on.

## Tested on

- AYN Thor (Snapdragon 8 Gen 2, 15 GB, Android 13), Turnip, on the fork's earlier builds: story fights, menus, the intro and cinematics. The Qualcomm system driver did not run.

## Builds

| Version | Display | `main` build ID |
|---|---|---|
| `v1900544` | 1.29.0 | `6e3d5f5c37d6ab858d2fd8bab6946bee` |

The base build is not registered.

## Shaders

Two Oodle-compressed Switch shader archives, one global and one game-specific, with 131,586 records in all, decoded offline. The split produced 123,377 shader keys and 73,665 variation pairs. The raw scan skipped the 24 GiB IoStore data container after its TOC showed no shader library entries.

`shader_map.tsv` (14.6 MB) is not in this pull request: it is over the 10 MB line, and how to ship it is asked in #2795.

## Video

The cinematics and the intro are Bink videos the game decodes on four threads (`BinkAsy0`-`BinkAsy3`) into double-buffered linear R8 planes (1280x720 luma, 640x360 chroma) that the Vulkan replay copies into images. A screen recording with a trace of every copy and draw (thumbnails of the copied pictures, the game's waits and signals) showed the cause of the shaking: each frame the render thread wakes the decoder threads to finish a set of planes and submits the draw that shows it about 0.1 ms later, without waiting; the decoders finish 2-5 ms after. On the Switch the GPU reaches that draw later. Replayed at once, the set was taken half decoded in about one frame in ten: the set's previous picture for a frame (X, Y, X) or a tear. `replay_delay_ms 4` and `tex_settle 8` cut the 20-80 such frames a minute to a few (4 a minute measured with 8 ms; 8 ms dropped the 60 fps intro to 42-54 fps, 4 ms keeps 59.9). Not the cause: copying at GPU time, copying again at the draw, the replay on the game's thread, the core lock, the decoder threads' host priority.

What judder remains in the intro and before fights is memory: the game makes 16-50 MB pools during the video and the fight's start, and placing each (copying its bytes into the driver's memory) took 8-27 ms on the game thread, 19 of 22 long frames in 30 s of the intro.

The story fights' meter bars use RGB_DXT1 textures with transparent texels; `bc1_alpha on` decodes them as the Switch's GPU does (a black background, constant flashing and a block above the bar without it).

## Memory

The memory rows are the survey's Unreal preset. The Android rewriter did not recognize the allocator vtable layout, so the game keeps its own Unreal allocator.

## Open

- `shader_map.tsv`: the answer to #2795 (the full map, or a `shader_seen.tsv` of the keys play uses).
- `shader_files.tsv`: a full and a targeted split with their times.
- A run on the current host on Turnip with its log, `vk_pipelines.keys` from a fresh cache and a smoke route (`smoke.tsv`); the current default gates (`baseline`).
- Frame times per cap and game speed against a clock in the game.
- The Qualcomm system driver.
- The memory rows are the survey's guess.
- The Turnip GPU hangs in 60 fps fights.
- Core fixes in place of the keys: #2792, #2793, #2794.
