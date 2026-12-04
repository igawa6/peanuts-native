<!-- PEANUTS: Peanuts-only provisional profile; Mac and Android bring-up evidence and limits. -->
# It Takes Two (`010092A0172E4000`)

Package version v131072 (1.0.2 with both DLC), SDK 13, Unreal Engine 4, Wwise. Provisional profile; the table has 32,118 shader keys. Local split-screen co-op reaches gameplay on the Mac host at 30 fps: player 2 joins on the Play Local screen, each player picks a character, and after the prologue each controller moves only its own character, with one camera per player.

The game's shaders are Oodle-compressed inside its paks. The tables were made from the shaders the Mac host decoded while the game ran, and an Android pack built without them stops at the compressed shaders.

## What it needs

| Setting | Where | Why |
|---|---|---|
| `mem_reserve 0x1028000000`, `mem_alias 0x1000000000` | [`game.tsv`](game.tsv) | `nninitStartup` reserves a 62 GB address region and `FMallocBinned3` takes 37 GB of it, so the bring-up uses a 64 GB alias. In the first 15 s the regions reach alias +62.06 GB (2026-11-29, rewrite `94bb71ce798a`). The heap check reported 0.01 GB. The Unreal cuts (`dm/tools/ue_malloc.py`, `dm/tools/ue_region.py`) give a smaller block on iOS |
| `sys_resource 0x5000000` | `game.tsv` | the NPDM declares 80 MB of system resource |
| `DM_CTL` `p2 on` / `p2 <keys>` / `p2 off` | [`dm/host/hle_hid.c`](../../host/hle_hid.c) | connects player 2 with no physical controller and presses on that player's path, for the local co-op. A front end that reports its controllers again keeps the scripted player |

## Android

An Android pack (773 MB) builds from the decoded shaders. On an AYN Thor (Adreno 740, 16 GB, Android 13, the test app, Turnip T30, PurpleVK 26.3.0-devel) local co-op with two controllers works. A run on 2026-11-30 lasted about 80 minutes with no crash and held 60 fps, about 695 draws a frame. The phone gave the 64 GB alias for that run. On the phone's own Adreno driver (Qualcomm, driver `0x802a4035`, before 512.800) a short boot the same day reached the Unreal splash and then 60 fps at about 513 draws a frame, with no crash. That run was not played.

## Open

What the alias region holds after the opening is not measured. The Thor run was at the game's own 60 for about 80 minutes; median and slowest frame time, game speed at other caps, and the memory peak were not recorded. Play on the system driver, past the splash, is not tested. iOS is not brought up.
