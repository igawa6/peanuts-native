<!-- PEANUTS: Peanuts-only profile, provisional -->
# Crash Bandicoot 4: It's About Time (`010073401175E000`)

Switch update 1.2 (`v131072`) over the base game (`v0`), SDK 10.4.0. Toys for Bob's game (project `Lava`) on Unreal Engine 4 with NVN and Wwise. The registered modules are `main`, `subsdk0` (NintendoSDK_movie) and `sdk`. The base game alone is not registered.

## Status

Provisional. On an AYN Thor with Turnip, the game builds on the phone, boots, plays its intro movies and menus, and plays its levels. The game runs at 30 fps on the Switch (Unreal's `rhi.SyncInterval` 2); with the app's frame rate set to 60 (`DM_FPS_TARGET=60`, `rhi.SyncInterval` 2 → 1) a 5 min 24 s run held a median of 59.9 game frames a second (10 of 55 five-second windows under 55, the lowest 39.6), the GPU busy 8.4 ms p50 a frame in the levels (at most 11.3 ms p50 / 16.0 ms p90 in a window), a memory footprint of at most 3,264 MiB, no crash. The profile itself offers no frame rate caps. Without a prewarm seed, pipelines met for the first time make the picture go black for about a second (70 of 619 made on the frame path in an earlier run from an empty cache).

Qualcomm's own driver (Adreno build `69e13475cb`) crashed twice at the same point, about 45 s after boot (44 and 47 s), where Turnip plays on: once inside the driver (`vulkan.adreno.so+0x23f0a8`, a read of `0x10`, on the replay worker recording a submission: `vka_worker.c` `qs_run_cb` → `vka_rp_exec_pk`), once in the game's `RHIThread` (`main+0x31fdfe4`, a read of `0x1159`). Not investigated.

## Tested on

- AYN Thor: Qualcomm QCS8550 (Adreno 740), 14.9 GiB of reported RAM, Android 13.
- Turnip: PurpleVK T30 (26.3.0-devel, `git-62ac221a33`, driver `0x6802063`). Boot, the intro movies, the menus, levels.
- Qualcomm's own driver (Adreno build `69e13475cb`): boot and the intro movies; crashed about 45 s after boot, twice (Status).

## Builds

| Version | Display | `main` build ID |
|---|---|---|
| `v131072` | 1.2 | `e8db38f170b0149d7040d492e66825b3` |

The update (1.2, `v131072`) is the build the app makes and plays. The update NSP (1.3 GB) cannot be used alone: its RomFS is a patch (BKTR) over the base game's. Import both NSPs into one `.nup` ([NEW-GAME.md](../../../peanuts/docs/NEW-GAME.md) step 1); the result holds the update's whole RomFS, 9.3 GB. The display version is the update NSP's control data (`control.nacp`); the `.nup` keeps none, and the paks' `VersionInfo/changelist.json` says only changelist 499919.

## Shaders

The RomFS has two version 9 paks (`Lava/Content/Paks/pakchunk0-1-Switch.pak`, 8.5 GB) and 57 `.mp4` movies. The shader code is in two version 2 shader code archives in `pakchunk0-Switch.pak`, every shader an LZ4 block holding an LSLG record:

- `ShaderArchive-Global-GLSL_SWITCH.ushaderbytecode`: 7.7 MB, 1,461 shaders.
- `ShaderArchive-Lava-GLSL_SWITCH.ushaderbytecode`: 328 MB, 49,986 shaders.

`uepak.py job` decodes them without the Mac host (0 Oodle records), and the phone's Prepare decodes them the same way (`ue_ondevice.py`). The split gave 50,618 shaders (42,574 pixel, 7,350 vertex, 635 compute, 59 geometry; 49,161 game, 1,457 global) and 7,350 variation pairs.

Fast Prepare, on a Windows PC from the `.nup` with the decoded archives: the full split took 1 minute 5 seconds and the targeted split 1 minute 39 seconds; their `shader_map.tsv`, `shader_facts.tsv`, `shader_pairs.tsv` and `pso_pairs.tsv` match byte for byte. `shader_files.tsv` lists no RomFS files: every shader comes from the archives, so the targeted split has no file to narrow down to and scans the whole set.

## Memory

The survey's Unreal preset (64 GB alias region). The NPDM declares 80 MB of system resource. On the Thor the footprint stayed at or under 3,229 MiB (Status).

## Found on this game

- The intro movies (`BumperATVI`, `BumperTFB`, `BumperUnreal`) and the other movies play without sound, as on the Switch. Their `.mp4` files hold AAC tracks (the cutscenes one per language), but the game's movie manager clears its player's audio flag each time it starts a list of movies (`strb wzr, [x19, #0x1008]` at `main+0xbfdc80`, the player at `+0x340`, the flag at the player's `+0xcc8`, which only the player's constructor sets), so the player creates no audio decoder. Nothing sets the flag again, and nothing would read decoded sound: with that store skipped, the AAC decoder ran and the movie stalled once the decoder's output queue was full (no reader). Spyro Reignited Trilogy's movie manager (`010077B00E046000`, an older build of the same code) has no such store, so its movies have sound.

## Open

- The crashes on Qualcomm's own driver (Status).
- Game speed and frame times at the game's own 30 fps.
- A prewarm seed from the fresh-cache pipeline keys of both drivers (in the pull request).
- The base game alone (`v0`).
