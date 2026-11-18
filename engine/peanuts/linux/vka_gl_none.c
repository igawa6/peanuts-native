// PEANUTS(linux): the Linux host builds without engine/gfx/vk_android/vka_gl.c, the EGL / OpenGL ES forwarding and GL interop of Android (AHardwareBuffers,
// the phone's EGL and GLES). hle_nvn.c has weak fallbacks for its nvn_gl_* functions ("no OpenGL layer on this platform"); this is the one vka_tex.c
// calls, and only where vka_dev.c turned V.gl_ahb on (VK_ANDROID_external_memory_android_hardware_buffer, which a Linux driver does not offer).
// A game that draws with GL through EGL (NARUTO X BORUTO Ultimate Ninja STORM CONNECTIONS' UI) has no GL on Linux: its EGL imports stay unanswered.
#include <stddef.h>
#include <stdint.h>
struct AHardwareBuffer;
struct AHardwareBuffer *vka_gl_ahb(uint64_t serial) { (void)serial; return NULL; }
