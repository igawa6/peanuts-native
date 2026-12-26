# Grammarian LTD (`0100687019644000`)
<!-- games table row: sdk=14.3.0 | engine=Unity 2021.2.16f1 IL2CPP, FMOD | comment=PEANUTS: Peanuts-only profile -->

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Algorocks' comedy word game: Noam applies to Grammarian Ltd and the story plays out around grammar validation.
**Unity 2021.2.16f1** (IL2CPP) with FMOD, rendering with **NVN**; SDK 14.3.0. Modules `main`, `rtld`, `subsdk0`
(NintendoSDK_movie) and `sdk`. The RomFS is a Unity `Data` tree of 57 files, 0.65 GB — the `Shader` objects live in
`Data/*.assets`; four FMOD banks hold the audio.

## Status

Plays (2026-12-08) at 60 fps on the Lenovo Legion TB321FU (Adreno 750, the system's Vulkan driver 8): the
title menu (CONTINUE / NEW GAME / SETTINGS / CREDITS), character select and the name entry, the tutorial prompt, the
story prologue, and the office hub — the first-person cubicle with Noam's profile card (LV 1, "BARELY HIRED", $100),
the phone widget and the NEW BRIEF prompt — render correctly at 60 fps (59.8–60.2 game frames a second). Pressing Y
at the monitor opens the EMPLOYEE'S BRIEF grammar reference (parts of speech, nouns, plurals). Picture good, no flicker,
no crash. The profile is hand-made; the pack is 100.3 MiB. On the upstream engine (2026-12-10) the same path was
followed into the proofreading puzzle ("Find the plural nouns. (0/4)"): the letter window, the selectable text, the
highlight and the timer render correctly at 59.8–60.0 fps.
Checked at the newest default-gate epoch (baseline 3, `DM_VK_IMG_GPU_ONCE`) on 2026-12-13: the title menu and a
visual-novel dialogue scene at 59.9–60.2 fps on Turnip, with no `[gate]` fallback line and no crash.

| | |
|---|---|
| Title ID | `0100687019644000` |
| Version | v0 (base dump only) |
| SDK | 14.3.0 (`nnSdk-14_3_0`) |
| Engine | Unity 2021.2.16f1 (IL2CPP) with FMOD, NVN |
| Modules | `main`, `rtld`, `subsdk0` (NintendoSDK_movie), `sdk` |
| RomFS | 57 files, 0.65 GB (`Data` 53, `Data/Resources` 2, `Data/Managed` 2; 4 FMOD banks) |
| Graphics | NVN |
| Memory | `mem_reserve 0x140000000`, `mem_alias 0x118000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`, `mem_used 0x6600000`, `sys_resource 0x200000` |
| Frame rate | `fps_target 60`, `present_interval display` |

## Tested on

| Device | Chip | RAM | Driver | Date |
|---|---|---|---|---|
| Lenovo Legion TB321FU | Snapdragon 8 Gen 3 (Adreno 750) | 11.0 GiB | Qualcomm system driver (driver ID 8) | 2026-12-08 |
| Lenovo Legion TB321FU | Snapdragon 8 Gen 3 (Adreno 750) | 11.0 GiB | Turnip Gen8 V39 (Mesa 27.0.0-devel, driver ID 18) | 2026-12-10, 2026-12-11 |

## Builds

| Module | Build ID |
|---|---|
| `main` | `3e60701f493434240c085b4c7d124eca` |
| `subsdk0` | `c781dd63daf0ddcdb9975da50a198f93` |
| `sdk` | `2aef2cffb104ee7c9e212fd2f4c731e9` |

## Open

- The dialogue choices are selected with the left stick moving a pointer onto the reply and A clicking it; the pointer's position has to rest on the option when A is pressed.

## What it needed

- **The Unity 2021.2 NVN profile**: the survey's provisional keys (the 5 GB block, the 2 MB of system resource), the
  shader split with the Unity 2021.2 `Shader` layout, and `shader_groups /Data/=data`.
- **`mem_used 0x6600000`**: the rewritten modules are 98.0 MB, more than the default 64 MB of used memory; `SetHeapSize`
  checks a heap request against the pool less the used memory (the general rule in
  [Heap and application pool](../../peanuts-docs/reference/memory.md#heap-and-application-pool)).
- **Nothing game-specific** in the host.

## Files and shaders

- RomFS: 57 files, 0.65 GB — `Data` 53 (`.assets`, `.ress`, `.resource`, `.json`, `.dat`), `Data/Resources` 2,
  `Data/Managed` 2; 4 FMOD banks.
- Shaders: 689 split — 314 vertex, 318 pixel, 56 compute, 1 geometry; 11 are the player's own in `main`. Library
  `v-35ab6d63d120`, inputs `24b67697bfcb`, 1.5 MB; pack 100.3 MiB.

## Input

The title menu takes the D-pad and A; the name entry opens the host's Android keyboard dialog, whose OK is tapped with
`adb shell input tap` (the gamepad cannot reach it). Dialogue choices take the left stick to move the highlight and A
to confirm. The test harness's `ctl.txt` reader only reads bytes appended after its last offset, so test presses are
delivered by growing the file (appending a line) each time.

## Logs and runs

- 2026-12-08, Lenovo Legion TB321FU, the system Vulkan driver (8), test app `dev.nxnative.android.peanutstest`,
  pack 100.3 MiB, library v-35ab6d63d120 (inputs `24b67697bfcb`): title → NEW GAME → character select and name entry
  (Android keyboard, OK tapped) → tutorial NO → the story prologue (Noam at Grammarian Ltd, the CEO and supervisor
  dialogue) → the office hub (profile card, phone, NEW BRIEF) → Y at the monitor opens the EMPLOYEE'S BRIEF grammar
  reference, B closes it. 60 fps (59.8–60.2 game frames a second). Picture good (normal brightness, clean
  flat-shaded colors, crisp HUD text). Flicker: 3 s recording of the hub, 180 frames, luma 135.263–135.349, largest
  adjacent step 0.022 (smooth). No crash, no `Break#`; the only `[RED]` line is the benign ADPF pipeline-session note.
- 2026-12-10, the upstream engine (this pull request's base, `ce817d3f4`), test app `dev.nxnative.android`, Lenovo
  Legion TB321FU, Turnip Gen8 V39 (Mesa 27.0.0-devel, driver ID 18): title → NEW GAME → name entry (Android keyboard,
  OK tapped) → tutorial → prologue → office hub → the proofreading puzzle, about 40 s of presses. 59.8–60.0 fps;
  picture good; flicker: 3 s recording of the puzzle, 180 frames, luma 116.09–116.24, largest step 0.017; no crash.
  Library `v-67daf7a35f16`, inputs `24b67697bfcb`; the `[RED]` lines are the `mtl_* not yet on Android` notes only.
- 2026-12-11, `pr/grammarian` (this pull request, rebased on dev `2c27d56e1`), test app
  `dev.nxnative.android.peanutstest`, Lenovo Legion TB321FU, Turnip Gen8 V39 (Mesa 27.0.0-devel git-2648b2059f,
  driver ID 18), pack rebuilt with the current chain (102.3 MiB, library `v-35ab6d63d120`): title → NEW GAME →
  confirm YES → character select → name entry (Android keyboard, OK tapped) → CONFIRM → tutorial NO → prologue →
  office hub (Betty's profile card, NEW BRIEF) → a dialogue choice (the pointer moved with the left stick onto
  "Keep quiet", A) → the hub's "LEARNING TOO MUCH" event card. 59.9–60.1 fps; no crash, no `Break#`. The run's
  video and full log are attached to the pull request.
- 2026-12-13, `pr/grammarian` (this pull request, rebased on dev `975bfd72c`, `baseline 3`), test app
  `dev.nxnative.android.peanutstest`, Lenovo Legion TB321FU, Turnip Gen8 V39 (driver ID 18), pack rebuilt from the
  current dev tools (100.8 MiB, 0 `[RED]` lines): title menu → A → the visual-novel dialogue scene with Betty's
  text box, about 40 s. 59.9–60.2 fps; no crash, no `Break#`, no `[gate]` line.

## Found on this game

- The Unity 2021.2 `Shader` layout and the `mem_used` rule are general; this game needed only the profile keys.
