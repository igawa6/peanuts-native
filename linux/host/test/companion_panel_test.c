// companion_panel.c against a panel in memory (PEANUTS_DRM_LEASE_TEST) and stand-ins of the host's companion functions (peanuts.h): the panel is leased
// only once a package is loaded, the runtime is told the panel's upright size and that the page is shown (and then not), the page goes on the panel
// turned by its orientation, a page of another shape is fitted and centred with black around it, and a touch comes back at the picture's pixel it shows.
// Run by peanuts/tests/test_linux_companion_panel.py: companion_panel_test <png path>
#include "companion_panel.h"
#include "peanuts.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define STB_IMAGE_IMPLEMENTATION
#include "stb/stb_image.h"
#define STB_IMAGE_WRITE_IMPLEMENTATION   // drmlease.c writes the panel in memory with it (in the host, the companion runtime compiles it)
#include "stb/stb_image_write.h"

enum { PAGE_W = 1240, PAGE_H = 1080, PANEL_W = 1080, PANEL_H = 1240 };   // the Thor's bottom panel scans out 1080x1240, Right Side Up (270)

static int g_state_asks, g_panel_w, g_panel_h, g_present_on, g_present_off, g_frames_given;
static int failures;
#define CHECK(c, ...) do { if (!(c)) { failures++; fprintf(stderr, "FAIL %s:%d: ", __FILE__, __LINE__); fprintf(stderr, __VA_ARGS__); fputc('\n', stderr); } } while (0)

// the host's side, as peanuts.c answers: no package for the first asks, then one
int nxhost_peanuts_rt_state(void) { return ++g_state_asks < 3 ? 0 : 1; }
void nxhost_peanuts_panel(int w, int h) { CHECK(g_state_asks >= 3, "the panel was told before the package was loaded"); g_panel_w = w; g_panel_h = h; }
void nxhost_peanuts_present(int shown) { if (shown) g_present_on++; else g_present_off++; }
void nxhost_peanuts_frame_size(int *w, int *h) { *w = PAGE_W; *h = PAGE_H; }
void nxhost_peanuts_frame_again(void) {}
void nxhost_peanuts_touch(int id, float x, float y, int down) { (void)id; (void)x; (void)y; (void)down; }
// the page: a red left half, a green right half, a blue 10x10 square at its top left corner (R, G, B, A bytes)
int nxhost_peanuts_frame(void *out, int w, int h) {
    if (g_frames_given++) return 0;   // one frame, then nothing new
    uint8_t *p = out;
    for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) {
        uint8_t *q = p + ((size_t)y * w + x) * 4;
        int blue = x < 10 && y < 10, left = x < w / 2;
        q[0] = blue ? 0 : left ? 255 : 0; q[1] = blue ? 0 : left ? 0 : 255; q[2] = blue ? 255 : 0; q[3] = 255;
    }
    return 1;
}

static unsigned rgb(const uint8_t *png, int w, int x, int y) { const uint8_t *q = png + ((size_t)y * w + x) * 4; return (unsigned)q[0] << 16 | q[1] << 8 | q[2]; }

