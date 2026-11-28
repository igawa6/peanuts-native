<!-- PEANUTS: new profile, provisional -->
# PICROSS S6 (`010025901432A000`)

Update 1.3.0 (`v327680`), SDK 13.3.2. **Unity 2019.4.35f1** (IL2CPP), rendering with **NVN**, 64-bit. Modules `main`, `subsdk0` and `sdk`. The other PICROSS S profiles share the engine and most of them the same `sdk` build (SDK 13.3.2, `357efc19…`).

## Status

**Provisional.** The profile was first made with nx2android's experimental port (`porter port --experimental`): its survey, `dm/games/profile_guess.py` and `shader_split.py` wrote `game.tsv` and the shader tables, and the game was run briefly there until its first puzzle opened. The same files were then built on the phone with Peanuts Native (a development build, `-PnxAppId=peanutsdev`) and run on an AYN Thor MAX (Snapdragon 8 Gen 2, Adreno 740, Android 13) with the system driver: the title, the main menu and the first puzzle (P001, 5×5) draw and take input, about 30 fps in the log's frame intervals.

## Builds

| Module | Build ID |
|---|---|
| `main` | `5a6cc5a87bc3454c8a032dc7642faadb` |
| `subsdk0` | `a8cb97803f7f442a3b6cce1c7cd4ee4a` |
| `sdk` | `357efc198e728cb5d55265aff304f03c` |

The display version is 1.3.0, `v327680`; the profile's `build`, `package` and `shader_versions` rows all say `v327680`.

## Shaders

- `shader_split.py` wrote 543 rows into `shader_map.tsv` from the UnityFS data under `Data/` (`shader_groups /Data/=data`).

## Found on this game

- **Memory.** `mem_reserve 0x340000000` and `mem_alias 0x318000000`: 8 GB more alias region than the survey guessed. Without it the game's Unity allocator was refused (`AllocateAddressRegion` 0x1803) and it crashed before its first frame.
- **Play statistics.** At boot the game asks `nn::pdm::QueryApplicationPlayStatistics` (the overload without a user) about the earlier PICROSS S titles, for a bonus tied to their saves. The SDK's own call read a null pdm session (`SIGSEGV`, `QueryApplicationPlayStatistics+0xb4`); `dm/host/hle_offline.c` now answers that every one was never played, so the bonus is never given.

## Open

- No full playthrough: the run stopped after the first puzzle.
