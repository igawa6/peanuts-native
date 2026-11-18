// PEANUTS(linux): a stand-in for the NDK's <android/hardware_buffer.h>, for engine/gfx/vk_android/vka_tex.c's GL interop (img_create_gl). On Linux it never
// runs: vka_dev.c leaves V.gl_ahb off (VK_ANDROID_external_memory_android_hardware_buffer is Android's), and vka_gl_ahb is engine/peanuts/linux/vka_gl_none.c
#pragma once
typedef struct AHardwareBuffer AHardwareBuffer;
static inline void AHardwareBuffer_release(AHardwareBuffer *b) { (void)b; }
