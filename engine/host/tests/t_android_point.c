// Which pixel a one-pixel point covers with the viewport nudge of engine/gfx/vk_android/vka_point.h: Maxwell's, floor(x), for a centre on a pixel boundary as for any other.
// Vulkan's rule is played here: the centre snapped to the device's subpixel grid, then the pixels whose centre is in [x - 1/2, x + 1/2)
#include <math.h>
#include <stdio.h>
#include "../../gfx/vk_android/vka_point.h"

static int fails, checks;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

static int vk_pixel(float x, uint32_t bits) { double u = 1u << bits, s = floor((double)x * u + 0.5) / u; return (int)ceil(s) - 1; }

int main(void) {
    CHECK(vk_pixel(4.0f, 8) == 3, "the rule played here does not show the fault: a centre at 4.0 should cover pixel 3 without the nudge");
    for (uint32_t bits = 4; bits <= 12; bits++) {
        float e = vka_point_nudge(bits), step = 1.0f / (float)(1u << bits);
        CHECK(e > step / 2 && e < 2 * step, "%u bits: a nudge of %g is not between half a step and two", bits, e);
        for (int p = 0; p < 2048; p += p < 16 ? 1 : 97) {
            CHECK(vk_pixel((float)p + e, bits) == p, "%u bits: a centre on the boundary %d covers pixel %d", bits, p, vk_pixel((float)p + e, bits));
            CHECK(vk_pixel((float)p + 0.5f + e, bits) == p, "%u bits: a centre in the middle of pixel %d covers pixel %d", bits, p, vk_pixel((float)p + 0.5f + e, bits));
        }
    }
    CHECK(vka_point_nudge(0) == vka_point_nudge(4), "a device that reports no precision gets a nudge of %g", vka_point_nudge(0));
    CHECK(vka_point_nudge(16) == vka_point_nudge(12), "a finer grid than 12 bits gets a nudge of %g", vka_point_nudge(16));   // the viewport itself is a float
    printf("t_android_point: %d checks, %d failed\n", checks, fails);
    return fails != 0;
}
