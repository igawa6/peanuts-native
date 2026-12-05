<!-- PEANUTS: Peanuts-only provisional profile; Mac and Android bring-up evidence and limits. -->
# Bookbound Brigade (`010054500F564000`)

Update 1.0.2, SDK 8.2.1, Unity 2018.4.3f1 IL2CPP, FMOD. Provisional profile from the survey; the table has 2,063 shader keys. The Mac host reaches the title screen at 60 fps.

## Android

On an AYN Thor (Adreno 740, Android 13, the test app, Turnip T30) the title screen holds 60 fps at four or five draws a frame. A press of A starts the opening cutscene, which plays with its subtitles at 60 fps (2026-11-29). On the phone's own Adreno driver (Qualcomm, driver `0x802a4035`, before 512.800) the same app holds 60 fps at five draws a frame (2026-11-30). Play past the cutscene was not repeated on that driver.

## What it needs

| Setting | Where | Why |
|---|---|---|
| `mem_reserve 0x140000000`, `mem_alias 0x118000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | [`game.tsv`](game.tsv) | a 5 GB block with a 4.375 GB alias. In the first 15 s of `nnMain` the regions reach alias +3.21 GB, inside that alias (2026-11-29, rewrite `c303d1ae5007`). The heap check found no heap |
| `sys_resource 0x1000000` | `game.tsv` | the NPDM declares 16 MB of system resource |
| Masked complement jump written with XOR | [`dm/tools/patch_nso.py`](../../tools/patch_nso.py) | 1.0.2 `main+0xd8cfe4` (Unity 2018.4) writes the Obra Dinn guard as `eor` / `and` / `cbz` / `eor`. The recognizer reads its seven entries |

## Open

Play past the opening cutscene is not tested. The runs were at the game's own 60. Median and slowest frame time, game speed at other caps, and the memory peak were not recorded, and no run was kept for 10 minutes. iOS is not brought up.
