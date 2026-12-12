<!-- PEANUTS: new profile, provisional -->
# BRAVELY DEFAULT II (`01006DC010326000`)

The base game (`v0`), SDK 10.4.0. **Unreal Engine 4.23** with CRIWARE sound and movies (USM), rendering with **NVN**, 64-bit. Modules `main`, `subsdk0` (`NintendoSDK_movie`) and `sdk`. One pak, `Sunrise-E/Content/Paks/Sunrise-E-Switch.pak` (12.3 GB, 158,818 files, its index not encrypted), with 155,207 files in Zstd blocks and 2,823 in Zlib blocks.

## Status

**Provisional.** The profile started as `scripts/build_ipa_from_nsp.py`'s provisional one; the shader tables are this tree's `shader_split.py`, which reads the pak's Zstd blocks with `uepak.py`'s Zstd reader (a tool change of its own pull request). Development builds of the app with this profile and a pack made on a PC ran the game on the phone (Tested on). The opening, the first cutscenes, the beach fight and the first field draw right; no run crashed, and no shader was `not in the shader library`.

- **The run on the profile's last change (2026-12-12, the app at `1bb19775`, which the rebase onto `dev` made `8e096daf` with the same profile; an empty pipeline cache; background pipelines off as the profile recommends; the cap at 60):** 8.1 minutes of play after the save loaded, then 163 s with the game in the background; the console mode was switched from the in-game panel. Handheld (4.0 minutes): median 58.9 fps over 48 five-second windows, 9 below 55 and 3 below 45; frame time 16.8 ms median, 22.2 ms p95; GPU 6.8 / 7.6 ms (p50 / p90). Docked (4.1 minutes): median 55.6 fps over 49 windows, 22 below 55 and 4 below 45; GPU 9.3 / 15.6 ms. No draw skipped; 1,284 graphics and 23 compute pipelines, 0 failed. The first run waits for each pipeline it lacks: 2.95 s at the save's load (32 pipelines), frames of 0.1-1.1 s over the 7 s in which the beach fight and its dialogue start (about 126), then none over 0.2 s from new pipelines; in play the longest frames, 0.6-0.8 s, came on area loads. The beach behind the dialogue after the beach fight drew (Found on this game).
- **The caps (2026-12-11, the app at `19b41044`, docked, then the game's own mode; 9 minutes switched live 60 → 45 → 30 → 60, 3 each):** 60: 59.1 fps, frame time 16.9 ms median, 19.6 ms p95. 45: 44.8 fps, 22.3 / 27.6 ms, frames of one and two vsyncs. 30: 29.6 fps, 33.8 / 38.7 ms, no frame dropped. Game speed was not timed (Open).
- **Docked against handheld in the first field (2026-12-11, `98474991`, the cap at 60):** docked (1920x1080) held a median 44.7 fps with the GPU at 11.4 / 21.6 ms; handheld (1280x720) 59.1 fps at 7.5 / 13.5 ms. This is why the profile starts handheld (Frame rate).
- **The first run (2026-12-11, the app at `46845c23` with this profile not yet committed, an empty pipeline cache, background pipelines on, a new game):** 1,373 s. The preparing step made the shader parts of all 8,257 of the profile's programs in 36.0 s before the game started. 1,108 graphics and 22 compute pipelines, 0 failed; 8,748 draws skipped while a pipeline was made for the first time. 35 frames over 100 ms, the longest 12.6 s while the game loaded at the start of a new game.

## Tested on

- AYN Thor: Snapdragon 8 Gen 2 (Adreno 740), 16 GB, Android 13; the panel at 120 Hz (measured 118.2 Hz) in the runs above, at 60 Hz (59.7 Hz) in the docked GPU profile (Found on this game).
- Turnip: Mr_Purple's T30 build (`26.3.0-T30-1.4.359`), PurpleVK 26.3.0-devel (`git-62ac221a33`), Vulkan 1.4.359, driver ID 18, version `0x6802063`, through `DM_VK_DRIVER`.
- The app's default settings with this profile: frame rate cap 60, console mode handheld, background pipelines off.
- The test app built with the simulated pack engine (`-PnxPackEngine=fake`); the pack made on a PC (`peanuts_build.py` → `pack_android.py`). That APK has no `assets/pack/tools.zip`, from which the launcher makes a game's program list (`ProfilePairs`), so the runs passed the same list through `env-01006DC010326000.txt` (`DM_PROFILE_PAIRS`), made from `shader_pairs.tsv` and `pso_pairs.tsv` as `ProfilePairs` makes it.

## Frame rate

The game caps Unreal at 30 fps, as on the Switch (`t.MaxFPS` 30 on the game and render threads), and presents at interval 1 (`rhi.SyncInterval` 1). The host writes the cap into both by name (`hle_fpslock.c`): 60 is `t.MaxFPS` 60 at interval 1, 30 is `t.MaxFPS` 30 at interval 2. 45 is no whole number of vsyncs, so the interval stays and `t.MaxFPS` 45 alone sets the rate, with frames of one and two vsyncs. Unreal steps the game by the time that really passed. The profile offers 30, 45 and 60 (`fps_modes`), the default 60 (`fps_target`).

- **Handheld by default** (`screen_mode always`). The game starts docked; docked it draws 1920x1080 and dips below 60 fps in the field on the AYN Thor (Status). The player may still pick docked in Console mode; the row's note says it dips.
- **45 after 30 stays at 30.** At 30 the host writes interval 2; a later 45 leaves the interval as it is, so the 2 stays and 45 runs at 30 fps. 45 from the start or after 60 holds 44.8 fps. A host change of its own (Open).
- **Pacing at 60.0 fps.** The game imports `nn::ldn`, so every start arms Peanuts Local's co-op node (`DM_COOP=auto`), and in local play the acquire pacer keeps the host's 16.667 ms period instead of the panel's whole refreshes (`vka_panel.h` `vkpanel_tick`). On the Thor's 118.2 Hz panel two refreshes are 16.92 ms, and in the run on the profile's last change only 54 % of the frames stayed on screen for two refreshes (20 % for one, 25 % for three). At 60 Hz, where the game held 60, each frame stayed one refresh. The fps counters move with it, not the game's work.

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
- **What the preparing step covers.** Unreal's shaders are single-stage, so `shader_pairs.tsv` pairs each of the 8,257 vertex shaders with a cover pixel shader for its output padding; none of the 23,369 pixel shaders the game draws with is in a pair. Shader parts are made for a pair's own resource layout, so the parts made at the start serve almost none of the game's real programs: in the cold run with background pipelines on, 382 of the 386 programs the cache lacked were in no list. Every new combination of shaders is made the first time it is drawn; the shader keys of these runs give the seed that makes them before play.

## Found on this game

- **Background pipelines off** (`recommend any pso_async=off`). The dialogue after the beach fight draws its blurred beach backdrop once, at its start. On a cold run with background pipelines on, 5 draws skipped there while 2 pipelines were made left the backdrop black for the whole dialogue; a warm restart drew it, and so did a cold run with them off (Status), which waits for each pipeline it lacks instead.
- **Docked GPU cost.** In the heaviest field view docked (the panel at 60 Hz, a warm cache), the game held 49 fps. `DM_VK_GPUPROF` put a frame at 11.3-13.4 ms of GPU time over 150 frames: the base pass into seven 1920x1080 targets 2.8 ms, two full-screen passes 1.5 and 1.3 ms, a 960x540 pass with its dispatches 1.5 ms. The replay recorded the frame in about 5 ms, and the frame ended on the GPU 33-37 ms after its recording began (15-16 ms in lighter views, where docked held 59.7 fps): with the two together over one refresh, about one frame in four slipped a refresh. `DM_VK_PRESENT_GRID=0` changed nothing.
- **Memory.** `mem_reserve 0x1028000000` and `mem_alias 0x1000000000`, the Switch's own sizes for the NPDM's 39-bit address space (`address_space 39`), with the default stack region and `app_pool` (3.21 GB). The rewriter's Unreal rules find the engine region (`dm/tools/ue_region.py`: reserved at `main+0x11c4aa4`) and FMallocBinned3 (`dm/tools/ue_malloc.py`: the UE 4.20 layout, constructor `main+0x107bda0`) in this `main`. The runs mapped at most 1.02 GB of the pool, with no refusal and no low-memory kill; the app's footprint peaked at 3,612 MiB. A smaller layout was not tried. `sys_resource 0x5000000` is the NPDM's 80 MB of system resource.
- **A virtual memory pool.** The game makes one NVN virtual pool: one `[RED] virtual pool …: aliasing physical pool pages is not yet on Android` at start, with nothing wrong on screen ([Sparse pool textures on the Vulkan replay read through the page table](../../../peanuts-docs/reference/nvn-objects.md#sparse-pool-textures-on-the-vulkan-replay-read-through-the-page-table)).

## Open

- The run on this branch's head after the rebase, from an empty cache, with 10 minutes of play and each cap measured (frame times and game speed), is not done yet; the runs above are on earlier commits of the branch.
- 45 after 30 runs at 30 fps (Frame rate): `hle_fpslock.c` could write back the game's interval at a cap the row cannot hold.
- Docked 1080p does not hold 60 fps in the heaviest field view (Found on this game).
- The co-op node of every start keeps the pacer at 60.0 fps on panels that are not (Frame rate): pacing by the host's clock only once a session has another player.
- The display version 1.0.0 is that of version 0; it was not read from the game's control data.
- The Qualcomm system driver was not tried.
- Only the opening chapter and the first field were played.
- The picture was not compared with a Switch.
