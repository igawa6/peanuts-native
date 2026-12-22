# New Super Mario Bros. U Deluxe (`0100EA80032EA000`)
<!-- games table row: sdk=4.4.0 | engine=Nintendo EPD (sead / agl), 32-bit -->

Update 1.0.2 (`v131072`). A **32-bit** (AArch32) game, SDK 4.4.0, modules `main` and `sdk`.
Prepare translates them with the a32 translator ([`packer/a32`](../../packer/a32/README.md)) and the app's
host runs them through `engine/host/a32`.

## Status

Playable on one phone at 60 fps, the game's own rate: the opening, the first levels of Acorn Plains, saving and loading.
The longest stop at a level's start or end is about 0.3 s.

The save with the balloon on its file is the game's own quick save: the game deletes it when it is loaded, so an app closed
without saving again loses it, as on a console.

## Tested on

2026-12-17, Retroid Pocket Duo (Adreno 722, 8 GB, Android 16).

- Turnip Duo v5.1 (Mesa 27.0.0-devel): title, the opening, menus, world map, levels 1-1 and 1-2, the items screen, the
  pause menu, a quick save and its load, a Challenge, and a Mii as the character (a default one and one made in the app, with the heads of firmware 17.0.0).
- Qualcomm's driver (Vulkan 1.3.284): title, menus, world map and level 1-1, 60 fps, the same picture, no interface fix needed.
- The phone's own Prepare from a `.nup`: 4 min 47 s for the code, 23 s for the split, 31 s for the shaders. Its shader
  tables are the profile's and its code is a PC's (`scripts/pack_android.py`), both byte for byte. That pack ran the sessions above, 1.7 to 1.9 GB of memory.

## Builds

| Update | Version | `main` | State |
|---|---|---|---|
| 1.0.2 | `v131072` | `aee6dccc06d9c05b42061e2019123a61` | plays; the package the shader tables come from |

The update carries no RomFS of its own, the files are the base game's. The base alone and other updates were not tried.

## Open

- New Super Luigi U, Boost Rush and Coin Battle, the later worlds, a run of an hour or more.
- Two to four players.
- Languages other than English.
- Other phones.
- One `[RED] vk: color clear of target 0, which is not bound` at each start, with nothing wrong in the picture.

## What it needs

| Setting | Where | Why |
|---|---|---|
| `modules main sdk` | [`game.tsv`](game.tsv) | the game has no other module |
| `baseline 4` | `game.tsv` | the current defaults |
| `option DM_VK_TU_LATE_PREAMBLE` | `game.tsv`, on by default on Turnip | corners of cards, buttons and dialogs, and the coins, were torn ([entry](../../peanuts-docs/reference/rendering.md#interface-boxes-torn-at-their-corners-changing-each-frame-android-turnip)) |
| `tex_alias_formats separate` | `game.tsv` | 60 instead of 53 fps, see [Rendering](#rendering) |
| `romfs_marker Env/env_pack.szs` | `game.tsv` | a file only this game has at that place |
| memory rows | `game.tsv` | the 64-bit layout's defaults; the 32-bit host lays out its own regions below 4 GB and does not read them |

The shader library is built from the tables here: 4,799 shaders (1 compute, 1,341 vertex, 3,457 pixel), 4,759 from the
RomFS and 40 from `main`. Two of them are sead's primitive drawer.

## Rendering

The game makes 10-bit targets (RGB10A2) over the memory of RGBA8 targets it has finished with, at 1920x1080 and
960x540. One image for both formats cannot be compressed, and the host then made every RGBA8 target of those sizes
without compression. The game never reads one through the other, so `tex_alias_formats separate` gives each its own image. At a fixed spot in
level 1-1 on Turnip: 15.7 to 7.5 ms of GPU time a frame, 53 to 60 fps; the world map 6.3 to 5.3 ms.

## Found on this game

- [Full-screen passes and clears twice as slow after a format pair is learned](../../peanuts-docs/reference/rendering.md#full-screen-passes-and-clears-twice-as-slow-after-a-format-pair-is-learned-android)
- [Every level load of a 32-bit game stands still for seconds](../../peanuts-docs/reference/rendering.md#every-level-load-of-a-32-bit-game-stands-still-for-seconds-android)
- [Interface boxes torn at their corners](../../peanuts-docs/reference/rendering.md#interface-boxes-torn-at-their-corners-changing-each-frame-android-turnip)
- [32-bit SDK 4: DeviceSink is command 0xf of 0x128 bytes](../../peanuts-docs/reference/audio.md#32-bit-sdk-4-devicesink-is-command-0xf-of-0x128-bytes)
- [sead's primitive drawer file of a Switch 1 game](../../peanuts-docs/reference/shaders.md#seads-primitive-drawer-file-of-a-switch-1-game)
- [System data stand-in for the MiiModel archive](../../peanuts-docs/reference/services.md#system-data-stand-in-for-the-miimodel-archive): three parts need a blank texture
