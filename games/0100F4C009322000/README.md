# Pikmin 3 Deluxe (`0100F4C009322000`)
<!-- games table row: sdk=8.2.0 | engine=Nintendo (agl), 32-bit -->

Update 1.2.0 (`v327680`). A **32-bit** (AArch32) game: `main.npdm` flags 0x04.
Prepare translates its modules with the a32 translator ([`packer/a32`](../../packer/a32/README.md))
and the app's host runs them through `engine/host/a32`. Modules `main`, `subsdk0` and `sdk`
(a full 32-bit SDK).

## Status

Playable on one phone. Title, menus, movies with sound, story mode (the first areas, several sessions) and missions
were played. 30 fps, the game's own rate, on the title and in play; heavier scenes can drop below it. Stick to picture:
110 ms median (99 to 124, 13 tries). The text is English (the default language).

60 and 120 fps: not offered. The game's logic runs once per frame with constants made for 30 fps, so a higher rate alone
speeds the game up.

## Tested on

2026-12-15, Retroid Pocket Duo (Adreno 722, 8 GB, Android 16), Turnip Duo v5.1 (Mesa 27.0.0-devel). The
phone's own Prepare made the pack from a `.nup`: 9 min for the code, 1 min for the split, 1 min for the shaders, and the
code is byte-identical to a PC's (`scripts/pack_android.py`). That pack ran the smoke route: 30 fps, no crash. The
story's first minutes and the menus ran with the PC's pack, 1.8 GB of memory (PSS) in the first area. The longer play
sessions were on builds before it.

## Builds

| Update | Version | `main` | State |
|---|---|---|---|
| 1.2.0 | `v327680` | `d467f5ad367bbee88c51f8c468143cf2` | plays; the package the shader tables come from |

The base game and other updates are not listed and were not tried.

## Open

- The phone's own Prepare on another phone, and from an unpacked dump folder.
- Saving in story mode: no story save was seen yet, the play so far ended before the first one.
- Qualcomm's driver since the rendering fixes.
- German and the other languages, co-op, later areas, a run of an hour or more, the memory peak.

## What it needs

| Setting | Where | Why |
|---|---|---|
| `modules main subsdk0 sdk` | [`game.tsv`](game.tsv) | `main` imports from all three |
| `baseline 4` | `game.tsv` | the current defaults; stick to picture went from 155 to 110 ms |
| `option DM_VK_TU_LATE_PREAMBLE` | `game.tsv`, on by default on Turnip | corners of buttons, dialogs and plates were torn ([entry](../../peanuts-docs/reference/rendering.md#interface-boxes-torn-at-their-corners-changing-each-frame-android-turnip)) |
| `option DM_P3_NO_DOF` | `game.tsv`, off by default | No depth of field: agl's blur draw (main+0x103f678) returns at once |
| `romfs_marker System` | `game.tsv` | provisional, not checked against the RomFS (only the iOS build reads it) |
| memory rows | `game.tsv` | the 64-bit layout's defaults; the 32-bit host lays out its own regions below 4 GB and does not read them |

The shader library is built from the tables here: 11,159 shaders (3 compute, 46
geometry, 4,047 vertex, 7,063 pixel), split from the BNSH / BAHS in the RomFS and
main.

## Found on this game

- [Light maps that go black after four seconds out of use](../../peanuts-docs/reference/rendering.md#light-maps-that-go-black-after-four-seconds-out-of-use-android)
- [Interface boxes torn at their corners](../../peanuts-docs/reference/rendering.md#interface-boxes-torn-at-their-corners-changing-each-frame-android-turnip)
