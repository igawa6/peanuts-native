// vka_stencil_plane.h: the stencil a shader stored into a compressible D24S8 texture's storage is read back at the right texels (vka_tex_sync.c vka_tex_stencil_stored)
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../../gfx/nvn/nvn_tex.h"
#include "../../gfx/tex/nvn_deswizzle.h"
typedef unsigned uint;
static
#include "../../gfx/vk_android/vka_stencil_plane.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

static void size(int w, int h) {
    nvn_texdesc d; memset(&d, 0, sizeof d);
    d.target = 1 /* 2D */; d.format = 0x35 /* D24S8 */; d.width = w; d.height = h; d.depth = 1; d.levels = 1; d.flags = 8 /* COMPRESSIBLE */;
    nvn_texlayout L; nvn_tex_layout(&d, &L);
    uint32_t row, rows, slices, bpb; uint64_t base; unsigned th, td;
    CHECK(!nvn_deswizzle_geom(&d, 0, 0, &row, &rows, &slices, &base, &th, &td, &bpb) && bpb == 4 && !base, "%dx%d: geometry", w, h);
    uint gobs = nvn_tex_level_gobs(&d, 0); size_t n = L.size;
    // each 256 bytes of the storage named by their number: the deswizzler says which of them holds a texel
    uint32_t *st = malloc(n), *lin = malloc((size_t)w * h * 4); uint8_t *seen = calloc(n, 1);
    for (size_t i = 0; i < n / 4; i++) st[i] = (uint32_t)(i / 64);
    CHECK(!nvn_deswizzle(&d, 0, 0, st, lin, (size_t)w * 4), "%dx%d: deswizzle", w, h);
    int bad = 0;
    for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) {
        uint at = vka_stencil_plane_at((uint)x, (uint)y, gobs, th);
        bad += at >= n || at / 256 != lin[(size_t)y * w + x] || at % 256 >= 64 || seen[at]++;   // the texel's own 256 bytes, in their stencil part, a byte of its own
    }
    CHECK(!bad, "%dx%d: %d texels read another texel's stencil", w, h, bad);
    // Skyrim's clear of the scene's stencil (compute shader a76fe13a8630d619): four words, four times over, at the start of each 256 bytes
    static const uint32_t w4[4] = {0x00100414, 0x18081c0c, 0x06160212, 0x1e0e1a0a}; static const uint8_t want[4][4] = {{20, 4, 16, 0}, {12, 28, 8, 24}, {18, 2, 22, 6}, {10, 26, 14, 30}};
    memset(st, 0xff, n); bad = 0;
    for (size_t i = 0; i < n / 256; i++) for (int k = 0; k < 16; k++) st[i * 64 + k] = w4[k & 3];
    for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) bad += ((uint8_t *)st)[vka_stencil_plane_at((uint)x, (uint)y, gobs, th)] != want[y & 3][x & 3];
    CHECK(!bad, "%dx%d: %d texels of the pattern wrong", w, h, bad);
    free(st); free(lin); free(seen);
}
int main(void) {
    size(1600, 900); size(1280, 720); size(1920, 1080); size(640, 360); size(17, 9); size(8, 8);
    printf(fails ? "t_android_stencil: %d failed\n" : "t_android_stencil: ok\n", fails);
    return fails != 0;
}
