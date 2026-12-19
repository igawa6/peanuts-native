// touch history unit test (hle_touch.c touch_history, the host's GetTouchScreenStates). A fake read numbers its reads; the test checks, by layout, that every entry
// asked for is written (at most 16), newest first, that entries older than the kept reads carry a lower sampling number and no touch point, that the count returned is the
// count written, and that nothing past the entries asked for is touched. Brotato reads all 16 entries whatever the count returned (hle_touch.c).
#include "front.h"
#include <stdio.h>
#include <string.h>
static int fails, cases, reads, last_max;
static uint64_t clock_ns;
static void fake_read(void *s, int N) {   // read k: sampling number k, k % 3 touch points, each point's finger_id = k
    uint8_t *p = s; int64_t samp = ++reads; int32_t cnt = reads % 3;
    last_max = N;
    memset(p, 0, 0x10 + 0x28 * (size_t)N); memcpy(p, &samp, 8); memcpy(p + 8, &cnt, 4);
    for (int i = 0; i < cnt && i < N; i++) memcpy(p + 0x10 + 0x28 * i + 0xc, &reads, 4);
}
static int next_read(void *s, int N, int n, void (*read)(void *, int)) {
    clock_ns += 4000000;
    return touch_history(s, N, n, clock_ns, 0, false, read);
}
static void check(const char *what, int ok) { cases++; if (!ok) fails++; printf("%s %s\n", ok ? "✓" : "✗", what); }
static int64_t samp(const uint8_t *e) { int64_t v; memcpy(&v, e, 8); return v; }
static int32_t count(const uint8_t *e) { int32_t v; memcpy(&v, e + 8, 4); return v; }
static uint32_t attr0(const uint8_t *e) { uint32_t v; memcpy(&v, e + 0x10 + 8, 4); return v; }
static int32_t fid0(const uint8_t *e) { int32_t v; memcpy(&v, e + 0x10 + 0xc, 4); return v; }
static void read_fingers(void *s, int max) { touch_fill_n(s, max, clock_ns); }
enum { N = 16, SZ = 0x10 + 0x28 * N };
int main(void) {
    static uint8_t out[17][SZ];
    static uint8_t one[3][0x38];
    touch_history(one, 1, 1, 1, 0, false, fake_read);
    touch_history(one, 1, 1, 2, 0, true, fake_read);
    check("default current reads immediately at the caller's capacity", reads == 2 && last_max == 1 && samp(one[0]) == 2);
    touch_history(one, 1, 2, 3, 0, false, fake_read);
    check("default history records nearby reads and skips current-state reads", reads == 3 && last_max == 1 && samp(one[0]) == 3 && samp(one[1]) == 1);
    touch_history_set_async(true);
    reads = 0;
    // The first read: entry 0 is read 1 (1 touch point), entries 1..15 have sampling number 0 and no touch point
    memset(out, 0xee, sizeof out);
    check("the first call returns the 16 entries asked for", next_read(out, N, 16, fake_read) == 16);
    check("entry 0 is the read just made (sampling 1, 1 point, finger 1)", samp(out[0]) == 1 && count(out[0]) == 1 && fid0(out[0]) == 1);
    int older = 1;
    for (int i = 1; i < 16; i++) older &= samp(out[i]) == 0 && count(out[i]) == 0;
    check("entries before the first read: sampling 0, no touch point (not the caller's stale bytes)", older);
    check("nothing past entry 15 is written", out[16][0] == 0xee && out[16][SZ - 1] == 0xee);
    // 19 more reads, then 16 entries: reads 21..6, newest first, each with its own touch points
    for (int k = 0; k < 19; k++) next_read(out, N, 1, fake_read);
    check("after 20 reads, 16 entries are returned", next_read(out, N, 16, fake_read) == 16);
    int order = 1;
    for (int i = 0; i < 16; i++) order &= samp(out[i]) == 21 - i && count(out[i]) == (21 - i) % 3 && (count(out[i]) == 0 || fid0(out[i]) == 21 - i);
    check("entry i is the read i reads ago (21 down to 6), with its touch points", order);
    // The count asked for is capped at 16 and taken as given below it
    memset(out, 0xee, sizeof out);
    check("4 asked for: 4 returned", next_read(out, N, 4, fake_read) == 4 && samp(out[0]) == 22 && samp(out[3]) == 19 && out[4][0] == 0xee);
    check("0 asked for: 0 returned, no read", next_read(out, N, 0, fake_read) == 0 && reads == 22);
    check("40 asked for: 16 returned", next_read(out, N, 40, fake_read) == 16 && out[16][0] == 0xee);
    // A smaller TouchScreenState<1>: entries are 0x38 bytes apart
    memset(one, 0xee, sizeof one);
    check("TouchScreenState<1>: 2 entries 0x38 bytes apart", next_read(one, 1, 2, fake_read) == 2 && samp(one[0]) == 24 && samp(one[1]) == 23 && one[2][0] == 0xee);
    check("smaller state clamps historical count", count(one[1]) == 1 && fid0(one[1]) == 23);
    clock_ns += 4000000;
    touch_history(out, N, 1, clock_ns, 0, true, fake_read);
    int64_t current = samp(out[0]);
    check("history immediately after current uses the same sample", touch_history(out, N, 16, clock_ns + 35000, 0, false, fake_read) == 16 && samp(out[0]) == current && reads == current);
    check("history includes the intervening current-state samples", samp(out[1]) == current - 1 && samp(out[2]) == current - 2 && count(out[2]) == 2);
    check("mode change discards old touch history", touch_history(out, N, 16, clock_ns + 36000, 1, false, fake_read) == 16 && count(out[1]) == 0 && count(out[2]) == 0);
    next_read(out, N, 1, fake_read);
    int before = reads;
    // The foreground sampler writes while the game sleeps through a 30 FPS frame.
    for (int i = 0; i < 7; i++) next_read(out, N, 1, fake_read);
    check("game sees seven samples produced between its reads", touch_history(out, N, 16, clock_ns + 35000, 0, false, fake_read) == 16 && samp(out[0]) == before + 7 && samp(out[7]) == before && reads == before + 7);
    check("a delayed reader cannot move the sample clock backwards", touch_history(out, N, 1, clock_ns - 1000, 0, false, fake_read) == 1 && samp(out[0]) == before + 7 && reads == before + 7);
    touch_history_set_async(false);
    touch_history(one, 1, 2, clock_ns + 1, 0, false, fake_read);
    check("stopping the sampler drops its history and restores per-read sampling", reads == before + 8 && last_max == 1 && count(one[1]) == 0);

    touch_history_set_async(true);
    clock_ns += 4000000;
    dm_touch_set(&(dm_touch){.id = 3, .x = 0.5f, .y = 0.25f}, 1);
    next_read(out, N, 1, read_fingers);
    dm_touch_set(NULL, 0);
    next_read(out, N, 1, read_fingers);
    touch_history(out, N, 2, clock_ns + 1, 0, false, read_fingers);
    check("history keeps a real finger's Start and End sampled between guest reads",
          count(out[0]) == 1 && fid0(out[0]) == 3 && attr0(out[0]) == 2 &&
          count(out[1]) == 1 && fid0(out[1]) == 3 && attr0(out[1]) == 1);

    dm_touch_set(&(dm_touch){.id = 4, .x = 0.25f, .y = 0.5f}, 1);
    next_read(out, N, 1, read_fingers);
    touch_history_opmode_changing(1, clock_ns + 1);
    touch_history(out, N, 1, clock_ns + 2, 0, false, read_fingers);
    check("a read that still sees handheld mode cannot sample after docking begins",
          samp(out[0]) == 0 && count(out[0]) == 0);
    dm_touch_set(&(dm_touch){.id = 5, .x = 0.5f, .y = 0.5f}, 1);
    dm_touch_set(NULL, 0);
    touch_history_opmode_changing(0, clock_ns + 3);   // Return to handheld mode without reading docked touch.
    touch_history(out, N, 1, clock_ns, 0, false, read_fingers);
    check("a delayed read from before docking cannot refill the history", samp(out[0]) == 0 && count(out[0]) == 0);
    next_read(out, N, 2, read_fingers);
    check("switching to docked and back clears history and docked taps without guest reads",
          count(out[0]) == 0 && count(out[1]) == 0);

    dm_touch_set(&(dm_touch){.id = 6, .x = 0.75f, .y = 0.5f}, 1);
    dm_touch_set(NULL, 0);
    touch_history_set_async(false);
    touch_history_set_async(true);
    next_read(out, N, 2, read_fingers);
    check("pause and resume discard an unreported touch from before the pause",
          count(out[0]) == 0 && count(out[1]) == 0);

    printf("%d/%d passed\n", cases - fails, cases);
    return fails != 0;
}
