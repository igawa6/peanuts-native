# Hellblade: Senua's Sacrifice (`010044500CF8E000`)

Update 1.1.0 over base 1.0.0 (title version taken as 65536 until a dump folder confirms it), SDK 7.3.0. Ninja Theory, Unreal Engine 4.15.1 on NVN, with PhysX 3.4 and Bink 2 through the movie module. Modules `main`, `subsdk0` (NintendoSDK_movie) and `sdk`.

Status: plays on Android (2026-12-02, Xiaomi POCO F7 `25053PC47G`, Android 15, Adreno 825): the title menu and the opening area, on the Qualcomm system driver (800.1) at about 51–59 fps and on Turnip Gen8 V39 (Mesa 27.0.0-devel) at about 52 fps in the menu and up to 60 fps in gameplay, with no missing-shader line in either run. Not tested: beyond the opening area, save/load, a full playthrough. The RomFS is one legacy version 3 pak, `HellbladeGame/Content/Paks/HellbladeGame-Switch.pak` (about 12.1 GB), whose shaders are inline in the cooked packages; `uepak.py` reads version 3 paks since this profile. An on-device split of the whole pak (run with no `shader_map.tsv` in the profile) found 19,289 shaders (2,707 vertex, 16,358 pixel, 148 geometry, 76 compute; sources game 17,855, global 859, engine 544, main 31) and its tables are now the profile's.

## What it needs

| Setting | Where | Why |
|---|---|---|
| `mem_reserve 0x140000000`, `mem_alias 0x118000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`, `sys_resource 0x1000000` | [`game.tsv`](game.tsv) | The survey's provisional guess (16 MB system resource in the NPDM), the block DRAGON QUEST XI S uses; the opening runs on it, unmeasured beyond that |
| `pad_layout full` | `game.tsv` | A 3D game: D-pad, right stick (camera) and L3 / R3 on the iPhone's virtual gamepad |

## Files and shaders

- One legacy version 3 pak: `HellbladeGame/Content/Paks/HellbladeGame-Switch.pak`, the profile's `romfs_marker`. The RomFS root also holds `Engine/`, `Manifest_NonUFSFiles_Switch` and `UE4CommandLine`.
- Shaders inline in the cooked packages and `Engine/GlobalShaderCache-GLSL_SWITCH.bin` inside the pak, as in DRAGON QUEST XI S (UE 4.18); the on-device split read the pak whole (168 files), so its blocks are stored or Zlib as expected. All 2,707 vertex shaders pair with the one cover pixel shader `3750a5b691235804` from the global cache.

## Open

- Only the title menu and the opening area are tested (both drivers, above). Beyond the opening, save/load and a full playthrough are untested; memory is unmeasured beyond those runs. SDK 7.3.0's NVN object sizes and service layouts differ from SDK 16's and are unchecked beyond the opening.

## Found on this game

- [The control magic inside a code area](../../../docs/reference/shaders.md#the-control-magic-inside-a-code-area-the-split-packages-records): key `6c9f0eb4cc741366` stopped the first split; the package readers now cut records by their header lengths. The same split's `[RED] main: 3 of its 31 control sections paired with a code area` was the Big Ant blob reader matching by chance in `main`: its 31 loose control sections are the game's offline shaders (3 vertex, 20 pixel, 8 compute), each with its code area right before it, which `raw_shaders` pairs all of; `bigant_shaders` now takes a blob only when its records pair at least half of its control sections.
