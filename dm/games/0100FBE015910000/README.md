# The Legend of Heroes: Trails to Azure (`0100FBE015910000`)

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Western release (NIS America), update v393216 over the base game, SDK 22.2.8. Direct3D 11 through DXVK 1.9.1 (dxvk-native, linked into `main`) on Vulkan, as in [Trails from Zero](../01001920156C2000/README.md). Modules `main`, `subsdk2` (NintendoSDK_movie) and `sdk`.

## Status

Plays on Android on Turnip and on Qualcomm's own driver: boot, a movie, the opening, battles and saving, at 60 fps with sound and no crash.

| Run (AYN Thor, 2026-12-04) | Peanuts | Length by the frame-time lines | Frame time |
|---|---|---|---|
| Turnip | abd711af (0.1.11) plus the `vka_guest.c` change and this profile | 43,125 frames, about 12 minutes | p50 16.62, p95 18.88, longest 163.61 ms |
| System driver | the same | 17,682 frames, about 5 minutes | p50 16.62, p95 18.88, longest 2,576.30 ms (the run has a trip Home and back) |

The tester reports several battles on Turnip, and Home and back working; the system driver's log shows a Home and back. A movie decoded 331 packets into 331 frames on Turnip. Audio had 2 underruns on Turnip and 4 on the system driver.

## Tested on

- AYN Thor: Snapdragon 8 Gen 2 (Adreno 740), Android 13.
- Drivers: Turnip Gen8 V39-patched (Mesa 27.0.0-devel, git-2648b2059f, Vulkan 1.4) and the system driver (Qualcomm Adreno Vulkan Driver, build 69e13475cb).
- The Peanuts test app (`dev.nxnative.android.peanutstest`), pack built on Linux.

## Builds

| Module | Build ID |
|---|---|
| `main` | `c451a5adcc2ebb581d40c1bfc51ddfcd` |
| `subsdk2` (NintendoSDK_movie) | `f8d104d0506dd81b8ded236fe0f9e9f2` |
| `sdk` | `7c061c742df3aab3f0d5522ea5cb89a2` |

## What it needs

| Setting | Where | Why |
|---|---|---|
| `guest_vulkan` | `game.tsv` | `main` imports only `vkGetInstanceProcAddr` and looks up the rest through it; DXVK makes its SPIR-V at run time from the DXBC in `pcshader/`, so the pack needs no shader library |
| `modules main subsdk2 sdk` | `game.tsv` | `subsdk0` and `subsdk1` (NVIDIA's Vulkan and OpenGL drivers) are not loaded |
| `mem_reserve 0x140000000`, `mem_alias 0x50000000`, `app_pool 0xCD500000` | `game.tsv` | [Trails from Zero](../01001920156C2000/README.md)'s: `nninitStartup` has the same steps and takes its heap from the pool the host reports. The log says a 3.14 GB heap in the 3.25 GB region. The survey's 4.375 GB alias region was not tried here |
| `sys_resource 0x1000000` | `game.tsv` | the NPDM's 16 MB of system resource |

## Found on this game

- It makes two devices, as Trails from Zero does, and runs with the physical device kept per Vulkan device (`dm/gfx/vk_android/vka_guest.c`). It was not run without that change.

## Open

- The first swapchain (present mode 1, MAILBOX) has 5 Android images for the guest's 4 (`[RED]`); the game then makes another with 4.
- Frame-rate caps and game speed not measured; memory peak not measured.
- Not run on the Mac or an iPhone. No dual-screen companion. The Asian release (`010085B01388A000`) is another title, not covered.
