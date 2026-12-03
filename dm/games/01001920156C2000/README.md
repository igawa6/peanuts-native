# The Legend of Heroes: Trails from Zero (`01001920156C2000`)

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Update v458752 over the base game, SDK 22.2.8. Direct3D 11 through DXVK 1.9.1 (dxvk-native, linked into `main`) on Vulkan. Modules `main`, `subsdk2` (NintendoSDK_movie) and `sdk`.

## Status

Plays on Android on Turnip and on Qualcomm's own driver: boot, the opening, a movie, menus and a save, at 60 fps with sound and no crash.

| Run (AYN Thor, 2026-12-04) | Peanuts | Length by the frame-time lines | Frame time |
|---|---|---|---|
| Turnip | 9a70c629 plus this change | 35,885 frames, about 10 minutes | p50 16.62, p95 19.62, longest 190.99 ms |
| System driver | abd711af (0.1.11) plus this change | 17,951 frames, about 5 minutes | p50 16.62, p95 18.88, longest 233.39 ms |
| Turnip | abd711af (0.1.11) plus this change | 3,572 frames, about 1 minute | p50 16.62, p95 19.38, longest 176.12 ms |

A movie decoded 3,479 packets into 3,479 frames on Turnip.

## Tested on

- AYN Thor: Snapdragon 8 Gen 2 (Adreno 740), Android 13.
- Drivers: Turnip Gen8 V39-patched (Mesa 27.0.0-devel, git-2648b2059f, Vulkan 1.4) and the system driver (Qualcomm Adreno Vulkan Driver, build 69e13475cb).
- The Peanuts test app (`dev.nxnative.android.peanutstest`), pack built on Linux.

## Builds

| Module | Build ID |
|---|---|
| `main` | `98e40ed2f1636e1012850145fda41100` |
| `subsdk2` (NintendoSDK_movie) | `f8d104d0506dd81b8ded236fe0f9e9f2` |
| `sdk` | `7c061c742df3aab3f0d5522ea5cb89a2` |

## What it needs

| Setting | Where | Why |
|---|---|---|
| `guest_vulkan` | `game.tsv` | `main` imports only `vkGetInstanceProcAddr` and looks up the rest through it; DXVK makes its SPIR-V at run time from the DXBC in `pcshader/`, so the pack needs no shader library |
| `modules main subsdk2 sdk` | `game.tsv` | `subsdk0` and `subsdk1` (NVIDIA's Vulkan and OpenGL drivers) are not loaded |
| `mem_reserve 0x140000000`, `mem_alias 0x50000000`, `app_pool 0xCD500000` | `game.tsv` | the game asks for a 0xC9400000 (3.15 GB) heap; this leaves a 3.25 GB heap region. With the survey's 4.375 GB alias region `SetHeapSize` failed and the game aborted in `nninitStartup` (`main+0x1fe8dc`) |
| `sys_resource 0x1000000` | `game.tsv` | the NPDM's 16 MB of system resource |

## Found on this game

- **A physical device per Vulkan device** (`dm/gfx/vk_android/vka_guest.c`): the game makes two instances and two devices. The host kept only the last physical device, and `vkCreateSwapchainKHR` crashed in `px_vkGetPhysicalDeviceMemoryProperties` (`pc=0`, `lr=guest_vkCreateSwapchainKHR`, line 309). The likely cause is that the game had destroyed that instance; the log has no destroy line to prove it. The game started and played after the change. Hades, the other `guest_vulkan` title, still plays with it (AYN Thor, Turnip Gen8 V39-patched, 0.1.11: 17,892 frames, about 5 minutes, p50 16.62 ms, no crash; Home and back fine as the tester reports).

## Open

- Battles not reached. Home and back not seen in this game's logs.
- The first swapchain (present mode 1, MAILBOX) has 5 Android images for the guest's 4 (`[RED]`); the game then makes another with 4.
- Frame-rate caps and game speed not measured; memory peak not measured.
- Not run on the Mac or an iPhone. No dual-screen companion.
