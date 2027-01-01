// Starting a game's frames later when they wait for the display anyway (DM_VK_LATE_START, vka_present.c and nvn_present.c).
// A game paced by the panel keeps whatever lead it once built up: after a stall it catches up, the present queue fills, and from then on every frame is drawn from
// input that old. Skyrim at 30 fps handed its images over about 50 ms before the panel took them. Each frame reports its slack, the time it was ready too early;
// the smallest slack of a window of frames, less a margin kept for frames that take longer, is the time all frames can start later with the same pictures at the same
// refreshes. The change is spread over frames, so the game's clock sees no jump, and a window without slack takes some of it back.
// Free of Android and Vulkan so a unit test can check it (engine/host/tests/t_android_latency.c)
#ifndef VKA_LATENCY_H
#define VKA_LATENCY_H
#include <stdint.h>

enum {
    VKLAT_WINDOW = 24,          // frames whose smallest slack decides
    VKLAT_SETTLE = 12,          // frames left out after a change: they were started before it
    VKLAT_KEEP_NS = 5000000,    // slack kept for a frame that takes longer
    VKLAT_BAND_NS = 1500000,    // a difference this small is left alone
    VKLAT_STEP_DIV = 64,        // the most one frame moves: 1/64 of its period (0.5 ms at 30 fps)
};
typedef struct {
    int64_t min;        // the smallest slack of this window
    uint32_t n, skip;   // frames in this window; frames still left out
    int64_t left;       // the part of the last decision not applied yet
    int64_t total;      // how much later frames start now than at the beginning (for the log)
} vklat;

// One presented frame's slack (ns; 0 or less: it was late). Returns 1 when a window ended and left has a new decision
static inline int vklat_note(vklat *l, int64_t slack_ns) {
    if (l->left) return 0;                  // the last decision is still being applied
    if (l->skip) { l->skip--; return 0; }
    if (!l->n || slack_ns < l->min) l->min = slack_ns;
    if (++l->n < VKLAT_WINDOW) return 0;
    int64_t d = l->min - VKLAT_KEEP_NS;
    l->n = 0;
    if (d > -VKLAT_BAND_NS && d < VKLAT_BAND_NS) return 0;
    if (d < -VKLAT_KEEP_NS) d = -VKLAT_KEEP_NS;   // a late frame says nothing about how late: go back a little at a time
    if (d < 0 && l->total + d < 0) d = -l->total; // never earlier than the game's own pace
    l->left = d; l->skip = VKLAT_SETTLE;
    return d != 0;
}
// How much later (ns; negative: earlier) the next frame starts than one period after the last
static inline int64_t vklat_take(vklat *l, uint64_t period_ns) {
    int64_t step = (int64_t)(period_ns / VKLAT_STEP_DIV), d = l->left;
    if (d > step) d = step; else if (d < -step) d = -step;
    l->left -= d; l->total += d;
    return d;
}
#endif
