# Teenage Mutant Ninja Turtles: Shredder's Revenge (`0100FE701475A000`)

Switch update v589824 (title screen 1.0.0.342), SDK 13.3.2, MonoGame on NVN. The update's `subsdk0` supplies NintendoSDK movie APIs; its `subsdk1` matches `sdk` byte for byte, so the profile loads `main`, `subsdk0` and `sdk`.

## Status

On Android, v589824 reaches the title screen and character selection at about 60 fps. A Survival run with Leonardo reached the Edo dimension, played for about 30 seconds and reached the results screen. The game detected both add-ons. That run had the six build-specific EOS cuts this profile no longer carries (see [Offline startup](#offline-startup)). No frame-rate change is applied: the game keeps its own pacing.

## Tested on

Retroid Pocket G2, 8 GB, Android 15. Turnip `PurpleVK 26.3.0-devel` (T30). About 30 seconds of Survival play, plus the title screen and character selection.

## Builds

| Update | Display version | main build ID |
|---|---|---|
| v589824 | 1.0.0.342 | `24e483af4f3bed10685600eedff3d844` |

## Open

- No run without the EOS cuts yet: the host's offline EOS stand-in is expected to take their place.
- No run on Turnip 27.0.0-R2 or on the Qualcomm system driver, no 10-minute run past the first stage, no story mode, no co-op, no long run. Frame times and the memory peak are not measured.
- The opening MP4 is black on Android because Vulkan replay skips NVN DrawTexture.
- Some starts crashed in the movie initialization path before the decoder started; how often is not measured. The run above passed that path.
- No `smoke.tsv` yet.

## Shaders

The split finds 88 unique shaders: 64 in `main` and 24 in `Content/Shaders`. The latter are MonoGame MGFX version 10 effects in raw DEFLATE-wrapped XNB files (`.zxnb`), read by `dm/gfx/tools/ssr_zxnb.py`; the 64 in `main` are MonoGame's built-in effects, also MGFX 10, read by `dm/gfx/tools/ssr_mgfx10_main.py` ([MGFX effects](../../../docs/reference/shaders.md#mgfx-effects-in-monogame-xnb-files)). The targeted split reads 13 of the 3,499 RomFS files (`shader_files.tsv`) in 1.4 s, against 4.3 s for the full split on a Mac, and its tables match the full split's byte for byte.

## Memory

The startup heap request exceeded the application pool with the default reported used memory, so `mem_used` reports the Android modules' mapped size, rounded up to 154 MiB. `mem_reserve` and `mem_alias` are the survey's layout, not measured.

## Offline startup

The update ships the Epic Online Services SDK as an NRO (`nro/EOSSDK-Switch-Shipping.nro`, registered by `.nrr/EOSSDK-Switch-Shipping.nrr`); `nro_collect.py` lists it as a refused online SDK. Without a platform, startup and character selection's lobby updates read through a null EOS handle, which six build-specific cuts once skipped. The host's [offline EOS stand-in](../../../docs/reference/services.md#online-sdks-in-nros-are-never-loaded) is on for every game whose modules include that SDK: the game gets a platform and its interfaces, and every online call fails with `EOS_NoConnection`. So this profile carries no cuts, as FANTASY LIFE i and Tetris Effect: Connected after theirs were retired.
