# The Hong Kong Massacre (`01001950137D8000`)
<!-- games table row: sdk=8.3.3 | engine=Unity 2019.2.5f1 IL2CPP, FMOD -->

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Update v65536 over the base game, SDK 8.3.3. **Unity 2019.2.5f1** (IL2CPP) with FMOD, rendering with **NVN**. Modules `main`, `subsdk0` (NintendoSDK_movie) and `sdk`. Every serialized file is stripped of type trees, so the split reads the `Shader` objects with a layout written out for this Unity version (`SHADER_2019_2` in `unityfs.py`) and the `ComputeShader` objects with the 2019.4 one.

## Status

Provisional profile: plays at 60 fps on the Lenovo TB321FU and the AYN Odin 3 (both Turnip Gen8 V39) through the title, the intro and level 1, with the picture right and no crash; both Game Settings options were run (Skip cutscenes on the Odin 3, 2026-11-23; Force 1080p on the Lenovo, 2026-11-26). The profile is the survey's provisional one (`scripts/build_ipa_from_nsp.py` with `dm/games/profile_guess.py`), with its shader tables as `shader_split.py` wrote them. It is not in any list of supported games. The Force 1080p handheld path and longer play were not run (Open).
Checked at the newest default-gate epoch (baseline 3, `DM_VK_IMG_GPU_ONCE`) on 2026-12-13: the menu, the mission
select and level 1 gameplay at 57–60 fps on Turnip, with no `[gate]` fallback line, no crash and 0 `[RED]` lines,
on a pack rebuilt from the current dev tools (860.8 MiB).

## Tested on

| Device | Driver | Result |
|---|---|---|
| Lenovo Legion TB321FU (Snapdragon 8 Gen 3, Adreno 750, Android 16) | Turnip Gen8 V39 | Boot, intro, menu, level 1: 60 fps, picture right, no crash. Force 1080p in Docked: 54.8-56.6 fps, GPU p50 14.8 ms (720p: 57.1-57.5 fps, p50 8.7 ms). |
| AYN Odin 3 (Snapdragon 8 Elite, Adreno 830) | Turnip Gen8 V39 | Boot, intro skip straight to the level, 60.8 fps; 60 fps in play, no crash. |
| GameForce Ace (RK3588, Mali-G610 MC4, Android 13) | PanVK faux123 v1.1.9 | The first level plays at 31 fps at 1280x720 and 19 fps with Force 1080p: GPU-bound (open, see Frame rate). |

## Builds

| Module | Build ID |
|---|---|
| `main` | `02a312797deb284ebb1467468ef01212` |
| `subsdk0` | `87a23da43d5578d6bbfe9051522bc961` |
| `sdk` | `b540b7722bf411f8d8a41e6c1457b73a` |

