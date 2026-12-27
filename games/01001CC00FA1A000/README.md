# Hatsune Miku: Project DIVA Mega Mix (`01001CC00FA1A000`)

<!-- games table row: sdk=8.3.2 | engine=Sega's own -->
<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Update 1.0.6 (v393216). SDK 8.3.2, Sega's own engine with NVN graphics, 64-bit. Modules `main`, `subsdk0` (GLSLC), `subsdk1` (movie), `subsdk2` (NVN) and `sdk`.

## Status

Plays songs: logo, opening movie, menus, ACUTE to its results, then five different songs in one run of 1,386 s with no crash and no low-memory kill (2026-12-13). Those songs were run hands-free in No Fail Mode with nearly all notes missed. Two-Sided Lovers was played by hand and cleared.

## Tested on

Samsung Galaxy S20 FE (SM-G780G: Adreno 650, 6 GB, Android 13), Turnip 26.3.0-devel (T30), 60 Hz, update 1.0.6, `main` `179265bd`, the pack built on a PC, played from the `.nsp` files in the game folder. The picture of these songs was looked at on screenshots: ACUTE, Ageage Again, Aikotoba, Akatsuki Arrival, Alien Alien, Amatsu Kitsune, Arifureta Sekai Seifuku, Black Gold, Black★Rock Shooter, Blackjack. Not tried: Qualcomm's driver, the fix below on another Turnip.

The same phone at 120 Hz (its own setting) with this profile on the host of 2026-12-16 (0.2.2.1), 2026-12-16: Ageage Again, Akatsuki Arrival, Catch the Wave, Decorator and Wintry Winds whole on Turnip T31v2 and on T30, each driver from an empty pipeline cache (about 24 min each), and the same five on T31v2 without the DLC (`DM_AOC_OWNED=0`, the game reports none); median in-song frame rate 56-60 fps but Decorator 44-48 (GPU hangs); memory footprint at most 1,231 MiB; no crash, no hang. The smoke route, from an empty save, reached the tutorial in 4 runs, 1 of them without the DLC.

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

### Song stages that are movies, on the Galaxy S20 FE

