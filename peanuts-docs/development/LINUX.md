# Peanuts Native on aarch64 Linux (AppImage)

Experimental, community / best-effort. An aarch64 Linux build for ARM handhelds that run a desktop Linux with a Vulkan driver (developed on an AYN Odin 2 Pro,
Snapdragon 8 Gen 2, running SteamOS-style Ubuntu with Mesa's Turnip). It is Banana Native's Linux host (Banana Native 0.3.43's `linux/`) with Peanuts' host
code in it, and Banana Native's AppImage launcher under Peanuts' names. One AppImage runs every Switch 1 game that has a profile in
`games`, through one host (the generic host: the game's profile is loaded when it starts).

## What it does

- A game window: the games in `~/Games` (`.xci`, `.nsp`, `.xcz`, `.nsz` in any case, and `.nup`; also on removable media), and any game file chosen with
  **Add a game file…**; **Prepare** (once per game: the game's base, update and DLC files are imported into a `.nup`, then its pack is made on the device
  with the same packer the Android app uses), **Play**, **Options**, **Add to Steam** (for Game Mode). An update or DLC file added later goes in at the next
  **Prepare** (the `.nup` is made again); a title with only update or DLC files says that its base game is missing. **Stop preparing** ends the whole job.
- `.nsp` / `.xci` need **your own** `prod.keys`: choose the file in the window (**Choose prod.keys…**), or set `NX_KEYS`, or put it at `~/.switch/prod.keys`.
  Nothing in the AppImage or this repository searches for, downloads or ships keys; the window asks you to choose your own file.
- **Firmware…** (the window's header): the console's shared fonts, read from **your own** firmware (a `.zip`, or a folder of its `.nca` files) with your
  keys into `~/.local/share/peanutsnative/fonts`, as the Android app's Settings › Library › Firmware. Games get them from there (`DM_FONT_DIR`), else the
  stand-in font (Noto Sans), on which a game that needs a character it lacks stops at launch (The Legend of Zelda: Echoes of Wisdom). Nothing ships or
  downloads firmware. By hand: `nximport_cli --keys prod.keys fonts <firmware .zip or folder> <folder>` (in the AppImage's `usr/bin`), then `DM_FONT_DIR=<folder>`.
- Settings for every game in `~/.config/peanutsnative/settings.env`, for one game in `<title ID>.env` beside it; for example the game's language,
  `DM_LANG=es` (a console language code: `ja`, `en-US`, `en-GB`, `fr`, `de`, `it`, `es`, `es-419`, `pt-BR`, `ko`, `zh-Hans` and the others of
  `peanuts-docs/reference/env_switches.tsv`).
- Its own folders, so it sits beside a Banana Native AppImage without sharing anything (the shader chains differ, so packs do not carry over):
  `~/Games/PeanutsNative/` (the `.nup` files and `packs/`), `~/.local/share/peanutsnative/` (saves, logs, the pack tools), `~/.config/peanutsnative/` (settings).
- Only Switch 1 titles are listed.
- The second-screen companion on a handheld whose compositor leases its second panel: the AYN Thor in Armada's Game Mode, where gamescope shows the
  game on the top panel and leases the bottom one. When the game's companion package is loaded, the host leases that panel, shows the companion page on
  it (fitted and centred, as the Android app's page) and reads its touchscreen (`linux/host/companion_panel.c`). Packages go unpacked in
  `~/Games/PeanutsNative/packs/peanuts/<package>/` (the folder holding `dualscreen/manifest.json`), the folder the host looks in beside the packs. A title
  without a package, and a system that leases nothing (one screen, a desktop session), keep one window. `PEANUTS_DRM_LEASE=0` in the settings turns it
  off, `PEANUTS_DRM_LEASE=<connector>` picks a panel (`DSI-1`), `PEANUTS_DRM_LEASE_TOUCH=<evdev device name>` its touchscreen (`bottom_touchscreen`).

Not on Linux: online play (`engine/peanuts/net` is not built), the companion on a second display the compositor shows as a window (a desktop session), shaders
built while playing, code-mod builds, and OpenGL drawn through EGL (Android forwards it to the phone's GL, `vka_gl.c`: NARUTO X BORUTO Ultimate Ninja STORM CONNECTIONS' UI).

## Build

On an x86_64 or arm64 Linux machine with Docker:

```sh
linux/peanuts/build-appimage.sh            # → linux/build/appimage/PeanutsNative-<version>-aarch64.AppImage
```

It cross-builds the generic host (`linux/build.sh generic`) and the importer (`engine/peanuts/import`) in the image of `linux/Dockerfile`, puts every Switch 1
profile in (`linux/peanuts/pn_appdir.sh`) and stages the launcher from `linux/appimage/` under Peanuts' names. Prepare on the device downloads the
source of the AppImage's commit from `NX_SOURCE_URL` (default: this repository on GitHub), so build AppImages you give to others from a pushed commit.
A host with one title compiled in: `linux/peanuts/build-appimage.sh <title ID> ...`.

## On the device

Needs `spirv-val` (SPIRV-Tools), `curl`, `git`, Python 3.12+ (3.14 builds the shader library without backports), and for the window PyQt6 (else zenity) with,
on X11 (and Steam's Game Mode, which runs under Xwayland), Qt's xcb cursor library: `libxcb-cursor0` (Debian/Ubuntu), `xcb-util-cursor` (Fedora, Arch).
`.nsp` / `.xci` import and the keys choice are in the PyQt6 window only; the zenity picker prepares `.nup` files. A system without them: Debian/Ubuntu
`sudo apt install spirv-tools python3-pyqt6`; Fedora and Fedora-based images `sudo dnf install spirv-tools python3-pyqt6` (an image-based one, without a
package install: `python3 -m ensurepip --user && python3 -m pip install --user PyQt6`, and `spirv-val` from the `spirv-tools` package matching the system's
`spirv-tools-libs`, in `~/.local/bin`). The system's Vulkan loader is opened as `libvulkan.so.1`, so no Vulkan -dev package is needed.
Games with Oodle-compressed files (Unreal Engine and some others, for example EA SPORTS FC 27) need, for their first Prepare, a C++ compiler and `patch`
on the device: Peanuts' builder compiles its Oodle decoder there (`unoodle`, `third_party/ooz`; for Unreal games also a C compiler and Python's
headers), as on any desktop. Without them those games stop with "Oodle- or LZ5-compressed game files". A C compiler also makes Yaz0 decoding faster.
Run the AppImage, choose your keys, Prepare a game (the first Prepare also downloads the pack tools, about 10 minutes; a game's shaders take 10-40 minutes),
then Play or Add to Steam. Game Mode is the tested way to play. The Odin-specific notes of Banana Native's `linux/README.md` apply (TDP, no swap, the memory guard).

## Pinned downloads

The tools the AppImage build and Prepare's tool setup download are fixed versions, checked against a hash written in the repository before they run. A
file that does not match is not used: the build or the tool setup stops with a `[RED]` line.

- The AppImage build (`linux/appimage/build-appimage.sh`, build machine): appimagetool 1.9.1 (`appimagetool-x86_64.AppImage`) and type2-runtime
  20251108 (`runtime-aarch64`), sha256 from their GitHub releases, cached as `linux/build/appimage/tools/appimagetool-1.9.1` and
  `runtime-aarch64-20251108` and checked again before every use; fontTools 4.69.1 (for `nintendo_ext.ttf`) in `tools/pyenv-fonttools-4.69.1`,
  installed with `pip --require-hashes`.
- Prepare's tool setup on the device (`linux/tools/linux-pack.sh setup`, also run by the first Prepare): the Python packages of
  `linux/tools/pack-requirements.txt` (capstone, lz4, zbic; `pip --require-hashes --only-binary :all:`), pip 26.3.1's wheel when the system's Python has no
  `ensurepip` (sha256 from PyPI; no `get-pip.py`), and the .NET runtime 10.0.16 tarball for linux-arm64 / linux-x64 from builds.dotnet.microsoft.com
  (sha512 from Microsoft's `releases.json`; no `dotnet-install.sh`; glibc systems only). A `dotnet` folder an older setup already made with a 10.x runtime is
  kept as it is.

A game's large shader tables are not in the source Prepare downloads ([tables.md](tables.md)). `linux-pack.sh` gets the ones of the game it prepares with
`scripts/tables.py get --only <title ID>` and `git`, into `tables` in the packer's folder, and each file is checked against the blob id in `kits/tables`.
The first Prepare of a game therefore needs `git` and a network connection to github.com; the next one uses the files that are there.

To bump a pin: change the version and the hash together, taking the hash from the publisher (the GitHub release's sha256 digest; PyPI's
`https://pypi.org/pypi/<package>/<version>/json`, every aarch64 and x86_64 wheel for CPython 3.12-3.14; for .NET the `dotnet-runtime-linux-arm64.tar.gz`
and `-linux-x64.tar.gz` entries of `https://builds.dotnet.microsoft.com/dotnet/release-metadata/10.0/releases.json`), then download the file and check
that it gives the same hash. Not covered: the source tree Prepare downloads (`<NX_SOURCE_URL>/archive/<commit>.tar.gz`) is not checked against a hash; the
build's SDL3 source (by tag) and Docker base image (by tag) are not pinned by hash either.

## Tested

See the pull request that added this page for the exact builds, device and results.
