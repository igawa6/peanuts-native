# Danganronpa V3: Killing Harmony Anniversary Edition (Asian release)

## Status

This Android profile boots on Retroid Pocket 6 with current epoch 2 defaults. The recorded route starting from an isolated empty save reached New Game and the Traditional Chinese chapter-selection screen. The game retains its own timing.

## Tested on

- Retroid Pocket 6, Snapdragon 8 Gen 2 / Adreno 740, 8 GB RAM, Android 13.
- Turnip T31v2, 27.0.0-T31v2-1.4.368.
- Validation APK `0.2.0-danganronpa.epoch2.2 eccdddf29427`, based on `dev` `ddbcf6e5` with the Unity dependency and these profiles. Runtime pack made with `eccdddf29427`. The route presented 1,800 frames in the captured run.
- Median of the runtime FPS samples was 30.0 FPS. Highest sampled footprint was 1,079 MiB. Slowest sampled 300-frame p99 was 41.75 ms.

## Builds

- Title ID `01001AB0140F2000`, update 1.0.2 (`v131072`), main build ID `6cbee0573826ff73225754b85f3b7cb4`.
- Nintendo SDK 10.4.1, Unity 2020.1.17f1 IL2CPP, NVN, FMOD.
- The full shader split found 13,960 shaders and generated the RomFS shader file list.

The NPDM declares a 39-bit address space and 16 MiB of system resource. Full and targeted splits produced the same shader tables, and all 15,140 generated SPIR-V modules passed validation.

## Open

V3 showed vertically inverted text and thumbnails in the load list during the earlier current-dev smoke run. A longer run on the current dev APK and newly generated pack reached Game Start. The opening movie was black in both 65 s and 90 s captures while the decoder continued producing frames and the renderer presented at 30 FPS. The Qualcomm system driver, extended gameplay, save/load and an independent heap-limit measurement remain open. The captured footprint describes the boot route.
