# TUNIC (`0100DA801624E000`)

Update 1.2.0 (v196608) over the base game, SDK 14.3.0. Unity 2020.3.36f1 IL2CPP with FMOD on NVN. Modules `main`, `subsdk0` (NintendoSDK_movie) and `sdk`; the `sdk` is build `2aef2cff…` (Batman: Arkham Knight's). Android bring-up on a Retroid Pocket 5 (Snapdragon, Turnip `27.0.0-R2`).

## What it needs

| Setting | Where | Why |
|---|---|---|
| Node area 1 GB → 62 MB | `dm/tools/sdk_patches.py` SDK-wide rules, `sdk` build `2aef2cff…`, `sdk+0x12d8b0` / `+0x12d94c` | the SDK's 1 GB node area takes the alias region's address space; see [Memory](#memory) |
| Region alignment 4 MB / 32 MB / 1 GB → 2 MB | `sdk_patches.py` SDK-wide rules, the same build, `sdk+0x12daa4` / `+0x12daac` / `+0x12dab0` | Unity's regions take their size class's slot, not twice; see [Memory](#memory) |
| `sys_resource 0x1000000` | [`game.tsv`](game.tsv) | the NPDM's 16 MB of system resource: virtual address memory |
| `mem_reserve 0x498000000`, `mem_alias 0x400000000`, `mem_stack 0x80000000` (16 GB alias + 2 GB stack region; the upstream 5 GB block is 0x140000000 / 0x118000000 / 0x10000000) | `game.tsv` | with `app_pool 0xCD500000`, `StandardAllocator` reserves 3.14 GB and the 4.375 GB alias region ran out of address space in the title loading (2026-12-06); the block is [Sea of Stars'](../01008C0016544000/README.md#memory) verified Android one; see [Memory](#memory) |
| `app_pool 0xCD500000` (3.285 GB) | `game.tsv` | the NPDM's heap |
| `pad_layout full` | `game.tsv` | the 3D layout (D-pad, right stick) |
| `recommend … driver=18` | `game.tsv` | prefer installed Turnip on Qualcomm drivers before 512.800, Sea of Stars' measured recommendation |

No code of the game is cut.

## Memory

- **Current (2026-12-06, RP5, Turnip `27.0.0-R2`, the 16 GB block):** the run plays the logos, the Unity title loading and into the game at 30 fps, past the frame 524 alias crash the upstream 5 GB block hit, to frame 1000+ (45.9 s), and past the in-game panel's operation-mode change — the boot and the flip both hold; the mode-0 `oe::SetPerformanceConfiguration` fault is [resolved](#memory) below.
- **Resolved (2026-12-06, the frame 524 alias crash):** the upstream 5 GB block exhausted the alias region — high-water mark +4.26 GB of 4.38 GB, a 2 MB address-region request got 0, and Unity's TLSF heap wrote `NULL + 0x1fffe0` (`CRASH sig=11 SEGV_MAPERR addr=0x1fffe0 pc=main+0x76901c`, thread `Loading.PreloadManager`). The mechanism is [Size-aligned regions exhaust the alias address space](../../../docs/reference/memory.md#size-aligned-regions-exhaust-the-alias-address-space) ([Sea of Stars](../01008C0016544000/README.md#memory) hit it on the same `app_pool` with a 4.375 GB region). The 16 GB block (Sea of Stars' verified Android block) clears it; the frame 1000+ run is the confirmation. The operation-mode crash is resolved on 2026-12-06 — see [Current](#memory): both the handheld boot (op mode 0 at frame 0, the original crash path) and the docked in-game flip now run past the `oe::SetPerformanceConfiguration` fault, frame 1507+ at 30 fps.

## Open

- **Resolved (2026-12-06): the operation-mode change** (Android, RP5): setting the operation mode to 0 makes the game call the one-argument `oe::SetPerformanceConfiguration(0x20004)` (with `x21` the null apm manager), which forwards to `nn::apm::SetPerformanceConfiguration` and faulted at `sdk+0x1c4fac`; fixed by the 1-arg no-op hook in `hle_oe.c` ([Performance configuration calls without an apm session](../../../docs/reference/services.md#performance-configuration-calls-without-an-apm-session)). Verified in handheld mode (`DM_OPMODE=0`), the exact boot path that crashed at frame 0: the hook fired at boot (`oe::SetPerformanceConfiguration(cfg=0x20004) ignored`) and the run reached frame 1507 at 30 fps with no fault; the docked in-game flip was equally clean in the 22:11 run.
- 13 expected stubs, "not yet on Android/Vulkan" (the prebuilt pipelines the replay does not have), and two `[RED]` lines `vk: ADPF session of 1 threads not made` in the 2026-12-06 run; neither stopped the frame loop.
