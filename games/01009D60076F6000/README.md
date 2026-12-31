<!-- Provisional profile and shader split; user reports 60 FPS on AYN Thor T30. -->
# Enter the Gungeon (`01009D60076F6000`)
<!-- games table row: sdk=4.5.0 | engine=Unity 2017.4.3f1 IL2CPP, Wwise, FMOD | comment=PEANUTS: provisional profile; user-reported 60 FPS on AYN Thor T30 -->

Update v1048576 (display version 2.1.93) over the base game. SDK 4.5.0, Unity 2017.4.3f1 IL2CPP on NVN, with Wwise and FMOD. Modules `main`, `subsdk0` (NintendoSDK_movie) and `sdk`. The profile registers the update only; the update contains the complete RomFS.

## Status

The profile and shader tables come from the survey and full split of update v1048576. The base NSP was used as an import input, but its build is not registered. The initial Thor launch failed because the game reported 64 MiB used while its loaded modules occupied 84 MiB, so `SetHeapSize` exceeded the app pool. After setting `mem_used` to 84 MiB, the user reports a fresh-save run from the title screen into the second floor at a stable 60 FPS on an AYN Thor T30.

## Tested on

AYN Thor T30 — user-reported stable 60 FPS through a fresh-save run from the title screen into the second floor after the `mem_used` update. The GPU driver and raw device log were not provided.

## Builds

| Build | Display version | `main` | `subsdk0` | `sdk` |
|---|---|---|---|---|
| v1048576 (package) | 2.1.93 | `69b592d46012e54982277568bcd980c8` | `73f98f5f7a34d4c520bda7c1a19cd9bd` | `d95547528dcd684e2813ec83d338a472` |

## Shaders

- The split found 2,633 shaders: 12 compute, 1,129 pixel and 1,492 vertex. It read 2,629 shaders from RomFS data and 4 GLSLC outputs from `main`, with no reader errors.
- Unity 2017.4.3f1 shader objects and the 12 compute kernels were read by the existing UnityFS reader. `shader_files.tsv` records the 18 RomFS files containing shaders among the update's 52 files.

## Frame rate

- Experimental Android presentation-only caps (FPS-METHODS.md method B): 30, 60, 90 and 120; Game owned remains the default. Higher choices require a compatible high-refresh display.
- The user reports a stable 60 FPS on the AYN Thor T30. No frame-time log was provided; 30, 90 and 120 FPS, their frame times, and game speed at those caps are unverified. These choices are exploratory, not a claim that the game runs at each target.
- No Unity `Application.targetFrameRate` or `QualitySettings.vSyncCount` override is added: the title's build-specific limiter behavior has not been verified. Test timed movement and frame-time logs at each cap before treating them as supported.

## Open

- Record the GPU driver and full device log for independent confirmation of the route's conservative frame/time thresholds. Audio and further gameplay remain unverified.
- Verify frame times and game speed at 30, 90 and 120 FPS; record the panel refresh rate and GPU driver.
