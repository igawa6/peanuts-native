# Star Wars: Knights of the Old Republic (`0100854015868000`)

Update 1.0.3 (`v196608`) over the base game, SDK 11.4.3 (`NintendoSDK_NVN-11_4_3`, `NintendoSdk_nnSdk-11_4_3`). **Aspyr's port of BioWare's Odyssey engine** with RAD Bink Video (`.bik`) and `nn::audio`, rendering with **NVN**, 64-bit. Modules `main`, `subsdk0` (`GLSLC`) and `sdk`.

## Status

**Bring-up on Android.** From a new game it boots through the BioWare/LucasArts/Aspyr/Bink intros and the 3D main menu into play, and played on through five module loads.

Tier B run (current; it replaces the Tier A run on the 0.2.1 release app): the head build on the test app (`dev.nxnative.android.peanutstest`, host `d5d0f9c63132`), Turnip `Turnip_Gen8_V39`, a new save and a fresh pipeline cache (no shader parts cache, 0 prewarm keys), the 60 fps cap. 1827.7 s in the frame loop (frames 0-102599), stopped by the user; a controller from about 465 s.

- Intro / Bink video (frames 0-1084, 0-34 s): 30.0 fps, the game's own pace, with 41-43 fps between frames 600 and 1021 (2 draws, GPU 1.5-2 ms).
- 3D main menu screens before the first module (frames 1084-23862, 34-471 s; 31 draws a frame throughout): 49.4-54.3 fps; frame time p50 17.83-19.78 ms, p95 36.30-40.20 ms, slowest 43.07 ms (300-frame windows from frame 1200). GPU-bound: GPU busy p50 17.6-19.6 ms and p90 35.1-39.0 ms against the 16.7 ms period, with the GPU at 680 of 680 MHz, so frames stay on screen for one or two refreshes in turn. The game draws at 1920x1080 into a 4x MSAA target (33.5 MB, 16 bytes a texel).
- Play (frames 23862-95396, 471-1690 s, 20.3 min): 58.7 fps on average, loads included. Frame time p50 16.71-16.94 ms in every one of the 238 300-frame windows, p95 at most 17.0 ms in 187 of them; 0 frames dropped on screen in 213 windows, 586 of 70674 (0.83 %) in all. In the 5-second windows at 59.4 fps or more (217 of 244), GPU busy p50 2.8-12.4 ms (median 8.0), p90 at most 15.9 ms.
  - GPU-bound dips (resolved cause; open on 1080p Turnip): `DM_VK_GPUPROF=60` shows that `74–77 %` of GPU time in both the 3D main menu and heavy rooms is shader pair `e129d7757153c9b3` / `3de07606bae14e77` (a 1-texture-sample alpha-tested `OpKill` shader drawn across hundreds of overlapping screen-space smoke/particle quads at `1920x1080`): `19.610 ms` in a single `1704`-vertex draw (`frame 9961`, `26.56 ms` total GPU) and `14.37 ms` across 6 draws (`2670` vertices) on the 3D main menu (`frame 1441`, `18.61 ms` total GPU). Running in Handheld (`1280x720` + SGSR 1) cuts the overdraw pixel count `2.25x` and holds `59.7 fps` locked (`GPU p50 9.2–10.6 ms / p90 9.8–11.3 ms`) in that same room.
  - Other drivers at `1920x1080` in the same Endar Spire save and 3D main menu: Qualcomm System (`0x802a4035` / `512.676.53`): menu `59.7 fps` (`GPU p50 14.1 ms`), heavy room `53.3–56.7 fps` (`GPU p50 16.7–17.8 ms`, `p90 33.2–35.1 ms`); Qualcomm `v840`: menu `59.7 fps` (`GPU p50 10.9 ms`), heavy room `59.3–60.2 fps` (`GPU p50 15.3–15.9 ms`), with some graphical glitches; Turnip `T31v2-toasted`: menu `10.8–11.3 fps` (`GPU p50 ~90 ms`).
  - Loads, on the game's main thread (not pipelines): 1277.8 ms (frame 24678, 485.5 s: 1254 ms of its CPU, 378 ms of file reads, 229 first texture uploads), 1250.8 ms (frame 86769, 1544.6 s: 1244 ms of CPU), 506.4 ms (frame 23862, 470.6 s).
