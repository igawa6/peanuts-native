# Don't Starve
<!-- games table row: sdk=4.5.0 | engine=Klei -->

## Status

Provisional profile generated from update v655360 (1.0.10). The full shader split completed without unreadable-file warnings. Device bring-up has not been done.

## Tested on

- No device run recorded.

## Builds and Open

- `v655360` (`1.0.10`): `main` `5649325afa6f4f47abf8da03ff7ba678`, `subsdk0` `73f98f5f7a34d4c520bda7c1a19cd9bd`, `sdk` `d95547528dcd684e2813ec83d338a472`.
- The survey identifies SDK 4.5.0 and NVN. Verify this SDK's NVN object sizes and service layouts during bring-up; the profile has not been run on the host.

## Shaders

- The full `shader_split.py` scan of the update found 86 shaders: 52 pixel and 34 vertex, with 68 variation pairs and no compute shaders.
- All 86 shaders came from 52 RomFS `.ksh` files under `shaders/`. The split completed with no `[RED]` or unreadable-file warnings; no PC shader pairing was supplied.

## Memory

- NSO segment sizes from the headers: `main` 3,942,624 / 1,360,582 / 226,528 bytes (`bss=0x66db20`); `subsdk0` 3,187,040 / 2,593,544 / 265,144 bytes (`bss=0x120448`); `sdk` 4,253,808 / 5,448,021 / 395,104 bytes (`bss=0xe68a0`).
- After the Android rewrite, the 16 KiB-rounded module images total `0x1e0c000`; the 2 MiB-rounded requirement is `0x2000000`. The effective `mem_used` is the 64 MiB default (`0x4000000`), so no explicit row is needed. No device heap check has confirmed the runtime request.
- `mem_reserve` is `0x100000000`, `mem_alias` is `0x10000000`, and the NPDM declares a 39-bit address space with no system resource.
