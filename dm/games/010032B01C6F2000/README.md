# Dreadout 2

## Status

The v393216 build reached eight frame loops on a Samsung Galaxy S23 (SM-S911B, 8 GB RAM, Android 16) with both the Qualcomm system driver and a named Turnip driver (PurpleVK 26.3.0-devel). I played the startup, the menu and the Act 2 hospital mission. With the Qualcomm driver a graphics bug appeared on the doctor's head after that mission (no screenshot: the checkpoint had passed); neither Turnip run, at 60 or 30 fps, showed that bug. Three Qualcomm runs and two Turnip runs were made; the digests report readiness PASS, no unexpected `[RED]` groups (13 expected Android stubs), and end with `stopped by the user`.

## Tested on

- Device: Samsung Galaxy S23 (SM-S911B), Snapdragon 8 Gen 2 / Adreno 740, 8 GB RAM, Android 16 (SDK 36).
- Drivers: Qualcomm Adreno Vulkan Driver (system), Driver Build `3df4c357f0 / I515341007c`, Vulkan 1.3.128; and PurpleVK public driver, PurpleVK 26.3.0-devel (`git-62ac221a33`), Vulkan 1.4.359, driver ID 18, loaded as a custom driver through `DM_VK_DRIVER=Turnip_Adreno_Driver_T30_Mr_Purple_666_`.
- App/host commit: `7fa6ddbf4ac6`, shader chain `f36b2a1bcf19`, Vulkan chain `67daf7a35f16`, profile `010032B01C6F2000`.
- Build ID from the logs: `PN_BUILD_ID=FEEA420683820CD5…`, matching the 32-hex survey ID `feea420683820cd533697f0caab4a0f1`; sdk `8618895246b420329b77746b960a66ab`, subsdk0 `368f01d5cb42f06cd125dc739d036719` from the survey.
- Runs: Qualcomm `010032B01C6F2000-20261205-144605`, `…151810` (fresh cache, cap 60), `…152326` (cap 60), `…152431` (Game owned / 30 fps); Turnip `…154613` (fresh cache, cap 60), `…155031` (cap 30). Logs, digests and one fresh-cache `.keys.txt` per driver are attached.

## Builds

- v393216, display version 0.7 (the update used for the survey).
- Other builds: not tested.

## Frame rate

- The caps were launcher choices, not profile rows. At cap 60 the host rewrites Unreal's `rhi.SyncInterval` from 2 to 1 on both game and render threads; at 30 / Game owned it leaves the game's interval 2 alone.
- Qualcomm, cap 60 (fresh cache): game fps 12.9 / 47.1 / 60; `[vk] frame time` p50 16.67 / 20.14 / 24.56 ms, p95 17.77 / 26.49 / 100.42 ms, worst 2523.86 ms over 36 windows of 300 frames; `[longframe]` 1849 frames over 100 ms.
- Turnip, cap 60 (fresh cache): game fps 8.8 / 58.5 / 60.9; `[vk] frame time` p50 16.68 / 17.12 / 18.94 ms, p95 18.2 / 21.82 / 69.71 ms, worst 2065.63 ms over 23 windows; `[longframe]` 1043 frames over 100 ms.
- Turnip, cap 30: game fps 11.9 / 30 / 30.4; `[vk] frame time` p50 32.94 / 33.3 / 33.41 ms, p95 35.67 / 37.52 / 95.05 ms, worst 1894.48 ms over 20 windows; `[longframe]` 1131 frames over 100 ms.
- The `[vk] frame time` windows and the whole-run `[longframe]` counter have different scopes; their p95 and percentage must not be compared with each other.
- Game speed: no numeric clock measurement; the number on the save/load screen is wall-clock time. A 3-second walk across the street was repeated at 60 and 30 fps; the character covered visibly less ground at 30 fps, so the game appears to count frames. Cap 60 did not hold in the dense area and no cap row is offered (method J).
- Memory peak: 1908 MiB (GPU 1433 MiB) at Qualcomm cap 60, 2488 MiB (GPU 1382 MiB) at Turnip cap 60, 2358 MiB (GPU 1342 MiB) at Turnip cap 30. Not Tier B evidence.

## Fast Prepare

- `shader_files.tsv` comes from a full split with `DM_SPLIT_FILES`, not by hand. It names `DreadOut2/Content/Paks/DreadOut2-Switch.pak`, the one RomFS file the split found shaders in; the shaders are inline in that pak, not in a separate Unreal shader code archive.
- Full split with `DM_SPLIT_FILES` and `J=1`: 294 s. Targeted split with `DM_SPLIT_TARGETED=1` and `J=1`: 66 s. `cmp` reports OK for all four tables, so the targeted split's `shader_map.tsv`, `shader_facts.tsv`, `shader_pairs.tsv` and `pso_pairs.tsv` are byte-for-byte identical to the full split's. The full split was rerun with the final `game.tsv`, so its map header reads `Dreadout 2 shaders`; the earlier repo copy differs only in that header, which used the survey's "provisional profile" wording.

## Found on this game

- Graphics bug on the doctor's head in Act 2 after the hospital mission on the Qualcomm system driver, reported from play; no screenshot was captured because the checkpoint had passed. Neither Turnip run showed it. No `[RED]` lines in any run, so the cause is not identified; the symptom is currently driver-specific in these observations.
- The cap-60 digests report `[game-catchup-stall]` ([a fixed-step mode chosen by a frame limit catches up until the frame rate collapses](../../../docs/reference/frame-rate.md#a-fixed-step-mode-chosen-by-a-frame-limit-catches-up-until-the-frame-rate-collapses-android)) and `[heat-throttle]` on both drivers; the 30 fps run shows the same rules. The cap did not hold in the object-heavy area, so it is not offered by the profile.

## Open

- Game speed was not measured numerically; the 3-second walk gave only a qualitative result. The 60 fps cap is not known to be safe and is not offered; an engine limiter or other timing method would need to be found before a cap can be offered.
- 30 fps was tested on Turnip only, not on the Qualcomm driver; neither cap is offered by the profile.
- The graphics bug has no screenshot and is not diagnosed; it was not reproduced on Turnip.
- The only device available has 8 GB RAM, below the README's 12 GB recommendation; the 12 GB / 10-minute release-list run was not done.
- Other phones, other builds and companion state not checked.