Only update v65536 is registered (display version 1.0.1, the bundle version in the update's `Data/data.unity3d` player settings; the dump carries no control data). The shader tables were split from the update's RomFS, which is the whole patched tree.

## Shaders

181,215 shaders: 98,023 vertex, 83,126 pixel, 63 compute and 3 geometry. 181,210 come from the player's serialized files under `Data/` and 5 are GLSLC outputs of Unity's player in `main`. The split reported no unreadable file (no `[RED]` line) and no key conflict. The tables carry 63 compute answers, 409 vertex/pixel pairs within BNSH variations and 97,754 supplemental vertex/pixel pairs (BAHS program variations and legacy Unity pass-input covers); `pso_manifest.tsv` and `bf_want.tsv` are empty. The pack made 185,259 SPIR-V modules, every one valid for `spirv-val`, with no `[RED]` line.

## Memory

| Key | Value |
|---|---|
| `sys_resource` | `0x2000000` |
| `mem_reserve` | `0x140000000` |
| `mem_alias` | `0x118000000` |
| `mem_stack` | `0x10000000` |
| `app_pool` | `0xCD500000` |

The NPDM declares 32 MB of system resource, so `IsVirtualAddressMemoryEnabled` is true. The SDK's node area is cut to 62 MB by `packer/sdk_patches.py`'s SDK-wide rules (implementation 5 of 9 matched this `sdk` build); the 2 MB alignment rule matches nothing here. The alias region's high-water mark was not measured.

## Frame rate

`present_interval display`. The game sets present interval 2 (30 fps); Unity times its logic in seconds, so presenting every display tick runs it at 60 fps at the game's own speed (checked on both devices). The host cannot cap this game through the app's Frame rate setting: `main` has neither a frame step nor an engine frame limit the host writes.

**Mali (current, open):** on a GameForce Ace (RK3588, Mali-G610 MC4 at its top clock of 1 GHz, PanVK faux123 v1.1.9, 2026-12-04) the first level plays at 31 fps at 1280x720 and 19 fps with Force 1080p. It is GPU-bound: 31-32 ms of GPU time a frame at 720p, 52 ms at 1080p (Adreno 750 on Turnip: 8.7 and 14.8 ms). From those two points about 16 ms is independent of the resolution: the two 4096x2048 shadow-map passes (4.4 ms, 830k vertices), barriers, uploads and clears (3.7 ms), vertex work. The other 16 ms scales with the pixels: the G-buffer pass (3.9 ms, 270 draws) and about 30 single-quad post passes at 0.7-1.5 ms each, which is pixel-shader time (the split profile puts a 720p pass's load and store at only 0.14-0.45 ms). AFBC is already on for the render targets (RGBA16F at 8.60 bytes a texel, D24S8 at 4.40). Host recording is 21.5 ms a frame for about 855 draws (draws 13.6 ms, encoder drain 4.7 ms), so the CPU would hold the game near 45 fps even with a faster GPU; putting every thread on the A76 cores (`DM_VK_AFF_ALL=240`) changed nothing. No ADPF session can be made on this device's Android 13. 60 fps at 720p would need both halved.

## Graphics settings

The game has a settings page (quality, VSync, resolution, controls), but the Switch build shows a sound-only variant and the full page is inactive. Il2CppDumper on the update's `main` and `global-metadata.dat` (output in the work folder's `il2cpp/`) shows `SettingOptionsBase` and `OptionSettingBase`; the pause-menu prefab is in `sharedassets4.assets` inside `data.unity3d`. `PauseMenuFinalBase._OptionSettingBase` points to `GameSettingsSound (2)_SWITCH`; the full page `GameSettingsSound (2)` exists but its GameObject's active flag is 0. `OptionSettingBase.Activate` only tweens and fades the page and sets its CanvasGroup interactable; it never calls `SetActive(true)`, so a code patch cannot show the full page. Re-enabling it needs an asset patch of `sharedassets4.assets`: point `_OptionSettingBase` to the full page's component and set that GameObject active (and optionally the Switch page inactive). The page's own setters are stubs in this build: `SettingOptionsBase.SetQuality`, `SetFullscreen`, `ToggleVSync` and `SetResolution` are `ret` (main+0x3bc6f0..0x3bc720), so the page would change nothing even when shown.

### The quality levels

`globalgamemanagers`'s `QualitySettings` (class 47) holds two levels, `m_CurrentQuality` 0 (`Standard`):

| Value | Standard (0) | Low (1) |
|---|---|---|
| `textureQuality` | Full (0) | **Half (1)** |
| `shadows` | All (2) | All (2) |
| `shadowResolution`, cascades, distance | Low (0), 2, 50 | same |
| `antiAliasing` | off (0) | off (0) |
| `anisotropicTextures` | disabled (0) | disabled (0) |
| `lodBias`, `maximumLODLevel` | 1.0, 0 | same |
| `particleRaycastBudget` | 64 | same |
| `vSyncCount` | 2 | 2 |
| `pixelLightCount` | 1 | same |
| `softParticles`, `softVegetation` | on | same |
| `realtimeReflectionProbes`, `billboardsFaceCameraPosition` | off | same |
| streaming mipmaps | off (512 MB, 512 renderers/frame, 2 levels, 1024 IO) | same |
| async upload | 5 ms, 2 MB, persistent | same |
| `resolutionScalingFixedDPIFactor` | 1.0 | same |

The levels differ only in `textureQuality` (full vs half). Changing the level changed nothing on the phone: the main menu and level 1 were pixel-equivalent at `Low` and at `Standard` (an A/B comparison of screenshots on the Lenovo, 2026-11-26), and the host's texture sizes were the same. **Open:** the cause is not established (the game's own textures have mipmaps in the assets, so a texture trim should have shown; it may load them after a fixed upload path). No option exposes the levels.

### Resolution

