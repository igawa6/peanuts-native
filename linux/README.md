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
| **Frame rate cap / FPS limiter** | ❌ not yet — the entire pacing path is Android-only; games run uncapped, which affects battery and heat on the Odin 3 |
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
| `DM_SHAKE_G=<float>` | Shake gesture threshold in g (default 1.5) |
| `DM_MOTION=0` | Disable motion input |
| `DM_VK_DRIVER=<path>` | Override Vulkan ICD (e.g. a custom Turnip build) |

## Porting guide

See [PORTING.md](PORTING.md) for the Stage 1 / Stage 2 / Stage 3 breakdown used when
bringing up new games.
