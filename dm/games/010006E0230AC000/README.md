# Tales of Eternia Remastered (`010006E0230AC000`)

Update v131072 over the base game, SDK 21.4.4. Unity 6000.0.66f2 IL2CPP with CRIWARE (ADX sound banks, Sofdec VP9 movies) on NVN. Modules `main`, `subsdk0` (the SDK's movie library) and `sdk`, plus the game's own plugin `Plugins/GameNative.nro`, which `main` loads with `nn::ro`.

## Status

Bring-up on Android. See [Tested on](#tested-on).

## Tested on

Not yet run on a device.

## Builds

- Update v131072: `main=b52625611ef77737706f69c3187a5df3`, `subsdk0=fc537f0b21c880e89d6f247d22a150ca`, `sdk=148394139d9d26ca8afd5c9ba5d30601`. The update's RomFS is the whole patched tree (33,666 files, 5.25 GB).
- The NPDM declares 256 MB of system resource (virtual address memory) and `main` never sets a heap, so the profile takes the 5 GB block of the other Unity 6 games ([Hollow Knight](../0100633007D48000/README.md#memory)).

## Files and shaders

- 33,552 UnityFS bundles (Addressables, `Data/StreamingAssets/aa/Switch`), 68 CRI UTF files (`.acb` / `.acf`), 4 `.awb` banks, 18 CRI USM movies (`Data/StreamingAssets/Movie/vp9switch/*.pmf.dat`, 1.06 GB) and one 0.9 GB `Data/StreamingAssets/Archive/DATA.zarc`.
- 15,983 shaders (7,955 vertex, 7,959 pixel, 68 compute, 1 geometry): 15,972 from `Data/` and the player's 11 GLSLC outputs in `main`. They are in 6 of the 33,666 RomFS files (`shader_files.tsv`).
- Full split on a PC: 2 min 2 s. Targeted split (`DM_SPLIT_TARGETED=1`): 9.4 s, its tables byte for byte the full split's.

## Open

- Everything on a device.
