// Heavy-shader serialization gate for pp_prepare() workers (vka_ppgate.h; vka_pso.c pp_main).
// Free of Vulkan so engine/host/tests/t_android_ppgate.c can test it on the host.
// On Turnip with multiple preparing threads, ordinary programs overlap across all threads while
// any program with a giant SPIR-V stage (>= VKPG_PREP_HEAVY_BYTES) drains the other workers
// and runs alone, bounding peak concurrent compiler memory and vm.max_map_count spikes.
#ifndef VKA_PPGATE_H
#define VKA_PPGATE_H
#include <pthread.h>
#include <stdatomic.h>
#include <string.h>
#include <time.h>
#include "vka_psogate.h"

typedef struct {
    pthread_mutex_t mu;
    pthread_cond_t cv;
    vkpg_state st;
    int slots;
    uint64_t heavy_gen;
} vka_ppgate;

#define VKA_PPGATE_INIT { PTHREAD_MUTEX_INITIALIZER, PTHREAD_COND_INITIALIZER, {0}, 1, 0 }

static inline void vka_ppgate_reset(vka_ppgate *g, int slots) {
    pthread_mutex_lock(&g->mu);
    memset(&g->st, 0, sizeof g->st);
    g->slots = slots < 1 ? 1 : slots;
    g->heavy_gen = 0;
    pthread_mutex_unlock(&g->mu);
}

static inline void vka_ppgate_wake(vka_ppgate *g) {
    pthread_mutex_lock(&g->mu);
    pthread_cond_broadcast(&g->cv);
    pthread_mutex_unlock(&g->mu);
}

// Acquire a preparing-step compile slot. Returns 1 when admitted, or 0 if *stop1 or *stop2
// became non-zero while waiting. Never holds g->mu after returning.
static inline int vka_ppgate_enter(vka_ppgate *g, int heavy, const _Atomic int *stop1, const _Atomic int *stop2) {
    pthread_mutex_lock(&g->mu);
    if (heavy) g->st.spec_heavy_wait++; else g->st.spec_wait++;
    for (;;) {
        if ((stop1 && atomic_load(stop1)) || (stop2 && atomic_load(stop2))) {
            if (heavy) g->st.spec_heavy_wait--; else g->st.spec_wait--;
            pthread_cond_broadcast(&g->cv);
            pthread_mutex_unlock(&g->mu);
            return 0;
        }
        vkpg_state o = g->st;
        if (heavy) o.spec_heavy_wait--; else o.spec_wait--;
        if (vkpg_may_enter(&o, g->slots, 0, heavy)) {
            if (heavy) g->st.spec_heavy_wait--; else g->st.spec_wait--;
            g->st.busy++;
            if (heavy) { g->st.heavy_busy++; g->heavy_gen++; }
            pthread_mutex_unlock(&g->mu);
            return 1;
        }
        struct timespec ts;
        clock_gettime(CLOCK_REALTIME, &ts);
        ts.tv_nsec += 20000000L;
        if (ts.tv_nsec >= 1000000000L) {
            ts.tv_sec++;
            ts.tv_nsec -= 1000000000L;
        }
        pthread_cond_timedwait(&g->cv, &g->mu, &ts);
    }
}

static inline void vka_ppgate_leave(vka_ppgate *g, int heavy) {
    pthread_mutex_lock(&g->mu);
    g->st.busy--;
    if (heavy) g->st.heavy_busy--;
    pthread_cond_broadcast(&g->cv);
    pthread_mutex_unlock(&g->mu);
}

static inline int vka_ppgate_heavy_snapshot(vka_ppgate *g, uint64_t *gen) {
    pthread_mutex_lock(&g->mu);
    int hb = g->st.heavy_busy > 0;
    if (gen) *gen = g->heavy_gen;
    pthread_mutex_unlock(&g->mu);
    return hb;
}

#endif
