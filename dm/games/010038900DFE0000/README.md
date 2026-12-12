# What Remains of Edith Finch (`010038900DFE0000`)

Base `1.0.0` (`v0`), SDK 7.3.0 (`nnSdk-7_3_0-Release`). Unreal Engine 4.20 on NVN (`FMallocBinned3`).

## Shaders

19,694 shaders (20,723 modules, 352.7 MB `dmsh_vk.lib`, 0 failures) decoded from `FinchGame/Content/Paks/FinchGame-Switch.pak` (Unreal pak version 5, `PakFile_Version_RelativeChunkOffsets`; requires #1438).

## Status

Playable at 60 fps (`fps_target 60`, using the shared Unreal limiter on `t.MaxFPS` and `rhi.SyncInterval`) on Turnip with `DM_VK_DEFER_FREE=1` (#1431). Without `DM_VK_DEFER_FREE=1`, the title and boat sequence drop to 24 to 33.5 fps due to per-frame NVN memory pool give-back stalls.

## Tested on

- OnePlus Pad 2 (Adreno 750, 12 GB RAM, Android 16), `peanuts-native-0.1.9-dev` (`75402cfe42d5`), `DM_VK_DEFER_FREE=1`:
  - Turnip T30 (`26.3.0-T30-1.4.359`), 60 fps: 22.5 min (`78,607` frames), 59.2 fps median, peak footprint 2,281 MiB, 0 audio underruns.
  - Qualcomm system driver (`762.41` / `0x802fa029`): crashes on the loading screen (~frame 833 to 847) in `libllvm-qgl.so+0x463ed4`.
- Adreno 840 (Android 16, Docked 1x, 60 fps, `0.1.11-dev`):
  - Turnip Gen8 V39: 45 to 48 fps in the house, 22 to 26 fps on the boat; compiles Barbara's comic-book chapter cleanly.
  - Qualcomm system driver (`0x8034a01b`): 55 to 60 fps in the house, 30 to 34 fps on the boat.

## Builds

| Version | Module | Build ID |
|---|---|---|
| `1.0.0` (`v0`) | `main` | `e9578a470b1758517b18672d3b5ce1c1` |
| `1.0.0` (`v0`) | `subsdk0` | `1bfa289d84f5608331f88deedf2005c1` |
| `1.0.0` (`v0`) | `sdk` | `6bfe1085ed54bdf0dcc5d0ea0262b7c3` |

## Open

- Depends on #1431 and #1438 (draft until both land; `smoke.tsv` verified via `device_smoke.py`, Turnip 27.0.0-R2 soak, and a default-profile run without extra env overrides on the rebased head are pending those merges).
- Qualcomm system driver (`762.41`, Adreno 750) crashes on the loading screen in `libllvm-qgl.so+0x463ed4`.
- Qualcomm system driver (`0x8034a01b`, Adreno 840) lacks `VK_EXT_attachment_feedback_loop_layout` (black window reflections, darker shadows) and hits `-13` / `@gl_VertexIndex` shader errors in Barbara's chapter.
- Turnip Gen8 V39 (Adreno 840) can show minor blue/carpet glitches.
- Non-1x resolution scale: `0.75x` breaks UE4 auto-exposure/lighting (renders too dark); `1.5x` crashes on Adreno 840. Use Handheld 1x (720p) if higher FPS is needed.
- `pso_manifest.tsv` is still provisional.
