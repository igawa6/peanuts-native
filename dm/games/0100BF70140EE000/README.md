# Danganronpa: Trigger Happy Havoc Anniversary Edition (Asian release)

## Status

This Android profile boots on Retroid Pocket 6 with current epoch 2 defaults. The recorded route starting from an isolated empty save reached New Game, default difficulty and the opening movie. The game retains its own timing.

## Tested on

- Retroid Pocket 6, Snapdragon 8 Gen 2 / Adreno 740, 8 GB RAM, Android 13.
- Turnip T31v2, 27.0.0-T31v2-1.4.368.
- Validation APK `0.2.0-danganronpa.epoch2.2 eccdddf29427`, based on `dev` `ddbcf6e5` with the Unity dependency and these profiles. Runtime pack made with `bde11f002a95`. The route presented 5,400 frames in the captured run.
- Median of the runtime FPS samples was 59.9 FPS. Highest sampled footprint was 917 MiB. Slowest sampled 300-frame p99 was 16.71 ms.

## Builds

- Title ID `0100BF70140EE000`, update 1.0.1 (`v65536`), main build ID `fe75821656f9fcebffc54b3cc73b4f39`.
- Nintendo SDK 10.4.1, Unity 2020.1.17f1 IL2CPP, NVN, FMOD.
- The full shader split found 905 shaders and generated the RomFS shader file list.

The NPDM declares a 39-bit address space and 16 MiB of system resource. Full and targeted splits produced the same shader tables, and all 997 generated SPIR-V modules passed validation.

## Open

The Qualcomm system driver, extended gameplay, save/load and an independent heap-limit measurement remain open. The captured footprint describes the boot route.
