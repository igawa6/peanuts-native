# It Takes Two (`010092A0172E4000`)

Update 1.0.2 (v131072) over the base game; Unreal Engine 4 with Nintendo's NVN RHI. Modules
`main`, `subsdk0` (NintendoSDK movie library) and `sdk`. The RomFS is one 10 GB Unreal pak,
`Nuts/Content/Paks/Nuts-Switch.pak`, whose index holds no shader code archive: the shaders are
inline in the cooked packages (Oodle) beside `Engine/GlobalShaderCache-GLSL_SWITCH.bin`.

## Status

Provisional. The profile was converted from the working
[nx2android port](https://github.com/GJR787878/nx2android-it-takes-two), which played the title,
the hub and all chapters on an OPPO OPD2409 (SM8750P, Android 17) at 60 fps. **It has not been
packed or run with Peanuts.** Nothing here is a measurement on a Peanuts build.

## Tested on

None, on Peanuts. The nx2android runs this profile is derived from:

| Run | Device | Length | Frames | p50 | GPU p50 |
|---|---|---|---|---|---|
| alpha11, 30 fps | OPPO OPD2409 (SM8750P, Android 17) | 467 s | 14,100 | 33.14 ms | 12.71 ms |
| alpha12, 60 fps | same | 373 s | 20,399 | 16.65 ms | 8-12 ms |
| alpha13, 60 fps | same | 417 s | ~21,200 | 16.6-16.7 ms | 10.2-11.1 ms |

Memory in the alpha13 run: texture peak 701 MB, final 542 MB, GPU pool 227-382 MB, alias region
mapped 3.00 GB (application pool 3.21 GB). 55 alias stale reads remain.

## Builds

| Version | Modules |
|---|---|
| 1.0.2 / v131072 | `main=c4067e8cb3258656d8e9b448ee31aa38` `subsdk0=d0f13015e5badf2243d60a2bc9b978dd` `sdk=3644a6760469451cabc99f00c540acc2` |

## What it needs

| Setting | Where | Why |
|---|---|---|
| `shader_groups GlobalShaderCache=global #Engine/=engine #Nuts/=game` | `game.tsv` | the engine's global cache plus the material shaders inline in the cooked packages |
| `mem_reserve 0x1030000000`, `mem_alias 0x1008000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | `game.tsv` | Unreal's `nninitStartup` reserves a 62 GB region and `FMallocBinned3` takes 37 GB of it; the pool is the 4 GB Switch's 3285 MiB |
| `sys_resource 0x5000000` | `game.tsv` | the NPDM declares 80 MB of system resource |
| `address_space 39` | `game.tsv` | the NPDM says type 3 (`main.npdm`, META +0xc = 0x37, bits 1-3 = 3), and only the console's own 64 GB alias region holds the 62 GB engine region |
| `fps_target 60` | `game.tsv` | the Switch build is capped at 30; Unreal's own limit is found by name (`t.MaxFPS`) |

## Open

- **The shader split is checked.** A full split of the retail image (`shader_split.py` with
  `DM_OODLE_OOZ` on the open decoder, 2026-12-16) read the pak through `uepak.py`'s inline
  cooked-package path and found 32,118 shaders (geometry 81, pixel 24,779, vertex 5,087, compute
  2,171; sources: game 29,531, global 1,565, engine 1,022; 5,087 variation pairs) and its four tables
  are byte for byte the ones here, so the tables are this repository's own output and not the
  port's. It wrote `shader_files.tsv` (one row, `Nuts/Content/Paks/Nuts-Switch.pak`). What is not
  tested is the phone's own targeted split from those files.
- **sRGB present path.** In the nx2android source the sRGB fallback never ran for a normal game
  frame (`im_meta_srgb` stays 0 because the frame goes through `present_one()`), so the picture can
  be lighter than it should be. Whether Peanuts' Android present path needs the same fix is unmeasured.
- **`mem_used`.** Left at 64 MB. If `nnMain` returns at once, the three modules are larger than the
  default and this key has to be set (the Hyrule Warriors: Age of Calamity case in `dm/games/README.md`).
- **No frame-time measurements on Peanuts**, so `fps_target 60` is provisional and the profile is
  not ready for review.
