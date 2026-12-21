# Super Mario 64 in Super Mario 3D All-Stars (`010049900F546001`)

<!-- games table row: sdk=10.8.1 | engine=Nintendo's N64 layer (recompiled MIPS on nn::jit) | graphics=Vulkan -->

Program 1 of Super Mario 3D All-Stars (`010049900F546000`), update 1.1.4 (v393216). Nintendo's N64 layer keeps the
N64's MIPS code as an arm64 NRO the game loads with `nn::ro` (`rom/Stardust_JP/05_UNSMJ3.002.nro`), and compiles
the blocks that NRO lacks with `nro/EmuSystemJITPlugin.nro` through `nn::jit`. It draws with its own Vulkan: the
RomFS holds SPIR-V shaders (`shader_vulkan_vert.spv`, `shader_vulkan_frag.spv`, `shader_p1_vert.spv`,
`shader_p1_frag.spv`) and `Pipeline.cache`, and `main` imports 95 `vk*` procedures.

## Status

Boots, plays and returns to the collection on an AYN Thor with Turnip. The collection tile starts program 1 with the
real 16-byte parameter; the host's `nn::jit` service loads the game's own `EmuSystemJITPlugin.nro` alone, the generated
code covers command 3 (14,216,420 bytes), and the N64 layer draws with Vulkan. The intro reaches Peach's letter, the
castle grounds and the castle interior with input at 30 fps. Minus opens the collection pause page from the pack's
`html/html1` tree; `Return to title selection` writes the save, the NROs unload, and the collection's title selection
comes back.

The system driver returns `vkCmdPushDescriptorSetKHR` but faults inside `qglinternal::vkCmdPipelineBarrier` during the
intro. Turnip draws the same frames; the profile recommends Turnip on the system driver (`recommend driver.id=8 driver=18`). The engine changes it needs are the host's `nn::jit` service,
`VK_KHR_push_descriptor` on the guest device, and the descriptor pool and free handling below, which land before this
profile.

## Tested on

The repository's profile tools and a program pack built from the user's own 1.1.4 unified `.nup` on 2026-12-20:
`check-profiles.sh` OK and `gen_runtime_profile.py check-all` OK (286 profiles), and
`scripts/pack_android.py --program 1` wrote a 21.6 MiB pack with `program 1`, `application 010049900F546000`, both
build rows, and the guest Vulkan path selected by the profile itself (no NVN shader library). The NRR-registered
NROs collected are the game NRO and the JIT plugin (below). The unified `.nup` carries program 1's `html/html1` tree when it is made
with the current importer, and `pack_dump.py` copies the selected package's exact tree into the pack. A `.nup` made
before importer HtmlDocument support has no tree, so make it again from the user's own source. The app builds with
`-PnxGames=010049900F546000,010049900F546001` and its `NX_PROFILES` carries the `010049900F546001` row with
`vulkan:e96321640d68646035496a0a1f082422` and no shader library. Both Python suites report the same result before
and after this profile: `packer/tests` 8 failures and 184 errors, `tests/` 7 failures and 5 errors, with every
failure line identical on the base branch.

On an AYN Thor (2026-12-21) through the collection menu with Turnip 27.0.0-T31v2-1.4.368 (log
`010049900F546001-20261220-214320.log`): Peach's letter, the castle grounds and the castle interior, moved with the
d-pad and A. `jit::GenerateCode` command 3 compiles 14,216,420 bytes in 48 ms at boot and command 4 blocks compile in
play. The run holds 29.6-29.7 fps over 2,612 frames (p50 33.38 ms, p95 34.38 ms, max 783.02 ms) with the sound
running and no crash. `guest vkGetDeviceProcAddr vkCmdPushDescriptorSetKHR -> driver`; the guest's pools are grown
(`maxSets 3 -> 48`, `4096 -> 65536`) and no allocation fails. Minus opens `launcher_pause_menu.htdocs` from
`packs/010049900F546001/html/html1/html-document`; Down three times reaches `Return to title selection`, the confirm
writes the save (`save commit #1`), two frees of sets the guest never allocated are dropped (`[RED] guest
vkFreeDescriptorSets ... not passed to the driver`), and the collection's title selection comes back. The system
driver (`driverID` 8, Vulkan 1.3.128) returns the push function but faults in
`qglinternal::vkCmdPipelineBarrier` during the intro.

## Builds

- 1.1.4 (v393216): `main=e96321640d68646035496a0a1f082422`, `sdk=a847ad19684f06ea3628f1a0671c07c8`.

## Open

