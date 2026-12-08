# Hellboy: Web of Wyrd (`010066A019BAA000`)

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

The base game, SDK 16.2.3. Unity 2021.3.26f1 IL2CPP on NVN. The display version is not known (a dump has no control data; `?` in the `build` row).

## Status

- **Current: does not run. My extractor corrupted my dump, and a clean dump is needed.** The host is not known to be at fault.
- The boot crashes right after the first present (`SIGSEGV` at address 0x38, `main+0x1171f60`) after the game reports that `Internal-ErrorShader.shader` could not be loaded.
- **Not tested:** anything past the boot crash.

## Builds

| Module | Build ID |
|---|---|
| `main` | `0c716a78bfbb39d4ec82cce0aed8dd4b` |
| `subsdk0` | `7c1a58cac01c4aa3935c6243f69cf0d3` |
| `sdk` | `835c229763ce5c1816a70f875bd70ccd` |

## Shaders

- **Current:** `shader_split.py` finds 8,991 shaders in the readable files and lists the rest as `unreadable:`. **The tables are therefore incomplete** and have to be rebuilt from a clean dump.

## Memory

The survey's guess: `mem_reserve 0x140000000`, `mem_alias 0x118000000`.

## The damaged files

`Data/Resources/unity default resources` and `Data/level0` start with random bytes, 42 of 260 bundles are not UnityFS, and 83 bundles hold bad LZ4 blocks (321 blocks).

## Open

- **Open:** a clean dump, then rebuild the tables and test again.
