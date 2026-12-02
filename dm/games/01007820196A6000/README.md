# Red Dead Redemption (`01007820196A6000`)

Update v458752, SDK 15.3.2 (`nnSdk-15_3_2`, `NintendoSDK_NVN-15_3_2`), NVN. Rockstar's RAGE with the Switch port's own layer. Modules `main` and `sdk`. The update package holds the whole game: its ExeFS and the complete RomFS (138 files, 11.24 GB), so the base game's files are not read.

## Status

Profile from the NSP script's survey plus the shader tables below. Device results: see [Tested on](#tested-on).

## Tested on

Not yet run on a device.

## Builds

| version | main build ID | sdk build ID |
|---|---|---|
| v458752 | `37531419da7654ec3f5b586693f7f331` | `8618895246b420329b77746b960a66ab` |

## Files and shaders

- RomFS: 134 RAGE `RPF6` archives (`.rpf`), two Bink movies (`.bk2`) and the `.pkdswitch` / `.pkiswitch` pair. An `RPF6` archive's table of contents and name table are encrypted; its members are plain zstd frames.
- Shaders are `rgxd` effect files: each program is a GLSLC output record `{0x19866891, code size, control size, code, control}`. `shaders.rpf` holds 131 effects with 3,413 programs (2,089 vertex, 1,324 pixel), all unique. `main` embeds 20 more effects with 168 programs (44 vertex, 124 pixel), which the existing `main` readers already take.
- `shader_split.py` reads `RPF6` archives by their zstd members whose first bytes are `rgxd` (`rpf6_shaders`), so no key is needed.
- `d11extra/langselect.pkdswitch` is the language screen shown before the boot, the game's first frame. It is a pack of 165 zlib members (fonts, texts) with a 12-byte header; its `.pkiswitch` indexes the same offsets. Two members are whole GLSLC outputs, a vertex and a pixel shader built by another GLSLC version than `shaders.rpf` (control +0x790 = 0x14, not 0x1f). `main` loads them as they are (no patching before `nvnProgramSetShaders`). `shader_split.py` reads them with `pkd_shaders`. Without them the first screen stays black: two `not in the shader library` lines at frame 1.
- 3,583 shaders in all (2,134 vertex, 1,449 pixel); no compute shaders.
- Vertex / pixel pairs: the effects' technique tables are not parsed, so `shader_pairs.tsv` holds only the 45 single-stage covers the split adds for `main`'s and the language screen's vertex shaders.

## Open

- Memory keys are the survey's guess (`mem_reserve 0xb0000000`, `app_pool 0xCD500000`, `sys_resource 0x0`): `main` has 1,207 MB of bss.
- The display version string is not in the dump (no control data); read it in game.
