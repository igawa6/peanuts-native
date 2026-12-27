# Avatar Legends: The Fighting Game (`0100CBB027BA4000`)
<!-- games table row: sdk=21.4.1 | engine=Abare Engine (bgfx), FMOD -->

Update 1.0.5 (v327680; the update package holds the full RomFS), SDK 21.4.1. The Abare Engine renders through bgfx's NVN backend and uses FMOD for sound. Modules `main`, `subsdk1` (NintendoSDK_movie) and `sdk`; `subsdk0` (NintendoSDK_OpenGL) is not loaded, `main` takes nothing from it that the host does not supply. Five NROs in `nro/`, loaded through `nn::ro`: the Epic Online Services SDK (never loaded; the host's offline EOS stand-in answers it) and four KITT modules.

## Status

**Plays on Android at 60 fps on an AYN Odin 2 Portal: 25 minutes of matches and story mode on Turnip 27.0.0-R2 and 10.6 minutes on Qualcomm's system driver, with no crash ([Tested on](#tested-on)).** Its modules and shader groups are the same as [nxnative](https://github.com/seedds/nxnative)'s first profile of this build; the memory keys are this profile's own ([Memory and shaders](#memory-and-shaders)). The game plays offline (the host's EOS stand-in answers the Epic Online Services SDK).

## Tested on

AYN Odin 2 Portal (Snapdragon 8 Gen 2, Adreno 740, 11 GB of RAM, Android 13), 2026-12-14, host 5acca05b with this profile (no cut), Turnip 27.0.0-R2 (Mesa 27.0.0-devel git-2648b2059f, driver ID 18, version 0x6863063), from a fresh pipeline cache, a controller connected:

| What | Result |
|---|---|
| Boot to the title, menus, matches and story mode | yes, 25.3 min of play (91,177 frames), no crash, no `[RED]` line, no device lost, 0 audio underruns; the EOS-only `Main.nrr` registered for the offline EOS stand-in |
| Frame rate | 60 fps median (59.9 average, 1 % low 44); frame time p50 16.65 ms, p95 18.86 ms; slowest 1,426 ms at the first load (frame 619); in play each window's slowest frame stayed 20 to 35 ms with no trend; 165 dropped of 91,177 |
| Memory | footprint 1,830 MiB at start, about 2,690 MiB after 5 min, then up slowly to 2,892 MiB at the end; total PSS 2.98 GB at 2 min, 3.10 GB at 6, 3.26 GB at 14, peak 3.36 GB at 16, 3.29 GB at 24; alias region mapped +17 GB of 32 at startup, no growth in play |
| Picture | right |

The same Odin (11 GB of RAM), 2026-12-14, host 5acca05b with this profile (no cut), Qualcomm's system driver (Adreno Vulkan Driver 512.676, build 69e13475cb of 12/27/23, driver ID 8, version 0x802a4035), from a fresh pipeline cache:

| What | Result |
|---|---|
| Boot to the title, menus, matches and story mode | yes, 10.6 min (635 s, 37,686 frames), no crash, no `[RED]` line, no device lost, 0 audio underruns; the EOS-only `Main.nrr` registered for the offline EOS stand-in |
| Frame rate | 60 fps median; frame time p50 16.66 ms, p95 18.95 ms; slowest 1,427 ms at the first load (frame 618); 87 dropped of 37,487 |
| Memory | footprint 1,880 MiB at start, about 3,000 MiB after 6 min, then flat (3,009 to 3,030 MiB), peak 3,039 MiB; alias region mapped +17 GB of 32 at startup, no growth in play |
| Picture, push descriptors on | **wrong**: main-menu textures black, stage textures flicker; the same with `DM_VK_DEPTH_ONLY_BLEND=0` |
| Picture, push descriptors off (`DM_VK_PUSH_DESC=0`, then the profile's `push_desc_qcom_old off`: the log's `[auto] DM_VK_PUSH_DESC=0` line) | right: the menu and the stage that flickered draw correctly; 60 fps, frame time p50 16.67 ms, p95 21.6 ms; replay CPU 4.6 ms a frame against 2.5 ms with push descriptors |

## Builds

