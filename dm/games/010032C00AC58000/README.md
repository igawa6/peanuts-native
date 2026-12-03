# Dragon's Dogma: Dark Arisen

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Base game `v0` (1.0.0) and update `v65536` (1.0.1), SDK 6.4.0. Capcom's **MT Framework** on **NVN**, with a movie player in `subsdk0` (`NintendoSDK_movie`). Modules `main`, `subsdk0` and `sdk` (`sdk` and `subsdk0` have the same build ID in both versions; only `main` differs). The profile's tables and note were made on 1.0.1.

## Status

- **Current:** plays on an Odin 2 Portal (Snapdragon 8 Gen 2, Android 13) on the Mesa Turnip driver (T30, `26.3.0-T30-1.4.359`, driver ID 18): 1.0.0 boots to `nnMain` and ran past 16,000 frames, 1.0.1 past 6,000, with no `CRASH` and no missing shader in either log (`[vk] pace`, 2026-11-29).
- **Frame rate:** 1.0.1 runs at a native 30 or 60 fps (Game › Frame rate, 60 by default): in the log the host's row reads the game's cap and writes the target (`MT Framework target frame rate 30 → 60 fps`), and the pace stayed at 60.0 fps over more than 18,000 frames (about 5 minutes) with no crash; the tester reports both rates working. 1.0.0 keeps the game's own rate (30 in the world).
- **Not tested:** the system GPU driver (left out on purpose), the 1.0.1 run on the game's own 1.0.1 RomFS (see Open), the dual screen companion, a Mac or iOS run, DLC.

## Builds

| Version | Display | `main` build ID |
|---|---|---|
| `v0` | 1.0.0 | `deb6b520bb1e0352eaae90aac407fe08` |
| `v65536` | 1.0.1 | `2cdb9b9d70010e887bc8eab8ce61b025` |

`package` is `v65536`. The 1.0.0 `main` was brought up first (it showed the same shader and memory behaviour).

## Shaders

- **Current:** 31,902 shaders (15,951 vertex, 15,951 pixel), all translated and valid for `spirv-val`; the library is 233.8 MB. They are the engine's SPK shader packages, which `shader_split.py`'s MT Framework reader (`mtarc_members`, `mtspk_shaders`) finds in the ARC archives (`shader_groups /nativeNX/=nativenx`); this game's version-7 archives have 0x50-byte entries, which the reader detects.
- **Oodle entries:** about 12 % of the 346,025 archive entries are Oodle Kraken streams (their first byte is `0x8c`: models, textures, sound). The reader decodes with zlib, so a split run prints `unreadable … incorrect header check` for 8,505 archives and ends with one `[RED]` summary line ("their shaders are left out"). None of the game's shader packages is lost: a reader that skips those entries reads the same 31,902 shaders (checked: the four tables are identical). Marked open: an SPK that follows an Oodle entry in the same archive would be missed.

## Memory

`mem_used 0x4800000`: `main` sizes its heap as the pool minus the used memory (64 MB by default), and its modules are 68 MB (`0x4400000`), so the first `SetHeapSize` failed with ResultLimitReached and the game crashed at start. Any value from `0x4400000` fits; 4 MB of margin.

## Frame rate

- **Cause (30 fps):** the game presents every frame at interval 1 and caps itself at 30 fps in the world. The cap is a float at `+0x504C` of the object behind the global `[main+0x24924D8]` in 1.0.1: a tester's Atmosphère 60 / 30 FPS cheat set for that build (named for `main`'s build ID `2CDB9B9D70010E88`) loads that pointer, adds `0x504C` and stores `60.0` or `30.0`.
- **Fix:** a row in `hle_fpslock.c` for 1.0.1's `main` (the host's per-build table of engine frame limits) writes the profile's `fps_target` (or the launcher's choice) there once per present, when the field holds a plausible rate (10 to 120). The game rewrites the value itself: the log shows it at 30 and once at 120, and the host puts it back to the target each time.
- **Why not the cheat:** launched with the cheat on, the game crashed at start on every try (4 runs, `CRASH sig=11 pc=main+0xeeddbc`, in a loop over an array of object pointers). The faulting address is a game pointer whose upper half was overwritten by the cheat's float (`0x42700000` shows as `0x70...` once the top byte is ignored, `0x41F00000` as `0xf0...`): the cheat stores from the first frame, while the global points at something that is not yet the object. The row waits until the field holds a rate, so it cannot write there. Not shipped: the cheat file.
- **Not checked:** 1.0.0 (no row), whether the game's logic stays at the right speed beyond what the tester saw, the system GPU driver, and the dual screen companion.

## Open

- **RomFS of 1.0.1:** the 1.0.1 run used 1.0.0's RomFS (the pack's `romfs` row was pointed at `base/romfs` on the phone). The update may change data files; nothing wrong was seen, but 1.0.1's own RomFS was not extracted or compared.

## Found on this game

- The first `SetHeapSize` failure with modules above the default used memory: `mem_used` in [dm/games/README.md](../README.md#keys), as for Hyrule Warriors: Age of Calamity.
