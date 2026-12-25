// t_android_spinwait: the short GPU waits watched before a thread sleeps (vka_spinwait.h), against a clock and a counter of the test's own. The completion thread's
// read of the timeline: none when off, on host-signalled timelines or with no CPU thread blocked on the value; reached during the busy part with no nap; naps only
// after the busy part; gives up at the end or once no thread is blocked on the value; the driver's error returned; one budget for every fence of a blocked wait,
// a new one for the next wait. The waiting thread's watch: done in time, or gives up once its time has passed; naps only after its busy part (150 us on the
// recording thread, 800 us on a game thread, never past the watch).
#include "../../gfx/vk_android/vka_spinwait.h"
#include <assert.h>
#include <stdio.h>

typedef struct {
    uint64_t t, step;          // the clock (ns), and how far each read of it moves
    uint64_t counter, rise_at; // the timeline: rises to `counter` at read number rise_at (0: never)
    uint64_t blocked, unblock_at;
    uint64_t done, done_at, fence_done;
    int reads, err, naps, relaxes, nows;
} fake;

static int f_read(void *c, uint64_t *v) { fake *f = c; f->reads++; if (f->err) return f->err; *v = f->rise_at && (uint64_t)f->reads >= f->rise_at ? f->counter : 0; return 0; }
static uint64_t f_blocked(void *c) { fake *f = c; return f->unblock_at && (uint64_t)f->reads >= f->unblock_at ? 0 : f->blocked; }
static uint64_t f_done(void *c) { fake *f = c; return f->done_at && (uint64_t)f->relaxes >= f->done_at ? f->fence_done : f->done; }
static uint64_t f_now(void *c) { fake *f = c; f->nows++; return f->t += f->step; }
static void f_relax(void *c) { fake *f = c; f->relaxes++; }
static void f_nap(void *c) { fake *f = c; f->naps++; f->t += 20000; }
static vka_spinwait_ops ops(fake *f) { return (vka_spinwait_ops){ f, f_read, f_blocked, f_done, f_now, f_relax, f_nap }; }

