<!-- PEANUTS: new profile (not in Banana Native), added 2026-12-16 -->
# Assassin's Creed: The Rebel Collection - Assassin's Creed Rogue (`010044700DEB0001`)
<!-- games table row: sdk=8.2.0 | engine=Scimitar engine (NVN) -->

PEANUTS: program 1 of the multi-program package *Assassin's Creed: The Rebel Collection*. It is submitted together with **Assassin's Creed IV: Black Flag** (`010044700DEB0000`, program 0) in PR #3311: the two games are one *Assassin's Creed: The Rebel Collection* collection, are two programs under the same collection launcher/application package, and share the same add-on layout (add-ons 1 and 9).  Display version 1.0.0, SDK 8.2.0, **Scimitar engine**, rendering with **NVN**. Modules `main` and `sdk`; `main` build `3def0e36aa8c659218c86f040cba74e0`, `sdk` build `3ae34e689d7a35f13cbf42bfd672af8b`. Its base RomFS holds mostly videos (`videos/secretfiles/Cross.bik` is the marker); the game's shader archives are in add-on `010044700DEB1001` (about 7.15 GB, tagged `aoc/1`), with video add-on `010044700DEB1009` (`aoc/9`).

## Status

Played on a phone: OPPO OPD2409 (Snapdragon 8 Elite, SM8750P, Adreno 830v1, 15.1 GiB, Android 17, SDK 37), Turnip_Gen8_V39-patched (Mesa 27.0.0-devel `git-2648b2059f`), Peanuts Native 1.3.28 local build. Run: 1044 s, clean exit status 0, no `[RED]` or crash; 60.0 fps steady at the 60 cap, caps 45/40/30 each held their chosen rate, GPU about 7-9 ms in the 60 scene; DLC add-ons 1 and 9 passed to the game. The profile needs the same engine/tree changes as Black Flag, all present in this tree: the Scimitar `.forge` reader (upstream PR #2036, locally extended to v27 + LZO1X/block version 2), texel buffer alignment (PR #2062), storage texel buffer shadow (PR #2035), and the cube-compatible texture-sharing hunk of PR #2266 (different-shaped texture sharing in `vka_tex.c`). The memory rows remain survey values; the run peaked at footprint 1802 MiB.


Frame-time windows on that run (300-frame `[nvn] timing up to frame` lines): 60 cap p50 16.67 ms, p95 16.72 ms median, worst 137.54 ms; 45 cap p50 22.22 ms, p95 22.31 ms median, worst 29.85 ms; 40 cap p50 25.00 ms, p95 25.10 ms median, worst 68.99 ms; 30 cap p50 33.33 ms, p95 33.44 ms median, worst 247.07 ms (worst includes load/transition frames). Game speed was normal at every tested cap (no slowdown or speed-up).

## Tested on

OPPO OPD2409 (Snapdragon 8 Elite, SM8750P, Adreno 830v1, 15.1 GiB RAM, Android 17 / SDK 37), Turnip_Gen8_V39-patched (Mesa 27.0.0-devel `git-2648b2059f`, Vulkan 1.4.367, driver ID 18); Qualcomm's driver not run. App 1.3.28 local build (display version 1.3.28, version code 1000041, commit `64d54873d436`).
## Builds

| Build | Display version | `main` | `sdk` |
|---|---|---|---|
| v0 (base, program 1) | 1.0.0 | `3def0e36aa8c659218c86f040cba74e0` | `3ae34e689d7a35f13cbf42bfd672af8b` |

## Files and shaders

- Program 1 base RomFS is about 0.80 GB, mostly videos; the roughly 7.15 GB data set is in add-on `010044700DEB1001` (`aoc/1`), and videos are in add-on `010044700DEB1009` (`aoc/9`). `zip_store` keeps `.bik` files stored. The full split was run with both add-on roots.
- **114,881 shaders** were split: 71,153 vertex and 43,728 pixel, no compute. Sources: `game` 106,032, `ulc` 8,422, `main` 427. `shader_pairs.tsv` and `pso_pairs.tsv` have no variation pairs; `shader_facts.tsv` has no compute rows. `shader_files.tsv` lists the 14 add-on `.forge` files that hold shaders (all under `aoc/1`). `shader_map.tsv` (114,881 rows, 13.4 MB) is omitted from this PR under the 10 MB/200,000-row limit; the full split produces it.
- Rogue's `DataNX.forge` uses Scimitar forge v27 compression-block version 2 (32-bit chunk sizes); the reader and split handle both version 1 and version 2 LZO1X blocks, and `ssr_forge.py` scans the decompressed v27 containers for BNSH shader data.

## Frame rate and memory

- Display pacing with the host limiter: `present_interval display`, `fps_limit 60`, `fps_limit_max 60`, `fps_limit_min 20`, `fps_modes 20,30,40,45,60`, `fps_limit_present 1`. On the OPPO run, 60/45/40/30 each held the chosen cap (60.0 fps steady); 20 is not yet tested.
- Memory keys are the survey's guesses: `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `sys_resource 0x0`, `address_space 39`. The heap check has not run; the game booted with these rows.

## Open

- The 20 fps cap and the heap-check measurement have not been recorded yet. The boot-only smoke route is in `smoke.tsv`; the presses into gameplay were not recorded with `DM_KEYS`, so it checks boot and presentation, not the menus. Game speed was normal at every tested cap (30, 40, 45, 60 fps).
- Input on Android has not been fully tested.
