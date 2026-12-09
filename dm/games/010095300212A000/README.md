# Resident Evil Revelations 2 (`010095300212A000`)

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Update 1.0.2 (v131072, January 2022), the last update. SDK 1.6.0. Capcom's MT Framework with NVN graphics. Modules `main`, `subsdk0` to `subsdk4` and `sdk`. The Switch release holds every episode and extra in the base game: there is no add-on content to load.

## Status

**Plays on the test app, with the sound of Raid mode still wrong.** It boots, passes the title, the save confirmation, the language screen and the main menu, plays the campaign and Raid mode. The game keeps its own pacing (present interval 1, 60 fps; no cap of the host's is offered). One session of about 10.6 minutes in Raid mode on PurpleVK T30 (log of 2026-11-27, 36,900 frames): frame time median 16.7 ms, p95 18.4 to 19.3 ms, slowest 480 ms at the first frames and up to 401 ms when new pipelines were made (100 s), memory footprint up to 6.27 GiB, no crash. The game speed was not measured.

## Tested on

| Device | Driver | What ran |
|---|---|---|
| AYN Thor, Snapdragon 8 Gen 2 (Adreno 740), 16 GB, Android 13 | PurpleVK T30 (Turnip, 26.3.0) | title to main menu, campaign, Raid mode stages 1 to 6 of the first part |
| AYN Thor | Turnip Balemuni Apex v2 | title to main menu, campaign |


## Builds

| Module | Build ID |
|---|---|
| `main` | `d69bca484713baa11285cf91df0c0368` |
| `subsdk0` | `51b3e7996b61c8c5b3a253e89c5ba195` |
| `subsdk1` | `17a56a3f438a0053cdb360b37a77c603` |
| `subsdk2` | `d4da6f7b01db9fdb76786e46b24c797d` |
| `subsdk3` | `1686ae4b62a9c6a3b6ee7a9187ee4932` |
| `subsdk4` | `b43e2fdcf4b3fad2eb10e3680981223f` |
| `sdk` | `972cc2555ec0d6a03473f8c0b03e2413` |

## Files and shaders

- The RomFS keeps its data in MT Framework `.arc` archives (version 7 with 0x50-byte entries, not The Great Ace Attorney Chronicles' 0x90) under `nativeNXx64`. Shader packages (`SPK`) are in 95 of them, each control section before its code area (`shader_split.py` `mtarc_members`, `mtspk_shaders`).

## Found on this game

- **The title and the dialogs wait for GUIs that never stop playing.** The title state machine (`main+0x820a78`) waits for the title GUI to stop (`main+0x6d93d0`); its timeline keeps waiting on a variable (`main+0xa4ec90`, type 3) and never ends on the host. The cut waits for the title GUI's own step instead (6 and on: the menu was confirmed). A host fix would cover the other GUIs. Cut in `patches.tsv`.
- **Type-9 dialogs** close when a global counter (`+0x1bb0`, set by `main+0x6c5c60`) reaches their ticket. Nothing calls the setter on the host; the cut closes type-9 dialogs as they show and leaves the others (the Raid mode yes/no) alone. Cut in `patches.tsv`.

- **The IR camera.** SDK 1.6.0 links the IR sensor library into `main`, which connects to the `irs` service itself and crashes without it (`main+0xe3c828`). The cut in `patches.tsv` leaves the camera unset, as on a controller without one.

## Open

- Raid mode's sound: a weapon sometimes plays another weapon's sound, some sounds drop out, and the mission-complete sound does not play. Sound slots stay taken for a long time after their sound ended (the game's voice is not seen as finished): host side, `hle_audren_svc.c`, being looked at.
- After stage 6 of Raid mode's first part a voiced scene with subtitles on a black screen does not end; the game keeps running at 60 fps. Probably waiting on the same unfinished sound.
- No `shader_map.tsv` or `shader_pairs.tsv` here: with 750,531 shaders they are 84 MB and 25 MB, over the 10 MB limit; `shader_split.py` makes them from the game.
- Game speed and frame times per cap not measured; no `shader_files.tsv` (Fast Prepare) yet.
- Skipping a cutscene: the pause menu opens, but its skip entry does nothing.
- A hair or a texture vanishes for a frame the first time a draw with a state the prepared parts lack appears (asynchronous pipelines); learned and prepared at the next start.
- Not checked on the system driver.
