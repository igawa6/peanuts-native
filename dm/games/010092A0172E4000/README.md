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
| `address_space 39` (commented out) | `game.tsv` | only the console's own 64 GB alias region holds the 62 GB engine region; confirm from `main.npdm` with `tools/npdm_check.py` |
| `fps_target 60` | `game.tsv` | the Switch build is capped at 30; Unreal's own limit is found by name (`t.MaxFPS`) |

## Open

- **The shader split is the risk.** The shaders are inline in Oodle-compressed cooked packages and
  the nx2android port needed `porter/ue_inline.py` to read the `FShaderMapResourceCode` records.
  Peanuts has `uepak.py`, `ssr_ue_io.py` and `ooz_split.py`, but no reader registered for this
  layout. If `Prepare` stops at the shader split, that reader is the missing piece, and it is an
  engine change (its own pull request), not a profile row.
- **sRGB present path.** In the nx2android source the sRGB fallback never ran for a normal game
  frame (`im_meta_srgb` stays 0 because the frame goes through `present_one()`), so the picture can
  be lighter than it should be. Whether Peanuts' Android present path needs the same fix is unmeasured.
- **`mem_used`.** Left at 64 MB. If `nnMain` returns at once, the three modules are larger than the
  default and this key has to be set (the Hyrule Warriors: Age of Calamity case in `dm/games/README.md`).
- **No frame-time measurements on Peanuts**, so `fps_target 60` is provisional and the profile is
  not ready for review.