| Version | `main` build ID | Notes |
|---|---|---|
| 1.0.5 (v327680) | `111d0adc8f904c29add1110587c9a0d6` | the profile's only build; no cut; the host's EOS stand-in starts it offline ([Offline startup](#offline-startup)) |

## Offline startup

The game lists `rom:/nro/` at startup and registers `.nrr/Main.nrr` with `nn::ro::RegisterModuleInfo` (`main+0x1e5894`), aborting with `Result 0x216` (return address `main+0x1e5ac0`) when that fails. In 1.0.5 `Main.nrr` registers only `nro/EOSSDK-Switch-Shipping.nro`, and the load loop already skips the four KITT NROs. The host's offline EOS stand-in ([Online SDKs in NROs are never loaded](../../peanuts-docs/reference/services.md#online-sdks-in-nros-are-never-loaded)) registers that NRR and answers the SDK as a console with no network, so the game starts offline with no cut of its own; with `DM_EOS_STANDIN=0` the registration fails and the game aborts with `0x216`.

## Memory and shaders

- The NPDM declares 64 MB of system resource and `main` never sets a heap: the game maps its memory itself in the alias region. `nninitStartup` asks for a 60 GiB `StandardAllocator` region, which the host caps to what the alias region has room for ([StandardAllocators over 12 to 62 GB of address space](../../peanuts-docs/reference/memory.md#standardallocators-over-12-to-62-gb-of-address-space)). SDK 21 keeps the SDK's 1 GB node area, so with the survey's 4.375 GB alias region the capped 4.06 GB did not fit past it and `CentralHeap::Init` aborted in `nninitStartup` (`sdk+0x141b9c`, `Result 0`). The profile has a 32 GB alias region (`mem_alias 0x800000000`, `mem_reserve 0x828000000`), as [Mina the Hollower](../0100DCD01F306000/README.md)'s, and `stdalloc_cap 0x400000000`: without it the host capped the request to the region's room (31.69 GB), which it reckons with a 62 MB node area, and the same abort followed. 16 GB is Mina's own request ([An SDK 21 Switch 2 game with a 4.5 GB alias region](../../peanuts-docs/reference/memory.md#an-sdk-21-switch-2-game-with-a-45-gb-alias-region)).
- The PC split found 250 shaders (pixel 237, vertex 13): 237 GLSLC outputs in `main` and 13 in the RomFS NROs, with 13 variation pairs. nxnative's split of the same build found the same 250.
- `shader_files.tsv` names the two KITT NROs: a full split with `DM_SPLIT_FILES` took 31.9 s, a targeted split (`DM_SPLIT_TARGETED=1`, 2 of 82 RomFS files read) 8.2 s, and their `shader_map.tsv`, `shader_facts.tsv`, `shader_pairs.tsv` and `pso_pairs.tsv` match each other and the profile's byte for byte (WSL on a Windows PC, 2026-12-14).

## Found on this game

- The SDK 21 node area in a 4.375 GB alias region: [An SDK 21 Switch 2 game with a 4.5 GB alias region](../../peanuts-docs/reference/memory.md#an-sdk-21-switch-2-game-with-a-45-gb-alias-region) (the Switch 1 entries).

## Open

- Qualcomm's system driver before 512.800 draws main-menu textures black and makes stage textures flicker with push descriptors, although the host's descriptor lock (`DM_VK_DESC_LOCK`) is on; the profile's `push_desc_qcom_old off` fixes both ([Tested on](#tested-on)). The cause in the driver is not found. Not run on the AYN Thor.
- Turnip's memory footprint still grew about 200 MiB, more slowly over time, between minutes 5 and 25; no run longer than 25 minutes yet.
- Only local matches and the start of story mode were played; other modes, every fighter and stage, saves across a relaunch and long sessions are untested.
- The smoke route (`smoke.tsv`) starts from an empty save and presses nothing, so it stops at the first screen that waits for a button (about frame 3,100 at 60 s in `device_smoke.py`'s runs); it does not reach a match.
- The button prompts are the Switch's. The game ships Xbox, PlayStation and keyboard glyph sets too (`hudatla.pak`, `glyphs/frames/<set>/`), chosen by the controller type the game reads; not used.
- No companion.
