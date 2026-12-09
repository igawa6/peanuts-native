// Skip hidden objects (dm/gfx/vk_android/vka_hidden.h; DM_VK_SKIP_HIDDEN, from dsr-native's skip_hidden): when a world draw is left out, retested and drawn again, how its key counts empty
// results, and the pause after something left out turns visible
#include <stdio.h>
#include "../../gfx/vk_android/vka_hidden.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

// One frame of one key: decide, and when asked, the result comes back (visible or not) once its submission is done (the next frame's seq)
static int frame_of(vkhid_tab *t, uint64_t key, int level, uint32_t frame, int visible, uint32_t moving, vkhid_stats *st, int *woke) {
    int act = vkhid_decide(t, key, level, frame, frame + 1, frame, moving, st);
    if (act == VKHID_QUERY) { int w = vkhid_result(t, key, visible, level, st); if (woke) *woke |= w; }
    return act;
}

int main(void) {
    vkhid_tab t = {0}; vkhid_stats st = {0}; int woke = 0;
    // the key: any input changes it, and it is never 0
    uint64_t k = vkhid_key(1, 2, 300, 1, 1, 0x1000, 0, 4, 0x2000, 1280);
    CHECK(k && k == vkhid_key(1, 2, 300, 1, 1, 0x1000, 0, 4, 0x2000, 1280), "the same draw has the same key");
    CHECK(k != vkhid_key(3, 2, 300, 1, 1, 0x1000, 0, 4, 0x2000, 1280) && k != vkhid_key(1, 3, 300, 1, 1, 0x1000, 0, 4, 0x2000, 1280), "another shader: another key");
    CHECK(k != vkhid_key(1, 2, 301, 1, 1, 0x1000, 0, 4, 0x2000, 1280) && k != vkhid_key(1, 2, 300, 1, 1, 0x1100, 0, 4, 0x2000, 1280), "another index count or buffer: another key");
    CHECK(k != vkhid_key(1, 2, 300, 1, 1, 0x1000, 5, 4, 0x2000, 1280) && k != vkhid_key(1, 2, 300, 1, 1, 0x1000, 0, 4, 0x3000, 1280), "another base vertex or vertex buffer: another key");
    CHECK(k != vkhid_key(1, 2, 300, 1, 1, 0x1000, 0, 4, 0x2000, 1920) && k != vkhid_key(1, 2, 300, 1, 0, 0x1000, 0, 4, 0x2000, 1280), "another target width or depth writing: another key");

    // aggressive (2): two empty results, then left out; a retest every 3 frames, staggered by key
    uint64_t key = 0x1234567;   // (key >> 7) % 3 picks the stagger
    int left = 0, queried = 0; uint32_t f;
    for (f = 10; f < 10 + 2; f++) CHECK(frame_of(&t, key, 2, f, 0, 0, &st, &woke) == VKHID_QUERY, "a new key is drawn with a query (frame %u)", f);
    int firstskip = -1;
    for (f = 12; f < 12 + 30; f++) { int a = frame_of(&t, key, 2, f, 0, 0, &st, &woke); if (a == VKHID_SKIP) { left++; if (firstskip < 0) firstskip = (int)f; } else if (a == VKHID_QUERY) queried++; else CHECK(0, "aggressive never draws a hidden key without a query (frame %u)", f); }
    CHECK(firstskip == 12, "after two empty results the next frame leaves it out (frame %d)", firstskip);
    CHECK(left >= 18 && left <= 24 && queried >= 6, "left out %d of 30 frames, retested %d times: about every third frame", left, queried);
    // it turns visible: drawn from then on, and counted as woke
    t.n = t.n;   // (the table is kept)
    woke = 0; int vis_frames = 0;
    for (f = 100; f < 140 && !woke; f++) { int a = frame_of(&t, key, 2, f, 1, 0, &st, &woke); if (a == VKHID_QUERY) vis_frames++; }
    CHECK(woke && st.woke == 1, "a key that was left out and shows pixels is counted as turned visible (woke %d, stats %llu)", woke, (unsigned long long)st.woke);
    for (f = 140; f < 150; f++) CHECK(frame_of(&t, key, 2, f, 1, 0, &st, &woke) == VKHID_QUERY, "visible again: drawn with a query every frame (frame %u)", f);

    // gentle (1): four empty results in a row; a single visible one resets the count
    vkhid_tab g = {0}; vkhid_stats gs = {0}; woke = 0; uint64_t gk = 0x777;
    for (f = 0; f < 3; f++) frame_of(&g, gk, 1, f, 0, 0, &gs, &woke);
    CHECK(frame_of(&g, gk, 1, 3, 1, 0, &gs, &woke) == VKHID_QUERY, "three empty results: still drawn with a query");
    for (f = 4; f < 7; f++) frame_of(&g, gk, 1, f, 0, 0, &gs, &woke);
    CHECK(frame_of(&g, gk, 1, 7, 0, 0, &gs, &woke) == VKHID_QUERY, "a visible result in between starts the count again: still queried at the fourth empty one");
    for (f = 8; f < 12; f++) frame_of(&g, gk, 1, f, 0, 0, &gs, &woke);
    CHECK(frame_of(&g, gk, 1, 12, 0, 0, &gs, &woke) == VKHID_SKIP, "four empty results in a row: left out");
    // while nothing is left out for a while (moving), a hidden key is drawn with a query each frame
    int all_q = 1; for (f = 13; f < 17; f++) if (frame_of(&g, gk, 1, f, 0, 100, &gs, &woke) != VKHID_QUERY) all_q = 0;
    CHECK(all_q, "gentle: while 'moving' is ahead of the frame the hidden key is drawn with a query every frame");
    // a retest whose result is not in yet keeps the key drawn (without a query)
    vkhid_tab p = {0}; vkhid_stats ps = {0}; uint64_t pk = 0x999;
    for (f = 0; f < 4; f++) frame_of(&p, pk, 1, f, 0, 0, &ps, &woke);   // four empty results
    int kept = 0, got_q = 0;
    for (f = 4; f < 30; f++) {
        int a = vkhid_decide(&p, pk, 1, f, f + 1, 0 /* no submission has finished */, 0, &ps);
        if (a == VKHID_QUERY) got_q++;
        if (a == VKHID_DRAW) kept++;
    }
    CHECK(got_q == 1 && kept > 0, "gentle: after a retest asked for a query, the key stays drawn until its result is in (queried %d, kept %d)", got_q, kept);

    // a draw that was to have a query and went without (the ring was full) cannot count as hidden: its next result starts the count again
    vkhid_tab v = {0}; vkhid_stats vs = {0}; uint64_t vk = 0x55;
    frame_of(&v, vk, 2, 0, 0, 0, &vs, &woke); vkhid_veto(&v, vk, &vs);
    vkhid_result(&v, vk, 0, 2, &vs);
    vkhid_ent *e = vkhid_find(&v, vk, 0);
    CHECK(e && e->hidden == 0 && !e->veto && vs.nq_veto == 1, "a vetoed key's next empty result does not count (hidden %d, veto %d)", e ? e->hidden : -1, e ? e->veto : -1);
    CHECK(!vkhid_result(&v, 0xdead, 1, 2, &vs), "a result for a key the table forgot does nothing");

    // the table starts over when it holds too many keys that never repeat
    vkhid_tab big = {0}; vkhid_stats bs = {0};
    for (uint64_t i = 1; i < VKHID_MAX + 10; i++) vkhid_decide(&big, i * 7919, 2, 1, 2, 1, 0, &bs);
    CHECK(big.n < VKHID_MAX, "the table is cleared before it fills (%u keys)", big.n);
    free(t.e); free(g.e); free(p.e); free(v.e); free(big.e);
    if (fails) { printf("%d failed\n", fails); return 1; }
    printf("t_android_hidden: ok\n");
    return 0;
}
