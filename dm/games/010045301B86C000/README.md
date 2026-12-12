# Romancing SaGa 2: Revenge of the Seven (`010045301B86C000`)

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Update 1.1.0 (v196608) over the base game, SDK 16.2.6. Square Enix, Unreal Engine 4.27.2 (`UnrealEngine-4_27_2` in `main`), NVN. Modules `main`, `subsdk0` (NintendoSDK_movie) and `sdk`.

## Status

Plays on Android on Turnip: a new game, several battles and saves, 10 minutes past the start, with no crash, no graphics errors seen by the player and no `[RED]` line besides the expected "not yet on Android" stubs. Mostly 60 fps; `[vk] fps` readings of 24-27 (three) and 48-50 (two), and hitches of up to 1.5 s, which the player saw between scenes. On Qualcomm's own driver textures flicker and the game crashed at 131 s (Open): use Turnip.

| Run (AYN Thor, 2026-12-04) | Peanuts | Length | Result |
|---|---|---|---|
| Turnip | test build 9c849334 (abd711af plus this profile and unrelated Trails changes) | 34,573 frames, 611 s | no crash, stopped by the player; last 300-frame windows p50 16.61-19.32, p95 21.31-28.75 ms; 102 frames over 100 ms, longest 1,516.7 ms |
| System driver | the same | 6,273 frames, 131 s | flicker, then a driver crash; no battle reached; last windows p50 16.64-17.25, p95 18.29-33.64 ms |

The player said the game speed felt normal at 60 fps. It was not measured, so the profile offers no frame-rate key.

## Tested on

- AYN Thor: Snapdragon 8 Gen 2 (Adreno 740), Android 13.
- Drivers: Turnip Gen8 V39-patched (Mesa 27.0.0-devel, git-2648b2059f, Vulkan 1.4) and the system driver (Qualcomm Adreno Vulkan Driver, build 69e13475cb, driver version 0x802a4035).
- The Peanuts test app (`dev.nxnative.android.peanutstest`), pack built on Linux.

## Builds

| Module | Build ID |
|---|---|
| `main` | `d7a32c718e9d63639fa1cc7ef29b836d` |
| `subsdk0` (NintendoSDK_movie) | `220d36873cbb6d5dc39a9a37127ea80d` |
| `sdk` | `a5cb2175cad2ca2afdd4c13577dbd079` |

## What it needs

| Setting | Where | Why |
|---|---|---|
| `modules main subsdk0 sdk` | `game.tsv` | every module `main` imports from |
| `mem_reserve 0xF0000000`, `mem_alias 0xC8000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | `game.tsv` | borrowed: the layout of [DRAGON QUEST III HD-2D Remake](../01003E601E324000/README.md), the same engine release and the same `sdk` and `subsdk0` builds. Held for the Turnip run: alias region mapped 1.50 GB of 3.12, Unreal heap up to 1.01 GB; the process peak was not logged |
| `sys_resource 0x6400000` | `game.tsv` | the survey's reading: the NPDM declares 100 MB of system resource |

## Files and shaders

- The content is in IoStore containers (`.utoc` / `.ucas`). The shaders are in `pakchunk0-Switch.pak`: `ShaderArchive-Game_Chunk0` (25,196 shaders), `ShaderArchive-Game_Chunk1` (1,784) and `ShaderArchive-Global` (1,411), all LZ4, so no Oodle decoder is needed.
- 26,811 unique shaders: 5,740 vertex, 19,706 pixel, 1,362 compute, 3 geometry.
- Full split with `DM_SPLIT_FILES` 51.0 s, targeted split (`DM_SPLIT_TARGETED=1`) 5.0 s, the four tables the same byte for byte (Linux PC). `shader_files.tsv` is empty: every game shader comes from the decoded archives.

## Frame rate

Its Switch device profile sets `rhi.syncinterval=2` (30 fps) with `r.VSync=1`. The profile has no frame-rate key; the app's default cap of 60 applied (`DM_FPS_TARGET=60`) and the host wrote `rhi.SyncInterval` 1, so both runs were at 60.

## Open

- **Qualcomm's driver (build 69e13475cb): textures flicker in the menu and the world.** Turnip draws both cleanly. Cause not found.
- **Qualcomm's driver: SIGSEGV at 131 s**, `vulkan.adreno.so+0x1ed124`, a read at `0xa8`, from `vkCmdPushDescriptorSetKHR` on `vk-enc`: the address of [TRIANGLE STRATEGY](../0100CC80140F8000/README.md)'s crash. `push_desc_qcom_old off` was not tried here.
- The system run followed the Turnip run: it read that run's list of 541 pipeline keys but did not prewarm from it, and its own pipeline cache started empty (0 bytes read).
- `depth_mode`: the game sets near = 0 in both logs (`[nvn] depth mode near=0`); `depth_mode zero` is not in the profile because it was not tested.
- Game speed and frame-rate caps not measured; the cause of the hitches not looked at.
- Process memory peak not measured.
- Movies (47 `.bk2` files) not checked as such. Later play, Home and back not checked.
- No dual-screen companion.
