# Eastward

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Base game (`v0`; the display version is not known: a dump has no control data), SDK 12.3.1. Pixpil's own engine (Lua scripts, FMOD) on **OpenGL over NVN**: `subsdk0` is Nintendo's OpenGL library and `subsdk1` its GLSLC shader compiler, both guest code that load beside `main` and `sdk` (`modules main subsdk0 subsdk1 sdk`), as on the console. The game compiles its shaders while it runs, with its own GLSLC.

## Status

- **Current:** plays on an Odin 2 Portal (Snapdragon 8 Gen 2, Android 13) on the Mesa Turnip driver (T30, `26.3.0-T30-1.4.359`): the opening credits, the menu, creating a save and playing on. The tester reports it very much playable. The final library booted with no `[RED] shader … is not in the shader library` line and no `CRASH`; during play at 60 fps the GPU took about 3 ms a frame.
- **Frame rate:** the game presents every frame at interval 1, so it runs at 60 fps as it is (60.0 to 60.3 fps). `fps_limit 60` lets the launcher offer the frame limits 60 / 45 / 40 / 30; the cap set to 30 gave 30.0 fps and back to 60 gave 60.1 fps.
- **Not tested:** the system GPU driver (left out on purpose); the dual screen companion; the game's speed at 30 fps (a game that counts frames would run slow; not timed); whether the capture below covers every scene and effect of the game; a Mac or iOS run; any update; DLC.

## Shaders

- **Current:** 122 shaders (61 vertex, 61 pixel), all valid for `spirv-val`, from 61 GLSLC outputs the game's own compiler produced while it ran. The files hold none (`shaders: 0` from the split of the RomFS and `main`): the 18 `.g` data files are the engine's own packs and `main` holds 2 GLSL sources.
- **How they were found:** the draft profile was packed with an empty shader library (the profile's `shader_note` said "no NVN shaders" for that run), the game was started with `DM_GLSLC_CAPTURE=<folder>` (`hle_glslc.c`), which saves each successful compile's output, and the split was run again with that folder. Each round of play captured more (21 programs after the first start, 27, 57, 61 at the end): the black areas shrank round by round, the menu first and the scene after creating a save next.
- **Open:** the tables are what was played, not the whole game, and a clean checkout cannot rebuild them: the `source` column of `shader_map.tsv` names `/glslc_capture/…` files that are not in the repository, as for [Fire Emblem: Three Houses](../010055D009F78000/README.md). A scene or effect that was not played may compile a shader that is missing (the host then logs `[RED] vk: shader … is not in the shader library` and skips those draws); capture again to extend them.

## Memory

`mem_used 0x4c00000`: `main` sizes its heap as the pool minus the used memory (64 MB by default) and its four modules are 76 MB (`0x4c00000`), so the first `SetHeapSize` failed (`0xc9400000 + modules 0x4c00000 > app pool 0xcd500000`) and the game aborted at start.

## Found on this game

- A game that compiles its shaders at run time on the phone: packed with an empty library to capture them, and a capture built up over several runs: [Games the PC split cannot read](../../../peanuts-docs/development/NEW-GAME.md#games-the-pc-split-cannot-read).
- The first `SetHeapSize` failure with modules above the default used memory: `mem_used` in [dm/games/README.md](../README.md#keys).
