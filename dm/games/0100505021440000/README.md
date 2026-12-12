# DRAGON QUEST VII Reimagined (Asia)

## Status

The Asian 1.2.0 build starts on the Pocket S2 and reaches player control in Pilchard Bay in Simplified Chinese on a new adventure log. The Android test used the existing Unreal pacing support at a 60 FPS target. The captured opening and menus had a 59.7 FPS median, a 16.75 ms median frame-time window, a 472.62 ms worst startup frame, and a 2,612 MiB memory peak. Compute shader 4c587d2ed1d5f5b0 failed to translate during preparation. The imported library contains 62,900 shader entries and 69,747 validated Vulkan modules.

## Tested on

AYANEO Pocket S2, Snapdragon G3 Gen 3 / Adreno 750, 8 GB RAM, Android 14. Turnip T30, PurpleVK 26.3.0-devel (git-62ac221a33), Vulkan 1.4.359. The Windows-prepared pack was exercised on a development Usagi build based on cb76abd33c7a, in handheld mode at 1.5x render scale.

## Builds

- Asian title ID 0100505021440000, update 1.2.0 (v131072), main build 2af81ff85004a975d22f43414e582aac. This is the package build.
- The profile uses the existing Unreal rewriter and the memory layout of the corresponding world release. Shader tables were produced from the Asian update. The test pack included six DLCs. The in-game gift menu listed all six and accepted the first claim.

## Open

Exact PR-head test APK, Qualcomm driver, longer gameplay, battle, save reload, use of the remaining DLC content, and timing comparisons at 30 and 60 FPS. The targeted and full shader splits still need an equality check. The compute shader failure remains open.
