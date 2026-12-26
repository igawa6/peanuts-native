# Yo-kai Watch 4++ (`010086C00AF7C000`)
<!-- games table row: sdk=7.3.2 | engine=LEVEL5's engine, CRIWARE -->

Update 2.2.0 (`v917504`) over the base game, Nintendo SDK 7.3.2. LEVEL5's engine with NVN and CRIWARE. Modules `main` and `sdk`; the `sdk` build (`fcf93a41…`) is shared with Super Mario Odyssey and DRAGON QUEST XI S. The update carries the whole game; the base game and the 15 add-ons (`010086C00AF7D001`–`D00E` and the 4++ upgrade pack `D064`) are needed to build the package. The game offers Japanese, Simplified Chinese and Traditional Chinese.

## Status

Runs on the AYN Thor (8 GB, Android 13) at 30 fps and with no `CRASH` or `[RED]` line on both the system driver and **Turnip Gen8 patched V41**:

- About 17 minutes from the title on Turnip: the 4++ title screen (`ver.2.2.0`), New Game, the opening and street exploration (30,889 frames, 6 dropped; log cut while the game was still running).
- About 6.5 minutes from a supplied save on Turnip: the save loaded into a battle, the battle finished and a new area loaded; the user also tested **solo Blasters** and reports that it works (11,689 frames, 1 dropped, 309 pipelines made).
- About 20 minutes on the **system driver** (Qualcomm Adreno, Vulkan 1.3.128): the supplied save's card was shown, "読み込みが終わりました！" and the town loaded, and the game ran at 30 fps (36,887 frames, 3 dropped, footprint 1603 / 1821 / 1984 MiB, GPU 964 / 1146 / 1328 MiB, thermal status 0, worst frame 654 ms). **Shadows render wrongly on this driver**; with Turnip they are correct.
- **On-device packer:** a test APK with the native packer (37.8 MB) rebuilt the pack on the Thor from the `.nup`: identify, rewrite (1000/1000), split (17/17 files), all shaders (1353/1353) and pack. Its `main.patched.bin`, `sdk.patched.bin` and `dmsh_vk.lib` are byte-identical (SHA-256) to the PC-made pack. The first start stalled pending at the Android notification-permission prompt; after force-stopping and starting the job again, it finished. Importing the raw 17 NSPs on the phone was not tested (the `.nup` input was).
- **English fan translation mod:** the YO-KAI WATCH 4++ English Fan Translation (Light8227 et al., v3.2.0, GameBanana mod 480884) works when added in **Mods & Cheats** as one folder holding its `romfs` and the `YKW4pp-NoFullwidth-By-RSM` `exefs` patch (`C7DAB27F22ACD2EDFA334AEEC30E57867AA60E59.ips` matches `main` build `c7dab27f22acd2edfa334aeec30e5786`). The app installs it on and builds the with-mods variant on the device; the autosave notice and game text show in English and a new game reaches the bedroom at 30 fps, with no `CRASH` or `[RED]` line. The mod's files are not part of the profile.

The 15 add-ons were all given to the game (indices 1–14 and 100). A boot smoke route is in [smoke.tsv](smoke.tsv); a longer story/DLC route and raw-NSP import on the phone remain open.

## Tested on

