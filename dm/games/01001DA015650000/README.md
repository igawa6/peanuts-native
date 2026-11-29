<!-- PEANUTS: new profile, provisional. The first GL-only title on Android. -->
# Demon Throttle (`01001DA015650000`)

Base title ID `01001DA015650000`, base pack only (its file name says `v0`; [Builds](#builds) has what the card does and does not answer). SDK **13.3.0** (`nnSdk-13_3_0`, `NintendoSDK_NVN-13_3_0`, `NintendoSDK_OpenGL-13_3_0`). A **GameMaker Studio 2** game like [Well Dweller](../0100217023F6C000/README.md): the RomFS holds the runner's data file (`game.win`, `audiogroup1.dat`, `options.ini` with `[LLVM-Switch]`), its pictures and its CSVs. `main` draws through **EGL and OpenGL**; the NVN imports it names belong to the movie path (`subsdk1`), and `subsdk0` (NintendoSDK_OpenGL) is not loaded — the host's GL layer answers the game's GL directly. On the Mac path that class renders through `hle_gl.m`; this is the first title to reach the Android GL layer.

## Status

**Plays on the test app on Android; the profile is still the generated one.** The title starts, its screen fills the window, and the first level plays at correct speed. Its EGL and GL calls run on the host's driver context, its window comes from the Vulkan replay's handover, and its frames are presented by the GL layer's swap path — the whole mechanism is [the GL layer takes the window and presents it](../../../docs/reference/rendering.md#on-android-a-gl-title-draws-into-the-launchers-window-the-gl-layer-presents-it). Its title screen read back complete at the window's full 1920x1080, the lit bounds `0,0..1919,…`: the game sizes its views by `eglQuerySurface`, which answers the real buffer size. The draws are the runner's: `glDrawArrays` of at most 36 vertices with client-memory arrays, thousands of `glClear`s a second, the same shape the Mac path recorded for Well Dweller ([Draws from client memory](../../../docs/reference/rendering.md#draws-from-client-memory)). No shader tables are needed on Android: the game's GLSL goes to the driver's own compiler, which accepts all of it, and the profile's shader tables are headers only.

`game.tsv` is the provisional profile of `scripts/build_ipa_from_nsp.py` with `dm/games/profile_guess.py`, changed by hand in four places: `modules` (leaving `subsdk0` unloaded: `main` takes nothing from Nintendo's GL), the memory keys and `sys_resource` (read from the NPDM and from the heap `main` asks for), `romfs_marker`, and `zip_store` (the game's own extensions; `.metallib` dropped, there is no Metal package on Android). Nothing else was checked by hand.

## Tested on

- **AYN Thor (Android 13, Adreno 740), 2026-11-28**, test app `dev.nxnative.android.peanutstest`, started from the library. The GL path always goes through the system EGL — `OpenGL ES 3.2 V@0676.53`, the Adreno GLES driver — whatever Vulkan driver the launcher picked, since the game's EGL calls are the system's.
- **Turnip run** (Turnip Adreno Driver T30 Mr Purple 666, PurpleVK 26.3.0-devel git-62ac221a33, for the Vulkan side of the host): several minute-long runs and the first level played. The picture renders at the right size and the game runs at its own speed — the player played the first level to check the speed feel and it reads right. The pacer holds ~60 presented frames a second with flat host frame times (`p50 16.6, p95 16.9, p99 16.9 ms`). At that rate the player still judged the picture "not smooth", which is the open item below.
- **System driver run** (Qualcomm Adreno Vulkan Driver, Driver Build 69e13475cb): the title starts, the panel's vsync pacing is taken (interval 1 at the 59.9 Hz mode), the launcher-applet close and the game's surface destroy/re-create pass, and the host pacer takes over when the panel moves to 120 Hz (`[gl]` lines of the run). A short run: no level.
- Beyond the first level was not reached.

## Builds

| Module | Build ID |
|---|---|
| `main` | `acf57a48288c9f5826a7a71618031fb9` |
| `subsdk1` | `7e9f31f59e001cf5d9b546ffb233f480` |
| `sdk` | `2bf3519216f5b9d3e8ce26863c2e98b6` |

One build only, the base game: `nximport_cli probe` on the card answers `kind base version 0`. The card is an NSP wrapped as an XCI and carries no control NCA, so there is no NACP and no display-version string to read anywhere in the user's files (the gamecard header of a real card would name one; this wrapper has none); the build row's display version stays `?`. The `.nup` is the base only, no update.

## Frame rate

The game free-runs at 800-1800 swaps a second at its title screen — the frame path has headroom, and the pacing is all host-side. What the GL layer does with a panel (59.9 Hz mode at start, switched to 120 Hz by the system a second later despite the window's ask of 60 FIXED_SOURCE), which swap intervals this driver takes and which it refuses, and the measured grid mismatch are [the presenter and its pacer](../../../docs/reference/rendering.md#a-gl-title-presents-at-the-panels-rate-and-runs-twice-as-fast-as-it-was-made). Held near 60 frames a second, the launcher's on-pace figure reads **94-97%**: the frames are aimed at the panel's named slots, which are not the grid the panel runs on. The display timestamps answer the real grid (the GL path re-asks each pending frame on later swaps): the shown intervals sit at p50/p95/p99/p99.5 **16.9 ms**, two refreshes of a real 8.44 ms period, ~5% at 8.0 or 25.0 ms from phase slips.

## Open

- Frame pacing: aim at the measured period the way `vka_panel.h` does for the Vulkan path, instead of at the panel's named slots — the 94-97% figure and the "not smooth" feel above are that mismatch ([the presenter and its pacer](../../../docs/reference/rendering.md#a-gl-title-presents-at-the-panels-rate-and-runs-twice-as-fast-as-it-was-made)).
- The display version: not in the user's files ([Builds](#builds)); if a real card or an update turns up, fill the build row and the `package`/`shader_versions` rows.
- The rest of the profile: only the four hand-checked keys in [Status](#status); a bring-up past the first level may need more.

## Found on this game

- [On Android a GL title draws into the launcher's window: the GL layer presents it](../../../docs/reference/rendering.md#on-android-a-gl-title-draws-into-the-launchers-window-the-gl-layer-presents-it) — the first title it was found on.
- [A GL title presents at the panel's rate and runs twice as fast as it was made](../../../docs/reference/rendering.md#a-gl-title-presents-at-the-panels-rate-and-runs-twice-as-fast-as-it-was-made)
