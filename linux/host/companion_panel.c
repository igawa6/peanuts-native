// The companion page on a second panel, on Linux: what the Android launcher's second-screen page does (dev.peanuts.Companion, CompanionPage), for a
// panel the compositor leases out. On the AYN Thor in Armada's Game Mode, gamescope shows the game on the top panel and leases the bottom one (DSI-1);
// this thread waits until the game's companion package is loaded, leases that panel (drmlease.c), puts the page on it fitted and centred as the
// Android page's FIT_CENTER does, and sends the panel's touches back in its pixels (lease_touch.c). A title without a companion, or a system that
// leases nothing, leaves everything as it was: one window.
//   PEANUTS_DRM_LEASE        the connector to ask for (DSI-1), "auto" (the default: the first one offered) or 0 (off)
//   PEANUTS_DRM_LEASE_TOUCH  the touchscreen: an evdev device name, or "auto" (the default: bottom_touchscreen)
//   PEANUTS_DRM_LEASE_TEST   WxH,ROTATION[,PNG]: a panel in memory, no compositor (drmlease.h), and no touchscreen
#include "companion_panel.h"
#include "drmlease.h"
#include "lease_touch.h"
#include "peanuts.h"

#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define LOG(...) fprintf(stderr, "[companion] " __VA_ARGS__)

enum { DECIDE_MS = 200, POLL_MS = 33 };   // as dev.peanuts.Companion (DECIDE_POLL_MS) and CompanionPage (POLL_MS)

static int g_up_w, g_up_h, g_rotation;   // the panel's upright picture and orientation (set before the touch thread starts)

static void sleep_ms(int ms) { struct timespec ts = {ms / 1000, (long)(ms % 1000) * 1000000}; nanosleep(&ts, NULL); }

// A point the touchscreen reports (0..1 over its axes, which run as the panel scans out) as the upright picture's pixel: the panel's pixel (x, y)
// shows the picture's (u, v) as drmlease.c's rotation_steps turns it
void companion_panel_touch_point(int rotation, int up_w, int up_h, float nx, float ny, float *x, float *y) {
    float u, v;
    switch (rotation) {
    case 90: u = 1 - ny; v = nx; break;
    case 180: u = 1 - nx; v = 1 - ny; break;
    case 270: u = ny; v = 1 - nx; break;
    default: u = nx; v = ny; break;
    }
    *x = u * up_w; *y = v * up_h;
}

static void on_touch(bool down, float nx, float ny) {
    float x, y;
    companion_panel_touch_point(g_rotation, g_up_w, g_up_h, nx, ny, &x, &y);
    nxhost_peanuts_touch(0, x, y, down);
}

// The page (R, G, B, A bytes, w x h) into the upright picture (XRGB8888, pw x ph), scaled to fit and centred, black around it
void companion_panel_fit(const uint8_t *page, int w, int h, uint32_t *pic, int pw, int ph) {
    int dw = pw, dh = (int)((long)h * pw / w);
    if (dh > ph) { dh = ph; dw = (int)((long)w * ph / h); }
    int ox = (pw - dw) / 2, oy = (ph - dh) / 2;
    memset(pic, 0, (size_t)pw * ph * 4);
    for (int y = 0; y < dh; y++) {
        const uint8_t *row = page + (size_t)((long)y * h / dh) * w * 4;
        uint32_t *d = pic + (size_t)(oy + y) * pw + ox;
        for (int x = 0; x < dw; x++) {
            const uint8_t *s = row + (size_t)((long)x * w / dw) * 4;
            d[x] = 0xff000000u | (uint32_t)s[0] << 16 | (uint32_t)s[1] << 8 | s[2];
        }
    }
}

// 1 a package is loaded, 0 none will be (no package, or the runtime refused it): asked as dev.peanuts.Companion asks before taking the display
static int wait_for_package(void) {
    for (;;) {
        int s = nxhost_peanuts_rt_state();
        if (s == 1) return 1;
        if (s == 2 || s == 3) { LOG("%s: the second panel is left alone\n", s == 2 ? "no companion package for this title" : "the companion package was refused"); return 0; }
        sleep_ms(DECIDE_MS);
    }
}

int companion_panel_run(int max_polls) {
    if (!wait_for_package()) return 0;
    const char *want = getenv("PEANUTS_DRM_LEASE");
    if (!drmlease_open(want && *want ? want : "auto", &g_up_w, &g_up_h)) return 0;
    g_rotation = drmlease_rotation();
    uint32_t *pic = calloc((size_t)g_up_w * g_up_h, 4);   // black (XRGB 0) until the page's first frame: a leased panel without a picture shows white on the Thor
    if (!pic) { drmlease_close(); return 0; }
    nxhost_peanuts_panel(g_up_w, g_up_h);
    nxhost_peanuts_present(1);
    const char *touch = getenv("PEANUTS_DRM_LEASE_TOUCH");
    if (!getenv("PEANUTS_DRM_LEASE_TEST")) lease_touch_start(touch && *touch ? touch : "auto", on_touch);
    LOG("the page is on the leased panel, %dx%d upright\n", g_up_w, g_up_h);
    uint8_t *page = NULL; int pw = 0, ph = 0, shown = 0;
    for (int polls = 0; drmlease_alive() && (max_polls <= 0 || polls < max_polls); polls++) {
        int w = 0, h = 0, changed = polls == 0;   // the first poll puts the black picture up at once, before any page frame
        nxhost_peanuts_frame_size(&w, &h);
        if (w > 0 && h > 0 && (w != pw || h != ph)) {
            uint8_t *p = realloc(page, (size_t)w * h * 4);
            if (p) { page = p; pw = w; ph = h; nxhost_peanuts_frame_again(); }   // a new page buffer holds nothing yet: the frame there is, again
        }
        if (page && w == pw && h == ph && nxhost_peanuts_frame(page, pw, ph)) { companion_panel_fit(page, pw, ph, pic, g_up_w, g_up_h); changed = 1; shown++; }
        drmlease_present(pic, g_up_w, changed);
        sleep_ms(POLL_MS);
    }
    nxhost_peanuts_present(0);
    lease_touch_stop();
    drmlease_close();
    free(page); free(pic);
    return shown;
}

static void *panel_thread(void *arg) {
    (void)arg;
    pthread_setname_np(pthread_self(), "companion-panel");
    companion_panel_run(0);
    return NULL;
}

void companion_panel_start(void) {
    const char *want = getenv("PEANUTS_DRM_LEASE");
    if (want && !strcmp(want, "0")) return;
    pthread_t t;
    if (pthread_create(&t, NULL, panel_thread, NULL)) { LOG("no thread for the second panel\n"); return; }
    pthread_detach(t);
}
