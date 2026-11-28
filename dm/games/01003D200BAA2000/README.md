<!-- PEANUTS: new profile, provisional -->
# Pokémon Mystery Dungeon: Rescue Team DX (`01003D200BAA2000`)

Base game 1.0.0 (`v0`) and update 1.0.2 (`v131072`), SDK 7.4.0. **Unity 2018.3.12f1** (IL2CPP) with FMOD, rendering with **NVN**, 64-bit (the NPDM's byte 0xC is 0x17). Modules `main`, `subsdk0` and `sdk`. The closest profiles are the other Unity 2018 ones: [Raging Loop](../010020400E1C2000/README.md) (Unity 2018.3.10f1), [FINAL FANTASY CRYSTAL CHRONICLES Remastered Edition](../0100CE4010AAC000/README.md) (Unity 2018.4.2f1) and [Monster Sanctuary](../0100A0F00DA68000/README.md) (Unity 2018.4.23f1). <!-- PEANUTS -->

## Status

**Provisional.** The profile is the survey's: `scripts/build_ipa_from_nsp.py` with `dm/games/profile_guess.py` wrote `game.tsv` and `shader_split.py` wrote the shader tables beside it. Nothing in it was checked by hand. It runs on an AYN Thor (Snapdragon 8 Gen 2, Turnip 27.0.0-R2) at 30 FPS, through the start hang that patches.py addresses (see [Found on this game](#found-on-this-game)) into play. It is on the 0.1.8 list of supported games.

**Build it from the base game 1.0.0 or with update 1.0.2.** Both builds have a `build` row and the hang fix: 1.0.2's `main` has the same 131 sites, each 0x40 higher than 1.0.0's. The profile packs 1.0.2 (`package v131072`). <!-- PEANUTS -->

## Builds

| Module | 1.0.0 (`v0`) | 1.0.2 (`v131072`) |
|---|---|---|
| `main` | `ca19d0695861144b8a0fd0c438264a76` | `3ab632dee82d59448599b2291f30994a` |
| `subsdk0` | `baee264d3658fc6b6b581e5cbb662e3a` | the same |
| `sdk` | `e30d2170165e907aba457c79fd83383d` | the same |

The update's title id is `01003D200BAA2800`. `shader_versions` is `v0 v131072`: splitting 1.0.2 gives the same 9,817 shader keys as 1.0.0. <!-- PEANUTS -->

## Shaders

- `shader_split.py` found 9,817 programs: 16 compute, 5 geometry, 4,681 pixel, 5,115 vertex, and printed no `[RED]` line.
- By source: 9,637 in `data`, 2,671 UnityFS bundles, 1.92 GB, under `Data/StreamingAssets/ab` (`shader_groups /Data/=data`), and 180 in `main`, taken from 584 GLSLC output magics, of which 180 read whole.
- `shader_pairs.tsv` has 44 variation pairs.
- On Turnip a cold start reads the profile's tables and prepares 5,141 programs before the game starts
  (`shader parts: 5141 programs of the profile (5141 prepared)`); warm runs serve them from the driver's parts
  cache (`vk_pipelines-Turnip_27.0.0-R2-fp0.bin.parts`, 17.8 MB, the same 5,141 programs) in 0 ms.
- The system driver (Qualcomm Adreno, driver ID 8) never reads the profile's tables: `pcl_open()` returns before
  that when the driver provides no graphics pipeline library, so its logs print
  `shader parts: 0 programs of the profile (0 prepared)`. The game starts and plays on that path anyway, four
  starts, 900–7,800 frames, 2.4–2.6 fps in the first window and 29.9–30.0 after. On this driver the profile's
  tables buy a fast first scene, not a working start.
- `DM_VK_PSO_PREP=0` in `env.txt` skips the `preparing shaders:` step but not the table read: `prep_full()`
  (`dm/gfx/vk_android/vka_pso.c`) gates the read on `MemTotal` ≥ `DM_VK_PSO_PREP_MEM_MB` (default 10000 MiB),
  which a 14.9 GiB phone always passes. Measured 2026-11-23 on Turnip (logs `-2026-11-23-161734`, `-161915`:
  no `preparing shaders:` line, `5141 programs of the profile (5141 prepared)`, 29.9 fps). A Turnip start with
  the tables fully absent needs `DM_VK_PSO_PREP_MEM_MB` raised above `MemTotal` too; not run.

## Memory

The keys are the survey's, as generated, except the stack region: `mem_stack` is 640 MB instead of 256 MB, and those 384 MB come out of the alias region, so `mem_reserve` (5 GB) is unchanged ([#928](https://github.com/igawa6/peanuts-native/issues/928), see [Found on this game](#found-on-this-game)). The heap check that would correct the others runs on a Mac and did not run here (this profile was made on Linux). The rest are the values the other Unity 2018 profiles carry, [Raging Loop](../010020400E1C2000/README.md), [FINAL FANTASY CRYSTAL CHRONICLES Remastered Edition](../0100CE4010AAC000/README.md) and [Monster Sanctuary](../0100A0F00DA68000/README.md): <!-- PEANUTS -->

| Setting | Value |
|---|---|
| `mem_reserve` | `0x140000000` |
| `mem_alias` | `0x100000000` (4 GB; was `0x118000000`) <!-- PEANUTS --> |
| `mem_stack` | `0x28000000` (640 MB; was `0x10000000`) <!-- PEANUTS --> |
| `app_pool` | `0xCD500000` |
| `sys_resource` | `0x1000000` (read from the NPDM: 16 MB of system resource) |

## Found on this game

- Another project's closed, unmerged pull request (`seedds/nxnative` #1868) made a provisional profile of this title for update 1.0.2: `v131072`, `main` build ID `3ab632dee82d59448599b2291f30994a`, with the same `subsdk0` and `sdk` build IDs and the same 9,817 shaders. It reports the game playing on an iPad Pro at 30 fps. That profile sets `depth_mode zero`, which only the offline Metal pipeline bases read, so it is not set here.
- The importer refuses the `.nsz` of this dump with `does not match its checksum`, although `nsz -V` passes the same file: the dump's NCAs do not hash to their names, the game was altered before it was compressed. Build from the `.nsp`.
- About 4 of 6 starts (3 of 3 with `DM_WATCH=30` in `env.txt`) hung without a crash: black screen, no FPS, no sound, at random points from just after `audio #0 Start` to after the first frame. Four thread dumps are alike: the main thread (priority 29, core 0) waits on a per-job condition variable after posting a command to `UnityGfxDeviceWorker` (priority 44, core 2), which sleeps on its own condition variable one wait later. It is Unity 2018's ThreadedStreamBuffer handshake losing a wake-up ([threads.md](../../../docs/reference/threads.md#unitys-stream-buffer-handshake-loses-a-wake-up-on-apple-cores)); [patches.py](patches.py) turns its 131 plain loads into load-acquires. `DM_HITCH_DUMP` never fires before a first present; `DM_WATCH=30` does.
- **The game aborted after about 38 minutes ([#928](https://github.com/igawa6/peanuts-native/issues/928), diagnosis in [this comment](https://github.com/igawa6/peanuts-native/issues/928#issuecomment-7242578951)).** `CRASH sig=4` at `main+0x1654f14`, the game's abort observer, after `AbortObserver called`. Reproduced on 1.0.0 with 0.1.9 at 36.6 minutes (the report's was at 37.9). Every new thread gets its stack at a random free spot of the stack region (`nn::os::CreateThread` → `ThreadManager::CreateAliasStackUnsafe` → `AddressSpaceAllocator::AllocateSpace`), which tries 512 random addresses and aborts when all of them miss. The game starts IL2CPP thread-pool workers all the time (509 by the crash), so one start eventually misses 512 times in a 256 MB region. Horizon gives a 39-bit process 2 GB. The fix is the split Super Monkey Ball Banana Rumble uses ([memory.md](../../../docs/reference/memory.md#thread-stacks-placed-at-random-in-the-stack-region)): `mem_stack 0x28000000` (640 MB) out of the alias region. With it a 1.0.2 session on Turnip ran 123 minutes (219,920 frames) with no abort; the log's `guest AS` line shows the 640 MB region (`heap 0x4138000000` − `stack 0x4110000000`). The stack maps the log records (its first 256) peak at 85 MB live. The alias region's high-water mark is 3.21 GB of the new 4 GB, reached at start by one 3.14 GB block (`address region 3.14 GB at alias +0.06 GB`) and the same on 1.0.0 with the old 4.375 GB; it does not grow in play. <!-- PEANUTS -->

## Open

- The game has been played into its story on Turnip: title screen, Cubone select, the Eevee story scene, Tiny
  Woods B1F combat, and a saved game at the base's house (`fs mount PEGASUS` with the transactional save,
  log `01003D200BAA2000-20261123-161915.log`, ~5 minutes to frame 8,466, 29.9–30.0 fps throughout), the
  deepest progress tested so far. Twenty starts
  on the patched pack (2026-11-23), including two play sessions, four starts with the profile's shader tables
  unread, and eight back-to-back launches (logs `-2026-11-23-163059` through `-163240`, each reaching frame
  1,070+): **zero** `watchdog: no progress` lines in all twenty; pre-patch the same build hung 4 of 6 starts.
  Dungeons past Tiny Woods, movies, docked mode and the system driver's texture content (its own issue)
  remain open.
- On the launcher's system driver (Qualcomm, driver ID 8) the 2026-11-23 build drew the intro's Pelipper without most of its textures and the foliage solid green, with no `[RED]` line and no skipped draws; Turnip drew both correctly. With 0.1.9 and this profile (2026-11-28, a short 1.0.2 session on the phone) it renders much better, but the textures flicker with static, as in other games on that driver: a host problem on that driver, not this profile's. <!-- PEANUTS -->
- 1.0.0 was not soaked with the 640 MB stack region: the abort is in the `sdk`, whose build is the same in both versions, but the 123-minute run was on 1.0.2. <!-- PEANUTS -->
