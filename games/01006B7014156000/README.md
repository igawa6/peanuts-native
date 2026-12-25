<!-- PEANUTS: new profile, provisional -->
# FINAL FANTASY II (Pixel Remaster) (`01006B7014156000`)
<!-- games table row: sdk=14.3.0 | engine=Unity 2020.3.37f1 | comment=PEANUTS: Peanuts-only profile, provisional -->

SQUARE ENIX CO., LTD. **Unity 2020.3.37f1** (`SDK MW+UnityTechnologies+Unity-2020_3_37_f1` in `main`), rendering with **NVN**, 64-bit. SDK 14.3.0, from the NCA headers of the base and the update and from every `SDK MW+Nintendo+…-14_3_0-Release` string in `main`, `subsdk0` and `sdk`. Modules `main`, `subsdk0` and `sdk`. The same engine build as [FINAL FANTASY (Pixel Remaster)](../01000EA014150000/README.md), whose settings this profile takes.

## Status

**Starts and plays on an AYN Thor; one session so far, what was played not yet recorded.** Built on the device from the player's base game and v196608 update with this profile (as an unsigned build kit on the release app 0.2.0), it ran one session of 282 s (16,476 frames on screen, 44 dropped) with no crash; see [Tested on](#tested-on). This profile is FF I's (01000EA014150000) with this game's identity, build row, RomFS marker and shader tables: the five Pixel Remaster games share one engine build (same Unity 2020.3.37f1 and SDK 14.3.0 strings, byte-identical `subsdk0`, `sdk` and NPDM apart from the ID and signature). On the PC the shader split (`shader_split.py`, `shaders: 1733 …`), a full split with `DM_SPLIT_FILES` and a targeted split (`DM_SPLIT_TARGETED=1`) wrote the same tables byte for byte. The memory keys are FF I's measured values and keep their `# guess` lines: the one session did not stress them past 4.7 minutes. No frame-rate rows: the game runs with its own pacing, as FF I does.

