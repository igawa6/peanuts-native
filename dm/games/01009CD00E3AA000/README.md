# Ben 10: Power Trip (`01009CD00E3AA000`)

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

The base game, SDK 9.3.1. Unity 2019.2.15f1 IL2CPP on NVN. The display version is not known (a dump has no control data; `?` in the `build` row).

## Status

- **Current:** plays on an Odin 2 Portal (Snapdragon 8 Gen 2, Android 13) on the Mesa Turnip driver (T30). I test it: it runs at 60 fps and is good.
- **Current:** the picture is drawn at 1024x600, so it is soft and has thin bars; the launcher's Display > Stretch removes the bars. The cause is open (below).
- **Not tested:** the system GPU driver; a long session; a Mac or iOS run.

## Builds

| Module | Build ID |
|---|---|
| `main` | `4777300ac368db4088a1ffdbd1c874ff` |
| `subsdk0` | `5a7ada8dd7447c10aa244944f64d0aff` |
| `sdk` | `ad3fdfbd62a5f4b082d385ffe420d440` |

## Shaders

- **Current:** `shader_split.py` finds 13,158 shaders. The player has no type trees, so this needs the Unity 2019.2 `Shader` layout in `unityfs.py` ([the reference entry](../../../docs/reference/shaders.md#unity-shader-layouts-written-out-for-players-without-bundles)).

## Memory

The survey's guess: `mem_reserve 0x140000000`, `mem_alias 0x118000000`.

## Render size (open)

The game starts with a 1280x720 crop (set from `main+0x1107864`) and then sets 1024x600 (from `main+0x11070dc`, Unity's resize handler, which reads the size from the screen manager object). Docked or handheld mode does not change it. Neither the data files nor the code hold that size as a constant. **Next:** find who gives the screen manager its size.

## Quality settings

`Data/globalgamemanagers` has three quality levels. Settings mods that raise draw distance, shadows, texture sharpness and MSAA in place work; MSAA makes wires look too reflective. The mods and their loader are not part of the repository.

## Open

- **Open:** the 1024x600 render size.
