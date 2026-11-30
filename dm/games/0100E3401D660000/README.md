<!-- PEANUTS: Android bring-up of Ace Combat 7: Skies Unknown -->
# Ace Combat 7: Skies Unknown (`0100E3401D660000`)

Base game v0 (1.0.0, 15.2 GB): 88 RomFS files, almost all of it one Unreal pak (`Nimbus/Content/Paks/Nimbus-Switch.pak`) and 85 CRIWARE `.usm` movies (5.1 GB). Unreal Engine 4 with Wwise and CRIWARE, SDK 15.3.2; modules `main`, `subsdk0` (NintendoSDK_movie) and `sdk`.

## Status

Bring-up on Android: boots to the menus, the hangar (aircraft and special weapon selection) and missions at 59 fps on the Lenovo TB323FU (Adreno 840, Turnip), with the sky and trueSKY's clouds drawn. Known issue: some clouds, mostly distant ones, show straight rectangular cuts (see Open).

## Files and shaders

- The PC split of the `.nup` reads the pak's cooked packages and trueSKY's shader files: 19,913 shaders (pixel 16,718, vertex 2,914, compute 261, geometry 20).
- **Resolved: the sky and clouds were not drawn** (the app's "part of the game is not drawn" notice, 6 % of draws, 31 vertex shaders missing from the library). They are trueSKY's (Simul's sky and cloud plugin): precompiled NVN shaders in `Engine/Plugins/TrueSkyPlugin/shaderbin/Switch/*.nvn` (68 files, 67 shaders), which the split did not read. `dm/gfx/tools/shader_split.py` `truesky_shaders` reads them: after the file's header, each shader's control section (its length at +0x20, the code area's at +0x704) and right after it the code area. Checked against a capture run (`DM_NVN_SHDUMP`): it reproduces all 47 saved shaders' keys, and 20 more the run had not reached.
- **Open:** two packages are Oodle-compressed (`Maps/Mission/ms06/ms06_Phase_01.umap`, `VFX/DLC/Update02/Vehicles/uavr/.../FX_UavLaunch_OverSea.uasset`); the PC split cannot decode them without the Mac host (`DM_OODLE_HOST`), so their inline shaders are not in the tables yet.

## Found on this game

- **The code rewrite stopped at `jump table df8578`** (main+0xdf8578): a switch inside a loop checks `cmp w8,#3; b.hi` while its table load indexes `x10`, copied from `w8` before the loop (`mov w10,w8` at main+0xdf8480), with the `adr x18` form of `br x18` tables. `dm/tools/patch_nso.py` `copied_before` accepts that copy when it is proven: contiguous code, no call, no other writer of either register, and only the loop's own back edges landing between the copy and the check.
- **Missions drew a black world and sky** (the app's "part of the game is not drawn" notice, see Files and shaders): trueSKY's shaders were missing from the library.
- **trueSKY's clouds drew as black and white blocks at 9 fps**: its screen-tile composite (`1a7fd8f4159fb47f`) blends with its second output as the second source (dual-source blending), which read as zero. `dual_want.tsv` lists it; the clouds draw and the game is back to 59 fps.
- **Aircraft selection showed no aircraft, a washed-out hangar and a white glow**: CPU-filled textures in CPU-uncached pools reached the GPU unflushed, as on Jump Force. `tex_flush_upload on` and `tex_dirty_upload on` fixed it; a `DM_VK_NANSCAN=1` run afterwards found no NaN pass.

## Open

- **Rectangular cuts in the clouds** (on every driver, worst on Turnip; at Resolution scale 1x as well as 2x; Eden on the same tablet draws them correctly). They come from trueSKY's coarse cloud raytrace (compute `1ab0afe629408955`), which writes one 40x23 tile image (8x8 tiles of the 320x184 low-resolution cloud render, each 32-bit channel two packed halves, a `SUST.B` raw store into an RGBA32F texture); the fine raytrace (pixel `5ab56e98ed644a21`, binding 261) reads it, and the cuts follow the tile edges. Checked and ruled out: barriers (`DM_VK_DISPATCH_ORDER=1`, `DM_VK_BAR_NARROW=0`), `DM_VK_PSO_ASYNC=0`, the cloud volumes and their mip levels (the empty slices are the game's `ZeroBaseMip`), the 128x128x16 distance field (against the true distance), the shader's constants (`DM_VK_SB_PEEK`), the FMZ multiply rule, NaN in float min/max (already `NMin`/`NMax`), its `VMNMX` instructions, and denormal flushing of the packed tiles (the tile image read and written as integers made no difference).