The packed version is 196608, display version 1.2.0 (the update's control data). The update (`01006B7014156800`, a Patch) has a program NCA of 106,860,032 bytes against the base's 622,821,376-byte one, so a build needs **the base game and the update together**. The patched RomFS holds 969 files (553.4 MiB), the base's 969 (553.2 MiB). The base dump (version 0, display 1.0.0) has another `main` (`635ed7043704db9c944d4aaa2a2b61ed`) and no build row here.

## Tested on

One session on 2026-12-12, release app 0.2.0 (24f42e1b109d), log `01006B7014156000-20261212-172730.log`:

- Device: AYN Thor, Adreno 740, Android 13, 14.9 GiB RAM.
- Driver: custom Turnip build "PurpleVK public driver 26.3.0-devel (git-62ac221a33)", Vulkan 1.4.359 (not the stock Turnip 27.0.0-R2 FF I used).
- 282 s, game fps min / median / max 55.1 / 60 / 60.3 over 19 readings; frame time p50 16.49 ms, p95 22.89 ms (median of windows), worst 171.7 ms; 713 long frames.
- Memory footprint peak 1,702 MiB; GPU memory peak 512 MiB. 114 pipelines made in the run, 836 programs prepared in 1.0 s.
- The log ends when the app went to the background (focus state 3, audio suspended), not at a crash; the digest calls it "cut short" because there is no exit line.
- No companion was installed for this run. What was played was not reported. The memory keys copied from FF I were not stressed past 4.7 minutes.

## Builds

| Module | Build ID |
|---|---|
| `main` | `c3e3f12d5c46367da151be3710fe2b84` |
| `subsdk0` | `c781dd63daf0ddcdb9975da50a198f93` |
| `sdk` | `2aef2cffb104ee7c9e212fd2f4c731e9` |

The first 32 hex digits of each NSO header's build ID in the v196608 update's ExeFS. `subsdk0`, `sdk` and `rtld` are byte for byte the files of FF I's update (the same SHA-256).

### The same engine as FF I

Compared with FF I's update ExeFS (`main` `6b0bd4f481c4114952b2702defc18bcd`):

| | FF I | FF II |
|---|---|---|
| Unity | 2020.3.37f1 | 2020.3.37f1 |
| SDK (NCA header, module strings) | 14.3.0 | 14.3.0 |
| `main` .text / .rodata / .data / .bss | 43,246,024 / 20,748,268 / 3,755,280 / 3,900,144 | 43,384,824 / 20,810,756 / 3,768,096 / 3,899,616 (+0.3% .text) |
| `subsdk0`, `sdk`, `rtld` | | the same bytes |
| NPDM system resource | 0x1000000 | 0x1000000 |
| NPDM main thread stack, priority, core | 0x100000, 44, 0 | 0x100000, 44, 0 |
| NPDM flags (address space) | 0x37 | 0x37 |
| NPDM kernel capabilities, 47 services | | the same (SHA-256 of both) |

The two NPDMs differ only in the ACID signature and key (0x80-0x27F) and the program ID in ACI0. FF I needs no `patches.py`, `patches.tsv`, `needs_firmware_fonts` or option rows, and this profile has none either.

## Shaders

- `shader_split.py` on the v196608 update's RomFS and `main` reported `shaders: 1733 (compute 56, geometry 1, pixel 840, vertex 836)`, variation pairs 836.
- `shader_map.tsv` has 1733 programs; `shader_pairs.tsv` 836 pairs; `shader_facts.tsv` 56 rows. The 56 compute shaders are the same keys as FF I's, so `shader_facts.tsv` is FF I's byte for byte. 1,339 of the 1,733 keys are also FF I's. `pso_pairs.tsv`, `pso_manifest.tsv` and `bf_want.tsv` are headers only, and the conflicts table is empty.
- `shader_files.tsv` (Fast Prepare) lists 60 RomFS files, from a full split with `DM_SPLIT_FILES`. A targeted split (`DM_SPLIT_TARGETED=1`) then scanned 60 of 969 RomFS files and reported that its tables are the profile's, byte for byte. Full split 4 s, targeted 3 s on the player's PC.
- Shader inputs digest `c983e91e2780`. No prewarm seed is recorded, so a first start makes its pipelines on the frame path, as FF I's does.

## Memory

FF I's keys, each under a `# guess` line in `game.tsv` because none was measured on this game:

| Setting | Value | Where it comes from |
|---|---|---|
| `mem_reserve` | `0x440000000` | FF I's; `0x10000000 + mem_alias + mem_stack + 0x8000000` |
| `mem_alias` | `0x400000000` | FF I's, raised there after allocator crashes (NULL for a 16 MiB block on an area load) |
| `mem_stack` | `0x28000000` | FF I's, raised there after a `StackGuardManager::MapAtRandomAddress` abort at 464 s |
| `app_pool` | `0xCD500000` | FF I's |
| `sys_resource` | `0x1000000` | this game's NPDM (16 MB of system resource): measured from the file, no guess |

FF I never calls `SetHeapSize`; it takes its memory from the alias region (high-water +5.50 GB in a 17.7-minute session) and puts 8 MB thread stacks in the stack region. This game has the same engine build and NPDM, so the same layout is the best start.

## Found on this game

- `romfs_marker` is `Data/StreamingAssets/aa/Switch/ff2_bgm_13_assets_all.bundle` (3,539,332 bytes), in the base and the update, and in no other Pixel Remaster dump checked (FF I-V). The first provisional profile named `Data/StreamingAssets/aa/Switch/master_assets_all.bundle`, which all five games ship.
- The first provisional profile's `game.tsv` and three empty tables had CR LF line ends, and its `zip_store` listed `.metallib`; both are fixed here. `bf_want.tsv`, `pso_manifest.tsv` and `shader_map.tsv.conflicts.tsv` are now what `scripts/build_ipa_from_nsp.py` writes for an empty table (FF I's bytes).
- FF I's note gives SDK 19.2.2 and Unity 2022.3.30f1. The local FF I dumps (its `main` `6b0bd4f481c4114952b2702defc18bcd` is the one its build row names) say SDK 14.3.0 (NCA headers) and Unity 2020.3.37f1 (`main`'s strings), like this game.

## Open

- One device session only (282 s, custom Turnip build, see Tested on), and what was played in it is not recorded. Still needed ([NEW-GAME.md](../../peanuts-docs/development/NEW-GAME.md#7-test-on-the-device)): 10 minutes or more past the first scene with a town, a battle and the menu, with its log, the `vk_pipelines.keys` file and a video for the smoke route. No run on stock Turnip 27.0.0-R2 or on Qualcomm's driver.
- The four memory keys are FF I's guesses, not measured here. Watch the first sessions for FF I's two crashes (an allocator NULL on an area load, a `StackGuardManager` abort); either means raising `mem_alias` or `mem_stack` and recomputing `mem_reserve`.
- Firmware fonts: the session had them set (`DM_SHARED_FONT`), so whether the game needs them (`needs_firmware_fonts`, NEW-GAME.md, Crucial steps, item 4) is not tested; FF I does not.
- No `smoke.tsv` yet: it needs a recorded run (a video with its log is enough for the maintainers).
- No frame-rate rows and no frame times; FF I has none either.
- One build row, v196608. A build of the base dump alone has no build row.
- `shader_note` is the first provisional profile's text. It stays because `shader_map.tsv`'s header embeds it; a better note means running `shader_split.py` again so the header matches.
