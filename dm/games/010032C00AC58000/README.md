# Dragon's Dogma: Dark Arisen

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Base game `v0` (1.0.0) and update `v65536` (1.0.1), SDK 6.4.0. Capcom's **MT Framework** on **NVN**, with a movie player in `subsdk0` (`NintendoSDK_movie`). Modules `main`, `subsdk0` and `sdk` (`sdk` and `subsdk0` have the same build ID in both versions; only `main` differs). The profile's tables and note were made on 1.0.1.

## Status

- **Current:** plays on an Odin 2 Portal (Snapdragon 8 Gen 2, Android 13) on the Mesa Turnip driver (T30, `26.3.0-T30-1.4.359`, driver ID 18): 1.0.0 boots to `nnMain` and ran past 16,000 frames, 1.0.1 past 6,000, with no `CRASH` and no missing shader in either log (`[vk] pace`, 2026-11-29).
- **Frame rate:** the game presents every frame at interval 1 and caps itself at 30 fps in the world (about 4 ms of GPU a frame; it runs at 60 in the menus). Making it run at 60 is **not solved**: see Frame rate below.
- **Not tested:** the system GPU driver (left out on purpose), the 1.0.1 run on the game's own 1.0.1 RomFS (see Open), a Mac or iOS run, DLC.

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

- **Cause (30 fps):** the in-world cap is a float in a global object: an Atmosphère 60 / 30 FPS cheat set for 1.0.1 (the tester's, named for `main`'s build ID `2CDB9B9D70010E88`) follows the pointer at `main+0x24924D8`, adds `0x504C`, and stores `60.0` (`0x42700000`) or `30.0` (`0x41F00000`) there.
- **That cheat is not safe here, so the profile does not ship it:** launched with the cheat on, the game crashed at start on every try (4 runs, `CRASH sig=11 pc=main+0xeeddbc`, in a loop over an array of object pointers). The faulting address is a game pointer whose upper half was overwritten by the cheat's float (`0x42700000` shows as `0x70...` once the top byte is ignored, `0x41F00000` as `0xf0...`): the 4-byte store lands on a pointer, so the object the cheat finds at that global is not, at that moment, the one with the cap at `+0x504C`. The cheat engine reported `write at guest address 0x504c fails (not mapped)` while the global was still null, then wrote once it was not.
- **Not confirmed:** that the cheat ever changed the in-world cap. A short test reached about 6,300 frames (menus, which run at 60 either way), not the scene that holds 30.
- **Open:** a native 30 / 60 choice. It needs the real address of the cap found in this build and written only once the object is valid, as the host does for other games' engine limits (`hle_fpslock.c`).

## Open

- **RomFS of 1.0.1:** the 1.0.1 run used 1.0.0's RomFS (the pack's `romfs` row was pointed at `base/romfs` on the phone). The update may change data files; nothing wrong was seen, but 1.0.1's own RomFS was not extracted or compared.

## Found on this game

- The first `SetHeapSize` failure with modules above the default used memory: `mem_used` in [dm/games/README.md](../README.md#keys), as for Hyrule Warriors: Age of Calamity.
