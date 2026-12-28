// PEANUTS(linux): the Linux host builds without engine/gfx/vk_android/vka_gl.c, the EGL / OpenGL ES forwarding and GL interop of Android (AHardwareBuffers,
// the phone's EGL and GLES). These are its functions for a platform without an OpenGL layer: vka_gl_ahb, which vka_tex.c calls only where vka_dev.c
// turned V.gl_ahb on (VK_ANDROID_external_memory_android_hardware_buffer, which a Linux driver does not offer), and the nvn_gl_* of nvn_internal.h.
// A game that draws with GL through EGL (NARUTO X BORUTO Ultimate Ninja STORM CONNECTIONS' UI) has no GL on Linux: its EGL imports stay unanswered.
#include <stddef.h>
#include <stdint.h>
#include "../../gfx/nvn/nvn_internal.h"
struct AHardwareBuffer;
struct AHardwareBuffer *vka_gl_ahb(uint64_t serial) { (void)serial; return NULL; }

int nvn_gl_tex_desc(uint32_t name, nvn_texdesc *d) {
    (void)name; (void)d; static int once;
    if (!once++) LOG("[RED] [nvn] TextureBuilderSetGLTextureName: no OpenGL layer on this platform shares its textures with NVN");
    return 0;
}
void nvn_gl_tex_bind(uint64_t serial, uint32_t name) { (void)serial; (void)name; }
void nvn_gl_tex_release(uint64_t serial) { (void)serial; }
uint64_t nvn_gl_sync_from_gl(const void *glsync) {
    (void)glsync; static int once;
    if (!once++) LOG("[RED] [nvn] SyncInitializeFromFencedGLSync: no OpenGL layer on this platform: the sync is never signalled");
    return 0;
}
int nvn_gl_sync_wait(uint64_t h, uint64_t timeout_ns) { (void)h; (void)timeout_ns; return 0; }
void nvn_gl_sync_free(uint64_t h) { (void)h; }
uint64_t nvn_gl_sync_to_gl(uint64_t fence, uint32_t fenced) {
    (void)fence; (void)fenced; static int once;
    if (!once++) LOG("[RED] [nvn] SyncCreateGLSync: no OpenGL layer on this platform");
    return 0;
}
