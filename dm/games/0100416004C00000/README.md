# DOOM (2016)

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Base game (`v0`, 1.0.0), SDK 3.5.0. id Software / Panic Button **id Tech 6** game on **NVN**. Modules `main` and `sdk`. `image_raw32 on` in [`game.tsv`](game.tsv) enables raw `R32_UINT` shader image views over 4-byte textures for `computedeferredcomposite`.

## Status

- **Current:** Boots into gameplay on Android.

## Tested on

- **Device:** POCO F7 (`Snapdragon 8s Gen 4`, Adreno 825, 12 GB RAM, Android 17 / SDK 37).
- **Driver:** Mesa Turnip (`27.0.0-devel`, `Turnip_Gen8_V39-patched`).
- **Shaders:** 601 unique shaders (`847` stages: `35` compute, `350` pixel, `216` vertex) extracted from `base/gameresources.index` + `base/gameresources.resources`; 0 missing at runtime.

## Builds

- `v0` (`1.0.0`): `main=33dc2f0c8185cb4d8a91cc78be4cff55`, `sdk=0ac561f7b400007b97516d024c903a14`.

## Open

- Later game updates beyond `v0` are not registered; not tested on iOS, macOS, or the Qualcomm system driver.