// The lease, the page and the panel: the upright page's point (u, v) is on the panel at (PANEL_W - 1 - v, u) for Right Side Up
static void test_run(const char *png_path) {
    char spec[300]; snprintf(spec, sizeof spec, "%dx%d,270,%s", PANEL_W, PANEL_H, png_path);
    setenv("PEANUTS_DRM_LEASE_TEST", spec, 1);
    int shown = companion_panel_run(4);
    CHECK(shown == 1, "frames shown: %d, wanted 1", shown);
    CHECK(g_panel_w == PAGE_W && g_panel_h == PAGE_H, "panel told %dx%d, wanted the upright %dx%d", g_panel_w, g_panel_h, PAGE_W, PAGE_H);
    CHECK(g_present_on == 1 && g_present_off == 1, "present: %d on, %d off, wanted 1 and 1", g_present_on, g_present_off);
    int w, h, n;
    uint8_t *png = stbi_load(png_path, &w, &h, &n, 4);
    CHECK(png && w == PANEL_W && h == PANEL_H, "the panel's PNG: %dx%d", png ? w : 0, png ? h : 0);
    if (!png) return;
    CHECK(rgb(png, w, PANEL_W - 1 - 5, 5) == 0x0000ff, "the page's top left corner (blue) at panel %d,5: %06x", PANEL_W - 1 - 5, rgb(png, w, PANEL_W - 1 - 5, 5));
    CHECK(rgb(png, w, PANEL_W - 1 - 500, 300) == 0xff0000, "the page's left half (red) at panel %d,300: %06x", PANEL_W - 1 - 500, rgb(png, w, PANEL_W - 1 - 500, 300));
    CHECK(rgb(png, w, PANEL_W - 1 - 500, 900) == 0x00ff00, "the page's right half (green) at panel %d,900: %06x", PANEL_W - 1 - 500, rgb(png, w, PANEL_W - 1 - 500, 900));
    stbi_image_free(png);
}

// A page of another shape: fitted to the picture's width or height, centred, black around it
static void test_fit(void) {
    int w = 100, h = 100, pw = 300, ph = 200;
    uint8_t *page = malloc((size_t)w * h * 4); uint32_t *pic = malloc((size_t)pw * ph * 4);
    for (int i = 0; i < w * h; i++) { page[i * 4] = 10; page[i * 4 + 1] = 20; page[i * 4 + 2] = 30; page[i * 4 + 3] = 255; }
    companion_panel_fit(page, w, h, pic, pw, ph);
    CHECK(pic[0] == 0 && pic[pw - 1] == 0 && pic[49] == 0 && pic[250] == 0, "the bars beside a square page are not black");
    CHECK(pic[100 * pw + 150] == 0xff0a141eu, "the page's middle: %08x, wanted ff0a141e (XRGB of 10, 20, 30)", pic[100 * pw + 150]);
    CHECK(pic[50] == 0xff0a141eu && pic[(ph - 1) * pw + 249] == 0xff0a141eu, "the page does not fill the picture's height from x 50 to 249");
    free(page); free(pic);
}

// A touch where the panel shows the page's (u, v) comes back as (u, v), within a pixel, for every orientation
static void test_touch(void) {
    const int rots[] = {0, 90, 180, 270};
    for (int r = 0; r < 4; r++) {
        int rot = rots[r], turned = rot == 90 || rot == 270;
        int up_w = turned ? PANEL_H : PANEL_W, up_h = turned ? PANEL_W : PANEL_H;
        const int pts[][2] = {{0, 0}, {123, 456}, {up_w - 1, up_h - 1}};
        for (int i = 0; i < 3; i++) {
            int u = pts[i][0], v = pts[i][1], x, y;   // the panel's pixel showing (u, v): drmlease.c's rotation_steps, solved for x and y
            switch (rot) {
            case 90: x = v; y = PANEL_H - 1 - u; break;
            case 180: x = PANEL_W - 1 - u; y = PANEL_H - 1 - v; break;
            case 270: x = PANEL_W - 1 - v; y = u; break;
            default: x = u; y = v; break;
            }
            float tx, ty;
            companion_panel_touch_point(rot, up_w, up_h, (x + 0.5f) / PANEL_W, (y + 0.5f) / PANEL_H, &tx, &ty);
            CHECK(tx >= u - 1 && tx <= u + 1 && ty >= v - 1 && ty <= v + 1, "rotation %d: the touch on the page's %d,%d came back as %.1f,%.1f", rot, u, v, tx, ty);
        }
    }
}

int main(int argc, char **argv) {
    if (argc < 2) { fprintf(stderr, "usage: companion_panel_test <png path>\n"); return 2; }
    test_fit();
    test_touch();
    test_run(argv[1]);
    if (failures) { fprintf(stderr, "%d failed\n", failures); return 1; }
    printf("companion_panel: ok\n");
    return 0;
}
