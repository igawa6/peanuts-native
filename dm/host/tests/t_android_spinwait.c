// t_android_spinwait: the short GPU waits watched before a thread sleeps (vka_spinwait.h), against a clock and a counter of the test's own. The completion thread's
// read of the timeline: none when off, on host-signalled timelines or with no CPU thread blocked on the value; reached during the busy part with no nap; naps only
// after the busy part; gives up at the end or once no thread is blocked on the value; the driver's error returned. The waiting thread's watch: done in time, or
// gives up once its time has passed.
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
static vksw_ops ops(fake *f) { return (vksw_ops){ f, f_read, f_blocked, f_done, f_now, f_relax, f_nap }; }

int main(void) {
    {   fake f = {.step = 1000, .blocked = 5, .counter = 5, .rise_at = 1}; vksw_ops o = ops(&f);
        assert(vksw_timeline(&o, 5, 0, 300, 0) == VKSW_GAVE_UP && f.reads == 0);       // off
        assert(vksw_timeline(&o, 5, 3000, 300, 1) == VKSW_GAVE_UP && f.reads == 0);    // host-signalled timeline
        assert(vksw_timeline(&o, 6, 3000, 300, 0) == VKSW_GAVE_UP && f.reads == 0);    // no thread blocked on 6 or later
    }
    {   fake f = {.step = 1000, .blocked = 5, .counter = 5, .rise_at = 10}; vksw_ops o = ops(&f);   // reached in the busy part (1 us a read)
        assert(vksw_timeline(&o, 5, 3000, 300, 0) == VKSW_REACHED && f.reads == 10 && f.naps == 0 && f.relaxes == 9);
    }
    {   fake f = {.step = 1000, .blocked = 5}; vksw_ops o = ops(&f);                     // never reached: busy for 300 us, then naps, gives up at 3 ms
        assert(vksw_timeline(&o, 5, 3000, 300, 0) == VKSW_GAVE_UP);
        assert(f.relaxes >= 290 && f.relaxes <= 300 && f.naps > 0 && f.t >= 3000000 && f.t < 3000000 + 22000);
    }
    {   fake f = {.step = 1000, .blocked = 5, .unblock_at = 4}; vksw_ops o = ops(&f);    // the thread stops waiting
        assert(vksw_timeline(&o, 5, 3000, 300, 0) == VKSW_GAVE_UP && f.reads == 4);
    }
    {   fake f = {.step = 1000, .blocked = 5, .err = -4}; vksw_ops o = ops(&f);          // the driver's error (VK_ERROR_DEVICE_LOST)
        assert(vksw_timeline(&o, 5, 3000, 300, 0) == -4 && f.reads == 1);
    }
    {   fake f = {.step = 100, .done = 3, .fence_done = 7, .done_at = 50}; vksw_ops o = ops(&f);   // done during the watch
        assert(vksw_watch(&o, 7, 1000000) == 1 && f.relaxes == 50);
    }
    {   fake f = {.step = 100, .done = 3}; vksw_ops o = ops(&f);                         // not done: gives up once 1 ms has passed, the clock every 32 passes
        assert(vksw_watch(&o, 7, 1000000) == 0 && f.t >= 1000000 && f.nows <= 1000000 / 100 + 2 && f.relaxes >= 31 * (f.nows - 1));
    }
    puts("t_android_spinwait: the timeline read (off, host-signalled, not blocked, reached, given up, unblocked, error) and the done watch: all passed");
    return 0;
}
