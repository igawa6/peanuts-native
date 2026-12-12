# Apollo Justice: Ace Attorney Trilogy (`010020D01B890000`)

Update 1.0.1 (`v65536`) over the base game, Nintendo SDK 15.3.2, RE Engine on NVN. The profile is adapted from [nxnative](https://github.com/seedds/nxnative/tree/924c55ab992f435b337d79b06f4272b6b472cb35/dm/games/010020D01B890000).

## Status

**Provisional.** The game reached the Chinese menus and the opening of the first Apollo Justice case at about 30 game frames per second. The tested Android profile keeps the original Switch frame pacing.

The current-dev test APK at `b8b19844afb8` and a freshly built Windows pack reached interactive dialogue in the first case from an empty test save on Mesa Turnip v27.0.0-20261211 (git-8a34e9a029). Late runtime samples were 29.5–30.4 game FPS (33.3–33.9 ms). The Android boot route targets 600 frames by 30 seconds, based on the initial no-input portion of that run. Game process PSS sampled in dialogue was about 2230 MiB.

## Tested on

- Retroid Pocket 6, Snapdragon 8 Gen 2 (Adreno 740).
- Turnip T31v2 (PurpleVK 27.0.0-devel, git-4679de8e41).
- Peanut Usagi development APK and a Windows-built Android pack. The device run predates the rebase to Peanuts Native `dev`.

## Builds

See [game.tsv](game.tsv) for the module build IDs. The device logged main build `f1a7e0db6b0ec65f73d6cddfeb50e920` for update 1.0.1.

## Graphics and memory

The Android host initially failed at the boot heap allocation. The rewritten modules occupied 0xb980000 bytes, so the profile uses mem_used=0xbd98000, including 4 MiB of headroom. The RE Engine SDF split provides the shader metadata. The runtime still logged a RED diagnostic for unsupported virtual-pool aliasing; it reached the opening in that session.

The nxnative macOS profile can patch the engine to 60 FPS. This Android profile leaves that patch out.

The current PC full split found 9,717 unique shader stages. The full run took 16.72 s and the Fast Prepare targeted run took 20.16 s on Windows. Their shader map, facts, shader pairs and PSO pairs matched byte for byte. The timings were taken with other builds running and do not establish a speedup.

## Open

- Vulkan compilation accepted 9,687 of 9,717 shaders. It rejected 30 vertex shaders with an SPIR-V OpLoad pointer/result-type mismatch. No corresponding shader-library miss was seen during the opening, and the scenes affected by the omissions remain unverified.

- Later gameplay, the current-dev Qualcomm driver run, and replay through the automated device harness remain open. The test used the existing baseline 0 renderer defaults.
