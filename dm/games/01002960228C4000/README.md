# Sunseed Island (`01002960228C4000`)

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

The base game, SDK 18.3.5. Unity 2022.3.35f1 IL2CPP on NVN. The display version is not known (a dump has no control data; `?` in the `build` row).

## Status

- **Current:** plays on an Odin 2 Portal (Snapdragon 8 Gen 2, Android 13) on the Mesa Turnip driver (T30), with the movie stopgap below. I test it: it runs at 60 fps.
- **Not tested:** the system GPU driver; a long session; a Mac or iOS run.

## Builds

| Module | Build ID |
|---|---|
| `main` | `77a479053932345d0316d09d8972b0cf` |
| `subsdk0` | `8a72a4dcbfd375d2952288284259da94` |
| `sdk` | `6075151627016eef437c1312f2e3ed56` |

## Shaders

- **Current:** `shader_split.py` finds 634 shaders in the game's files with no new reader and no `[RED]` line.

## Memory

`mem_alias 0x400000000` and `mem_reserve 0x428000000` (16 GB of alias space). With the survey's default (4.375 GB) a Unity IL2CPP game of this kind runs out of alias space early: its allocator takes about 3.1 GB, later blocks come back null and the game writes at address 0.

## Opening movie (stopgap, cause open)

Without the stopgap the game stays on a blurred still picture with a "LET THE FUN BEGIN" tab: the last frame of the opening credits clip (the developer logo).

`NnCodecInputReceiver::ReadInputDataAndSendToCodec` (`subsdk0+0x1207d4`) sends the end-of-stream packet only when the extractor's read returns 0x1000 or 0x2000. At the end of this game's clips no such packet is sent: every packet of the clip reaches the decoders, then the player holds all four input buffers and sends nothing more. **Open:** why. I have not traced whether the read returns another code, never completes, or the function is not called again.

The host sends that packet itself when no input has arrived for 1.5 s and nothing is queued (`md_idle_eos` in `hle_movie.c`), only for this `main` build (`DM_MOVIE_IDLE_EOS=1` / `0` forces it on or off). A clip that stalls for 1.5 s for another reason would be cut short.

## Open

- **Open:** the cause above.
- **Open:** the game holds 11 MP4 clips; I have checked the opening one.
