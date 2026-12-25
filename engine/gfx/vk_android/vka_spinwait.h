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
} vka_spinwait_ops;

// The spin spent on one blocked wait: the fence a CPU thread is blocked on, and the time the completion thread has read the timeline for it. The completion thread
// waits for one fence at a time, so a thread blocked several fences ahead would get a new spin for each fence in between; the budget is the wait's, not the fence's
typedef struct { uint64_t fence, used_ns; } vka_spinwait_budget;

// The completion thread, before its blocking wait for value v: only while a CPU thread is blocked on v or later, and not on host-signalled timelines (host), reads
// the counter for what is left of us microseconds for the blocked wait (b): the wait's first busy_us without sleeping, then with naps. VKSW_REACHED, VKSW_GAVE_UP,
// or the read's error
static inline int vka_spinwait_timeline(const vka_spinwait_ops *o, vka_spinwait_budget *b, uint64_t v, uint64_t us, uint64_t busy_us, int host) {
    uint64_t w = us && !host ? o->blocked(o->ctx) : 0;
    if (!us || host || w < v) return VKSW_GAVE_UP;
    if (w != b->fence) { b->fence = w; b->used_ns = 0; }   // another blocked wait: a new budget
    uint64_t total = us * 1000, busy_ns = busy_us * 1000;
    if (b->used_ns >= total) return VKSW_GAVE_UP;
    uint64_t t0 = o->now(o->ctx), end = t0 + (total - b->used_ns), busy = t0 + (b->used_ns < busy_ns ? busy_ns - b->used_ns : 0), t = t0;
    int r;
    for (;;) {
        uint64_t c = 0; r = o->read(o->ctx, &c);
        if (r) break;
        if (c >= v) { r = VKSW_REACHED; break; }
        t = o->now(o->ctx);
        if (t >= end || o->blocked(o->ctx) < v) { r = VKSW_GAVE_UP; break; }
        if (t < busy) o->relax(o->ctx); else o->nap(o->ctx);
    }
    b->used_ns += (r == VKSW_GAVE_UP ? t : o->now(o->ctx)) - t0;
    return r;
}
// The waiting thread, before it sleeps on the condition variable: watches the done fence for up to ns, the first busy_ns without sleeping (the clock read every
// 32 passes), then with naps. Whether fence is done
// The watch's busy part for the waiting thread, at most ns: the thread that records submissions (the replay worker, whose own waits, for example for a slot to
// reuse, hold back the next recording) naps after its first VKSW_REC_BUSY_NS, a game thread after VKSW_GAME_BUSY_NS. Rhythm Heaven Groove's RPG mode on a
// Lenovo TB520FU with the Qualcomm driver: a game thread napping after 150 us ran it at about 55 fps, 400 us held 60, and the game's frame interval p99
// levelled off from about 800 us (frame-rate.md)
#define VKSW_REC_BUSY_NS 150000ull
#define VKSW_GAME_BUSY_NS 800000ull
static inline uint64_t vka_spinwait_watch_busy(int rec_thread, uint64_t ns) { uint64_t b = rec_thread ? VKSW_REC_BUSY_NS : VKSW_GAME_BUSY_NS; return ns < b ? ns : b; }
static inline int vka_spinwait_watch(const vka_spinwait_ops *o, uint64_t fence, uint64_t ns, uint64_t busy_ns) {
    uint64_t t0 = o->now(o->ctx), end = t0 + ns, busy = t0 + (busy_ns < ns ? busy_ns : ns);
    for (unsigned k = 0; o->done(o->ctx) < fence && ((++k & 31) || o->now(o->ctx) < busy); ) o->relax(o->ctx);
    while (o->done(o->ctx) < fence && o->now(o->ctx) < end) o->nap(o->ctx);
    return o->done(o->ctx) >= fence;
}
