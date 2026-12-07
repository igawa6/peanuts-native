# Vault Native

**An independent, experimental Android compatibility project focused on the Borderlands franchise, starting with Borderlands 2: Game of the Year Edition.**

[Latest builds](https://github.com/YotiinGPT/peanuts-native/releases) · [Development branch](https://github.com/YotiinGPT/peanuts-native/tree/bl2-native) · [Build status](https://github.com/YotiinGPT/peanuts-native/actions)

## Why this fork exists

We started this fork to bring Borderlands 2 (Nintendo Switch update 1.0.2) and its two add-on content packages to Android using the existing Peanuts Native infrastructure, rather than starting another compatibility layer from scratch. Our goal is to retain the original Peanuts library, on-device game preparation, automatic NUP creation, update/DLC management, controller support and graphics settings while developing game-specific compatibility and performance improvements.

Our initial test device is the POCO F7 (Snapdragon 8s Gen 4 / Adreno 825). Stable 30 FPS, good visual quality, a 1080p target and manageable memory usage and temperatures are development goals, not measured gameplay results.

## Technical foundations and acknowledgements

- [Peanuts Native](https://github.com/igawa6/peanuts-native) — igawa6 and all contributors: the immediate upstream fork, Android launcher, game library and on-device build/import pipeline.
- [Banana Native](https://git.eden-emu.dev/moceure/BananaNative) — moceure and contributors: the Android compatibility layer on which Peanuts Native is based.
- [nxnative](https://github.com/seedds/nxnative) — seedds and contributors: the underlying native ARM64 compatibility infrastructure, rewriting and graphics translation tools, and the original Borderlands 2 game profile used as our starting point.
- [Eden Duo](https://github.com/igawa6/eden-duo), [nx2android](https://github.com/shirai91/nx2android), and the Eden and lsfg-vk projects — acknowledged upstream contributions to companion support, compatibility fixes and frame generation. Additional upstream contributors and dependencies are acknowledged in the credits and license section below.
- [Gearbox Software](https://www.gearboxsoftware.com/) — the original developers of Borderlands 2 and creators of its world, characters and gameplay.
- [2K Games](https://2k.com/) and Take-Two Interactive — the original publisher and associated rights holders. See the [official Borderlands collection](https://store.2k.com/game/buy-borderlands-legendary-collection).

Our work builds upon these projects; it does not replace or claim authorship of their original contributions. Thank you to the developers and communities whose work makes this experiment possible.

## Current status

**Alpha — not yet confirmed playable on Android.** On-device NUP creation, executable preparation and shader discovery have been exercised. The test scan produced 57,486 unique shader keys, including add-on content, and the reference-table validation passed. Vulkan translation, runtime startup, gameplay and DLC functionality still require testing. See the [BL2 development profile](https://github.com/YotiinGPT/peanuts-native/tree/bl2-native/dm/games/010096F00FF22000) for details.

This is an unofficial, community-made compatibility project, not an official Android release or an endorsed product of Gearbox, 2K, Take-Two, Nintendo or the upstream projects. Borderlands and other trademarks remain the property of their respective owners. The project does not grant a license to the game. Users must supply their own lawfully obtained game files. No game executables, ROMs, firmware, keys or packaged game assets are supplied with our APK. The upstream license notices and third-party component licenses remain in effect.


## Supported game

| Game | Title ID | Target update | Android status |
|---|---|---|---|
| Borderlands 2: Game of the Year Edition | `010096F00FF22000` | 1.0.2 | Experimental; gameplay not yet validated |

Both add-on content packages are included in the development target, including Commander Lilith & the Fight for Sanctuary. The original application infrastructure is retained.

## Getting started

1. Download the experimental APK from this fork's [Releases](https://github.com/YotiinGPT/peanuts-native/releases).
2. Install the APK on a compatible Android device.
3. Select your own legally obtained Borderlands 2 game files, update 1.0.2 and add-on content in the library.
4. Use Build to prepare the local NUP, executable modules and Vulkan shaders. Keep the existing NUP for subsequent tests.
5. If preparation or launch fails, share the build or crash log through the repository's [Issues](https://github.com/YotiinGPT/peanuts-native/issues). Do not upload game binaries, keys, personal information or proprietary game assets.

Experimental builds may fail to prepare or launch. Installing a newer release with the same signing certificate and application ID is intended to preserve existing app data.

## Development roadmap

- [x] Register the Borderlands 2 game profile and import pipeline.
- [x] Prepare executable modules and create the local NUP.
- [x] Fix UE3 package reading and reduce peak shader-discovery memory.
- [x] Extract 57,486 unique shader keys and validate reference tables.
- [ ] Validate Vulkan shader translation and runtime initialization.
- [ ] Test the main menu, gameplay, audio, saves and DLC functionality.
- [ ] Measure and improve frame pacing, resolution, memory and thermal behavior on Android.

## Credits and license

All credit for the inherited engine, launcher, tooling and community contributions belongs to their original authors. The [complete original Peanuts Native contributor credits](https://github.com/igawa6/peanuts-native#credits-and-license) remain the authoritative record of upstream work. The [original upstream documentation](https://github.com/igawa6/peanuts-native) is available separately.

The Android APK is distributed under GPL-3.0-or-later as a combined work. Individual components retain their original licenses; see the [Android license notices](android/NOTICE.md), [MIT license](LICENSE), and [third-party notices](dm/third_party/README.md). Copyright and attribution notices in inherited source files remain intact.

Borderlands 2 belongs to its respective copyright and trademark holders. Special thanks to Gearbox Software and 2K for the original game.

