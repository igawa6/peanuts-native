# Outer Wilds (`01003DC0144B6000`)

Base game + update 1.0.1 (v327680), SDK 14.3.0. Unity 2019.4.40f1 IL2CPP and FMOD on NVN. Modules `main`, `subsdk0` (NintendoSDK_movie) and `sdk`. The DLC is Echoes of the Eye (`01003DC0144B7001`). Android bring-up on the Retroid Pocket 5 (Snapdragon, Turnip `27.0.0-R2`).

## Memory

The NPDM declares a 3.285 GB pool (`app_pool 0xCD500000`), the same size class as TUNIC's. The 5 GB block class of that size crashed on this device during the TUNIC bring-up (frame-524 alias crash on the title load), so this profile starts on the verified 16 GB Android block: `mem_reserve 0x498000000`, `mem_alias 0x400000000`, `mem_stack 0x80000000`.

## Current

- 2026-12-06: profile created from the survey, shaders built, pack and test APK built; first phone run pending (expected to land where the other bring-ups do — the symptom index leads in from the log).
- 2026-12-07: first phone run (Retroid Pocket 5, Turnip `27.0.0-R2`, update 327680, build `cd9af768…`): reached a steady 30 fps frame loop (the game's own cap; ~930 draws/frame), the screen animates, FMOD audio runs with 0 underruns, and the game writes its own save (`data.owsave`, `backup.owsave`). No new `[RED]` beyond the known benign ones (`mtl_*` Mac-stats lines, ADPF session not made); a one-off 1.6 s asset-streaming hitch, no abort.
