# OCTOPATH TRAVELER 0, Asian release (`01001300232F4000`)
<!-- games table row: sdk=19.3.13 | engine=Unreal Engine 5.4.2 | comment=Asian release; same SDK builds as the international profile -->

<!-- a Peanuts Native profile and note (Banana Native has none for this title). -->

Base game 1.0.0 (v0) + update 5.0.0 (v327680, the Asian release's own versioning) + 2 DLC. SDK 19.3.13 — the same `subsdk0` and `sdk` builds as the international [Octopath Traveler 0](../01005270232F2000/README.md), whose note covers the engine (Unreal Engine 5 on NVN, Oodle). Modules `main`, `subsdk0` and `sdk`.

## Status

Plays on Android. Built from the app's kit flow and played on the device: the game boots, the opening movie plays, menus and the start of the game work. On a first run the opening movie shows whole-screen flashes of one colour: the async pipeline placement skips draws until the parts cache has warmed (the first run wrote a 54 MB cache); they get shorter over the next runs and then stop. The profile started as a provisional one.

## Tested on

- AYN Thor (Snapdragon 8 Gen 2, Adreno 740), on a Turnip driver. The full run log and the build log (10,324 shaders translated on the device with no `[RED]` line) are attached to the pull request. The Qualcomm system driver was not run. Not run on the Mac host.

## Builds

| Module | Build ID |
|---|---|
| `main` (update 5.0.0) | `e3e401c28d9fd3b1f9e033bb7bb31d42` |
| `subsdk0` | `ca7f78a09c547c54beac3a33ed6bf36493806a85` |
| `sdk` | `7bba185a35ee9b4d0af66a4df910a8234d1c9cf5` |

## What it needs

The profile was generated from the survey, with the memory layout of the international sibling ([`game.tsv`](game.tsv)):

| Setting | Where | Why |
|---|---|---|
| `mem_reserve 0x1028000000`, `mem_alias 0x1000000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | `game.tsv` | the international profile's values; not measured for this release |
| `sys_resource 0x5000000`, `pad_layout full` | `game.tsv` | from the NPDM |
| `romfs_marker Octopath_Traveler0/Content/Paks/pakchunk0-Switch.pak`, `zip_store .pak` | `game.tsv` | the game's data is one pak |
| `shader_groups ShaderArchive-Global-=global ShaderArchive-=game` | `game.tsv` | the two UE5 shader archives inside the pak |

## Files and shaders

- RomFS: one pak, `pakchunk0-Switch.pak`, its index AES-256 encrypted (the key comes from two 16-byte literals in `main`'s code), every payload Oodle-compressed.
- Inside it, two UE5 shader archives (`ShaderArchive-Octopath_Traveler0_Chunk0-…` 9,117 shaders, `ShaderArchive-Global-…` 1,207), decoded out of the pak before the split reads them.
- `shader_split.py` found **10,324 shaders**, no `[RED]` line: 2,521 compute, 6,346 pixel, 1,457 vertex; 2,914 variation pairs; no supplemental PSO pairs (`pso_pairs.tsv` header only).

## Found on this game

- The Asian release carries text data of its own (the build row's display version 5.0.0 is the Asian numbering; the international release's same update `v327680` displays 1.0.5).
- The pak's AES key extraction and the Oodle decode ran on the phone through the app's kit flow; no PC-side unpacking is needed for a build.

## Open

- The first-run colour flashes above (async pipeline placement; self-healing as the cache grows). Longer sessions, the DLC and the later chapters are untested.
