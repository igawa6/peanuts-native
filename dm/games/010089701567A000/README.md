<!-- PEANUTS: new profile, provisional -->
# PICROSS S GENESIS & Master System edition (`010089701567A000`)

Update 1.1.0 (`v65536`), SDK 10.4.1. **Unity 2019.4.8f1** (IL2CPP), rendering with **NVN**, 64-bit. Modules `main`, `subsdk0` and `sdk`. The other PICROSS S profiles share the engine and most of them the same `sdk` build (SDK 13.3.2, `357efc19…`).

## Status

**Provisional.** The profile was first made with nx2android's experimental port (`porter port --experimental`): its survey, `dm/games/profile_guess.py` and `shader_split.py` wrote `game.tsv` and the shader tables, and the game was run briefly there until its first puzzle opened. The same files were then built on the phone with Peanuts Native (a development build, `-PnxAppId=peanutsdev`) and run on an AYN Thor MAX (Snapdragon 8 Gen 2, Adreno 740, Android 13) with the system driver: the title, the main menu and the first puzzle (P001, 5×5) draw and take input, about 30 fps in the log's frame intervals.

## Builds

| Module | Build ID |
|---|---|
| `main` | `3f6e693178118a4d9996a45cdc289a7a` |
| `subsdk0` | `84e50460493a12f26100e5150fbff271` |
| `sdk` | `d9add76fc264863d85fbbd1d70076c76` |

The display version is 1.1.0, `v65536`; the profile's `build`, `package` and `shader_versions` rows all say `v65536`.

## Shaders

- `shader_split.py` wrote 542 rows into `shader_map.tsv` from the UnityFS data under `Data/` (`shader_groups /Data/=data`).

## Found on this game

- **Memory.** `mem_reserve 0x340000000` and `mem_alias 0x318000000`: 8 GB more alias region than the survey guessed. Without it the game's Unity allocator was refused (`AllocateAddressRegion` 0x1803) and it crashed before its first frame.

## Open

- On the system driver the pixel-art picture at the left of the puzzle (the SEGA character beside the grid) is drawn garbled; the grid itself is right. Not tried on Turnip yet.
- No full playthrough: the run stopped after the first puzzle.
