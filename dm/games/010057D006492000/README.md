# OCTOPATH TRAVELER (`010057D006492000`)

Update 1.0.5 (v327680) over the base game, SDK 3.5.1 (its own `sdk` build; NVN API 53). Square Enix / Acquire, Unreal Engine 4.18 (`++UE4+Release-4.18`; its project is called Kingship): two legacy version 4 paks with the shaders inline in the cooked packages, NVN, PhysX 3.4, CRIWARE (ADX2 sound banks, one USM movie). Modules `main`, `subsdk0` (the movie module) and `sdk`. 30 fps on the Switch; on Android the frame rate cap offers 60 (the default), 45, 40, 30 and 20 through FPSLocker Warehouse's `t.MaxFPS` row for 1.0.5 (see [Android](#android)). <!-- PEANUTS: Android caps from the Warehouse row (#886) -->

Status: brought up on the Mac: the boot, the language notice, the title, a new game, the traveler selection (the world map, the travelers' cards), Ophilia's opening (her room, the cathedral hall and nave, the tutorials) and H'aanit's (the flashback, free play in S'warkii), at 30 fps (frame time p50 33.4 ms) with no red line but the two untranslated compute shaders below; about 2.4 GB resident with 1.2 GB of Metal allocations. Not yet seen: a battle, the sound (runs were headless, `DM_AUDIO` off), the iPhone.

## What it needs

| Setting | Where | Why |
|---|---|---|
| 4 GB layout: `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`; `sys_resource 0x0` | [`game.tsv`](game.tsv) | no virtual address memory: `nninitStartup` sets a heap of pool − used (3.08 GB); see [Memory](#memory) |
| `mem_used 0x8000000` | `game.tsv` | the rewritten modules are larger than the default 64 MB of used memory |
| `tex_flush_upload on`, `tex_dirty_upload on` | `game.tsv` | the CPU loads textures straight into CPU-uncached pools after creating them and never flushes; see [Rendering](#rendering) |
| `pad_layout full` | `game.tsv` | menus and the battle commands take the D-pad |
| `shader_groups GlobalShaderCache=global #Engine/=engine #Kingship/=game` | `game.tsv` | the global shader cache, the engine's materials and the game's |

## Memory

- **Current:** the NPDM declares no system resource, so there is no virtual address memory and no engine address region: `nninitStartup` (`main+0x2c67cc` calls into the SDK's heap setup) sets a 3.08 GB heap, and Unreal's own allocator ("Using Standard Allocator", Binned Small Heap 3154 MB) and the NVN pools live in it. The game prints its memory setup through `nn::diag::LogImpl`, which reaches the host log with `DM_DBG=1` (`svcOutputDebugString`), as does an Unreal assertion.
- **Resolved: `SetHeapSize OOM: req 0xc5400000 > cap 0` and a `Break` in `nninitStartup`** with the provisional profile, which gave every Unreal game a 64 GB alias region and no heap region: [Unreal's engine address region](../../../docs/reference/memory.md#unreals-engine-address-region-and-its-options) (note).
- **Resolved: `Failed to allocate 1879113728 bytes from Standard Allocator`** at boot: [The sparse tile layout of a texture](../../../docs/reference/nvn-objects.md#the-sparse-tile-layout-of-a-texture).
- On the Mac the process holds about 2.4 GB (1.2 GB of Metal allocations) in the cathedral and in S'warkii; 221 memory pools.

## Rendering

- **Resolved: the language notice's pictures, the title logo and the whole traveler selection missing** (only the backdrop and the footer text drew). Unreal writes these textures from the CPU into CPU-uncached pools (flags 0xe2) after `nvnTextureInitialize`, with no flush, so the host kept them as GPU textures with no content; Slate then drew nothing for them. The profile turns on `tex_flush_upload` and `tex_dirty_upload` ([dm/games/README.md](../README.md)), which upload them from guest memory and again when their pages change.
- **Resolved: the world map on the traveler selection a patchwork of rectangles:** [Sparse textures take the block height of their 64 KB tile](../../../docs/reference/rendering.md#sparse-textures-take-the-block-height-of-their-64-kb-tile).
- **Resolved: streamed textures black or missing** (S'warkii's ground, plants and props) and `[RED] MapVirtual: non-contiguous mapping (true sparse) not implemented`: [Virtual pools of one texture each](../../../docs/reference/nvn-objects.md#virtual-pools-of-one-texture-each-mapped-before-and-after-the-texture).
- **Current (checked, not confirmed on hardware): a dark red cast at the screen edges in S'warkii.** The tonemapper is right (checked by snapshots of its inputs, `DM_NVN_TEXSNAP`): its scene input is neutral there and its LUT turns dark greys red. The LUT is computed every frame from the area's grading parameters (pass with `172ec899e321a2a5`, no textures), which in S'warkii hold a red-weighted gain (1.5, 1.08, 1.0), an offset (1, 0, 0) with −0.116 and a white balance of 8000 K (6500 K on the title), so the strong vignette (intensity 1.17) darkens the edges into the red shadows. The grid there is the out-of-focus foreground foliage's pixel-art blocks.
- Two compute shaders of the global shader cache did not translate (`327fce53f1fce4c1`, `6d87d48e86bd7f3c`: image atomics whose result is used, refused on MSL 2.3), and their dispatch was skipped with a red line. Both build on chain `0ce4b5e8aefb` (a build of those two keys, 2026-10-27; [Image atomics](../../../docs/reference/shaders.md#image-atomics)); not run since.
- 5,434 shaders (4,517 pixel, 672 vertex, 232 compute, 13 geometry), all but those two built for the Mac; all 5,434 built for iOS.

## Files and shaders

- `Kingship/Content/Paks/Kingship-Switch.pak` (1.97 GB, 103,018 files; the profile's `romfs_marker`) and the update's `Kingship-Switch_0_P.pak` (601 MB, 1,294 files), legacy version 4, Zlib blocks, index not encrypted; beside them 383 CRIWARE `.awb` banks, `CRIWARE/movie01_op.usm` and the vibration data. `UE4CommandLine.txt` holds the project path.
- The shaders are inline in the cooked packages and the global shader cache, as for [DRAGON QUEST XI S](../01006C300E9F0000/README.md) ([Unreal Engine 4.18 shaders inline in cooked packages](../../../docs/reference/shaders.md#unreal-engine-418-shaders-inline-in-cooked-packages)); here the paks are Zlib, so no game decoder is needed.

## Rewriter

- **Resolved: `jump table 1676f58`:** [64-bit bounds check of the index](../../../docs/reference/rewriter.md#64-bit-bounds-check-of-the-index).

## Sound

- **Resolved: `FATAL audren: missing SDK symbol _ZN2nn2os12SdkMutexType4LockEv`:** [No `SdkMutexType` in SDK 3](../../../docs/reference/audio.md#no-sdkmutextype-in-sdk-3). The renderer then runs at 32 kHz with the SDK 4 command layout (`DeviceSink` as command 0xf); not listened to yet.

## Mac routes

The work folder `<NSP folder>/010057D006492000-work/run` has `host.sh` (builds the octo1 worktree's host and copies it to `build/o1host`), `boot.sh <log> [secs] VAR=…`, `ctlrun.sh` / `ctl.sh` / `step.sh` / `see.sh` / `mash.sh` for driving a run through `DM_CTL`, `stop.sh`, `to_story.sh` (Ophilia's opening) and `ab.sh` (several variants at once on copies of the save, the same scripted route, shots at given frames).

- With system data in the save (the language notice is shown only on a fresh save): the title at about 28 s; A, A (New Game) opens the traveler selection; L picks a traveler (L once Ophilia, twice H'aanit); A opens the confirmation, whose cursor appears only after a direction press (Down, Up), then A starts the story.
- Into S'warkii: `DM_KEYS=28:A,36:A,70:L,72:L,75:A,78:Down,79:Up,80:A,95:A*480/0.6,390:B` (the village at about frame 12,000).
- In S'warkii: from the start, `LUp~1.5`, `LRight~0.1`, `A` talks to the villager on the path ("This is S'warkii, …"); the headman (green bubble, by the big house) starts the Linde scene and the Path Actions tutorial, after which the objective is to Provoke the two fledgling hunters in the plaza (Y facing one; with nobody in front Y offers only Examine, the monster roster). Characters do not block H'aanit: walking into a villager walks through it, and talking needs her to stop beside one, facing it.
- **Checked, not a bug: walking through villagers.** Probes on PhysX's query callback (`MultiQueryCallback::invoke`, the scene's pre-filter at `main+0x154d750`) show the player's movement sweep (Pawn channel, block bits `fffffef3`, touch bits `4`) only touches Pawn shapes, by the game's own collision data, while villagers' own sweeps block each other and the WorldDynamic queries that touch Pawns find the villagers' capsules.
- The game saves no story progress before its first save point; no save of the openings is kept yet.

## Found on this game

General changes first needed here; each applies to every game:

- **Rewriter:** a 64-bit bounds check of a jump table's index: [64-bit bounds check of the index](../../../docs/reference/rewriter.md#64-bit-bounds-check-of-the-index).
- **Provisional profiles:** Unreal's 64 GB alias layout only with virtual address memory (`profile_guess.py`): [Unreal's engine address region](../../../docs/reference/memory.md#unreals-engine-address-region-and-its-options).
- **NVN:** `nvnTextureBuilderGetSparseTileLayout` / `nvnTextureGetSparseTileLayout`: [The sparse tile layout of a texture](../../../docs/reference/nvn-objects.md#the-sparse-tile-layout-of-a-texture); every virtual pool with a range of its own until its first mapping decides: [Virtual pools of one texture each](../../../docs/reference/nvn-objects.md#virtual-pools-of-one-texture-each-mapped-before-and-after-the-texture); sparse textures' block height: [Sparse textures take the block height of their 64 KB tile](../../../docs/reference/rendering.md#sparse-textures-take-the-block-height-of-their-64-kb-tile).
- **Audio:** the update lock without `SdkMutexType`: [No `SdkMutexType` in SDK 3](../../../docs/reference/audio.md#no-sdkmutextype-in-sdk-3).

<!-- PEANUTS begin: Android results (#767), on the 0.1.9 release list -->
## Android

On the release list from 0.1.9 (`peanuts/release-titles.txt`, so in the default APK), with no readiness row. The results are the contributor's (pull request #767); the game has not been run on an AYN Thor.

- 2026-11-26, OnePlus 13R (Snapdragon 8 Gen 3, Adreno 750, 11 GiB, Android 16), the test app; 1.0.5 built on the phone by the app (5,434 shaders, 8,678 SPIR-V modules). Played past the title, the character selection, the Atlasdam overworld, the Royal Academy and Library, saving and loading, and battles (Fireball, Icewind, Study Foe), with no crash and clean sound.
- **Turnip** (Mr Purple T30): 30 fps, locked (p50 33.1 to 33.6 ms), 0 failed pipelines.
- **Qualcomm's driver `512.762.41`:** scrambled diagonal blocks, flicker and speckles until `DM_VK_DYN_FILTER=0`, which the host now sets by itself on Qualcomm drivers before 512.800 (`[auto] DM_VK_DYN_FILTER=0`). With it: 30 fps, locked (p50 33.3 ms), 0 failed pipelines, and a small speckle on one entrance rug in the Royal Library.
- On both drivers the Royal Library's entrance rug can show a texture glitch on the first entry after boot; leaving and entering again clears it.
- Not checked: Qualcomm drivers from 512.800 on, a dual-screen handheld.
- **30/40/45/60 fps (`present_interval display`, `fps_limit 60`, `fpslocker` `target_f32` at `0x50b5698` for build `67dacc049ceee8585b1583336c565b43`):** 2026-11-26, OnePlus 13R, Turnip Mr Purple T30 at `1.25x` resolution scale across exploration, saving, and battles (19,120+ frames, 363 graphics + 235 compute pipelines, 0 failed, 8 save commits, 2,217 MiB peak footprint, 0 audio underruns after boot/transitions). Live in-game rate switching verified at 60 fps (`59.5–60.3 fps`, p50 `16.65 ms`, GPU `3.8–7.3 ms`), 45 fps (`44.7–45.3 fps`, p50 `22.22 ms`, 0 dropped), 40 fps (`39.9–40.1 fps`, p50 `25.00 ms`, 0 dropped), and 30 fps (`30.0 fps`, p50 `33.30 ms`, 0 dropped). Gameplay, battles, animations, and SFX looked normal, with no speed-up (game speed not measured). Stock Qualcomm (`512.762.41`, `1.25x` res scale, 9,168+ frames, 222 graphics + 6 compute pipelines, 0 failed, 8 save commits, 1,280 MiB peak footprint, 0 audio underruns after boot) also verified with the 0.1.9 default `DM_VK_DYN_FILTER=0`: 60 fps (`60.0 fps`, p50 `16.65 ms`, GPU p50 `8.37 ms`), 45 fps (`44.7-45.2 fps`, p50 `22.22 ms`), and 40 fps (`39.6-40.1 fps`, p50 `25.00 ms`, up to ~2,015 draws/frame).
<!-- PEANUTS end -->

<!-- PEANUTS begin -->
### Android frame-rate cap measurements (20-60 fps + game speed)

Tested on OnePlus `CPH2691` (Adreno 750, Android 16 / SDK 36, `1x` default scale, `sgsr1`, `DM_VK_PSO_ASYNC=2`, `DM_LSFG=0`, build `5403ff204d30`, `v327680` / `1.0.5`, `main=67dacc049ceee8585b1583336c565b43`; `PASS` readiness, `stubs=0`, `0` gameplay audio underruns):

- **Qualcomm system driver** (`Qualcomm Technologies Inc. Adreno Vulkan Driver`, `512.762.41` / `0x802fa029`, Vulkan `1.3.128`; `94` graphics / `6` compute pipelines, `0` failed, peak `1,622 MiB`):
  - `60 fps` (`1801-3000`): `57.1-58.1 fps`, median `16.67-16.96 ms`, p95 `20.08-20.79 ms`, slowest `36.38 ms`, GPU p50 `13.17-15.37 ms`, `58/1200` dropped; 1x speed.
  - `45 fps` (`3001-3900`): `44.8-45.0 fps`, median `22.22 ms`, p95 `22.29-22.31 ms`, slowest `26.16 ms`, GPU p50 `13.36-15.21 ms`, `0/900` dropped; 1x speed.
  - `40 fps` (`4201-4800`): `40.0 fps`, median `25.00 ms`, p95 `25.11-25.31 ms`, slowest `29.89 ms`, GPU p50 `14.68-14.78 ms`, `2/598` dropped; 1x speed.
  - `30 fps` (`5101-6000`): `30.0-30.2 fps`, median `33.30 ms`, p95 `34.66-39.77 ms`, slowest `46.75 ms`, GPU p50 `13.87-15.21 ms`, `0/900` dropped; 1x speed.
  - `20 fps` (`6001-6600`): `19.7-20.2 fps`, median `49.94-49.95 ms`, p95 `56.60-57.18 ms`, slowest `69.56 ms`, GPU p50 `15.07-15.14 ms`, `0/600` dropped; 1x speed (feels sluggish at 50 ms/frame).
- **Turnip T30** (`PurpleVK public driver (PurpleVK 26.3.0-devel (git-62ac221a33))`, driver ID `18`, conformance `1.4.0.0`, version `0x6802063`, Vulkan `1.4.359`; `111` graphics / `235` compute pipelines, `0` failed, peak `2,130 MiB`):
  - `60 fps` (`1201-1800`): `59.8-60.1 fps`, median `16.65 ms`, p95 `16.72-16.80 ms`, slowest `28.80 ms` (`26.42 ms` in `1501-1800`), GPU p50 `6.46-6.64 ms`, `2/600` dropped; 1x speed.
  - `45 fps` (`2101-2700`): `44.5-45.0 fps`, median `22.22 ms`, p95 `22.28-22.33 ms`, slowest `57.68 ms` (`27.38 ms` in `2101-2400`), GPU p50 `6.58-6.63 ms`, `3/598` dropped; 1x speed.
  - `40 fps` (`3001-3300`): `39.7-39.8 fps`, median `25.00 ms`, p95 `25.09 ms`, slowest `26.75 ms`, GPU p50 `6.55 ms`, `0/300` dropped; 1x speed.
  - `30 fps` (`3601-3900`): `30.0-30.2 fps`, median `33.30 ms`, p95 `33.49 ms`, slowest `35.21 ms`, GPU p50 `6.59 ms`, `0/300` dropped; 1x speed.
  - `20 fps` (`3901-4200` + tail): `19.9-20.2 fps`, median `49.91 ms`, p95 `50.17 ms`, slowest `55.05 ms` (`69.4 ms` at frame `4281`), GPU p50 `6.46 ms`, `0/300` dropped; 1x speed (feels sluggish at 50 ms/frame).
- **Game speed verification**: Town idle/banner animation cycles measured across recorded frames stayed at 1.00x real-time speed on every cap (`1.278 s` at 60 fps vs `1.276 s` at 30 fps in Atlasdam street; `0.999-1.00 s` fundamental / `0.499-0.500 s` 2nd harmonic across 45, 40, and 20 fps at Atlasdam Palace Gate), with normal audio tempo and no slowdown or speedup.
<!-- PEANUTS end -->

## Open

- A battle, the sound and the iPhone are not tested; the IPA (3.6 GB) is built but not run on a device.
- The travelers' signatures on their cards stop part-drawn ("Opli…", "Haa…"): not looked into.
- The two untranslated compute shaders (above).
- Frame rate (#886, landed without an AYN Thor run): the caps write `t.MaxFPS` through FPSLocker Warehouse's row for 1.0.5 (`fpslocker` `target_f32` at `0x50b5698`, build `67dacc049ceee8585b1583336c565b43` only), not through the rewriter's search (`dm/tools/ue_cvar.py` still does not find this build's `t.MaxFPS`; see [Unreal's frame limit and present interval, found by name](../../../docs/reference/frame-rate.md#unreals-frame-limit-and-present-interval-found-by-name)). At 40 and 45 on a 60 Hz panel frames alternate one and two vsyncs, so motion can look uneven even with flat frame times; 20 fps, Qualcomm 30 fps, and 1.00x game speed across 20-60 fps are measured above (AYN Thor not run). <!-- PEANUTS: frame rate caps (#886) -->
