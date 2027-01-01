// Starting frames later when they wait for the display (engine/gfx/vk_android/vka_latency.h), against a small model of a game and a panel:
//   cc -O1 -Wall -Werror -o t_android_latency t_android_latency.c && ./t_android_latency
#include <stdio.h>
#include <stdlib.h>
#include "../../gfx/vk_android/vka_latency.h"
static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %d: ", __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
#define MS 1000000ll
// A game whose frames take work ns from their start to ready, started a period apart and shown a fixed number of periods after the first: each decision reaches the slack of frames
// started after it, lag frames later. Returns the smallest slack of the last 200 frames
static int64_t run(vklat *l, int64_t lead, int64_t period, int64_t jitter, int lag, int frames, int64_t *biggest) {
    int64_t skew = 0, hist[16] = {0}, low = INT64_MAX; *biggest = 0;
    for (int i = 0; i < frames; i++) {
        int64_t d = vklat_take(l, (uint64_t)period); skew += d; if (llabs(d) > *biggest) *biggest = llabs(d);
        hist[i % 16] = skew;
        int64_t s = lead - (i >= lag ? hist[(i - lag) % 16] : 0) - (jitter ? rand() % jitter : 0);
        vklat_note(l, s);
        if (i >= frames - 200 && s < low) low = s;
    }
    return low;
}
int main(void) {
    int64_t big, low; srand(7);
    { vklat l = {0}; low = run(&l, 50 * MS, 33333333, 0, 8, 2000, &big);          // 30 fps, images ready 50 ms early
      CHECK(low > 3 * MS && low < 7 * MS, "30 fps: %.1f ms left", low / 1e6); CHECK(big <= 33333333 / VKLAT_STEP_DIV, "a step of %.2f ms", big / 1e6); }
    { vklat l = {0}; low = run(&l, 16 * MS, 16666666, 3 * MS, 8, 4000, &big);     // 60 fps, frames that vary by 3 ms: none late
      CHECK(low > 0 && low < 9 * MS, "60 fps: %.1f ms left", low / 1e6); }
    { vklat l = {0}; low = run(&l, 5 * MS, 16666666, 0, 8, 2000, &big); CHECK(!l.total && !big, "a game with no slack moved by %.2f ms", l.total / 1e6); }
    { vklat l = {0}; low = run(&l, -4 * MS, 16666666, 0, 8, 2000, &big); CHECK(l.total == 0, "a game that is always late starts %.2f ms early", l.total / 1e6); }
    { vklat l = {0}; run(&l, 30 * MS, 16666666, 0, 8, 2000, &big); int64_t t = l.total;   // the scene gets heavier by 8 ms: the margin comes back, and not past the start
      vklat m = l; low = run(&m, 30 * MS - t - 8 * MS, 16666666, 0, 8, 4000, &big);
      CHECK(low > 2 * MS, "after a heavier scene: %.1f ms left", low / 1e6); CHECK(m.total >= 0 && m.total < t, "later by %.1f ms, was %.1f", m.total / 1e6, t / 1e6); }
    printf(fails ? "%d failed\n" : "ok\n", fails); return fails != 0;
}
