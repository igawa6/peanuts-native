# Patapon 1+2 Replay (`01006DC020DB8000`)

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

The base game, SDK 18.3.2. Unity 2022.3.52f1 IL2CPP on NVN. The display version is not known (a dump has no control data; `?` in the `build` row).

## Status

- **Current:** plays on an Odin 2 Portal (Snapdragon 8 Gen 2, Android 13) on the Mesa Turnip driver (T30). I test it at 60 fps and the keyboard input works.
- **Not tested:** the system GPU driver; a long session; a Mac or iOS run.

## Builds

| Module | Build ID |
|---|---|
| `main` | `37182df10df0f74166a88c8ccfa8ab89` |
| `subsdk0` | `14765b1d77b12d8654ea87a61c65e2b1` |
| `sdk` | `f118ae1c2e7728471aaf1a0d58484968` |

## Shaders

- **Current:** `shader_split.py` finds 2,900 shaders in the game's files with no new reader and no `[RED]` line.

## Memory

`mem_alias 0x400000000` and `mem_reserve 0x428000000` (16 GB of alias space). With the survey's default (4.375 GB) a Unity IL2CPP game of this kind runs out of alias space early: its allocator takes about 3.1 GB, later blocks come back null and the game writes at address 0.

## Open

- **Open:** the title in `name` is my reading of the game; a dump has no control data to take it from.
- **Open:** the speed of the rhythm timing at a lower frame limit.
