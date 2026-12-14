# Danganronpa S: Ultimate Summer Camp (Asian release)

## Status

This Android profile boots on Retroid Pocket 6 with current epoch 2 defaults. The recorded route starting from an isolated empty save reached first-run settings and the Traditional Chinese beach dialogue. The game retains its own timing.

## Tested on

- Retroid Pocket 6, Snapdragon 8 Gen 2 / Adreno 740, 8 GB RAM, Android 13.
- Turnip T31v2, 27.0.0-T31v2-1.4.368.
- Validation APK `0.2.0-danganronpa.epoch2.2 eccdddf29427`, based on `dev` `ddbcf6e5` with the Unity dependency and these profiles. Runtime pack made with `eccdddf29427`. The route presented 3,600 frames in the captured run.
- Median of the runtime FPS samples was 59.9 FPS. Highest sampled footprint was 1,457 MiB. Slowest sampled 300-frame p99 was 33.41 ms.

## Builds

- Title ID `0100AA50140CA000`, update 1.0.3 (`v196608`), main build ID `004873e89d73294e9fac21b6686245a0`.
- Nintendo SDK 10.4.1, Unity 2020.1.17f1 IL2CPP, NVN, FMOD.
- The full shader split found 16,648 shaders and generated the RomFS shader file list.

The NPDM declares a 39-bit address space and 16 MiB of system resource. Full and targeted splits produced the same shader tables, and all 16,859 generated SPIR-V modules passed validation.

## Open

The Qualcomm system driver, extended gameplay, save/load and an independent heap-limit measurement remain open. The captured footprint describes the boot route.
