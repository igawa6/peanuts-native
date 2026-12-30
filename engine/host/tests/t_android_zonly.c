// draws that write no colour on Qualcomm's driver (engine/gfx/vk_android/vka_zonly.h): which colour targets DM_VK_DEPTH_ONLY_BLEND writes through blend ZERO, ONE
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "../../gfx/vk_android/vka_zonly.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

enum { RGBA8_SNORM = 38, R16_SNORM = 71, RGBA8 = 37, SRGB8 = 43, BGRA8 = 44, A2B10G10R10 = 64, RGBA8UI = 41, RGBA16F = 97, R32F = 100, B10G11R11 = 122 };

int main(void) {
    uint32_t w;
    // Naruto x Boruto's reduction draw: two RGBA8 targets, masks 0, the pixel shader writes both
    w = vka_zonly_targets(2, (const uint32_t[]){RGBA8, RGBA8}, (const uint8_t[]){0, 0}, 3, 3);
    CHECK(w == 3, "both RGBA8 targets written through the blend (%#x)", w);
    // any channel written: the draw is drawn as asked
    w = vka_zonly_targets(2, (const uint32_t[]){RGBA8, RGBA8}, (const uint8_t[]){0, 8}, 3, 3);
    CHECK(w == 0, "a target with a channel written: none (%#x)", w);
    // float targets would take ZERO times a NaN output; integer targets cannot blend
    w = vka_zonly_targets(4, (const uint32_t[]){RGBA16F, R32F, B10G11R11, RGBA8UI}, (const uint8_t[]){0, 0, 0, 0}, 0xf, 0xf);
    CHECK(w == 0, "float and integer targets: none (%#x)", w);
    w = vka_zonly_targets(3, (const uint32_t[]){RGBA16F, SRGB8, A2B10G10R10}, (const uint8_t[]){0, 0, 0}, 7, 7);
    CHECK(w == 6, "only the fixed-point ones among float targets (%#x)", w);
    // a target the pixel shader does not write (its output undefined), one the device cannot blend, an unused slot
    w = vka_zonly_targets(3, (const uint32_t[]){RGBA8, BGRA8, RGBA8}, (const uint8_t[]){0, 0, 0}, 5, 3);
    CHECK(w == 1, "written by the shader and blendable only (%#x)", w);
    w = vka_zonly_targets(8, (const uint32_t[]){RGBA8, 0, 0, 0, 0, 0, 0, 0}, (const uint8_t[]){0, 0, 0, 0, 0, 0, 0, 0}, 0xff, 0xff);
    CHECK(w == 1, "undefined slots left out (%#x)", w);
    CHECK(vka_zonly_targets(0, NULL, NULL, 0xff, 0xff) == 0, "no colour target: none");
    // signed normalized targets: ONE times -128 gives -127, so they are left out
    w = vka_zonly_targets(3, (const uint32_t[]){RGBA8_SNORM, R16_SNORM, RGBA8}, (const uint8_t[]){0, 0, 0}, 7, 7);
    CHECK(w == 4, "signed normalized targets left out (%#x)", w);
    // the pixel shader's output classes (2 bits per target: 0 float, 1 sint, 2 uint)
    CHECK(vka_zonly_float_outs(0, 0, 0) == 0xff, "all float outputs (%#x)", vka_zonly_float_outs(0, 0, 0));
    CHECK(vka_zonly_float_outs(2u << 2 | 1u << 4, 0, 0) == 0xf9, "uint output 1 and sint output 2 left out (%#x)", vka_zonly_float_outs(2u << 2 | 1u << 4, 0, 0));
    CHECK(vka_zonly_float_outs(0, 0x5, 0) == 0xfa, "the mixed module's unsigned targets left out (%#x)", vka_zonly_float_outs(0, 0x5, 0));
    CHECK(vka_zonly_float_outs(0, 0, 1) == 0, "the unsigned module: none");
    // a uint output into an RGBA8 target (the draw masked it): not blended
    w = vka_zonly_targets(2, (const uint32_t[]){RGBA8, RGBA8}, (const uint8_t[]){0, 0}, 3 & vka_zonly_float_outs(2u, 0, 0), 3);
    CHECK(w == 2, "the uint output's target left out (%#x)", w);

    // float targets (vka_zonly_float_targets), taken with the pixel shader's outputs made finite. S.T.A.L.K.E.R.'s sun mask: one RGBA16F light target, mask 0
    CHECK((w = vka_zonly_float_targets(1, (const uint32_t[]){RGBA16F}, (const uint8_t[]){0}, 1, 1, 0)) == 1, "an RGBA16F target alone (%#x)", w);
    w = vka_zonly_float_targets(5, (const uint32_t[]){RGBA16F, R32F, B10G11R11, RGBA8UI, RGBA8_SNORM}, (const uint8_t[]){0, 0, 0, 0, 0}, 0x1f, 0x1f, 0);
    CHECK(w == 7, "the float targets only (%#x)", w);
    w = vka_zonly_float_targets(2, (const uint32_t[]){RGBA16F, RGBA8}, (const uint8_t[]){0, 0}, 3, 3, 0);
    CHECK(w == 0, "none beside a fixed-point target, which is enough and needs no other module (%#x)", w);
    w = vka_zonly_float_targets(2, (const uint32_t[]){RGBA16F, RGBA8}, (const uint8_t[]){0, 0}, 1, 3, 0);
    CHECK(w == 1, "a fixed-point target the shader does not write does not count (%#x)", w);
    w = vka_zonly_float_targets(2, (const uint32_t[]){RGBA16F, RGBA16F}, (const uint8_t[]){0, 1}, 3, 3, 0);
    CHECK(w == 0, "a channel written: none (%#x)", w);
    w = vka_zonly_float_targets(3, (const uint32_t[]){RGBA16F, R32F, B10G11R11}, (const uint8_t[]){0, 0, 0}, 5, 3, 0);
    CHECK(w == 1, "written by the shader and blendable only (%#x)", w);
    // alpha to coverage takes output 0's alpha, which the finite outputs change
    w = vka_zonly_float_targets(2, (const uint32_t[]){RGBA16F, RGBA16F}, (const uint8_t[]){0, 0}, 3, 3, 1);
    CHECK(w == 2, "alpha to coverage: target 0 left out (%#x)", w);
    // the bits kept of an output: whatever they are, the float is finite, so ZERO times it is a zero
    const uint32_t bits[] = {0x7fc00000u, 0xffffffffu, 0x7f800000u, 0xff800000u, 0x7f7fffffu, 0x3f800000u, 0x80000000u, 1u, 0u};
    for (unsigned i = 0; i < sizeof bits / sizeof *bits; i++) {
        uint32_t b = bits[i] & VKA_ZONLY_FINITE; float f; memcpy(&f, &b, 4);
        CHECK(isfinite(f) && f * 0.0f == 0.0f && f < 2.0f, "%#x made finite and small enough for a half float (%g)", bits[i], f);
    }

    printf("t_android_zonly: %s\n", fails ? "FAILED" : "ok");
    return fails != 0;
}
