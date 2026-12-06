# Atelier Ayesha: The Alchemist of Dusk DX (`0100D9D00EE8C000`)

Base game (`v0`, 1.0.0), USA release, SDK 8.2.1. Gust's engine on Koei Tecmo's KTGL on NVN. Modules `main`, `subsdk0` (`NintendoSDK_movie`) and `sdk`.

## Status

- Provisional profile generated from survey and shader split; Android device testing pending.

## Builds

| Version | Display | `main` | `subsdk0` | `sdk` |
|---|---|---|---|---|
| `v0` | 1.0.0 | `b9146e1cad9e36ba61c7dad612156f04` | `60c6edbbfcebd4176cc301d5d9cb5a6f` | `5fd4f531c1195e9e5510c9e73f22cd39` |

## Shaders

- 264 shaders (157 pixel, 107 vertex; 238 from `Res/`, 26 from `main`; 107 single-stage vertex variation pairs).

## Memory

- 4 GB layout (`mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000`, `sys_resource 0x0`): NPDM declares 0 MB system resource (`IsVirtualAddressMemoryEnabled` false), matching Atelier Ryza DX (`0100199023B2E000`).

## Open

- Device run on Android (system driver and Turnip) not yet performed.
- SDK 8.2.1 NVN object sizes / service layouts may need verification during bring-up.
