// Which pixel a one-pixel point covers (vka_draw.c draw_dyn), free of Vulkan so the unit test (engine/host/tests/t_android_point.c) can check it.
#ifndef VKA_POINT_H
#define VKA_POINT_H
#include <stdint.h>

// Maxwell fills the pixel that holds the point's centre: floor(x), floor(y). Vulkan rasterizes a point as a square around its centre, whose left and top edges belong to it, so a
// one-pixel point covers ceil(x) - 1: the same pixel, except for a centre exactly on a pixel boundary, which goes to the pixel before. Splatoon 2 adds up its ambient light with points
// at the centre of 8x8 targets and reads texel (4, 4): the sum was in (3, 3). Moved by more than half and less than two of the device's subpixel steps, a centre on a boundary is past it
// after the device snaps it, and every other one keeps its pixel unless it is that close to the next. bits: VkPhysicalDeviceLimits.subPixelPrecisionBits (4 at least)
static inline float vka_point_nudge(uint32_t bits) { return 1.5f / (float)(1u << (bits < 4 ? 4 : bits > 12 ? 12 : bits)); }
#endif
