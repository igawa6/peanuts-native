# Getting started on Linux/arm64

This guide walks through preparing and running a game on Linux/arm64 (for example the
AYN Odin 3 running Armada OS). There is no graphical launcher yet — everything is done
from the terminal. Back to the [guides](README.md).

## What you need

- An arm64 Linux system (glibc) with a Wayland compositor. Tested on Armada OS
  (Arch-based). X11 may work via `SDL_VIDEODRIVER=x11` but is untested.
- A Vulkan driver for your GPU (the Mali driver on the Odin 3 is included in Armada OS).
- Your own dump of a supported game, made from your own Switch console. The layout
  is the same as Android:
  ```
  Switch2/
    DonkeyKongBananza/
      base/program/0/        (exefs/, romfs/)
      updates/<version>/     (exefs/, romfs/)
  ```
- **Build dependencies** for the launcher (see [linux/README.md](../../linux/README.md)):
  Wayland, PipeWire, FFmpeg, SDL2, CMake ≥ 3.22, Ninja, Python 3.
- **Shader build dependencies** (see step 3): .NET 10, Python 3.14 or
  `backports.zstd`, `spirv-val`.

---

## 1. Build the launcher

From the repository root:

```bash
cmake -S linux/host -B build/linux -G Ninja -DCMAKE_BUILD_TYPE=RelWithDebInfo
cmake --build build/linux --target dmhost-linux
```

The binary is at `build/linux/dmhost-linux`.

---

## 2. Install the shader build tools

The shader translator runs as a .NET 10 program. The binary in the repository
(`dm/gfx/tools/dmsh_xlate_bin/dmsh_xlate`) is macOS-only; on Linux the `.dll` files
beside it are used instead via `dotnet`.

**Install .NET 10:**

```bash
# Arch / Armada OS
sudo pacman -S dotnet-runtime-10.0

# Debian / Ubuntu
sudo apt install dotnet-runtime-10.0
```

**Install Python 3.14** (or Python 3 with `backports.zstd`):

```bash
# Arch / Armada OS — Python 3.13 + backport
sudo pacman -S python python-pip
pip install backports.zstd

# Or use Python 3.14 from AUR / pyenv if available
```

**Install `spirv-val`** (from the Vulkan SDK or the `spirv-tools` package):

```bash
# Arch / Armada OS
sudo pacman -S spirv-tools

# Debian / Ubuntu
sudo apt install spirv-tools
```

---

## 3. Prepare the game (pack it)

The packing script rewrites the game's code for Linux and translates its shaders to
Vulkan SPIR-V. This is the slow step (10–60 minutes depending on the game and your
hardware). It only needs to be done once; re-runs are incremental.

```bash
python3 scripts/pack_android.py --target linux /path/to/Switch2/DonkeyKongBananza
```

The output goes to `<title ID>-work/linux-pack` next to the game folder by default.
To specify an output location:

```bash
python3 scripts/pack_android.py --target linux \
    /path/to/Switch2/DonkeyKongBananza \
    --out /path/to/Switch2/040074A01BF12000-work/linux-pack
```

If the script cannot find Python 3.14 or `backports.zstd` automatically, name it
explicitly:

```bash
python3 scripts/pack_android.py --target linux \
    /path/to/Switch2/DonkeyKongBananza \
    --shader-python python3
```

> **Note:** `--target linux` and `--target android` produce different packs (the code
> rewrite differs). Keep them in separate output folders if you use both.

---

## 4. Set up saves and RomFS

The launcher needs three directories:

| Path | Variable | Required | Notes |
|---|---|---|---|
| Game's RomFS | `DM_ROMFS` | No¹ | The `romfs/` folder from your dump |
| Save directory | `DM_SAVE` | **Yes** | A writable folder; will be created on first run |
| Temp directory | `DM_TEMP` | No² | Defaults inside the system temp path |

¹ Defaults to `romfs/` relative to the pack directory (which the launcher `chdir`s into).
  Set `DM_ROMFS` explicitly to point at your dump's RomFS.
² Defaults to a subdirectory of the pack directory when unset.

Create a save directory:

```bash
mkdir -p ~/saves/040074A01BF12000
```

You can keep different saves for different games in separate folders. Back up this
folder to protect your saves — there is no automatic backup yet.

---

## 5. Run the game

```bash
DM_ROMFS=/path/to/Switch2/DonkeyKongBananza/base/program/0/romfs \
DM_SAVE=~/saves/040074A01BF12000 \
./build/linux/dmhost-linux /path/to/Switch2/040074A01BF12000-work/linux-pack
```

