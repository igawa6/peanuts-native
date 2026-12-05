# Teenage Mutant Ninja Turtles: Shredder's Revenge (`0100FE701475A000`)

Initial Android profile for update v589824. The executable uses MonoGame on NVN with SDK 13.3.2. The update's `subsdk0` supplies NintendoSDK movie APIs. Its `subsdk1` matches `sdk` byte for byte. The profile loads `main`, `subsdk0` and `sdk`.

## Shaders

The split found 88 unique shaders: 64 in `main` and 24 in `Content/Shaders`. The latter are [MonoGame MGFX effects](../../../docs/reference/shaders.md#mgfx-effects-in-monogame-xnb-files) in raw DEFLATE-wrapped XNB files.

## Tested on Android

Retroid Pocket G2, Android 15, Turnip T30 (PurpleVK 26.3.0-devel), update v589824 (title screen 1.0.0.342). The title and character selection run at about 60 fps. In Survival, Leonardo reached the Edo dimension, played for 30 seconds and reached the results screen. The game detected both add-ons. Co-op and the system driver still need a run.

## Offline startup and limitations

The startup heap request exceeded the application pool with the default reported used memory. The profile reports the Android modules' mapped size, rounded up to 154 MiB.

The game assumes an Epic Online Services platform exists at startup and when updating character selection's lobby state. The build-specific rewrite skips those online calls and makes the handle getter tolerate a null wrapper. Local play leaves Epic services unavailable.

The opening MP4 is black on Android because Vulkan replay skips NVN DrawTexture. Some starts also crash in the movie initialization path before the decoder starts. The title and gameplay were verified on a run that passed that path.
