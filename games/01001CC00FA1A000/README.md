# Hatsune Miku: Project DIVA Mega Mix (`01001CC00FA1A000`)

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Update 1.0.6 (v393216). SDK 8.3.2, Sega's own engine with NVN graphics, 64-bit. Modules `main`, `subsdk0` (GLSLC), `subsdk1` (movie), `subsdk2` (NVN) and `sdk`.

## Status

Plays songs: logo, opening movie, menus, ACUTE to its results, then five different songs in one run of 1,386 s with no crash and no low-memory kill (2026-12-13). Every song was run hands-free in No Fail Mode with nearly all notes missed, so hit effects, combos and what a cleared song shows were not drawn.

## Tested on

Samsung Galaxy S20 FE (SM-G780G: Adreno 650, 6 GB, Android 13), Turnip 26.3.0-devel (T30), 60 Hz, update 1.0.6, `main` `179265bd`, the pack built on a PC, played from the `.nsp` files in the game folder. The picture of these songs was looked at on screenshots: ACUTE, Ageage Again, Aikotoba, Akatsuki Arrival, Alien Alien, Amatsu Kitsune, Arifureta Sekai Seifuku, Black Gold, Black★Rock Shooter, Blackjack. Not tried: Qualcomm's driver, the fix below on another Turnip, any other phone.

## Builds

| Module | Build ID |
|---|---|
| `main` | `179265bd41f7781dac979e7770201124` |
| `subsdk0` | `26da039bf496ec900d20b7a05f0ee7f9` |
| `subsdk1` | `721b196b95fde7248f270bdbcad7ac53` |
| `subsdk2`, `sdk` | `0444aea83c4abc8f12a7ac7ba5c0dd3a` |

The base game's `main` (`8cf5d24227c5dd98f144d49a89664241`) is not listed: it was not split or packed.

## Shaders

- 404 `.bnsh` files under `/shader/`; `shader_split.py` reads all of them: 808 shaders (404 vertex, 404 pixel), 404 variation pairs. The pack translates all 808, and its 1,178 modules pass `spirv-val`.
- The 5,636 `.farc` archives are not opened by the split. In the 777 with a readable header, none of the 97,998 name strings looks like a shader file; the other 4,859 have encrypted headers and were not looked into. A run's missing-shader count settles it.
- `main` imports the run-time compiler (`glslcCompile`, `glslcCompileSpecialized` and others, from `subsdk0`) but holds no `#version` GLSL source. Whether it compiles anything while running is not known; the first boot shows it.
- `shader_files.tsv` names the 404 files: the targeted split reads only these (1 s on a PC against 35 s for all 9,837 files) and finds the same tables and shaders, byte for byte.

## Memory

`main` has 3,037 MB of static memory (bss) and never sets a heap. `mem_reserve`, `mem_alias` and `address_space` in [`game.tsv`](game.tsv) are the survey's values; the game runs with them, no other values were tried. In the 1,386 s run the footprint was at most 1,119 MiB and the phone had at least 882 MiB available.

## Movies

Two faults of the host, each fixed by a profile key; before them the Sega logo stayed black and the opening movie froze half a second in.

- The player copies pictures out only with 7 or fewer outputs in its list (`main+0x6fb564`) and the host offers 16: `movie_video_outputs 4`.
- The player sorts its outputs by time, and the one that ends the stream has time 0 and goes ahead of the last pictures: `movie_eos_time last`.

With both, the logo plays 136 pictures and stops, and the opening movie plays.

## Ageage Again

On this phone with Turnip the song's 3D scene loses small square blocks after each camera cut until it is black, at 60 fps and with no `[RED]` line. Seen on T30 and T31v2. The option **Missing blocks fix** (`DM_VK_TU_NO_LRZ_FC`, Turnip's LRZ fast clear off) is recommended on an Adreno 650 with Turnip; with it the song draws right on T30. It is a workaround: the cause is not found ([what was ruled out](../../../peanuts-docs/reference/rendering.md#blocks-of-the-scene-missing-with-turnips-lrz-fast-clear-android)). On ACUTE, which draws right either way, it costs nothing that can be told from the difference between two runs (GPU 11.0 and 12.4 ms a frame with it, 12.4 and 11.0 ms without).

## Frame rate

60 fps in songs. In the 1,386 s run 99.92 % of frames were on screen for one refresh. Heat lowers it: in an earlier run of 1,204 s the phone capped its fast CPU cores at 1,516 MHz for about 80 s, and Akatsuki Arrival fell to 52-58 fps there while its other plays held 60.

## Open

- Hitches: long frames when a song loads and some in songs; not yet sorted by cause.
- Sound and picture in time with each other, and the feel of the timing: not judged.
- Songs: every one not named above (the list has 102).
- A song played by hand, with its notes hit.
- DLC.
- Smoke route.