The launcher opens a full-screen Wayland window and starts the game. Press **Start**
(or the equivalent button on your controller) to get past title screens.

**To quit:** close the window or press the controller's guide/home button (if wired to
`SDL_CONTROLLER_BUTTON_GUIDE`). The game is stopped cleanly.

---

## 6. Updates and DLC

To use a game update, pass the update's RomFS as `DM_ROMFS` and pack from the update
folder:

```bash
python3 scripts/pack_android.py --target linux \
    /path/to/Switch2/DonkeyKongBananza \
    --version <update version>
```

The packer picks the newest update automatically if `--version` is not given.

DLC is not yet wired into the Linux path.

---

## Useful environment variables

| Variable | Effect |
|---|---|
| `DM_ROMFS=<dir>` | The game's RomFS root |
| `DM_SAVE=<dir>` | Writable save folder (required) |
| `DM_TEMP=<dir>` | Writable temp folder |
| `DM_PROFILE_PATH=<file>` | Runtime profile (defaults to `profile.bin` in the pack) |
| `DM_SHAKE_G=<float>` | Shake gesture threshold in g (default 1.5; from controller IMU) |
| `DM_MOTION=0` | Disable all motion input |
| `DM_VK_DRIVER=<ICD path>` | Override the Vulkan ICD (e.g. a custom Mesa/Turnip build) |
| `SDL_VIDEODRIVER=x11` | Force X11 instead of Wayland |

| `DM_FPS_TARGET=<n>` | Frame rate cap written into the game's own limiter (0/15/20/30/40/45/60). Correct speed. See below. |
| `DM_FPS_LIMIT=<n>` | Generic sleep-limiter. ⚠️ Slow motion on frame-counting games — use `DM_FPS_TARGET` instead when possible. |

The full list of host variables is in [docs/env_switches.tsv](../env_switches.tsv).

---

## Frame rate / battery

Many games run uncapped (and hot) on the Odin 3 by default. For games with a known
engine, `DM_FPS_TARGET` writes the game's **own** frame limiter so it natively targets
the chosen rate **at the correct speed** — no slowdown, no frame-counting breakage.

```bash
# Lock Breath of the Wild or Tears of the Kingdom to 30 fps
DM_FPS_TARGET=30 DM_SAVE=~/saves/botw ./build/linux/dmhost-linux /path/to/botw-pack
```

**Games that respond to `DM_FPS_TARGET=30`** (saves battery / reduces heat on the Odin 3):

| Game | Notes |
|---|---|
| Breath of the Wild, Tears of the Kingdom | Native 30 fps target — correct speed, no physics issues |
| Octopath Traveler I / II | 30 fps their native rate |
| NieR:Automata, Monster Hunter Rise | Known engine rows |
| Most Unreal Engine titles | Found automatically; Pokémon BD/SP, most JRPGs |
| EA SPORTS FC 27 | Frostbite simulation rate also capped |
| Mario Kart World, Persona 5 Royal | Known engine rows |

For a game **not** in the table above, you can try `DM_FPS_LIMIT=30` as a sleep-based
fallback. It works for games that step their logic by wall-clock time (most 2D action
games, real-time RPGs) but causes **slow motion** on frame-counting games. Check the
log for `present cap 30 fps` to confirm it applied.

---

## Troubleshooting

**`[RED]` lines in the log** — these are the first place to look when something goes
wrong. Search [docs/agents/symptoms.md](../agents/symptoms.md) for the text.

**`DM_SAVE is not set`** — the launcher will abort without a save directory. Set
`DM_SAVE` to a writable folder (see step 4).

**Vulkan not found / `vkCreateInstance` failed** — check that your Vulkan driver is
installed and `vulkaninfo` works. Try `DM_VK_DRIVER=/path/to/libvulkan.so` to point
at a specific ICD.

**Black screen / no output after the window opens** — run the selftest first to
confirm the graphics stack works independently of the game:

```bash
NXHOST_VK_SELFTEST=600 ./build/linux/selftest_launcher
```

**Shader build fails / `dotnet` not found** — install the .NET 10 runtime (step 2).
On Armada OS: `sudo pacman -S dotnet-runtime-10.0`.

**Audio crackling or no sound** — PipeWire must be running. Check `pw-top` to confirm.
On Armada OS PipeWire starts with the user session automatically.

**Game does not reach its title screen** — the game's profile may not yet include
Linux-specific fixes. Check its note in `dm/games/<title ID>/README.md` and the
[experimental games list](experimental-games.md).
