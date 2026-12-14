# Tape to Tape (`0100D830204E0000`)

## Status

The base 1.0.0 build reaches the tutorial, title screen and Play Now menu on Android. Scripted sessions on TurnipZ 0.5.0 completed the tutorial and a three-period offline Quick Game. An offline Tournament bracket completed and reopened from its save. Campaign runs reached the Act 1 map, won the first-goal challenge, played the Calaveras Elite match and reopened the recorded run history.

The RP6's printed A, B, X and Y arrive as Android `BUTTON_A`, `BUTTON_B`, `BUTTON_Y` and `BUTTON_X`. The profile maps those keycodes to the matching Switch Pro labels. The game was tested with scripted controls. Host PCM and Android's speaker track both advanced during a Quick Game.

The profile takes the Vulkan default that preserves [the first draws into an offscreen atlas](../../../peanuts-docs/reference/rendering.md#the-first-draws-into-an-offscreen-atlas-are-skipped-while-pipelines-compile-android). The build-specific [rewrite](patches.py) uses [stubs without a frame clock](../../../peanuts-docs/reference/rewriter.md#build-gated-stubs-without-a-frame-clock) to select the lowest accepted Unity InstanceID for the two first-object wrappers. Other callers keep the full sorted result. The [pool rewrite](patches.tsv) avoids placement for two discarded results and reads the guest address for a third call's range comparison.

## Tested on

Retroid Pocket 6, QCS8550 with Adreno 740, roughly 7 GiB of RAM (7,372,148 kB reported by Android), Android 17. TurnipZ 0.5.0 (Mesa `052b2a04bc`, Vulkan driver ID 18). The RAM is below the project’s 12 GB release-device minimum.

Settled live-play windows reached 16.52–16.53 ms display p99 with no drops in a committed test build. A five-minute-period match had an intermittent third-period burst with a worst 300-frame window of 41.46 ms display p99, nine drops and 30 missing timings. A later complete match had two intermission windows at 33.03 ms display p99 with three drops each. These results are from earlier port builds.

## Builds

Switch 1.0.0 (v0), ARM64, Unity 6000.0.68f1 IL2CPP, NVN and FMOD, SDK 21.4.4. Runtime order is `main subsdk0 sdk`. The NPDM declares a 39-bit address space and 16 MiB of system resources. The shader split finds 10,535 shaders, with 11 in `main` and the rest in Unity assets under `Data/`.

| ExeFS module | Build ID |
|---|---|
| `main` | `4d810482262962001e56c7a2990f24e7` |
| `subsdk0` | `fc537f0b21c880e89d6f247d22a150ca` |
| `sdk` | `148394139d9d26ca8afd5c9ba5d30601` |

## Open

- A listening check on the RP6 speakers and a hands-on check of the physical controls are pending.
- Rink loads and some intermissions still miss the display budget. Steady pacing through a full match remains open.
- Online features are unavailable in the port's scope. Coverage of the remaining offline Campaign branches is incomplete. Qualcomm system-driver testing is parked.

## Found on this game

- Resolved in the launcher source with a host regression: [Android launcher pause uses a different confirm button](../../../peanuts-docs/reference/services.md#android-launcher-pause-uses-a-different-confirm-button).
- Resolved in the launcher JVM test: [Saving unchanged Android button assignments overrides the profile](../../../peanuts-docs/reference/services.md#saving-unchanged-android-button-assignments-overrides-the-profile).
