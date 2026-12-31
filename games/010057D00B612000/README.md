# Into the Breach
<!-- games table row: sdk=13.3.5 | engine=Custom (Lua/FMOD) -->

## Status

The v589824 profile and shader tables are created. The user reports a successful run at 60 FPS; the recorded input route has not yet been replayed by the smoke harness.

## Tested on

- User-reported 60 FPS run. Device, GPU driver, and frame-timing log were not supplied.

## Builds

- v589824 (1.2.88): `main` build `ffd0078f805bf3dc13c281319095f8e7`, `sdk` build `3644a6760469451cabc99f00c540acc2`. Surveyed as SDK 13.3.5 with NVN and FMOD markers.

## Open

- Replay the recorded route with the same starting save; the recording does not include a save snapshot, so `smoke.tsv` assumes a fresh save.
- Device-specific frame pacing and the runtime heap request have not been independently measured.

## Memory

- The rewritten update images are 16,585,324 bytes for `main` and 14,947,652 bytes for `sdk`; each rounds to 16 KiB as `0xFD4000` and `0xE44000`. Their aligned total is `0x1E18000`, rounded to `0x2000000` at the 2 MiB pool granularity. The profile reports `mem_used 0x4000000` (64 MiB), which covers the module images without relying on a larger guessed value.
- This is an NSO-size preflight, not a device measurement of the game's heap request.

## Shaders

- The update split found five NVN shaders in `shaders/`: three pixel shaders and two vertex shaders, with two vertex/pixel pairs. `shader_files.tsv` lists all five shader source files for targeted preparation.
