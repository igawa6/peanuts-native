// Early completion effects of a submission's parts (DM_VK_PART_EFFECTS, vka_exec.c chunk): which effects a part may take with it, and the queue between the thread that
// submits the parts and the one that waits for their fences ("vk-parts"). No Vulkan here: a fence is a pointer (engine/host/tests/t_android_parteff.c).
#pragma once
#include <pthread.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>

// The kinds of vka_exec.c's pop this looks at
enum { VKA_PE_EVENT = 1, VKA_PE_COUNTER = 2, VKA_PE_REPORT = 5, VKA_PE_QUERIES = 6, VKA_PE_AFTER = 7 };   // an event; a counter report (a timestamp); a counted samples-passed report; queries given back unread; "the parts up to this number first"

// How many effects at the front of the list a part takes: counted samples-passed reports, queries given back, and an event that follows such a report at once (it says the
// report is there). Everything else ends the run, so the order of the effects stays the game's: an event on its own may stand for a copy the submission's end still has to
// make visible (vka_tex_writeback), and a timestamp's time is taken from the submission's completion. kind: the first record's field, stride: the records' size. 0 = nothing to take
static inline int vka_parteff_take(const int *kind, size_t stride, int n) {
    int take = 0, any = 0, rep = 0;
    for (; take < n; take++) {
        int k = *(const int *)((const char *)kind + stride * (size_t)take);
        if (k == VKA_PE_REPORT) { rep = 1; any = 1; }
        else if (k == VKA_PE_QUERIES) { rep = 0; any = 1; }
        else if (k == VKA_PE_AFTER) rep = 0;   // an earlier part's marker: this part's own covers it
        else if (k != VKA_PE_EVENT || !rep) break;
    }
    return any ? take : 0;
}

// The same with an event on its own taken too (DM_VK_PART_EFFECTS=2): every effect at the front of the list up to the next timestamp or other effect that waits for the
// submission, in the game's order. For a submission none of whose copies back into guest storage waits for its end (vka_tex_wb_pending): such an event may stand for one
static inline int vka_parteff_take_events(const int *kind, size_t stride, int n) {
    int take = 0, any = 0;
    for (; take < n; take++) {
        int k = *(const int *)((const char *)kind + stride * (size_t)take);
        if (k == VKA_PE_REPORT || k == VKA_PE_QUERIES || k == VKA_PE_EVENT) any = 1;
        else if (k != VKA_PE_AFTER) break;
    }
    return any ? take : 0;
}

// The timestamp reports at the front of the list, which vka_parteff_take's effects may pass (it starts behind them). Unreal Engine 3 records one at the start of each frame, before its
// occlusion queries (BioShock Infinite), and it would keep every part from taking them. They stay with the submission, whose completion gives their time. A game that takes a later
// query's event as the sign that such a timestamp is written would read the one before it. ts, ts_top: the two types that are timestamps; another counter's report is not passed
static inline int vka_parteff_skip(const int *kind, const uint32_t *type, size_t stride, int n, uint32_t ts, uint32_t ts_top) {
    int s = 0;
    for (; s < n && *(const int *)((const char *)kind + stride * (size_t)s) == VKA_PE_COUNTER; s++) {
        uint32_t t = *(const uint32_t *)((const char *)type + stride * (size_t)s);
        if (t != ts && t != ts_top) break;
    }
    return s;
}
// The k >= 1 records from s on leave the list of n, one marker comes in their place. Returns the new length
static inline int vka_parteff_splice(void *list, size_t size, int n, int s, int k, const void *marker) {
    char *p = (char *)list + size * (size_t)s;
    memmove(p + size, p + size * (size_t)k, size * (size_t)(n - s - k)); memcpy(p, marker, size);
    return n - k + 1;
}

// Parts in queue order. seq: 1, 2, ...; after: the fence whose effects come before this part's (the last one signalled before its submission)
typedef struct { uint64_t seq, after; void *fence, *ops; int n; } vka_parteff_rec;
enum { VKA_PE_N = 256 };
typedef struct { vka_parteff_rec r[VKA_PE_N]; uint64_t taken, pushed, done; pthread_mutex_t mu; pthread_cond_t cv; } vka_parteff_ring;   // taken: replay thread only
#define VKA_PE_RING_INIT {.mu = PTHREAD_MUTEX_INITIALIZER, .cv = PTHREAD_COND_INITIALIZER}

// The replay thread: the next part's number, 0 when VKA_PE_N parts are on their way (the effects then stay with the submission)
static inline uint64_t vka_parteff_number(vka_parteff_ring *q) {
    uint64_t done = __atomic_load_n(&q->done, __ATOMIC_ACQUIRE);
    return q->taken - done < VKA_PE_N ? ++q->taken : 0;
}
// The thread that submits, in the order of the numbers
static inline void vka_parteff_push(vka_parteff_ring *q, vka_parteff_rec e) {
    pthread_mutex_lock(&q->mu);
    q->r[e.seq % VKA_PE_N] = e; q->pushed = e.seq;
    pthread_cond_broadcast(&q->cv); pthread_mutex_unlock(&q->mu);
}
// The parts' thread: sleeps until the next one is there
static inline vka_parteff_rec vka_parteff_next(vka_parteff_ring *q) {
    pthread_mutex_lock(&q->mu);
    while (q->pushed <= q->done) pthread_cond_wait(&q->cv, &q->mu);
    vka_parteff_rec e = q->r[(q->done + 1) % VKA_PE_N];
    pthread_mutex_unlock(&q->mu);
    return e;
}
static inline void vka_parteff_finish(vka_parteff_ring *q, uint64_t seq) {
    pthread_mutex_lock(&q->mu);
    __atomic_store_n(&q->done, seq, __ATOMIC_RELEASE);
    pthread_cond_broadcast(&q->cv); pthread_mutex_unlock(&q->mu);
}
// The completion thread, when one step covers several fences (after a hang or a lost device, DM_VK_DONE_LAST): fence f's effects have run, so it is published before those of
// the next one. Their parts wait for it (rec.after): published only at the step's end, the two threads would wait for each other for ever
static inline void vka_parteff_publish(pthread_mutex_t *mu, pthread_cond_t *cv, uint64_t *done, uint64_t f) {
    pthread_mutex_lock(mu);
    if (f > *done) __atomic_store_n(done, f, __ATOMIC_RELEASE);
    pthread_cond_broadcast(cv); pthread_mutex_unlock(mu);
}
// The completion thread, before the submission's own effects: those of its parts up to seq have run
static inline void vka_parteff_wait(vka_parteff_ring *q, uint64_t seq) {
    if (__atomic_load_n(&q->done, __ATOMIC_ACQUIRE) >= seq) return;
    pthread_mutex_lock(&q->mu);
    while (q->done < seq) pthread_cond_wait(&q->cv, &q->mu);
    pthread_mutex_unlock(&q->mu);
}
