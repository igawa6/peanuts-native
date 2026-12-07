# Cadence of Hyrule (`01000B900D8B0000`)

Update 1.5.0 (v458752) over the base game, SDK 6.5.0 (as [Fire Emblem: Three Houses](../010055D009F78000/README.md)). Brace Yourself Games' engine (Crypt of the NecroDancer's) on NVN, FMOD audio. Modules `main`, `subsdk0` (NintendoSDK_movie), `subsdk1` (GLSLC, NVN's runtime shader compiler) and `sdk`. Four add-on packs: `01000B900D8B1001` (items, swipes and GUI textures), `01000B900D8B1002` (a `PLACEHOLDER` file only), `01000B900D8B1003` (points of interest, coloursets and boss textures) and `01000B900D8B1004` (GUI textures).

Status: plays on the AYN Thor. A long roaming session on Turnip (Balemuni Apex v2, driver ID 18): clean picture, saves written, the game's own 60 Hz present (interval 1; this `main` has no frame step and no engine frame limit for the host's cap to patch), steady-state frame intervals p99 18.4 ms. On the system Qualcomm driver (512.676, Adreno 740) it holds 60 presents a second (p99 16.72 ms, no dropped frame in the steady state) but its world shading flickers frame to frame, a known issue on that driver ([Open](#open)). The four add-on packs mount and the game reports them; the SDK movie module plays the game's videos; no GLSLC compile happened at run time in either driver's session, although `main` imports `glslcCompile`. The first device boots died of a too-small heap until the profile's `mem_used` was sized ([below](#what-it-needs)); since then the boot reaches the frame loop and the game holds about 2.0 GB resident.

## What it needs

| Setting | Where | Why |
|---|---|---|
| `mem_used 0x5400000` | [`game.tsv`](game.tsv) | the rewritten modules take 0x5000000 (80 MB), more than the default 64 MB the host reports beside the heap: `SetHeapSize(pool − 64 MB)` failed the pool check, the game ran on a 32 MB heap and died of `std::bad_alloc` in "Initializing text" ([Heap sized from the application pool less used memory](../../../docs/reference/memory.md#heap-sized-from-the-application-pool-less-used-memory)). With it: a 3.12 GB heap granted, measured on the device |
| 4 GB layout: `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`, `sys_resource 0x0` | [`game.tsv`](game.tsv) | the survey's guess, Fire Emblem: Three Houses' partition; the granted heap (3.12 GB) is what the game asked for with `mem_used` above, and nothing else of the layout was a problem on the device |

## Memory

- The game sets a heap of the application pool less the used memory and the NPDM declares no system resource, as Fire Emblem: Three Houses; 3.12 GB granted, about 2.0 GB resident in play.

## Files and shaders

- RomFS (the update's, a full image): FMOD banks `sound_banks/` (40 `.bank`, 1.06 GB), movies `video/` (14 `.mp4`, 0.59 GB), map points of interest `pois/` (87 `.xml`), `music/` (32 `.txt`), `textures_bin/` (BNTX), `fonts_bin/` (6 `.bffnt`), `luts_bin/`.
- Shaders: 22 (11 vertex, 11 pixel, no compute), all in the game's files: 18 in the precompiled BNSH containers of `shaders_bin/` (color, ellipse, identity, movie, SampleShader, shadow, upscale, world) and 4 BNSH embedded in `main`. The split needs no captured GLSLC outputs.
- The game composes its shadows from two colour-less passes that write depth masks (`world_shader` and `ellipse_shader`, each var0: the pixel shader declares no colour output) and the `shadow_shader` pass that draws the visible darkening; on Qualcomm's own driver those colour-less draws need [the host's depth-only blend workaround](../../../docs/reference/rendering.md#effects-in-32x32-cells-on-qualcomms-driver-a-draw-that-writes-no-colour-gets-wrong-pixel-shader-inputs), which the host applies by driver version.
- The add-on packs add no shader; they hold textures, points of interest and text images.

## Services

- `nn::aoc`: all four add-on packs mount (the game logs its own `aoc:` enumeration) and the game reads their content.
- `nn::audio` audio-in calls (`OpenAudioIn`, `StopAudioIn`, `CloseAudioIn`, `ListAudioIns`), `nn::swkbd` (save-name entry) and the network stack (`nn::socket`, `nn::nifm`, `nn::ssl`, `nn::ec`): no `[RED]` line and no visible fault in either driver's session; the software keyboard was not exercised.

## Found on this game

- The heap chain of [Heap sized from the application pool less used memory](../../../docs/reference/memory.md#heap-sized-from-the-application-pool-less-used-memory), on Android as on the Mac: 80 MB of rewritten modules against the default 64 MB reported, `MemoryPoolInitialize: non-virtual pool has no storage` (8 MB), then `std::bad_alloc`.
- New evidence for [Push descriptors corrupt deferred UBO updates inside a render pass on Qualcomm's driver](../../../docs/reference/rendering.md#push-descriptors-corrupt-deferred-ubo-updates-inside-a-render-pass-on-qualcomms-driver-android): the game's world shading flickers on the stock 512.676 driver with push descriptors off as well — `[auto] DM_VK_PUSH_DESC=0` engaged, the flicker unchanged — and `DM_VK_UB_DEFER=0` removes most of it, so on that driver the deferral corrupts through the update path that remains, not only the push-descriptor one. `push_desc_qcom_old` is therefore not in this profile: it changes nothing here and costs replay CPU.

## Open

- **World shading flickers frame to frame on the system Qualcomm driver (512.676, Adreno 740); Turnip renders it cleanly.** Tried on the device, one run each: `push_desc_qcom_old off` (no change; not in the profile), `DM_VK_UB_DEFER=0` (much less flicker, but three times the render passes and visible stutter; a diagnostic, not a setting to ship), `DM_VK_DEPTH_ONLY_BLEND=0` (the documented 32x32-cell corruption on objects instead, so the host's depth-only blend workaround is needed here). The cause lies in the driver's deferred UB updates ([Found on this game](#found-on-this-game)); what is still open is whether a cheaper avoidance of the trigger exists for the stock driver. Players on it see steady world shading with Turnip selected.
- The GLSLC import in `main` never compiled a shader at run time in either driver's session; if some screen does compile one, `DM_GLSLC_CAPTURE` captures it, as Fire Emblem: Three Houses's built-in shaders were captured.
