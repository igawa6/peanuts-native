// Which small depth target starts at the far value (engine/gfx/vk_android/vka_depthfollow.h, vka_tex.c vka_tex_depth_follow): Mario Tennis Aces (issue #3304) draws its crowd
// sprites into 88 and 96 sized depth buffers over one storage without clearing them, each size an image of its own in the replay
#include <stdio.h>
#include "../../gfx/vk_android/vka_depthfollow.h"
static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
static vkdf_ent t[VKDF_N], u[VKDF_N];
int main(void) {
    const char *base = (const char *)(uintptr_t)0x10000000;
    const void *m = base, *m2 = base + 0x10000; int a, b;   // (a, b: two images over the same storage)
    CHECK(vkdf_note(t, m, &a, 0) == 1, "the first pass into a new image starts at the far value");
    CHECK(vkdf_note(t, m, &a, 1) == 0, "the next pass into it keeps its depth");
    CHECK(vkdf_note(t, m, &b, 0) == 1, "another size over the storage starts at the far value");
    CHECK(vkdf_note(t, m, &b, 1) == 0, "and keeps its depth from then on");
    CHECK(vkdf_note(t, m, &a, 1) == 1, "back to the first size: its old depth is not the storage's");
    CHECK(vkdf_note(t, m2, &b, 0) == 1 && vkdf_note(t, m, &a, 1) == 0, "another storage changes nothing here");
    CHECK(vkdf_note(t, m, &a, 0) == 1, "a new image at the address of one that is gone starts at the far value");
    int bad = 0;
    for (int r = 0; r < 2; r++) for (int i = 0; i < 256; i++) bad += vkdf_note(u, base + (uintptr_t)i * 0x10000, &a, r) != !r;
    CHECK(!bad, "256 storages at once: %d wrong", bad);
    printf("%s\n", fails ? "FAILED" : "ok"); return fails != 0;
}
