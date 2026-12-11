<!-- PEANUTS: new profile, provisional -->
# Prince of Persia: The Lost Crown (`0100210019428000`)

Update 1.4.2 (`v851968`) over the base game (`v0`), SDK 16.2.4. **Unity 2021.3.29f1** (IL2CPP) with Wwise and FMOD, rendering with **NVN**, 64-bit. Modules `main`, `subsdk0` (`NintendoSDK_movie`) and `sdk`. The three DLC (`0100210019429001` to `…9003`) each hold one marker file (`warrior.nmeta`, `immortal.nmeta`, `amulet.nmeta`) and no shaders.

## Status

**Provisional.** The profile started as `scripts/build_ipa_from_nsp.py`'s provisional one; the shader tables are this tree's `shader_split.py`, and the memory layout is [Sea of Stars](../01008C0016544000/README.md#memory)'s (Found on this game). A development build of the app with this profile and a pack made on a PC ran the game on the phone (Tested on); every run was stopped from the app, with no crash in its log, no shader `not in the shader library` and no `[gate]` line.

- **Run 3 (2026-12-11, the app at `b172d1ef`):** from the save run 2 left, 821 s, 13 minutes of play after the save loaded (37 s). 0 of 369 graphics and 68 compute pipelines failed. In play: 129 readings of 5 s, median 59.1 fps (lowest 55.7); frame time p50 16.91 ms and p95 19.49 ms (medians of 131 windows of 300 frames; the worst window's p95 34.04 ms); the slowest frame 221.4 ms. The 6 frames over 100 ms are the game loading and unloading assets: the main thread and Unity's `Loading.` or `AssetGarbageCollector` threads busy, 0 new pipelines in each. Footprint up to 2,611 MiB, the alias region mapped up to 2.01 GB, no low-memory kill. Audio: 2 underruns in the first 2,000 callbacks, during the boot; 0 in the 88,000 after.
- **Run 2 (2026-12-11, the app at `1dddd521`, an empty save):** through the logos, the menus, the opening cinematic (it ends at 194 s) and the prologue in the palace, 1,034 s, 14 minutes of it past the cinematic. 0 of 438 graphics and 68 compute pipelines failed. In play median 59.1 fps (lowest 54.1), frame time p50 16.92 ms and p95 18.56 ms, the slowest frame 326.2 ms (11 frames over 100 ms, all asset unloading between rooms). Footprint up to 2,764 MiB, the alias region mapped up to 2.26 GB. Run 1, before it, stopped at the logos after 20 s.
- **Run 4 (2026-12-11, the app at `b172d1ef`, the shader list given by hand, an empty pipeline cache):** 1.5 minutes of play; see [Shaders](#shaders).

`smoke.tsv` boots an empty save with no input and wants frame 1,800 by 60 s: run 1 presented frame 591 at 16.5 s and run 2 frame 3,830 at 69.8 s. What the game shows at 60 s without input (its logos or its title) was not looked at; a route into the game needs recorded input (`DM_REC`).

## Tested on

- AYN Thor: Snapdragon 8 Gen 2 (Adreno 740), 16 GB, Android 13.
- Turnip: Mr_Purple's T30 build (`26.3.0-T30-1.4.359`), PurpleVK 26.3.0-devel (`git-62ac221a33`), Vulkan 1.4.359, driver ID 18, version `0x6802063`, through `DM_VK_DRIVER`.
- The app's default settings: frame rate cap 60, upscaler SGSR1, background pipelines on.
- The app at commit `b172d1ef2e4e` (runs 3 and 4) and `1dddd5214150` (runs 1 and 2), the test app built with the simulated pack engine (`-PnxPackEngine=fake`, see [Shaders](#shaders)); the pack made on a PC (`pack_android.py`).

## Frame rate

Game owned. The host logs `present cap 60 fps not applied`: this `main` has neither a frame step nor an engine frame limit the host writes, so the game keeps its own present interval. It presents at 60 fps in play (Status) and sets present interval 2 for its video and in-engine cutscenes and 1 after them, as on the Switch: frame time p50 33.84 ms and p95 34.19 ms in run 3's cutscenes (13 windows). In the first 30 s (the logos, the title, loading the save) the 5 s readings are 44 to 57 fps, while the frame time p50 is 16.9 ms there too: the lower readings are the game's loading frames, the GPU idle (the longest 1.1 s at 8 s, as the game loads its 16 MB `nro0`). Game speed was not checked against a clock in the game, so no cap is offered.

## Builds

| Module | Build ID |
|---|---|
| `main` | `28adafae7fadc319c75e49e8d962e278` |
| `subsdk0` | `091bc184412bfb0ec5e395eafa4f7dd1` |
| `sdk` | `12f161039300861f1054371f0e36b8c9` |

The display version is 1.4.2, `v851968`; the profile's `build`, `package` and `shader_versions` rows all say `v851968`. Only 1.4.2 is supported: the other updates have another `main` and are not in `build`.

## Shaders

- `shader_split.py` over update 1.4.2 writes 15,603 rows into `shader_map.tsv` (7,765 vertex, 7,769 pixel, 68 compute, 1 geometry): 15,592 from the UnityFS bundles and the player's serialized files under `Data/` (`shader_groups /Data/=data /.nrr/=nrr /Plugins/=plugins`), 11 Unity GLSLC outputs in `main`; 7,768 variation pairs.
- `shader_files.tsv` from a full split with `DM_SPLIT_FILES`: 6 bundles under `Data/StreamingAssets/aa/Switch` and 5 serialized files under `Data`. A targeted split (`DM_SPLIT_TARGETED=1`) reads 11 of the 17,326 RomFS files and writes `shader_map.tsv`, `shader_facts.tsv`, `shader_pairs.tsv` and `pso_pairs.tsv` byte for byte as the full split does: on a PC 44 s full, 4 s targeted.
- The pack made on a PC holds 17,433 modules (115.5 MB), all passing `spirv-val --target-env vulkan1.3`.
- The test app's APK, built with the simulated pack engine, has no `assets/pack/tools.zip`, from whose `shader_pairs.tsv` the launcher makes a game's program list (`ProfilePairs`). So runs 1 to 3 started with `DM_PROFILE_PAIRS` empty (`0 programs of the profile`), and every program met for the first time was compiled in the background with its draws skipped until then: 2,503 draws in run 2, 941 in run 3. At cutscene starts, where several new programs come at once, the player saw the cutscene's bars change colour for a few frames.
- Run 4 gave the list by hand: the bytes `ProfilePairs` makes from the two tables, through `DM_PROFILE_PAIRS` in `env-0100210019428000.txt`, with an empty pipeline cache. The preparing step made the shader parts of all 7,768 programs in 32.4 s before the game started (0 without parts), and up to frame 3,300 no draw was skipped (36 in run 2, 136 in run 3): the 52 new pipelines were linked from the prepared parts, 0.15 ms at most. An APK with the packer's tools carries the list.

## Found on this game

- **Memory.** `mem_reserve 0x498000000`, `mem_alias 0x400000000` (16 GB alias region), `mem_stack 0x80000000` (2 GB stack region) and `app_pool 0xCD500000` are Sea of Stars's layout, set before any run here: Unity 2021.3 on SDK 16 outgrew the survey's 4.375 GB alias region and 256 MB stack region on Android in that game. They held through runs 2 and 3, with the alias region mapped up to 2.26 GB of the 3.21 GB pool. A smaller layout was not tried. `sys_resource 0x1000000` is the NPDM's 16 MB of system resource.
- **Node area.** The `sdk` build `12f16103…`, shared with Brain Memory Training Academy, Pepper Grinder and Unicorn Overlord, takes the SDK-wide node-area cut of `dm/tools/sdk_patches.py` ([The SDK's address-region node area](../../../peanuts-docs/reference/memory.md#the-sdks-address-region-node-area)); its region-alignment cuts are blocked ([game-patches.md](../../../peanuts-docs/agents/game-patches.md)).
- **Movies.** The opening cinematic plays through the host's movie decoder (`NintendoSDK_movie`, 720p frames). As it starts, the movie module looks for the Switch's hardware decoder, which the host does not have: one `[RED] nvdrv: cannot open /dev/nvhost-ctrl`, and the cinematic plays.

## Open

- The Qualcomm system driver was not tried.
- Game speed was not checked against a clock in the game.
- Only the start of the game was played (27 minutes over runs 2 and 3): later, larger areas may need more of the memory pool.
- Run 4 reached no cutscene: that the bars keep their colour with the program list prepared was not seen.
- The picture was judged from two screenshots (the cinematic and the palace's throne room), not over the whole run.
- At run 2's start, the shader preparation made the parts of 5 of run 1's 13 programs and reported 8 `without: a shader the library lacks or the driver refused`, while neither run logged a shader `not in the shader library`; run 4 prepared all 7,768 of the profile's programs with none without parts. Not followed up.
