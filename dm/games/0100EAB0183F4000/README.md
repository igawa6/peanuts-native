# Harvest Moon: The Winds of Anthos (`0100EAB0183F4000`)

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

The base game, SDK 14.3.0. Unity 2022.1.3f1 IL2CPP on NVN. The display version is not known (a dump has no control data; `?` in the `build` row).

## Status

- **Current:** plays on an AYN Odin 2 Portal (1080p OLED 120 Hz, Snapdragon 8 Gen 2, 8 GB RAM, Android 13) on the Mesa Turnip driver (Mr Purple T30). I test it: 60 fps, and the keyboard input works.
- **Not tested:** the system GPU driver; a long session; a Mac or iOS run.

## Builds

| Module | Build ID |
|---|---|
| `main` | `a753e6cfc9a3a3d9b4fe564fb52e1fb2` |
| `subsdk0` | `c781dd63daf0ddcdb9975da50a198f93` |
| `sdk` | `2aef2cffb104ee7c9e212fd2f4c731e9` |

## Shaders

- **Current:** `shader_split.py` finds 134,982 shaders in the game's files with no new reader and no `[RED]` line.

## Memory

`mem_alias 0x400000000` and `mem_reserve 0x428000000` (16 GB of alias space). With the survey's default (4.375 GB) a Unity IL2CPP game of this kind runs out of alias space early: its allocator takes about 3.1 GB, later blocks come back null and the game writes at address 0.

## Rewriter

**Resolved:** `main+0x443b18` is an interface dispatch thunk that loads its target with `ldp x18, x17` and has trap padding after the `br` ([the reference entry](../../../peanuts-docs/reference/rewriter.md#a-tail-call-thunk-that-loads-its-target-with-ldp)).

## Camera

The free camera turns slowly and keeps gliding after the stick is released. The glide is the game's own design: `cam.FreeCameraBehavior.ExternalUpdate` eases the last input to zero over the camera model's `AfterGlowMoveTime`.

The [Camera Options mod](../../../peanuts/mods/0100EAB0183F4000/README.md) adds faster speeds and removes the glide, as cheat switches that apply while the game runs. They need the app to pass a mod's cheat switches to the host, which is a separate change.

## Found on this game

- [A tail call thunk that loads its target with ldp](../../../peanuts-docs/reference/rewriter.md#a-tail-call-thunk-that-loads-its-target-with-ldp)

## Open

- **Open:** one crash about 36 s after a start, with no cheat on: `SIGSEGV` writing at address 0, `pc=sdk+0x58979c lr=main+0xcfe4e0`. The alias region had reached +5.25 of 16 GB and 1.25 of 3.21 GB of the application pool was mapped. The cause is not known; the next start ran.
