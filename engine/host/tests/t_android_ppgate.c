// Host pthread tests for vka_ppgate.h (Turnip heavy-shader serialization in pp_prepare / pp_main):
// 4-thread overlap for normal shaders, exclusive execution for single and multiple heavy shaders,
// fairness against arriving normal workers, and clean cancellation under Play anyway / low-memory.
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <unistd.h>
#include "../../gfx/vk_android/vka_ppgate.h"

static _Atomic int fails;
#define CHECK(c, ...) do { if (!(c)) { atomic_fetch_add(&fails, 1); printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

static vka_ppgate g_g = VKA_PPGATE_INIT;
static _Atomic int g_stop1, g_stop2;

static void wait_state(vka_ppgate *g, int want_busy, int want_sw, int want_shw) {
    for (int iter = 0; iter < 500; iter++) {
        pthread_mutex_lock(&g->mu);
        int ok = (want_busy < 0 || g->st.busy == want_busy) &&
                 (want_sw < 0 || g->st.spec_wait == want_sw) &&
                 (want_shw < 0 || g->st.spec_heavy_wait == want_shw);
        pthread_mutex_unlock(&g->mu);
        if (ok) return;
        usleep(1000);
    }
    CHECK(0, "timed out waiting for gate state (busy=%d sw=%d shw=%d)", want_busy, want_sw, want_shw);
}

// 1. Deterministic 4-worker overlap barrier
static pthread_mutex_t g_bar_mu = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t g_bar_cv = PTHREAD_COND_INITIALIZER;
static int g_bar_arrived;
static _Atomic int g_active, g_max_active;

static void *overlap_worker(void *arg) {
    (void)arg;
    int ok = vka_ppgate_enter(&g_g, 0, &g_stop1, &g_stop2);
    CHECK(ok == 1, "normal worker admitted");
    int cur = atomic_fetch_add(&g_active, 1) + 1;
    int m = atomic_load(&g_max_active);
    while (cur > m && !atomic_compare_exchange_weak(&g_max_active, &m, cur)) {}
    pthread_mutex_lock(&g_bar_mu);
    g_bar_arrived++;
    if (g_bar_arrived == 4) pthread_cond_broadcast(&g_bar_cv);
    else while (g_bar_arrived < 4) pthread_cond_wait(&g_bar_cv, &g_bar_mu);
    pthread_mutex_unlock(&g_bar_mu);
    atomic_fetch_sub(&g_active, 1);
    vka_ppgate_leave(&g_g, 0);
    return NULL;
}

// 2. Heavy exclusivity (including two queued heavy workers) + fairness against arriving normal worker
static _Atomic int g_heavy_overlap, g_heavy_runs, g_normal_early;

static void *heavy_worker(void *arg) {
    (void)arg;
    int ok = vka_ppgate_enter(&g_g, 1, &g_stop1, &g_stop2);
    CHECK(ok == 1, "heavy worker admitted");
    uint64_t gen = 0;
    CHECK(vka_ppgate_heavy_snapshot(&g_g, &gen) == 1 && gen >= 1, "heavy_busy and generation reported while heavy runs");
    int cur = atomic_fetch_add(&g_active, 1) + 1;
    if (cur != 1) atomic_fetch_add(&g_heavy_overlap, 1);
    usleep(15000);
    if (atomic_load(&g_active) != 1) atomic_fetch_add(&g_heavy_overlap, 1);
    atomic_fetch_sub(&g_active, 1);
    atomic_fetch_add(&g_heavy_runs, 1);
    vka_ppgate_leave(&g_g, 1);
    return NULL;
}

static void *late_normal_worker(void *arg) {
    int expect_heavy = (int)(intptr_t)arg;
    int ok = vka_ppgate_enter(&g_g, 0, &g_stop1, &g_stop2);
    CHECK(ok == 1, "late normal admitted after heavy");
    if (atomic_load(&g_heavy_runs) < expect_heavy) atomic_fetch_add(&g_normal_early, 1);
    vka_ppgate_leave(&g_g, 0);
    return NULL;
}

// 3. Cancellation (stop1 / stop2) with zero leaked counts and production inflight ordering
static _Atomic int g_cancel_ret[2];
static _Atomic uint32_t g_cur[2];
static _Atomic uint32_t g_left;
static _Atomic uint64_t g_inflight[2];

static void *cancel_waiter(void *arg) {
    int slot = (int)(intptr_t)arg;   // 0 = heavy idx 5, 1 = normal idx 6
    int heavy = slot == 0;
    uint32_t idx = (uint32_t)(5 + slot);
    atomic_store(&g_cur[slot], idx);
    int ok = vka_ppgate_enter(&g_g, heavy, &g_stop1, &g_stop2);
    atomic_store(&g_cancel_ret[slot], ok);
    if (!ok) {
        uint32_t l = atomic_load(&g_left);
        while (idx < l && !atomic_compare_exchange_weak(&g_left, &l, idx)) {}
        atomic_store(&g_cur[slot], UINT32_MAX);
        return NULL;
    }
    atomic_store(&g_inflight[slot], 0x1000ull + idx);
    atomic_store(&g_inflight[slot], 0);
    vka_ppgate_leave(&g_g, heavy);
    atomic_store(&g_cur[slot], UINT32_MAX);
    return NULL;
}

