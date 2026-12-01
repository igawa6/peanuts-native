# Brotato (`01002EF01A316000`)

<!-- PEANUTS: Peanuts-only profile (Banana Native has none for this title) -->

Blobfish's *Brotato* (Godot 3.6.1 with its own NVN renderer, SDK `20.5.17`, NVN).

## Status

Provisional (2026-11-30). Made for Android from the survey and `profile_guess.py`, PC-split and packed from update 1.1.14.5a (`v786432`): 139 shaders, 115 from `main` and 24 from `boot.hvp`. All played on the AYN Odin 2 (Snapdragon 8 Gen 2, Adreno 740, 12 GB, Android 13).

- **Turnip T30** (PurpleVK 26.3.0-devel git-62ac221a33, driver version `0x6802063`):
  - Before the `.hvp` reader: 11.8 min as the Mage, 7 or more waves, then a death. 60 fps median, 35 of 42,584 frames dropped (0.08 %), peak footprint 1,289 MiB, host game speed 0.996, no crash. Up to 20 % of the draws in a wave were skipped for 8 missing shaders; nothing looked missing.
  - With it: 15.2 min (54,900 frames) as the Brawler, punching, to wave 8. 60 fps median (lowest report 52.4), 28 of 54,884 frames dropped (0.05 %), footprint median 1,270 MiB and peak 1,292 MiB, host game speed 0.998 (5th–95th percentile 0.975–1.022), no crash, no `[RED]` line besides "not yet on Android", no missing shader; 22 draws waited for a pipeline compiled in the background. Nothing looked wrong. An earlier 2.2-min run (Well Rounded, 3 waves with guns) matched it. On a pack and test APK rebuilt from this profile on `dev` with the three fixes landed (shader chain `67daf7a35f16`): one wave, 0.7 min, 60 fps median (lowest report 51.4), 14 of 2,386 frames dropped (0.59 %), peak footprint 1,226 MiB, host game speed 0.992, no crash, no missing shader.
- **Qualcomm** (Driver Build 1a285a84ae, 06/04/23, 512.676): with the `.hvp` reader, 2.0 min (7,200 frames), 3 waves. 60 fps median, 12 of 7,186 frames dropped (0.17 %), peak footprint 1,127 MiB, host game speed 0.994 (5th–95th percentile 0.977–1.016), no crash, no `[RED]` line besides "not yet on Android", no missing shader. Nothing looked wrong. On the rebuilt pack and APK: 2.4 min, 3 waves, 60 fps median (lowest report 43.0), 14 of 8,682 frames dropped (0.16 %), peak footprint 1,121 MiB, host game speed 0.994, no crash, no missing shader. Before the window-origin fix, one menu run crashed in the present path; no run since has.

The library needs shader draw parameters (`library_caps.py`: 54 vertex modules use `DrawParameters`).

## Builds

| Version | Display | `main` | `sdk` |
|---|---|---|---|
| `v786432` | `1.1.14.5a` | `ab30f88dbf6440e3a95dbb84f6a6e6dd` | `0023a1b06130cd795f7bc4613772af0a` |

## Shaders

The RomFS is two Blobfish `.hvp` archives, `boot.hvp` (2 MB, 747 files) and `data.hvp` (382 MB, 9,978 files), with stored and LZO1X entries (`dm/gfx/tools/hvp.py`). `main` holds 115 shaders: the engine's own, built in. The game's 12 custom materials are compiled offline into SERZ shader packages, `zoe/nx/*.zfx` in `boot.hvp`, which the game hands to `nvnProgramSetShadersExt` at run time: 24 shaders, 8 vertex and 8 pixel variants of them in `custom_flash_shader_instancing.zfx`, the rest one pair per package. Vertex variant i is paired with pixel variant i (`shader_split.py` `hvp_shaders`; [reference](../../../docs/reference/shaders.md#shader-packages-in-blobfishs-hvp-archives)). `data.hvp` holds no shader. `shader_files.tsv` names `boot.hvp`, so the targeted split reads it.

## Host fixes this game needed

- **Touch history:** the game (`main+0x1ed38`) reads all 16 entries of `GetTouchScreenStates` whatever count it returns, and walks the touch points of every entry newer than the last it handled. The host filled entry 0 only, so entries 1–15 were stale stack with touch counts in the hundreds of thousands, and the main thread spun for minutes after the logos (black screen, sound on). The host now fills every entry asked for from its last 16 reads, newest first (`dm/host/hle_touch.c` `touch_history`; [reference](../../../docs/reference/services.md#touch-screen-states-fill-every-entry-asked-for)).
- **Window origin:** the game initializes its window while the device has the lower-left origin, then switches the device to upper-left. The window presents by the origin it was made under, so the logos and menus came out upside down until the host kept the window's own origin (`nvnWindowInitialize`, `dm/gfx/vk_android/vka_present.c`; [reference](../../../docs/reference/rendering.md#the-window-presents-by-the-origin-it-was-initialized-under)).

## Open

- Qualcomm's driver: no run of 10 minutes or more yet.
- Game speed checked by the host's own measure only, not with an in-game timer and screenshots; frame-rate caps not tried.
- Saves across a relaunch not checked.
