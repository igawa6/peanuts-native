# Tales from the Borderlands (`0100F0C011A68000`)

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Base `v0` (`1.0.0`). Telltale Tool with NVN graphics.

**Status (current):** boots and plays on Android. On a Retroid Pocket 5 (Snapdragon 865, Adreno 650) with Turnip it boots, passes the title screen, and plays the opening gameplay with all 7,028 shaders compiled. Not run on Mac.

## Builds

| Module | Build ID |
| --- | --- |
| `main` | `818c98b88546056103f16182231978c8` |
| `sdk` | `d9add76fc264863d85fbbd1d70076c76` |

## What it needs

The profile was written from the survey and shader split:

| Setting | Where | Why |
| --- | --- | --- |
| `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | `game.tsv` | Standard Telltale Tool memory layout |
| `modules main sdk` | `game.tsv` | Two modules in the NSO set |
| `shader_groups /=romfs` | `game.tsv` | Groups the `.ttarch2` archives under `romfs` |
| `fps_limit_present 1`, `fps_limit_max 120` | `game.tsv` | Exposes the engine's frame rate limiter options |

## Files and shaders

- RomFS: 87 `.ttarch2` and movie files.
- `shader_split.py` found 7,028 shaders: 69 compute, 5,822 pixel, 1,137 vertex. All 7,028 come from `romfs`. It found 69 compute shader answers and 0 variation pairs.

## Frame rate

- **Current (Turnip, opening area):** tested on Retroid Pocket 5.

## Open

- System Adreno driver run and later episodes remain untested.