int main(void) {
    {   fake f = {.step = 1000, .blocked = 5, .counter = 5, .rise_at = 1}; vka_spinwait_ops o = ops(&f); vka_spinwait_budget b = {0, 0};
        assert(vka_spinwait_timeline(&o, &b, 5, 0, 300, 0) == VKSW_GAVE_UP && f.reads == 0);       // off
        assert(vka_spinwait_timeline(&o, &b, 5, 3000, 300, 1) == VKSW_GAVE_UP && f.reads == 0);    // host-signalled timeline
        assert(vka_spinwait_timeline(&o, &b, 6, 3000, 300, 0) == VKSW_GAVE_UP && f.reads == 0);    // no thread blocked on 6 or later
    }
    {   fake f = {.step = 1000, .blocked = 5, .counter = 5, .rise_at = 10}; vka_spinwait_ops o = ops(&f); vka_spinwait_budget b = {0, 0};   // reached in the busy part (1 us a read)
        assert(vka_spinwait_timeline(&o, &b, 5, 3000, 300, 0) == VKSW_REACHED && f.reads == 10 && f.naps == 0 && f.relaxes == 9);
    }
    {   fake f = {.step = 1000, .blocked = 5}; vka_spinwait_ops o = ops(&f); vka_spinwait_budget b = {0, 0};                     // never reached: busy for 300 us, then naps, gives up at 3 ms
        assert(vka_spinwait_timeline(&o, &b, 5, 3000, 300, 0) == VKSW_GAVE_UP);
        assert(f.relaxes >= 290 && f.relaxes <= 300 && f.naps > 0 && f.t >= 3000000 && f.t < 3000000 + 22000);
    }
    {   fake f = {.step = 1000, .blocked = 5, .unblock_at = 4}; vka_spinwait_ops o = ops(&f); vka_spinwait_budget b = {0, 0};    // the thread stops waiting
        assert(vka_spinwait_timeline(&o, &b, 5, 3000, 300, 0) == VKSW_GAVE_UP && f.reads == 4);
    }
    {   fake f = {.step = 1000, .blocked = 5, .err = -4}; vka_spinwait_ops o = ops(&f); vka_spinwait_budget b = {0, 0};          // the driver's error (VK_ERROR_DEVICE_LOST)
        assert(vka_spinwait_timeline(&o, &b, 5, 3000, 300, 0) == -4 && f.reads == 1);
    }
    {   fake f = {.step = 100, .done = 3, .fence_done = 7, .done_at = 50}; vka_spinwait_ops o = ops(&f);   // done during the watch
        assert(vka_spinwait_watch(&o, 7, 1000000, 150000) == 1 && f.relaxes == 50 && f.naps == 0);
    }
    {   fake f = {.step = 100, .done = 3}; vka_spinwait_ops o = ops(&f);                         // not done: gives up once 1 ms has passed, the clock every 32 passes
        assert(vka_spinwait_watch(&o, 7, 1000000, 1000000) == 0 && f.t >= 1000000 && f.naps == 0 && f.nows <= 1000000 / 100 + 3 && f.relaxes >= 31 * (f.nows - 2));
    }
    {   fake f = {.step = 100, .done = 3}; vka_spinwait_ops o = ops(&f);                         // not done: busy for 150 us, then naps until 1 ms
        assert(vka_spinwait_watch(&o, 7, 1000000, 150000) == 0 && f.t >= 1000000 && f.naps > 0 && f.relaxes <= 150000 / 100 * 32 + 32);
        uint64_t busy_relaxes = f.relaxes; assert(f.naps <= (1000000 - 150000) / 20000 + 2 && busy_relaxes > 0);
    }
    assert(vka_spinwait_watch_busy(1, 1000000) == 150000 && vka_spinwait_watch_busy(0, 1000000) == 800000 && vka_spinwait_watch_busy(1, 100000) == 100000 && vka_spinwait_watch_busy(0, 500000) == 500000);   // the recording thread naps after 150 us, a game thread after 800 us
    {   fake f = {.step = 1000, .blocked = 9}; vka_spinwait_ops o = ops(&f); vka_spinwait_budget b = {0, 0};   // one blocked wait (fence 9) across fences 5 to 8: 3 ms in all, not each
        assert(vka_spinwait_timeline(&o, &b, 5, 3000, 300, 0) == VKSW_GAVE_UP && b.fence == 9 && b.used_ns >= 3000000);
        int reads = f.reads;
        assert(vka_spinwait_timeline(&o, &b, 6, 3000, 300, 0) == VKSW_GAVE_UP && f.reads == reads);           // the budget is spent: no more reads for this wait
        f.blocked = 12;                                                                                 // the next blocked wait gets its own budget
        assert(vka_spinwait_timeline(&o, &b, 10, 3000, 300, 0) == VKSW_GAVE_UP && f.reads > reads && b.fence == 12);
    }
    {   fake f = {.step = 1000, .blocked = 9, .counter = 5, .rise_at = 50}; vka_spinwait_ops o = ops(&f); vka_spinwait_budget b = {0, 0};   // what fence 5 took counts for fence 6
        assert(vka_spinwait_timeline(&o, &b, 5, 3000, 300, 0) == VKSW_REACHED && f.naps == 0 && b.used_ns >= 49000);
        f.counter = 6; f.rise_at = f.reads + 300; int relaxes = f.relaxes;                              // the busy part left is about 250 us: naps after it
        assert(vka_spinwait_timeline(&o, &b, 6, 3000, 300, 0) == VKSW_REACHED && f.naps > 0 && f.relaxes - relaxes < 260);
    }
    puts("t_android_spinwait: the timeline read (off, host-signalled, not blocked, reached, given up, unblocked, error, the budget of a blocked wait) and the done watch (with its naps, the busy part per thread): all passed");
    return 0;
}
