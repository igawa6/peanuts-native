# Kynseed (`0100783020A1A000`)

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Update 1.0.0.55 (v327680); the update holds the whole game (exefs and romfs), so no base copy is extracted. SDK 19.3.14. MonoGame over NVN. Modules `main` and `sdk` only; no `subsdk`, no NRO files.

**Status (current): runs on a Retroid Pocket 6 (Android 13, Adreno 740, Turnip) at 56–60 fps while walking (about 30 s read from the log); the owner's longer play held 60 fps with clean sound. The system driver (Qualcomm Adreno Vulkan, build 69e13475cb) ran about 70 s at 56.6-60.7 fps with no stall and no crash; Turnip was a T30 Mr Purple build, not the 27.0.0-R2 the guide names.** The first run aborted on the heap check (`mem_used`) and the next stalled to 1 fps in bursts (`audren_nowait`), both below. The profile is otherwise provisional: generated from the survey by `dm/games/profile_guess.py`, with the shader tables from `shader_split.py`. `shader_files.tsv` (31 of the 3,576 RomFS files hold shaders) is from a full split (3 s); the targeted split (2 s) of the same build gives `shader_map.tsv`, `shader_pairs.tsv` and `pso_pairs.tsv` byte for byte.

## Builds

| Module | Build ID |
|---|---|
| `main` | `f059f0a7fd3108f454ba17a7f742cf69` |
| `sdk` | `871fb219c95d507fd5b45f667d51f9c1` |

## What it needs

The profile is the survey's guess ([`game.tsv`](game.tsv)); no value has been measured:

| Setting | Where | Why |
|---|---|---|
| `sys_resource 0x0` | `game.tsv` | the NPDM declares no system resource, so no virtual address memory, as [Celeste](../01002B30028F6000/README.md) |
| `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | `game.tsv` | the 4 GB layout of the sibling MonoGame profiles; `main` sets a heap of at most the pool minus 65 MB (a 3,328 MB heap region) |
| `mem_used 0xcc24000` | `game.tsv` | the rewritten modules are 200 MB, over the default 64 MB: the game sizes its heap as pool − used − bss, and the first run aborted in `nninitStartup` with `[mem] SetHeapSize 0xc9200000 + modules 0xc824000 > app pool 0xcd500000`. The value is `profile_guess.mem_used`'s, as for [Celeste](../01002B30028F6000/README.md) |
| `audren_nowait on` | `game.tsv` | the game calls `RequestUpdateAudioRenderer` 400+ times a second while the player moves; the host's waits for the render thread cost about 4 ms each, so the main thread stalled at 1 fps in bursts (about 890 ms inside 200 updates a second, 5-second windows at 1.2 and 12.8 fps). With the waits off the same updates cost about 40 ms a second and the windows read 56–60 fps. Both waits had to go: either alone left the stalls |
| `shader_groups` for `/Data/`, `/Audio/`, `/Graphics/`, `/Content/`, `/PlaceholderGraphics/` | `game.tsv` | the guess lists every RomFS top folder; the shaders are in `Content` and `main` |

## Files and shaders

- RomFS: 3,576 files, 0.67 GB: `Audio/SFX` (1,149 `.wav`), `Data/*` (maps, text, routines, cutscenes), `Graphics/*` (263 PNG), and 42 `.xnb` files in `Content`.
- **Current:** `shader_split.py` found 101 shaders (58 pixel, 43 vertex): 37 from the 31 MGFX effects in `Content/*.xnb`, 64 from MGFX effects in `main`. 86 variation pairs, no `[RED]` line. The effects are MGFX **version 10**, which the reader did not handle: [MGFX version 10 effects](../../../docs/reference/shaders.md#mgfx-version-10-effects-monogame-382).
- The 11 other `.xnb` files in `Content` are sprite fonts, not effects.
- Not yet checked: that every shader decodes in the host (bindings, SDK 19 object sizes), and the pairing of the single-stage programs (43 vertex shaders paired with a cover of 2 pixel shaders).

## Rewrite census

From the survey, before any rewrite:

- `main`: 30,206,602 instructions, 2 undecodable, 24,562 `x18` uses, 16 `mrs tpidr_el0`.
- `sdk`: 1,653,166 instructions, 2 undecodable, 14,860 `x18` uses, 123 `mrs tpidrro_el0`, 58 `svc`, 40 `mrs cntpct_el0`.

## Found on this game

General mechanisms first needed here; each applies to every game:

- **MGFX version 10** effects (u32 counts and shader indices): [MGFX version 10 effects](../../../docs/reference/shaders.md#mgfx-version-10-effects-monogame-382).

## Open

- Frame rate: no `fps_*` or `present_interval` row, so the app offers no cap (Game owned only, `FPS-METHODS.md` method J) and the game runs at the 60 Hz panel's rate: 56-60 fps in every window read. Whether the game steps by elapsed time (a 3-second walk landing in the same place at caps of 30 and 60) was not tested, so no row (method A, display pacing) is claimed and no cap is offered. The 90 and 120 Hz rates were not checked.
- Not run: longer pipeline-key runs (the two attached to the pull request, one per driver, cover about 2 minutes each), a Turnip 27.0.0-R2 run (the Turnip run was a T30 Mr Purple build), memory at a heavy spot, fps from SurfaceFlinger. Memory values beyond `mem_used` are the survey's guess.
- SDK 19 differences are unmeasured.
- No companion known for this title.
