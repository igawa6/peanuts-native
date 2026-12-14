# Ben 10: Power Trip (`01009CD00E3AA000`)

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

The base game, SDK 9.3.1. Unity 2019.2.15f1 IL2CPP on NVN. The display version is not known (a dump has no control data; `?` in the `build` row).

## Status

- **Current:** plays on an AYN Odin 2 Portal (Snapdragon 8 Gen 2, Android 13) on Mr Purple's Turnip builds T30 and T31v1 (my own T31 build for Android 13). I test it: it runs at 60 fps and is good.
- **Current:** handheld draws the game's own 1024x600 and docked 1536x900 (below); the picture fills a 16:9 screen.

## Builds

| Module | Build ID |
|---|---|
| `main` | `4777300ac368db4088a1ffdbd1c874ff` |
| `subsdk0` | `5a7ada8dd7447c10aa244944f64d0aff` |
| `sdk` | `ad3fdfbd62a5f4b082d385ffe420d440` |

## Shaders

- **Current:** `shader_split.py` finds 13,158 shaders with the Unity 2019.2 `Shader` layout in `unityfs.py`: the player has no type trees ([the reference entry](../../../peanuts-docs/reference/shaders.md#unity-shader-layouts-written-out-for-players-without-bundles)).

## Memory

The survey's guess: `mem_reserve 0x140000000`, `mem_alias 0x118000000`.

## Render size

- **Resolved:** the game's script fixes Unity's size at 1024x600 in both of the console's modes: `Screen.SetResolution(1024, 600, FullScreenMode 1, 0)` (il2cpp's wrapper `main+0xb94cc0`) from two methods, at the end of `main+0x1793c0` (through `main+0x1794a8`) and as the whole of `main+0x1794b0`, with `mov w1,#0x258` and `mov w0,#0x400`. The third caller (`main+0x17c9f8`) applies an entry of a resolution list (the PC version's menu). The game starts with a 1280x720 crop (`main+0x1107864`, Unity's start) and then 1024x600 (`main+0x11070dc`, Unity's resize handler). Nothing in the game reads the operation mode for its size, so the console draws 1024x600 in both modes too.
- **Current:** `patches.py` puts observation gate `OBS_OPMODE_SIZE` (40) on the `mov x3,xzr` after each pair of constants (`main+0x1794a0`, `main+0x1794cc`): docked draws 1536x900 (1.5x, as the console's docked 1920x1080 is to its handheld 1280x720), handheld keeps 1024x600. An enhancement of the game's own choice; the size is set at the start, so a change of the mode shows at the next start. Docked at 1536x900 runs at 60 fps, the GPU 7.7 ms a frame on the title screen. When `main+0x1794b0` runs is not known.
- **Resolved:** the 1024x600 crop is shown at 16:9, as the console's display scales it, with no bars.

## Quality settings

`Data/globalgamemanagers` has three quality levels. Settings mods that raise draw distance, shadows, texture sharpness and MSAA in place work; MSAA makes wires look too reflective. The mods and their loader are not part of the repository.

## Open

- **Open:** when `main+0x1794b0` (the second `SetResolution(1024, 600)`) runs; the size follows the mode from the game's start, so a mode change shows only at the next start.
- **Open:** the system GPU driver, a long session and a Mac or iOS run are not tested.

## Found on this game

- [A crop that is not 16:9 fitted at its own shape (Android)](../../../peanuts-docs/reference/rendering.md#a-crop-that-is-not-169-fitted-at-its-own-shape-android)
- [A render size the game fixes for both of the console's modes](../../../peanuts-docs/reference/rendering.md#a-render-size-the-game-fixes-for-both-of-the-consoles-modes)
