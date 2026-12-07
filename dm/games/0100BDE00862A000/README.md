<!-- PEANUTS: a Peanuts Native profile (Banana Native has none for this title) -->
# Mario Tennis Aces (`0100BDE00862A000`)

Update 3.1.0 (`v786432`). SDK 4.5.0 (2018), Camelot's engine on NintendoWare (`Atk` / `G3d` / `Ui2d` / `Vfx` / `Font`) and Pia 5.9.0, on NVN. Modules `main`, `subsdk0` (`NintendoSDK_movie`) and `sdk`.

## Status

Playable: boots to the title screen, plays the opening movie, and runs gameplay (the Mushroom Cup and the first two adventure-mode worlds were played through). 60 fps play holds 16.70 ms p50 / 18.05 ms p95 across 180 of the run's 181 windows (59.9 fps median, game speed 0.992×; worst frame 545.29 ms, in the window ending frame 22,200). One 5 s window (frame 46,500) is 32.98 / 35.18 ms with the GPU at 5.75 / 10.28 ms. Profile and shader split complete.

## Tested on

- Retroid Pocket 6 (QCS8550 / Adreno 740, 12 GB, Android 13).
- Turnip 27.0.0-R2 (Mesa 27.0.0-devel `git-2648b2059f`, driver ID 18), host build `94db67fc`, `PN_BUILD_ID` `32487E7E3D94954E6EB824ABE489B2FC`: the opening movie, the Mushroom Cup and the first two adventure-mode worlds, about 15 minutes.
- Qualcomm system driver: not run.

## Builds

- `v786432` (3.1.0): `main=32487e7e3d94954e6eb824abe489b2fc`, `subsdk0=303578054faefc2198114b62e408c498`, `sdk=e01ad5381c948c4ec3b0bb210b08d5c8`

## Shaders

- `shader_split.py` over update 3.1.0 (`v786432`): 21,703 shaders (compute 30, domain 2, geometry 3, hull 2, pixel 14,935, vertex 6,731); sources model 15,391, effect 3,880, ssgsystem 2,347, main 40, shader 30, layout 9, movie 5, audience 1. BNSH / BFSHA in the RomFS and in `main`. The full split with `DM_SPLIT_FILES` took 15.4 s (3,152 files scanned) and wrote `shader_files.tsv` (818 files); the targeted split (`DM_SPLIT_TARGETED=1`) took 8.5 s (818 files) and reproduced the four tables byte for byte.

## Memory

- Footprint 963 MiB at frame 300, 1,659 MiB peak at frame 51,300, then flat around 1,640 MiB. That is the process footprint, not the guest heap.
- `app_pool 0xCD500000` (3,285 MiB) is the game's own heap request plus 64 MiB: the log reports `heap 3.14 GB (heap region 3.25 GB)`, so the request is 3,221 MiB and the region cap 3,328 MiB. `mem_reserve`, `mem_alias` and `mem_stack` remain survey estimates. The NPDM declares 0 MB of system resource (`sys_resource 0x0`): `IsVirtualAddressMemoryEnabled` is false, as on Horizon.

## Open

- The cause of the one heavy window (frame 46,500) is open. The navigation map's own sustained rate was not measured separately.
- Single-frame spikes up to 545 ms occur through the run; the cause is open.
- The stadium crowd was not observed on this pack. The earlier `SRC1 blend` line is not its cause: fragment `5766e84526f28c6c` (`bb_jugem`, the spectator model) has one colour output, so `dual_want.tsv` cannot supply a second source.
- The fresh pack (`v-67daf7a35f16`) cleared the `[RED]` `NVN format 0x97` line, the 8 `texture ID ... has no view of shape 0x1` (960x540) lines and the 64 `NV-only geometry passthrough` skipped draws. The remaining game-side `[RED]` lines are `SRC1 blend` and `virtual pool` (sparse pools have no GPU side on Android; `vpool_map`); the 13 `mtl_*` lines are the Mac renderer's statistics stubs, as on every Android profile.
- Base game `v0` was not surveyed (the dump is the standalone update). An older update is not in `game.tsv`, so it takes the full shader scan; a player with no update is untested.
- Qualcomm system driver not run; no 30-minute soak; audio was not listened to (the log has 4 underruns in the first 2,000 callbacks, 16 ms zero-padded, and none after).
