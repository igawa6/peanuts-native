# Hatsune Miku: Project DIVA Mega Mix (`01001CC00FA1A000`)

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Update 1.0.6 (v393216). SDK 8.3.2, Sega's own engine with NVN graphics, 64-bit. Modules `main`, `subsdk0` (GLSLC), `subsdk1` (movie), `subsdk2` (NVN) and `sdk`.

**Status (current): not booted yet.** The profile is the survey's provisional one, its shader tables are written and a PC pack builds. Nothing has run on a device.

## Builds

| Module | Build ID |
|---|---|
| `main` | `179265bd41f7781dac979e7770201124` |
| `subsdk0` | `26da039bf496ec900d20b7a05f0ee7f9` |
| `subsdk1` | `721b196b95fde7248f270bdbcad7ac53` |
| `subsdk2`, `sdk` | `0444aea83c4abc8f12a7ac7ba5c0dd3a` |

The base game's `main` (`8cf5d24227c5dd98f144d49a89664241`) is not listed: it was not split or packed.

## Shaders

- 404 `.bnsh` files under `/shader/`; `shader_split.py` reads all of them: 808 shaders (404 vertex, 404 pixel), 404 variation pairs. The pack translates all 808, and its 1,178 modules pass `spirv-val`.
- The 5,636 `.farc` archives are not opened by the split. In the 777 with a readable header, none of the 97,998 name strings looks like a shader file; the other 4,859 have encrypted headers and were not looked into. A run's missing-shader count settles it.
- `main` imports the run-time compiler (`glslcCompile`, `glslcCompileSpecialized` and others, from `subsdk0`) but holds no `#version` GLSL source. Whether it compiles anything while running is not known; the first boot shows it.

## Memory

`main` has 3,037 MB of static memory (bss) and never sets a heap. `mem_reserve`, `mem_alias` and `address_space` in [`game.tsv`](game.tsv) are the survey's guess, not tried.

## Open

- Boot, memory use and a low-memory kill check on a 6 GB phone.
- Smoke route.
- DLC.