File select with a fresh save, a course load and a save made in play; the system driver, which faults in
`qglinternal::vkCmdPipelineBarrier` during the intro; and the JIT, VI and direct-launch limits listed under
[Remaining issues](#remaining-issues). The smoke route has not been played by `scripts/device_smoke.py`: Play
starts program 1 directly, without the collection's 16-byte parameter, so it exits at boot until `launch_param`
is a profile key or Play supplies it.

## What it needs

| Setting | Where | Why |
|---|---|---|
| `modules main sdk` | [`game.tsv`](game.tsv) | `subsdk0` (NintendoSDK_Vulkan), `subsdk1` (NintendoSDK_OpenGL) and `subsdk2` (GLSLC) are not loaded: the 95 `vk*` imports `subsdk0` alone defines reach the phone's loader through `guest_vulkan`, and the host supplies the rest. `rtld` is replaced by the host |
| `guest_vulkan e96321640d68646035496a0a1f082422` | [`game.tsv`](game.tsv) | `main` draws with Vulkan and its shaders are SPIR-V files in the RomFS, so there is no NVN shader library |
| `recommend driver.id=8 driver=18` | [`game.tsv`](game.tsv) | on the measured system driver the intro faults in `qglinternal::vkCmdPipelineBarrier`; recommend an installed Turnip |
| `mem_reserve 0xe0000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | [`game.tsv`](game.tsv) | `main` sets a heap of at most the pool minus 64 MB minus about 520 MB of BSS (counted as used memory), which is a 2816 MB heap region with this reserve. These are nxnative's Mac measurements, marked `# guess` until a Thor run replaces them |
| `sys_resource 0` | [`game.tsv`](game.tsv) | the NPDM declares no system resource (META `+0x14`): `IsVirtualAddressMemoryEnabled` is false, as on Horizon |
| `nn::jit` service | host (engine change) | `main` imports `Initialize`, `Finalize`, `CreateJitEnvironment`, `DestroyJitEnvironment`, `GetJitEnvironmentInfo`, `GenerateCode` and `Control`; the host's `nn::jit` service loads the plugin NRO the game names into a two-view memfd and serves them |
| `VK_KHR_push_descriptor` on the guest device | host (engine change) | the N64 layer asks `vkGetDeviceProcAddr` for `vkCmdPushDescriptorSetKHR` and assumes Nintendo's driver always has it; `vka_guest.c` adds the extension to the guest device when the phone's driver lists it, and the game's own push path runs |
| guest descriptor pools and frees | host (engine change) | the N64 layer's 4096-set pool runs out about a minute into play, and at teardown it frees two sets it never allocated; `vka_guest.c` grows guest pools (`DM_VK_GUEST_POOL`, default 16) and forwards only frees of sets it allocated |
| `html/html1` in the pack | pack input | Minus opens the collection pause page from `html/html1/html-document/launcher_pause_menu.htdocs`; the current importer puts program 1's HtmlDocument tree in the `.nup`, and `pack_dump.py` copies that selected package's exact tree |
| 16-byte launch parameter, `lang8 f32:1.12 f32:2.24` | launcher | a run started outside the collection menu exits at boot without the launcher's language code and two volumes. `launch_param` is not a profile key yet; the launcher's direct-run encoding is separate work |

## Found on this game

- `main.npdm` is program ID `010049900F546001` with META flags `0x2c0007` (AArch64) and a 0 MB system resource.
- Modules `main` (`e96321640d68646035496a0a1f082422`, image and BSS `0x209e2000`), `sdk`
  (`a847ad19684f06ea3628f1a0671c07c8`), `rtld` and `subsdk0` to `subsdk2`. `main` imports 423 names: 7 `nn::jit`,
  95 `vk*`, 7 `nn::ro`, 7 `nn::vi`, 15 `nn::oe`, 17 `nn::hid`, 43 `nn::audio`, and the undefined `N64_Cpp_Block_*`
  entry points the game NRO provides.
- RomFS 44 files, 34,502,039 bytes, including `nro/05_UNSMJ3.002.nro` (6,369,280 bytes), `nro/EmuSystemJITPlugin.nro`
  (40,960), `nro/NROBuilder.nro`, `rom/Stardust_JP/` with its 8 MiB `01_UNSMJ3.002.bin`, two `.nrr` registrations,
  and the four SPIR-V shaders.
- The two `.nrr` files register exactly two NROs, which is what the pack collects: `04_UNSMJ3.002.nrr` registers the
  game NRO at `rom/Stardust_JP/05_UNSMJ3.002.nro` (SHA-256 `3ddb5822…`), and `EmuAppNX64.nrr` registers
  `nro/EmuSystemJITPlugin.nro` (SHA-256 `a8df431b…`). The other NRO files (`nro/05_UNSMJ3.002.nro`, a duplicate, and
  `nro/NROBuilder.nro`) are not registered, so the game never asks `nn::ro` for them.
- The same program has a working Mac/iOS profile in `seedds/nxnative` (`dm/games/010049900F546001/`), which measured
  the memory rows and reports the boot exit without the launch parameter. That profile's `pad_layout`, JIT image keys
  and `.metallib` are iOS/Mac-only and are not Android profile keys.

## Remaining issues

- The system driver (`driverID` 8, Vulkan 1.3.128) returns the push function but faults inside
  `qglinternal::vkCmdPipelineBarrier` (`+0xbb4`, a read at `0x790`) during the intro. Turnip draws the same frames.
  The profile recommends Turnip on the system driver.
- File select, a course load and a save made in play were not checked: the application save already held a file, so
  the run loaded it directly. The pause page's return and the application save were checked.
- The memory rows are still `# guess` (nxnative's Mac measurements); this run did not measure them. The default gates
  are not checked: the profile has no `baseline` row and keeps every old default until a run checks the new ones.
- The 95 `vk*` imports match `vka_guest.c`'s wrapped and direct sets by name; this run is the binding proof. Whether
  the N64 layer needs the VI-layer surface contract is not known.
- A direct run from the library needs the launcher's 16-byte parameter; the collection menu path supplies it.