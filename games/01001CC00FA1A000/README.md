# Hatsune Miku: Project DIVA Mega Mix (`01001CC00FA1A000`)

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Update 1.0.6 (v393216). SDK 8.3.2, Sega's own engine with NVN graphics, 64-bit. Modules `main`, `subsdk0` (GLSLC), `subsdk1` (movie), `subsdk2` (NVN) and `sdk`.

## Status

Plays songs: logo, opening movie, menus, ACUTE to its results, then five different songs in one run of 1,386 s with no crash and no low-memory kill (2026-12-13). Those songs were run hands-free in No Fail Mode with nearly all notes missed. Two-Sided Lovers was played by hand and cleared.

## Tested on

Samsung Galaxy S20 FE (SM-G780G: Adreno 650, 6 GB, Android 13), Turnip 26.3.0-devel (T30), 60 Hz, update 1.0.6, `main` `179265bd`, the pack built on a PC, played from the `.nsp` files in the game folder. The picture of these songs was looked at on screenshots: ACUTE, Ageage Again, Aikotoba, Akatsuki Arrival, Alien Alien, Amatsu Kitsune, Arifureta Sekai Seifuku, Black Gold, Black★Rock Shooter, Blackjack. Not tried: Qualcomm's driver, the fix below on another Turnip.

Motorola Signature (Adreno 829, 12 GB, Android 17), 120 Hz, the same pack, run by the player (2026-12-13; two logs, the app's session reports and screenshots): Catch the Wave and Ageage Again at about 60 fps on Turnip T30, T31 and T31v2. Two things seen there:

- Plain T31 draws a rainbow-coloured glow round small bright spots (Miku's headset), in songs and on the module screen. T31v2 and T30 do not, by the player's eye. T31 and T31v2 report the same driver version and Mesa commit (`git-4679de8e41`), so no profile row can tell them apart: use T31v2 or T30.
- Android sometimes says the game is not responding while it loads; it goes on if one waits. The cause is not known, the log has no error.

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

## GPU hangs

On the S20 FE with Turnip, about one song in 16 stops the game with a GPU hang (the driver reports the device lost): 13 of 210 whole songs, base and DLC, on T31v2 (2026-12-14 and 15), and once on T30 in an earlier run. A hang comes at any point of a song and in any song; no song hung every time (Starlite Lydian hung twice, then played 5 of 5 on T30 and 5 of 5 on T31v2). The option **GPU hang fix** (`DM_VK_TU_FLUSHALL`, `TU_DEBUG=flushall`: Turnip flushes its caches after every draw) is recommended on an Adreno 650 with Turnip; with it 115 of 115 songs played whole, among them every song that had hung, three times each. It is a workaround: the cause is not found. The Khronos validation layer's synchronization checks found no missing wait in four whole songs, and the engine's own wait switch (`DM_VK_BAR_SCOPED=0`) did not change the hangs.

Its cost, Tricolore Airline (the heaviest song), two plays each way, T31v2: the GPU's median frame 13.2 and 13.4 ms without, 14.9 and 14.6 ms with (about 11 % more); the lowest 5-second frame rate 59.3 and 51.0 without, 57.2 and 57.4 with, so no loss the player sees in these plays.

The Motorola Signature (Adreno 829, Turnip T30) played the four base songs that had hung on the S20 FE 30 times without the option and without a hang.

## Frame rate

60 fps in songs, in a window of 1280x720 also in console mode. Measured over 13 whole songs at 60 Hz with no input (2026-12-13, Galaxy S20 FE, Turnip T30); late = a frame on screen for over 25 ms.

| | Console mode (the default) | Handheld (`DM_OPMODE=0`) |
|---|---|---|
| GPU, mean a frame, Ageage Again | 11.9-13.2 ms | 8.5-8.9 ms |
| Late, Ageage Again | 0.37, 1.19, 1.37 % | 0.06, 0.14 % |
| Late, Akatsuki Arrival | 0.08, 0.17, 1.18, 1.88 % | 0.06, 0.87 % |
| Late, ACUTE | 0.76, 1.59 % | not run |
| Battery over one song | 1.4 to 2.4 C warmer | no warmer |

- In handheld the 3D scene looks softer on screenshots; notes and text stay as sharp. The size it is drawn at was not read. The profile keeps console mode.
- In console mode the late frames go with the phone's own clock limits: 0.00-1.04 % of a song's frames at 587 MHz (GPU) / 2841 MHz (fastest core), 0.09-2.13 % at 525 / 2841, 0.47-6.12 % at 441 / 1747. A limit that held for under 100 frames of a song is left out of all three. Song starts are in these numbers, and part of the link may be theirs. The last is not heat alone: the phone also sits there while cool when the load is light, so a song starts in it.
- Heat: in a run of 1,204 s the cores were held at 1,516 MHz for about 80 s at thermal status 4, and Akatsuki Arrival fell to 52-58 fps there.
- A late frame is one refresh late: in the last 200 s of each song (its final 5 s left out) none stayed on screen for over 34 ms.
- No draw was skipped in any of the 13 runs; a pipeline was made in one song (one pipeline).
- At 120 Hz the frames are uneven on this phone: Two-Sided Lovers still runs at 60 fps, but only 52-57 % of its frames stay up for two refreshes, the others for one or three, and the player saw hitches. Android shows some finished frames one refresh late. At 60 Hz nearly all frames stay up for one refresh, so set the phone's motion smoothness to Standard. On the Motorola Signature 99.7 % of 23,678 frames stayed up for two refreshes at 120 Hz (T31), so this is not every phone.
- Sound: 1 to 6 underruns a run, all in the first 2,000 device callbacks (about 4 s after the sound starts, long before a song); none in a song.

## Sound

The song and its notes keep real time whatever the frame rate: Two-Sided Lovers lasts 186.7 to 187.0 s at 50, 57 and 60 fps. The host's audio follower slows the sound by up to 1 % when frames are late, so the music fell behind the notes and a steady tone at the start wavered: `audio_follow off` ([what was measured](../../../peanuts-docs/reference/audio.md#a-rhythm-games-music-falls-behind-its-notes)).

Played by hand on Extreme without following (2026-12-13, Galaxy S20 FE, Turnip T30, phone speaker; one player's ear): no wavering heard, 72 and 74 % at 60 fps, 72 % with deliberate hitches, 73 % at 50 fps, 79 % at 57 fps with the key itself, with no drift felt.

## Open

- Everything in this note is from one player and, but for what "Tested on" says of the Motorola Signature, from one phone and one driver. The profile's keys for sound and movies and the missing blocks fix were made for this game and checked only with it; each one's reference page says how to recheck it and when it can go.
- GPU hangs on the Adreno 650: whether the cause is in Turnip or in the engine is not known; T30 and T31v2 could not be told apart (too rare to compare with a few plays).
- The missing blocks fix is not needed on the Adreno 829: the player saw Ageage Again whole on T30 and T31v2 without it. No log of those runs was kept; the logs of the same session have the option off.
- "Not responding" while loading on the Motorola Signature: needs Android's trace of the stop.
- Late frames: why two runs of one song differ (Akatsuki Arrival, 0.08 to 1.88 %).
- Timing over Bluetooth or a headset: not judged.
- Songs: every one not named above (the list has 102).
- DLC.
- Smoke route.
