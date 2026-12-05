# Ori and the Will of the Wisps (`01008DD013200000`)

<!-- PEANUTS: Peanuts-only profile (Banana Native has none for this title) -->

Moon Studios' *Ori and the Will of the Wisps* (Unity 2018.4.24f1 IL2CPP, Wwise; SDK `9.4.0`, NVN). `subsdk0` is the movie module.

## Status

Provisional (2026-11-30). Packed on the PC from update 1.2.1: all three modules rewritten, all 52,638 shaders translated and valid for `spirv-val`.

Played on an AYN Thor (Adreno 740, Turnip 27.0.0-R2), 2026-11-30, about 8 minutes: the title, Start Game, a save slot, Normal mode, the opening scene, then Ori in play from the log into Swallow's Nest and on through the forest. The first cold start prepares 26,600 programs in 138 s before the game starts; a relaunch reads the pipeline cache and starts without a prepare. Audio (the game's own AudioOut) at 48 kHz with 2 underruns at the start only, no crash. Frame rate: 59.3 fps at the log and the title, **36-45 fps in the Swallow's Nest forest** (about 900 draws a frame): the Vulkan replay's CPU recording takes about 26 ms a frame while the GPU is busy 8.8 ms, so the host is the limit there, not the profile. The profile offers frame rate caps from 30 to 120 fps (see [Frame rate](#frame-rate)). On the release list from 0.1.10 (`peanuts/release-titles.txt`, so in the default APK), with no readiness row. <!-- PEANUTS: on the 0.1.10 release list -->

## On a Snapdragon 8 Gen 3

OnePlus CPH2691 (Adreno 750, 12 GB, Android 15), 2026-11-27 to 2026-11-30, a controller, Turnip (the launcher's PurpleVK 26.3.0) and Qualcomm's own driver (512.762, build de2cf4e254), the test app with this profile's library.

- **Play:** the opening to the first area with Ku, about 6 minutes a run, on both drivers: no crash, no GPU hang, no shader missing. Turnip: 60 fps, none dropped (p95 17.5 ms). Qualcomm's driver: about 54 fps (p50 18.5 / p95 23 ms), bound by the replay thread's recording (18.3 ms a frame for about 600 draws and 92 render passes; GPU about 11 ms).
- **Saves (Qualcomm's driver):** a checkpoint save made after Ku's fall in Inkwater Marsh loaded at its place. Six minutes of play from it into the caves reached new checkpoints: the game wrote `saveFile0.uberstate` again and three more of its own backups. After a force-stop and a new start, the slot loaded at the new checkpoint.
- **Resolved, in the profile: a compiler crash on Qualcomm's driver.** Right after `nnMain`, `SIGSEGV` inside Qualcomm's compiler (`libllvm-qgl.so+0x463e84`) at the creation of compute `336c494e5c50933f`, Unity's `TiledLightsCulling` `CullLights` (8 x 4 groups, two ballots and a shuffle, subgroup size pinned to 64), every run, also with one compile at a time. `subgroup_one_lane` (that driver only) compiles it; on Turnip the title scene with and without the rewrite differs only as two runs of the animated scene do. The device loss at the title scene that followed on this driver was resolved by the host's rule for depth and stencil state at a new render pass ([the entry](../../../docs/reference/rendering.md#depth-and-stencil-state-lost-at-a-new-render-pass-on-qualcomms-driver-android)).
- **Resolved, in `patches.py`: an early crash in the game's own code, on either driver.** About 1.6 s after `nnMain`, `SIGSEGV` at `main+0x3e528`, `+0x3e5d0` or `+0x44970`, in about 1 run in 10. Unity's NVN graphics device keeps a sorted vector of 40-byte entries (a key and a `std::set`) at +0x3068 and inserts into it with no lock; `UnityGfxDeviceWorker` does so through `main+0x24de0` and the main thread through `main+0x34f80` (vtable slot 66), and the main thread's insert copied a set the worker was changing (traced with temporary observation gates on the registry and its five callers). `patches.py` takes one guest lock around both methods (`OBS_GUEST_LOCK`, [Two threads of a Unity NVN device](../../../docs/reference/threads.md#two-threads-of-a-unity-nvn-device)): Turnip, 25 s runs, 0 crashes in 40 with the lock, 4 in 40 without it.
- **Resolved, in the host: characters drawn with magenta and red blocks on Qualcomm's driver.** Ku, the spiders and other characters came and went in staircase-shaped magenta or red blocks; Turnip drew them clean. A copy in the characters' effect (vertex shader `5910b846bf8d9448`, which draws 3,600 screen tiles from `gl_VertexIndex`; pixel shader `784561565f487a43`, R11G11B10F target) blends ONE, ZERO, which on Adreno keeps a NaN in the target, and the blur passes after it spread a few NaN texels into the blocks: [A NaN kept in a target by ONE, ZERO blending](../../../docs/reference/rendering.md#a-nan-kept-in-a-target-by-one-zero-blending-android). With it, an 89 s recording of the opening and the Ku cutscene had no block; with `DM_VK_BLEND_COPY=0` the blocks were back from the cutscene's first shot. The stripes on Ku's mother and the spider as the shot after "We named her Ku" fades in are the game's own dithered fade: Turnip draws them too.

## Frame rate

Unity steps the game by the time that passed (a fixed loop plus delta time; this `main` has the 120 fps path of the Xbox Series build). The profile paces the display (`present_interval display`) and offers caps from 30 to 120 fps, 60 by default, 90 and 120 experimental. A 30 cap steadies the forest, where the Thor holds 36-45 fps.

Measured on the AYN Thor (Snapdragon 8 Gen 2), Android 13, Turnip 27.0.0-R2, 2026-11-30, in a new game with a short walk from the start on the log. Rendered fps: 20.0 at 20, 29.9 at 30, 59.3 at 60, 90-119 at 120; 40, 45 and 90 were not run. Game speed held at 30, 60 and 120: Ori walked the same distance. At 20 Ori walked about half the distance, so 20 is not offered (`fps_limit_min 30`). Loading follows the frame rate: from launch to the title took about 5 times as long at 30 and 7 times at 20. The panel ran at 118.5 to 120 Hz, so 90 and 120 were shown.

## Builds

| Version | Display | `main` | `subsdk0` | `sdk` |
|---|---|---|---|---|
| `v196608` | `1.2.1` | `11c33c7c2dbd3c5491841f67495c7ee8` | `8bdabfabc6964cd9e55b7079659f51f1` | `014256a5d58180219805a7d05fba02e4` |

The base game (`v0`) is not listed: the update is the package build.

## Shaders

52,638 stage shaders: Unity `Shader` and `ComputeShader` objects in the 308 `Data/data_*.unity3d` UnityFS files (17,892 of them in `data_0.unity3d`), read by `unityfs.py` with the files' own type trees, plus 5 of the player's GLSLC outputs in `main`. By stage: 26,358 vertex, 26,232 pixel, 25 compute (Unity's `Internal-Skinning` / `Internal-BlendShape`, `TiledLightsCulling`, the game's `MeshTrail` and `ImageComparison`), 11 geometry, 6 hull and 6 domain (tessellation: the patch pipelines of tessellated draws on Vulkan). Unity 2018.4 keeps one stage per blob entry, so the vertex stages are paired by `unity_pass_pairs` (`pso_pairs.tsv`). The Vulkan library is 439.3 MB (1,458.3 MB of SPIR-V before compression).

The game copies its `NVNprogram` objects after `nvnProgramSetShaders` and draws with the copies; the program's shader keys are kept by serial since #914 (`docs/reference/nvn-objects.md`), which this game needs.

## Rewrite census

From the `v196608` (`1.2.1`) survey:

- `main`: 19,735,602 instructions (198 undecodable), 14,835 `x18` uses.
- `sdk`: 1,377,571 instructions (273 undecodable), 11,183 `x18` uses, 61 `svc`, 60 `mrs tpidrro_el0`, 32 `mrs cntpct_el0`, 3 `msr tpidr_el0`, 2 `mrs tpidr_el0`.
- `subsdk0`: 895,350 instructions (314 undecodable), 10,201 `x18` uses.

## Memory

The survey's guess, as the other Unity 2017.4 games without virtual address memory (Cuphead, Return of the Obra Dinn): the NPDM declares no system resource and `main` sets a heap of the pool − used memory, so the 4 GB block (`mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`). The rewritten modules are 161 MB (`main` 133.2 MB, `sdk` 20.1, `subsdk0` 7.9), so `mem_used 0x9d6c000` (157.4 MB, `profile_guess.mem_used`: the image without the patch area's bss, plus 4 MB); with the default 64 MB `SetHeapSize` would fail. On the AYN Thor the layout works: a 3.05 GB heap in the 3.25 GB region, footprint peak 4.1 GB, no refused map.

## Found on this game

General host and tool changes first needed here; each applies to every game:

- **Program objects copied after `SetShaders`:** [Drawing with a copy of a program object](../../../docs/reference/nvn-objects.md#drawing-with-a-copy-of-a-program-object).
- **A lock the game's own code lacks, around two methods (`OBS_GUEST_LOCK`):** [Two threads of a Unity NVN device](../../../docs/reference/threads.md#two-threads-of-a-unity-nvn-device).
- **A NaN kept by ONE, ZERO blending on Adreno (`DM_VK_BLEND_COPY`):** [A NaN kept in a target by ONE, ZERO blending](../../../docs/reference/rendering.md#a-nan-kept-in-a-target-by-one-zero-blending-android).

## Open

- The frame rate in the forest (36-45 fps): the replay's CPU recording per draw (about 29 us), a host matter.
- Not tested: movie playback (`subsdk0`), whether the prologue used a tessellated draw, a 10-minute session.
- Qualcomm's driver: which passes write the first NaN texels that the blocks kept (a few from `92f2f295a3e5b253`, a depth copy, an edge filter and others; none on Turnip), and the 54 fps there (the replay's recording, a host matter).
- Game owned runs uncapped with display pacing (`present_interval display`) rather than at the game's own rate: here 87-119 fps.
- Companion: none.
