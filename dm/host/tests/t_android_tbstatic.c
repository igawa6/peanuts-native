// PEANUTS: static texel buffers (dm/gfx/vk_android/vka_tbuf.h vktb_static_step; vka_draw.c tbuf_static, DM_VK_TBUF_STATIC): which read-only texel buffers the replay
// views in place instead of copying for every submission, over a small model of the dirty tracker (a stamp, the pages protected, a CPU write after the stamp).
// The cases: Hogwarts Legacy's skinning buffers, written once at load and then only read (viewed in place after VKTS_QUIET quiet submissions); Octopath Traveler 0's
// boost particles, refilled by the CPU every frame (never in place, and no longer protected once seen refilled); a buffer found static and written later (back to
// copies for good); a buffer written while it loads, then left alone (in place once quiet); several bindings in one submission (one answer); an untracked range
// (the tracker cannot say: copied)
#include <stdio.h>
#include <stdint.h>
#include "../../gfx/vk_android/vka_tbuf.h"

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

// The tracker as tbuf_static uses it: a clock, the range's last CPU write, whether its pages are protected, how many times they were protected
typedef struct { uint64_t now, written; int prot, nprot, tracked; } trk;
static void protect(trk *t, vktb_static *e) { e->stamp = t->now; t->prot = 1; t->nprot++; }
static void cpu_write(trk *t) { t->written = ++t->now; t->prot = 0; }   // a write faults, unprotects and stamps the pages
static int wrote(const trk *t, const vktb_static *e) { return !t->tracked || t->written > e->stamp; }
// One binding of the range in submission sub: 1 = in place
static int bind(trk *t, vktb_static *e, uint64_t sub) {
    int p = 0, w = e->sub != sub && wrote(t, e), r = vktb_static_step(e, sub, w, &p);
    if (p) protect(t, e);
    return r;
}

int main(void) {
    // Hogwarts Legacy: a skinning buffer written at load, then only read; bound by many draws in every submission
    { trk t = {.tracked = 1}; vktb_static e; uint64_t sub = 1;
      cpu_write(&t);
      if (vktb_static_start(&e, 0x10000, 65536, sub)) protect(&t, &e);
      CHECK(t.prot && t.nprot == 1, "the first binding protects the range");
      CHECK(!bind(&t, &e, sub), "the submission that first saw it copies it");
      int first = 0;
      for (int k = 1; k <= VKTS_QUIET + 4; k++) { sub++; int a = bind(&t, &e, sub), b = bind(&t, &e, sub);
          CHECK(a == b, "submission %d: one answer for every binding of the submission", k);
          if (a && !first) first = k;
          CHECK(a == (k >= VKTS_QUIET), "submission %d: %s", k, k >= VKTS_QUIET ? "in place" : "still copied"); }
      CHECK(first == VKTS_QUIET && e.state == VKTS_STATIC, "in place from the %dth quiet submission (%d)", VKTS_QUIET, first);
      CHECK(t.nprot == 1, "protected once only (%d)", t.nprot);
      // ...and written again later (a new level's mesh): copies for good, from the next submission
      cpu_write(&t); CHECK(bind(&t, &e, sub), "a write in the middle of a submission changes nothing until the next one (the worst case: one frame)");
      sub++; CHECK(!bind(&t, &e, sub) && e.state == VKTS_DYNAMIC, "a CPU write after it was found static: copied again");
      for (int k = 0; k < 3 * VKTS_QUIET; k++) { sub++; CHECK(!bind(&t, &e, sub), "never in place again (%d)", k); }
      CHECK(t.nprot == 1, "not protected again once sent back (%d)", t.nprot); }

    // Octopath Traveler 0's boost particles: the CPU refills the buffer for every frame while the GPU may still read the last one
    { trk t = {.tracked = 1}; vktb_static e; uint64_t sub = 1; int in_place = 0;
      if (vktb_static_start(&e, 0x20000, 112, sub)) protect(&t, &e);
      for (int k = 0; k < 600; k++) { cpu_write(&t); sub++; in_place += bind(&t, &e, sub); }
      CHECK(!in_place, "a buffer refilled every frame is never viewed in place (%d)", in_place);
      CHECK(e.state == VKTS_DYNAMIC, "seen refilled: copied for good");
      CHECK(t.nprot == VKTS_WRITES, "protected %d times, then no longer (%d): no page fault for each refill", VKTS_WRITES, t.nprot); }
    // refilled every other submission (a game at 30 fps over two submissions a frame): never in place either
    { trk t = {.tracked = 1}; vktb_static e; uint64_t sub = 1; int in_place = 0;
      if (vktb_static_start(&e, 0x30000, 4096, sub)) protect(&t, &e);
      for (int k = 0; k < 200; k++) { if (k & 1) cpu_write(&t); sub++; in_place += bind(&t, &e, sub); }
      CHECK(!in_place && e.state == VKTS_DYNAMIC, "refilled every other submission: copied (%d)", in_place); }

    // written a few times while it loads, then left alone: in place once quiet
    { trk t = {.tracked = 1}; vktb_static e; uint64_t sub = 1;
      if (vktb_static_start(&e, 0x40000, 8192, sub)) protect(&t, &e);
      for (int k = 0; k < VKTS_WRITES - 1; k++) { cpu_write(&t); sub++; CHECK(!bind(&t, &e, sub), "written while loading: copied (%d)", k); CHECK(t.prot, "protected again after each write (%d)", k); }
      int q = 0; while (!bind(&t, &e, ++sub)) q++;
      CHECK(q == VKTS_QUIET - 1 && e.state == VKTS_STATIC, "in place after %d quiet submissions (%d before)", VKTS_QUIET, q); }

    // a range the tracker does not cover (its pool not registered): it cannot be known to be static, so it is copied
    { trk t = {.tracked = 0}; vktb_static e; uint64_t sub = 1; int in_place = 0;
      vktb_static_start(&e, 0x50000, 256, sub);
      for (int k = 0; k < 100; k++) in_place += bind(&t, &e, ++sub);
      CHECK(!in_place && e.state == VKTS_DYNAMIC, "untracked: always copied (%d)", in_place); }

    // bindings skipped for submissions (a range used every few frames) count the submissions it was looked at in, not those it was absent from
    { trk t = {.tracked = 1}; vktb_static e; uint64_t sub = 1; int k = 0;
      if (vktb_static_start(&e, 0x60000, 1024, sub)) protect(&t, &e);
      while (!bind(&t, &e, sub += 5)) k++;
      CHECK(k == VKTS_QUIET - 1, "quiet looks, not submissions (%d)", k); }

    if (fails) { printf("t_android_tbstatic: %d FAILED\n", fails); return 1; }
    printf("t_android_tbstatic: ok (static, refilled, sent back, loading, one answer a submission, untracked)\n");
    return 0;
}
