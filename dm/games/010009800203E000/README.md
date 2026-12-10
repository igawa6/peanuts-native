# WWE 2K18 (`010009800203E000`)

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Update v327680 (display version 1.04, from the update's own `Patch.nmeta`: `ReleaseVersion` 5, `DisplayVersion` 1.04; the dump had no control data), on the base game v0. SDK 3.4.0. Yuke's own engine with Havok and Wwise, NVN graphics. Modules `main`, `subsdk0` (NintendoSDK_movie) and `sdk`. Eight add-on content titles (`010009800203F001` to `010009800203F008`, the DLC packs) are unlock data only: their RomFS images are a few hundred bytes each, and they go in the `.nup` with the base and the update. No companion is known.

Depends on two shared changes, each in its own pull request: the rewriter's jump table form and its data-below-sp handling (`dm/tools/patch_nso.py`), and the host's guest thread stack from virtual address memory (`dm/host/hle_guestthread.c`). Without them the rewrite stops at main+0x1702434, the audio render thread finds no stack, and the first cutscene crashes ([Found on this game](#found-on-this-game)).

## Status

Written from a survey of the game files on Windows (`build_ipa_from_nsp.py`, `profile_guess.py`), then brought up and played on an AYN Odin3. The memory keys other than `mem_alias` are the survey's guess.

- **Plays at 30 fps (Game owned) on Android** (AYN Odin3, Adreno 830, Android 15; Turnip `Mesa 27.0.0-devel (git-2648b2059f)`, the custom driver Turnip_Gen8_V39; 2026-12-09). Before the below-sp fix, a run of about 37 s played the first cutscene with sound at 29.1 to 30.7 fps (median 30.3 over 7 readings) and then crashed ([Found on this game](#found-on-this-game)). With the fix the owner played on past it and reported the game running normally; that run's log was not kept.
- **Presents on every display tick alone run it twice as fast** (`DM_PRESENT_INTERVAL=display`, about 165 s): 36.7 to 61 fps, median 53, and the game ran at about twice its speed by the owner's eye. The game counts frames ([Frame rate](#frame-rate)).
- **The 60 fps variant, first form** (one cut, the frame-rate setter held at its 60 case; about 250 s): 39.4 to 60.8 fps, median 59.8 over 50 readings, slowest on-screen p99 33 ms, footprint up to 1.92 GB; still about twice the game's speed, and the owner saw the rate fall to about 37 at places. The game drops its own rate back to 30.
- **The 60 fps variant, three cuts** (the drop to 30 returning at once as well): 36.7 to 60.8 fps, median 49.2 over 37 readings, and the game in slow motion by the owner's eye: the step held at 1/60 while the frames came slower.
- **The 60 fps variant as it is now** (two cuts and the step stub, [Frame rate](#frame-rate)): 36.1 to 60.6 fps, median 45.8 over 73 readings, and the game at its normal speed by the owner's eye (2026-12-10). In 4 runs of 9 with the variant (with and without the stub) the game never left the loading screen before an entrance ([Open](#open)).
- The Qualcomm system driver was not run. Not run on the Mac.

## Tested on

| Device | Driver | Result |
|---|---|---|
| AYN Odin3 (Adreno 830, 16 GB), Android 15 | Turnip `Mesa 27.0.0-devel (git-2648b2059f)` (Turnip_Gen8_V39) | boots; the first cutscene with sound at 30 fps, then a crash (fixed, below) |
| AYN Odin3 (Adreno 830, 16 GB), Android 15 | the same | with the fixes: plays on at 30 fps (the owner's report; no log kept) |
| AYN Odin3 (Adreno 830, 16 GB), Android 15 | the same | 60 fps variant, first form: 59.8 fps median, the game twice as fast |
| AYN Odin3 (Adreno 830, 16 GB), Android 15 | the same | 60 fps variant with the step stub: 45.8 fps median, the game at its speed; sometimes stuck loading before an entrance |

## Builds

| Build | Display version | `main` | `subsdk0` | `sdk` |
|---|---|---|---|---|
| v327680 (package) | 1.04 | `deee18d307c816345c72621aefb5b15d` | `beb6664110bf7c6adcb3d7eec0370294` | `d6afd2cb180ca36e58ec21a12cf27eec` |

The base game v0 is not listed: only the update was surveyed.

## What it needs

| Setting | Where | Why |
|---|---|---|
| `modules main subsdk0 sdk` | `game.tsv` | every module `main` imports from; `subsdk0` is the movie module |
| `mem_alias 0xc8000000` | `game.tsv` | the heap check: `nninitStartup` asks for a 1.36 GB heap, a 1.375 GB heap region ([Found on this game](#found-on-this-game)) |
| `mem_reserve 0x140000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | `game.tsv` | the survey's guess: the NPDM declares 256 MB of system resource and `main` sets a heap |
| `sys_resource 0x10000000` | `game.tsv` | the NPDM's 256 MB of system resource |
| `variant 60 main 60fps`, `fps_limit_present 1`, `fps_modes 60` | `game.tsv`, `patches.tsv`, `patches.py` | the 60 fps variant on the frame limit list, experimental ([Frame rate](#frame-rate)) |
| `shader_groups`, one group per RomFS top folder | `game.tsv` | the guess lists every top folder; every shader found is under `pac/` |

## Files and shaders

- RomFS: 36,564 files, 20.02 GB (base and update). 25,377 `.pac` files (most with the header `HSPC`, some `EPAC`), 9,026 `.win`, 1,119 Bink 2 movies (`.bk2`) and 53 Wwise `.pck` banks (3.10 GB).
- No BNSH or BAHS file at the top level. `shader_split.py` (on Windows, reading the `.nup` in place) found 1,271 shaders, all of them GLSLC outputs inside the update's `pac/shader/nx/ysh_nx.pac`: 656 pixel, 539 vertex, 61 compute, 15 geometry. 1,617 variation pairs; the 539 vertex shaders are single-stage programs paired with a cover of 3 pixel shaders. No `[RED]` line.
- Split only the update's RomFS. The update's RomFS is the whole game's (the base game's files under it), and its `ysh_nx.pac` replaces the base game's: a first split given both RomFS images counted 1,660 (1,131 of them from the base game's copy), and the pack then stopped with `the dump's shaders lack 389 of the 1660`.
- `pack_android.py` on Windows: 1,701 Vulkan modules from the 1,271 shaders, every one valid for `spirv-val --target-env vulkan1.3`, a 17.7 MB library; the pack is 150 MiB without the RomFS (with the 60 fps variant's `main`).
- `shader_files.tsv`: a full split with `DM_SPLIT_FILES` (150 s on Windows, reading the `.nup` in place) found every shader in one file, `pac/shader/nx/ysh_nx.pac`. A targeted split (`DM_SPLIT_TARGETED=1`) of the same build read that file alone in 8 s, and its four tables match the full split's byte for byte.

## Found on this game

- **The heap.** `nninitStartup` (main+0x1468) sets a 1.36 GB heap (`SetHeapSize(0x57000000)`) and splits all of it into allocators of its own (64 MB, 2 MB, 2 MB, 1.28 GB, 12 MB). The survey's 128 MB heap region refused it (`SetHeapSize OOM: req 0x57000000 > cap 0x8000000`, a Break in `nninitStartup`); `mem_alias 0xc8000000` gives the heap region 1.375 GB. Set from the first Android run's log with `profile_guess.py heap_signals`, the rule the Mac heap check applies.
- **A jump table form.** main+0x1702434 copies its index before the bounds check and reloads the checked register from the stack between the check and the table load (`mov w18,w27; cmp w27,#3; b.hi; adrp x1; add x1,x1,#0xa88; ldr x27,[sp,#0x58]; ldrsw x18,[x1,x18,lsl #2]`); the rewrite stopped there until `check_before_copy` let such a load come between them.
- **No malloc.** `main` defines `malloc` (main+0x173c7b8) over a StandardAllocator it never initializes, so it always returns NULL. The audio renderer's render thread took its stack from it and the host died (`FATAL host guest thread: stack allocation failed`). The host now takes such a stack from virtual address memory (`AllocateAddressRegion` + `AllocateMemoryPages`) when the game's malloc gives none.
- **Data kept below sp.** Some functions give their stack back and keep reading what they left under it: main+0x261724 builds a table of four pointers with `stp x14,x12,[sp,#-0x20]!; stp x13,x16,[sp,#0x10]; mov x13,sp; add sp,sp,#0x20` and reads it through `x13`; main+0x132e018 keeps 0x410 bytes there. The x18 sites' scratch save at `sp-16` overwrote the table, and the first cutscene crashed on a wild index (`SIGSEGV` at main+0x26179c's site, address 0x3fa231e918). The rewriter (`below_sp_sites`) moves sp below that data around the 136 x18 sites after it (124 plain, 12 conditional branches).

## Frame rate

30 fps as on the Switch: the game asks for present interval 2 (a constant, main+0xf3b1f4, `nvnWindowBuilderSetPresentInterval`). It counts frames: with presents on every display tick and nothing else it ran at about 60 fps and twice as fast. The engine has a 60 fps mode of its own, and moves between rates itself:

- main+0xeeb688 sets the frame-rate object (GOT main+0x3016990: +8 the rate, +0x1c the step 1/30 or 1/60, +0x20 the rate as a float, +0x3c / +0x40 a frame multiplier and its inverse, 2.0 / 0.5 at 30 and 1.0 / 1.0 at 60) for 25, 30, 50 or 60, through a jump table; its four callers ask for 0 or 30, which it raises to 30.
- main+0xeeb634 drops a rate of 50 or 60 back to 30 (16 callers); main+0xeeb7d4 raises 30 to 60 (29 callers); main+0xeeb90c sets the object from a config of rate 30 (one caller, main+0x9a575c) with the same raise to 30.
- The variant `60` (`patches.tsv` `variant_cut` rows, the frame limit list's 60; Game owned plays the Switch's 30) holds both setters at their 60 case and presents every tick (`DM_PRESENT_INTERVAL=display`). The first form held only main+0xeeb688 and still ran twice as fast (Status).
- The game steps its world by the object's multiplier (+0x3c, read in 483 places) and rate (+0x20, 218 places). Held at the 60 case, a frame rate under 60 ran the game that much slower: with the drop to 30 also cut (main+0xeeb634 → ret), 49 fps and slow motion. So the variant's `VARIANT_STUBS` has a stub at the present's epilogue (main+0xf3d540; main+0xf3d490 is the one caller of `nvnQueuePresentTexture`) that measures the time since the last present with the guest counter (kept in the object's +0x30, which the game zeroes and never reads), holds it to 1/60..1/20 s, moves the step halfway to it, and writes the step, the rate, the multiplier (step × 60) and its inverse; a step of 1/58 or less writes the 60 case's own words exactly. The drop to 30 is the game's own again. It is on the list as experimental (`fps_limit_present 1`).

## Open

- **The 60 fps variant sometimes never leaves the loading screen before an entrance** (4 runs of 9 on an Odin3: without the stub, with it, and with the drop to 30 cut or not; never at Game owned's 30). Every frame then takes 16.6 ms and nothing is read. A thread dump of a stuck run: the Bink thread (`BinkAsy0`, created about 18 s in) had waited 77 s on its condition variable (main+0x155b88c), while the movie manager's thread still ran every 3 ms; the manager (main+0x10bef6c, the wrapper's per-frame code at main+0x10c051c) handed Bink one frame and no second. Next: read the movie object (its state at +0x1c, +0x20, +0x4c, +0x50) in a stuck run.
- The 60 fps variant's frame rate: 45.8 fps median with the stub, falling to about 36 in places; the game speed measured (10 game seconds in 10 s), not only by eye.
- A 10-minute run past the first scene with its log, on Turnip, and the frame times at Game owned (30 fps).
- The Qualcomm system driver.
- The memory peak; the memory keys other than `mem_alias` are the survey's guess.
- The pipeline keys of each driver's run, and the boot smoke route (`smoke.tsv`: its save, keys and reach).
- The DLC packs in play (they unlock content; not checked).
