# GUNDAM BREAKER 4

Base game (`v0`; the display version is not known: a dump has no control data), SDK 12. **Unreal Engine** on **NVN** (`GB4/Content/Paks/pakchunk0-Switch.pak`). Modules `main`, `subsdk0` and `sdk`.

## Status

- **Current:** boots and plays on an Odin 2 Portal (Snapdragon 8 Gen 2, 8 GB, Android 13) on the Mesa Turnip driver (T30, driver ID 18). The tester reports it runs well. A fresh run on 2026-12-03 reached the game's language menu with no `CRASH` and no `[RED]` line, at 30.0 fps with the profile as it was and 60.1 fps (frame time p50 16.7 ms) with `fps_target 60`; about 1.8 GB of memory.
- **Frame rate:** the game sets present interval 2, which is 30 fps. The host finds the Unreal console variables `t.MaxFPS` and `rhi.SyncInterval` in this build, and `fps_target 60` makes it write 60 and interval 1 (the log says `Unreal rhi.SyncInterval ... 2 → 1 vsyncs`). This is the general mechanism of the other Unreal profiles, not a patch. 30 fps stays a choice.
- **Not tested:** the speed of the game's logic at 60 (only the language menu was timed in the last run; a game that counts frames would run fast), the system GPU driver, a Mac or iOS run, DLC (the game sees none).

## Builds

| Version | Display | `main` build ID |
|---|---|---|
| `v0` | not known | `0ff5cf27929e07f9f7e2512241010081` |

## Shaders

15,950 shaders (11,724 pixel, 3,054 vertex, 1,112 compute, 60 geometry) from the pak's shader code archives (`ShaderArchive-Global-` and `ShaderArchive-`, `shader_groups`). The tables were not rebuilt from a clean checkout for this note (marked open).

## Memory

An Unreal title: `nninitStartup` reserves a 62 GB address region and its allocator takes 37 GB of it, so the profile keeps a 64 GB alias region and the rewriter cuts the allocator. The NPDM declares 80 MB of system resource (`sys_resource 0x5000000`).

## Open

- The logic's speed at 60 fps in play, beyond the language menu.
- The shader tables were not rebuilt from a clean checkout for this note.
- One build, one driver, one phone.
