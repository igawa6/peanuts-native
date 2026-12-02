# DOOM Eternal (0100B1A00D8CE000)

id Tech 7, SDK 12.3.1, NVN, Havok, Wwise. Shaders are NVN GLSLC outputs stored in Oodle Kraken-compressed `renderProgResource` entries inside `IDCL` v12 `.resources` archives (`base/gameresources.resources`, `base/gameresources_patch1.resources`, `base/gameresources_patch2.resources`; read by `dm/gfx/tools/shader_split.py`).

## Status

Playable on Turnip 27.0.0-R2 with 60 fps `fpslocker` mode, `render_cond on`, clustered-lighting global-memory helper bypass (`vka_spv_gmem_bypass`), and the `RenderSubmit` handoff race fix (`patches.py`). Verified through 21.0-minute continuous active gameplay soaks in Level 1 ("Hell on Earth") on both AYN Odin 2 and AYN Thor (zero crashes, zero graphical glitches, flat memory).

## Tested on

- **AYN Odin 2** (Snapdragon 8 Gen 2, Adreno 740, 14.9 GiB RAM, Android 13, Turnip 27.0.0-R2 / Vulkan 1.4.367):
  - 3D Main Menu and lighter corridors: 59.8-60.2 fps locked (16.7 ms, 0 dropped frames).
  - Level 1 ("Hell on Earth") active gameplay: p50 59.4 fps across 217 gameplay pace windows (11.5-27.5 fps in heavy 2,000-6,518-draw cathedral angles, up to 60.2 fps in corridors); 21.0 continuous minutes (66,104+ frames), zero crashes, zero deadlocks, zero graphical glitches across spawn, pitch-down floor grates, pitch-up ceiling/volumetrics, and periodic combat screenshots; steady Vulkan memory p50 880 MiB (max 923 MiB), completely flat `VmHWM` (3,447,276 kB from minute 2.5 through minute 21.0).
  - All 5 DLCs (`0100B1A00D8CF001`..`005`) mounted and detected.
- **AYN Thor** (Snapdragon 8 Gen 2, Adreno 740, 12 GiB RAM, Android 13, Turnip 27.0.0-R2 / Vulkan 1.4.367):
  - 3D Main Menu and lighter corridors: 58.9-59.0 fps locked (16.96 ms, 0 dropped frames).
  - Level 1 ("Hell on Earth") active gameplay: 18.5-28.0 fps in heavy 4,500-draw cathedral angles (GPU busy 34.7-51.6 ms, replay CPU 21.5-40.2 ms), up to 59.0 fps in corridors; 21.0 continuous minutes (70,400+ frames), zero crashes, zero graphical glitches, steady Vulkan memory 877-908 MiB (placed pools 430 MiB, images 352 MiB, scratch 96-112 MiB), process footprint ~2,485 MiB.
  - All 5 DLCs (`0100B1A00D8CF001`..`005`) mounted and detected.
- **AYN Thor** (Qualcomm system driver, `driverID 8`): boots to 3D Main Menu (~47.5 fps) and enters Level 1 (~9.5 fps), with shader/storage-image failures noted under Open.

## Builds

- `v983040` (1.15): `main=3aaa4d3e5a1a0f88aebdb473568ed36d`, `sdk=2217a4a3c1f3c883278de72f8b008224`.

## Open

- **Qualcomm system driver (`driverID 8`):** 5 `GMEM_MAP` compute pipelines fail to compile (`VkResult -13`), and volumetric fog shader `8feae373769d84fc` bindings 7/8 log `no view of shape 0x82 (storage)` on `80x45x48` `format 0x3f` (`B10G11R11`) 3D textures.
- **Heavy depth-prepass draw count on Turnip:** opening Level 1 angles submit ~3,000 depth-prepass draws (`507d6f7ae05c20f2`) with ~2,400 occlusion queries per frame (~29 ms GPU in sysmem mode), limiting those heavy angles to ~19-28 fps while lighter corridors and menus lock at 59-60 fps.
