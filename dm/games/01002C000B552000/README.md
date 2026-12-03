# Taiko no Tatsujin: Drum 'n' Fun! (`01002C000B552000`)

Western release, update 1.4.12 (v2555904) over the base game, SDK 8.2.0 (the base program's content is built with SDK 4.5.0). Bandai Namco's NU library (`nu::`, NUS3 sound, Lumen layouts) on NVN. Modules `main` and `sdk`; the `sdk` build is one several other profiles have.

## What it needs

| Setting | Where | Why |
|---|---|---|
| `mem_reserve 0x140000000`, `mem_alias 0x108000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | [`game.tsv`](game.tsv) | `nninitStartup` (`main+0x270470`) sets a heap of `0x18000000`; the heap region is reserve - 256 MB - alias - stack, so the alias region gives up 256 MB to hold it (with `0x118000000` the host refused it: `SetHeapSize OOM: req 0x18000000 > cap 0x8000000`, then a crash in `sdk`). `nu::` takes address regions and commits pages as it goes (`main+0x5f88f0`) |
| `sys_resource 0x1000000` | `game.tsv` | the NPDM declares 16 MB of system resource |

## Files and shaders

- RomFS: 17,590 files, 4.50 GB, under `Data/NX`.
- 36 shaders (14 vertex, 17 pixel, 5 compute), whole GLSLC outputs: 20 in `main`, 10 in `taikoShaderList.nushdb`, 6 in `lumenShaderList.nushdb` (loose SSBH databases).

## Audio

`main` imports `HardwareOpusDecoder`'s constructor, which the host binds to the software class ([hle_codec.c](../../host/hle_codec.c)), and plays through `nn::audio`'s audio output.

## Android

Run on a Retroid Pocket G2 (8 GB, Android 15) with Turnip 26.3.0-devel (`PurpleVK`, driver ID 18, `DM_VK_DRIVER`):
- On a test build of Peanuts Native (`0.1.11-dev` generic host `libnxhost.so`, with the bundled runtime profile and `MountSaveDataReadOnly` for the title's own `program_id`) and `1` DLC (`01002C000B553099`, add-on `153`) mounted: from a fresh save through EULA, title screen (`L + R`), mode select and character select (`DON-chan`, `KATSU-chan`, `Squid`, `Kirby`, and all 8 `NOV.` DLC characters unlocked) at `60.0 fps` (`1.0 ms` GPU, `0` failed pipelines, `0` stubs). Note: without the `MountSaveDataReadOnly` fix for the running title's own `ApplicationId`, the game logs `[RED] fs read-only mount of another program's save data save: program 01002c000b552000` and leaves every character slot locked (`?`).
- On the earlier Banana Native bring-up without DLC: license screen, tutorial, menus and songs at `60 fps` (GPU about `3.4 ms` docked, `2.2 ms` handheld) with no crash.
- The profile starts docked. The Android launcher sets the console mode only through resolution presets, which this profile has none of, so touch (handheld only, as on the Switch) needs `DM_OPMODE=0` in `files/env-01002C000B552000.txt`.
- The game disconnects every npad between its screens. A D-pad reported as a hat (the Retroid's built-in controller) now connects the controller again as a button press does ([input_android.c](../../host/android/input_android.c) `nxhost_input_axes`).
- Its Joy-Con motion mode needs a gyroscope the Retroid's controller does not expose to Android.

## Open

- The prewarm list (`pso_manifest.tsv`) is empty.
- Checked on one device only; Qualcomm's own driver was not tried.
