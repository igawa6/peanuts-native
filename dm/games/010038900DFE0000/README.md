# What Remains of Edith Finch (`010038900DFE0000`)

Base `1.0.0` (`v0`), SDK 7.3.0 (`nnSdk-7_3_0-Release`). Unreal Engine 4.20 on NVN (`FMallocBinned3`). Modules `main` (`e9578a470b1758517b18672d3b5ce1c1`), `subsdk0` (`1bfa289d84f5608331f88deedf2005c1`), and `sdk` (`6bfe1085ed54bdf0dcc5d0ea0262b7c3`).

## Shaders

19,694 shaders (20,723 modules, 352.7 MB `dmsh_vk.lib`, 0 failures) decoded from `FinchGame/Content/Paks/FinchGame-Switch.pak` (Unreal pak version 5, `PakFile_Version_RelativeChunkOffsets`; requires #1438).

## Android

### Status

Playable at 60 fps (`fps_target 60` is now enabled by default in `game.tsv`, using the shared Unreal limiter on `t.MaxFPS` and `rhi.SyncInterval`; pass `DM_FPS_TARGET=0` to revert to 30 fps) on Turnip with `DM_VK_DEFER_FREE=1` (#1431). Without `DM_VK_DEFER_FREE=1`, the title/boat sequence drops to 24-33.5 fps due to per-frame NVN memory pool give-back stalls (~3.1 MB pool allocated and finalized every frame).

`depth_mode zero` and lowercase `shader_groups` (`shaderarchive-global-=global shaderarchive-=game`) in `game.tsv` were aligned with upstream `seedds/nxnative` (MIT).

### Tested on

- **Device:** OnePlus Pad 2 (`OPD2403`, Snapdragon 8 Gen 3, Adreno 750, 12 GB RAM, Android 16 / SDK 36), `peanuts-native-0.1.9-dev` test APK, `DM_FPS_TARGET=60`, `DM_VK_PSO_ASYNC=2`, `DM_VK_NDSR=4` (`sgsr1`).
- **Turnip (`Turnip Adreno Driver T30 (@Mr_Purple_666)`, `26.3.0-T30-1.4.359` / `PurpleVK 26.3.0-devel`, Vulkan `1.4.359`):**
  - 22.5 min (`78,607` frames) with `DM_VK_DEFER_FREE=1`, `DM_VK_TBUF_COPY=0`, `DM_UE_TEXTURE_POOL=1000`, `DM_THERMAL_CAP=1`: **59.2 fps median** (87.6% of windows >=58 fps), `footprint` 2,281 MiB, 839 graphics + 13 compute pipelines, 0 audio underruns, clean save commit.
- **Qualcomm system driver (`762.41` / `0x802fa029`, compiler `E031.45.02.26`):**
  - Crashes on the loading screen (~frame 833-847) with `SIGSEGV addr=0x48` (`x0=0`) in `libllvm-qgl.so+0x463ed4`.

#### Adreno 840 (Android 16, Docked 1x & Handheld 1x, 60 FPS)

##### Resolution Scale

**1x scale is required.**

- **`0.75x`:** Breaks UE4 auto-exposure/lighting (everything renders too dark on both Qualcomm System and Turnip).
- **`1.5x`:** Hits Adreno 840 depth-blit limitations and replay-queue timing crashes.
- Use **Handheld 1x (720p)** instead of `0.75x` if higher FPS is needed.

##### Driver Trade-offs (`game.tsv` recommends Turnip over Qualcomm System)

- **Turnip Gen8 V39 (recommended):** Accurate lighting/window reflections and compiles Barbara's comic-book chapter cleanly without shader errors; runs ~45–48 FPS in the house and ~22–26 FPS on the boat (Docked 1x). Minor blue/carpet glitches can occur on Gen8 V39.
- **Qualcomm System Driver (`0x8034a01b`):** ~35% faster (near-locked 55–60 FPS in the house, ~30–34 FPS on the boat) with no carpet glitches, but lacks `VK_EXT_attachment_feedback_loop_layout` (causing black window reflections and darker shadows) and hits `-13` / `@gl_VertexIndex` shader compiler errors in Barbara's chapter.

## Builds

| Version | Module | Build ID |
|---|---|---|
| `1.0.0` (`v0`) | `main` | `e9578a470b1758517b18672d3b5ce1c1` |
| `1.0.0` (`v0`) | `subsdk0` | `1bfa289d84f5608331f88deedf2005c1` |
| `1.0.0` (`v0`) | `sdk` | `6bfe1085ed54bdf0dcc5d0ea0262b7c3` |

## Open

- **Qualcomm system driver (`762.41` / `0x802fa029`, Adreno 750):** Crashes on the loading screen (~frame 833-847) in `libllvm-qgl.so+0x463ed4`.
- **Qualcomm system driver (`0x8034a01b`, Adreno 840):** Lacks `VK_EXT_attachment_feedback_loop_layout` (black window reflections and darker shadows) and hits `-13` / `@gl_VertexIndex` shader compiler errors in Barbara's comic-book chapter.
- **Turnip Gen8 V39 (Adreno 840):** Minor blue/carpet glitches can occur; Docked 1x drops to ~22–26 FPS on the boat.
- **Non-1x resolution scale (Adreno 840):** `0.75x` breaks UE4 auto-exposure/lighting; `1.5x` hits Adreno 840 depth-blit limitations and replay-queue timing crashes.
- **Memory layout (`game.tsv`):** Uses the `ue_malloc.py` / `ue_region.py` Unreal Engine 4.20 layout (`mem_reserve 0x1028000000`, `app_pool 0xCD500000`); `dm/games/010038900DFE0000/pso_manifest.tsv` is still the provisional header.
