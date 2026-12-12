# Rune Factory: Guardians of Azuma (`01003AF0200B0000`)

## Status

Draft profile for Peanuts Android. Prepare and gameplay are not yet verified in Peanuts. The profile does not override the game's frame rate.

## Tested on

No Peanuts device runs yet.

- [nxnative Mac port](https://github.com/seedds/nxnative/tree/main/dm/games/01003AF0200B0000): compiled 21,434 shaders and reached the opening cutscene after character creation.
- [nx2android experimental port by rospec14](https://github.com/shirai91/nx2android/pull/561): reached the first house and Spring Village on an AYN Odin 2 with Turnip. The tester reported 30 FPS in Spring Village in Handheld mode. The opening movie did not display. These results are not Peanuts test results.

## Builds

Switch 1 base game with update **1.1.4** (`v589824`). The registered main build ID is `a91a871f86de1a9355dd19f61c7ba74a`. This build uses Unreal Engine 5.4.4 and Nintendo SDK 18.3.1. `subsdk0` supplies NintendoSDK_movie.

## Open

- Verify shader preparation and check for render errors on an AYN Thor.
- Verify name entry, opening movie playback, and player control in Spring Village. Check combat, save reload, and audio.
- Measure frame time, game speed, and peak memory. Record the smoke route and collect the test logs and pipeline keys.
