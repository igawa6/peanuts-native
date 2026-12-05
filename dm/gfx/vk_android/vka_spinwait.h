// Short GPU waits watched before a thread sleeps (vka_dev.c tl_spin and vka_wait_done). Rhythm Heaven Groove's RPG mode waits for about 26 tiny submissions a
// frame, and each wait took two late wake-ups: the completion thread's blocking vkWaitSemaphores, then the waiting thread's condition variable. The reads come from
// the caller (the timeline's counter, the done fence, the clock), so the loops run against a test's own.
#pragma once
#include <stdint.h>

#define VKSW_REACHED 0
#define VKSW_GAVE_UP 2   // (VK_TIMEOUT: the caller goes on to its blocking wait)

typedef struct {
    void *ctx;
    int (*read)(void *ctx, uint64_t *value);   // the timeline's counter (0, or the driver's error)
    uint64_t (*blocked)(void *ctx);            // the fence a CPU thread is blocked on (0: none)
    uint64_t (*done)(void *ctx);               // the last fence done
    uint64_t (*now)(void *ctx);                // ns
    void (*relax)(void *ctx);                  // one pass of a busy wait (yield)
    void (*nap)(void *ctx);                    // a short sleep (~20 us asked)
} vksw_ops;

// The completion thread, before its blocking wait for value v: only while a CPU thread is blocked on v or later, and not on host-signalled timelines (host), reads
// the counter for up to us microseconds: the first busy_us without sleeping, then with naps. VKSW_REACHED, VKSW_GAVE_UP, or the read's error
static inline int vksw_timeline(const vksw_ops *o, uint64_t v, uint64_t us, uint64_t busy_us, int host) {
    if (!us || host || o->blocked(o->ctx) < v) return VKSW_GAVE_UP;
    uint64_t t0 = o->now(o->ctx), end = t0 + us * 1000, busy = t0 + busy_us * 1000;
    for (;;) {
        uint64_t c = 0; int r = o->read(o->ctx, &c);
        if (r) return r;
        if (c >= v) return VKSW_REACHED;
        uint64_t t = o->now(o->ctx);
        if (t >= end || o->blocked(o->ctx) < v) return VKSW_GAVE_UP;
        if (t < busy) o->relax(o->ctx); else o->nap(o->ctx);
    }
}
// The waiting thread, before it sleeps on the condition variable: watches the done fence for up to ns (the clock read every 32 passes). Whether fence is done
static inline int vksw_watch(const vksw_ops *o, uint64_t fence, uint64_t ns) {
    uint64_t end = o->now(o->ctx) + ns;
    for (unsigned k = 0; o->done(o->ctx) < fence && ((++k & 31) || o->now(o->ctx) < end); ) o->relax(o->ctx);
    return o->done(o->ctx) >= fence;
}
