# SpongeBob SquarePants: Titans of the Tide

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Base game (`v0`, 1.4.0), SDK 20.5.6. **Unreal Engine 4** with FMOD on **NVN**, and a movie player in `subsdk0` (`NintendoSDK_movie`). Modules `main`, `subsdk0` and `sdk`. `ue_malloc.py` and `ue_region.py` handle Unreal Engine 4's allocator and virtual address region automatically, as for [Stray](../010075101EF84000/README.md); the memory keys in [`game.tsv`](game.tsv) are the survey's.

## Status

- **Current:** plays on an Odin 2 Portal (Snapdragon 8 Gen 2, Android 13) on the Mesa Turnip driver (T30, `26.3.0-T30-1.4.359`, driver ID 18). The tester reports smooth 60 fps with no visible glitches; two runs of about 6,600 and 10,800 frames had no `CRASH`. The firmware's shared fonts loaded (`DM_SHARED_FONT`) and `PN_BUILD_ID` matched `main`'s build ID.
- **Not tested:** the system driver (left out on purpose), the dual screen companion, a Mac or iOS run, and any update beyond `v0`. No DLC is registered.
- **Version:** 1.4.0 is the display version the earlier provisional profile read from the control data; the survey of a dump folder has none.
- **Open:** nine vertex shaders log `[RED] vk: shader <key> (vertex): dynamic texture handles (profile key tex_dyn_slots is off); its draws are skipped` on every run (the pack has about 302 shaders with dynamic texture handles). Nothing missing was seen on screen, so `tex_dyn_slots` stays off; marked open, not examined further. Frame intervals ran over 16.7 ms in about half of the frames of a 300-frame window (p99 19.6 to 25.2 ms) in the logs.

## Survey

- **Code:** `main` (111.5 MB text, 13.5 MB ro, 19.1 MB data) `0c8e5002675f7f2c169452f61972aac6`, `sdk` `5cf080e800530a7f25bd528ec875c27b`, `subsdk0` `3308c1d216f788397d1451c8345a16cd`. `main.npdm` declares 80 MB of system resource.
- **RomFS:** 314 files, 3.42 GB: `Ghost/Content` (305 files, 3.38 GB, 285 FMOD `.bank`), one Unreal pak with `Ghost-Switch.ucas` / `.utoc`, `.bk2` movies. No `.nro` files, though `main` imports `nn::ro`.
- **Imports:** 682 `main` imports, none shared with the first registered game; the SDK is far newer than Mario's 16.2, so NVN object sizes and service layouts need checking one by one ([NVN objects](../../../peanuts-docs/reference/nvn-objects.md)).

## Shaders

- **Current:** 19,563 shaders (2,128 compute, 9,033 pixel, 8,402 vertex; 17,679 from the game's archive, 1,884 global), found by `shader_split.py` in the pak's compressed shader code archives (`ShaderArchive-Global-` and `ShaderArchive-Ghost-`). The archives' Oodle streams were decoded with the open-source ooz worker (`DM_OODLE_OOZ`, `dm/third_party/ooz`) and `DM_UE_DECODE`; all 19,563 translated and passed `spirv-val`. The pack's shader library is 215 MB.
