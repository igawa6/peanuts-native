# LOLLIPOP CHAINSAW RePOP (`0100DD301A686000`)
<!-- games table row: sdk=20.5.17 | engine=Unreal Engine 5.6.0 (IoStore), Bink 2 | comment=PEANUTS: Peanuts-only profile, provisional -->

Update 1.21.1 (v1245184) over the base game, SDK 20.5.17. Dragami Games, Unreal Engine 5.6.0 (`SDK MW+EpicGames+UnrealEngine-5_6_0` in `main`; project `lollipop`, the mobile renderer, `SF_GLSL_SWITCH_MOBILE` shaders), NVN, Bink 2 movies. Modules `main`, `subsdk0` (NintendoSDK_movie, which `main` imports from) and `sdk`. The NPDM declares a 39-bit address space and 80 MB of system resource.

## Status

Provisional: the whole Android pack (rewrite, shader split, Vulkan library) builds on a PC without a red line.

## Tested on

- nxnative, whose profile this one is ported from ([seedds/nxnative#3075](https://github.com/seedds/nxnative/pull/3075)): heavily tested by hand by its author, who played the game to the end with no issues. An automated run of the same 1.21.1 build on a Mac (Apple M2 Max) went from a new save to the school gate with the world, characters and HUD drawn and no `[RED]` line.
- PC (arm64 macOS), shader split: the full split took 6.2 s and the targeted one 3.8 s (`DM_SPLIT_TARGETED=1`, the `unoodle` worker, each with its own empty decode folder); both give the profile's four tables byte for byte. The two archives decoded by `unoodle` are the same bytes as the ones the game's own Oodle decoder gave.
- PC, the pack (`pack_android.py`): 217.9 MiB in 2 min 37 s from nothing. All 9,828 shaders translate, and the library's 12,944 Vulkan modules (83.4 MB) are valid for `spirv-val --target-env vulkan1.3`.

## Builds

| Version | `main` | `subsdk0` | `sdk` |
|---|---|---|---|
| 1.21.1 (v1245184) | `89f76888939adcdf69f8b0e647d84cad` | `ab62fe8edd07a6a293f885d54359e559` | `0023a1b06130cd795f7bc4613772af0a` |

Other versions are not listed.

## Files and shaders

- 111 RomFS files, 6.5 GB: `lollipop/Content/Paks/pakchunk0-Switch.utoc` / `.ucas` (6.0 GB) and `global.utoc` / `.ucas`, the IoStore containers, `pakchunk0-Switch.pak` (51 MB) and 99 Bink 2 movies.
- 9,828 shaders (908 vertex, 7,712 pixel, 1,208 compute) from the container's two shader libraries (1,916 global and 8,166 game entries, Oodle); 1,816 vertex / pixel pairs. `shader_files.tsv` names no RomFS file: the shaders come from the decoded libraries, so a targeted split reads no file but the container.
- 12 vertex shaders pick a texture slot at run time. The host loads such a shader only when it proves where its handles come from; its proof (`vkds_prove`, run on a PC on the library's modules) passes for all 12 (178 array reads, c2 texture words `0x168`, `0x180`, `0x188` and `0x190`, sampler words `0x568` and `0x578`), so the profile needs no key ([Texture slots picked at run time](../../peanuts-docs/reference/shaders.md#texture-slots-picked-at-run-time)).

## Rewriter

The engine-wide and SDK-wide rules find their places in this build, and the profile needs no cut of its own:

- FMallocBinned3 (the Unreal Engine 5.6 layout): the constructor call at `main+0x137f0` is cut and the host's allocator takes its place ([Unreal's FMallocBinned3 replaced by the host allocator](../../peanuts-docs/reference/memory.md#unreals-fmallocbinned3-replaced-by-the-host-allocator)).
- The engine's address region: reserved at `main+0x137d0`, its size stored at `main+0x137cc`, so the host sizes it ([Unreal's engine address region and its options](../../peanuts-docs/reference/memory.md#unreals-engine-address-region-and-its-options)).
- The SDK's node area: `sdk+0x145cbc` and `sdk+0x145d28` ([The SDK's address-region node area](../../peanuts-docs/reference/memory.md#the-sdks-address-region-node-area)).

## Open

- **Android testing wanted:** runs on phones are needed, on Turnip and on Qualcomm's driver, with the log and how far the game got. The smoke route comes from the first one.
- **Memory:** `mem_reserve` and `mem_alias` are the survey's guess for an Unreal game with a 39-bit address space, not measured.
- **Frame rate:** Game owned. The profile offers no cap, because none was measured.
- **Default gates:** no `baseline` row, so the game keeps the old default of every gate until the new ones are checked.
