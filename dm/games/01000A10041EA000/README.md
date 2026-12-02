# The Elder Scrolls V: Skyrim (`01000A10041EA000`)

Update v393216 over the base game (base v0, SDK 3.4.0; the update replaces the whole RomFS, 195 files, 12.4 GB, and the code). SDK 14.3.0; its `sdk` module is the same build as Batman: Arkham Knight's (`2aef2cff…`). Bethesda's Creation Engine on NVN, Havok, Bink movies (`Data/Video`), Scaleform menus (`Data/Interface`). Modules `main sdk`.

## Status

Bring-up on Android. See Tested on.

## Tested on

Nothing yet.

## Builds

| Version | main | sdk |
|---|---|---|
| v393216 | `0c0cac3fcf0f0beb9dcf79cb68e30739` | `2aef2cffb104ee7c9e212fd2f4c731e9` |

## Files and shaders

- RomFS: 195 files, 12.37 GB, nearly all in 89 Bethesda archives (`Data/*.bsa`, version 105, the Special Edition layout) beside the plugins (`.esm`, `.esl`).
- 23,130 shaders (3,462 vertex, 19,649 pixel, 19 compute). 23,080 come from one effect file, `shadersfx/shaders011.fxp` in `Data/Skyrim - Shaders.bsa`, stored uncompressed. It holds 23,082 records (two repeat a key) in groups `{u32 vertex count, u32 pixel count}` or `{u32 compute count}`. Each record is `{0x11223344, blob length, the stage's parameter block, {0x10, control length, code offset, code length, control section, code area}}`: `shader_split.py` `bsa_files` / `fxp_shaders`. 50 more pixel shaders are control sections in main (`raw_shaders`). One control section in main, `main+0x2132120`, has no code area the code points at and is left out.
- The technique tables that combine vertex and pixel shaders are not read. The shaders are single-stage programs (`#FXP@` in `SINGLE_STAGE`): every vertex shader is paired with a cover of one pixel shader.

## Memory

The NPDM declares 8 MB of system resource and main never sets a heap. That gives the provisional 5 GB block with a 4.375 GB alias region (`profile_guess.py`).

## Open

- The display version of v393216 is not in the profile yet (`?`).
