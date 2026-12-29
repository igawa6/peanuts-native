# Rogue Robots (`0100F3B010F56000`)
<!-- games table row: sdk=9.4.1 | engine=Unity 2018.4.20f1 IL2CPP, FMOD | comment=PEANUTS: Peanuts-only profile -->

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Rusto's game. **Unity 2018.4.20f1** (IL2CPP) with FMOD, rendering with **NVN**; SDK 9.4.1. Modules `main`, `rtld`,
`subsdk0` (NintendoSDK_movie) and `sdk`. The RomFS is a Unity `Data` tree of 26 files, 0.49 GB — the `Shader` objects
live in `Data/*.assets`; three FMOD banks hold the audio.

## Status

Plays (2026-12-08). Reached active gameplay: title → CAMPAIGN → New game (CASUAL/NORMAL/HARDCORE) →
controls/layout "PRESS A TO PLAY" → HelOS tutorial (skippable with B) → Helsinki briefing → lobby character select →
loadout (parts, Cells) → the Helsinki street level with enemies, a round of combat and the results screen (Kills 0,
Damage Taken 993, Parts Lost 2), then back to the loadout for the next round. 60 fps (59.8–60.4), picture good, no
flicker, no crash. Played on the Turnip Gen8 V39 driver; the Qualcomm system driver crashes in its own shader compiler
(open, see Logs and runs).
Checked at the newest default-gate epoch (baseline 3, `DM_VK_IMG_GPU_ONCE`) on 2026-12-13: the title, a round and
the results screen at 59.9–60.2 fps on Turnip, no `[gate]` fallback line, no crash. Game speed per cap: the game
steps by Unity's frame time, not by frames — a 3-second walk from the spawn pad at a 30 fps cap and at a 60 fps cap
lands in the same place (the same screen position, y 0.63), so `present_interval display` keeps the game's speed at
any cap.

| | |
|---|---|
| Title ID | `0100F3B010F56000` |
| Version | base v0 + update v1.0.1 (build 65536) |
| SDK | 9.4.1 (`nnSdk-9_4_1`) |
| Engine | Unity 2018.4.20f1 (IL2CPP) with FMOD, NVN |
| Modules | `main`, `rtld`, `subsdk0` (NintendoSDK_movie), `sdk` |
| RomFS | 26 files, 0.49 GB (`Data` 22, `Data/Resources` 2, `Data/Managed` 2; 3 FMOD banks) |
| Graphics | NVN |
| Memory | `mem_reserve 0x140000000`, `mem_alias 0x118000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`, `mem_used 0x5e00000`, `sys_resource 0x1000000` |
| Frame rate | `fps_target 60`, `present_interval display` |

## Tested on

| Device | Chip | RAM | Driver | Date |
|---|---|---|---|---|
| Lenovo Legion TB321FU | Snapdragon 8 Gen 3 (Adreno 750) | 11.0 GiB | Turnip Gen8 V39 (Mesa 27.0.0-devel, driver ID 18) | 2026-12-08, 2026-12-11 |

## Builds

| Module | Build ID |
|---|---|
| `main` | `d32477d3c8f3d74bb4d3cdfc96015534` |
| `subsdk0` | `fbb0b46fb4fdbf4be47b76f2285f53ed` |
| `sdk` | `290c9a04234847a176aa1c375c16af99` |

## Open

- **Qualcomm's system driver crashes in its own shader compiler** on this game (the Turnip driver plays); see Logs and runs.

## What it needed

- **The Unity 2018.4 NVN profile**: the survey's provisional keys (the 5 GB block, the 16 MB of system resource), the
  shader split with the Unity 2018.4 `Shader` layout, and `shader_groups /Data/=data`.
