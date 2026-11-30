<!-- PEANUTS: Peanuts-only profile for Borderlands 3 Ultimate Edition (update 1.0.3 / v196608). -->
# Borderlands 3 Ultimate Edition (`01009970122E4000`)

Update 1.0.3 (`v196608`, Switch build `2023.11.10_1.8.3413400_Shipping`); Unreal Engine 4.20 (Gearbox Software / Saber / Fractured Byte), NVN, SDK 16.2.3, Havok, Wwise, Bink 2.

## Builds

| Version | `main` | `sdk` |
|---|---|---|
| 1.0.3 (`v196608`) | `ae2768797e3337ee209d7eab9574d475` | `835c229763ce5c1816a70f875bd70ccd` |

## Memory and Allocator

`nninitStartup` reserves a 62 GB engine address region and creates `FMallocBinned3` (Unreal Engine 4.20, vtable `+0xc1af818`, `GetDescriptiveName` at slot 17, without `TryMalloc` / `TryRealloc`). The engine-wide rewriter hooks (`dm/tools/ue_region.py` and `dm/tools/ue_malloc.py` with `hle_uemalloc.c`'s `UE4_20` layout) scale the reservation to the alias region and back Unreal's heap with the host malloc zone.

Each frame allocates one empty-pool NVN command buffer; `dm/gfx/nvn/hle_nvn.c` (`hostseg_take`) reuses originless empty-pool command segments once they are 8 frames old so the host stays well below the 1 GB segment cap.

## Shaders

Update 1.0.3 (`v196608`) ships 85 encrypted Unreal PAK version 6 archives (`uepak.py` `LEGACY = (4, 6, 7, 8)` with compact 18-byte entry headers and 64 KiB Oodle compression blocks). Unlike base `v0` (which shipped `.ushaderbytecode` archives), update `v196608` stores global shaders in `Engine/GlobalShaderCache-GLSL_SWITCH.bin` and material shaders inline in cooked `.uexp` packages as `{u64 raw_size, u32 comp_size, Oodle stream}` records decompressing to `LSLG` binaries (`shader_split.py` `ue_inline_shaders`).

A full split of update `v196608` extracts 66,477 shaders from 17 paks (8,032 pak members of 330,382): 531 compute, 3 geometry, 43,371 pixel, and 22,572 vertex shaders (22,572 pairs). All 531 compute shaders carry their control-section workgroup dimensions and shared-memory sizes in `shader_facts.tsv` (necessary for Unreal's SkyLight cubemap / diffuse irradiance compute passes; compiling them with default `LocalSize (1,1,1)` leaves 63/64ths of the irradiance buffer uninitialized and blows out 3D scene lighting). Targeted split (`DM_SPLIT_TARGETED=1`) reads only the mapped pak members and reproduces all four profile tables byte for byte.

## Streamed Landscape Textures (Android Vulkan)

Unreal Engine 4 streams landscape heightmaps (`BGRA8`, `0x9a`) and 2D-array material textures (`NVN_TEXTURE_TARGET_2D_ARRAY`, `BC5` / `ASTC`) into `NVN_TEXTURE_FLAGS_SPARSE` textures backed by CPU-accessible plain pools (`pf 0xa2`), reallocating them via `RHIAsyncReallocateTexture2D` (`CopyTextureToTexture` of resident tail mips followed by CPU mip-0 writes). With `sparse_plain_all on` in `game.tsv`, `dm/gfx/vk_android/vka_tex.c` tracks uncompressed `SPARSE` textures in plain pools (`storage_mode`) and mirrors both `2D` and `2D_ARRAY` mip copies (`mirror_mip_storage` / `vka_tex_mirror_mip`) without setting `gpu_owned`, keeping landscape geometry and materials intact.

## Frame Rate

`OakGame/Config/Switch/SwitchDeviceProfiles.ini` sets `rhi.SyncInterval=1` and `t.maxFPS=60` (`bUseFixedFrameRate=False`). The rewriter locates `t.MaxFPS` (`+0xdd857b0`) and `rhi.SyncInterval` (`+0xdc49da0`) via `dm/tools/ue_cvar.py`, so `hle_fpslock.c` controls the frame cap cleanly. The profile defaults to `fps_target 30` for locked 30 fps pacing on Android handhelds, while 60 fps remains selectable in Game settings.

## Tested on Android

Verified on an **AYN Odin 2** (Snapdragon 8 Gen 2 / Adreno 740, 16 GB RAM, Android 13 / SDK 33, docked 1920x1080) using the on-device player path:

- **On-device Import + Prepare** from base (`v0`, 6.68 GiB) + update (`v196608` / 1.0.3, 6.25 GiB) NSPs:
  - Import: ~5 min (`Borderlands 3.nup`, 8.3 GiB).
  - Rewrite: 1 min 44 s (`main` 70.5 s + `sdk` 4.9 s, parallel with split).
  - Targeted split (`libunoodle.so` ooz worker): 1 min 41 s, 66,477 shaders, byte-for-byte match with profile, 0 `[RED]` lines.
  - On-device shader translation: 7 min 7 s, 66,477 / 66,477 OK, 0 refused, 0 missing, 0 heat pauses.
  - Pack: 25 s (1,148.6 MiB).
- **Gameplay - Turnip 27.0.0-R2 (Vulkan 1.4.367, recommended)**:
  - Title screen, main menu, and **13.7 minutes of active gameplay** (24,709 paced frames; 24,900 on-screen frames across 83 consecutive 300-frame windows) walking, sprinting, jumping, crouching, meleeing, aiming/firing, and exploring Covenant Pass (prologue, Level 1 Siren).
  - Locked **30.0 fps** (mean 30.00 fps, min 29.8 / max 30.2 across 165 five-second windows, `interval 2 100%`), **0 dropped / 0 discarded frames**, on-screen **p99 33.33 ms**, GPU busy p50 median **14.7 ms** (13.8-20.9 ms), recording-start-to-GPU-end p50 median **17.3 ms**, median **415 draws/frame** (328-892), memory footprint steady at **3,497-3,585 MiB** (start 3,538 MiB, end 3,516 MiB), thermal **0**, **0 runtime `[RED]` lines**, and **no graphical glitches**.
  - Uncapped (`60 fps` cap) holds ~59.6 fps on title/menus (GPU busy p50 14.9 ms) and ~45.5 fps in heavy Covenant Pass vistas (GPU busy p50 21.2 ms, ~890 draws/frame), so 30 fps is the clean locked default.
- **Qualcomm system GPU driver (`Adreno (TM) 740, Vulkan 1.3.128`, Driver Build `1a285a84ae`)**:
  - Boots cleanly to the title screen at ~30 fps (0 failed pipelines, GPU busy p50 18.8 ms), but renders Amara's skin/clothing solid black on the main menu (leaving only her emissive Siren tattoos and sash) and hit a guest `Pure virtual function called!` abort (`main+0x4fa33bc`) while streaming into Covenant Pass. Use Turnip on Adreno 740.
