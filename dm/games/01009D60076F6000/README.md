# Enter the Gungeon

## Status

The player reached gameplay on the Android test build and reported a broken horizontal red line during the opening sequence on both drivers. The player saw no such line during gameplay. Startup still needs a local workaround on the tested installation.

## Tested on

AYANEO Pocket FIT, Android 14, Qualcomm Adreno 750, 11 GiB of RAM visible to Android. The installed host identified itself as `peanuts-native-0.2.2.1-dev`. These runs used an existing compatible pack and a per-game `DM_APP_POOL_MB=3264` override.

| Driver | Observed window | Mean of logged 5-second FPS samples | Result |
| --- | ---: | ---: | --- |
| Qualcomm 512.762.24 (43c70540de) | 85 s | 47.81 | No crash observed |
| Turnip 27.0.0-R2 (Mesa 27.0.0-devel, git-2648b2059f) | 60 s | 37.46 | No crash observed |

The runs covered different scenes. These figures describe individual sessions and cannot rank the drivers.

For `smoke.tsv`, a separate Turnip boot on an empty test save with no input reached frame 719 at the third five-second pace sample and passed frame 1200 before the test ended. The 1920 x 1080 screen capture reproduced the player's line at rows 428 through 431, counting from zero at the top. About 1,200 pixels per row were red, with gaps. The time to this scene varied between boots.

## Builds

`01009D60076F6000`, update `v1048576` (2.1.93). The main build ID in the launch log matches the profile's only listed build and its package build.

`PN_BUILD_ID=69B592D46012E54982277568BCD980C800000000000000000000000000000000`

## Open

- After Prepare the launcher initially reported `The game stopped unexpectedly`. The host logged a 0.03 GB heap in the failed run and 3.12 GB in the working setup. The override changes the total reported to the game. The cause of the stop and a durable profile setting still need verification.
- Identify the source of the line and repeat the opening on both drivers after any change.
- Build and prepare from this source profile, verify shader coverage and repeat the smoke route. Sustained gameplay, frame times, game speed and peak memory on that build remain unchecked.
