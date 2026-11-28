<!-- PEANUTS: a Peanuts Native profile (Banana Native has none for this title) -->
# Mario Tennis Aces (`0100BDE00862A000`)

Update 3.1.0 (`v786432`). SDK 4.5.0 (2018), Camelot's engine on NintendoWare (`Atk` / `G3d` / `Ui2d` / `Vfx` / `Font`) and Pia 5.9.0, on NVN. Modules `main`, `subsdk0` (`NintendoSDK_movie`) and `sdk`.

## Status

Boots to the title screen and plays the opening movie on a Retroid Pocket 6 (Snapdragon 8 Gen 2 / Adreno 740, system driver); crashes on the first gameplay frame (see Open). Profile and shader split complete.

## Builds

- `v786432` (3.1.0): `main=32487e7e3d94954e6eb824abe489b2fc`, `subsdk0=303578054faefc2198114b62e408c498`, `sdk=e01ad5381c948c4ec3b0bb210b08d5c8`

## Shaders

- `shader_split.py` over update 3.1.0 (`v786432`): 21,703 shaders (compute 30, domain 2, geometry 3, hull 2, pixel 14,935, vertex 6,731); sources model 15,391, effect 3,880, ssgsystem 2,347, main 40, shader 30, layout 9, movie 5, audience 1. BNSH / BFSHA in the RomFS and in `main`.

## Memory

- The NPDM declares 0 MB of system resource (`sys_resource 0x0`): `IsVirtualAddressMemoryEnabled` is false, as on Horizon.
- Survey keys: `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`.

## Open

- Crashes on the first gameplay frame: the game's frame-loop dispatcher (`main+0x79db10`) does a virtual call through a null function pointer (`[object+0xd0]` / `[object+0xd8]`) in the NVN/render path. Root cause not yet found.
- 64 vertex-shader draws are skipped: `NV-only geometry passthrough / viewport mask` (the shader library was built before the `gs_passthrough` answer).
- SDK 4.5.0, not the SDK 16 the host was most recently tuned for: NVN object sizes, API version and service layouts may differ (`docs/reference/nvn-objects.md`); check each on first boot.
- The base game (`v0`) build ID was not surveyed (the dump is the standalone update).
