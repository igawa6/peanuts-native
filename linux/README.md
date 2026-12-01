# Linux/arm64 host

This fork adds a native **Linux/arm64** host to Peanuts Native: the game's own ARM64
code runs directly on the CPU, NVN is replayed on Vulkan, and the host presents via
Wayland (SDL2 window). No Android is involved.

## What works

| Feature | Status |
|---|---|
| Vulkan rendering (NVN → Vulkan replay) | ✅ |
| Wayland presentation (SDL2) | ✅ |
| GameController input (SDL2) | ✅ |
| Rumble / haptics | ✅ |
| Motion / six-axis (SDL2 `SDL_CONTROLLERSENSORUPDATE`) | ✅ |
| Controller shake gesture (`DM_SHAKE_G`) | ✅ |
| PipeWire audio output | ✅ |
| H.264/AVC movie decode (openh264 v2.4.1, SW only — NEON asm excluded) | ✅ |
| AAC movie audio decode (libavcodec) | ✅ |
| VP8/VP9 decode (libvpx) | ✅ |
| AV1 decode (dav1d) | ✅ |
| Software keyboard applet (Steam OSK / physical keyboard) | ✅ |
| Saves (atomic swap, crash recovery) | ✅ |
| Cheats (data-write) | ✅ |
| **Frame rate cap** (`DM_FPS_TARGET`) | ✅ — engine-write cap at correct speed; covers BotW/TotK/Octopath/NieR/UE/Frostbite and other supported engines |
| **Generic sleep-limiter** (`DM_FPS_LIMIT`) | ✅ — env-only; paces any real-time-stepped game; ⚠️ causes slow motion on frame-counting games |
| **Touch input** | ❌ not yet — stub only; games that require touch won't work |
| **On-screen keyboard without Steam or a physical keyboard** | ❌ not yet — `SDL_StartTextInput` has nothing to show in a bare Wayland session; needed for controller-only use |
| **Code cheats** | ❌ not yet — `plat_mem_alias` is stubbed; only data-write cheats work |
| **DLC** | ❌ not yet wired into the Linux path |
| Dynamic resolution (DRS) | ❌ not yet |
| iOS/Metal path | not applicable |

Detailed parity status and the work order are in [PARITY.md](PARITY.md).

Tested on the AYN Odin 3 (Dimensity 8300 — Cortex-A720 / A520, arm64 Linux, Armada OS).

## Prerequisites

An arm64 Linux system with glibc (native or inside a [Distrobox](https://distrobox.it/)
container) and the following packages:

| Package | Debian/Ubuntu name | Arch name |
|---|---|---|
| CMake ≥ 3.22 | `cmake` | `cmake` |
| Ninja | `ninja-build` | `ninja` |
| Python 3 | `python3` | `python` |
| Wayland client | `libwayland-dev` | `wayland` |
| PipeWire | `libpipewire-0.3-dev` | `pipewire` |
| FFmpeg (libavcodec + libavutil) | `libavcodec-dev libavutil-dev` | `ffmpeg` |
| SDL2 | `libsdl2-dev` | `sdl2` |
| pkg-config | `pkg-config` | `pkgconf` |

On Arch / Armbian / Armada OS:
```
sudo pacman -S cmake ninja python wayland pipewire ffmpeg sdl2 pkgconf
```

On Debian/Ubuntu:
```
sudo apt install cmake ninja-build python3 libwayland-dev libpipewire-0.3-dev \
    libavcodec-dev libavutil-dev libsdl2-dev pkg-config
```

## Building

Configure and build from the repository root:

```bash
cmake -S linux/host -B build/linux -G Ninja -DCMAKE_BUILD_TYPE=RelWithDebInfo
cmake --build build/linux --target dmhost-linux
```

The selftest target (Vulkan bringup only, no game required) is built the same way:

```bash
cmake --build build/linux --target selftest_launcher
```

## Running the selftest

Runs `NXHOST_VK_SELFTEST` frames through the NVN → Vulkan replay and exits. Useful
to verify Vulkan setup without a game pack:

```bash
NXHOST_VK_SELFTEST=600 ./build/linux/selftest_launcher
```

## Controller hotkeys

| Combo | Action |
|---|---|
| L3 + R3 | Toggle docked / handheld mode (1080p ↔ 720p). A toast notification confirms the new mode. |
| Select + Start | Quit (EmuDeck standard) |

## Running a game

A game pack must be built first (see the patcher: `dm/tools/patch_nso.py --target linux`).
The pack directory must contain `*.patched.bin`, `*.fixups.tsv`, `pack.tsv`, `game.tsv`
and `shaders/v-<chain>/dmsh_vk.lib`.

```bash
./build/linux/dmhost-linux /path/to/pack-dir
```

Useful environment variables:

| Variable | Effect |
|---|---|
| `DM_ROMFS=<dir>` | Override RomFS root |
| `DM_SAVE=<dir>` | Save folder |
| `DM_TEMP=<dir>` | Temp folder |
| `DM_PROFILE_PATH=<file>` | Runtime profile path (defaults to `./profile.bin`) |
| `DM_FPS_TARGET=<n>` | Frame rate cap written into the game's own limiter (0 = game's own; 15/20/30/40/45/60). **Correct speed.** Only effective for games whose engine is known (see [Frame rate](#frame-rate)). |
| `DM_FPS_LIMIT=<n>` | Generic sleep-limiter — caps the game thread to N fps regardless of engine. **⚠️ Causes slow motion on frame-counting games** (use `DM_FPS_TARGET` instead when available). |
| `DM_SHAKE_G=<float>` | Shake gesture threshold in g (default 1.5) |
| `DM_MOTION=0` | Disable motion input |
| `DM_VK_DRIVER=<path>` | Override Vulkan ICD (e.g. a custom Turnip build) |

## Frame rate

Many games run uncapped (and hot) on Linux by default. For games whose engine is known,
`DM_FPS_TARGET` writes the game's **own** frame limiter so it natively targets the
chosen rate **at the correct speed** — no slowdown.

```bash
DM_FPS_TARGET=30 DM_SAVE=~/saves/botw ./build/linux/dmhost-linux /path/to/botw-pack
```

Games that benefit from `DM_FPS_TARGET=30`:

- Breath of the Wild, Tears of the Kingdom, Octopath Traveler I / II
- NieR:Automata, Monster Hunter Rise
- Unreal Engine titles (most JRPGs, Pokémon Brilliant Diamond / Shining Pearl, etc.)
- Frostbite games (EA SPORTS FC 27)
- Mario Kart World, Persona 5 Royal

For a game with no known engine row, `DM_FPS_LIMIT=30` imposes a sleep-based cap — but
it will cause **slow motion** on frame-counting games, so only use it if you know the
game steps by real time (e.g. most 2D action games). Check `[nvn] present cap` in the
log to confirm the cap was applied.

The phone-specific GPU clock-trap avoidance (DKB patience/retry, sead decouple) is
Android-only and intentionally not ported; it is not needed on the Odin 3.

## Porting guide

See [PORTING.md](PORTING.md) for the Stage 1 / Stage 2 / Stage 3 breakdown used when
bringing up new games.
