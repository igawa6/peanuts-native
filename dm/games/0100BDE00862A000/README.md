<!-- PEANUTS: a Peanuts Native profile (Banana Native has none for this title) -->
# Mario Tennis Aces (`0100BDE00862A000`)

Update 3.1.0 (`v786432`). SDK 4.5.0 (2018), Camelot's engine on NintendoWare (`Atk` / `G3d` / `Ui2d` / `Vfx` / `Font`) and Pia 5.9.0, on NVN. Modules `main`, `subsdk0` (`NintendoSDK_movie`) and `sdk`.

## Status

Playable: boots to the title screen, plays the opening movie, and runs gameplay (the Mushroom Cup and the first two adventure-mode worlds were played through) on a Retroid Pocket 6 (QCS8550 / Adreno 740, Turnip 27.0.0-R2). Profile and shader split complete.

## Builds

- `v786432` (3.1.0): `main=32487e7e3d94954e6eb824abe489b2fc`, `subsdk0=303578054faefc2198114b62e408c498`, `sdk=e01ad5381c948c4ec3b0bb210b08d5c8`

## Shaders

- `shader_split.py` over update 3.1.0 (`v786432`): 21,703 shaders (compute 30, domain 2, geometry 3, hull 2, pixel 14,935, vertex 6,731); sources model 15,391, effect 3,880, ssgsystem 2,347, main 40, shader 30, layout 9, movie 5, audience 1. BNSH / BFSHA in the RomFS and in `main`.

## Memory

- The NPDM declares 0 MB of system resource (`sys_resource 0x0`): `IsVirtualAddressMemoryEnabled` is false, as on Horizon.
- Survey keys: `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`.

## Open

- The stadium crowd in the first in-game scene flickers. The run shows `[RED] vk: a SRC1 blend factor with no dual-source module` and `[RED] vk: NVN format 0x97 has no Vulkan format on this device`, the likely causes.
- Adventure-mode navigation drops to the game's native 30 fps (present interval 2) and lower (interval 4) in heavy scenes — the game's own pacing.
- Sparse virtual memory pools have no GPU side on Android (`[RED] virtual pool …: aliasing physical pool pages is not yet on Android`; `vpool_map`, `#if !PLAT_APPLE` in `dm/gfx/nvn/hle_nvn.c`): a separate rendering gap, not the earlier crash.
- 64 vertex-shader draws are skipped: `NV-only geometry passthrough / viewport mask` (the shader library was built before the `gs_passthrough` answer).
- SDK 4.5.0, not the SDK 16 the host was most recently tuned for: NVN object sizes, API version and service layouts may differ (`docs/reference/nvn-objects.md`); check each on first boot.
- The base game (`v0`) build ID was not surveyed (the dump is the standalone update).
