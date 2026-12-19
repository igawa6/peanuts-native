<!-- new profile (not in Banana Native), provisional -->
# XCOM 2 Collection (`0100D0B00FB74001`)
<!-- games table row: build=1.0.3 (provisional; plays on Android with Turnip and the system driver) | sdk=9.3.1 | engine=Unreal Engine 3 (Firaxis), Wwise, Bink 2 | comment=PEANUTS: Peanuts-only profile, provisional -->

Update `v131072` (display version 1.0.3), Nintendo SDK 9.3.1, Firaxis's Unreal Engine 3 (package version 846, licensee 108) on NVN, with Wwise for the sound and Bink 2 movies. The collection's application `0100D0B00FB74000` has three programs: program 0 is a launcher, program 1 (`0100D0B00FB74001`) is XCOM 2, which this profile runs, and the update adds program 2 (War of the Chosen, not covered here). Make the `.nup` with `nximport_cli nup --program 1` from the base game and the update ([NEW-GAME.md](../../peanuts-docs/development/NEW-GAME.md#1-the-nup)). Modules `main` and `sdk`.

## Status

**Provisional.** Plays from the title through the tutorial mission and a later mission, with saves and loads, on Turnip and on the system driver. Both runs below are of this branch's head build (`f76ecfec`), with its pack (inputs `fd494eccd2d3`).

- **Turnip, PurpleVK 26.3.0-devel (2026-12-19, handheld, from a fresh pipeline cache):** 10 minutes: the title, most of the tutorial mission, then a save of a later mission loaded in the last minute; no crash, stopped from the app. Every cap measured in the tutorial mission (see Frame rate). At the 30 default: 29.8 fps median, frame time p50 33.55 ms, p95 33.8 ms, game at 0.98 of real time. Footprint up to 2.82 GB, GPU memory up to 1.18 GB, thermal status 0, SoC peak 73 C, 4.5 W on average.
- **System driver (2026-12-19, handheld):** 2 minutes: the title and a save of a later mission; no crash. At the 30 cap 29.8 fps; at the 60 cap 35 to 51 fps in the mission (about 20 in its dense two-storey area), GPU busy 10.5 to 17 ms a frame. Footprint up to 1.99 GB, thermal status 0, SoC peak 73 C.
- Both: 8 `[RED]` lines at a mission's load, one shader reading two textures the replay has no view of (see Open); no `not in the shader library` line, no low-memory kill.

## Tested on

- AYN Thor: QCS8550 (Adreno 740), 12 GB, Android 13.
- Turnip: PurpleVK 26.3.0-devel (`git-62ac221a33`, driver ID 18, driver version `0x6802063`), through `DM_VK_DRIVER`.
- System driver: Qualcomm Adreno Vulkan driver 676.53, Vulkan 1.3.128 (build `69e13475cb`).

## Builds

| Version | Display | `main` build ID | `sdk` build ID |
|---|---|---|---|
| `v0` | 1.0.1 | `de9034b53c858982fea6de9e04fdaef1` | `ad3fdfbd62a5f4b082d385ffe420d440` |
| `v131072` | 1.0.3 | `d76a84b068f61c7000c38799759c5f36` | `ad3fdfbd62a5f4b082d385ffe420d440` |

The base game alone (`v0`) runs only its tutorial, which it does not let the player skip or save in; `v131072` is the version tested past it. `package` is `v131072`; `shader_versions` lists both, because the update's game asks for 60 of `v0`'s shaders at its start (see Shaders).

## Frame rate

Display pacing (`fps_limit_present 1`), default cap 30 (`fps_limit 30`). The game clock moves one cap step a frame, so a cap the phone holds keeps the game at real time and a cap it misses slows the game. Turnip, handheld, in the tutorial mission (game speed from the sound's pace against real time; frame times from the host's 300-frame windows):

| Cap | fps (median) | Frame time p50 / p95 | GPU busy p50 | Game speed |
|---|---|---|---|---|
| 20 | 19.9 | 41.9 / 50.5 ms | 10.1 ms | 0.99 |
| 30 | 29.8 | 33.5 / 33.8 ms | 10.1 to 10.9 ms | 0.98 to 1.02 |
| 40 | 40.0 | 25.0 / 25.1 ms | 8.2 ms | 1.01 |
| 45 | 45.0 to 46.8 | 22.2 / 22.3 ms | 6.3 to 6.8 ms | 1.00 |
| 60 | 54.4 to 58.5 | 16.8 / 18.9 to 20.1 ms | 6.4 to 7.0 ms | 0.89 to 0.98 |

A later mission is heavier: on the system driver at the 60 cap it ran 35 to 51 fps and the game 0.63 to 0.86 of real time, so caps above 30 hold only where the scene is light. The startup's videos and loading screens present at 30 whatever the cap. `thermal_cap 1`: the uncapped game ran the CPU at 80 to 83 C. A profile `fps_modes` row (native engine modes) is not usable: this `main` has neither a frame step nor an engine limit the host writes, and with it the host logs `present cap 30 fps not applied`.

## Shaders

- Every shader is in `UniShaderBuffer-NX64.upk`, as two arrays (the control sections, then the code areas in the same order): [Unreal Engine 3 paired shader arrays](../../peanuts-docs/reference/shaders.md#unreal-engine-3-paired-shader-arrays-xcom-2s-unishaderbuffer). `GlobalShaderCache-NX64.bin` and `RefShaderCache-NX64.upk` hold shader type names and maps but no shader code.
- The packages' chunks are Oodle Kraken in 0x200000-byte blocks, decoded on a PC by the ooz worker (x86-64 Linux, WSL2). The package's first block (its tables, 282 bytes) is Oodle type 2, which ooz refuses; it lies outside the shader arrays, which are read in full.
- The update recompiled every shader: no key of `v0` is in `v131072` (control words at +0x778, +0x790, +0x794 and +0x7d0 differ). Yet `v131072`'s game asks for 60 of `v0`'s keys right after its start; with only the update's shaders they were missing. The union split of both versions has 65,981 shaders (32,947 of `v0`, 33,034 of `v131072`), and with it no run logged a missing shader.
- The Android library: 89,432 modules for the 65,981 shaders, every one valid for `spirv-val --target-env vulkan1.3`, 291 MB.

## Memory

`mem_reserve 0x140000000` and `mem_alias 0x118000000` are the survey's guess (on a PC the heap check does not run); `sys_resource 0x1000000` is the NPDM's 16 MB of system resource, `address_space 39` its. The runs' footprint peaked at 2.94 GB, with no low-memory kill.

## Open

- One crash, once, with an earlier build, in the hangar before the first mission's launch: `SIGSEGV` reading `0xffffffff` at `main+0xd09a0c` (`lr` `main+0xceb2b8`) on the rendering thread, 141 s into the run. It did not come back in the later runs through the same screen.
- 8 `[RED]` lines at each mission's load: shader `e27dd7ace42ec759`'s bindings 2 and 3 read two texture IDs with no view of shape 0x1, so they read as unbound. Nothing wrong was seen on screen.
- Caps above 30 in a dense mission: measured only on the system driver at 60 (game below real time); not on Turnip, and not docked with the head build.
- The memory rows are the survey's guess.
- War of the Chosen (program 2): not in this `.nup` and no profile.
- The DLC (the update's add-on content) was not tested.
