# GOD EATER 3

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Update `v720896`, SDK 6.4.2 (the display version is not known: a dump has no control data). Bandai Namco's own engine on **NVN** with CRIWARE (movies), Pia / NEX (network) and a movie player in `subsdk0` (`NintendoSDK_movie`). Modules `main`, `subsdk0` and `sdk`. The files are Ryujinx's extraction with the update applied (the RomFS has `archive_patch10.*` beside `archive00` and `archive01`), so the profile registers the update only.

## Status

- **Current:** plays on an Odin 2 Portal (Snapdragon 8 Gen 2, Android 13) on the Mesa Turnip driver (T30, driver ID 18): boots to `nnMain`, ran past 19,000 frames with no `CRASH` (on the 4,864-shader library of the second round), and presents at 60.3 fps with the profile's `present_interval display`. The tester reports 60 fps normal and stable.
- **Name entry:** on the phone the character-creation name and codename fields take the typed name and keep it. That needs two other changes, each its own pull request: the launcher's text input box following the game's A / B mapping (it used to close at once), and the profile key `ikb_finished off` (below), which stops the host's finished-keyboard callback from being read by the game as a cancel.
- **Not checked:** the system GPU driver (left out on purpose); the dual screen companion; that every enemy and weapon part draws with the final 5,547-shader library (see Open); a Mac or iOS run; DLC.

## Build

| Version | `main` build ID |
|---|---|
| `v720896` | `c0f144f5139f542ef1aedc8cdfe34251` |

## RomFS

43 files, 15.2 GB: 32 CRI `.usm` movies (3.3 GB) and three archive sets in `resource/target/nx/pack/mount/retail/` (`archive00`, `archive01`, `archive_patch10`, each a `.pk` data file of zlib streams, a `.pkh` index and a `.pfs`), plus two `.ini` files.

## Shaders

- **Current:** 5,547 shaders (4 compute, 5,048 pixel, 495 vertex), all valid for `spirv-val`. **4,735 are in `main`.** The other 812 are `BNSH` shader archives inside the zlib streams of the `.pk` files (a `KPKy` container whose first member is a `BNSH`): 87,125 streams in the three archive sets, 503 holding a `BNSH` (111 in `archive_patch10`, 392 in `archive00`, none in `archive01`).
- **How they were found:** the game never compiles shaders at run time (its GLSLC imports are weak and unbound) and `shader_split.py` has no reader for the `.pk` format. The first library was captured from the phone (`DM_NVN_SHDUMP`, 204 shaders over three play sessions); unpacking the archives then found all 204 and 673 more. The tables of the profile are the split's run over `main` and the unpacked streams.
- **Open:** the unpacking is a script outside the repository (it scans each `.pk` for zlib streams and keeps those with a `BNSH`), so the `source` column of `shader_map.tsv` names its output folder (`pk_shaders/…`), not a RomFS file, and a clean checkout cannot rebuild these tables. A reader for the `.pk` / `.pkh` pair in `shader_split.py` is still to be written.

## Memory

`mem_used 0x6000000`: `main` sizes its heap as the pool minus the used memory (64 MB by default) and 97 MB, and its modules plus bss are 190 MB (`0xBE00000`), so the first `SetHeapSize` failed with ResultLimitReached and `nninitStartup` aborted. At least `0x5D00000` fits; 3 MB of margin.

## Frame rate

The game presents with interval 2 (30 fps on the Switch) and its logic steps by time. `present_interval display` presents one frame per display tick, and `fps_limit 60` lets the launcher offer the frame limits 60 / 45 / 40 / 30. On the Odin the profile alone gives 60.3 fps (interval 1, GPU busy about 2.5 ms); the cap set to 30 with the app's own control gave 30.0 and 29.8 fps, and back to default 60.3. The tester reports normal speed at 60.

## Open

- **Enemies and weapon parts:** with the 4,864-shader library of the second round the log showed 10 vertex shaders missing and the tester saw enemies and parts of the weapon invisible; the library was then rebuilt from the archives (5,547 shaders) and started, but its run was not read or reported on.
- **The `.pk` reader** above, the display version, and the system driver.

## Found on this game

- Shaders held as `BNSH` inside zlib streams of a proprietary pack format, found by capturing from the phone and then locating the captured bytes in the archives: [A file no reader reads](../../../docs/reference/shaders.md#a-file-no-reader-reads) (no entry for this mechanism yet).
- The first `SetHeapSize` failure with modules above the default used memory: `mem_used` in [dm/games/README.md](../README.md#keys).
