# Porting a game to Linux/arm64

Bringing up a new game on the Linux host uses the same three-stage flow as the
Android bring-up, with Linux-specific notes at each stage.

## Stage 1 — Selftest (Vulkan bringup)

Build and run `selftest_launcher` to confirm the NVN → Vulkan replay opens a
Wayland window and survives `NXHOST_VK_SELFTEST` frames without a crash or Vulkan
validation error:

```bash
cmake --build build/linux --target selftest_launcher
NXHOST_VK_SELFTEST=600 ./build/linux/selftest_launcher
```

A clean selftest means the graphics stack is wired up correctly for this host.

## Stage 2 — Patcher

Patch the game's NSO code modules for the Linux target:

```bash
python3 dm/tools/patch_nso.py --target linux --game <title-id> <dump-dir>
```

This writes `*.patched.bin` and `*.fixups.tsv` into the pack directory.  The
`--target linux` flag selects the Linux relocation rules (ELF ABI, no Android JNI
thunks).  If `--target linux` is not yet wired for a game, start with `--target android`
and check which Android-only fixups fail — they point to what needs a Linux variant.

## Stage 3 — Full game launcher (`dmhost-linux`)

Rebuild with the game's profile and run:

```bash
cmake --build build/linux --target dmhost-linux
./build/linux/dmhost-linux /path/to/pack-dir
```

Bring-up follows the same log-driven loop as Android: watch for `[RED]` lines,
consult [docs/agents/symptoms.md](../docs/agents/symptoms.md) for the matching
symptom entry, and iterate.

## Linux-specific differences from Android

- **No JNI.** There is no Java launcher; `dmhost_main.c` replaces
  `android/host/nxlaunch.c` / `NativeActivity`.
- **SDL2 input** replaces Android `InputEvent`.  GameController and sensor events
  (`SDL_CONTROLLERSENSORUPDATE`) are delivered to `nxhost_input_button` /
  `nxhost_input_motion`.
- **PipeWire audio** replaces `AAudio`.  Output is via `front_linux.c`.
- **Movie decode** uses openh264 (AVC) and libavcodec (AAC) instead of
  MediaCodec.  NEON decoder assembly is excluded from the vendored openh264 subset;
  the C++ fallback is used instead.
- **No touch input.**  Games that require touch will need a stub or a future
  SDL2 touch event path.
- **No DRM/KMS path.** The host uses Wayland exclusively; X11 fallback via
  `SDL_VIDEODRIVER=x11` may work but is untested.