- **AYN Thor** (Snapdragon 8 Gen 2, 8 GB RAM, Adreno 740, Android 13): test APK with the PC-made pack, **Turnip Gen8 patched V41** (Mesa 27.0.0-devel `git-da3f9ea9b1`, Vulkan 1.4.370; custom driver `Turnip_Gen8_patched_V41`), at 30 fps.
  - Run from the title, 1,036 s: 30 fps median, frame time p50 33.34 ms, 30,889 on-screen frames with 6 dropped, footprint 2720 / 2782 / 2880 MiB (min / median / max), GPU memory 964 / 1286 / 1471 MiB, thermal status 0; one 1,513 ms frame; audio 0 underruns at the end.
  - Run from the supplied save, about 6.5 minutes: 30 fps median, frame time p50 33.31 ms, 11,689 frames with 1 dropped, footprint 2723 / 2859 / 2897 MiB, GPU memory 964 / 1322 / 1391 MiB, thermal status 0, 0 underruns at the end, worst frame 165 ms; the save's battle and the area transition after it ran, and the user checked solo Blasters and reports that it works. Both Turnip runs cut the log while the game was running.
  - **System driver** (Qualcomm Technologies Adreno Vulkan Driver, driver ID 8, version 0x802a4035 / 512.676.53, Vulkan 1.3.128), about 20 minutes: 30 fps median (29.8–33.5), frame time p50 33.31 ms, 36,887 frames with 3 dropped, footprint 1603 / 1821 / 1984 MiB, GPU memory 964 / 1146 / 1328 MiB, thermal status 0, worst frame 654 ms. The supplied save's card loaded and the town was played. No `CRASH` or `[RED]`. The first system-driver attempt before the `mem_used` fix had stopped at `SetHeapSize` (the cause below).
- PC: shader split 1,353 stages, Android Vulkan library 1,353/1,353 (1,441 modules) valid for `spirv-val`.

## Builds

| Version | `main` | Note |
|---|---|---|
| 2.2.0 (`v917504`) | `c7dab27f…` | the profile's package build; the base game is not registered |

## What it needs

- `ssr_hbh1.py` / `hbh1_shader`: Level-5 HBH1 shader stages, loose and inside the decoded entries of `data/nx/shader/shader.cpk`.
- `depth_mode zero` and an upper-left window origin, as the game sets them.
- Memory: `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`, `sys_resource 0x0`, `address_space 39`.
  - `mem_used 0x7a00000`: with the default 64 MB used memory the game asked for `SetHeapSize 0xc9400000`; with its `0x7a00000` bytes of modules that no longer fit the `0xcd500000` pool, so `SetHeapSize` returned `LimitReached` and `nninitStartup` aborted. With this row the game asked for a 3.09 GB heap inside the 3.25 GB heap region and booted. The other memory keys are still the survey's values and have not been tuned.
- All 15 add-ons are packaged: indices 1–14 are `D001`–`D00E`, and index 100 is `D064` (the 4 → 4++ upgrade pack).

## Shaders

1,353 unique stages: 758 vertex, 568 pixel, 13 geometry and 14 compute. 1,337 are in `data/nx/shader/shader.cpk` and 16 are loose `.csb` files beside it. Each stage is one Level-5 HBH1 file: the little-endian words at +0x24 and +0x28 locate an `NXGL` block, whose version 1 header at +0x08 gives the code offset, code size, control offset and control size relative to the block. The split reads the `.nup` in place, including the DLC roots (`--dump`), in about three minutes.

All 1,353 stages translate for Android (Vulkan 1.3): 1,441 modules (base 1,353, uint 56, uint_mixed 29, shuffle_lds 3), every one valid for `spirv-val`, 9.4 MB compressed in `dmsh_vk.lib`. 771 use the GL depth constant, 561 the alpha test, 13 geometry and 14 compute; 0 shaders with an undecoded binding slot.

## Open

- A longer story/DLC route on either driver and the rest of the story.
- The 4++ upgrade content and the other add-ons beyond what the supplied save and solo Blasters covered: the title shows the 4++ logo, all 15 add-ons are given to the game, and solo Blasters was checked by the user.
- Frame pacing: the game's own 30 fps is kept; the startup frame interval control and 60 fps are not ported. The three runs had 10 dropped frames in 79,465 and worst frames of 1.5 s (title), 0.17 s (save, Turnip) and 0.65 s (save, system driver).
- Importing the 17 raw NSPs on the phone into a pack (the native packer was exercised from the `.nup`, not from the NSPs, and its output matched the PC pack).
- System driver (Qualcomm): shadows render incorrectly; Turnip Gen8 patched V41 draws them correctly, so Turnip is the recommended driver.