- Movies at the game's own 30.0 fps (frames 95396-95925 and 96697-97010, 1690-1708 s and 1721-1731 s), a short scene between them at 48-59 fps.
- Play after a load (143.7 ms, frame 97016, 1731.4 s), frames 97200-102000 (16 windows): frame time p50 16.74-16.75 ms, p95 16.78-16.85 ms, slowest 19.98 ms; 0 frames dropped in every window (on-screen p99 16.74-16.75 ms); GPU busy p50 2.7-6.3 ms.
- Back to the menu: 502.5 and 524.3 ms frames (frames 102340 and 102366, 1822 s).
- Memory: footprint peak 1713 MiB (frames 101700-102000); 1297-1680 MiB in the 20 min of play, 1208-1237 MiB in the menu. Vulkan memory peak 1128 MiB (placed pools 683, images 349, scratch 96) at about 1710 s. `StandardAllocator` refused 0 (its last report: 8192 aligned allocations, 1787.3 MiB; heap free 1574.9 MiB at least). No low-memory event.
- Thermal status 0 in all 364 pace lines; the CPU clocks (2016, 2707 and 3187 MHz on the three clusters) and the GPU cap (680 MHz) do not change all run.
- Pipelines: 42 made in the run (the 42 keys of its `vk_pipelines.keys`): 13 made on the frame path (0.1 ms at most each), 28 in the background (1824 ms in all, longest 94.5 ms); 118 shader parts compiled in the background (1592 ms). No long frame comes from a pipeline. Background pipelines (`DM_VK_PSO_ASYNC=2`) skipped 1-23 draws in 13 frames, at 34, 470 and 488 s.
- One `[RED]` line, at boot: `ro::LookupSymbol cannot find chdir64 (first case)` (returns 0; save and INI I/O work).
- No missing shader in the 139-shader library in the whole run (no `[RED] shader ...: its draws are skipped` line).

## Tested on

- AYN Thor: Snapdragon 8 Gen 2 (QCS8550, Adreno 740), 12 GB (11.0 GiB reported), Android 13 (SDK 33).
- Turnip `Turnip_Gen8_V39` (`Mesa 27.0.0-devel (git-2648b2059f)`, driver ID 18, driver version `0x6863063`, Vulkan 1.4.367), Qualcomm System (`0x802a4035` / `512.676.53`, Vulkan 1.3.128), Qualcomm `v840`, and Turnip `T31v2-toasted`.

## Frame rate

- `fps_modes 30,60`: at `60` (the Tier B run's cap) play holds 59.7 fps outside the GPU-bound dips above (frame time p50 16.7 ms, about 8 ms of GPU work a frame). `30` is offered but not measured (Open).
- `audio_clock own`: chosen because the intro and load movies run at the game's own 30 fps, where the default `frames` follower misread the game as 0.495x speed and let the sound drift 225-377 ms ahead (the 0.2.1 run). In the Tier B run the follower read the game at 0.981 of real time in the 30 fps intro (p50), 0.994 in the menu at about 52 fps, 1.000 in play and 0.988 in the later movies. The sound stayed between 68 ms behind and 140 ms ahead (+140 and +106 ms at 895 and 1055 s, in GPU-bound dips), at a tempo of 0.990-1.000; 17 underruns in all (55.8 ms of silence), each at the start of a stream. Whether the game steps its world by elapsed time is not measured (Open).

## Builds

| Module | Build ID |
|---|---|
| `main` | `9224bd2bc211db440c0f3d710f0c404c` |
| `subsdk0` | `4dd097b435891c5e0e15a65dbe47124f` |
| `sdk` | `2d369d9999e3e10e665106f840ffff9b` |

## Shaders

- `shader_split.py` writes 139 rows into `shader_map.tsv` (pixel 90, vertex 49): 105 from `/shaders/Aspyr.PrecompiledShaders.{PS,VS}.1.bin`, 30 whole GLSLC outputs in `main`, and 4 run-time GLSLC outputs captured on-device via `DM_GLSLC_CAPTURE` (`/glslc_capture/=runtime`).
- **Run-time capture (current):** in the Tier B run the game ran GLSLC (`Compiling shader`) 4 times: `g_blit_vs`, `g_blit_ps` and `g_gammaRamp_ps` at boot and `ASLNullPixelShader` at 488 s, the 4 captured shaders. Its other 114 `ASL_BackgroundShaderCompiler::AddRequest` lines (`VertexProgID`, `FixedFunctionVS`, `FixedFunctionPS`) compiled nothing. Areas past the run's (five module loads, about 22 min of play) are not checked.
- `shader_files.tsv` from a full split with `DM_SPLIT_FILES`. A targeted split (`DM_SPLIT_TARGETED=1`) matches `shader_map.tsv`, `shader_facts.tsv`, `shader_pairs.tsv`, and `pso_pairs.tsv` byte for byte.

## Found on this game

- **Memory:** `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`, `sys_resource 0x0`, `address_space 39`. `StandardAllocator` reported 0 refusals across boot, the menu and 22 min of play (peak host footprint 1713 MiB, Tier B run).
- **Run-time GLSLC:** `main` compiles shaders at run time via `subsdk0` (`glslcInitialize` / `glslcCompile`); `/glslc_capture/=runtime` is required in `shader_groups`.

## Open

- The `30` cap of `fps_modes` is not measured, nor the game speed at either cap (10 game seconds against 10 s; for `audio_clock own`, a 3-second walk at `30` and `60`).
- Areas past the Tier B run's may compile run-time GLSLC shaders that the 4 captured ones do not cover.
- `ro::LookupSymbol cannot find chdir64` is unanswered (harmless, returns 0).
