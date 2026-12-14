# Harvest Moon: The Winds of Anthos camera mod (`0100EAB0183F4000`)

**Camera Options** is one mod with its choices in the **Cheats** list. Add the folder with **Mods › Add mod**, turn the mod on, then turn on the switches you want; they work while you play.

- **Camera speed x1.5 to x5, in steps of 0.5:** how much faster the right stick turns the free camera. Turn on one.
- **Camera speed x10 experimental:** very fast, kept from my first test.
- **Remove camera glide:** the game lets the camera glide on after you release the stick (its own "afterglow" value in the camera settings). This switch removes the glide.

A switch you turn off returns the camera to the game's own behaviour.

For `main` build `a753e6cfc9a3a3d9b4fe564fb52e1fb2` only. The file holds code words at fixed places, nothing else of the game.

How it works: `cam.FreeCameraBehavior.RotateYawPitch` (`main+0x2edb9a0`) gets the stick times the frame time; a speed switch multiplies both, using the function's three padding words. The glide is a branch of `ExternalUpdate` taken while the stick is at rest (`main+0x2edb4a4`); the switch jumps past it.
