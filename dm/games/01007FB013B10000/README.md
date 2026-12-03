# Alba: A Wildlife Adventure

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Update 1.0.1 (`v65536`), SDK 10.4.1. **Unity 2019.4.13f1** (IL2CPP) with Wwise and FMOD on **NVN**, and a movie player in `subsdk0` (`NintendoSDK_movie`, the same build as [Advance Wars 1+2: Re-Boot Camp](../0100300012F2A000/README.md)'s). Modules `main`, `subsdk0` and `sdk`. The memory keys in [`game.tsv`](game.tsv) are the survey's provisional values.

## Status

- **Current:** plays on an Odin 2 Portal (Snapdragon 8 Gen 2, Android 13) on the Mesa Turnip driver (T30, `26.3.0-T30-1.4.359`). The tester reports it working. A short run showed the beach scene with its models, sky and water, no `CRASH` and no `GPU hang`.
- **Frame rate:** the game asks for present interval 2, which is 30 fps. With `present_interval display` and `fps_limit 60` (see [Frame rate](#frame-rate)) it ran at 60.1 fps (GPU busy about 5 ms a frame, replay recording about 2.4 ms). The launcher's frame limit gives 30 fps (30.0 fps measured) and back to 60.
- **Not tested:** the system driver (left out on purpose: Turnip is the recommended driver on this phone); 120 fps (the phone's system refresh rate was capped at 60 Hz, `peak_refresh_rate` 60, so a 120 Hz window request could not take effect); whether the game's speed is right at 60 fps by timing (Unity usually steps by frame time; not measured); the dual screen companion; a Mac or iOS run; any other version; no DLC is registered.
- **Version:** 1.0.1 is read from the file name of the dump (`[v65536]`); a dump folder has no control data.

## Survey

- **Code:** `main` (40.4 MB text, 22.7 MB ro, 4.7 MB data) `e0a4ab13942d904c8a847409864d9e65`, `sdk` `d9add76fc264863d85fbbd1d70076c76`, `subsdk0` `84e50460493a12f26100e5150fbff271`. `main.npdm` declares 16 MB of system resource.
- **RomFS:** 164 files, 0.33 GB: `Data/data.unity3d` (0.20 GB, one UnityFS bundle), `Data/StreamingAssets` (157 files, 146 Wwise `.wem`, two `.bnk` banks, an FMOD bank), `Data/Managed` (the IL2CPP metadata).

## Shaders

- **Current:** 9,071 shaders (4,951 vertex, 4,059 pixel, 60 compute, 1 geometry; 9,060 from `data.unity3d`, 11 from GLSLC outputs in `main`), found by `shader_split.py` through `unityfs.py`. All 9,990 translated modules are valid for `spirv-val` (`--target-env vulkan1.3`); the library is 39 MB.
- **Not examined:** no `[RED]` shader line was read in the short run beyond the ones every game prints ("not yet on Android"); the run was about 60 s of the opening beach scene.

## Frame rate

- **Current:** `present_interval display` (one frame per display tick, as for Monster Train 2) and `fps_limit 60` make the game run at 60 fps; the Android launcher's frame limit (60 / 45 / 40 / 30) lowers it. Measured on the Odin 2 Portal with Turnip: 60.1 fps by default, 30.0 fps with the limit at 30.
- **Open:** whether every system of the game steps by time rather than by frame count at 60 fps (only the beach scene was seen); 120 fps (see Status).
