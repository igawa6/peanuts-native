# Sonic Racing CrossWorlds (`01006E001823C000`)

Update 2.00 (`v786432`), SDK 18.3.1. Unreal Engine 4 on NVN, with CRIWARE. Modules `main`, `subsdk0` (NintendoSDK_movie) and `sdk`.

## Status

Boots, builds on the phone and plays races at 60 fps on an AYN Thor with Turnip (30 on the Switch, see [Frame rate](#frame-rate)). The runs below are of an earlier host (0.1.10, `bf0b9770bf53`); the profile has not been run on the current one yet.

- **60 fps cap:** a 20 min 23 s run of races, 72,243 frames: median 59.6 fps, frame time 16.72 ms p50 and 17.59 ms p95 (medians of 241 windows of 300 frames), slowest 2,190 ms (a load at the start), 122 long frames. GPU busy 2.4 ms p50 a frame. No crash seen; the log ends without an exit line.
- **Memory:** footprint 3,710 MiB median, 3,797 MiB at most; GPU memory 1,713 MiB at most.
- **Game speed:** normal by eye; not timed against a clock in the game.
- **Online:** off. The host never loads the game's Epic Online Services module (`nro/EOSSDK-Switch-Shipping.nro`, `refused` in `nro_collect.py`), and the game plays offline without it.

## Tested on

- AYN Thor (Snapdragon 8 Gen 2 / QCS8550, Adreno 740, 14.9 GiB of reported RAM, Android 13), Turnip PurpleVK T30 (26.3.0-devel, `git-62ac221a33`, driver version `0x6802063`): boot, menus and races.

## Builds

| Version | Display | `main` build ID |
|---|---|---|
| `v786432` | 2.00 | `d2b8094093ce27ae8c624765c054360f` |

The display version is the update's own `UNION/Config/Switch/SwitchEngine.ini` (`ApplicationVersion=12`, `ApplicationVersionString=2.00`). The update's RomFS holds the whole game: the `.nup` (12.0 GB) was made from the update and the add-on content (`01006E001823D008`).

## Shaders

52,943 shaders (12,127 vertex, 38,443 pixel, 2,367 compute, 6 geometry), all from the 13 Oodle-compressed shader code archives in the version 11 paks (`/ue_shaders/` sources), split on a Windows PC from the `.nup` with the ooz worker as the decoder.

- No RomFS file holds a shader of its own, so `shader_files.tsv` lists none and the targeted split reads 0 of the 38 RomFS files.
- With the archives already decoded (7 min 7 s), the full split takes 47 s and the targeted split 34 s. Both write the profile's four tables byte for byte.

## Frame rate

- **Switch:** 30 fps, by `bUseFixedFrameRate=True` and `FixedFrameRate=30` in `SwitchEngine.ini` (`DefaultEngine.ini` has 60). Raising `t.MaxFPS` does nothing.
- **The game's own modes:** a table of 32-byte entries at `main+0x5ec3c4c` (`{int fps, int ticks a second, int, int present interval, float frame time, float tick step, float speed, int type}`): 1 = 25 fps at 50 Hz, 2 = 30 fps, 3 = 50 fps, 4 = 60 fps. The start-up code (`main+0x4ebbd5c`, `main+0x4ebeb50`) picks mode 2, writes 30.0 into `GEngine->FixedFrameRate` (`GEngine` at `main+0x98ad1a0`, field `+0xaa8`) and interval 2 into `[main+0x98f2db0]+0x234`. Modes 2 and 4 differ only in `+0x0`, `+0xc`, `+0x10` and `+0x1c`; the tick step is 1/60 in both.
- **Fix:** `fpslocker_plan` gives entry 2 the four words of entry 4, and two `fpslocker` rows keep `FixedFrameRate` at the cap and the present interval at 60 / cap. `fps_modes 60`: the table has no mode above 60, and a 30 cap would pair a 30 fps step with the 60 fps entry. Game owned is the game's 30.

## Open

- A run on the current host, with its log and the pipeline keys of a fresh cache; with it, the current default gates (`baseline`).
- A smoke route (`smoke.tsv`).
- Game speed against a clock in the game, at 60 and at the game's own 30.
- Qualcomm's own driver.
- The memory rows (`mem_reserve`, `mem_alias`, `mem_stack`, `app_pool`) are the survey's guess.
- The base game alone.
