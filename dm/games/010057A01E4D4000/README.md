# TSUKIHIME -A piece of blue glass moon-

## Status

With the Android linear texture write fix (#1433), the game boots cleanly and renders the opening video and English prologue on both Turnip and the Qualcomm system driver with zero `[RED]` log lines. Fresh-cache verification on the combined `dev` + #1433 + #1440 build (`0.1-bringup`, commit `0900022b1023`) held a median of 59.2 FPS over ~13.2 min (`47,085` frames counted, p50 `16.88` ms, p95 `17.22` ms) on Turnip 27.0.0-R2 and 59.0 FPS over `7,483` frames (~2.1 min, p50 `16.87` ms, p95 `17.07` ms) on the Qualcomm system driver. Save and load worked during earlier testing, and bright edges in the prologue matched reference footage.

## Tested on

- AYN Odin2 Portal (Adreno 740, Android 13 / API 33, 11.0 GiB visible RAM), combined `dev` + #1433 + #1440 APK (`peanuts-native-0.1.11-dev`, `0900022b1023`) on main build `625fc1d9d9485deb`:
  - Turnip 27.0.0-R2 (`2648b2059f`, Vulkan 1.4.367, fresh cache): ~13.2 min (`47,085` frames counted, 53 FPS samples), median 59.2 FPS (min 18.6, max 59.4), frame time p50 `16.88` ms / p95 `17.22` ms / worst `543.98` ms across 157 windows, peak memory footprint `951` MiB (GPU `693` MiB max), `WriteTexels` `1920x1080` (`stride 7680`), 19 compiled pipelines (`vk_pipelines.keys` saved), zero `[RED]` lines.
  - Turnip 27.0.0-R2 (`smoke.tsv` fresh-save runs, recorded as `f600:A*20/240` before `#2462`, halved to `f300:A*20/120`): steady `59.2-59.3` FPS across 5 s windows, reaching frame `5025` in ~85 s with zero `[RED]` lines.
  - Qualcomm system driver (`69e13475cb`, Vulkan 1.3.128, fresh cache): `7,483` frames counted (~2.1 min, 9 FPS samples), median 59.0 FPS (min 21.8, max 59.6), frame time p50 `16.87` ms / p95 `17.07` ms / worst `438.48` ms across 25 windows, peak memory footprint `1043` MiB (GPU `513` MiB), `WriteTexels` `1920x1080` (`stride 7680`), 6 compiled pipelines (`vk_pipelines.keys` saved), zero `[RED]` lines and no `VK_ERROR_UNKNOWN` pipeline failures.
- Earlier combined `dev` runs (`0.1.10-tsukihime-dev2` on the same device):
  - Turnip 26.0.0-R7 (`e0fbf9a908`) held a median of 59.2 FPS (~22m55s); Turnip 27.0.0-R2 held 59.3 FPS (~16m, 1.0 GiB overlay sample); Qualcomm system driver (`0x802a4035`, ~2m50s, median 59.2 FPS) previously hit 1 failed graphics pipeline (`VK_ERROR_UNKNOWN`, vertex `b35f6a66c7b17cb2`, fragment `aa45537d325b9af0`, draws skipped), which did not reproduce in the rebased fresh-cache run.
  - Before the linear texture write fix, movies played audio over a black screen on both drivers while Turnip loaded all 76 shaders and the decoder returned 1920x1080 RGBA8 frames.

## Builds

The profile targets the international Switch release (`010057A01E4D4000`), update 1.0.2 (`v131072`), with Nintendo SDK 17.5.4 and NVN. The [nxnative profile and test notes](https://github.com/seedds/nxnative/tree/aa6431a461752e2beba0fe18eac5f8f105997df1/dm/games/010057A01E4D4000) record a successful run through the English prologue on macOS.

## Shader preparation

On Windows against the update 1.0.2 `.nup` (`DM_GAME=010057A01E4D4000`, `J=4`):
- Full split: `2,060.5 s` (~34m 21s), scanning all `16,835` RomFS files plus `main`.
- Targeted split: `2.0 s`, scanning the `59` RomFS shader containers listed in `shader_files.tsv` (skipping the 15.6 GiB `w_allpac.mrg` archive).
- Both splits and the committed profile match byte-for-byte across `shader_map.tsv`, `shader_facts.tsv`, `shader_pairs.tsv`, `pso_pairs.tsv`, and `shader_files.tsv`: `76` distinct shaders (`8` vertex, `68` pixel; `59` from RomFS `shader/`, `17` from `main`) and `14` vertex/pixel pairs (`0` compute rows).

## Open

- Later scenes and routes beyond the opening video and English prologue remain unplayed on Android.
