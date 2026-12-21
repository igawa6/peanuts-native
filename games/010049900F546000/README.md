# Super Mario 3D All-Stars (`010049900F546000`)
<!-- games table row: sdk=10.8.1 | engine=Nintendo EPD (sead / agl, NintendoWare) -->

<!-- PEANUTS: a Peanuts Native profile for the collection launcher. -->

**Status: the launcher runs on update 1.1.4: the title screen, the tile menu with its movies and soundtrack player, and input, at 60 fps on the Thor. Selecting a game calls `oe::ExecuteProgram`, which starts that program in a new process on Android: menu -> Sunshine -> menu works on the Thor with the 16-byte launch parameter, previous program index and no stale save lock. The three games are separate programs (`010049900F546001` to `010049900F546003`); Sunshine (program 2) has a profile and pack in this tree, while programs 1 and 3 need theirs ([`NUP.md`](../../peanuts-docs/development/android/NUP.md#programs)). This profile covers only the launcher.**

- SDK 10.8.1, NVN, Nintendo sead / agl / gsys, NintendoWare G3d / Ui2d / Vfx2 / Atk / Font. Modules `main`, `subsdk0` (NintendoSDK_movie) and `sdk`.
- RomFS: 260 files, 1.15 GB. Shaders: 3,900 (3,067 pixel, 833 vertex; 550 variation pairs), from the `.zs` containers under `Lib/agl`, `Lib/gsys`, `ShaderData`, `Shader` and `Layout`, plus 40 in `main`.
- `main` sets a heap of the pool minus 64 MB. The profile reserves 4 GB: `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`.
- The launcher imports `nn::oe::ExecuteProgram`; selecting a tile hands off to program n of the same application through the Android launcher (`ProgramSwitchActivity`), which starts it in a new `:game` process with `DM_LAUNCH_PARAM` and `DM_PREV_PROGRAM` ([Starting another program of the application](../../peanuts-docs/reference/services.md#starting-another-program-of-the-application)). Each game program needs its own profile and pack; Sunshine's launch parameter is the real 16 bytes from the menu, not the profile's fallback declaration.
- **Resolved: the menu was black while the game rendered at 60 fps.** The menu wraps its clears in NVN conditional rendering, and without `render_cond on` the host runs every clear each frame, wiping what the UI pass drew. The profile key `render_cond	on` fixes it ([Conditional rendering evaluated at replay](../../peanuts-docs/reference/rendering.md#conditional-rendering-evaluated-at-replay)). The same-pass gamma draw over each tile's movie (agl's `021631192bc452b6`) needs no key: the replay ends a pass before a draw that samples its own attachment, and the tiles render.
- **Resolved: the menu crashed at boot without the firmware's fonts.** With only the APK's fallback font (no firmware imported), the first frame read null at `main+0x63780`; after the firmware's shared fonts were imported through Settings › Console › Firmware it reached its frame loop on the Thor (Turnip T31v2, `27.0.0-T31v2-1.4.368`; log `010049900F546000-20261220-203002.log`). The profile's `needs_firmware_fonts 1` makes Play ask for the firmware first. Programs 1 to 3 have not been checked without the firmware and do not take the key yet.


## Status

The launcher (program 0 of the collection) runs on update 1.1.4: the title screen, the tile menu with its movies and soundtrack player, and input, at 60 fps on an AYN Thor. Selecting a game calls `oe::ExecuteProgram`, which starts that program in a new process on Android.

## Tested on

AYN Thor, Turnip. Update 1.1.4 (v393216), build `b21e3733e11d6fcf1a8d57ce51bef4a5`. The route is `smoke.tsv`; the frames and seconds there are unverified on the device.

## Builds

- 1.1.4: `main=7f54bcfb4062dcd911eebc66bd078324`, `subsdk0=5973fce715be3460c79cd0a2d7c80362`, `sdk=a847ad19684f06ea3628f1a0671c07c8`

## Open

A boot run of `smoke.tsv` on the Thor, and the shader files list, still to be confirmed on the phone.

