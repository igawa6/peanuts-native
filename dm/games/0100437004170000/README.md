<!-- PEANUTS: Peanuts-only profile, provisional -->
# Portal Knights (`0100437004170000`)

Switch update `v524288`, SDK 9.3.1. The update holds the whole game, so a `.nup` of the update is complete (3.9 GB with the Emoji Box add-on, `0100437004171005`). Keen Games' own engine on NVN: the RomFS is two containers, `gamebuild/core_game.kfc_data` (4.0 GB) and `gamebuild/core_game_small.kfc_data` (57 MB), each with a `.kfc_dir` index, and one shader package. Modules `main` and `sdk`. `main` links Nintendo's NEX 4.6.3 and Pia 5.25.0 online libraries and imports `nn::ldn` (local wireless).

## Status

Provisional. The game starts and plays on an AYN Thor (Adreno 740, Turnip): from the title through the menus into the first island (Squire's Knoll) and about a quarter of an hour of play there, at the game's own 30 fps. One Turnip build only; no soak and no Qualcomm driver run yet (Open).

Four things stood in the way of the first run, each fixed in the engine and none of them a profile row:

- **The split found no shader.** The shaders are in Keen Games' shader package, a zip in the RomFS and a second one in `main` ([Shaders](#shaders); [shaders.md](../../peanuts-docs/reference/shaders.md#keen-games-shader-package-in-the-romfs-and-in-main)).
- **Prepare stopped at the shaders step.** 24 vertex shaders are in two parts (VertexA + VertexB), 12 of them with two pages of VertexA constants before VertexB; `dmsh_build.py` `vertex_ab` took one page only ([shaders.md](../../peanuts-docs/reference/shaders.md#a-two-part-vertex-shader-with-two-pages-of-constants-before-vertexb)).
- **A fault at 0 three seconds in** (`sdk+0x22fd44`). `main` calls `nn::codec::HardwareOpusDecoder::Finalize` by name, not through the vtable, and the sdk's own went through the hwopus session a console keeps in the decoder. `hle_codec.c` ends the host's software decoder instead ([audio.md](../../peanuts-docs/reference/audio.md#hardwareopusdecoderfinalize-called-by-name)).
- **`nnMain` returned under a second after its start.** The game makes its shop provider (`CommerceProviderNx`, `main+0x2d66d8`) among its start-up steps and takes an accessor that does not initialize as the step's failure, then undoes every step. The host's `ShopServiceAccessor::Initialize` now succeeds with no session, as on a console that is offline; its requests still fail ([services.md](../../peanuts-docs/reference/services.md#a-shop-service-accessor-that-does-not-initialize-ends-the-game)).

## Tested on

AYN Thor (QCS8550, Adreno 740, 15 GiB RAM, Android 13), Turnip T30 (26.3.0, Vulkan 1.4.359), on battery, default settings, the pack prepared on the device from a `.nup` of update `v524288`.

| Run | Build | Result |
|---|---|---|
| `smoke.tsv` with `device_smoke.py`, five runs of 110 s | `dev` with the four engine changes and this profile | every run reaches the island by 65 s; 30.0 fps in the window, frame time p50 33.3 ms, p95 34.2 to 34.4 ms; no `[RED]` line, every shader in the library, no crash or hang |
| Play from the title into the island, 15.7 minutes | my own branch (0.2.1 with the same four changes; the shop change as a per-game switch then) | 28,184 frames on screen, 7 dropped; 30.0 fps median, frame time p50 33.4 ms, p95 34.2 ms; GPU busy p50 4.9 ms; memory footprint peak 1,446 MiB, GPU memory peak 1,007 MiB; no thermal throttling, no crash |

The play run was not from a fresh cache, and three shaders were missing in it (`copy` and `copy_depth`, before `ksp_main`); the smoke runs have them. In the play run's log the Opus decoder counts 3,327 of the first 8,000 packets as failed (`codec: Opus packets 8000: … failed 3327`); what those packets are is not looked into, and sound was not judged by ear (Open).

## Builds

| Version | Display | `main` build ID |
|---|---|---|
| `v524288` | 1.7.2 | `d59d81c06f923846e33a427f487642d1` |

## Shaders

The shaders are in `shader_package/portal_knights.nvn.ksp`, a zip of 2,519 members named `<material>_<options>.vso.nvn`, `.fso.nvn` and `.cso.nvn` (291 vertex, 2,223 pixel, 5 compute). A member is `u32 code area length, u32 control length`, then the code area, then the control section (0x880 bytes), and nothing else (`shader_split.py` `ksp_shader`). The five compute shaders (`light_x_neg.cs` and four more, thread group 32 x 32 x 1) have a code area with no header.

The renderer's own shaders are not in that package: `main` holds a second zip of 13 members in the same form (`main+0xd16860`, 5,215 bytes: `clear`, `copy`, `copy_depth`, `fxaa` and `immediate`), which `ksp_main` reads. The first run had no reader for it, and the host named three shaders missing when a world loaded (`[RED] vk: shader b92e69bc2c0d8390 … is not in the shader library`, with `ffce799a4ecce0e3` and `64e1a032f9543213`): the `copy` and `copy_depth` programs, saved with `DM_NVN_SHDUMP` and matched to the members byte for byte.

The split from the `.nup` finds 2,301 different shaders (2,025 pixel, 271 vertex, 5 compute): 2,290 from the package, whose other 229 members repeat one of them, and 11 from `main` (`copy.vso` and `copy_depth.vso` are one shader, as are `fxaa_0.fso` and `fxaa_1.fso`). Every member is one stage, so the vertex shaders are paired as single-stage programs: 271 with a cover of 2 pixel shaders, 542 pairs.

## Memory

From the survey, not measured: `main` sets a heap (no system resource in the NPDM), a 4 GB block with a 256 MB alias region and a 39-bit address space.

## Open

- A 30-minute soak from a fresh cache with memory samples, and a second driver (another Turnip build, Qualcomm's own).
- The Opus packets the decoder counts as failed, and sound judged by ear through a longer session.
- What the game shows where it asks the shop (the add-on's page): its requests fail.
- The memory rows are the survey's guesses.
- SDK 9.3.1: the NVN object sizes and service layouts of this SDK on the host.
- Online and local wireless (NEX, Pia, `nn::ldn`): what the game does when they do not answer.
- No prewarm seed yet.
