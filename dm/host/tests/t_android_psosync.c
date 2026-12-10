// PEANUTS: which draws are not skipped while their pipeline is made in the background (dm/gfx/vk_android/vka_psosync.h vkps_why; vka_draw.c draw_body): a draw
// into a small target (a layered one up to 128 a side), a draw that writes memory, the size limits' edges, and that every other draw stays skipped
#include <stdio.h>
#include <string.h>
#include "../../gfx/vk_android/vka_psosync.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

static vkps_draw draw(uint32_t w, uint32_t h, int writes) { vkps_draw d = {0}; d.w = w; d.h = h; d.writes = writes; return d; }
static vkps_draw layered(uint32_t w, uint32_t h, uint32_t layers) { vkps_draw d = draw(w, h, 0); d.layers = layers; return d; }   // PEANUTS: a cube map or array
static vkps_draw colordepth(uint32_t w, uint32_t h) { vkps_draw d = draw(w, h, 0); d.color_depth = 1; return d; }   // PEANUTS: a small 3D capture (colour + depth)
static vkps_draw oneoff(uint32_t w, uint32_t h) { vkps_draw d = draw(w, h, 0); d.one_off = 1; return d; }   // PEANUTS: an infrequent colour target (icon atlas)

int main(void) {
    vkps_draw d;
    // Draws into larger targets that write no memory stay skipped: the scene, a full-screen pass, a shadow map, a cube face
    d = draw(1280, 720, 0); CHECK(vkps_why(&d) == 0, "the scene's target");
    d = draw(1920, 1080, 0); CHECK(vkps_why(&d) == 0, "1920x1080");
    d = draw(2048, 2048, 0); CHECK(vkps_why(&d) == 0, "a shadow map");
    d = draw(128, 128, 0); CHECK(vkps_why(&d) == 0, "a 128x128 target");
    // Small targets: both sides within the limit, and a size that is known
    d = draw(64, 64, 0); CHECK(vkps_why(&d) == VKPS_SMALL, "64x64");
    d = draw(1, 1, 0); CHECK(vkps_why(&d) == VKPS_SMALL, "1x1");
    d = draw(64, 1, 0); CHECK(vkps_why(&d) == VKPS_SMALL, "64x1");
    d = draw(256, 16, 0); CHECK(vkps_why(&d) == 0, "256x16: one side over");
    d = draw(16, 256, 0); CHECK(vkps_why(&d) == 0, "16x256: the other side over");
    d = draw(65, 64, 0); CHECK(vkps_why(&d) == 0, "65x64");
    d = draw(64, 65, 0); CHECK(vkps_why(&d) == 0, "64x65");
    d = draw(0, 0, 0); CHECK(vkps_why(&d) == 0, "size not known");
    d = draw(0, 32, 0); CHECK(vkps_why(&d) == 0, "one side not known");
    // PEANUTS: small layered targets: a capture's cube map (Crisis Core Reunion's 128x128x6 RGBA16F cubes) or array, up to 128 a side with more than one layer
    d = layered(128, 128, 6); CHECK(vkps_why(&d) == VKPS_SMALL, "a 128x128 cube");
    d = layered(96, 96, 2); CHECK(vkps_why(&d) == VKPS_SMALL, "a small 2-layer array");
    d = layered(32, 32, 6); CHECK(vkps_why(&d) == VKPS_SMALL, "a 32x32 cube, small either way");
    d = layered(129, 128, 6); CHECK(vkps_why(&d) == 0, "a cube just over the layered limit");
    d = layered(128, 129, 6); CHECK(vkps_why(&d) == 0, "the other side just over");
    d = layered(256, 256, 6); CHECK(vkps_why(&d) == 0, "a 256x256 cube");
    d = layered(1024, 1024, 4); CHECK(vkps_why(&d) == 0, "shadow cascades in an array");
    d = layered(0, 0, 6); CHECK(vkps_why(&d) == 0, "a layered target of unknown size");
    // One layer keeps the 2D limit, whether the layers are given as 1 or not at all
    d = layered(128, 128, 1); CHECK(vkps_why(&d) == 0, "128x128, one layer");
    d = layered(65, 65, 1); CHECK(vkps_why(&d) == 0, "65x65, one layer");
    d = layered(64, 64, 1); CHECK(vkps_why(&d) == VKPS_SMALL, "64x64, one layer");
    // PEANUTS: small 3D captures (colour + depth, up to 256 a side: Tears of the Kingdom's 216x216 and 108x108 fused weapon icon passes)
    d = colordepth(216, 216); CHECK(vkps_why(&d) == VKPS_SMALL, "216x216 colour+depth icon capture");
    d = colordepth(108, 108); CHECK(vkps_why(&d) == VKPS_SMALL, "108x108 colour+depth helper");
    d = colordepth(256, 256); CHECK(vkps_why(&d) == VKPS_SMALL, "256x256 colour+depth at limit");
    d = colordepth(257, 256); CHECK(vkps_why(&d) == 0, "257x256 colour+depth over limit");
    d = colordepth(256, 257); CHECK(vkps_why(&d) == 0, "256x257 colour+depth over limit");
    d = colordepth(320, 180); CHECK(vkps_why(&d) == 0, "320x180 colour+depth scene pass");
    d = colordepth(400, 224); CHECK(vkps_why(&d) == 0, "400x224 colour+depth scene pass");
    d = colordepth(0, 0); CHECK(vkps_why(&d) == 0, "colour+depth of unknown size");
    d = draw(216, 216, 0); CHECK(vkps_why(&d) == 0, "216x216 without depth stays skipped");
    // PEANUTS: small infrequent colour targets (up to 512 a side: Tears of the Kingdom's 384x384 fused weapon icon atlas)
    d = oneoff(384, 384); CHECK(vkps_why(&d) == VKPS_SMALL, "384x384 one-off icon atlas");
    d = oneoff(512, 512); CHECK(vkps_why(&d) == VKPS_SMALL, "512x512 one-off at limit");
    d = oneoff(513, 512); CHECK(vkps_why(&d) == 0, "513x512 one-off over limit");
    d = oneoff(512, 513); CHECK(vkps_why(&d) == 0, "512x513 one-off over limit");
    d = oneoff(1280, 720); CHECK(vkps_why(&d) == 0, "1280x720 one-off scene stays skipped");
    d = oneoff(0, 0); CHECK(vkps_why(&d) == 0, "one-off of unknown size");
    d = draw(384, 384, 0); CHECK(vkps_why(&d) == 0, "384x384 every-frame target stays skipped");
    // Draws that write memory, whatever the target
    d = draw(1280, 720, 1); CHECK(vkps_why(&d) == VKPS_WRITES, "writes memory");
    d = draw(0, 0, 1); CHECK(vkps_why(&d) == VKPS_WRITES, "writes memory, no target (the rasterizer off)");
    d = draw(65, 64, 1); CHECK(vkps_why(&d) == VKPS_WRITES, "writes memory, just over the small size");
    d = layered(256, 256, 6); d.writes = 1; CHECK(vkps_why(&d) == VKPS_WRITES, "writes memory, a large cube");   // PEANUTS
    d = draw(16, 16, 1); CHECK(vkps_why(&d) == VKPS_SMALL, "both apply: the small target is the reason");
    CHECK(VKPS_SMALL != 0 && VKPS_WRITES != 0 && VKPS_SMALL != VKPS_WRITES, "the reasons are apart and not 0");
    CHECK(strcmp(vkps_name(VKPS_SMALL), vkps_name(VKPS_WRITES)) && strcmp(vkps_name(0), vkps_name(VKPS_SMALL)) && strcmp(vkps_name(0), vkps_name(VKPS_WRITES)), "the reasons' names differ");
    printf(fails ? "t_android_psosync: %d FAILED\n" : "t_android_psosync: ok\n", fails);
    return fails != 0;
}
