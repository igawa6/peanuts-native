# METAL GEAR SOLID 4: Guns of the Patriots

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

From **METAL GEAR SOLID: MASTER COLLECTION Vol. 2**, SDK 18. Konami's own engine on **NVN**, with Unity only in the collection's launcher. Base `v0`. Modules `main` and `sdk`.

## Which program

The collection's application `0100D0B01C4F4000` is a Unity launcher (program 0). The game itself is **program 2** of the update, program ID `0100D0B01C4F4002` (about 17.5 GB), and the profile is keyed by that ID. The launcher starts the game with `oe::ExecuteProgram(2)`, which the host does not support, so the game is run directly from a dump folder holding program 2's `exefs` and `romfs`, with the collection's multilingual DLC (`0100D0B01C4F5001`, the `ww/` data) in the folder's `dlc`. The NSP importer reads program 0 only, so a dump folder of program 2 was made with a local change that is not part of this note (marked open).

## Status

- **Current:** boots and plays on an Odin 2 Portal (Snapdragon 8 Gen 2, 8 GB, Android 13) on the Mesa Turnip driver (T30, driver ID 18). The tester played it in English at 60 fps, 1080p docked and 720p handheld (2026-12-02), and confirmed Snake's suit and the rest draw right. A fresh run on 2026-12-03 reached the frame loop at a median of 60.0 fps (49.5 to 60.1, 8 readings; frame time p50 16.64 ms), about 1.2 GB of memory, no `CRASH`.
- **Two `[RED]` lines in that run:** `NVN unimplemented function called: nvnQueueBuilderGetMemorySize`, and `vk: buffer → texture copy of a packed depth-stencil texture (format 0x35) is not on Vulkan yet`. Neither stopped the game or was seen to change the picture; they are open.
- **Frame rate:** 60 fps by default and 30 fps as a choice (see Frame rate).
- **Not tested:** the system GPU driver, the logic's speed at 60 in every scene (only the opening, the menus and the first scenes were checked), the 30 fps choice by the author (the tester confirmed it works), other languages, a Mac or iOS run.

## Builds

| Version | Display | `main` build ID |
|---|---|---|
| `v0` | not known | `3e7443aca182388f98e13069311fb51f` |

## English

The collection's launcher starts the game with `--region ww --lang en`, and the profile's `game_args` carries it. The game then mounts the DLC itself (`romdlc1:`) and reads `ww/dat_compressed.*`. Without the arguments it takes the Japanese data of the update (`config/mgs4.ini` has `region = jp`). Setting `region` to `ww` in the ini instead does not work: the game asks for `ww/dat_uncompressed.*`, which do not exist, and crashes.

## Shaders

- **Current:** 998 shaders: 983 from the game's VPAK archives (`common/shaders/vfp_Switch.<n>.pak`, read by `shader_split.py`'s `vpak_shaders`) and 15 in `main`. The game compiles nothing at run time, so every shader it draws with is in these files.
- **Rebuilt from the repository:** with the VPAK reader (its own pull request, not in `dev` when this note was written) the split of the RomFS and `main` gives all four tables byte for byte as committed (Python 3.14 with `lz4` and `capstone`, about 12 minutes). The host's saved shaders (`DM_NVN_SHDUMP`) are not needed.

## Memory

`main` sets its heap to at most the pool minus 64 MB minus 544 MB of bss (counted as used memory), so the profile reserves a 2,816 MB heap region (`mem_reserve 0xe0000000`). The NPDM declares no system resource (`sys_resource 0x0`): `IsVirtualAddressMemoryEnabled` is false, as on Horizon.

## Frame rate

- **Cause (30 fps):** the engine's frame limit getter (`main+0x114474`) reads the config key of its platform: `FPSLimiter.FPS_PC`, `FPS_PS5`, `FPS_XSX` and `FPS_XSS` are 60 in `config/mgs4.scalability*.ini`, and the Switch's `FPSLimiter.FPS_NX` is 30, which the game returns when it is set and also when it is empty (the constant at `main+0x114554`). The game also asks for present interval 2 on the Switch whatever the limiter says.
- **Fix:** `patches.py` makes the Switch path always return 60 (two instructions, build keyed, original bytes asserted), so the file stays the player's own, and the profile sets `present_interval display` (one frame per display tick; the engine steps its logic by time, as its 60 fps modes on the other platforms), `fps_limit 60` and `fps_modes 30,60`. The rate is then the host's frame limit: 60, or 30 as a choice.
- **A workaround on a console constant:** marked in `patches.py` and its `BINDING`. The logic's speed at 60 is verified only on the opening, the menus and the first scenes.

## Open

- Possibly missing shaders: all 998 come from the game's own archives and `main`, and the tester saw none missing, but the game was not played through. A shader the library lacks would log `[RED] vk: shader ... not in the library` and skip those draws; none was seen so far, and we hope there are none.
- The two `[RED]` lines above.
- The NSP importer does not read program 2 (needs its own change).
- The logic's speed at 60 in later scenes; other languages; the system GPU driver.
- Only the tables of the build above; the update's own builds were not compared.

## Found on this game

- The VPAK shader archives: [Shaders reference](../../../docs/reference/shaders.md) (the entry for MGS4's VPAK archives).
