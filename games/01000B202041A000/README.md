# Dreadout
<!-- games table row: sdk=17.5.6 | engine=Unity IL2CPP, FMOD, NintendoSDK_movie -->

## Status

The v131072 build (update 1.0.3) reached its frame loop on a Samsung Galaxy S23 (SM-S911B, 8 GB RAM, Android 16) with the Qualcomm system driver and with Turnip 27.0.0-R2. The longest session - system driver, the launcher's render scale 0.5, RAM saver and the native upscaler - ran about 31 minutes and was stopped by the player. Every other run ended when Android's low-memory killer ended the game process: the phone has 8 GB, below the README's 12 GB recommendation, and the game's PSS grew to 4.33 GB (system driver) and 5.75 GB (Turnip) with more than 1 GB in swap. The game itself reported no crash; the digests show readiness PASS and no unexpected `[RED]` groups (13 expected Android stubs).

## Tested on

- Device: Samsung Galaxy S23 (SM-S911B), Snapdragon 8 Gen 2 / Adreno 740, 8 GB RAM, Android 16 (SDK 36).
- Drivers: Qualcomm Adreno Vulkan Driver (system), Driver Build `3df4c357f0 / I515341007c`, Vulkan 1.3.128; and Turnip (Mesa 27.0.0-devel, `git-2648b2059f`), Vulkan 1.4.367, driver ID 18, through `DM_VK_DRIVER=Turnip_27.0.0-R2`.
- App/host commit `3fb16e37ac1d`, shader chain `f36b2a1bcf19`, Vulkan chain `67daf7a35f16`, profile `01000B202041A000`.
- Build ID from the logs: `1C0DA03A066F5B51…`, matching the survey's 32-hex ID `1c0da03a066f5b51e297e52372a4bd90`; sdk `38873c89d24e5d11020e8d0aafe51cab`, subsdk0 `540b08ec046f39a50014ed6cd9117eb9` from the survey.
- Runs: system soak `01000B202041A000-20261208-154214`; Turnip `...-162427` (12 minutes); default settings `...-165000` (system) and `...-170236` (Turnip). Shorter attempts: `...-144743`, `...-150219`, `...-151223`, `...-152759`, `...-153513`.
- Set by the launcher, from the logs' env lines: RAM saver (`DM_MEM_FILEBACK_KINDS=shader,texture`) off in the first attempts and on from 15:11 on; `DM_RES_SCALE` 0.75 in the 15:11 run, 0.5 in the two runs at 15:42 and 16:25; native upscaler (`DM_VK_PRESENT_SGSR=0`) in those three runs, SGSR1 otherwise.

## Builds

- v131072, display version 1.0.3.
- Other builds: not tested.

## Frame rate

- No cap rows in the profile and no fps choice in the launcher: the game runs its own 30 fps (method J).
- System soak: median 30 fps (26.1-34.1), `[vk] frame time` p50 33.34 ms, p95 35.49 ms, worst 959.86 ms; 52,523 frames presented, 1,025 dropped; 208 long frames.
- Turnip, 12 minutes: median 30 fps (11-34.5), p50 33.38 ms, p95 35.47 ms, worst 679.86 ms; 1,672 long frames.
- The `[vk] frame time` windows and the whole-run `[longframe]` counter have different scopes; their p95 and counts must not be compared with each other.
- Game speed: not measured numerically (no clock comparison was made).
- Memory peak (process / GPU): 1510 / 2620 MiB on the system soak, 2124 / 2979 MiB on Turnip. PSS of `:game` went from 3.67 GB to 4.33 GB over the soak (swap 0.1 to 1.16 GB).

## Fast Prepare

- Full split with `DM_SPLIT_FILES`: 97 s on the first run, 68 s when rerun with the final `game.tsv` (726 RomFS files, 17,222 shaders). Targeted split (`DM_SPLIT_TARGETED=1`): 42 s (19 files). `shader_map.tsv`, `shader_facts.tsv`, `shader_pairs.tsv` and `pso_pairs.tsv` are byte for byte identical between the full and the targeted split.

## Found on this game

- The 8 GB phone, not the game, is the limit: with the default 1x render scale and SGSR1 the game was ended by the low-memory killer after about 8.5 minutes (system driver) and 4 minutes (Turnip); 0.5 render scale, RAM saver and the native upscaler let the system driver run 31 minutes. Turnip used about 1 GB more PSS than the system driver in these runs.
- No graphics bug was seen in these runs.

## Open

- A 12 GB device and a long Turnip session were not available.
- `smoke.tsv` is not written: the exact button frames need a smoke run on the Mac host; Android input timestamps cannot give them.
- Game speed was not measured; only one device and one build (v131072) were tested; the scenes played are not itemized here yet.
- No screenshots of a bug were captured (none was seen in these runs).
