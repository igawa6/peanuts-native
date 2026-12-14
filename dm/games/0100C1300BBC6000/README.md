# ABZU (`0100C1300BBC6000`)

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

The base game, SDK 5.3.0. Unreal Engine 4 on NVN. The display version is not known (a dump has no control data; `?` in the `build` row).

## Status

- **Current:** plays on an Odin 2 Portal (Snapdragon 8 Gen 2, Android 13) on the Mesa Turnip driver (T30), but **at 40 fps, not 60**. The 60 fps target is not reached; see below.
- **Not tested:** the system GPU driver; a long session; a Mac or iOS run.

## Builds

| Module | Build ID |
|---|---|
| `main` | `59719cfcd1671b980d01bc84ab47d70b` |
| `subsdk0` | `6dbbe68dde7a6f62d09368152b83586a` |
| `sdk` | `2871b9db62524ed042cb2018f618c715` |

## Shaders

- **Current:** `shader_split.py` finds 13,381 shaders in the pak.

## Memory

`mem_alias 0x1000000000` and `mem_reserve 0x1028000000`.

## Frame rate (open)

The frame time is a steady 25 ms in play, and the audio line reports the game at 0.66 of real time.

- `t.MaxFPS`: the rewriter did not find it in this engine build; `ue_cvar.py` now does. The game leaves it at 0 (no limit), so it is not the cap.
- `rhi.SyncInterval`: written from 2 to 1. Still 40.
- Frame rate smoothing is off in the config section the game uses.
- `DM_PRESENT_INTERVAL=game` and turning the frame hold off: still 40.
- The busiest game thread used about 14 % over a session and the GPU takes 6 to 10 ms a frame.

**Next:** a run at `DM_RES_SCALE=0.75` to see whether the rate follows the GPU's load, then the timed waits on the game's worker threads.

## Open

- **Open:** 60 fps.
- **Open:** whether `present_interval display` is right for this game (it was a template value).
