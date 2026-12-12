# WITCH ON THE HOLY NIGHT

## Status

With the Android linear texture write fix (#1433), the game boots cleanly and renders the opening narration, Chapter 1 scenes, and linear `1920x1080` video sequences on both Turnip and the Qualcomm system driver with zero `[RED]` log lines. Fresh-cache verification on the combined `dev` + #1433 + Witch build (`0.1-bringup`, commit `1bbcc33e60ac`) held a median of 59.3 FPS over `11.8` min (`41,669` frames counted, p50 `16.87` ms, p95 `17.78` ms) on Turnip 27.0.0-R2 and 59.2 FPS over `3.5` min (`12,287` frames counted, p50 `16.88` ms, p95 `17.80` ms) on the Qualcomm system driver.

## Tested on

- AYN Odin2 Portal (Adreno 740, Android 13 / API 33, 11.0 GiB visible RAM), combined `dev` + #1433 + Witch APK (`peanuts-native-0.1-bringup-dev`, `1bbcc33e60ac`) on main build `2060de10a92f2320`:
  - Turnip 27.0.0-R2 (`Mesa 27.0.0-devel`, `2648b2059f`, Vulkan 1.4.367, fresh cache): `11.8` min (`41,669` frames counted, 47 FPS samples), median 59.3 FPS (min 44.0, max 59.4), frame time p50 `16.87` ms (`16.83-16.91` ms) / p95 `17.78` ms (`17.41-18.36` ms) / worst `379.47` ms across 139 windows, peak memory footprint `1008` MiB (GPU `777` MiB max), `77` shaders / `95` modules loaded, `WriteTexels` `1920x1080` (`stride 7680`), 22 compiled pipelines (`vk_pipelines.keys` saved), zero `[RED]` lines.
  - Turnip 27.0.0-R2 (`smoke.tsv` fresh-save run, recorded as `f600:A*20/240` before `#2462`, halved to `f300:A*20/120`): `5,387` frames counted, steady `59.2-59.3` FPS across 5 s windows, reaching frame `3,547` at ~60 s and `5,329` at ~90 s with zero `[RED]` lines.
  - Qualcomm system driver (`69e13475cb`, Vulkan 1.3.128, fresh cache): `3.5` min (`12,287` frames counted, 14 FPS samples), median 59.2 FPS (min 43.5, max 60.6), frame time p50 `16.88` ms (`16.85-16.91` ms) / p95 `17.80` ms (`17.49-18.42` ms) / worst `361.14` ms across 41 windows, peak memory footprint `969` MiB (GPU `684` MiB max), `77` shaders / `95` modules loaded, `WriteTexels` `1920x1080` (`stride 7680`), 17 compiled pipelines (`vk_pipelines.keys` saved), zero `[RED]` lines and no `VK_ERROR_UNKNOWN` pipeline failures.
- Earlier pure `upstream/dev` (`894f6b90822d`) run on the same device (`Turnip_27.0.0-R2`, `11.8` min, `41,371` frames counted, median 59.2 FPS, 27 pipelines, zero `[RED]` lines): Chapter 1 gameplay rendered cleanly, while the `1920x1080` `format 0x25` video decoded via `DecoderMode 2` (`5,920` frames) froze on the background because `write_texels` rejected linear textures before #1433.

## Builds

The profile targets the international Switch release (`010012A017F18000`), update 1.0.3 (`v196608`), with Nintendo SDK 14.3.0 and NVN:
- `main`: `2060de10a92f232019e5dce5cf20b2a0`
- `subsdk0` (GLSLC): `1da80b86dbec7b78d16ed8f10c688606`
- `subsdk1` (NintendoSDK_movie): `c781dd63daf0ddcdb9975da50a198f93`
- `sdk`: `2aef2cffb104ee7c9e212fd2f4c731e9`

The NPDM declares zero system resource (`sys_resource 0x0`), and the profile uses the standard 4 GB address-space layout (`mem_reserve 0x100000000`, `app_pool 0xCD500000`). The RomFS marker is `jallpachd.mrg`.

## Shader preparation

On Windows against the update 1.0.3 `.nup` (`DM_GAME=010012A017F18000`, `J=4`):
- Full split: `1,559.59 s` (~26m 00s), scanning all `9,565` RomFS files plus `main`.
- Targeted split: `1.90 s`, scanning the `60` RomFS shader containers listed in `shader_files.tsv` (skipping the large `.mrg` archives).
- Both splits and the committed profile match byte-for-byte across `shader_map.tsv`, `shader_facts.tsv`, `shader_pairs.tsv`, `pso_pairs.tsv`, and `shader_files.tsv`: `77` distinct shaders (`8` vertex, `69` pixel; `60` from RomFS `shader/`, `17` from `main`) and `14` vertex/pixel pairs (`0` compute rows).

## Open

- Later chapters and routes beyond Chapter 1 remain unplayed on Android.
