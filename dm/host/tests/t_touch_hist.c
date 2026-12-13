// Both HID readers share short contacts, and history fills every slot Brotato reads.
#include <stdio.h>
#include <string.h>
#include <stdint.h>
#include "../front.h"

int touch_history(void *out, int max, int n, uint64_t now_ns);
void dm_touch_opmode_changed(int handheld);
int dm_opmode(void) { return 0; }
static int fails;
static void check(const char *what, int ok) {
    if (!ok) fails++;
    printf("%s %s\n", ok ? "PASS" : "FAIL", what);
}
static int64_t sample(const uint8_t *s) { int64_t v; memcpy(&v, s, 8); return v; }
static int32_t field(const uint8_t *s, size_t offset) { int32_t v; memcpy(&v, s + offset, 4); return v; }

enum { N = 16, POINT = 0x28, SZ = 0x10 + POINT * N, ONE = 0x10 + POINT,
       COUNT = 8, ATTR = 0x18, ID = 0x1c, X = 0x20, Y = 0x24 };
static const uint64_t T0 = 1000000000, MS = 1000000;

int main(void) {
    uint8_t history[17][SZ], current[ONE];
    const uint8_t empty[SZ] = {0};
    memset(history, 0xee, sizeof history);
    check("fills all 16 entries at startup", touch_history(history, N, N, T0) == N &&
          sample(history[0]) == 1 && field(history[0], COUNT) == 0 &&
          history[16][0] == 0xee && history[16][SZ - 1] == 0xee);
    for (int i = 1; i < N; i++) {
        char what[64];
        snprintf(what, sizeof what, "startup slot %d is empty", i);
        check(what, !memcmp(history[i], empty, SZ));
    }

    const dm_touch a = {0, 0.25f, 0.5f};
    dm_touch_set(&a, 1);
    dm_touch_set(NULL, 0);
    touch_history(current, 1, 1, T0 + 16 * MS);
    check("the first read sees Start", field(current, COUNT) == 1 && field(current, ATTR) == 1);
    uint8_t first[ONE];
    memcpy(first, current, ONE);
    touch_history(current, 1, 1, T0 + 17 * MS);
    touch_history(history, N, 2, T0 + 18 * MS);
    check("a second current read and a history read see the same Start", !memcmp(first, current, ONE) &&
          !memcmp(first, history[0], ONE) && field(history[0], X) == 320);
    touch_history(history, N, 2, T0 + 32 * MS);
    touch_history(current, 1, 1, T0 + 33 * MS);
    check("history-first reads share End and retain Start", !memcmp(current, history[0], ONE) &&
          field(current, ATTR) == 2 && !memcmp(first, history[1], ONE));
    touch_history(history, N, 2, T0 + 48 * MS);
    check("the next sample is empty and keeps the End in history",
          field(history[0], COUNT) == 0 && field(history[1], ATTR) == 2);

    const dm_touch b = {1, 0.75f, 0.5f};
    const dm_touch two[] = {a, b};
    dm_touch_set(two, 2);
    touch_history(current, 1, 1, T0 + 64 * MS);
    touch_history(history, N, 2, T0 + 65 * MS);
    check("a one-finger read does not consume or truncate the full sample",
          sample(current) == sample(history[0]) && field(current, COUNT) == 1 &&
          field(history[0], COUNT) == 2 && field(history[0], ATTR + 0x28) == 1 &&
          field(history[0], X + 0x28) == 960);
    uint8_t narrow[3][ONE];
    memset(narrow, 0xee, sizeof narrow);
    check("narrow history uses its own stride and clamps count",
          touch_history(narrow, 1, 2, T0 + 66 * MS) == 2 &&
          !memcmp(narrow[0], current, ONE) && !memcmp(narrow[1], history[1], ONE) &&
          narrow[2][0] == 0xee && narrow[2][ONE - 1] == 0xee);

    dm_touch_set(NULL, 0);
    touch_history(current, 1, 1, T0 + 72 * MS);
    touch_history(current, 1, 1, T0 + 80 * MS);
    touch_history(history, N, 2, T0 + 81 * MS);
    check("72 ms: both contacts are still visible after the early lift",
          field(history[1], COUNT) == 2 &&
          field(history[1], ATTR) == 0 && field(history[1], POINT + ATTR) == 0 &&
          field(history[1], ID) == 0 && field(history[1], POINT + ID) == 1 &&
          field(history[1], X) == 320 && field(history[1], POINT + X) == 960);
    check("80 ms: both contacts publish End with their original IDs",
          field(history[0], COUNT) == 2 &&
          field(history[0], ATTR) == 2 && field(history[0], POINT + ATTR) == 2 &&
          field(history[0], ID) == 0 && field(history[0], POINT + ID) == 1 &&
          sample(history[0]) == sample(history[1]) + 1);
    touch_history(history, N, 2, T0 + 84 * MS);
    check("84 ms: the next sample is empty and retains both End points",
          field(history[0], COUNT) == 0 && field(history[1], COUNT) == 2 &&
          field(history[1], ATTR) == 2 && field(history[1], POINT + ATTR) == 2 &&
          sample(history[0]) == sample(history[1]) + 1);

    const uint64_t docked_poll = T0 + 88 * MS;
    dm_touch_opmode_changed(0);
    touch_history(history, N, 2, docked_poll);
    check("docked mode has no current or historical touches",
          field(history[0], COUNT) == 0 && field(history[1], COUNT) == 0);

    // Move a held contact on each poll, adding a second halfway through the run.
    // Each retained slot must pair its sample number with its original payload.
    enum { WRAP_POLLS = 20, SECOND_START = 10 };
    int64_t before_wrap = sample(history[0]);
    dm_touch_opmode_changed(1);
    for (int i = 1; i <= WRAP_POLLS; i++) {
        const dm_touch moving[] = {{2, i / 32.0f, 0.25f}, {7, 0.75f, i / 32.0f}};
        dm_touch_set(moving, i < SECOND_START ? 1 : 2);
        touch_history(history, N, 1, docked_poll + 16 * i * MS);
    }
    uint64_t last_poll = docked_poll + 16 * WRAP_POLLS * MS;
    memset(history, 0xee, sizeof history);
    check("caps oversized requests at 16 newest samples",
          touch_history(history, N, 40, last_poll + MS) == N &&
          history[16][0] == 0xee && history[16][SZ - 1] == 0xee);
    for (int slot = 0; slot < N; slot++) {
        int i = WRAP_POLLS - slot;
        const uint8_t *entry = history[slot];
        int count = i < SECOND_START ? 1 : 2;
        char what[64];
        snprintf(what, sizeof what, "wrapped slot %d has its own sample and touches", slot);
        check(what, sample(entry) == before_wrap + i && field(entry, COUNT) == count &&
              field(entry, ID) == 2 && field(entry, X) == i * 40 && field(entry, Y) == 180 &&
              field(entry, ATTR) == 0 &&
              (count == 1 || (field(entry, POINT + ID) == 7 && field(entry, POINT + X) == 960 &&
                              field(entry, POINT + Y) == i * 720 / 32 &&
                              field(entry, POINT + ATTR) == (i == SECOND_START ? 1 : 0))));
    }

    uint8_t four[5][SZ];
    memset(four, 0xee, sizeof four);
    check("a four-entry request writes only the four newest entries",
          touch_history(four, N, 4, last_poll + 2 * MS) == 4 &&
          !memcmp(four, history, 4 * SZ) && four[4][0] == 0xee && four[4][SZ - 1] == 0xee);
    check("a zero-length request leaves output alone",
          touch_history(history[16], N, 0, last_poll + 16 * MS) == 0 &&
          history[16][0] == 0xee && history[16][SZ - 1] == 0xee);
    touch_history(current, 1, 1, last_poll + 32 * MS);
    check("a zero-length request does not publish a sample", sample(current) == before_wrap + WRAP_POLLS + 1);

    dm_touch_set(NULL, 0);
    touch_history(history, N, 2, last_poll + 36 * MS);
    touch_history(history, N, 2, last_poll + 40 * MS);
    dm_touch_set(&a, 1);
    dm_touch_set(NULL, 0);
    touch_history(current, 1, 1, last_poll + 44 * MS);
    check("fast current poll sees the latched Start", field(current, COUNT) == 1 &&
          field(current, ATTR) == 1);
    touch_history(current, 1, 1, last_poll + 48 * MS);
    touch_history(current, 1, 1, last_poll + 52 * MS);
    touch_history(history, N, 2, last_poll + 56 * MS);
    check("fast current polls leave the latched contact visible to a later history read",
          field(history[0], COUNT) == 1 && field(history[0], ATTR) == 0 &&
          field(history[0], X) == 320 && field(history[0], Y) == 360);
    touch_history(current, 1, 1, last_poll + 60 * MS);
    check("latched contact releases after its visible interval",
          field(current, COUNT) == 1 && field(current, ATTR) == 2);
    touch_history(history, N, 2, last_poll + 64 * MS);
    check("history observes the lift with End in the preceding sample",
          field(history[0], COUNT) == 0 && field(history[1], ATTR) == 2);

    // The third tap arrives before the first contact has finished reporting End.
    const int tap_times[] = {4, 8, 20};
    const int32_t positions[] = {320, 640, 960};
    enum { TAPS = sizeof tap_times / sizeof tap_times[0] };
    int taps = 0, starts = 0, ends = 0, absent = 1, ordered = 1;
    for (int ms = 0; ms <= 84; ms += 4) {
        if (taps < TAPS && ms == tap_times[taps]) {
            const dm_touch tap = {0, (taps + 1) * 0.25f, 0.5f};
            dm_touch_set(&tap, 1);
            dm_touch_set(NULL, 0);
            taps++;
        }
        touch_history(current, 1, 1, last_poll + (68 + ms) * MS);
        if (field(current, COUNT) == 0) {
            absent = 1;
        } else if (field(current, ATTR) == 1) {
            ordered &= absent && starts == ends && starts < TAPS &&
                       field(current, X) == positions[starts];
            absent = 0;
            starts++;
        } else if (field(current, ATTR) == 2) {
            ordered &= starts == ends + 1 && ends < TAPS &&
                       field(current, X) == positions[ends];
            absent = 0;
            ends++;
        }
    }
    check("rapid taps keep all three Start positions", starts == TAPS);
    check("each reused slot has ordered Start and End with an empty sample between contacts",
          ordered && ends == TAPS && absent);

    const uint64_t docked = last_poll + 160 * MS;
    dm_touch_opmode_changed(0);
    int docked_empty = 1;
    for (int i = 0; i < 8; i++) {
        touch_history(current, 1, 1, docked + 8 * i * MS);
        dm_touch_set(&a, 1);
        dm_touch_set(NULL, 0);
        touch_history(current, 1, 1, docked + (8 * i + 4) * MS);
        docked_empty &= field(current, COUNT) == 0;
    }
    check("docked samples stay empty during eight taps", docked_empty);
    const uint64_t undocked = docked + 100 * MS;
    dm_touch_opmode_changed(1);
    int stale_starts = 0;
    for (int ms = 0; ms < 300; ms += 4) {
        touch_history(current, 1, 1, undocked + ms * MS);
        stale_starts += field(current, COUNT) == 1 && field(current, ATTR) == 1;
    }
    printf("Starts from eight completed docked taps: %d\n", stale_starts);
    check("docked taps do not replay after returning to handheld", stale_starts == 0);

    // The game may stop polling the touchscreen entirely while docked.
    dm_touch_set(&a, 1);
    dm_touch_set(NULL, 0);
    dm_touch_opmode_changed(0);
    dm_touch_set(&a, 1);
    dm_touch_set(NULL, 0);
    dm_touch_opmode_changed(1);
    dm_touch_set(&b, 1);
    dm_touch_set(NULL, 0);
    const uint64_t fresh = undocked + 300 * MS;
    touch_history(history, N, 2, fresh);
    check("the first handheld read sees only the fresh tap after a mode change without polls",
          field(history[0], COUNT) == 1 && field(history[0], X) == 960 &&
          field(history[0], ATTR) == 1 && field(history[1], COUNT) == 0);
    touch_history(current, 1, 1, fresh + 16 * MS);
    check("the fresh tap ends normally", field(current, COUNT) == 1 &&
          field(current, X) == 960 && field(current, ATTR) == 2);

    dm_touch_opmode_changed(0);
    dm_touch_set(&a, 1);
    const dm_touch moved = {0, 0.5f, 0.5f};
    dm_touch_set(&moved, 1);
    dm_touch_opmode_changed(1);
    touch_history(current, 1, 1, fresh + 20 * MS);
    check("a finger still held on returning to handheld starts at its current position",
          field(current, COUNT) == 1 && field(current, X) == 640 && field(current, ATTR) == 1);
    return fails != 0;
}
