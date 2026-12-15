# Life is Strange 2 (`0100FD101186C000`)

The [provisional profile](game.tsv) covers the base game, display version 1.0.0. The survey identifies Unreal Engine 4
on NVN, Nintendo SDK 13.3.0, Wwise and CRIWARE markers, and `subsdk0` for NintendoSDK_movie. The NPDM declares an
80 MiB system resource. Startup reserves a 62 GiB address region and requests a 514 MiB heap.
The profile reserves room for that measured heap beside the alias and stack regions.

## Files and shaders

The direct NSP reader extracted ExeFS and listed 134 RomFS files without copying RomFS. Ten are Unreal version 11 paks
with unencrypted indexes. `LIS2-Switch-Shaders.pak` contains two version 2 shader code archives: 1,777 global and
41,673 game entries. These counts are archive records before translation or deduplication. The on-device reader
decoded both archives with LZ4; sampled entries had `LSLG` payloads. `LIS2-Switch-Cooked.pak` also contains
`Engine/GlobalShaderCache-GLSL_SWITCH.bin`. The complete on-device split produced 40,214 unique shaders
(30,251 pixel, 9,199 vertex, 711 compute and 53 geometry), with zero unreadable files after the reader fixes below.

## Found on this game

- The first split found 40,214 unique shaders, but skipped unreadable cooked entries and ran out of memory on the Audio
  and Bulk paks. The [single-block reader fix](../../../peanuts-docs/reference/shaders.md#a-single-unreal-pak-block-exceeds-its-encoded-size)
  was verified against a cooked entry the split could not read, then in the complete rerun.
- The second split also found 40,214 unique shaders, with the memory and single-block errors resolved. One remaining
  asset decompressed correctly with zlib but its metadata imitated an Oodle shader table.
  The [quantum-boundary check](../../../peanuts-docs/reference/shaders.md#export-metadata-is-mistaken-for-an-oodle-shader-table)
  rejects that false candidate before invoking a decoder. The complete on-device rerun read every file successfully.

## Status on Android

| Configuration | Evidence |
| --- | --- |
| Base 1.0.0, Turnip 27.0.0-R2, 1× / 30 fps | Title screen captured with the diagnostic workaround; user reports short play runs well |
| Base 1.0.0, system driver | Not tested |
| Save, process restart and in-game load | Not verified for this title |
| Update | Not tested; no update build is registered |
| DLC | User has content available for testing; identity, recognition and in-game behavior not yet verified |

Full-game completion is not claimed. Reliable startup through the normal preparation path remains
unverified. The intermittent timeout must be diagnosed and corrected without a private diagnostic overlay.

## Tested on

AYN Thor, Snapdragon 8 Gen 2 (Adreno 740), Android 13, Turnip 27.0.0-R2 at 1×.
The earlier title-screen check used a diagnostic timeout overlay; later instrumented starts
reached the heartbeat without it. RAM capacity, test-app build ID, controlled gameplay
frame times and memory peak are not recorded here. The Qualcomm system driver was not tested.

## Builds

- Base 1.0.0 (`v0`), `main=b0b75a7e0b7c50ddc6edf14c73c3a5a0`: profiled and split.
- Update and DLC builds: not profiled or tested.

The source survey ran on an AYN Thor. The Android rewriter completed for `main`, `subsdk0` and `sdk`.
Vulkan translation completed for all 40,214 shaders. All 41,644 generated modules passed validation for Vulkan 1.3.
The first Turnip 27.0.0-R2 launch prepared all 9,199 pipelines successfully, then aborted during `nninitStartup`:
the provisional layout allowed only a 128 MiB heap, below the game's 514 MiB request. The profile's reservation
has been corrected. The follow-up Turnip launch passes startup and renders the legal screen and developer logo,
with an early splash-screen interval near 30 fps. It then crashes before a title menu was verified:
`FHeartBeatThread` writes to address `0x3` at `main+0xb711d4` (LR `main+0xb71284`,
base build `b0b75a7e0b7c50ddc6edf14c73c3a5a0`). Disassembly and diagnostic probes establish that
this is a deliberate heartbeat-timeout crash: `main+0xb716f4` selects thread ID `0x52` (the
game thread) after its heartbeat expires; the configured duration is 25 seconds. The same
timeout occurs at native 30 fps and 1× resolution. A probe locates the game thread in the
loading-screen completion wait at `main+0x284426c`, sleeping through `main+0xb0b54c`.
The reason this wait outlasts the heartbeat remains open.

A temporary diagnostic command-line overlay adding Unreal's `-nothreadtimeout` reaches the
rendered title screen and its "Press any button" prompt on Turnip. Four consecutive five-second
title-screen samples report 29.9 fps at 1× and a 30 fps target. The user reports that the game
runs well; gameplay has not been independently captured. This is a diagnostic workaround,
not a permanent profile fix; system-driver testing remains pending.

### Offline trace: stale startup heartbeat (candidate cause)

Follow-up device checks: two instrumented launches reached the ordinary frame-heartbeat
path without the command-line overlay, and one intervening uninstrumented launch reached
the rendered title screen. No startup correction was applied. These successful restarts
do not establish reliable first-prepare or cold-cache startup.

In the first instrumented run, `Start` was reached at 32.7766 seconds and the first ordinary
heartbeat site at 32.7812 seconds. The enrolled record was thread `0x52`, with timestamp
58659.812091354164; the detector clock at `Start` was 1126794843128 ticks
(58687.23141291667 seconds at 19.2 MHz), about 27.419 seconds later. The ready field
was one and the timeout field still 25 seconds at the first ordinary heartbeat site;
subsequent samples showed a 60-second timeout after the normal configuration read.
The second instrumented launch also reached that heartbeat within about 5 ms of `Start`.
Neither captured an expired-record selection. The aged record is now live evidence,
but an expiry in this enable-to-refresh window has not been captured. Keep the startup
failure open rather than attributing these successful runs to a fix.

All offsets below are in `main`, base build `b0b75a7e0b7c50ddc6edf14c73c3a5a0`.
Function identifications follow their instruction-level behavior and the corresponding Unreal heartbeat implementation.

- The heartbeat constructor clears its ready flag at `0xb70bb0` (object `+0x128`).
  The check at `0xb71c54`–`0xb71c60` returns without checking timestamps while that flag is zero.
- The observed loading-screen sleep is inside `0x2844184`: while object `+0xd6` is set and
  `+0xa9` is clear, it sleeps for 0.1 seconds and retries (`0x284425c`–`0x2844280`).
  There is no heartbeat refresh in that loop. The captured game-thread backtrace includes
  the still-active initialization call at `0x9848` (return address `0x984c`).
- Later in that same initialization function, `0x9b18` obtains the heartbeat singleton and
  `0x9b1c` calls `Start` (`0xb7199c`). This is the only direct call to `Start` found in the main
  text. `Start` only atomically sets the ready flag to one; it does not refresh timestamps or
  reset the heartbeat clock.
- The ordinary frame path refreshes the game-thread heartbeat later at `0xaad8`, calling
  `0xb719b4` with `bReadConfig = true`. Thus enabling detection and the next heartbeat update
  are separate operations.
- The check compares the existing per-thread timestamp with its stored duration.
  At expiry, `0xb716f4` selects the record; `0xb711c8` deliberately writes the fatal marker
  to address `3`. Probes identified the game-thread ID and a 25-second configured duration.
  The saved crash log starts drawing the 3D scene immediately before the fatal check.

These facts support a stale-startup-heartbeat race: loading can age an existing heartbeat while
detection is disabled, then `Start` enables checks against that old timestamp before the first
frame refresh. They do **not** establish that the watchdog was actively timing out the loading
wait itself. The constructor, enable/check path and loading wait are unchanged in the saved
rewriter change table; its nearby `x18` rewrite is in the separate function-monitor check.

Candidate correction: establish a fresh heartbeat baseline before enabling detection, retaining
normal hang checks afterwards. Do not ship the blanket `-nothreadtimeout` diagnostic as that fix.
To confirm on-device, capture the ready flag, stored game-thread heartbeat and detector clock at
`Start`, then the first ordinary heartbeat update. Verify the corrected run with the timeout
enabled through title entry, gameplay and a subsequent load. This offline trace has not tested
that correction or established why startup takes longer than the original platform's budget.

## Open

- **Startup reliability:** the 25-second heartbeat timeout is established, but its intermittent trigger is not. A fresh baseline at `Start` is only a candidate until the enable-to-refresh window is captured on a failing run and a narrow correction is verified with the watchdog still active.
- **Profile dependency:** the complete pak split needs the shared reader changes in #2557.
- **Fast Prepare and smoke route:** no verified `shader_files.tsv` or harness-run `smoke.tsv` yet; the full split's success and the exploratory title-screen run do not substitute for these.
- **Gameplay:** save/reload, later episodes, update/DLC and system driver remain unverified.