int main(void) {
    // Test 1: 4 normal workers overlap concurrently (deterministic barrier)
    vka_ppgate_reset(&g_g, 4);
    atomic_store(&g_stop1, 0); atomic_store(&g_stop2, 0);
    atomic_store(&g_active, 0); atomic_store(&g_max_active, 0);
    g_bar_arrived = 0;
    pthread_t th[4];
    for (int i = 0; i < 4; i++) pthread_create(&th[i], NULL, overlap_worker, (void *)(intptr_t)i);
    for (int i = 0; i < 4; i++) pthread_join(th[i], NULL);
    CHECK(atomic_load(&g_max_active) == 4, "4 normal workers overlapped (max %d)", atomic_load(&g_max_active));

    // Test 2: two heavy workers + arriving normal worker: both heavies run exclusively before normal enters
    vka_ppgate_reset(&g_g, 4);
    atomic_store(&g_active, 0); atomic_store(&g_heavy_overlap, 0);
    atomic_store(&g_heavy_runs, 0); atomic_store(&g_normal_early, 0);
    CHECK(vka_ppgate_enter(&g_g, 0, &g_stop1, &g_stop2) == 1, "seed normal admitted");
    atomic_fetch_add(&g_active, 1);
    pthread_t th_h1, th_h2, th_n;
    pthread_create(&th_h1, NULL, heavy_worker, NULL);
    pthread_create(&th_h2, NULL, heavy_worker, NULL);
    wait_state(&g_g, 1, 0, 2);
    pthread_create(&th_n, NULL, late_normal_worker, (void *)(intptr_t)2);
    wait_state(&g_g, 1, 1, 2);
    atomic_fetch_sub(&g_active, 1);
    vka_ppgate_leave(&g_g, 0);
    pthread_join(th_h1, NULL);
    pthread_join(th_h2, NULL);
    pthread_join(th_n, NULL);
    CHECK(atomic_load(&g_heavy_runs) == 2, "both heavy workers ran (%d)", atomic_load(&g_heavy_runs));
    CHECK(atomic_load(&g_heavy_overlap) == 0, "heavy workers ran exclusively (overlaps %d)", atomic_load(&g_heavy_overlap));
    CHECK(atomic_load(&g_normal_early) == 0, "late normal waited behind both heavies (%d jumped ahead)", atomic_load(&g_normal_early));

    // Test 3: cancellation via stop1 (Play anyway) and stop2 (low-memory) with deterministic waiter sync
    for (int which = 0; which < 2; which++) {
        vka_ppgate_reset(&g_g, 4);
        atomic_store(&g_stop1, 0); atomic_store(&g_stop2, 0);
        atomic_store(&g_left, UINT32_MAX);
        atomic_store(&g_cur[0], 0); atomic_store(&g_cur[1], 0);
        atomic_store(&g_inflight[0], 0); atomic_store(&g_inflight[1], 0);
        atomic_store(&g_cancel_ret[0], -1); atomic_store(&g_cancel_ret[1], -1);
        CHECK(vka_ppgate_enter(&g_g, 0, &g_stop1, &g_stop2) == 1, "blocker admitted");
        pthread_t cw[2];
        pthread_create(&cw[0], NULL, cancel_waiter, (void *)(intptr_t)0);
        wait_state(&g_g, 1, 0, 1);
        pthread_create(&cw[1], NULL, cancel_waiter, (void *)(intptr_t)1);
        wait_state(&g_g, 1, 1, 1);
        CHECK(atomic_load(&g_cur[0]) == 5, "blocked heavy publishes index 5 in g_cur");
        CHECK(atomic_load(&g_inflight[0]) == 0 && atomic_load(&g_inflight[1]) == 0, "queued waiters never occupy .inflight");
        if (which == 0) atomic_store(&g_stop1, 1); else atomic_store(&g_stop2, 1);
        vka_ppgate_wake(&g_g);
        pthread_join(cw[0], NULL);
        pthread_join(cw[1], NULL);
        vka_ppgate_leave(&g_g, 0);
        CHECK(atomic_load(&g_cancel_ret[0]) == 0 && atomic_load(&g_cancel_ret[1]) == 0, "both waiters cancelled cleanly (mode %d)", which);
        CHECK(atomic_load(&g_left) == 5, "g_left preserved at 5 (got %u)", atomic_load(&g_left));
        CHECK(g_g.st.busy == 0 && g_g.st.heavy_busy == 0 && g_g.st.spec_wait == 0 && g_g.st.spec_heavy_wait == 0,
              "no leaked gate counts (busy=%d heavy=%d sw=%d shw=%d)", g_g.st.busy, g_g.st.heavy_busy, g_g.st.spec_wait, g_g.st.spec_heavy_wait);
    }

    int f = atomic_load(&fails);
    if (f) { printf("t_android_ppgate: %d failed\n", f); return 1; }
    printf("t_android_ppgate: ok\n");
    return 0;
}
