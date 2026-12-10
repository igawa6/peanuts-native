# Tomb Raider: Definitive Edition (`0100092021C80000`)

Update `1.0.1` (`v65536`), SDK 19. Crystal Dynamics Foundation engine on NVN, with TAFS v3 / DRM v22 / CDRM `.tiger` archives (`Priority0.000.tiger` to `Priority0.004.tiger`) and NROs (`nro/kitt-Switch-shipping.nro`, `nro/kitt_support-Switch-shipping.nro`). Requires #1851 (HLE overloads) and #1852 (`.tiger` shader reader).

## Status

Playable on Android (OnePlus Pad 2, Adreno 750, 12 GB RAM, Android 16) on Turnip. `push_desc_qcom_old off` avoids descriptor crashes on Qualcomm drivers before `512.800`.

## Tested on

- OnePlus Pad 2 (Adreno 750, 12 GB RAM, Android 16), host `1f0435fa0500`:
  - Turnip T30 (`26.3.0-T30-1.4.359`): 30.2 min (`54,421` frames), peak footprint 2.15 GiB, 4 audio underruns (16.0 ms) in one window, no crashes.
  - Qualcomm system driver (`762.41` / `0x802fa029`): 33 s (`987` frames), boots into 3D gameplay with `push_desc_qcom_old off` but menu boxes and UI panels do not draw.

## Builds

- `v65536` (`1.0.1`): `main=2a4a71e176daa3566d7551d8165473c7`, `subsdk1=df7a3960c74c3a4803f826c587153252`

## Open

- Depends on #1851 and #1852 (draft until both land; Turnip 27.0.0-R2 soak and 10+ min Qualcomm system run on the rebased head are pending those merges).
- Qualcomm system driver (`762.41`) lacks `VK_EXT_attachment_feedback_loop_layout`, causing menu boxes and UI panels not to draw.
- `app_pool 0xCD500000` is the survey default.
- Base `v0` without `1.0.1` (`v65536`) and iOS/macOS are untested.
