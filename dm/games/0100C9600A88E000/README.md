<!-- PEANUTS: new profile, provisional -->
# PICROSS S2 (`0100C9600A88E000`)

Update 1.5.3 (`v524288`), SDK 13.3.2. **Unity 2019.4.35f1** (IL2CPP), rendering with **NVN**, 64-bit. Modules `main`, `subsdk0` and `sdk`. The other PICROSS S profiles share the engine and most of them the same `sdk` build (SDK 13.3.2, `357efc19…`).

## Status

**Provisional.** The profile was first made with nx2android's experimental port (`porter port --experimental`): its survey, `dm/games/profile_guess.py` and `shader_split.py` wrote `game.tsv` and the shader tables, and the game was run briefly there until its first puzzle opened. The same files were then built on the phone with Peanuts Native (a development build, `-PnxAppId=peanutsdev`) and run on an AYN Thor MAX (Snapdragon 8 Gen 2, Adreno 740, Android 13) with the system driver: the title, the main menu and the first puzzle (P001, 5×5) draw and take input, about 30 fps in the log's frame intervals.

## Builds

| Module | Build ID |
|---|---|
| `main` | `41f118c8371c79478ee2cdf9ea5038ff` |
| `subsdk0` | `a8cb97803f7f442a3b6cce1c7cd4ee4a` |
| `sdk` | `357efc198e728cb5d55265aff304f03c` |

The display version is 1.5.3, `v524288`; the profile's `build`, `package` and `shader_versions` rows all say `v524288`.

## Shaders

- `shader_split.py` wrote 543 rows into `shader_map.tsv` from the UnityFS data under `Data/` (`shader_groups /Data/=data`).

## Found on this game


## Open

- No full playthrough: the run stopped after the first puzzle.
