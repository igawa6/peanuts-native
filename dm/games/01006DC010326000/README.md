<!-- PEANUTS: new profile, provisional -->
# BRAVELY DEFAULT II (`01006DC010326000`)

The base game (`v0`), SDK 10.4.0. **Unreal Engine 4.23** with CRIWARE sound and movies (USM), rendering with **NVN**, 64-bit. Modules `main`, `subsdk0` (`NintendoSDK_movie`) and `sdk`. One pak, `Sunrise-E/Content/Paks/Sunrise-E-Switch.pak` (12.3 GB, 158,818 files, its index not encrypted), with 155,207 files in Zstd blocks and 2,823 in Zlib blocks.

## Status

**Provisional.** The profile started as `scripts/build_ipa_from_nsp.py`'s provisional one; the shader tables are this tree's `shader_split.py`, which reads the pak's Zstd blocks with `uepak.py`'s Zstd reader (a tool change of its own pull request). A development build of the app with this profile and a pack made on a PC ran the game on the phone (Tested on).

- **The first run (2026-12-11, the app at `46845c23` with this profile not yet committed, an empty pipeline cache, a new game):** 1,373 s, stopped from the app. The preparing step made the shader parts of all 8,257 of the profile's programs in 36.0 s before the game started. The opening scene, the first cutscenes and the first field drew right. At the app's default cap of 60: median 59.1 fps over 263 five-second windows, 53 of them below 55 and 9 below 45 (the first field: 44-48 fps, about 650 draws, GPU 13 ms a frame); frame time 16.9 ms median, 19.8 ms p95. 1,108 graphics and 22 compute pipelines, 0 failed; 8,748 draws skipped while a pipeline was made for the first time (an empty cache, no seed). 35 frames over 100 ms, the longest 12.6 s while the game loaded at the start of a new game. No crash and no shader `not in the shader library`. Its two `[gate]` lines came from the profile's missing `baseline`, now `baseline 2`.

## Tested on

- AYN Thor: Snapdragon 8 Gen 2 (Adreno 740), 16 GB, Android 13.
- Turnip: Mr_Purple's T30 build (`26.3.0-T30-1.4.359`), PurpleVK 26.3.0-devel (`git-62ac221a33`), Vulkan 1.4.359, driver ID 18, version `0x6802063`, through `DM_VK_DRIVER`.
- The app's default settings: frame rate cap 60, background pipelines on.
- The test app built with the simulated pack engine (`-PnxPackEngine=fake`); the pack made on a PC (`peanuts_build.py` → `pack_android.py`). That APK has no `assets/pack/tools.zip`, from which the launcher makes a game's program list (`ProfilePairs`), so the runs passed the same list through `env-01006DC010326000.txt` (`DM_PROFILE_PAIRS`), made from `shader_pairs.tsv` and `pso_pairs.tsv` as `ProfilePairs` makes it.

## Frame rate

The game caps Unreal at 30 fps, as on the Switch (`t.MaxFPS` 30 on the game and render threads). The host writes the cap into both (`main: Unreal t.MaxFPS (game thread) 30 → 60 fps`). This `main` has no `rhi.SyncInterval` or `nvn.SyncInterval` the rewriter finds, so the game presents at interval 1 and `t.MaxFPS` alone sets the rate. The profile offers 30, 45 and 60 (`fps_modes`), the default 60 (`fps_target`).

## Builds

| Module | Build ID |
|---|---|
| `main` | `05de5a7f20bd1532d139c16c0b3e8920` |
| `subsdk0` | `2c35246689bc9c3d21b19cebedd74646` |
| `sdk` | `204eaef83fe5e5617d0787c8ef01a080` |

The profile's `build`, `package` and `shader_versions` rows say `v0`. No update is supported: an update has another `main` and is not in `build`.

## Shaders

- `shader_split.py` over the base game writes 33,335 rows into `shader_map.tsv` (8,257 vertex, 24,566 pixel, 478 compute, 34 geometry): 31,294 from the game's cooked packages (`Sunrise-E/`), 1,342 from `Engine/GlobalShaderCache-GLSL_SWITCH.bin` and 699 from the engine's own materials (`shader_groups GlobalShaderCache=global #Engine/=engine #Sunrise-E/=game`). Each is a zlib stream of an LSLG record inline in its package (`shader_split.py` `ue_inline_shaders`); 8,257 variation pairs.
- `shader_files.tsv` from a full split with `DM_SPLIT_FILES`: the one pak. The pack step's targeted split reads 1,072 of its 158,818 files and writes the profile's tables byte for byte.
- The pack made on a PC holds 65,269 modules (555.7 MB library), all passing `spirv-val --target-env vulkan1.3`.
- A full split on a computer without an Oodle decoder (Windows) leaves 8 of the pak's files unreadable: two effect packages, a mesh and four lip-sync tables, in which `uepak.shader_map_entries` supposes an Oodle shader table no decoder can refuse there. None of them or their paired files holds an LSLG record, and the targeted split does not read them.

## Found on this game

- **Memory.** `mem_reserve 0x1028000000` and `mem_alias 0x1000000000`, the Switch's own sizes for the NPDM's 39-bit address space (`address_space 39`), with the default stack region and `app_pool` (3.21 GB). The rewriter's Unreal rules find the engine region (`dm/tools/ue_region.py`: reserved at `main+0x11c4aa4`) and FMallocBinned3 (`dm/tools/ue_malloc.py`: the UE 4.20 layout, constructor `main+0x107bda0`) in this `main`. The first run mapped at most 1.02 GB of the pool, with no refusal and no low-memory kill; the app's footprint peaked at 3.54 GB. A smaller layout was not tried. `sys_resource 0x5000000` is the NPDM's 80 MB of system resource.
- **A virtual memory pool.** The game makes one NVN virtual pool: one `[RED] virtual pool …: aliasing physical pool pages is not yet on Android` at start, with nothing wrong on screen ([Sparse pool textures on the Vulkan replay read through the page table](../../../peanuts-docs/reference/nvn-objects.md#sparse-pool-textures-on-the-vulkan-replay-read-through-the-page-table)).

## Open

- The run on this profile's commit, from an empty cache, with each cap measured (frame times and game speed), is not done yet.
- The display version 1.0.0 is that of version 0; it was not read from the game's control data.
- The Qualcomm system driver was not tried.
- Only the opening and the first field were played.
- The picture was not compared with a Switch.
