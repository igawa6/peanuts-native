<!-- games table row: sdk=16.2.3 | engine=Unity 2021.3.28f1 -->

# Worldless

Update v65536, Unity 2021.3.28f1 IL2CPP, SDK 16.2.3, NVN. The update loads `main`, `subsdk0` (`NintendoSDK_movie`) and `sdk`.

## Status

Untested on a device. The profile and shader library are built; bring-up and frame-rate behavior still need device validation.

## Tested on

Not yet tested.

## Builds

| Package | Display version | Main | subsdk0 | sdk |
|---|---|---|---|---|
| v65536 | not available in the sparse dump | `6adca0d07d5ca4585bf760a52d163561` | `7c1a58cac01c4aa3935c6243f69cf0d3` | `835c229763ce5c1816a70f875bd70ccd` |

## Open

- Confirm the survey's virtual-address memory settings on device. `mem_used` is calculated from the rewritten modules; the address-space and alias values remain survey guesses.
- Check that display pacing preserves game speed and that the offered frame-rate caps work on device.

## Shaders

The full update split found 709 shaders: 56 compute, 1 geometry, 328 pixel and 324 vertex, in RomFS data and 11 GLSLC outputs in `main`. It found 327 shader variation pairs. The Vulkan library translated all 709 shaders into 732 modules; every module passed `spirv-val --target-env vulkan1.3`, with no undecoded binding slots or unrecognized binding kinds.

## Memory

`mem_used 0x6400000` (100 MiB) is derived from the rewritten `main`, `subsdk0` and `sdk` images. `mem_reserve`, `mem_alias`, `sys_resource` and `address_space` follow the survey; their runtime behavior has not been checked on device.

## Frame rate

The profile offers 30, 60, 90 and 120 fps using display pacing, with a 60 fps default. `fps_target.py` did not identify a game-owned target field. These options are provisional until measured in gameplay on device.