- **`mem_used 0x5e00000`**: the rewritten modules are 90.0 MB, more than the default 64 MB of used memory; `SetHeapSize`
  checks a heap request against the pool less the used memory (the general rule in
  [Heap and application pool](../../peanuts-docs/reference/memory.md#heap-and-application-pool)).
- **Nothing game-specific** in the host.

## Files and shaders

- RomFS: 26 files, 0.49 GB — `Data` 22 (`.assets`, `.ress`, `.resource`, `.dat`), `Data/Resources` 2, `Data/Managed` 2;
  3 FMOD banks.
- Shaders: 4,888 split — 2,526 vertex, 2,312 pixel, 50 compute; 5 are the player's own in `main`. Library
  `v-35ab6d63d120`, inputs `45dcd165901b`; pack 105.2 MiB.

## Logs and runs

- **2026-12-08, Turnip Gen8 V39** (`DM_VK_DRIVER=…/gpu_drivers/Turnip_Gen8_V39`, Mesa 27.0.0-devel, driver ID 18):
  title → CAMPAIGN → New game → controls screen → HelOS tutorial → Helsinki briefing → lobby → loadout → street
  level. The round was played to its results screen and the game returned to the loadout for the next round. 60 fps
  (59.8–60.4, 16.5–16.7 ms) over 65 sampled seconds, GPU 9.2–9.7 ms. Picture good: correctly lit night street with
  neon signs, sharp textures and legible HUD. Flicker: 180 frames of a static spawn view, luma 47.208–47.294, max step
  0.025 — smooth. No `CRASH`; the one `[RED]` line is the benign ADPF note.
- **2026-12-10, the upstream engine** (this pull request's base, `ce817d3f4`), test app `dev.nxnative.android`,
  Turnip Gen8 V39: title → CAMPAIGN → New game → controls screen → HelOS tutorial (B skips it) → Helsinki briefing →
  loading → the arena level, then moved and fired in it for about 20 s. 59.8–60.3 fps; picture good; flicker: 3 s
  recording, 180 frames, luma 79.1–86.7, largest step 0.34; no `CRASH`. Library `v-67daf7a35f16`, inputs
  `45dcd165901b`; the `[RED]` lines are the `mtl_* not yet on Android` notes only.
- **2026-12-07, system (Qualcomm Adreno 750) driver:** the title screen ran at 64.6 fps, then
  `CRASH sig=11 addr=0x48 pc=0x6e9a4a5ed4 (libllvm-qgl.so+0x463ed4)` — a SIGSEGV inside Qualcomm's own shader compiler
  library (`libllvm-qgl.so`), not in the host. The game is playable on Turnip; this stays open as a driver bug, and
  the device owner plays on Turnip.
- **2026-12-11, `pr/rogue-robots`** (this pull request, rebased on dev `42bd387dd`), test app
  `dev.nxnative.android.peanutstest`, Lenovo Legion TB321FU, Turnip Gen8 V39 (Mesa 27.0.0-devel git-2648b2059f,
  driver ID 18), pack rebuilt with the current chain (130.3 MB, library `v-35ab6d63d120`): title → A → CAMPAIGN →
  A → the new-game screen → B → A → Down to the existing HELSINKI save (continued, not overwritten) → A → lobby map
  → A (Join) → loadout → A (Ready) → controls "PRESS A TO PLAY" → A → the arena brawl, moved and fired for about
  30 s. 59.9–60.0 fps; no `CRASH`, no `Break#`. The run's video and full log are attached to the pull request.
- **2026-12-13, `pr/rogue-robots`** (this pull request, rebased on dev `975bfd72c`, `baseline 3`), test app
  `dev.nxnative.android.peanutstest`, Lenovo Legion TB321FU, Turnip Gen8 V39 (driver ID 18), pack rebuilt from the
  current dev tools (108.4 MiB, 0 `[RED]` lines): title → CAMPAIGN → the HELSINKI save → lobby → loadout → controls
  → the arena round and its results screen. 59.9–60.2 fps; no `CRASH`, no `Break#`, no `[gate]` line. The walk test:
  from the spawn pad a 3-second `LUp` walk at the 60 fps cap and at a 30 fps cap (`DM_FPS_LIMIT=30`) ends at the same
  place on screen (y 0.63), so the game's speed does not follow the cap. The same walk with
  `DM_PRESENT_INTERVAL=game` moves the player too; the round ended before a clean landing measurement could be taken,
  and no speed difference was seen in the frames.

## Found on this game

- The Unity 2018.4 `Shader` layout and the `mem_used` rule are general; this game needed only the profile keys.
- The Qualcomm system driver crashes in `libllvm-qgl.so` while compiling this game's shaders; Turnip runs it. Open
  as a driver bug ([GPU drivers](../../app/README.md#custom-gpu-drivers)).
