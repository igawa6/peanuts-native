# Cave Story+ (`0100B7D0022EE000`)

## Status

Experimental. On 2026-12-31, Cave Story+ reached the title, menus, and save-slot screen on an AYN Thor (Adreno 740, Android 13, Qualcomm system Vulkan driver 512.676.53). The captured Vulkan shader library loaded; the game ran at roughly 60 fps at the default cap. Gameplay, save persistence, and Turnip were not tested.

## Build

| Package version | Main build ID | Notes |
|---|---|---|
| `v196608` | `c4eb57a6f816cfdd3faf272a354c8b95` | Update package version; the marketed version was not identified. |

## Shaders

Seven runtime GLSLC outputs were captured during the boot and menu flow: four pixel and three vertex shaders, producing eight SPIR-V modules. All modules passed `spirv-val`. Additional gameplay may compile shaders not present in this capture.

## Memory

The game booted with the profile's `mem_reserve`, `mem_alias`, and 39-bit address-space settings. These are survey values; `mem_used` is not set in `game.tsv` and converts to the 64 MiB runtime default.