About 33 songs play an H.264 movie for the whole song, with the singers drawn over it (from the decoders' lines in 471 plays of 251 songs). On the S20 FE the phone's video decoder (`OMX.qcom.video.decoder.avc`, Android 13) does not always keep up, and the stage then runs behind the singers. The game's own player catches up when the decoder is fast again, by showing the pictures faster.

- Gaikotsu Gakudan to Riria (two 1280x720 movies at once) is the one where it shows. Measured in 9 plays at 60 fps, not recorded, as how late each stage picture was against the movie's first: in 4 the lateness rose by 3 to 8 s in the movie's heavier stretches (about 100-130 s, 160 s and 190 s into it) and fell again as the game caught up; in the other 5 (one of them with a host change that made it worse) the decoder ran at 0.4-0.7 times the movie's speed for long stretches, up to about 107 s behind. Which plays do that was not found. The player saw the same: the stage freezing, then speeding up.
- Decorator (one 1280x720 movie): all its pictures every time, 2-6 ms each on average; the player saw the singers freeze for a moment before some cuts and slide a little on the platform. Not measured.
- Not the cause, measured by that lateness: the GPU hang fix, the resolution. A screen recording of the phone uses the same video hardware and makes it about twice as bad, so a film made on the phone overstates it.
- The Motorola Signature (`c2.qti.avc.decoder`, about 1.5 ms a picture) and the S20 held to 30 fps (6 ms) keep up.

Left as it is. Two ways out, neither taken:

- Frame rate cap 30 (the app's game setting): the stage keeps up on the S20, and the whole game runs at 30 fps. A workaround for a player who prefers the stage in time.
- A software H.264 decoder in the host, on the CPU's big cores instead of the phone's video hardware: two 1280x720 movies at 60 fps should fit there. The host has none today (AV1 and VP8 / VP9 only): a new library and a host change, off by default behind a switch, in a pull request of its own.

To recheck on another phone: play Gaikotsu at 60 fps and watch the stage's cuts against the singers'; the decoders' lines at the song's end (`destroyed: ... average N ms per packet`) with N well under 16.7 ms mean the decoder kept up.

## Ageage Again

On this phone with Turnip the song's 3D scene loses small square blocks after each camera cut until it is black, at 60 fps and with no `[RED]` line. Seen on T30 and T31v2. The option **Missing blocks fix** (`DM_VK_TU_NO_LRZ_FC`, Turnip's LRZ fast clear off) is recommended on an Adreno 650 with Turnip; with it the song draws right on T30. It is a workaround: the cause is not found ([what was ruled out](../../peanuts-docs/reference/rendering.md#blocks-of-the-scene-missing-with-turnips-lrz-fast-clear-android)). On ACUTE, which draws right either way, it costs nothing that can be told from the difference between two runs (GPU 11.0 and 12.4 ms a frame with it, 12.4 and 11.0 ms without).

## GPU hangs

On the S20 FE with Turnip, about one song in 16 stops the game with a GPU hang (the driver reports the device lost): 13 of 210 whole songs, base and DLC, on T31v2 (2026-12-14 and 15), and once on T30 in an earlier run. A hang comes at any point of a song and in any song; no song hung every time (Starlite Lydian hung twice, then played 5 of 5 on T30 and 5 of 5 on T31v2). The option **GPU hang fix** (`DM_VK_TU_FLUSHALL`, `TU_DEBUG=flushall`: Turnip flushes its caches after every draw) is recommended on an Adreno 650 with Turnip; with it 115 of 115 songs played whole, among them every song that had hung, three times each. It is a workaround: the cause is not found. The Khronos validation layer's synchronization checks found no missing wait in four whole songs, and the engine's own wait switch (`DM_VK_BAR_SCOPED=0`) did not change the hangs.

Its cost, Tricolore Airline (the heaviest song), two plays each way, T31v2: the GPU's median frame 13.2 and 13.4 ms without, 14.9 and 14.6 ms with (about 11 % more); the lowest 5-second frame rate 59.3 and 51.0 without, 57.2 and 57.4 with. Decorator (its stage is a movie, under Movies) does lose frames with it: T31v2, median in-song frame rate at 60 Hz 53.0 and 53.4 with (2026-12-16), 59.5 without (one play, 2026-12-14); at 120 Hz 47.9 and 45.4 with, 49.5 without (2026-12-16). The other songs of that session stayed at 56-60 fps with it at 120 Hz (Ageage Again, Akatsuki Arrival, Catch the Wave, Wintry Winds; T30 and T31v2).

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

The panel's 120 Hz mode (the phone's own setting) costs frames in a heavy song: Decorator without the GPU hang fix, T31v2, median 59.5 fps at 60 Hz and 49.5 at 120 Hz (one play each, 2026-12-14 and 16). Not looked into; the host has no setting yet that asks the phone for 60 Hz while a 60 fps game runs.

- In handheld the 3D scene looks softer on screenshots; notes and text stay as sharp. The size it is drawn at was not read. The profile keeps console mode.
- In console mode the late frames go with the phone's own clock limits: 0.00-1.04 % of a song's frames at 587 MHz (GPU) / 2841 MHz (fastest core), 0.09-2.13 % at 525 / 2841, 0.47-6.12 % at 441 / 1747. A limit that held for under 100 frames of a song is left out of all three. Song starts are in these numbers, and part of the link may be theirs. The last is not heat alone: the phone also sits there while cool when the load is light, so a song starts in it.
- Heat: in a run of 1,204 s the cores were held at 1,516 MHz for about 80 s at thermal status 4, and Akatsuki Arrival fell to 52-58 fps there.
- A late frame is one refresh late: in the last 200 s of each song (its final 5 s left out) none stayed on screen for over 34 ms.
- No draw was skipped in any of the 13 runs; a pipeline was made in one song (one pipeline).
- At 120 Hz the frames are uneven on this phone: Two-Sided Lovers still runs at 60 fps, but only 52-57 % of its frames stay up for two refreshes, the others for one or three, and the player saw hitches. Android shows some finished frames one refresh late. At 60 Hz nearly all frames stay up for one refresh, so set the phone's motion smoothness to Standard. On the Motorola Signature 99.7 % of 23,678 frames stayed up for two refreshes at 120 Hz (T31), so this is not every phone.
- Sound: 1 to 6 underruns a run, all in the first 2,000 device callbacks (about 4 s after the sound starts, long before a song); none in a song.

### 120 fps

Opt-in: Frame rate cap 120, from the next start (`fps_high_restart`). Songs run up to 120 fps; menus and results stay at 60, where the game counts frames (`step_limit_gate`, a byte of `main` that is 1 during a song).

- **How:** the game corrects its step by its measured frame rate, but never steps by less than a whole 60 fps frame. 15 sites in `main` (`patches.tsv`, this build only) step by the measured time while the limit is above 60. At 60 and below each runs the original instruction.
- **At 60 nothing changes:** the patched code and the original gave the same results in 67,500 emulated cases (limits 0, 30 and 60), and a start at 60 passes the same frame rate settings as this profile without the rows.
- **Why not live:** switching in a song needs the 120 start's settings (display interval, the display's tick, a host limit) at 60 too. One night of runs did not prove those equal to the original.
- **Checked** (2026-12-27, Galaxy S20 FE, Turnip T30, `main` `179265bd`, Two-Sided Lovers whole with no input, one run each): from a 120 start the menus and results hold 60 and the song runs at a median of 80 fps (72 to 104 over 5 s windows; the GPU is the limit); from a 60 start 59.9 fps. A rate picked in the song waits for the next start. No crash or GPU hang. An earlier 120 song from a hot phone (43 C) ran at 62 to 64 fps and was stopped at 45 C.
- **Earlier builds of the same patch:** the Motorola Signature (Turnip T30) ran the songs mostly at 100 to 120 fps. Judging at 120 (S20 FE, T31v2, scripted presses): Two-Sided Lovers the same as at 60 (573 COOL, same score); Unhappy Refrain 814 COOL and 1 MISS, at 60 812 COOL, 2 GOOD and 1 MISS.
- **Not checked:** judging at 120 in other songs or on another phone, the Qualcomm system driver. Hibana's close-up of Miku shows a double picture: the game's own blend of frames, there at 60 too.
## Sound

The song and its notes keep real time whatever the frame rate: Two-Sided Lovers lasts 186.7 to 187.0 s at 50, 57 and 60 fps. The host's audio follower slows the sound by up to 1 % when frames are late, so the music fell behind the notes and a steady tone at the start wavered: `audio_follow off` ([what was measured](../../peanuts-docs/reference/audio.md#a-rhythm-games-music-falls-behind-its-notes)).

Played by hand on Extreme without following (2026-12-13, Galaxy S20 FE, Turnip T30, phone speaker; one player's ear): no wavering heard, 72 and 74 % at 60 fps, 72 % with deliberate hitches, 73 % at 50 fps, 79 % at 57 fps with the key itself, with no drift felt.

## Open

- Everything in this note is from one player and, but for what "Tested on" says of the Motorola Signature, from one phone and one driver. The profile's keys for sound and movies and the missing blocks fix were made for this game and checked only with it; each one's reference page says how to recheck it and when it can go.
- Movie stages on the S20 FE ("Song stages that are movies" under Movies): why some plays fall into the slow decoder state; Decorator's hitches at cuts, not measured.
- Decorator on the S20 FE: the kernel's GPU reset counter (`/sys/class/kgsl/kgsl-3d0/reset_count`) steps by 5 to 7 about 22 s into the song in all 12 logged plays (T30 and T31v2, with and without the GPU hang fix); the game goes on and its log has no error. Not explained.
- 120 Hz against 60 Hz (under Frame rate): one play each way.
- GPU hangs on the Adreno 650: whether the cause is in Turnip or in the engine is not known; T30 and T31v2 could not be told apart (too rare to compare with a few plays).
- The missing blocks fix is not needed on the Adreno 829: the player saw Ageage Again whole on T30 and T31v2 without it. No log of those runs was kept; the logs of the same session have the option off.
- "Not responding" while loading on the Motorola Signature: needs Android's trace of the stop.
- Late frames: why two runs of one song differ (Akatsuki Arrival, 0.08 to 1.88 %).
- Timing over Bluetooth or a headset: not judged.
- Songs: every one not named above (the list has 102).
- DLC.
- Smoke route.
