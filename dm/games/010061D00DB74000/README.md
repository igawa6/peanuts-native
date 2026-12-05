# Ori and the Blind Forest: Definitive Edition (`010061D00DB74000`)

Moon Studios' *Ori and the Blind Forest: Definitive Edition* (Unity 2018.4.1f1 IL2CPP, FMOD; SDK `8.2.0`, NVN). `subsdk0` is the movie module.

## Status

Provisional (2026-12-03). Packed on the PC from update 1.0.2: all three modules rewritten with no rewriter stop, all 11,053 shaders translated and valid for `spirv-val`. [`patches.py`](patches.py) holds 129 cuts for a lost wake-up in Unity's stream buffer ([What it needs](#what-it-needs)).

Played from a test app built at `663e598b` (the log's `main` build `9c4f2a47916b6a5478548adc62a3a87c`), at the game's own 60 fps:

- **With the cuts**, Turnip about 17.5 minutes (63,000 frames) and Qualcomm's driver about 17.3 minutes (62,400 frames), each after a force-stop and a load of the save: Sunken Glades, the Moon Grotto, the Spirit Wells, saves, the Ability Tree and a story scene. Frame time p50 16.58-16.77 ms (Turnip) and 16.48-17.37 ms (Qualcomm), p99 18-19 ms in play, no crash, no stop, no `[RED]` line besides the 13 "not yet on Android" counters.
- **Before the cuts**, Qualcomm about 13 minutes (the title, a new game, the prologue, Sunken Glades to the first save) and Turnip about 7.5 and 8 minutes: the third run stopped after about 6 minutes of play (picture frozen, sound on), the stop the cuts are for.
- Saves: a save made on one driver loaded on the other after a force-stop, on every run.

## Tested on

- OnePlus CPH2691: Snapdragon 8 Gen 3 (Adreno 750), 12 GB, Android 15.
- Qualcomm's own driver (system): Vulkan 1.3.128, compiler E031.45.02.24, driver build de2cf4e254 of 03/28/25.
- Turnip: PurpleVK 26.3.0-devel (git-62ac221a33, "T30"), driver ID 18, Vulkan 1.4.359.
- The app's default settings: frame rate cap 60.

## What it needs

| Setting | Where | Why |
|---|---|---|
| ThreadedStreamBuffer cuts (129, `ldr` → `ldar`) | [`patches.py`](patches.py) | without them the game stopped once in about 34 minutes of play: [Unity's stream buffer handshake loses a wake-up](../../../docs/reference/threads.md#unitys-stream-buffer-handshake-loses-a-wake-up-on-apple-cores) |
| the profile's other keys | [`game.tsv`](game.tsv) | the provisional profile's guesses, unchanged |

The stop: on Turnip, about 6 minutes into a run, the picture froze with the sound on, no crash and no `[RED]` line. The thread dump (`DM_CTL` `dump`) had the main thread waiting on a condition variable for 148 s after posting to `UnityGfxDeviceWorker` (`main+0x19e01c0`), and the worker asleep in the function at `main+0x1fdd078`, beside the reader's sleep site `main+0x1fdcf74`: the lost wake-up of Pokémon Mystery Dungeon: Rescue Team DX and FINAL FANTASY CRYSTAL CHRONICLES Remastered Edition. The 129 sites (88 writers, 39 readers and the two sleep sites) were found by shape in the decompressed `main`; the same search finds exactly the 131 sites of Pokémon Mystery Dungeon's `patches.py` on its `main`. With the cuts, about 35 minutes on the two drivers ran without a stop; one stop in 34 minutes before them is a small count, so this is the code and the dump, not a proof by numbers.

## Frame rate

The game runs at its own 60 fps (Game owned: the profile has no frame rate rows). A frame limit of 30 (`DM_PRESENT_INTERVAL=display`, `DM_FPS_LIMIT=30`) kept the game on its loading screen at start: after 9,182 frames (5 minutes) it still drew 4-5 draws a frame, where at 60 fps the first scene came at frame 1,400. So no cap below 60 is offered, and the walk test at 30 could not run. The panel ran at 60.01 Hz, so caps above 60 were not tried.

## Builds

| Version | Display | `main` | `subsdk0` | `sdk` |
|---|---|---|---|---|
| `v131072` | `1.0.2` | `9c4f2a47916b6a5478548adc62a3a87c` | `8df876f80ce4ceee62360b31405c452f` | `3ae34e689d7a35f13cbf42bfd672af8b` |

The base game (`v0`) is not listed: the update is the package build. The jump tables of `main` build `228b944fcb08ae56180369be66727558` in [the rewriter reference](../../../docs/reference/rewriter.md#loaded-method-pointer-tail-call-before-an-error-block) are from another build of this game; 1.0.2's `main` rewrote with the same rule and no stop.

## Shaders

11,053 stage shaders: Unity `Shader` and `ComputeShader` objects in `Data/data.unity3d` (one 1.62 GB UnityFS file), read by `unityfs.py`, plus 4 of the player's GLSLC outputs in `main`. By stage: 5,520 vertex, 5,489 pixel, 43 compute (among them the game's `SeinPostProcessingComputeRename` and `SeinWaterUpdateCompute`), 1 geometry. The vertex stages are paired by `unity_pass_pairs` (`pso_pairs.tsv`). The Vulkan library is 38.1 MB (120.4 MB of SPIR-V before compression). The pack's translation took about 5 minutes on the PC. `shader_files.tsv` lists the 2 RomFS files of 181 that hold shaders (`Data/data.unity3d` and `Data/Resources/unity default resources`); on the PC a full split took 57 s and the targeted split 54 s (one 1.62 GB file holds almost every shader, so little is skipped), and the targeted split's four tables matched the full split's byte for byte.

## Rewrite census

From the `v131072` (`1.0.2`) survey:

- `main`: 9,960,512 instructions (288 undecodable), 15,131 `x18` uses.
- `sdk`: 1,376,579 instructions (273 undecodable), 11,228 `x18` uses, 61 `svc`, 56 `mrs tpidrro_el0`, 32 `mrs cntpct_el0`, 3 `msr tpidr_el0`, 2 `mrs tpidr_el0`.
- `subsdk0`: 897,249 instructions (315 undecodable), 10,639 `x18` uses.

## Memory

The survey's guess, as for FINAL FANTASY CRYSTAL CHRONICLES Remastered Edition (Unity 2018.4, SDK 8): the NPDM declares 16 MB of system resource and `main` sets a heap, so the 5 GB block with a large alias region (`mem_reserve 0x140000000`, `mem_alias 0x118000000`). These are the survey's guess: the layout works on the phone (no refused map in any run). The memory footprint peaked at 1,995 MiB (Turnip) and 1,547 MiB (Qualcomm) in the logs' on-screen lines.

## Open

- Frame rates other than 60: a cap of 30 holds the start on the loading screen (why is not known); 90 and 120 not tried.
- The stop's fix by numbers: longer runs with and without the cuts.
- Not tested: movie playback past the opening (`subsdk0`), areas past the Moon Grotto, a session longer than 18 minutes.
- Companion: none.
