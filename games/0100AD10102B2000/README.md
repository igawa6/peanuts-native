# BioShock Remastered (`0100AD10102B2000`)
<!-- games table row: sdk=9.3.1 | engine=Unreal Engine 2.5 (BioShock's branch), Havok, FMOD -->

Update 1.0.3 (`v131072`) over the base game (`v0`). Nintendo SDK 9.3.1, BioShock's own Unreal Engine 2.5 branch (package tag `c1832a9e`, version 142, licensee 56) on NVN, with Havok physics and FMOD audio. Modules `main` and `sdk`; the update replaces both (its `sdk` is the SDK 21.4.4 build of [Tales of Eternia Remastered](../010006E0230AC000/README.md)).

## Status

Earlier builds with a gameplay-captured shader library played on Android through the first two levels (Welcome to Rapture, Medical Pavilion) and into the third, on Turnip and on Qualcomm's driver, at the 30 fps the game holds by itself (present interval 2; the launcher starts at 60). 3D scenes, lighting, the HUD and audio drew and played. Some uncaptured areas showed black draws in those builds.

With the file-backed library below and a 60 fps cap (`present_interval display`, `fps_limit 60`), it played on a Retroid Pocket G2 at 720p: median 60 fps over 13.8 minutes of play, 144 of 165 five-second windows at 59.5 fps or more. One stretch of about 100 s, just before leaving the bathysphere, ran at 42 to 57 fps with the GPU at 17 to 23 ms a frame; more than 8 minutes after it held 60. The cap is marked experimental (`fps_limit_present 1`); Game owned keeps the game's own 30 fps.

## Tested on

On a **Retroid Pocket G2** (SG6275P, 8 GB RAM, Android 15), dev `d18b37c09` with the `shadercache.nx` reader of #3132, a local test app, performance mode:

- **Turnip 27.0.0-R2** (driver ID 18), update 1.0.3, the 20,427-shader file-backed library, 60 fps cap: about 16 minutes (56,844 frames), 13.8 of them play at 720p (the frame rates are in Status), 3,117 graphics pipelines (0 failed), memory peak 3,308 MiB, no crash. A short try at 1080p gave 53 to 58 fps.

@EctoInkDev's check of the same library (#3120, 14 December, device not named, the game's own 30 fps): the title, the New Game opening, the Museum of Orphaned Concepts and the Additional Content drew normally; no crash, missing shader or failed pipeline.

On an **AYN Thor** (Snapdragon 8 Gen 2, Adreno 740, 14.9 GiB RAM, Android 13), host commit `8d8214e74b60`, test app `dev.nxnative.android.peanutstest`:

- **Turnip T31v2** (PurpleVK 27.0.0-devel, `git-4679de8e41`, driver ID 18), update 1.0.3 (`PN_BUILD_ID 0201A62E…`), 3,390-shader library: about 7.8 minutes in level 2, median 29.9 fps over 94 five-second windows, slowest window 24.2 fps, 3,696 graphics pipelines (0 failed), no crash.
- **Qualcomm's driver** (build `69e13475cb`, `0x802a4035`), update 1.0.3: about 30 minutes (53,863 frames) into the middle of level 2, median 29.9 fps over 360 windows, slowest window 17.9 fps, no crash.
- **Turnip T31v2**, update 1.0.3, 3,393-shader library, a New Game from the title (the smoke route's run): about 12.8 minutes (22,999 frames) through the opening to the lighthouse and beyond, 29.9 fps, no crash.
- **Turnip T31v2**, base game 1.0.0, 1,673-shader library: 37 minutes through the end of level 1, median 29.9 fps over 441 windows, slowest 25.6 fps, no crash.
- Once on Qualcomm's driver (base game, 7 s after start): `SIGSEGV` at `0x10` in `libart-compiler.so+0x3f2c20` on a host thread, not in the game or the GPU driver. Not reproduced in the later runs on that driver (90 s and 30 minutes).

## Builds

- `v131072` (`1.0.3`): `main=0201a62eae00999730fd53af2bf2533d`, `sdk=148394139d9d26ca8afd5c9ba5d30601`. The packed version.
- `v0` (`1.0.0`): `main=41d32bae56486c24c4bd70c97a41b1a2`, `sdk=ad3fdfbd62a5f4b082d385ffe420d440` (BioShock Infinite's `sdk`). Holds only the first two levels; the rest of the game is in the update.
- A `.nup` made from base and update drops the base's own `exefs` and RomFS files the update replaces.

## Memory

`mem_used 0x8000000`: without it, `nninitStartup` stops at once with `SetHeapSize 0xc9400000 + modules 0x4200000 > app pool 0xcd500000`. BioShock Infinite needs the same value. `mem_reserve` and `mem_alias` are the NSP script's guesses and not measured.

## Shaders

Update 1.0.3 has `shadercache.nx`: version 13, 5,557 zlib blocks containing 20,419 distinct NVN shaders. The reader joins the blocks before looking for records, since records cross their boundaries. With the 8 in `main`, the file-backed split finds 20,427 keys. All 3,382 keys previously captured at run time are also in the cache. The regenerated tables and `shader_files.tsv` target the cache, rather than scanning every map. Full and targeted splits of the same 1.0.3 shader inputs gave identical tables. Coverage beyond the previously played areas still needs a game test.

The split also reports one `6-resi.bsm` chunk it cannot read (a length past the end of the file); the map files hold no shaders, so nothing is lost.

## Open

- **Shader coverage:** the file-backed cache includes all previously captured shaders and many more, but it has only been played through the opening and the start of the game: levels after the start of level 3 (Neptune's Bounty onward) have not been tested with it.
- **Smoke route:** [`smoke.tsv`](smoke.tsv) is written from a recorded run's video and log (presses timed from the video); the regression harness has not run it yet.
- **Prewarm seed:** no `vk_pipelines.keys` from a fresh cache yet.
- **Frame rate:** the game's own 30 fps and the 60 fps cap were measured; a 30 fps cap was not run. The game speed at 60 felt normal in play and was not timed (10 game seconds in 10 s). The drop before leaving the bathysphere is GPU time; which pass costs it is not known.
- **Qualcomm's driver:** the one `libart-compiler.so` crash above is not explained.
- **Network:** the game asks for the `ssl` service, which the host does not serve; play is not affected.
- **On-device Prepare:** the earlier capture-based profile stopped on `6-resi.bsm` during a full scan. With the targeted split, @EctoInkDev's Prepare in a test app read only the cache, translated all 20,427 shaders and completed the pack (#3120).
