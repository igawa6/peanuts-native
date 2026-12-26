# Tactics Ogre: Reborn (`0100E12013C1A000`)
<!-- games table row: sdk=13.3.0 | engine=BL engine -->

The [game profile](game.tsv) registers Switch update 1.0.7 (`v458752`) over the base cartridge. The game uses the `bl` engine on **NVN** (Nintendo SDK 13.3.0, NVN 55.15). The host loads `main`, `subsdk1` (`NintendoSDK_movie`) and `sdk`.

## Status

- **Plays on Android** (OnePlus 13R, Adreno 750, 12 GB, Android 17): native on-device build finished in 32 s (`540/540` shaders, `633` valid SPIR-V modules, `2.6 MB` library, `53.8 MiB` pack; targeted split scanned 1 of 34,227 RomFS files in 2 s and matched the profile tables byte-for-byte). Boot, 1080p VP9 movies (`libvpx`), title screen, menus, dialogue/cutscenes, gameplay, and atomic saves (`23-41 ms`) all work with `0` runtime `[RED]` lines and `0` failed pipelines.
- **Qualcomm system driver** (`fbaa41a131`, Vulkan `1.3.128`): ~7.5 min (`27,002` frames), median `60.1 fps` (frame time p50 `16.57-16.75 ms`, p95 `17.06-20.10 ms`, `11` dropped frames), GPU busy `0.6-8.9 ms` p50 (`7.1-8.1 ms` in heavy 285-draw scenes), RSS `852-1116 MiB`, GPU memory `520-866 MiB`, thermal status `0`. Cold launch had a `<1 s` delay before menu text appeared while async pipeline compilation without GPL skipped `230` draws; absent on the second launch once `vk_pipelines-fp0.bin` was cached.
- **Turnip T30 Mr Purple 666** (`PurpleVK 26.3.0-devel`, Vulkan `1.4.359`): ~3.8 min (`13,800` frames), median `60.0 fps` (frame time p50 `16.62-16.70 ms`, p95 `17.23-18.47 ms`, `10` dropped frames), GPU busy `0.3-4.1 ms` p50 (`3.6 ms` at 233-239 draws), RSS `1338-1736 MiB`, GPU memory `520-771 MiB`, thermal status `0`. Prewarmed `286` shader parts in `0.8 s` via GPL; no menu text delay.

## Tested on

- OnePlus 13R (`OnePlus CPH2691`), Snapdragon 8 Gen 3 (`QTI SM8650`, Adreno 750), 12 GB RAM, Android 17 (API 37).
- Drivers: Qualcomm Adreno Vulkan Driver `fbaa41a131` (compiler `E031.45.02.43`) and Turnip `PurpleVK 26.3.0-devel (git-62ac221a33)`.

## Builds

- `v458752` (`1.0.7`): `main=1ec4d1211fb1b975c444233c4553e694`, `subsdk1=7e9f31f59e001cf5d9b546ffb233f480`, `sdk=2bf3519216f5b9d3e8ce26863c2e98b6`.

## Profile

- **Memory**: NPDM declares zero system resource memory (`sys_resource 0x0`) and requests a 3.14 GiB heap (`app_pool 0xCD500000`, `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`); these values are from the survey and have not been trimmed by a heap-cap test.
- **Shaders**: `540` shaders total (`pixel 397`, `vertex 143`; `main 496`, `data 44` from `/Data/Shaders/Shader.dat#sh_tacos.pac` via `bl_shader_archive`; `286` variation pairs). `depth_mode zero`.

## Open

- Turnip `27.0.0-R2` has not been tested (tested with `PurpleVK 26.3.0-devel` and Qualcomm system driver).
- A 10-minute sustained gameplay run and frame-rate cap / game-speed measurements have not been recorded yet.
- First-launch prewarm seed (`vk_prewarm.bin`) is not built yet.
