# Avatar Legends: The Fighting Game (`0100CBB027BA4000`)

Update 1.0.5 (v327680; the update package holds the full RomFS), SDK 21.4.1. The Abare Engine renders through bgfx's NVN backend and uses FMOD for sound. Modules `main`, `subsdk1` (NintendoSDK_movie) and `sdk`; `subsdk0` (NintendoSDK_OpenGL) is not loaded, `main` takes nothing from it that the host does not supply. Five NROs in `nro/`, loaded through `nn::ro`: the Epic Online Services SDK (refused by the host, as for every game) and four KITT modules.

## Status

**Plays on Android: a match from start to finish at 60 fps on an AYN Odin 2 Portal with Turnip; earlier runs of the same pack reached two matches and story mode.** Made on a Windows PC (WSL) on 2026-12-04 from the survey (`dm/games/profile_guess.py`, [NEW-GAME.md](../../../peanuts/docs/NEW-GAME.md)), the pack built on the PC. Its modules, shader groups and offline startup cut are the same as [nxnative](https://github.com/seedds/nxnative)'s first profile of this build; the memory keys are this profile's own ([Memory and shaders](#memory-and-shaders)). The game plays offline (the Epic Online Services SDK is never registered), 0 failed pipelines.

## Tested on

AYN Odin 2 Portal (Snapdragon 8 Gen 2, Adreno 740, Android 13), 2026-12-05, PurpleVK 26.3.0-devel (Turnip, driver ID 18), a controller connected:

| What | Result |
|---|---|
| Boot to the title, menus, a local match | yes, no crash, no `[RED]` line other than the stubs not yet on Android |
| Frame rate in the match | 59.8 fps (16.7 ms; p99 20.3 ms); GPU busy p50 3.8 to 5.9 ms |
| Memory | StandardAllocator capped to 16 GB of address space; alias region mapped 2.25 GB after about 2.5 min |

The same Odin, 2026-12-05, Qualcomm's system driver (Adreno Vulkan Driver, build 69e13475cb of 12/27/23, driver ID 8):

| What | Result |
|---|---|
| Boot to the title, menus, a local match | yes, no crash; 0 failed pipelines |
| Frame rate in the match | 60.0 fps; GPU busy p50 5.5 to 7.7 ms |
| Picture | **wrong**: some textures draw black, others flicker (seen by the tester; not yet looked into) |

## Builds

| Version | `main` build ID | Notes |
|---|---|---|
| 1.0.5 (v327680) | `111d0adc8f904c29add1110587c9a0d6` | the profile's only build; one cut ([Offline startup](#offline-startup)) |

## Offline startup

The game lists `rom:/nro/` at startup, registers `.nrr/Main.nrr` with `nn::ro::RegisterModuleInfo` (`main+0x1e5894`) and aborts with `Result 0x216` (return address `main+0x1e5ac0`) when that fails. In 1.0.5 `Main.nrr` registers only `nro/EOSSDK-Switch-Shipping.nro`, which the host refuses ([Online SDKs in NROs are never loaded](../../../docs/reference/services.md#online-sdks-in-nros-are-never-loaded)), and the load loop already skips the four KITT NROs. The [cut](patches.py) at `main+0x1e5780` takes the game's own empty-list branch (`b.eq` → `b`), so nothing is registered or loaded and the game starts offline. This is a workaround: the cause is the game's assumption that its online SDK always loads, in the game's own code. It is bound to this build; an update needs its NRR and startup code checked again. nxnative used the same cut until its host began loading online SDK NROs.

## Memory and shaders

- The NPDM declares 64 MB of system resource and `main` never sets a heap: the game maps its memory itself in the alias region. `nninitStartup` asks for a 60 GiB `StandardAllocator` region, which the host caps to what the alias region has room for ([StandardAllocators over 12 to 62 GB of address space](../../../docs/reference/memory.md#standardallocators-over-12-to-62-gb-of-address-space)). SDK 21 keeps the SDK's 1 GB node area, so with the survey's 4.375 GB alias region the capped 4.06 GB did not fit past it and `CentralHeap::Init` aborted in `nninitStartup` (`sdk+0x141b9c`, `Result 0`). The profile has a 32 GB alias region (`mem_alias 0x800000000`, `mem_reserve 0x828000000`), as [Mina the Hollower](../0100DCD01F306000/README.md)'s, and `stdalloc_cap 0x400000000`: without it the host capped the request to the region's room (31.69 GB), which it reckons with a 62 MB node area, and the same abort followed. 16 GB is Mina's own request ([An SDK 21 Switch 2 game with a 4.5 GB alias region](../../../docs/reference/memory.md#an-sdk-21-switch-2-game-with-a-45-gb-alias-region)).
- The PC split found 250 shaders (pixel 237, vertex 13): 237 GLSLC outputs in `main` and 13 in the RomFS NROs, with 13 variation pairs. nxnative's split of the same build found the same 250.

## Found on this game

- The SDK 21 node area in a 4.375 GB alias region: [An SDK 21 Switch 2 game with a 4.5 GB alias region](../../../docs/reference/memory.md#an-sdk-21-switch-2-game-with-a-45-gb-alias-region) (the Switch 1 entries).

## Open

- Qualcomm's system driver draws some textures black and makes others flicker ([Tested on](#tested-on)); Turnip draws them right. Not run on the AYN Thor.
- Only local matches and the start of story mode were played; other modes, every fighter and stage, saves across a relaunch and long sessions are untested.
- No prewarm keys files yet (first-launch stutter); no `shader_files.tsv`.
- The button prompts are the Switch's. The game ships Xbox, PlayStation and keyboard glyph sets too (`hudatla.pak`, `glyphs/frames/<set>/`), chosen by the controller type the game reads; not used.
- No companion.
