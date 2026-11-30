<!-- PEANUTS: new profile, provisional -->
# PICROSS S+ (`0100D7B01AE58000`)

Update 1.0.1 (`v65536`), SDK 16.2.0. **Unity 2021.3** (IL2CPP), rendering with **NVN**, 64-bit. Modules `main`, `subsdk0` and `sdk`. It shares its `sdk` build (`3053b229…`) with the other Unity 2021.3 PICROSS S game, while the older PICROSS S games are Unity 2019.4 on SDK 13.

## Status

**Provisional, and it needs `DM_VK_WORKER=0`** ([#1044](https://github.com/igawa6/peanuts-native/issues/1044)). With the replay worker on, the game stops after its first frames: a blue or black screen, sound playing, and no `[nvn] frame` lines in the log. The main thread spins at 100% waiting on an NVN sync that is never signalled, while it holds the mutex `UnityGfxDeviceWorker` waits on. With `DM_VK_WORKER=0` set in Settings › Developer › Advanced, a development build of the app with this profile prepared the game on the phone and ran it from its title screen through its menus into puzzles e_P001 and e_P002 of e Picross (5×5), which were solved. No crash in the log. Frame times over the run: median 16.8 ms (the panel's 59.6 Hz), the slowest 300-frame window's 95th percentile 24.7 ms, 0 frames dropped. Memory: footprint up to 1223 MiB. A profile cannot set `DM_VK_WORKER` yet; until #1044 lands this profile does not play with the default settings.

## Tested on

- AYN Thor MAX: Snapdragon 8 Gen 2 (Adreno 740), 16 GB, Android 13.
- Qualcomm's own driver (system): Vulkan 1.3.128, compiler E031.41.03.47, driver build 69e13475cb of 12/27/23.
- The app's default settings (frame rate cap 60, upscaler SGSR1), with `DM_VK_WORKER=0` added.

## Frame rate

Game owned. The host logs `present cap 60 fps not applied`: this `main` has neither a frame step nor an engine frame limit the host writes, so the game keeps its own present interval. It presents at 60 fps and its puzzle timer keeps real time, so no cap is offered.

## Builds

| Module | Build ID |
|---|---|
| `main` | `5eb832c899625df5b6bbe8aea93d073c` |
| `subsdk0` | `ff0149d0b5e882b87c2f06a981302b13` |
| `sdk` | `3053b22935e32ddf15ef81997603e5c2` |

The display version is 1.0.1, `v65536`; the profile's `build`, `package` and `shader_versions` rows all say `v65536`.

## Shaders

- `shader_split.py` writes 579 rows into `shader_map.tsv` from the UnityFS data under `Data/` (`shader_groups /Data/=data`), with the compute shaders of Unity's default resources (`cs_data.bin`).
- `shader_files.tsv` from a full split with `DM_SPLIT_FILES`. A targeted split (`DM_SPLIT_TARGETED=1`) reads 19 of the 439 RomFS files and writes `shader_map.tsv`, `shader_facts.tsv`, `shader_pairs.tsv` and `pso_pairs.tsv` byte for byte as the full split does: on a PC 8 s full, 2 s targeted. On the phone, Prepare took the targeted split (`its tables are the profile's, byte for byte`) and the full check passed for every shader.

## Found on this game

- **Memory.** `mem_reserve 0x340000000` and `mem_alias 0x318000000`, as the Unity 2019.4 PICROSS S games after S4 use: without the larger alias region Unity's allocator is refused before the first frame.
- **Replay worker.** See Status and #1044.

## Open

- It plays only with `DM_VK_WORKER=0`, which a profile cannot set until #1044.
- Only the first two puzzles were played; Mega Picross, Clip Picross and the later pages were not opened. The DLC packs (Picross e2 to e9) were not installed.
- Turnip and other phones were not tried.
