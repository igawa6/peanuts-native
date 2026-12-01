<!-- PEANUTS: a Peanuts Native profile (Banana Native has none for this title) -->
# Mario Tennis Aces (`0100BDE00862A000`)

Update 3.1.0 (`v786432`). SDK 4.5.0 (2018), Camelot's engine on NintendoWare (`Atk` / `G3d` / `Ui2d` / `Vfx` / `Font`) and Pia 5.9.0, on NVN. Modules `main`, `subsdk0` (`NintendoSDK_movie`) and `sdk`.

## Status

Playable: boots to the title screen, plays the opening movie, and runs gameplay (the Mushroom Cup and the first two adventure-mode worlds were played through) on a Retroid Pocket 6 (QCS8550 / Adreno 740, Turnip 27.0.0-R2). 60 fps play holds a 16.70 ms p50 / 18.04 ms p95 frame time (59.9 fps median, game speed 0.994×); the adventure-mode navigation map is CPU-bound (32.7 ms p50 / 35.4 ms p95, game speed 0.50-0.78×, the GPU 0.7-4 ms). Profile and shader split complete.

## Builds

- `v786432` (3.1.0): `main=32487e7e3d94954e6eb824abe489b2fc`, `subsdk0=303578054faefc2198114b62e408c498`, `sdk=e01ad5381c948c4ec3b0bb210b08d5c8`

## Shaders

- `shader_split.py` over update 3.1.0 (`v786432`): 21,703 shaders (compute 30, domain 2, geometry 3, hull 2, pixel 14,935, vertex 6,731); sources model 15,391, effect 3,880, ssgsystem 2,347, main 40, shader 30, layout 9, movie 5, audience 1. BNSH / BFSHA in the RomFS and in `main`. The full split with `DM_SPLIT_FILES` took 15.4 s (3,152 files scanned) and wrote `shader_files.tsv` (818 files); the targeted split (`DM_SPLIT_TARGETED=1`) took 8.5 s (818 files) and reproduced the four tables byte for byte.

## Memory

- The NPDM declares 0 MB of system resource (`sys_resource 0x0`): `IsVirtualAddressMemoryEnabled` is false, as on Horizon.
All memory rows are survey estimates, not measured on a run: `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`.

## Open

- The fresh pack (`v-67daf7a35f16`) cleared the earlier rendering gaps: the `[RED] NVN format 0x97` line, the 8 `texture ID … has no view of shape 0x1` (960x540) lines that came with it, and the 64 `NV-only geometry passthrough` skipped draws are all gone. The only remaining `[RED]` lines are `SRC1 blend` (fragment `5766e84526f28c6c`, the `bb_jugem` spectator model: a single colour output, so `dual_want.tsv` cannot supply a second source — not the crowd's cause) and `virtual pool`.
- The adventure-mode navigation map is CPU-bound: 32.7-33.0 ms p50 / 35.2-35.4 ms p95 frames and game speed 0.49-0.99× while the GPU takes 0.7-4 ms and the main thread is the busiest. Not the game's own pacing; the cause is open.
- Sparse virtual memory pools have no GPU side on Android (`[RED] virtual pool …: aliasing physical pool pages is not yet on Android`; `vpool_map`, `#if !PLAT_APPLE` in `dm/gfx/nvn/hle_nvn.c`): a separate rendering gap, not the earlier crash.
- SDK 4.5.0, not the SDK 16 the host was most recently tuned for: NVN object sizes, API version and service layouts may differ (`docs/reference/nvn-objects.md`); check each on first boot.
- The base game (`v0`) build ID was not surveyed (the dump is the standalone update).
