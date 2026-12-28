// The companion page on a leased second panel, on Linux (companion_panel.c)
#ifndef PN_COMPANION_PANEL_H
#define PN_COMPANION_PANEL_H

#include <stdint.h>

// A thread of its own: waits for the game's companion package, then shows its page on the leased panel until the lease ends. PEANUTS_DRM_LEASE=0: none
void companion_panel_start(void);
// The thread's work, on the caller's thread: 0 when nothing was leased, else the frames shown. max_polls > 0 ends it after that many polls (tests)
int companion_panel_run(int max_polls);
// The page (R, G, B, A bytes) fitted and centred into the upright picture (XRGB8888), black around it
void companion_panel_fit(const uint8_t *page, int w, int h, uint32_t *pic, int pw, int ph);
// A touchscreen point (0..1, as the panel scans out) as the upright picture's pixel, for the panel's orientation (counter-clockwise degrees)
void companion_panel_touch_point(int rotation, int up_w, int up_h, float nx, float ny, float *x, float *y);

#endif
