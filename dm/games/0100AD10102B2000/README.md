# BioShock Remastered (`0100AD10102B2000`)

Update 1.0.3 (`v131072`) over the base game (`v0`). Nintendo SDK 9.3.1, BioShock's own Unreal Engine 2.5 branch (package tag `c1832a9e`, version 142, licensee 56) on NVN, with Havok physics and FMOD audio. Modules `main` and `sdk`; the update replaces both (its `sdk` is the SDK 21.4.4 build of [Tales of Eternia Remastered](../010006E0230AC000/README.md)).

## Status

Plays on Android through the first two levels (Welcome to Rapture, Medical Pavilion) and into the third, on Turnip and on Qualcomm's driver, at the 30 fps the game holds by itself (present interval 2; the launcher starts at 60). 3D scenes, lighting, the HUD and audio draw and play. No frame rate cap is offered: the game paces itself. Areas whose shaders were not yet captured show black where those draws are dropped (Shaders).

## Tested on

All on an **AYN Thor** (Snapdragon 8 Gen 2, Adreno 740, 14.9 GiB RAM, Android 13), host commit `8d8214e74b60`, test app `dev.nxnative.android.peanutstest`:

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

The game's shaders are in no file the PC split reads: a full split of the RomFS finds only the 8 in `main`. The map files (`.bsm`, Unreal packages of 32 KB zlib chunks), `.u` packages, `bulkcontent/bulkpatch1.blk` and `.gsc` (compressed Flash) hold no NVN control section or code area, raw or zlib-decoded. The tables are therefore from the host's run-time capture (`DM_NVN_SHDUMP` in the test app's `env.txt`, [SHADERS.md](../../../peanuts-docs/development/android/SHADERS.md)): 3,382 captured shaders plus the 8 in `main`, from play through levels 1 and 2 and the start of level 3. Each new area's shaders are saved on its first visit and draw after the next split; until then those draws are dropped and show black. No `shader_files.tsv`: there is no game file to target.

The split also reports one `6-resi.bsm` chunk it cannot read (a length past the end of the file); the map files hold no shaders, so nothing is lost.

## Open

- **Shader coverage:** levels after the start of level 3 (Neptune's Bounty onward) are not captured, so they will show black areas until someone plays them with the capture on. The game's container format for its shaders is not identified, so the PC split cannot read them.
- **Smoke route:** [`smoke.tsv`](smoke.tsv) is written from a recorded run's video and log (presses timed from the video); the regression harness has not run it yet.
- **Prewarm seed:** no `vk_pipelines.keys` from a fresh cache yet.
- **Frame rate:** only the game's own 30 fps was measured; the game speed (10 game seconds in 10 s) was not timed.
- **Qualcomm's driver:** the one `libart-compiler.so` crash above is not explained.
- **Network:** the game asks for the `ssl` service, which the host does not serve; play is not affected.
- **On-device Prepare** and a targeted split were not tried.
