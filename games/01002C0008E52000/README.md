# Tales of Vesperia: Definitive Edition

Switch update 1.0.2 (v131072), SDK 5.4.0, NVN graphics. Modules: `main` and `sdk`. The engine is not identified.

## Status

PENDING: the head-build run.

## Tested on

PENDING: the head-build run.

## Builds

| Update | System build | main build ID |
|---|---|---|
| 1.0.2 | v131072 | `f244b656b1cafe524a99994655970c3e` |

The base game's own main is not listed: the profile covers update 1.0.2 only.

The full split (30.9 s) and the targeted split (0.8 s, 3 of 4,749 RomFS files) found 1,008 shaders (499 vertex, 505 pixel, 4 geometry). The map, facts, shader pairs and pipeline pairs matched byte for byte.

## Memory

The game asks for a 2.81 GB heap (`SetHeapSize 0xb4000000`, seen on an Odin 3 run). The heap check fits it in a 2.875 GB heap region (`mem_alias 0x68000000`) inside the 5 GB reserve. The NPDM declares 16 MB of system resource and a 39-bit address space.

## Frame rate

The game asks for 60 fps itself (swap interval 1), and the profile leaves its own pacing (Game owned). No other cap is offered.

## Open

PENDING: the head-build run.
