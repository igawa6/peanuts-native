# Five Nights at Freddy's (`0100B6200D8D2000`)

Update **1.0.2 (`v131072`)**, SDK **12.3.3** (`NintendoSdk_nnSdk-12_3_3`, `NintendoSDK_NVN-12_3_3`, `NintendoSDK_OpenGL-12_3_3`, `NintendoSDK_gll-12_3_3`). Clickteam Fusion runtime (`fnaf.dat`, 221 MB `CRUF` data archive, 55 subtitle `.txt` files, `cursor.png`, `loading.png`). Renders via desktop OpenGL 4.5 and NanoVG over surfaceless EGL with NVN presentation (`nvnTextureBuilderSetGLTextureName` and `nvnCommandBufferCopyTextureToTexture`).

## Status

- **Plays on Android** at 59.4 fps median (`p50 16.84 ms`, `p95 17.36 ms`, 0 dropped frames in steady play, 593-677 MiB footprint in handheld and up to 699 MiB docked), with audio (0 underruns), saves (`freddy`), camera monitor (`L`), pause menu text (NanoVG), and live docked/handheld (`1920x1080` / `1280x720`) switching.
- Depends on the Android desktop OpenGL 4.5 interop and `GetDefaultDisplayResolutionChangeEvent` auto-clear host fixes ([Desktop OpenGL 4.5 over EGL with NVN interop (Android)](../../../peanuts-docs/reference/rendering.md#desktop-opengl-45-over-egl-with-nvn-interop-android), [Default display resolution change event stays signalled after a mode switch](../../../peanuts-docs/reference/services.md#default-display-resolution-change-event-stays-signalled-after-a-mode-switch)).

## Tested on

- **AYN Thor** (Snapdragon 8 Gen 2, Adreno 740, 14.9 GiB RAM, Android 13 SDK 33), `Turnip_Gen8_V39` (`Mesa 27.0.0-devel git-2648b2059f`, driver ID 18, `0x6863063`), OpenGL ES 3.2 `V@0676.53` (Adreno 740), default settings: 10.8 min continuous play (38,388 frames, 59.4 fps median, 677 MiB peak, thermal 0) covering title screen, gameplay, camera monitor, and pause menu, plus an 11.9 min run with live docked/handheld mode switching (690 MiB peak).

## Builds

| version | display | `main` | `sdk` |
|---|---|---|---|
| `v131072` | `1.0.2` | `4fc62e0e7b68f92f1e6e24e7af5bd287` | `dfa12b7019fffbe725fa4b4f1335988c` |

`subsdk0` (`NintendoSDK_OpenGL`, build `b1257642ee323d30a1c3734da13d1a73`) is not loaded: `main` takes only its 9 surfaceless EGL imports from it, which the host's Android GL layer (`dm/gfx/vk_android/vka_gl.c`) answers.

## Graphics and Shaders

- `main` imports `nvnBootstrapLoader` and 9 surfaceless EGL entry points (`eglGetDisplay`, `eglInitialize`, `eglChooseConfig`, `eglBindAPI`, `eglCreateContext`, `eglMakeCurrent`, `eglTerminate`, `eglReleaseThread`, `eglGetProcAddress`).
- `loader_census.py` lists 81 GL functions and 57 NVN functions called by `main`. All rendering runs through OpenGL (`vka_gl.c`) into a single RGBA8 framebuffer texture shared with NVN via `nvnTextureBuilderSetGLTextureName` (`AHardwareBuffer`), copied each frame with `nvnCommandBufferCopyTextureToTexture` and presented with `nvnQueuePresentTexture`.
- **No NVN shaders:** `shader_split.py` finds 0 NVN shaders in RomFS and `main`; all shaders are GLSL strings in `main` (two Clickteam `#version 450` sprite/gradient shaders and NanoVG `#version 150 core` UI/text shaders) compiled at run time through `vka_gl.c`.

## Memory

| key | value | why |
|---|---|---|
| `mem_reserve`, `mem_alias` | `0x100000000`, `0x10000000` | 3.25 GB heap region (`nninitStartup` allocates 3.12 GB) paired with `address_space 39`; measured peak footprint 699 MiB on AYN Thor |
| `mem_used` | `0x5600000` (86 MB) | rewritten `main` (66.4 MB including 64.2 MB `.bss`) and `sdk` (13.8 MB) total 82 MB (`0x5200000`), above the default 64 MB; without `mem_used`, `SetHeapSize(pool - 64 MB)` exceeds `app_pool` (`0xcd500000`) |
| `sys_resource` | `0x0` | the NPDM declares 0 MB of system resource (`IsVirtualAddressMemoryEnabled` false) |
| `address_space` | `39` | the NPDM declares a 39-bit address space (64 GB alias region, reserved without commit) |

## Open

- Qualcomm system Vulkan driver run (Turnip tested; Qualcomm Vulkan driver not yet tested).
- Later nights (Nights 2-5 / Custom Night) and other phones / non-Adreno GPUs.
