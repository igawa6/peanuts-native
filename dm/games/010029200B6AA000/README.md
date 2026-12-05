<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->
# The Walking Dead: The Complete First Season (`010029200B6AA000`)

Update `1.0.1` (`v65536`), SDK `4.5.0` (`nnSdk-4_5_0-Release`). Telltale Tool on NVN. Modules `main` (`01fed56891df8d96fc7e3aafcc53324f`) and `sdk` (`d95547528dcd684e2813ec83d338a472`).

## Shaders

70,466 shaders (`69,566` pixel, `876` vertex, `24` compute) extracted from `WDG_nx_Shaders_mem.ttarch2` (`NCTT`/`4ATT` + `ZCTT` chunked Deflate `.t3fxpack`) via `ttarch2_jobs` / `ttarch2_shaders` in `dm/gfx/tools/shader_split.py`, with `24` compute thread-group / shared-memory facts in `shader_facts.tsv` and targeted file list `shader_files.tsv`.

- **Headerless compute shader fallback (`headerless_cs`):** the initial `.ttarch2` scan extracted `70,442` shaders and missed `24` compute shaders lacking a standard `GFX_MAGIC`/`CS_MAGIC` header, causing missing stage-0 shader errors (`ba26ebf08b00790a`, `f07c13fd93249ebb`) and severe white bloom/specular overexposure (glowing hay and blown-out signs). Adding the headerless compute fallback (`len(ctl) >= 0x754`, non-zero thread-group `xyz` at `+0x748`, `ko = c - k - 4`) extracted all `24` remaining compute shaders (`70,466` total).

## Memory

- `mem_reserve 0x100000000` (4 GiB), `mem_alias 0x10000000` (256 MiB), `mem_stack 0x10000000` (256 MiB), `app_pool 0xCD500000` (3,285 MiB), `sys_resource 0x0` (`IsVirtualAddressMemoryEnabled` is false).

## Android

### Status

Playable on both Turnip T30 and Qualcomm stock system drivers across `~1 h 42 min` (`102.5 min`, `364,589` frames across `10` unique runs; `0` crashes, `0` audio underruns, `0` `vkUnmapMemory` leaks). Normal 1× game speed is verified at `30`, `60`, and `120 fps`; `fps_limit_present 1` and `fps_limit_max 120` expose `20 / 30 / 40 / 45 / 60 / 90 / 120` + `Game owned` (default `60 fps`).

### Tested on

- **Devices & testers:**
  - OnePlus Pad 2 (`OPD2403`, Snapdragon 8 Gen 3, Adreno 750, 12 GB RAM, 256 GB storage, Android 16 / SDK 36; `@delusional-png`).
  - AYN Thor (Snapdragon 8 Gen 2, Adreno 740, 8 GB RAM; Nick / `nikketto`).
- **Turnip T30 (`26.3.0-T30-1.4.359`), 60 fps (`44.0 min` combined avg: `59.2 fps` avg / `59.9` median, GPU busy p50 `3.43 ms`):**
  - OnePlus Pad 2 (`33.2 min`, `117,969` frames): `59.2 fps` avg / `60.0` median (`16.7 ms`) / `19.6` min / `60.4` max, p99 frame time `16.67 ms` median (`150.00 ms` worst load spike), GPU busy p50/p90 `3.13 / 6.04 ms`, peak `2,703 MiB` (`2.64 GiB`), `608/117,869` dropped, `9` saves, `0/530,000` audio underruns, clean exit.
  - AYN Thor (`10.8 min`, `38,547` frames, LSFG): `59.2 fps` avg / `59.9` median (`16.7 ms`) / `17.3` min / `60.1` max, p99 frame time `16.71 ms` median (`66.81 ms` worst), GPU busy p50/p90 `4.35 / 5.28 ms`, peak `2,204 MiB` (`2.15 GiB`), `371/37,036` dropped, `0/172,000` audio underruns.
- **Turnip T30 (`26.3.0-T30-1.4.359`), 120 fps (`120 Hz` panel, normal 1× game speed verified):**
  - AYN Thor (`16.5 min`, `116,100` frames): `117.1 fps` avg / `118.6` median (`8.4 ms`) / `71.2` min / `118.9` max, p99 frame time `8.44 ms` median (`75.92 ms` worst), GPU busy p50/p90 `4.37 / 8.57 ms`, peak `2,315 MiB` (`2.26 GiB`), `188/116,072` dropped, `5` saves, `0/262,000` audio underruns.
- **Qualcomm stock system driver (`Vulkan 1.3.128`), 30 fps (`DM_PRESENT_HZ=30`, normal 1× game speed verified):**
  - OnePlus Pad 2 (`32.1 min`, `57,600` frames): `29.8 fps` avg / `30.0` median (`33.3 ms`) / `16.8` min / `30.4` max, p99 frame time `33.33 ms` median (`166.67 ms` worst), GPU busy p50/p90 `5.21 / 5.81 ms`, peak `1,241 MiB` (`1.21 GiB`), `7` saves, `0/514,000` audio underruns, clean exit.

## Builds

- `v65536` (`1.0.1`): `main=01fed56891df8d96fc7e3aafcc53324f`, `sdk=d95547528dcd684e2813ec83d338a472`

## Open

- Base game (`v0`) without update `v65536` (`1.0.1`) is untested.
- Not run on iOS or macOS (no macOS/iOS memory measurements or `pso_manifest.tsv` record yet).
