# METAL GEAR SOLID 4: Guns of the Patriots

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

From **METAL GEAR SOLID: MASTER COLLECTION Vol. 2**, SDK 18. Konami's own engine on **NVN**, with Unity only in the collection's launcher. Base `v0`. Modules `main` and `sdk`.

## Status

- Boots and plays in English: I played it at 60 fps, 1080p docked and 720p handheld (2026-12-02), and Snake's suit and the rest draw right. A run of 2026-12-03 reached the frame loop at a median of 60.0 fps (49.5 to 60.1, 8 readings; frame time p50 16.64 ms), about 1.2 GB of memory, no `CRASH`.
- 60 fps by default and 30 as a choice (`fps_modes 30,60`): two cut rows in `patches.tsv` make the Switch path of the frame limit getter return 60 ([game-patches.md](../../../docs/agents/game-patches.md)), with `present_interval display`. 30 works in my play.

## Tested on

AYN Odin 2 Portal (Snapdragon 8 Gen 2, 8 GB, Android 13), Mesa Turnip T30 (driver ID 18).

## Builds

| Version | Display | `main` build ID |
|---|---|---|
| `v0` | not known | `3e7443aca182388f98e13069311fb51f` |

## Which program

The collection's application `0100D0B01C4F4000` is a Unity launcher (program 0). The game itself is **program 2** of the update, program ID `0100D0B01C4F4002` (about 17.5 GB), and the profile is keyed by that ID. The launcher starts the game with `oe::ExecuteProgram(2)`, which the host does not support, so the game is run directly from a dump folder holding program 2's `exefs` and `romfs`, with the collection's multilingual DLC (`0100D0B01C4F5001`, the `ww/` data) in the folder's `dlc`. The NSP importer reads program 0 only, so a dump folder of program 2 was made with a local change (see Open).

## English

The collection's launcher starts the game with `--region ww --lang en`, and the profile's `game_args` carries it. The game then mounts the DLC itself (`romdlc1:`) and reads `ww/dat_compressed.*`. Without the arguments it takes the Japanese data of the update (`config/mgs4.ini` has `region = jp`). Setting `region` to `ww` in the ini instead does not work: the game asks for `ww/dat_uncompressed.*`, which do not exist, and crashes.

## Shaders

998 shaders: 983 from the game's VPAK archives (`common/shaders/vfp_Switch.<n>.pak`, read by `shader_split.py`'s `vpak_shaders`) and 15 in `main`. The tables rebuild byte for byte from the RomFS and `main` with the VPAK reader.

## Open

- The NSP importer does not read program 2, so a player cannot add the game yet.
- The game's speed at 60 is checked only on the opening, the menus and the first scenes, and frame times at 30 were not measured.
- Shaders may be missing in scenes not played; a missing one logs `[RED] vk: shader ... not in the library`.
- `NVN unimplemented function called: nvnQueueBuilderGetMemorySize` and `vk: buffer → texture copy of a packed depth-stencil texture (format 0x35) is not on Vulkan yet` are logged; neither was seen to change the picture.
- The Qualcomm system driver and other languages are not tested.
- The builds of the current update were not compared.

## Found on this game

- The VPAK shader archives: [Shaders reference](../../../docs/reference/shaders.md) (the entry for MGS4's VPAK archives).