`NintendoSwitchManager.ResolutionCheck` (main+0x50c1f0) calls `QualitySettings.SetQualityLevel` and `Screen.SetResolution` by the operation mode (console 1920x1080, handheld 1280x720), but it runs only on an operation-mode notification (message 30), which never arrives at boot; the game stays at Unity's 1280x720. The **Force 1080p** option calls ResolutionCheck from `LoadPreferenceAtStart.Start` (scene 1, the first code that runs with the display up; calling it from `SwitchInit.Awake` in scene 0 crashed in Unity's string code), turns its handheld branch (`main+0x50c2a4`'s `cbz w0, #0x50c330` becomes a branch to the console path) into the console path, and nops its `SetQualityLevel` calls, so Docked and Handheld both render 1920x1080 and only the size changes. Verified in Docked on the Lenovo TB321FU (Turnip, 2026-11-26): `WindowCrop` 1280x720 → 1920x1080, new 1920x1080 render targets, the room clearly sharper (rug fringe, grout, HUD strokes), 57.1-57.5 fps at 720p vs 54.8-56.6 fps at 1080p, GPU p50 8.7 → 14.8 ms and p90 17.4 → 29.4 ms. The handheld path was not run yet. VSync is not exposed: `LoadPreferenceAtStart.Start` sets `vSyncCount` 0, `SettingOptionsBase.Start` forces it to 2, and the profile's `present_interval display` sets the pace anyway. Fullscreen has no meaning on Android.

## Skip intro

The boot plays scene 0 (`Init`, `untoldtales_intro.webm`) and scene 1 (`IntroVideos`, `Intro_Logos.webm`) before `MainMenuFinal`, about 20 s. Both use `CutsceneVideoPlayerBase`, which loads its `LevelToLoad` when the video ends; the story cutscenes (scenes 39–47) use the same class. The profile's `DM_HKM_SKIPINTRO` option (update v65536 only) replaces the `Debug.Log` at the end of `CutsceneVideoPlayerBase.Start` (main+0x401c60) with a check of the active scene's build index: for 0 or 1 it calls `SkipCutscene`, which loads the next scene at once. On the Odin 3 (Turnip, 2026-11-21) the menu showed about 9 s after launch, with no logos. Story cutscenes were not replayed with the option on.

## Saves

The game has no quit option; it writes its `PlayerPrefsX` files at save points (level load, the level-select fade, the main menu, a new game) and on `Application.quitting`, which Unity runs when Horizon sends the exit request (AppletMessage 4) while the game holds `nn::oe::EnterExitRequestHandlingSection`. A Stop that sends the exit request and waits for the game to leave that section keeps progress since the last save point; swiping the app away or force-stopping it loses that progress.

## Open

- **Current: an intro flicker on first starts.** With an empty pipeline cache the game builds pipelines in the background (`DM_VK_PSO_ASYNC=2`), and single frames during the logos and cutscenes show raw memory (stripes, font fragments) instead of the picture: a screen recording on the Odin 3 caught such a frame every sixth frame of one start. Starts after the first were clean. The cause is not yet confirmed; a cold-cache start with `DM_VK_PSO_ASYNC=0` was not run.
- **Cyan flat blocks in the first room** (along the top wall and on a ledge in the lower-right room): the log shows no missing shader, fallback texture or skipped draw, so they may be the game's own look (lit tanks, moonlight); not checked against the real game.
- **The videos' path is unknown.** The host's `movie::Decoder` constructor is never called (no `[movie]` line with `DM_MOVIE_TRACE=1`); `main` uses Unity's `SwitchVideoPlayer` and the `movie::Extractor` in `subsdk0` runs natively, so how the video pictures reach the screen is not established.
- The Force 1080p option's handheld path was not run yet; longer play and the pad layout were not checked, and the Qualcomm driver was not tested.

## Found on this game

- The Unity 2019.2 `Shader` layout: [Unity Shader layouts written out for players without bundles](../../peanuts-docs/reference/shaders.md#unity-shader-layouts-written-out-for-players-without-bundles).
- The jump table's zero guard as `and` + `cbz`: [Zero-guarded complemented jump-table index](../../peanuts-docs/reference/rewriter.md#zero-guarded-complemented-jump-table-index).

## Game options

- **Skip cutscenes** (`DM_HKM_SKIPALL`): the `CutsceneVideoPlayerBase.Start` patch without the scene gate (`main+0x401c70`'s `cmp w0, #1; b.hi` becomes a nop), so every `CutsceneVideoPlayerBase.Start` tail-calls `SkipCutscene` and loads `LevelToLoad` — the intro videos and the story cutscenes (scenes 39-47) all skip to their level. Verified on the Odin 3 (2026-11-23): the game goes straight past the intro to its level-loading screen, 60.8 fps.
- **Force 1080p** (`DM_HKM_RES1080`): renders at 1920x1080 instead of the game's 1280x720 in Docked and Handheld by calling the game's own `ResolutionCheck` at the intro scene's start (see [Resolution](#resolution)), with its handheld branch turned into the console path; the quality-level calls are noped so only the size changes. Verified in Docked on the Lenovo TB321FU (Turnip, 2026-11-26) through the launcher's Game settings: sharper picture, 54.8-56.6 fps, GPU p50 14.8 ms (720p: 57.1-57.5 fps, p50 8.7 ms). The handheld path was not run yet. Update v65536 only.
