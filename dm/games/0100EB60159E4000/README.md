# Aeterna Noctis (`0100EB60159E4000`)

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). Provisional: not on the release list. -->

Update 3.2.000 (v458752) over the base game, SDK 15.3.2. Unity 2022.2.5f1 IL2CPP on NVN, with FMOD. Modules `main`, `subsdk0` (NintendoSDK_movie) and `sdk`; the `sdk` and `subsdk0` builds are Blasphemous 2's ([its note](../010040801A4C8000/README.md)), so the SDK-wide patches that apply there apply here. The profile is the provisional one from `scripts/build_ipa_from_nsp.py`, except for its memory layout and frame rate rows.

## Status

Provisional, not on the release list. What ran, all on one phone ([Tested on](#tested-on)):

- **The 60 fps cap at Resolution scale 1x, 2026-11-29, each driver from a fresh cache** (`temp/0100EB60159E4000` deleted first), 16.6 minutes on Turnip (59,700 frames) and 10.5 minutes on the system driver (37,800 frames): the title, the save menu, a save's Temple of the Kings (standing at a save shrine, roaming the library, its map) and into the Trials of the Kings. Frame time, the median of the 300-frame windows' p50 and p95: 16.64 and 16.68 ms on both drivers. The slowest frames, up to 1.69 s on Turnip and 1.88 s on the system driver, are the game's room changes: the main thread waits on Unity's scene loader, FMOD's bank loads or BatchDelete, and the game's autosave follows. Every frame of 100 ms or more was one. Outside them the slowest frame was 86 ms on Turnip and 69 ms on the system driver. Game speed 1.00: the wisp over the save shrine is a flipbook of 1/3 s, and 30 of its loops took 9.995 s on Turnip and 9.993 s on the system driver (screen recordings, the phone's own clock). Footprint peak 2,466 MiB (Turnip) and 1,790 MiB (system driver). No crash, no `[RED]` line beyond the expected stubs.
- **Resolution scale 2x, 2026-11-29**, Turnip and the system driver, the Trials of the Kings' white lines with this build: the glow as at 1x. 17 of the 28 passes a frame stay at 1x; GPU p50 4.83 ms a frame on Turnip and 5.36 ms on the system driver; frame time p50 16.63 ms.
- **Earlier runs, 2026-11-28** (test builds of `main` with the same profile): 16 runs of up to 12 minutes on Turnip, two each on the system driver and on Qualcomm 891.17: the title, a save's areas, a dream level and its library, Game owned and the 60 cap, Resolution scale 0.5x, 1x, 1.5x and 2x. 60 fps, GPU 2.0–2.3 ms a frame at 1x and 4.9–7 ms at 2x, no crash. With 891.17 the footprint levelled off at about 3.35 GB against about 1.55 GB on the system driver in the same one-minute runs.
- **Resolution scale above 1x needs the resolution scale change of #1093** (passes that reduce a render target, `docs/reference/rendering.md`, "A blur chain over scaled images"): without it the glow of thin lines (the dream levels' white lines, the map, the character) has copies of the line beside it at 2x. With it the glow is as at 1x on all three drivers.

## Tested on

- AYN Odin3 Portal: Snapdragon 8 Elite (Adreno 830), 16 GB, Android 15, a 1920x1080 panel at 120 Hz.
- Turnip Gen8 V39 (Mesa 27.0.0-devel, `git-2648b2059f`, Vulkan 1.4) through `DM_VK_DRIVER`; Qualcomm's system driver (Vulkan 1.3.284, build `3967b80d3b`); Qualcomm 891.17 through adrenotools (Vulkan 1.3.351, build `ab37423821`), on 2026-11-28 only.
- The test app `dev.nxnative.android.peanutstest`, a debug build of `dev` with this profile and the change of #1093 (which leaves 1x as it was), its pack made on a Mac from the `.nup`: shader chain `f36b2a1bcf19`, Vulkan chain `c1eff1d2d8c1`, inputs `414e1e3e3759`. The logs and the `vk_pipelines.keys` of each driver's fresh-cache run are attached to #1017.

## Builds

| Build | `main` | `sdk` | `subsdk0` |
|---|---|---|---|
| v458752 (3.2.000) | `7b0a450883ba23210000000000000000` | `8618895246b420329b77746b960a66ab` | `368f01d5cb42f06cd125dc739d036719` |

- The eShop base game is a sparse NCA: it keeps only the parts of its data the update still reads, so the base version cannot be played or dumped on its own. `nximport` reads it through the update (`dm/peanuts/import/nx_nca.c`, the sparse table). The DLC (Virtuoso, `0100EB60159E5001`) holds a single empty `Dummy.txt`: a licence-only package.

## What it needs

| Setting | Where | Why |
|---|---|---|
| `sys_resource 0x1000000` | [`game.tsv`](game.tsv) | The NPDM declares 16 MB of system resource, enabling virtual address memory |
| 16 GB alias region (`mem_alias 0x400000000`, `mem_reserve 0x428000000`) beside the Switch's 3285 MB pool | `game.tsv` | SPY×ANYA's Android layout, not measured for this game ([Memory](#memory)) |
| `fps_limit_present 1`, `fps_limit_max 120` | `game.tsv` | The frame limit list from 20 to 120 fps, marked experimental ([Frame rate](#frame-rate)) |
| `shader_groups /Data/=data` | `game.tsv` | The serialized files and bundles all live under `Data/` |

## Shaders

- The merged RomFS has 250 files, 1.80 GB: 24 UnityFS bundles (1.09 GB), 209 FMOD banks and `Data/data.unity3d`.
- 10,441 shaders: 5,172 vertex, 5,176 pixel, 82 compute, 5 hull, 5 domain and one geometry. Eleven are Unity's GLSLC outputs in `main`, the others Shader objects in the serialized files and bundles; 5,164 vertex/pixel pairs. Unity 2022.2 is not among the releases `unityfs.py` lists, but the split read every bundle with no `[RED]` line. All 11,297 modules are valid for `spirv-val`; the Android library is 40.7 MB.
- The picture is URP 14's: the scene at 90 % (1728x972 in the docked 1920x1080; 1842x1036 in some areas), its bloom pyramid (`Hidden/Universal Render Pipeline/Bloom`, B10G11R11 levels from 864x486 down) and `UberPost`. The game's own glow and particle shaders dither (`AmplifyParticleAddDither`, `DeformShaderAddDither` and others).

## Fast Prepare

`shader_files.tsv` comes from a full split with `DM_SPLIT_FILES` (all 250 RomFS files read: 49 s). It lists the two files that hold shaders, `Data/Resources/unity default resources` and `Data/data.unity3d`. A targeted split with `DM_SPLIT_TARGETED=1` read those two (27 s) and wrote the four tables (`shader_map.tsv`, `shader_facts.tsv`, `shader_pairs.tsv`, `pso_pairs.tsv`) byte for byte as the full split did and as the profile has them. Both on an Apple M3 Max, the dump on a USB hard disk.

## Memory

- Not measured: the heap check did not run (the Mac host does not link in this tree, and Android work does not need it). The layout is SPY×ANYA's, taken over unmeasured.
- The survey's guess (the Switch's pool in a 4.375 GB alias region) is the layout that filled on SPY×ANYA: StandardAllocator's region (pool − used) left Unity's own regions about 1.2 GB. A 1 GB pool, as the Mac profiles of Unity games on this SDK use (Blasphemous 2), risks refused maps under the pool limit on Android ([Sizing the pool and alias region for virtual address memory](../../../docs/reference/memory.md#sizing-the-pool-and-alias-region-for-virtual-address-memory)). So the profile takes SPY×ANYA's layout: the hardware pool and a 16 GB alias region, which on Android is address space only. In play the footprint stays at 1.3–2.2 GB, with up to 1.5 GB of GPU memory at 2x.

## Frame rate

- Display pacing, marked experimental (method B of `peanuts/docs/FPS-METHODS.md`): the game presents at interval 1 at 60 fps and has no engine limit the host writes. With `fps_limit_present 1` and `fps_limit_max 120` the launcher offers Game owned and display-paced caps from 20 to 120 fps, and the game starts at 60 (`DM_FPS_LIMIT=60`, `DM_PRESENT_INTERVAL=display`, a 120 Hz tick), as the method-B games without `fps_limit` do (`OWNED_BEFORE` in `dm/tools/tests/test_android_stats_cap.py`).
- Measured: the 60 cap ([Status](#status)), and Game owned's frame times in the earlier runs (frame time p95 18.2–18.8 ms against 16.7 ms at the 60 cap: interval mode `game` on a 60 Hz tick).
- Not measured: the caps 20, 30, 40, 45, 90 and 120, and the game speed in Game owned. They stay experimental.

## Found on this game

- At Resolution scale 2x, URP's bloom pyramid stepped its taps by the game's own 1x texel sizes over scaled images, so the glow of thin lines rippled. The general fix is in #1093, with its reference entry ("A blur chain over scaled images: ripples beside thin lines, then a flickering glow (Android)" in `docs/reference/rendering.md`); the 921x518 layer pass, which has a depth-stencil target, keeps its scale. The link to the entry comes once that lands.

## Open

- The caps other than 60 (20 to 45, 90, 120) and Game owned's game speed: offered as experimental, not measured.
- Resolution scale above 1x depends on #1093.
- One phone; later areas and the DLC's content (a licence-only package) not played.
- `pso_manifest.tsv` is empty (no recorded startup pipelines); the first minutes make pipelines (618 graphics and 82 compute pipelines in the Turnip run from a fresh cache). The seed is to be built from the attached keys.
- Room changes hold one frame for 1.2–1.9 s (the log digest's `game-catchup-stall` rule fires on them): the game's main thread on Unity's scene loader, FMOD's bank loads or BatchDelete, the GPU idle. Not compared with the Switch and not looked into further.
- The memory layout is not measured ([Memory](#memory)); Qualcomm 891.17's larger footprint was not looked into.
