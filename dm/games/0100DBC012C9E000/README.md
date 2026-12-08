# Beyond Blue (`0100DBC012C9E000`)

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

The base game, SDK 12.3.7. Unity 2020.3.17f1 IL2CPP on NVN. The display version is not known (a dump has no control data; `?` in the `build` row).

## Status

- **Current:** plays on an Odin 2 Portal (Snapdragon 8 Gen 2, Android 13) on the Mesa Turnip driver (T30). I test it: it runs at 60 fps and everything works, also with my settings mods on, which cost some speed.
- **Not tested:** the system GPU driver; a long session; a Mac or iOS run.

## Builds

| Module | Build ID |
|---|---|
| `main` | `f0b577075f1da6492abf06d7d28f4ed0` |
| `subsdk0` | `bffed55ea46c1b48ddeabcacdfbf81bf` |
| `sdk` | `56ec24747ec9e7f19b3efb062483a19d` |

## Shaders

- **Current:** `shader_split.py` finds 66,524 shaders in the game's files with no new reader and no `[RED]` line.

## Memory

`mem_alias 0x400000000` and `mem_reserve 0x428000000` (16 GB of alias space). With the survey's default (4.375 GB) a Unity IL2CPP game of this kind runs out of alias space early: its allocator takes about 3.1 GB, later blocks come back null and the game writes at address 0.

`app_pool 0x120000000` (4.5 GB): with full resolution textures, larger shadow maps and 4x MSAA the default 3.2 GB pool filled up (`MapPhysicalMemory refused, the application pool is full`). On an 8 GB phone this leaves little free memory, so a long session with all mods on may be closed by Android.

## Quality settings

The game has one quality level, "Switch", in `Data/globalgamemanagers`: texture quality 1 (half resolution), anisotropic filtering off per texture, and its shadow, LOD bias and anti-aliasing values. Settings mods that change these in place work (draw distance, shadows, sharp textures, full resolution textures, MSAA 2x / 4x). The mods are not part of the repository; the mod format is a separate change.

TAA and SMAA: the Post Processing shaders are in the build, but the mode is set on each camera inside compressed Addressables bundles, so a settings mod cannot reach it.

## Open

- **Open:** whether `app_pool` is needed with the game's own settings (it was raised for the mods).
