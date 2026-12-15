# It Takes Two (`010092A0172E4000`)

Update 1.0.2 (v131072) over the base game; Unreal Engine 4 with Nintendo's NVN RHI. Modules
`main`, `subsdk0` (NintendoSDK movie library) and `sdk`. The RomFS is one 10 GB Unreal pak,
`Nuts/Content/Paks/Nuts-Switch.pak`, whose index holds no shader code archive: the shaders are
inline in the cooked packages (Oodle) beside `Engine/GlobalShaderCache-GLSL_SWITCH.bin`.

## Status

Playable on Android with Turnip. It boots from the library into the game with sound and player
control, and the player's 816 s run at the 120 cap found no problem to report. The default cap is
60 fps; 90 and 120 are offered, and 120 was measured (below): the frame time p50 is 8.33 ms where
the phone keeps up, and the run averaged 87.7 fps over 816 s. The profile started as the working
[nx2android port](https://github.com/GJR787878/nx2android-it-takes-two), whose runs are kept below
as the history of the same device.

## Tested on

### Android: OPPO OPD2409, Turnip "Gen8 V39-patched"

Adreno 830v1 (Snapdragon 8 Elite), 15.1 GiB RAM, Android 17 (SDK 37), 144 Hz panel; driver Turnip
Gen8 V39-patched, Mesa 27.0.0-devel (git-2648b2059f), Vulkan 1.4.367 (the Qualcomm system driver
did not run). Build `main=c4067e8cb3258656d8e9b448ee31aa38`, app 1.3.16.

| Run | Cap | Length | Frames | p50 | GPU p50 | Average |
|---|---|---|---|---|---|---|
| 2026-12-16, gameplay | 120 | 816 s | ~70,500 | 8.33-8.40 ms | 5.1-6.3 ms | 87.7 fps, 13.9 W |

The 120 cap held: 32 of the run's 160 five-second windows averaged 110 fps or more and 43 more were
between 90 and 110; the window the launcher logged says `window 120 fps, panel 143.98 Hz`. The
windows under 60 fps are the shader-learning stretch at the start (the first 300 frames p99 159.77
ms) and the last ~50 windows, after the phone reported thermal status 1 (SoC peak 105 °C), where the
GPU time goes from 5.5 to 10.9-13.1 ms. Memory: footprint 1,759-1,904 MiB. 353 stutters, mostly in
the shader-learning and thermal stretches. Instant replay was on for the whole run and cost 4-5 ms
a frame (its CPU 4-5 ms), which is more than half the 120 fps frame budget: a run with it off is not
measured yet.

The nx2android runs this profile was derived from:

| Run | Cap | Length | Frames | p50 | GPU p50 |
|---|---|---|---|---|---|
| alpha11 | 30 | 467 s | 14,100 | 33.14 ms | 12.71 ms |
| alpha12 | 60 | 373 s | 20,399 | 16.65 ms | 8-12 ms |
| alpha13 | 60 | 417 s | ~21,200 | 16.6-16.7 ms | 10.2-11.1 ms |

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
| `fps_target 60`, `present_interval display`, `fps_limit 60`, `fps_modes 30,60,90,120`, `fps_limit_max 120` | `game.tsv` | the Switch build is capped at 30; Unreal's own limit is found by name (`t.MaxFPS`), and display pacing with the limiter is how the 90 and 120 caps hold (measured above) |
| `fpslocker c4067e8c… target_f32 0xacf9130/0x0 2 0` | `game.tsv` | the host's own Unreal rows take 15 to 60 only, so 90 and 120 are written into `t.MaxFPS`'s value (the console variable at `0xacf9120`, its value pointer at +0x10, both thread copies) |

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
- **The game's own timing at 120** was not checked frame by frame; the run's animation looked right
  to the player but a side-by-side with the 60 cap is not recorded.
- **Instant replay on.** The 120 cap run had it on (4-5 ms a frame, more than half the 8.3 ms budget);
  a run with it off, and the shader-learning stretch measured again on a second launch, are not done.
